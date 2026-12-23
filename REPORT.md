# The object view, judged

Judged on 2026-12-23: the code `heph/object-view` (1de5dbd) and the tests `kleio/object-view` (1f0509a), merged over
`origin/main` (eac7a81) at a0a35e0, against `contract/object-view` (the object view section of the decision on reading
git objects, and its draft criterion). One merge conflict, in `docs/acceptance-criteria.md`: both sides kept. No product
code was changed. Machine: 4 cores, Linux, git 2.43.0, Python 3.13.

## Verdict: refused

The aim is met in an ordinary clone: no replace ref, setting, variable or attribute that was tried makes `tessr check`
pass a bad citation there, and it costs no measurable time. It is refused for these reasons:

1. **A bad citation passes in one kind of partial clone, and the wrong record stays** (F1). `main` refuses it.
2. **A second kind of partial clone is refused with `E-GIT`** where `main` answers (F2).
3. **The code and its own tests disagree**: 5 of the 84 new tests fail for that reason (F3, F4, F5).
4. **Eight tests that `main` holds fail with this code** and were not updated (F6, F7, F8).
5. **A clause of the criterion has no test**, "The source" (F9), and planted faults in other clauses survive (F10).

F1 and F2 are defects of the product. F3 to F8 may each be settled on the side of the code, the test or the contract.

## Findings

"New" is absent on `main`. Every row was run, unless it says otherwise.

| # | New? | Weight | What is wrong | Fewest steps to see it |
|---|---|---|---|---|
| F1 | new | **high** | A partial clone that borrows from a partial mirror passes a bad citation. `Git._promised` (`src/tessr/foundation/gitio.py:446`) looks for a `*.promisor` pack in the clone's own `objects/pack`; the contract says "where the clone has a promisor remote". Nothing is fetched, and the lacking blob reads as a document with no section. The record is kept: with every object fetched, the same engine and a new one still pass it, until `.git/tessera/index` is deleted. | `git clone --mirror --filter=blob:none <origin> m.git`; read the ledgers' objects and those of the tip in it; `git clone --filter=blob:none --reference m.git <origin> q`; fetch `refs/tessera/*`; `tessr check --tree HEAD`, where a cited section was retitled |
| F2 | new | medium | A clone that holds a root tree and lacks a subtree is refused: `git ls-tree -r` exits 1, and `Git.run` (`gitio.py:435`) fetches only above 1. | `git clone --filter=tree:1 <origin> p`; fetch `refs/tessera/*`; `tessr check --tree HEAD~2` (`tree:2` too) |
| F3 | new | medium | The view of a Scope's store lies in the store, at `<store>.git/tessera/view/`. The contract puts each view at `tessera/view/<digest>/` "in the worktree's git directory", and the strace test holds the code to it. | `pytest tests/engine/test_object_view.py -k looks_for_a_file` |
| F4 | new | medium | An index opened without `through=` puts no view digest in any key, and says nothing (`src/tessr/registries/index.py`, `_keyed`). The contract wants a forgotten kind to cost time and never be wrong. The one product call passes `through`, so no command answers wrongly today. | `pytest tests/registries/test_index_views.py -k nobody_listed` (2 fail) |
| F5 | new | low | The code lists the kind `scope` as made from texts alone; the test does not. The code looks right: the key is the blob's id. | `pytest tests/registries/test_index_views.py -k read_under_a_cut` (2 fail) |
| F6 | new | low | The recorded census of git processes is out of date. The change is a gain: `check` starts 4 fewer (staged 19 to 15), `status` 3 fewer. | `pytest tests/measure/test_request_census.py -k with_no_cap_declared` |
| F7 | new | low | Four tests ask the git door for `HEAD`, which no longer resolves there. | `pytest tests/engine/test_engine_workers.py -k ac249_a_blame_on`; `pytest tests/registries/test_index_history.py -k "every_version or folded_over"` |
| F8 | new | low | Two tests count one more git process than they allow, `rev-parse --show-object-format`; a third reads `Service.history_git`, which is gone. | `pytest tests/recovery/test_clear.py -k ac354_the_newest`; `pytest tests/registries/test_converge_removed.py -k "ac338_the_history_read_starts or ac338_the_floor_is_the_newest"` |
| F9 | new | medium | No test does what the clause "The source" asks: refuse a call that runs an object command in the clone, unless listed with its reason, and one whose answer is used again without asking git. The tests look only at commands that one recorded run happened to start. | read `tests/engine/test_object_view.py` |
| F10 | new | medium | Fourteen planted faults are caught by none of the tests I ran on them (part 3). | plant one of part 3 |
| F11 | old | medium | A replace ref still changes an answer: `trees.history_cut` reads `refs/replace/` of the clone. In a clone cut at its Horizon, a harmless one turns `0 findings` into `E-CHECK-LEDGER`, "this repository holds info/grafts", which it does not. It refuses, and never passes. | declare a Horizon, then a Registry whose Ledger is not made; write the Horizon's id in `.git/shallow`; `git replace` a later commit by one of the same tree and parent; `tessr check --tree HEAD` |
| F12 | new | low | The engine never starts when `.git/tessera/view` is a file. `Service.__init__` writes the view before `renew_views` would clear it, and before the lock is taken. | stop the engine; `rm -rf .git/tessera/view; echo x > .git/tessera/view; tessr check` gives `E-ENGINE-UNREACHABLE` |
| F13 | new | low | `Git.merge_base` fails with `E-ENGINE-INTERNAL` (`AttributeError`) when one of several bases has a committer line with no date or zone. Such commits are rare. | make one of two best bases with `git hash-object --literally`; check a tree with a changed `[horizon]` |
| F14 | new | low | In a partial clone, asking for a path that holds a line feed and is not in the tree is `E-GIT`, not "absent". Seen at `Git.objects`, not through a command. | `Git(clone).objects(["<commit>:docs/not\nthere.md"])` |

