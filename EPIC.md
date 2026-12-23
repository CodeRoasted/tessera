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
| 3. What falsifies a citation | contract written (`epic/check--falsified`, 81279967), with its reviewer; a builder on findings 4, 31, 38 (`epic/check--falsified-build-a`); then the missing tests, then 1, 3 and 6 | `epic/check--falsified` | 81279967 |
| 4. The hook's one verdict | red tests being written from `contract/hook-one-verdict` | `epic/check--hook-tests` | |
| 5. The rest of the audits | contract accepted with corrections by its reviewer; its designer corrects it (r2675g 14, 15); a tester on the ten findings the review left alone; b9rubb 8 waits for the owner (question 1) | `epic/check--audits`, `epic/check--audits-tests` | 98189fe9 |
| 6. Many registries | red tests being written; the build waits for piece 2 | `epic/check--many-tests` | |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.
- Piece 5, older decisions accepted: one list of loosening keys for the repair and the bump; `check` may refuse a file that cites its own future id; a declaration holds the documents it does not number. Refused in part: "unless the change only tightens" does not reach `cite_policy` and `lifetime`, which loosen in both directions; leaving out every line a move rewrote would hide an old path left in a comment on it; for a Registry that the last valid configuration lacks, the tree's own keys are read, not the defaults.

## Questions for the owner

1. **RUL-109, with RUL-13 and RUL-38 (piece 5): may the commit that declares a registry hold documents without a number?** Today the hook refuses the command line that `setup declare` prints (b9rubb 8). RUL-109 accepts a declaration only "when that projection decides everything the Judged tree gives the Ledger, and `E-CHECK-LEDGER` (exit 2) otherwise"; RUL-13 and RUL-38 refuse an unregistered file at commit. New sentence proposed by the reviewer: "In a tree that declares a Registry the Default branch does not, a document the declaration does not number is unregistered, and leaves the projection decided until the declaration lands. From then on it is undecided until it is adopted." Cost: from the landing to the adoption, `check --tree default` exits 2. Recommendation: yes. Nothing of it is built before the answer; its text goes on a branch of its own.
2. **A prefix changed twice before it lands (piece 3), if the review finds that no record decides it.** `DEC` to `LAW`, `tessr fix`, then `RULE`: `LAW-1` stays as plain text and `check` is green (verified by the designer). Recommendation to follow the review.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

At work, as of 18:13 UTC: two reviewers (contracts of 3 and 5), testers (4, 6), a builder (3: findings 4, 31, 38), the instruments of the judges (1, 2; in the container only, `/home/user/lab/judge1` and `judge2`). After each review: corrections by the designer, testers for the clauses with no test, builders, a judge. The judge of piece 1 starts on `heph/schema-upgrade` when his instruments are proved; the judge of piece 2 when `heph/dated-places` holds the last tests (`kleio/dated-places` 9d8e3382) and is still. Piece 4 is built on top of piece 1.
