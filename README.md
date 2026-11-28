# EDTH Hackathon Berlin

> Our team repository for the **European Defence Tech Hackathon (EDTH) in Berlin**.

## 🎯 Challenge

**Working hypothesis:** When a primary communications path fails, a test operator needs to know whether fresh data are still arriving. The minimum useful service and the affected users are not yet validated.

## 💡 Our Solution

**Planned bench demo:** Interrupt a test data path and show when the destination goes stale, when an alternate test path restores fresh data, and why hearing a relay heartbeat is not the same as receiving new source data. See the [progress note and demo checks](docs/hackathon-progress.md). No firmware or dashboard is available yet.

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

Start with the [demo pass/fail sequence](docs/hackathon-progress.md#demo-passfail). There is no runnable setup on this branch yet.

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
