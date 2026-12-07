// Tests for src/static/measurement.js: node --test src/test_measurement_ui.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const { verdict, verdictBadge, summarize, issuedAgo, ms, pct, count, VERDICT } = require("./static/measurement.js");

function run(overrides = {}) {
  return Object.assign(
    {
      profile: "100 Stationen, 50/s",
      repeat: 1,
      pattern: "even",
      verdict: "erfüllt",
      targetRate: 50,
      capture: {
        offered: 3000, started: 3000, confirmed: 3000, failed: 0, notStarted: 0,
        inTime: 3000, late: 0, hitRatePct: 100, maxBacklogMs: 63.4, deadlineMs: 250,
        startDelayMs: { p95: 0.2, p50: 0.1 }, ackMs: { p95: 9.8 }, sojournMs: { p95: 9.9 },
      },
      store: { stored: 3000, missingIds: 0 },
      freshness: { channels: 100, dated: 100, unknown: 0, missing: 0, stale: 0, ageS: { p50: 3.05, p95: 3.95 } },
    },
    overrides,
  );
}

test("a 50/s run inside the deadline with nothing missing counts as met", () => {
  assert.equal(verdict(run()), "met");
  assert.equal(verdictBadge(run()).label, "erfüllt");
});

test("150/s stays a measurement point, never a promise", () => {
  const point = run({ targetRate: 150, verdict: "Messpunkt (keine Zusage)", capture: Object.assign(run().capture, { hitRatePct: 99.9 }) });
  assert.equal(verdict(point), "point");
  assert.equal(verdictBadge(point).label, "Messpunkt");
});

test("one missing id at 50/s fails the demo threshold even at 99.99 %", () => {
  const withGap = run({ verdict: undefined, store: { stored: 2999, missingIds: 1 },
    capture: Object.assign(run().capture, { hitRatePct: 99.99 }) });
  assert.equal(verdict(withGap), "failed");
  assert.equal(verdictBadge(withGap).cls, "bad", "without a stored text the rule decides");
});

test("the stored verdict text wins over the recomputed rule", () => {
  const storedFailed = run({ verdict: "nicht erfüllt" });
  assert.equal(verdictBadge(storedFailed).label, "nicht erfüllt");
});

test("summarize folds counts, worst run and data age without inventing numbers", () => {
  const payload = {
    runs: [
      run(),
      run({
        profile: "1000 Stationen, 150/s", pattern: "burst", verdict: "Messpunkt (keine Zusage)", targetRate: 150,
        capture: { offered: 9000, started: 9000, confirmed: 9000, failed: 0, notStarted: 0, inTime: 8984, late: 16, hitRatePct: 99.82, maxBacklogMs: 278.5, deadlineMs: 250, startDelayMs: { p95: 86.5 }, ackMs: { p95: 84.6 }, sojournMs: { p95: 112.1 } },
        store: { stored: 9000, missingIds: 0 },
        freshness: { channels: 1000, dated: 980, unknown: 20, missing: 0, stale: 3, ageS: { p50: 5.3, p95: 8.3 } },
      }),
    ],
  };
  const block = summarize(payload);
  assert.equal(block.runs, 2);
  assert.equal(block.offered, 12000);
  assert.equal(block.stored, 12000);
  assert.equal(block.missingIds, 0);
  assert.equal(block.minHitRatePct, 99.82);
  assert.equal(block.maxStartShownP95, 86.5, "the burst start delay is the worst case");
  assert.equal(block.maxAckP95, 84.6);
  assert.equal(block.maxSojournP95, 112.1);
  assert.deepEqual(block.verdicts, { met: 1, failed: 0, point: 1 });
  assert.equal(block.channels, 1100);
  assert.equal(block.dated, 1080);
  assert.equal(block.unknownAge, 20, "unknown ages are counted separately");
  assert.equal(block.staleValues, 3);
  assert.equal(block.ageP95, 8.3);
  assert.equal(block.worstRun.hit, 99.82);
  assert.deepEqual(block.profiles.sort(), ["100 Stationen, 50/s", "1000 Stationen, 150/s"].sort());
});

test("missing fields stay unknown instead of turning into zero", () => {
  const block = summarize({ runs: [run({ capture: { offered: 10, hitRatePct: 100 }, store: { stored: 10, missingIds: 0 }, freshness: {} })] });
  assert.equal(block.maxStartShownP95, null);
  assert.equal(block.ageP50, null);
  assert.equal(block.channels, 0);
  assert.equal(ms(null), "unbekannt");
  assert.equal(pct(null), "unbekannt");
  assert.equal(ms(9.84), "9,8");
  assert.equal(pct(99.82), "99,82");
  assert.equal(count(99000), "99.000", "counts use German thousands separators");
  assert.equal(count(null), "unbekannt");
  assert.equal(count(0), "0");
});

test("an empty artifact summarizes to zero runs without throwing", () => {
  const block = summarize({});
  assert.equal(block.runs, 0);
  assert.equal(block.minHitRatePct, null);
  assert.equal(block.worstRun, null);
});

test("age text is relative and never negative", () => {
  const now = 1700000000 * 1000;
  assert.equal(issuedAgo(1700000000 - 30, now), "vor 30 s");
  assert.equal(issuedAgo(1700000000 - 600, now), "vor 10 min");
  assert.equal(issuedAgo(1700000000 - 7200, now), "vor 2 h");
  assert.equal(issuedAgo(1700000000 + 60, now), "vor 0 s");
  assert.equal(issuedAgo(null, now), "unbekannt");
  assert.equal(VERDICT.met.cls, "ok");
});
