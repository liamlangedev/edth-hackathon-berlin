# Offline Network Lab Testbed and Dashboard — Design

**Status:** Historischer Laborentwurf. Die aktuelle Produktidee steht in [product-direction.md](product-direction.md). Dieses Dokument beschreibt den damaligen engeren Entwurf.
**Date:** 2025-11-28
**Purpose:** Define a safe, executable product direction for the hackathon demo and its non-operational research evolution. This is a design, not evidence that any feature is implemented or validated.

## 1. Product framing

The product target is an offline network test console connected to real ESP32/CC1101 bench nodes when the adapter is available. The primary dashboard displays actual received packets, message identity/provenance, freshness, and observed node/link status. It must start in an honest `NO DATA / NOT CONNECTED` state; it must not fabricate live telemetry. Recorded real test logs may be replayed with their provenance and capture time. Synthetic graph scenarios are a separate analysis mode, never presented as measured connectivity.

The long-term product is a reusable non-operational lab testbed for replaying logged or synthetic events and observing software continuity under simulated node/link outages or benign, controlled tabletop interruptions. “Resilience” means software behavior under those conditions only. It does not mean resistance to jamming, electronic warfare, or other adversarial interference.

Public/historical weather is an optional visualization/replay and generic research context. It is standalone and must never feed topology, node-placement, mesh-expansion, route, coverage, deployment, targeting, or drop-off suggestions. No real-world deployment recommendations are part of this product.

## 2. Explicit exclusions and presentation safeguards

The product and its documentation must not provide or imply:

- Tactical deployment, targeting, drop-off/release or physical node-placement recommendations.
- Operational drone communications, flight support, military route/coverage optimization, or mesh-extension recommendations for physical environments.
- Jamming/EW resistance, interference response, low-observability, concealment, evasive frequency hopping, or similar capabilities.
- Measured radio coverage, link quality, or reliability based on synthetic topology or mock data.

Every optional synthetic-analysis view must carry a persistent label equivalent to **“Analysis only — synthetic, not a measurement.”** It must be visibly separated from live/replay pages. Weather source and observation/replay time must be shown; weather data remain isolated from topology logic.

## 3. Users and demo flow

- **Immediate user:** hackathon/demo team presenting a reproducible offline software demonstration.
- **Long-term user:** research/lab team evaluating replayable network software behavior and modular sensor data contracts.
- **Demo flow:** clean install and offline launch → connect validated tabletop CC1101 nodes or select a captured real bench log → inspect IDs, provenance, and freshness → show observed packet reception and node status → optionally switch to a separate synthetic-analysis mode for controlled software outage scenarios → inspect actual connected sensor capabilities → optionally inspect the independent public/historical weather panel.
- The intended demonstration uses real CC1101 bench reception when available. Until the adapter and hardware test pass, the UI must report `NOT CONNECTED` or allow selection of a real captured log; it must not create simulated telemetry to imply radio operation.

## 4. System boundaries and components

### 4.1 Event scenario and replay layer

Owns ingest of live bench events, explicitly selected recorded logs, and a separately namespaced analysis scenario. Each event/message record includes:

- Stable message ID.
- Source/module identity and provenance label.
- Generation timestamp and receive timestamp (plus clock basis/limitations).
- Explicit path identifier and per-hop event information where applicable.
- Data mode: `live`, `replay`, `bench`, or `analysis`. `Analysis` events never mix into live/replay records.

Scenarios and logs must be exportable as documented CSV/JSON and replayable with the same configuration. Do not conflate a newly received old record with newly generated source data.

### 4.2 Freshness and metrics service

Owns deduplication and the declared freshness state machine. The timeout is fixed and visible during a run. Source data age is independent of relay heartbeat/last-heard. Duplicate IDs do not count as new accepted messages; delayed buffered old records cannot restore freshness. Define “accepted/delivered” at the application boundary (parsed and accepted by the destination), not by an underlying link acknowledgement.

Expose, at minimum, unique accepted messages, duplicate/retry events, source age, receive time, relay last-heard, freshness state, timeout, and labeled path. Compute latency/delivery measures only when event definitions, clock assumptions, and run configuration are recorded; do not claim measured performance from synthetic input.

