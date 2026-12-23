# The red tests of a schema upgrade

## 1. Where it stands

The contract of `contract/schema-upgrade` (5c101309) has its tests, on `claude/schema-upgrade-tests-fm1zir`. No product
file is changed. On the code as it stands, 98 of the 108 new cases are red and 10 are green controls. On a prototype
kept off the branch, all 108 pass, so none asks for the impossible.

**Three questions are yours before the build** (section 5). None blocks the tests: each is a case the contract leaves
open, and no test decides it.

**One more test turns red with this branch**, by its own rule:
`test_no_criterion_marked_not_built_has_a_test` refuses a criterion marked `Decided, not built` that a test states. It
turns green when the builder removes the two marks. I did not touch the criteria.

## 2. What is written

| File | Holds |
|---|---|
| `tests/citations/test_check_schema_upgrade.py` | AC-draft-3b2d9d-1, one section per clause |
| `tests/config/test_config_schema_newer.py` | AC-draft-3b2d9d-2, one section per clause |
| `tests/support/upgrade.py` | the criterion's repository at any schema and mode, its bump, its landing, the follower of `next:` lines |
| `tests/fixtures/schema_upgrade/` | what 0.1.0.dev6 left: two repositories in each mode as text streams, its hook, its list of findings, and `record.py`, which records them again (23 kB in all). Recorded a second time, it gave the same list of findings |

Every test runs in Remote mode and in Local mode, but three kinds: a fetch that brings a newer schema has no meaning
without a remote; the wrong-reader test and the release-tag tests run in one mode. The `# refs:` lines carry the draft ids.

**The user's path** is `test_a_repository_the_published_release_set_up_reaches_a_passing_check_by_its_next_lines`. It
follows each `next:` as printed, commits through the hook 0.1.0.dev6 installed, lands, then mints.

**Green controls**, each named `test_control_…`: the first step's `set schema = 15`; a section rewritten after a bump
that a baseline crosses (the only one of the six cases that passes today); an older file still raised; the list of
released schemas equal to the tags'; and the tag reader failing without tags.

**The six existing tests**, as section 5 of `git show 5f45e99c:REPORT.md` names them:

| Test | Why it changes | Today |
|---|---|---|
| `test_ac585_a_bump_that_also_changes_a_judged_path_is_refused_e_check_bump_before_c2` | a bump from a released schema may carry a document, so it starts from 13 | green |
| `test_ac585_a_read_point_of_another_schema_covers_nothing_the_citation_is_e_cite_history` | the history of a released schema is read, so it starts from 13 | green |
| `test_ac119_the_hook_adopts_nothing_during_a_bump` | from 14 the file is `E-ENTRY-UNREGISTERED`; from 13 it stays `E-CHECK-BUMP` | red at 14, green at 13 |
| `test_ac125_a_bump_the_identity_baseline_does_not_reach_is_e_check_bump` | the `next:` quotes the value and names the build that commits it | red |
| `test_ac125_with_the_bump_staged_on_no_identity_baseline_it_is_e_check_bump` | the same | red |
| `test_ac125_a_bump_that_changes_the_identity_baseline_is_e_check_bump` | the `next:` lands the bump first | red |

## 3. Verified

`base` is the contract's commit with these tests; `prototype` is `base` with a trial change, in scratch only.

**The two runs**

```
base        the two new files                     98 failed, 10 passed in 32.91s
base        the four files of the six tests       4 failed, 44 passed in 23.93s
prototype   both together                         156 passed in 69.46s
```

**The circle, from the user's-path test on `base`** (the same in both modes):

```
Stuck: the user goes in circles: E-CONFIG-SCHEMA asks again for 'set schema = 15'
$ tessr check  -> E-CONFIG-SCHEMA, next: set schema = 15
  schema = 15 written
$ tessr check  -> E-CHECK-BUMP, next: declare [identity] baseline = <commit> and land it alone, then stage the bump on it
  [identity] baseline = <commit>... written alone, as printed
$ tessr check  -> E-CONFIG-SYNTAX, next: fix the TOML syntax at that position
  the value quoted, which the line did not say
$ tessr check  -> E-CONFIG-SCHEMA, next: set schema = 15
```

