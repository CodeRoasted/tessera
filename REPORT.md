# Red tests for the defects the audit of ADR-10 to ADR-24 proved

Tested: `main` at `eac7a81`, 2026-12-23. No file of `src/` changes on this branch. Every trial ran in a throwaway
repository with a local bare remote.

**Result.**

- **Findings.** I ran the trials of findings 1 to 23 and 26 again, and all of them reproduce. For 24 and 25 I read the
  files. In both, the record is out of date and the code is right, as the audit said.
- **Red tests.** 22 findings have at least one. With two neighbours, that is 56 failing cases. The other four have none: in
  19, 24 and 25 the record is to correct, and 23 waits for the owner.
- **Open points.** Of the 10 questions of the first version of this report, I decided nine (section 4). One is left to the
  owner: may `tessr fix renumber` record a move that no citation of your own tree needs?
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
| 1 | Reproduced. ADR-13.2, AC-462. | `test_clear_live_ledgers.py`: `test_the_clears_second_run_deletes_no_ledger_once_the_configuration_landed_again` (planned before, and after, it landed), `test_a_purge_deletes_no_ledger_once_its_registry_is_declared_again` (the same two). "the default branch declares adr again, and its ledger is gone" | `recovery/clear.py:113-164`, `recovery/purge.py:128` | Medium: the plan must read the remote's default branch, yet write no ref. Tried. |
| 2 | Reproduced. ADR-13.2, AC-461. | same file: `test_a_number_this_clone_saw_granted_is_not_granted_again_after_a_rewound_ledger_is_cleared`. `assert 'DEC-1' == 'DEC-4'` | `recovery/clear.py:390`; the right test is at `recovery/purge.py:162-163` | Easy. Tried. |
| 3 | Reproduced. ADR-13.2, AC-354. | same file: `test_the_clears_plan_names_a_retired_entry_whose_file_is_gone`, `test_the_clears_plan_names_a_retired_name`. "a reinstall cannot rebuild that DEC-2 replaced DEC-1: []" | `recovery/clear.py:405-438` | Easy. Tried. |
| 4 | Reproduced. ADR-23.2.3, ADR-23.2.4. | `test_names_withdrawn.py`: `test_a_withdrawn_name_stays_withdrawn_once_its_declaring_file_moved`, `test_a_withdrawn_name_stays_withdrawn_once_its_column_is_renamed`. "no act released the name, and the move brought it back"; `assert [] == [('E-CITE-NAM...', 'page.md')]` | `registries/names.py:430` | Medium: the history must be read with the files and column each commit declared. Not tried. |
| 5 | Reproduced. ADR-23.2.10, AC-432. | `test_naming_successor.py`: `test_a_successor_in_another_registry_is_never_read_as_a_name`, `test_a_successor_in_another_registry_of_a_scope_is_never_read_as_a_name`. "WORD-2 was succeeded by DEC-1; Ledger is WORD-1, which nobody named" | `citations/check.py:4306-4311`, `citations/scopes.py:1057-1068` | Easy. Tried against the wrong name only, before decision 1 added the right one. |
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
| 16 | Reproduced. ADR-22.2, AC-202. | `test_hints_silences.py`: `test_the_notice_is_never_longer_than_the_note_however_many_ids_do_not_resolve`. "a notice of 4019 bytes over a note of 990" | `foundation/notes.py:221` | Easy. Tried. See decision 3. |
| 26 | Reproduced, both halves. ADR-23.2.2, ADR-23.2.1. | `test_names_withdrawn.py`: `test_a_refused_alias_is_located_at_that_alias` (mint, adopt); `test_naming_successor.py`: `test_a_name_split_over_a_line_is_given_with_the_line_ending_its_file_holds`. `E-NAME-SHAPE` at `lexicon#Valve`, not `lexicon#C++`; `['Read\ncache'] == ['Read\r\ncache']` | `registries/names.py:810-826` and its four callers; `citations/naming.py:57` | Location easy, tried. Span medium, not tried. |

