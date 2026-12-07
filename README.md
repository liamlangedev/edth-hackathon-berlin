<p align="center">
  <img src="demo/screenshots/default.png" alt="SEED Operator-Ansicht: Karte, Einheiten, Abdeckung und Alarme" width="100%">
</p>

<h1 align="center">SEED</h1>
<p align="center"><strong>Scatterable · Expendable · Edge · Devices</strong><br>
Viele billige, ausbringbare Sensoren statt weniger teurer Systeme – und eine lokale Plattform, die sichtbar macht, was tatsächlich angekommen ist.</p>

<p align="center">
  <img alt="Status: Prototyp" src="https://img.shields.io/badge/Status-Prototyp-yellow">
  <img alt="Funk: CC1101, 433 MHz" src="https://img.shields.io/badge/Funk-CC1101%20433%20MHz-blue">
  <img alt="Plattform: Python-Standardbibliothek" src="https://img.shields.io/badge/Plattform-Python%20stdlib-3c873a">
  <img alt="Lizenz: privat" src="https://img.shields.io/badge/Lizenz-privat-lightgrey">
</p>

> **In one sentence:** SEED is a hackathon prototype of cheap 433 MHz sensor and relay nodes plus a local operator platform that shows what was expected, what actually arrived, and what is still unknown.

