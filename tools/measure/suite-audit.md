# The audit of the tests, first round (2026-12-23)

The subject: `tests/` at `1c8aa0b8`, 446 test files, 5,092 test functions, 9,675 collected tests.
No test is deleted here. The owner decides what goes.

## How it was read

| Tool | What it does |
|---|---|
| `tools/measure/suite_audit.py` | reads the syntax trees and lists the candidates, `file:line: kind: test: what` |
| `tools/measure/suite_probe.py` | a pytest plugin: which loops and assertions of a test ran on nothing |
| `tools/measure/suite_refused.py` | a pytest plugin: which commands were refused while the test read nothing of it |
| `tools/measure/suite_seconds.py` | the seconds by file, by criterion and by test, and the tests whose lines another test runs too |

The two plugins skip what an earlier run with the same output file has met, so a pass can be stopped and started again.

## Tests that let their own fault through

Each fault was planted with `tools/mutation/plant.py`. "Before" is the test as it was on main.

| Test | What it missed | Before | Now |
|---|---|---|---|
| `test_index_builds.py::test_ac295_a_form_s_and_a_row_form_s_key_text_writes_no_version` | it searched for three old version names; a new stamp such as `forms-2` passed | survived, 3 faults | repaired twice. The first repair, a wider pattern, was said to catch any version stamp: it did not, and `format=2`, `forms_2`, `forms/2`, `default;2` and a row key's `schema=3` passed. Each of the five key texts is now compared whole; red on nine stamps, those five included |
| `test_entries.py::test_ac37_read_verbs_and_plans_never_write` | its `registry migrate --plan` was refused `E-MIGRATE-STATE`, unread; a plan that writes the documents passed | survived | repaired, red; the refused plan stays in the test too, with its code asserted, and is red when it writes a ref |
| `test_find.py::test_ac496_a_run_changes_no_file_no_ref_and_starts_no_fetch` | it read no exit code; a search that is refused passed | survived | repaired, red |
| `test_index_builds.py::test_ac295_every_record_lies_under_the_build_digest_and_no_key_names_a_version` | the same three old names, over the record keys | survived | open: the repaired test above holds the default, declared and row key texts |
| `test_kbservice_merged.py::test_ac574_every_item_that_names_a_node_names_its_entry_scoped_over_the_merged_folder` | one clause, `all(...)` over `outside_policy`, a list that is empty in its fixture; a list always empty passed | survived | open: the fixture needs a citer outside the policy of `ADR-1` |

The four AC-271 cases on an unwritable log (`test_doorlog.py`) failed under root, who writes whatever the mode bits say.
Root does so by one capability, `CAP_DAC_OVERRIDE`: the door now gives it up before it starts, so the cases prove their
clause as root too, on Linux. Elsewhere root skips them. `test_drafts.py` still skips two tests as root; there the
engine writes the files, so the engine would have to give the capability up.

`test_migrate.py` catches the writing plan of the second line, so the suite was not blind to it; AC-37's own test was.

For `test_cli_usage.py::test_a_color_argparse_did_not_take_leaves_auto`, a planted fault survived. It changes the branch
of a line that names no command, which none of its four cases seems to reach. Whether another test holds it is open.

### Found last, not proved

`test_purge.py::test_ac130_explicit_no_other_verb_purges` runs verbs on a Registry `dec` that its fixture does not
declare: at least ten of them are refused before they do anything, and the test reads no result. No fault was planted.
The commands that the pass met as refused and unread are otherwise of tests about a failing check or a refusal.

## Candidates that are sound

The reader's 17 strong candidates were read one by one, and 8 of the 18 tests that only compare two answers. Not all
17 are sound. `test_trust.py:170`, in AC-583's test of a trusted file, expected any refusal and read nothing of it: a
refusal with another code and another place passed. It now asserts `E-KB-SIGNATURE` at `other.kb.zip`, and is red on that
fault. The fault this audit had given AC-583's test went red, but did not change the code or the place. Six others were also given a fault and went
red: AC-503's budget, the `S >= L` signature, AC-569's counts, AC-330's equal titles, AC-478 with no commit, and the clone
with an uncommitted configuration. A fault for
`test_ac423_init_with_no_remote_drafts_no_scope` went red because `init` failed, not for the test's reason: it proves
nothing. The others were judged by reading alone.

