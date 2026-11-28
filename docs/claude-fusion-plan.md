# Erste Software-Etappe — `fusion-all`

**Aktualisierung vom 28. November 2026.** Die [aktuelle Produktidee](product-direction.md) umfasst das große, kostengünstige Mesh, den vorgeschlagenen Mechanismus und die gemeinsame Plattform. Dieser Plan beschreibt die erste Software-Etappe für Datenannahme und Beobachtbarkeit. Die [Hardware-/Software-Übergabe](hardware-software-handoff.md) definiert den nächsten gemeinsamen Anschluss. Laut Team läuft CC1101 bereits, Firmware und Ausgabeformat müssen dem Softwareteil noch vorliegen.

**Purpose:** Build one offline platform that combines real ESP32/CC1101 tabletop nodes, a packet-observability dashboard, actual sensor modules, and recorded bench runs. This is a roadmap, not a claim that these features already exist.

**Read first:** [`product-direction.md`](product-direction.md) and [`hardware-software-handoff.md`](hardware-software-handoff.md). This plan is focused on actual hardware and actual data; no mock nodes or sensor values in the live product.

**Scope:** Bench network observability: packets actually received, freshness, parsing, node/link evidence, real connected sensors, logs, and optionally isolated software-only analysis fixtures. It does not cover operational EW/jamming resistance, low observability, field deployment, tactical coverage/placement, targeting, flight or release/drop-off planning. Weather is an independent visualization only; never use it to recommend a route, node location, delivery or deployment.

## Lokaler Implementierungsstand

`src/server.py` und `src/static/` enthalten die erste lauffähige Laptop-Plattform. [Startanleitung und API](local-platform.md) beschreiben USB-Rohzeilenannahme, strukturierte Ereignisse, SQLite, Stations-/Sensoransicht, gemeldete Pfade, Export/Replay und Aufgaben/Entscheidungen. Die Umsetzung deckt Teile von F1, F2, F3 und F5 ab. Die jeweiligen Hardware-Gates bleiben offen, bis der tatsächliche Firmwarestand angeschlossen und geprüft wurde. Die nachfolgenden Checkboxen bezeichnen die ursprünglichen vollständigen Meilensteine.

## 1. Repo state to reconcile

`main` is sparse; work is split across branches. Run `git fetch --all --prune` before coding and record exact refs/SHAs. See [`branch-map.md`](branch-map.md).

| Branch (last reviewed) | Keep/use | Guardrail |
|---|---|---|
| `docs/plan` `4c9d36b` | Historical product/architecture draft | Not a source of implementation truth. Many features/numbers are unimplemented or inconsistent. Do not copy operational/EW claims. |
| `hardware/build-plan` `47f5286` | CC1101 wiring/BOM/build notes | Hardware owner owns this. Confirm exact modules/boards/pinout before software relies on it. |
| `liam/hackathon-progress` `6424e50` | Freshness/provenance ideas | Planning document, not implemented app. |
| `jan-mechanics` / `feature/dart-enclosure` | Jan's CAD branches | Mechanical ownership stays with Jan; no edits in the software fusion implementation. |
| `main` `682333d` | Old scaffold | Do not assume current project content lives here. Agree merge base with owners. |
| `fusion-all` | Product/implementation roadmap | Implement in small PRs only after latest branch reconciliation. |

Integration rules:
1. Don't blind-merge all branches. Older hardware notes may not match the current kit. Preserve the current hardware owner's ESP32/CC1101 documents and ask before adopting any stale hardware experiment.
2. Confirm actual ESP32 model, CC1101 module/band, pinout, and packet protocol with hardware owner. The chat inventory is not an audited BOM; don't guess wiring or module configuration.
3. Jan owns CAD. Do not change or regenerate his CAD/STLs in software tasks.
4. Pick the runtime stack only after inspecting latest files/tests; document clean offline start and test commands.

## 2. First software milestone and truth contract

