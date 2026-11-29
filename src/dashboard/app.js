// Wiring: data source -> unit store -> alarms / panel / map / log. Deploy, AO and interop live here.
import { SECTOR as S, RADIO as R, ROLES, ROLE_ORDER, UI, IMAGERY, COVERAGE as CV, JAMMERS, FEED } from './config.js';
import { toLocal, toGeo, gridRef, mgrs, parseMgrs, inSector } from './geo.js';
import { meshLinks, coverage, linkBetween, routes, aoGrid, healthyCoverage, lostCells, inPolygon, suggestPosition, jamLoss } from './model.js';
import { createMap } from './map.js';
import * as geom from './aogeom.js';
import { snapshot, toCoT, toCoTEvents, toCoTFile, toGeoJSON, toKML, meshPayload } from './export.js';
import { SimSource } from './sim.js';
import { SerialSource } from './serial.js';

const params = new URLSearchParams(location.search);
const source = params.get('src') === 'serial' ? new SerialSource() : new SimSource();
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const setHtml = (el, html) => { if (el._h !== html) { el.innerHTML = html; el._h = html; } };
const p4 = (n) => String(n).padStart(4, '0');

const st = {
  units: new Map(),
  sel: null,
  expanded: null,          // unit row showing full telemetry (one at a time)
  layers: { cov: true, links: true, sat: true },
  cond: { starlinkOff: source.sim, gpsJam: false, jammer: false, stealth: false },   // simulated scenario switches
  ao: [],                  // area of operations polygon [{x, y}], local metres
  cell: CV.defaultCell,    // coverage cell size [m]
  grid: aoGrid([], CV.defaultCell),
  base: null,              // coverage baseline { pct, cls, manual } for the current AO and cell size
  aoDraw: null,            // SET AO tool: { pts, hover }
  aoEdit: null,            // EDIT AO tool: { pts, orig, sel, undo, redo, drag, invalid }
  deploy: null,            // { unitId, hover, pt, cov, route, armed }
  orders: new Map(),       // unitId -> { unitId, x, y, seq, acked, state }
  stations: new Map(),     // unitId -> { x, y } where the unit stood before its current / last order
  suggested: new Map(),    // unitId -> { x, y, from } target proposed from outside (SAPIENT task), taken up in deploy
  arrived: new Set(),      // units that completed their last order (their next order starts a new "previous station")
  cmds: new Map(),         // seq -> { seq, unitId, kind, state, rtt }
  log: [],
  seq: 0,
  t0: Date.now(),
  lastMsg: 0,              // time of the last message from the source (heartbeat)
  night: false,            // low-luminance display
  alarmsOpen: false,       // alarm list expanded beyond UI.alarmRows
  tone: false,             // tone on a new red alarm
  tilesLocal: null,        // manifest of the local tile cache, if one is in use
};
let derived = { list: [], links: [], cov: null, paths: [], silent: true, plan: null };
// The jammer is part of the simulated scenario and independent of GPS jamming.
const env = () => ({ jammers: st.cond.jammer ? JAMMERS : [] });
let cursorPx = null, started = false;
const map = createMap($('map'), {
  onView: () => { if (started) { renderCursor(); renderUnitMenu(); } },
  // Double-click zooms, except while placing things and on the AO outline (which opens EDIT AO).
  canDblZoom: (px, py) => !st.deploy && !st.aoDraw && !(st.aoEdit ? aoEditHit(px, py) : nearAoOutline(px, py)),
  claimPointer: (e) => aoEditPointerDown(e),
});

// ---------- store ----------
function onMsg(m) {
  st.lastMsg = Date.now();
  if (m.typ === 'TELEMETRY') {
    let u = st.units.get(m.src);
    if (!u) { u = { id: m.src, rx: 0, seqs: [], status: 'NEW', reasons: [], reason: '', recoveredAt: 0 }; st.units.set(m.src, u); }
    const p = toLocal(m.lat, m.lon);
    Object.assign(u, {
      role: ROLES[m.role] ? m.role : 'RELAY', x: p.x, y: p.y, alt: m.alt, spd: m.spd, hdg: m.hdg, imu: m.imu,
      batt: m.batt, rssi: m.rssi, lqi: m.lqi, mode: m.mode, band: m.band, rtt: m.rtt,
      via: m.via || [], fix: m.fix || 'GPS', epe: m.epe || 0, lastSeen: Date.now(),
    });
    // Steady readouts: smoothed radio values, and a displayed position that only moves with the unit.
    const ema = (old, v) => (v == null ? null : old == null ? v : old * 0.8 + v * 0.2);
    u.rttS = ema(u.rttS, m.rtt); u.rssiS = ema(u.rssiS, m.rssi); u.lqiS = ema(u.lqiS, m.lqi);
    if (u.gx == null || Math.hypot(u.gx - p.x, u.gy - p.y) > 10) { u.gx = p.x; u.gy = p.y; }
    u.rx++;
    u.seqs.push(m.seq);
    if (u.seqs.length > UI.lossWindow) u.seqs.shift();
    schedule();
  } else if (m.typ === 'TX') {
    const c = setCmd(m.seq, 'SENT');
    const o = c && st.orders.get(c.unitId);
    if (o && o.seq === c.seq) o.base = 'SENT';
  } else if (m.typ === 'ACK') {
    const c = setCmd(m.seq, 'DELIVERED', m.rtt);
    const o = c && st.orders.get(c.unitId);
    if (!o) return;
    // An abort only removes the order it was sent for, not one issued since.
    if (c.kind === 'ABORT') { if (o.seq === c.ref) { st.orders.delete(c.unitId); log('NET', `${c.unitId} ORDER ABORTED`); } } else if (o.seq === c.seq) { o.acked = true; o.base = 'EN ROUTE'; }
  } else if (m.typ === 'NACK') {
    const c = setCmd(m.seq, 'NOT DELIVERED');
    if (!c) return;
    const o = st.orders.get(c.unitId);
    if (c.kind === 'ABORT') { if (o && o.seq === c.ref) o.base = o.acked ? 'EN ROUTE' : 'SENT'; } else if (o && o.seq === c.seq) st.orders.delete(c.unitId);
    raiseEvent(`nack:${c.seq}`, 'bad', `${c.unitId} ${c.kind === 'ABORT' ? 'ABORT' : 'ORDER'} #${p4(c.seq)} NOT DELIVERED`, { unit: c.unitId });
  }
}

function setCmd(seq, state, rtt) {
  const c = st.cmds.get(seq);
  if (!c) return null;
  c.state = state; if (rtt != null) c.rtt = rtt;
  renderLog(); schedule();
  return c;
}

function log(kind, text, cls = '', cmd = null) {
  st.log.unshift({ t: new Date(), kind, text, cls, cmd });
  if (st.log.length > 300) st.log.pop();
  renderLog();
}

const natural = (a, b) => ROLE_ORDER.indexOf(a.role) - ROLE_ORDER.indexOf(b.role) || a.id.localeCompare(b.id, 'en', { numeric: true });

function derive() {
  const now = Date.now(), e = env();
  // No message at all for a while: the picture is not current. That is one fault (the source),
  // not ten lost units, so units are shown as STALE and nothing is rated.
  const silent = !st.lastMsg || now - st.lastMsg > UI.staleMs;
  const list = [...st.units.values()].sort(natural);
  for (const u of list) {
    const thr = st.cond.stealth && u.role !== 'UAV' ? UI.staleStealthMs : UI.staleMs;
    u.age = now - u.lastSeen;
    u.lost = !silent && u.age > thr;
    u.up = !silent && !u.lost;
    const span = u.seqs.length > 1 ? u.seqs[u.seqs.length - 1] - u.seqs[0] + 1 : 0;
    u.loss = span > 0 ? Math.max(0, (1 - u.seqs.length / span) * 100) : 0;
  }
  for (const u of list) {
    // Root cause: the lost relay nearest the ground station on this unit's last known path.
    u.cause = u.lost ? u.via.find((id) => id !== u.id && st.units.get(id)?.lost) || null : null;
    const reasons = [];
    if (u.up) {
      if (u.batt != null && u.batt < UI.lowBatt) reasons.push('LOW BATT');
      // The marginal hop nearest the ground station is the one to fix; everything behind it shares it.
      u.weakHop = null;
      for (let i = 1; i < u.via.length && !u.weakHop; i++) {
        const a = st.units.get(u.via[i - 1]), b = st.units.get(u.via[i]);
        if (a && b && linkBetween(a, b, e).margin < R.goodMargin) u.weakHop = `${a.id}>${b.id}`;
      }
      if (u.weakHop) reasons.push('MARGINAL LINK');
      if (u.loss > UI.highLoss && u.seqs.length >= 20) reasons.push('HIGH LOSS');
      // No flicker: a caution shows once it has lasted tagOnMs and goes once it has been absent tagOffMs.
      u.rs = u.rs || new Map();
      for (const r of reasons) { const t = u.rs.get(r) || { on: now, shown: false }; t.last = now; if (now - t.on >= UI.tagOnMs || r === 'LOW BATT') t.shown = true; u.rs.set(r, t); }
      for (const [r, t] of u.rs) if (now - t.last > (t.shown ? UI.tagOffMs : 0)) u.rs.delete(r);
      reasons.length = 0;
      for (const [r, t] of u.rs) if (t.shown) reasons.push(r);
      if (!reasons.includes('MARGINAL LINK')) u.weakHop = null; else u.weakHop = u.weakHop || u.lastWeakHop;
      if (u.weakHop) u.lastWeakHop = u.weakHop;
    }
    const status = silent ? 'STALE' : u.lost ? 'LOST' : reasons.length ? 'DEGRADED' : 'OK';
    const key = reasons.join(' / '), was = u.status;
    // Every status change is logged, from the first message on.
    if (status === 'LOST' && was !== 'LOST') log('NET', `${u.id} LOST${u.cause ? ` (DOWNSTREAM OF ${u.cause})` : ''}`, 'bad');
    else if (status === 'DEGRADED' && (was !== 'DEGRADED' || key !== u.reasons.join(' / '))) log('NET', `${u.id} ${key}`, 'warn');
    else if (status === 'OK' && (was === 'LOST' || was === 'DEGRADED')) { log('NET', `${u.id} RESTORED`, 'recover'); u.recoveredAt = now; }
    u.status = status; u.reasons = reasons;
    u.reason = status === 'LOST' ? 'LOST' : reasons.length > 1 ? `${reasons[0]} +${reasons.length - 1}` : reasons[0] || '';
  }
  const paths = [];
  for (const u of list) {
    if (!u.up || u.via.length < 2) continue;
    if (u.role === 'UAV' || u.id === st.sel) paths.push({ ids: u.via, sel: u.id === st.sel });
  }
  paths.sort((a, b) => a.sel - b.sel);
  for (const o of [...st.orders.values()]) {
    const u = st.units.get(o.unitId); if (!u) continue;
    // Any order (queued, sent, en route or being aborted) to a unit we can no longer hear is
    // unconfirmed until the unit reports again or the operator clears it.
    o.state = u.status === 'LOST' ? 'UNCONFIRMED' : o.base;
    if (o.acked && u.up && Math.hypot(u.x - o.x, u.y - o.y) < (u.role === 'UAV' ? 450 : 60)) {
      st.orders.delete(o.unitId);
      const home = st.stations.get(u.id);
      if (home && Math.hypot(home.x - o.x, home.y - o.y) < 60) st.stations.delete(u.id); else st.arrived.add(u.id);
      log('NET', `${u.id} ON STATION ${gridRef(o.x, o.y)}`);
    }
  }
  const cov = silent || !list.length || !st.grid.n ? null : coverage(list, st.grid, e);
  // Baseline = what the AO should have with every known unit up and no jamming. It is never taken
  // from a degraded picture; only SET BASELINE replaces it with the current one.
  // It is recomputed on every pass (the roster may still be filling, units get redeployed), unless
  // the operator has frozen a baseline; that one ends when coverage is back at the model's level.
  if (cov) {
    const h = healthyCoverage(list, st.grid);
    if (st.base && st.base.manual && cov.pct >= h.pct) { st.base = null; log('SYS', 'COVERAGE RECOVERED — BASELINE BACK TO THE MODEL'); }
    if (!st.base || !st.base.manual) st.base = { pct: h.pct, cls: h.cls, manual: false };
    cov.lostCells = lostCells(cov, st.base.cls);
  }
  derived = { list, links: silent ? [] : meshLinks(list, e), cov, paths, silent, plan: null };
  // With orders in flight, also rate the picture as it will be once they are carried out.
  if (cov && [...st.orders.values()].some((o) => o.state !== 'UNCONFIRMED')) derived.plan = coverage(plannedList(), st.grid, e);
  evalAlarms(now);
  // "Known" = the operator has acknowledged every alarm behind this unit's current condition.
  for (const u of list) {
    u.known = u.status === 'LOST' ? !!alarms.get(`lost:${u.cause || u.id}`)?.acked
      : u.status === 'DEGRADED' && u.reasons.every((r) => alarms.get(r === 'MARGINAL LINK' ? `mlink:${u.weakHop}` : `deg:${u.id}:${r}`)?.acked);
  }
  if (st.deploy) previewCoverage();
}