| Kind | Found | Note |
|---|---|---|
| no assertion, or guarded | 2 | both assert in a nested function, or over a list that holds elements |
| always true, swallowed, mock's own answer (but for `Mock(return_value=…)`), empty parametrization | 0 | the reader finds each of them in a seeded tree |
| every assertion over a collection that may be empty | 7 | another test, or the data, shows that the collection is full |
| every assertion says that something is absent | 5 | one repaired above; four can fail |
| `raises` of any error | 3 | two are followed by an assertion on the effect; the third, `test_trust.py:170`, was not sound and is repaired |
| one assertion of several over a collection that may be empty | 217 | the probe ran their tests: 56 places held nothing, most of them right to be empty |
| same body but for names | 0 | 8 pairs are the same but for names and literals, and each literal is the point |
| fixed waits of 0.2 s or more | 37 | most wait to show that nothing happens, or run a load for a time; one is replaced below |

`test_cut.py::test_ac422_the_cut_of_the_commit_under_test_holds_nothing_private` loops over the declared fields and
entries, and both are empty in this repository. Its other assertions run.

## Time

The record (`hits/times`) names 9,675 tests and 66,569 s, taken under a load of 12 to 22 on 4 cores by two runs. Only
the shares mean something. The 50 dearest tests take 13% of the test time, the 200 dearest 25%, the 1,000 dearest 55%.

| Share | Test | What makes it dear |
|---|---|---|
| 1.9% | `test_index_history.py::test_every_versions_row_facts_...` | every row of every version of this repository's registries, read directly each time; it grows with each commit |
| 1.1% | `test_allocator_concurrency.py::test_ac473_two_clones_...` | mints against a remote; not looked at further |
| 1.0% | `test_index_history.py`, two more tests | every version, twice; they grow with each commit |
| 0.6% | `test_allocator_several.py::test_ac536_never_twice_under_load` | not looked at |
| 0.4% + 0.4% | `test_guide_replay.py`, two tests on `007-check-and-the-commit-hook.md` | each replays the same chapter: a pair to try joining |
| 0.3% | `test_index_cache.py::test_ac197_answers_identical_...` | 150 processes: each command asked twice, under two budgets |
| 0.3% | `test_allocator_concurrency.py::test_ac8_...` | 1,000 mints, stated by AC-8 |

| Share | Tests | File |
|---|---|---|
| 3.5% | 111 | `system/test_guide_replay.py` |
| 3.4% | 44 | `citations/test_scopes_names.py` |
| 2.8% | 4 | `registries/test_index_history.py` |
| 2.4% | 62 | `engine/test_service_warm_graph.py` |
| 1.9% | 27 | `doors/test_cli_system_graph.py` |
| 1.9% | 56 | `registries/test_drafted_agent.py` |
| 1.8% | 32 | `citations/test_scopes.py` |
| 1.7% | 8 | `registries/test_allocator_concurrency.py` |

By criterion: AC-434 2.0%, AC-586 1.8%, AC-225 1.8%, AC-323 1.6%, AC-473 1.5%, AC-536 1.2%, AC-421 1.2%, AC-130 1.1%,
AC-354 1.1%. Tests that name no criterion take 14.6%, 2,312 tests. `python3 tools/measure/suite_seconds.py <hits>
--top 50` prints the whole tables, the 50 dearest tests with them.

The larger cost is spread: a builder that makes a remote and its clones through 10 to 30 commands, once for each test.
The bound is (tests - 1) × the cheapest test that calls the builder.

| Builder | Tests | Bound, share of the time | Can `scene.diff` copy it |
|---|---|---|---|
| `support/scopes.py::names_fixture` | 44 | 2.4% | no: it commits an absolute URL of its remote |
| `support/scopes.py::scopes_fixture` | 51 | 1.5% | no, the same |
| `test_cli_system_graph.py::view_fixture` | 19 | 0.8% | yes, tried |
| `test_check_shapes.py::filled_repo` | 41 | 0.6% | likely; its trial held one test, so it measured nothing |
| `support/drafted.py::drafted_fixture` | 48 | 0.5% | not looked at |
| `support/restore.py::names_fixture` | 14 | 0.4% | yes, tried |
| `test_clear.py::installed` | 16 | 0.3% | yes, tried |
| `test_purge.py::withdrawn_remote` | 15 | 0.2% | yes, tried |
| `test_service_above_view.py::pulled` | 17 | 0.2% | yes, tried |

The first two rows are the largest saving left. A way to try: the copy's global git configuration maps the old URL to
the new one (`url.<new>.insteadOf`), and the tests that compare the printed URL keep a build of their own.

## Ready to apply

