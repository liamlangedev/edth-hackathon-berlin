// Pure polygon helpers for the area of operations (AO). Points are { x, y } in metres.
// Nothing here touches the DOM or app state, so it is covered by test/aogeom.test.mjs.

const copy = (pts) => pts.map((p) => ({ x: p.x, y: p.y }));

// Area [m^2] (shoelace formula, sign dropped).
export function polygonArea(pts) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) { const p = pts[i], q = pts[(i + 1) % pts.length]; a += p.x * q.y - q.x * p.y; }
  return Math.abs(a) / 2;
}

export function centroid(pts) {
  return { x: pts.reduce((a, p) => a + p.x, 0) / pts.length, y: pts.reduce((a, p) => a + p.y, 0) / pts.length };
}

// True if any two non-adjacent edges of the closed outline cross.
export function selfIntersects(pts) {
  const cross = (a, b, c) => (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
  const hit = (a, b, c, d) => cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0;
  const n = pts.length;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    if (j === i + 1 || (i === 0 && j === n - 1)) continue;   // neighbours share a corner
    if (hit(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n])) return true;
  }
  return false;
}

// Midpoint of every edge; midpoints(pts)[i] lies between vertex i and vertex i + 1.
export const midpoints = (pts) => pts.map((p, i) => { const q = pts[(i + 1) % pts.length]; return { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 }; });

// Edits return a new array and leave the input untouched (the undo stack keeps the old ones).
export function moveVertex(pts, i, p) { const out = copy(pts); out[i] = { x: p.x, y: p.y }; return out; }
export function insertVertex(pts, afterIndex, p) { const out = copy(pts); out.splice(afterIndex + 1, 0, { x: p.x, y: p.y }); return out; }
export function removeVertex(pts, i) { const out = copy(pts); out.splice(i, 1); return out; }
export function translate(pts, dx, dy) { return pts.map((p) => ({ x: p.x + dx, y: p.y + dy })); }

// Distance from point p to the segment a-b.
export function distToSegment(p, a, b) {
  const dx = b.x - a.x, dy = b.y - a.y, len2 = dx * dx + dy * dy;
  const t = len2 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / len2)) : 0;
  return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
}
// Distance from p to the nearest edge of the closed outline.
export function distToOutline(p, pts) {
  let d = Infinity;
  for (let i = 0; i < pts.length; i++) d = Math.min(d, distToSegment(p, pts[i], pts[(i + 1) % pts.length]));
  return d;
}

// Why a polygon cannot be used as an AO, or '' if it can.
//   inside(p)   -> is the point allowed (inside the sector)?
//   cells(pts)  -> number of coverage cells the polygon would contain
export function aoProblem(pts, { inside = () => true, cells = () => Infinity, minCells = 4, minGap = 10 } = {}) {
  if (pts.length < 3) return 'NEEDS AT LEAST 3 POINTS';
  if (pts.some((p) => !inside(p))) return 'A POINT IS OUTSIDE THE SECTOR';
  const n = pts.length;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    if (Math.hypot(pts[i].x - pts[j].x, pts[i].y - pts[j].y) < minGap) return 'TWO POINTS ARE THE SAME';
  }
  if (selfIntersects(pts)) return 'OUTLINE CROSSES ITSELF';
  if (cells(pts) < minCells) return `TOO SMALL OR A LINE: UNDER ${minCells} CELLS`;
  return '';
}
