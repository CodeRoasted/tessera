Status: running

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`.
**Base:** `origin/main` at `0e2b4969`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade, judge | the judge is at work since the owner's word; whole suite on GitHub: run 51401693718, not started by this epic | `heph/schema-upgrade` | d2a1c153 |
| 2. Renamed files, judge | judge's material being prepared; `heph/dated-places` pushed at 17:51 UTC, still moving | | 47f5d40b |
| 3. What falsifies a citation | contract written (`epic/check--falsified`, 81279967), with its reviewer; a builder on findings 4, 31, 38 (`epic/check--falsified-build-a`); then the missing tests, then 1, 3 and 6 | `epic/check--falsified` | 81279967 |
| 4. The hook's one verdict | red tests being written from `contract/hook-one-verdict` | `epic/check--hook-tests` | |
| 5. The rest of the audits | contract accepted with corrections by its reviewer; its designer corrects it (r2675g 14, 15); a tester on the ten findings the review left alone; b9rubb 8 is a piece of its own, after `contract/ledger-trust-2`, not for dev7 | `epic/check--audits`, `epic/check--audits-tests` | 98189fe9 |
| 6. Many registries | red tests being written; the build waits for piece 2 | `epic/check--many-tests` | |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.
- Piece 5, older decisions accepted: one list of loosening keys for the repair and the bump; `check` may refuse a file that cites its own future id; a declaration holds the documents it does not number. Refused in part: "unless the change only tightens" does not reach `cite_policy` and `lifetime`, which loosen in both directions; leaving out every line a move rewrote would hide an old path left in a comment on it; for a Registry that the last valid configuration lacks, the tree's own keys are read, not the defaults.

## Questions for the owner

None open. A question is written here with its recommendation and never waited for.

**Answered on 2026-12-23:**

1. RUL-109, RUL-13 and RUL-38 stand: a declaration's commit holds no document it does not number. In place of the change, `setup declare` prints a commit that leaves those documents out, names them, and says to adopt them once the declaration has landed. It must run as printed. It builds on `contract/ledger-trust-2`, which lands first; it is not for dev7. Branch: `epic/check--declaration`.
2. A prefix changed twice before it lands: if no record decides it, the simplest rule that never leaves a citation as plain text in silence. A finding is enough, no rewrite is needed. With the reviewer of piece 3's contract.

The whole suite runs on GitHub: `gh api -X POST repos/CodeRoasted/tessera/actions/workflows/tests.yml/dispatches -f ref=<branch>` works from this session (`gh workflow run` is refused, being no REST call). Look first for a run already on the same commit.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

At work, as of 18:13 UTC: two reviewers (contracts of 3 and 5), testers (4, 6), a builder (3: findings 4, 31, 38), the instruments of the judges (1, 2; in the container only, `/home/user/lab/judge1` and `judge2`). After each review: corrections by the designer, testers for the clauses with no test, builders, a judge. The judge of piece 1 is at work (report in the container, `/home/user/lab/verdict1/REPORT.md`); the judge of piece 2 when `heph/dated-places` holds the last tests (`kleio/dated-places` 9d8e3382) and is still. Piece 4 is built on top of piece 1.
