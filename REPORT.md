# Red tests for the audit's findings 22 to 44

Base: `origin/main` at `eac7a81`. The audit is `REPORT.md` on `origin/claude/adr-audit-tessera-5orxyi`; its section 5 holds the
trial scripts P9 to P34 named here. Findings 24, 25 and 28 are in other hands and I left them alone. No file of `src/` changed
and no existing test changed.

- I ran every trial again, each in an empty throwaway repository with a local bare remote. **All 20 findings are reproduced;
  none is refuted.**
- 17 findings have a red test. Three have none, because the record itself must change: 30, 43, 44.
- The ten statements of the audit's section 2 each have a test. All pass today, and each fails when I break the code it holds.
- For 14 of the 17 I wrote a trial repair in a scratch copy, and their tests turned green, except the Local mode half of 29.
  32, 33 and 39 have no trial repair.
- Section 3 gives the rule I chose for each open question, and leaves three to the owner.
- `main` moved to `1c8aa0b` after I started. That merge changes text only, no Python file, and none of the sentences quoted for the
  open questions. The tests were run on `eac7a81`.

## 1. Verified: the test runs

```
$ python3 -m pytest -n 4 -q $(git diff --name-only eac7a81 -- tests | grep test_)
33 failed, 30 passed
$ ruff check src tests tools ci
All checks passed!
$ python3 -m pytest -q tests/system/test_layout.py tests/system/test_criteria_coverage.py
82 passed
$ tessr check --tree staged      # this branch's content, in a scratch clone with a local remote
✓ 0 findings
```

The 33 failures are the red tests of section 2. The 30 passes are the tests of section 4 and the green controls that sit beside
some red tests. I read each failure: it fails for the reason its row gives.

## 2. The findings

"Reproduced" and "Failure" are verified. "Lines to change" is verified where the last column says *tried*, that is, a trial
repair at those lines turned the test green; otherwise it is inferred from reading. Paths under "Test" start at `tests/`, paths
under "Lines" at `src/tessr/`. The trial repairs are not in this branch. They show that the tests can be satisfied, not that
the repair is right: I did not run the existing suite over them.

### Loses or falsifies what the user holds

| # | Verdict | Record | Test | Failure | Lines to change | Repair |
|---|---|---|---|---|---|---|
| 23 | reproduced (P21) | ADR-9.2: mint appends a heading row, which is an entry | `engine/test_service_mint_unread_row.py`: `test_a_row_minted_after_an_unclosed_block_…` (code fence, HTML comment, `<pre>`), `test_a_draft_minted_after_an_unclosed_block_…`, `test_a_heading_row_whose_title_reads_empty_…` | `the mint printed ROAD-2, and no row of the file is it: E-RESOLVE-PENDING`; `the draft ROAD-draft-…-1 is lost`; `ROAD-2, just minted, is refused` | `engine/service.py:5495` `_write_file_row` and `_check_title` (about 5530): build the row and read it back before the grant; `_mint_provisional` takes the same path | easy to medium, *tried* |
| 27 | reproduced (P9) | ADR-9.2: an empty key cell is refused | same file: `test_a_term_whose_key_reads_empty_is_refused_before_its_number_is_granted` (tag, comment) | `GLOSS-1, just minted, is refused: E-FORM-ROWS` | same place; the key is made at `documents/rows.py:511` | same repair as 23, *tried* |
| 35 | reproduced (P29) | ADR-1.2: convergence never drops a Registry that owns an active number | `registries/test_converge_global_key.py`, two tests | `the Ledger of dec was written`; the reverse: `the Ledger of names was written` | `registries/converge.py:714` `_check_unaccepted`: compare the Ledger's kind (`head.binds_names`) with the declaration | easy, *tried* |
| 26 | reproduced (P22) | ADR-5.2: the successor must be bound, no chain closes on itself | `registries/test_entries_retire_successor.py` (written or planned, retired with or without a successor; two entries of one tree) | `DEC-1, retired, is accepted as the successor of DEC-2`; `the chain closes on itself: DEC-1 by DEC-2, then DEC-2 by DEC-1` | `engine/service.py:7877-7908` `_successor`: read the retirements of the default tree's moves file too, and of the working tree's (decision 5) | easy, the first *tried*, the second not |
| 32 | reproduced (P26) | ADR-6.2 and AC-352: refused before any write | `citations/test_horizon_refused_before_write.py` (stale Citation, unrecorded move, start beyond the baseline) | `exit 0: a start tessr check refuses was written` | `engine/service.py:10351-10400` `setup_horizon`: run the gate's checks (`citations/horizon.py:230-288`) first | medium, not tried |

