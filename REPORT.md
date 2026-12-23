# Red tests for the defects the audit of ADR-10 to ADR-24 proved

Tested: `main` at `eac7a81`, 2026-12-23. No file of `src/` changes on this branch. Every trial ran in a throwaway
repository with a local bare remote.

**Result.**

- **Findings.** I ran the trials of findings 1 to 23 and 26 again, and all of them reproduce. For 24 and 25 I read the
  files. In both, the record is out of date and the code is right, as the audit said.
- **Red tests.** 21 findings have at least one: 51 failing cases. The other five (17, 19, 23, 24, 25) have a question in
  place of a test, because the record contradicts itself, contradicts a later one, or leaves the choice to the owner.
- **Statements that no test held.** All 10 now have a test that passes. For each I broke a copy of the code, and the test
  failed.
- **A second way to lose a ledger.** `tessr ledger purge` has the fault of finding 1: from a clone that has not fetched,
  it deletes the ledger of a registry that the default branch declares again.

Repair 1 (with the purge), 2, 4 and 5 first: they lose or falsify what a user holds.

The branch is red on purpose: its new tests fail until the code is repaired.

## 1. The findings

"Lines" are under `src/tessr/`. "Easy" is a change of a few lines in one place, "medium" touches several places, "hard"
needs a design choice. "Tried" means that a rough repair in a scratch copy turned the named tests green. It shows that
the tests can be met. It is not a proposed patch. For "not tried", the lines and the difficulty come from reading.

### Losing or falsifying what a user holds

| # | Verdict and record | Test, and its failure | Lines to change | Repair |
|---|---|---|---|---|
| 1 | Reproduced. ADR-13.2, AC-462. | `test_clear_live_ledgers.py`: `test_the_clears_second_run_deletes_no_ledger_once_the_configuration_landed_again` (planned before, and after, it landed), `test_a_purge_deletes_no_ledger_once_its_registry_is_declared_again`. "the default branch declares adr again, and its ledger is gone" | `recovery/clear.py:113-164`, `recovery/purge.py:128` | Medium: the plan must read the remote's default branch, yet write no ref. Tried. |
| 2 | Reproduced. ADR-13.2, AC-461. | same file: `test_a_number_this_clone_saw_granted_is_not_granted_again_after_a_rewound_ledger_is_cleared`. `assert 'DEC-1' == 'DEC-4'` | `recovery/clear.py:390`; the right test is at `recovery/purge.py:162-163` | Easy. Tried. |
| 3 | Reproduced. ADR-13.2, AC-354. | same file: `test_the_clears_plan_names_a_retired_entry_whose_file_is_gone`, `test_the_clears_plan_names_a_retired_name`. "a reinstall cannot rebuild that DEC-2 replaced DEC-1: []" | `recovery/clear.py:405-438` | Easy. Tried. |
| 4 | Reproduced. ADR-23.2.3, ADR-23.2.4. | `test_names_withdrawn.py`: `test_a_withdrawn_name_stays_withdrawn_once_its_declaring_file_moved`, `test_a_withdrawn_name_stays_withdrawn_once_its_column_is_renamed`. "no act released the name, and the move brought it back"; `assert [] == [('E-CITE-NAM...', 'page.md')]` | `registries/names.py:430` | Medium: the history must be read with the files and column each commit declared. Not tried. |
| 5 | Reproduced. ADR-23.2.10, AC-432. | `test_naming_successor.py`: `test_a_successor_in_another_registry_is_never_read_as_a_name`, `test_a_successor_in_another_registry_of_a_scope_is_never_read_as_a_name`. "WORD-2 was succeeded by DEC-1; Ledger is WORD-1, which nobody named" | `citations/check.py:4306-4311`, `citations/scopes.py:1057-1068` | Easy. Tried. The text to print instead is question 1. |
| 7 | Reproduced. ADR-23.2.4, ADR-26.2.8. | `test_migrate_patches.py`: `test_the_diff_a_plan_prints_is_applied_by_git_and_is_what_the_command_writes`, 9 of its 12 cases. "error: patch failed: page.md:1" | `migrations/migrate.py:217`, one function that every plan shares | Easy: write git's no-newline marker, and split on line feeds only. Tried. |
| 21 | Reproduced. ADR-21.2, AC-163. | `test_allocator_mint_draft_count.py`: `test_a_draft_counts_against_max_entries_before_a_number_is_granted`, 3 of 6 cases (the directory registry). "a number is spent on an entry the commit refuses" | `engine/service.py:5476-5487` | Easy. Tried. |

