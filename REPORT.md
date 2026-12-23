# Why the test suite is slow, and three changes that shorten it

Measured on 2026-12-23 at commit `eac7a81`. This branch adds this file, `patches/`, `faults/` (the
planted faults) and `measurement/` (the instruments). The patches are not applied, and nothing under `src/`, `tests/`, `tools/` or `.github/` is changed.

## The answer

A pull request waits for its **slowest part**, not for the average one. In seven recent Linux runs the slowest part's
pytest step took 990 s to 1571 s, while the mean part took 878 s to 1105 s. On macOS the slowest took 2914 s to 3447 s
in four runs; the workflow file records one job of 65 min 34 s.

| Order | Change | Linux: wait saved (calculated) | macOS: wait saved (inferred) | Risk |
|---|---|---|---|---|
| 1 | `patches/1-shard-by-cost.patch`: deal the parts by recorded cost, and keep a file with a costly shared fixture in one part | 0.4 to 5 min (0.4, 3.5 and 5.2 in the three runs replayed) | about 4 min | Test harness only. The same tests run, each once |
| 2 | `patches/3-repeated-computation.patch`: two tests stop recomputing the same value | about 0.5 min; up to 2 min when the row-facts test ends the part, as it did here | same order, not measured | Two test files. One artificial fault is no longer caught (see below) |
| 3 | `patches/2-warm-bytecode.patch`: compile the test files once per part, not once per worker | about 0.3 min (0.1 min measured here) | about 0.4 min | One line in each of three workflows, which are owner-approved files |

The savings are estimates for a whole CI run, built from the measurements below. They overlap and must not be added.
None skips a test, changes a limit or hides a slow test.

**No duplicate test is worth removing.** The slow pairs I suspected were separated by a planted fault that one
test catches and the other misses, except AC-536's: no fault tried singled it out from AC-473.

## 1. What was run

**Verified.** One of the six Linux parts was run here in full, with CI's own pytest step plus an instrument, on 4 cores:

```
python -m pytest -p suitetimer -p no:cacheprovider -rfEs --durations=0 -n auto --dist worksteal -m "not slow" --shard 1/6
= 1 failed, 1589 passed, 6 skipped, 1 warning, 2 errors in 1503.01s (0:25:03) ==
```

The 3 that did not pass come from this container, not from the code. One test refuses to run as root. The two others
need `pip`, which my environment lacked; both passed once it was installed (`4 passed in 21.42s`).

**The other five parts and the `slow` part were not run here.** All six take about two hours on these 4 cores. For them
I read the logs of hosted runs with `gh api`: each part's time, and the 25 longest phases that `--durations=25` prints.
A part takes a sample of the tests by hash, plus its share of the listed longest ones, so part 1 is a fair but slightly
heavy sample.

Other light work ran beside this run, so its times are up to about a quarter too high. Compare them with each other,
not with CI.

### The parts are unevenly filled (verified, hosted runs, pytest step in seconds)

| Run | Part 1 | 2 | 3 | 4 | 5 | 6 | Slowest | Mean |
|---|---|---|---|---|---|---|---|---|
| 51357412712 | 990 | 817 | 947 | 716 | 862 | 933 | 990 | 878 |
| 51351911948 | 1329 | 1135 | 1019 | 697 | 980 | 968 | 1329 | 1021 |
| 51332027536 | 1146 | 1018 | 795 | 892 | 1453 | 710 | 1453 | 1002 |
| 51325062133 | 949 | 792 | 1315 | 898 | 1359 | 956 | 1359 | 1045 |
| 51320034005 | 970 | 1185 | 981 | 720 | 1422 | 835 | 1422 | 1019 |
| 51314514634 | 1285 | 747 | 1284 | 1133 | 1457 | 725 | 1457 | 1105 |
| 51309000232 | 1571 | 738 | 1118 | 889 | 1029 | 697 | 1571 | 1007 |

| macOS run | Part 1 | 2 | 3 | 4 | 5 | Slowest | Mean |
|---|---|---|---|---|---|---|---|
| 51265928098 | 3328 | 3267 | 2240 | 2696 | 2452 | 3328 | 2797 |
| 51197957916 | 2993 | 2960 | 2680 | 2942 | 2582 | 2993 | 2831 |
| 51102178888 | 3447 | 3234 | 2578 | 3032 | 2883 | 3447 | 3035 |
| 51083081297 | 2914 | 2911 | 2847 | 2598 | 2526 | 2914 | 2759 |