### Breaks every command, or refuses wrongly

| # | Verdict | Record | Test | Failure | Lines to change | Repair |
|---|---|---|---|---|---|---|
| 22 | reproduced (P20) | ADR-3.2: a bad value is refused before an engine starts | `doors/test_client_retry_seconds.py` (the value is refused, decision 1) | `the variable unset, tessr status exits 1: … OverflowError: timestamp out of range for C PyTime_t` | `foundation/settings.py:48`, the retry line of `_READ`: a maximum | easy, *tried* |
| 42 | reproduced (P34) | ADR-2.2 and AC-460: the evidence is a number D's tree does not state | `registries/test_converge_absent_evidence.py::test_a_folder_moved_before_the_first_convergence_is_no_evidence` | `exit 1 … E-ALLOC-ABSENT` | `registries/converge.py:794` `absent_evidence`: read D's tree at the storage D's configuration declares | easy to medium, *tried* |
| 39 | reproduced (P32) | ADR-3.4: every command works with no engine running | `doors/test_client_long_path.py` (Linux only) | `exit 2 at a path of 2969 bytes: E-ENGINE-UNREACHABLE` | `foundation/wire.py:87` (percent-encoding triples the path) against `engine/connections.py:32` `HEAD_BYTES` | medium (decision 3), not tried |
| 33 | reproduced (P27) | ADR-3.2: the engine defends its availability, the process limit included, against connections with no proof | `engine/test_engine_unproven_threads.py` (`head whole` red, `head unfinished` control; Linux only) | `60 connections with no proof: 4 threads became 64` | `engine/engine.py:1322` `_drain`: read the refused body without a thread waiting for it | medium, not tried |
| 29 | reproduced (P24, P12) | ADR-8.2: judged by its own configuration, no finding hidden behind another | `citations/test_check_configuration_change_findings.py` (repair, move to Local mode); `--fetched` is the control | `check judged nothing, exit 1: E-CONFIG-SCHEMA`; `… E-CONFIG-SOURCE` | `engine/service.py:4365` `_fetched_configuration`; for the mode, `DesiredElsewhere` (`config/config.py:2399-2404`) too | repair half easy, *tried*; mode half medium: my patch was **not** enough |
| 31 | reproduced (P25) | ADR-6.2: `E-CITE-STALE` with its exact fix | `citations/test_identity_section_moved_file.py` (`file moved` red, `file kept` control) | `E-CITE-IDENTITY` where `E-CITE-STALE` → `DEC-1.3` is due | `citations/identity.py:2398` `_unreached`: read the `section` lines, not `confirm` alone | easy to medium, *tried* |

### A plan or a reader that says less than the truth

