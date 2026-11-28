// Wiring: data source -> unit store -> panel / map / log. Deploy flow lives here.
import { SECTOR as S, RADIO as R, ROLES, ROLE_ORDER, UI, IMAGERY } from './config.js';
import { toLocal, toGeo, gridRef, mgrs, inSector } from './geo.js';
import { meshLinks, coverage, linkBetween, routes } from './model.js';
import { createMap } from './map.js';
import { SimSource } from './sim.js';
import { SerialSource } from './serial.js';

const params = new URLSearchParams(location.search);
const source = params.get('src') === 'serial' ? new SerialSource() : new SimSource();
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const st = {
  units: new Map(),
  sel: null,
  expanded: null,          // unit row showing full telemetry (one at a time)
  layers: { cov: true, links: true, sat: true },
  cond: { starlinkOff: true, gpsJam: false, stealth: false },
  deploy: null,            // { unitId, hover, pt, cov }
  orders: new Map(),       // unitId -> { unitId, x, y, seq }
  cmds: new Map(),         // seq -> { seq, unitId, x, y, state, rtt }
  log: [],
  seq: 0,
  t0: Date.now(),
};
let derived = { list: [], links: [], cov: coverage([]), paths: [] };
let cursorPx = null, started = false;
const map = createMap($('map'), { onView: () => { if (started) renderCursor(); } });

// ---------- store ----------
function onMsg(m) {
  if (m.typ === 'TELEMETRY') {
    let u = st.units.get(m.src);
    if (!u) { u = { id: m.src, rx: 0, seqs: [], status: 'OK', reason: '', recoveredAt: 0 }; st.units.set(m.src, u); }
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
    setCmd(m.seq, 'SENT');
  } else if (m.typ === 'ACK') {
    const c = setCmd(m.seq, 'ACK', m.rtt);
    const o = c && st.orders.get(c.unitId);
    if (o && o.seq === c.seq) o.acked = true;
  } else if (m.typ === 'NACK') {
    const c = setCmd(m.seq, 'NO ACK');
    if (c && st.orders.get(c.unitId)?.seq === c.seq) st.orders.delete(c.unitId);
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
  if (st.log.length > 200) st.log.pop();
  renderLog();
}

const natural = (a, b) => ROLE_ORDER.indexOf(a.role) - ROLE_ORDER.indexOf(b.role) || a.id.localeCompare(b.id, 'en', { numeric: true });

function derive() {
  const now = Date.now();
  const list = [...st.units.values()].sort(natural);
  for (const u of list) {
    const thr = st.cond.stealth && u.role !== 'UAV' ? UI.staleStealthMs : UI.staleMs;
    const lost = now - u.lastSeen > thr;
    u.up = !lost;
    const span = u.seqs.length > 1 ? u.seqs[u.seqs.length - 1] - u.seqs[0] + 1 : 0;
    u.loss = span > 0 ? Math.max(0, (1 - u.seqs.length / span) * 100) : 0;
  }
  for (const u of list) {
    const reasons = [];
    if (u.up) {
      if (u.batt != null && u.batt < UI.lowBatt) reasons.push('LOW BATT');
      let min = Infinity;
      for (let i = 1; i < u.via.length; i++) {
        const a = st.units.get(u.via[i - 1]), b = st.units.get(u.via[i]);
        if (a && b) min = Math.min(min, linkBetween(a, b).margin);
      }
      if (min < R.goodMargin) reasons.push('WEAK LINK');
      if (u.loss > UI.highLoss && u.seqs.length >= 20) reasons.push('HIGH LOSS');
    }
    const status = !u.up ? 'LOST' : reasons.length ? 'DEGRADED' : 'OK';
    if (status === 'OK' && u.status !== 'OK' && now - st.t0 > 8000) u.recoveredAt = now;
    const reason = !u.up ? 'LOST' : reasons.length > 1 ? `${reasons[0]} +${reasons.length - 1}` : reasons[0] || '';
    if (now - st.t0 > 8000 && (status !== u.status || reason !== u.reason)) {
      log('NET', `${u.id} ${status === 'OK' ? 'RESTORED' : reason}`, status === 'LOST' ? 'bad' : status === 'DEGRADED' ? 'warn' : 'recover');
    }
    u.status = status; u.reason = reason;
  }
  const paths = [];
  for (const u of list) {
    if (!u.up || u.via.length < 2) continue;
    if (u.role === 'UAV' || u.id === st.sel) paths.push({ ids: u.via, sel: u.id === st.sel });
  }
  paths.sort((a, b) => a.sel - b.sel);
  // Orders are complete once the unit reports from the planned position.
  for (const o of [...st.orders.values()]) {
    const u = st.units.get(o.unitId); if (!u) continue;
    const d = Math.hypot(u.x - o.x, u.y - o.y);
    if (o.acked && d < (u.role === 'UAV' ? 450 : 60)) {
      st.orders.delete(o.unitId);
      log('NET', `${u.id} ON STATION ${gridRef(o.x, o.y)}`);
    }
  }
  derived = { list, links: meshLinks(list), cov: coverage(list), paths };
  if (st.deploy) previewCoverage();
}

// ---------- rendering ----------
let pending = false;
function schedule() { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; refresh(); }); } }

