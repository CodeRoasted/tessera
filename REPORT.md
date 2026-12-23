# Mutation campaign on `src/tessr/citations`

Measured on origin/main at `eac7a81`, seed **20261223**, 17 mutants in each of 21 files. No product code was changed.

- 207 of 357 mutants are killed, 111 survived and 39 were never run against a test. 0 are left at the time limit.
- Of the survivors, 31 are equivalent, 8 are holes that now have a test, and **72 are undecided**.
- "Survived" is weaker than it sounds: each mutant met a capped selection of the tests that reach it, not all of them. The undecided ones are leads, not proven holes.

## Mutants by file

| File | Mutants | Killed | Survived | Equivalent | Hole | Undecided | At the time limit | No test run |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| `baseline.py` | 17 | 10 | 7 | 1 | 0 | 6 | 0 | 0 |
| `brief.py` | 17 | 11 | 5 | 1 | 1 | 3 | 0 | 1 |
| `check.py` | 17 | 12 | 4 | 2 | 0 | 2 | 0 | 1 |
| `citations.py` | 17 | 7 | 8 | 1 | 0 | 7 | 0 | 2 |
| `directives.py` | 17 | 8 | 9 | 6 | 1 | 2 | 0 | 0 |
| `find.py` | 17 | 11 | 3 | 0 | 2 | 1 | 0 | 3 |
| `hints.py` | 17 | 12 | 4 | 1 | 0 | 3 | 0 | 1 |
| `horizon.py` | 17 | 8 | 4 | 0 | 1 | 3 | 0 | 5 |
| `identity.py` | 17 | 10 | 5 | 0 | 0 | 5 | 0 | 2 |
| `ignore.py` | 17 | 14 | 3 | 0 | 0 | 3 | 0 | 0 |
| `knowledge.py` | 17 | 5 | 3 | 0 | 0 | 3 | 0 | 9 |
| `links.py` | 17 | 13 | 2 | 1 | 0 | 1 | 0 | 2 |
| `naming.py` | 17 | 9 | 7 | 1 | 0 | 6 | 0 | 1 |
| `navigation.py` | 17 | 8 | 6 | 1 | 0 | 5 | 0 | 3 |
| `parts.py` | 17 | 7 | 8 | 3 | 1 | 4 | 0 | 2 |
| `released.py` | 17 | 11 | 4 | 1 | 0 | 3 | 0 | 2 |
| `resolution.py` | 17 | 11 | 5 | 0 | 1 | 4 | 0 | 1 |
| `rollout.py` | 17 | 12 | 5 | 4 | 0 | 1 | 0 | 0 |
| `scanpool.py` | 17 | 10 | 6 | 2 | 0 | 4 | 0 | 1 |
| `scopes.py` | 17 | 7 | 7 | 2 | 0 | 5 | 0 | 3 |
| `suggestions.py` | 17 | 11 | 6 | 4 | 1 | 1 | 0 | 0 |
| **All** | 357 | 207 | 111 | 31 | 8 | 72 | 0 | 39 |

"No test run": the coverage pass was cut off by time, and no test it had measured reached the line. It does not mean that no test in the suite reaches it.

**Mutants that never end:** none is proven. 310 (`scanpool.py:167`) and 314 (`scanpool.py:75`) reached the 97 s limit in the first pass; later, `test_scanpool.py` killed 310 in 11 s and passed on 314 in 25 s, so neither hangs. The table counts those later results.

## Holes, the worst for a user first

| # | Mutant | What a user would meet | Test that now kills it |
|--:|---|---|---|
| 1 | 83, `directives.py:63` | A directive at the start of its line is ignored: `check` refuses a citation the author exempted, exit 1 | `test_ac523_a_directive_at_the_start_of_its_line_takes_out_the_next_one` |
| 2 | 88, `find.py:939` | `find` shows an empty hit with its lines reversed (4 to 2) | `test_ac504_a_long_passage_whose_match_is_near_its_start_is_cut_from_its_first_line` |
| 3 | 120, `horizon.py:493` | The list of numbers a second declaration of a prefix frees is incomplete | `test_ac352_a_prefix_declared_again_before_its_ledger_names_every_number_its_floor_frees` |
| 4 | 276, `resolution.py:426` | A Registry holding one id is described as having "no id yet" | `test_ac69_a_registry_of_one_id_expects_an_id_up_to_that_one` |
| 5 | 244, `parts.py:106` | A name whose row is gone is missing from the counts of `find` | `test_ac499_the_global_registrys_row_counts_a_name_whose_row_is_gone` |
| 6 | 100, `find.py:896` | `find` counts 3 parts where there are 9 | `test_ac499_a_word_held_in_several_parts_of_an_entry_counts_each_part_once` |
| 7 | 345, `suggestions.py:218` | A suggested number of the Global registry comes without its name | `test_ac156_a_global_number_is_offered_with_the_name_its_row_declares` |
| 8 | 26, `brief.py:1011` | A block of exactly one page points to an empty next page | `test_ac199_a_block_of_exactly_one_page_names_no_next_page` |