| # | Verdict | Record | Test | Failure | Lines to change | Repair |
|---|---|---|---|---|---|---|
| 34 | reproduced (P28) | ADR-2.2: the plan lists every Citation it would rewrite | `engine/test_service_sync_plan_prefix.py` (with and without a draft) | `the plan is silent on a Citation the sync rewrote` | `engine/service.py:6214` `_layout`: judge by the tree's own state, as `_stale_apply` (3758) does | easy, *tried* |
| 36 | reproduced (P24) | ADR-8.2 and AC-289: a diff `git apply` applies | `migrations/test_migrate_diff_last_line.py` | `git apply refuses the plan: error: patch failed: a.md:1` | `migrations/migrate.py:217` `unified`: write `\ No newline at end of file` | easy, *tried* |
| 38 | reproduced (P31) | ADR-6.3: verdicts are a function of the repository, not of git settings | `citations/test_identity_git_settings.py`: `log.diffMerges=off` red, seven other settings green | `the index built under log.diffMerges=off keeps a verdict the commit does not give` | `citations/identity.py:613`: `-m` becomes `--diff-merges=separate` | one word, *tried* |
| 37 | reproduced (P30) | ADR-7.2 (every reader reads the one table), ADR-33.2 | `citations/test_navigation_own_scope.py` | one link, columns 20 to 25; the editor also links 10 to 15 | `citations/navigation.py:454` `text_links`: add the own-scope tokens | easy, *tried* |
| 40 | reproduced (P33) | ADR-7.2 and AC-466: a finding names the token as written | `citations/test_check_padded_finding.py` (`former prefix` red, two controls) | `DEC-1.2 is written in DEC …; found DEC-1.2`, where the file holds `DEC-001.2` | `citations/check.py:3751`: `citation.written`; the ambiguous-owner branch below it too | one line, *tried* |
| 41 | reproduced (P12) | ADR-8.2 and AC-131: the move rewrites each entry | `migrations/test_move_debt_mention.py` (`debt`, `history`, `exclude`) | `a line the move rewrote is listed as not rewritten: [{'line': 7, 'path': '.tessera/registries.toml'}]` | `engine/service.py:8136`, the call of `_mentions`: leave out the lines the move rewrote. My patch dropped the whole configuration file, which would also hide a line really left | easy, *tried* |

### No test, because the record must change

| # | Verdict | Why no test |
|---|---|---|
| 30 | reproduced (P12): the second commit and CI refuse with `E-CITE-UNKNOWN` | question A |
| 43 | reproduced (P30): the references carry a place and no kind | question B: the record looks wrong, not the code |
| 44 | reproduced (P22): convergence with a replace ref exits 0 and reads the true history | question C: the record looks wrong, not the code |

### Neighbours

**Broken too, and held by the tests above:**

- 23: HTML comment, `<pre>`, drafts, and a heading title that reads as empty.
- 26: `--plan`, a successor retired with no successor of its own, and `A by B` then `B by A` in one uncommitted tree.
- 35: the reverse direction, a directory Registry taking the key of `[global]`.
- 41: `history` and `exclude`, as well as `debt`.

**Tried and sound:**

- 22: very large values of `TESSR_ENGINE_IDLE_SECONDS` and `TESSR_RECORD_CACHE_BYTES`, and a retry budget of 1000000.
- 23: a file that ends in an open `<div>`, a list item's code or indented code.
- 26: `retire --now` refuses.
- 27: directory Registries; `[global]` refuses `<T>` before it allocates.
- 34: `sync --plan` for a moved section whose prefix did not change.

## 3. Decisions and questions

### Decided, by the simplest rule that keeps the record's promise

1. **22. A retry budget the engine cannot wait is refused, never clamped.** ADR-3.2 refuses a bad value before an engine starts, and
   a clamp would change what the user asked in silence. The test now asks for `E-CONFIG-ENV`. I suggest one day, 86400 s, as
   the maximum: one round number, the same on every system. The test does not fix that number.
2. **33. A whole head with no proof holds no thread either.** ADR-3.2 speaks of every connection that has not proved the key, and
   counts the process limit in the bill. The unfinished head of AC-245 is one case of it. The new test takes that criterion's
   own margin, 4 threads.
3. **39. The path gives way, not the head.** AC-245 keeps a head under 1,024 bytes, and a larger limit only moves the failure. A
   client should name its git directory by a value of fixed length. The engine compares directories through `os.stat`, so
   the directory's device and inode are a candidate; I have not tried it, nor looked at Windows. The test asks only that
   the command works.
4. **35. No key of a Registry that owns an active number changes hands**, in either direction. ADR-1.2 has no exception, and the one
   conversion ADR-23.2.5 allowed has lost its tool. The two tests already say so.
5. **26. Two entries of one tree never retire each other.** ADR-5.2 promises that no chain closes on itself, so the second `retire`
   is refused `E-RETIRE-BY`. New red test.

### Only the owner can decide: each one amends the record

I left these aside. Nothing in the tests depends on them.

- **A (30).** ADR-8.2 says that a debt file moved and edited is "two commits, the move first", but its base makes the second commit
  lose the debt on a branch. Should the record say that the move *lands* first? **I recommend yes.** It is one sentence, and the
  code already follows it. The other way is to search a branch's history for the move. The `next:` that says to land
  `registries.toml` alone should then say to land the move with it.
