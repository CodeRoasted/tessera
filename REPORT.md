# Red tests of the engine's environment

Branch `claude/engine-environment-tests-10ny24`, started from `contract/engine-environment` (1a3a68ab). It adds tests
only. No file of `src/` is changed, and no Registry, Ledger or `refs/tessera/*` of this repository was written.

- **61 tests: 56 are red on main's code, 5 are green controls, each named so in its docstring.**
- **All 61 pass on a throwaway prototype of the contract**, which is not on the branch.
- **The wrong gate is reproduced.** An engine started by a caller whose git ignores a document makes `tessr check` of
  another caller answer `✓ 0 findings`, exit 0, where its own answer is exit 1, `E-CITE-UNKNOWN`.
- **One finding goes past the contract's subject.** Under a Latin-1 or ASCII locale, with Python's UTF-8 mode off, a
  fresh engine passes a document with an accented name that it must refuse. No second caller is needed.
- **Seven questions on the contract** are below. I chose nothing for them.

| File | Holds |
|---|---|
| `tests/engine/test_service_environment.py` | Point 1: one test for each row of the table, 25 tests |
| `tests/engine/test_service_environment_memory.py` | Point 2: what is remembered, 23 tests |
| `tests/engine/test_engine_environment.py` | Points 3 and 4: mints and the author's date, 13 tests |
| `tests/support/environment.py` | The clone, the two callers, the comparison, and an `ssh` that a test can hold or refuse |

## Verified

### The red run

At 16b3825, the last commit that changes a test:

```
$ python3 -m pytest -p no:cacheprovider tests/engine/test_service_environment.py \
    tests/engine/test_service_environment_memory.py tests/engine/test_engine_environment.py -q -n 4
56 failed, 5 passed in 383.17s (0:06:23)
```

The texts quoted below are those of the same run one commit earlier (d87fc1f: 56 failed, 5 passed, the same five).

The shortest one, `test_a_check_refuses_what_an_engine_started_elsewhere_hides`:

```
AssertionError: the gate passed what it must refuse: exit 0
  ✓ 0 findings
  stamp: worktree 5eeff8b68d44 · default branch 5eeff8b68d44 · ledgers 882735f89155
```

**Point 1, `check`, `find`, `brief`, `resolve` and the hint.** Each row asks without the change, with it, and without
it again, then the other way round, and compares with a fresh engine's answers.

| Row | What the red run says |
|---|---|
| `HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`, `GIT_CONFIG_COUNT` | `20 answers are not their own command's`, for each |
| another `git` first on `PATH` | `20 answers are not their own command's` |
| the hook of `git -c core.excludesFile=… commit` | `5 answers are not their own command's` |
| Latin-1 and ASCII locales | `8 answers …` each; and `the gate passed what it must refuse: exit 0` |
| clean filter, by a variable and by `PATH` | `12 answers …` each |
| `core.fsmonitor` on one `PATH` | `8 answers …` |
| `TMPDIR` removed | `5 answers …`, the first being `check: exit 2` |
| `url.<base>.insteadOf` | `16 answers …` |
| `~` in `tessera.scope.<scope>.clone` | `a definition in …/home-b asked of an engine started in …/home-a` opens home-a's clone |
| `GIT_SSH_COMMAND`, a staged Citation | started without it: `asked with the variable …: exit 1, 2 findings`; started with it: `asked without the variable …: exit 0, ✓ 0 findings` |
| `GIT_SSH_COMMAND`, a partial clone | started without it: `exit 2, E-GIT`; started with it: `exit 0` to the caller that cannot fetch |
| `GIT_DIR` naming the clone from a copy | `20 answers …` |
| `GIT_WORK_TREE` naming the copy | `E-ENGINE-UNREACHABLE … no engine answers`: main serves no such caller, even alone |

**Point 2, what is remembered.**

| Subject | What the red run says |
|---|---|
| kept answer (5 commands) | the second caller is given the first one's: `the second caller: exit 1`, or `exit 0` |
| pause after a failed fetch | `another caller's pause held this one's fetch: ['begin reaching', 'end reaching', 'begin refused', 'end refused']` |
| a Scope's failed fetch | `another caller's failure held this one's fetch` |
| a Scope's lock | `answered while the other's fetch was held: exit 0 … pub: 4 citations unverified: not fetched` |
| a session's failed fetch | `no fetch of the door's own environment: ['begin refused', 'end refused']` |
| a remote with no Ledger | `a read of another environment: ['begin one', 'end one']` |
| a door behind another's held fetch | it is given that fetch's failure, `E-CHECK-LEDGER` |
| a held scan (`check`, `find`, `brief`, hint) | `while another caller's scan was held: None`: no answer in 60 s |
| sixteen environments (5 tests) | `the fetch of 'caller-0' ran in another environment: ['begin starter', 'end starter']` |