Build an **offline network observability platform for real tabletop CC1101 nodes**. It shows actual received packets, parse status, unique IDs where the real protocol provides them, receive time, source freshness, observed packet/path evidence and readings from actual connected sensors. It starts at **`NO DATA / NOT CONNECTED`**, not a fake data stream.

Recorded real bench logs can be replayed, with original capture time and clear `REPLAY` status. An optional deterministic software failure analysis can exist in a separate page/data namespace; it is never presented as live or as a measured link.

### Status labels

- `LIVE`: actual packets/data currently received by the verified CC1101 adapter.
- `REPLAY`: a recorded, provenance-documented bench capture; preserve original time.
- `ANALYSIS`: optional synthetic software-only fixture, isolated from measured state.
- `NOT CONNECTED`, `UNAVAILABLE`, `ERROR`: truthful adapter or sensor states.
- `FRESH`, `STALE`: based on age of the latest unique valid source observation and a visible timeout.
- `LAST HEARD`: last valid node/relay event received; not proof the source data remain current.

Do not claim `alive`, end-to-end `delivered`, physical `coverage`, `located`, RF `range`, or `resilient` without explicit definitions and test evidence. A link-layer ACK is not application delivery. An unparsed frame is not a delivered message.

## 3. Software architecture

```text
ESP32 + CC1101 adapter ─┐
                        ├─► packet parser/validator ─► dedupe + freshness core ─► timeline/dashboard
Real bench-log replay ──┘                                      │
                                                               └─► observed graph from packet evidence
Actual sensor modules ─────► capability/schema validation ────────────────┘

Optional separate analysis tool: artificial fixture ─► analysis-only graph/state
Standalone weather context panel: provenance-labelled data only
```

- **Radio adapter:** real CC1101 driver using hardware-owner-confirmed setup and packet format. Explicit disconnect and parser errors.
- **Domain core:** schema validation, dedupe, freshness and observed-state reduction. No UI or radio-driver dependencies.
- **Live:** only actual adapter events; never inject canned data.
- **Replay:** actual saved bench logs; never relabel as live or change timestamps.
- **Observed graph:** only nodes/links evidenced in actual received/logged packets. Mark unknown/inferred states explicitly. No physical range/geography inference.
- **Sensors:** profiles/readings only for physical modules that have actually been inventoried and attached. Missing device means `NOT CONNECTED`; never make up readings.
- **Analysis:** optional synthetic tests in a separate store/page; impossible to blend with live/replay state.
- **Weather:** standalone, no dependency into topology, routing, RF, sensor status or recommendations.

## 4. Contracts before UI polish

### 4.1 Captured event

```json
{
  "schemaVersion": 1,
  "captureEventId": "capture-01:evt-000042",
  "wireMessageId": "id-from-real-packet-or-null",
  "nodeId": "verified-node-id-or-unknown",
  "eventType": "telemetry-or-raw-frame",
  "generatedAt": null,
  "receivedAtHostMs": 1700000000250,
  "clock": "host-monotonic",
  "mode": "live",
  "pathEvidence": "direct-or-observed-relay-or-unknown",
  "parseStatus": "parsed-or-error",
  "rawBytesBase64": "...",
  "payload": null
}
```

Schema example only; packet fields must be sourced from actual hardware-owner documentation. Do not create a wire ID that isn't present. If source-generation time is absent, show unknown. Host receive timestamp is not a shared ESP32 clock. Store raw bytes and parse errors so results can be audited. Duplicate messages don't refresh source age.

### 4.2 Sensor contract

Describe only verified modules: device identity/connection, capability names, type, units, schema version, provenance, and timestamp basis. This is not an assumed inventory. Reject unknown versions or invalid values. Never generate placeholder readings.

### 4.3 Run artifact