// ---------- alarms ----------
// Conditions raise an alarm that stays until it has both cleared and been acknowledged.
// Unacknowledged = filled marker and bold; acknowledged = hollow marker; cleared = dimmed until acked.
const alarms = new Map();      // key -> { key, sev:'bad'|'warn', text, since, acked, active, n, logged }
const pendingAlarm = new Map(); // key -> first time the condition was seen (on-delay)

function evalAlarms(now) {
  const want = new Map();
  const add = (key, sev, text, opt = {}) => want.set(key, { sev, text, ...opt });
  const l = derived.list, hops = new Map();
  if (derived.silent && st.lastMsg) add('src', 'bad', 'DATA SOURCE SILENT — PICTURE IS NOT CURRENT', { logged: true });
  for (const u of l) {
    if (u.status === 'LOST' && !u.cause) {   // consequential losses are folded into their root cause
      const kids = l.filter((k) => k.status === 'LOST' && k.cause === u.id).map((k) => k.id);
      add(`lost:${u.id}`, 'bad', kids.length ? `${u.id} LOST — ${kids.length} DOWNSTREAM CUT OFF (${kids.join(', ')})` : `${u.id} LOST`, { target: { unit: u.id } });
    }
    if (u.status === 'DEGRADED') for (const r of u.reasons) {
      if (r === 'MARGINAL LINK') { if (!u.weakHop) continue; if (!hops.has(u.weakHop)) hops.set(u.weakHop, []); hops.get(u.weakHop).push(u.id); }
      else add(`deg:${u.id}:${r}`, 'warn', `${u.id} ${r}`, { target: { unit: u.id } });   // already debounced by the tag delay
    }
  }
  // One alarm per marginal hop, naming every unit that depends on it (like LOST and its root cause).
  for (const [key, ids] of hops) {
    const [from, to] = key.split('>');
    add(`mlink:${key}`, 'warn', ids.length === 1 && ids[0] === to ? `${to} MARGINAL LINK (TO ${from})` : `LINK ${from}\u2013${to} MARGINAL \u2014 ${ids.length} BEHIND IT (${ids.join(', ')})`, { target: { unit: to } });
  }
  for (const o of st.orders.values()) if (o.state === 'UNCONFIRMED') add(`ord:${o.unitId}`, 'warn', `${o.unitId} ORDER UNCONFIRMED — UNIT LOST`, { logged: true, target: { unit: o.unitId } });
  if (st.cond.jammer) {
    const hit = l.filter((u) => u.up && jamLoss(u.x, u.y, env()) >= CV.jamDegrade).map((u) => u.id);
    add('jam', 'bad', `RF JAMMING ACTIVE — ${JAMMERS.map((j) => j.id).join(', ')}${hit.length ? `, AFFECTS ${hit.join(', ')}` : ', NO UNIT IN REACH'}`, { target: { pt: JAMMERS[0] } });
  }
  if (st.cond.gpsJam) add('gps', 'warn', 'GPS JAMMED — UAV POSITIONS ESTIMATED');
  if (feed.on && feed.state && feed.state !== 'up') add('feed', 'warn', FEED_MSG[feed.state][0]);
  if (sap.on && sap.state && !['UP', 'CONNECTING', 'IDLE'].includes(sap.state)) add('sap', 'warn', `SAPIENT OUTPUT ${sap.state}${sap.info && sap.info.error ? ` \u2014 ${String(sap.info.error).toUpperCase()}` : ''}`);
  const c = derived.cov;
  if (c && st.base) {
    const drop = st.base.pct - c.pct;
    if (drop >= UI.covDropWarn || (alarms.get('cov')?.active && drop >= UI.covDropClear)) add('cov', drop >= UI.covDropBad ? 'bad' : 'warn', `PRED COVERAGE DOWN ${drop} PTS (${st.base.pct}% → ${c.pct}%)`, { logged: true, target: { ao: true } });
  }
  for (const a of [...alarms.values()]) {
    if (!a.active || want.has(a.key)) continue;
    const unit = /^(deg|lost|ord):([^:]+)/.exec(a.key) || (a.key.startsWith('mlink:') ? ['', 'deg', a.key.split('>')[1]] : null);
    // While the source is silent nothing is known to have cleared: hold unit and coverage alarms as they are.
    if (derived.silent && (unit || a.key === 'cov')) want.set(a.key, { sev: a.sev, text: a.text });
    // A caution on a unit that has since been lost is superseded by the LOST alarm, not "cleared".
    // Likewise a LOST alarm for a unit that turns out to be cut off behind a lost relay: it is
    // still lost, now counted under the relay's alarm.
    else if (unit && unit[1] !== 'ord' && st.units.get(unit[2])?.status === 'LOST') alarms.delete(a.key);
  }
  for (const [key, w] of want) {
    let a = alarms.get(key);
    if (!a || !a.active) {
      if (w.delay) {
        if (!pendingAlarm.has(key)) pendingAlarm.set(key, now);
        if (now - pendingAlarm.get(key) < w.delay) continue;
      }
      if (!a) { a = { key, n: 0 }; alarms.set(key, a); }
      Object.assign(a, { sev: w.sev, text: w.text, since: now, acked: false, active: true, logged: !!w.logged, target: w.target || null });
      a.n++;
      if (w.sev === 'bad') beep();
      if (w.logged) log('ALM', w.text, w.sev);
    } else {
      if (w.sev === 'bad' && a.sev !== 'bad') { a.acked = false; beep(); }   // escalation needs a fresh look
      a.sev = w.sev; a.text = w.text; a.target = w.target || a.target;
    }
  }
  for (const key of pendingAlarm.keys()) if (!want.has(key)) pendingAlarm.delete(key);
  for (const a of [...alarms.values()]) {
    if (!a.active || want.has(a.key)) continue;
    a.active = false;
    if (a.logged) log('ALM', `CLEARED: ${a.text}`, 'recover');
    if (a.acked) alarms.delete(a.key);
  }
}
// One-off events (no condition to clear): shown until acknowledged.
function raiseEvent(key, sev, text, target = null) {
  alarms.set(key, { key, sev, text, since: Date.now(), acked: false, active: false, event: true, n: 1, target });
  schedule();
}
// Unacknowledged first, then red above yellow, newest first.
const sortedAlarms = () => [...alarms.values()].sort((a, b) => a.acked - b.acked || (a.sev === 'bad' ? 0 : 1) - (b.sev === 'bad' ? 0 : 1) || b.since - a.since);
function ack(key) {
  const a = alarms.get(key); if (!a || a.acked) return;
  a.acked = true;
  log('ALM', `ACK: ${a.text}`);
  if (!a.active) alarms.delete(key);
}
function ackTop() { const a = sortedAlarms().find((x) => !x.acked); if (a) { ack(a.key); refresh(); } }
// Only alarms the operator can see are acknowledged in bulk.
// Collapsed, the panel shows only unacknowledged alarms (up to UI.alarmRows); once all are
// acknowledged it folds to its header and gives the space back to the unit list.
const shownAlarms = () => { const l = sortedAlarms(); return st.alarmsOpen ? l : l.filter((a) => !a.acked).slice(0, UI.alarmRows); };
function ackAll() { for (const a of shownAlarms()) ack(a.key); refresh(); }

// Optional tone for a new red alarm (off unless switched on; the switch is the user gesture audio needs).
let audio = null;
function setTone(on) {
  st.tone = on;
  if (on && !audio) try { audio = new AudioContext(); } catch { st.tone = false; }
  if (st.tone) beep();
}
function beep() {
  if (!st.tone || !audio) return;
  for (const t of [0, 0.22]) {
    const o = audio.createOscillator(), g = audio.createGain();
    o.frequency.value = 880; g.gain.value = 0.08;
    o.connect(g).connect(audio.destination); o.start(audio.currentTime + t); o.stop(audio.currentTime + t + 0.14);
  }
}

function renderAlarms() {
  const list = sortedAlarms(), unack = list.filter((a) => !a.acked);
  const shown = shownAlarms(), hidden = list.length - shown.length;
  const top = unack.some((a) => a.sev === 'bad') ? 'bad' : 'warn';
  const canAck = shown.some((a) => !a.acked);
  setHtml($('alarmHead'), (!list.length ? '<span>ALARMS <b>NONE</b></span>'
    : `<span>ALARMS <b class="${unack.length ? top : ''}">${unack.length ? `${unack.length} UNACK` : 'ALL ACKED'}</b> / ${list.length}</span>`) +
    `<button type="button" data-tone aria-pressed="${st.tone}" title="Sound a tone when a new red alarm is raised">TONE</button>` +
    (canAck ? `<button type="button" data-ackall title="Acknowledge the alarms shown (Shift+K)">ACK ${hidden ? 'SHOWN' : 'ALL'} <kbd>⇧K</kbd></button>` : ''));
  const first = unack[0];
  setHtml($('alarmList'), shown.map((a) => `<li class="${a.sev} ${a.acked ? 'ack' : 'unack'}${a.active || a.event ? '' : ' cleared'}${a.target ? ' go' : ''}" data-key="${esc(a.key)}"${a.target ? ' title="Click to show on the map"' : ''}>
    <i class="mk"></i><span class="t">${hms(new Date(a.since))}</span>
    <span class="tx">${esc(a.text)}${a.n > 1 ? ` ×${a.n}` : ''}${a.active || a.event ? '' : ' — CLEARED'}</span>
    ${a.acked ? '<span></span>' : `<button type="button" data-ack="${esc(a.key)}" title="Acknowledge">ACK${a === first ? ' <kbd>K</kbd>' : ''}</button>`}</li>`).join('') +
    (hidden || st.alarmsOpen ? `<li class="more"><button type="button" data-more>${st.alarmsOpen ? 'SHOW UNACKNOWLEDGED ONLY' : `+${hidden} MORE (${unack.length - shown.length} UNACK, ${list.length - unack.length} ACKED)`}</button></li>` : ''));
}
// Show what an alarm is about: select and centre the unit, the jammer, or the whole AO.
function gotoAlarm(key) {
  const t = alarms.get(key)?.target; if (!t) return;
  if (t.unit && st.units.has(t.unit)) { const u = st.units.get(t.unit); st.sel = st.expanded = u.id; map.centerOn(u.x, u.y); refresh(); rowEls.get(u.id)?.scrollIntoView({ block: 'nearest' }); }
  else if (t.pt) map.centerOn(t.pt.x, t.pt.y);
  else if (t.ao) map.fit();
}
$('alarms').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) { const li = e.target.closest('li[data-key]'); if (li) gotoAlarm(li.dataset.key); return; }
  const idx = [...$('alarmList').querySelectorAll('[data-ack]')].indexOf(b);
  if (b.dataset.ack) ack(b.dataset.ack);
  else if (b.dataset.more != null) st.alarmsOpen = !st.alarmsOpen;
  else if (b.dataset.tone != null) setTone(!st.tone);
  else ackAll();
  refresh();
  // The list was rebuilt: put keyboard focus on the control that took the old one's place.
  const next = b.dataset.ack ? $('alarmList').querySelectorAll('[data-ack]') : [];
  (next[Math.min(Math.max(idx, 0), next.length - 1)] || $('alarmHead').querySelector(b.dataset.tone != null ? '[data-tone]' : b.dataset.more != null ? '[data-more]' : '[data-ackall]') || $('alarmList').querySelector('[data-more]') || rowEls.values().next().value || $('btnDeploy')).focus();
});

// ---------- rendering ----------
let pending = false;
function schedule() { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; refresh(); }); } }

