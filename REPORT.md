# Red tests for the audit's findings 13 to 30 and a to g

Judged: `origin/main` at `eac7a81`, Linux, Python 3.13. The findings are those of `REPORT.md` on
`origin/claude/adr-25-38-audit-qqdw5p`, table 1 (13 to 30) and section 2 (a to g). No product code is changed.

**Result: 49 new test cases, all red.** 22 of the 25 findings have a test. Three have none, because the record decides
nothing or decides what the code does: 21, f and g. Of 26, two parts have a test and one is a question.

Every row marked *reproduced* was run again from an empty repository, by the test itself or by a separate trial.
"Lines" and "repair" are read from the code and not tried, so they are inferred.

## 1. What falsifies or loses something of the user's

| No. | Verdict | Record that decides | Test and its failure | Lines a builder changes | Repair |
|---|---|---|---|---|---|
| 17 | Reproduced, for `storage.exclude` and for `[policy]` | `ADR-26.2.21`, `AC-344` | `tests/config/test_detect_in_flight.py` (2): `tessr setup detect exited 0 and wrote a change check refuses: ['E-CHECK-FORM']` | `engine/service.py:9576-9586`, `_unmixed` returns early when no other change is in flight | Easy |
| 19 | Reproduced; `setup declare --global` is a neighbour the same test holds | `ADR-26.2.14`, `AC-299`, `AC-318` | `tests/config/test_declare_scope.py` (1): `{'name': 'work'} != {'name': 'work', 'scope': 'handbook'}` | `engine/service.py:9727`, the header is drafted with no scope | Easy |
| 27 | Reproduced, both halves | `ADR-26.2.25.6`, `AC-391` | `tests/registries/test_adoption_debt.py` (2 added): behind the horizon, `at_adoption` is 1 where the record gives 2; moved, unlisted and listed again, `adopted` is the later commit and `at_adoption` 2 where the record gives 1 | `citations/check.py:5228`, `debt_adoptions` | Easy to medium |
| 24 | Reproduced | `ADR-36.2.5`, `AC-499` | `tests/citations/test_find_counts.py::test_two_registries_entries_…`: `assert 3 == 7` | `citations/find.py:730` and `:898` count numbers, not entries | Easy |
| 28 | Reproduced; `AGENTS.md` and `CLAUDE.md` are neighbours of `llms.txt` | `ADR-26.2.26.1`, `ADR-26.2.13`, `ADR-26.2.4` | `tests/engine/test_service_bytes.py` (9): `init`: `UnicodeEncodeError`, exit 2; `check`: `E-ENGINE-UNREACHABLE`, no verdict line; `status` and `setup agents --plan`: `UnicodeDecodeError`, exit 2 | `foundation/wire.py:630`, `registries/agents.py:493` | Medium: how to write such a path in JSON must be chosen |
| 16 | Reproduced for `brief` and `resolve` of a section, and for `brief` of a misspelt and of a retired name. The `did you mean:` lines lose the scope too (seen, not tested) | `ADR-33.2.9`, `AC-429`, `ADR-26.2.24.2` | `tests/citations/test_scopes_next.py` (4): `brief pub::ADR-1.7 → next: … tessr brief ADR-1`, which is another document | `citations/scopes.py:1222`, `_scoped` rewords the location and message, not the `next:` | Easy to medium |
| 29 | Reproduced; a name retired by the other clone is a neighbour | `ADR-26.2.24.3`, `AC-373`, `ADR-26.2.24.7` | `tests/registries/test_names_plan_remote.py` (3): `the plan exits 0, and its command is refused E-NAME-TAKEN`; the same with `E-RETIRE-STATE`; the plan of `adopt docs/names.md#Gate` ends on `configuration: …`, with no `next:` | `engine/service.py:7497` plans on the local view; `doors/cli.py:3724` reads `registries[].adopted` alone | Medium; the apply line is easy |

## 2. What leaves the user with no way out