function refresh() {
  derive();
  renderTop(); renderUnits(); renderCov(); renderDeploy(); drawMap();
}

function drawMap() {
  map.render({
    units: derived.list, byId: st.units, links: derived.links, paths: derived.paths, cov: derived.cov,
    selId: st.sel, layers: st.layers, meshPrimary: st.cond.starlinkOff,
    orders: [...st.orders.values()], deploy: st.deploy,
  });
}

const z2 = (n) => String(n).padStart(2, '0');
const hms = (d) => `${z2(d.getUTCHours())}:${z2(d.getUTCMinutes())}:${z2(d.getUTCSeconds())}Z`;

// A value that just went from bad back to good shows green for a few seconds, then fades to white.
const RECOVER_MS = 6000;
const recovering = (t, now) => (t && now - t < RECOVER_MS ? ` class="recover" style="animation-delay:-${((now - t) / 1000).toFixed(1)}s"` : '');

function renderTop() {
  const l = derived.list, up = l.filter((u) => u.up).length;
  const lost = l.length - up, caution = l.filter((u) => u.status === 'DEGRADED').length;
  const c = st.cond;
  let h = `<span>NODES <b class="${lost ? 'bad' : ''}">${up}/${l.length} ONLINE</b></span>`;
  if (caution) h += `<span><b class="warn">${caution} CAUTION</b></span>`;
  h += `<span>DATA LINK <b>${c.starlinkOff ? 'MESH' : 'STARLINK, MESH ON STANDBY'}</b></span>`;
  if (c.gpsJam) h += `<span>POSITIONS <b class="warn">ESTIMATED FROM MESH</b></span>`;
  if (c.stealth) h += `<span>BEACONS <b>OFF, REPORTS EVERY 5 S</b></span>`;
  $('net').innerHTML = h;
  const d = new Date();
  $('utc').textContent = `${d.getUTCFullYear()}-${z2(d.getUTCMonth() + 1)}-${z2(d.getUTCDate())} ${hms(d)}`;
}

