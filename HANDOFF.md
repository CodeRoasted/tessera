# What `epic/check` hands off

Written for a successor who knows nothing of the session. Each piece has its contract; none here is built. `EPIC.md` holds the state and the questions, `HISTORY.md` the decisions; `epic/check--judges` holds the judges' instruments.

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

### A section that moved, in a file that moved too (finding 31), and two sections exchanged

**Built, then taken out of piece 3a:** commit 26c91316 on `epic/check--falsified-build-a`, with its test 
`tests/citations/test_identity_section_moved_file.py`: a recorded section move gives `E-CITE-STALE` with its exact fix in place of `E-CITE-IDENTITY`. Its judge found it right on 11 directed histories and 90 random ones, but it opens to moved files a hole that main has for kept ones: **one file cites two sections that two entries exchanged, on lines alike but for the id; `tessr fix`, a commit, `tessr fix` again leave both lines on one address, and `check` is green** (`dm3.py` on `epic/check--judges`). **Left:** a contract for sections exchanged, which the waiting line and the rule on lines alike of ADR-6.2 (062a2115) may cover: try it first; then 26c91316 can come back. Also: two moves of one section merged at once give `E-MOVES-CONFLICT` on the printed line, and the way out is a hand edit of `.tessera/moves`.

### A scope's store counts only for the URL it was fetched from (AC-draft-afeeb4-4)

**Tests written, mostly not proved:** `epic/check--scope-tests` 24dc6b33, on contract 9ec58f51 (this criterion has not changed since) and a main older than be154a71, which changes `citations/scopes.py`: merge main first. **They never ran on today's code**, so what is red today is a reading, not a result. No fault was planted.

| File under `tests/citations/` | State |
|---|---|
| `test_scopes_source.py`, 40 cases | 39 pass on a throwaway prototype; `test_two_scopes_that_exchange_their_urls_are_both_fetched_again` is broken by its own fixture: write the two files with `write_lf`, then `land(...)` |
| `test_scopes_source_history.py`, 9 tests; `test_scopes_source_reads.py`, 10 | never completed a run |
| `test_scopes_source_recorded.py`, 2 | never run; needs `support.scopesrecorded` of piece 1 |
| three tests of `test_scopes.py`, rewritten since they judged at the old store after a change of URL | not run |

**The builder must respect:** old tests call `fetch(git, "pub", url, …)`, `fetch_all`, `opened` and `coordinate` with their present signatures; the recorded URL enters the warm graph's key and `judged_coordinate`, since a mirror's fetch moves no ref; `knowledge._scopes` opens a store by itself; the failure and kept-out records need their URL too, and those of dev6 name none.

**Chosen where the contract is silent:** a URL written back also hides the other URL's failure; a commit without the table is not "another URL". Not tested: whether the horizon's own commit counts.

**Left, in order:** the broken test; all four files on today's code; history and reads on the prototype (`prototypes/scopes.py` on `epic/check--judges`); the recorded file with piece 1 merged; the 21 faults (`prototypes/scopes-faults.py`); the two system tests and the three rewritten ones; the build.

## Piece 5c: the class of each configuration key, in a repair and in a schema bump

**Contract, reviewed twice:** `epic/check--audits` 5076b707: ADR-1.2, ADR-8.2 (the class table, the repair, the bump, "One bump, one refusal") and AC-draft-9c0c28-1. **Red tests:** `epic/check--keys-tests` 9f40ead7, on that contract and heph/schema-upgrade f547cd20: 75 tests in `tests/citations/test_check_{key_classes,repair_leniency,repair_split,bump_keys,bump_split}.py`, with `tests/support/keyclasses.py` and `splitnext.py`. **No build. It lands after piece 1**, whose reader of released schemas it needs.

- In a lane, before the last edits, 50 failed and 106 passed with the two system files. On GitHub (run 51439819732, 70f4469d, cancelled by the lead with 4 of 6 parts ended) only these reds and `test_ac17_dogfooding`, since repaired and not run again.
- 73 of the 75 passed together on a prototype, the last two one by one. 24 of 25 faults planted in that prototype were caught; "the bump compares titles" was not, and may be void.
- The five files took over 15 minutes in one lane of a loaded machine; the tester estimates 3 minutes unloaded. Run them apart.