### Refusing or hiding wrongly

| # | Verdict and record | Test, and its failure | Lines to change | Repair |
|---|---|---|---|---|
| 8 | Reproduced. ADR-12.2, AC-99. | `test_mcp_first_answers.py`: `test_a_request_running_when_the_door_closes_is_refused_even_where_its_answer_is_a_refusal`. "sent once the door was closed: … did you mean … "Buy the rival"" | `engine/engine.py:1401` | Easy. Tried. |
| 9 | Reproduced. ADR-12.2, ADR-22.2.5, AC-560. | same file: `test_a_first_read_in_a_clone_that_never_fetched_answers_from_the_ledgers`, cases `kinds` and `hint`. "kinds answered before the ledgers came" | `engine/engine.py:976-979` | Easy. Tried. |
| 10 | Reproduced. ADR-12.2. | same file: `test_half_an_emoji_in_an_argument_is_refused_and_never_called_an_engine_that_is_down` (4 tools), `test_a_tool_name_that_is_no_text_is_refused_and_the_door_keeps_serving` (2). "the engine is alive, and the argument is what is wrong: … E-ENGINE-UNREACHABLE"; "TypeError: unhashable type: 'list'" | `doors/mcp.py:784`, **and `doors/mcp.py:649`, which the audit does not name**: the log line fails the same way once 784 is repaired | Easy. Tried. |
| 11 | Reproduced. ADR-12.2. | same file: `test_every_page_of_a_brief_names_the_entry_of_its_node` (3 lists). The node has no `entry`. | `citations/brief.py:1014` | Easy. Tried. |
| 12 | Reproduced. ADR-10.2, AC-82. | `test_brief_withdrawn_names.py`: `test_the_brief_of_a_withdrawn_name_shows_what_it_meant` (its row stands, its row is gone). `assert 'It opens the main line.' in …` | `citations/brief.py:1036-1046` | Medium: the row that is gone must be read from history. The docstring at `tests/citations/test_brief.py:641` says the contrary of the record. Not tried. |
| 14 | Reproduced. ADR-10.2, AC-199. | same file: `test_the_short_brief_counts_no_dead_citation_as_a_neighbour_outside_the_registries`. "DEC-9 and DEC-1.nowhere resolve to nothing" | `citations/brief.py:936-945` | Easy; the label of the new count is the builder's. Tried. |
| 15 | Reproduced. ADR-22.2, AC-380. | `test_hints_silences.py`: `test_an_id_that_does_not_exist_is_named_beside_the_ids_it_resembles`. "DEC-9 was never granted, and the hint says nothing of it" | `citations/hints.py:588-591` | Easy. Not tried. |
| 18 | Reproduced. ADR-22.2.2. | same file: `test_a_misspelt_word_is_offered_its_name_where_the_word_beside_it_is_a_name_too`. `assert 'WORD-2' in ['WORD-1']` | `citations/hints.py:701-702` | Medium: may bring false offers, which the tests of the hint must hold back. Not tried. |
| 20 | Reproduced. ADR-21.2, ADR-6.2. | `test_rollout_moved_horizon.py`: `test_a_citation_as_old_as_the_moved_horizon_is_spared`, `test_status_counts_the_citations_the_moved_horizon_spares`. `assert [('E-CITE-FROM', 'page.md')] == []` | `citations/rollout.py:241` | Easy: pass `state.horizon`. Tried. |
| 22 | Reproduced. ADR-21.2, ADR-7.2. | `test_shapes_padded_addresses.py`: `test_a_field_of_addresses_takes_an_id_with_leading_zeros`, 3 of 4 cases. `E-SHAPE-FIELD … found "DEC-001"` | `documents/shapes.py:444` | Easy. Tried. |

