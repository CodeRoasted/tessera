# The red tests of the ranked `tessr find`

Branch `claude/ranked-find-tests-ppbkg6`, started from `contract/ranked-find` at `cb7e3c5e`. It holds tests, their
support and two fixtures, this file, and no product code. Every run below was made on 2026-12-23 in a cloud container
(4 CPUs, Python 3.13.18, pytest 9.1.1, xdist 3.8.0, ruff 0.17.3, all but Python at the pins of
`.github/test-requirements.txt`).

## 1. State

- **120 of the 137 new tests, each case of a table counted, are red on the branch**, and 17 are green controls, listed
  in section 4. 7 test files are new and 9 are changed, in which 43 adapted tests are red.
- **All of them pass on a prototype but two**, which need the kept state of AC-603: no build holds one yet. The memory
  test passed there with 300 queries, not its 2 000.
- **Each of the 61 faults planted in the prototype turns at least one test red.** Two of them passed the first time, and
  a test was added for each.
- **Four questions on the contract** stand in section 7. No test chooses an answer.

## 2. What was written

| File | Holds |
|---|---|
| `tests/support/ranked.py` | the reference: words read, letter rule, weights, order, cap, `partial`, the line of a cut hit. It imports nothing of `tessr` |
| `tests/support/rankedrepo.py` | passages read from texts, from a graph answer and from a Knowledge base file's members; the generator; the tree of 64; the comparison |
| `tests/citations/test_find_words.py` | AC-draft-5a42b7-1, command line |
| `tests/citations/test_find_ranked.py` | AC-draft-5a42b7-2, command line |
| `tests/citations/test_find_partial.py` | AC-draft-5a42b7-3, command line |
| `tests/doors/test_mcp_ranked.py` | AC-draft-5a42b7-4, the MCP door |
| `tests/engine/test_kbservice_ranked.py` | AC-draft-5a42b7-4, an exported file, whole and withholding |
| `tests/engine/test_kbservice_merged.py` | four tests more, the merged file |
| `tests/engine/test_engine_ranked.py` | AC-draft-5a42b7-5 |
| `tests/citations/test_find_cases.py` | AC-draft-5a42b7-6 |
| `tests/fixtures/find/` | answers recorded from the present build: queries with no word, and every word found anywhere |

Each test carries a `# refs:` line with its draft id. No number stands in a new test's name.

**The seeds** are written in the tests and printed on a failure: `fixture 0` to `3`, `itself 0` to `3`, the generated
repositories 0 to 5, 8, 9, 21, 31, 41, 51, 77, 100 to 102.

## 3. Verified: the reds, and their reasons

```
$ pytest -n 2 --dist worksteal -m "not slow" -p no:cacheprovider -q --tb=short <the 16 files>
162 failed, 347 passed in 1207.57s (0:20:07)
```

The 162 are 115 of the new files, 4 of the merged file and 43 of adapted tests. The slow one was run apart
(`1 failed, 9 deselected in 23.90s`). After that run, some tests that died of a missing key were made to say what is
missing, and run again: `19 failed, 2 passed in 62.21s`. The first line of a failure, one a clause:

| Clause | The run says |
|---|---|
| words read | `"How does the engine's idle-time work?" reads ["How does the engine's idle-time work?"]` |
| case | `[15, 2, 0]`, the hits of `cache`, `Cache` and `CACHE` |
| never inside a word | `['the signs', 'the design'] == ['the signs']` |
| no word | `tessr find adr -- ?: expected a refusal, exit 0` |
| order, find fixture | `seed 'fixture 2': 50 of 50 queries differ, first … find answers 0 hits, the reference 28` |
| order, this repository | `seed 'itself 0': 58 pages differ, first 'engine index record commit tree …'` |
| `--all` | `"code":"E-CLI-USAGE" … "--all is no option of tessr find"` |
| `--any` | `tessr find adr --any cache ledger: expected a refusal, exit 0` |
| `partial` | `the answer says of no partial match: ['bounds', 'configuration', …]` |
| stage 4 | `the row counts no whole match: {'any_word': 10, 'entries': 0, …}` |
| schema | `['any', 'depth', 'heading', 'kind', 'list', 'max_results', ...]` |
| apostrophe | `error[E-FIND-QUERY]: tessr find: the words hold a quote that nothing closes` |
| import | `1. read sign`, the query whose hits are not the reference's over the file |
| tie of two parts | `['team::ADR-2', 'scoped::ADR-2', 'scoped::ADR-2']: scoped::ADR-2 is of the part listed first` |
| refreshes | `the engine keeps no state and counts no refresh of it: ['api', 'build', …]` |
| user cases | `0 of 149 headings find an answer in the first 12 hits` |