F1, as `adv/j.sh` printed it (git's own commands alone, no setting edited; T is the new code, B is `main`):

```
== T promisor=true packs=
  exit-errors: [('E-CITE-SECTION', 'docs/bad.md:3:5'), ('E-CITE-UNKNOWN', 'docs/bad.md:3:19')]
== B promisor=true packs=
  exit-errors: [('E-CITE-SECTION', 'docs/bad.md:3:5'), ('E-CITE-UNKNOWN', 'docs/bad.md:3:19'), ('E-CITE-IDENTITY', 'docs/plan.md:3:5')]
```

The wrong record outlives its cause (a `git clone --shared` of a partial clone, with `remote.origin.promisor=true`, every
object then fetched): same engine, 2 errors; new engine, 2 errors; empty index, 3 errors.

F2:

```
tree:2 T check --tree HEAD~2
tessr: error[E-GIT]: git ls-tree: a git command failed; expected exit status 0, found exit status 1: error: Could not read 4152a3bd3ced...
exit 2
tree:2 B check --tree HEAD~2
tessr: error[E-CITE-IDENTITY]: docs/plan.md:3:5: SPEC-1.4.1 cites "Registry form"; ...
exit 1
```

## 1. The suite

`pytest -n 4 --dist worksteal -m "not slow"` on a0a35e0, 9 735 tests. **It did not finish: see the count at the end of
this section.** The four cores also ran the faults and the trials. `main` was not run whole: each failure was run again
alone on both.

| Failing test | Alone, new code | Alone, `main` | Reading |
|---|---|---|---|
| `test_request_census.py`, `AC-595` with no cap declared, the processes | fails | passes | new, F6 |
| `test_engine_workers.py`, `AC-249`, a blame on a request's thread | fails | passes | new, F7 |
| `test_index_history.py`, 3 tests | fail | pass | new, F7 |
| `test_clear.py`, `AC-354`, the newest Horizon | fails | passes | new, F8 |
| `test_converge_removed.py`, `AC-338`, 2 tests | fail | pass | new, F8 |
| `test_object_view.py`, the strace test | fails | not there | new, F3 |
| `test_index_views.py`, 4 tests | fail | not there | new, F4 and F5 |
| `test_check_several_bases.py`, 4 tests, "a base older than its parent" | fail | not there | this machine: git 2.43 names one base before and after, so the fixture says it "proves nothing". With that line off, the 4 pass |
| `test_engine_availability.py`, `AC-245`, the flood | passes | not run | load of this machine |
| `AC-393`, `AC-514`, `AC-219`, `AC-130`, one test each | pass | not run | they were running when I paused the suite to measure |

The 84 new tests alone, on the code as delivered: `9 failed, 75 passed in 650.54s`.

Reached at 15:47 UTC: 1957 passed, 9 failed, 2 skipped, of 9 735 (20 %). **The rest did not run,**
so other tests that `main` holds may fail too. Every failure met is in the table.

I then ended that run, and ran the 60 existing test files that call the git door or name its commands (1 201 tests):
371 passed and 2 failed when I stopped it.

## 2. The contract, clause by clause

| Clause | Code | Reading |
|---|---|---|
| A git directory of the engine's own, one per object store; its files | `objectview._files`, `_write` | held |
| Its place, `tessera/view/<digest>/` in the worktree's git directory | `objectview.current` | **not held for a Scope**, F3 |
| Git's environment | `objectview.environment` | held |
| Eight commands always in the view, one table, one function, others refused | `gitio.COMMANDS`, `Git._place`, `Git.popen` | held; the partial clone's second run is the contract's own exception |
| Text not yet committed, as a commit in a folder of its own | `citations/uncommitted.py` | held |
| Every other command with `--no-replace-objects`; `diff-index` | `CLONE_OPTIONS`, `CLONE_ARGUMENTS` | held |
| Only an answer of the view is used again without asking | the keys and memos below | held where read; **no test of the source**, F9 |
| No view trusted that the engine did not write, cleared once it holds the lock | `Service.renew_views`, `objectview.clear` | held, but the first view is written before the lock, F12 |
| Each key holds the digest of each view | `DerivedIndex._keyed`, `read_through`; `ledger._OWNED`, `rollout._baselines` | held in the engine; silent when no repository is given, F4 |
| `merge-base --all`, the latest date, then the smallest id | `Git.merge_base` | held, F13 apart |
| A partial clone fetches in the clone, then asks the view again | `Git._fetched`, `_asked`, `_promised` | **not held**, F1 and F2 |
| At most one reader for each store | `Git.reader_key` | held |
| No record of an earlier build | the build digest, there before | held |

Code with no clause:

- `trees.history_cut` still reads `refs/replace/`, against the aim (F11).
- The loop of `Git._fetched` that fetches by the ids a failure names, one turn after another; the contract asks for one
  second run.
- `Git.history()` returns `self`, and only tests call it.
- `recovery/clear.py` counts a view as no state of Tessera. It is needed, and the contract does not say it.
- The made commit is dated 2100-01-01; the contract gives no date.

## 3. Planted faults

38 faults, one at a time, each in a copy of the tree. **Each was run against the new test files that aim at it, not the
whole suite**: "survives" means that none of those catches it. A test that already fails with no fault counts for none.

Caught, 23:

| Fault | Caught by |
|---|---|
| the inherited `GIT_` variables are kept | `test_object_view`: every variable |
| the user's configuration is read | `test_object_view`: every setting |
| the user's attributes are read | `test_object_view`: every variable |
| the view has no `shallow` | `test_check_unshallowed`: 7 cases |
| `log` runs in the clone | `test_object_view`: every setting, every variable |
| clone commands see replace refs | `test_object_view`: every other git command |
| `diff-index` obeys `ignoreSubmodules` | `test_object_view`: every other git command |
| a view found at the start is trusted | `test_check_object_view`: a view changed while no engine ran |
| no view digest in any key | `test_check_hidden_errors`, `test_check_unshallowed`, `test_index_views`: 14 cases |
| the first merge base is taken | `test_check_several_bases`: one date |
| a tie goes to the largest id | `test_check_several_bases`: one date |
| unresolved files are left out | `test_check_hidden_uncommitted`: a new file beside an unresolved one |
| the merge's parents are left out | `test_check_hidden_uncommitted`: 2 tests |
| the folder of the commit is kept | `test_check_hidden_uncommitted`: 8 cases |
| a line keeps the made commit's id | `test_check_hidden_uncommitted`: 8 cases |
| a failed command fetches nothing | `test_check_object_view`: partial clones, 3 cases |
| the reader fetches nothing | `test_check_object_view`: partial clones, 6 cases |
| an undeclared command runs | `test_object_view`: a command no table names |
| `GIT_TRACE` is dropped | `test_object_view`: every variable |
| the user's alternates are dropped | `test_object_view`: 5 tests |
| `clear` counts views as state | `test_clear`: 2 tests |
| the view has no `info/grafts` | **only once F4 and F5 are settled in the test**; as delivered, the tests that see it already fail |
| the system's configuration is read | **only once F3 is settled**: the strace test names `/etc/gitconfig`, but already fails |

Survive, 14:

| Fault | Run against |
|---|---|
| the digest covers the names of the view's files, not their bytes, so a clone deepened keeps its old view | `test_check_unshallowed` |
| the view is kept after a `fetch` in the same request | `test_check_unshallowed` |
| a view found in a Scope's store at the start is trusted | `test_check_hidden_scopes`, `test_check_object_view` less its partial clones |
| `walks` and `timelines` are listed as made from texts | `test_index_views`, corrected too |
| a Scope's records are keyed by the clone's view | the same, `test_check_hidden_scopes`, `test_check_object_view` less its partial clones |
| the last version of an unresolved file is kept, not the first | `test_check_hidden_uncommitted` |
| folders sort as files in the made tree | `test_check_hidden_uncommitted` |
| a fetch that brings nothing answers anyway | `test_check_object_view` |
| the prefixes a Ledger owns are remembered with no view | `test_check_unshallowed` |
| the baselines are remembered with no view | `test_check_unshallowed` |
| the key of the Global registry's creation has no view | `test_check_unshallowed` |
| an empty `shallow` reads as a whole clone | `test_gitio_reader` |
| a view is written in place, not renamed | `test_check_hidden_errors` |
| the made commit is dated 1970 (it may change no answer) | `test_check_hidden_uncommitted` |

Inconclusive, 1: `GIT_ATTR_NOSYSTEM` dropped. A test failed, but on a time limit, while I had paused the machine.

## 4. The search for a wrong answer

Found: F1, F2, F11 to F14. Held, each run against `main` or against the same repository with nothing hidden:

- **At random:** 56 repositories, 168 trees, with edits, renames, merges and uncommitted text, under replace refs, seven
  settings and an index kept across a cut: 0 differences.
- **Uncommitted text:** 24 states, staged and working tree, the line endings, `ident`, a clean filter, an encoding, a
  symlink, a gitlink, `add -N`, a sparse index and commits after 2100 included.
- **Merges:** a conflict, a cherry-pick, a rebase, a revert, a squash, a stash, a rename on both sides.
- **Settings:** 34 of the clone, one at a time, and 21 variants of the environment, the command line's included.
- **Linked worktrees:** two engines at once, a shared `shallow` that comes and goes, a view deleted under a live engine.
- **A Scope's store:** no `shallow`, grafts, replace refs over the tip and the Ledgers, hostile settings.
- **Others:** a history made whole and cut again under a live engine, SHA-256, a commit-graph, `gc`, packed refs.

Seen on `main` too, so no reason to refuse: a clone that lacks a blob and has no promisor remote passes the bad citation
in silence, the same root as F1; `GIT_LITERAL_PATHSPECS=1` hides two errors of the working tree; a path that is not
UTF-8 is `E-ENGINE-INTERNAL`.

## 5. The time

A clone of this repository at a0a35e0, the suite paused, each build with an index of its own. "First" is with no engine
and no index. Medians, in seconds.

| Command | First, `main` | First, new | Warm, `main` | Warm, new | Runs, first and warm |
|---|---|---|---|---|---|
| `check` | 15.2, 14.2 | 15.3, 13.5 | 2.13, 2.18 | 2.50, 1.98 | two rounds of 1 and 5 |
| `check --tree default` | 14.1 | 14.8 | 1.93 | 1.89 | 1 and 5 |
| `brief ADR-29` | 4.34 | 4.03 | 0.36 | 0.39 | 1 and 5 |
| `brief ADR-29.2.5` | 4.15 | 4.15 | 0.35 | 0.31 | 1 and 5 |
| `find adr replace` | 1.70 | 1.76 | 0.68 | 0.68 | 3 and 15 |

No difference stands out of the noise, and the output has the same size. The two rounds of `check` point opposite ways.
`check` exits 1 on both for the provisional id of the criterion alone.

## Verified and inferred

**Verified**, by a command whose output I read: F1 to F8 and F11, which I replayed myself; F12 to F14 and the trials of
part 4, run by a subagent whose report I read and did not replay; the times; the planted faults.

**Inferred**, by reading alone: F9; that `scope` is made from texts alone (F5); that no memo in memory without a digest
holds an answer that a cut changes; that no record is read through a clone and a Scope at once.

## Not covered

- The rest of the suite, its `slow` half, and a whole run of `main`.
- The planted faults against the whole suite.
- git 2.56.1, the version of the contract's figures, and its floor 2.34.1; reftable; Windows; macOS.
- The doors for editors and agents, and the Prompt hint, under replace refs, beyond what the new tests ask.
- A Scope's store that is itself a partial clone; a read-only `.git`; `safe.directory` with another owner.
- The first run after an upgrade from `main`'s index: the builds differ, so I took it as a run with no index.
