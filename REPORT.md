# The commit hook and `tessr check` give one verdict

2026-12-23, on `main` at `eac7a81f`. Documents only: no product file changes on this branch.

**This branch must land with the build, not before it.** The guide and AC-74 now describe the rule, and the current
build does not follow it yet.

## 1. The rule in three sentences

1. The hook refuses every finding of the full check located in a file the commit changes, and every one located
elsewhere
   that the check of `HEAD` does not already give with the same code, location and message.
2. A commit that touches a file under `.tessera/`, or that ends a branch's list-only or outcome-only change, is judged
by
   the full check.
3. Any other commit is judged from what it touches: the entries' state over the whole tree, which the hook already
   computes, then the Citations and links of the changed files, and those of each Entry, Draft or name the commit
  changes.

`HEAD` is judged only when a finding is located outside the changed files, and only at the paths of those findings.

## 2. For the owner to decide

Two findings of the class are settled the other way by another record, and one reading of the decision is open. I left
those records alone.

| | Question | What I wrote | What the other choice needs |
|---|---|---|---|
| Q1 | A commit fixes an ignored finding and leaves its item: the full check refuses `E-IGNORE-STALE`, the hook passes. ADR-11.2 says "never under `--changed`", and AC-122 tests it | Kept as a named exception in ADR-8.2 and AC-74 | The sentences of section 6. Cheap: the item names a file the commit changes, which is judged whole |
| Q2 | A commit adds the file or the section a debt file was missing: the full check refuses `E-DEBT-STALE`, the hook passes. AC-392 states that pass in so many words | Kept as a named exception | The sentences of section 6. The debt files that cite or link what the commit changes are judged whole |
| Q3 | A commit edits a file that already held a finding. Read to the letter, "a finding that was there before stays out" would let it pass | Still refused, as today: AC-294 tests it, and ADR-8.2 judges a changed file whole | One sentence of ADR-8.2 and of UGD-7.3.2, and `HEAD` judged at each refusal |

I recommend lifting both exceptions, Q1 and Q2: each leaves a commit that passes the hook and fails in CI, which is the
defect the decision is about. I recommend keeping Q3 as written.

One more exception is not a choice. When a commit changes where a Registry's files are, a file it does not touch can
become a candidate with no number. `tessr adopt` refuses that file until the commit has landed, so the hook must let the
commit through. ADR-8.2 already said "the change lands with it as it stands", and AC-345 tests it. The full check still
refuses that tree, in CI too, as it does today.

No ruling has to change: none of those that name the hook or the ignore list sets the scope of `--changed`.

## 3. What each finding of the full check depends on

"Elsewhere" means: a commit can cause the finding in a file it does not touch.

