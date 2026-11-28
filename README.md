# EDTH Hackathon Berlin

> Our team repository for the **European Defence Tech Hackathon (EDTH) in Berlin**.

Cheap relay nodes (ESP32 + sub-GHz radio) on a raised carrier (mast, tethered balloon) that keep a drone's command and telemetry link alive when the primary link (e.g. Starlink) fails.

> **Status (28 Nov 2026):** This branch merges all team branches. Only the nRF24 two-node bench link has been built and tested. Everything else is planning. See [Open decisions](#-open-decisions) first.

## 🎯 Challenge

Two framings exist in the repo and the team has to pick one:

- **Drone link (plan):** Drones lose their data link when Starlink fails or is jammed. Goal per Jan: the relay must be able to **control an FPV drone** (command link via relay, video separately).
- **Challenge 02 – Offline Collaboration (nRF24 branch):** a radio link for when there is no Wi-Fi or mobile network.

## 💡 Our Solution (current state)

| Part | Where | Status |
|---|---|---|
| Overall plan, architecture | [docs/plan.md](docs/plan.md), [docs/architecture.md](docs/architecture.md) | planning; several claims flagged in the review |
| Bench demo: fresh vs. stale data | [docs/hackathon-progress.md](docs/hackathon-progress.md) | planning |
| Software + CAD review and TODO | [docs/software-cad-review.md](docs/software-cad-review.md) | review |
| Hardware build plan (BOM, wiring, 3D parts) | [hardware/README.md](hardware/README.md) | planning, parts not printed |
| nRF24 2.4 GHz link (Arduino Nano) | [hardware/nrf24/](hardware/nrf24/README.md) | **built and tested on the bench** |
| Tabletop relay enclosure brief | [docs/mechanics-plan.md](docs/mechanics-plan.md) | planning |
| Dart drop enclosure | [hardware/dart/](hardware/dart/README.md) | prototype, **not part of the demo** |

## 👥 Team

| Name | Role | GitHub |
|------|------|--------|
| Jan Burhoff | | [@janburhoffAI](https://github.com/janburhoffAI) |
| Liam Lange | | [@liamlangedev](https://github.com/liamlangedev) |
| Valentin Glatzel | | [@vvg101928](https://github.com/vvg101928) |
| Abdelhakim Faniri | | [@hakimfaniri](https://github.com/hakimfaniri) |

## ❓ Open decisions

1. Which challenge: drone link or Challenge 02?
2. Demo goal: FPV control on the bench (props off), or data relay with telemetry?
3. Hardware: the team has 3 × ESP32 + 3 × CC1101 (433 MHz) + 2 × nRF24 → source, relay, destination.
4. Relay carrier: mast (recommended for the demo) or balloon.
5. Roles: firmware, hardware, software/tests, dashboard/pitch.

## 🗂️ Repository Layout

```
├── src/       # Code (firmware, dashboard) – still empty
├── hardware/  # Build plan, wiring, 3D parts, nRF24 sketches, dart prototype
├── data/      # Measurements (CSV), small sample data only
├── demo/      # Screenshots, video, pitch assets
└── docs/      # Plan, architecture, reviews, progress notes
```

## 🚀 Getting Started

The only runnable code is the nRF24 bench link: follow [hardware/nrf24/README.md](hardware/nrf24/README.md).

## 🤝 How We Work

- `main` must always be demo-ready.
- Work on short-lived branches (`feature/…`, `fix/…`), merge via pull request. No direct pushes to `main`.
- Never commit secrets, API keys or sensitive data. Use `.env` (it is ignored).
- See [CONTRIBUTING.md](CONTRIBUTING.md).

## ⏱️ Timeline

| When | What |
|------|------|
| Kickoff | Challenge chosen, roles assigned |
| Day 1 | Working prototype |
| Day 2 | Polish, demo, pitch |
| Final | Submission & presentation |

## 📄 License

Private. All rights reserved by the team until we decide otherwise.
