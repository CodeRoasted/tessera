# The tests of a move to the next configuration schema

## 1. Where it stands

The two sets of tests are on one branch, `claude/schema-upgrade-tests-consolidate-tf5or9`, with
`contract/schema-upgrade` at `ac6377fb` merged in. They follow the contract's answers, and no file under `src/` is
changed.

- **On the code as it stands:** 140 tests fail and 28 pass. The 28 are the green controls.
- **On a throwaway prototype:** all 168 pass, so none asks for the impossible.
- **Planted faults:** 72 were planted in the prototype, and a test catches each one.

**One other test of the suite is red, by its own rule.** `test_no_criterion_marked_not_built_has_a_test` refuses a
criterion marked `Decided, not built` that a test states. The builder removes the three marks with the build.

I did not merge the guides (`dc5520fe`): they describe what is not built yet. I read them against the tests and found
no contradiction.

## 2. What changed

| Asked | Where it is |
|---|---|
| The `next:` of a newer Scope, and the path upgrade, `check`, `set schema`, `check` | `test_scopes_schema.py`: `UPGRADE`, and the two tests that share `bumped_by_its_next_lines` |
| The `next:` on the line below, for `sync` too | `fetch_says`, which reads both commands |
| `unread.next` in both `--json` answers | `unread_json` |
| The failed fetch, with `resolve` and `brief`, over both stores | `test_a_record_older_than_the_upgrade_…`, six cases, each command first in its own clone |
| An older tree under a newer Default branch: `check`, `--tree staged`, the hook | `test_config_schema_newer.py`, last section |
| A baseline staged on an unpushed bump | `test_a_baseline_staged_on_a_bump_committed_and_not_pushed_asks_for_the_push`, its `next:` then followed |
| "No released schema is forgotten" fails with no release tag | it did already; its control now takes a small repository in place of a clone of this one |
| A baseline whose own tree `check` cannot judge | `test_control_a_baseline_whose_own_tree_…`: a released schema, an unreleased one, a file that does not parse |
| The one-line bump keeps `--no-verify` | unchanged |

**Shared between the two sets**

- `tests/support/upgrade.py` holds the schemas N, T, K and U, the change of the `schema` line, the commit with no hook,
  and the reading of findings. `scopesrecorded.py` takes them from there.
- One directory, `tests/fixtures/schema_upgrade/`, and one recorder, `record.py`, replace two of each.

**The harness changed in one place.** `tests/support/world.py` refused `notice[scope]` from `resolve` and `brief`. The
contract now asks for it, so the harness lets those two commands print it on standard output.

**Where your message and the contract differ:** nowhere that I found. One test is stricter than the contract, which
fails only when it finds no release tag: this one fails when any of the six first tags is missing. This session's own
clone held three of the six, and would have passed on too few.

## 3. Verified

### The runs

The three files are `tests/citations/test_check_schema_upgrade.py`, `tests/config/test_config_schema_newer.py` and
`tests/citations/test_scopes_schema.py`, run with `python3 -m pytest -n 4 -q -p no:cacheprovider <the three files>`:

```
this branch    140 failed, 28 passed in 64.91s
prototype      168 passed in 73.03s
```

### The time

On 4 cores, on the prototype, where each test runs to its end:

| | |
|---|---|
| The three files, 4 workers | 73 s |
| The sum of their tests | 285 s |
| `test_check_schema_upgrade.py`, 77 tests | 142 s |
| `test_scopes_schema.py`, 44 tests | 88 s |
| `test_config_schema_newer.py`, 47 tests | 55 s |
| The slowest test | 4.1 s, the path through a copy of the build that reads K |

- **The slowest before** was the control of a clone without tags, 5.2 s, which cloned this repository. It now builds a
  repository of one commit.
- **The upgrade repositories** are built once per session and copied. With the scope tests asking `check` once less,
  the same 166 tests went from 76 s to 68 s.

### The recorder

`record.py`, run again with `tessr==0.1.0.dev6` from the package index, gives the same `main` commit for each of the
four streams, the same `verdicts.json` and the same hook. I kept those files. The scopes archive is recorded anew: its
findings, verdicts and kept-out schemas equal those of the former one.

### The prototype

It adds 135 lines and removes 25, in `config.py`, `check.py`, `scopes.py`, `service.py` and `cli.py`. It is on no
branch. What it does:

- reads a configuration of schema 14 as one of 15, the number alone changed, in history and at a foreign tip;
- asks no baseline of a bump from a released schema, and refuses one that changes the baseline from any schema;
- treats a Default branch newer than the build as neither a bump nor a repair, and gives its refusal alone over an older
  tree;
- counts a foreign tip that it cannot read as none, and writes its `next:` by whether it is newer or older;
- ignores a record of a schema it now reads, takes it as a reason to fetch, and answers at the held tip when that fails.