On macOS part 1 is the slowest in every run: the longest tests are dealt in turn starting from part 1, so it takes the
longest of each round. On Linux it is part 1 in three runs and part 5 in the other four. The hosted machine also matters: the same part 5 took 862 s in one run and 1457 s in another. No patch changes that.

## 2. Where the time goes

### The twenty slowest tests (verified: mean of three hosted Linux runs; macOS mean of two)

| # | Test | Linux s | macOS s |
|---|---|---|---|
| 1 | `test_allocator_concurrency.py::test_ac8_two_clones_two_branches` | 277 | 841 |
| 2 | `test_allocator_concurrency.py::test_ac473_two_clones_each_pushing_on_the_head_it_wrote…` | 222 | 857 |
| 3 | `test_scopes.py::test_ac428_a_slow_transfer_completes…` † | 192 | 198 |
| 4 | `test_index_history.py::test_every_versions_row_facts_read_through_their_record…` | 187 | 205 |
| 5 | `test_index_history.py::test_every_versions_rows_read_through_the_memos…` | 133 | 103 |
| 6 | `test_engine_limits.py::test_ac244_a_churning_flood_at_the_limit…` | 121 | not in the top 25 |
| 7 | `test_engine_reader.py::test_ac307_a_reader_late_on_every_request…` † | 121 | 122 |
| 8 | `test_scopes.py::test_ac428_an_engine_paused_mid_fetch…` † | 104 | 113 |
| 9 | `test_allocator_several.py::test_ac536_never_twice_under_load` | 103 | 200 |
| 10 | `test_engine_interim_records.py::test_ac587_a_cold_draft_stop…` † | 96 | 123 |
| 11 | `test_engine_interim_records.py::test_ac587_a_cold_check…` † | 83 | 102 |
| 12 | `test_cli_next_paste.py::test_every_command_a_next_names_pastes_in_bash_and_zsh` | 83 | 78 |
| 13 | `test_index_cache.py::test_ac197_answers_identical_without_and_with_the_cache` | 81 | 104 |
| 14 | `test_index_history.py::test_the_keys_folded_over_every_first_parent_version…` | 78 | 60 |
| 15 | `test_guide_replay.py::test_each_chapter_of_the_guide_in_depth…[depth/007…]` | 78 | 142 |
| 16 | `test_install.py::test_ac232_the_preview_html…` | 76 | 83 |
| 17 | `test_template.py::test_ac43_round_trip…[{PREFIX}-{n}.md-unicode]` | 67 | 41 |
| 18 | `test_drafted_agent.py::test_ac476_over_fifty_seeded_trees…` | 66 | 182 |
| 19 | `test_service_warm_graph.py::test_ac225_ac231_a_session_of_200_steps…` | 66 | 337 |
| 20 | `test_template.py::test_ac43_round_trip…[{n:04}-{title}.md-unicode]` | 62 | 44 |

† Seen only in the runs that include the `slow` part, so no pull request waits for it.

In part 1 here, the 20 slowest tests hold about 28 % of the time and the median test takes 1.2 s. The other time is
spread over many ordinary tests.

### Repeated set-ups (verified)

A fixture that a whole file shares is built again in **every part** that holds one of the file's tests, because tests
are dealt to parts one by one. The builds beyond each file's first, in the visible top 25 alone:

| Run | Repeated builds, worker-seconds |
|---|---|
| Linux 51357412712, 51351911948, 51309000232 | 1041, 1181, 1133 |
| macOS 51265928098 | 1951 |

The largest are `test_export_amended.py` (5 builds of about 50 s), `test_kbservice_merged.py` and `test_merge.py`
(6 of about 29 s each), `test_kbservice_equality.py` (5 of about 31 s) and `test_kb_sessions.py` (5 of about 29 s).
Three files build the same repositories with the same function, `merge_fixture`.

### Collection (verified)

Each of the 4 workers compiles all 446 test files itself, at the same moment. One collection of a fresh checkout takes
24.1 s of processor time, and 3.9 s once the compiled files are kept. In hosted runs, 49 s to 82 s pass on Linux
between the start of pytest and the workers being ready, and 23 s to 228 s on macOS.

