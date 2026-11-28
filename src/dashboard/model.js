// Pure radio / mesh model shared by the map (coverage, link lines) and the simulator.
// Node shape: { id, role, x, y, alt, up }.   env: { jammers: [{ x, y, inbandEirpDbm, n }] }
import { RADIO as R, ROLES, COVERAGE as CV, JAM } from './config.js';

const siteExp = (alt) => (alt >= R.airborneAlt ? R.nAir : R.nGround);
const NO_ENV = { jammers: [] };

export function rssiAt(d, altA, altB) {
  const n = (siteExp(altA) + siteExp(altB)) / 2;
  return R.txDbm + 2 * R.antGainDb - (R.pl1m + 10 * n * Math.log10(Math.max(d, 1)));
}

// Sensitivity lost to jamming at a point [dB]: the jammer's in-band power raises the noise floor,
// the receiver then needs JAM.cnrDb above it instead of its normal sensitivity.
export function jamLoss(x, y, env = NO_ENV) {
  let worst = 0;
  for (const j of env.jammers) {
    const d = Math.max(Math.hypot(x - j.x, y - j.y), 30);
    const interference = j.inbandEirpDbm - (R.pl1m + 10 * j.n * Math.log10(d));
    worst = Math.max(worst, interference + JAM.cnrDb - R.sens);
  }
  return worst;
}
// Radius inside which a jammer costs at least `db` of sensitivity.
export const jamRadius = (j, db = CV.jamDegrade) => Math.pow(10, (j.inbandEirpDbm - R.pl1m - (R.sens - JAM.cnrDb + db)) / (10 * j.n));

export function linkBetween(a, b, env = NO_ENV) {
  const d = Math.hypot(a.x - b.x, a.y - b.y, a.alt - b.alt);
  const rssi = rssiAt(d, a.alt, b.alt) - (a.role === 'UAV' || b.role === 'UAV' ? R.uavLossDb : 0);
  const jam = env.jammers.length ? Math.max(jamLoss(a.x, a.y, env), jamLoss(b.x, b.y, env)) : 0;
  return { a: a.id, b: b.id, d, rssi, jam, margin: rssi - R.sens - jam };
}

// Radius at which a relay still gives a "good" cell (towards the reference UAV, no jamming).
export function covRadius(node) {
  const n = (siteExp(node.alt) + siteExp(R.refRxAlt)) / 2;
  const budget = R.txDbm + 2 * R.antGainDb - R.uavLossDb - R.sens - CV.goodMargin - R.pl1m;
  return Math.pow(10, budget / (10 * n));
}

// All usable links between relay-capable nodes that are up.
export function meshLinks(nodes, env = NO_ENV) {
  const rel = nodes.filter((n) => n.up && ROLES[n.role].relay);
  const out = [];
  for (let i = 0; i < rel.length; i++) {
    for (let j = i + 1; j < rel.length; j++) {
      const l = linkBetween(rel[i], rel[j], env);
      if (l.margin >= R.minMargin) out.push(l);
    }
  }
  return out;
}

// Best path from the ground station to every reachable node.
// Cost = hops, weak links (below goodMargin) count triple. UAVs are end nodes only.
// Returns Map id -> { path: [ids from GS], minMargin, lastRssi, lastMargin }
export function routes(nodes, env = NO_ENV) {
  const up = nodes.filter((n) => n.up);
  const gs = up.find((n) => n.role === 'GS');
  const res = new Map();
  if (!gs) return res;
  const best = new Map([[gs.id, { cost: 0, path: [gs.id], minMargin: Infinity, lastRssi: null, lastMargin: Infinity }]]);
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
      const l = linkBetween(cur, n, env);
      if (l.margin < R.minMargin) continue;
      const cost = cb.cost + (l.margin >= R.goodMargin ? 1 : 3);
      const ob = best.get(n.id);
      if (!ob || cost < ob.cost) {
        best.set(n.id, { cost, path: [...cb.path, n.id], minMargin: Math.min(cb.minMargin, l.margin), lastRssi: l.rssi, lastMargin: l.margin });
      }
    }
  }
  for (const [id, b] of best) if (b.path.length - 1 <= R.ttl) res.set(id, b);
  return res;
}

export function inPolygon(x, y, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = poly[i], b = poly[j];
    if ((a.y > y) !== (b.y > y) && x < ((b.x - a.x) * (y - a.y)) / (b.y - a.y) + a.x) inside = !inside;
  }
  return inside;
}

