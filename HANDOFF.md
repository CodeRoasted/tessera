# What `epic/check` hands off

Written for a successor who knows nothing of the session. Each piece has its contract; none here is built. `EPIC.md` holds the decisions and the questions; `epic/check--judges` holds the judges' instruments.

## Piece 3, the rest: what else falsifies a citation

**Contract, reviewed twice:** `epic/check--falsified` 062a2115: ADR-1.2, 2.2, 5.2, 6.2, 7.2, 8.2, 33.2.3 and the drafts AC-draft-afeeb4-1 (a prefix reused by another registry), -2 (a prefix change hides nothing about the cited section), -4 (a scope's store counts only for its URL), -5 (a line that holds a refused citation waits: `fix` and `sync` write nothing on it), -6 (a prefix changed twice before it lands). -3, the merge conflict, is piece 3a and is not handed off.

**Red tests of -1, -2, -5, -6:** `epic/check--falsified-tests` d19f86f2, on contract 4d9e88f0 (062a2115 since limits one clause of -6) and main 9d125bac. 87 of 195 cases are red, for their clauses' reasons.

| Clause | File under `tests/` | Today | Seen to pass on a throwaway prototype |
|---|---|---|---|
| -1 | `citations/test_check_refused_prefix.py` | 10 red, 2 green | yes, but the floor and two owners |
| -1, the hook | `citations/test_check_refused_prefix_hook.py`, alone | red | no |
| -2, verdicts | `citations/test_check_prefix_meaning.py` | 25 red, 8 green | yes, but `--changed` and the history listing |
| -2, verbs; -1 and -2 under `sync` | `engine/test_service_prefix_verbs.py` | 12 red, 1 green | renumber, confirm, sync and its plan; not relink, retire, the refusals of a former prefix, a draft in a refused prefix |
| a relink judged before it is committed (ADR-6.2) | `citations/test_identity_relinked_step.py` | red | no |
| -5 | `citations/test_check_waiting_line.py` | 11 red | yes |
| -5, writers | `engine/test_service_waiting_line.py` | 8 red, 2 green | sync and debt; not `fix name`, a granted draft, a link, `draft stop`, move, migrate |
| -6 | `citations/test_check_middle_prefix.py` | 17 red, 4 green | yes, but renumber and the cost of a second check |
| random work against a model of meanings | `engine/test_service_citation_model.py`, `support/meaning.py` | 1 of 4 seeds red | a dozen seeds |

**What the builders must respect**
1. A citation in a former prefix is judged as the same address in the declared prefix, by the judge that exists. A line `fix` rewrote and nobody committed keeps its commit too.
2. `sync` has a planner of its own (`_stale_planned`) and must agree with `check`. Today `fix` then `sync` under a refused prefix turns `DEC-1` into `MEMO-1`, another registry's entry.
3. The hook drops `E-CONVERGE-PREFIX`, which has no location, and stale tokens in unchanged files. Piece 4 covers the first; it may not cover the second.
4. `registry migrate` rewrites citations that its own new form leaves unread: they must not hold their own line, or no migration runs. A control test says so.
5. `epic/numbers` owns service.py's writing parts: see "For `epic/numbers`" in EPIC.md.

**Open:** a `fix` to a moved address, then a second change of the section before the commit, gives the line the new meaning in silence: no clause covers it. One older test, name lost, late in `test_identity_moves.py` or just after, failed on the prototype.

**Left to write:** -6's "no document scanned again, no other process"; `relink --now`; faults for the green controls named in the tester's report: `LAW` in the owner's-token test, three no-prefix controls, `--now`, move and migrate, settle, one renumber, seeds 0, 1, 3 of the model.