### The faults

Each was planted alone. The number of failing cases is over the files that the clause concerns, and the test named is
one that few of the other faults turn red. I read one failure or more of each: every fault is caught by a wrong answer, and none only by a
crash of the build. `1.4` is the fourth clause of AC-draft-3b2d9d-1; `2.` is AC-draft-3b2d9d-2, `3.` is AC-draft-6e5bb0-1.

| Clause | Fault | Cases | A test that catches it (`test_…`) |
|---|---|---|---|
| 1.1 | sequence: no reader in history | 34 | `a_defect_the_released_schema_refused_too_leaves_that_commit_alone_unreadable` |
| 1.1 | sequence: a released bump still needs a baseline | 21 | `a_bump_passes_whatever_was_edited_since_the_identity_baseline` |
| 1.1 | sequence: the next: names a baseline after the schema | 12 | `control_the_older_file_gives_one_finding_whose_next_sets_the_schema` |
| 1.2 | protected branch: a merged bump is refused | 2 | `a_bump_on_a_branch_merges_with_a_default_branch_that_gained_an_edit` |
| 1.3 | declared baseline: a bump it does not reach is refused | 2 | `a_bump_passes_whatever_was_edited_since_the_identity_baseline` |
| 1.4 | silence: a rewriting before the bump is hidden | 9 | `each_schema_a_release_tag_carried_is_the_tools_own_or_one_it_reads_in_history` |
| 1.4 | silence: a rewriting in the bump is hidden | 4 | `a_cited_section_rewritten_before_in_or_after_the_bump_is_found` |
| 1.4 | silence: a rewriting after the bump is hidden | 6 | `control_a_cited_section_rewritten_after_the_bump_is_found_with_a_baseline` |
| 1.4 | silence: hidden only with a baseline | 8 | `control_a_cited_section_rewritten_after_the_bump_is_found_with_a_baseline` |
| 1.4 | silence: hidden only without a baseline | 11 | `each_schema_a_release_tag_carried_is_the_tools_own_or_one_it_reads_in_history` |
| 1.5 | bump with a document: a Citation the older baseline covers passes unread | 6 | `a_bump_that_carried_a_document_hides_no_later_rewrite` |
| 1.5 | bump with a document: a commit of N that declares a baseline is not read | 6 | `a_bump_that_carried_a_document_hides_no_later_rewrite` |
| 1.6 | verdicts: the reader drops the storage path | 6 | `a_bump_that_rewrites_a_cited_section_passes_with_the_line_that_confirms_it` |
| 1.6 | verdicts: the reader changes the label rule | 19 | `each_schema_a_release_tag_carried_is_the_tools_own_or_one_it_reads_in_history` |
| 1.7 | repair: a bump that also changes a document is refused | 8 | `an_entry_the_new_schema_refuses_is_shortened_in_the_bumps_own_commit` |
| 1.7 | repair: a bump hides the entry the new schema refuses | 2 | `an_entry_the_new_schema_refuses_is_shortened_in_the_next_commit_of_the_branch` |
| 1.8 | other files: an unregistered file passes beside a bump | 2 | `an_unregistered_file_beside_the_bump_is_refused_as_such_and_never_adopted` |
| 1.8 | other files: a moves line beside a bump is refused | 2 | `a_bump_that_rewrites_a_cited_section_passes_with_the_line_that_confirms_it` |
| 1.8 | other files: the hook grants the file a number during a bump | 2 | `an_unregistered_file_beside_the_bump_is_refused_as_such_and_never_adopted` |
| 1.9 | baseline apart: a released bump may change it | 14 | `a_bump_that_changes_the_identity_baseline_names_the_two_landings` |
| 1.9 | baseline apart: a removal alone is let through | 5 | `a_bump_that_changes_the_identity_baseline_names_the_two_landings` |
| 1.9 | baseline apart: the next: asks for a commit at N | 14 | `a_bump_that_changes_the_identity_baseline_names_the_two_landings` |
| 1.9 | baseline apart: Local mode prints the line of Remote | 4 | `a_bump_from_an_unreleased_schema_a_baseline_reaches_lands_before_the_change_to_it` |
| 1.9 | baseline apart: an unpushed bump asked for again | 2 | `a_baseline_staged_on_a_bump_committed_and_not_pushed_asks_for_the_push` |
| 1.9 | baseline apart: another branch told to commit on main | 8 | `a_bump_from_an_unreleased_schema_a_baseline_reaches_lands_before_the_change_to_it` |
| 1.9 | baseline apart: a baseline at a commit of N accepted | 8 | `control_a_baseline_whose_own_tree_check_cannot_judge_is_refused` |
| 1.10 | unreleased: a reader for 13 | 14 | `control_an_older_schema_no_release_carried_is_judged_by_no_reader` |
| 1.10 | unreleased: the value printed bare | 8 | `a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one` |
| 1.10 | unreleased: the build not named | 8 | `a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one` |
| 1.10 | unreleased: a bump on a baseline that reaches it refused | 8 | `a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one` |
| 1.10 | unreleased: reached and changed, told to go back to U | 4 | `a_bump_from_an_unreleased_schema_a_baseline_reaches_lands_before_the_change_to_it` |
| 1.10 | unreleased: unreached and changed, told to land the bump | 4 | `a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one` |
| 1.10 | unreleased: a baseline that does not reach is enough | 2 | `a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one` |
| 2.1 | newer file: told set schema | 6 | `a_command_that_judges_the_newer_default_branchs_own_file_is_refused_at_that_file` |
| 2.1 | newer file: a second finding for the Default branch | 5 | `a_newer_file_asks_for_a_newer_tessr_at_the_tree_alone` |
| 2.2 | newer default: told to land a bump | 35 | `a_fetch_that_brings_the_newer_schema_moves_the_default_branch_then_refuses` |
| 2.2 | newer default: system fetch reads the tree | 3 | `a_fetch_that_brings_the_newer_schema_moves_the_default_branch_then_refuses` |
| 2.2 | newer default: a refused command writes a tracked file | 24 | `a_command_that_judges_the_newer_default_branchs_own_file_is_refused_at_that_file` |
| 2.2 | newer default: a refused command writes a ref | 4 | `a_command_that_reads_a_newer_default_branch_is_refused_and_writes_nothing` |
| 2.3 | fetch: refuses before it fetches | 1 | `a_fetch_over_a_default_branch_already_newer_still_brings_what_landed_since` |
| 2.4 | never lowered: judged as a bump | 19 | `a_fetch_that_brings_the_newer_schema_moves_the_default_branch_then_refuses` |
| 2.4 | never lowered: judged as a repair | 16 | `a_tree_below_the_default_branchs_schema_is_refused_in_every_tree_and_by_the_hook` |
| 2.4 | never lowered: a commit alone is let through | 8 | `a_tree_below_the_default_branchs_schema_is_refused_in_every_tree_and_by_the_hook` |
| 2.4 | never lowered: the staged tree alone is let through | 8 | `a_tree_below_the_default_branchs_schema_is_refused_in_every_tree_and_by_the_hook` |
| 2.5 | older file: told to upgrade tessr | 13 | `control_the_older_file_gives_one_finding_whose_next_sets_the_schema` |
| 2.6 | older under newer: both instructions | 5 | `a_command_that_reads_a_newer_default_branch_is_refused_whatever_schema_the_tree_states` |
| 2.6 | older under newer: set schema alone | 5 | `a_command_that_reads_a_newer_default_branch_is_refused_whatever_schema_the_tree_states` |
| 2.6 | older under newer: the staged tree keeps both | 4 | `an_older_file_under_a_newer_default_branch_is_told_to_upgrade_alone` |
| 2.6 | older under newer: setup validate --worktree reads the default | 6 | `a_newer_file_asks_for_a_newer_tessr_at_the_tree_alone` |
| 3.1 | citing first: no reader at a foreign tip | 21 | `a_foreign_configuration_of_a_released_schema_holds_its_defects_as_one_of_this_schema` |
| 3.1 | citing first: a notice on verified Citations | 4 | `the_citing_repository_upgrades_first_and_check_gives_the_finding_of_the_release` |
| 3.2 | reads: the fetch keeps a tip of N out | 14 | `system_fetch_fetches_a_tip_of_a_released_schema` |
| 3.3 | scope first: the notice says fetch | 8 | `the_next_of_a_newer_scope_is_followed_to_the_verdict` |
| 3.3 | scope first: the line of the fetch has no next: | 6 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.3 | scope first: the next: at the end of the fetch's line | 6 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.3 | scope first: tessr sync alone has no next: | 6 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.3 | scope first: resolve and brief say fetch | 4 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.3 | scope first: check --json without next | 9 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.3 | scope first: system fetch --json without next | 8 | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` |
| 3.4 | next to a verdict: a stale record blocks the fetch of an empty store | 11 | `an_upgraded_build_names_the_project_s_own_bump_then_fetches_the_scope_itself` |
| 3.5 | readable tip: the line of the fetch does not say it is kept | 2 | `the_scope_upgrades_first_and_a_clone_that_holds_a_readable_tip_judges_there` |
| 3.5 | readable tip: Citations left unverified | 2 | `the_scope_upgrades_first_and_a_clone_that_holds_a_readable_tip_judges_there` |
| 3.6 | upgrade enough: check does not fetch for a stale record | 1 | `no_record_written_before_an_upgrade_outlives_its_first_check` |
| 3.6 | upgrade enough: resolve and brief do not fetch for it | 4 | `control_no_record_written_before_an_upgrade_outlives_its_first_read` |
| 3.6 | upgrade enough: the record outlives the fetch | 9 | `control_no_record_written_before_an_upgrade_outlives_its_first_read` |
| 3.7 | failed fetch: the stale record is told | 6 | `a_record_older_than_the_upgrade_is_not_told_when_the_fetch_fails` |
| 3.7 | failed fetch: resolve and brief are refused over a readable tip | 2 | `a_record_older_than_the_upgrade_is_not_told_when_the_fetch_fails` |
| 3.7 | failed fetch: resolve and brief say nothing | 2 | `a_record_older_than_the_upgrade_is_not_told_when_the_fetch_fails` |
| 3.7 | failed fetch: the empty store's refusal says upgrade | 3 | `the_reads_answer_at_the_tip_of_a_released_schema` |
| 3.8 | older unreleased: told to upgrade tessr | 3 | `the_next_of_an_older_scope_is_run_and_brings_the_verdict` |
| 3.8 | older unreleased: one commit named twice | 4 | `the_fetch_never_names_one_commit_twice` |
| 3.8 | older unreleased: another build's tip read as a tip | 2 | `a_newer_tip_another_build_fetched_counts_as_none` |

