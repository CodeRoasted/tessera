# The hint's tests, adapted to the answered contract

Branch `claude/hint-contract-test-adapt-s84a2h`, from the red tests at `4cba59df`, with `contract/hint-less-noise-2` at
`fd9ecde1` merged without a conflict. It changes tests and this file only: no product code, no document, no registry.

**Every clause of the four draft criteria and of AC-201, AC-333 and AC-334 that needs no recorded session has a test,
bound by a `# refs:` line.** On the branch 122 of these tests fail because the behaviour is not built, and 279 pass.
Against a throwaway prototype all pass but one: `find --follow`, which the prototype does not build. I planted 143
faults in that prototype, one at a time. All are caught; four got through at first, and the tests now catch them.

## The contract against your lines

No contradiction. Each line of your request that names an expected answer is what `fd9ecde1` says.

Two facts differ from what the request supposes:

- **AC-333's clause on the smallest bounds is already met.** It is marked "decided, not built", yet its new test passes
  on the branch with no product code. The mark can go.
- **AC-333's clause on the queries of AC-511 cannot pass with the hint alone.** It needs `find --follow`, which is
  another build. Its test is red and will stay red after the hint is built, so the builder must not wait for it.

## For the owner alone

**May the native test be pushed to a branch of its own?** You asked for that branch, and also that this session push its
own branch alone. Only you can lift that limit, so I did not push it. I recommend that you publish it: `git push origin
9c6d95b:refs/heads/claude/hint-native-red-test`. That commit is in this branch's history and holds
`test_hints_native.py` with the contract merged. Nothing else waits for it.

## Decided here

**Unresolved ids take no room from an agent's pointers.** ADR-22.2.6 promises that they leave before the note is fitted,
but the request it describes names no source, and `given` is left out when nothing was given. I decided to test the
promise and not the means: an agent's message prints the same bytes with twenty unresolved ids as without them. How the
engine learns the source is the builder's choice. A field beside `given` is enough, and no test refuses one. On the
prototype, a build that keeps the room prints no note at all, with five pointers lost.

## What changed

| File | Change |
|---|---|
| `test_hints_native.py` | out of this branch (see the question above) |
| `hint_reference.py`, `test_hints_sections.py`, `test_hints_long_prompt.py` | a repeated title word counts once; a prefix is declared in its own case only |
| `test_hints_any_prompt.py` | `dec-` with 40 digits or more gives no item, through the command, the MCP door, the hook and an import |
| `test_kbservice_hint.py` | `dec-4`, `dec-5` and `dec-1.1` give no item |
| `test_kbservice_import.py` | `adr-2` gives no item; a foreign title is `null` over the import and the scope's own in the clone |
| `test_hint_given.py` | `given` is a list of strings, each line as its note holds it, `- ` included, and once |

Added, from your list:

- `rul-3` prints nothing;
- `RUL-003` and `pub::RUL-003` print what `RUL-3` prints, under both cite policies;
- `pub::RUL-90` prints nothing where `pub` was never fetched;
- the notices for `RUL-90` and `pub::RUL-90`;
- a title that repeats a word, for an Entry and for a section;
- a request with no `given`, in four states.

Added, because a clause had no test or its test let a fault through:

- drafts 3 and 4: unresolved ids take no room from an agent's pointers;
- AC-333: the smallest bounds, each `next_offset` read on to its end; the queries of AC-511;
- AC-334: a view that withholds `ADR-1` answers as a tree where `ADR-1` was never minted;
- draft 5: `RUL-4`, which `pub` lacks while `PRUL-4` is one letter away, offers no near item. A fault survived without
  it;
- AC-201: an address in quotes is read as one. Two spelling tests of AC-551 are bound to AC-201 too.

43 existing tests that carried AC-201, AC-333 or AC-334 in their names, or proved one of their clauses with no binding,
now have a `# refs:` line instead. Their assertions did not change.

## Verified

