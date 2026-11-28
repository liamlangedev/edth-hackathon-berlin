// Wiring: data source -> unit store -> panel / map / log. Deploy flow lives here.
import { SECTOR as S, RADIO as R, ROLES, ROLE_ORDER, UI, IMAGERY, COVERAGE as CV, JAMMERS, FEED } from './config.js';
import { toLocal, toGeo, gridRef, mgrs, inSector } from './geo.js';
import { meshLinks, coverage, linkBetween, routes, aoGrid } from './model.js';
import { createMap } from './map.js';
import { snapshot, toCoT, toCoTEvents, toCoTFile, toGeoJSON, toKML } from './export.js';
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
  cond: { starlinkOff: true, gpsJam: false, jammer: false, stealth: false },
  ao: [],                  // area of operations polygon [{x, y}], local metres
  cell: CV.defaultCell,    // coverage cell size [m]
  grid: aoGrid([], CV.defaultCell),
  aoDraw: null,            // SET AO tool: { pts, hover }
  deploy: null,            // { unitId, hover, pt, cov }
  orders: new Map(),       // unitId -> { unitId, x, y, seq }
  cmds: new Map(),         // seq -> { seq, unitId, x, y, state, rtt }
  log: [],
  seq: 0,
  t0: Date.now(),
};
let derived = { list: [], links: [], cov: coverage([], st.grid), paths: [] };
// Jammers are part of the simulated scenario; they are on with RF JAMMER or GPS JAMMED.
const env = () => ({ jammers: st.cond.jammer || st.cond.gpsJam ? JAMMERS : [] });
let cursorPx = null, started = false;
const map = createMap($('map'), { onView: () => { if (started) renderCursor(); }, canDblZoom: () => !st.deploy && !st.aoDraw });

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
  const now = Date.now(), e = env();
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
        if (a && b) min = Math.min(min, linkBetween(a, b, e).margin);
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
  derived = { list, links: meshLinks(list, e), cov: coverage(list, st.grid, e), paths };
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
    orders: [...st.orders.values()], deploy: st.deploy, ao: st.ao, aoDraw: st.aoDraw, env: env(),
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
  if (c.jammer || c.gpsJam) h += `<span><b class="bad">RF JAMMING ACTIVE</b></span>`;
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

// Coverage readout for the AO. Counts are cells; the (i) text explains how a cell is rated.
function renderCov() {
  const c = derived.cov;
  const cells = CV.cellSizes.map((m) => `<button type="button" data-cell="${m}" aria-pressed="${m === st.cell}">${m >= 1000 ? `${m / 1000} KM` : `${m} M`}</button>`).join('');
  const html = !c.total ? '<span><i>AO</i>NOT SET</span>' :
    `<span><i>AO COVERAGE</i><b class="big">${c.pct}%</b></span>` +
    `<span><b class="${c.none ? 'bad' : ''}">${c.none}</b>/${c.total} CELLS NO LINK</span>` +
    `<span><b class="${c.marginal ? 'warn' : ''}">${c.marginal}</b> MARGINAL</span>` +
    (c.jammed ? `<span><b class="bad">${c.jammed}</b> JAMMED</span>` : '') +
    `<span class="cells"><i>CELL</i>${cells}</span><button type="button" data-info title="How coverage is computed">i</button>`;
  if (html !== renderCov.last) { $('covstat').innerHTML = html; renderCov.last = html; }
}
$('covHelp').innerHTML = `<b>AO COVERAGE</b> = share of cells inside the AO where a UAV at ${R.refRxAlt} m is predicted to have a link.<br>
  Each cell is rated at its centre: the best relay's received level (TX power, antenna gain, path loss over distance, height advantage of balloons) minus receiver sensitivity, minus any jamming loss. That is the link margin.<br>
  <b>GOOD</b> \u2265 ${CV.goodMargin} dB, no tint. <b class="warn">MARGINAL</b> ${CV.minMargin}\u2013${CV.goodMargin} dB, yellow. <b class="bad">NO LINK</b> below ${CV.minMargin} dB, red hatch. <b class="bad">JAMMED</b> = jammer costs \u2265 ${CV.jamDegrade} dB, cross-hatch.<br>
  Only relays that are online and reach the ground station count. Cells outside the AO are not rated.`;
$('covstat').addEventListener('pointerdown', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.cell) setCell(+b.dataset.cell);
  else $('covHelp').hidden = !$('covHelp').hidden;
});