function refresh() {
  derive();
  renderTop(); renderAlarms(); renderUnits(); renderCov(); renderDeploy(); drawMap(); renderUnitMenu();
  // Source silent: one unmistakable marker on the map instead of ten caution tags.
  const stale = derived.silent && st.lastMsg > 0;
  $('mapwrap').classList.toggle('stale', stale);
  $('staleBanner').hidden = !stale;
  if (stale) $('staleBanner').textContent = `PICTURE NOT CURRENT SINCE ${hms(new Date(st.lastMsg))}`;
}

let mapDrawQueued = false;
function queueMapDraw() { if (!mapDrawQueued) { mapDrawQueued = true; requestAnimationFrame(() => { mapDrawQueued = false; drawMap(); }); } }
// Moving units are drawn where they are now, not where they last reported: the last position
// carried forward along heading and speed (at most 1.5 s), so symbols glide instead of hopping.
function liveUnits() {
  const now = Date.now();
  let moving = false;
  const list = derived.list.map((u) => {
    if (!u.up || !(u.spd > 1)) return u;
    moving = true;
    const dt = Math.min(1.5, (now - u.lastSeen) / 1000), h = (u.hdg * Math.PI) / 180;
    return { ...u, x: u.x + Math.sin(h) * u.spd * dt, y: u.y + Math.cos(h) * u.spd * dt };
  });
  return { list, moving, byId: moving ? new Map(list.map((u) => [u.id, u])) : st.units };
}
let animTimer = null;
function drawMap() {
  const live = liveUnits();
  if (live.moving && !animTimer) animTimer = setInterval(drawMap, 1000 / UI.animFps);
  if (!live.moving && animTimer) { clearInterval(animTimer); animTimer = null; }
  map.render({
    units: live.list, byId: live.byId, links: derived.links, paths: derived.paths, cov: derived.cov,
    selId: st.sel, layers: st.layers, meshPrimary: st.cond.starlinkOff || !source.sim,
    orders: [...st.orders.values()], deploy: st.deploy, ao: st.ao, aoDraw: st.aoDraw, aoEdit: st.aoEdit, env: env(), night: st.night,
    baseCls: st.base && st.base.cls, hover: cursorPx,
  });
}

const z2 = (n) => String(n).padStart(2, '0');
const hms = (d) => `${z2(d.getUTCHours())}:${z2(d.getUTCMinutes())}:${z2(d.getUTCSeconds())}Z`;
const MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
// Date-time group, e.g. 281917ZNOV26 (day, hour, minute, Zulu, month, year).
const dtg = (d) => `${z2(d.getUTCDate())}${z2(d.getUTCHours())}${z2(d.getUTCMinutes())}Z${MON[d.getUTCMonth()]}${z2(d.getUTCFullYear() % 100)}`;
const day = (d) => `${z2(d.getUTCDate())} ${MON[d.getUTCMonth()]} ${z2(d.getUTCFullYear() % 100)}`;
const secs = (ms) => (ms < 99500 ? `${(ms / 1000).toFixed(ms < 9950 ? 1 : 0)}s` : `${Math.round(ms / 60000)}min`);

// A value that just went from bad back to good shows green for a few seconds, then fades to white.
const RECOVER_MS = 6000;
const recovering = (t, now) => (t && now - t < RECOVER_MS ? ` class="recover" style="animation-delay:-${((now - t) / 1000).toFixed(1)}s"` : '');

function renderTop() {
  const now = Date.now(), l = derived.list, up = l.filter((u) => u.up).length;
  // Source heartbeat: how old the newest message is.
  const age = now - st.lastMsg;
  $('hb').innerHTML = !st.lastMsg ? `SOURCE <b class="${source.sim ? '' : 'warn'}">${source.sim ? 'WAITING' : 'NOT CONNECTED'}</b>`
    : age > UI.staleMs ? `SOURCE <b class="bad">SILENT ${secs(age)}</b>`
    : age > UI.hbWarnMs ? `SOURCE <b class="warn">LAST DATA ${secs(age)} AGO</b>` : 'SOURCE <b>LIVE</b>';
  // Counters are neutral in the normal state; colour only when something is wrong and unacknowledged.
  const al = sortedAlarms(), unack = al.filter((a) => !a.acked);
  let h = derived.silent ? '<span>UNITS <b>NO DATA</b></span>' : `<span>UNITS <b class="${up < l.length ? 'bad' : ''}">${up}/${l.length} ONLINE</b></span>`;
  if (al.length) h += `<span>ALARMS <b class="${unack.length ? (unack.some((a) => a.sev === 'bad') ? 'bad' : 'warn') : ''}">${unack.length ? `${unack.length} UNACK` : `${al.length} ACKED`}</b></span>`;
  if (source.sim) h += `<span>UAV LINK <b>${st.cond.starlinkOff ? 'MESH' : 'STARLINK (MESH STANDBY)'}</b></span>`;
  if (st.cond.stealth) h += '<span>BEACONS <b>OFF</b></span>';
  // The live feed is only mentioned while it is switched on.
  if (sap.on) h += `<span>SAPIENT <b class="${sap.state && !['UP', 'CONNECTING', 'IDLE'].includes(sap.state) ? 'warn' : ''}">${sapLabel(sap.state, sap.info)}</b></span>`;
  if (feed.on) h += `<span>FEED <b class="${feed.state && feed.state !== 'up' ? 'warn' : ''}">${!feed.state ? '\u2026' : feed.state === 'up' ? 'UP' : feed.state === 'unreachable' ? 'NO BRIDGE' : 'ERROR'}</b></span>`;
  setHtml($('net'), h);
  const d = new Date();
  setHtml($('utc'), `${dtg(d)}<span>:${z2(d.getUTCSeconds())}</span>`);
}

// Unit rows are persistent elements (so keyboard focus survives the 2 Hz refresh); only their content changes.
const rowEls = new Map();
function renderUnits() {
  const now = Date.now(), l = derived.list, ul = $('units');
  setHtml($('unitsHead'), `<span>UNITS <b>${l.length}</b></span>`);
  if (!l.length) {
    if (!ul.querySelector('.empty')) { ul.innerHTML = `<li class="empty">${source.sim ? 'WAITING FOR DATA' : 'NO UNITS. CONNECT THE GROUND STATION (CONNECT, TOP LEFT).'}</li>`; rowEls.clear(); }
    return;
  }
  ul.querySelector('.empty')?.remove();
  const f = (k, v) => `<span><i>${k}</i>${v}</span>`;
  let prev = null;
  for (const u of l) {
    let li = rowEls.get(u.id);
    if (!li) {
      li = document.createElement('li'); li.tabIndex = 0; li.dataset.id = u.id;
      li.innerHTML = '<div class="body"></div><div class="ord"></div>';
      rowEls.set(u.id, li);
    }
    if (li.previousElementSibling !== prev || li.parentNode !== ul) { if (prev) prev.after(li); else ul.prepend(li); }
    prev = li;
    const open = u.id === st.expanded;
    const cls = `${u.status}${u.known ? ' known' : ''}${u.id === st.sel ? ' sel' : ''}${open ? ' open' : ''}`;
    if (li.className !== cls) li.className = cls;
    li.setAttribute('aria-expanded', String(open));
    const local = u.via.length < 2 && u.role === 'GS';
    const battCls = u.batt != null && u.batt < UI.lowBatt ? (u.batt < UI.critBatt ? 'bad' : 'warn') : '';
    const batt = u.batt == null ? 'EXT' : `<b class="${battCls}">${u.batt}%</b>`;
    // Data age appears once the last report is older than expected.
    const ageThr = st.cond.stealth && u.role !== 'UAV' ? UI.ageWarnStealthMs : UI.ageWarnMs;
    const age = u.age > ageThr ? `<b class="age ${u.status === 'LOST' ? 'bad' : 'warn'}">AGE ${secs(u.age)}</b>` : '';
    // Issue tag: filled while the alarm is new, outlined once it has been acknowledged.
    const tag = u.status === 'LOST' ? `<span class="st bad"><em>LOST${u.cause ? ` VIA ${esc(u.cause)}` : ''}</em>${age}</span>`
      : u.status === 'STALE' ? `<span class="st dim">NO DATA ${secs(u.age)}</span>`
      : u.status === 'DEGRADED' ? `<span class="st warn"><em>${u.reason}</em>${age}</span>`
      : now - u.recoveredAt < RECOVER_MS ? `<span class="st"><b${recovering(u.recoveredAt, now)}>RESTORED</b></span>` : `<span class="st">${age}</span>`;
    const more = !open ? '' : `<div class="kv">${f('RSSI', local ? 'LOCAL' : `${Math.round(u.rssiS)} dBm`)}${f('LQI', local ? '--' : Math.round(u.lqiS / 5) * 5)}${f('LOSS', `<b class="${u.loss > UI.highLoss ? 'warn' : ''}">${Math.round(u.loss)}%</b>`)}</div>
      <div class="kv">${f('RX', u.rx)}${f('HOPS', Math.max(0, u.via.length - 1))}${f('SEEN', `<b class="${u.status === 'LOST' ? 'bad' : ''}">${secs(u.age)}</b>`)}</div>
      <div class="kv">${f('MODE', esc(u.mode))}${f('BAND', esc(u.band))}${f('ALT', `${u.alt > 50 ? Math.round(u.alt / 10) * 10 : u.alt} m AGL`)}</div>
      <div class="kv">${f('IMU', esc(u.imu))}${f('FIX', u.fix === 'MESH' ? `<b class="warn">MESH ±${u.epe}m</b>` : 'GPS')}${f('VIA', u.via.length > 1 ? esc(u.via[u.via.length - 2]) : '--')}</div>`;
    const o = st.orders.get(u.id);
    const mid = !o ? `<span class="ty">${ROLES[u.role].label}</span>`
      : `<span class="ty ordtxt${o.state === 'UNCONFIRMED' ? ' warn' : ''}" title="Order">→ ${gridRef(o.x, o.y).slice(3)} ${o.state === 'EN ROUTE' ? `ETA ${eta(u, o)}` : o.state}</span>`;
    setHtml(li.firstChild, `<div class="l1"><span class="cs">${esc(u.id)}</span>${mid}${tag}</div>
      <div class="l2">${f('BATT', batt)}${f('RTT', local ? '--' : `${Math.round(u.rttS / 10) * 10}ms`)}<span class="gr">${gridRef(u.gx, u.gy)}${u.fix === 'MESH' ? ' EST' : ''}</span></div>${more}`);
    // Actions for the unit's order live in the expanded row (and in the menu on the map), so a
    // row does not change height when an order comes or goes.
    setHtml(li.lastChild, open && ROLES[u.role].deployable ? unitActions(u) : '');
  }
}

// Time to go for an order, from the unit's reported speed.
function eta(u, o) {
  if (!(u.spd > 1)) return '--:--';
  const s = Math.round(Math.hypot(u.x - o.x, u.y - o.y) / u.spd);
  return `${Math.floor(s / 60)}:${z2(s % 60)}`;
}
// What can be done with a unit right now, as buttons (unit row and map menu share them).
function unitActions(u) {
  const o = st.orders.get(u.id), home = st.stations.get(u.id);
  const away = home && Math.hypot(home.x - (o ? o.x : u.x), home.y - (o ? o.y : u.y)) > 60;
  const ret = away ? '<button type="button" data-return title="Send the unit back to where it stood before its last order">RETURN</button>' : '';
  if (o && o.state === 'UNCONFIRMED') return '<button type="button" data-clear title="Unit lost: it may or may not be executing this order. Remove it from the display.">CLEAR ORDER</button>';
  if (o && o.state === 'ABORTING') return '<span class="dim">ABORTING\u2026</span>';
  if (o) return `<button type="button" data-abort title="Tell the unit to drop this order (X)">ABORT <kbd>X</kbd></button><button type="button" data-retarget title="Give the unit a new target (R)">RE-TARGET <kbd>R</kbd></button>${ret}`;
  return `<button type="button" data-retarget title="Send this unit somewhere (R)">DEPLOY <kbd>R</kbd></button>${ret}`;
}
function unitAction(id, el) {
  if (el.closest('[data-abort]')) abortOrder(id);
  else if (el.closest('[data-clear]')) clearOrder(id);
  else if (el.closest('[data-return]')) returnToStation(id);
  else if (el.closest('[data-retarget]')) startDeploy(null, id);
  else return false;
  return true;
}
// Small action menu next to the selected unit on the map.
function renderUnitMenu() {
  const m = $('unitMenu'), u = st.units.get(st.sel);
  const show = u && ROLES[u.role].deployable && !st.deploy && !st.aoDraw && !st.aoEdit && u.status !== 'STALE';
  m.hidden = !show;
  if (!show) return;
  setHtml(m, unitActions(u));
  const p = map.toScreen(u.x, u.y), w = m.offsetWidth, h = m.offsetHeight, box = $('mapwrap');
  m.style.left = `${Math.round(Math.max(44, Math.min(box.clientWidth - w - 8, p.x - w / 2)))}px`;
  m.style.top = `${Math.round(p.y + 30 + h > box.clientHeight - 30 ? p.y - 30 - h : p.y + 30)}px`;
}
$('unitMenu').addEventListener('click', (e) => { const id = st.sel; if (unitAction(id, e.target)) { refresh(); (st.deploy ? $('dpMgrs') : $('unitMenu').querySelector('button') || $('map')).focus?.(); } });