How sure each hole is: for 83, 120, 244, 276 and 345 the whole existing test file nearest the line stayed green. For 26 and 100 that file was still green when it was stopped at 150 s. For 88 the whole of `test_find.py` stayed green. Test files elsewhere in the suite were not run, so one of them may already kill a mutant listed here.

350 (`suggestions.py:174`, DEC-5 offered for DEC-105) was on this list until the whole file was run: `test_near_entries_are_the_five_nearest_numbers_one_edit_away_retired_kept_unbound_left` kills it. I removed the test I had written for it.

## Tests written

Eight tests, all under `tests/citations/`: three in `test_find.py`, one each in `test_suggestions.py`, `test_brief.py`, `test_horizon.py`, `test_directives.py` and `test_resolution.py`. Each carries the `# refs:` line of the criterion in its name.

## Questions: no criterion states the behaviour, so no test was written

1. `check.py:3622` (38): with exactly 20 children, may `E-CITE-SECTION` end with "and 0 more"?
2. `ignore.py:25, 27, 29` (158, 163, 169): may `.tessera/ignore.toml` name `E-ENTRY-UNBOUND`, `E-CITE-SECTION` and `E-CITE-RELEASED`? The code allows them; AC-122 does not list them.
3. `suggestions.py:296` (355): does a padded number of the Global registry get its name in "did you mean"?
4. `naming.py:176` (217): is a name that directly touches a code span a Citation? AC-253 is silent.
5. `scopes.py:995` (332): where does a definition into a scope's clone lead when the heading is the file's last line?

## Verified: the command and its output

- Each new test is green on main and red on its mutant. `chk.py <mutant> <test>` ran both in a private copy; the last one printed `main exit 0 | 1 passed in 4.26s` and `mutant exit 1 | 1 failed in 4.23s`, and the others gave the same two exit codes.
- The new tests together on the branch, whose product code is main's: `9 passed in 55.94s`. That run included the test for 350, removed since.
- The kills are caused by the mutants. 103 distinct killing tests, run on unmutated code in the same harness: `103 passed in 274.64s (0:04:34)`. An earlier marker in the harness made some tests fail by itself, so I discarded every kill recorded with it and ran those again. Kills found after this control were not added to it. Four late results were also discarded and run again: two whose test filter matched nothing (99, 287) and two whose runs shared a working copy (88, 196). 99 has no valid later run, so its first-pass survival stands.
- `python3 -m ruff check tests/citations` (0.17.3): `All checks passed!`

## Inferred, from reading the code only

The equivalent mutants:

- 16, `baseline.py:230`: the set only avoids visiting a commit twice.
- 20, `brief.py:336`: cache write only.
- 37, `check.py:1711`: a prefetch; the values are read again one by one.
- 46, `check.py:4693`: `frozen=True` of a record nobody changes or hashes.
- 51, `citations.py:1108`: `frozen=True` of a record nobody changes or hashes.
- 69, `directives.py:72`: a find after a match's end is never 0.
- 70, `directives.py:72`: as 69.
- 72, `directives.py:74`: as 69.
- 77, `directives.py:94`: `frozen=True` of a record nobody changes or hashes.
- 79, `directives.py:68`: a directive word cannot start its range, a mark precedes it.
- 82, `directives.py:47`: `frozen=True` of a record nobody changes or hashes.
- 118, `hints.py:672`: the distance is symmetric.
- 191, `links.py:208`: `frozen=True` of a record nobody changes or hashes.
- 212, `naming.py:173`: the range would be empty.
- 229, `navigation.py:71`: differs only for U+FFFF, which is no character.
- 248, `parts.py:99`: the number is never read for an entry without parts.
- 251, `parts.py:115`: as 248.
- 254, `parts.py:114`: no spans exactly when there is no data.
- 268, `released.py:37`: `frozen=True` of a record nobody changes or hashes.
- 297, `rollout.py:141`: cache size only.
- 298, `rollout.py:140`: cache not filled.
- 300, `rollout.py:142`: cache eviction only.
- 301, `rollout.py:147`: `frozen=True` of a record nobody changes or hashes.
- 312, `scanpool.py:105`: exit code of an orphaned pool worker, which nobody reads.
- 320, `scanpool.py:79`: exit priority only.
- 327, `scopes.py:1011`: a line number is never 0.
- 337, `scopes.py:1118`: two float instants would have to be equal.
- 344, `suggestions.py:181`: a shortcut; the second condition decides.
- 346, `suggestions.py:170`: insertion one place past the end repeats the last form.
- 348, `suggestions.py:173`: differs only for numbers of 4,300 digits.
- 351, `suggestions.py:263`: the distance is symmetric.

