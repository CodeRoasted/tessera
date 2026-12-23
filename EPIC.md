Status: running

# Epic: the numbers

**Goal.** A number is never given to a second document, nothing in use is ever deleted, and the plan that an owner approves shows everything that it does.

**Branch:** `epic/numbers`; pieces on `epic/numbers--<piece>`. **Files owned:** `src/tessr/registries/`, `src/tessr/recovery/`, the parts of `engine/service.py` that mint, adopt, retire, draft, sync and converge; ADR-2, 5, 9, 13, 34 and their guides.
**Base:** `origin/main` at `34bdd7d8`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Nine repairs of what deletes or loses | merged with main (one row of UGD-20), with a judge | `epic/numbers--repairs-nine` | `7dbd987b` |
| 2. Three repairs of what falsifies | judged outside this epic: watch | `claude/tessr-defects-repair-ud8fyk` | `f0d80f7e` |
| 3. A granted draft survives a full disk | design running | `epic/numbers--full-disk` | |
| 4. Sync: 2, 18, 19, then 20 | builder running; 18 may come with piece 2 | `epic/numbers--sync-landing` | |
| 5. Who starts a numbering: the judge's tools | harness and model being prepared from the contract at `b6fd2223` | `epic/numbers--trust-search`, `epic/numbers--trust-model` | |
| 6. The rest of the audits, and group A of the questions | design running | `epic/numbers--audits` | |
| 7. The guide and the refusals say the same as the code | after 1 to 6 | | |
| 8. Search further | after 5 | | |

## Ready

Nothing yet.

## Decisions

- The session's own instructions name the branch `claude/epic-the-numbers-brpi0m`; the owner's brief names `epic/numbers`. The brief decides, and nothing is pushed on the other one.
- Heavy runs take a machine-wide lock, one at a time (4 cores). Workers commit in their own worktree; only the lead pushes.

## Changes outside the files owned

`EPIC.md` alone.

## Questions for the owner

None yet.

## Next step

Read each worker's reply; give each result to a judge who wrote none of it.