// Predicted coverage readout for the AO. Numbers are neutral; colour only when coverage fell below the accepted level.
function renderCov() {
  const c = derived.cov;
  let h;
  if (!st.ao.length) h = '<span><i>PRED COV</i><b>AO NOT SET</b></span><span class="dim">DRAW ONE WITH SET AO (A)</span>';
  else if (!c) h = `<span><i>PRED COV</i><b>NO DATA</b></span><span class="dim">${st.grid.n} CELLS NOT RATED</span>`;
  // Counts are cells of the AO.
  else {
    const drop = st.base ? st.base.pct - c.pct : 0, a = alarms.get('cov');
    const cls = a && a.active ? a.sev : '';
    // One row: the numbers only. What they mean, the totals and SET BASELINE are behind (i).
    h = `<span><i>PRED COV</i><b class="big ${cls}">${c.pct}%</b>${drop > 0 ? ` <b class="${cls}">▼${drop}</b>` : ''}</span>` +
      (c.lostCells ? `<span><i>LOST</i><b class="bad">${c.lostCells}</b></span>` : '') +
      `<span><i>NO LINK</i><b>${c.none}</b></span><span><i>MARG</i><b>${c.marginal}</b></span>` +
      (c.jammed ? `<span><i>JAM</i><b class="bad">${c.jammed}</b></span>` : '') +
      (derived.plan ? `<span title="Predicted coverage once the orders in flight are carried out"><i>PLAN</i><b>${derived.plan.pct}%</b></span>` : '');
  }
  setHtml($('covText'), h);
  // SET BASELINE is offered only when the picture differs from the accepted one.
  const differs = !!(c && st.base && (c.pct !== st.base.pct || c.lostCells));
  $('covBase').disabled = !differs;
  setHtml($('covNow'), !c ? 'NOW: not rated.' : `NOW: <b>${c.pct}%</b> of ${c.total} cells have a predicted link (${c.good} good, ${c.marginal} marginal, ${c.none} none${c.jammed ? `, ${c.jammed} jammed` : ''}). ` +
    `BASELINE: <b>${st.base.pct}%</b> (${st.base.manual ? 'set by operator' : 'model: all known units up, no jamming'})${c.lostCells ? `, <b class="bad">${c.lostCells} cells lost</b> since` : ''}.`);
  for (const b of $('covstat').querySelectorAll('[data-cell]')) b.setAttribute('aria-pressed', String(+b.dataset.cell === st.cell));
}
$('covHelpText').innerHTML = `<b>PRED COV</b> (predicted coverage) is a prediction, not a measurement: the share of cells inside the AO where a UAV at ${R.refRxAlt} m AGL should have a link.<br>
  Each cell is rated at its centre: the best relay's received level (TX power, antenna gain, path loss over distance, height advantage of balloons) minus receiver sensitivity, minus any jamming loss. That is the link margin.<br>
  <b>GOOD</b> ≥ ${CV.goodMargin} dB, no tint. <b class="warn">MARGINAL</b> ${CV.minMargin}–${CV.goodMargin} dB, yellow dots. <b class="bad">NO LINK</b> below ${CV.minMargin} dB, red hatch. <b class="bad">JAMMED</b> = jammer costs ≥ ${CV.jamDegrade} dB, cross-hatch.<br>
  Only relays that are online and reach the ground station count. Cells outside the AO are not rated. The baseline is what the AO should have with every known unit online and no jamming. Cells without a link in the baseline are hatched grey; cells that have lost their link since are hatched red, and the percentage turns yellow or red when it falls ${UI.covDropWarn} / ${UI.covDropBad} points below the baseline. It stays that way until coverage recovers or you press SET BASELINE.`;
$('covstat').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.cell) setCell(+b.dataset.cell);
  else { $('covHelp').hidden = !$('covHelp').hidden; b.setAttribute('aria-expanded', String(!$('covHelp').hidden)); }
});

$('covBase').addEventListener('click', () => setBaseline());
// The operator explicitly accepts the current picture as the new normal.
function setBaseline() {
  const c = derived.cov; if (!c) return;
  log('SYS', `COVERAGE BASELINE SET TO ${c.pct}% BY OPERATOR (WAS ${st.base.pct}%)`);
  st.base = { pct: c.pct, cls: c.cls, manual: true };
  alarms.delete('cov');
  refresh();
  $('covInfo').focus();
}

// ---------- area of operations ----------
const SECTOR_BOUNDS = { x0: 0, y0: 0, x1: S.w, y1: S.h };
function setAo(pts, { save = true, refit = true, bounds = true } = {}) {
  st.ao = pts;
  st.grid = aoGrid(pts, st.cell);
  st.base = null;
  if (save) try { localStorage.setItem('c2.ao', JSON.stringify(pts.map((p) => { const g = toGeo(p.x, p.y); return [+g.lat.toFixed(6), +g.lon.toFixed(6)]; }))); } catch { /* storage unavailable */ }
  if (bounds) map.setBounds(pts.length >= 3 ? { x0: Math.min(...pts.map((p) => p.x)), x1: Math.max(...pts.map((p) => p.x)), y0: Math.min(...pts.map((p) => p.y)), y1: Math.max(...pts.map((p) => p.y)) } : SECTOR_BOUNDS, refit);
  if (started) refresh();
}
function setCell(m) {
  st.cell = m; st.grid = aoGrid(st.ao, m); st.base = null;
  try { localStorage.setItem('c2.cell', String(m)); } catch { /* storage unavailable */ }
  refresh();
}
// Why a point cannot be added to the AO being drawn, or ''. Same rules for clicks and typed MGRS.
function aoPointProblem(p) {
  if (!p) return 'NOT A VALID MGRS REFERENCE IN THIS ZONE';
  if (!inSector(p.x, p.y)) return 'POINT IS OUTSIDE THE SECTOR';
  if (st.aoDraw.pts.some((q) => Math.hypot(q.x - p.x, q.y - p.y) < 10)) return 'SAME AS AN EXISTING POINT';
  return '';
}
// Why a polygon cannot be used as an AO, or '' if it can (rules in aogeom.js).
const aoProblem = (pts) => geom.aoProblem(pts, { inside: (p) => inSector(p.x, p.y), cells: (q) => aoGrid(q, st.cell).n });
function loadAo() {
  let pts = null;
  try {
    const c = +localStorage.getItem('c2.cell'); if (CV.cellSizes.includes(c)) st.cell = c;
    const raw = JSON.parse(localStorage.getItem('c2.ao') || 'null');
    if (Array.isArray(raw)) pts = raw.map(([lat, lon]) => toLocal(lat, lon));
  } catch { /* storage unavailable or corrupt */ }
  if (pts && pts.length && aoProblem(pts)) pts = null;
  // Nothing stored: start with the whole sector. A stored empty list means the operator cleared it.
  setAo(pts || [{ x: 0, y: 0 }, { x: S.w, y: 0 }, { x: S.w, y: S.h }, { x: 0, y: S.h }], { save: false });
}
function startAo() { leaveModes('aoDraw'); st.aoDraw = { pts: [], hover: null }; aoMsg(''); syncAoUi(); $('toolHint').focus(); drawMap(); }
function cancelAo() {
  const d = st.aoDraw; if (!d) return;
  if (d.pts.length) log('SYS', `AO DRAWING DISCARDED (${d.pts.length} POINT${d.pts.length > 1 ? 'S' : ''})`);
  st.aoDraw = null; syncAoUi(); drawMap();
}
// Leaving a tool for another never throws work away silently: a finished shape is saved,
// anything that is dropped is written to the log.
function leaveModes(next) {
  if (st.aoEdit && next !== 'aoEdit') { if (st.aoEdit.undo.length && !aoProblem(st.aoEdit.pts)) saveAoEdit(); else cancelAoEdit(); }
  if (st.aoDraw && next !== 'aoDraw') { if (st.aoDraw.pts.length >= 3 && !aoProblem(st.aoDraw.pts)) finishAo(); else cancelAo(); }
  if (st.deploy && next !== 'deploy') cancelDeploy();
}
function aoMsg(t) { $('aoMsg').textContent = t; }
function finishAo() {
  const d = st.aoDraw; if (!d) return;
  const bad = aoProblem(d.pts);
  if (bad) { aoMsg(`AO REJECTED: ${bad}`); log('SYS', `AO REJECTED — ${bad}`, 'warn'); return; }
  st.aoDraw = null; aoMsg(''); syncAoUi();
  setAo(d.pts, { refit: false });
  log('SYS', `AO SET — ${st.grid.n} CELLS OF ${st.cell} M`);
}
function clearAo() {
  st.aoDraw = null; syncAoUi();
  setAo([], { refit: true });
  log('SYS', 'AO CLEARED — COVERAGE NOT RATED');
}
function syncAoUi() {
  $('btnAo').setAttribute('aria-pressed', String(!!st.aoDraw));
  $('toolHint').hidden = !st.aoDraw;
  if (st.aoDraw || st.aoEdit) { $('legend').hidden = true; $('btnLegend').setAttribute('aria-expanded', 'false'); }
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
}
$('toolHint').tabIndex = -1;
$('aoDone').addEventListener('click', finishAo);
$('aoClear').addEventListener('click', clearAo);
$('aoMgrs').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  e.preventDefault();
  const el = e.currentTarget, p = parseMgrs(el.value);
  const bad = aoPointProblem(p);
  el.classList.toggle('err', !!bad);
  if (bad) { aoMsg(bad); return; }
  st.aoDraw.pts.push(p); el.value = ''; aoMsg(''); drawMap();
});