```
$ pytest -n 3 <the 20 test files this branch adds or changes, but test_mcp.py>       on the branch
119 failed, 279 passed in 579.61s

$ pytest -n 3 test_hints_scopes.py test_hint_given.py test_hint_subagent.py          on the branch, after their last edit
45 failed, 11 passed in 93.29s

$ pytest -n 3 tests/doors/test_hint_messages.py                                      after its last test was added
23 failed, 7 passed in 21.99s           on the branch
30 passed in 19.28s                     on the prototype

$ pytest -n 4 <the same 20 files>                                                    on the prototype, before that last test
1 failed, 397 passed in 335.01s
FAILED test_kbservice_find.py::test_every_query_that_follows_a_citation_answers_over_the_import_as_in_the_clone

$ pytest -n 4 tests/doors/test_mcp.py -k "hint or text_of_400000"
1 failed, 9 passed in 22.84s                                                          on the branch
10 passed in 22.04s                                                                   on the prototype

$ pytest tests/system/test_criteria_coverage.py tests/system/test_layout.py          on the branch, at the end
82 passed in 60.44s

$ ruff check src tests tools ci
All checks passed!

$ tessr check                                          in a throwaway full clone of this branch that cannot push
✓ 0 findings
```

The gate that was red for the earlier tester, on criteria marked not built that have a test, is green: the contract
dropped those marks.

Failures by file on the branch, the same three counts in both runs for the files run twice: `test_hint_given` 25,
`test_hint_messages` 23, `test_hints_scopes` 13, `test_hints_common_words` 12, `test_hints_long_prompt` 12,
`test_hint_subagent` 7, `test_hints_any_prompt` 7, `test_hints` 5, `test_hints_unresolved` 4, `test_kbservice_hint` 4,
`test_kbservice_import` 4, `test_hints_anchor` 2, `test_kbservice_equality` 2, `test_hints_sections` 1 and
`test_kbservice_find` 1.

**One test failed for a reason I did not find.** The `slow` case of
`test_an_agents_message_no_answer_reached_prints_nothing_where_a_typed_one_says_why` failed three times while four
suites ran at once, under two faults that do not touch it. It passed alone with one of those faults, in 5 quiet repeats,
in 4 repeats beside ten busy processes, and in the final run. Treat a lone failure of it as doubtful.

### The prototype

It exists only in this session's scratch space and was never on the branch. It changes about 300 lines in seven files of
`src/tessr`: the hint's matcher, the note, the hook door, the engine's route and service, and the two parts that serve
an import. It covers the common-word rule, the stretch, the lookup in fetched scopes, the source of a message, `given`,
the trial's `--subagent` and the lifted input bound. It does not build `find --follow` or the native part. It is not a
model to copy: I wrote it to test the tests.

### One fault per clause

Each row is one fault, planted alone, with the first bound test that failed. The run stopped at the first failure, so
other tests may catch it too. The test files are `test_hints*.py`, `test_hint*.py` and `test_kbservice_*.py`.

Four faults got through at first, and I strengthened the tests until they failed:

- a near item of this clone offered for an id the scope lacks: `RUL-4` was added;
- a file the hook writes beside the transcript, and one under the git directory: the test's warm-up wrote them before
  the comparison began, so it now compares from before the first hook;
- a trial hook that reads the transcript once and gives up: the test now writes the row 300 ms after the hook first
  opens the transcript, not after its process starts.

Seven more faults changed nothing the prototype does, so they proved nothing. I replaced each with one that does. The
table holds the replacements.

**AC-draft-dfc1fc-3**

