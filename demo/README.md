# Demo material

Everything in [`screenshots/`](screenshots/) comes from the **operator view** (`src/dashboard/`) and
shows **simulated** data from `sim.js` — not a live capture. Captured on 29 November 2026 on
`feature/dashboard-ui`. The [`renders/`](renders/) folder holds studio renders of the CAD models.

## Overview

| Image | What you see |
|---|---|
| [`default.png`](screenshots/default.png) | Default view: map with MGRS grid, units, coverage and alarms |
| [`night.png`](screenshots/night.png) | Night mode with reduced luminance; red and yellow keep their meaning |
| [`silence.png`](screenshots/silence.png) | Silent unit / lost link |

<p align="center">
  <img src="screenshots/default.png" alt="Default view" width="49%">
  <img src="screenshots/night.png" alt="Night mode" width="49%">
</p>

## Coverage, alarms and failures

| Image | What you see |
|---|---|
| [`jammer-alarms.png`](screenshots/jammer-alarms.png) | Alarm stack with assumed jamming |
| [`alarm-click.png`](screenshots/alarm-click.png) | Alarm opened, with evidence and check step |
| [`fail-B2.png`](screenshots/fail-B2.png) | Relay station B-2 goes down |
| [`fail-B2-unacked.png`](screenshots/fail-B2-unacked.png) | Failure detected, not yet acknowledged |
| [`fail-B2-acked.png`](screenshots/fail-B2-acked.png) | Failure acknowledged, coverage loss stays visible |
| [`fail-B2-restored.png`](screenshots/fail-B2-restored.png) | Station back, coverage restored |
| [`fail-B2-1920.png`](screenshots/fail-B2-1920.png) | Same situation at 1920 px width |

## Deploy orders

| Image | What you see |
|---|---|
| [`deploy.png`](screenshots/deploy.png) | Deploy dialog with unit pick and target |
| [`deploy-suggest.png`](screenshots/deploy-suggest.png) | Suggestion for the next unit |
| [`deploy-chain.png`](screenshots/deploy-chain.png) | Chain of several orders |
| [`deploy-chain-1.png`](screenshots/deploy-chain-1.png), [`deploy-chain-3.png`](screenshots/deploy-chain-3.png) | Intermediate states of the chain |
| [`unit-menu.png`](screenshots/unit-menu.png) | Unit context menu |

## Area of operations (AO) and clusters

| Image | What you see |
|---|---|
| [`ao-edit-handles.png`](screenshots/ao-edit-handles.png) | Editing the AO: dragging corner points |
| [`ao-edit-inserted.png`](screenshots/ao-edit-inserted.png) | Editing the AO: point inserted |
| [`ao-edit-invalid.png`](screenshots/ao-edit-invalid.png) | Editing the AO: invalid input |
| [`cluster.png`](screenshots/cluster.png) | Cluster of several units |
| [`cluster-fanned.png`](screenshots/cluster-fanned.png) | Cluster fanned out |
| [`cluster-selected.png`](screenshots/cluster-selected.png) | Unit selected inside a cluster |

## SAPIENT bridge

| Image | What you see |
|---|---|
| [`sapient-menu.png`](screenshots/sapient-menu.png) | SAPIENT menu |
| [`sapient-up.png`](screenshots/sapient-up.png) | Bridge connected, status messages |
| [`sapient-task-suggestion.png`](screenshots/sapient-task-suggestion.png) | Task suggested by the system |

The bridge lives in [`src/dashboard/bridge/`](../src/dashboard/bridge/) and speaks SAPIENT
(BSI Flex 335) as well as CoT for TAK.

## CAD renders

Rendered from the STL/GLB files on `feature/drop-design-v3` with
[`tools/render_seed.py`](../tools/); the full CAD (STL, STEP, G-code, aero simulation) is only on
that branch.

| Image | What you see |
|---|---|
| [`system.png`](renders/system.png) | The complete system: four-box drop rig next to the base station |
| [`rig.png`](renders/rig.png) | Four-box drop rig, two modules plus bridge, two servos |
| [`base.png`](renders/base.png) | Base station housing: OLED window, antenna on top, mast holder |
| [`dart.png`](renders/dart.png) | Dart v8: nose with rod, electronics bay, fins, parachute hood |

<p align="center">
  <img src="renders/system.png" alt="Complete system" width="100%">
</p>

<p align="center">
  <img src="renders/base.png" alt="Base station" width="24%">
  <img src="renders/rig.png" alt="Drop rig" width="40%">
  <img src="renders/dart.png" alt="Dart v8" width="33%">
</p>

**State:** rendered and simulated, not printed and not flown.
