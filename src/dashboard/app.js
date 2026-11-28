// Wiring: data source -> unit store -> alarms / panel / map / log. Deploy, AO and interop live here.
import { SECTOR as S, RADIO as R, ROLES, ROLE_ORDER, UI, IMAGERY, COVERAGE as CV, JAMMERS, FEED } from './config.js';
import { toLocal, toGeo, gridRef, mgrs, parseMgrs, inSector } from './geo.js';
import { meshLinks, coverage, linkBetween, routes, aoGrid } from './model.js';
import { createMap } from './map.js';
import { snapshot, toCoT, toCoTEvents, toCoTFile, toGeoJSON, toKML } from './export.js';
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
  covBase: null,           // predicted coverage [%] the operator has accepted as normal
  aoDraw: null,            // SET AO tool: { pts, hover }
  deploy: null,            // { unitId, hover, pt, cov, route, armed }
  orders: new Map(),       // unitId -> { unitId, x, y, seq, acked, state }
  cmds: new Map(),         // seq -> { seq, unitId, kind, state, rtt }
  log: [],
  seq: 0,
  t0: Date.now(),
  lastMsg: 0,              // time of the last message from the source (heartbeat)
  night: false,            // low-luminance display
};
let derived = { list: [], links: [], cov: null, paths: [], silent: true };
// The jammer is part of the simulated scenario and independent of GPS jamming.
const env = () => ({ jammers: st.cond.jammer ? JAMMERS : [] });
let cursorPx = null, started = false;
const map = createMap($('map'), { onView: () => { if (started) renderCursor(); }, canDblZoom: () => !st.deploy && !st.aoDraw });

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
    u.rx++;
    u.seqs.push(m.seq);
    if (u.seqs.length > UI.lossWindow) u.seqs.shift();
    schedule();
  } else if (m.typ === 'TX') {
    const c = setCmd(m.seq, 'SENT');
    const o = c && st.orders.get(c.unitId);
    if (o && o.seq === c.seq) o.state = 'SENT';
  } else if (m.typ === 'ACK') {
    const c = setCmd(m.seq, 'ACK', m.rtt);
    const o = c && st.orders.get(c.unitId);
    if (!o) return;
    if (c.kind === 'ABORT') { st.orders.delete(c.unitId); log('NET', `${c.unitId} ORDER ABORTED`); } else if (o.seq === c.seq) { o.acked = true; o.state = 'EN ROUTE'; }
  } else if (m.typ === 'NACK') {
    const c = setCmd(m.seq, 'NO ACK');
    if (!c) return;
    const o = st.orders.get(c.unitId);
    if (c.kind === 'ABORT') { if (o) o.state = 'EN ROUTE'; } else if (o && o.seq === c.seq) st.orders.delete(c.unitId);
    raiseEvent(`nack:${c.seq}`, 'bad', `${c.unitId} NO ACK — ${c.kind === 'ABORT' ? 'ABORT' : 'ORDER'} #${p4(c.seq)} NOT DELIVERED`);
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
      let min = Infinity;
      for (let i = 1; i < u.via.length; i++) {
        const a = st.units.get(u.via[i - 1]), b = st.units.get(u.via[i]);
        if (a && b) min = Math.min(min, linkBetween(a, b, e).margin);
      }
      if (min < R.goodMargin) reasons.push('WEAK LINK');
      if (u.loss > UI.highLoss && u.seqs.length >= 20) reasons.push('HIGH LOSS');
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
    // An order to a unit we can no longer hear is unconfirmed until it reports again or is cleared.
    if (o.acked && o.state !== 'ABORTING') o.state = u.status === 'LOST' ? 'UNCONFIRMED' : 'EN ROUTE';
    if (o.acked && u.up && Math.hypot(u.x - o.x, u.y - o.y) < (u.role === 'UAV' ? 450 : 60)) {
      st.orders.delete(o.unitId);
      log('NET', `${u.id} ON STATION ${gridRef(o.x, o.y)}`);
    }
  }
  const cov = silent || !list.length || !st.grid.n ? null : coverage(list, st.grid, e);
  if (cov && st.covBase == null && now - st.t0 > 5000) st.covBase = cov.pct;
  derived = { list, links: silent ? [] : meshLinks(list, e), cov, paths, silent };
  evalAlarms(now);
  // "Known" = the operator has acknowledged every alarm behind this unit's current condition.
  for (const u of list) {
    u.known = u.status === 'LOST' ? !!alarms.get(`lost:${u.cause || u.id}`)?.acked
      : u.status === 'DEGRADED' && u.reasons.every((r) => alarms.get(`deg:${u.id}:${r}`)?.acked);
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
  const l = derived.list;
  if (derived.silent && st.lastMsg) add('src', 'bad', 'DATA SOURCE SILENT — PICTURE IS NOT CURRENT', { logged: true });
  for (const u of l) {
    if (u.status === 'LOST' && !u.cause) {   // consequential losses are folded into their root cause
      const kids = l.filter((k) => k.status === 'LOST' && k.cause === u.id).map((k) => k.id);
      add(`lost:${u.id}`, 'bad', kids.length ? `${u.id} LOST — ${kids.length} DOWNSTREAM CUT OFF (${kids.join(', ')})` : `${u.id} LOST`);
    }
    if (u.status === 'DEGRADED') for (const r of u.reasons) add(`deg:${u.id}:${r}`, 'warn', `${u.id} ${r}`, { delay: UI.alarmOnDelayMs });
  }
  for (const o of st.orders.values()) if (o.state === 'UNCONFIRMED') add(`ord:${o.unitId}`, 'warn', `${o.unitId} ORDER UNCONFIRMED — UNIT LOST`, { logged: true });
  if (st.cond.jammer) add('jam', 'bad', `RF JAMMING ACTIVE — ${JAMMERS.map((j) => j.id).join(', ')}`);
  if (st.cond.gpsJam) add('gps', 'warn', 'GPS JAMMED — UAV POSITIONS ESTIMATED');
  if (feed.on && feed.state && feed.state !== 'up') add('feed', 'warn', FEED_MSG[feed.state][0]);
  const c = derived.cov;
  if (c && st.covBase != null) {
    const drop = st.covBase - c.pct;
    if (drop >= UI.covDropWarn || (alarms.get('cov')?.active && drop >= UI.covDropClear)) add('cov', drop >= UI.covDropBad ? 'bad' : 'warn', `PRED COVERAGE DOWN ${drop} PTS (${st.covBase}% → ${c.pct}%)`, { logged: true });
  }
  for (const a of [...alarms.values()]) {
    if (!a.active || want.has(a.key)) continue;
    const unit = /^(deg|lost|ord):([^:]+)/.exec(a.key);
    // While the source is silent nothing is known to have cleared: hold unit and coverage alarms as they are.
    if (derived.silent && (unit || a.key === 'cov')) want.set(a.key, { sev: a.sev, text: a.text });
    // A caution on a unit that has since been lost is superseded by the LOST alarm, not "cleared".
    else if (unit && unit[1] === 'deg' && st.units.get(unit[2])?.status === 'LOST') alarms.delete(a.key);
  }
  for (const [key, w] of want) {
    let a = alarms.get(key);
    if (!a || !a.active) {
      if (w.delay) {
        if (!pendingAlarm.has(key)) pendingAlarm.set(key, now);
        if (now - pendingAlarm.get(key) < w.delay) continue;
      }
      if (!a) { a = { key, n: 0 }; alarms.set(key, a); }
      Object.assign(a, { sev: w.sev, text: w.text, since: now, acked: false, active: true, logged: !!w.logged });
      a.n++;
      if (w.logged) log('ALM', w.text, w.sev);
    } else {
      if (w.sev === 'bad' && a.sev !== 'bad') a.acked = false;   // escalation needs a fresh look
      a.sev = w.sev; a.text = w.text;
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
function raiseEvent(key, sev, text) {
  alarms.set(key, { key, sev, text, since: Date.now(), acked: false, active: false, event: true, n: 1 });
  schedule();
}
const sortedAlarms = () => [...alarms.values()].sort((a, b) => (a.sev === 'bad' ? 0 : 1) - (b.sev === 'bad' ? 0 : 1) || b.since - a.since);
function ack(key) {
  const a = alarms.get(key); if (!a || a.acked) return;
  a.acked = true;
  log('ALM', `ACK: ${a.text}`);
  if (key === 'cov' && derived.cov) st.covBase = derived.cov.pct;   // operator accepts the new level
  if (!a.active) alarms.delete(key);
}
function ackTop() { const a = sortedAlarms().find((x) => !x.acked); if (a) { ack(a.key); refresh(); } }
function ackAll() { for (const a of sortedAlarms()) ack(a.key); refresh(); }

function renderAlarms() {
  const list = sortedAlarms(), unack = list.filter((a) => !a.acked);
  const top = unack.some((a) => a.sev === 'bad') ? 'bad' : 'warn';
  setHtml($('alarmHead'), !list.length ? '<span>ALARMS <b>NONE</b></span>'
    : `<span>ALARMS <b class="${unack.length ? top : ''}">${unack.length ? `${unack.length} UNACK` : 'ALL ACKED'}</b> / ${list.length}</span>` +
      (unack.length ? '<button type="button" data-ackall title="Acknowledge all (Shift+K)">ACK ALL <kbd>⇧K</kbd></button>' : ''));
  const first = unack[0];
  setHtml($('alarmList'), list.map((a) => `<li class="${a.sev} ${a.acked ? 'ack' : 'unack'}${a.active || a.event ? '' : ' cleared'}">
    <i class="mk"></i><span class="t">${hms(new Date(a.since))}</span>
    <span class="tx">${esc(a.text)}${a.n > 1 ? ` ×${a.n}` : ''}${a.active || a.event ? '' : ' — CLEARED'}</span>
    ${a.acked ? '<span></span>' : `<button type="button" data-ack="${esc(a.key)}" title="Acknowledge">ACK${a === first ? ' <kbd>K</kbd>' : ''}</button>`}</li>`).join(''));
}
$('alarms').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.ack) ack(b.dataset.ack); else ackAll();
  refresh();
});