**What a red cannot show today.** A text of several words is one phrase to the present build, so most order tests fail
because it answers nothing, before any order is compared. That they judge the order is shown by the faults of section 6.

## 4. Verified: the green controls

They pass today and must keep passing:

- the reference against the criterion's two tables, and the record of every word against the reference's old rule;
- a pattern with a capital stays exact; a query with no word answers the recorded bytes; the door with `words` absent,
  `""` or `[]`; a text that is not UTF-8, and an empty operand over every registry, are refused;
- the cap's `next` for one word has no `--all`; a tie in one Entry stands by its lines, whatever node holds them;
- a query asked twice prints the same bytes, in two tests;
- three rows of tables: the text `é`, the word `索引`, and a word that starts with U+0590.

## 5. Verified: they can pass

The prototype is a rewrite of `find`'s words, order and marks in a scratch clone, with the matching edits to the door, the
text output and the merge. It keeps no state, has no native part and builds its tables at each question. It is on no
branch. On it, with the tests of this branch:

| Run | Result |
|---|---|
| the find, door, engine and import files, `not slow`, this repository's aside | `2 failed, 496 passed in 464.09s` |
| those whose message was reworded after it | `26 passed in 49.40s` |
| the order on this repository, 200 queries | `4 passed in 347.12s` |
| the user cases | `64 of 149 headings find an answer`, `4 of 149` with `--all`; `2 passed in 325.69s` |
| the memory on this repository, **300 queries in place of 2 000** | `1 passed, 9 deselected in 501.00s` |

The two reds are `test_the_weights_follow_a_refresh_of_the_kept_state_of_either_kind`, `narrow` and `full`.

**The comparison found one error, in the reference**: it ordered a tie inside one Entry node by node, and the decision
says by the document's bytes. A query on this repository showed it (`AC-298.6` and a passage after it). It is corrected, with a
test by hand.

## 6. Verified: one fault a clause

Each fault was planted alone in a copy of the prototype, and the files of its criterion were run.

