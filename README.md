# EDTH Hackathon Berlin

> Our team repository for the **European Defence Tech Hackathon (EDTH) in Berlin**.

**Hardware / embedded developer:** Start with the [English task README](docs/hardware-embedded-README.md) for the confirmed firmware baseline, modular sensors, battery-powered prototypes and the software handover.

## Aktuelle Richtung

Ziel ist ein großes, günstiges lokales Mesh, das innerhalb eines Tages bereitgestellt werden kann. Einfache Kommunikations-, Relay- und Sensorstationen, der vorgeschlagene Ausbringungsmechanismus und eine gemeinsame Plattform bilden das Konzept. Zielgröße, Kosten und Nutzen werden mit Mentoren konkretisiert.

Laut Team läuft die CC1101-Verbindung bereits. Der Hardwarebranch `hardware/cc1101-433mhz` bei `c8d4a03` enthält Sender, Empfänger und serielle Beispielausgabe. Der Nutzer bestätigt diesen Stand als laufend. Claude kann die dokumentierte USB-Ausgabe jetzt anbinden und beim Anschluss echte Zeilen aufzeichnen. `main` bei `682333d` ist der alte Gerüststand.

- [Produktidee, offene Anforderungen und Mentorenfragen](docs/product-direction.md)
- [Auftrag an Hardware/Firmware und gemeinsame Schnittstelle](docs/hardware-software-handoff.md)

## Lokales Dashboard starten

```bash
python3 src/server.py
```

Unter <http://localhost:8765> öffnen. Enthalten sind USB-Empfang, Rohprotokoll, Sensoransicht, gemeldete Topologie, Export/Replay sowie Aufgaben und Entscheidungen. Die konkrete Hardwareanbindung muss mit dem laufenden Firmwarestand geprüft werden.

[Startanleitung und API](docs/local-platform.md). Neu enthalten: [`src/wind.py`](src/wind.py) — Höhenwind-Driftmodell, das aus öffentlichen Druckflächen-Winden eine modellierte Ballonspur und Release-Zeitpunkte für einen Zielpunkt rechnet (offline testbar; Modellausgabe mit ausgewiesener Unsicherheit).

## Critical status and next steps

- [Critical gap analysis](docs/kritik-und-luecken.md) — what is actually implemented versus only proposed; includes mesh, radio, battery, sensor and demo limitations.
- [TODO roadmap](docs/todo-roadmap.md) — prioritized, evidence-based steps for a safe stationary bench demonstration. It does not treat a plan as a working feature.

## Project plans

- [Implementierungsauftrag für den nächsten Claude](docs/claude-implementation-handoff.md) — ausführbarer Plan mit acht Phasen und Abnahmekriterien. Claude findet den Einstieg in `CLAUDE.md`.
- [`docs/claude-fusion-plan.md`](docs/claude-fusion-plan.md) — aktiver TODO mit Realitätscheck, Softwarefehlern, geografischer Stationsansicht, diagnostischen Hinweisen und Abnahmekriterien.
- [`docs/branch-map.md`](docs/branch-map.md) — branch/PR inventory, ownership and suggested cleanup sequence. No branches were deleted or merged by this change.
- [`docs/2025-11-28-offline-lab-testbed-design.md`](docs/2025-11-28-offline-lab-testbed-design.md) — historischer Laborentwurf. Die aktuelle Produktidee steht in `product-direction.md`.

## Software + CAD review

See [`docs/software-cad-review.md`](docs/software-cad-review.md) for the software/demo TODO and CAD/simulation review. Electronics is intentionally out of scope. This review is based on current working branches, not this older `main` scaffold.

## 🎯 Challenge

Lokale Kommunikation bei fehlender Infrastruktur mit vielen einfachen, günstigen Stationen ermöglichen. Primäre Nutzergruppe, erster Kommunikationsvorgang und messbare Zielgröße werden im Mentorengespräch konkretisiert.

## 💡 Our Solution

Kommunikations-, Relay- und Sensorstationen sowie der vorgeschlagene Mechanismus bilden die Hardwareidee. Die Laptop-Plattform erfasst echte Daten, macht empfangene Verbindungen nachvollziehbar und hält Aufgaben und Entscheidungen fest. Das Ziel einer Bereitstellung innerhalb eines Tages ist als überprüfbare Produktannahme dokumentiert.

## 👥 Team

| Name | Role | GitHub |
|------|------|--------|
| Jan Burhoff | | [@janburhoffAI](https://github.com/janburhoffAI) |
| | | [@liamlangedev](https://github.com/liamlangedev) |
| | | [@vvg101928](https://github.com/vvg101928) |
| | | [@hakimfaniri](https://github.com/hakimfaniri) |

## 🗂️ Repository Layout

```
├── src/     # Code
├── data/    # Small sample data (no large or sensitive files!)
├── demo/    # Screenshots, video, pitch assets
└── docs/    # Notes, architecture, pitch
```

## 🚀 Getting Started

```bash
git clone https://github.com/janburhoffAI/edth-hackathon-berlin.git
cd edth-hackathon-berlin
git switch fusion-all
python3 src/server.py
```

## 🤝 How We Work

- `main` must always be demo-ready.
- Work on short-lived branches (`feature/…`, `fix/…`), merge via pull request.
- Never commit secrets, API keys or sensitive data. Use `.env` (it is ignored).
- See [CONTRIBUTING.md](CONTRIBUTING.md).

## ⏱️ Timeline

| When | What |
|------|------|
| Kickoff | Challenge chosen, roles assigned |
| Day 1 | Working prototype |
| Day 2 | Polish, demo, pitch |
| Final | Submission & presentation |



hakimfaniri

## 📄 License

Private. All rights reserved by the team until we decide otherwise.