function renderUnits() {
  const now = Date.now(), l = derived.list;
  const n = (s) => l.filter((u) => u.status === s).length;
  const deg = n('DEGRADED'), lost = n('LOST');
  $('unitsHead').innerHTML = `<span>UNITS <b>${l.length}</b></span><span class="grow"></span>${deg ? `<span class="warn">${deg} CAUTION</span>` : ''}${lost ? `<span class="bad">${lost} LOST</span>` : ''}`;
  const f = (k, v) => `<span><i>${k}</i>${v}</span>`;
  $('units').innerHTML = l.map((u) => {
    const age = (now - u.lastSeen) / 1000;
    const local = u.via.length < 2 && u.role === 'GS';
    const cls = u.status === 'LOST' ? 'bad' : 'warn';
    const battCls = u.batt != null && u.batt < UI.lowBatt ? (u.batt < UI.critBatt ? 'bad' : 'warn') : '';
    const batt = u.batt == null ? 'EXT' : `<b class="${battCls}">${u.batt}%</b>`;
    const tag = u.status !== 'OK' ? `<span class="st ${cls}">${u.reason}</span>`
      : now - u.recoveredAt < RECOVER_MS ? `<span class="st"><b${recovering(u.recoveredAt, now)}>RESTORED</b></span>` : '<span class="st"></span>';
    const open = u.id === st.expanded;
    const more = !open ? '' : `<div class="kv">${f('RSSI', local ? 'LOCAL' : `${u.rssi} dBm`)}${f('LQI', local ? '--' : u.lqi)}${f('LOSS', `<b class="${u.loss > UI.highLoss ? 'warn' : ''}">${u.loss.toFixed(1)}%</b>`)}</div>
      <div class="kv">${f('RX', u.rx)}${f('HOPS', Math.max(0, u.via.length - 1))}${f('SEEN', `<b class="${u.up ? '' : 'bad'}">${age < 100 ? age.toFixed(1) : Math.round(age)}s</b>`)}</div>
      <div class="kv">${f('MODE', esc(u.mode))}${f('BAND', esc(u.band))}${f('ALT', `${u.alt}m`)}</div>
      <div class="kv">${f('IMU', esc(u.imu))}${f('FIX', u.fix === 'MESH' ? `<b class="warn">MESH ±${u.epe}m</b>` : 'GPS')}${f('VIA', u.via.length > 1 ? esc(u.via[u.via.length - 2]) : '--')}</div>`;
    return `<li class="${u.status}${u.id === st.sel ? ' sel' : ''}${open ? ' open' : ''}" data-id="${esc(u.id)}">
      <div class="l1"><span class="cs">${esc(u.id)}</span><span class="ty">${ROLES[u.role].label}</span>${tag}</div>
      <div class="l2">${f('BATT', batt)}${f('LAT', local ? '--' : `${u.rtt}ms`)}<span class="gr">${gridRef(u.x, u.y)}${u.fix === 'MESH' ? ' EST' : ''}</span></div>
      ${more}
    </li>`;
  }).join('');
}

function renderCov() {
  const c = derived.cov;
  const rdn = Math.round((c.redundant / c.total) * 100);
  $('covstat').innerHTML = `<span><i>COV</i>${c.pct}%</span><span><i>RDN</i>${rdn}%</span><span><i>GAPS</i><b class="bad" style="font-weight:400">${c.gaps}</b> / ${c.total} CELLS</span>`;
}

function renderLog() {
  const now = Date.now();
  $('logList').innerHTML = st.log.slice(0, 40).map((e) => {
    let text = esc(e.text), state = '';
    if (e.cmd) {
      const c = e.cmd;
      const cls = c.state === 'NO ACK' ? 'bad' : c.state === 'QUEUED' ? 'dim' : '';
      const label = c.state === 'ACK' ? `ACK ✓✓ ${c.rtt}ms` : c.state === 'SENT' ? 'SENT ✓' : c.state;
      state = `<span class="state ${cls}">${label}</span>`;
    }
    const rec = e.cls === 'recover' ? recovering(e.t.getTime(), now) : e.cls ? ` class="${e.cls}"` : '';
    return `<li class="${e.cmd ? 'cmd' : ''}"><span class="t">${hms(e.t)}</span><span class="k">${e.kind}</span><span${rec}>${text}${state}</span></li>`;
  }).join('');
}

// ---------- deploy ----------
const deployables = () => derived.list.filter((u) => ROLES[u.role].deployable);

function startDeploy(pt = null) {
  const sel = st.units.get(st.sel);
  st.deploy = { unitId: sel && ROLES[sel.role].deployable ? sel.id : null, hover: null, pt, cov: null };
  syncDeployUi(); refresh();
}
function cancelDeploy() { st.deploy = null; syncDeployUi(); refresh(); }
function syncDeployUi() {
  $('deploy').hidden = !st.deploy;
  $('mapwrap').classList.toggle('deploying', !!st.deploy);
  $('btnDeploy').setAttribute('aria-pressed', String(!!st.deploy));
}