// ---------- area of operations ----------
function setAo(pts, { save = true, refit = true } = {}) {
  st.ao = pts;
  st.grid = aoGrid(pts, st.cell);
  if (save) try { localStorage.setItem('c2.ao', JSON.stringify(pts.map((p) => { const g = toGeo(p.x, p.y); return [+g.lat.toFixed(6), +g.lon.toFixed(6)]; }))); } catch { /* storage unavailable */ }
  if (pts.length >= 3) map.setBounds({ x0: Math.min(...pts.map((p) => p.x)), x1: Math.max(...pts.map((p) => p.x)), y0: Math.min(...pts.map((p) => p.y)), y1: Math.max(...pts.map((p) => p.y)) }, refit);
  if (started) refresh();
}
function setCell(m) {
  st.cell = m; st.grid = aoGrid(st.ao, m);
  try { localStorage.setItem('c2.cell', String(m)); } catch { /* storage unavailable */ }
  refresh();
}
function loadAo() {
  let pts = null;
  try {
    const c = +localStorage.getItem('c2.cell'); if (CV.cellSizes.includes(c)) st.cell = c;
    const raw = JSON.parse(localStorage.getItem('c2.ao') || 'null');
    if (Array.isArray(raw) && raw.length >= 3) pts = raw.map(([lat, lon]) => toLocal(lat, lon));
  } catch { /* storage unavailable or corrupt */ }
  // Default until the operator draws one: the whole simulated sector.
  setAo(pts || [{ x: 0, y: 0 }, { x: S.w, y: 0 }, { x: S.w, y: S.h }, { x: 0, y: S.h }], { save: false });
}
function startAo() { if (st.deploy) cancelDeploy(); st.aoDraw = { pts: [], hover: null }; syncAoUi(); drawMap(); }
function cancelAo() { st.aoDraw = null; syncAoUi(); drawMap(); }
function finishAo() {
  const d = st.aoDraw; if (!d || d.pts.length < 3) return;
  st.aoDraw = null; syncAoUi();
  setAo(d.pts, { refit: false });
  log('SYS', `AO SET \u2014 ${st.grid.n} CELLS OF ${st.cell} M`);
}
function syncAoUi() {
  $('btnAo').setAttribute('aria-pressed', String(!!st.aoDraw));
  $('toolHint').hidden = !st.aoDraw;
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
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
  if (st.aoDraw) cancelAo();
  const sel = st.units.get(st.sel);
  st.deploy = { unitId: sel && ROLES[sel.role].deployable ? sel.id : null, hover: null, pt, cov: null };
  syncDeployUi(); refresh();
}
function cancelDeploy() { st.deploy = null; syncDeployUi(); refresh(); }
function syncDeployUi() {
  $('deploy').hidden = !st.deploy;
  $('mapwrap').classList.toggle('deploying', !!(st.deploy || st.aoDraw));
  $('btnDeploy').setAttribute('aria-pressed', String(!!st.deploy));
  $('bottom').classList.toggle('deploying', !!st.deploy);
}

function previewCoverage() {
  const d = st.deploy, pt = d.pt || d.hover, u = st.units.get(d.unitId);
  d.cov = null; d.route = null;
  if (!u || !pt) return;
  const moved = derived.list.map((n) => (n.id === u.id ? { ...n, x: pt.x, y: pt.y, up: true } : n));
  d.route = routes(moved, env()).get(u.id) || null;   // predicted uplink at the planned position
  if (ROLES[u.role].relay) d.cov = coverage(moved, st.grid, env());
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
      const dc = d.cov.none - cur.none;
      cov = `${cur.pct}% → <b class="${d.cov.pct < cur.pct ? 'bad' : ''}">${d.cov.pct}%</b>  NO LINK ${cur.none} → ${d.cov.none} (${dc > 0 ? '+' : dc < 0 ? '−' : ''}${Math.abs(dc)})  GOOD ${cur.good} → ${d.cov.good}`;
    } else cov = '<span class="dim">NO CHANGE (END NODE)</span>';
    const r = d.route;
    if (!r) link = '<b class="bad">NO LINK AT POSITION</b>';
    else {
      const weak = r.lastMargin < R.goodMargin;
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

// ---------- interop: export files and live feed ----------
const snap = () => snapshot({ units: derived.list, ao: st.ao, cov: derived.cov, jammers: env().jammers, sim: source.sim });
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
  const name = `meshc2-${s.time.replace(/[-:]|\.\d+/g, '')}.${ext}`;
  download(name, text, type);
  log('SYS', `EXPORTED ${name}`);
}
$('btnExport').addEventListener('click', () => { $('exportMenu').hidden = !$('exportMenu').hidden; });
$('exportMenu').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { exportAs(b.dataset.fmt); $('exportMenu').hidden = true; } });