// ---------- rendering ----------
let pending = false;
function schedule() { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; refresh(); }); } }

function refresh() {
  derive();
  renderTop(); renderAlarms(); renderUnits(); renderCov(); renderDeploy(); drawMap();
}

function drawMap() {
  map.render({
    units: derived.list, byId: st.units, links: derived.links, paths: derived.paths, cov: derived.cov,
    selId: st.sel, layers: st.layers, meshPrimary: st.cond.starlinkOff || !source.sim,
    orders: [...st.orders.values()], deploy: st.deploy, ao: st.ao, aoDraw: st.aoDraw, env: env(), night: st.night,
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
  let h = derived.silent ? '<span>NODES <b>NO DATA</b></span>' : `<span>NODES <b class="${up < l.length ? 'bad' : ''}">${up}/${l.length} ONLINE</b></span>`;
  if (al.length) h += `<span>ALARMS <b class="${unack.length ? (unack.some((a) => a.sev === 'bad') ? 'bad' : 'warn') : ''}">${unack.length ? `${unack.length} UNACK` : `${al.length} ACKED`}</b></span>`;
  if (source.sim) h += `<span>UAV LINK VIA <b>${st.cond.starlinkOff ? 'MESH' : 'STARLINK, MESH ON STANDBY'}</b></span>`;
  if (st.cond.stealth) h += '<span>BEACONS <b>OFF, REPORTS EVERY 5 S</b></span>';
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
      : u.status === 'STALE' ? `<span class="st warn">NO DATA${age}</span>`
      : u.status === 'DEGRADED' ? `<span class="st warn"><em>${u.reason}</em>${age}</span>`
      : now - u.recoveredAt < RECOVER_MS ? `<span class="st"><b${recovering(u.recoveredAt, now)}>RESTORED</b></span>` : `<span class="st">${age}</span>`;
    const more = !open ? '' : `<div class="kv">${f('RSSI', local ? 'LOCAL' : `${u.rssi} dBm`)}${f('LQI', local ? '--' : u.lqi)}${f('LOSS', `<b class="${u.loss > UI.highLoss ? 'warn' : ''}">${u.loss.toFixed(1)}%</b>`)}</div>
      <div class="kv">${f('RX', u.rx)}${f('HOPS', Math.max(0, u.via.length - 1))}${f('SEEN', `<b class="${u.status === 'LOST' ? 'bad' : ''}">${secs(u.age)}</b>`)}</div>
      <div class="kv">${f('MODE', esc(u.mode))}${f('BAND', esc(u.band))}${f('ALT', `${u.alt} m AGL`)}</div>
      <div class="kv">${f('IMU', esc(u.imu))}${f('FIX', u.fix === 'MESH' ? `<b class="warn">MESH ±${u.epe}m</b>` : 'GPS')}${f('VIA', u.via.length > 1 ? esc(u.via[u.via.length - 2]) : '--')}</div>`;
    setHtml(li.firstChild, `<div class="l1"><span class="cs">${esc(u.id)}</span><span class="ty">${ROLES[u.role].label}</span>${tag}</div>
      <div class="l2">${f('BATT', batt)}${f('LAT', local ? '--' : `${u.rtt}ms`)}<span class="gr">${gridRef(u.x, u.y)}${u.fix === 'MESH' ? ' EST' : ''}</span></div>${more}`);
    const o = st.orders.get(u.id);
    setHtml(li.lastChild, !o ? '' : `<i>ORDER</i><span>→ ${gridRef(o.x, o.y)}</span>` +
      (o.state === 'UNCONFIRMED' ? '<b class="warn">UNCONFIRMED</b><button type="button" data-clear title="Unit lost: it may or may not be executing this order. Remove it from the display.">CLEAR</button>'
        : o.state === 'ABORTING' ? '<b>ABORTING</b>'
        : `<b>${o.state || 'QUEUED'}</b><button type="button" data-abort title="Tell the unit to drop this order">ABORT ORDER</button>`));
  }
}

// Predicted coverage readout for the AO. Numbers are neutral; colour only when coverage fell below the accepted level.
function renderCov() {
  const c = derived.cov;
  let h;
  if (!st.ao.length) h = '<span><i>PRED COVERAGE</i><b>AO NOT SET</b></span><span class="dim">DRAW ONE WITH SET AO (A)</span>';
  else if (!c) h = `<span><i>PRED COVERAGE</i><b>NO DATA</b></span><span class="dim">${st.grid.n} CELLS NOT RATED</span>`;
  // Counts are cells of the AO.
  else {
    const drop = st.covBase == null ? 0 : st.covBase - c.pct, a = alarms.get('cov');
    const cls = a && a.active ? a.sev : '';
    h = `<span><i>PRED COVERAGE</i><b class="big ${cls}">${c.pct}%</b>${cls ? ` <b class="${cls}">▼${drop} FROM ${st.covBase}%</b>` : ''}</span>` +
      `<span><i>NO LINK</i><b>${c.none}</b>/${c.total}</span><span><i>MARGINAL</i><b>${c.marginal}</b></span>` +
      (c.jammed ? `<span><i>JAMMED</i><b class="bad">${c.jammed}</b></span>` : '');
  }
  setHtml($('covText'), h);
  for (const b of $('covstat').querySelectorAll('[data-cell]')) b.setAttribute('aria-pressed', String(+b.dataset.cell === st.cell));
}
$('covHelp').innerHTML = `<b>PRED COVERAGE</b> is a prediction, not a measurement: the share of cells inside the AO where a UAV at ${R.refRxAlt} m AGL should have a link.<br>
  Each cell is rated at its centre: the best relay's received level (TX power, antenna gain, path loss over distance, height advantage of balloons) minus receiver sensitivity, minus any jamming loss. That is the link margin.<br>
  <b>GOOD</b> ≥ ${CV.goodMargin} dB, no tint. <b class="warn">MARGINAL</b> ${CV.minMargin}–${CV.goodMargin} dB, yellow dots. <b class="bad">NO LINK</b> below ${CV.minMargin} dB, red hatch. <b class="bad">JAMMED</b> = jammer costs ≥ ${CV.jamDegrade} dB, cross-hatch.<br>
  Only relays that are online and reach the ground station count. Cells outside the AO are not rated. The percentage turns yellow or red when it falls ${UI.covDropWarn} / ${UI.covDropBad} points below the level last accepted.`;
$('covstat').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.cell) setCell(+b.dataset.cell);
  else { $('covHelp').hidden = !$('covHelp').hidden; b.setAttribute('aria-expanded', String(!$('covHelp').hidden)); }
});

