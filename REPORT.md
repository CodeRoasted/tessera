# Report: the red tests of three odd inputs

Branch `claude/tessr-odd-inputs-tests-vzkhl5`, from `contract/odd-inputs` (`802a8d91`), which already held the tests of
`kleio/robust-inputs` (`e6de1eec`). Tests and this report only: no product code, no registry, no document changed.
Every id below is in backticks, so this report cites nothing.

## The result

**67 cases fail and 21 pass on this branch. All 88 pass on a minimal prototype.** Each case names `AC-draft-bd6c7f-1`
in a `# refs:` line, and none carries a number in its name.

| Clause | Tests in | Red | Green |
|---|---|---|---|
| A number of any length | `tests/citations/test_check.py`, `tests/citations/test_resolution_long_numbers.py` | 17 | 10 |
| A word that is not UTF-8 | `tests/doors/test_cli_words_not_utf8.py` | 27 | 5 |
| A file that cannot be read | `tests/registries/test_trees_unreadable_document.py` | 15 | 4 |
| A file name that is not UTF-8 | `tests/registries/test_trees_names_not_utf8.py` | 3 | 2 |
| An internal failure, and the engine log | `tests/engine/test_engine_internal_log.py` | 5 | 0 |

`tests/support/odd.py` holds the criterion's fixture and an engine that writes down each request it reads.

**The green cases** are clauses that today's code already meets:

- 11 are named `test_green_control_…`: `café` in UTF-8, the two exempt commands, the answers that do not need the
  closed file, the answers that name no such file.
- 10 are the short numbers (1 or 4,300 digits) of the number tests. They are parameters of those tests, not named so.

## For the builder

- **`test_no_criterion_marked_not_built_has_a_test` fails on this branch**, because the criterion still opens with
  `Decided, not built`. That paragraph must leave in the change that builds it. I did not touch the contract.
- **The tests of a closed file skip under root**, so a run as root proves nothing about them.
- **A lone surrogate in an assertion message stops a whole pytest-xdist run** (`DumpError: strings must be utf-8
  encodable`). `Watched.tessr` in `tests/support/odd.py` escapes it.

## Questions on the contract

I chose nothing here. Where a test had to pass over the point, it accepts either answer.

1. **Must a long number be printed whole?** The criterion compares two findings "digits aside", so a `check` that cuts
   the number to 4,300 digits passes. Only `brief` and `resolve` are held to the whole id, in their location.
2. **How does the log write the phase?** No text gives the word. The test wants `read`, `while` or `after`, which are
   both the engine's own names and words of `found`. A log that says "during" would fail.
3. **What is "one record"?** The test takes it as: the endpoint's path is stated once, outside printed source lines.
4. **Are an exception's notes (`add_note`) part of its text?** Python prints them in a traceback. Not tested.
5. **What do `find`, `fix --plan` and `check --tree staged` answer when a file of `.tessera/` is closed?** The criterion
   names only `check`, `brief` and `resolve`. Today `check --tree staged` gives `E-ENGINE-INTERNAL` when
   `registries.toml` is closed, and exits 0 when `moves` is.

## Verified

Trials ran in this session's container (Linux, Python 3.13, pytest 9.1.1) as an account that is not root, in copies of
the repository. Every fixture has a local bare remote. No `tessr` command ran in this repository but `--version`.

### The runs

All with `python3 -m pytest -n 4 --dist worksteal -p no:cacheprovider` over the six files,
`-k "any_length or utf8 or closed or cannot_be_read or first_such or no_such_file or internal_failure or cannot_be_encoded"`.

| Tree | Output |
|---|---|
| the contract's tests as received | `9 failed, 4 passed` |
| this branch | `67 failed, 21 passed` |
| the prototype, three times | `88 passed`, `88 passed`, `88 passed` |

`ruff check src tests tools ci`, at the pinned 0.17.3: `All checks passed!`

### Why each red fails

Quoted from the run on this branch; one line stands for the cases of its kind.

| Test | What the run says |
|---|---|
| `check`, `fix --plan`, `system graph` with 4,301 and 20,000 digits; `LEX-` with 4,301 | exit 2, `E-ENGINE-INTERNAL`, `AttributeError: 'NoneType' object has no attribute 'prefix'` |
| `brief` with 4,301 and 20,000 digits | `E-BRIEF-TERM`: "no name of the global registry global … is the argument" |
| `resolve`, the same | `E-RESOLVE-ADDRESS`: "the address does not resolve as written (it does not parse)" |
| a word, engine running: `brief`, both `find`, `resolve`, `mint`, `adopt` | `the refused command sent a request` |
| a word, no engine: `brief W`, `find W x`, `resolve W` | `E-ENGINE-UNREACHABLE`, after the deadline |
| the same: `adopt W`; `mint dec W`; `find dec W` | `E-ENGINE-LOST`; `E-ENGINE-INTERNAL`; `E-FIND-QUERY` |
| the same: `explain W`; `frob W` | `E-EXPLAIN-UNKNOWN` (`--json is no option` with `--json`); `frob is no command of tessr` |
| the same: `kb verify W` | `E-KB-MEMBER`; with `--json`, `Traceback (most recent call last):` |
| a closed document or `notes.md`, 9 cases | `E-ENGINE-INTERNAL`, `PermissionError: [Errno 13] Permission denied` |
| a closed `registries.toml` or `moves`, 6 cases | the same, where `E-CONFIG-SOURCE` is due |
| a name that is not UTF-8, 3 cases | `sent 31 times`, `32`, `33`: then `E-ENGINE-UNREACHABLE` |
| the log, 4 cases | `the engine log lacks ['planted_call_1', 'planted_call_2', …` |
| the log, an answer that cannot be encoded | `the client sent the read 2 times` |

