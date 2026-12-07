// Interop: turn the current picture into formats other tools read.
//   CoT XML  (Cursor on Target, TAK / ATAK / WinTAK)
//   GeoJSON  (QGIS, web maps, anything)
//   KML      (Google Earth, ATAK import)
// Everything is built from one plain snapshot so the file export and the live feed agree.
//
// Heights: nodes report height above ground (AGL). We have no terrain or geoid model, so
//   - CoT carries hae="9999999" (the CoT value for "unknown") and the AGL height in <remarks>,
//   - GeoJSON positions are 2D (no z); the height is in properties.alt_agl_m,
//   - KML uses altitudeMode relativeToGround, which is AGL by definition.
// Simulated data: every CoT uid and callsign is prefixed "SIM-" so it cannot pass for a real track.
import { ROLES, RADIO as R } from './config.js';
import { toGeo, mgrs } from './geo.js';
import { jamRadius, covRadius, CLS } from './model.js';

const xml = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c]));
const r6 = (v) => +v.toFixed(6);
const CLASS_NAME = { [CLS.GOOD]: 'good', [CLS.MARGINAL]: 'marginal', [CLS.NONE]: 'no_link' };

// CoT types, derived from the 2525 function IDs. Best effort: not checked against a TAK client,
// which falls back to the nearest parent type it knows.
//   GS       a-f-G-U-U-S      friendly ground unit, combat support, signal
//   RELAY    a-f-G-U-U-S-R    ... signal, radio
//   BALLOON  a-f-A-M-L        friendly air, military, lighter than air (2525D 110700 tethered LTA has no own CoT code)
//   UAV      a-f-A-M-F-Q      friendly air, military, fixed wing, drone / RPV (2525D 110300)
const COT_TYPE = { GS: 'a-f-G-U-U-S', RELAY: 'a-f-G-U-U-S-R', BALLOON: 'a-f-A-M-L', UAV: 'a-f-A-M-F-Q' };

// cov is null when nothing is rated (no data, source silent, no AO): the exports then say
// "not rated" instead of reporting 0 %.
export function snapshot({ units, ao, cov, cell, jammers, sim }) {
  const ll = (x, y) => { const g = toGeo(x, y); return [r6(g.lat), r6(g.lon)]; };
  const g = cov ? cov.grid : { n: 0, cell }, cells = [];
  for (let i = 0; i < g.n; i++) {
    const x = g.xs[i], y = g.ys[i], c = g.cell;
    cells.push({ cls: CLASS_NAME[cov.cls[i]], margin: Math.round(cov.margin[i] * 10) / 10, jammed: !!cov.jam[i], ring: [ll(x, y), ll(x + c, y), ll(x + c, y + c), ll(x, y + c)] });
  }
  return {
    time: new Date().toISOString(), sim: !!sim,
    units: units.map((u) => {
      const [lat, lon] = ll(u.x, u.y);
      return {
        id: u.id, role: u.role, type: ROLES[u.role].label, lat, lon, alt_agl_m: u.alt, mgrs: mgrs(u.x, u.y),
        status: u.status, issue: u.reason || '', battery: u.batt, latency_ms: u.rtt, rssi_dbm: u.rssi, lqi: u.lqi,
        loss_pct: Math.round(u.loss * 10) / 10, hops: Math.max(0, u.via.length - 1), via: u.via, mode: u.mode, band: u.band,
        imu: u.imu, speed_ms: u.spd, heading_deg: u.hdg, fix: u.fix, epe_m: u.epe, last_seen: new Date(u.lastSeen).toISOString(),
        cov_radius_m: ROLES[u.role].relay ? Math.round(covRadius(u)) : null,   // radius of a good link to a UAV
      };
    }),
    ao: ao.map((p) => ll(p.x, p.y)),
    coverage: cov
      ? { rated: true, cell_m: g.cell, ref_alt_m: R.refRxAlt, pct: cov.pct, total: cov.total, good: cov.good, marginal: cov.marginal, no_link: cov.none, jammed: cov.jammed, cells }
      : { rated: false, cell_m: g.cell, ref_alt_m: R.refRxAlt, pct: null, total: 0, good: null, marginal: null, no_link: null, jammed: null, cells },
    jammers: jammers.map((j) => { const [lat, lon] = ll(j.x, j.y); return { id: j.id, lat, lon, radius_m: Math.round(jamRadius(j)) }; }),
  };
}