// ---------- area of operations ----------
const SECTOR_BOUNDS = { x0: 0, y0: 0, x1: S.w, y1: S.h };
function setAo(pts, { save = true, refit = true } = {}) {
  st.ao = pts;
  st.grid = aoGrid(pts, st.cell);
  st.covBase = null;
  if (save) try { localStorage.setItem('c2.ao', JSON.stringify(pts.map((p) => { const g = toGeo(p.x, p.y); return [+g.lat.toFixed(6), +g.lon.toFixed(6)]; }))); } catch { /* storage unavailable */ }
  map.setBounds(pts.length >= 3 ? { x0: Math.min(...pts.map((p) => p.x)), x1: Math.max(...pts.map((p) => p.x)), y0: Math.min(...pts.map((p) => p.y)), y1: Math.max(...pts.map((p) => p.y)) } : SECTOR_BOUNDS, refit);
  if (started) refresh();
}
function setCell(m) {
  st.cell = m; st.grid = aoGrid(st.ao, m); st.covBase = null;
  try { localStorage.setItem('c2.cell', String(m)); } catch { /* storage unavailable */ }
  refresh();
}
// Why a polygon cannot be used as an AO, or '' if it can.
function aoProblem(pts) {
  if (pts.length < 3) return 'NEEDS AT LEAST 3 POINTS';
  const cross = (a, b, c) => (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
  const hit = (a, b, c, d) => cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0;
  const n = pts.length;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    if (j === i + 1 || (i === 0 && j === n - 1)) continue;   // neighbours share a corner
    if (hit(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n])) return 'OUTLINE CROSSES ITSELF';
  }
  if (aoGrid(pts, st.cell).n < 4) return `TOO SMALL OR A LINE: UNDER 4 CELLS OF ${st.cell} M`;
  return '';
}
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
function startAo() { if (st.deploy) cancelDeploy(); st.aoDraw = { pts: [], hover: null }; aoMsg(''); syncAoUi(); $('toolHint').focus(); drawMap(); }
function cancelAo() { st.aoDraw = null; syncAoUi(); drawMap(); }
function aoMsg(t) { $('aoMsg').textContent = t; }
function finishAo() {
  const d = st.aoDraw; if (!d) return;
  const bad = aoProblem(d.pts);
  if (bad) { aoMsg(`AO REJECTED: ${bad}`); log('SYS', `AO REJECTED — ${bad}`, 'warn'); return; }
  st.aoDraw = null; syncAoUi();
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
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
}
$('toolHint').tabIndex = -1;
$('aoDone').addEventListener('click', finishAo);
$('aoClear').addEventListener('click', clearAo);
$('aoMgrs').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  e.preventDefault();
  const el = e.currentTarget, p = parseMgrs(el.value);
  el.classList.toggle('err', !p);
  if (!p) { aoMsg('NOT A VALID MGRS REFERENCE IN THIS ZONE'); return; }
  st.aoDraw.pts.push(p); el.value = ''; aoMsg(''); drawMap();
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
      const cls = c.state === 'NO ACK' ? 'bad' : c.state === 'QUEUED' ? 'dim' : '';
      const label = c.state === 'ACK' ? `ACK ✓✓ ${c.rtt}ms` : c.state === 'SENT' ? 'SENT ✓' : c.state;
      state = `<span class="state ${cls}">${label}</span>`;
    }
    const rec = e.cls === 'recover' ? recovering(e.t.getTime(), now) : e.cls ? ` class="${e.cls}"` : '';
    return `<li class="${e.cmd ? 'cmd' : ''}"><span class="t">${hms(e.t)}</span><span class="k">${e.kind}</span><span${rec}>${text}${state}</span></li>${dayRow}`;
  }).join('');
}