### Engines, git and sleeps in part 1 (verified)

| What | Count | Cost of one, idle machine |
|---|---|---|
| `git` processes | 410 049, about 257 a test | 2.0 ms |
| `tessr` commands | 7 331 | 184 ms with the engine running |
| Engine processes | 1 223 | 363 ms more for the command that starts it; 142 ms to stop it |

- Counts were read from the kernel's process events two minutes before the part ended, so they are slightly low.
- From these, engine starts are about 8 % of the part's 5 560 worker-seconds, and commands about a quarter (inferred).
- Sleeps in the main thread of the test processes add up to 64 s, about 1 %; the longest in one test is 4.2 s. Sleeps are
  not the problem. Waits inside threads, engines and child processes are not counted.
- Set-up is 619 s, the tests themselves 4 867 s, teardown 67 s.
- **The end of the part:** three workers sat idle for the last 109 s to 123 s, waiting for test 4 above. It is missing from
  the "longest first" list in `tests/support/order.py`, which dates from 2026-11-20.

### Why macOS is slower

**Inferred.** Tests that start many processes are 3 to 5 times slower on macOS (AC-8: 277 s against 841 s), and pure
computation is not (test 5: 133 s against 103 s). So the cost of starting a process is the likely cause. The parts are
also 5 instead of 6, on 3 processors instead of 4. I first suspected disk flushes: a trace of a short AC-8 shows 46 for
1 448 processes, too few to explain it.

## 3. Tests that verify the same behaviour twice

Each fault was planted in a throwaway clone, one at a time. Diffs are in `faults/`.

| Pair | Both catch | Only one catches | Verdict |
|---|---|---|---|
| `test_cli_next_paste.py`: routed lines / `test_each_routed_line_opens_as_a_text_of_the_package_does` | `pasteR2` | none found | **Duplicate for this fault.** Removing it saves almost nothing |
| AC-8 / AC-473 | `alWrite`, `alForce` | `alMintFirst`: AC-473. `al40`: AC-8 | Not duplicates |
| Guide replay / AC-586 bump | `guideA` | `guideD`: bump. `guideE`: replay | Not duplicates |
| Index history: rows / keys | `ihA` | `ihC`: rows | Not duplicates |
| Index history: row facts / the small "separates" test | none | `ihE`: facts. `ihF`: the small one | Not duplicates |
| AC-43 round trip / fuzz | `tplA` | `tplB`: round trip. `tplC`: fuzz | Not duplicates |
| The other paste tests | `paste1` (two of them) | `paste2`, `paste3`, `paste4`: a different test each | Not duplicates |

- AC-8 and AC-473 were compared at 25 mints per clone, not 500, and once per fault. They are races, so AC-8 might catch
  `alMintFirst` at full size.
- AC-536's test (103 s) caught `alWrite`, `alForce` and `alMintFirst`, as AC-473's did. No fault that only one of the two
  catches was looked for, so whether they overlap is open.
- `tplC` was run against one of the six round-trip cases.
- `guideB`, `guideC` and `pasteR` made nothing fail and prove nothing.

**A possible gap, found by the way (from reading and counting, no fault planted):** `versions()` in
`tests/registries/test_index_history.py` says it reads every parent's versions, but its `git log` has no merge option.
It misses 104 of the 202 first-parent versions of `docs/acceptance-criteria.md`.

## 4. The three patches

### Patch 1: deal the parts by cost

`LONGEST` becomes a table of tests with their seconds, refreshed from three hosted runs. A new `WHOLE_FILES` names the
12 files with a costly shared build. Both are dealt costliest first, each to the lightest part so far. Every other test
stays in the part it has today.

**Verified.**
- Over the 9 651 tests collected here, cut in 1, 5, 6 and 10 parts, every test falls in exactly one part.
- The 12 files alone, run part by part on 4 workers:

| | Today | Patch 1 |
|---|---|---|
| Test time of the 12 files over all six parts | about 2 430 worker-seconds (1 217 measured on parts 1 to 3, doubled) | 1 174 worker-seconds (all six measured) |
| Time of each part run | 96, 142, 108 s (parts 1 to 3) | 82, 58, 81, 69, 61, 49 s |

  Every one of these runs passed. The 489 tests of the 12 files all ran under patch 1. The roughly 1 250 worker-seconds saved agree
  with the 1 041 to 1 181 visible in the hosted logs.

