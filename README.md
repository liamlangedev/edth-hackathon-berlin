<p align="center">
  <img src="demo/screenshots/default.png" alt="SEED operator view: map, units, coverage and alarms" width="100%">
</p>

<h1 align="center">SEED</h1>
<p align="center"><strong>Scatterable · Expendable · Edge · Devices</strong><br>
Cheap, throwaway sensor nodes instead of a few expensive systems — plus a local platform that shows what actually arrived.</p>

<p align="center">
  <img alt="Status: prototype" src="https://img.shields.io/badge/status-prototype-yellow">
  <img alt="Radio: CC1101 433 MHz" src="https://img.shields.io/badge/radio-CC1101%20433%20MHz-blue">
  <img alt="Platform: Python standard library" src="https://img.shields.io/badge/platform-Python%20stdlib-3c873a">
  <img alt="License: private" src="https://img.shields.io/badge/license-private-lightgrey">
</p>

> **In one sentence:** SEED is a hackathon prototype of cheap 433 MHz sensor and relay nodes plus a local operator platform that separates *expected*, *received*, *stale* and *unknown*.

This repository is the team state for the **European Defence Tech Hackathon (EDTH) Berlin 2026**.
It contains the working 433 MHz alarm chain, the laptop platform, the operator view, the wind-drift
model, CAD renders and the pitch. What is proven and what is not is listed under
[What actually works](#what-actually-works).

## Why

When cellular, Wi-Fi or satellite links fail or get jammed, connectivity is missing exactly when it
is needed. The approach: a network of many simple, battery-powered nodes that can be deployed
quickly — and a platform that does not just show "live", but distinguishes *expected*, *received*,
*stale* and *unknown*.

## What is in here

| Component | Where | What it is |
|---|---|---|
| **433 MHz firmware** | [`src/433mhz-sound-ack/`](src/433mhz-sound-ack/README.md) | Three-board chain: sound sensor → relay → base station, ACK on every hop, web page and OLED |
| **Laptop platform** | [`src/server.py`](src/server.py) | Local service (Python, standard library only): USB capture, SQLite, expected inventory, sensor and station view, topology, export/replay, work items |
| **Operator view** | [`src/dashboard/`](src/dashboard/README.md) | Standalone map prototype: MGRS, AO, coverage, alarms, deploy orders, CoT/GeoJSON/KML, SAPIENT bridge |
| **Wind drift** | [`src/wind.py`](src/wind.py) | Modelled balloon track and release times from upper-air wind data — explicitly a model, not a measurement |
| **CAD / drop rig** | `feature/drop-design-v3` · [renders](demo/renders/) | Enclosures, drop rig and dart; rendered, not printed and not flown |
| **Pitch** | [`pitch/SEED_pitch_deck.pptx`](pitch/) | Slide deck with pictures and a product video |

## How it fits together

```mermaid
flowchart LR
  subgraph Field
    S["Sensor<br/>NodeMCU + sound"] -- "433 MHz" --> R["Relay<br/>ESP32"]
    R -- "433 MHz" --> B["Base station<br/>TTGO ESP32"]
  end
  B -- "USB serial, 115200 baud" --> P["Laptop platform<br/>:8765 · Python"]
  P --- DB[("SQLite")]
  O["Operator view<br/>:5190 · static"] -. "SAPIENT / CoT / GeoJSON<br/>(no live link to the platform)" .-> T["TAK / C2"]
```

The two front ends are **separate prototypes**: the operator view runs on simulated data and is not
yet connected to the platform's event API.

## Quick start

Requirements: Python 3.10+, Chrome or Edge for USB in the browser. No packages to install.

```bash
git clone https://github.com/liamlangedev/edth-hackathon-berlin.git
cd edth-hackathon-berlin

# sensor platform
python3 src/server.py
# → http://localhost:8765

# operator view (separate terminal, simulated prototype)
cd src/dashboard && python3 -m http.server 5190
# → http://localhost:5190
```

Tests:

```bash
cd src && python3 -m unittest discover -p 'test_*.py'
cd .. && node --test src/test_capture.cjs src/test_measurement_ui.cjs
node --test src/dashboard/test/*.test.mjs
```

## What actually works

As of 7 December 2026. Detailed evidence is in [`docs/nachweisstand.md`](docs/nachweisstand.md) (German).

| Component | State | Evidence |
|---|---|---|
| 433 MHz chain (3 boards) | **tested** 28–29 Nov 2026: sound → relay → base, ACK on every hop, >10 messages without loss | [firmware README](src/433mhz-sound-ack/README.md) |
| Laptop platform | runs locally; 100 Python tests and the JS tests pass. This snapshot contains **no** real USB capture | [docs/nachweisstand.md](docs/nachweisstand.md) |
| Operator view | **simulated data**, not wired to the platform; 13 JS tests | [dashboard README](src/dashboard/README.md) |
| Wind drift | model output, testable offline; **no** measured flight track, no landing guarantee | [src/wind.py](src/wind.py) |
| CAD / drop rig | renders and simulation exist; parts **not** printed, not flown | `feature/drop-design-v3` |
| Range, mesh routing, "in one day" | **not** demonstrated | [product direction](docs/product-direction.md) |

## Screenshots

<p align="center">
  <img src="demo/screenshots/night.png" alt="Night mode" width="49%">
  <img src="demo/screenshots/jammer-alarms.png" alt="Alarms under jamming" width="49%">
</p>

<p align="center">
  <img src="demo/screenshots/deploy.png" alt="Deploy order with coverage preview" width="49%">
  <img src="demo/screenshots/fail-B2-acked.png" alt="Relay station failure" width="49%">
</p>

<p align="center"><sub>All captures show <strong>simulated</strong> data from <code>src/dashboard/sim.js</code>.
More: <a href="demo/">demo/</a></sub></p>

## Hardware and CAD

<p align="center">
  <img src="demo/renders/system.png" alt="Four-box drop rig with base station" width="100%">
</p>

<p align="center">
  <img src="demo/renders/base.png" alt="Base station housing" width="24%">
  <img src="demo/renders/rig.png" alt="Four-box drop rig" width="40%">
  <img src="demo/renders/dart.png" alt="Dart v8" width="33%">
</p>

Full CAD (STL, STEP, G-code, aero simulation) lives on `feature/drop-design-v3` — about 175 MB.
`main` only carries the renders so the repository stays small. The base-station firmware is part of
[`src/433mhz-sound-ack/`](src/433mhz-sound-ack/).

The renders are regenerated from the same STL/GLB files with
[`tools/render_seed.py`](tools/) (trimesh + pyrender):

```bash
python3 -m venv .venv && .venv/bin/pip install trimesh pyrender
git worktree add ../edth-cad feature/drop-design-v3
.venv/bin/python tools/render_seed.py --cad ../edth-cad/cad --out demo/renders
```

## Repository layout

```text
├── src/
│   ├── server.py, domain.py, store.py, measurement.py, wind.py, map_snapshot.py
│   ├── static/               # sensor platform (vanilla JS)
│   ├── dashboard/            # operator view + SAPIENT bridge (standalone)
│   └── 433mhz-sound-ack/     # firmware: transmitter, relay, base station
├── data/                     # small fixtures, wind profile (no large data)
├── demo/                     # screenshots, CAD renders
├── docs/                     # product direction, platform, evidence, handover
├── pitch/                    # SEED pitch (PPTX)
└── tools/                    # render script for the CAD images
```

## Documentation

- [Product direction, open questions and mentor questions](docs/product-direction.md)
- [Local platform: start, data contract, API](docs/local-platform.md)
- [Evidence status: what is verified and what stays open](docs/nachweisstand.md)
- [Hardware and firmware handover (EN)](docs/hardware-embedded-README.md)
- [Base station, USB capture and power](docs/basisstation-fusion.md)
- [Platform review](docs/platform-review.md)
- [Branch and PR inventory](docs/branch-map.md) (snapshot 28 Nov 2026)
- [All docs](docs/README.md)

Most design and evidence documents are in German; this README, the dashboards and the firmware
READMEs are in English.

## Branches

`main` is now the join of the work that belongs together:

| Branch | Content | State |
|---|---|---|
| `fusion-all2` | platform, docs, load tests | in `main` |
| `feature/dashboard-ui` | operator view, SAPIENT bridge | in `main` (PR #6) |
| `feature/433mhz-sound-ack` | three-board chain, web page, OLED | in `main` (PR #5, #7) |
| `pitch/deck` | pitch deck | in `main` |
| `feature/drop-design-v3` | CAD, drop rig, aero simulation | separate (renders only here) |
| `docs/plan`, `hardware/*`, `integration/all`, `jan-mechanics` | older planning and hardware drafts | separate |
| `hardware/cc1101-433mhz` | direct-link firmware (ESP8266 → ESP32) | separate history |

## Team

| Name | Focus | GitHub |
|---|---|---|
| Jan Burhoff | mechanics/CAD, operator view | [@janburhoffAI](https://github.com/janburhoffAI) |
| Abdelhakim Faniri | hardware and firmware (433 MHz) | [@hakimfaniri](https://github.com/hakimfaniri) |
| Valentin Glatzel | architecture and documentation | [@vvg101928](https://github.com/vvg101928) |
| Liam Lange | software/platform and docs | [@liamlangedev](https://github.com/liamlangedev) |

## Contributing

`main` should always be demo-ready. Short branches, pull requests, one teammate takes a look —
details in [CONTRIBUTING.md](CONTRIBUTING.md). No secrets, no large data in the repository.

## License

Private. All rights reserved by the team until decided otherwise.