// ---------- deploy ----------
const deployables = () => derived.list.filter((u) => ROLES[u.role].deployable);

function startDeploy(pt = null) {
  if (st.aoDraw) cancelAo();
  const sel = st.units.get(st.sel);
  st.deploy = { unitId: sel && ROLES[sel.role].deployable ? sel.id : null, hover: null, pt, cov: null, route: null, armed: false };
  $('dpMgrs').value = pt ? mgrs(pt.x, pt.y) : ''; $('dpMgrs').classList.remove('err');
  syncDeployUi(); refresh();
  $('deploy').focus();
}
function cancelDeploy() { st.deploy = null; syncDeployUi(); refresh(); }
function syncDeployUi() {
  $('deploy').hidden = !st.deploy;
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
  $('btnDeploy').setAttribute('aria-pressed', String(!!st.deploy));
  $('bottom').classList.toggle('deploying', !!st.deploy);
}
// Any change to the order disarms it.
function setDeployUnit(id) { st.deploy.unitId = id; st.deploy.armed = false; refresh(); }
function setDeployPt(pt) {
  const d = st.deploy;
  d.pt = pt; d.hover = null; d.armed = false;
  $('dpMgrs').value = mgrs(pt.x, pt.y); $('dpMgrs').classList.remove('err');
  refresh();
}

