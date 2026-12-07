/* Measurement view logic: deadline hit rate, verdicts and data age.
 *
 * Browser: loaded as a classic script, exposes window.MeshMeasurement.
 * Node (tests): require("./measurement.js").
 * No DOM access here, so the rules are testable without a browser.
 *
 * The numbers come from the load test artifact (POST /api/measurements). The
 * dashboard only displays them; it never recomputes latency from raw events.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MeshMeasurement = api;
})(typeof self !== "undefined" ? self : this, function () {
  const THRESHOLD_RATE = 50;      // events/s the demo threshold applies to
  const THRESHOLD_HIT_PCT = 99;   // percent inside the deadline
  const VERDICT = {
    met: { cls: "ok", label: "erfüllt" },
    failed: { cls: "bad", label: "nicht erfüllt" },
    point: { cls: "unk", label: "Messpunkt" },
  };

  const num = (value) => (typeof value === "number" && Number.isFinite(value) ? value : null);

  /** Same rule as the load test report: 50/s, at least 99 % inside, nothing missing. */
  function verdict(run) {
    const target = num(run && run.targetRate);
    const hit = num(run && run.capture && run.capture.hitRatePct);
    const missing = num(run && run.store && run.store.missingIds);
    if (hit === null) return "point";
    if (target !== null && target > THRESHOLD_RATE) return "point";
    return hit >= THRESHOLD_HIT_PCT && missing === 0 ? "met" : "failed";
  }

  /** The stored verdict text wins (it was written with the run), the rule is the fallback. */
  function verdictBadge(run) {
    const stored = run && run.verdict;
    if (typeof stored === "string" && stored) {
      if (/Messpunkt/i.test(stored)) return VERDICT.point;
      if (/nicht/i.test(stored)) return VERDICT.failed;
      if (/erf/i.test(stored)) return VERDICT.met;
    }
    return VERDICT[verdict(run)];
  }

  function quantile(block, key) {
    const value = num(block && block[key]);
    return value === null ? null : value;
  }

  function maxOf(values) {
    const numbers = values.filter((value) => value !== null);
    return numbers.length ? Math.max(...numbers) : null;
  }

  function minOf(values) {
    const numbers = values.filter((value) => value !== null);
    return numbers.length ? Math.min(...numbers) : null;
  }

  function sumOf(values) {
    return values.reduce((total, value) => total + (num(value) || 0), 0);
  }

  /**
   * Fold the stored artifact into the numbers the panel shows.
   * Missing fields stay null, so the UI can print "unbekannt" instead of 0.
   */
  function summarize(payload) {
    const runs = Array.isArray(payload && payload.runs) ? payload.runs : [];
    const captures = runs.map((run) => run.capture || {});
    const stores = runs.map((run) => run.store || {});
    const fresh = runs.map((run) => run.freshness || {});
    const verdicts = { met: 0, failed: 0, point: 0 };
    for (const run of runs) {
      const badge = verdictBadge(run);
      if (badge === VERDICT.met) verdicts.met += 1;
      else if (badge === VERDICT.failed) verdicts.failed += 1;
      else verdicts.point += 1;
    }
    const hitRates = captures.map((capture) => num(capture.hitRatePct));
    const result = {
      runs: runs.length,
      patterns: [...new Set(runs.map((run) => run.pattern).filter(Boolean))],
      profiles: [...new Set(runs.map((run) => run.profile).filter(Boolean))],
      offered: sumOf(captures.map((capture) => capture.offered)),
      started: sumOf(captures.map((capture) => capture.started)),
      confirmed: sumOf(captures.map((capture) => capture.confirmed)),
      failed: sumOf(captures.map((capture) => capture.failed)),
      notStarted: sumOf(captures.map((capture) => capture.notStarted)),
      stored: sumOf(stores.map((block) => block.stored)),
      missingIds: sumOf(stores.map((block) => block.missingIds)),
      minHitRatePct: minOf(hitRates),
      maxStartShownP95: maxOf(captures.map((capture) => quantile(capture.startDelayMs, "p95"))),
      maxAckP95: maxOf(captures.map((capture) => quantile(capture.ackMs, "p95"))),
      maxSojournP95: maxOf(captures.map((capture) => quantile(capture.sojournMs, "p95"))),
      maxBacklogMs: maxOf(captures.map((capture) => num(capture.maxBacklogMs))),
      deadlineMs: maxOf(captures.map((capture) => num(capture.deadlineMs))),
      verdicts,
      channels: sumOf(fresh.map((block) => block.channels)),
      dated: sumOf(fresh.map((block) => block.dated)),
      unknownAge: sumOf(fresh.map((block) => block.unknown)),
      missingValues: sumOf(fresh.map((block) => block.missing)),
      staleValues: sumOf(fresh.map((block) => block.stale)),
      ageP50: maxOf(fresh.map((block) => quantile(block.ageS, "p50"))),
      ageP95: maxOf(fresh.map((block) => quantile(block.ageS, "p95"))),
    };
    result.worstRun = runs
      .map((run, index) => ({ run, hit: hitRates[index] }))
      .filter((entry) => entry.hit !== null)
      .sort((a, b) => a.hit - b.hit)[0] || null;
    return result;
  }

  /** "vor 12 min" for the artifact age; unknown stays unknown. */
  function issuedAgo(createdAt, nowMs) {
    const created = num(createdAt);
    const now = num(nowMs);
    if (created === null || now === null) return "unbekannt";
    const seconds = Math.max(0, Math.round(now / 1000 - created));
    if (seconds < 90) return `vor ${seconds} s`;
    if (seconds < 5400) return `vor ${Math.round(seconds / 60)} min`;
    if (seconds < 172800) return `vor ${Math.round(seconds / 3600)} h`;
    return `vor ${Math.round(seconds / 86400)} d`;
  }

  /** Milliseconds with one decimal; null stays unknown, never 0. */
  function ms(value) {
    const number = num(value);
    return number === null ? "unbekannt" : number.toLocaleString("de-DE", { maximumFractionDigits: 1 });
  }

  /** Whole numbers with thousands separators; null stays unknown. */
  function count(value) {
    const number = num(value);
    return number === null ? "unbekannt" : Math.round(number).toLocaleString("de-DE");
  }

  function pct(value) {
    const number = num(value);
    return number === null ? "unbekannt" : number.toLocaleString("de-DE", { maximumFractionDigits: 2 });
  }

  return { THRESHOLD_RATE, THRESHOLD_HIT_PCT, VERDICT, verdict, verdictBadge, summarize, issuedAgo, ms, pct, count };
});
