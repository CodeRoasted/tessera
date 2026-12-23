# Repairs of the defects that lose or falsify what a user holds

Base: `origin/main` at `eac7a81`. 2026-12-23. Every trial ran in a throwaway repository with a local bare remote. No test
was changed: the test files are byte-identical to those of the two audit branches.

**Result.** The nine defects are repaired, one commit each and a few small follow-ups. Of the 30 red cases in the test files
brought in, 26 are green. The other four belong to findings 6 and 26 of the first report, which were not asked for.
In `tests/recovery`, `tests/registries`, `tests/citations` and `tests/engine`, without the tests marked `slow`, nothing else
fails that is due to this branch.

## 1. Each defect

Lines are under `src/tessr/`, on this branch. "Green" counts test cases that failed on `eac7a81` and pass here.

| Defect | Cause | Repair | Green |
|---|---|---|---|
| **A1** clear and purge delete live ledgers | Both decide which ledgers are dead by the default branch as this clone last fetched it. `cleared_on` even gave git the ref's name, so no other reading could reach it. | `engine/service.py:10507` `_default_now` lists the branch on the remote and brings its objects, moving no ref; `:10484` `purge` and `:10538` `clear` plan and apply over that commit, or refuse (`E-ALLOC-REMOTE`, `E-CONFIG-SOURCE`). `recovery/clear.py:148` `rests_on` names the branches a clear depends on. `recovery/reset.py:158` `unmoved`: the push that deletes is refused whole if the branch moved after the read. | 3 in `test_clear_live_ledgers.py` |
| **A2** the clear forgets the numbers this clone saw | A ledger rewound to its first commit read as one that granted nothing, and the high-water mark was not consulted. | `recovery/clear.py:383` `_counters`: a mark at another head counts, as in the purge's test. | 1, same file |
| **A3** the plan is silent on what is lost | Only a retired entry whose file still stands was named, nothing of the Global registry, and all from the clone's old view. | `recovery/clear.py:426` `_not_rebuilt`, `:472` `_ended`: every retired or released row and name, with its successor, read from the ledgers about to be deleted. | 2, same file |
| **A4** a withdrawn name comes back | The history of names was read through the files and columns the configuration declares today. | `registries/names.py:443-505`: each version of the configuration in the history says which files and columns to read. `:868` `declared_at` reads a commit by its own configuration. | 2 in `test_names_withdrawn.py` |
| **A5** the finding names an unrelated name | The successor's number was taken without its prefix. | `citations/check.py:4300`, `citations/scopes.py:1043-1075`: `next: cite DEC-1`, or `cite pub::DEC-1` for a scope. | 2 in `test_naming_successor.py` |
| **A21** a draft does not count | The mint's count skipped the drafts of a directory registry; the commit's check counts them. | `engine/service.py:5507` `_check_count`, and the drafts of the same group of requests. | 3 in `test_allocator_mint_draft_count.py` |
| **B23, B27** a mint prints a number nobody can read | The row was written after the grant and never read. | `engine/service.py:5463` `_check_read_back`, for a mint, a draft and a plan: the file with the row in place is read first. Refused `E-FORM-ROWS` when the file ends in an open block, `E-MINT-TITLE` when the title leaves the row with no key or title. | 7 in `test_service_mint_unread_row.py` |
| **B35** one Ledger written over the other's | A key counted as declared whichever kind of registry declared it. | `registries/converge.py:540` `taken_over`, `:723` `check_unaccepted`: refused `E-CONVERGE-REMOVED` while an entry is active. | 2 in `test_converge_global_key.py` |
| **B26** a retired entry accepted as successor | The default branch's tree was judged without the retirements its own Moves file drafts. | `engine/service.py:7912` `_successor`. | 4 in `test_entries_retire_successor.py` |

### The same cause elsewhere, repaired too

- **A1, the last moment.** With the branch read again, a configuration landing between that read and the push still lost its
  ledgers: I reproduced it. The push now names the branch with a lease at the commit read. git sends nothing for a branch that
  has not moved, and refuses the whole push when it has.
- **A1, a clone left with ledger views and no configuration.** The clear now reads the remote there too.
- **A2, a ledger deleted by hand on the remote.** The mark is then the last record of its numbers, and the clear records it.
- **A4, a renamed aliases column**, and the default branch's names read by another tree's configuration.
- **B35, `tessr ledger reset`** of a key the other kind of registry took. `check` already refused both takeovers before they land.

### Texts changed

Only what became false: UGD-8 (the `next:` of a scope's name number), three rows of UGD-20 (`E-CITE-NAME-NUMBER`,
`E-MINT-TITLE`, `E-FORM-ROWS`), and the last two in `tessr explain`'s catalogue.

## 2. Verified

The files brought in, before any repair (`src/` of `eac7a81`):

```
$ python3 -m pytest -q <the 7 test files>
30 failed, 12 passed in 105.71s
```

The same files with their neighbours at `d1b56f6`, the last commit that changes code, in a full clone:

```
$ python3 -m pytest -n 4 <the 7 files, tests/registries/test_converge*.py, test_cli_next_paste.py, test_layout.py, test_errors_catalog.py>
4 failed, 689 passed in 130.68s                                       (the four of section 3)
```

The four folders, `-m "not slow"`, `-n 4`, at `adfef2e`:

```
$ python3 -m pytest -m "not slow" tests/recovery tests/registries tests/citations tests/engine
6 failed, 3693 passed, 8 skipped, 2 xfailed, 112 errors in 3255.11s
```

The commits after `adfef2e` touch the clear, the purge, one import of the reset and one refusal's words, so I ran
`tests/recovery` again at `f5419b6`, with the 42 files of the other folders that name what changed here:

```
$ python3 -m pytest -m "not slow" tests/recovery <42 files of doors, config, documents, migrations, system>
3 failed, 1617 passed, 6 skipped, 7 errors in 1153.92s                (none in tests/recovery)
```

`tests/foundation`, `test_layout.py` and `test_criteria_coverage.py`: 963 passed, 10 skipped, and 1 failure, a real fault of
my first repair (AC-451: an unreadable high-water file is refused before the remote is read). Repaired in `18f4e16`; that file
then gave 10 passed.

The race of A1, the configuration pushed just before the clear's own push:

```
before the lease:  clear: landed / deleted refs/tessera/alloc/adr        (and main declares adr)
now:               error[E-CLEAR-MOVED]: refs/heads/main: the default branch moved before the clear landed; nothing of it landed
                   refs on the remote: {'refs/tessera/alloc/adr': '31b88b2…'}
```

A clear whose configuration landed again, in a clone that did not fetch; then the same with the remote gone:

```
nothing to clear until main declares no registry: the commit that removes .tessera/ has not landed       exit 0
error[E-ALLOC-REMOTE]: origin: reading the default branch failed; …                                      exit 2
```

A ledger deleted by hand after `DEC-1` and `DEC-2`, then cleared and installed again: the first mint gives `DEC-3`.

What the clear's plan now prints:

```
DEC-1 retired, its file is gone; its successor DEC-2 is forgotten
DEC-3 retired, its file stands: adopted active again; its successor DEC-2 is forgotten
DEC-4 retired, its file is gone; its number stays taken, and that it was retired is forgotten
WORD-1 retired, its name "Gate" can be granted again; its successor "Portal" is forgotten
```

`ruff check src tests` (0.17.3): all checks passed. `tessr check --tree HEAD` of this branch, this report included, by this branch's
code, in a throwaway clone with its own bare remote: `✓ 0 findings`.

## 3. Failures left

| Tests | Here | On `origin/main` (`eac7a81`), same container | Reading |
|---|---|---|---|
| `test_names_withdrawn.py`: `…renamed_by_the_command_check_prints`, `…refused_alias_is_located…` (2) | fail | fail | findings 6 and 26 of the first report, not asked for |
| `test_naming_successor.py`: `…split_over_a_line…` | fails | fails | finding 26, its second half, not asked for |
| `test_entries_history_keys.py` (2) | fail | fail | this clone is shallow and lacks commit `feae07a`; in a full clone, 2 passed |
| `test_kbservice_*.py` (112 errors) | error | error (113 in that run) | `ssh-keygen` was missing; once installed, 114 passed, at `f5419b6` |
| `test_dogfood.py` (1 failure, 7 errors) | fail | not run in the shallow clone | in a full clone, 14 passed here and 14 passed on `eac7a81` |
| `test_cli_init_asks.py` `[default]` | failed once | passes | it passes here too, run in the foreground. The failing run was started in the background, where the shell most likely ignores interrupts: inferred |

`test_cli_next_paste.py` also failed, on the wording of B35's `next:`. That was mine; repaired in `d1b56f6`, and it passes.

## 4. The first open risk

**The clear's and the purge's push rests on git's own lease for the default branch.** git compares the branch with what the
remote advertises at the start of the push. A landing in the instant between that and the remote's update is still not seen:
the remote is sent nothing for the branch, so it cannot refuse. The window is one connection, no longer a stale clone. Closing
it needs the server to check, or a convergence that puts back a ledger the clear's witness records.

Next, in order:

- **The branch read is the one the clone records as the remote's HEAD** (ADR-1.2). If the team renamed its default branch and
  kept the old one, the clear and the purge read the old one.
- **A key taken when every entry is retired is still accepted**: AC-129 lets such a registry be withdrawn, and no record says
  what its key may become. Question for the owner.
- **`A by B`, then `B by A`, in one uncommitted tree** are still both accepted (question 8 of the second report).

## 5. Inferred, not verified

- That a hosted remote (GitHub) treats the leased, unmoved branch as git's own code does. Tried on a local bare remote only.
- The cost of A4 on a long history: one more `git log` of the configuration per tip at most, cached. Not measured.

## 6. Conflicts to expect

`git merge-tree` against today's branches: `origin/main` (`34bdd7d`) conflicts in `docs/user-guide-depth/020-errors-by-code.md`
alone, on the row beside `E-MINT-TITLE`; `heph/ledger-trust` in that same file alone. Nothing was changed in `allocator.py`,
and in `converge.py` only the refusal of undeclared ledgers.

## 7. Not covered

- The tests marked `slow`; Windows and macOS. The rest of the suite outside the files named in section 2.
- `tests/registries`, `tests/citations` and `tests/engine` were not run whole again after `adfef2e`.
- `tessr ledger reset` still judges what is declared by the clone's own view. It deletes no history, so I left it.
- No new test was written for the neighbours in section 1: I tried each by hand.
- The other findings of the two reports.