### 4.3 Timeline-first dashboard

The primary view is an event timeline for real bench reception and selected recorded logs, with visible data mode, source age, receive time, freshness state, timeout, message ID, and provenance/path labels. Make stale transitions and duplicates legible. Provide a clear mode indicator throughout. The dashboard must not silently blend analysis, replayed, and live bench data.

### 4.4 Observed topology and separate analysis view

The primary topology view is derived only from actually observed packet events and their recorded node/path IDs. Mark unknown/inferred links explicitly; do not infer physical coordinates or coverage. A separate deterministic analysis graph may test software behavior under artificial link/node failures, but it must be visually isolated, marked `ANALYSIS — NOT A MEASUREMENT`, and never merged with observed topology. Do not suggest physical placement, mesh extension, field coverage, or operational routing.

### 4.5 Sensor capability registry and plugin contract

The registry is for actual sensor modules the team has physically inventoried and attached. Define a module contract for verified identity, capabilities, units, schema/version, and provenance. A source can emit validated timestamped records but cannot override global `LIVE`, `REPLAY`, or `ANALYSIS` mode. If a sensor is not connected, show `NOT CONNECTED`; if its real logs are loaded, show replay provenance and capture time. Validate profiles/records and reject malformed/unknown schema versions. Never generate placeholder readings.

Keep the contract narrow: capability metadata and data records are in scope; hardware discovery, device management, and production plugin marketplace are not.

### 4.6 Standalone weather context panel

Display public/historical weather replay as a separate visualization with source, time range, location/data scope, and units clearly identified. It is for visualization/replay and generic research only. It must not feed topology/path-state calculation or any deployment/placement suggestion. If no suitable public dataset is available offline, show a clearly labeled unavailable state or a committed sample dataset with provenance rather than fetching silently.

### 4.7 Radio adapter and CC1101 tabletop implementation

The CC1101 adapter is the first live data source, implemented against the actual module, board, pinout, and packet format confirmed by the hardware owner. Keep validation on a closed tabletop. Stages: parser tests against the agreed packet format; real receive path with raw logs; two-node transmit/receive with freshness/stale behavior; then, only if needed, one controlled forwarding hop. Missing or disconnected hardware must show `NOT CONNECTED`, never fabricated packets. No field deployment, operational flight, drone integration, interference/jammer response, concealment, evasive frequency hopping, or tactical recommendations are in scope.

## 5. Data flow and failure handling

Live CC1101 bench adapter or explicitly selected recorded-log source → validated event record → freshness/deduplication service → timeline and observed topology. Synthetic analysis scenarios use a separate namespace and cannot be blended with live state. Actual sensor records enter through the capability contract and retain their source/provenance. Weather replay is an independent flow to its own panel; there is no weather-to-topology or weather-to-recommendation interface.

Malformed records, unknown schemas, missing timestamps, duplicate IDs, clock inconsistencies, and unavailable sources should produce explicit diagnostics. They must not be transformed into fresh/current data by fallback behavior. On source pause or disconnect, show stale/unavailable status as appropriate; preserve the distinction between source age and relay last-heard. Log enough event/configuration detail to reproduce and explain a run.

## 6. Delivery sequence (Claude-executable milestones)

These are ordered gates, not a claim that implementation exists. Before coding, reconcile the active branch and actual repository state; the current main is an old scaffold, while this design was informed by a software/CAD review of other branches. Do not assume branch-only artifacts are present in the working checkout. Keep implementation focused and avoid unrelated CAD/electronics changes.

### M0 — Repository and demo baseline

- Inspect active branch, current files, and latest relevant branch refs; record what is actually present before implementation.
- Choose/document the runtime stack only after examining existing project conventions (current scaffold does not establish a software stack).
- Provide exact clean-install, offline-run, and test commands.
- Acceptance: a fresh checkout launches offline, shows `NOT CONNECTED` until a real source/log is selected, and never auto-populates fake live data.

### M1 — CC1101 packet ingest and freshness core

- Implement stable message IDs when present in the actual packet format, host receive timestamps, observed path/provenance, visible fixed timeout, source freshness, and separate relay last-heard.
- Write packet-parser tests from the hardware owner's documented format; log undecodable frames as parse errors rather than data.
- Acceptance: with the real bench source paused, UI becomes stale at the declared timeout; duplicates do not refresh source age; a newly received unique packet restores freshness and displays ID, receive time, and observed path. If source generation time is unavailable, show it as unknown.