**Each other red, by the reason it gives on `base`**

| Clause | What `base` answers |
|---|---|
| The sequence ends; a protected Default branch; a baseline already declared; the two landings; an Entry shortened in the bump | the hook refuses the bump: `E-CHECK-BUMP`, "is staged on a default branch that declares no identity baseline", or "is not reached from the identity baseline" |
| An Entry shortened in the next commit | `assert ['E-CHECK-BUMP'] == ['E-SHAPE-LINES']` |
| No meaning changes, five of the six cases; a bump that carried a document; a defective commit of the older schema | `E-CITE-HISTORY` at `README.md:3:5`, where the contract wants `E-CITE-IDENTITY`, or no finding there |
| The verdicts are those of the release; a wrong reader | `('E-CITE-HISTORY', 'README.md:3:25') != ('E-CITE-IDENTITY', 'README.md:3:25')` |
| An unregistered file; a confirmed rewriting | `E-CHECK-BUMP` in place of `E-ENTRY-UNREGISTERED`, and in place of a pass |
| The baseline lands apart; an unreleased schema | the `next:` is `declare [identity] baseline = <commit> and land it alone, then stage the bump on it`, not the contract's |
| No released schema is forgotten | `schemas a release carried that this build does not read in history: {14: (['v0.1.0.dev1', … 'v0.1.0.dev6'], [('E-CITE-HISTORY', 'README.md:3:5')])}` |
| A newer file; the Default branch's own file | the `next:` is `set schema = 15` for a file at 16 |
| A newer Default branch: `status`, `mint`, `adopt`, `sync`, `setup converge` | the `next:` is `the default branch is at schema 16 and this tool reads schema 15: land the schema bump alone, …` |
| The same: `check`, `brief`, `resolve`, `find` | `E-CHECK-BUMP` |
| The same: `system fetch`, and the fetch that brings the newer schema | `exit 0` |
| The number is never lowered | with a baseline, `exit 0` and no finding; without one, `E-CHECK-BUMP` |

**The release's list.** 0.1.0.dev6, from the package index, printed at the commit before the bump, in both modes:
`E-CITE-IDENTITY` at `README.md:3:25` and `7:10`, `E-CITE-SECTION` at `8:23`, `E-CITE-STALE` at `5:26` and `6:32`,
`E-CITE-UNKNOWN` at `9:16`. The seventh target, whose body alone was edited, gives none.

**A wrong reader changes it.** In the suite, the recorded history is judged again with one key of its older
configurations altered, a storage path or a label rule, and the list must differ. On the prototype, I also broke the
code itself. Every wrong version is caught:

| The prototype made wrong | Tests that turn red |
|---|---|
| The reader changes the storage path | 6, among them the release's list in both modes |
| The reader changes the label rule | 19, the same list among them |
| No reader | 31 |
| A schema no release carried gets a reader | 8 |
| A bump may carry a new baseline | 12 |
| The baseline's value printed bare | 8 |
| A tree below a newer Default branch judged as a repair | 16 |
| A newer file told `set schema` | 6 |
| A newer Default branch taken for a bump in flight | 3 |

These figures predate the last test added, the one on a defective commit. The bare value's run printed 10: the other two
were a first draft of that test, which expected the wrong thing.

**A clone without tags fails.** In `git clone --no-tags`, `git tag | wc -l` gives 0, and:

```
AssertionError: … holds no tag v0.1.0.dev1, … v0.1.0.dev6: the schemas the releases carried cannot be read; fetch them: git fetch --tags origin
3 failed, 66 deselected in 18.84s
```

A clone that lacks a single one of the six tags fails too.

**The path played live**, once per build, in Remote mode, in a clone 0.1.0.dev6 had set up and still held its per-clone
files: `base` refuses the bump's commit (exit 1). With the prototype, `set schema = 15`, then `✓ 0 findings`, the commit
passes, `tessr check --tree default` gives `✓ 0 findings`, and `tessr mint` grants SPEC-2.

