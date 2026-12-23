# Tests of three mutation campaigns, gathered for one pull request

Base: `origin/main` at `1c8aa0b`; it moved during the session, and the branch was rebased on it. The branch holds two commits: the tests alone, then this report. **Open the pull request from the first commit**, not from the branch: the report is not part of it. No product code changed.

- **Kept:** all 48 tests of the campaigns, 43 as tests of their own and 5 as one assertion in a test that existed.
- **Added:** the two AC-448 cases, and three for true holes among the undecided citations mutants, one of which let a broken citation pass.
- **Settled:** 13 of the 40 questions, because a document already answers them: 6 more tests and 4 assertions or cases, and 2 that a test already covered. The other 27 carry a recommendation.
- **Proof:** 70 mutants, 70 red. On the branch, the 42 touched files and the two system files are green, but for 4 tests that cannot pass as root.
- **Time:** about 82 s more in a serial run.
- **One defect found on `main`**, not fixed: see below.

## Defect found on `main`

A refusal about another scope's document tells the reader to open their own. In a repository that declares the scope `pub` and has an `ADR-1` of its own:

```
$ tessr brief pub::ADR-1.zz
tessr: error[E-RESOLVE-SECTION]: pub::ADR-1.zz: ADR-1 resolves, its section does not, in scope pub at 7513e47dede3; …
  did you mean: tessr brief ADR-1.2
  next: correct the address, reading the entry first: tessr brief ADR-1
```

Run as printed, the `next:` opens the local `ADR-1`, another document. Both commands lost `pub::`. `tessr resolve` prints the same `next:`. I found no criterion that states it.

## Tests kept

"Changed" says what differs from the campaign's version. The four tests marked † lean on their criterion; see "Criteria" below.

### Registries, recovery, migrations

| Test | File | Without it, a user could meet | Changed |
|---|---|---|---|
| `test_a_name_two_registries_list_fails_the_projection_and_creates_no_ledger` | `registries/test_names_registries.py` | One name granted two numbers (AC-257 †) | Rewritten: the old one passed when nothing was written; this one asserts the refusal and its line |
| `test_ac107_a_history_lost_whole_releases_every_number_from_1_to_the_floor` | `recovery/test_reset.py` | Number 1 granted again after a reset | Shorter |
| `test_ac282_a_prefix_another_ledger_records_is_refused_at_global_prefix` | `citations/test_check_former_prefix.py` | The Global registry takes a withdrawn registry's prefix, and `check` exits 0 | Shorter: `check` alone |
| `test_ac273_the_plan_of_a_global_ledger_the_remote_lost_prints_the_push_that_restores_it` | `recovery/test_reset_global.py` | "nothing to do", or a crash, in place of the push that restores a lost Ledger (AC-273 †) | Smaller fixture |
| **New:** `test_ac448_a_name_any_head_records_released_stays_released_and_…` | `recovery/test_reset_global.py` | A released name comes back as retired when a reset joins two histories | An existing test, renamed; each history now releases what the other retires, so the order they are read in does not matter |
| **New:** assertion in `test_ac448_a_name_retired_with_two_successors_…` | `recovery/test_reset_global.py` | The plan reports a conflict on a name with one successor | |
| `test_ac277_a_retirement_drafted_in_the_former_prefix_is_recorded_after_the_prefix_change` | `registries/test_drafts.py` | A drafted retirement is silently lost | Shorter |
| `test_ac462_the_second_run_reads_the_configured_remote_never_a_mirror_ahead_of_it` | `registries/test_converge_never_twice.py` | `clear` prints a mirror's commit as the horizon (AC-462 †) | Shorter |
| `test_ac461_a_ledger_that_only_recorded_a_new_prefix_adds_no_counter` | same | `clear` records a counter for a Ledger that granted nothing | Shorter |
| `test_ac461_a_reinstall_names_where_a_counter_of_one_comes_from` | same | A reinstall does not say where its counter comes from | Shorter |
| Assertion in `test_ac462_the_first_run_moves_nothing_…` | same | The way back that `clear` prints is wrong | Was a test |
| `test_ac39_a_row_no_key_of_the_file_names_is_refused_missing` | `registries/test_entries_owners.py` | `adopt` of a missing row exits 0 | Shorter |
| `test_ac25_a_staged_file_another_clone_adopted_meanwhile_is_moved_with_git_mv` | same | `mv` advised where only `git mv` works | Shorter |
| `test_ac131_a_template_without_a_directory_part_leaves_the_files_beside_each_entry` | `migrations/test_move.py` | `registry move` moves files that are no Entry | Shorter |
| `test_move_leaves_a_link_to_the_storage_directory_when_the_directory_stays` | `migrations/test_move_links.py` | `registry move` crashes on a link to a directory (AC-131 †) | Rewritten on that file's fixture |
| Assertion in `test_ac29_retire` | `registries/test_entries.py` | Once a retired Entry's file is deleted, `check` and every `brief` end in `E-ENGINE-INTERNAL` | Was a test; it now asserts `check`, where the fault really shows |
| `test_ac29_a_drafted_retirement_reads_as_retired_where_no_global_registry_is_declared` | same | Resolving that Entry ends in `E-ENGINE-INTERNAL` | Shorter |
| `test_ac30_an_unregistered_file_staged_beside_a_storage_change_is_refused_after_a_committed_relink` | `registries/test_entries_relink.py` | An unregistered file goes unrefused | Shorter |
| Assertion in `test_ac277_a_text_keyed_row_an_adopt_line_names_is_a_draft_in_every_clone` | `registries/test_drafts.py` | The provisional id that `mint` just printed does not resolve | Was a test |
| `test_ac127_a_removed_file_names_its_removing_commit_after_a_later_commit_of_its_directory` | `registries/test_entries_temporary.py` | The wrong commit is named as the one that removed an Entry | Shorter |
| Assertion in `test_ac316_lines_outside_the_block_are_kept_and_a_removed_line_comes_back` | `doors/test_cli_merge_union.py` | A stray carriage return in `.gitattributes` | Was a test; the old assertion read text, which hides it |

