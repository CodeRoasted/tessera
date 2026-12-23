# Report: the tests of three odd inputs, finished

Branch `claude/tessr-odd-inputs-tests-yunpj6`: the tests of `claude/tessr-odd-inputs-tests-vzkhl5` (`ef96d3dd`), with
`contract/odd-inputs` (`4701423c`) merged in without a conflict. I changed tests and this report only: no product code,
registry or document. This report replaces the first one, which `ef96d3dd` keeps. Its ids are in backticks and cite
nothing.

## The result

**74 cases fail and 23 pass on this branch. All 97 pass on a throwaway prototype.** The first report had 67 and 21.
**The fault that survived the first report, a long number cut to 4,300 digits, now turns 10 cases red**, and each of the
other 17 still turns at least one red.

| Clause of `AC-draft-bd6c7f-1` | Red | Green | Added |
|---|---|---|---|
| A number of any length | 17 | 10 | no case; the length of every run of nines |
| A word that is not UTF-8 | 27 | 5 | nothing |
| A file that cannot be read | 20 | 6 | 5 red, 2 green |
| A file name that is not UTF-8 | 5 | 2 | 2 red |
| An internal failure, and the engine log | 5 | 0 | no case; the record's line, its phase, the notes |

**The contract and the author's table agree**: I found no point where one says otherwise. Where the contract says more
than the table, the tests follow the contract:

- **The record's start**: the time and the engine's pid stand before `E-ENGINE-INTERNAL` (`ADR-3.2`, `UGD-21.22.2`).
- **The record's frames**: each frame that the answer's `found` shows is in the record by its file, its line and its
  function (`ADR-3.2`).
- **One record**: a second line that holds `E-ENGINE-INTERNAL` fails the test, even under another phase.

## For the builder

- **`test_no_criterion_marked_not_built_has_a_test` fails on this branch**, because the criterion still opens with
  `Decided, not built`. That paragraph leaves in the change that builds it.
- **`adopt` without `--plan` must refuse before it grants.** A refusal made only when the answer is written comes too
  late, and the test sees it.
- **The tests of a closed file skip under root**, so a run as root proves nothing about them.

## Verified

The trials ran on Linux with Python 3.13, pytest 9.1.1 and pytest-xdist 3.8.0, as an account that is not root, in copies
of the repository. Each fixture has a local bare remote.

### The runs

`python3 -m pytest -p no:cacheprovider -n 4 --dist worksteal -q --tb=line` over the six files of the first report, with
its `-k "any_length or utf8 or closed or cannot_be_read or first_such or no_such_file or internal_failure or
cannot_be_encoded"`:

| Tree | Output |
|---|---|
| this branch, twice | `74 failed, 23 passed`, `74 failed, 23 passed` |
| the prototype, three times | `97 passed`, `97 passed`, `97 passed` |

`python3 -m ruff check src tests tools ci`, at the pinned 0.17.3: `All checks passed!`

### Why the new cases are red

| Case | What the run on this branch says |
|---|---|
| `find dec x` and `fix --plan`, `registries.toml` or `moves` closed | `E-ENGINE-INTERNAL`, `PermissionError: [Errno 13] Permission denied` |
| `check --tree staged`, `registries.toml` closed | the same |
| `adopt docs/dec` | `E-ENGINE-INTERNAL`, `a failure while adopt ran (its effect may…`, a `UnicodeEncodeError` |
| `adopt docs/dec --plan` | the request is sent more than 30 times, then `E-ENGINE-UNREACHABLE` |
| the four internal failures | `not one line holds 'E-ENGINE-INTERNAL on POST /v1/…: <phase>: '` |

The two new green cases are `check --tree staged` with `moves` closed: same answer as before, and `E-MOVES-LINE` alone
when the staged file holds `no such kind`.

### The faults of the first report, replanted

Each line is one change to a fresh copy of the prototype, then the run of the test files it concerns.

| Fault | Outcome |
|---|---|
| **a long number cut to 4,300 digits** | **10 failed** (first report: 0) |
| the log holds the exceptions' texts; or the cause's alone | 4 failed; 4 failed |
| the log keeps 8 outermost calls; or 8 innermost; or no chained exception | 4 failed each |
| the record is written twice; or lacks the phase; or the method and path | 5 failed each |
| no record for the Prompt hint | 1 failed |
| an answer that cannot be encoded is dropped | 1 failed |
| the word is refused only without `--json` | 18 failed |
| `system hint` refuses the word too; or any non-ASCII word is refused | 1 failed; 2 failed |
| the refusal is at the last such name; or does not name the file | 1 failed; 5 failed |
| `E-GIT` for a file of `.tessera/` too | 11 failed |
| a closed file is read as empty | 20 failed |