**The prototype**, 36 lines added and 14 removed in `config.py` and `check.py`. It reads history of schema 14
with the number alone changed, and nothing else reads that schema. It stops asking a released schema for a baseline, but still refuses a bump
that changes one. It treats a newer Default branch as neither a bump nor something to repair.

**The rest of the suite on the prototype.** I ran the 77 test files that touch bumps, baselines, schemas or history, the
four that the earlier report could not run included: `4 failed, 1357 passed, 2 skipped, 2 xfailed, 7 errors`. Among
them, no seventh existing test needs the new contract. The failures:

- `test_dogfood.py`, 1 failed and 7 errors: "the validation of the draft: exit 1". The two I ran again on the contract's
  own commit, without my tests or the prototype, fail with the same message. I did not look for the cause.
- `test_criteria_coverage.py`: the marks of section 1.
- `test_engine_package_changed.py`: `No module named pip`, on this machine alone.
- `test_check_reads.py::test_configuration_validations_do_not_grow_with_the_introducing_commits`: green on `base`. By my
  reading, its shim replaces `declared_registries` with a function of three arguments, and the prototype passes a
  fourth. A builder who changes that signature meets the same failure.

The whole suite was stopped after 459 tests, too slow for this machine. It also failed AC-245's flood test, whose limit
is 2 s and which answered in 2.05 s under load, and it caught two unbounded waits in my recorder, since fixed.

**Checks on this branch.** `ruff check src tests tools ci`: `All checks passed!`. `tessr check --tree HEAD`, in a
throwaway clone with a local remote: 50 findings, all `E-CITE-PROVISIONAL`, the two draft ids. The layout, locality and
coverage tests: 80 passed, 3 failed: the marks of section 1, and two that build a wheel and stop at `No module named pip`,
which this machine's environment lacks.

## 4. Inferred, not tried

- The tag test should run in CI: the job that runs the suite checks out with `fetch-depth: 0`, which brings the tags. A
  contributor's fork without tags gets the failure above, as you asked.
- When schema 16 comes, `RELEASED` in `tests/support/upgrade.py` must gain 15 if a release carried it. A control
  fails until it does, and most clauses then run from 15 too. The recorded histories and the Entry over its cap stay at
  14.
- The follower knows two forms of `next:`, `set schema = <n>` and today's `declare … baseline`. A third form fails with
  `no step for …`, so a new wording on that path must be added there.

## 5. Questions on the contract

1. **A tree older than the tool, on a Default branch newer than it.** The tree is at 14, the tool reads 15, the Default
   branch is at 16. AC-draft-3b2d9d-2 states an older tree only with the Default branch there too or at the tool's
   schema. Should the user read `set schema = 15`, `upgrade tessr`, or both? The prototype prints both.
2. **A bump committed on the Default branch but not pushed, in Remote mode, then a baseline staged.** The contract gives
   `commit the schema bump alone and push it to origin main, …`. The rule every other split follows prints `land the
   schema bump, already committed: git push origin main; …` once the bump is committed. Which of the two?
3. **The commit hook on a one-line bump over an Entry the new schema refuses.** The contract states only that `tessr
   check --tree HEAD` gives `E-SHAPE-LINES`. The hook passes that commit on the prototype. Should it refuse? The test
   makes that commit with `--no-verify`, so it decides nothing.

One observation, not a question on a clause: while a bump waits to land, `tessr status` and `tessr mint` still offer to
"run this command with a tool of schema 14 until the bump lands". The first criterion says no other build runs, and only
the second forbids that phrase, for a newer Default branch.

## 6. Not covered

- **The clause "it fails on the build before it"**, in both criteria, has no test: once built, nothing in the suite holds
  that build. The runs above are its evidence.
- **The guides** of `contract/schema-upgrade-guides`: I read them against the tests and wrote none.
- **The text of `E-CHECK-BUMP` in `errors.py`**, which still speaks of an identity baseline, and the message beside the
  new `next:` lines: the contract gives no words for them.
- **The rest of the suite** beyond those 77 files and 459 tests, on the prototype.
- **Windows and macOS**, foreign scopes at another schema, large histories, a pull request merged by squash, and the
  `slow` half of the suite.