- Four faults planted in the dealing (tests dropped, a file split, everything in one part, the wrong remainder) each fail
  `tests/harness/test_shards.py`: 4, 6, 4 and 5 failures.
- No test's content changes, so what a test catches does not change.

**Inferred**, by replaying the recorded times of hosted runs through the new rule:

| Run | Slowest part, before → after | Mean, before → after |
|---|---|---|
| 51357412712 | 987 → 965 s | 874 → 831 s |
| 51351911948 | 1325 → 1113 s | 1018 → 969 s |
| 51309000232 | 1568 → 1257 s | 1004 → 957 s |
| macOS 51265928098 | 3323 → 3069 s | 2792 → 2662 s |

This leaves out the idle workers at the end of a part, which the refreshed list should also shorten. The weights of
`WHOLE_FILES` are a flat 100 s each; replace them with measured values when applying the patch.

### Patch 3: stop recomputing the same value in two test files

- **Row facts** (`test_index_history.py`): the reference value of a row was recomputed at every version that holds the row,
  though it depends only on the row. It is now computed once per distinct row, still compared at every version, and
  computed again at the end to show it has not changed.
- **Paste scan** (`test_cli_next_paste.py`): a file path was rebuilt for every syntax node, not once per file.

**Verified.**

| | Before | After |
|---|---|---|
| Row facts test, both run side by side | 167 s (164 s of processor time) | 34 s (32 s of processor time) |
| Paste scan, processor time | 44.8 s | 6.3 s |

The scan gives the same 1 419 templates before and after (same SHA-256), so the tests judge the same input. The scan is paid by each worker that runs one of
the file's tests, so today at least five times a run.

| Planted fault | Before | After |
|---|---|---|
| Record never kept; record key cut to 64 bytes; one field wrong in the record | caught, 3 of 3 | caught, 3 of 3 |
| Entry missing from the record key | caught by the small test (`ihF`) | caught by the small test |
| Heading cache answers for another heading | caught | caught |
| Heading cache spoiled after an eviction | **missed** | **missed** |
| Reader goes wrong after 3 000 calls | caught | caught |
| Reader goes wrong after 6 000 calls | caught | **missed** |
| Paste fault `paste1` | caught | caught, by the same two tests |
| Paste faults `paste2` to `paste4` | not run on the original file | caught |

**The loss:** the test now makes fewer calls, so it no longer notices a reader that fails only after thousands of calls.
I know of no code that behaves so, but it is a real difference and yours to accept.

### Patch 2: compile the test files once

A new `tools/warm_tests.py` collects the test files once, a share per processor, before the parallel run. Each of the three
workflows gains one line.

**Verified**, fresh checkout, time until 4 workers have collected everything and run one test:

| | Time | Processor time |
|---|---|---|
| Today | 19.6 s | 73.7 s |
| With the warming first (included) | 13.5 s | 44.6 s |

One round only. Hosted parts take 49 s to 82 s for this step, so a cut of the same proportion saves 15 s to 25 s a part on Linux.
macOS is inferred the same way.

- A test edited after the warming is read anew: a planted change made 3 tests fail.
- A test file that cannot be imported still fails the run: `1 error`.

It changes files under `.github/`, so it must land alone, merged by the owner.

**All three patches together:** they apply to `eac7a81`, `ruff` passes, and `tests/system/test_layout.py` gives
`35 passed`.

## 5. What was not covered

- **The whole suite was not run here**: one Linux part of six, and neither the `slow` part nor its 24 tests.
- **Nothing was run on macOS.** Its savings are inferred from hosted logs.
- **The patches were not run in CI**, nor over a whole part here. Their effect on a pull request's wait is calculated.
- Per-test times on hosted runs are known only for the 25 longest phases of each part. Printing all of them
  (`--durations=0`) would allow the parts to be balanced fully.
- VS Code could not be installed here, and Node 20 was not. The checks that need them were not exercised.
- Slow tests for which no duplicate was looked for: the scopes, engine limits, engine reader, index cache, AC-31 and drafted
  agent tests. Only some guide chapters were compared, and not the slowest, `depth/007`.
- Not prototyped: the three files that build the same `merge_fixture` could share one build.