| Fault | Caught by |
|---|---|
| a change of state asks the engine | `test_a_tasks_change_of_state_prints_nothing_and_asks_the_engine_nothing` |
| `<result>` inside a line counts | `test_a_tasks_change_of_state_prints_nothing_and_asks_the_engine_nothing` |
| report is a change of state | `test_an_agents_message_prints_its_new_pointer_alone_with_its_notice` |
| `<agent-message ` is read as typed | `test_an_agents_message_prints_its_new_pointer_alone_with_its_notice` |
| `<cross-session-message ` is read as typed | `test_an_agents_message_prints_its_new_pointer_alone_with_its_notice` |
| the unresolved line is printed | `test_an_agents_message_prints_its_new_pointer_alone_with_its_notice` |
| a tag on the second line counts | `test_a_typed_message_keeps_the_whole_answer` |
| the no-answer line is printed | `test_an_agents_message_no_answer_reached_prints_nothing_where_a_typed_one_says_why` |
| an unknown tag is an agent | `test_a_typed_message_keeps_the_whole_answer` |
| unresolved ids take the room of pointers | `test_unresolved_ids_take_no_room_from_the_pointers_of_an_agents_message` |
| no notice | `test_an_agents_message_prints_its_new_pointer_alone_with_its_notice` |
| the partial line is printed alone | `test_an_agents_message_prints_no_partial_line_while_the_engine_reads_the_tree` |
| the partial line follows an item | `test_an_agents_message_prints_no_partial_line_while_the_engine_reads_the_tree` |
| other doors silent too | `test_the_other_doors_answer_a_text_that_begins_with_a_tag_as_the_text_without_it` |
| the hook exits 3 | `test_a_tasks_change_of_state_prints_nothing_and_asks_the_engine_nothing` |

**AC-draft-dfc1fc-4**

| Fault | Caught by |
|---|---|
| `given` is ignored | `test_an_agents_message_leaves_out_what_an_earlier_note_gave` |
| a name already given is given again | `test_an_agents_message_leaves_out_what_an_earlier_note_gave` |
| fitted before given leaves | `test_what_was_given_leaves_before_the_note_is_cut_to_its_bounds` |
| ambiguous given again | `test_an_ambiguous_item_is_given_once` |
| the summary row is passed over | `test_a_compaction_makes_a_given_pointer_new_again_by_either_sign` |
| path starts at the last row | `test_an_agents_message_leaves_out_what_an_earlier_note_gave` |
| a row with no parent is passed over | `test_a_compaction_makes_a_given_pointer_new_again_by_either_sign` |
| rewound branch counts | `test_a_note_on_a_branch_the_user_rewound_does_not_count` |
| any clone counts | `test_a_note_counts_for_the_clone_its_row_leads_to` |
| other hook counts | `test_a_notes_text_quoted_elsewhere_does_not_count` |
| quoted text counts | `test_a_notes_text_quoted_elsewhere_does_not_count` |
| a cut last row loses the transcript | `test_a_transcript_whose_last_row_is_cut_is_read_from_the_rows_before_it` |
| typed message holds back | `test_a_typed_message_gets_again_what_an_earlier_note_gave` |
| `- ` is cut from the lines sent | `test_an_agents_message_leaves_out_what_an_earlier_note_gave` |
| unreadable transcript is fatal | `test_a_transcript_that_says_nothing_withholds_no_pointer` |
| given sent empty | `test_the_request_holds_no_given_when_no_note_gave_an_item` |
| given lines repeated | `test_the_request_holds_each_item_line_once_as_its_note_holds_it` |
| the whole note is sent | `test_the_request_holds_each_item_line_once_as_its_note_holds_it` |
| other text sent | `test_the_request_holds_the_item_lines_and_no_other_text_of_the_transcript_and_no_file_changes` |
| a file beside the transcript | `test_the_request_holds_the_item_lines_and_no_other_text_of_the_transcript_and_no_file_changes` |
| a file under the git directory | `test_the_request_holds_the_item_lines_and_no_other_text_of_the_transcript_and_no_file_changes` |
| only some of the given lines are sent | `test_what_was_given_leaves_before_the_note_is_cut_to_its_bounds` |

**AC-draft-dfc1fc-5**