### Decided after the first version, or without a test

| # | Verdict | Test, or why none |
|---|---|---|
| 17 | Reproduced: the fetch logs `E-ALLOC-REGRESSION`, and the older ledger is then the clone's view, from which the hint answers. ADR-22.2.5, decision 2. | `test_hint_refused_ledger.py`: `test_a_ledger_older_than_the_one_this_clone_saw_is_not_what_the_hint_answers_from`. "the refused ledger is the clone's view all the same". Code: `registries/allocator.py:465-489`. Medium: the heads must be judged before the view moves. Not tried. |
| 19 | Reproduced: the partial hint names `ADR-5`, the whole one ends `(+1 not shown)`. | ADR-22 promises a part of the whole answer, and also fixes the cut at 5 items. Both cannot hold. Decision 4: the record. |
| 23 | Reproduced: `note.md` on the other branch is refused `E-CITE-IDENTITY` after the merge, and nothing told it where the section went. Code: `engine/service.py:3650-3655`. | AC-58 fixes the refusal that ADR-24.2 speaks against. Left to the owner. |
| 24 | Confirmed by reading: `tests/doors/test_cli_help.py:73` reads `tests/fixtures/short-help.txt`, and AC-283 names that fixture. | The later criterion decides against ADR-24.2. Decision 6: the record. |
| 25 | Refuted as a defect of the code: ADR-26 (line 4168) and UG-11 (line 55) describe the annotations and the two judgements. | ADR-14 (lines 71 to 73) is out of date. Decision 6: the record. |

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

Found by a trial, then decided: decisions 7 to 9.

## 4. Decisions

I took the simplest rule that keeps what the records promise. A decision the owner does not share is undone by changing
the test it names.

| # | Point | Decision | Why | Held by |
|---|---|---|---|---|
| 1 | Successor in another registry (5) | `next:` gives its address, `pub::` first for a scope. | A decision has an address and no name, and an address is how it is cited. | The two tests of finding 5, which now ask for the address |
| 2 | Older ledger (17) | The session's fetch leaves the view as it was, and the hint goes on saying that the clone never fetched. | ADR-22.2.5 says that it "fetches nothing". This decides for that fetch alone, not for `tessr system fetch`. | The test of finding 17 |
| 3 | Notice (16) | The bound wins: the list of unresolved ids is cut, with ` (+<k> more)`. | AC-202 tests it, and ADR-22 line 104 has no criterion. | The test of finding 16 |
| 4 | Partial hint (19) | The code stays. The promise holds before the cut at 5 items. | An answer that lacks a class cannot know how many places that class would take. | No test: nothing changes |
| 6 | Records out of date (24, 25) | The code stays. | A later criterion and a later record describe what it does. | No test: nothing changes |
| 7 | Chain of successors | `next:` gives the last one, the name that stands. | The brief already sends a reader to the last (ADR-10.2). A withdrawn name would be refused in its turn. | `test_a_name_replaced_twice_is_corrected_to_the_name_that_stands`, red: "write the words you mean". Code: `citations/check.py:4300-4313`, and the same function in `citations/scopes.py`. Easy, not tried |
| 8 | Row renamed before the act | The refusal stays: act first, then edit the row. | ADR-23.2.4 lists that refusal, and following its `next:` works (trial in section 5). | No test: nothing changes |
| 9 | Bytes that are not UTF-8 on the command line | Refused as an argument, never as an engine that does not answer. The code is the builder's choice; I would take `E-CLI-USAGE`. | The engine is alive, so the present message is false. | `test_cli_unreadable_argument.py` (`brief`, `resolve`), red: `E-ENGINE-UNREACHABLE`. Code: where the door reads its arguments, `doors/cli.py`. Easy, not tried |
| 10 | What the purge reads | It fetches the default branch for the plan and again for the confirmation, as the clear must. | Otherwise the refusal of a declared registry is read from an old copy. | `test_a_purge_deletes_no_ledger_once_its_registry_is_declared_again`, planned before and after |