Dieses Repository ist der Teamstand zum **European Defence Tech Hackathon (EDTH) Berlin 2026**.
Es enthält die funktionierende 433-MHz-Alarmkette, die Laptop-Plattform, die Operator-Ansicht, die
Winddrift-Rechnung, CAD-Renders und den Pitch. Was davon belegt ist und was nicht, steht unten
unter [Was tatsächlich läuft](#was-tatsächlich-läuft).

## Warum

Wenn Mobilfunk, WLAN oder Satellit ausfallen oder gestört werden, fehlt die Verbindung genau dann,
wenn sie gebraucht wird. Der Ansatz: ein Netz aus vielen einfachen, batteriebetriebenen Stationen,
das schnell ausgebracht werden kann – und eine Plattform, die nicht nur „live“ anzeigt, sondern
zwischen *erwartet*, *empfangen*, *veraltet* und *unbekannt* unterscheidet.

## Was hier liegt

| Baustein | Wo | Was es ist |
|---|---|---|
| **Firmware 433 MHz** | [`src/433mhz-sound-ack/`](src/433mhz-sound-ack/README.md) | Drei-Board-Kette: Schallsensor → Relais → Basisstation, mit ACK auf jeder Strecke, Webseite und OLED |
| **Laptop-Plattform** | [`src/server.py`](src/server.py) | Lokaler Dienst (Python, nur Standardbibliothek): USB-Mitschnitt, SQLite, Sollbestand, Sensor- und Stationsansicht, Topologie, Export/Replay, Aufgaben |
| **Operator-Ansicht** | [`src/dashboard/`](src/dashboard/README.md) | Eigenständiger Karten-Prototyp: MGRS, AO, Abdeckung, Alarme, Deploy-Orders, CoT/GeoJSON/KML, SAPIENT-Bridge |
| **Winddrift** | [`src/wind.py`](src/wind.py) | Modellierte Ballonspur und Release-Zeitpunkte aus Höhenwinddaten – ausdrücklich Modell, keine Messung |
| **CAD / Abwurf** | `feature/drop-design-v3` · [Renders](demo/cad/) | Gehäuse, Abwurf-Rig und Dart; gerendert, nicht gedruckt oder geflogen |
| **Pitch** | [`pitch/SEED_pitch_deck.pptx`](pitch/) | Foliensatz mit Bildern und Produktvideo |

## So hängt es zusammen

```mermaid
flowchart LR
  subgraph Feld
    S["Sensor<br/>NodeMCU + Schall"] -- "433 MHz" --> R["Relais<br/>ESP32"]
    R -- "433 MHz" --> B["Basisstation<br/>TTGO ESP32"]
  end
  B -- "USB-Serial, 115200 Baud" --> P["Laptop-Plattform<br/>:8765 · Python"]
  P --- DB[("SQLite")]
  O["Operator-Ansicht<br/>:5190 · statisch"] -. "SAPIENT / CoT / GeoJSON<br/>(kein Live-Link zur Plattform)" .-> T["TAK / C2"]
```

Die beiden Oberflächen sind **getrennte Prototypen**: Die Operator-Ansicht läuft mit simulierten
Daten und ist noch nicht an die Ereignis-API der Plattform angeschlossen.

## Schnellstart

Voraussetzungen: Python 3.10+, für USB im Browser Chrome oder Edge. Keine Pakete zu installieren.

```bash
git clone https://github.com/liamlangedev/edth-hackathon-berlin.git
cd edth-hackathon-berlin

# Sensor-Plattform
python3 src/server.py
# → http://localhost:8765

# Operator-Ansicht (separates Terminal, simulierter Prototyp)
cd src/dashboard && python3 -m http.server 5190
# → http://localhost:5190
```

Tests:

```bash
cd src && python3 -m unittest discover -p 'test_*.py'
cd .. && node --test src/test_capture.cjs src/test_measurement_ui.cjs
node --test src/dashboard/test/*.test.mjs
```

## Was tatsächlich läuft

Stand 7. Dezember 2026. Die ausführlichen Nachweise stehen in [`docs/nachweisstand.md`](docs/nachweisstand.md).

| Baustein | Stand | Beleg |
|---|---|---|
| 433-MHz-Kette (3 Boards) | **getestet** am 28./29.11.2026: Ton → Relais → Basis, ACK auf jeder Strecke, >10 Meldungen ohne Verlust | [Firmware-README](src/433mhz-sound-ack/README.md) |
| Laptop-Plattform | läuft lokal; 100 Python-Tests und JS-Tests grün. Ein echter USB-Mitschnitt ist in diesem Stand **nicht** enthalten | [Nachweisstand](docs/nachweisstand.md) |
| Operator-Ansicht | **simulierte Daten**, keine Anbindung an die Plattform; 13 JS-Tests | [Dashboard-README](src/dashboard/README.md) |
| Winddrift | Modellrechnung, offline testbar; **keine** gemessene Flugbahn, keine Landegarantie | [src/wind.py](src/wind.py) |
| CAD / Abwurf | Renders und Simulation vorhanden; Teile **nicht** gedruckt, nicht geflogen | `feature/drop-design-v3` |
| Reichweite, Mesh-Routing, „ein Tag“ | **nicht** nachgewiesen | [Produktrichtung](docs/product-direction.md) |

## Screenshots

<p align="center">
  <img src="demo/screenshots/night.png" alt="Nachtmodus" width="49%">
  <img src="demo/screenshots/jammer-alarms.png" alt="Alarme bei Jamming" width="49%">
</p>

<p align="center">
  <img src="demo/screenshots/deploy.png" alt="Deploy-Order mit Abdeckungsvorschau" width="49%">
  <img src="demo/screenshots/fail-B2-acked.png" alt="Ausfall einer Relaisstation" width="49%">
</p>

<p align="center"><sub>Alle Aufnahmen zeigen <strong>simulierte</strong> Daten aus <code>src/dashboard/sim.js</code>.
Weitere Bilder: <a href="demo/">demo/</a></sub></p>

## Hardware und CAD

<p align="center">
  <img src="demo/cad/system-rig-und-basis.png" alt="Komplettsystem: 4er-Rig mit vier Boxen und Basisstation" width="62%">
  <img src="demo/cad/basisstation-offen.png" alt="Basisstation-Gehäuse offen" width="34%">
</p>

Die CAD-Dateien (STL, STEP, G-code, Aero-Simulation) liegen vollständig auf
`feature/drop-design-v3` – zusammen rund 175 MB. Hier im `main` stehen nur die Renders,
damit das Repository schlank bleibt. Die Base-Station-Firmware ist in
[`src/433mhz-sound-ack/`](src/433mhz-sound-ack/) enthalten.

## Repository-Layout

```text
├── src/
│   ├── server.py, domain.py, store.py, measurement.py, wind.py, map_snapshot.py
│   ├── static/               # Sensor-Plattform (Vanilla JS)
│   ├── dashboard/            # Operator-Ansicht + SAPIENT-Bridge (eigenständig)
│   └── 433mhz-sound-ack/     # Firmware: Sender, Relais, Basisstation
├── data/                     # kleine Fixtures, Windprofil (keine großen Daten)
├── demo/                     # Screenshots, CAD-Renders
├── docs/                     # Produktrichtung, Plattform, Nachweise, Übergabe
└── pitch/                    # SEED-Pitch (PPTX)
```

## Dokumentation

- [Produktrichtung, offene Fragen und Mentorenfragen](docs/product-direction.md)
- [Lokale Plattform: Start, Datenvertrag, API](docs/local-platform.md)
- [Nachweisstand: was geprüft ist und was offen bleibt](docs/nachweisstand.md)
- [Hardware- und Firmware-Übergabe (EN)](docs/hardware-embedded-README.md)
- [Basisstation, USB-Mitschnitt und Energie](docs/basisstation-fusion.md)
- [Systemreview der Plattform](docs/platform-review.md)
- [Branch- und PR-Bestandsaufnahme](docs/branch-map.md) (Snapshot 28.11.2026)
- [Alle Docs](docs/README.md)

## Branches

`main` ist jetzt der Zusammenschluss der Arbeitsstände, die zusammengehören:

| Branch | Inhalt | Status |
|---|---|---|
| `fusion-all2` | Plattform, Docs, Lasttests | in `main` |
| `feature/dashboard-ui` | Operator-Ansicht, SAPIENT-Bridge | in `main` (PR #6) |
| `feature/433mhz-sound-ack` | Drei-Board-Kette, Webseite, OLED | in `main` (PR #5, #7) |
| `pitch/deck` | Pitch-Foliensatz | in `main` |
| `feature/drop-design-v3` | CAD, Abwurf-Rig, Aero-Simulation | separat (nur Renders hier) |
| `docs/plan`, `hardware/*`, `integration/all`, `jan-mechanics` | ältere Planung und Hardware-Entwürfe | separat |
| `hardware/cc1101-433mhz` | Direktlink-Firmware (ESP8266 → ESP32) | eigener Verlauf, separat |

## Team

| Name | Schwerpunkt | GitHub |
|---|---|---|
| Jan Burhoff | Mechanik/CAD, Operator-Ansicht | [@janburhoffAI](https://github.com/janburhoffAI) |
| Abdelhakim Faniri | Hardware und Firmware (433 MHz) | [@hakimfaniri](https://github.com/hakimfaniri) |
| Valentin Glatzel | Architektur und Dokumentation | [@vvg101928](https://github.com/vvg101928) |
| Liam Lange | Software/Plattform und Doku | [@liamlangedev](https://github.com/liamlangedev) |

## Mitarbeiten

`main` soll jederzeit demo-fähig sein. Kurze Branches, Pull Request, ein Blick vom Teammitglied –
Details in [CONTRIBUTING.md](CONTRIBUTING.md). Keine Secrets, keine großen Daten ins Repository.

## Lizenz

Privat. Alle Rechte beim Team, bis wir es anders entscheiden.