| Finding | Depends on | Elsewhere | Judged by |
|---|---|---|---|
| `E-CONFIG-*`, `E-CHECK-*` of the configuration | the configuration, the Default branch's | no: located in it | rule 2 |
| `E-ENTRY-UNBOUND`, `E-RESOLVE-SHALLOW` | Ledger row, tree paths, history, `relink` lines, storage | **yes**: at the recorded path (D1, D2, D5) | C2 over the whole tree, then `HEAD` |
| `E-ENTRY-UNREGISTERED` | Ledger, tree paths, storage, `adopt` and `relink` lines | yes, by `.tessera/` (D2) | rule 2, but for a storage change (section 2) |
| `E-ENTRY-NAME`, `E-FORM-NAME`, `E-FORM-LABEL`, `E-FORM-ROWS`, `E-FORM-ANCHOR` | the file, its name, the form | only by the configuration | rule 2 |
| `E-FORM-PORTABLE` | every path of the storage folder | **yes**: at the colliding Entry (D6) | C2, then `HEAD` |
| `E-NAME-DUPLICATE` | every declaring file, registry names | **yes**: at the later file (**case 7**) | C2, then `HEAD` |
| `E-NAME-UNBOUND`, `-UNREGISTERED`, `-RELEASED`, `-SHAPE` | the declaring row, the Ledger | by the configuration | C2; rule 2 |
| `E-SHAPE-*` but the count | the Entry, its shape, its grant day | only by the configuration | the changed entries; rule 2 |
| `E-SHAPE-COUNT` | the Registry's set of entries | yes, already covered | its own scope, unchanged |
| `E-CITE-*` of an Entry | the citing line, the cited node, Ledger, history, `confirm` and `section` lines, prefixes, lists | **yes** (D2 second form, D4) | changed files, changed nodes; rule 2 |
| `E-CITE-PROVISIONAL`, `E-CITE-SECTION` of a Draft | the Draft's file | **yes**: at the citing file (**case 8**) | the Draft's nodes, not read today |
| `E-CITE-*` of a name | the declaring row, the Ledger | yes, already covered | the changed declaring rows |
| `E-CITE-SCOPE` | `[scopes]`, the fetched scope | by the configuration | rule 2 |
| `E-LINK-TARGET`, `E-LINK-ANCHOR` | the link, the target, `check_links` | yes, already covered but for the key | the changed targets; rule 2 |
| any finding an item or a debt entry accepts | the two ignore lists, the outcome lists, **what else the branch changes** | **yes** (D3, **case 9**) | rule 2 |
| `E-MOVES-*` | the Moves file, the tree, the Ledger | yes: a file a line names is removed | kept today even when old (below); then `HEAD` |
| `E-IGNORE-UNUSED`, `E-IGNORE-REASON`, `E-CHECK-CONFLICT` | the file; the prefixes and names for the first | by the configuration | the changed files; rule 2 |
| `E-IGNORE-STALE` | the item, the findings of the file it names | **yes** | Q1 |
| `E-DEBT-STALE` | the entry, the findings of the file it names | **yes** | Q2 |

### The new cases

In each, `HEAD` passes the full check, one change is staged, `check --tree staged` exits 1 and `--changed` exits 0.

| | Steps | What the full check alone reports |
|---|---|---|
| 7 | two declaring files; add to the first a row declaring a name the second declares | `E-NAME-DUPLICATE` at the second file |
| 8 | on a branch, commit a Draft and a file that cites it; then delete the Draft, or the cited section | `E-CITE-PROVISIONAL`, or `E-CITE-SECTION`, at the citing file |
| 9 | on a branch, commit an ignore item alone, or a debt entry alone; then add any other file | `E-CITE-UNKNOWN`, no longer accepted, in the file nobody touched |

Case 8 matters most here, since every branch of this repository drafts.

**The opposite defect exists too.** Three kinds of finding that were there before are refused today:

- a defect of the Moves file already in `HEAD` refuses every commit, whatever it changes;
- so does each finding of a tightening or a form change the branch already committed;
- a commit that tightens a shape is refused for unrelated older findings.

## 4. What it costs

Verified with `check --tree staged --changed` on a clone of this repository, warm, 4 cores, median of 3 runs.
"Prototype"
is the rule built in a throwaway copy, which is not on this branch.

| Commit | `main` | Prototype |
|---|---|---|
| a paragraph in ADR-11 | 0.79 s | 0.80 s |
| a criterion | 0.87 s | 0.98 s |
| a new document | 0.81 s | 0.75 s |
| an Entry file deleted, refused | 0.60 s | 0.69 s |
| a colliding file added | 0.71 s, passes | 1.18 s, refused; `HEAD` judged |
| a line added to the Moves file | 0.64 s | 3.87 s, the full check |
| a prefix changed | 0.64 s, passes | 3.99 s, refused; `HEAD` judged |

- The full check takes 3.6 s to 3.8 s on the same clone.
- The first check under a new prefix took 20 s, since every document is read again under it.
- 17 of the 869 commits of the history that are no merge touch `.tessera/`, 2 %:
  `git rev-list --no-merges HEAD -- .tessera | wc -l`.
- A branch gets cheaper after it commits a tightening or a form change: its later commits no longer pay for the full
  check.

## 5. What a builder must change

Lines are those of `src/tessr/citations/check.py` at `eac7a81f`.

