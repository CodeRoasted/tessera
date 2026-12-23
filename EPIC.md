Status: running

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`.
**Base:** `origin/main` at `0e2b4969`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade, judge | judge's material being prepared; `heph/schema-upgrade` pushed at 18:03 UTC | | d2a1c153 |
| 2. Renamed files, judge | judge's material being prepared; `heph/dated-places` pushed at 17:51 UTC, still moving | | 47f5d40b |
| 3. What falsifies a citation | contract drafted, its designer still at work (`epic/check--falsified`); a builder on findings 4 (conflict and fence), 31, 38 | `epic/check--falsified-build-a` | |
| 4. The hook's one verdict | red tests being written from `contract/hook-one-verdict` | `epic/check--hook-tests` | |
| 5. The rest of the audits | contract being decided | `epic/check--audits` | |
| 6. Many registries | red tests being written; the build waits for piece 2 | `epic/check--many-tests` | |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.

## Questions for the owner

None yet.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

Seven workers run since 17:49 UTC: two designers (3, 5), testers (4, 6), a builder (3a), the instruments of the judges (1, 2; kept in the container only, `/home/user/lab/judge1` and `judge2`). As each contract ends: a reviewer of the knowledge, then testers for the clauses with no test, then builders. When `heph/schema-upgrade` or `heph/dated-places` stops moving: its judge. Piece 4 is built on top of piece 1.
