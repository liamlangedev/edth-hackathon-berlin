# EDTH Hackathon Berlin

> Our team repository for the **European Defence Tech Hackathon (EDTH) in Berlin**.

**Branch `fusion-all2`:** Der [Arbeitsplan für die stationäre USB-Sensordemo](docs/fusion-all2-plan.md) ist der Einstieg für Latenz, Last, Bench-Hardware und Datenschutz. Das Dashboard ist vorhanden; der Branch startet mit dem Plan, nicht mit neuer Firmware. Der Softwareteil von Abschnitt 2 ist umgesetzt: [Lasttest mit Sollzeit, Startverzug und Fristquote](docs/nachweise/lasttest-fusion-all2-sollzeit.md) (synthetisch, 100 und 1.000 Kennungen, je drei Wiederholungen; bei 50 angebotenen Events/s 100 % innerhalb von 250 ms, bei 150/s 99,98–100 %, keine fehlenden IDs). Ein echter USB-Eingang, Strommessung und die geschützte Exportübergabe stehen noch aus.

**Hardware / embedded developer:** Start with the [English task README](docs/hardware-embedded-README.md) for the confirmed firmware baseline, modular sensors, battery-powered prototypes and the software handover.

## Aktuelle Richtung

Ziel ist ein großes, günstiges lokales Mesh, das innerhalb eines Tages bereitgestellt werden kann. Einfache Kommunikations-, Relay- und Sensorstationen, der vorgeschlagene Ausbringungsmechanismus und eine gemeinsame Plattform bilden das Konzept. Zielgröße, Kosten und Nutzen werden mit Mentoren konkretisiert.

Es gibt zwei dokumentierte Prüfstandsaufbauten: den direkten Link aus `hardware/cc1101-433mhz` (`c8d4a03`) und die feste Drei-Geräte-Kette aus [PR #5](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/5) auf `main`. `fusion-all` erfasst die USB-Ausgabe beider Formate. [Basisstation, Live-Prüfung und Energieoptionen](docs/basisstation-fusion.md) erklärt den Unterschied. Ein Empfang im Dashboard ist kein Nachweis für Reichweite oder allgemeines Mesh-Routing.

- [Produktidee, offene Anforderungen und Mentorenfragen](docs/product-direction.md)
- [Auftrag an Hardware/Firmware und gemeinsame Schnittstelle](docs/hardware-software-handoff.md)

## Operator-Dashboard (Entwurf, PR #6)

Getrennt vom Sensor-Dashboard: [src/dashboard/](src/dashboard/README.md) ist eine eigene Kartenansicht (MGRS, AO, Abdeckung, Alarme, CoT/GeoJSON/KML-Export, Simulator). Start: `cd src/dashboard && python3 -m http.server 5190`, dann <http://localhost:5190>. Sie zeigt **simulierte** Daten; eine Anbindung an die Ereignis-API gibt es nicht. Screenshots: [demo/screenshots/](demo/screenshots/).

## Lokales Dashboard starten

```bash
python3 src/server.py
```

Unter <http://localhost:8765> öffnen. Enthalten sind USB-Empfang, Rohprotokoll, Sensoransicht, gemeldete Topologie, Export/Replay sowie Aufgaben und Entscheidungen. Die konkrete Hardwareanbindung muss mit dem laufenden Firmwarestand geprüft werden. Der Tab **Messung** zeigt standardmäßig die neueste synthetische Messreihe (Fristquote, Startverzug, HTTP-Bestätigung, Sollzeit, Datenalter, Simulationsblöcke). Über **Messreihe** lassen sich die letzten zehn Veröffentlichungen einzeln öffnen. Veröffentlichen mit `python3 src/loadtest.py … --publish http://127.0.0.1:8765`.

[Startanleitung und API](docs/local-platform.md). Neu enthalten: [`src/wind.py`](src/wind.py) — Höhenwind-Driftmodell, das aus öffentlichen Druckflächen-Winden eine modellierte Ballonspur und Release-Zeitpunkte für einen Zielpunkt rechnet (offline testbar; Modellausgabe mit ausgewiesener Unsicherheit).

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
git switch fusion-all2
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