### What is printed

| # | Verdict and record | Test, and its failure | Lines to change | Repair |
|---|---|---|---|---|
| 6 | Reproduced. ADR-23.2.6, AC-259. | `test_names_withdrawn.py`: `test_a_registrys_one_name_is_renamed_by_the_command_check_prints`. "E-NAME-DUPLICATE … "Records" collides with "Records"" | `registries/names.py:303`, `engine/service.py:7527` | Medium. Not tried. |
| 13 | Reproduced. ADR-10.2, AC-199. | `test_brief_withdrawn_names.py`: `test_the_commands_a_short_brief_prints_for_a_name_of_two_words_run`, `test_the_command_a_withdrawn_names_brief_prints_for_a_successor_of_two_words_runs`. "E-CLI-USAGE … cache is no operand" | `doors/cli.py:3469-3476`, `:3612` | Easy: quote the name. Tried. |
| 16 | Reproduced. ADR-22.2, AC-202. | `test_hints_silences.py`: `test_the_notice_is_never_longer_than_the_note_however_many_ids_do_not_resolve`. "a notice of 4019 bytes over a note of 990" | `foundation/notes.py:221` | Easy. Tried. See question 3. |
| 26 | Reproduced, both halves. ADR-23.2.2, ADR-23.2.1. | `test_names_withdrawn.py`: `test_a_refused_alias_is_located_at_that_alias` (mint, adopt); `test_naming_successor.py`: `test_a_name_split_over_a_line_is_given_with_the_line_ending_its_file_holds`. `E-NAME-SHAPE` at `lexicon#Valve`, not `lexicon#C++`; `['Read\ncache'] == ['Read\r\ncache']` | `registries/names.py:810-826` and its four callers; `citations/naming.py:57` | Location easy, tried. Span medium, not tried. |

### No test: a question instead

| # | Verdict | Why no test |
|---|---|---|
| 17 | Reproduced: the clone holds no ledger, the fetch logs `E-ALLOC-REGRESSION`, and the older ledger is then in `refs/tessera/fetched/old/adr`; the hint answers from it. Code: `registries/allocator.py:465-489`. | ADR-22.2.5 says a regressed ledger "fetches nothing". ADR-2 describes reading a view that is behind the mark, which supposes that the view can move. Question 2. |
| 19 | Reproduced: the partial hint names `ADR-5`, the whole one ends `(+1 not shown)`. | ADR-22 promises a part of the whole answer, and also fixes the cut at 5 items. Both cannot hold. Question 4. |
| 23 | Reproduced: `note.md` on the other branch is refused `E-CITE-IDENTITY` after the merge, and nothing told it where the section went. Code: `engine/service.py:3650-3655`. | AC-58 fixes the refusal that ADR-24.2 speaks against. Question 5. |
| 24 | Confirmed by reading: `tests/doors/test_cli_help.py:73` reads `tests/fixtures/short-help.txt`, and AC-283 names that fixture. | The later criterion decides against ADR-24.2. The record is to correct. Question 6. |
| 25 | Refuted as a defect of the code: ADR-26 (line 4168) and UG-11 (line 55) describe the annotations and the two judgements. | ADR-14 (lines 71 to 73) is out of date. Question 6. |

## 2. The statements that no test held

Each test passes on `eac7a81`. In each row I changed a clone of this branch as said, ran the one test there, and it failed.

