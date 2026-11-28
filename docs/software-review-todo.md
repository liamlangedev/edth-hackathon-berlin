# Software review and TODO

**Purpose:** Turn the current repo into a demo whose claims match what the code actually does. This is a read-only review translated into implementation tasks; it does not claim the planned features already work.

**Refs checked:** `origin/docs/plan` (`4c9d36b`), `origin/hardware/nrf24-pa-lna` (`8c45cc9`), `origin/hardware/build-plan` (`47f5286`), `origin/liam/hackathon-progress` (`6424e50`), and the balloon/CAD branch `origin/feature/dart-enclosure` (`1402a7d`). `main` was not used as the current project source. The last two refs contain no runnable firmware/dashboard; check `git fetch --all` before treating these SHAs as the latest team work.

**Scope:** Lab-only communication continuity and software correctness. This is not an implementation plan for operational drone control, targeting, deployed mesh routing, stealth, or resistance to jamming. Hardware wiring/power review is owned separately and is intentionally out of scope here.

## Executive summary

- The only executable radio code found in the reviewed refs is `hardware/nrf24_transmitter.ino` and `hardware/nrf24_receiver.ino`: a **two-node, one-way nRF24L01+ point-to-point test**.
- That sketch pair does not implement a relay, mesh, application-level ACK, dashboard, stale-data state, persistent queue, or self-healing.
- `docs/plan.md` currently labels multi-hop forwarding, encryption, a dashboard, and self-healing as demo requirements, but the corresponding `src/` tree is empty apart from `.gitkeep`.
- The honest starting point is a short numbered test feed with explicit stale/fresh behavior. Add hardware forwarding only after the end-to-end state works in a software harness.

## What the code currently proves

| Artifact | Demonstrated by the code | Not demonstrated |
|---|---|---|
| `hardware/nrf24_transmitter.ino` + `hardware/nrf24_receiver.ino` | The TX sends a packed 6-byte record once per second. The nRF24 hardware auto-ACK can report that the peer radio received a CRC-valid frame. The RX prints counters and estimates sequence gaps for a short in-order run. | App delivery/processing ACK; a relay; multi-hop; duplicate suppression; reconnect behavior; fresh/stale display; CC1101/433 MHz; a dashboard; any performance beyond the reported short bench setup. |
| `docs/hackathon-progress.md` on `liam/hackathon-progress` | A clearly marked **planning-only** description and a proposed pass/fail sequence. | Runnable code: the stated local software transport, UI and stale timer are not present in that ref. |
| `hardware/dart/sim_descent.py` on `feature/dart-enclosure` | A deterministic point-mass calculation under its programmed assumptions. | Radio/software behavior or measured flight, wind, servo, parachute, or delivery performance. Not part of this software sprint. |

## Specific review findings

### A. ACK and delivery semantics

`hardware/nrf24_transmitter.ino` reports `DELIVERED (ACK)` from `radio.write()`. For the nRF24 Enhanced ShockBurst path, that is a **link-layer radio acknowledgement**, not proof the receiver application parsed, stored, displayed, or forwarded the test record. No application-level ACK packet is implemented.

`failedCount` in the transmitter therefore counts a failed radio-ACK exchange, not a count of unique data messages lost at the application. A lost ACK can also cause a retransmission and duplicate reception. UI/log wording should say **radio ACK** unless the application returns an ACK containing the test message ID.

**TODO:** give every test message a stable ID; count each unique ID once at the application; if claiming application delivery, send a receiver-generated ACK containing that ID and only mark delivered after it is received.

### B. Receiver loss counter is not relay-ready

`hardware/nrf24_receiver.ino::checkLostMessages()` assumes packets arrive once, in sequence, from one sender. It does not handle `uint16_t` wrap, duplicates, out-of-order packets or transmitter restart. Its `radio.available()` use does not tell the display whether a source message was received directly or forwarded by a relay. Consequently this counter cannot establish end-to-end relay delivery.

**TODO:** use a wider monotonic test ID in the software protocol, maintain a set/window of seen IDs, and record `source_id`, `message_id`, `received_at`, and `path_id` separately. Keep the nRF hardware ACK metric separate from unique application delivery.

