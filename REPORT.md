# Red tests of the engine's environment

Branch `claude/engine-environment-tests-xa20j0`: the tests of `claude/engine-environment-tests-10ny24`, with
`contract/engine-environment` merged in at bd4f1fdf. It changes tests and this report only. No file of `src/` is
changed, and no Registry, Ledger or `refs/tessera/*` of this repository was written.

- **151 tests, and one kit test of the Claude Code mod.** On main's code 107 are red, and the kit test too. The other 44
  hold already.
- **On a throwaway prototype of the contract, 150 pass.** The last one, the scan of the engine's code, passes once its
  list names the prototype's files. The mod's kit test stays red, since no prototype changes the mod.
- **The harms are real on today's code.** A program that a user's clone names ran as uid 0, under `sudo`, and also with
  `GIT_DIR` set once the clone was replaced. Root's `tessr` wrote through links outside the clone. A command was shown
  another one's `API_TOKEN`.
- **47 of 48 planted faults are caught.** The one left changes nothing that a test could see. Four others survived at
  first: two tests were rewritten for them, and two were added.
- **CI needs nothing new.** The parts of `tests.yml` can run the account tests, since GitHub's runners give `sudo -n`.
- **Nine points for the contract's author** are below.

| File in `tests/engine/` | Tests | Holds |
|---|---|---|
| `test_engine_accounts.py` | 5 | `sudo` is refused: client, engine, hook |
| `test_engine_accounts_replaced.py` | 13 | root's clone replaced by the user's: no program runs, nothing is written outside |
| `test_engine_accounts_files.py` | 15 | a link, a log or a lock in root's own clone; a Python without `rename` |
| `test_engine_accounts_served.py` | 10 | root served, another account's engine, the way out, nobody asked to act as root |
| `test_service_environment.py` | 40 | the rows, the two changes that alter no answer, the bytes of declared records |
| `test_service_environment_memory.py` | 31 | kept answers, pauses, fetches, locks, sixteen environments |
| `test_service_environment_reads.py` | 5 | a git that lies, two loops of 50, the mod's links |
| `test_service_environment_hooks.py` | 4 | the hooks of `commit -- <path>`, `-c user.name=…`, a merge, a linked worktree |
| `test_engine_environment.py` | 16 | mints, dates, retry budgets |
| `test_engine_environment_programs.py` | 11 | names given to git, a git for nobody, the scan, secrets, where a request comes from |
| `test_kbservice_environment.py` | 1 | a knowledge folder |

The harness is `tests/support/environment.py` and `tests/support/accounts.py`.

## Verified

### The red run, on main's code

At 8ba446d3, in a clone of its own, with 4 workers and as root:

```
$ python -m pytest -p no:cacheprovider -q -n 4 --dist worksteal -rs tests/engine/*environment*.py tests/engine/*accounts*.py
104 failed, 43 passed, 4 skipped in 410.98s (0:06:50)
```

One commit after it changes a test file: it spells one fixture's citation in two parts.

The four skipped are the rows whose `GIT_DIR` or `GIT_WORK_TREE` names a copy, which root is refused. As an unprivileged
account: `3 failed, 1 passed in 28.93s`.

**44 tests pass on main**, and guard the change. The largest groups: the bytes of declared records (11 of 12), the four
hooks, the commands that need no fetch (4), and three of the four tests of secrets.

### The green run, on the prototypes

The same command and tests on the prototype of both parts, as root:

```
1 failed, 146 passed, 4 skipped in 394.21s (0:06:34)
```

The failure is the scan: its list names the files that read the process's variables today, and the prototype moved
those reads. With the lines moved, it passes (`1 passed, 10 deselected`).

### The harms, on today's code

Main has none of these protections, so it is the prototype with each protection removed. Each line is a red test's text.

| Clause | What happened |
|---|---|
| `sudo` | `the user's program ran as ['0']`; `check`, `mint` and a stop are served |
| an engine of root's asked under `sudo` | it serves the request |
| a clone put in the place of root's, `GIT_DIR` set | `programs of the user's clone ran, by name and account: ['clean 0', 'monitor 0', 'ssh 0']` |
| root's `GIT_DIR` naming a user's clone | `the user's program ran as ['0']` |
| a link in the replaced clone | `root's tessr wrote outside the clone that it opened`: `engine.log`, and a whole Scope's store by `git init` and `git fetch` |
| a link in root's own clone | written outside: the engine's files, the index, a Scope's store, an Entry; and the Ledger moved |
| `engine.log` or `mcp.log`, a link or a second name | the file outside is changed |
| a named pipe in place of a log | root's command, and the MCP door, wait on it past the test's limit |
| another account's engine | root's command is answered by it |
| what root left behind | a Python traceback, `PermissionError`, for the user |
| a Scope whose fetch failed | another caller's `check` shows `fetching failed (told first219c…)`, the first caller's `API_TOKEN` |

