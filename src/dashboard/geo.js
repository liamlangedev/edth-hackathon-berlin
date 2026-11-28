import { SECTOR as S } from './config.js';

const M_LAT = 110540;
const M_LON = 111320 * Math.cos(S.lat0 * Math.PI / 180);

export const toLocal = (lat, lon) => ({ x: (lon - S.lon0) * M_LON, y: (lat - S.lat0) * M_LAT });
export const toGeo = (x, y) => ({ lat: S.lat0 + y / M_LAT, lon: S.lon0 + x / M_LON });

const p4 = (v) => String(Math.floor(v / 10)).padStart(4, '0');
// 8-figure (10 m) grid reference, e.g. "VT 4520 2450".
export const gridRef = (x, y) => `${S.sq} ${p4(S.e0 + x)} ${p4(S.n0 + y)}`;

export const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
export const inSector = (x, y) => x >= 0 && y >= 0 && x <= S.w && y <= S.h;