| Line | Change |
|---|---|
| 4770 | Replace the list of kinds (form change, tightening, `candidates`) by two tests: a changed path starts with `.tessera/`, or the base's judging configuration or applying ignore items differ from the Judged tree's. Keep the repair of a refused Default branch |
| 4843, 4945 | `in_scope` no longer drops a C1 to C3 finding: set aside those outside the changed paths |
| 4999 | `moves_errors` is added after the filter: set aside its findings too when the Moves file is unchanged |
| 4971 | `changed_nodes` (4653) reads granted entries alone. Add the nodes of each Draft that differs between the base and the tree, from `draft_facts` (3845) on both |
| after 5039 | If anything is set aside, or any kept finding is outside the changed paths, judge the base at those paths alone (`run`'s `only`, as `_debt_judgement`, 5117, does), and drop what it also refuses: same code, location and message |
| 2594 | Never drop what `withheld_states` keeps: that `E-RESOLVE-SHALLOW` stands for the verdict of a Citation the commit wrote |
| 4120 | `branch_of` answers for the staged tree alone. The base needs the same branch, or its allowed drafts read as refused and hide case 8 |

Five traps, each met while building the prototype:

- **Read the base as a commit, never as an index.** `_tracks` and `_index_step` (`src/tessr/registries/entries.py:494`,
  `:132`) run `git diff-index --cached`, so an index tree made from `HEAD` still sees the staged change, and D1 passes.
- **Code and location are not enough.** Two missing fields of one Entry share both.
- **Do not judge the base with `--changed`.** It is then compared with its own parent, and a merge there cost 7 s to 25
  s.
- **Leave out the files a storage change brings in before `in_flight_nexts` runs**, or the `next:` of the other findings
  tells the reader to adopt them. `flown` names them.
- **`only` leaves out both staleness findings.** When the full check runs, an old `E-DEBT-STALE` or `E-IGNORE-STALE` of
  an
  unchanged file must still be found in the base, or it is refused as new.

The editor's diagnostics keep their scope (ADR-25.2.6.1): the full check must not run at each keystroke because
`.tessera/` holds an uncommitted change. The prototype covers the staged tree only, so `--tree worktree --changed` and
`--propose` are still to build.

## 6. Records that need a sentence, and that I did not touch

**AC-294**, whose test `test_ac294_a_tightening_read_from_the_tree_is_judged_by_the_full_check` fails in its three cases
under the rule: its `HEAD` already holds findings, and it expects them back.

- Old: "with the shape findings of every Entry of `adr` that lacks the field, byte for byte the full check's"
- New: "with the shape findings of every Entry of `adr` that lacks the field, byte for byte the full check's, and no
  finding `HEAD` already held outside the configuration"
- Old: "each with the full check's findings"
- New: "each with the full check's findings that `HEAD` does not already hold"

**ADR-23**, "Per commit (the hook, `--changed`)":

- Old: "`--changed` keeps exactly the full check's errors located in the changed files or citing a node whose bytes
  changed (UG-7.5)."
- New: "`--changed` keeps exactly the full check's errors the change causes (ADR-8.2)."

**If Q1 is lifted**, ADR-11.2:

- Old: "on a full check (never under `--changed`, which cannot know an entry matches nothing)"
- New: "on a full check, and under `--changed` for an entry that names a file the change touches, which is judged whole"

AC-122's "`check --changed` reports no staleness" becomes "`check --tree <rev> --changed` reports it too". ADR-11.4,
ADR-11.5
and UGD-7.3.7.6 say the same as ADR-11.2 and follow it.

**If Q2 is lifted**, AC-392:

- Old: "a commit that adds `target.md` alone passes the hook, and the full check of that tree reports `E-DEBT-STALE` for
  `b.md`, located at the configuration, which `--changed` does not report since neither the configuration nor `b.md`
  changed"
- New: "a commit that adds `target.md` alone is refused by the hook with the full check's `E-DEBT-STALE` for `b.md`"

In ADR-8.2, "or the file the entry names" gains ", or anything that file cites or links to".

## 7. Tests that are missing

The nine red test cases of `kleio/search-main` cover D1 to D6. **They cannot pass as written**: `check_only_errors`
(`tests/support/world.py:973`) fails any run that exits other than 0 with an empty error stream, and the hook prints its
refusal on standard output (AC-75). The harness needs an exemption for `system pre-commit`, or the tests need `git
commit`.

To add, each from a clean `HEAD` unless stated:

1. Case 7, a name declared twice across two files.
2. Case 8, both forms: the Draft deleted, its cited section deleted.
3. Case 9, both forms: after an ignore item alone, after a debt entry alone.
4. D1's second form: a file moved in an earlier commit, moved again and rewritten.
5. A file a `relink` line names is removed: `E-ENTRY-UNBOUND` beside `E-MOVES-LINE`.
6. An old finding elsewhere stays out: of an ordinary commit, of a configuration change, of a tightening on the
   same Entry and line, and for an old Moves file defect.
7. An ordinary commit on a branch that already committed a tightening is not judged by the full check.
8. The cost: a passing ordinary commit never judges its base, counted through the calls.
9. The two exceptions, or their opposite, as Q1 and Q2 are decided.
10. A storage change over files `HEAD` already holds passes when nothing else is wrong. AC-345 covers it only
    beside a new document.

## 8. Verified, inferred, not covered

**Verified**, in throwaway clones with a local bare remote:

On the unmodified source of `main`:

- `python3 -m pytest tests/citations/test_check_changed_elsewhere.py`: `9 failed`, so D1 to D6 reproduce.
- Cases 7, 8 and 9, by probe tests that run both checks after each step: exit 1 for the full check, 0 for `--changed`.
- `python3 tools/counterexample_search.py same-verdict --seed 903 --cases 25 --configuration --statements`: `11 cases,
  […] 125 comparisons […], 3 signatures in 5 cases`, all with `--tree staged`. This is the control of the runs below.

On the prototype in its final state, storage exception included:

- The same red tests, with the harness exemption of section 7: `9 passed`.
- `test_check.py`, in three parts: `23 passed, 2 xfailed`, `20 passed`, `22 passed`.
- `test_move_redeclare.py` `50 passed`, `test_move.py` `50 passed`, `test_cli_declare.py` `68 passed`,
  `test_adoption.py` `12 passed`.
- `test_check_changed_scope.py`: `3 failed, 10 passed`. The three are the AC-294 cases of section 6.
- `same-verdict --seed 905 --configuration --statements --minutes 2`: `18 cases, […] 254 comparisons […], 3 signatures
  in
  4 cases`. The three printed signatures are all with `--tree worktree`, which the prototype does not implement: a
  prefix
  change, an unbound Entry and a duplicate name, each with a change to `.tessera/registries.toml`.

On the prototype just before the storage exception, and not run again after it:

- `same-verdict`, seed 903: 25 cases, 389 comparisons, nothing found. Seed 904: 22 cases, 389 comparisons, nothing
  found.
- Fifteen more test files, all passing: `test_check_debt_stale`, `test_check_debt_growth`, `test_check_debt`,
  `test_check_shapes`, `test_check_untracked`, `test_check_propose`, `test_check_reads`, `test_check_conflict`,
  `test_check_fix_plan`, `test_ignore`, `test_directives`, `test_links`, `test_names_registries`, `test_names_release`,
  `test_names_retire`.

The documents of this branch, in a throwaway clone:

- `tessr check --tree HEAD`, run from source: 0 findings.
- `test_criteria_coverage.py`: `47 passed`.
- `test_layout.py` `35 passed`, and the replay of UG-7 and UGD-7 `7 passed`, both before the last paragraph of
  UGD-7.3.2.

The costs of section 4, by a timing script that is not on this branch.

**Inferred**, from reading the code and not run:

- The rows of section 3 marked "by the configuration" and "already covered", but for these, which ran: a cited section
  removed, a linked folder emptied, a history pattern removed, a retired name's row removed, a prefix and a declaration.
- The cost of Q1 and Q2, and that the editor would run the full check at each keystroke without its exception.

**Not covered:**

- `--tree worktree --changed`, `--tree <rev> --changed` and `--propose` under the rule: the prototype does not implement
  them, and the generator still finds differences on the first.
- Merges: with `MERGE_HEAD` present, whether a verdict on an old line moves elsewhere. The merge hook was not run.
- Foreign scopes, submodules, shallow clones, macOS and Windows.
- The whole suite on the prototype: only the files listed above ran.
- The timings of section 4 predate the storage exception, which reads nothing new.