The diffs are in `tools/measure/suite_audit_trials/`. Each was run in a private copy, without and with it, one after
the other, on the loaded machine. CPU is that of the test process and the commands it waits for, not of the engines.

| Rank | Diff | Wall before → after | CPU before → after | Red on its fault | Risk |
|---|---|---|---|---|---|
| 1 | `facts.diff`: a row's direct reading is computed once for the same bytes and key, and once more at the end for the newest version's rows | 312 → 65 s | 140 → 32 (user) | yes, on a reading that goes wrong the third time | low: the reading is a function of those two, and the record is still read for every row; a reading that goes wrong only when an old row is read again passes |
| 2 | `scene.diff`: a scene built once per worker and copied | 3 tests each: graph 95 → 58 s; restore 58 → 31; purge 57 → 29; clear 35 → 23; above 39 → 27 | 17 → 10; 7.9 → 3.8; 9.5 → 4.6; 5.3 → 3.6; 5.2 → 3.4 | yes, on AC-354's mark | medium: it touches the harness; only the 15 tests named and AC-354's mark test ran under it, not the whole files |
| 3 | `ac43.diff`: titles whose locators for 1 and for 100,000 are the same are tried once | 202 → 146 s | 98 → 64 (user) | yes, on a fault in one title's five-digit numbers, which the first key, 1 and 2, let through; the 2 faults tried under that key were not run again | low: a fault in one title's numbers that touches neither 1 nor 100,000 passes, when another title gives the same two |
| 4 | `ac74.diff`: the expected answer is asked in-process, as AC-31 does | 70 → 48; 82 → 55 s | 23 → 11; 24 → 11 | yes | low: `check` itself still runs from the command line |
| 5 | `census.diff`: one census, both assertions | 21 → 12 s | 5.3 → 2.9 | yes, on both | low: two test names become one |
| 6 | `poll.diff`: wait until no engine runs, for 2 s at most | 22.6 → 20.1; 21.7 → 18.5 s | same | yes | low |

A copied scene saved 18, 14, 14, 6 and 6 s of loaded test time for each test after the first. Over the 81 tests that
call the five builders, with one build a worker, that is about 700 s of 66,569 s, 1.1% (computed, not run).

Tried and not proposed: a cheaper `git` shim for `test_engine_reader.py` (99 → 94 s, one run, within the noise), and a
scene for `ids_world` (29 → 28 s). A copied `seeded_remote` was written and not run.

### The balance

| What | Seconds of the record | How it is known |
|---|---|---|
| `facts.diff` | -950 of 1,199 | the trial's share, 79%, applied to the record |
| `ac43.diff` | -90 of 315 | the trial's share, 28% |
| `ac74.diff`, `census.diff`, `poll.diff` | -26, -9, -3 | the trials' shares, 33%, 42% and 13% |
| `scene.diff` | -700 | computed from the trials of 3 tests a builder; not run whole |
| The repairs of this audit | about +1 to 2 | AC-37's test plans one migration more; the others start no command more |

That is about 1,080 s, 1.6%, measured by share, and 700 s, 1.1%, computed. Nothing of it is applied. The seconds of the
epic's other new tests are not in the record, which was taken on main, so they are not counted here.

## For the owner

| Question | Recommendation |
|---|---|
| `test_index_history.py` reads the whole history, 2.8% of the test time, and grows with each commit. Bound it to the last N versions plus a sample of the older ones? | Apply `facts.diff` first; then decide on a bound, since it does weaken the test |
| AC-249's loop calls `capacity()` for every limit from 1,025 to 4,096, where the budget is 1,024 each time. Try one limit in ten there? | Yes, once the criterion says so: three quarters of its loop is that range |
| AC-244's flood lasts 120 s of real time. Shorten the minute in the engine under test? | No: the criterion states the minute |

No test is proposed for deletion. At least 50 tests run no line that another test does not run too. About ten such
pairs were read, and each of the two asserts something else, the census pair included, which `census.diff` joins. No
pair was tried with faults, so this is a reading and not a proof.

## Not done

- The probe ran 158 test functions (746 tests), those with a suspect loop, and not the suite. The pass over the
  refused commands met 105 tests of 190, then was stopped. Both tools go on from where they stopped.
- The slow half was not studied.
- In the probe's run `test_ac245_a_flood_of_2000_...` failed: a status took 2.0 s, over its bound of 2 s, at a load
  above 14. In the second pass `test_ac287_offline_gives_up_within_the_deadline` failed the same way, 6.1 s for 6 s.
  Both are tests bound to the clock.
