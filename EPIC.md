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
| 5. The rest of the audits | contract written, with its reviewer; then the missing tests, then the build on top of `claude/tessr-defects-repair-ud8fyk` | `epic/check--audits` | 98189fe9 |
| 6. Many registries | red tests being written; the build waits for piece 2 | `epic/check--many-tests` | |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.
- Piece 5, older decisions accepted: one list of loosening keys for the repair and the bump; `check` may refuse a file that cites its own future id; a declaration holds the documents it does not number. Refused in part: "unless the change only tightens" does not reach `cite_policy` and `lifetime`, which loosen in both directions; leaving out every line a move rewrote would hide an old path left in a comment on it; for a Registry that the last valid configuration lacks, the tree's own keys are read, not the defaults.

## Questions for the owner

1. **RUL-109 (piece 5).** Old: "…when that projection decides everything the Judged tree gives the Ledger, and `E-CHECK-LEDGER` (exit 2) otherwise". New: add "; a document that a declaration does not number is held unregistered until it is adopted, and leaves the projection decided". Why: today the command line that `setup declare` prints is refused by the hook. Recommendation (the designer's, under review): yes. Its cost: between the landing and the adoption, `check --tree default` exits 2, as it already does for a document the default branch held.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

Seven workers run since 17:49 UTC: two designers (3, 5), testers (4, 6), a builder (3a), the instruments of the judges (1, 2; kept in the container only, `/home/user/lab/judge1` and `judge2`). As each contract ends: a reviewer of the knowledge, then testers for the clauses with no test, then builders. When `heph/schema-upgrade` or `heph/dated-places` stops moving: its judge. Piece 4 is built on top of piece 1.