**Points 3 and 4, mints and the author's date.**

| Subject | What the red run says |
|---|---|
| six environments, six pushes | `one push for each environment, in the order they came: ['starter', 'starter', 'starter', 'starter', 'starter', 'starter']` |
| six pushes of 7 s, answer bound 30 s | the same |
| two mints of one environment, another between | pushes `['starter', 'starter']`, not `['first', 'twice', 'between']` |
| two names with two dates | each is signed `Test <test@example.invalid>` with the time of the run |
| `ssh` refused to one caller | engine of the other: `a mint with no way to the remote: exit 0`; the reverse: `E-ALLOC-REMOTE` to the caller that can |
| a refused mint beside two others | `a mint with no way to the remote: exit 0` |
| `TESSR_MINT_RETRY_SECONDS=soon` (mint, adopt, sync) | `exit 0`, with no `E-CONFIG-ENV` |
| the date reaches one git | `122 of the engine's 122 gits were given the author's date` |
| the date of a binding | `1700000000`, the date of the command that started the engine, for both names |

### The green controls

These five clauses hold on main already, so their tests pass:

- `test_two_folders_of_one_working_tree_are_answered_alike`: a `cd`.
- `test_a_pause_holds_in_its_own_environment`.
- `test_two_commits_of_one_shell_are_one_environment`.
- `test_a_session_s_fetch_that_succeeded_serves_every_caller_by_the_clone_s_files`.
- `test_a_mint_alone_is_signed_by_its_caller`.

### The tests can pass: a prototype

In a copy outside the repository, never committed here. It is about 95 changed lines in 6 files, and one new module of
123 lines. The same command there, with the tests of d87fc1f or their equal:

```
61 passed in 293.17s (0:04:53)
```

What it does:

- The client puts `environment` and `worktree` in each body, and the engine reads `os.environ` through the request.
- It keeps one `Service` for each digest, over one Derived index, with the contract's drop order and pauses kept apart.
- The queue takes every waiting mint of one environment. The author's date goes to `git var GIT_AUTHOR_IDENT` alone.
- A Scope's failure is kept by digest, and its lock is waited for by another environment.
- The engine starts with `-X utf8`, without `GIT_AUTHOR_DATE`.

It is no design: it still writes a Scope's failure to a file, and it checks none of the refusals or secrets.

**What the tests caught in it**, each of which the real code can miss too:

- `_KEPT` in `src/tessr/config/config.py`, a module's memo of the branch that a remote's `HEAD` names, is keyed by the
  working tree and the remote. One `Service` for each environment does not separate it.
- The first git of a starting engine, `rev-parse --absolute-git-dir`, inherits `GIT_AUTHOR_DATE` from the client.
- A group of mints is signed with the date of its first command, unless each request carries its own.

**Mutations of the prototype.** The tests of the sixteen environments stop on main at an earlier assertion, so main
cannot show that they judge the drop order. Breaking the prototype does:

| Mutation | The test that fails, and its words |
|---|---|
| 17 memories kept | the seventeenth: `held, and should be dropped: ['caller-0']`; the two hundred: `['caller-183']` |
| the least recent dropped, whatever it asked | a hundred that asked once: `dropped, and should be held: ['agent']` |
| ten silent minutes not counted | the silent one: `dropped, and should be held: ['other-0', …]` |
| an environment dropped with its fetch under way | the one at work: `busy` fetches twice |
| a pause dropped with its memory | the pause: `the pause ended with the memory it was dropped from` |
| `GIT_AUTHOR_DATE` left in the environment | two commits of one shell: two fetches |

The fourth one first survived, for two reasons. The test counted before a second fetch could run, and I corrected it.
And the prototype looks up the memory of a queued fetch only when it runs, so that mutation needed one more change to
fetch at all: the fetch bound to the memory that queued it.

### Checks of the repository

- `python3 -m ruff check src tests tools ci`: `All checks passed!`
- `tests/system/test_criteria_coverage.py`: one failure, `1 criteria no test states …: AC-draft-81b0f7-1`. It is the
  object view, which you asked me to leave out. It passes for the criterion of this branch.