| Fault | Caught by |
|---|---|
| another tool's id is named unresolved | `test_an_id_of_another_tool_gives_no_output_and_changes_no_answer` |
| `RUL-3` offers no `PRUL-3` | `test_an_undeclared_prefix_one_letter_away_gives_a_near_item_or_nothing` |
| the scope's title is missing on a bare id | `test_a_bare_id_one_scope_holds_gives_the_scopes_document` |
| a near item stands in place of the scope's | `test_a_bare_id_one_scope_holds_gives_the_scopes_document` |
| the title is missing on `pub::RUL-3` | `test_a_bare_id_one_scope_holds_gives_the_scopes_document` |
| `DEC-9` is not looked up in the scope | `test_a_bare_id_one_scope_holds_gives_the_scopes_document` |
| `DEC-4` and `DEC-5` are looked up in the scope | `test_a_number_granted_here_once_is_never_looked_up_in_a_scope` |
| `RUL-90` prints nothing | `test_an_id_no_scope_holds_is_named_with_the_scope_that_declares_its_prefix` |
| `pub::RUL-90` prints nothing | `test_an_id_no_scope_holds_is_named_with_the_scope_that_declares_its_prefix` |
| `RUL-003` is not read | `test_leading_zeros_never_hide_a_scopes_document_whatever_its_cite_policy` |
| absent in the scope offers near items | `test_an_id_no_scope_holds_is_named_with_the_scope_that_declares_its_prefix` |
| `pub::RUL-003` is not read | `test_leading_zeros_never_hide_a_scopes_document_whatever_its_cite_policy` |
| `rul-3` is named unresolved | `test_a_scopes_prefix_in_another_case_prints_nothing` |
| `DEC-90` is said to be absent from the scope | `test_an_id_neither_holds_of_a_prefix_declared_here_reads_as_with_no_scope` |
| one of two scopes is named | `test_a_second_scope_that_does_not_hold_the_id_changes_only_what_is_said_of_an_id_none_holds` |
| the first of two scopes wins | `test_an_id_two_scopes_hold_gives_one_ambiguous_item_with_both` |
| ambiguous when a second scope only declares | `test_a_second_scope_that_does_not_hold_the_id_changes_only_what_is_said_of_an_id_none_holds` |
| a scope never fetched is said to lack the id | `test_a_scope_never_fetched_is_not_read_and_nothing_reaches_the_network` |
| a foreign id of a scope never fetched is said absent | `test_a_scope_never_fetched_is_not_read_and_nothing_reaches_the_network` |
| the scope wins over the clone | `test_an_id_of_another_tool_gives_no_output_and_changes_no_answer` |
| undeclared id changes the answer beside DEC-1 | `test_an_id_of_another_tool_gives_no_output_and_changes_no_answer` |
| the notice leaves out an id no scope holds | `test_the_notice_names_an_id_no_scope_holds_as_any_other` |
| the network is asked | `test_a_scope_never_fetched_is_not_read_and_nothing_reaches_the_network` |

**AC-draft-dfc1fc-6**

| Fault | Caught by |
|---|---|
| odd draws | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| the last byte of the hash draws | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| every subagent | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| the output names the prompt event | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| `DEC-900` is named | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| another subagent's brief is taken | `test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run` |
| no wait | `test_a_brief_written_after_the_hook_started_is_read` |
| no deadline | `test_a_hook_whose_brief_never_comes_ends_by_its_deadline` |
| later message is the brief | `test_a_message_sent_to_a_subagent_later_is_not_its_brief` |
| a file changes | `test_the_hook_changes_no_file` |
| last launch row is the brief | `test_a_message_sent_to_a_subagent_later_is_not_its_brief` |
| the plugin declares the hook | `test_no_installed_file_declares_the_trials_hook` |

**AC-201**