function previewCoverage() {
  const d = st.deploy, pt = d.pt || d.hover, u = st.units.get(d.unitId);
  d.cov = null; d.route = null;
  if (!u || !pt) return;
  const moved = derived.list.map((n) => (n.id === u.id ? { ...n, x: pt.x, y: pt.y, up: true } : n));
  d.route = routes(moved).get(u.id) || null;   // predicted uplink at the planned position
  // A relay without an uplink serves nobody: preview it as contributing no coverage.
  if (ROLES[u.role].relay) d.cov = coverage(d.route ? moved : moved.map((n) => (n.id === u.id ? { ...n, up: false } : n)));
}

function renderDeploy() {
  const d = st.deploy; if (!d) return;
  const u = st.units.get(d.unitId), pt = d.pt || d.hover, cur = derived.cov;
  const chips = deployables().map((x, i) => `<button type="button" data-unit="${esc(x.id)}" aria-pressed="${x.id === d.unitId}"><sup>${i + 1}</sup>${esc(x.id)}</button>`).join('');
  let to = '<span class="dim">CLICK MAP</span>', dist = '--', cov = '--', link = '--';
  if (pt) to = `${gridRef(pt.x, pt.y)}${d.pt ? '' : ' <span class="dim">CLICK TO SET</span>'}`;
  if (pt && u) {
    const m = Math.hypot(pt.x - u.x, pt.y - u.y), brg = (Math.atan2(pt.x - u.x, pt.y - u.y) * 180 / Math.PI + 360) % 360;
    dist = `${(m / 1000).toFixed(1)} km  BRG ${String(Math.round(brg)).padStart(3, '0')}`;
    if (d.cov) {
      const dc = cur.gaps - d.cov.gaps;
      cov = `${cur.pct}% → <b class="${dc < 0 ? 'bad' : ''}">${d.cov.pct}%</b>  GAPS ${cur.gaps} → ${d.cov.gaps} (${dc > 0 ? '−' : '+'}${Math.abs(dc)})`;
    } else cov = '<span class="dim">NO CHANGE (END NODE)</span>';
    const r = d.route;
    if (!r) link = '<b class="bad">NO LINK AT POSITION</b>';
    else {
      const weak = r.lastRssi - R.sens < R.goodMargin;
      link = `VIA ${esc(r.path[r.path.length - 2])}  ${Math.round(r.lastRssi)} dBm  <b class="${weak ? 'warn' : ''}">${weak ? 'WEAK' : 'OK'}</b>  ${r.path.length - 1} HOP`;
    }
  }
  const html = `<h2>DEPLOY</h2>
    <div class="col"><div class="row"><i>UNIT</i><div class="chips">${chips}</div></div></div>
    <div class="col"><div class="row"><i>TO</i><span>${to}</span></div>
    <div class="row"><i>DIST</i><span>${dist}</span></div>
    <div class="row"><i>COV</i><span>${cov}</span></div>
    <div class="row"><i>LINK</i><span>${link}</span></div></div>
    <div class="act"><button type="button" class="primary" data-act="confirm" ${u && d.pt ? '' : 'disabled'}>CONFIRM <kbd>↵</kbd></button><button type="button" data-act="cancel">CANCEL <kbd>ESC</kbd></button></div>`;
  if (html !== renderDeploy.last) { $('deploy').innerHTML = html; renderDeploy.last = html; }
}

function confirmDeploy() {
  const d = st.deploy; if (!d || !d.pt || !d.unitId) return;
  const u = st.units.get(d.unitId), seq = ++st.seq, g = toGeo(d.pt.x, d.pt.y);
  const cmd = { seq, unitId: u.id, x: d.pt.x, y: d.pt.y, state: 'QUEUED', rtt: null };
  st.cmds.set(seq, cmd);
  st.orders.set(u.id, { unitId: u.id, x: d.pt.x, y: d.pt.y, seq, acked: false });
  log('CMD', `#${String(seq).padStart(4, '0')} WAYPOINT ${u.id} → ${gridRef(d.pt.x, d.pt.y)}`, '', cmd);
  st.sel = u.id;
  source.send({ typ: 'WAYPOINT', dst: u.id, seq, lat: g.lat, lon: g.lon });
  cancelDeploy();
}

