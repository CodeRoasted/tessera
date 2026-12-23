Status: running

# Epic: the numbers

**Goal.** A number is never given to a second document, nothing in use is ever deleted, and the plan that an owner approves shows everything that it does.

**Branch:** `epic/numbers`; pieces on `epic/numbers--<piece>`. **Files owned:** `src/tessr/registries/`, `src/tessr/recovery/`, the parts of `engine/service.py` that mint, adopt, retire, draft, sync and converge; ADR-2, 5, 9, 13, 34 and their guides.
**Base:** `origin/main` at `34bdd7d8`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Nine repairs of what deletes or loses | merged with main (one row of UGD-20), with a judge | `epic/numbers--repairs-nine` | `7dbd987b` |
| 2. Three repairs of what falsifies | the plan's names and the files that are not UTF-8 have landed (#394). The foreign sections are repaired by `heph/foreign-moves` and judged outside this epic: nothing more to do here | | |
| 3. A granted draft survives a full disk | contract accepted (`a5d72a5a`); red tests of the five criteria committed; the builder starts next, on top of the helper of `heph/whole-writes` (not pushed yet) | `epic/numbers--full-disk-tests` | `966066b0` |
| 4. Sync: 2, 19, 20 | built; merging main (#394 touches the same lines), then its wide run, then a judge | `epic/numbers--sync-landing` | |
| 5. Who starts a numbering: the judge's tools | harness and model being prepared from the contract at `b6fd2223` | `epic/numbers--trust-search`, `epic/numbers--trust-model` | |
| 6. The rest of the audits, and group A of the questions | contract accepted at the third pass (`86c02654`); red tests committed group by group; a builder starts on the renamed default branch | `epic/numbers--audits-tests`, `epic/numbers--audits-build` | |
| 7. The guide and the refusals say the same as the code | after 1 to 6 | | |
| 8. Search further | after 5 | | |

## Ready

Nothing yet.

## Decisions

- The session's own instructions name the branch `claude/epic-the-numbers-brpi0m`; the owner's brief names `epic/numbers`. The brief decides, and nothing is pushed on the other one.
- Heavy runs take a machine-wide queue, one at a time, first come first served, model checkers last (4 cores). Workers commit in their own worktree; only the lead pushes.
- 2026-12-23 18:02 UTC: a reviewer deleted another worker's scratch clone. Nothing was lost (a clean clone of main; trials run again, same results). Each worker now has a private scratch directory.
- The reviewers' and judges' full reports stay in the container, `/opt/numbers/reports/`; what matters is copied here.

## Changes outside the files owned

- Piece 6, contract: a few lines of ADR-6.2, ADR-26.2 and UGD-7 (a replace ref cuts nothing; the lazy fetch also for a drafted act's id and successor). Changed promises: AC-210 refuses `A by B` then `B by A`; ADR-1.2 no longer lets a retired registry's key go to the other kind.
- **To check with `epic/check`:** whether the age of a debt and the start of a cite policy still read a replace ref as a cut.

## Defects known and not repaired yet

- **DATA LOSS.** When the default branch was renamed on the remote and the old one kept, `ledger purge` and the clear delete the live Ledger that the new branch declares. Reproduced by the designer of piece 6, on main and with the nine repairs. Contract: AC-draft-63bdd2-1.
- After a full disk or a kill, `tessr sync` can stay refused for good, or exit 0 and leave links to deleted drafts (piece 3).

## Questions for the owner

None open. Answered 2026-12-23 (`owner/answers`): a registry's key is never taken by a registry of the other kind (ADR-1.2).

## Notes for the other epics

- Not ours (owner's answers): the ways for a number to change document found by `epic/adoption`; foreign sections.

- `epic/check`: finding 27 (debt count, `citations/check.py`; AC-391 decides, two red tests in `test_adoption_debt.py`); group A question 8 (`migrations/migrate.py`, AC-126).
- The ledger contract (`contract/ledger-trust-2`): finding 42. It should say that a tree is read "at the storage that tree's configuration declares", and `test_a_folder_moved_before…` should then expect the new question.

## Next step

At each step, read `git show origin/owner/answers:ANSWERS.md` and the `## Ready` of `epic/check`.

Read each worker's reply; give each result to a judge who wrote none of it.