// FEED: post the picture to the local bridge once a second; it relays CoT to TAK and serves GeoJSON.
// Simulated units are never transmitted unless the page was opened with ?simfeed=1.
const feed = { on: false, state: null, timer: null, lostSent: new Set() };
const FEED_MSG = {
  up: ['FEED UP \u2014 COT TO 239.2.3.1:6969, GEOJSON ON :5191', ''],
  unreachable: ['FEED: BRIDGE NOT REACHABLE \u2014 START bridge/cot_bridge.py', 'warn'],
  forbidden: ['FEED: BRIDGE REFUSED THIS PAGE (403) \u2014 START IT WITH --origin ' + location.origin, 'warn'],
  multicast: ['FEED: BRIDGE UP BUT MULTICAST SEND FAILED \u2014 CHECK NETWORK / --iface (GEOJSON STILL SERVED)', 'warn'],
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
    log('SYS', 'FEED BLOCKED: SIMULATED DATA IS NOT TRANSMITTED \u2014 OPEN WITH ?simfeed=1 TO OVERRIDE (SENT AS SIM-...)', 'warn');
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
  if (st.aoDraw) { st.aoDraw.hover = w; drawMap(); }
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
  if (st.aoDraw) {
    const pts = st.aoDraw.pts, near = (p) => { const s = map.toScreen(p.x, p.y); return Math.hypot(s.x - px, s.y - py) < 9; };
    if (pts.length >= 3 && near(pts[0])) finishAo();          // click the first point to close
    else if (!pts.length || !near(pts[pts.length - 1])) { pts.push(w); drawMap(); }
    return;
  }
  if (st.deploy) {
    if (!st.deploy.unitId && hit && ROLES[hit.role].deployable) st.deploy.unitId = hit.id;
    else if (inSector(w.x, w.y)) { st.deploy.pt = w; st.deploy.hover = null; }
  } else { st.sel = hit ? hit.id : null; st.expanded = st.sel; }
  refresh();
  document.querySelector('#units li.sel')?.scrollIntoView({ block: 'nearest' });
});
mapEl.addEventListener('dblclick', () => { if (st.aoDraw) finishAo(); });
mapEl.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  if (st.aoDraw) return;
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
$('btnAo').addEventListener('click', () => (st.aoDraw ? cancelAo() : startAo()));
$('btnDeploy').addEventListener('click', () => (st.deploy ? cancelDeploy() : startDeploy()));

for (const b of document.querySelectorAll('[data-layer]')) {
  b.setAttribute('aria-pressed', String(st.layers[b.dataset.layer]));
  b.addEventListener('click', () => { const k = b.dataset.layer; st.layers[k] = !st.layers[k]; b.setAttribute('aria-pressed', String(st.layers[k])); drawMap(); renderCursor(); });
}
const COND_LOG = { starlinkOff: ['STARLINK OFF — MESH PRIMARY', 'STARLINK AVAILABLE — MESH STANDBY'], gpsJam: ['GPS JAMMED — MESH TRILATERATION ACTIVE', 'GPS RESTORED'], jammer: ['RF JAMMER ACTIVE — JAM-1', 'RF JAMMER OFF'], stealth: ['STEALTH ON — ZERO-BEACON + FHSS', 'STEALTH OFF'] };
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
  if (st.aoDraw && (e.key === 'Enter' || e.key === 'Backspace' || e.key === 'Escape')) {
    e.preventDefault();
    if (e.key === 'Enter') finishAo(); else if (e.key === 'Escape') cancelAo(); else { st.aoDraw.pts.pop(); drawMap(); }
    return;
  }
  if (e.key === 'd' || e.key === 'D') { st.deploy ? cancelDeploy() : startDeploy(); }
  else if (e.key === 'a' || e.key === 'A') { st.aoDraw ? cancelAo() : startAo(); }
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
loadAo();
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
if (params.get('jam')) setCond('jammer', true);
if (params.get('feed')) setTimeout(() => setFeed(true), 2500);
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
window.__c2 = { st, source, map, derived: () => derived, snap, exports: { toCoT, toCoTFile, toGeoJSON, toKML } };