// ---------- EDIT AO ----------
// Vertices are dragged, inserted (midpoint handles), deleted and nudged; the whole AO can be moved
// (centre handle, or Shift+drag inside). Coverage follows live. Nothing is stored until DONE.
const HIT_VERTEX = 16, HIT_MID = 13, HIT_MOVE = 16;   // hit radii [px]; the handles are drawn smaller
const scrOf = (p) => map.toScreen(p.x, p.y);
function nearAoOutline(px, py) {
  if (st.ao.length < 3) return false;
  const s = st.ao.map(scrOf);
  return geom.distToOutline({ x: px, y: py }, s) < 9;
}
// What is under the pointer in edit mode: { type:'v'|'mid'|'move', i } or null.
function aoEditHit(px, py, shift) {
  const ed = st.aoEdit, s = ed.pts.map(scrOf), d = (p) => Math.hypot(p.x - px, p.y - py);
  let best = null, bd = HIT_VERTEX;
  s.forEach((p, i) => { if (d(p) <= bd) { bd = d(p); best = { type: 'v', i }; } });
  if (best) return best;
  bd = HIT_MID;
  geom.midpoints(s).forEach((p, i) => { if (d(p) <= bd) { bd = d(p); best = { type: 'mid', i }; } });
  if (best) return best;
  if (d(geom.centroid(s)) <= HIT_MOVE) return { type: 'move' };
  if (shift) { const w = map.toWorld(px, py); if (inPolygon(w.x, w.y, ed.pts)) return { type: 'move' }; }
  return null;
}
function startAoEdit() {
  if (st.ao.length < 3) { log('SYS', 'NO AO TO EDIT — DRAW ONE WITH SET AO', 'warn'); return; }
  leaveModes('aoEdit');
  st.aoEdit = { pts: st.ao.map((p) => ({ ...p })), orig: st.ao.map((p) => ({ ...p })), sel: null, undo: [], redo: [], drag: null, invalid: '' };
  syncAoEditUi(); aoEditMsg(''); renderAoEdit(); drawMap();
  $('aoEdit').focus();
}
function endAoEdit() { st.aoEdit = null; aoEditMsg(''); syncAoEditUi(); mapEl.style.cursor = ''; }
function cancelAoEdit() {
  const ed = st.aoEdit; if (!ed) return;
  if (ed.undo.length) log('SYS', `AO EDIT DISCARDED (${ed.undo.length} CHANGE${ed.undo.length > 1 ? 'S' : ''})`);
  endAoEdit();
  setAo(ed.orig, { save: false, refit: false });   // back to the shape before editing
  $('btnAoEdit').focus();
}
function saveAoEdit() {
  const ed = st.aoEdit; if (!ed) return;
  const bad = aoProblem(ed.pts);
  if (bad) { aoEditMsg(`CANNOT SAVE: ${bad}`); return; }
  endAoEdit();
  setAo(ed.pts, { save: true, refit: false });
  log('SYS', `AO EDITED — ${ed.pts.length} POINTS, ${(geom.polygonArea(ed.pts) / 1e6).toFixed(1)} KM², ${st.grid.n} CELLS OF ${st.cell} M`);
  $('btnAoEdit').focus();
}
function syncAoEditUi() {
  const on = !!st.aoEdit;
  $('aoEdit').hidden = !on;
  $('btnAoEdit').setAttribute('aria-pressed', String(on));
  if (st.aoDraw || st.aoEdit) { $('legend').hidden = true; $('btnLegend').setAttribute('aria-expanded', 'false'); }
}
function aoEditMsg(t) { $('aoEditMsg').textContent = t; }
// Apply a finished edit: remember the previous shape for undo, then show the new one.
function aoEditCommit(pts, { from = null, sel } = {}) {
  const ed = st.aoEdit;
  ed.undo.push(from || ed.pts); ed.redo = []; ed.confirm = false;
  if (ed.undo.length > 100) ed.undo.shift();
  aoEditShow(pts, sel);
}
// Show a (possibly unfinished or invalid) shape; coverage is recounted when it is valid.
let lastRecount = 0;
function aoEditShow(pts, sel, { throttle = false } = {}) {
  const ed = st.aoEdit;
  ed.pts = pts; if (sel !== undefined) ed.sel = sel;
  ed.invalid = aoProblem(pts);
  const now = performance.now();
  // The view must not refit under the pointer while editing, so the map bounds are left alone.
  if (!ed.invalid && (!throttle || now - lastRecount > 120)) { lastRecount = now; setAo(pts, { save: false, bounds: false }); }
  else drawMap();
  renderAoEdit();
}
function aoEditUndo(redo) {
  const ed = st.aoEdit, from = redo ? ed.redo : ed.undo, to = redo ? ed.undo : ed.redo;
  if (!from.length) return;
  to.push(ed.pts);
  aoEditMsg('');
  aoEditShow(from.pop(), null);
}
function aoEditDelete(i = st.aoEdit.sel) {
  const ed = st.aoEdit;
  if (i == null) { aoEditMsg('SELECT A POINT FIRST'); return; }
  if (ed.pts.length <= 3) { aoEditMsg('AN AO NEEDS AT LEAST 3 POINTS'); return; }
  const next = geom.removeVertex(ed.pts, i), bad = aoProblem(next);
  if (bad) { aoEditMsg(`CANNOT DELETE: ${bad}`); return; }
  aoEditMsg('');
  aoEditCommit(next, { sel: Math.min(i, next.length - 1) });
}
function aoEditNudge(dx, dy) {
  const ed = st.aoEdit, i = ed.sel, p = ed.pts[i];
  const next = geom.moveVertex(ed.pts, i, { x: p.x + dx, y: p.y + dy }), bad = aoProblem(next);
  if (bad) { aoEditMsg(`NOT MOVED: ${bad}`); return; }
  aoEditMsg('');
  aoEditCommit(next);
}
function renderAoEdit() {
  const ed = st.aoEdit; if (!ed) return;
  setHtml($('aoEditInfo'), `<b>${ed.pts.length}</b> POINTS  <b>${(geom.polygonArea(ed.pts) / 1e6).toFixed(1)}</b> KM²  <b>${ed.invalid ? '—' : st.grid.n}</b> CELLS`);
  const f = $('aoEditMgrs');
  if (document.activeElement !== f) { f.value = ed.sel == null ? '' : mgrs(ed.pts[ed.sel].x, ed.pts[ed.sel].y); f.classList.remove('err'); }
  f.disabled = ed.sel == null;
  $('aoUndo').disabled = !ed.undo.length; $('aoRedo').disabled = !ed.redo.length;
  $('aoDel').disabled = ed.sel == null || ed.pts.length <= 3;
  $('aoSave').disabled = !!ed.invalid;
  if (ed.invalid && ed.drag) aoEditMsg(`INVALID: ${ed.invalid}`);
}
// Pointer gestures on the map while editing. Returns true when a handle takes the gesture;
// otherwise the map pans as usual.
function aoEditPointerDown(e) {
  const ed = st.aoEdit; if (!ed) return false;
  const { px, py } = evPt(e), hit = aoEditHit(px, py, e.shiftKey);
  if (!hit) return false;
  const w = map.toWorld(px, py);
  let pts = ed.pts, i = hit.i;
  if (hit.type === 'mid') { pts = geom.insertVertex(ed.pts, hit.i, geom.midpoints(ed.pts)[hit.i]); i = hit.i + 1; }
  ed.drag = { type: hit.type === 'move' ? 'move' : 'v', i, from: ed.pts, base: pts, w0: w, moved: hit.type === 'mid' };
  aoEditMsg('');
  if (hit.type !== 'move') aoEditShow(pts, i); else aoEditShow(pts, ed.sel);
  mapEl.setPointerCapture(e.pointerId);
  mapEl.style.cursor = 'grabbing';
  return true;
}
function aoEditPointerMove(e) {
  const ed = st.aoEdit, d = ed && ed.drag; if (!d) return false;
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  d.moved = true;
  const pts = d.type === 'move' ? geom.translate(d.base, w.x - d.w0.x, w.y - d.w0.y) : geom.moveVertex(d.base, d.i, w);
  aoEditShow(pts, undefined, { throttle: true });
  return true;
}
function aoEditPointerUp() {
  const ed = st.aoEdit, d = ed && ed.drag; if (!d) return;
  ed.drag = null; mapEl.style.cursor = '';
  if (!d.moved) { renderAoEdit(); drawMap(); return; }            // a click: the point is just selected
  const pts = ed.pts, bad = aoProblem(pts);
  if (bad) {                                                       // snap back to the shape before the drag
    aoEditShow(d.from, d.type === 'move' ? ed.sel : d.from.length === pts.length ? d.i : null);
    aoEditMsg(`REVERTED: ${bad}`);
    return;
  }
  ed.pts = d.from;                                                 // so the undo entry is the pre-drag shape
  aoEditCommit(pts);
}
$('aoEdit').tabIndex = -1;
$('btnAoEdit').addEventListener('click', () => (st.aoEdit ? cancelAoEdit() : startAoEdit()));
$('aoUndo').addEventListener('click', () => aoEditUndo(false));
$('aoRedo').addEventListener('click', () => aoEditUndo(true));
$('aoDel').addEventListener('click', () => aoEditDelete());
$('aoSave').addEventListener('click', saveAoEdit);
$('aoCancel').addEventListener('click', cancelAoEdit);
$('aoEditMgrs').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  e.preventDefault(); e.stopPropagation();
  const ed = st.aoEdit, el = e.currentTarget, p = parseMgrs(el.value);
  const next = p && ed.sel != null ? geom.moveVertex(ed.pts, ed.sel, p) : null;
  const bad = !p ? 'NOT A VALID MGRS REFERENCE IN THIS ZONE' : aoProblem(next);
  el.classList.toggle('err', !!bad);
  if (bad) { aoEditMsg(`NOT MOVED: ${bad}`); return; }
  aoEditMsg(''); aoEditCommit(next); el.blur(); $('aoEdit').focus();
});

function renderLog() {
  const now = Date.now();
  // Lines carry the time only; a date line marks where the (UTC) day changes.
  const rows = st.log.slice(0, 60);
  $('logList').innerHTML = rows.map((e, i) => {
    const older = rows[i + 1];
    const dayRow = older && day(older.t) !== day(e.t) ? `<li class="day">${day(older.t)}</li>` : '';
    let text = esc(e.text), state = '';
    if (e.cmd) {
      const c = e.cmd;
      // Radio delivery states; "ACK" is kept for the operator acknowledging an alarm.
      const cls = c.state === 'NOT DELIVERED' ? 'bad' : c.state === 'QUEUED' ? 'dim' : '';
      const label = c.state === 'DELIVERED' ? `DELIVERED ✓✓ ${c.rtt}ms` : c.state === 'SENT' ? 'SENT ✓' : c.state;
      state = `<span class="state ${cls}">${label}</span>`;
    }
    const rec = e.cls === 'recover' ? recovering(e.t.getTime(), now) : e.cls ? ` class="${e.cls}"` : '';
    return `<li class="${e.cmd ? 'cmd' : ''}"><span class="t">${hms(e.t)}</span><span class="k">${e.kind}</span><span${rec}>${text}${state}</span></li>${dayRow}`;
  }).join('');
}

// ---------- deploy ----------
// Flow: D -> TO field has focus (type an MGRS, or click the map) -> Enter sets the target ->
// Enter sends. After SEND the bar stays open with the next unit that has no order. Esc leaves.
const deployables = () => derived.list.filter((u) => ROLES[u.role].deployable);
// The planned picture: every unit with an order stands at its target (optionally one more move).
function plannedList(extra) {
  return derived.list.map((n) => {
    if (extra && n.id === extra.id) return { ...n, x: extra.x, y: extra.y, up: true };
    const o = st.orders.get(n.id);
    return o && o.state !== 'UNCONFIRMED' ? { ...n, x: o.x, y: o.y } : n;
  });
}
const linked = (c) => c.total - c.none;
// Next unit worth ordering: the first one after `afterId` that is heard and has no order.
function nextFreeUnit(afterId) {
  const l = deployables(), i = l.findIndex((u) => u.id === afterId);
  for (let n = 1; n <= l.length; n++) { const u = l[(i + n + l.length) % l.length]; if (u.up && !st.orders.has(u.id)) return u.id; }
  return null;
}
function startDeploy(pt = null, unitId) {
  leaveModes('deploy');
  const sel = st.units.get(st.sel);
  const id = unitId || (sel && ROLES[sel.role].deployable ? sel.id : nextFreeUnit(null));
  st.deploy = { unitId: id, hover: null, pt: null, cov: null, route: null, armed: false, note: '' };
  $('dpMgrs').value = ''; $('dpMgrs').classList.remove('err');
  syncDeployUi();
  const hint = !pt && id ? st.suggested.get(id) : null;     // a target proposed by a SAPIENT task
  if (hint) { setDeployPt({ x: hint.x, y: hint.y }); st.deploy.note = `FROM ${hint.from}`; renderDeploy(); }
  else if (pt) setDeployPt(pt); else { refresh(); $('dpMgrs').focus(); }
}
function cancelDeploy() {
  const d = st.deploy; if (!d) return;
  if (d.pt && d.unitId) log('SYS', `DEPLOY PLAN DISCARDED — ${d.unitId} → ${gridRef(d.pt.x, d.pt.y)} NOT SENT`);
  st.deploy = null; syncDeployUi(); refresh();
}
function syncDeployUi() {
  $('deploy').hidden = !st.deploy;
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
  $('btnDeploy').setAttribute('aria-pressed', String(!!st.deploy));
}
// Any change to the order disarms it.
function setDeployUnit(id) { st.deploy.unitId = id; st.deploy.armed = false; st.deploy.note = ''; refresh(); }
function setDeployPt(pt) {
  const d = st.deploy;
  d.pt = pt; d.hover = null; d.armed = false; d.note = '';
  $('dpMgrs').value = mgrs(pt.x, pt.y); $('dpMgrs').classList.remove('err');
  refresh();
  // Land on the most likely next control: SEND if it can go, else the bar (A arms).
  if (!$('dpSend').disabled) $('dpSend').focus(); else $('deploy').focus();
}