Each run exports raw packet/parse events, board/module identity as verified, approved bench configuration, host receive times, metric definitions, and notes. Record actual frames vs unique parsed messages vs duplicates vs errors separately. Don't report delivery ratio or latency without the corresponding measurement definition and raw log.

## 5. Dashboard

### A. Live/replay timeline (primary)

- Persistent global mode, adapter health, selected node/source.
- Default page is honest `NO DATA / NOT CONNECTED` until hardware or a real log is selected.
- Show latest unique wire ID if present, receive time, source age/unknown, freshness, timeout, parse errors, duplicates, and separate node/relay `LAST HEARD`.
- Timeline of actual receives, parse errors, duplicate detections, stale transition, observed interruption/recovery, and forwarding evidence only when seen in a packet/log.
- Replay controls read captured data and preserve capture timestamps/provenance.
- Export raw log and metric summary with configuration.

### B. Observed topology (secondary)

- Display node IDs and links only when supported by actual packet/capture evidence.
- Every edge can show supporting event IDs and observation times. Unknown link state is not drawn as connected.
- No map, coordinates, physical coverage, RF circles, node-placement suggestions, or inferred “optimal mesh.”

### C. Connected sensor view

- List only verified connected modules and actual capability/readings.
- Show units, receive time, provenance, and disconnection/errors.
- No placeholder or generated data.

### D. Optional analysis/weather

- Synthetic failure analysis is a clearly separate mode marked `ANALYSIS — NOT A MEASUREMENT`; it cannot change measured state.
- Public/historical weather panel is separate with source/time/units and no topology/route/deployment outputs.

## 6. Real CC1101/ESP32 implementation sequence

The CC1101 path is the first radio integration. Hardware owner supplies exact module/board/pinout and packet specification; software does not guess electrical details.

1. **Identify and contract:** record verified board/module/band, wiring reference, packet bytes/fields and any true message-ID/timestamp fields.
2. **Pure parser:** unit tests against documented packet examples and actual captured fixtures, including malformed/short/unknown-version/duplicate cases.
3. **Real receive:** ESP32 receives CC1101 frames; dashboard displays raw/parsed events and parser errors. Save a raw bench log.
4. **Two-node test:** real CC1101 transmit/receive on closed tabletop; record sent inputs and received frame IDs/logs. Distinguish any hardware/link ACK from app acceptance.
5. **Freshness:** pause source, verify `STALE`; duplicate doesn't reset age; new valid actual frame restores `FRESH`; source time remains unknown if not on wire.
6. **Single relay (optional next stage):** only if relay firmware and actual forward evidence are supplied. At sink, distinguish direct from forwarded reception. Test no-relay and relay cases with raw logs.

No simulator may be labelled CC1101. If disconnected, show disconnected. Each stage needs a runnable test, artifacts, and limitations; don't claim it was done without running it. No multi-hop/field functionality implied by a tabletop test.

## 7. Claude implementation milestones

Claude implements one milestone/PR at a time and updates this checklist with evidence.

### F0 — Reconcile repo and owners

- [ ] Fetch latest refs; record SHAs, open PRs, base branch and dirty state.
- [ ] Preserve hardware-owner files and Jan-owned CAD. No blind branch merge.
- [ ] Get actual CC1101/ESP32 config and packet contract from hardware owner.
- [ ] Choose stack from inspected repo state; document offline start/tests.

**Gate:** provenance and owners clear; no guessed hardware facts.

### F1 — Real CC1101 receive and parser

- [ ] Implement parser from actual packet specification and a real driver/adapter.
- [ ] Add test fixtures from captured real packets; retain raw bytes and parse status.
- [ ] Implement no-data/disconnect/error UI state.

**Gate:** actual CC1101 packet is captured on the verified tabletop setup; raw log exists; no canned live data.

### F2 — Freshness and timeline

- [ ] Dedupe using actual wire message ID when available; otherwise report ID unavailable and use capture IDs only for log rows.
- [ ] Implement visible freshness timeout and separate node/relay last-heard.
- [ ] Add timeline and replay of genuine captured logs only.