- `tests/system/test_layout.py`, the rules on test files and on the harness (`ac138`, `ac189`): pass. The
  rest of that file was not run.
- `tessr check` from this branch's source at d87fc1f, in a throwaway copy with its full history: `✓ 0 findings`.

## Inferred

- **Which memories the engine holds** has no name to ask it by. The tests read it by a session start in a clone whose
  remote holds no Ledger: a remembered environment fetches nothing, a dropped one fetches again.
- **The harness patches names inside the engine**: `LAZY_FETCH_PAUSE_SECONDS`, `SESSION_FETCH_SECONDS`,
  `scopes.ANSWER_SECONDS`, `scopes.LAZY_SECONDS`, `SerialQueue.put` and `MintRequest`. Code that renames one must
  change `tests/support/environment.py`. These make waits long, or write a line when a mint waits, and decide no answer.
- **No test depends on the machine's speed to pass**, as far as I can see. The 60 s bounds are bounds on a defect. In
  the test of a Scope's lock, a command is watched for 10 s to see that it still waits: a slow machine could hide a
  defect there, and never make correct code fail. In the test of six long pushes, each push sleeps 7 s in the fake
  `ssh`, since the clause itself is about time.
- **Windows** is not judged: the three files are skipped there, since their programs are POSIX shell scripts.

## Questions on the contract

1. **A row must have "one command at least" with two own answers.** With `-X utf8`, the two locales give equal answers,
   and so should a `TMPDIR` that is removed. Do these two rows leave that rule? The tests do not ask it of them.
2. **A command whose own `TMPDIR` no longer exists**: scratch files go in the request's temporary folder. Is its own
   answer a refusal, or does the engine fall back to the system's folder? The test asks only the other callers.
3. **A held session's fetch, and the serial queue.** While it is held, a command of another environment "gives its own
   answer, before the first is let go". But a command that must fetch waits its turn on that queue. Which one holds?
   The test asks only that the second caller never receives the first one's failure.
4. **`GIT_WORK_TREE` alone.** The client writes `GIT_DIR` "where set". Where only `GIT_WORK_TREE` is set, git in that
   folder finds no git directory. Does the client add `GIT_DIR`, or does the engine name its own? The prototype failed
   until the client added it.
5. **"`GIT_AUTHOR_DATE` reaches one call alone"**: does it count the gits that the client runs itself, in its caller's
   environment? The test counts those of the engine, with clean filters and pre-push hooks.
6. **"Two that wait in one environment share one push."** On main, names of the Global registry that wait together make
   one push each, and entries share one. Must names share one too? The test asks it of entries.
7. **The lists of what outlives a request and of what is declared** need names that the contract does not give. What
   does a test read to find a declared thing, its key and the function that makes it?

## Not covered

**Left out as you asked**: every clause on another account, `sudo` and root, that is, `sudo` refused, root without
`sudo`, another account's engine left alone, and no `next` that asks anyone to act as root. Also AC-draft-81b0f7-1.

**Not written, of AC-draft-6aa761-1:**

- `status` and the hover in each row. `check --tree staged` is asked in the `GIT_SSH_COMMAND` row alone.
- The hooks of `git commit -- <path>`, of a merge, of `git -c user.name=…`, and of a linked worktree.
- 200 random names that reach no program, and a git with no environment named, refused.
- The lists of question 7, a `git` that gives false answers for each read, and the bytes of each declared thing.
- The kept state's part: its refresh, the early refresh, the idle audit and its memory bound. Main has none of it.
- `TESSR_MINT_RETRY_SECONDS=0` at the eighth lost attempt.
- The figures of 20 s and 90 s: the test takes 7 s and 30 s, and does not read the progress messages. It shows that no
  client fails.
- Two loops of 50 commands at once.
- "Nothing is shown": no test looks for a secret in a file, a log or another caller's output.
- A request that lacks `environment` or `worktree`, or that names another clone's `GIT_DIR`.
- A knowledge folder, the native command and the Claude Code mod.
- A session start that is gone before its engine serves: only today's test of the fetch covers it.
- `resolve` while a scan is held: it already answers on main.

**The other criteria that the contract's diff changes** have no new test here.

**Not run**: the rest of the suite, on the branch or on the prototype. So nothing here says what the prototype breaks
elsewhere.