- **B (43).** ADR-7.2 and AC-517 give a language server reference the kind `link`, a field the protocol does not have. Should both
  drop it? **I recommend yes**, and no change to the code.
- **C (44).** ADR-5.2 refuses a history cut by a replace ref with `E-RESOLVE-SHALLOW`. The code ignores replace refs and reads the
  true history, so no number is missed, which is what the rule protects. Should the sentence name `info/grafts` alone?
  **I recommend yes**, and no change to the code.

## 4. The ten statements no test held

Verified: each test passes on `eac7a81`. For each I changed the code in a scratch copy as the "Fault" column says and ran the new
test, which failed as quoted.

| # | Statement | Test | Fault put in the code | What the test then said |
|---|---|---|---|---|
| 1 | the engine listens on `127.0.0.1` (ADR-3.2) | `engine/test_engine_loopback.py` | the address is `0.0.0.0` | `['00000000'] == ['0100007F']` |
| 2 | a repair takes every loosening key from the last valid configuration (ADR-8.2) | `citations/test_check_repair_leniency.py::test_a_repair_never_grants_itself_a_key_that_loosens_judging` (`history`, `debt`, `check_links`, shape) | only `citations.exclude` kept | 4 failed |
| 3 | the guard against a second Ledger covers a File registry (ADR-2.2) | `registries/test_converge_absent_evidence.py::test_a_file_registry_whose_history_shows_a_grant_gets_no_second_ledger` | File registries skipped | `a new Ledger was made, which would grant RULE-2 again` |
| 4 | a number landed then deleted is still evidence (ADR-2.2) | same file, `test_a_number_landed_then_deleted_is_still_evidence_of_a_ledger` | only the newest commit read | `… DEC-3 again` |
| 5 | a rewriter keeps the repository's own scope (ADR-33.2, ADR-7.2) | `citations/test_citations_own_scope_rewrite.py` (`fix` and `sync`; section moved and prefix changed) | the span starts at the scope | the scope is gone from the text, 4 failed |
| 6 | the hook judges a repair in full (ADR-26.2.24.6) | `citations/test_check_repair_leniency.py::test_the_hook_refuses_a_repair_for_an_older_finding_of_its_tree` | the repair condition removed | that test alone failed |
| 7 | a link to a directory needs a tracked file in it, under `--changed` too (ADR-8.2) | `citations/test_links_directory.py` | parent folders not looked at | the `changed` case failed |
| 8 | convergence refuses a name that is not portable (ADR-4.2) | `registries/test_converge_portable.py` | the refusal removed | `a Ledger was made`, 2 failed |
| 9 | ages and grant days count to the committer date (ADR-1.2) | `registries/test_granted_committer_day.py` | the author date read | failed: no notice, no age |
| 10 | `sync` leaves a directive's line alone, in an untracked file too (ADR-7.2) | `engine/test_service_sync_directive.py` | directives ignored in untracked files | the `untracked` case failed |

Do the existing tests hold them after all? I put the ten faults together in one copy and ran the 33 existing test files nearest to
them, then the new files, on that same copy:

```
33 existing files   440 passed, 2 skipped
8 new files         18 failed, 2 passed
```

Seventeen of the 18 failures are the ten statements, each one caught. The eighteenth is finding 42's red test, which shares a file. The
33 files are those on convergence, grants, drafts' `sync`, links, repairs, scopes, directives, hooks, migration and the engine's
endpoint, without the slow tests. The rest of the suite was not run over the faults.

## 5. Inferred, not verified

- The lines to change for 32, 33, 39, the Local mode half of 29, and the second half of 26.
- 36: `unified` also prints the plans of other commands (`engine/service.py` 1033, 2667, 8027, 8135, 8361), so they should share
  the fault. I tested `fix --plan` alone.
- The trial repairs pass my tests. Whether they break an existing test is not known.

## 6. Not covered

- Findings 24, 25 and 28.
- Windows and macOS. The long path test is Linux only.
- The whole existing suite, on this branch or on the trial repairs. The slow tests.
- Statement 2 for the `policy` keys, and statement 5 for `registry migrate`.
- A merge with the new `main`: the tests were not run there.