function previewCoverage() {
  const d = st.deploy, pt = d.pt || d.hover, u = st.units.get(d.unitId);
  d.cov = null; d.route = null;
  if (!u || !pt) return;
  const moved = derived.list.map((n) => (n.id === u.id ? { ...n, x: pt.x, y: pt.y, up: true } : n));
  d.route = routes(moved, env()).get(u.id) || null;   // predicted uplink at the planned position
  if (ROLES[u.role].relay && derived.cov) d.cov = coverage(moved, st.grid, env());
}
// Why this order needs a deliberate second step, or ''.
function deployRisk(d) {
  if (!d.unitId || !d.pt) return '';
  if (!d.route) return 'NO LINK AT POSITION';
  if (d.cov && derived.cov && (d.cov.pct < derived.cov.pct || d.cov.none > derived.cov.none)) return 'COVERAGE DROPS';
  return '';
}

function renderDeploy() {
  const d = st.deploy; if (!d) return;
  const u = st.units.get(d.unitId), pt = d.pt || d.hover, cur = derived.cov;
  const list = deployables(), ids = list.map((x) => x.id).join(',');
  const chips = $('dpChips');
  if (chips._ids !== ids) { chips.innerHTML = list.map((x, i) => `<button type="button" data-unit="${esc(x.id)}"><sup>${i + 1}</sup>${esc(x.id)}</button>`).join(''); chips._ids = ids; }
  for (const b of chips.children) b.setAttribute('aria-pressed', String(b.dataset.unit === d.unitId));
  setHtml($('dpNote'), d.pt ? '' : d.hover ? `${gridRef(d.hover.x, d.hover.y)} CLICK TO SET` : $('dpMgrs').classList.contains('err') ? '<span class="bad">NOT A VALID MGRS IN THIS SECTOR</span>' : '');
  let dist = '--', cov = '--', link = '--';
  if (pt && u) {
    const m = Math.hypot(pt.x - u.x, pt.y - u.y), brg = (Math.atan2(pt.x - u.x, pt.y - u.y) * 180 / Math.PI + 360) % 360;
    dist = `${(m / 1000).toFixed(1)} km  BRG ${String(Math.round(brg)).padStart(3, '0')}° GRID`;
    if (d.cov && cur) {
      const dc = d.cov.none - cur.none;
      cov = `${cur.pct}% → <b class="${d.cov.pct < cur.pct ? 'bad' : ''}">${d.cov.pct}%</b>  NO LINK ${cur.none} → <b class="${dc > 0 ? 'bad' : ''}">${d.cov.none}</b> (${dc > 0 ? '+' : dc < 0 ? '−' : ''}${Math.abs(dc)})`;
    } else cov = `<span class="dim">${ROLES[u.role].relay ? 'NOT RATED' : 'NO CHANGE (END NODE)'}</span>`;
    const r = d.route;
    if (!r) link = '<b class="bad">NO LINK AT POSITION</b>';
    else {
      const weak = r.lastMargin < R.goodMargin;
      link = `VIA ${esc(r.path[r.path.length - 2])}  ${Math.round(r.lastRssi)} dBm  <b class="${weak ? 'warn' : ''}">${weak ? 'WEAK' : 'OK'}</b>  ${r.path.length - 1} HOP`;
    }
  }
  setHtml($('dpDist'), dist); setHtml($('dpCov'), cov); setHtml($('dpLink'), link);
  // Normal order: SEND with a read-back. Risky order: ARM first (separate control), then SEND.
  const ready = !!(u && d.pt), risk = ready ? deployRisk(d) : '';
  if (d.armed && d.armedFor !== risk) d.armed = false;
  const arm = $('dpArm'), send = $('dpSend');
  arm.hidden = !risk;
  arm.setAttribute('aria-pressed', String(d.armed));
  arm.textContent = d.armed ? `ARMED — ${risk}` : `ARM — ${risk}`;
  send.disabled = !ready || (!!risk && !d.armed);
  send.textContent = ready ? `SEND — ${u.id} → ${mgrs(d.pt.x, d.pt.y)}` : 'SEND';
}