### Engine, foundation, doors, config

| Test | File | Without it, a user could meet | Changed |
|---|---|---|---|
| `test_ac99_a_call_the_open_door_would_refuse_answers_that_the_door_is_closed` | `doors/test_mcp.py` | A closed MCP door still tells which Entries exist | |
| Assertion in `test_ac245_past_what_one_selector_watches_…` | `engine/test_engine_availability.py` | Windows: after enough connections come and go, new ones are never answered | Was a 49-line test that leaned on sleeps and a fake selector |
| `test_an_engine_whose_port_refuses_the_connection_is_said` | `doors/test_hint.py` | The prompt hook prints nothing while an engine starts | |
| `test_tokens_that_name_every_record_of_two_folders_bind_neither` | `config/test_declare_evidence.py` | `init` proposes one prefix for two folders | |
| `test_a_held_prefix_that_links_bind_says_which_folder_they_name_and_as_what` | same | The `held:` line swaps folder and prefix | |
| `test_a_lazy_fetch_that_moves_nothing_answers_a_landed_entry_as_a_stated_fetch_does` | `engine/test_service_above_view.py` | "never allocated" and "it may have been granted" in one finding | |
| `test_a_declared_template_is_kept_when_a_challenger_numbers_as_many_files` | `config/test_detect.py` | `setup detect` rewrites a declared file name for no gain | |
| `test_ac43_init_refuses_a_name_the_drafted_template_refuses_at_its_path` | same | `init` ends in `E-ENGINE-INTERNAL` | Its file names changed: this repository's gate read them as citations |
| `test_a_name_is_located_at_its_line_in_an_array_that_writes_a_blank_before_its_commas` | `registries/test_names_registries.py` | `check` crashes on legal TOML | |
| `test_a_name_is_located_at_its_line_below_a_title_that_holds_an_escaped_backslash_and_quote` | same | The same crash, from a title | |
| `test_an_unknown_option_that_carries_its_value_is_refused_as_any_unknown_option_is` | `doors/test_cli_usage.py` | `tessr status --frob=x` ends in a Python traceback | |
| `test_the_find_tool_takes_the_least_offset_and_max_results_its_schema_allows` | `doors/test_mcp_find.py` | An agent's valid `find` is refused | |
| `test_ignoring_case_makes_no_punctuation_match_another` | `foundation/test_pattern.py` | `find --regex 'a@b'` returns wrong hits | |
| `test_a_pattern_whose_expanded_size_is_the_cap_is_accepted_and_one_more_is_refused` | same | A pattern of exactly the cap is refused | |
| `test_a_file_ending_in_blanks_with_no_line_end_is_edited_and_keeps_them` | `config/test_config_editor.py` | `setup detect` crashes on such a configuration | |
| `test_a_hangul_heading_has_the_same_anchor_on_every_python` | `foundation/test_slug.py` | Links to Korean headings break on Python 3.13 and later | |
| `test_tessr_brief_answers_at_the_first_character_of_a_documents_first_line` | `doors/test_lsp.py` | An editor's request on the first line is refused | |
| `test_ac570_a_file_of_the_engine_s_own_version_is_not_said_to_be_newer` | `engine/test_kbservice_rows.py` | A knowledge base of the same version is called newer | |
| `test_another_schema_is_the_one_error_of_a_file_holding_a_key_this_schema_does_not_know` | `config/test_config.py` | A wall of errors in place of "set the schema" | |
| `test_a_folder_of_dated_files_alone_reads_each_as_a_date_under_the_template_kept` | `config/test_detect_reads_a_template.py` | Dated files are not said to be dates | |
| `test_the_log_names_the_engine_once_however_many_requests_it_answers` | `doors/test_doorlog.py` | An `engine` line in the log at every request | |

