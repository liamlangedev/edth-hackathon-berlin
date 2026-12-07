// Run: node --test src/dashboard/test/*.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { polygonArea, centroid, selfIntersects, midpoints, moveVertex, insertVertex, removeVertex, translate, distToSegment, distToOutline, aoProblem } from '../aogeom.js';
import { aoGrid } from '../model.js';

const sq = [{ x: 0, y: 0 }, { x: 2000, y: 0 }, { x: 2000, y: 2000 }, { x: 0, y: 2000 }];
const bowtie = [{ x: 0, y: 0 }, { x: 2000, y: 2000 }, { x: 2000, y: 0 }, { x: 0, y: 2000 }];
const concave = [{ x: 0, y: 0 }, { x: 3000, y: 0 }, { x: 3000, y: 3000 }, { x: 1500, y: 1000 }, { x: 0, y: 3000 }];
const opts = { inside: (p) => p.x >= 0 && p.y >= 0 && p.x <= 24000 && p.y <= 16000, cells: (pts) => aoGrid(pts, 500).n };

test('area and centroid', () => {
  assert.equal(polygonArea(sq), 4e6);
  assert.equal(polygonArea([...sq].reverse()), 4e6);          // winding does not matter
  assert.deepEqual(centroid(sq), { x: 1000, y: 1000 });
});

test('self-intersection', () => {
  assert.equal(selfIntersects(sq), false);
  assert.equal(selfIntersects(concave), false);
  assert.equal(selfIntersects(bowtie), true);
});

test('midpoints sit between consecutive vertices, including the closing edge', () => {
  assert.deepEqual(midpoints(sq), [{ x: 1000, y: 0 }, { x: 2000, y: 1000 }, { x: 1000, y: 2000 }, { x: 0, y: 1000 }]);
});

test('edits return new arrays and leave the original alone', () => {
  const before = JSON.stringify(sq);
  const moved = moveVertex(sq, 1, { x: 2500, y: -0 });
  assert.equal(moved[1].x, 2500);
  const ins = insertVertex(sq, 3, { x: -500, y: 1000 });     // after the last vertex = on the closing edge
  assert.equal(ins.length, 5); assert.deepEqual(ins[4], { x: -500, y: 1000 });
  const ins0 = insertVertex(sq, 0, { x: 1000, y: -300 });
  assert.deepEqual(ins0[1], { x: 1000, y: -300 }); assert.deepEqual(ins0[2], sq[1]);
  const rem = removeVertex(sq, 0);
  assert.equal(rem.length, 3); assert.deepEqual(rem[0], sq[1]);
  const tr = translate(sq, 100, -50);
  assert.deepEqual(tr[2], { x: 2100, y: 1950 });
  assert.equal(polygonArea(tr), polygonArea(sq));
  assert.equal(JSON.stringify(sq), before);
  assert.notEqual(moved[0], sq[0]);                            // deep copies, safe for an undo stack
});

test('distance to a segment and to the outline', () => {
  assert.equal(distToSegment({ x: 1000, y: 300 }, sq[0], sq[1]), 300);
  assert.equal(distToSegment({ x: -300, y: -400 }, sq[0], sq[1]), 500);   // beyond the end: to the endpoint
  assert.equal(distToOutline({ x: 1000, y: 1000 }, sq), 1000);
  assert.equal(distToOutline({ x: 2000, y: 700 }, sq), 0);
});

test('aoProblem accepts a sound polygon and names what is wrong with a bad one', () => {
  assert.equal(aoProblem(sq, opts), '');
  assert.equal(aoProblem(concave, opts), '');
  assert.match(aoProblem(sq.slice(0, 2), opts), /3 POINTS/);
  assert.match(aoProblem(bowtie, opts), /CROSSES/);
  assert.match(aoProblem(moveVertex(sq, 0, { x: -10, y: 0 }), opts), /OUTSIDE/);
  assert.match(aoProblem(moveVertex(sq, 1, { x: 3, y: 2 }), opts), /SAME/);
  assert.match(aoProblem([{ x: 0, y: 0 }, { x: 4000, y: 4000 }, { x: 8000, y: 8000 }], opts), /TOO SMALL/);   // a line
  assert.match(aoProblem([{ x: 100, y: 100 }, { x: 700, y: 100 }, { x: 700, y: 700 }], opts), /TOO SMALL/);
});

test('dragging a corner across the opposite edge is caught', () => {
  const dragged = moveVertex(sq, 0, { x: 2600, y: 1000 });     // pulled out through the right-hand edge
  assert.equal(selfIntersects(dragged), true);
});