function previewCoverage() {
  const d = st.deploy, pt = d.pt || d.hover, u = st.units.get(d.unitId);
  d.cov = null; d.route = null; d.delta = '';
  if (!u || !pt) return;
  // No prediction for a unit we cannot hear, or while the whole picture is stale.
  if (derived.silent || u.status === 'LOST') return;
  const moved = plannedList({ id: u.id, x: pt.x, y: pt.y });
  d.route = routes(moved, env()).get(u.id) || null;   // predicted uplink at the planned position
  const before = derived.plan || derived.cov;
  if (ROLES[u.role].relay && before) {
    d.cov = coverage(moved, st.grid, env());
    const dc = linked(d.cov) - linked(before), s = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '±0');
    d.delta = d.route ? `${s(dc)} CELLS` : 'NO LINK HERE';
  }
}
// Why this order needs a deliberate second step (ARM), or ''. Small changes do not ask for it.
function deployRisk(d) {
  if (!d.unitId || !d.pt) return '';
  if (derived.silent) return 'PICTURE NOT CURRENT';
  const u = st.units.get(d.unitId);
  if (u?.status === 'LOST') return 'UNIT LOST';
  const home = st.stations.get(d.unitId);
  if (home && Math.hypot(home.x - d.pt.x, home.y - d.pt.y) < 30) return '';   // going back where it was
  if (st.orders.has(d.unitId)) return 'REPLACES ORDER';
  if (!d.route) return 'NO LINK AT POSITION';
  const before = derived.plan || derived.cov;
  if (d.cov && before && before.pct - d.cov.pct >= UI.armCovDrop) return `COVERAGE DROPS ${before.pct - d.cov.pct} PTS`;
  return '';
}

function renderDeploy() {
  const d = st.deploy; if (!d) return;
  const u = st.units.get(d.unitId), pt = d.pt || d.hover, cur = derived.plan || derived.cov;
  const mark = (x) => (x.status === 'LOST' ? 'LOST' : x.status === 'STALE' ? 'N/D' : st.orders.has(x.id) ? 'ORD' : '');
  const list = deployables(), ids = list.map((x) => `${x.id}:${mark(x)}`).join(',');
  const chips = $('dpChips');
  if (chips._ids !== ids) {
    const had = document.activeElement?.dataset?.unit;
    const GLYPH = { ORD: '\u2192', LOST: '\u2715', 'N/D': '?' };
    chips.innerHTML = list.map((x, i) => `<button type="button" data-unit="${esc(x.id)}" class="${mark(x) === 'ORD' ? 'ord' : mark(x) ? 'off' : ''}" title="${esc(x.id)} (key ${i + 1})${mark(x) === 'ORD' ? ', has an order in flight' : mark(x) === 'LOST' ? ', lost' : mark(x) ? ', no data' : ''}"><span>${esc(x.id)}</span>${mark(x) ? `<em>${GLYPH[mark(x)]}</em>` : ''}</button>`).join('');
    chips._ids = ids;
    if (had) chips.querySelector(`[data-unit="${had}"]`)?.focus();
  }
  for (const b of chips.children) b.setAttribute('aria-pressed', String(b.dataset.unit === d.unitId));
  setHtml($('dpNote'), $('dpMgrs').classList.contains('err') ? '<span class="bad">NOT A VALID MGRS IN THIS SECTOR</span>' : d.note ? `<span class="warn">${esc(d.note)}</span>` : '');
  $('dpSuggest').disabled = !(u && ROLES[u.role].relay && st.ao.length >= 3 && !derived.silent && u.status !== 'LOST');
  let dist = '--', cov = '--', link = '--';
  if (pt && u) {
    const m = Math.hypot(pt.x - u.x, pt.y - u.y), brg = (Math.atan2(pt.x - u.x, pt.y - u.y) * 180 / Math.PI + 360) % 360;
    dist = `${(m / 1000).toFixed(1)} km  BRG ${String(Math.round(brg)).padStart(3, '0')}° GRID`;
    if (d.cov && cur) {
      cov = `${cur.pct}% → <b class="${d.cov.pct < cur.pct ? 'bad' : ''}">${d.cov.pct}%</b>  <b class="${linked(d.cov) < linked(cur) ? 'bad' : ''}">${esc(d.delta)}</b>`;
    } else cov = `<span class="dim">${ROLES[u.role].relay ? 'NOT RATED' : 'NO CHANGE (END NODE)'}</span>`;
    const r = d.route;
    if (derived.silent) link = '<b class="bad">PICTURE NOT CURRENT — NO PREDICTION</b>';
    else if (u.status === 'LOST') link = '<b class="bad">UNIT LOST — DELIVERY NOT ASSURED</b>';
    else if (!r) link = '<b class="bad">NO LINK AT POSITION</b>';
    else {
      const weak = r.lastMargin < R.goodMargin;
      link = `${esc(r.path[r.path.length - 2])}  ${Math.round(r.lastRssi)} dBm  <b class="${weak ? 'warn' : ''}">${weak ? 'MARGINAL' : 'OK'}</b>  ${r.path.length - 1} HOP`;
    }
  }
  setHtml($('dpDist'), dist); setHtml($('dpCov'), cov); setHtml($('dpLink'), link);
  $('dpCovLbl').textContent = derived.plan ? 'PLAN' : 'COV';
  // Normal order: SEND with a read-back. Risky order: ARM first (separate control, key A), then SEND.
  const ready = !!(u && d.pt), risk = ready ? deployRisk(d) : '';
  if (d.armed && d.armedFor !== risk) d.armed = false;
  const arm = $('dpArm'), send = $('dpSend'), old = u && st.orders.get(u.id);
  arm.hidden = !risk;
  arm.setAttribute('aria-pressed', String(d.armed));
  setHtml(arm, `${d.armed ? 'ARMED' : 'ARM'} <kbd>A</kbd> ${esc(risk)}`);
  send.disabled = !ready || (!!risk && !d.armed);
  send.textContent = !ready ? 'SEND' : old ? `REPLACES ORDER → ${gridRef(d.pt.x, d.pt.y)}` : `SEND ${u.id} → ${mgrs(d.pt.x, d.pt.y)}`;
}

// Put a WAYPOINT on the air and track it as an order.
function sendOrder(u, pt, note = '') {
  const seq = ++st.seq, g = toGeo(pt.x, pt.y);
  const cmd = { seq, unitId: u.id, kind: 'WAYPOINT', state: 'QUEUED', rtt: null };
  st.cmds.set(seq, cmd);
  // Remember where the unit stood, so it can be sent back with one action.
  // (Only from a position it was ordered to or started at, not from wherever an abort left it.)
  if (!st.stations.has(u.id) || st.arrived.has(u.id)) { st.stations.set(u.id, { x: u.x, y: u.y }); st.arrived.delete(u.id); }
  st.orders.set(u.id, { unitId: u.id, x: pt.x, y: pt.y, seq, acked: false, base: 'QUEUED', state: 'QUEUED' });
  log('CMD', `#${p4(seq)} WAYPOINT ${u.id} → ${mgrs(pt.x, pt.y)}${note}`, '', cmd);
  source.send({ typ: 'WAYPOINT', dst: u.id, seq, lat: g.lat, lon: g.lon });
}
function confirmDeploy() {
  const d = st.deploy; if (!d || !d.pt || !d.unitId) return;
  const risk = deployRisk(d);
  if (risk && !d.armed) return;
  const u = st.units.get(d.unitId);
  sendOrder(u, d.pt, d.armed ? ` (ARMED: ${d.armedFor})` : '');
  st.suggested.delete(u.id);
  st.sel = u.id;
  // Stay in deploy with the next unit that has no order; Esc leaves.
  st.deploy = { unitId: nextFreeUnit(u.id), hover: null, pt: null, cov: null, route: null, armed: false, note: '' };
  $('dpMgrs').value = ''; $('dpMgrs').classList.remove('err');
  refresh();
  $('dpMgrs').focus();
}
function armDeploy() {
  const d = st.deploy; if (!d || $('dpArm').hidden) return;
  d.armed = !d.armed; d.armedFor = deployRisk(d);
  renderDeploy();
  if (d.armed) $('dpSend').focus();
}
function suggestDeploy() {
  const d = st.deploy, u = d && st.units.get(d.unitId); if (!u) return;
  const best = suggestPosition(plannedList(), u.id, st.ao, env());
  if (!best) { d.note = 'NO POSITION WITH A LINK FOUND'; renderDeploy(); return; }
  setDeployPt({ x: best.x, y: best.y });
  st.deploy.note = `SUGGESTED (BEST OF ${best.evaluated} POSITIONS)`; renderDeploy();
}
function abortOrder(id) {
  const o = st.orders.get(id); if (!o || o.base === 'ABORTING') return;
  const seq = ++st.seq, cmd = { seq, unitId: id, kind: 'ABORT', ref: o.seq, state: 'QUEUED', rtt: null };
  st.cmds.set(seq, cmd);
  o.base = o.state = 'ABORTING';
  log('CMD', `#${p4(seq)} ABORT ORDER ${id}`, '', cmd);
  source.send({ typ: 'ABORT', dst: id, seq, ref: o.seq });
  refresh();
}
function clearOrder(id) {
  if (!st.orders.delete(id)) return;
  log('SYS', `ORDER FOR ${id} CLEARED BY OPERATOR`);
  refresh();
}
// Send a unit back to where it stood before its last order (no arming: it is a known position).
function returnToStation(id) {
  const u = st.units.get(id), home = st.stations.get(id);
  if (!u || !home) return;
  sendOrder(u, home, ' (RETURN TO PREVIOUS STATION)');
  refresh();
}
$('deploy').tabIndex = -1;
$('dpChips').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setDeployUnit(b.dataset.unit); });
$('dpArm').addEventListener('click', armDeploy);
$('dpSend').addEventListener('click', confirmDeploy);
$('dpCancel').addEventListener('click', cancelDeploy);
$('dpSuggest').addEventListener('click', suggestDeploy);
$('dpMgrs').addEventListener('keydown', (e) => {
  const d = st.deploy;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {          // step through the units without leaving the field
    e.preventDefault(); e.stopPropagation();
    const l = deployables(), i = l.findIndex((u) => u.id === d.unitId);
    setDeployUnit(l[(i + (e.key === 'ArrowDown' ? 1 : l.length - 1)) % l.length].id);
    return;
  }
  if (e.key !== 'Enter') return;
  e.preventDefault();
  const el = e.currentTarget, p = parseMgrs(el.value);
  const ok = !!p && inSector(p.x, p.y);
  el.classList.toggle('err', !ok);
  if (ok) setDeployPt(p); else { d.pt = null; d.armed = false; refresh(); }
});

// ---------- interop: export files and live feed ----------
const snap = () => snapshot({ units: derived.list, ao: st.ao, cov: derived.cov, cell: st.cell, jammers: env().jammers, sim: source.sim });
function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
const EXPORTS = {
  cot: (s) => ['cot.xml', toCoTFile(s), 'application/xml'],
  geojson: (s) => ['geojson', JSON.stringify(toGeoJSON(s)), 'application/geo+json'],
  kml: (s) => ['kml', toKML(s), 'application/vnd.google-earth.kml+xml'],
};
function exportAs(fmt) {
  const s = snap(), [ext, text, type] = EXPORTS[fmt](s);
  const name = `meshc2-${dtg(new Date(s.time))}.${ext}`;
  download(name, text, type);
  log('SYS', `EXPORTED ${name}`);
}
function showExport(on) { $('exportMenu').hidden = !on; $('btnExport').setAttribute('aria-expanded', String(on)); }
$('btnExport').addEventListener('click', () => showExport($('exportMenu').hidden));
$('exportMenu').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && b.dataset.fmt === 'sapient') { exportSapientJson(); showExport(false); $('btnExport').focus(); } else if (b && b.dataset.fmt) { exportAs(b.dataset.fmt); showExport(false); $('btnExport').focus(); } });
document.addEventListener('pointerdown', (e) => { if (!$('exportMenu').hidden && !e.target.closest('#exportMenu, #btnExport')) showExport(false); });