| # | Test, and what it is bound to | Fault put in the copy | How the test failed |
|---|---|---|---|
| 1 | `test_a_ledger_that_moved_after_the_clears_last_read_is_not_deleted` (AC-462), `test_a_ledger_that_moved_after_the_purges_last_read_is_not_deleted` (AC-130) | `recovery/clear.py:606`, then `recovery/purge.py:300`: `--force` in place of the lease | "the grant made meanwhile is lost", both |
| 2 | `test_the_action_judges_the_checkouts_head_unless_its_tree_input_names_another` (ADR-14.2), in `tests/system/test_action.py` | `action.yml:13`: default `default`; then `:49`: `TESSERA_TREE: HEAD` | `'    default: default' == '    default: HEAD'`; `'TESSERA_TREE: HEAD' == 'TESSERA_TREE…nputs.tree }}'` |
| 3 | `test_a_clear_records_the_counter_this_clone_saw_where_the_ledger_went_back`, `…_of_a_ledger_a_reset_set_aside`, `…_of_a_purged_registrys_floor` (AC-461) | `recovery/clear.py:381-398`: the mark, the reset refs, the floor, each dropped alone | `{'DEC': 1} == {'DEC': 3}`, the same, `{} == {'JOB': 1}` |
| 4 | `test_a_retired_name_of_the_same_entry_is_never_its_successor` (AC-256) | `registries/names.py:888-889`: the condition on the state removed | `assert (0 == 1)`: the act is accepted |
| 5 | `test_a_name_removed_from_a_registrys_table_judges_the_files_the_commit_leaves_alone` (AC-259) | `citations/check.py:4646`: the configuration file ignored | `[] == [('E-CITE-NAM…', 'page.md')]` |
| 6 | `test_a_temporary_registrys_own_policy_spares_no_old_citation` (ADR-21.3) | `citations/rollout.py:240`: the condition on `cited_from` removed | `[] == [('E-CITE-FROM', 'page.md')]` |
| 7 | `test_a_first_read_in_a_clone_that_never_fetched_answers_from_the_ledgers` (AC-560): `brief`, `resolve`, `check`, `list`, `find`, `cites`, `citers` | `engine/engine.py:976`: only `brief` kept | `resolve`, `check`, `list`, `cites` and `find` fail. **`citers` still passes**: it follows another path, which I did not trace |
| 8 | `test_adopt_binds_no_row_that_holds_a_released_name` (AC-257) | `registries/names.py:983`: the refusal removed | `'E-NAME-DUPLICATE' == 'E-NAME-RELEASED'`: here another refusal still stops the act |
| 9 | `test_a_names_number_in_a_debt_file_blocks_nothing` (ADR-23.2.10, ADR-7.2) | `citations/check.py:5096`: the code added to `DEBT_EXCEPT` | `(1, [{'code':…}]) == (0, [])` |
| 10 | `test_a_count_a_branch_lowers_ignores_no_more_than_it_says` (AC-122) | `citations/ignore.py:163`: the default branch's count alone | `[] == [('E-CITE-UNK…', 'page.md')]` |

My first test for statement 7 did not catch its fault, and its two cases for finding 9 passed: the fetch from a local
remote ended before the question came. The test now holds the fetch back for a second.

## 3. Neighbours

Held by a test above:

- `tessr ledger purge` from a clone that did not fetch (finding 1), and a clear planned before the configuration came
  back but applied after.
- The column of names renamed, with no file moved (finding 4).
- A successor in another registry of a foreign scope (finding 5).
- A line that holds a form feed or U+2028 also breaks the patch (finding 7). CR LF does not. `fix`, `fix name` and
  `fix renumber` all share the fault.
- `resolve`, `list` and `find` with half an emoji (finding 10).
- The successor in a retired name's `next:` line is not quoted either (finding 13).
- `tessr status` says "no grandfathered entry or citation would be refused" when one would (finding 20).
- `mint --plan` and `mint --provisional` skip drafts too; the file registry is right (finding 21).

Seen, with no test, because I found no record that decides: questions 7 to 9.

## 4. Questions for the owner

1. **Successor in another registry (5).** What should `next:` say when a retired name was replaced by a decision, for
   example `ADR-1`? The record speaks only of "the successor's primary name". I would print its address.
2. **Older ledger (17).** Should the refused fetch leave the clone's view as it was? I would say yes: otherwise the warning
   that the ledgers were never fetched disappears.
3. **Notice (16).** ADR-22 line 104 says the list of unresolved ids is "never cut", line 153 and AC-202 say the notice is
   never longer than the note. The test follows the criterion. Will you correct line 104?
4. **Partial hint (19).** Does "never names what the whole answer would not" hold before the cut at 5 items? I would write
   that in the record and leave the code.