### Citations

| Test | File | Without it, a user could meet | Changed |
|---|---|---|---|
| **New:** `test_ac53_a_citation_written_after_the_own_scope_takes_its_meaning_from_its_own_line` | `citations/test_identity.py` | **A broken citation passes**: `check` exits 0 because the line above was edited later | |
| **New:** `test_ac219_the_last_number_granted_moved_and_edited_names_relink_and_no_fetch` | `registries/test_entries_owners.py` | `check` advises a fetch that changes nothing, in place of `tessr relink` | |
| **New:** `brief`, in `test_ac429_an_unknown_foreign_address_and_an_unfetched_scope_are_refused` | `citations/test_scopes_reads.py` | `brief` of an unknown number in another scope ends in `E-ENGINE-INTERNAL` | |
| `test_ac523_a_directive_at_the_start_of_its_line_takes_out_the_next_one` | `citations/test_directives.py` | An exempted citation is refused (AC-523, see "Criteria") | |
| `test_ac504_a_long_passage_whose_match_is_near_its_start_is_cut_from_its_first_line` | `citations/test_find.py` | `find` shows an empty hit | |
| `test_ac499_the_global_registrys_row_counts_a_name_whose_row_is_gone` | same | Such a name is missing from `find`'s counts | Shorter |
| `test_ac499_a_word_held_in_several_parts_of_an_entry_counts_each_part_once` | same | `find` counts 3 parts where there are 9 | |
| `test_ac352_a_prefix_declared_again_before_its_ledger_names_every_number_its_floor_frees` | `citations/test_horizon.py` | The list of freed numbers is incomplete | |
| `test_ac69_a_registry_of_one_id_expects_an_id_up_to_that_one` | `citations/test_resolution.py` | A registry of one id is said to have none | |
| `test_ac156_a_global_number_is_offered_with_the_name_its_row_declares` | `citations/test_suggestions.py` | A suggested number comes without its name | |
| `test_ac199_a_block_of_exactly_one_page_names_no_next_page` | `citations/test_brief.py` | `next:` leads to an empty page | Shorter |

## Tests dropped

No hole was dropped. Five campaign tests no longer stand alone, because one assertion in an existing test catches the same fault for almost no time: the rows marked "Was a test", for AC-462, AC-29, AC-277, AC-316 and AC-245. The old versions of the rewritten ones are gone too.

One of my own is dropped: an unknown name on a file's first line (mutant 65). An existing AC-434 test already catches it.