**What the builder must respect:** one list, `tessr.config.classes.KEY_CLASSES`, from the ADR's five class names to dotted keys (`*`, `[]`), read at judging time, since a test rebinds it (the tester's choice: the contract leaves the place open). A finding whose `next:` opens "write the start back: tessr fix" must carry that rewrite. The parts are named "the repair", "the schema bump", "the move of the horizon". From schema 13, `baseline.node_keys` reads the storage defaults.

**Ambiguities, as chosen in the tests:** `global.cite_policy` gives `E-CITE-WIDTH`, not the criterion's `E-CITE-PADDED`, as the global registry pads nothing; a pattern removed from `citations.exclude` is tested from schema 14 only, since the criterion conflicts with AC-585 at 13; `identity.vouched` alone is refused like the baseline.

**A contradiction to settle first:** 5076b707 refuses `reused` beside a bump, `E-CHECK-BUMP`; piece 1's contract (5a8b1805) has it ride the bump for a registry with no Ledger, as the only way out of a loop. Add to AC-draft-9c0c28-1 and to the class table of ADR-8.2: "`reused` of a Registry with no Ledger rides the bump", and change the row of `test_check_bump_keys.py`.

**Left:** the build; the whole suite on 9f40ead7 or its successor; the splits' wording in Local mode.

## From `epic/numbers`, in the files of this epic (its EPIC.md at ccc70355)

- **May falsify in silence; read in the code, not tried:** `citations/identity.py`, `_paired`: one `section` line into another entry is followed without comparing its title with the one that stands there, against ADR-6.2, so `sync` can rewrite a citation to a section that now means something else, and `check` is green. It belongs beside the exchanged sections above.
- **A branch green, its merge refused:** a section renamed in one commit and its file in another: `sync` and `check` are green on the branch, and the merge is refused `E-CITE-IDENTITY` (seeds 1020 and 2076 of `tests/support/sync_histories.py` there). Main's foreign sections or finding 31 above may touch it: look at both first.
- Finding 27 (the count of debt, AC-391), group A's question 8 (`migrations/migrate.py`, AC-126), and whether the age of a debt and the start of a cite policy read a replace ref as a cut: taken into piece 5 and **not begun**.

## Left by the renamed files (piece 2, ready)

- **Two readers part** (belongs to piece 7): a clone shallow at the horizon refuses `E-CITE-FROM` an old line in an edited page that the full clone passes, against ADR-6.2, "a clone fetched to the start judges as a full one". Cause, by reading: `grandfathered_citations` skips every line that blame gives to a shallow boundary; a boundary at or behind the baseline would prove the line old. Main does the same.
- **The tests of its judge's scripts are written:** `epic/check--ready-renamed-tests` d265e6de, ten faults, each caught. Two of them hold what the build does where ADR-21.2 decides nothing (an excluded text or place at the baseline): if it is ruled otherwise, they change.
- **For the contract:** a row of the global registry that cites, moved in its file, is refused for `cited_from`; an entry whose recorded text lay in an excluded folder at the baseline, brought back and then edited, is old under `"all"` and new under `"named"`: ADR-21.2 decides neither.

## Left by the nine findings of the audits (piece 5a)

From its judge (`judges/ten-findings/` on `epic/check--judges`), none a loss, in the order of their weight:
- **A URL read as an id:** `http://e.com/priv::REQ-001`, with the own scope `priv` and a strict registry, is refused `E-CITE-PADDED` or `-WIDTH`, and `tessr fix` rewrites the URL; the bare `http://e.com/REQ-001` gets no finding, and AC-424 asks the same of both. It happens after any `/`. New with the piece, rare. **Red test:** `epic/check--url-own-scope-test` 72f46f5b, on 849941db: `tests/citations/test_citations_own_scope.py::test_a_web_address_that_ends_in_an_id_gets_no_finding_and_is_not_rewritten_with_the_own_scope_or_without`, its cases `[check-own]` and `[fix-own]` strict expected failures, to be unmarked by the repair. `E-CITE-WIDTH` has no case. Seen beside it, not tested: `sync` rewrites a granted draft id inside a web address, with the scope and without it alike.
- **Tests to add,** the behaviour being right where it was probed by hand: a refused lazy fetch that stands in place of the finding; adoption with a storage in flight, in a repair, and rows refused elsewhere; own scope at a line's start, in untracked files, in the record's key, counted twice; duplicate nodes kept by a refused form; the "(read as …)" of a field; a stale renamed name on a padded id; the storage path in the mentions; a mode change ignored.
- Two sentences of main still promise more than is true, ADR-8.2 ("`✓ 0 findings` means a commit of those bytes passes") and ADR-26 ("commit of those bytes passes"): narrow them as ADR-26.2.13 now is.
- `check` does not judge a candidate's form or shape, which the hook refuses after it has granted the number: 9 of 46 green random sets. Main does the same.
- A file name with a tab breaks a printed diff; `setup detect` prints LF diffs for a CR LF configuration (4 of 20 do not apply); `fix renumber --plan` leaves out `.tessera/moves`, where AC-289 says "every file".
- With the index repaired and the working tree still broken, a granted id is refused `E-CITE-UNKNOWN` until the file is repaired. Shape checks, the adoption plan and a link's destination still do not read a padded or draft id after the own scope.