function confirmDeploy() {
  const d = st.deploy; if (!d || !d.pt || !d.unitId) return;
  if (deployRisk(d) && !d.armed) return;
  const u = st.units.get(d.unitId), seq = ++st.seq, g = toGeo(d.pt.x, d.pt.y);
  const cmd = { seq, unitId: u.id, kind: 'WAYPOINT', state: 'QUEUED', rtt: null };
  st.cmds.set(seq, cmd);
  st.orders.set(u.id, { unitId: u.id, x: d.pt.x, y: d.pt.y, seq, acked: false, state: 'QUEUED' });
  log('CMD', `#${p4(seq)} WAYPOINT ${u.id} → ${mgrs(d.pt.x, d.pt.y)}${d.armed ? ` (ARMED: ${d.armedFor})` : ''}`, '', cmd);
  st.sel = u.id;
  source.send({ typ: 'WAYPOINT', dst: u.id, seq, lat: g.lat, lon: g.lon });
  cancelDeploy();
  $('btnDeploy').focus();
}
function abortOrder(id) {
  const o = st.orders.get(id); if (!o || o.state === 'ABORTING') return;
  const seq = ++st.seq, cmd = { seq, unitId: id, kind: 'ABORT', state: 'QUEUED', rtt: null };
  st.cmds.set(seq, cmd);
  o.state = 'ABORTING';
  log('CMD', `#${p4(seq)} ABORT ORDER ${id}`, '', cmd);
  source.send({ typ: 'ABORT', dst: id, seq });
  refresh();
}
function clearOrder(id) {
  if (!st.orders.delete(id)) return;
  log('SYS', `ORDER FOR ${id} CLEARED BY OPERATOR`);
  refresh();
}
$('deploy').tabIndex = -1;
$('dpChips').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setDeployUnit(b.dataset.unit); });
$('dpArm').addEventListener('click', () => { const d = st.deploy; d.armed = !d.armed; d.armedFor = deployRisk(d); renderDeploy(); });
$('dpSend').addEventListener('click', confirmDeploy);
$('dpCancel').addEventListener('click', cancelDeploy);
$('dpMgrs').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  e.preventDefault();
  const el = e.currentTarget, p = parseMgrs(el.value);
  const ok = !!p && inSector(p.x, p.y);
  el.classList.toggle('err', !ok);
  if (ok) setDeployPt(p); else { st.deploy.pt = null; st.deploy.armed = false; refresh(); }
});