## Criteria: do they say what the test asserts?

- **AC-257 †**: only its title says that a name is never granted twice. The refusal at the Ledger's creation is stated by no criterion. A sentence in AC-259 would fix that.
- **AC-131**: the template case is stated ("`--template` alone moves only the Entry files"). The link to a directory † follows from it but is not written.
- **AC-462 †**: it says that the horizon printed is "the commit it read". That this is never a mirror's is my reading.
- **AC-273 †**: written for an ordinary registry, applied here to the Global one.
- **AC-523**: every example has a comment mark before the directive. A directive at the first column of a plain text file is not shown.

## Undecided citations mutants

I judged the 24 undecided mutants of the six files, and the 9 that no test had been run against.

| Verdict | Count | Mutants |
|---|--:|---|
| Killed by a test that already existed, and that the campaign had not run on them | 19 | 48, 50, 56, 57, 60, 61, 63, 65, 137, 140, 143, 144, 146, 151, 278, 285, 328, 334, 335 |
| True hole, now tested | 3 | 66, 281, 336 |
| Settled by the guide, now tested | 1 | 286 |
| No document answers: a question below | 4 | 38, 331, 332, 339 |
| Equivalent, by reading | 3 | 55, 274, 291 |
| Still undecided: I found no effect a user would see | 3 | 52, 145, 338 |

- 274 guards against two retired Entries that succeed each other. `tessr retire` refuses to write that, and a Moves file that holds both as drafted lines is refused `E-DRAFT-CONFLICT`: I ran both.
- 145: I ran a file whose name holds quotes, renamed and not; the verdicts did not change.

## The mutation tool: left out

None of the three can be run with one command. Each needs a map of the tests that reach each line, made by a hook installed in the interpreter's own packages. The simplest tool, the citations one, does not include the script that makes its map; the `reach.py` of the first campaign was never run as committed. A contributor would maintain several hundred lines to use them once. And this pull request holds tests alone.

If you want one later, a single file that takes a line and a test, and says whether the test notices the change, would do most of the work: that is how the proofs below were made.

## Questions settled without you

**The rule I used:** when a document of this repository already says what must happen, that is the contract, and the test cites it. The campaigns had searched the criteria alone. 13 of the 40 questions are answered that way.

| Behaviour | Where it is said | Test, red on its mutant |
|---|---|---|
| A horizon past the clear's commit frees the counter | RUL-158.4 | **New:** `test_a_horizon_moved_past_the_clear_frees_the_counter_too` |
| A second reset lists the numbers already released, and releases none again | UGD-18.13 | Assertion in the new AC-107 test |
| A registry's first row in the Global Ledger records the blob of its `names` line | UGD-12 | Assertion in `test_the_landed_global_registry_converges_to_its_projected_creation` |
| An active row with no locator makes the Ledger unreadable | ADR-34.2.5 | A test that existed: `test_an_entries_line_that_is_not_…[no locator]` |
| The ignore list takes `E-ENTRY-UNBOUND`, `E-CITE-SECTION` and `E-CITE-RELEASED` | UGD-7.3.7.2 | **New:** `test_ac122_the_list_takes_an_unbound_entry_a_section_and_a_released_number` |
| `setup declare` refuses `registries = { … }` with `E-CONFIG-LAYOUT` | UGD-2.10 | **New:** `test_declare_refuses_registries_written_as_one_inline_table` |
| A title of 80 characters is valid | UGD-15.7 | **New:** `test_a_title_of_80_characters_is_taken_and_one_of_81_is_not` |
| 60 seconds reads `1 min` | UGD-21, section 22.1 | One more case in the AC-269 duration test |
| With `--json`, one error is an object | UGD-20 | Assertion in `test_ac378_resolve_and_brief_of_a_section_refuse_with_the_forms_finding` |
| The MCP log names the client a modern session reports | UGD-6.2 | **New:** `test_a_modern_mcp_session_logs_the_client_its_meta_names_and_an_engine_error_as_failed` |
| An engine's internal error is logged `failed` | UGD-5.2.2 | The same test |
| A path that holds a space is logged as it reads | UGD-5.2.1 | **New:** `test_a_path_that_holds_a_space_is_logged_as_it_reads` |
| One closed connection gets its line in the engine's log | UGD-21, section 22.3 | A test that existed: `test_ac281_the_unadmitted_closures[1]` |

