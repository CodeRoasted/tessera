# The first question: judgement of `heph/first-question` (1b8431ce)

**Verdict: refused.** The contract's own tests pass, and the main path (fast, slow, offline, late, failed, shallow,
worktree, HTTP) does what the contract says. Three clauses do not hold in cases no test covers (F1, F2, F3).

- Code: `heph/first-question` 1b8431ce. Tests: 33a6523d, an ancestor of the code; the code changes `src/` alone.
- Merge base with `origin/main`: 1262fec3. `origin/main` at the time: eac7a81f.
- Machine: 4 cores, Python 3.13.18, git 2.43.0, pytest 9.1.1, the pinned test requirements. 2026-12-23.

## Reasons for the refusal

1. **F1.** One question can make the engine fetch in a loop for 20 s, and a repaired Ledger is then never read through
   the door. This breaks "one question is refused, and the first one sent after its fetch has ended is answered".
2. **F2.** A long answer at the door blocks every other question, `kinds` and every command, past the 20 s. This breaks
   "a question waits 20 s at most" and "no command waits for it".
3. **F3.** `brief` and `cites` give a retired Entry as `bound`, read from a Ledger the engine refuses. This breaks
   "refused `E-ALLOC-REGRESSION` for a Ledger this clone saw".

F4 to F8 and the surviving faults should be settled in the same change, or accepted by name in the contract.

## Findings

Verified: each was seen in a throwaway repository with a local bare remote, through the test harness of 33a6523d
(`support.firstquestion`, `support.steered`).

| # | Weight | What happens | Fewest steps |
|---|---|---|---|
| F1 | high | The question's tree and the working tree disagree on what is unread. The fetch asks only whether the **working tree's** Ledgers read (`Service._session_moved`), says `already fetched by another command` and does not move the view. The question reads again, is still refused, and starts another fetch. Seen: 18 fetches in 6 s, one question, clock still. After the Ledger was restored on the remote, the next question looped too and was refused; only `tessr system fetch` ended it. | Two registries, `doc` and `log`; fetch. Switch to a branch whose configuration lacks `log`. Delete `log`'s Ledger on the remote and the refs under `refs/tessera/fetched/origin/`. Start a door; ask `brief {"address": "LOG-1", "tree": "default"}` twice. Count the remote's connections during the second. |
| F2 | high | The move of the view waits for every door answer being read, on the serial queue, and new questions wait for the move with no limit (`SessionFetch.reading`, `moving`). While one `check` was held, a `brief`, a `kinds` and a `tessr system fetch` were all unanswered with the engine's clock 60 s later. All ended once the `check` did. | Hold the door's fetch; run `tessr system fetch`; ask `check` at the door and hold it; let the door's fetch go; ask `kinds` and `brief` from a second door, and run `tessr system fetch`. |
| F3 | high | Only the Ledger of the Address asked is verified (`Service.unread`), but the answer also gives the state of its neighbours. `LOG-1` was retired; the remote's `log` Ledger was replaced by one without the retirement. `resolve LOG-1` is refused `E-ALLOC-REGRESSION`; `brief DOC-1` and `cites DOC-1` list `LOG-1` as `"state":"bound"`. | `DOC-1` cites `LOG-1`. Retire `LOG-1` with `--force --now`; fetch in a clone; replace `log`'s Ledger on the remote by another history without the retirement; delete the view's refs; ask `cites DOC-1` at a door. |
| F4 | medium | Git's work after the last byte counts as the remote's silence (seen by the builder; confirmed). The remote had sent everything; the fetch was ended with `origin sent nothing for 20 s`, and the next question said `check the network`. Both are false, and the work is lost. The killed git also left `refs/worktree/tessera/<fetch>/alloc/doc.lock`. | A `reference-transaction` hook that waits; ask; move the clock 21 s. |
| F5 | low | The log gives outcomes AC-draft-41622a-2 does not list: `the engine stopped` (seen on `tessr system engine stop` during a fetch), and by reading `the engine failed` and `out of <resource>`. | Hold the remote; `tessr system engine stop`; read `engine.log`. |
| F6 | low | A killed engine leaves `.git/tessera/session-fetch/<fetch>.packet` (and `.pack`, a second copy of the pack, by reading). `tessr system fetch` does not remove it; only a later session's fetch does, and none comes once the ledgers are there. The contract says the door writes "nothing else that lasts". | Hold the remote; kill the engine; `tessr system fetch`; list the folder. |
| F7 | low | `find` takes a registry by key or prefix, but only the key narrows what is verified. With `log` regressed, `find {"registry": "doc"}` is answered and `find {"registry": "DOC"}` is refused for `log`. | As F3, without the retirement; ask both. |
| F8 | low | `kinds` gives counts read from a Ledger that stands refused (`"active":1` for `log`). ADR-22.2.5.1 defines "cannot read" to include that case and says `kinds` gives `null`; UGD-21 says `null` only in a clone that never fetched. The contract needs one answer. | As F3; ask `kinds`. |