One of the 10 is no proof: with `DEC-0` and 4,300 nines, `message` writes 4,301 digits, so this planted cut touches the
control too. The cases with `DEC-` and `LEX-`, `brief` and `resolve` fail on the longer numbers themselves.

### Faults of the contract's five answers

| Fault | Outcome |
|---|---|
| the cut in `message` alone; or in `found` alone | 6 failed; 9 failed |
| the cut by `check` of `DEC-` alone; of `LEX-` alone; by `brief` and `resolve` alone | 5 failed; 1 failed; 4 failed |
| the number cut to 20 digits and an ellipsis | 14 failed |
| the log holds the notes; or the cause's notes alone | 4 failed; 4 failed |
| the phase is one word; or the words of "after" are cut short | 5 failed; 1 failed |
| one line for each exception; or a second record under another phase | 4 failed; 5 failed |
| the record lacks the time and pid; or the frames' lines; or the cause's type | 5 failed; 5 failed; 4 failed |
| `next:` restores a closed file of `.tessera/`; or `message` differs there | 11 failed; 11 failed |
| `find` and `fix` keep `E-ENGINE-INTERNAL` there | 4 failed |
| `check --tree staged` keeps it while `registries.toml` is closed | 1 failed |
| `check --tree staged` is refused while `moves` is closed | 4 failed |
| `check --tree staged` passes over the staged `moves` while the disk's is closed | 1 failed |
| `adopt` is refused only when its answer is written; or after it moved the Ledger | 1 failed; 1 failed |

- **One change turned nothing red**: `adopt --plan` refused only when its answer is written. It is no fault: a plan
  grants nothing, and the answer is the same.
- **One fault first planted nothing.** "Passes over the staged `moves`" gave `26 passed` three times, because my change
  sat where the engine never ran it. The table holds the run after I moved it.
- In "refused while `moves` is closed", 2 of the 4 fail because that change also refuses an absent `moves`.

### The prototype

A throwaway copy, never committed. It lifts Python's limit on long numbers, refuses a word that is not UTF-8 before the
parser, and turns a refused read of a working-tree file into the contract's error at one place in the engine. It looks
for a name that is not UTF-8 in each answer, and before `adopt` runs, and writes the record where the engine builds
`E-ENGINE-INTERNAL`. It shows that the tests can pass together, and is no proposal: it measured neither the cost of long
numbers nor the rest of the suite.

### The repository's own checks

In an unshallowed copy of this branch's test commit (`baf7fb8b`), its `origin` a local bare mirror:

- **The six files whole, `test_layout.py` and `test_criteria_coverage.py`**: `77 failed, 166 passed`. That is the 74, the
  `not built` test above, and 2 wheel tests that could not read this container's certificate file. With a readable copy
  of that file, `test_layout.py -k wheel` gives `2 passed`.
- **`tessr check` and `tessr check --tree staged`**: exit 0, `✓ 0 findings`. `tessr check --tree HEAD`: exit 1, 28
  `E-CITE-PROVISIONAL` and no other code, as a branch that drafts gives.
- **`tessr draft stop --plan`**: exit 0, `would grant AC-draft-bd6c7f-1 -> AC-610`, its rewrites in the tests' `# refs:`
  lines included. It also plans to delete five `retire` lines of `.tessera/moves` that are already recorded (`AC-77`,
  `AC-89`, `AC-205`, `AC-262`, `AC-508`); they are not of this branch. I did not validate.

## Inferred, not run

- **CI**: GitHub's runners do not run as root, so the tests of a closed file should run there, not skip.
- **macOS**: the tests of a word, a closed file and the log have no Linux-only step that I know of.

## Not covered

- **`another path`**, which the record writes when the request names no endpoint (`ADR-3.2`): no test sends one.
- **Every frame, by its line**: the tests hold the record to all 21 planted functions, but to a file and a line only for
  the frames that `found` shows.
- **`check --tree <commit>`** with a closed file of `.tessera/`, and `check`'s missing stamp there, beyond the empty
  standard output.
- **What the language server answers** while a file of `.tessera/` is closed, and any odd input through it or the MCP
  door.
- **`adopt` over several documents**, one of them well named: the fixture has one unadopted document.
- **From the first report, still open**: `café` typed in a Latin-1 locale, a limit of the system on a file's read
  (`E-ENGINE-EXHAUSTED`), a closed folder, a file deleted between its listing and its read, an option's value that is not
  UTF-8, `system graph` over a name that is not UTF-8, and Windows, where these tests skip.
- **The whole suite**: I ran only the files named above.