// ---------- interop: export files and live feed ----------
const snap = () => snapshot({ units: derived.list, ao: st.ao, cov: derived.cov || coverage([], aoGrid([], st.cell)), jammers: env().jammers, sim: source.sim });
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
$('exportMenu').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { exportAs(b.dataset.fmt); showExport(false); $('btnExport').focus(); } });
document.addEventListener('pointerdown', (e) => { if (!$('exportMenu').hidden && !e.target.closest('#exportMenu, #btnExport')) showExport(false); });

// FEED: post the picture to the local bridge once a second; it relays CoT to TAK and serves GeoJSON.
// Simulated units are never transmitted unless the page was opened with ?simfeed=1.
const feed = { on: false, state: null, timer: null, lostSent: new Set() };
const FEED_MSG = {
  up: ['FEED UP — COT TO 239.2.3.1:6969, GEOJSON ON :5191', ''],
  unreachable: ['FEED: BRIDGE NOT REACHABLE — START bridge/cot_bridge.py', 'warn'],
  forbidden: [`FEED: BRIDGE REFUSED THIS PAGE (403) — START IT WITH --origin ${location.origin}`, 'warn'],
  multicast: ['FEED: BRIDGE UP BUT MULTICAST SEND FAILED — CHECK NETWORK / --iface (GEOJSON STILL SERVED)', 'warn'],
  error: ['FEED: BRIDGE ANSWERED WITH AN ERROR', 'warn'],
};
async function feedTick() {
  const s = snap();
  // A lost unit is sent once more (so receivers see it marked LOST), then left to go stale.
  const cot = [];
  for (const e of toCoTEvents(s, { staleS: FEED.staleS })) {
    if (!e.lost) feed.lostSent.delete(e.uid);
    else if (feed.lostSent.has(e.uid)) continue;
    else feed.lostSent.add(e.uid);
    cot.push(e.xml);
  }
  let state;
  try {
    const r = await fetch(FEED.url, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ cot, geojson: toGeoJSON(s, { cells: 'degraded' }) }) });
    state = r.ok ? 'up' : r.status === 403 ? 'forbidden' : r.status === 502 ? 'multicast' : 'error';
  } catch { state = 'unreachable'; }
  if (!feed.on) return;
  if (state !== feed.state) log('SYS', FEED_MSG[state][0], state === 'up' && feed.state ? 'recover' : FEED_MSG[state][1]);
  feed.state = state;
  $('btnFeed').classList.toggle('down', state !== 'up');
}
function setFeed(on) {
  if (on && source.sim && !params.get('simfeed')) {
    log('SYS', 'FEED BLOCKED: SIMULATED DATA IS NOT TRANSMITTED — OPEN WITH ?simfeed=1 TO OVERRIDE (SENT AS SIM-...)', 'warn');
    return;
  }
  feed.on = on; feed.state = null; feed.lostSent.clear();
  clearInterval(feed.timer);
  $('btnFeed').setAttribute('aria-pressed', String(on)); $('btnFeed').classList.remove('down');
  if (on) { feedTick(); feed.timer = setInterval(feedTick, FEED.periodMs); } else log('SYS', 'FEED OFF');
}
$('btnFeed').addEventListener('click', () => setFeed(!feed.on));
if (source.sim && !params.get('simfeed')) $('btnFeed').title = 'Blocked for simulated data. Open the page with ?simfeed=1 to transmit SIM- prefixed units.';

// ---------- input ----------
const mapEl = $('map');
// POS readout (live grid reference under the cursor), grid step and a scale bar that tracks zoom.
function renderCursor() {
  const w = cursorPx && map.toWorld(cursorPx.px, cursorPx.py);
  const pos = w ? mgrs(w.x, w.y) : '--- -- ---- ----';
  const sat = map.satStatus();
  $('attrib').textContent = !st.layers.sat ? '' : sat === 'offline' ? 'IMAGERY OFFLINE — RETRYING' : IMAGERY.attribution;
  const k = map.scale();
  const len = [10000, 5000, 2000, 1000, 500, 200, 100, 50].find((m) => m * k <= 130) || 50;
  const lbl = len >= 1000 ? `${len / 1000} KM` : `${len} M`;
  setHtml($('cursor'), `<span><i>POS</i>${pos}</span><span><i>GRID</i>${map.gridStep() === 100 ? '100 M' : '1 KM'}</span><span class="scale"><b style="width:${Math.round(len * k)}px"></b>${lbl}</span>`);
}
const evPt = (e) => { const r = mapEl.getBoundingClientRect(); return { px: e.clientX - r.left, py: e.clientY - r.top }; };