**Gate:** pause real transmitter, stale is shown; duplicate doesn't refresh; actual new frame restores freshness. Tests cover invalid packet, timeout and disconnect.

### F3 — Observed topology

- [ ] Derive graph only from packet/path evidence; label unknown/inferred edges.
- [ ] Add event/time evidence drilldown per observed edge.

**Gate:** no edge appears from hypothetical input; tests assert topology derives from live/replay records only.

### F4 — Actual sensor modules

- [ ] Inventory physically available sensors with hardware owner; verify interfaces/units.
- [ ] Implement validated profiles/readings only for those devices.

**Gate:** real connected sensor data can be traced to device/log. If no sensor is in the kit, block this milestone; no placeholder readings.

### F5 — Run artifacts and replay

- [ ] Export raw packet/parse logs, config, timestamps and metric definitions.
- [ ] Replay real logs with `REPLAY` status; preserve original capture time.

**Gate:** replay reproduces timeline/state and never appears `LIVE`.

### F6 — Optional analysis and weather panels

- [ ] Separate synthetic graph/failure analysis from measured data and test storage/API isolation.
- [ ] Add provenance-labelled public/historical weather visualization only if useful; no operational recommendations.

**Gate:** analysis cannot mutate live state; weather cannot feed topology or recommendations.

### F7 — Packaging and independent review

- [ ] Clean offline install/run/test steps, CI where practical, 2-minute truthful demo.
- [ ] Attach logs and limitations for each claim.
- [ ] Run critical review lenses below; resolve or document findings.

**Gate:** actual tabletop CC1101 path and actual readings/logs demonstrated; no plan-only feature called done.

## 8. Definition of done

A clean offline checkout connects actual CC1101 tabletop nodes, shows packets actually received, observed topology evidence, parse/errors, freshness/disconnect/recovery, and actual sensor data if a sensor is available; saves/replays authentic logs; and runs tests. When hardware isn't attached, it clearly says `NOT CONNECTED`. Optional analysis remains isolated. Every performance claim links to raw evidence and exact setup.

## 9. Critical independent review — no fake field personas

Use rigorous reviews from labeled analytical perspectives, but do **not** roleplay a Ukrainian soldier/veteran or claim field experience:

1. **Systems/reliability:** state separation, IDs, duplicates, stale/disconnect/recovery, failure tests.
2. **RF bench-test:** measured packet logs, parser correctness and limits of actual tabletop evidence only.
3. **Embedded/software:** packet parsing, timestamp semantics, driver/adapter errors, reproducible test.
4. **Safety/compliance:** accidental physical-release/flight/operational features and truthful labels.
5. **Critical product/user:** actual user need, decision supported by dashboard, evidence behind each claim.

Each review must give file/test references, severity, reproducible finding, acceptance criterion and dissent. No tactical mesh, jammer resistance, concealment, deployment, placement, or drop-off analysis.

## 10. Claude Code instruction

> Read `docs/product-direction.md`, `docs/hardware-software-handoff.md`, and this first-stage implementation plan. Fetch latest refs and report SHAs/working tree before coding. Do not merge branches blindly. Hardware owner controls verified CC1101 board/pinout/packet configuration; Jan owns CAD. Implement the real CC1101 tabletop receiver and dashboard using actual received packets, then one controlled forwarding hop if needed. Replay only genuine captured logs; never fabricate live sensor/radio values. Start disconnected if hardware is absent. Keep artificial failure analysis isolated from measured state. Implement one phase per PR with tests/run commands. Do not implement operational drone control, physical route/coverage/placement/drop optimization, jamming/EW resistance/evasion, concealment, targeting, or weather-driven deployment. If asked, stop and request a benign lab scope.

At each milestone report changed paths, exact command/tests/results, hardware actually used, provenance mode, assumptions, limits and failures. Never say “works” without running the test.