// Cells of the area of operations: grid-aligned squares whose centre lies inside the polygon.
export function aoGrid(ao, cell) {
  const xs = [], ys = [];
  if (ao.length >= 3) {
    const x0 = Math.floor(Math.min(...ao.map((p) => p.x)) / cell) * cell, x1 = Math.max(...ao.map((p) => p.x));
    const y0 = Math.floor(Math.min(...ao.map((p) => p.y)) / cell) * cell, y1 = Math.max(...ao.map((p) => p.y));
    for (let y = y0; y < y1; y += cell) for (let x = x0; x < x1; x += cell) if (inPolygon(x + cell / 2, y + cell / 2, ao)) { xs.push(x); ys.push(y); }
  }
  return { cell, n: xs.length, xs: Float32Array.from(xs), ys: Float32Array.from(ys) };
}

export const CLS = { NONE: 0, MARGINAL: 1, GOOD: 2 };

// Predicted coverage per AO cell, for a UAV at R.refRxAlt over the cell centre:
//   margin = best relay's received level (link budget, distance, height, UAV loss) - sensitivity - jamming loss
// Only relays that are up and themselves have a path to the ground station count.
// good >= CV.goodMargin, marginal >= CV.minMargin, otherwise no link.
export function coverage(nodes, grid, env = NO_ENV) {
  const rt = routes(nodes, env);
  const rel = nodes.filter((n) => n.up && ROLES[n.role].relay && rt.has(n.id));
  const n = grid.n, h = grid.cell / 2;
  const margin = new Float32Array(n), cls = new Uint8Array(n), jam = new Uint8Array(n);
  const count = [0, 0, 0];
  let jammed = 0;
  for (let i = 0; i < n; i++) {
    const cx = grid.xs[i] + h, cy = grid.ys[i] + h;
    let best = -Infinity;
    for (const r of rel) {
      const s = rssiAt(Math.hypot(r.x - cx, r.y - cy, r.alt - R.refRxAlt), r.alt, R.refRxAlt);
      if (s > best) best = s;
    }
    const jl = env.jammers.length ? jamLoss(cx, cy, env) : 0;
    const m = best - R.uavLossDb - R.sens - Math.max(0, jl);
    margin[i] = m;
    cls[i] = m >= CV.goodMargin ? CLS.GOOD : m >= CV.minMargin ? CLS.MARGINAL : CLS.NONE;
    count[cls[i]]++;
    if (jl >= CV.jamDegrade) { jam[i] = 1; jammed++; }
  }
  return {
    grid, margin, cls, jam, total: n, good: count[2], marginal: count[1], none: count[0], jammed,
    pct: n ? Math.round(((count[1] + count[2]) / n) * 100) : 0,
  };
}

// Baseline for the AO: predicted coverage with every known unit up (at its last known position)
// and no jamming. It does not depend on which units are currently lost, so a failure can never
// lower it; it follows the laydown when units are redeployed.
export function healthyCoverage(nodes, grid) {
  return coverage(nodes.map((n) => ({ ...n, up: true })), grid);
}
// Number of cells that have a link in the baseline but none now. Cells without a link in the
// baseline are gaps the operator already knows about and are not counted.
export function lostCells(cov, baseCls) {
  let n = 0;
  for (let i = 0; i < cov.total; i++) if (cov.cls[i] === CLS.NONE && baseCls[i] !== CLS.NONE) n++;
  return n;
}

// Suggest where to put one relay: a coarse search over the AO (at most maxEval candidate cells),
// rated on a coarse grid. Only positions from which the unit still reaches the ground station
// count. Good cells weigh double, so a solid link beats a marginal one. Returns
// { x, y, pct, linked, evaluated } or null when no candidate has a link.
export function suggestPosition(nodes, unitId, ao, env = NO_ENV, { maxEval = 200 } = {}) {
  let c = 500, cand = aoGrid(ao, c);
  while (cand.n > maxEval) { c *= 2; cand = aoGrid(ao, c); }
  let e = 1000, evalGrid = aoGrid(ao, e);
  while (evalGrid.n > 600) { e *= 2; evalGrid = aoGrid(ao, e); }
  let best = null;
  for (let i = 0; i < cand.n; i++) {
    const x = cand.xs[i] + c / 2, y = cand.ys[i] + c / 2;
    const moved = nodes.map((n) => (n.id === unitId ? { ...n, x, y, up: true } : n));
    if (!routes(moved, env).has(unitId)) continue;
    const cov = coverage(moved, evalGrid, env), score = cov.good * 2 + cov.marginal;
    if (!best || score > best.score) best = { x, y, score, pct: cov.pct, linked: cov.good + cov.marginal };
  }
  return best && { x: best.x, y: best.y, pct: best.pct, linked: best.linked, evaluated: cand.n };
}
