// Pure radio/mesh model shared by the map (coverage, link lines) and the simulator.
// Node shape: { id, role, x, y, alt, up }
import { RADIO as R, ROLES, SECTOR as S } from './config.js';

const siteExp = (alt) => (alt >= R.airborneAlt ? R.nAir : R.nGround);

export function rssiAt(d, altA, altB) {
  const n = (siteExp(altA) + siteExp(altB)) / 2;
  return R.txDbm + 2 * R.antGainDb - (R.pl1m + 10 * n * Math.log10(Math.max(d, 1)));
}

export function linkBetween(a, b) {
  const d = Math.hypot(a.x - b.x, a.y - b.y, a.alt - b.alt);
  const rssi = rssiAt(d, a.alt, b.alt);
  return { a: a.id, b: b.id, d, rssi, margin: rssi - R.sens };
}

// Reliable service radius of a relay node towards the reference UAV.
export function covRadius(node) {
  const n = (siteExp(node.alt) + siteExp(R.refRxAlt)) / 2;
  const budget = R.txDbm + 2 * R.antGainDb - R.sens - R.covMargin - R.pl1m;
  return Math.pow(10, budget / (10 * n));
}

// All usable links between relay-capable nodes that are up.
export function meshLinks(nodes) {
  const rel = nodes.filter((n) => n.up && ROLES[n.role].relay);
  const out = [];
  for (let i = 0; i < rel.length; i++) {
    for (let j = i + 1; j < rel.length; j++) {
      const l = linkBetween(rel[i], rel[j]);
      if (l.margin >= R.minMargin) out.push(l);
    }
  }
  return out;
}

// Best path from the ground station to every reachable node.
// Cost = hops, weak links (below goodMargin) count triple. UAVs are end nodes only.
// Returns Map id -> { path: [ids from GS], minMargin, lastRssi }
export function routes(nodes) {
  const up = nodes.filter((n) => n.up);
  const gs = up.find((n) => n.role === 'GS');
  const res = new Map();
  if (!gs) return res;
  const best = new Map([[gs.id, { cost: 0, path: [gs.id], minMargin: Infinity, lastRssi: null }]]);
  const done = new Set();
  for (;;) {
    let cur = null;
    for (const n of up) {
      const b = best.get(n.id);
      if (b && !done.has(n.id) && (!cur || b.cost < best.get(cur.id).cost)) cur = n;
    }
    if (!cur) break;
    done.add(cur.id);
    const cb = best.get(cur.id);
    if (!ROLES[cur.role].relay || cb.path.length > R.ttl) continue;
    for (const n of up) {
      if (done.has(n.id)) continue;
      const l = linkBetween(cur, n);
      if (l.margin < R.minMargin) continue;
      const cost = cb.cost + (l.margin >= R.goodMargin ? 1 : 3);
      const ob = best.get(n.id);
      if (!ob || cost < ob.cost) {
        best.set(n.id, { cost, path: [...cb.path, n.id], minMargin: Math.min(cb.minMargin, l.margin), lastRssi: l.rssi });
      }
    }
  }
  for (const [id, b] of best) if (b.path.length - 1 <= R.ttl) res.set(id, b);
  return res;
}

// Coverage grid: number of relay nodes that serve each cell centre.
export function coverage(nodes) {
  const cols = Math.round(S.w / S.cell), rows = Math.round(S.h / S.cell);
  const cells = new Uint8Array(cols * rows);
  const rel = nodes.filter((n) => n.up && ROLES[n.role].relay).map((n) => ({ x: n.x, y: n.y, r2: covRadius(n) ** 2 }));
  let covered = 0, redundant = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const cx = (c + 0.5) * S.cell, cy = (r + 0.5) * S.cell;
      let k = 0;
      for (const n of rel) if ((n.x - cx) ** 2 + (n.y - cy) ** 2 <= n.r2) k++;
      cells[r * cols + c] = k;
      if (k >= 1) covered++;
      if (k >= 2) redundant++;
    }
  }
  const total = cols * rows;
  return { cols, rows, cells, total, covered, redundant, gaps: total - covered, pct: Math.round((covered / total) * 100) };
}