The report commit stays on this branch, because you asked for `REPORT.md` at its root. The pull request starts from the tests commit, so it holds tests alone.

## Questions for you, each with my recommendation

I found no document that answers these 27, and a new criterion is yours to grant. In every one I recommend writing down what `main` does today, which I read in the code and did not run. None blocks the pull request.

**A. Could hide a lost or doubled number**

1. `recovery/reset.py:364`: may a reset's floor fall below the number before the counter's start? **No**, but UGD-18.9 lists five witnesses and not this one: add it there.
2. `recovery/reset.py:206`, `recovery/purge.py:117`: are `E-RESET-MOVED` and `E-PURGE-MOVED` promised when refs move while the plan is being read? **Yes.** AC-105 promises it only between the plan and the apply.
3. `registries/drafted.py:136`: is a `retire` or `restore` line that names an id never granted a finding? **Yes**, `E-MOVES-LINE`, as for `relink` in AC-28.
4. `migrations/migrate.py:204, 260, 266, 269, 276`: should AC-126 state the other `E-MIGRATE-FORM` refusals? **Yes**, all five: each keeps a document's text in its own row.
5. `registries/entries.py:539`: must a deleted file never be reported as a move? **Yes.**
6. `registries/adoption.py:817`: must a taken number be reported when it is one of several refusals? **Yes**: report every refusal that applies.
7. `engine/service.py:1486`: is `ledger reset --floor 0` valid? **Yes.** Its message says "an integer >= 0", and a floor can only raise the counter.
8. `recovery/purge.py:227`: may a purge plan raise a floor and also print "no number granted: no floor written"? **No, never both.**
9. `registries/history.py:83`: what must a blob missing from the clone produce? **`E-GIT`, naming `git fsck`**, never an answer computed without it.
10. `registries/drafted.py:266`: must `E-DRAFT-CONFLICT` state the true reason? **Yes.**
11. `registries/entries.py:1217`: which file must the `next:` of `E-ENTRY-UNBOUND` name? **The one candidate that can be the Entry**, and none when there are several.
12. `recovery/restore.py:142`: which of several ended names must the `next:` name? **The first in the record's order.**

**B. Could misjudge a citation**

13. `citations/naming.py:176`: is a name that touches a code span a Citation? **Yes**: the span takes out its own characters and no others. Read this one with care, since a retired name there would otherwise pass unseen.
14. `migrations/move.py:268, 269`: what must `E-MOVE-IDENTITY` say for an Entry that is not UTF-8? **That the file must be made valid UTF-8 and committed first.** AC-212 states the refusal, not its words.

**C. Could end in an internal error, or refuse something valid**

15. `config/detect.py:1192`: `citations = { … }` written inline. **Refuse it with `E-CONFIG-LAYOUT`**, as UGD-2.10 does for `registries`.
16. `citations/scopes.py:691`: another scope's configuration has a defect other than its schema number. **Its citations are unverified, with one notice that names the defect**, as AC-428 says for the schema.
17. `foundation/pattern.py:319`: is `[a-a]` a valid pattern? **Yes.**
18. `engine/engine.py:1333, 1337`: must a client always be able to read a refusal, with a body of exactly the cap, or one that pauses for over 1 s? **Yes, up to and including the cap, within the engine's own wait.**

**D. What a person reads**

19. `citations/check.py:3622`: with exactly 20 children, may the message end with "and 0 more"? **No.** It may be too small to be worth a sentence.
20. `citations/suggestions.py:296`: does a padded number of the Global registry get its name in "did you mean"? **Yes**, as AC-156 says of the others.
21. `citations/scopes.py:995`: where does a definition lead when the heading is the file's last line? **To the heading**, as for any line.
22. `config/detect.py:541`: when must `setup detect` print "would have no address under the proposal"? **Only when it changes the declared form.**
23. `doors/cli.py:4252`: how does the coverage of one document read? **`1 numbered, RFC-1`.**
24. `doors/completion.py:187`: does completion propose options after one operand too many? **No.**
25. `registries/attributes.py:78`: which line endings does the block take in a file with CRLF lines? **CRLF.**
26. `doors/doorlog.py:334`: in which encoding is a typed confirmation read? **The terminal's, else UTF-8.**
27. `citations/scopes.py:1192`: which error do `resolve` and `brief` give for a scope the configuration does not declare? **`E-CITE-SCOPE`**, as `check` does.

