# The editor's door and the MCP door under generated sessions

Tree tested: `origin/main` at `eac7a81`, build `aa82d72767af`, Python 3.13, Linux, 4 cores, on 2026-12-23. No product
code is changed. Every trial ran in a throwaway repository under a scratch directory.

**Result: 16 confirmed defects, 8 in each door, each with a red test.** On ordinary editing the language server agreed
with the command line: 250 generated sessions, 3,153 steps and 18,430 requests found one disagreement (L3). Probes
written by hand found the other seven. Of the MCP door's eight, the generated calls found seven, and M3 was found by hand.

| File | What it is |
|---|---|
| `tests/doors/fuzz_lsp.py` | generated editor sessions, compared with `tessr` in a mirror clone |
| `tests/doors/fuzz_mcp.py` | generated tool calls, compared with the command line |
| `tests/doors/test_lsp_sessions_red.py` | 10 tests, 15 cases, all red |
| `tests/doors/test_mcp_sessions_red.py` | 8 tests, 18 cases, all red |

## 1. Verified: the language server

Command: `python3 -m pytest -n 2 -q -p no:cacheprovider tests/doors/test_lsp_sessions_red.py`, output
`15 failed in 41.50s`. Every case was red in two runs.

**Wrong or missing answers in ordinary use**

| # | What happens | Test |
|---|---|---|
| L1 | **A file in a folder the server met too early is ignored until the server restarts.** The server asks about a file whose folder is not there yet (a new file in a new folder, or a tab of a file only another branch holds) and keeps "no clone" for that folder. Once the folder exists and the file is saved and tracked, `tessr check` refuses `DEC-99` in it, and hover, colours and diagnostics stay empty. A server started then shows them. Cause: `Server.toplevel` caches the failure. | `test_a_document_asked_about_before_its_folder_exists_…`, `test_a_new_file_in_a_new_folder_…` |
| L2 | **A clone opened through a symbolic link gets nothing.** Every request answers `null` and nothing is published, while `tessr resolve DEC-2` answers in the same folder and the server's log says `folder ".../link": served`. Cause: `Server.located` compares the link's path with git's real path. | `test_a_clone_opened_through_a_symbolic_link_is_served` |
| L3 | **A staged move hides an error until the save.** An entry's file is moved below its registry's folder, the move is staged, and an edit is typed but not saved. The editor shows no error and `DEC-2` opens. `tessr check` on the same text refuses `E-ENTRY-UNBOUND`, and `DEC-2` resolves nowhere. With the move unstaged, or out of that folder, both agree. | `test_a_moved_entry_edited_in_a_buffer_…` |

**Internal errors and long waits**

| # | What happens | Test |
|---|---|---|
| L4 | **Half of a surrogate pair in one buffer fails the whole clone.** A JavaScript editor writes it as `\ud83d`, valid JSON. The editor shows `E-ENGINE-INTERNAL` with a traceback, and another open document loses its card. | `test_a_buffer_holding_half_of_a_surrogate_pair_…` |
| L5 | **A deeply nested document ends in `E-ENGINE-INTERNAL`** (`RecursionError`), in `tessr check` too, which exits 2. Seen with 1,000 nested block quotes (700 pass) and 600 nested list items (450 pass in 4.9 s). | `test_a_deeply_nested_document_…` (2) |
| L6 | **One long line makes a hover wait over 10 s.** The line `See DEC-2 and DEC-99 by the Ledger. ` was repeated: 5,000 times 4.9 s, 7,000 times 8.1 s, 10,000 times (360 kB) 21 s, 20,000 times no answer in 60 s. A profile put the time in `naming._Lines.blocked_span`, which reads every citation of the line for each name on it. | `test_a_long_line_of_names_and_citations_…` |
| L7 | **A message with wrong parameters ends the server**, exit 1 with a traceback: no `textDocument`, `params` a list, a URI that does not parse or holds `%00`, an `id` that is a list, a `didOpen` with no document. UGD-5.2.2 calls that exit "a defect of the server". No real editor was seen to send one. | `test_a_message_with_wrong_parameters_…` (6) |
| L8 | **A message nested 200,000 deep ends the server** (`RecursionError`), where UGD-5.2.3 promises `-32700` or `-32600` and a server that serves on. | `test_a_deeply_nested_message_…` |