| Fault | Planted | Tests red | One of them |
|---|---|---|---|
| 1a | two spellings of a word are two words | 3 | `test_the_words_read_of_a_text[1]` |
| 1b | the eight signs outside ASCII stay at a word's ends | 3 | `test_the_words_read_of_a_text[7]` |
| 1c | a single letter is kept | 6 | `test_the_words_read_of_a_text[0]` |
| 1d | `’` no longer separates | 2 | `test_the_words_read_of_a_text[7]` |
| 1e | a no-break space no longer separates | 2 | `test_the_words_read_of_a_text[8]` |
| 1f | an unclosed quote opens a phrase to the end | 1 | `test_the_words_read_of_a_text[13]` |
| 1g | an operand that holds a space is a phrase | 11 | `test_the_words_read_of_a_text[0]` |
| 1h | a word with a capital is exact | 4 | `test_the_case_of_a_word_counts_for_nothing[word]` |
| 1i | `É` folds to `é` | 2 | `test_where_a_word_matches[table-3]` |
| 1j | no letter rule: found anywhere | 9 | `test_a_word_is_never_found_inside_another` |
| 1k | ASCII letters alone are letters | 5 | `test_where_a_word_matches[table-0]` |
| 1l | `×` and `÷` are letters | 2 | `test_where_a_word_matches[table-0]` |
| 1m | U+0590 is a letter | 2 | `test_where_a_word_matches[letter-0]` |
| 1n | U+1E00 is no letter | 2 | `test_where_a_word_matches[letter-0]` |
| 1o | U+1FFF is no letter | 1 | `test_where_a_word_matches[letter-0]` |
| 1p | combining accents are no letters | 1 | `test_where_a_word_matches[letter-0]` |
| 1q | no digit rule | 5 | `test_where_a_word_matches[table-1]` |
| 1r | a phrase wants one space | 3 | `test_where_a_word_matches[table-5]` |
| 1s | 65 words are read | 1 | `test_a_text_that_no_query_can_read_is_refused[65-words]` |
| 1t | the entries are read before the query is refused | 1 | `test_ac497_a_refusal_is_printed_with_no_document_read` |
| 2a | the count of words, then the worth | 18 | `test_the_order_on_the_find_fixture_is_the_reference_s[3]` |
| 2b | S over (256 + L), not squared | 17 | `test_the_order_on_the_find_fixture_is_the_reference_s[3]` |
| 2c | no length | 20 | `test_the_order_on_the_find_fixture_is_the_reference_s[3]` |
| 2d | the length in characters | 17 | `test_the_order_on_the_find_fixture_is_the_reference_s[0]` |
| 2e | a weight one bit less | 5 | `test_the_order_on_a_generated_repository_is_the_reference_s[0]` |
| 2f | the weights counted over what the filters keep | 2 | `test_a_filter_removes_hits_and_reorders_none[0]` |
| 2g | no rule for a whole match | 3 | `test_the_order_on_a_generated_repository_is_the_reference_s[0]` |
| 2h | ties by descending number | 5 | `test_a_filter_removes_hits_and_reorders_none[0]` |
| 2i | `--all` keeps any | 3 | `test_the_order_on_a_generated_repository_is_the_reference_s[0]` |
| 2j | `--all` with no word is answered | 1 | `test_ac497_what_no_declaration_holds_is_refused_and_the_next_line_names_what_is_declared[all-with-no-word]` |
| 2k | `--any` is kept as an option | 1 | `test_the_former_option_any_is_none_of_the_command_s` |
| 2l | each page repeats the hit before it | 3 | `test_pages_join_up_into_the_whole[5]` |
| 2m | the cap names a partial match | 1 | `test_the_cap_names_nothing_where_it_held_back_partial_matches_alone` |
| 2n | the cap names the first Registry's Entry | 1 | `test_the_cap_names_the_entry_of_the_best_passage_held_back_that_holds_every_word` |
| 2o | the cap's `next` lacks `--all` | 1 | `test_the_cap_names_the_entry_of_the_best_passage_held_back_that_holds_every_word` |
| 2p | a cut hit is cut around its first line | 4 | `test_a_cut_hit_shows_the_line_where_the_most_telling_words_begin[the-criterion-s]` |
| 2q | the last of equal lines is shown | 1 | `test_a_cut_hit_is_cut_around_the_first_of_two_equal_lines` |
| 3a | `missing` lists what is held | 3 | `test_each_hit_names_the_words_it_holds_and_those_it_lacks` |
| 3b | a hit of one word says `holds` | 1 | `test_the_text_says_what_a_hit_of_several_words_holds_on_its_line` |
| 3c | `every_word` counts partial matches | 9 | `test_the_row_of_the_words_counts_any_every_and_each` |
| 3d | `held_by_none` is counted over the tree | 1 | `test_a_word_held_elsewhere_is_said_to_be_held_by_none_of_the_passages_searched` |
| 3e | `partial` printed after the hits | 2 | `test_the_text_says_it_between_the_rows_and_the_first_hit[each-held-by-one]` |
| 3f | `next` stands without `--all` | 1 | `test_a_next_stands_with_all_alone_where_a_passage_holds_one_word_and_none_every_one` |
| 3g | `next` stands with no word held | 1 | `test_a_next_stands_with_all_alone_where_a_passage_holds_one_word_and_none_every_one` |
| 3h | a plan holds `partial` | 1 | `test_a_plan_has_the_rows_of_the_query_and_neither_partial_nor_next` |
| 3i | a phrase is printed bare | 4 | `test_the_text_says_what_a_hit_of_several_words_holds_on_its_line` |
| 3j | `best` is 1 at most | 3 | `test_partial_says_that_no_passage_searched_holds_every_word` |
| 3k | `partial: null` on a query with no word | 1 | `test_a_query_with_no_word_answers_the_bytes_it_answered_before` |
| 4a | the door's text is split as a shell splits | 3 | `test_the_door_answers_what_the_command_prints_for_each_query_of_words` |
| 4b | `""` on the door is refused | 2 | `test_no_word_asked_is_a_query_with_no_word[empty-string]` |
| 4c | `[""]` on the door is no word | 2 | `test_a_text_with_no_word_is_refused_as_the_command_refuses_it[an-empty-item]` |
| 4d | the schema keeps `any` | 3 | `test_the_door_answers_what_the_command_prints_for_each_query_of_words` |
| 4e | the description leaves out the double quotes | 1 | `test_the_schema_and_the_description_say_how_words_are_read_and_ranked` |
| 4f | the length over a file counts CR LF | 2 | `test_a_view_that_withholds_ranks_and_counts_by_the_text_it_serves` |
| 4g | N over a file is 41 too high | 2 | `test_a_view_that_withholds_ranks_and_counts_by_the_text_it_serves` |
| 4h | a tie goes to the last part | 1 | `test_a_tie_between_two_parts_goes_to_the_part_kinds_lists_first` |
| 4i | `best` read from the last part alone | 1 | `test_partial_over_several_parts_is_about_all_of_them` |
| 4j | N of a later part counts other passages | 2 | `test_over_two_parts_each_hit_is_weighed_in_its_own_and_a_tie_goes_to_the_part_kinds_lists_first` |
| 5a | weights kept from one question to the next | 2 | `test_each_tree_ranks_by_the_weights_of_its_own` |
| 5b | a query writes a file | 1 | `test_two_thousand_queries_of_ten_words_write_no_file_and_stay_ranked` |
| 5c | no letter rule, `--all` in Address order | 1 | `test_all_in_address_order_keeps_what_was_kept_less_the_words_found_inside_others` |