// ---------- input ----------
const mapEl = $('map');
// POS readout (live grid reference under the cursor), grid step and a scale bar that tracks zoom.
function renderCursor() {
  const w = cursorPx && map.toWorld(cursorPx.px, cursorPx.py);
  const pos = w ? mgrs(w.x, w.y) : '--- -- ---- ----';
  const sat = map.satStatus();
  $('attrib').textContent = !st.layers.sat ? '' : sat === 'offline' ? 'IMAGERY OFFLINE — GRID ONLY' : IMAGERY.attribution;
  const k = map.scale();
  const len = [10000, 5000, 2000, 1000, 500, 200, 100, 50].find((m) => m * k <= 130) || 50;
  const lbl = len >= 1000 ? `${len / 1000} KM` : `${len} M`;
  $('cursor').innerHTML = `<span><i>POS</i>${pos}</span><span><i>GRID</i>${map.gridStep() === 100 ? '100 M' : '1 KM'}</span><span class="scale"><b style="width:${Math.round(len * k)}px"></b>${lbl}</span>`;
}
const evPt = (e) => { const r = mapEl.getBoundingClientRect(); return { px: e.clientX - r.left, py: e.clientY - r.top }; };

mapEl.addEventListener('mousemove', (e) => {
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  const inside = inSector(w.x, w.y);
  cursorPx = { px, py }; renderCursor();
  if (st.deploy && !st.deploy.pt) {
    st.deploy.hover = inside ? w : null;
    previewCoverage(); renderDeploy(); drawMap();
  }
});
mapEl.addEventListener('mouseleave', () => { cursorPx = null; renderCursor(); if (st.deploy && st.deploy.hover) { st.deploy.hover = null; previewCoverage(); renderDeploy(); drawMap(); } });
mapEl.addEventListener('click', (e) => {
  if (map.consumeDrag()) return;   // end of a pan
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  const hit = map.pick(px, py, derived.list);
  if (st.deploy) {
    if (!st.deploy.unitId && hit && ROLES[hit.role].deployable) st.deploy.unitId = hit.id;
    else if (inSector(w.x, w.y)) { st.deploy.pt = w; st.deploy.hover = null; }
  } else { st.sel = hit ? hit.id : null; st.expanded = st.sel; }
  refresh();
  document.querySelector('#units li.sel')?.scrollIntoView({ block: 'nearest' });
});
mapEl.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  const { px, py } = evPt(e), w = map.toWorld(px, py);
  if (!inSector(w.x, w.y)) return;
  if (st.deploy) { st.deploy.pt = w; st.deploy.hover = null; refresh(); } else startDeploy(w);
});

let lastRow = { id: null, t: 0 };
$('units').addEventListener('pointerdown', (e) => {
  const li = e.target.closest('li[data-id]'); if (!li) return;
  const id = li.dataset.id, u = st.units.get(id), now = performance.now();
  if (st.deploy && ROLES[u.role].deployable) st.deploy.unitId = id;
  const dbl = lastRow.id === id && now - lastRow.t < 400;
  st.sel = id;
  st.expanded = dbl || st.expanded !== id ? id : null;   // click expands, click again collapses
  if (dbl) map.centerOn(u.x, u.y);                       // double-click: centre map on unit
  lastRow = { id, t: now };
  refresh();
});
$('deploy').addEventListener('pointerdown', (e) => {
  const b = e.target.closest('button'); if (!b || b.disabled) return;
  if (b.dataset.unit) { st.deploy.unitId = b.dataset.unit; refresh(); }
  else if (b.dataset.act === 'confirm') confirmDeploy();
  else if (b.dataset.act === 'cancel') cancelDeploy();
});
$('zoom').addEventListener('click', (e) => {
  const z = e.target.closest('button')?.dataset.zoom;
  if (z === 'in') map.zoomBy(1.6); else if (z === 'out') map.zoomBy(1 / 1.6); else if (z === 'fit') map.fit();
});
$('btnDeploy').addEventListener('click', () => (st.deploy ? cancelDeploy() : startDeploy()));

