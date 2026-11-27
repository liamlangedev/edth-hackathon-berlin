# EDTH Hackathon Berlin

> Our team repository for the **European Defence Tech Hackathon (EDTH) in Berlin**.

Billiges Funk-Mesh unter 1 GHz (Boden- und Ballon-Knoten) als Datenrelais für Drohnen, wenn Starlink ausfällt.

## 🎯 Challenge

Drohnen in der Ukraine verlieren ihre Datenverbindung, wenn Starlink ausfällt oder gestört wird. Gesucht ist eine billige, robuste Ersatzverbindung, auch bei über 160 km/h.

## 💡 Our Solution

Knoten aus ESP32 und CC1101 (868 MHz, unter 15 € pro Stück) bilden ein selbstheilendes Mesh am Boden. Ballon-Relais schaffen Sichtverbindung über große Flächen. Darüber gehen Wegpunkte zur Drohne und Telemetrie zurück, verschlüsselt und mit einer Latenz unter 200 ms.

Plan: [docs/plan.md](docs/plan.md) · Architektur: [docs/architecture.md](docs/architecture.md)

## 👥 Team

| Name | Role | GitHub |
|------|------|--------|
| Jan Burhoff | | [@janburhoffAI](https://github.com/janburhoffAI) |
| | | [@liamlangedev](https://github.com/liamlangedev) |
| | | [@vvg101928](https://github.com/vvg101928) |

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
# setup steps follow once the stack is chosen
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

## 📄 License

Private. All rights reserved by the team until we decide otherwise.