## 2. Verified: the MCP door

Command: `python3 -m pytest -n 2 -q -p no:cacheprovider tests/doors/test_mcp_sessions_red.py`, output
`18 failed in 39.79s`. Every case was red in three runs.

**Answers that cannot be read to their end**

| # | What happens | Test |
|---|---|---|
| M1 | **Paging never ends when one item is larger than `max_bytes`.** `list` answers `{"next_offset":1,"offset":1,"returned":0,"total":3}` for ever; `cites` and the lists of `brief` do the same. `find` refuses this case. Seen at `max_bytes = 4096` with a 4,500-character title. | `test_a_list_holding_an_item_over_max_bytes_…` (2) |
| M2 | **Reading on from a brief's own record loses citers.** Its `cited_by` record counts every citer, but `list: "cited_by"` holds only those within the cite-from policy: 4 in total, 2 read. | `test_the_citers_a_brief_cut_…` |
| M3 | **`check` gives no verdict beside much debt.** With 300 findings of debt and a clean tree it is refused `E-MCP-BOUND` (54,744 bytes), and no argument makes the answer smaller. *This one is yours to judge:* UG-6.4 promises a verdict and a bounded answer, while UGD-6.4.1 lists `errors` alone as bounded. | `test_a_check_beside_much_debt_…` |

**Crashes, internal errors and long waits**

| # | What happens | Test |
|---|---|---|
| M4 | A lone surrogate in an address (`"\ud800"`): the call waits about 30 to 42 s, then answers `E-ENGINE-UNREACHABLE` although the engine is serving. | `test_a_lone_surrogate_in_an_address_…` |
| M5 | A lone surrogate the door repeats in its refusal (tool name, argument name, method): the door exits 1. | `test_a_lone_surrogate_the_door_echoes_…` (3) |
| M6 | A NUL in `tree` answers `E-ENGINE-INTERNAL` in `resolve`, `brief`, `check`, `list` and `find`, where `E-CLI-USAGE` is promised. | `test_a_tree_holding_a_nul_…` (5) |
| M7 | A tool name that is no string ends the door, exit 1, where `-32602` is promised. | `test_a_tool_name_that_is_no_string_…` (4) |
| M8 | A message nested 100,000 deep (`RecursionError`) leaves the door running and silent: neither it nor any later call is answered. | `test_a_message_nested_too_deep_…` |

L4, M4 and M5 sit near the known "words that are not UTF-8". They are listed because the input is valid ASCII JSON.

## 3. Verified: the harnesses

**The runs of the language server.** Each step is one operation, judged by `tessr check --json`. The reads at up to two
citations of an open buffer are judged by `tessr resolve` and `tessr brief`, and completion by `tessr status`.

| Command, after `python3 tests/doors/fuzz_lsp.py` | Output |
|---|---|
| `--seeds 10-129 --steps 12`, `KEPT_FOLDERS=1` | `120 sessions, 1433 steps, 5672 requests, 1 failed` (seed 69, L3) |
| `--seeds 300-329 --steps 12` | `30 sessions, 360 steps, 2856 requests, 0 failed` |
| `--seeds 400-459 --steps 12`, `KEPT_FOLDERS=1` | `60 sessions, 720 steps, 4877 requests, 0 failed` |
| `--seeds 500-539 --steps 16` | `40 sessions, 640 steps, 5025 requests, 0 failed` |

- `KEPT_FOLDERS=1` creates the folders in advance, which hides L1 so that other failures show.
- Seeds 10-129 ran before the generator gained renames of an anchor and reads of names, so seed 69 now draws another
  session. Its shrunk session is below and still fails.

