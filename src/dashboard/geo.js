// Coordinates. The local frame is UTM (fixed zone) shifted to the sector's SW corner:
// x east / y north in metres, so the map is grid-north up and MGRS grid lines are axis-aligned.
// The wire format (TELEMETRY, WAYPOINT) carries WGS84 lat/lon.
import { SECTOR as S } from './config.js';

// WGS84 <-> UTM, Krueger series (sub-millimetre inside a zone).
const A = 6378137, F = 1 / 298.257223563, K0 = 0.9996, E0 = 500000;
const N = F / (2 - F), N2 = N * N, N3 = N2 * N;
const AA = (A / (1 + N)) * (1 + N2 / 4 + (N2 * N2) / 64);
const AL = [N / 2 - (2 * N2) / 3 + (5 * N3) / 16, (13 * N2) / 48 - (3 * N3) / 5, (61 * N3) / 240];
const BE = [N / 2 - (2 * N2) / 3 + (37 * N3) / 96, N2 / 48 + N3 / 15, (17 * N3) / 480];
const DE = [2 * N - (2 * N2) / 3 - 2 * N3, (7 * N2) / 3 - (8 * N3) / 5, (56 * N3) / 15];
const RAD = Math.PI / 180;
const lon0 = (zone) => (zone * 6 - 183) * RAD;

export function toUtm(lat, lon, zone = S.zone) {
  const phi = lat * RAD, dl = lon * RAD - lon0(zone);
  const c = (2 * Math.sqrt(N)) / (1 + N);
  const t = Math.sinh(Math.atanh(Math.sin(phi)) - c * Math.atanh(c * Math.sin(phi)));
  const xi = Math.atan2(t, Math.cos(dl)), eta = Math.atanh(Math.sin(dl) / Math.sqrt(1 + t * t));
  let e = eta, n = xi;
  for (let j = 1; j <= 3; j++) {
    e += AL[j - 1] * Math.cos(2 * j * xi) * Math.sinh(2 * j * eta);
    n += AL[j - 1] * Math.sin(2 * j * xi) * Math.cosh(2 * j * eta);
  }
  return { e: E0 + K0 * AA * e, n: K0 * AA * n };   // northern hemisphere
}

export function fromUtm(e, n, zone = S.zone) {
  const xi = n / (K0 * AA), eta = (e - E0) / (K0 * AA);
  let xp = xi, ep = eta;
  for (let j = 1; j <= 3; j++) {
    xp -= BE[j - 1] * Math.sin(2 * j * xi) * Math.cosh(2 * j * eta);
    ep -= BE[j - 1] * Math.cos(2 * j * xi) * Math.sinh(2 * j * eta);
  }
  const chi = Math.asin(Math.sin(xp) / Math.cosh(ep));
  let phi = chi;
  for (let j = 1; j <= 3; j++) phi += DE[j - 1] * Math.sin(2 * j * chi);
  return { lat: phi / RAD, lon: (lon0(zone) + Math.atan2(Math.sinh(ep), Math.cos(xp))) / RAD };
}

export const toLocal = (lat, lon) => { const u = toUtm(lat, lon); return { x: u.e - S.e0, y: u.n - S.n0 }; };
export const toGeo = (x, y) => fromUtm(S.e0 + x, S.n0 + y);

// MGRS (WGS84 lettering). Returns e.g. { gzd:'33U', sq:'UT', e:'6830', n:'6120' } at 10 m precision.
const BANDS = 'CDEFGHJKLMNPQRSTUVWX', COLS = ['STUVWXYZ', 'ABCDEFGH', 'JKLMNPQR'], ROWS = 'ABCDEFGHJKLMNPQRSTUV';
export function mgrsParts(x, y, digits = 4) {
  const e = S.e0 + x, n = S.n0 + y, zone = S.zone;
  const { lat } = fromUtm(e, n);
  const band = BANDS[Math.max(0, Math.min(19, Math.floor((lat + 80) / 8)))];
  const col = COLS[zone % 3][Math.floor(e / 100000) - 1] || '?';
  const row = ROWS[(Math.floor(n / 100000) + (zone % 2 ? 0 : 5)) % 20];
  const div = 10 ** (5 - digits);
  // Truncated, as MGRS requires; the 1 mm nudge absorbs lat/lon round-trip error.
  const p = (v) => String(Math.floor(((((v + 1e-3) % 100000) + 100000) % 100000) / div)).padStart(digits, '0');
  return { gzd: `${zone}${band}`, sq: col + row, e: p(e), n: p(n) };
}
// Short form for lists ("UT 6830 6120") and full form for readouts ("33U UT 6830 6120").
export const gridRef = (x, y) => { const m = mgrsParts(x, y); return `${m.sq} ${m.e} ${m.n}`; };
export const mgrs = (x, y) => { const m = mgrsParts(x, y); return `${m.gzd} ${m.sq} ${m.e} ${m.n}`; };

// Parse an MGRS reference in this sector's zone: "33U UT 7479 7381", "UT 7479 7381", "UT74797381",
// 1 to 5 digits per axis. Returns local { x, y } (the SW corner of the referenced square) or null.
export function parseMgrs(text) {
  // Digits alone ("6364", "6300 6400") mean the 100 km square the sector lies in.
  const own = mgrsParts(0, 0).sq;
  const m = /^\s*(?:(\d{1,2})\s*([C-X])\s*)?(?:([A-Z])\s*([A-Z])\s*)?(\d[\d\s]*)$/i.exec(text || '');
  if (!m || (m[1] && !m[3])) return null;
  if (m[1] && +m[1] !== S.zone) return null;
  if (!m[3]) { m[3] = own[0]; m[4] = own[1]; }
  const parts = m[5].trim().split(/\s+/);
  if (parts.length > 2) return null;
  let [de, dn] = parts;
  if (!dn) { if (de.length % 2) return null; dn = de.slice(de.length / 2); de = de.slice(0, de.length / 2); }
  if (de.length !== dn.length || de.length > 5) return null;
  const col = COLS[S.zone % 3].indexOf(m[3].toUpperCase()), row = ROWS.indexOf(m[4].toUpperCase());
  if (col < 0 || row < 0) return null;
  const scale = 10 ** (5 - de.length);
  const e = (col + 1) * 100000 + +de * scale;
  // Row letters repeat every 2000 km: take the repetition nearest to the sector.
  const n100 = (((row - (S.zone % 2 ? 0 : 5)) % 20) + 20) % 20;
  const cycle = Math.round((S.n0 - n100 * 100000) / 2000000);
  const n = n100 * 100000 + cycle * 2000000 + +dn * scale;
  return { x: e - S.e0, y: n - S.n0 };
}

export const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
export const inSector = (x, y) => x >= 0 && y >= 0 && x <= S.w && y <= S.h;