for (const b of document.querySelectorAll('[data-layer]')) {
  b.setAttribute('aria-pressed', String(st.layers[b.dataset.layer]));
  b.addEventListener('click', () => { const k = b.dataset.layer; st.layers[k] = !st.layers[k]; b.setAttribute('aria-pressed', String(st.layers[k])); drawMap(); renderCursor(); });
}
const COND_LOG = { starlinkOff: ['STARLINK OFF — MESH PRIMARY', 'STARLINK AVAILABLE — MESH STANDBY'], gpsJam: ['GPS JAMMED — MESH TRILATERATION ACTIVE', 'GPS RESTORED'], stealth: ['STEALTH ON — ZERO-BEACON + FHSS', 'STEALTH OFF'] };
function setCond(k, v, quiet) {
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
  if (e.key === 'd' || e.key === 'D') { st.deploy ? cancelDeploy() : startDeploy(); }
  else if (e.key === 'f' || e.key === 'F') map.fit();
  else if (e.key === '+' || e.key === '=') map.zoomBy(1.6);
  else if (e.key === '-' || e.key === '_') map.zoomBy(1 / 1.6);
  else if (PAN[e.key]) { e.preventDefault(); map.panBy(PAN[e.key][0] * 90, PAN[e.key][1] * 90); }
  else if (e.key === 'Escape') { if (st.deploy) cancelDeploy(); else { st.sel = null; st.expanded = null; refresh(); } }
  else if (e.key === 'Enter' && st.deploy) { e.preventDefault(); confirmDeploy(); }
  else if (st.deploy && /^[1-9]$/.test(e.key)) { const u = deployables()[+e.key - 1]; if (u) { st.deploy.unitId = u.id; refresh(); } }
});

// ---------- start ----------
$('sector').textContent = `${S.name}  ${mgrs(S.w / 2, S.h / 2).slice(0, 6)}`;
started = true;
renderCursor();
if (!source.sim) {
  $('simmark').hidden = true;
  const t = $('srcTag'), b = document.createElement('button');
  b.type = 'button'; b.className = 'tag'; b.id = 'srcTag'; b.textContent = 'CONNECT';
  b.addEventListener('click', () => source.connect().then(() => { b.textContent = 'SERIAL'; log('SYS', 'SERIAL LINK UP'); }).catch((err) => log('SYS', `SERIAL: ${err.message}`, 'bad')));
  t.replaceWith(b);
}
source.on(onMsg);
source.start();
log('SYS', source.sim ? 'SIMULATION STARTED — NOT LIVE DATA' : 'WAITING FOR SERIAL LINK');
setInterval(refresh, 500);
refresh();

// Test hooks (URL only, no UI): ?sel=UAV-2 &fail=R-4 &gps=1 &stealth=1 &starlink=1
//   &hook=deploy:R-3:21000:3000[:confirm]   x/y in sector metres
if (params.get('sel')) st.sel = st.expanded = params.get('sel');
if (params.get('gps')) setCond('gpsJam', true);
if (params.get('stealth')) setCond('stealth', true);
if (params.get('starlink')) setCond('starlinkOff', false);
if (params.get('fail') && source.sim) setTimeout(() => source.fail(params.get('fail')), 1500);
if (params.get('hook')) {
  const [act, id, x, y, go] = params.get('hook').split(':');
  if (act === 'deploy') setTimeout(() => {
    startDeploy(); st.deploy.unitId = id; st.deploy.pt = { x: +x, y: +y }; refresh();
    if (go === 'confirm') setTimeout(confirmDeploy, 600);
  }, 2200);
}
window.__c2 = { st, source, map, derived: () => derived };