**Counterexamples of editor sessions, each replayed twice with the same result**, with `--replay '<session>'`:

- L3, shrunk from 5 operations to 4:
  `[["open", 0, "docs/dec/DEC-1.md"], ["type", 0, 1, 77, "DEC-1.", false], ["rename", 0, 8, "docs/dec/DEC-7.md"], ["add", 0]]`
  gives `published, not in tessr check: [('docs/dec/DEC-7.md', 0, 0, 'E-ENTRY-NAME')]; check: []`.
- L1, a session of 3 operations written by hand:
  `[["new",0,"notes/later.md","See DEC-1.\n"],["save",0,0],["add",0]]`
  gives `silent-file: notes/later.md is tracked, saved and open, and the server answers null for it`. With
  `KEPT_FOLDERS=1` the same session passes.

**The MCP runs**, with `python3 tests/doors/fuzz_mcp.py`; `--known` leaves out M1 to M8:

- Seeds 4-30 with `--known`: 27 sessions, 4,147 calls, no failure. That was before the generator edited the working tree.
- Seeds from 101 with `--known` and those edits: stopped by hand after at least 23 seeds and 3,305 calls, no failure.
- Shrunk and replayed twice from a seed: M1 (13), M2 (2), M4 (1), M7 (13). Found by a seed but not shrunk: M5 (3, 6, 8
  and others), M6 (10), M8 (6). M3 was found by hand. The inputs of these four are single calls.

**Planted faults, which prove that the harnesses can fail:**

- `fuzz_lsp.py --seeds 0-3 --steps 8 --plant --no-shrink`, a server one edit behind its editor:
  `4 sessions, 23 steps, 73 requests, 3 failed`. Seed 2 shrank to 2 operations and replayed twice.
- `fuzz_mcp.py --seeds 2 --known --plant`, a door that drops the last item of a page: 12 faults, the first
  `cites: read 4, total 5`.
- The first fault planted in the language server, a `didClose` that is ignored, went unseen in 4 short sessions. It was
  replaced by the one above, so these sessions are weak on what a close must forget.

**Probes that found nothing wrong:** a linked worktree, two clones under one folder, a killed engine, a clone moved away and
back, 300 hovers with half of them cancelled, a broken then repaired configuration, merge conflict markers, a path with
spaces and `#?%é`, CR, CRLF and Unicode line separators, a 20,000-line file (slowest answer 2.0 s).

## 4. Inferred, not verified

- L6: the growth comes from names times citations on one line. The profile and the timings agree; no fix was tried.
- The timings were taken while other runs used the machine, so a quiet one is faster.
- M1 at the default `max_bytes` of 48,000 needs one item of about 48 kB. Only 4,096 was run.
- L7: an editor's own bug or a plugin could send such a message. None was observed.

Seen once and given no test: `find` with 2,000 repeated words took 17.1 s, and with 3,000 distinct words and `any` 20.7 s,
over 400 documents. A refusal repeats its argument whole, so a 70,000-character address gave a 140,266-byte answer.

## 5. Not covered

- **Language server:** a real editor (the client is scripted), macOS and Windows, the terminal links and the preview,
  Scopes, drafts, retired entries, an editor that watches no file (each step sends a watch event), and the text of a
  diagnostic (its code and its start are compared). Completion was compared after `DEC-` and `SPEC-` only.
- **MCP door:** `import` and knowledge folders, a folder above a clone, Scopes and `across`, a clone with a remote (so the
  first fetch was never waited for), cancellation, the rate limit, closing the door in mid-session, two doors at once.
- **`next:` lines:** only those that hold a whole read-only `tessr` command were run. Those that say `call <tool> with …`,
  prose, and commands that write were not.
- **The MCP comparison:** `cites` and `citers` were compared with the engine's unbounded answer, since no command prints
  them; of a refusal, the code was compared and not the text.
- **The full test suite** was not run: this branch adds files under `tests/doors/` and this report. `ruff check src tests
  tools ci` passes.