// FEED: post the picture to the local bridge once a second; it relays CoT to TAK and serves GeoJSON.
// Simulated units are never transmitted unless the page was opened with ?simfeed=1.
const feed = { on: false, state: null, lostSent: new Set() };
const FEED_MSG = {
  up: ['FEED UP — COT TO 239.2.3.1:6969, GEOJSON ON :5191', ''],
  unreachable: ['FEED: BRIDGE NOT REACHABLE — START bridge/cot_bridge.py', 'warn'],
  forbidden: [`FEED: BRIDGE REFUSED THIS PAGE (403) — START IT WITH --origin ${location.origin}`, 'warn'],
  multicast: ['FEED: BRIDGE UP BUT MULTICAST SEND FAILED — CHECK NETWORK / --iface (GEOJSON STILL SERVED)', 'warn'],
  error: ['FEED: BRIDGE ANSWERED WITH AN ERROR', 'warn'],
};
// One post per second carries whatever is switched on: CoT + GeoJSON (LIVE FEED) and / or the mesh
// picture for the SAPIENT nodes. The answer tells how SAPIENT is doing and brings its tasks.
const sap = { on: false, state: null, info: null, seenTasks: new Set() };
const BRIDGE = FEED.url.replace(/\/snapshot$/, '');
let bridgeTimer = null;
async function bridgeTick() {
  if (!feed.on && !sap.on) return;
  const s = snap(), body = {};
  if (feed.on) {
    // A lost unit is sent once more (so receivers see it marked LOST), then left to go stale.
    body.cot = [];
    for (const e of toCoTEvents(s, { staleS: FEED.staleS })) {
      if (!e.lost) feed.lostSent.delete(e.uid);
      else if (feed.lostSent.has(e.uid)) continue;
      else feed.lostSent.add(e.uid);
      body.cot.push(e.xml);
    }
    body.geojson = toGeoJSON(s, { cells: 'degraded' });
  }
  if (sap.on) body.mesh = meshPayload(s, [...alarms.values()], params.get('simfeed'));
  let state, answer = null;
  try {
    const r = await fetch(FEED.url, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify(body) });
    state = r.ok ? 'up' : r.status === 403 ? 'forbidden' : r.status === 502 ? 'multicast' : 'error';
    answer = await r.json().catch(() => null);
  } catch { state = 'unreachable'; }
  if (feed.on) {
    if (state !== feed.state) log('SYS', FEED_MSG[state][0], state === 'up' && feed.state ? 'recover' : FEED_MSG[state][1]);
    feed.state = state;
  }
  if (sap.on) {
    const info = answer && answer.sapient;
    const st2 = state === 'unreachable' ? 'NO BRIDGE' : state === 'forbidden' ? 'ERROR' : info ? info.state : 'ERROR';
    if (st2 !== sap.state) log('SYS', `SAPIENT: ${sapLabel(st2, info)}${info && info.error && st2 !== 'UP' ? ` \u2014 ${String(info.error).toUpperCase()}` : ''}`, st2 === 'UP' ? (sap.state ? 'recover' : '') : st2 === 'CONNECTING' || st2 === 'IDLE' ? '' : 'warn');
    sap.state = st2; sap.info = info || null;
    for (const t of (info && info.tasks) || []) sapientTask(t);
  }
  syncFeedBtn(); syncSapBtn();
}
function syncBridgeTimer() {
  clearInterval(bridgeTimer); bridgeTimer = null;
  if (feed.on || sap.on) { bridgeTick(); bridgeTimer = setInterval(bridgeTick, FEED.periodMs); }
}
function setFeed(on) {
  if (on && source.sim && !params.get('simfeed')) {
    log('SYS', 'FEED BLOCKED: SIMULATED DATA IS NOT TRANSMITTED \u2014 OPEN WITH ?simfeed=1 TO OVERRIDE (SENT AS SIM-...)', 'warn');
    return;
  }
  feed.on = on; feed.state = null; feed.lostSent.clear();
  syncFeedBtn();
  if (!on) log('SYS', 'FEED OFF');
  syncBridgeTimer();
}

// SAPIENT (BSI Flex 335 v2.0): the bridge presents every relay as an edge node to a fusion node.
const sapLabel = (state, info) => (state === 'UP' ? `UP ${info.nodes_up} NODES` : state === 'CONNECTING' ? `CONNECTING ${info.nodes_up}/${info.nodes}` : state === 'IDLE' ? 'CONNECTING' : state || '\u2026');
function setSapient(on) {
  if (on && source.sim && !params.get('simfeed')) {
    log('SYS', 'SAPIENT BLOCKED: SIMULATED DATA IS NOT TRANSMITTED \u2014 OPEN WITH ?simfeed=1 TO OVERRIDE (SENT AS SIM ...)', 'warn');
    return;
  }
  sap.on = on; sap.state = null; sap.info = null;
  syncSapBtn();
  if (!on) log('SYS', 'SAPIENT OFF');
  syncBridgeTimer();
}
function syncSapBtn() {
  const b = $('btnSapient'), blocked = source.sim && !params.get('simfeed');
  const target = sap.info && sap.info.target ? `  \u2192 ${sap.info.target}` : '';
  b.textContent = `SAPIENT: ${blocked ? 'BLOCKED (SIMULATED DATA)' : !sap.on ? 'OFF' : sapLabel(sap.state, sap.info)}${sap.on ? target : ''}`;
  b.setAttribute('aria-pressed', String(sap.on));
  b.classList.toggle('down', sap.on && !!sap.state && !['UP', 'CONNECTING', 'IDLE'].includes(sap.state));
  b.classList.toggle('blocked', blocked);
}
// A task from the fusion node: logged once; a MOVE_TO becomes a suggestion the operator can take up.
function sapientTask(t) {
  if (sap.seenTasks.has(t.task_id)) return;
  sap.seenTasks.add(t.task_id);
  const u = st.units.get(t.unit), p = t.lat != null ? toLocal(t.lat, t.lon) : null;
  if (t.accepted && u && p && inSector(p.x, p.y)) {
    st.suggested.set(u.id, { x: p.x, y: p.y, from: 'SAPIENT TASK' });
    log('SAP', `TASK ${t.command.toUpperCase().replace('_', ' ')} ${u.id} \u2192 ${mgrs(p.x, p.y)} \u2014 SELECT ${u.id}, PRESS R TO REVIEW AND SEND`, 'warn');
  } else log('SAP', `TASK ${String(t.command || t.control).toUpperCase()} FOR ${t.unit} ${t.accepted ? 'ACCEPTED' : 'REFUSED (NOT SUPPORTED)'}`);
}
$('btnSapient').addEventListener('click', () => setSapient(!sap.on));
// The current message set in the protobuf JSON mapping, built by the bridge (nothing is transmitted).
async function exportSapientJson() {
  const s = snap();
  try {
    const r = await fetch(`${BRIDGE}/sapient/preview`, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ mesh: meshPayload(s, [...alarms.values()], true) }) });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
    const name = `meshc2-${dtg(new Date(s.time))}.sapient.json`;
    download(name, JSON.stringify(j, null, 1), 'application/json');
    log('SYS', `EXPORTED ${name} (${j.messages.length} SAPIENT MESSAGES)`);
  } catch (err) {
    log('SYS', `SAPIENT JSON NEEDS THE BRIDGE (bridge/cot_bridge.py): ${String(err.message || err).toUpperCase()}`, 'warn');
  }
}
// The button itself says what the feed is doing.
function syncFeedBtn() {
  const b = $('btnFeed'), blocked = source.sim && !params.get('simfeed');
  b.textContent = `LIVE FEED: ${blocked ? 'BLOCKED (SIMULATED DATA)' : !feed.on ? 'OFF' : !feed.state ? '\u2026' : feed.state === 'up' ? 'UP' : feed.state === 'unreachable' ? 'NO BRIDGE' : 'ERROR'}`;
  b.setAttribute('aria-pressed', String(feed.on));
  b.classList.toggle('down', feed.on && !!feed.state && feed.state !== 'up');
  b.classList.toggle('blocked', blocked);
}
$('btnFeed').addEventListener('click', () => setFeed(!feed.on));
syncFeedBtn(); syncSapBtn();
if (source.sim && !params.get('simfeed')) $('btnFeed').title = 'Blocked for simulated data. Open the page with ?simfeed=1 to transmit SIM- prefixed units.';

// ---------- input ----------
const mapEl = $('map');
// POS readout (live grid reference under the cursor), grid step and a scale bar that tracks zoom.
function renderCursor() {
  const w = cursorPx && map.toWorld(cursorPx.px, cursorPx.py);
  const pos = w ? mgrs(w.x, w.y) : '--- -- ---- ----';
  const sat = map.satStatus();
  $('attrib').textContent = !st.layers.sat ? '' : st.tilesLocal
    ? `LOCAL TILES. ${IMAGERY.attribution.replace('Imagery ', '').replace('and the ', '')}`
    : sat === 'offline' ? 'IMAGERY OFFLINE — RETRYING' : IMAGERY.attribution;
  const k = map.scale();
  const len = [10000, 5000, 2000, 1000, 500, 200, 100, 50].find((m) => m * k <= 130) || 50;
  const lbl = len >= 1000 ? `${len / 1000} KM` : `${len} M`;
  setHtml($('cursor'), `<span><i>POS</i>${pos}</span><span><i>GRID</i>${map.gridStep() === 100 ? '100 M' : '1 KM'}</span><span class="scale"><b style="width:${Math.round(len * k)}px"></b>${lbl}</span>`);
}
const evPt = (e) => { const r = mapEl.getBoundingClientRect(); return { px: e.clientX - r.left, py: e.clientY - r.top }; };

mapEl.addEventListener('pointermove', (e) => { aoEditPointerMove(e); });
mapEl.addEventListener('pointerup', aoEditPointerUp);
mapEl.addEventListener('pointercancel', aoEditPointerUp);
mapEl.addEventListener('mousemove', (e) => {
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  if (st.aoEdit && !st.aoEdit.drag) mapEl.style.cursor = aoEditHit(px, py, e.shiftKey) ? 'grab' : '';
  cursorPx = { px, py }; renderCursor();
  if (st.aoDraw) st.aoDraw.hover = w;
  queueMapDraw();   // hover fans out stacked symbols
  if (st.deploy && !st.deploy.pt) {
    st.deploy.hover = inSector(w.x, w.y) ? w : null;
    previewCoverage(); renderDeploy(); drawMap();
  }
});
mapEl.addEventListener('mouseleave', () => {
  cursorPx = null; renderCursor(); queueMapDraw();
  if (st.aoDraw && st.aoDraw.hover) st.aoDraw.hover = null;
  if (st.deploy && st.deploy.hover) { st.deploy.hover = null; previewCoverage(); renderDeploy(); drawMap(); }
});
mapEl.addEventListener('click', (e) => {
  if (map.consumeDrag()) return;   // end of a pan
  if (st.aoEdit) {                 // clicks only select handles (done on pointer down); empty map deselects
    const { px, py } = evPt(e);
    if (!aoEditHit(px, py, e.shiftKey) && st.aoEdit.sel != null) { st.aoEdit.sel = null; renderAoEdit(); drawMap(); }
    return;
  }
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  const hit = map.pick(px, py, derived.list);
  if (st.aoDraw) {
    const pts = st.aoDraw.pts, near = (p) => { const s = map.toScreen(p.x, p.y); return Math.hypot(s.x - px, s.y - py) < 9; };
    if (pts.length >= 3 && near(pts[0])) finishAo();          // click the first point to close
    else if (!pts.length || !near(pts[pts.length - 1])) { const bad = aoPointProblem(w); aoMsg(bad); if (!bad) { pts.push(w); st.aoDraw.confirm = false; } drawMap(); }
    return;
  }
  if (st.deploy) {
    if (!st.deploy.unitId && hit && ROLES[hit.role].deployable) setDeployUnit(hit.id);
    else if (inSector(w.x, w.y)) setDeployPt(w);
    return;
  }
  // The planned position (ghost) of an order stands for its unit.
  const ghost = hit ? null : [...st.orders.values()].find((o) => { const s = map.toScreen(o.x, o.y); return Math.hypot(s.x - px, s.y - py) < 26; });
  st.sel = hit ? hit.id : ghost ? ghost.unitId : null; st.expanded = st.sel;
  refresh();
  rowEls.get(st.sel)?.scrollIntoView({ block: 'nearest' });
});
mapEl.addEventListener('dblclick', (e) => {
  if (st.aoDraw) { finishAo(); return; }
  const { px, py } = evPt(e);
  if (!st.deploy && !st.aoEdit && nearAoOutline(px, py)) startAoEdit();   // double-click the outline to edit it
});
mapEl.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  if (st.aoDraw) return;
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  if (st.aoEdit) {                 // right-click a point: delete it
    const hit = aoEditHit(px, py);
    if (hit && hit.type === 'v') { st.aoEdit.sel = hit.i; aoEditDelete(hit.i); }
    return;
  }
  if (!inSector(w.x, w.y)) return;
  if (st.deploy) setDeployPt(w); else startDeploy(w);
});

