// Run: node --test src/dashboard/test/*.test.mjs
// Guards the coverage baseline: a failure must never lower it, and only cells that had a link in
// the baseline and have none now count (and are drawn) as lost.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SECTOR as S, JAMMERS } from '../config.js';
import { aoGrid, coverage, healthyCoverage, lostCells, CLS } from '../model.js';
import { SimSource } from '../sim.js';

const grid = aoGrid([{ x: 0, y: 0 }, { x: S.w, y: 0 }, { x: S.w, y: S.h }, { x: 0, y: S.h }], 500);
const units = () => new SimSource().units.map((u) => ({ ...u }));
const down = (list, ...ids) => list.map((u) => (ids.includes(u.id) ? { ...u, up: false } : u));

test('baseline ignores which units are currently lost', () => {
  const all = healthyCoverage(units(), grid);
  const withB2Down = healthyCoverage(down(units(), 'B-2'), grid);
  assert.equal(withB2Down.pct, all.pct);
  assert.deepEqual([...withB2Down.cls], [...all.cls]);
});

test('baseline ignores jamming, the current picture does not', () => {
  const base = healthyCoverage(units(), grid);
  const jammed = coverage(units(), grid, { jammers: JAMMERS });
  assert.ok(jammed.pct < base.pct);
  assert.ok(lostCells(jammed, base.cls) > 0);
});

test('nothing is lost while every unit is up', () => {
  const base = healthyCoverage(units(), grid);
  const now = coverage(units(), grid);
  assert.equal(now.pct, base.pct);
  assert.equal(lostCells(now, base.cls), 0);
});

test('losing B-2 lowers coverage and marks exactly the cells that lost their link', () => {
  const base = healthyCoverage(down(units(), 'B-2'), grid);   // computed while B-2 is already down
  const now = coverage(down(units(), 'B-2'), grid);
  assert.ok(base.pct - now.pct >= 20, `expected a large drop, got ${base.pct} -> ${now.pct}`);
  let expected = 0, baselineGaps = 0;
  for (let i = 0; i < grid.n; i++) {
    if (now.cls[i] === CLS.NONE && base.cls[i] !== CLS.NONE) expected++;
    if (base.cls[i] === CLS.NONE) baselineGaps++;
  }
  assert.equal(lostCells(now, base.cls), expected);
  assert.ok(expected > 0);
  // Gaps that exist in the baseline are not counted as lost.
  assert.equal(now.none, expected + baselineGaps);
});

test('a roster that is still filling gives a lower baseline than the full one', () => {
  // The app therefore recomputes the baseline on every pass instead of freezing the first value.
  const partial = healthyCoverage(units().filter((u) => u.id !== 'B-2'), grid);
  const full = healthyCoverage(units(), grid);
  assert.ok(partial.pct < full.pct);
});

test('restoring the unit clears every lost cell', () => {
  const base = healthyCoverage(units(), grid);
  assert.equal(lostCells(coverage(units(), grid), base.cls), 0);
});