### The tests can fail

Each line is one change to the prototype, then the run of the file it concerns. The tests then got only longer lines
wrapped and one more assertion in the exempt commands' control.

| Change to the prototype | Outcome |
|---|---|
| the log holds the exceptions' texts; or the cause's alone | 4 failed; 4 failed |
| the log keeps 8 outermost calls; or 8 innermost; or no chained exception | 4 failed each |
| the record is written twice; or lacks the phase; or the method and path | 5 failed each |
| no record for the Prompt hint | 1 failed, the hint's case |
| an answer that cannot be encoded is dropped, as today | 1 failed |
| the word is refused only without `--json` | 18 failed |
| `system hint` refuses the word too; or any non-ASCII word is refused | 1 failed; 2 failed, the green controls |
| the refusal is at the last such name; or does not name the file | 1 failed; 3 failed |
| `E-GIT` for a file of `.tessera/` too | 6 failed |
| a closed file is read as empty | 15 failed |
| **a long number is cut to 4,300 digits** | **0 failed: question 1** |

### The prototype

80 lines added in a throwaway copy, never committed: a number type that keeps its digits, a check of the words at the
top of `_run`, a refusal where `trees.py` and `config.py` read a file, an encoding check in `_answer`, and a record
printed in `_internal_payload`. It shows that the tests can pass together. It is no proposal: it compares two long
numbers by their first 4,300 digits.

### The rest of the suite

`tests/system/test_layout.py`, `tests/system/test_criteria_coverage.py`, `tests/harness`, `tests/citations/test_check.py`
and `tests/system/test_dogfood.py`, on the contract's commit and on this branch, both from this container's shallow clone:
`10 failed, 271 passed, 2 skipped, 8 errors`, then `20 failed, 276 passed, 2 skipped, 8 errors`. Beyond the tests this
branch changes:

- **One failure is new**: `test_no_criterion_marked_not_built_has_a_test`, as said above.
- **13 are in both runs.** 9 of them are in `test_dogfood.py`, for want of history. In an unshallowed copy that file gives
  `1 failed, 14 passed`: `test_the_validation_of_three_drafts_…` counts this branch's own draft as a fourth, as the
  contract's report says. The other 4 are in `tests/harness`, `AssertionError: exit 4`; I did not look for their cause.
- **One error moves**: `1 engines of test clones … outlived the session`. It names an engine of a dogfood test, and lands
  on whichever test ends the session.

In the unshallowed copy, this branch committed:

- `tessr check` and `tessr check --tree staged`: `✓ 0 findings`. `tessr check --tree HEAD`: 25 `E-CITE-PROVISIONAL`, the
  provisional id alone.
- `tessr draft stop --plan`, exit 0: `would grant AC-draft-bd6c7f-1 -> AC-610`, its rewrites in the `# refs:` lines too.

### A push to know of

My second commit first went out under the container's identity, `Claude`. I rewrote that one commit as `Claudia` and
pushed it with `--force-with-lease`. The remote branch held only my own two commits at that moment.

## Inferred, not run

- **CI.** GitHub's runners do not run as root, so the tests of a closed file should run there, not skip.
- **macOS.** The tests of a word and of a closed file have no Linux-only step that I know of.
- **No wait.** No new test sleeps. The client's deadline is cut to 2 s, and only a failing test reaches it. The log is
  read after `tessr system engine stop`, which returns once the engine has let its lock go.

## Not covered

- **`café` typed in a Latin-1 locale**, which `ADR-3.3.11` accepts: this container has only `C`, `C.utf8` and `POSIX`.
- **A limit of the system on a file's read** must stay `E-ENGINE-EXHAUSTED` (`ADR-8.2`): no test here says so.
- **The language server and the MCP door**: no odd input is sent through them, nor a request body holding a lone
  surrogate. Nor is what the language server answers while a file of `.tessera/` is closed.
- **A closed folder**, and a file deleted between its listing and its read.
- **Other places for the word**: an option's value (`check --tree <w>`), or a word before the command. The criterion
  lists nine commands, and those are the ones tested.
- **`system graph` over a name that is not UTF-8** is sent again until the deadline today. The criterion does not name it.
- **Windows**: every test of a word, a closed file or a file name skips there.
- **The whole suite** was not run, only the files above.
