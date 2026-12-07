# SAPIENT output (BSI Flex 335 v2.0)

The bridge can present the mesh to SAPIENT software as a set of edge nodes. Design note.

## What it does

- One SAPIENT node per mesh node that relays: ground station, ground relays, balloons.
- Each node opens its **own TCP connection** as a client to the fusion node / middleware
  (`--sapient host:port`), sends `Registration`, waits for `RegistrationAck`, then reports.
  Lost connections are retried with backoff (1 s doubling to 30 s).
- Framing: 4-byte little-endian length, then the serialized `SapientMessage`.
- Messages are built from the official Dstl protos (`protos/`, copied unchanged, Apache-2.0,
  `LICENCE.txt` included) with the generated Python bindings in `sapient_msg/`.

## Mapping

| Mesh | SAPIENT | Notes |
|---|---|---|
| Ground station, relay, balloon | one node each, `node_id` = UUIDv5 of the callsign | Stable across restarts. Simulated nodes use a separate ID space. |
| Node type | `NODE_TYPE_OTHER` + sub type "Communications relay"; relays and balloons also `NODE_TYPE_MOBILE_NODE` | No comms-relay type exists in the enum. |
| Telemetry, 1 Hz | `StatusReport`: `node_location`, `power`, `system`, `mode` "Relay", `status[]` | `info` is NEW when something changed, else UNCHANGED. |
| Position | `Location` x = longitude, y = latitude, `LAT_LNG_DEG_M`, `WGS84_E` | No `z`: nodes report height above ground, which is neither datum's height. AGL is sent as `status` PLATFORM `HEIGHT_AGL_M=…`. |
| Battery | `power.level` (%), source INTERNAL_BATTERY (ground station: MAINS), FAULT below 10 % | |
| Degraded | `system` WARNING plus a `status` entry (marginal link: EXTERNAL_FAULT, low battery: INTERNAL_FAULT) | |
| Predicted coverage of a relay | `StatusReport.coverage`: a 16-point circle at the "good link" radius | The whole-AO grid stays in GeoJSON / KML. |
| Lost node | its reports stop; the ground station raises an `Alert` | A node we cannot hear cannot report. |
| UAV | `DetectionReport` from the node that relays it: location, ENU velocity, class "Air vehicle / UAV", `object_info` affiliation = friendly, callsign in `id` | One `object_id` (ULID) per UAV for the life of the track. |
| Alarms: unit lost, coverage down, jammer | `Alert` from the ground station (CRITICAL / WARNING), sent once when raised and once with status CLEAR | Low battery is the node's own alert. |
| Incoming `Task` | `TaskAck`; MOVE_TO for a relay or balloon is ACCEPTED and shown to the operator as a deploy suggestion, everything else REJECTED with the reason | The operator still has to send the order. |
| Bridge shutdown | `StatusReport` with `system` GOODBYE | |
| Simulated data | not sent unless the dashboard is opened with `?simfeed=1`; then names start with `SIM`, and `additional_information` says "SIMULATED DATA" | Same rule as the CoT feed. |

Timestamps: reports carry the time the unit was last heard; Registration, Alert and TaskAck the
time they were created. Report, object, alert and task IDs are ULIDs.

## Running

    pip install --user -r src/dashboard/bridge/requirements.txt
    python3 src/dashboard/bridge/cot_bridge.py --sapient 192.168.1.50:5020
    python3 src/dashboard/bridge/test_dmm.py --port 5192 --duration 20 --task     # local stand-in for a fusion node
    python3 -m unittest discover -s src/dashboard/bridge -p "test_sapient.py"

In the dashboard: EXPORT → SAPIENT. "SAPIENT JSON" downloads the current message set in the
protobuf JSON mapping (needs the bridge running; nothing is transmitted for that).

Regenerating the bindings after a proto update (from `src/dashboard/bridge`):

    python3 -m grpc_tools.protoc -I protos --python_out=. protos/sapient_msg/proto_options.proto protos/sapient_msg/bsi_flex_335_v2_0/*.proto

## What it was checked against

- The official protos themselves: `sapient.validate()` walks every message and enforces the
  `is_mandatory`, `is_uuid` and `is_ulid` annotations Dstl put on the fields and oneofs.
- `test_dmm.py`, our own stand-in for a fusion node: Registration first, one UUID per connection,
  timestamps, every frame decodable and valid, RegistrationAck, AlertAck, a MOVE_TO task and its TaskAck.
- **Not** checked against the Dstl BSI Flex 335 v2 test harness: it runs only on Windows and needs
  .NET 6 and PostgreSQL 12. Not checked against the text of the standard either, which is sold by BSI.

## Sources

- Protos: https://github.com/dstl/SAPIENT-Proto-Files (v2.0 folder, Crown copyright, Apache-2.0).
- Framing (4-byte little-endian length prefix): taken from the community Rust implementation
  `sapient-rs` (https://docs.rs/crate/sapient-rs/0.1.0/source/src/utils.rs), not from the standard.
- Test harness requirements: https://github.com/dstl/BSI-Flex-335-v2-Test-Harness. The older
  https://github.com/dstl/SAPIENT-Middleware-and-Test-Harness is archived; its successor for routing
  is https://github.com/dstl/Apex-SAPIENT-Middleware.
- Standard: BSI Flex 335 v2.0 (2024-03), https://knowledge.bsigroup.com/products/sapient-network-of-autonomous-sensors-and-effectors-interface-control-document-specification/standard

## Open questions

1. **Node type.** `OTHER` + `MOBILE_NODE` is the honest choice; `PASSIVE_RF` would fit the fact that
   relays "see" UAVs by receiving them, but they are not sensors. To be confirmed with whoever runs the fusion node.
2. **UAVs.** Reported as friendly detections, as asked. As our own cooperative assets they could instead
   register as `MOBILE_NODE`s with their own StatusReports, which some fusion nodes may prefer.
3. **Connection per node.** One TCP connection per node is assumed. A middleware that expects all
   nodes of a system on one connection would need a small change in `SapientClient`.
4. **Height.** Left out of `Location.z`. With a terrain model, `WGS84_G` heights could be sent.
5. **Tasks.** ACCEPTED means "handed to the operator", and no COMPLETED / FAILED follows yet.
6. **Coverage vs field of view.** Coverage is sent in `coverage`; `field_of_view` is left empty.
7. **Framing and message flow** should be confirmed against the standard's text or a real DMM.