## Left by the conflicts and the git settings (piece 3a)

- **A git conflict that a guide's own example hides.** A guide shows a whole conflict in a fence; both sides change the fence's opening line and the shown first marker: `check` and the hook pass, and git's markers land. Main does the same. 910 of 7,113 such files passed in a search over ordinary edits of guides that show conflicts. The contract states it as a limit. **A rule is written and tried,** by the second judge (`judges/falsified-a/second/` on `epic/check--judges`: `mixed-block-trial.patch`, `cases3/`, `land.py`, `ord.py`, `clean.py`): "Where none is then found, one more reading: a block is mixed where it holds a whole conflict and, once its whole conflicts are taken out, one after the other or one inside another, a `<<<<<<<` or `>>>>>>>` line is left. A `<<<<<<<` outside code before a mixed block, with a later `=======` and `>>>>>>>`, or a `>>>>>>>` outside code after one, with an earlier `=======` and `<<<<<<<`, is a conflict: git's own, two of whose markers the block took for the example's." It catches 948 of 960; it adds no false alarm on 44,000 generated guides, and 8 on 26,354 dense random documents. Not taken tonight: it is intricate, and refuses some honest text.
- Tests to add: a whole example, then a lone `=======` and `>>>>>>>` in prose, passes; `=======` paired with the last opening, not the first; a conflict in a file whose lines end in CR alone.
- A setting given by `git -c` does not reach the fetch of an engine already running: a credential helper, `core.sshCommand`, `url.insteadOf`, `http.proxy`. The same on main.
- With a malformed `GIT_CONFIG_PARAMETERS`, or a value git rejects, the refusal says "not inside a git working tree". The same on main.

## Left by the hook (piece 4)

From its last judge (`judges/hook/second/` on `epic/check--judges`), none blocks:
- **One `next:` leads in a circle.** Add an ignore item for a finding that `citations.debt` already accepts: the hook refuses `E-DEBT-STALE`, `next: tessr fix`; followed, it refuses `E-CITE-UNKNOWN`, whose `next:` offers "land the item alone", where the user began. The same line offers "fix … at its line", which works, and so does dropping the item.
- The hook says one finding too many, in a commit that is refused anyway: an item accepts `E-CITE-SECTION`, and the commit adds a second item whose code cannot be ignored; the first finding is shown though its item stands.
- The editor: when a change to ignore.toml is read as a tightening, its `E-IGNORE-STALE` is no longer shown (3 of 507); and once a finding was published at a closed, unchanged file, against ADR-8.2.
- **Ten planted faults not seen by the few test files they were run on;** to be run on the whole piece before a test is written: a citation known by its code; an unbound entry known by its path; drafts among rebound files; the Desired state's debt files; an entry whose state changes not taken whole; a moved file compared at its new path alone; in the merge hook, citations behind `E-CITE-FROM`, and a base judged with history; a base that keeps its own lists; an unjudgeable base trusted.
- On the second join, `--changed --fetched` over a missing Ledger: see its entry under `## Ready` in EPIC.md.
- Older, the same on main: `E-CITE-IDENTITY` of a section moved then retitled offers `tessr fix confirm --plan`, which answers `E-CONFIRM-STATE`; its other clause, `renumber`, leads out.

## A finding cannot move from one list of accepted findings to the other