5. **Moved section (23).** Should `tessr fix renumber` record a move that no citation of your own tree needs? If not, the
   promise in ADR-24.2 for "every branch" must go.
6. **Records out of date (24, 25).** Will you correct ADR-24.2 (the test reads a fixture, not the guide) and ADR-14 (the
   Action does annotate, and judges twice)?
7. **Chain of successors.** The first name is replaced by a second, itself later replaced by a third. A citation of the
   first by number then gets "write the words you mean". Should it name the third?
8. **Row renamed before the act.** With `Gate` changed to `Portal` in the table first, `tessr retire --name Gate --by
   Portal` is refused `E-NAME-DUPLICATE`. ADR-23.2.6 allows that order for a registry's own names. Should it hold for a row?
9. **Bytes that are not UTF-8 on the command line.** `tessr brief $'\xff'` says that no engine answers (exit 2). Which
   refusal should it give?
10. **What the purge reads.** ADR-13.2 has it refuse a declared registry, but does not say that it fetches the default
    branch first, as it does for the clear. The test holds that no ledger is lost. Should the record say how?

## 5. Verified

**The trials.** The audit's own scripts V1 to V23 and V26, run as printed in its section 3, with `tessr` of `eac7a81`.
The decisive lines:

```
V4   ✓ 0 findings                                            (after the file moved; one finding before)
V5   next: write the name Ledger in its place                (TERM-2 was superseded by ADR-1 "Use Postgres")
V7   error: patch failed: a.md:1
V8   closed / 3 s: … did you mean: brief ADR-1.buy-the-rival "Buy the rival"
V10  43 s: … E-ENGINE-UNREACHABLE … ; TypeError: unhashable type: 'list' ; no reply, exit 1
V16  notice 4019 note 990
V20  E-CITE-FROM b.md:1:5 … "baselines":{"adr":"179ee17…"}    (179ee17 is the moved horizon)
V26  E-NAME-SHAPE lexicon#Valve: the name "C++" … ; "span":"Read\ncache"
```

**The purge**, in clone `w`, which did not fetch after clone `b` had declared `adr` again and pushed:

```
$ tessr ledger purge adr --confirm adr --digest ea9be727e11d3467
purge adr: landed
deleted refs/tessera/alloc/adr
```

**`tessr status` after the horizon moved**, then `tessr check --tree default`:

```
notice[shape]: adr: no grandfathered entry or citation would be refused
tessr: error[E-CITE-FROM]: b.md:1:5: b.md cites ADR-1, an entry of registry adr, …
```

**The new test files**, with the two tests that guard the layout and the criteria:

```
$ python3 -m pytest <the 11 new files> tests/system/test_layout.py tests/system/test_criteria_coverage.py
51 failed, 107 passed in 86.34s
$ python3 -m pytest tests/system/test_action.py tests/system/test_layout.py tests/system/test_criteria_coverage.py
180 passed in 63.73s
$ ruff check src tests tools ci
All checks passed!
$ tessr check --tree staged            (in a throwaway clone, with its own bare remote)
✓ 0 findings
```

To see the red tests: `python3 -m pytest tests/recovery/test_clear_live_ledgers.py`, and likewise for each file named above.

## 6. Inferred, not verified

- The difficulty of each repair, and the lines of the repairs marked "not tried" (4, 6, 12, 15, 18, the span of 26).
- That a repair marked "tried" breaks nothing else: I ran only the new tests on it.
- That the text the builder prints for 5 and 14 will satisfy the owner: the tests refuse the wrong text and choose no other.

## 7. Not covered

- The whole suite was not run, on this branch or on the trial repairs. The branch adds files, one test in
  `tests/system/test_action.py`, and helpers in `tests/support/installed.py`; it changes no existing test.
- Linux and Python 3.13 only: no Windows, no macOS. The two tests that hold a fetch use a shell script; their
  behaviour on Windows is unknown.
- Local mode (no remote) for the clear and the purge.
- The Action on GitHub itself: its steps ran as shell commands, and `action.yml` was read as text.
- The path by which `citers` passes in statement 7.
- Fixtures use the prefixes `DEC` and `WORD`, since this repository declares the default ones and reads its tests whole.