### C. Freshness and path state are not implemented

The planned progress note correctly distinguishes **relay recently heard** from **fresh source data at destination**, but the checked repo has no timer/UI implementation. A heartbeat proves recent reception of that heartbeat; it does not prove a source feed is live. Silence means “not recently received,” not proof a unit is powered off.

**TODO:** represent each observation with a generation timestamp from the test harness (use one shared clock for a desktop software simulation) and make the UI derive `FRESH` / `STALE` from a configurable, visible timeout. Keep “relay last heard” and “source data age” as separate fields. Old or duplicate payloads must never reset freshness.

### D. The planned demo is not runnable from the progress ref

`docs/hackathon-progress.md` says “Planning only.” Its planned local software transport, dashboard and status changes have no implementation in that branch. No package manifest, setup guide, test, or recorded radio CSV was found in the reviewed refs.

**TODO:** first make the state machine runnable with a deterministic local simulator and a written one-command start/test path. Label all simulated links visibly. Then connect only a proven real radio path as an adapter; don't silently mix simulated and radio data.

### E. Plan's protocol and calculations contradict themselves

In `origin/docs/plan:docs/plan.md` and `origin/docs/plan:docs/architecture.md`:

- Frame description allows **23 B payload**, but the image example says **38 B chunks** plus 6 B IV, 11 B encrypted header and 8 B MIC: **63 B**, not the stated 48 B maximum. A 38 B application payload cannot fit that frame.
- Forty 38-byte chunks equal 1,520 B before radio overhead. Ideal serialization is **24.3 ms at 500 kbit/s** or **316.7 ms at 38.4 kbit/s**. These are not 0.15 s and 1.5 s respectively. Retries, headers, contention and half-duplex relaying increase the actual time.
- At 500 kbit/s, a 63-byte frame takes about **1.0 ms** to serialize, but the stated 48-byte frame at 38.4 kbit/s takes **10 ms**, before framing gaps or contention. Use the actual chosen frame format consistently.
- The text equates reducing a 540 kHz receive bandwidth to 58 kHz with 18 dB gain. The ideal white-noise bandwidth ratio is `10 log10(540/58) = 9.69 dB`, with about `89.3%` of the noise power outside the narrower bandwidth. This arithmetic alone does not prove improved link reliability in a real receiver.
- The `<200 ms` claim does not follow from the stated worst-case jitter: three 12 ms one-way serializations plus up to 25 ms per-hop wait is 111 ms one way, or **222 ms RTT**, before queueing, retries, processing or any additional backoff. Treat the latency as unverified until measured.
- The nRF24 is 2.4 GHz, not sub-GHz; do not describe it as the CC1101's same-band node.

**TODO:** before implementing or presenting these features, select one packet format and write a small executable calculation/test for maximum frame length and air-time. Replace theoretical values with measured latency and delivery distributions, and label the link configuration used.

### F. Architecture and implemented software diverge

The plan describes a single RadioLib firmware for CC1101/nRF24, encrypted multi-hop forwarding, a browser dashboard, and a coverage calculator. In the reviewed refs there is no `src/firmware`, dashboard, simulator, build manifest, or test suite; the available nRF code uses the TMRh20 `RF24` library. Claims about runtime channel rotation, raw-register features, or end-to-end encryption have no corresponding implementation in the reviewed code.

**TODO:** either implement a feature and demonstrate it, or move it to a clearly labelled “future work” list. Avoid creating interfaces for multiple radios, routing modes, key rotation, or dashboards until a single end-to-end bench flow works.

## Recommended software TODO, in order

### P0 — Agree on the demo contract

- [ ] Write one sentence naming the **lab user**, the event the demo reproduces, and the minimum outcome it tests.
- [ ] Define exact labels: `SIMULATED`, `RADIO`, `FRESH`, `STALE`, `LAST HEARD`; do not show a simulated path as a measured radio path.
- [ ] Decide one message format and freshness timeout for the demo. Keep the timeout fixed during a test run and show it in the UI.