Of the 43 account tests, 34 are red on main and nine hold already: a replaced clone with `GIT_DIR` unset (2), an emptied
Scope's store, root served where `safe.directory` names the clone (2), a container's ordinary clone, a folder in place
of the door's log, a link in place of a file, and nobody asked to act as root. For the emptied store, the harm shows
once the prototype drops `GIT_CEILING_DIRECTORIES`: the Scope's `refs/tessera/alloc/dec` and `refs/tessera/tip` appear in
root's clone.

### The planted faults

Each was planted alone in a copy of a prototype, and the tests named for it were run.

| Fault in the environment's prototype | Caught by |
|---|---|
| the engine, then the client, not in UTF-8 mode | the gate in two locales; the ASCII change |
| a missing `TMPDIR` is used | both tests of the temporary folder |
| one memory for all | the rows: `20 answers are not their own command's` |
| a record holds its environment | the bytes of declared records |
| git gets the engine's names too | the 200 random names: 54 of 203 calls |
| a git for nobody runs | the unnamed git |
| a new read of the engine's own process | the scan |
| the remote's `HEAD` remembered for all | the `url.insteadOf` row |
| what a git said is remembered by the working tree alone | the git that lies, which shows in 1 of 22 reads |
| one pause for all; one Scope's failure for all; no digest at all | their tests, and the secrets test |
| no wait at a Scope's lock | the lock |
| 17 kept; the least recent dropped; silence not counted; work under way dropped | the four tests of the sixteen |
| one push for all; one date for a group; the date in the environment | six pushes, two mints; two names; two commits |
| the engine's retry budget used; a bad one served | the eighth attempt (507 instead of 8); `soon` |
| one current environment for all threads | two commands held at once: the first one's git got the second's variables |
| a request's variables in the log | the secrets test |
| a request without its fields served; another `GIT_DIR` served | their tests |
| the hook's index not sent | `commit -- <path>` |
| a session start's request lost; a cache folder that follows `HOME` | their tests |

| Protection removed from the accounts' prototype | Caught by |
|---|---|
| the client's refusal of `sudo`; the engine's; both | three tests; the raw request; four tests |
| root's git finds its directory; the ceiling; a foreign `GIT_DIR` refused | programs ran as root; refs in the clone; served |
| writes from the open folder; the owner read | five tests; the two of a clone replaced at once |
| links refused; the Entry's folder opened first | a link in root's own clone; `a refused command moved the Ledger` |
| a file replaced, never written in place | the link at the place of a file |
| a log or a lock is a regular file | 11 tests |
| no `git init`; the trace is a scratch file | the test added for each |
| a Python without the calls; another's engine left alone; an unwritable folder refused | their tests |

**What survived first**, and what I did:

- **One environment for all threads.** The two loops of 50 commands seldom met, since each command spent its time
  starting. They now send their requests from one process each, in 8 s and not 54 s, and still caught it in one run of
  three. So a new test holds two commands at once and lets the first go: it caught the fault in the one run made.
- **No ceiling.** The test now has a `git` that empties the store just before each call.
- **`git init` for a store, and a trace in the store.** A new test, asked twice, swaps the clone just before each write.
- **A git for nobody.** My fault was wrong: without the check, that git had no `PATH` and failed anyway. Planted so that
  it gets the engine's variables, it is caught.

**What still survives.** The prototype's own switch for writing in place. `tessr` writes the three files that the
criterion names by one function, which never writes in place, so the switch changes nothing for them. The fault planted
in that function is caught.

Most faults were run before the last edits of the tests, not again at 8ba446d3.

**Two protections overlap.** With only the refusal of `sudo` removed, no program of the user's runs as root: the owner
check stops it. The harm shows on main, which has neither.

### The two prototypes

Outside the repository, never committed here. They are no design.

- **The environment.** The client sends its variables and working tree. The engine keeps one memory for each digest over
  one Derived index, and starts git in the request's environment.
- **Another account.** The same, with each protection behind a switch. In a `tessr` of root's, the file functions of
  Python are replaced, so that each path of the clone is opened from the folder it holds open.
- **Not in them**: the object view, the kept state, the native command and the mod. The engine opens the path again
  instead of taking the client's open folder. A name's declaring file is not opened before its number is taken.

### Which job runs the account tests

**Each part of `.github/workflows/tests.yml` can**, and so can the macOS leg. Both are inferred: no hosted run was made.
A test needs this process to be root, or `sudo -n` with no password, which GitHub's runners give; and `ps`. It needs no
account made: the user is a number that no name has, so nothing is written in `/etc`.

- Verified: as an unprivileged account with `sudo -n`, the 43 account tests and the four rows of a copy give
  `47 passed in 140.18s` on the prototype. That account existed only in a mount namespace of the run's own.
- Verified: with neither, the tests skip: `this test acts as root and as another account: run it as root, or where
  sudo -n asks no password`.
- **A choice for the owner.** If a runner lost `sudo`, these tests would skip in silence. To make them fail instead, add
  `sudo` to `TESSERA_TESTS_REQUIRE` in the workflows and to `TOOLS` in `tests/support/required.py`, together. The
  workflows are the gate, so I left both alone.

### Time