### M2 — Reproducible logs and truthful metrics

- Persist bench configuration and actual received event logs as CSV/JSON; define unique accepted-message semantics and clock assumptions.
- Separate unique application-accepted IDs from retries/duplicates; calculate metrics only from the documented event definitions.
- Acceptance: an exported bench run can be replayed and produces the same state transitions; capture time and replay mode remain visible.

### M3 — Observed topology plus isolated failure analysis

- Build observed graph/path state only from actual packets and recorded node/path IDs.
- Add deterministic artificial node/link failures only in a separate analysis page/mode.
- Acceptance: tests verify observed topology is derived only from event logs; analysis results cannot mutate live/replay state; no physical route, deployment, placement, or mesh-expansion recommendations are generated.

### M4 — Real sensor capability contract

- Inventory actual sensor modules and record their interfaces, units, identity, and availability with the hardware owner.
- Define versioned capability profiles and timestamped record schemas only for verified modules.
- Validate units, provenance, schema versions, stale/disconnected state, and malformed records.
- Acceptance: connected real modules show live provenance; captured logs show replay provenance; unavailable modules show `NOT CONNECTED`; malformed/unknown schemas are rejected. No synthetic measurement is shown as if it came from hardware.

### M5 — Independent public/historical weather replay

- Add a standalone panel for a provenance-documented public/historical sample or supported offline dataset, if it serves the team's lab/weather research need.
- Keep weather completely out of topology and recommendation logic.
- Acceptance: source/time/units and replay status are visible; automated boundary test or dependency review verifies weather cannot affect topology state or create placement/deployment recommendations.

### M6 — Controlled forwarding and integration hardening

- Add one tabletop forwarding hop only after direct CC1101 parsing, transmit/receive, log capture, and stale/duplicate tests pass.
- Keep direct reception distinguishable from forwarded reception in the event log.
- Test forwarding disconnect, duplicate, parse error, and recovery; save raw run artifacts.
- Acceptance: destination labels a packet as forwarded only when the intermediate node actually forwarded it; no synthetic event can count as a bench receive.

## 7. Verification plan

Automated tests should cover:

- Freshness boundary, source pause, timeout transition, recovery, and fixed visible timeout.
- Duplicate ID suppression and delayed old-record rejection.
- Source age independent of relay heartbeat.
- Path loss/recovery and deterministic synthetic node/link outage state.
- Stable replay results and reproducible event/config export.
- Metric definitions for application-accepted unique IDs versus retries/duplicates.
- Capability profile/schema validation, units/provenance, and malformed input.
- Weather isolation from topology/path/recommendation logic.
- Adapter unavailable/disconnected/errors and `bench` versus `synthetic` labeling, if/when an adapter is implemented.

Manual demo checklist: clean offline install/run; connect the real CC1101 bench link or select a captured real bench log; pause the source and observe stale; verify duplicate handling; deliver a new unique packet and inspect identity/provenance/receive time; inspect observed topology; optionally switch to clearly separated analysis mode for synthetic failure testing; inspect an actually connected sensor profile if present; verify weather panel remains independent. Record exact commands, hardware/configuration, logs, test output, and limitations. Do not present analysis output as physical performance evidence.

## 8. Open implementation decisions

The product framing and boundaries above are approved. Implementation must still confirm the software stack after repository review, choose the specific public/historical weather sample and licensing/provenance format, establish timestamp/clock conventions, and pick the initial scenario schema. These are implementation choices, not permission to expand into operational or tactical functionality.

## 9. Repository context and evidence limits

The reviewed checkout is a stale scaffold on `review/software-todo`; `main` is sparse. `docs/software-cad-review.md` recommends implementing local freshness simulation first and warns that planned multi-hop, dashboard, localization, coverage, encryption, and performance claims were not demonstrated in the reviewed branch refs. Re-fetch/review relevant branches before implementation. This design incorporates those cautionary findings but does not assert that code, hardware, radio performance, or validation exists. No physical test or radio test is claimed.
