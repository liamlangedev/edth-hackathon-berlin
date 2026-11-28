# Branch and PR cleanup map

**Snapshot checked:** 2026-11-28 via `git fetch --all --prune`, `gh pr list --state all`, and remote branch listing. Re-check before merging; this map is a snapshot, not permission to delete or merge another person's branch.

## GitHub state at review time

| PR | Head → base | State | Content / action |
|---|---|---|---|
| [#1](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/1) | `docs/plan` → `main` | Open | Large architecture/product plan. Superseded for implementation by `fusion-all`; contains unsupported and out-of-scope operational/EW claims. Do **not** merge as written. Ask author to close or replace with a safe, accepted planning document after team review. |
| [#2](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/2) | `hardware/build-plan` → `docs/plan` | Open | CC1101 hardware build notes, wiring, BOM, OpenSCAD. Hardware-owner territory. Keep source available; don't merge the parent `docs/plan` just to obtain it. Review exact board/module assumptions with owner before treating wiring as current. |
| [#3](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/3) | `hardware/nrf24-pa-lna` → `hardware/build-plan` | Open | Separate nRF24 test. Not the chosen radio in the current product plan. It replaces `hardware/README.md` rather than adding a distinct document and therefore risks deleting the CC1101 build notes on merge. Keep as a separate experiment/document only if the team wants it; do not merge this replacement as-is. |

## Remote branch inventory

| Branch | Last observed SHA | Working classification | Recommended disposition |
|---|---|---|---|
| `main` | `682333d` | Sparse scaffold/default base | Keep stable. Do not treat as containing all working work. |
| `docs/plan` | `4c9d36b` | Older architecture/claims draft | Retain temporarily for PR #1 discussion; supersede with `fusion-all` plan after owner/team agreement. Do not delete until PR owner closes it. |
| `hardware/build-plan` | `47f5286` | CC1101 hardware documentation and print assets | Keep as hardware owner's source. Merge selectively via owner-approved PR, not by merging its parent architecture uncritically. |
| `hardware/nrf24-pa-lna` | `8c45cc9` | Separate nRF24 point-to-point experiment | Optional reference only. Keep separate from CC1101 docs; resolve README replacement before any merge. |
| `liam/hackathon-progress` | `6424e50` | Problem/demo hypothesis and freshness behavior | Retain/link as initial progress history. Reconcile accepted content into `fusion-all`; don't delete until owner confirms. |
| `jan-mechanics` | `9504e22` | Jan-owned enclosure brief/layout calculations | Jan-owned. Do not merge into software plan or overwrite his updates. |
| `feature/dart-enclosure` | `1402a7d` | Jan-owned CAD/descent simulation | Separate mechanical branch. CAD/reproducibility issues are tracked in the review note; leave all edits to Jan. |
| `review/software-todo` | `d3913f4` | This session's software/CAD review docs | Superseded by the corrected review and `fusion-all` plan. Retain until review docs are moved/accepted; then owner can close/delete. |
| `fusion-all` | local working branch | Current consolidation plan | Proposed canonical software/product plan; implementation must wait for team review and branch reconciliation. |

## Recommended cleanup sequence

1. **Team approves `fusion-all` documents** before closing or replacing older planning PRs. Scope changes affect pitch and should be explicit.
2. Ask the owner of PR #1 to close/revise it; do not merge the old architecture with unsupported claims just to get files into `main`.
3. Ask hardware owner to split PR #2's CC1101 material into an independent hardware PR based on the agreed base branch. Review actual modules/wiring before calling it executable.
4. Decide whether PR #3's nRF24 experiment is still useful. If yes, preserve it as `hardware/nrf24/` or another isolated experiment document and restore the CC1101 README instead of replacing it.
5. Reconcile accepted progress notes from `liam/hackathon-progress` into the canonical docs; keep dated history if useful.
6. Leave `jan-mechanics` and `feature/dart-enclosure` with Jan. Merge only via his PR/approval and only when the team accepts the scope.
7. After each successful merge, refresh refs, re-run the map, and only then ask branch owners whether obsolete branches may be deleted. Never delete an active owner's branch as housekeeping.

## File conflict / ownership notes

- `hardware/README.md` is the key destructive overlap: `hardware/build-plan` contains a long CC1101 build plan; `hardware/nrf24-pa-lna` replaces it with an nRF-focused README. This needs a human/owner decision, not an automatic merge.
- `docs/plan.md` and `docs/architecture.md` on `docs/plan` are not a safe common ancestor for every later branch; later branches may be based on an earlier PR head. Inspect merge bases before proposing a merge.
- `src/` remains a scaffold in reviewed refs; plans and screenshots are not implementation.
- The CAD repo assets are not a runnable release/drop model merely because simulation scripts exist; they are separate artifacts and must retain their author/validation status.
- `docs/claude-fusion-plan.md` is the current proposed software roadmap on `fusion-all`. It treats real CC1101 tabletop packet ingestion and real available sensors as the product direction; synthetic analysis is optional/separate, and no mock data may be displayed as live.
