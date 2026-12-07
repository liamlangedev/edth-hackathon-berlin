# Branch and PR cleanup map

> **Nachtrag 7. Dezember 2026:** `main` enthält jetzt `fusion-all2`, `feature/dashboard-ui`, `pitch/deck` und `feature/433mhz-sound-ack`. Diese Karte bleibt der historische Snapshot vom 28. November 2026; Branch-Liste und Empfehlungen sind davor zu lesen.

**Aktuelle Einordnung vom 28. November 2026.** `main` bei `682333d` ist der alte Gerüststand. [product-direction.md](product-direction.md) beschreibt die aktuelle Produktidee. Die folgende Bestandsaufnahme ist historisch und enthält den späteren Integrationsbranch `integration/all` bei `64ab306` und PR #4 noch nicht.

**Snapshot checked:** 2026-11-28 via `git fetch --all --prune`, `gh pr list --state all`, and remote branch listing. Re-check before merging; this map is a snapshot, not permission to delete or merge another person's branch.

## GitHub state at review time

| PR | Head → base | State | Content / action |
|---|---|---|---|
| [#1](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/1) | `docs/plan` → `main` | Open | Large architecture/product plan. Superseded for implementation by `fusion-all`; contains unsupported and out-of-scope operational/EW claims. Do **not** merge as written. Ask author to close or replace with a safe, accepted planning document after team review. |
| [#2](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/2) | `hardware/build-plan` → `docs/plan` | Open | CC1101 hardware build notes, wiring, BOM, OpenSCAD. Hardware-owner territory. Keep source available; don't merge the parent `docs/plan` just to obtain it. Review exact board/module assumptions with owner before treating wiring as current. |
| [#3](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/3) | `hardware/nrf24-pa-lna` → `hardware/build-plan` | Open at last check | Stale radio experiment; **not part of the selected hardware**. Do not merge into the product branch. The branch author said it will be deleted; leave its deletion to its owner.

## Remote branch inventory

| Branch | Last observed SHA | Working classification | Recommended disposition |
|---|---|---|---|
| `main` | `682333d` | Sparse scaffold/default base | Keep stable. Do not treat as containing all working work. |
| `docs/plan` | `4c9d36b` | Older architecture/claims draft | Retain temporarily for PR #1 discussion; supersede with `fusion-all` plan after owner/team agreement. Do not delete until PR owner closes it. |
| `hardware/build-plan` | `47f5286` | CC1101 hardware documentation and print assets | Keep as hardware owner's source. Merge selectively via owner-approved PR, not by merging its parent architecture uncritically. |
| `hardware/nrf24-pa-lna` | `8c45cc9` | Stale, non-selected experiment | Excluded from the product. Owner plans to delete it; this branch has not been touched here. |
| `liam/hackathon-progress` | `6424e50` | Problem/demo hypothesis and freshness behavior | Retain/link as initial progress history. Reconcile accepted content into `fusion-all`; don't delete until owner confirms. |
| `jan-mechanics` | `9504e22` | Jan-owned enclosure brief/layout calculations | Jan-owned. Do not merge into software plan or overwrite his updates. |
| `feature/dart-enclosure` | `1402a7d` | Jan-owned CAD/descent simulation | Separate mechanical branch. CAD/reproducibility issues are tracked in the review note; leave all edits to Jan. |
| `review/software-todo` | `d3913f4` | This session's software/CAD review docs | Superseded by the corrected review and `fusion-all` plan. Retain until review docs are moved/accepted; then owner can close/delete. |
| `fusion-all` | local working branch | Current consolidation plan | Proposed canonical software/product plan; implementation must wait for team review and branch reconciliation. |

## Recommended cleanup sequence

1. **Team approves `fusion-all` documents** before closing or replacing older planning PRs. Scope changes affect pitch and should be explicit.
2. Ask the owner of PR #1 to close/revise it; do not merge the old architecture with unsupported claims just to get files into `main`.
3. Ask hardware owner to split PR #2's CC1101 material into an independent hardware PR based on the agreed base branch. Review actual modules/wiring before calling it executable.
4. Leave the stale non-selected radio branch/PR to its owner to close/delete; do not copy its files into `fusion-all`.
5. Reconcile accepted progress notes from `liam/hackathon-progress` into the canonical docs; keep dated history if useful.
6. Leave `jan-mechanics` and `feature/dart-enclosure` with Jan. Merge only via his PR/approval and only when the team accepts the scope.
7. After each successful merge, refresh refs, re-run the map, and only then ask branch owners whether obsolete branches may be deleted. Never delete an active owner's branch as housekeeping.

## File conflict / ownership notes

- Do not merge stale hardware experiments into the selected product hardware docs. The hardware owner's current ESP32/CC1101 update is the source of truth; wait for it before recording detailed wiring or pin assignments.
- `docs/plan.md` and `docs/architecture.md` on `docs/plan` are not a safe common ancestor for every later branch; later branches may be based on an earlier PR head. Inspect merge bases before proposing a merge.
- `src/` remains a scaffold in reviewed refs; plans and screenshots are not implementation.
- The CAD repo assets are not a runnable release/drop model merely because simulation scripts exist; they are separate artifacts and must retain their author/validation status.
- `docs/claude-fusion-plan.md` is the current proposed software roadmap on `fusion-all`. It treats real CC1101 tabletop packet ingestion and real available sensors as the product direction; synthetic analysis is optional/separate, and no mock data may be displayed as live.
