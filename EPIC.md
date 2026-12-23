Status: running

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`.
**Base:** `origin/main` at `34bdd7d8`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade, judge | judge's material being prepared; `heph/schema-upgrade` not pushed yet | | |
| 2. Renamed files, judge | judge's material being prepared; `heph/dated-places` not pushed yet | | |
| 3. What falsifies a citation | contract being checked | `epic/check--falsified` | |
| 4. The hook's one verdict | red tests being written from `contract/hook-one-verdict` | `epic/check--hook-tests` | |
| 5. The rest of the audits | contract being decided | `epic/check--audits` | |
| 6. Many registries | waits for piece 2 | | |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.

## Questions for the owner

None yet.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

Launch the designers, the tester of piece 4 and the preparation of the two judges; then the builders of piece 3.