// ---- GeoJSON (coordinates are lon, lat; no z, see header) ----
// RFC 7946: exterior rings run counter-clockwise.
function ring(pts) {
  const r = pts.map(([lat, lon]) => [lon, lat]);
  let a = 0;
  for (let i = 0; i < r.length; i++) { const p = r[i], q = r[(i + 1) % r.length]; a += p[0] * q[1] - q[0] * p[1]; }
  if (a < 0) r.reverse();
  return [[...r, r[0]]];
}
export function toGeoJSON(s, { cells = 'all' } = {}) {
  const f = [];
  for (const u of s.units) { const { lat, lon, ...p } = u; f.push({ type: 'Feature', id: u.id, geometry: { type: 'Point', coordinates: [lon, lat] }, properties: { kind: 'unit', ...p } }); }
  const { cells: cs, ...summary } = s.coverage;
  if (s.ao.length >= 3) f.push({ type: 'Feature', id: 'AO', geometry: { type: 'Polygon', coordinates: ring(s.ao) }, properties: { kind: 'ao', ...summary } });
  for (const j of s.jammers) f.push({ type: 'Feature', id: j.id, geometry: { type: 'Point', coordinates: [j.lon, j.lat] }, properties: { kind: 'jammer', radius_m: j.radius_m } });
  if (cells !== 'none') for (const c of cs) {
    if (cells === 'degraded' && c.cls === 'good' && !c.jammed) continue;
    f.push({ type: 'Feature', geometry: { type: 'Polygon', coordinates: ring(c.ring) }, properties: { kind: 'cell', class: c.cls, margin_db: c.margin, jammed: c.jammed } });
  }
  return { type: 'FeatureCollection', name: 'mesh-c2', time: s.time, simulated: s.sim, altitude_reference: 'none in geometry; properties.alt_agl_m is height above ground', features: f };
}

// ---- Cursor on Target ----
const HAE_UNKNOWN = 9999999;
function cotEvent({ uid, type, time, staleS, lat, lon, ce = 9999999, how = 'm-g', detail }) {
  const t = new Date(time), stale = new Date(t.getTime() + staleS * 1000);
  return `<event version="2.0" uid="${xml(uid)}" type="${type}" how="${how}" time="${t.toISOString()}" start="${t.toISOString()}" stale="${stale.toISOString()}">` +
    `<point lat="${lat}" lon="${lon}" hae="${HAE_UNKNOWN}" ce="${ce}" le="9999999"/><detail>${detail}</detail></event>`;
}
// One event per unit, one per jammer, plus the AO as a TAK drawing shape.
// A unit's time / start is when it was last heard and stale = that + staleS, so a silent unit goes
// stale on the receiver by itself. Returns [{ uid, lost, xml }]; the feed stops repeating lost units.
export function toCoTEvents(s, { staleS = 300 } = {}) {
  const pre = s.sim ? 'SIM-' : '';
  const tag = s.sim ? 'SIMULATED. ' : '';
  const ev = s.units.map((u) => {
    const lost = u.status === 'LOST';
    return {
      uid: `${pre}MESHC2.${u.id}`, lost,
      xml: cotEvent({
        uid: `${pre}MESHC2.${u.id}`, type: COT_TYPE[u.role] || 'a-f-G', time: u.last_seen, staleS, lat: u.lat, lon: u.lon,
        ce: u.fix === 'MESH' ? u.epe_m : 10, how: u.fix === 'MESH' ? 'm-r' : 'm-g',
        detail: `<contact callsign="${xml(pre + u.id)}"/>` +
          `<remarks>${xml(`${tag}${u.type}. ${lost ? `LOST, last heard ${u.last_seen}` : `${u.status}${u.issue ? ` (${u.issue})` : ''}`}. Height ${u.alt_agl_m} m AGL. RTT ${u.latency_ms} ms, loss ${u.loss_pct}%, ${u.hops} hop(s), ${u.mgrs}`)}</remarks>` +
          (u.battery != null ? `<status battery="${u.battery}"/>` : '') +
          `<track course="${u.heading_deg || 0}" speed="${u.speed_ms || 0}"/>`,
      }),
    };
  });
  for (const j of s.jammers) ev.push({ uid: `${pre}MESHC2.${j.id}`, lost: false, xml: cotEvent({
    uid: `${pre}MESHC2.${j.id}`, type: 'a-s-G', time: s.time, staleS, lat: j.lat, lon: j.lon, ce: j.radius_m, how: 'h-e',   // suspect: assessed, not confirmed
    detail: `<contact callsign="${xml(pre + j.id)}"/><remarks>${xml(`${tag}Assessed RF jammer (not confirmed), reception degraded out to roughly ${j.radius_m} m`)}</remarks>`,
  }) });
  if (s.ao.length >= 3) {
    const c = s.coverage, lat = s.ao.reduce((a, p) => a + p[0], 0) / s.ao.length, lon = s.ao.reduce((a, p) => a + p[1], 0) / s.ao.length;
    ev.push({ uid: `${pre}MESHC2.AO`, lost: false, xml: cotEvent({
      uid: `${pre}MESHC2.AO`, type: 'u-d-f', time: s.time, staleS, lat: r6(lat), lon: r6(lon), how: 'h-e',
      detail: [...s.ao, s.ao[0]].map(([a, b]) => `<link point="${a},${b}"/>`).join('') +
        `<strokeColor value="-1"/><strokeWeight value="2.0"/><fillColor value="0"/><labels_on value="true"/><contact callsign="${pre}MESH AO"/>` +
        `<remarks>${xml(c.rated ? `${tag}Predicted mesh coverage ${c.pct}% of AO: ${c.good} good, ${c.marginal} marginal, ${c.no_link} no link of ${c.total} cells (${c.cell_m} m)` : `${tag}Mesh coverage not rated (no current data)`)}</remarks>`,
    }) });
  }
  return ev;
}
export const toCoT = (s, o) => toCoTEvents(s, o).map((e) => e.xml);
export const toCoTFile = (s) => `<?xml version="1.0" encoding="UTF-8"?>\n<events>\n${toCoT(s).join('\n')}\n</events>\n`;