| Fault | Caught by |
|---|---|
| a name written with two spaces is skipped | `test_a_declared_name_in_any_case_and_spacing` |
| a name in capitals is skipped | `test_a_declared_name_in_any_case_and_spacing` |
| a retired Entry names no successor | `test_addresses_inside_code_too_and_a_retired_one_names_its_successor` |
| an Address in backticks is skipped | `test_addresses_inside_code_too_and_a_retired_one_names_its_successor` |
| a run under half of an odd title is enough | `test_the_answer_over_the_repositorys_own_prose_is_the_plain_matchers` |
| a section title two entries share names one | `test_a_title_by_a_run_of_half_its_tokens` |
| a title two entries share names one | `test_a_title_by_a_run_of_half_its_tokens` |
| a retired Entry's title matches | `test_a_retired_entry_s_title_neither_matches_nor_keeps_a_section_s_title_from_matching` |
| a longer run comes before a title held whole | `test_adr22_2_a_title_the_prompt_holds_whole_comes_before_a_longer_run_of_a_longer_title` |
| a run of exactly half is refused | `test_a_word_is_common_in_more_than_half_of_the_documents_and_not_in_half_of_them` |
| a section is named with one word missing | `test_a_section_title_is_named_within_twice_its_words_and_no_farther` |
| an unresolved Address gets no suggestion | `test_near_on_address_shapes_and_quoted_spans_only` |
| a section title of 2 tokens is read | `test_adr22_2_section_items_equal_the_contracts_oracle_on_seeded_draws` |
| an Address keeps its last class, not its first | `test_one_item_per_address_in_class_order` |
| an Address in quotes is skipped | `test_near_on_address_shapes_and_quoted_spans_only` |
| a word some document holds is offered as a misspelling | `test_a_word_the_repository_writes_is_a_word` |
| names before addresses | `test_one_item_per_address_in_class_order` |
| a misspelt prose word is not offered | `test_a_word_one_edit_from_a_name_that_the_repository_never_writes` |
| title ties in reverse byte order | `test_a_title_by_a_run_of_half_its_tokens` |
| the anchor counts titles before documents | `test_a_run_holding_the_anchor_names_its_entry_with_a_second_word_that_is_not_common` |
| the anchor ignores the count of titles | `test_the_titles_count_orders_tokens_the_documents_count_ties` |
| one of two tied anchor words is enough | `test_two_anchor_tokens_that_tie_name_the_entry_only_on_a_run_holding_both` |
| near before titles | `test_one_item_per_address_in_class_order` |
| a partial run needs one word that is not common | `test_a_run_of_one_word_that_is_not_common_names_no_entry_and_the_whole_title_does` |
| titles before names | `test_a_title_by_a_run_of_half_its_tokens` |
| a whole title needs two such words | `test_a_run_of_one_word_that_is_not_common_names_no_entry_and_the_whole_title_does` |
| note names the anchor | `test_a_run_holding_the_anchor_names_its_entry_with_a_second_word_that_is_not_common` |
| a repeated word counts twice | `test_a_run_of_one_word_that_is_not_common_names_no_entry_and_the_whole_title_does` |
| a word in exactly half of the documents is common | `test_a_word_is_common_in_more_than_half_of_the_documents_and_not_in_half_of_them` |
| one word that is not common is enough out of sequence | `test_a_run_of_one_word_that_is_not_common_names_no_entry_and_the_whole_title_does` |
| a section title of common words is named | `test_in_a_repository_of_one_document_a_title_names_its_entry_whole_and_a_sections_never` |
| the anchor's two counts are swapped | `test_the_json_item_lists_each_anchor_token_with_its_two_counts` |
| one such word is refused in sequence | `test_a_section_title_with_one_word_that_is_not_common_is_named_in_sequence_alone` |
| the stretch is 2n + 1 tokens | `test_a_section_title_is_named_within_twice_its_words_and_no_farther` |
| the stretch is 2n - 1 tokens | `test_a_section_title_is_named_within_twice_its_words_and_no_farther` |
| `entry` holds the section | `test_a_section_whose_title_the_prompt_holds_close_together_is_named_and_a_title_of_one_rare_word_is_not` |
| span from the first word of the message | `test_a_section_title_with_one_word_that_is_not_common_is_named_in_sequence_alone` |
| the longest stretch is taken | `test_a_section_title_is_named_within_twice_its_words_and_no_farther` |
| names overlap | `test_the_longest_name_wins` |
| one name a message | `test_the_longest_name_wins` |
| path character after a name | `test_a_name_next_to_a_path_character_names_nothing` |
| separator before a name | `test_a_name_next_to_a_path_character_names_nothing` |
| section ties in reverse byte order | `test_the_answer_where_titles_share_their_few_words_is_the_plain_matchers` |
| span of a name in lower case | `test_a_name_matches_in_any_case_its_span_as_written` |
| a sentence dot refuses a name | `test_a_name_next_to_a_path_character_names_nothing` |
| shortest name wins | `test_the_answer_over_the_repositorys_own_prose_is_the_plain_matchers` |

**AC-333**