With 4 workers on 4 cores, all 151 take **6 min 34 s** on the prototype and 6 min 51 s on main. The sum over the tests
is 1 471 s and 1 621 s. Of the first, the 90 new tests are 702 s, and the 61 that were there, with their new
commands, 769 s.

- Two of the slowest send raw requests now: two hundred environments went from 102 s to 24 s, and the hundred from 57 s
  to 15 s. The two loops went from 54 s to 8 s. The load of the machine differed between these runs.
- The slowest left is the six pushes, 49 s, because the contract fixes 7 s for each.
- A row takes about 30 s: eight commands, each with two own answers from a fresh engine, then six asks more.
- On main, a red run waits longer in some tests: 64 s for a held scan, 32 s for a retry budget.

### What changed in the tests that were there

- **Locales and `TMPDIR`** compare with the answer without the change, with an accent in the clone's path, the
  document's name, a `find` word and a `mint --plan` title.
- **The held fetch** has its two halves: a command that needs no fetch answers, and a `check` that needs one waits, then
  makes its own.
- **Six pushes** reads the progress answers, and checks that the bound is 30 s.
- **Two names** asserts a push for each.
- **The rows** ask `status`, a hover and a definition too. One test holds the table to its rule: each command has two own
  answers in one row at least.

### Checks of the repository

- `ruff check src tests tools ci`, at the pinned version: `All checks passed!`
- `tests/system/test_layout.py`: passes. `test_criteria_coverage.py`: one failure, `AC-draft-81b0f7-1`, the object view,
  which you told me to leave.
- `claude plugin test editors/claude-code`: `35 pass, 1 fail`, the new one: the mod sends no `worktree` yet. So
  `test_ac229_the_mod_s_kit_tests_all_run_and_pass` is red until the mod is changed.
- `tessr check` from this branch's source, in a throwaway clone with its full history and its
  ledgers: `✓ 0 findings`.
- The rest of the suite was not run.

## Inferred

- **Tests that exist will break.** In a run of 52 tests of `test_hint_session.py`, `test_service_lazy_fetch.py` and
  `test_service_text_links.py` on the first prototype, 10 failed and 5 had errors. Several send raw requests without
  `environment` and `worktree`, so the harness that sends them must add both. The rest was not investigated.
- **The list in `READS_ITS_PROCESS`** (`test_engine_environment_programs.py`) names files. Code that moves a read must
  move its line there. With its lines moved to the prototype's files, the scan passes, and still catches a new read.
- **The harness patches names inside the engine**, as before, and now `tessr.doors.client._interim` too.

## For the contract's author

I found no point where your message and the contract disagree. These are points where the text leaves a choice or a gap.

1. **A mint whose clone is replaced after its last git.** The Entry is in the right clone. But the client then runs a
   git for its notice on the hooks, which refuses the user's clone. The command ends `E-GIT`, exit 2, though its number is
   granted. The test asks for the Entry, not for the exit code.
2. **The rows with `GIT_DIR` or `GIT_WORK_TREE` naming a copy cannot pass as root**, whom ADR-3.2.2 refuses there. The
   tests skip as root. They pass as an unprivileged account.
3. **`GIT_WORK_TREE` alone, for root.** The text refuses a `GIT_DIR` that git does not find, and says nothing of
   `GIT_WORK_TREE` alone. The prototype refuses both. No test asks it.
4. **"The test fails where the engine starts no git after the exchange."** With a running engine, root's next command
   stops at the client's own git, so a correct engine may start none. Only the test between two gits of one command
   asks it.
5. **"It makes its own fetch", once the first is let go.** An MCP door that waited has nothing left to fetch then, since
   the clone holds the ledgers. The test uses a `check` of a number above every view, which must fetch either way.
6. **Progress.** UGD-21 promises an answer "after each operation ahead of it". In the prototype, the fifth and sixth
   clients got three and four, not four and five. The test asks for one at least, as the criterion does.
7. **A remote that holds no Ledger** makes `status`, `check` and `resolve` fetch. So the half "it needs no fetch" uses a
   clone whose ledgers git itself brings while the session's fetch is held.
8. **`cp -RP` exits 1** in the way out, since it names root's files that it may not read. A person who chains the next
   command with `&&` will not reach it.
9. **A user's old views.** "Root's engine deletes those" can be tried only once the object view exists. The test asserts
   it, and finds no view today.

## Not covered

- **AC-draft-81b0f7-1**, the object view, as you asked.
- **"It costs no process"**: no test here counts git processes against AC-309.
- **`sudo` itself.** The tests set `SUDO_UID` as `sudo` does. None types `sudo tessr`.
- **An account with a name** as the user: `found` is judged by a number for the user, and by `root` for root.
- **A file outside the three named** (`clone-id`, `engine.json`, a record) at whose place a link stands.
- **The mod against a real engine.** Its kit has a fake one. The engine's half is asked by raw requests.
- **macOS and Windows.** The account tests are written for macOS too, and were not run there. On Windows they skip.
- **A loaded machine.** "Within 1 s" is judged on the fastest of three tries. Two waits are watched for 5 s and 10 s: a
  slow machine could hide a defect there, never fail correct code.
- **The whole suite**, on the branch or on a prototype.