// Unit list: click or Enter/Space selects and expands (again: collapses); double-click centres the map;
// arrow keys move between rows.
function toggleRow(id) {
  const u = st.units.get(id); if (!u) return;
  if (st.deploy && ROLES[u.role].deployable) { st.deploy.unitId = id; st.deploy.armed = false; }
  st.expanded = st.sel === id && st.expanded === id ? null : id;
  st.sel = id;
  refresh();
}
$('units').addEventListener('click', (e) => {
  const li = e.target.closest('li[data-id]'); if (!li) return;
  if (e.target.closest('button')) { if (unitAction(li.dataset.id, e.target) && !st.deploy) li.focus(); }
  else toggleRow(li.dataset.id);
});
$('units').addEventListener('dblclick', (e) => {
  const li = e.target.closest('li[data-id]'); if (!li || e.target.closest('button')) return;
  const u = st.units.get(li.dataset.id);
  st.sel = st.expanded = u.id; map.centerOn(u.x, u.y); refresh();
});
$('units').addEventListener('keydown', (e) => {
  const li = e.target.closest('li[data-id]'); if (!li || e.target !== li) return;
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); toggleRow(li.dataset.id); }
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault(); e.stopPropagation();
    (e.key === 'ArrowDown' ? li.nextElementSibling : li.previousElementSibling)?.focus();
  }
});
$('zoom').addEventListener('click', (e) => {
  const z = e.target.closest('button')?.dataset.zoom;
  if (z === 'in') map.zoomBy(1.6); else if (z === 'out') map.zoomBy(1 / 1.6); else if (z === 'fit') map.fit();
});
// Night mode: low-luminance palette for the panels (CSS) and a dimmed map (canvas). Kept across reloads.
function setNight(on) {
  st.night = on;
  document.documentElement.classList.toggle('night', on);
  $('btnNight').setAttribute('aria-pressed', String(on));
  try { localStorage.setItem('c2.night', on ? '1' : '0'); } catch { /* storage unavailable */ }
  if (started) drawMap();
}
$('btnNight').addEventListener('click', () => setNight(!st.night));
try { if (localStorage.getItem('c2.night') === '1') setNight(true); } catch { /* storage unavailable */ }
$('btnLegend').addEventListener('click', () => { const on = $('legend').hidden; $('legend').hidden = !on; $('btnLegend').setAttribute('aria-expanded', String(on)); });
$('btnAo').addEventListener('click', () => (st.aoDraw ? cancelAo() : startAo()));
$('btnDeploy').addEventListener('click', () => (st.deploy ? cancelDeploy() : startDeploy()));

for (const b of document.querySelectorAll('[data-layer]')) {
  b.setAttribute('aria-pressed', String(st.layers[b.dataset.layer]));
  b.addEventListener('click', () => { const k = b.dataset.layer; st.layers[k] = !st.layers[k]; b.setAttribute('aria-pressed', String(st.layers[k])); drawMap(); renderCursor(); });
}
// Scenario switches exist only for the simulator.
const COND_LOG = { starlinkOff: ['STARLINK OFF — MESH PRIMARY', 'STARLINK AVAILABLE — MESH STANDBY'], gpsJam: ['GPS JAMMED — MESH TRILATERATION ACTIVE', 'GPS RESTORED'], jammer: ['RF JAMMER ACTIVE — JAM-1', 'RF JAMMER OFF'], stealth: ['STEALTH ON — ZERO-BEACON + FHSS', 'STEALTH OFF'] };
function setCond(k, v, quiet) {
  if (!source.sim) return;
  st.cond[k] = v; source.setCondition(k, v);
  const btn = document.querySelector(`[data-cond="${k}"]`);
  btn.setAttribute('aria-pressed', String(v));
  if (k === 'starlinkOff') btn.textContent = `STARLINK: ${v ? 'DOWN' : 'UP'}`;   // a state, not a double negative
  if (!quiet) log('SYS', COND_LOG[k][v ? 0 : 1], v && k !== 'stealth' ? 'warn' : '');
  schedule();
}
for (const b of document.querySelectorAll('[data-cond]')) {
  setCond(b.dataset.cond, st.cond[b.dataset.cond], true);
  b.addEventListener('click', () => setCond(b.dataset.cond, !st.cond[b.dataset.cond]));
}

const PAN = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
window.addEventListener('keydown', (e) => {
  if (st.aoEdit && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); aoEditUndo(e.shiftKey); return; }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const field = e.target.closest?.('input, textarea, select'), button = e.target.closest?.('button');
  if (e.key === 'Escape') {
    if (!$('exportMenu').hidden) showExport(false);
    // Esc steps back one level at a time; unsaved work needs a second Esc.
    else if (st.aoDraw) {
      const d = st.aoDraw;
      if (d.pts.length && !d.confirm) { d.confirm = true; aoMsg(`ESC AGAIN DISCARDS ${d.pts.length} POINT${d.pts.length > 1 ? 'S' : ''}`); } else cancelAo();
    } else if (st.aoEdit) {
      const ed = st.aoEdit;
      if (ed.sel != null) { ed.sel = null; renderAoEdit(); drawMap(); }
      else if (ed.undo.length && !ed.confirm) { ed.confirm = true; aoEditMsg('UNSAVED CHANGES: ENTER SAVES, ESC AGAIN DISCARDS'); }
      else cancelAoEdit();
    } else if (st.deploy) {
      const d = st.deploy;
      if (d.pt) { d.pt = null; d.armed = false; d.note = ''; $('dpMgrs').value = ''; refresh(); $('dpMgrs').focus(); return; }
      cancelDeploy();
    }
    else if (!$('covHelp').hidden) { $('covHelp').hidden = true; $('covInfo').setAttribute('aria-expanded', 'false'); }
    else { st.sel = null; st.expanded = null; refresh(); }
    if (field) field.blur();
    return;
  }
  if (field) return;                                         // typing: no shortcuts
  if (button && (e.key === 'Enter' || e.key === ' ')) return; // Enter / Space activate the focused control only
  if (st.aoDraw && (e.key === 'Enter' || e.key === 'Backspace')) {
    e.preventDefault();
    if (e.key === 'Enter') finishAo(); else { st.aoDraw.pts.pop(); aoMsg(''); drawMap(); }
    return;
  }
  if (st.aoEdit) {
    const ed = st.aoEdit, n = ed.pts.length, step = (e.shiftKey ? 10 : 1) * UI.aoNudgeM;
    const NUDGE = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
    if (e.key === 'Tab' && !button) { e.preventDefault(); aoEditMsg(''); ed.sel = ed.sel == null ? (e.shiftKey ? n - 1 : 0) : (ed.sel + (e.shiftKey ? n - 1 : 1)) % n; map.ensureVisible({ x0: ed.pts[ed.sel].x, x1: ed.pts[ed.sel].x, y0: ed.pts[ed.sel].y, y1: ed.pts[ed.sel].y }); renderAoEdit(); drawMap(); return; }
    if (e.key === 'Enter') { e.preventDefault(); saveAoEdit(); return; }
    if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); aoEditDelete(); return; }
    if (NUDGE[e.key] && ed.sel != null) { e.preventDefault(); aoEditNudge(NUDGE[e.key][0] * step, NUDGE[e.key][1] * step); return; }
    if (e.key.toLowerCase() === 'm' && ed.sel != null) { e.preventDefault(); $('aoEditMgrs').focus(); $('aoEditMgrs').select(); return; }
  }
  const key = e.key.toLowerCase();
  // preventDefault: the shortcut letter must not be typed into the field that gets the focus.
  if (key === 'd') { e.preventDefault(); st.deploy ? cancelDeploy() : startDeploy(); }
  else if (key === 'a' && st.deploy && !$('dpArm').hidden) armDeploy();
  else if (key === 'a') { st.aoDraw ? cancelAo() : startAo(); }
  else if (key === 'e') { if (!st.aoEdit) startAoEdit(); }
  else if (key === 'k') { e.shiftKey ? ackAll() : ackTop(); }
  else if (key === 'x' && st.orders.has(st.sel) && !st.deploy) abortOrder(st.sel);          // selected unit: abort its order
  else if (key === 'r' && st.units.has(st.sel) && ROLES[st.units.get(st.sel).role].deployable) { e.preventDefault(); startDeploy(null, st.sel); }   // ... give it a (new) target
  else if (key === 'n') setNight(!st.night);
  else if (key === 'f') map.fit();
  else if (e.key === '+' || e.key === '=') map.zoomBy(1.6);
  else if (e.key === '-' || e.key === '_') map.zoomBy(1 / 1.6);
  else if (PAN[e.key]) { e.preventDefault(); map.panBy(PAN[e.key][0] * 90, PAN[e.key][1] * 90); }
  else if (st.deploy && /^[1-9]$/.test(e.key)) { const u = deployables()[+e.key - 1]; if (u) setDeployUnit(u.id); }
});

// Imagery source: a local tile cache if tools/fetch_tiles.py has written one, else the online service.
// With a cache present nothing is requested from outside. ?tiles=online forces the online service.
(async () => {
  let local = null;
  if (params.get('tiles') !== 'online') {
    // The repo ships an empty manifest (no zoom range), so this request never 404s.
    try { const r = await fetch('tiles/manifest.json', { cache: 'no-store' }); if (r.ok) local = await r.json(); } catch { /* no cache */ }
  }
  if (local && Number.isInteger(local.minZoom) && Number.isInteger(local.maxZoom)) {
    st.tilesLocal = local;
    map.setTileSource({ url: IMAGERY.local, minZoom: local.minZoom, maxZoom: local.maxZoom });
    log('SYS', `MAP: LOCAL TILE CACHE, ZOOM ${local.minZoom}\u2013${local.maxZoom}, NO ONLINE REQUESTS`);
  } else map.setTileSource({ url: IMAGERY.url, minZoom: IMAGERY.minZoom, maxZoom: IMAGERY.maxZoom });
  renderCursor();
})();

// ---------- start ----------
$('sector').textContent = `${S.name.replace(/^SECTOR /, '')}  ${mgrs(S.w / 2, S.h / 2).slice(0, 6)}`;
loadAo();
started = true;
renderCursor();
if (!source.sim) {
  $('simmark').hidden = true;
  $('scenario').hidden = true;
  const t = $('srcTag'), b = document.createElement('button');
  b.type = 'button'; b.className = 'tag'; b.id = 'srcTag'; b.textContent = 'CONNECT';
  b.addEventListener('click', () => source.connect().then(() => { b.textContent = 'SERIAL'; log('SYS', 'SERIAL LINK UP'); }).catch((err) => log('SYS', `SERIAL: ${err.message}`, 'bad')));
  t.replaceWith(b);
}
source.on(onMsg);
source.start();
log('SYS', source.sim ? 'SIMULATION STARTED — NOT LIVE DATA' : 'NOT CONNECTED — PRESS CONNECT TO OPEN THE GROUND STATION SERIAL PORT');
setInterval(refresh, 500);
refresh();

// Test hooks (URL only, no UI): ?sel=UAV-2 &fail=R-4 &gps=1 &jam=1 &stealth=1 &starlink=1 &silence=8 (source stops after 8 s)
//   &hook=deploy:R-3:21000:3000[:confirm]   x/y in sector metres
if (params.get('sel')) st.sel = st.expanded = params.get('sel');
if (params.get('night')) setNight(true);
if (params.get('gps')) setCond('gpsJam', true);
if (params.get('jam')) setCond('jammer', true);
if (params.get('feed')) setTimeout(() => setFeed(true), 2500);
if (params.get('sapient')) setTimeout(() => setSapient(true), 2500);
if (params.get('stealth')) setCond('stealth', true);
if (params.get('starlink')) setCond('starlinkOff', false);
if (params.get('fail') && source.sim) setTimeout(() => params.get('fail').split(',').forEach((id) => source.fail(id)), 1500);
if (params.get('silence') && source.sim) setTimeout(() => source.stop(), +params.get('silence') * 1000);
if (params.get('hook')) {
  const [act, id, x, y, go] = params.get('hook').split(':');
  if (act === 'deploy') setTimeout(() => {
    startDeploy(); st.deploy.unitId = id; setDeployPt({ x: +x, y: +y });
    if (go === 'confirm') setTimeout(() => { st.deploy.armed = true; st.deploy.armedFor = deployRisk(st.deploy); confirmDeploy(); }, 600);
  }, 2200);
}
window.__c2 = { st, source, map, alarms, onMsg, redraw: () => drawMap(), derived: () => derived, snap, exports: { toCoT, toCoTFile, toGeoJSON, toKML } };