`1f` and `4i` passed at first: the criterion's text has one word after its open quote, and both parts had the same best.
No fault was planted for: two clones and one coordinate, the three wordings of `partial`, the order of the description's
sentences, the narrow and the full refresh, the memory, and the user cases, for which the count with `--all` stands.

## 7. Questions, with nothing chosen

1. **Address order inside one Entry.** ADR-36.2.7 says the numbers, then the document's bytes. The present build, under
   `--order address` and for a query with no word, puts a passage of the Entry's own that stands after a list before the
   list's items. AC-draft-5a42b7-3 keeps the bytes of a query with no word. Which order does `--order address` give for
   words? No test asks it on such a document. A tie in rank order is asked by the bytes, as the criterion says.
2. **The order of the words in the text of stage 4.** The example `cache 7, ledger 4, zebra 0` is both alphabetical, as
   today, and in the query's order. The tests accept either.
3. **`next` under `--all`.** "Run by a shell as printed" reads as a bare command. Today's `next` is a sentence that ends
   with one. The tests read from `tessr find` to the end, and accept either.
4. **The user cases and the 12 000 bytes.** The command of AC-draft-5a42b7-6 asks 100 results, and the answer's bytes cut
   the list before. As written it finds 64 headings. The reference with no such cut finds 65, and the decision says 66. Is
   the cut wanted there?

## 8. Existing tests adapted

Each holds a line `# changed for AC-draft-…` with its reason.

- `tests/citations/test_find.py`: the row of stage 4 counts every word (4 tests); any word with no option; the refusals of
  `--all` and of texts with no word; the two words wanted together; `missing` in a hit; the phrase, the case and `-cache`.
- `tests/citations/test_find_order.py`: the order by hand is the reference's; the filter's wide answer has 10 hits.
- `tests/doors/test_cli_find.py`: any word keeps a third hit; the dashes at a word's start are dropped.
- `tests/doors/test_mcp_find.py`, `tests/doors/test_mcp.py`: `all` for `any`; one text, and no shell's rule.
- `tests/engine/test_kbservice_find.py`, `tests/engine/test_kbservice_equality.py`: `all` for `any`; a text is one operand.
- `tests/engine/test_kbservice_import.py`: the two `secret plan` tests.

**Left to the builder**, red on the prototype and no test's to change:

- `src/tessr/manual/examples/EX-045-tessr-find.md` and `docs/user-guide/004-brief.md` quote the row of stage 4
  (`test_manual_replay.py`, and two tests of `test_guide_replay.py`);
- `tools/measure/kb_equality.py` sends `any` for the words `any of them` (`tests/measure/test_kb_equality.py`);
- `docs/user-guide-depth/004-brief.md` and `020-errors-by-code.md` name `--any`.

## 9. Inferred, not verified

- The decision's 66 headings against 64 here may come of the byte cut, or of a document edited since. `--all` gives 4 in both.
- The tests that build this repository's clone take minutes on a build that keeps no state: about 90 s for each 50
  queries, 5 minutes for the user cases, and by the figure above near an hour for the 2 000 queries, which are marked
  `slow`. With the kept state they should take seconds.

## 10. Not covered

- **A narrow and a full refresh** are asked by a test that no build has passed. It reads `refreshes` as AC-603 words it.
- **2 000 queries on this repository** were never run whole. On a generated repository they were. The engine that keeps
  nothing is asked one query in twenty, not the same run.
- **Every page of 200 queries on this repository**: the first page of each is compared, and a later one of every fifth. On
  the fixtures every page is.
- **The passages of this repository** come from the lines of its graph answer, not from a reading of its markdown.
- **The queries of AC-601 and AC-603**: those tests do not exist yet. `TEN_WORDS` and `SENTENCE` in
  `tests/support/rankedrepo.py` are there for them.
- **`TESSR_NATIVE=0`** changes nothing today: the test that sets it proves a native part only once there is one.
- **A text that is not UTF-8 through the MCP door**, macOS, Windows, the whole suite, and any time.
- `tessr check` exits 1 in a scratch clone with a local bare remote, this file included: its 159 findings are all
  `E-CITE-PROVISIONAL`, the drafts' own ids.