mapEl.addEventListener('mousemove', (e) => {
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  cursorPx = { px, py }; renderCursor();
  if (st.aoDraw) { st.aoDraw.hover = w; drawMap(); }
  if (st.deploy && !st.deploy.pt) {
    st.deploy.hover = inSector(w.x, w.y) ? w : null;
    previewCoverage(); renderDeploy(); drawMap();
  }
});
mapEl.addEventListener('mouseleave', () => {
  cursorPx = null; renderCursor();
  if (st.aoDraw && st.aoDraw.hover) { st.aoDraw.hover = null; drawMap(); }
  if (st.deploy && st.deploy.hover) { st.deploy.hover = null; previewCoverage(); renderDeploy(); drawMap(); }
});
mapEl.addEventListener('click', (e) => {
  if (map.consumeDrag()) return;   // end of a pan
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  const hit = map.pick(px, py, derived.list);
  if (st.aoDraw) {
    const pts = st.aoDraw.pts, near = (p) => { const s = map.toScreen(p.x, p.y); return Math.hypot(s.x - px, s.y - py) < 9; };
    if (pts.length >= 3 && near(pts[0])) finishAo();          // click the first point to close
    else if (!pts.length || !near(pts[pts.length - 1])) { pts.push(w); aoMsg(''); drawMap(); }
    return;
  }
  if (st.deploy) {
    if (!st.deploy.unitId && hit && ROLES[hit.role].deployable) setDeployUnit(hit.id);
    else if (inSector(w.x, w.y)) setDeployPt(w);
    return;
  }
  st.sel = hit ? hit.id : null; st.expanded = st.sel;
  refresh();
  rowEls.get(st.sel)?.scrollIntoView({ block: 'nearest' });
});
mapEl.addEventListener('dblclick', () => { if (st.aoDraw) finishAo(); });
mapEl.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  if (st.aoDraw) return;
  const { px, py } = evPt(e), w = map.toWorld(px, py);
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
  if (e.target.closest('[data-abort]')) abortOrder(li.dataset.id);
  else if (e.target.closest('[data-clear]')) clearOrder(li.dataset.id);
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
  document.querySelector(`[data-cond="${k}"]`).setAttribute('aria-pressed', String(v));
  if (!quiet) log('SYS', COND_LOG[k][v ? 0 : 1], v && k !== 'stealth' ? 'warn' : '');
  schedule();
}
for (const b of document.querySelectorAll('[data-cond]')) {
  setCond(b.dataset.cond, st.cond[b.dataset.cond], true);
  b.addEventListener('click', () => setCond(b.dataset.cond, !st.cond[b.dataset.cond]));
}

const PAN = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
window.addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const field = e.target.closest?.('input, textarea, select'), button = e.target.closest?.('button');
  if (e.key === 'Escape') {
    if (!$('exportMenu').hidden) showExport(false);
    else if (st.aoDraw) cancelAo();
    else if (st.deploy) cancelDeploy();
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
  const key = e.key.toLowerCase();
  if (key === 'd') { st.deploy ? cancelDeploy() : startDeploy(); }
  else if (key === 'a') { st.aoDraw ? cancelAo() : startAo(); }
  else if (key === 'k') { e.shiftKey ? ackAll() : ackTop(); }
  else if (key === 'n') setNight(!st.night);
  else if (key === 'f') map.fit();
  else if (e.key === '+' || e.key === '=') map.zoomBy(1.6);
  else if (e.key === '-' || e.key === '_') map.zoomBy(1 / 1.6);
  else if (PAN[e.key]) { e.preventDefault(); map.panBy(PAN[e.key][0] * 90, PAN[e.key][1] * 90); }
  else if (st.deploy && /^[1-9]$/.test(e.key)) { const u = deployables()[+e.key - 1]; if (u) setDeployUnit(u.id); }
});

// ---------- start ----------
$('sector').textContent = `${S.name}  ${mgrs(S.w / 2, S.h / 2).slice(0, 6)}`;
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
window.__c2 = { st, source, map, alarms, derived: () => derived, snap, exports: { toCoT, toCoTFile, toGeoJSON, toKML } };