The defect found on `main` also needs your decision. I recommend that every command printed in a refusal about another scope keep that scope: `tessr brief pub::ADR-1`.

Seen once by the first campaign and not checked here: after a merge and a prefix change, `fix --plan` offered an address that a `section` line sends elsewhere. If real, it is a defect of `main`.

## Text of the pull request

> **Tests for the holes three mutation campaigns found**
>
> Three campaigns changed the code one point at a time and looked for changes the suite let through. This adds a test for each hole found, in the file of its subject. Tests alone: no product code, no document.
>
> - The gravest: a name granted twice, number 1 granted again after a reset, a broken citation that passes, a closed MCP door that still answers.
> - 51 new tests, and 11 existing ones that now check more.
> - Each was run against the change it guards against: 70 changes, 70 failures.
> - About 82 s more in a serial run of the suite.

## Verified

- **Red on its mutant.** Each of the 57 mutants was applied alone in a private copy and its test run there, `57 red 57`, then `15 red 15` for the settled questions, 2 of them on tests that existed.
- **Green on the branch.** `python3 -m pytest -q -p no:cacheprovider -n 4 --dist worksteal` over the first 37 touched files, `tests/system/test_layout.py` and `tests/system/test_criteria_coverage.py`: `4 failed, 1583 passed, 8 skipped in 858.53s`.
- **The 4 failures are not from this branch.** They are the AC-271 tests in `test_doorlog.py` that make the log unwritable, which root ignores. Same command on plain `main`: `4 failed`. On this branch as an ordinary user: `4 passed`.
- **After the later edits**, `test_find.py` with the two system files: `173 passed in 62.50s`. The files changed for the settled questions, with `test_suggestions.py` and the two system files: `4 failed, 403 passed, 2 skipped in 160.77s`, the same 4.
- **`ruff check src tests tools ci`**: `All checks passed!`
- **`tessr check --tree HEAD`**, in a throwaway clone of a local mirror, on each of the two commits: `✓ 0 findings`, exit 0. Its first run refused four tokens in the new tests, `E-CITE-SCOPE` and `E-CITE-SECTION`, which would have failed the pull request's gate; I reworded them.
- **Time**, serial, each file's fixtures built from cold: the added and changed tests took 124.4 s, and the changed ones already took 46.0 s on `main`. I then cut one of them from 5.1 s to 1.6 s, which leaves about 75 s added. The settled questions add about 7 s more. The slowest are two AC-448 cases: as tests of their own they took over 9 s each, so I folded them into tests that already build that fixture, where they add 1.7 s and 0.4 s. The slowest new test alone takes 6.7 s, and 0.7 s once another test has built its fixture.
- **The defect on `main`**: run on the scopes fixture; the output is above, shortened where it says `…`.

## Inferred

- What a user would meet is shown by the failing test where the test runs a command. For the tests of `test_pattern.py`, `test_slug.py`, `test_declare_evidence.py`, `test_config_editor.py`, `test_kbservice_rows.py` and the AC-245 assertion, which work below a command, it is argued.
- The equivalent mutants 55 and 291 are judged by reading alone.
- The order of the questions, and what each could lead to, are my judgement from the reports and the code.

## Not covered

- The whole suite was not run, nor were the tests marked `slow` elsewhere, nor anything on Windows or macOS. Only Python 3.13 was used.
- 8 tests were skipped here: two need Windows, two a user other than root, two `fish` or `zsh`, one Python 3.12, one a higher limit on open files.
- The undecided mutants of the other citations files, and those of the two other campaigns, were not judged.
- `private/` is not in this repository, so what reads it was not seen.