| No. | Verdict | Record that decides | Test and its failure | Lines a builder changes | Repair |
|---|---|---|---|---|---|
| 30 | Reproduced, for a numbered and a Global registry | `ADR-34.2.1`, `ADR-26.2.24.2` | `tests/recovery/test_reset_other_registry.py` (2): `next: tessr ledger reset notes --plan` is refused `E-RESET-INCLUDE`; for `lexicon`, `the next: names no command: restore refs/tessera/alloc/lexicon …, by a push` | `registries/ledger.py:1036`, `recovery/reset.py:233` | Medium to hard: the reset must take that head as a parent it reads no row from |
| 14 | Reproduced: exported again as told, the same refusal. With `tessr system fetch` in the citing clone first, the merge is accepted | `ADR-26.2.24.2`, `ADR-38.2.3` | `tests/engine/test_kbservice_scopes.py::test_the_next_of_two_files_…`: `done as told, next: export both files again … E-KB-MERGE` | `kb/merge.py:365-371` | Easy for the `next:` |
| 13 | Reproduced for `brief`, `resolve` and `find` | `ADR-38.2.4`, `AC-578` | `tests/engine/test_kbservice_scopes.py` (3): `E-ENGINE-INTERNAL`, exit 2, where `E-KB-NO-PART`, exit 1, is decided | `engine/kbservice.py:152`, `_no_part` joins a scope that is `None` | Easy |
| 22 | Reproduced | `ADR-26.2.3`, `ADR-26.2.24.2` | `tests/doors/test_cli_next_from_folder.py`: following `git push origin main && tessr init` never lands `.tessera/registries.toml` | `engine/service.py:10323`, `git status` lists no ignored file | Easy to medium |
| 23 | Reproduced; `ledger reset lexicon --plan` is a neighbour | `ADR-32.2.11`, `AC-414` | Same file (2): `this project declares no global registry`, whose `next:` is refused `E-DECLARE-TAKEN` | `engine/service.py:2028-2041`, `_registry` does not read the working tree's `[global]` | Easy |
| 18 | Reproduced | `ADR-13.2`, `AC-462`, `ADR-26.2.24.2` | `tests/recovery/test_clear_own_hook.py` (1): the printed `git commit -m "Clear Tessera"` is refused `E-CONFIG-SOURCE` by the hook the clear kept. A repair that names the hook in the `next:` passes too | `recovery/clear.py:319-332`, and where its `next:` is printed | Medium |
| 25 | Reproduced: headings below a heading are not counted. Headings directly below the title are counted and refused | `ADR-36.2.4`, `AC-580` | `tests/citations/test_find_counts.py::test_the_budget_…`: exit 0 where `E-FIND-BUDGET` is decided, for 400 nested headings | `citations/find.py:797-810`, `under` skips a part whose parent is held, and the dry run holds every part | Easy to medium |
| 20 | Reproduced; `setup declare` and `check` run from a folder are neighbours | `ADR-26.2.24.2`, `AC-289`, `AC-296`, `AC-318` | `tests/doors/test_cli_next_from_folder.py` (6): `pathspec 'sub/more.md' did not match any files`; the `next: tessr adopt docs/notes/NOTE-002.md --plan` of `check` is refused `E-ADOPT-MISSING`, since `adopt` reads its operand from the folder; ``unknown switch `m'`` for `git add -more.md` | `engine/service.py:2574` and `:10303`, `foundation/errors.py:1442`. `_with_apply` (`doors/cli.py:3724`) already writes paths from the folder | Medium, many commands |
| 21 | Behaviour reproduced, **finding refuted as a defect of the code** | `ADR-26.2.5` prints `next: git add` only "when it wrote a file" | No test: question 1 | | |

## 3. What is shown wrong

| No. | Verdict | Record that decides | Test and its failure | Lines a builder changes | Repair |
|---|---|---|---|---|---|
| 26, order | Reproduced | `ADR-36.2.7`, `AC-504` | `tests/citations/test_find_counts.py::test_address_order_…`: lines `[1, 6, 10, 3, 4, 8]` | `citations/find.py:1025` sorts by part, then by place | Easy |
| 26, `--tree` | Reproduced; the `--any` line of a query no passage holds is a neighbour | `ADR-36.2.7`, `ADR-36.2.6`, `AC-504`, `AC-498`, `ADR-26.2.24.2` | Same file (2): `next: tessr find notes --n 2 --order address quokka` reads the working tree, not `HEAD`; `next: tessr find notes --any quokka platypus` finds nothing | `citations/find.py:488`, `command` | Easy |
| 26, long line | Behaviour reproduced: a hit of 1 500 bytes, `cut`, without the word it matched | None for one line over 1 500 bytes | No test: question 4 | `citations/find.py:933` | |
| 15 | Reproduced | `ADR-38.2.3` | `tests/engine/test_kbservice_scopes.py::test_the_text_of_brief_…`: `lib::ADR-1 · None · no file in this tree · None`, where `--json` says `foreign-changed` and names both commits | `doors/cli.py:3523`, `_cited_line` | Easy |
| a | Reproduced; opened by its real path, the same clone is served | `ADR-25.2.1` | `tests/doors/test_lsp_served.py::test_a_window_opened_through_a_link_…`: no diagnostic is published | `doors/lsp.py:813`, `located`; also `serves` | Easy to medium: addresses sent back must keep the link's path |
| c | Reproduced; with the folder made first, the same steps are served | `ADR-25.2.1` | Same file, `…before_its_folder_exists…`: no diagnostic after the save | `doors/lsp.py:740`, `toplevel` keeps `None` | Easy |
| d | Reproduced; `E-CITE-UNKNOWN` in a declared scope is a neighbour | `AC-224`, `ADR-25.2.7` | Same file (2): `(4, 4) == (4, 15)` | `citations/check.py:4840` | Easy |
| e | Reproduced | `ADR-25.2.6.1` | Same file, `…checkout…`: nothing is published, so the old error stays | `doors/lsp.py:1321`, and `serves` | Easy to medium |
| b | Reproduced | `ADR-25.2.6.1`, "no token is red without its reason in the Problems list". Its list of watched paths says otherwise: question 6 | Same file, `…fetched_policy…`: `refused tokens [(0, 4, 7, 4)], diagnostics None` | `doors/lsp.py:1305`, `_git_change`, and the watchers it registers | Medium |
| f | Wait reproduced: three `brief` in 5.7, 5.2 and 5.2 s, one `ls-remote` each. **Refuted as a defect of the code** | `ADR-1`'s amendment of 2026-12-15 and `AC-272`: doors ask, bounded at 5 s, and a refused answer is not kept | No test: question 7 | | |
| g | Reproduced. **The code follows the letter of the record** | `ADR-37.2.3` and `AC-556`: "the same arguments" | No test: question 8 | `doors/cli.py:1303` | |

## 4. Questions for the owner

1. **21.** After `tessr fix` wrote a file that was not staged, the hook says `next: tessr fix`, and a second `fix`
   prints `0 rewritten, 0 left` with no `next:`. Should `fix` print `git add` for as long as the index lacks its
   rewrite, or should the hook say it? `ADR-26.2.5` and `AC-289` say "when it wrote a file".
2. **14.** Should two files at one commit be refused at all when only the Ledger differs? `ADR-38.2.3` says a commit
   names its whole history, but a retirement moves the Ledger with no commit. The test accepts either answer.
3. **15.** Must the text of `brief` list the citers of other parts, as `--json` does in `across`? It prints
   `cited by (0)`. The test asks only for the two commits.
4. **26.** `ADR-36.2.7` cuts a passage to whole lines, and to 1 500 bytes. One matching line longer than that cannot
   satisfy both. Should the cut be made around the match?
5. **30.** A mistyped push leaves the Ledger of `adr` at the ref of `notes`, and `tessr mint adr` is then refused
   `E-ALLOC-REGRESSION`. `ADR-34.2.5` refuses no other registry for "no Ledger commit". Does another registry's
   Ledger count as one? The test holds only that the printed command runs.
6. **b.** `ADR-25.2.6.1` ignores every path of the git directory but the Ledger refs, `packed-refs` and the scopes, yet
   a fetched policy arrives in `refs/remotes`. Should the list gain that path, or tokens wait for the judgement?
7. **f.** `ADR-25.2.6.1` promises that the editor never touches the network. `ADR-1`, amended later, lets a door ask the
   remote. Which one yields for the editor, and should a silent answer be kept for a while?
8. **g.** Should `cd widget && tessr fix widget/docs/notes.md` drop the folder from the path? `ADR-37.2.3` says "the same
   arguments", and `ADR-26.2.24.2` says that every `next:` runs as printed.
9. **28.** How should a path that is not UTF-8 be written in a draft and in a finding? The tests ask only for an answer.
10. **29.** `ADR-26.2.24.3` leaves the Global registry's `mint --plan` "unchanged". Should it end on an apply line too?

## 5. Verified

- **Every new test is red**, run in three groups, then the changed file alone:
  `python3 -m pytest -q -p no:cacheprovider --tb=no <files>` → `12 failed`, `12 failed`, `23 failed`;
  `tests/registries/test_adoption_debt.py` → `2 failed, 8 passed`, the 8 being the tests it already held.
- **Layout and references:** `tests/system/test_layout.py tests/system/test_criteria_coverage.py` → `82 passed`.
- **Lint:** `ruff check src tests tools ci`, at the pinned 0.17.3 → `All checks passed!`
- **`tessr check`**, in a throwaway clone of the branch behind a local bare copy, this report included →
  `✓ 0 findings`.
- **Controls:** a and c are green when the link or the late folder is taken away; 14 is green when `tessr system fetch`
  is run before the second export; 25's refusal is given when the headings are not nested.
- **Looked at and sound:** `find --every-registry` refuses `--title` and `--heading`, so the counting by number of 24
  drops no hit there. `mint lexicon <name> --plan` does read the remote.

## 6. Inferred

- The lines to change and how hard each repair looks. No repair was tried, so no test has been seen green on a repair.
- 24 to 26 should hold over a merged file too, which runs the same `find`.
- The tests of 28 are skipped outside Linux, where a file system may refuse such a name. The test of a is skipped where
  symbolic links cannot be made.

## 7. Not covered

- Windows, macOS, and any Python but 3.13. The whole suite was not run, only the files named above.
- The audit's time for 25 (28 s): the test asserts the refusal, not the time.
- For 20, only `fix`, `check`, `setup agents` and `setup declare` were followed from a folder, not every command that
  prints a path.
- For 13, the MCP door was not tried.
- For 27 to 29, no linked worktree and no draft mode. For the editor, no real client: a JSON-RPC session stood in.
- The findings the audit held back for security were not looked for.