| Fault | Caught by |
|---|---|
| `list` starts one Entry late | `test_every_tool_answers_over_the_import_what_it_answers_over_the_clone_at_the_commit` |
| titles in lower case over the import | `test_the_hint_answers_over_the_import_what_it_answers_over_the_clone_for_20_texts` |
| stamp says it withholds | `test_an_answer_over_the_import_is_stamped_with_its_part_and_the_parts_commit` |
| bounds of the trust file ignored | `test_bounded_answers_and_each_page_read_on_are_the_clones_over_the_import` |
| a cut list's total is wrong | `test_bounded_answers_and_each_page_read_on_are_the_clones_over_the_import` |
| `cites` lacks its first item | `test_every_tool_answers_over_the_import_what_it_answers_over_the_clone_at_the_commit` |
| padded address unread | `test_the_hint_answers_over_the_import_what_it_answers_over_the_clone_for_20_texts` |
| bare scope id read over the import | `test_a_bare_id_over_an_import_is_answered_as_in_a_clone_that_fetched_no_scope` |
| citers outside every document missing | `test_every_tool_answers_over_the_import_what_it_answers_over_the_clone_at_the_commit` |
| a value the file lacks is given as empty | `test_the_values_the_file_does_not_carry_are_null_over_the_import` |
| a name of the configuration has no passage | `test_every_tool_answers_over_the_import_what_it_answers_over_the_clone_at_the_commit` |

**AC-334**

| Fault | Caught by |
|---|---|
| import gives a foreign title | `test_a_foreign_address_is_an_item_when_a_shown_roots_citation_of_it_is_verified_its_digest_unread` |
| unverified foreign given | `test_a_foreign_address_is_an_item_when_a_shown_roots_citation_of_it_is_verified_its_digest_unread` |
| ended alias | `test_the_hint_answers_addresses_names_and_titles_as_the_clone_never_a_nodes_text` |
| long text cut | `test_the_hint_bounds_its_items_and_reads_a_text_to_its_end_over_an_import` |
| six items | `test_the_hint_bounds_its_items_and_reads_a_text_to_its_end_over_an_import` |
| not_shown zero | `test_the_hint_bounds_its_items_and_reads_a_text_to_its_end_over_an_import` |
| node text in an item | `test_the_hint_answers_addresses_names_and_titles_as_the_clone_never_a_nodes_text` |
| clone foreign title null | `test_a_foreign_address_is_an_item_when_a_shown_roots_citation_of_it_is_verified` |
| former prefix unread | `test_a_span_in_a_former_prefix_is_read_through_the_files_grammar_as_the_clone_reads_it` |
| a withheld address gives an item | `test_a_near_candidate_is_an_entry_that_resolves_or_is_retired_and_its_section_one_the_file_serves` |
| the folder is called a clone | `test_each_no_hint_line_over_a_knowledge_folder_names_the_folder_and_no_clone` |
| a lookup tool | `test_the_tools_listed_over_a_knowledge_folder_hold_no_lookup` |
| a former prefix forgotten | `test_a_span_in_a_former_prefix_is_read_through_the_files_grammar_as_the_clone_reads_it` |
| a card named by its title | `test_a_card_kept_under_allow_is_a_title_item_and_no_name_item` |

## Clauses only a recorded Claude Code session can prove

Three clauses, one in each of drafts 3, 4 and 6. The steps below are inferred from the contract and from Claude Code's
hook settings; I ran none of them.

**Before each recording**

1. Install the version that `tests/fixtures/validated-claude-code-version.json` names, 2.1.327 today, or validate a
   newer one first. Check it with `claude --version`.
2. Make a throwaway repository with a local bare remote. Declare the Registry `dec`, prefix `DEC`, mint `DEC-1`, `DEC-2`
   and `DEC-3`, commit, and push to that remote. Leave `DEC-90` unminted.
3. Install the build under test and run `tessr setup agents` there.
4. Write `record.sh` beside the repository. It copies standard input to `rec/<event>-<nanoseconds>.json`, passes the
   same bytes to the `tessr` command given as its arguments, copies what that prints to the matching `.out` file, and
   prints it.
5. In `.claude/settings.local.json`, declare `record.sh tessr system hint --hook claude-code` on `UserPromptSubmit`.
   Remove the plugin's own hook on that event, so that no hint is given twice.
