# Mutation campaign, 2026-12-23

On `origin/main` at `eac7a81`, over `src/tessr/engine`, `foundation`, `doors` and `config`. **Seed 20261223**, 408 mutants
drawn from 20,959 candidates over 40 files (`foundation/unicode15.py`, a generated table, left out).
No product code is changed on this branch.

## Result

| | Mutants |
|---|---|
| Drawn | 408 |
| **Settled** | **319** |
| Killed | 254 (214 by the campaign's runs, 40 by an existing test run by hand afterwards) |
| Survived, equivalent | 24 |
| Survived, a hole, test written | 23 (21 tests) |
| Survived, a hole, no criterion or no test: see Questions | 16 |
| Never ends | 2 |
| Not settled | 89: 23 survived the tests run and nobody judged them, 4 hit the time limit on a loaded machine, 62 have no test shown to reach them |

"Not settled" is not "survived": it says that this session ran out of time, not that the suite misses them.

## By file

| File | mutants | killed | killed by hand | equivalent | hole-test | hole-question | hole-untested | unjudged | never ends | timeout | not reached |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `config/config.py` | 21 | 11 | 6 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| `config/debt.py` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `config/declare.py` | 10 | 7 | 0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| `config/detect.py` | 19 | 9 | 1 | 1 | 3 | 3 | 0 | 0 | 0 | 0 | 2 |
| `config/positions.py` | 7 | 1 | 1 | 0 | 3 | 0 | 0 | 0 | 2 | 0 | 0 |
| `config/template.py` | 10 | 7 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| `config/wildmatch.py` | 6 | 5 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `doors/cli.py` | 32 | 11 | 9 | 2 | 1 | 2 | 0 | 0 | 0 | 0 | 7 |
| `doors/client.py` | 14 | 7 | 2 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 2 |
| `doors/completion.py` | 8 | 6 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| `doors/doorlog.py` | 7 | 3 | 0 | 0 | 0 | 2 | 0 | 1 | 0 | 1 | 0 |
| `doors/found.py` | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `doors/hint.py` | 6 | 5 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `doors/lsp.py` | 16 | 7 | 3 | 0 | 2 | 0 | 0 | 1 | 0 | 1 | 2 |
| `doors/manual.py` | 10 | 8 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| `doors/mcp.py` | 12 | 7 | 0 | 1 | 1 | 2 | 0 | 0 | 0 | 0 | 1 |
| `engine/bounds.py` | 9 | 7 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| `engine/connections.py` | 9 | 4 | 0 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 1 |
| `engine/engine.py` | 18 | 9 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 6 |
| `engine/folder.py` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `engine/imported.py` | 11 | 5 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1 | 3 |
| `engine/kbfind.py` | 6 | 3 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 |
| `engine/kbservice.py` | 12 | 8 | 0 | 0 | 1 | 0 | 0 | 2 | 0 | 0 | 1 |
| `engine/kbtrust.py` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `engine/limits.py` | 5 | 3 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `engine/service.py` | 46 | 19 | 0 | 2 | 1 | 1 | 0 | 10 | 0 | 1 | 12 |
| `foundation/continuation.py` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/created.py` | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `foundation/errors.py` | 10 | 5 | 2 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/gitio.py` | 15 | 8 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `foundation/lock.py` | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `foundation/logstamp.py` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/notes.py` | 7 | 3 | 3 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/pattern.py` | 12 | 7 | 0 | 1 | 2 | 1 | 0 | 0 | 0 | 0 | 1 |
| `foundation/runtime.py` | 8 | 5 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| `foundation/settings.py` | 4 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/slug.py` | 8 | 1 | 2 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| `foundation/spelling.py` | 5 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `foundation/wire.py` | 9 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| `foundation/words.py` | 4 | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **All** | **408** | **214** | **40** | **24** | **23** | **15** | **1** | **23** | **2** | **4** | **62** |

"killed by hand": the campaign's time budget per mutant had left out the test that kills it. "never ends" is a true
endless loop; "timeout" is a run cut at 70 to 120 s that no later run settled. "not reached": the coverage pass was not
finished, and the tests then picked by error code and function name did not fail.

## The holes that now have a test, the worst for a user first

Each test was run by `tools/mutation/prove.py`: green on main, red on its mutant. Mutants 32 and 242 share one test, and so do 230 and 31.

| id | where | mutation | what a user would see, criterion, test, proof |
|---|---|---|---|
| 144 | `engine/engine.py:653` | `raise _closed_error()` removed in `gate` | After `tessr system mcp close`, a question the open door would refuse answers with that refusal, so a closed door still tells its caller which entries exist. AC-99, `tests/doors/test_mcp.py::test_ac99_a_call_the_open_door_would_refuse_answers_that_the_door_is_closed`; main 1 passed, mutant 1 failed |
| 41 | `engine/connections.py:548` | `self._count(-1)` removed | A head reader never regains room, so once connections have come and gone new ones land on a full reader and are never answered. AC-245, `tests/engine/test_engine_availability.py::test_ac245_a_connection_opened_in_the_place_of_a_closed_one_is_read_by_a_head_reader_with_room`; main 1 passed, mutant 1 failed |
| 166 | `doors/client.py:665` | `raise NotSent` removed | While an engine lock is held and `engine.json` names a port that refuses (a new engine starting over a killed one's record), the prompt hook dies on an AttributeError it swallows and prints nothing instead of "the engine is starting". AC-203. `tests/doors/test_hint.py::test_an_engine_whose_port_refuses_the_connection_is_said`. Green on main, red on the mutant (`printed b''`). |
| 148 | `config/declare.py:616` | `distinct <= set(…)` → `<` | Two small numbered folders whose every record the dashed tokens name: `init` proposes `ADR` for both instead of holding it, so one prefix is drafted twice. AC-540. `test_declare_evidence.py::test_tokens_that_name_every_record_of_two_folders_bind_neither`; main 1 passed, mutant 1 failed |
| 264 | `foundation/errors.py:1365` | `self.found == form.built_found` negated | After a lazy fetch that moves nothing, `tessr check` on a hand-landed Entry says "never allocated, though the ledgers were just fetched" and, in `found`, "it may have been granted": two contrary answers. AC-287, `test_service_above_view.py::test_a_lazy_fetch_that_moves_nothing_answers_a_landed_entry_as_a_stated_fetch_does`; prove.py: main 1 passed, mutant 1 failed. The two nearest existing tests (`test_the_working_tree_gives_its_unfinished_finding…`, `test_ac287_a_fetch_that_moves_nothing…`) pass on the mutant |
| 361 | `config/detect.py:411` | `>` → `>=` | `tessr setup detect` over `1024-a.md` and `2048-b.md` rewrites a declared `file_name = "{n:04}-{title}.md"` to `{n}-{title}.md`, which numbers no more files. AC-45. `test_detect.py::test_a_declared_template_is_kept_when_a_challenger_numbers_as_many_files`; main 1 passed, mutant 1 failed |
| 321 | `config/positions.py:113` | `self.blank(True)` removed after an array's value | `names = ["Decisions" , "DR"]`, legal TOML with a blank before a comma: `check` fails with an internal error. AC-259. `test_names_registries.py::test_a_name_is_located_at_its_line_in_an_array_that_writes_a_blank_before_its_commas`; main 1 passed, mutant 1 failed |
| 32 | `config/positions.py:144` | `count % 2` → `count % 3` | A registry title holding `\\\"` (an escaped backslash then an escaped quote) and a comma: `check` fails with an internal error in place of the finding at its line. AC-259. `test_names_registries.py::test_a_name_is_located_at_its_line_below_a_title_that_holds_an_escaped_backslash_and_quote`; main 1 passed, mutant 1 failed |
| 242 | `config/positions.py:143` | constant `1` → `2` in `_escaped` | As 32, and killed by the same new test |
| 93 | `engine/service.py:9245` | arguments of `form_name_error` swapped | `tessr init` over a file its drafted template refuses exits 2 `E-ENGINE-INTERNAL` in place of `E-FORM-NAME` at the file. AC-43, `tests/config/test_detect.py::test_ac43_init_refuses_a_name_the_drafted_template_refuses_at_its_path`; main 1 passed, mutant 1 failed |
| 21 | `doors/cli.py:683` | `joined and name in options` -> `or` | `tessr status --frob=x` ends in a Python traceback instead of `E-CLI-USAGE`. AC-284. `tests/doors/test_cli_usage.py::test_an_unknown_option_that_carries_its_value_is_refused_as_any_unknown_option_is`. Green, red. |
| 173 | `doors/mcp.py:309` | `value < minimum` -> `<=` | An agent's `find` with `max_results` 1 or `offset` 0, both allowed by the schema, is refused `E-CLI-USAGE`. AC-499. `tests/doors/test_mcp_find.py::test_the_find_tool_takes_the_least_offset_and_max_results_its_schema_allows`. Green, red. |
| 253 | `foundation/pattern.py:259` | `65 <= … <= 90 and byte < 128` → `or` | `tessr find --regex 'a@b'` also finds ``a`b``: wrong hits for punctuation. AC-503, `test_pattern.py::test_ignoring_case_makes_no_punctuation_match_another`; prove.py: main 2 passed, mutant 2 failed |
| 268 | `config/detect.py:827` | `>=` → `>` | A `registries.toml` ending in blanks with no line end: `setup detect` and `registry move` fail with an IndexError. AC-248. `test_config_editor.py::test_a_file_ending_in_blanks_with_no_line_end_is_edited_and_keeps_them`; main 1 passed, mutant 1 failed |
| 230 | `foundation/slug.py:103` | `0 <= s_index` → `1 <= s_index` | The heading 각 gets a decomposed anchor, so links to it break. The existing two-producer test skips on any runtime but Unicode 15.0.0 (Python 3.12). AC-168, `test_slug.py::test_a_hangul_heading_has_the_same_anchor_on_every_python`; prove.py on 3.13: main 3 passed, mutant 2 failed, 1 passed |
| 31 | `foundation/slug.py:99` | Hangul L/V `and` → `or` | Two jamo that make no syllable collapse into another one. On Python 3.12 `test_carried_tables_equal_a_15_0_0_runtime_on_every_code_point` kills it (run on 3.12: 1 failed); on 3.13 it skips. Same new test: main 3 passed, mutant 1 failed, 2 passed |
| 167 | `doors/lsp.py:385` | `>= 0` -> `> 0` | In an editor, `tessr.brief` anywhere on a document's first line, or at the first character of any line, is refused InvalidRequest. AC-83. `tests/doors/test_lsp.py::test_tessr_brief_answers_at_the_first_character_of_a_documents_first_line`. Green, red. |
| 195 | `engine/kbservice.py:498` | `>` → `>=` | A knowledge base written by the engine's own version is said to be newer. AC-570, `tests/engine/test_kbservice_rows.py::test_ac570_a_file_of_the_engine_s_own_version_is_not_said_to_be_newer`; main 1 passed, mutant 1 failed |
| 60 | `config/declare.py:648` | `prefix, folder` → `folder, prefix` | `init`'s `held:` line reads `1 link names a file of DR as docs/decisions <n>`. AC-540. `test_declare_evidence.py::test_a_held_prefix_that_links_bind_says_which_folder_they_name_and_as_what`; main 1 passed, mutant 1 failed |
| 284 | `config/config.py:1052` | `and` → `or` | A configuration at another schema gets, besides its `schema` error, an error for every key this schema does not know. AC-292. `test_config.py::test_another_schema_is_the_one_error_of_a_file_holding_a_key_this_schema_does_not_know`; main 1 passed, mutant 1 failed |
| 62 | `foundation/pattern.py:684` | `size > SIZE_MAX` → `>=` | A pattern of expanded size exactly 4 096 is refused. AC-503, `test_pattern.py::test_a_pattern_whose_expanded_size_is_the_cap_is_accepted_and_one_more_is_refused`; prove.py: main 1 passed, mutant 1 failed |
| 370 | `config/detect.py:347` | `or` → `and` | In a folder of dated files alone, each reads `not numbered` in place of `not numbered (a date)`. AC-347. `test_detect_reads_a_template.py::test_a_folder_of_dated_files_alone_reads_each_as_a_date_under_the_template_kept`; main 1 passed, mutant 1 failed |
| 250 | `doors/lsp.py:901` | `seen[0] == pid` -> `!=` | The editor door's log gains an `engine` line at every request (3 for 3 hovers) and names no new engine. AC-271. `tests/doors/test_doorlog.py::test_the_log_names_the_engine_once_however_many_requests_it_answers`. Green, red. |

Eight of the 21 tests work one step below a command, on the function or the service that their test file already
drives, so what the user would see is argued there, not run: those of mutants 148, 60, 268, 253, 62, 230 with 31, 195
(the knowledge-base service) and 41 (an engine served in the test's process, over real connections).

## Never ends

| id | where | mutation | what a user would see, criterion, test, proof |
|---|---|---|---|
| 202 | `config/positions.py:72` | `and` → `or` | `find` answers -1 for ever once a basic string's every quote is searched: any `check` on a configuration whose registry lists names never ends |
| 306 | `config/positions.py:62` | negated | The reader takes the wrong quote, `find` answers -1, and its loop starts again at the document's start: any `check` on a configuration whose registry lists names never ends |

Checked directly: `string_positions` over this repository's own `.tessera/registries.toml` answers in 0.04 s on main,
and is still running after 20 s on each of the two.

## Questions: a hole that no criterion settles

No test was written for these. "Inferred" means that the effect is read from the code and was not run.

| id | where | mutation | what a user would see, criterion, test, proof |
|---|---|---|---|
| 42 | `doors/cli.py:4252` | `len(numbered) > 1` -> `>= 1` | A coverage of one document reads `1 numbered, RFC-1 to RFC-1`. AC-45 gives the form for several only. |
| 110 | `config/detect.py:1085` | `_refuse_inline_registry(…)` removed in `append_registry` | `tessr setup declare` over `registries = { … }`: run by hand, main exits 1 `E-CONFIG-LAYOUT`, the mutant exits 2 `E-ENGINE-INTERNAL` "report this defect". UGD-2.10 states it, no criterion does (AC-248 speaks of `setup detect` and `registry move`) |
| 156 | `config/detect.py:541` | constant `0` → `1` in `propose_form` | With a declared form that is kept, `setup detect` says `1 node addressable today would have no address under the proposal`, which is false. AC-281 states only the line's number agreement; no criterion says when it is printed or omitted |
| 158 | `doors/doorlog.py:334` | `encoding or "utf-8"` -> `and` | A typed confirmation is always read as UTF-8, wrong only where standard input has another encoding. No criterion names the encoding (inferred, not run). |
| 205 | `config/declare.py:384` | `>` → `>=` | `tessr init`'s title question refuses a title of exactly 80 characters, which the configuration's schema accepts. The criterion of init's questions names other refusals and no length bound |
| 207 | `engine/service.py:1486` | `value < 0` → `<= 0` | `tessr ledger reset --floor 0` is refused though its own message says "an integer >= 0". No criterion names 0 (inferred, not run by hand) |
| 279 | `config/detect.py:1192` | raise removed | `citations = { … }` written inline when `init` or `setup declare` writes an answer: by reading, `E-CONFIG-LAYOUT` becomes `E-ENGINE-INTERNAL`. No test and no criterion names this layout |
| 301 | `doors/mcp.py:832` | `isinstance(meta, dict)` negated | In the current protocol revision, the MCP door's log no longer names the client that `_meta` reports. AC-271 states the `client` line for a legacy `initialize` alone. Two AC-93 tests, the legacy session and the modern one, stay green on the mutant. |
| 309 | `doors/cli.py:4396` | `whole < 60` -> `< 61` | 60 seconds reads `60 s`, not `1 min`. AC-269 lists pairs and no 60; only the docstring's rule covers it. |
| 317 | `engine/engine.py:1333` | `>` → `>=` | A refused request whose body is exactly the cap is not drained, so its client may read a reset instead of the refusal. No criterion found (inferred) |
| 354 | `doors/completion.py:187` | `taken >= len(operands)` -> `>` | `tessr resolve ADR-1 extra <TAB>` proposes the command's options where main proposes nothing. AC-359 states no answer after one operand too many. |
| 381 | `doors/mcp.py:826` | `status >= 500` -> `> 500` | An engine's internal error (status 500 exactly) is logged by the MCP door as `refused`, not `failed`. No criterion states which. |
| 391 | `foundation/pattern.py:319` | `high < low` → `<=` | `[a-a]` would be refused `E-FIND-PATTERN`; no criterion states it |
| 393 | `doors/doorlog.py:56` | `ord(char) < 0x20` -> `<= 0x20` | A path that holds a space is logged as a JSON string. AC-271 asks only that a line feed cannot break a line. |
| 405 | `engine/connections.py:232` | `total == 0` → `== 1` | A single closed connection never gets its line in the engine log. AC-245 caps the lines, it does not require one (inferred) |
| 56 | `engine/engine.py:1337` | `(left := …) > 0` → `left := … >= 0` | The mutation also makes `left` a boolean, so a refused request whose body pauses over 1 s is cut off early, its refusal lost (inferred, criterion not looked for) |

## Equivalent

| id | where | mutation | what a user would see, criterion, test, proof |
|---|---|---|---|
| 1 | `engine/connections.py:232` | `< LINE_SECONDS` → `<=` | Differs only when two monotonic readings are exactly the period apart |
| 18 | `foundation/errors.py:1347` | `exit` field `compare=False` → `True` | Only `_chain_error` (horizon.py:57) sets `exit`, always with a message no other finding has, so no two diagnostics differ by `exit` alone |
| 33 | `foundation/runtime.py:288` | `or` → `and` | A malformed second line is then returned, but both callers keep the id only when it equals `<device> <inode>`, which is always two numbers |
| 49 | `foundation/gitio.py:233` | `colon <= 0` → `< 0` | With `colon == 0` the host is empty and `_host_fault("")` answers True all the same |
| 67 | `doors/cli.py:183` | `len(line) > HELP_WIDTH` -> `>=` | As 79: no shipped action line is exactly 79 wide. |
| 79 | `doors/cli.py:169` | `len(name) > NAME_WIDTH` -> `>=` | A check of the command table when it is built; no shipped command has exactly the limit's width, or every start would fail on the mutant. |
| 121 | `engine/limits.py:184` | `< LINE_SECONDS` → `<=` | As 1 |
| 127 | `config/config.py:1257` | `rsplit("/", 1)[-1]` → `rsplit("/", 2)[-1]` | The last piece of a split from the right is the same whatever its bound of 1 or more |
| 138 | `config/config.py:2474` | `>= DECLARED_CACHE_ENTRIES` → `>` | The per-process cache holds one more commit before it evicts; every answer is the same |
| 150 | `doors/hint.py:116` | `>=` -> `>` on a clock | Differs only when two monotonic readings are equal to the last bit; the request that would follow has no time left. |
| 177 | `foundation/words.py:87` | `+ 1` → `+ 2` | The extra slice is shorter than `word`, so never equal to it |
| 189 | `doors/client.py:327` | `isinstance(pid, bool)` swapped | `os.name != "nt"` returns first. On Windows it would raise TypeError: only the Windows leg can judge it. |
| 197 | `foundation/gitio.py:582` | `len(fields) > 1` → `>= 1` | Only `!` lines of `git push --porcelain` reach it, which always hold tabs; a `!` line with no tab would raise IndexError |
| 223 | `doors/mcp.py:900` | `client or ""` -> `and` | The next line overwrites the name; it is kept only when the launch is refused, and a refused door never sends or logs it. |
| 225 | `engine/service.py:8378` | `len(record) > 3` → `>= 3` | A porcelain record is `XY <path>`, so never exactly 3 bytes |
| 249 | `doors/manual.py:94` | `at < len(bare)` -> `<=` | At the end of the text only an empty name could match, and no name is empty. |
| 285 | `config/detect.py:722` | `found < 0` → `found <= 0` | The search starts at 3 or later, so `find` never answers 0 |
| 341 | `foundation/pattern.py:259` | `128` → `129` | Byte 128 with bit 0x20 cleared is 128, outside 65 to 90 |
| 345 | `foundation/notes.py:126` | `replace(…, 1)` → `2` | `NAMES` stands once in the fixed `HEADER` |
| 358 | `config/template.py:79` | `end < 0` → `end <= 0` | The search starts at a `{`, so `find("}")` never answers that index, 0 included |
| 363 | `foundation/errors.py:1363` | `then != self.then` negated | `then` is read by `ignore.apply` alone, which runs inside the judgement, before `as_fetched`; it is never on the wire. `test_ac287_a_fetch_that_moves_nothing…` passes on the mutant |
| 369 | `doors/client.py:903` | `remaining <= 0` -> `< 0` | Differs only at exactly 0.0 s left, where the request sent times out at once and answers None too. |
| 384 | `engine/service.py:8388` | `len(record) > 3` → `>= 3` | As 225 |
| 406 | `foundation/slug.py:302` | `index + 1 <` → `<=` | Differs only at the table's last range, the end of the private-use planes, which is no kept class |

## Verified

- The 21 new tests pass together in a clean clone of this branch: the first 20 with `tests/system/test_layout.py` gave
  `2 failed, 56 passed`, the two failures being `No module named pip` in this session's environment; with pip installed
  those two gave `2 passed`. The 21st (AC-83) was run alone: `1 passed` on main, `1 failed` on its mutant.
- `ruff check src tests tools ci`: `All checks passed!`
- The tests that killed the mutants, run on unchanged code (148 distinct tests, `pytest -n 6`): `148 passed in 151.50s`. The later runs' 12 killing tests, the same way: `1 failed, 11 passed in 35.71s`
  The one failure cannot pass as root, which this session runs as. It was mutant 109's only kill, so 109 is put back
  among the unjudged; 14 other tests of `test_doorlog.py` pass on it.
- `python3 tools/mutation/mutate.py draw --seed 20261223 --count 400` printed `seed 20261223: 408 mutants over 40 files,
  20959 candidates`. The drawn mutants are in `tools/mutation/mutants-20261223.json`, the verdict of each in
  `tools/mutation/verdicts-20261223.json`.

## Inferred

- Every "equivalent" row is an argument from the code, not a proof.
- A kill is "a reaching test failed on the mutant". Four kills name no single test (the run stopped at import or at the
  session's end): 78, 86, 131, 140.

## Not covered

- **The coverage pass was stopped part way**: about 2,460 of the 7,500 or so tests of the domains it was meant to cover, most
  of `tests/registries`, `citations`, `recovery` and `migrations` not among them. This is why 62 mutants have no
  test shown to reach them.
- Survivors were run against part of the tests that reach them, within a time budget, and never the whole suite. The
  23 unjudged ones may well be killed by a test that was not run.
- The full suite was not run on this branch, and the `slow` tests were left out.
- One platform: Linux, Python 3.13.18. Mutants on Windows and macOS lines (`foundation/created.py`, parts of
  `runtime.py` and `gitio.py`) cannot be judged here. 230 and 31 are holes on Python 3.13 and later; on 3.12 an existing test
  kills 31, and 230 was not tried there.
- The machine was overloaded for much of the run (load 20 to 36 on 4 cores), the source of most time-outs.
- The subagent that sorted the `engine` survivors stopped at a permission prompt. Its four tests were proved again in
  fresh copies, but `engine` has most of the unjudged survivors.

### Unjudged survivors

- 17: `engine/kbservice.py:933` in `KnowledgeService._find_every`, constant: `2` → `3`
- 19: `engine/service.py:5063` in `Service.adopt_names`, bound: `len(refusals) > 1` → `(len(refusals) >= 1)`
- 24: `engine/service.py:4214` in `Service.converge`, raise-removed: `raise fail("E-CLI-USAGE", "--new-ledger", "--new-ledger names a declared registry by its k` → `pass`
- 29: `engine/kbservice.py:480` in `KnowledgeService._hand_name`, constant: `1` → `2`
- 63: `engine/service.py:8277` in `Service._mentions.covered`, bound: `start + len(name) <= high` → `(start + len(name) < high)`
- 65: `engine/service.py:3515` in `Service._hooked`, bool: `script.startswith(_hook_marker(HOOKS[0])) or _gate(script, HOOKS[0]).recognised` → `((script.startswith(_hook_marker(HOOKS[0]))) and (_gate(scri`
- 94: `engine/kbfind.py:97` in `Found.__init__`, call-removed: `held.sort(key=lambda node: grammar.parse(node["address"]).number)` → `pass`
- 97: `engine/connections.py:152` in `Connections.make_room`, bound: `len(self._open) < self.limit.connections` → `(len(self._open) <= self.limit.connections)`
- 109: `doors/doorlog.py:328` in `Answers.line`, constant: `0` → `1`
- 111: `doors/lsp.py:1430` in `Server._publish`, call-removed: `self.log.event(f"check {clone.as_posix()}: {outcome_text(kind, codes)}, " f"{milliseconds(` → `pass`
- 132: `engine/service.py:4981` in `Service.declare`, call-removed: `self._refuse_floors(state, [registry])` → `pass`
- 157: `engine/bounds.py:108` in `Measure.address`, negate: `shaped is not None` → `(shaped is None)`
- 226: `engine/service.py:3479` in `Service.hooks_install`, constant: `True` → `False`
- 235: `engine/service.py:7750` in `Service._name_retirement`, negate: `bound.state == ledger.RETIRED` → `(bound.state != ledger.RETIRED)`
- 239: `engine/service.py:7559` in `Service.retire_name.compute`, constant: `True` → `False`
- 241: `engine/kbfind.py:221` in `_kinds`, negate: `line in items` → `(not (line in items))`
- 254: `engine/service.py:9815` in `Service._declare_registry`, bound: `len(found["duplicates"]) > len(records[chosen])` → `(len(found["duplicates"]) >= len(records[chosen]))`
- 308: `engine/imported.py:536` in `Imported.cites_on`, negate: `own is None` → `(not (own is None))`
- 332: `engine/bounds.py:233` in `_lines`, constant: `1` → `2`
- 395: `engine/kbfind.py:181` in `Found.weights`, constant: `0` → `1`
- 396: `engine/service.py:9826` in `Service._numberings_below`, bound: `found.numbered >= declaring.NUMBERED_LEAST` → `(found.numbered > declaring.NUMBERED_LEAST)`
- 398: `engine/imported.py:402` in `Imported._edges`, bound: `item.within[0] <= other.within[0]` → `(item.within[0] < other.within[0])`
- 400: `engine/limits.py:31` in ``, constant: `1450` → `1451`

### Time limit hit, not settled

- 84: `engine/service.py:4572` in `Service._mint_units`, call-removed: `self._check_count(reg, groups.get(request.registry, []) + members[:count])` → `pass`
- 212: `engine/imported.py:487` in `Imported.token_range.column`, bound: `end >= 0` → `(end > 0)`
- 352: `doors/lsp.py:497` in `Server.run`, negate: `"method" not in message` → `(not ("method" not in message))`
- 357: `doors/doorlog.py:323` in `Answers.line`, raise-removed: `raise KeyboardInterrupt` → `pass`

### No test shown to reach them

- 0: `engine/engine.py:663` in `Engine.admit`, raise-removed: `raise _closed_error()` → `pass`
- 8: `foundation/runtime.py:253` in `_create_private`, raise-removed: `raise FileExistsError(17, "the file exists", str(path))` → `pass`
- 23: `engine/imported.py:549` in `Imported.cites_on`, call-removed: `held.append((line["within"][0], item["address"], item))` → `pass`
- 35: `engine/service.py:1355` in `_day_edits`, return-none: `return out` → `return None`
- 43: `foundation/runtime.py:207` in `_create_private.checked`, raise-removed: `raise ctypes.WinError(ctypes.get_last_error(), f"{call} for {path}")` → `pass`
- 48: `engine/service.py:8359` in `Service._migrate_rows`, raise-removed: `raise _occupied([target.path])` → `pass`
- 51: `foundation/pattern.py:250` in `_Parser.literal`, raise-removed: `raise self.fail("a character that is no UTF-8 text", start) from None` → `pass`
- 64: `doors/mcp.py:728` in `Server._answer`, raise-removed: `raise ProtocolError(METHOD_NOT_FOUND, f"tessr system mcp does not serve {method}")` → `pass`
- 72: `doors/found.py:127` in `find_text`, call-removed: `lines.append(next_line(payload["next"]))` → `pass`
- 81: `foundation/gitio.py:508` in `_joined`, raise-removed: `raise ctypes.WinError(ctypes.get_last_error())` → `pass`
- 82: `foundation/slug.py:234` in `token_set`, raise-removed: `raise ValueError(f"unknown slug policy {policy!r}")` → `pass`
- 85: `config/template.py:164` in `parse_template`, raise-removed: `raise TemplateError(broken)` → `pass`
- 88: `foundation/created.py:89` in `_darwin_age`, negate: `libc.sysctl(name, 4, buffer, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0 or size.va` → `(not (libc.sysctl(name, 4, buffer, ctypes.byref(size), None,`
- 101: `doors/cli.py:3242` in `_text`, negate: `chain` → `(not (chain))`
- 107: `engine/service.py:4385` in `Service._fetched_configuration`, raise-removed: `raise refused from None` → `pass`
- 126: `engine/service.py:1319` in `_declaring_rows`, raise-removed: `raise fail("E-ADOPT-KNOWN", path, f"every name of the rows of {path} is bound", "a row hol` → `pass`
- 146: `doors/cli.py:2039` in `_purge_text`, call-removed: `lines.append(f"no ledger held: raise the floor to this clone's mark, {raised['head']} at c` → `pass`
- 149: `foundation/created.py:93` in `_darwin_age`, bound: `seconds <= 0` → `(seconds < 0)`
- 181: `doors/completion.py:260` in `_owner`, raise-removed: `raise ValueError("an action no parser declares")` → `pass`
- 184: `doors/found.py:107` in `_cut_line`, negate: `record["next_offset"] is None` → `(not (record["next_offset"] is None))`
- 192: `engine/imported.py:496` in `Imported.declaration_of`, constant: `0` → `1`
- 199: `foundation/wire.py:156` in `_table`, raise-removed: `raise ValueError(f"the endpoint table declares {row.method} {row.path} of class {row.cls!r` → `pass`
- 208: `engine/service.py:9381` in `Service._records`, call-removed: `out.append((item.number, item.locators[int(answer) - 1]))` → `pass`
- 214: `foundation/created.py:58` in `_windows_age`, call-removed: `kernel32.GetSystemTimePreciseAsFileTime(ctypes.byref(now))` → `pass`
- 218: `engine/engine.py:1599` in `_Server.get_request`, call-removed: `self.RequestHandlerClass.shortages.refused(refused, ACCEPT)` → `pass`
- 224: `config/detect.py:901` in `_read_back`, raise-removed: `raise fail("E-ENGINE-INTERNAL", f"{label}#{location}", "the declaration edit did not produ` → `pass`
- 227: `config/detect.py:1006` in `drop_citation_entries`, raise-removed: `raise fail("E-ENGINE-INTERNAL", f"{REGISTRIES_FILE}#citations.{name}", "an entry to drop s` → `pass`
- 228: `engine/service.py:2482` in `Service._check`, raise-removed: `raise fail("E-CLI-USAGE", "--propose", "a proposed write is judged on the working tree alo` → `pass`
- 229: `doors/cli.py:1636` in `_request`, raise-removed: `raise fail("E-CLI-USAGE", "tessr fix name", "fix name takes no name or exactly two", '"<ol` → `pass`
- 234: `foundation/lock.py:36` in `unlock`, call-removed: `os.lseek(fd, _REGION, os.SEEK_SET)` → `pass`
- 243: `engine/connections.py:162` in `Connections.make_room`, raise-removed: `raise NoRoomYet("a connection that gave way still holds its place")` → `pass`
- 252: `doors/cli.py:1573` in `_request`, raise-removed: `raise fail("E-CLI-USAGE", "tessr setup declare", "--column names the global registry's col` → `pass`
- 271: `config/config.py:77` in `_check_schema_node`, raise-removed: `raise ValueError(f"schema uses unsupported format: {node['format']}")` → `pass`
- 272: `foundation/wire.py:811` in `fix_path_refusal`, constant: `1` → `2`
- 289: `doors/cli.py:2014` in `_prompted_purge`, negate: `typed is None` → `(not (typed is None))`
- 296: `engine/engine.py:1855` in `LateReaders.ended`, bound: `now - self._written < limits.LINE_SECONDS` → `(now - self._written <= limits.LINE_SECONDS)`
- 300: `engine/service.py:5779` in `Service.sync`, swap: `drafting, "tessr sync"` → `"tessr sync", drafting`
- 304: `engine/kbservice.py:608` in `KnowledgeService._across_bindings`, call-removed: `out.append({"address": span if "::" in span else f"{line['scope']}::{span}", "scope": line` → `pass`
- 307: `engine/service.py:214` in `_shell_line`, constant: `1` → `2`
- 310: `doors/client.py:1253` in `_go_ahead`, return-none: `return _begun(conn, method, status_line)` → `return None`
- 311: `doors/client.py:843` in `Client._released`, raise-removed: `raise Superseded(time.monotonic() - since)` → `pass`
- 312: `doors/lsp.py:153` in `_moves_ledger_view`, negate: `parts[:2] == ("refs", "tessera")` → `(parts[:2] != ("refs", "tessera"))`
- 328: `engine/service.py:7034` in `Service._cloned_empty`, constant: `0` → `1`
- 340: `foundation/gitio.py:733` in `Git.popen`, raise-removed: `raise SpawnRefused(exc) from exc` → `pass`
- 343: `foundation/lock.py:57` in `wait_lock`, raise-removed: `raise ctypes.WinError(ctypes.get_last_error())` → `pass`
- 347: `doors/cli.py:1573` in `_request`, swap: `"E-CLI-USAGE", "tessr setup declare"` → `"tessr setup declare", "E-CLI-USAGE"`
- 349: `foundation/gitio.py:381` in `started_by`, negate: `real == launcher` → `(not (real == launcher))`
- 359: `engine/service.py:1494` in `_reset_unknown`, raise-removed: `raise fail("E-CLI-USAGE", "unknown", "unknown numbers are only ever released", '"released"` → `pass`
- 360: `doors/manual.py:356` in `read_case`, call-removed: `defects.append(f"{address}: numbered {number}, expected {index + 1}: questions are numbere` → `pass`
- 364: `doors/cli.py:3758` in `_ending_line`, negate: `act == "restore"` → `(not (act == "restore"))`
- 366: `foundation/wire.py:153` in `_table`, raise-removed: `raise ValueError(f"the endpoint table declares {row.method} {row.path} twice")` → `pass`
- 367: `doors/found.py:105` in `_cut_line`, constant: `1` → `2`
- 368: `engine/service.py:7301` in `Service.retire`, raise-removed: `raise fail("E-CLI-USAGE", "--now", "--plan writes nothing and --now writes the ledger at o` → `pass`
- 372: `engine/imported.py:299` in `Imported.resolution`, raise-removed: `raise absent(argument, self.clause(address))` → `pass`
- 375: `foundation/created.py:61` in `_windows_age.units`, constant: `32` → `33`
- 379: `foundation/lock.py:56` in `wait_lock`, negate: `not kernel32.LockFileEx(msvcrt.get_osfhandle(fd), _LOCKFILE_EXCLUSIVE_LOCK, 0, 1, 0, ctype` → `(not (not kernel32.LockFileEx(msvcrt.get_osfhandle(fd), _LOC`
- 382: `doors/lsp.py:960` in `Server._request`, raise-removed: `raise ResponseError(SERVER_NOT_INITIALIZED, "the server is not initialized")` → `pass`
- 385: `engine/engine.py:271` in `_is_mint`, constant: `0` → `1`
- 387: `foundation/slug.py:262` in `words`, raise-removed: `raise ValueError(f"unknown slug policy {policy!r}")` → `pass`
- 392: `engine/engine.py:1859` in `LateReaders.ended`, negate: `first` → `(not (first))`
- 397: `engine/engine.py:242` in `_agents`, raise-removed: `raise TesseraError(Diagnostic("E-CLI-USAGE", "/v1/init", "plan, when sent, is true or fals` → `pass`
- 407: `engine/service.py:8094` in `Service._move`, raise-removed: `raise fail("E-MIGRATE-STATE", key, "the registry holds unbound entries or tracked unregist` → `pass`
