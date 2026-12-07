# Software + CAD review and TODO

**Scope:** Software/demo logic and the current CAD/simulation artifacts only. No electronics review. This is a code-review note, not an assessment of the team's physical inventory.

**Refs reviewed:**
- `origin/liam/hackathon-progress` — `6424e50`
- `origin/docs/plan` — `4c9d36b`
- `origin/feature/dart-enclosure` — latest observed `1402a7d`

`main` is an old scaffold and is not the basis of this review. Re-fetch branches before implementing; a newer push may have landed since these refs were inspected.

## Summary

1. The progress document is explicitly planning-only. Its proposed freshness dashboard/state machine is not implemented in the reviewed progress branch.
2. The CAD branch contains a model, generated STL files, a geometry-check script, and a descent-simulation script. Those are useful artifacts, but the scripts and README do not currently agree on STL filenames, and the checker reports conditions without failing when a condition is bad.
3. The descent plot is a deterministic model run under chosen assumptions. It is not measured flight data or a validated prediction. Several assumptions are undocumented in the README, and a couple of its labels/selection steps are internally inconsistent.
4. The older project plan has numerical/software claims that do not agree with its own stated packet sizes and equations. Keep them out of the pitch until reconciled and tested.

## Software/demo TODO

### S1 — Make the planned freshness demo runnable

The progress note (`docs/hackathon-progress.md` on `liam/hackathon-progress`) says “Planning only”; the reviewed branch contains no dashboard, state machine, or test harness.

Implement a small local simulation of a numbered sample feed before connecting any radio adapter:

- [ ] Store a stable message ID, generation time, receive time, and explicitly labelled path for each sample.
- [ ] Display `FRESH`/`STALE` from a declared timeout. Keep the timeout visible and fixed for one run.
- [ ] Display “relay last heard” separately from “source data age”; a relay heartbeat must not refresh source freshness.
- [ ] Ignore duplicate IDs and refuse to mark an old buffered message fresh just because it is newly received.
- [ ] Label simulated paths visibly. Never display a simulated location or path as measured.
- [ ] Add tests for source pause, timeout boundary, duplicate, delayed old message, path loss, and recovery.

**Acceptance:** Pause the sample source; after the declared timeout the UI becomes stale. Deliver an old buffered record; the UI stays stale. Deliver a newly generated unique record over the alternate test path; the UI becomes fresh and displays its ID, age, receive time, and path.

### S2 — Define truthful metrics before adding features

- [ ] Count unique message IDs at the destination; keep retries/duplicates separate.
- [ ] Define what “delivered” means at the application layer (parsed and accepted at destination), rather than treating an underlying radio acknowledgement as application delivery.
- [ ] Log raw events for each run (generated IDs, receive events, path, timestamps, stale transitions) as CSV/JSON under `data/` and commit the run configuration.
- [ ] Report delivery ratio and latency only from a reproducible run; clearly state test environment and whether timestamps share a clock.

### S3 — De-scope architecture promises that have no reviewed implementation

In `docs/plan.md` and `docs/architecture.md` at `origin/docs/plan`, multi-hop forwarding, self-healing, encryption, dashboard, link-budget calculator, and GPS-denied localization are described as build/demo features. The corresponding software tree on that ref contains only placeholders. The progress branch is more accurate when it labels itself planning-only.

- [ ] Tag each feature `implemented`, `tested`, `planned`, or `out of scope` in one status table.
- [ ] Keep multi-hop routing, cryptographic protection, image/video transfer, localization, and coverage calculations out of the demo claim until code and test results exist.
- [ ] Do not present mock paths, map markers, or planned radio behavior as measured results.

### S4 — Reconcile the old plan's calculations

These are arithmetic consistency issues, independent of radio hardware:

- `docs/plan.md:19` claims forty 38-byte chunks (1,520 bytes) take 0.15 s at 500 kbit/s or 1.5 s at 38.4 kbit/s. Payload-only serialization is about **24 ms** and **317 ms**, respectively. Real framing, scheduling, retries, and forwarding add time; the written numbers do not follow from the stated byte count/rates.
- `docs/plan.md:19`, `docs/plan.md:44`, `docs/architecture.md:19` cap a frame at 48 bytes and payload at 23 bytes. A described 38-byte chunk plus a 6-byte IV, 11-byte header, and 8-byte tag totals **63 bytes**, so those statements cannot all be true at once.
- The stated ideal receive-noise reduction from 540 kHz to 58 kHz is `10 log10(540/58) ≈ 9.7 dB`, and about **89.3%** of flat noise power lies outside the narrower bandwidth. This calculation alone is not evidence of real-world communication reliability.
- The `<200 ms` latency statement does not follow from the plan's own worst-case jitter: `2 × 3 × (12 ms serialization + 25 ms wait) ≈ 222 ms` RTT before queues, retries, or processing.