// ---- KML (colours are aabbggrr) ----
export function toKML(s) {
  const coords = (pts) => [...pts, pts[0]].map(([lat, lon]) => `${lon},${lat},0`).join(' ');
  const poly = (name, style, pts, desc = '') => `<Placemark><name>${xml(name)}</name>${desc ? `<description>${xml(desc)}</description>` : ''}<styleUrl>#${style}</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>${coords(pts)}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>`;
  const circle = (lat, lon, r) => Array.from({ length: 36 }, (_, i) => { const a = (i / 36) * 2 * Math.PI; return [lat + (r * Math.cos(a)) / 110540, lon + (r * Math.sin(a)) / (111320 * Math.cos((lat * Math.PI) / 180))]; });
  const c = s.coverage;
  const units = s.units.map((u) => `<Placemark><name>${xml((s.sim ? 'SIM-' : '') + u.id)}</name><description>${xml(`${u.type}, ${u.status}${u.issue ? ` (${u.issue})` : ''}, battery ${u.battery == null ? 'ext' : `${u.battery}%`}, RTT ${u.latency_ms} ms, ${u.mgrs}`)}</description><styleUrl>#unit</styleUrl><Point><altitudeMode>relativeToGround</altitudeMode><coordinates>${u.lon},${u.lat},${u.alt_agl_m}</coordinates></Point></Placemark>`).join('');
  const cells = c.cells.filter((x) => x.cls !== 'good' || x.jammed).map((x) => poly(x.jammed ? 'jammed' : x.cls, x.jammed ? 'jam' : x.cls, x.ring, `margin ${x.margin} dB`)).join('');
  return `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Mesh C2 ${xml(s.time)}${s.sim ? ' (SIMULATED)' : ''}</name>
<Style id="unit"><IconStyle><color>ffeac47c</color><scale>1.0</scale></IconStyle></Style>
<Style id="ao"><LineStyle><color>ffffffff</color><width>2</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>
<Style id="marginal"><LineStyle><width>0</width></LineStyle><PolyStyle><color>5500b4e6</color></PolyStyle></Style>
<Style id="no_link"><LineStyle><width>0</width></LineStyle><PolyStyle><color>773a44e0</color></PolyStyle></Style>
<Style id="jam"><LineStyle><color>ff3a44e0</color><width>1</width></LineStyle><PolyStyle><color>993a44e0</color></PolyStyle></Style>
<Folder><name>Units</name>${units}</Folder>
<Folder><name>AO</name>${s.ao.length >= 3 ? poly('AO', 'ao', s.ao, c.rated ? `Predicted mesh coverage ${c.pct}%: ${c.good} good, ${c.marginal} marginal, ${c.no_link} no link of ${c.total} cells (${c.cell_m} m)` : 'Mesh coverage not rated (no current data)') : ''}</Folder>
<Folder><name>Jammers</name>${s.jammers.map((j) => poly(j.id, 'jam', circle(j.lat, j.lon, j.radius_m), `RF jammer, radius ${j.radius_m} m`)).join('')}</Folder>
<Folder><name>Coverage (marginal, no link, jammed)</name>${cells}</Folder>
</Document></kml>
`;
}

// ---- mesh picture for the bridge's SAPIENT output (the mapping itself lives in bridge/sapient.py) ----
export function meshPayload(s, alarms, simOverride) {
  const { cells, ...coverage } = s.coverage;
  return {
    time: s.time, sim: s.sim, sim_override: !!simOverride, units: s.units, ao: s.ao, coverage, jammers: s.jammers,
    alarms: alarms.filter((a) => a.active).map((a) => ({ key: a.key, sev: a.sev, text: a.text, since: new Date(a.since).toISOString(), unit: (a.target && a.target.unit) || null })),
  };
}