**Text for the records.** I changed no record. These are the sentences I would write:

- ADR-22, line 104: replace "never cut" with "cut with ` (+<k> more)` where the notice would pass its bound".
- ADR-22, line 730: "It never names what the whole answer would not, read before the cut at 5 items."
- ADR-24.2, on the help texts: "the fixed help texts are held in `tests/fixtures/short-help.txt`, which
  `tests/doors/test_cli_help.py` compares".
- ADR-14, non-goals: drop "no GitHub annotations", and replace "one `check` per job" with "two runs of `check` per job, one for
  the exit code and one for the annotations".
- ADR-23.2.10: "for a retired Entry with a successor: the last successor that stands, by its name, or by its address when it
  is an entry of another registry".
- ADR-13.2, on the purge: "the plan and the confirmation each fetch the default branch".

### Left to the owner: question 5, the moved section (23)

May `tessr fix renumber` record a move that no citation of your own tree needs? ADR-24.2 promises that the moves tell
every citation "on every branch that merges the change". AC-58 has the command refused when no citation is broken in your
tree. Keeping either one takes back something decided in the other, so I left it aside, with no test.

**My recommendation:** keep the promise. Record the move when the section's title or body did change since the default
branch, and keep `E-RENUMBER-SOURCE` when it did not. The cost is one more read of the default branch, and a new sentence in
AC-58. The other choice is to strike "on every branch" from ADR-24.2: the author of the other branch then has to guess.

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
$ python3 -m pytest <the 13 new files> tests/system/test_action.py tests/system/test_layout.py tests/system/test_criteria_coverage.py
56 failed, 205 passed in 144.13s (0:02:24)
$ ruff check src tests tools ci
All checks passed!
$ tessr check --tree staged            (in a throwaway clone, with its own bare remote)
✓ 0 findings
```

To see the red tests: `python3 -m pytest tests/recovery/test_clear_live_ledgers.py`, and likewise for each file named above.

**The order that decision 8 keeps**: `Gate` is changed to `Portal` in the table first, then put back as `next:` says.

```
$ tessr retire --name Gate --by Portal --now          (the row already says Portal)
tessr: error[E-NAME-DUPLICATE]: lexicon#Portal: …
  next: declare another name, or remove the other declaration first; no number was allocated
$ tessr retire --name Gate --by Portal --now          (the row says Gate again)
TERM-1	retired "Gate"	(succeeded by "Portal")
$ tessr fix name                                      (the row now says Portal)
rewrote "Gate" -> "Portal" at p.md:1:5
$ tessr check --tree staged
✓ 0 findings
```

**`main` has moved** to `1c8aa0b` since. `git diff eac7a81 origin/main -- src/tessr` lists only pages under `manual/`, so I
did not run the tests again on it.

## 6. Inferred, not verified

- The difficulty of each repair, and the lines of the repairs marked "not tried" (4, 6, 12, 15, 17, 18, the span of 26, decisions 7 and 9).
- That a repair marked "tried" breaks nothing else: I ran only the new tests on it.
- That the label the builder prints for 14 will satisfy the owner: the test refuses the wrong one and chooses no other.
- That the trial repairs of 1 and 5 meet the assertions added since: I did not run them again.

## 7. Not covered

- The whole suite was not run, on this branch or on the trial repairs. The branch adds files, one test in
  `tests/system/test_action.py`, and helpers in `tests/support/installed.py`; it changes no existing test.
- Linux and Python 3.13 only: no Windows, no macOS. The two tests that hold a fetch use a shell script; their
  behaviour on Windows is unknown.
- Local mode (no remote) for the clear and the purge.
- The Action on GitHub itself: its steps ran as shell commands, and `action.yml` was read as text.
- The path by which `citers` passes in statement 7.
- Fixtures use the prefixes `DEC` and `WORD`, since this repository declares the default ones and reads its tests whole.