## Not covered

- **Coverage** was cut at 726 of the 1,610 tests of `tests/citations`, plus about 80 of 145 language server tests and a few others. Later kills came from test files picked by hand.
- **Five tests failed in the instrumented copy** and were left out of the selections: three in `tests/kb/test_merge.py`, one AC-428 test in `test_scopes.py` and one AC-134 test in `test_check_ledger_absent_on_remote.py`. I did not check them on plain main.
- **`tessr check` and `tools/suite.py` were not run** here: `tessr check` could fetch into `refs/tessera/*`, and there was no time for the whole suite.
- **No subagents were used.** All the work shared one container of 4 cores.
- **Lines outside the draw:** 17 mutants a file is a sample.

Undecided survivors, as line (mutant). 281 (`resolution.py:226`) comes first: AC-219 does state what happens to a number equal to the counter, so it is probably a hole.

- `baseline.py`: 208 (1), 128 (2), 251 (4), 208 (5), 177 (7), 128 (10)
- `brief.py`: 1191 (19), 1317 (23), 969 (28)
- `check.py`: 3622 (38), 1196 (48)
- `citations.py`: 568 (52), 667 (55), 265 (56), 737 (61), 1084 (63), 575 (65), 886 (66)
- `directives.py`: 74 (68), 121 (81)
- `find.py`: 936 (99)
- `hints.py`: 529 (105), 568 (110), 191 (111)
- `horizon.py`: 501 (119), 270 (124), 476 (133)
- `identity.py`: 1870 (137), 157 (140), 2391 (143), 301 (145), 752 (151)
- `ignore.py`: 25 (158), 27 (163), 29 (169)
- `knowledge.py`: 451 (170), 427 (173), 318 (183)
- `links.py`: 119 (196)
- `naming.py`: 437 (205), 652 (206), 428 (208), 358 (215), 347 (216), 176 (217)
- `navigation.py`: 787 (225), 816 (232), 735 (233), 69 (235), 694 (236)
- `parts.py`: 125 (240), 133 (245), 153 (247), 168 (252)
- `released.py`: 253 (255), 236 (265), 266 (266)
- `resolution.py`: 216 (274), 557 (278), 226 (281), 658 (286)
- `rollout.py`: 118 (291)
- `scanpool.py`: 79 (307), 75 (314), 46 (316), 149 (318)
- `scopes.py`: 928 (328), 995 (332), 488 (334), 1379 (336), 791 (338)
- `suggestions.py`: 296 (355)

Never run against a test, as line (mutant):

- `brief.py`: 804 (30)
- `check.py`: 730 (50)
- `citations.py`: 644 (57), 1334 (60)
- `find.py`: 592 (87), 233 (93), 653 (98)
- `hints.py`: 346 (109)
- `horizon.py`: 85 (122), 137 (123), 58 (129), 414 (132), 62 (135)
- `identity.py`: 127 (144), 2191 (146)
- `knowledge.py`: 517 (171), 376 (172), 134 (175), 317 (176), 304 (180), 89 (181), 380 (184), 201 (185), 254 (186)
- `links.py`: 180 (187), 178 (194)
- `naming.py`: 365 (219)
- `navigation.py`: 1038 (221), 153 (223), 1023 (226)
- `parts.py`: 98 (238), 104 (249)
- `released.py`: 251 (256), 387 (258)
- `resolution.py`: 442 (285)
- `scanpool.py`: 168 (315)
- `scopes.py`: 691 (331), 896 (335), 1192 (339)

## The tool

`mutate.py`, at the root of this branch, needs only Python. `draw` picks the mutants, `run` applies them one at a time in private copies and runs the tests that reach the line. Its input is one coverage file per test, whose format its docstring gives; the script that produced those files is not on the branch.

    python3 mutate.py draw --tree T --coverage COV --seed 20261223 --each 17 > mutants.json
    python3 mutate.py run --tree T --coverage COV --durations D.tsv --scratch DIR mutants.json out.jsonl