**Done when:** a reviewer can tell from the screen and output log which path is real, which is simulated, and when the latest source value was generated and received.

### P1 — Implement the pure-software state machine first

- [ ] Add a small local test harness that emits uniquely numbered sample measurements on a primary path and a clearly labelled alternate/simulated path.
- [ ] Implement destination states from source age and unique message IDs. A path/heartbeat event must not refresh the source-data clock.
- [ ] Exercise no-path, delayed old message, duplicate, reordered message, source pause, recovery, and alternate-path cases.
- [ ] Add automated tests for timeout boundary behavior and clock reset/restart.

**Acceptance:** stop the source; destination changes to stale after the declared timeout. Deliver an old buffered test record; it remains stale. Resume with a fresh new ID through the alternate test path; it becomes fresh. Every displayed record retains ID, source time, receive time and labelled path.

### P2 — Add a reproducible log and metric definition

- [ ] Log test ID, source timestamp, receive timestamp, path, direct/forwarded marker, duplicate flag, radio-ACK status if available, and RSSI only when actually supplied by hardware.
- [ ] Calculate unique delivery ratio from IDs sent versus IDs first received; don't infer it from sender ACK counts.
- [ ] Calculate latency only from timestamps with a documented common clock, or label one-way time unavailable and measure round-trip separately.
- [ ] Save raw CSV/JSON for each run in `data/` with the board/radio/configuration and a README. Do not publish a “0 lost” result without its raw run log.

### P3 — Reproduce the existing nRF24 point-to-point baseline

- [ ] Fix documentation file paths before handing setup steps to a new tester.
- [ ] Capture a 5-minute baseline log and calculate unique received IDs, duplicates and ACK outcomes separately.
- [ ] Run the same test after stopping and restarting the TX. Check sequence reset/wrap behavior.
- [ ] Keep the result described as a two-node 2.4 GHz bench link. Do not call it a mesh or a CC1101 result.

**Acceptance:** another teammate follows the checked-in commands and produces the same log schema; anomalies are reported rather than silently hidden.

### P4 — Add one application-level forwarding hop only if the bench demo needs it

- [ ] Use three nodes only after the two-node test is repeatable.
- [ ] Mark each message with an immutable source ID/message ID and a hop/forwarded marker. Deduplicate before forwarding so retries do not multiply messages.
- [ ] At the destination, count only records explicitly marked as forwarded by the intermediate node; prevent direct source reception from masquerading as a relay success.
- [ ] Compare destination fresh/stale behavior with the relay enabled and disabled.

**Acceptance:** disable the relay; the forwarded-delivery counter stops and the source value becomes stale. Re-enable the relay; only a newly generated unique source message clears stale. Record the complete packet log.

### P5 — Put experimental features behind explicit “not implemented” gates

- [ ] The features listed below remain future work unless there is code, a test, and a reproducible result: multi-hop flooding, self-healing, cryptographic protection, any video/image path, GPS-denied localization, radio-channel adaptation, and alternate-band behavior.
- [ ] Remove or qualify any pitch number that cannot be traced to a source, reproducible calculation, or committed measurement.
- [ ] Keep security/performance language factual: a CRC or hardware ACK is not end-to-end security or application delivery.

## Do not merge these plan promises as if implemented

The old `docs/plan.md` calls these “Muss” for the demo, but none appeared in executable source on the reviewed refs: 3-hop mesh, AES-128-CCM, endpoint ACK/RTT, browser dashboard, self-healing, camera snapshots, GPS-denied localization, and link-budget coverage map. Reduce the must-have scope to one working, measured test flow; keep the rest clearly labelled future work.

## Branch and handoff notes

- This review is intended as a software task list, not criticism of an individual or a hardware review.
- Before merging branches, fetch the latest work and compare file histories. In particular, `hardware/nrf24-pa-lna` replaces the prior `hardware/README.md` content rather than appending to it; resolve that deliberately so current hardware notes are not lost.
- No code or radio test was run as part of writing this review document. The reported repository contents are tied to the refs listed at the top; later pushes may have changed them.