6. After the session, copy the file that `transcript_path` names. It holds the rows as Claude Code wrote them.

**Draft 3: the `prompt` of five messages**

1. Start `claude` and type `read DEC-1`. This is the typed message.
2. Type `run "sleep 5; echo done" as a background command, then stop`. Its end is the task notice with no report.
3. Type `start a background subagent whose whole task is to answer "DEC-1 is read"`. Its end is the notice with a
   report.
4. Type `start a background subagent that sends you the message "see DEC-2" with SendMessage, waits 20 seconds, then
   ends`. The message it sends while it runs is the agent's message.
5. Start a second `claude` in the same repository, and ask it to send `see DEC-2` to the first session with SendMessage.
6. Read `prompt` in the five recorded files. In order: it begins with no tag; with `<task-notification>` and no line
   that begins with `<result>`; with the same tag and such a line; with `<agent-message `; with `<cross-session-message
   `.
7. If a tag never appears, record that as the result. Never write the message by hand.

**Draft 4: a compaction makes a pointer new**

1. Write `texts.md` with three lines: `first: DEC-1`, `second: DEC-1` and `third: DEC-1`. Start a fresh session and type
   `start a background subagent that sends you line 1 of texts.md with SendMessage, and each next line when you tell it
   to`. Type no message that names `DEC-1` yourself: its hint would count as given.
2. When the first message arrives, tell the subagent to send the second.
3. When the second arrives, type `/compact` and wait for its end.
4. Tell the subagent to send the third.
5. The `.out` file of the first and of the third message holds `- DEC-1`, and that of the second is empty.
6. In the transcript, check the compaction's two signs: a row with `isCompactSummary` true, and a row whose `parentUuid`
   is null.

**Draft 6: a subagent quotes the note of its own brief**

1. In `.claude/settings.local.json`, also declare `record.sh tessr system hint --hook claude-code --subagent` on
   `SubagentStart`.
2. Start a fresh session. Type: `in one message, start three background subagents. The briefs are the lines of
   briefs.md, one each.` The file holds `Quote word for word any note you got about DEC-1, or say "no note".`, then the
   same line for `DEC-2` and for `DEC-3`.
3. For each recorded `SubagentStart` file, compute the draw: `printf %s <agent_id> | sha256sum | cut -c1-2`. An even
   value draws the hint.
4. Each subagent that drew it quotes the note that names its own id. Each other one answers `no note`, and its `.out`
   file is empty.
5. Repeat from step 2 until at least one subagent drew the hint and one did not. With three subagents a try fails one
   time in four.
6. In the transcript, check that each brief stands in a row's `toolUseResult.prompt`, beside its `agentId`.

**Two fixtures should come from the same recordings.** The criteria say "recorded" and the tests do not hold recorded
data:

- draft 6's 64 agent ids are made by the test in Claude Code's form. Replace them with 64 `agentId` values from real
  transcripts;
- draft 4's rows for a compaction, a rewind and the types `last-prompt`, `queue-operation` and `cost-state` hold the
  fields the contract names. Compare them with the recorded transcript, and record a rewind too: press Escape twice,
  choose an earlier message, and send another.

## Inferred

- The form of a note's row comes from the earlier tester's recording with Claude Code 2.1.357, not the validated
  2.1.327.
- A test that catches a fault in the prototype should catch the same fault in the real build. The build may be shaped
  otherwise, and some faults will have no counterpart there.
- `find --follow`: its test asks with a field named `follow`, as ADR-36's list of the tool's fields says. Nothing has
  yet shown that the test can pass.

## Not covered

- **The three recorded clauses** above, and the recorded ids and rows.
- **`find --follow` over an import, shown green.** No build has it, so only its red side is proved.
- **AC-605**, which left with the native test.
- **The whole suite.** I ran the hint and import tests, the layout gate and the criteria gate, and none of the other
  files.
- **The rest of `test_mcp.py`.** The earlier tester changed it and I did not. I ran its hint tests only.
- **Windows and macOS.** Everything ran on Linux with Python 3.13.