Found by the designer of the hook (`judges/hook/t3.py` on `epic/check--judges`), in the full check too: a finding accepted in `ignore.toml` cannot be moved to `citations.debt`, `history` or `exclude`, nor back. The new acceptance alone is refused as stale; with the old one removed in the same commit, the finding itself is refused. The stale finding's `next:` so leads to a second refusal. UGD-7.3.2 says "Keep a finding in one list" on `epic/check--hook-contract`. **Recommended:** a change to `.tessera/registries.toml`'s outcome lists and `.tessera/ignore.toml` alone is judged with its own lists. No contract yet.

## Finding 17 of the audits: a `{label}` between two identity fields

AC-339 refuses `"{PREFIX}.{label}.{n}"`; main's code accepts it, for headings and items. **Built, then taken out of piece 5a:** 1bcbfb92 on `epic/check--audits-build`, tests in 334a5ecc. Its judge ran a repository that dev6 accepts with `syntax = "{PREFIX}-{label}-{n}: "`: with that repair the move to schema 15 alone is refused for the syntax, the new syntax beside the bump is refused `E-CHECK-BUMP`, and before it the schema is refused: only dev6 gets out (`lock14.py`, `lock14b.py`, in `judges/ten-findings/` on `epic/check--judges`). **Left:** a rule for a landed configuration, then the repair again. Two ways the judge names: accept the syntax while a bump carries it unchanged, and refuse it as an ordinary repair afterwards; or bring the refusal with a schema of its own.

## Piece 5b: the commit that `setup declare` prints

**Contract, not reviewed:** `epic/check--declaration` 8ffb30a7, AC-draft-9c0c28-2, on `contract/ledger-trust-2` at 5349298e (bfe94e83 since), which lands first. The owner refused a change of RUL-109, RUL-13 and RUL-38: the printed commit leaves out each document the declaration does not number, names it, and says to adopt it once the declaration has landed. Not for dev7. **The line was never run from end to end.** Two tests contradict it: `test_ac299_with_history_a_declaration_commits_each_folder_holding_an_untracked_document`, and b9rubb's red `test_the_line_a_declaration_with_an_untracked_document_prints_runs_and_lands_the_document`. **Left:** a review, tests, the build, the pages that show the line (UG-2.1, UGD-2, EX-2 first).

## Piece 6: many registries

**Red tests:** `epic/check--many-tests` 7cdf61c4, criterion AC-draft-ca41c2-1; 28 of 44 fail on main's code; all 44 pass with patch d of `claude/tessr-check-performance-7n55pf` and the clone's shallow boundary in its key. **No build: it touches `grandfathered_entries`, which piece 2 rewrites, so it lands after piece 2.** The decisions and the builder's constraints are in EPIC.md, "Decisions". Still open: where documents cite entries, a first check reads R×V versions even with patch d; measure it at 200 registries. Five cases were never seen to fail: at 16 registries, the repeated `--changed` and the repeated commit; at 4, the three repeated requests with more versions.

## Piece 7: a tree that two readers judge differently

Not started. What exists: `tools/counterexample_search.py` on `kleio/search-main`, whose two exemptions of `E-IGNORE-STALE` go once piece 4 has landed; the generator of piece 2's judge. Trees already known to be judged two ways, none repaired by a finished piece:
- a full clone and a clone shallow at the horizon: an entry deleted before the horizon reads `unbound` in the one and `pending` in the other; one moved there with no record is `followed` in the one, and in the other its untouched file is refused `E-ENTRY-UNREGISTERED` until `tessr sync`. The same on main;
- an uncommitted `tessr relink` over an entry moved and rewritten in one landed commit: green, then `E-CITE-IDENTITY` once committed (red test in piece 3);
- `check --tree <commit>` for a commit older than the declared baseline ends in `E-ENGINE-INTERNAL`, "blame attributed a line…" (found by the tester of 5c; no red test).

## Piece 3b: exchanged names

Not this epic's to write: `contract/dated-places-2`. Its second review, with four blocking points at e5998882, is `REVIEW-names-change-hands.md` beside this file.

## Two defects seen while the hook was designed, neither repaired

- **One tree, two verdicts:** the full `check --tree staged` was seen to differ between a used index and a fresh one, on whether two entries are unbound. Seen with the hook's build (3bf29fd2); not tried on main. Script: `prototypes/hook-two-rules/dbg.py` on `epic/check--judges`; its repository is one of the generated ones.
- **`E-ENGINE-INTERNAL`** from `check --tree staged` in remote mode, where a landed registry never converged and a debt file cites a number above it. Main does the same: `prototypes/hook-two-rules/crash.py`.