- [ ] Choose one frame format and derive its actual maximum length/airtime in a small tested calculation.
- [ ] Remove or qualify the latency/throughput claims until measured on the implemented path.

## CAD/model review and TODO

Reviewed files on `origin/feature/dart-enclosure`: `hardware/dart/README.md`, `make_dart.py`, `check.py`, `sim_descent.py`, `sim_results.json`, `slice_all.py`, and the committed `stl/dart_*.stl` files.

### C1 — CAD artifact generation and checking are not reproducible as documented

- `make_dart.py` writes `lite_*.stl`; `check.py` and `slice_all.py` load `lite_*.stl`; README and committed artifacts use `dart_*.stl`. Thus the documented check/slice commands do not consume the committed `stl/` folder as named.
- `check.py` prints collision/path results but does not assert expected conditions or return failure for them. A blocked path or overlap can still look like a successful script run.
- `make_dart.py`'s header dimensions/filenames differ from the current constants and outputs (for example the header says 60/160/60 mm while constants specify 45/158/50 mm).
- The latest branch adds printer plate-split options in `slice_all.py`, but the README does not document them. The slicing loop still invokes slicer jobs sequentially; don't describe this as parallel slicing unless it is actually orchestrated and tested.

- [ ] Pick one STL naming convention and make generator, checker, slicer, README, and committed artifacts agree.
- [ ] Make geometry checks return a non-zero status on failure; print a compact pass/fail summary.
- [ ] Document exact dependencies, slicer version/profile bundle requirements, commands, and whether generated files match the checked-in snapshot.
- [ ] Run the checker against freshly generated files in a clean temporary directory; record its result. The existing committed STL geometry was observed watertight, but that alone does not prove fit, strength, or deployment performance.

### C2 — Descent-simulation results are hypothesis outputs, not validation

The model uses a point mass and configured drag/wind profile; no measured flight data are supplied. The checked-in JSON is a snapshot, not an automated regression test. Parameters such as total mass, altitude, wind reference/exponent, drag coefficients, fill distance, trigger delay, altitude error and constraint thresholds drive the reported outputs.

Review observations:

- README labels 5/10 m/s as “Bodenwind”; the function treats this as the **10 m reference wind** and extrapolates with altitude. The label should match the model input.
- The chosen 15 m/s drogue value is selected by the code's configured 25 J failure-energy cutoff and the 1 m/s search grid. It is a result of that chosen constraint, not a measured optimum.
- The selection pass/fail run uses `dt=0.02`, while reported nominal result uses `dt=0.01`; a separate free-fall case uses `dt=0.005`. Results/constraints therefore are not calculated with one common step size.
- In a read-only convergence run of the current 5 m/s case at `dt = 0.04, 0.02, 0.01, 0.005`, drift stayed about 1,328.5–1,328.7 m and landing vertical speed about 4.99 m/s, while reported peak acceleration changed from about 4.47 g to 4.24 g. This is numerical stability for that specific model/parameter set—not correspondence with a real flight.
- A single scalar wind-speed profile cannot represent changing horizontal wind direction with altitude or time. No front-specific wind observation or validated forecast is included.

- [ ] Label every result as simulation and list the exact inputs/assumptions next to each output.
- [ ] Keep “wind at 10 m” distinct from surface/ground observations.
- [ ] Use a single documented timestep for constraint evaluation and reported output; add automated convergence/regression tests.
- [ ] To evaluate a generic public-data drift model, use a historical weather forecast archived as it was available before a radiosonde flight, then compare its predicted track with the later observed public track. Report prediction error/uncertainty; do not tune on the same flight and call it a forecast.
- [ ] Keep any CAD/render or simulation-only visualization labelled as such; it is not evidence of physical fit or performance.

This review does not specify or optimize a real payload release, flight, landing, or operational deployment system. It only identifies reproducibility and evidence gaps in the current repository artifacts.

## Recommended implementation order

1. Make S1's local freshness state machine and tests runnable.
2. Log a complete sample run and define the displayed metrics (S2).
3. Bring the existing CAD scripts/artifacts into agreement and make failures machine-detectable (C1).
4. Reconcile the old plan's arithmetic and mark unsupported features planned, not built (S3/S4).
5. Treat the drift simulation as a research hypothesis until it is compared against independent public observations using a forecast snapshot (C2).

## Review provenance and limits

- This document consolidates read-only software and CAD reviews; it is not an electronics review.
- Current files were inspected at the refs listed above. Teammates may have newer local/pushed work; fetch and re-review before using this as a current-state inventory.
- The 1D model convergence numbers above were run in a temporary copy using its current code and parameters. No physical test, print, flight, or radio test was performed for this review.