**A Registry never seen here, missing on the remote beside another that is there:** the door answers `LOG-1` as
`bound`, from the initialisation, while no Ledger says so. The contract allows it ("when none was ever fetched"), and the
command line does the same. If the missing Ledger held a retirement, that answer would be wrong (inferred).

## 1. The tests

**The contract's tests: all pass.** The four files of the contract, `tests/doors/test_mcp.py` and
`tests/citations/test_check_ledger_absent_on_remote.py`:

```
177 passed in 132.02s (0:02:12)
```

**The whole suite: not finished.** It holds 9 396 tests besides the 24 slow ones, and this machine could not run them in the time. Two runs
on 1b8431ce, both stopped by me, so some tests are in both:

```
the suite, longest tests first:  2 failed, 2217 passed, 5 skipped, 201 errors in 1586.25s (0:26:26)
tests/engine, tests/kb, two of tests/measure:  1 failed, 1480 passed, 3 skipped in 854.21s (0:14:14)
```

| Failures | Cause | New? |
|---|---|---|
| 198 of the errors, in `tests/kb`, `tests/engine/test_kbservice_*` and `tests/measure/test_kb_*`, and the failure of `test_verify.py` | `ssh-keygen` was not on this machine; once installed, `tests/kb/test_{trust,signature,verify,merge}.py` give `624 passed in 46.40s`, and the second run showed no error before it was stopped | no |
| `tests/system/test_dogfood.py`: 3 errors, 1 failure | the session's clone was shallow. With its whole history: `15 passed in 444.44s` on the merge base; on 1b8431ce 14 passed and none failed before the run's time limit, the 15th not seen | no |
| `test_ac245_a_flood_of_2000_trickling_connections…` | load: the planted faults ran beside it. Alone on 1b8431ce: `1 passed in 34.02s` | no |
| `tests/system/test_criteria_coverage.py`: `test_every_criterion_has_its_test`, `test_no_criterion_marked_not_built_has_a_test` (run apart) | the three `AC-draft-…` headings of the contract, which that version of the test does not read. The merge base passes; so does the merge with main, whose version differs | **yes**, from the contract branch, gone once merged |

No new failure found that comes from the code.

## 2. Clause against code

Read, not run, unless a finding is named.

| Clause of ADR-22.2.5.1 | Code | Holds |
|---|---|---|
| A question waits 20 s at most | `engine._asked`, `SessionFetch.awaited` | no: F2, F1 |
| The fetch outlives the wait; silence of 20 s | `sessionfetch.Watch`, `Git.run_watched` | yes, save F4 |
| 20, 40, 80 s | `SessionFetch.end` | yes |
| Nobody waits twice for a silent remote | `awaited` | yes, also over HTTP |
| No pause for it, one after it | `Service.session_fetch` | yes |
| No answer without the ledgers | `FETCHED_FIRST`, `Service.unread` | no: F3 |
| `kinds` waits for nothing, counts `null` | `VIEWED`, `_kind_rows` | no: F2; F8 |
| `tessr find` joins the lazy fetch | `Service.find`, `Reach.ledger_refusal` | yes |
| The words of the refusal | `Fetch.words`, `SessionFetch._refusal` | yes, save F4 |
| Transfer beside the queue, one transaction | `Allocator.receive`, `move_view` | yes |
| The view decides the outcome | `_session_fetched`, `_session_moved` | the code is there; F1 is its fault, and no test holds one half (fault 24) |
| A killed engine leaves nothing to repair | `Allocator.drop_received` | refs yes; F6 |
| A running fetch keeps the engine up; a stop ends it | `idle_watch`, `Watch` | yes |
| Two log lines | `Fetch.say` | yes, save F5 |

No clause was found without any code. Code without a clause: the outcomes of F5; the traces on disk of F6; the retry of a
refused transaction; the cold scan made beside an engine's first fetch only.
`tests/engine/test_service_stores.py:440` still excuses `Service.session_asked`, which the code removed.

## 3. Planted faults

27 faults, one at a time, each run on `test_mcp_first_question.py` and `test_engine_session_fetch.py`; faults 03, 07, 14
and 16 also on `test_cli_find_unfetched.py` and `test_hint_session.py`. **14 caught, 13 not.**

Caught: 01 the wait is 25 s; 02 the cap is 160 s; 04 a byte does not restart the silence; 08 a regression told though no
fetch reached the remote; 09 a question whose fetch ended starts another; 12 idle ignores the fetch; 15 a command's end
wakes no question; 17 admission starts no fetch for a regressed Ledger; 18 refs of earlier fetches kept; 21 every mark
judged; 22 a refused transaction not tried again; 27 git may prompt; 29 a stop leaves git; 32 a readable view moved again.

Not caught, each a finding against the tests:

| # | Fault | Where |
|---|---|---|
| 03 | What a local `upload-pack` reads counts as an answer of the remote | `sessionfetch._RECEIVED` |
| 05 | A success does not clear the last failure, so a later refusal gives stale words | `SessionFetch.end` |
| 06 | A question may read while the view moves | `SessionFetch.reading` |
| 07 | The move does not wait for the answers being read | `SessionFetch.moving` |
| 13 | The idle period is not counted from the fetch's end | `engine._fetching` |
| 14 | A mint that fetched wakes no waiting question | `Engine` worker, mint group |
| 16 | `kinds` reads while the view moves | `Engine._route` |
| 19 | A fetch does not drop its own refs when it ends | `Service._session_fetched` |
| 20 | `no ledger there` starts the command line's pause | `Service.session_fetch` |
| 23 | Refs the remote no longer serves stay in the view | `Allocator.move_view` |
| 24 | Git failed: the view is not asked whether another command fetched | `Service._session_fetched` |
| 26 | The traces stay on disk after each fetch | `Service._session_fetched` |
| 30 | The bytes of the pack do not count as an answer | `Watch._received` |

06, 07 and 16 together: "no question reads the view while this engine moves it" has no test at all.

Eleven of the 13 (all but 06 and 13), applied together, also pass `test_hint_session.py`, `test_cli_find_unfetched.py`,
`test_check_ledger_absent_on_remote.py` and `test_service_stores.py`: `96 passed in 78.90s`. The rest of the suite was
not run on any fault, so "not caught" means by these files.

Faults 06 and 13 were first reported caught, by tests that failed on the machine's own clock under load. Both survived a
second run, which is the verdict above.

## 4. Other cases tried, with the right answer

- A remote over HTTP that hangs at once, hangs at the second request, asks for a password, then serves: `no answer`, `sent
  nothing for 20 s`, then `40 s`, git's own line, then answered.
- `tessr system engine stop`, and a kill of the engine, while a question waits: the door starts a new engine, which
  fetches, and that same question is answered.
- A clone made with `--depth 1 --single-branch`: answered.
- Two worktrees, five questions at once, a remote that stops halfway, one that comes back: held by the contract's tests.

## 5. Merge with `origin/main`

Tried in a local throwaway branch, not pushed. Three files conflict:

| File | What it needs |
|---|---|
| `docs/acceptance-criteria.md` | Both sides add criteria at the end: keep both. |
| `docs/adr/ADR-022-…md` | Both sides add lines to the list of criteria: keep both. |
| `src/tessr/engine/engine.py`, `_route` | Main wraps a kept-state question (`is_question`, `_question`). Keep that wrap first, then this branch's block; drop main's `_fetched_first` block. |

One conflict git does not see: main's `tools/measure/first_answer.py` patches `Service.session_asked` and reads
`_session_deadline`, both gone here. It needs rewriting for the new fetch, with its test:

```
FAILED tests/measure/test_first_answer.py::test_a_fetch_the_remote_holds_past_its_deadline_is_told_as_that
1 failed, 55 passed in 32.71s
```

With the three files resolved, `ruff` passes, and so do `test_engine_cost.py`, `test_cli_engine_status.py` and
`test_cli_find_unfetched.py` (80 passed). The rest of the merged suite was not run.

## Verified and inferred

Verified by a run: F1 to F8 as described, save the parts marked "by reading"; the planted faults; the merge.
Inferred: the causes named for F1, F2, F3 and F7, from the code; the "Holds" column where it names no finding, from the
code and the passing tests.

On the code of the merge base: the steps of F1 make no fetch and are answered at once, so **the loop is new**. The steps of
F3 give the same `bound`, and `resolve LOG-1` is answered too, so F3 is **not a regression**: it is the part of the new
clause that the code leaves undone. F2 was not tried there.

Output of the runs behind F1, F2 and F3:

```
F1  LOOP fetches in 6 s: 18 answered False
    RESTORED answered False 25 already fetched by another command
    Q3 E-ALLOC-REGRESSION … found a fetch running for 21 s, with no answer from origin yet. next: ask again
    CLI fetch 0   (then the question is answered)
F2  OUTCOMES while check runs []
    KINDS answered: False
    QUESTION2 answered at +60 s: False  system fetch ended: None
F3  before: resolve LOG-1 -> LOG-1 retired done
    after:  cites DOC-1 -> {"address":"LOG-1", … "state":"bound"}
            resolve LOG-1 -> error[E-ALLOC-REGRESSION]
```

## Not covered

- More than half of the suite on 1b8431ce, the 24 slow tests, and the whole suite on the merge base and on the merge.
- Windows and macOS; git other than 2.43.0; a remote over SSH; a real slow network (the clock was the tests').
- F2 with a real long `check`: the check was held by a patch in the test's engine, so how long one lasts was not measured.
- Five faults written and not run: 10, 11, 25, 28, 31 (a cold scan at every fetch, an unquoted remote name in the owner's
  command, the read not observed, the High-water file not read first, `find`'s `next:`).
- The view shared by two engines during a move (the limit the contract states), and a Ledger purged or reset.