**Clause 1.11, no released schema is forgotten,** tried in a copy of the prototype with a tag `v0.1.0.dev7` added on a
commit of schema 15:

```
tool at 15                       3 passed
tool raised to 16, no reader     schemas a release carried that this build does not read in history: {15: (['v0.1.0.dev7'], …)}
no release tag                   … holds no tag v0.1.0.dev1, … v0.1.0.dev6: … fetch them: git fetch --tags origin
```

**One fault survived, and has its test.** A `system fetch` that refuses before it fetches passed every test, since the
clone's own Default branch was still at M. `test_a_fetch_over_a_default_branch_already_newer_still_brings_what_landed_since`
now catches it, for `sync` too.

**Three faults were badly planted at first**, and are replaced in the table: one changed nothing, and two crashed the
build in place of giving a wrong answer (the hidden rewritings, and the hook that adopts).

### The rest of the suite, on the prototype

The files nearest to the change (the bump, the repair, the identity baseline, unread history, the scopes, the
configuration, the harness, the criteria's coverage):

```
1 failed, 396 passed, 2 skipped in 571.05s
FAILED tests/system/test_criteria_coverage.py::test_no_criterion_marked_not_built_has_a_test
```

### The gates

- `python3 -m ruff check src tests tools ci`: `All checks passed!`
- `tests/system/test_layout.py` and `test_locality.py`: 36 passed.
- `tessr check --tree HEAD`, in a throwaway clone of a local bare remote, before this report: 87 findings, all
  `E-CITE-PROVISIONAL`, the three draft ids. They end when the owner validates the draft.

## 4. Questions for the contract

None blocks the build, and no test decides one.

1. **The tree and the Default branch both at K.** For `check` and `setup validate --worktree` the refusal stands at the
   tree. For `status`, `brief`, `mint` and the others, the contract does not say which file it names. The test accepts
   either.
2. **An upgrade with no network at all.** The contract states the Scope's URL as unreachable. When the project's own
   remote is too, the Scope is never tried, so no failed fetch is recorded, and what the notice says is open.
3. **AC-2 does not name `notice[scope]`** among the notices it lists. The tests ask for it on standard output, as the
   harness describes every notice.

## 5. Inferred, not tried

- **The build that reads K and holds the reader of T.** A test cannot give a copy of the build a reader of T without
  knowing how the builder writes readers. In that test, `priv` declares an identity baseline in its place. The same path
  through a real reader is tested from 14 to 15, over the three stores.
- The tag test should run in CI: the three test workflows check out with `fetch-depth: 0`, which brings the tags.
- When a release carries 15 and the tool reads 16, `RELEASED` in `tests/support/upgrade.py` gains 15. A control fails
  until then.

## 6. Not covered

- **"It fails on the build before it"**, the last clause of each criterion, has no test: the red run above is its evidence.
- The full suite, on this branch or on the prototype, and its `slow` half.
- The LSP, the MCP door, the knowledge folder, `cites` and `citers` at a foreign tip of a released schema; foreign names.
- `[identity] vouched` with a baseline at a commit of an older schema.
- A bump committed by path, `git commit … .tessera/registries.toml`, as the guide writes it: the tests commit the index.
- The texts that the contract gives no words for: the messages beside the new `next:` lines, and `errors.py`.
- Windows and macOS, large histories, a pull request merged by squash.
