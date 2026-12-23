# Mutation campaign: registries, recovery, migrations

Base: `origin/main` at `eac7a81`. Seed: **20261223**, up to 22 mutants a file over 23 files (`fetchlines.py` gave 20), lines that decide a verdict first.

**346 mutants have a verdict, of 504 drawn.** 258 are killed by a test that already existed, 87 survived, 1 never ends.
Of the 87 survivors: 21 are equivalent, 21 are holes now closed by 19 new tests, 2 are holes with a criterion and no test yet, 23 are behaviours I found no criterion for, 20 are undecided.

No product code changed. The branch adds 11 test files, the tool under `tools/mutation/` and this report.

## By file

| File | Drawn | Run | Killed | Survived | Equivalent | Hole | Question | Undecided | Never ends |
|---|---|---|---|---|---|---|---|---|---|
| `migrations/migrate.py` | 22 | 18 | 10 | 8 | 0 | 0 | 5 | 3 | 0 |
| `migrations/move.py` | 22 | 18 | 11 | 7 | 2 | 2 | 2 | 1 | 0 |
| `recovery/clear.py` | 22 | 16 | 13 | 3 | 0 | 3 | 0 | 0 | 0 |
| `recovery/join.py` | 22 | 16 | 13 | 3 | 0 | 2 | 0 | 1 | 0 |
| `recovery/purge.py` | 22 | 15 | 12 | 3 | 0 | 0 | 2 | 1 | 0 |
| `recovery/reset.py` | 22 | 15 | 8 | 7 | 0 | 3 | 3 | 1 | 0 |
| `recovery/restore.py` | 22 | 19 | 15 | 4 | 2 | 0 | 1 | 1 | 0 |
| `registries/adoption.py` | 22 | 15 | 7 | 8 | 1 | 2 | 1 | 4 | 0 |
| `registries/agents.py` | 22 | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 |
| `registries/allocator.py` | 22 | 16 | 15 | 1 | 1 | 0 | 0 | 0 | 0 |
| `registries/attributes.py` | 22 | 14 | 12 | 2 | 0 | 1 | 1 | 0 | 0 |
| `registries/converge.py` | 22 | 16 | 13 | 3 | 0 | 2 | 1 | 0 | 0 |
| `registries/drafted.py` | 22 | 16 | 12 | 4 | 0 | 1 | 2 | 1 | 0 |
| `registries/drafts.py` | 22 | 16 | 13 | 3 | 1 | 2 | 0 | 0 | 0 |
| `registries/entries.py` | 22 | 14 | 6 | 8 | 2 | 2 | 2 | 2 | 0 |
| `registries/fetchlines.py` | 20 | 14 | 13 | 1 | 1 | 0 | 0 | 0 | 0 |
| `registries/granted.py` | 22 | 11 | 4 | 7 | 7 | 0 | 0 | 0 | 0 |
| `registries/history.py` | 22 | 15 | 13 | 2 | 0 | 1 | 1 | 0 | 0 |
| `registries/index.py` | 22 | 15 | 12 | 2 | 2 | 0 | 0 | 0 | 1 |
| `registries/ledger.py` | 22 | 13 | 9 | 4 | 1 | 0 | 1 | 2 | 0 |
| `registries/moves.py` | 22 | 14 | 13 | 1 | 0 | 1 | 0 | 0 | 0 |
| `registries/names.py` | 22 | 17 | 13 | 4 | 1 | 1 | 1 | 1 | 0 |
| `registries/trees.py` | 22 | 8 | 6 | 2 | 0 | 0 | 0 | 2 | 0 |
| **All** | 504 | 346 | 258 | 87 | 21 | 23 | 23 | 20 | 1 |

"Killed" counts existing tests only. "Hole" counts the mutants a new test now kills and the 2 left open.
The 158 drawn mutants that have no verdict were not run, or not run to an end, before the time given.

## The mutant that never ends

`registries/index.py:564` (mutant 41). The loop that evicts the oldest digest loses its removal, so it turns forever while it holds a lock. The run was stopped at its limit, 60.9 s.

Three other runs reached their limit with every finished test green: `recovery/purge.py:114`, `registries/ledger.py:1191`, `registries/ledger.py:794`. The machine was loaded, so I count them undecided, not endless.

## The holes, worst for a user first

These are changes to the code that the suite let through. None is a defect of `main`: `main` behaves correctly in each.

| # | What a user would meet, unseen by the suite | Line (mutant) | Criterion | Test |
|---|---|---|---|---|
| 1 | One name is granted two numbers in the first Ledger of the Global registry | `names.py:767` (343) | AC-257 | `test_names_survivors.py` |
| 2 | After `ledger reset --unknown released`, number 1 is not released with the others | `reset.py:387` (74) | AC-107 | `test_reset_survivors.py` |
| 3 | The Global registry takes the prefix of a withdrawn registry and `check` exits 0 | `converge.py:689` (310) | AC-282 | `test_converge_survivors.py` |
| 4 | The remote lost the Global Ledger: the plan says "nothing to do", or crashes, instead of printing the push that restores it | `reset.py:465` (212), `reset.py:486` (189) | AC-273 | `test_reset_survivors.py` |
| 5 | A name one head records released comes back as retired when a reset joins histories | `join.py:32` (49) | AC-448 | **none yet** |
| 6 | A drafted retirement written in the former prefix is silently not applied | `moves.py:181` (66) | AC-277 | `test_moves_survivors.py` |
| 7 | `ledger clear` names a mirror's commit as the horizon | `clear.py:162` (255) | AC-462 | `test_clear_survivors.py` |
| 8 | `clear` adds a counter for a Ledger that granted no number | `clear.py:399` (347) | AC-461 | `test_clear_survivors.py` |
| 9 | `adopt` of a missing row exits 0 instead of refusing | `adoption.py:448` (283) | AC-39 | `test_adoption_survivors.py` |
| 10 | `migrate move` moves files that are not Entries | `move.py:128` (323) | AC-131 | `test_move_survivors.py` |
| 11 | `migrate move` crashes on a link to a directory | `move.py:196` (208) | AC-131 | `test_move_survivors.py` |
| 12 | Resolving a retired Entry ends in `E-ENGINE-INTERNAL` | `entries.py:83` (198), `drafted.py:379` (12) | AC-29 | `test_entries_survivors.py` |
| 13 | A staged check crashes where it should refuse an unregistered file | `entries.py:308` (313) | AC-30 | `test_entries_survivors.py` |
| 14 | The provisional id `mint` just printed does not resolve | `drafts.py:108` (128), `drafts.py:110` (220) | AC-277 | `test_drafts_survivors.py` |
| 15 | A plain `mv` replaces `git mv` when another clone adopts the file meanwhile | `adoption.py:425` (7) | AC-25 | `test_adoption_survivors.py` |
| 16 | The wrong commit is named as the one that removed an Entry | `history.py:169` (201) | AC-127 | `test_history_survivors.py` |
| 17 | A reinstall does not name where its counter comes from | `converge.py:935` (287) | AC-461 | `test_converge_survivors.py` |
| 18 | The way back and the `next:` that `clear` prints are wrong | `clear.py:554` (186) | AC-462 | `test_clear_survivors.py` |
| 19 | The reset plan reports a conflict on a name with one recorded successor | `join.py:155` (26) | AC-448 | **none yet** |
| 20 | A stray carriage return is left in `.gitattributes` | `attributes.py:91` (33) | AC-316 | `test_attributes_survivors.py` |

Rows 5 and 19 survived the 12 tests of `test_reset_global.py` that were run on them. They are the next two tests to write.

Four bindings lean on their criterion more than they quote it, and deserve your reading:

- AC-257 rests on its title, that a name is never granted twice.
- AC-131 is applied to a link to a directory.
- AC-462 is applied to a clone that also has a mirror.
- AC-273 is written for an ordinary registry, and the test applies it to the Global registry.

## The tests written

19 tests, each with its `# refs:` line, in 11 files: `tests/migrations/test_move_survivors.py` (2), `tests/recovery/test_clear_survivors.py` (3), `tests/recovery/test_reset_survivors.py` (2), and in `tests/registries/`: `test_adoption_survivors.py` (2), `test_attributes_survivors.py` (1), `test_converge_survivors.py` (2), `test_drafts_survivors.py` (1), `test_entries_survivors.py` (3), `test_history_survivors.py` (1), `test_moves_survivors.py` (1), `test_names_survivors.py` (1).

## Questions: behaviour I found no criterion for, so no test

1. `ledger.py:833`: must a Ledger with an active row whose locator is empty be refused as unreadable?
2. `drafted.py:136`: a `retire` or `restore` line names an id never granted. AC-28 states the finding for `relink` only. Should it cover these two?
3. `migrate.py:204,260,266,269,276`: AC-126 states only the level-6 heading. Should it state the other `E-MIGRATE-FORM` refusals? By reading, content could land in the wrong row without them.
4. `entries.py:539`: must a deleted file never be reported as a move?
5. `entries.py:1217`: which file must the `next:` of `E-ENTRY-UNBOUND` name?
6. `drafted.py:266`: must `E-DRAFT-CONFLICT` state the true reason of the conflict?
7. `purge.py:227`: a purge plan that raises a floor can also print "no number granted: no floor written". Is the contradiction to be excluded?
8. `converge.py:163`: AC-461 states the horizon at the clear's own commit. What of a horizon strictly past it?
9. `names.py:773`: must the first commit of the Global Ledger hold the registry rows' file?
10. `move.py:268,269`: what must `E-MOVE-IDENTITY` say, and advise, for an Entry that is not UTF-8?
11. `purge.py:117`, `reset.py:206`: refs that move between the listing and the fetch. Are `E-PURGE-MOVED` and `E-RESET-MOVED` promised there?
12. `attributes.py:78`: which line endings must the block take in a `.gitattributes` with CRLF lines?
13. `reset.py:364`: may a floor fall below the number before the counter's start?
14. `reset.py:605`: must a second reset's plan leave out numbers already released?
15. `history.py:83`: what must a blob missing from the clone produce?
16. `adoption.py:817`: when several refusals apply at once, which one is reported?
17. `restore.py:142`: which of several ended names must the `next:` name?

## Verified

Commands ran in private clones or throwaway repositories with a local bare remote.

- **The new tests are green on `main`'s code.** `python -m pytest -p no:cacheprovider -q --tb=short`, in three parallel parts, the last one with `tests/system/test_layout.py`: `5 passed in 18.24s`, `6 passed in 16.84s`, `43 passed in 84.66s`. These cover all 11 new files.
- **Each new test is red on its mutant.** Each of the 21 mutants was applied alone in a clone and its test run on `main`, then on the mutant. Two examples: mutant 74 fails with `At index 0 diff: 2 != 1`; mutant 212 fails with `'nothing to do' != 'restore it with: git push origin …'`.
- **227 kills come from the campaign's own runs**, taken from the first red run and not repeated. The other 31 come from tests picked by hand after a first pass let the mutant through; they are listed at the end.
- **The seed gives the same list.** The committed `mutants.py` and the draw I used compare equal with `cmp`.
- `ruff check` is clean on the new files.

## Inferred

- **The 21 equivalents are judged by reading, not proved.** 4 of them change only cost: a cache size or the number of reads.
- **"Survived" means survived the tests that were run on it**, not the whole suite. The runs held the tests that reach the line, cut to a time budget, then tests picked by hand. A test elsewhere may kill some of the 23 questions and 20 undecided.
- The order of the holes is my judgement.
- Seen once by a subagent and not confirmed: after merging a branch that cites an old section, then changing the prefix, `fix --plan` offered `MEMO-1.4.1` although a `section` line sends `SPEC-1.4.1` to `SPEC-1.5.3`. If real, this is a defect of `main`.

## Not covered

- 158 of the 504 drawn mutants have no verdict.
- 20 mutants are undecided.
- **Coverage was cut at about 85%**: 1278 of about 1522 tests are in the map. `test_agents.py` is not in it, for lack of `pyyaml` at the time. Seven tests did not pass in that run and are left out: most were cut by the stop, two had failed before it and I did not look at why.
- **`tessr check` did not run.** It refused with `E-CHECK-SHALLOW` in a throwaway clone, because this session's clone is shallow.
- The whole suite was not run with the new tests.
- The committed `reach.py` is a cleaned rewrite of the hook that made the map, and was not itself run.

## Running it again

```
python tools/mutation/mutants.py --root . --seed 20261223 --per-file 22 src/tessr/registries src/tessr/recovery src/tessr/migrations
```

`reach.py` makes the map of tests by line, and `campaign.py` runs the mutants; its usage is at its head.

## Appendix: every mutant the campaign did not kill with an existing test

Paths are under `src/tessr/`. A question's number is the one above.

| Mutant | Line | Mutation | Verdict | Why, or the test |
|---|---|---|---|---|
| 115 | `migrations/migrate.py:163` | constant: `1` → `2` | undecided | survived the tests run on it; not judged |
| 253 | `migrations/migrate.py:203` | constant: `0` → `1` | undecided | survived the tests run on it; not judged |
| 322 | `migrations/migrate.py:204` | drop-raise: `raise form_error(f"{path}:{first.line}:{first.column}", f"th` → `pass` | question | Q3 |
| 482 | `migrations/migrate.py:222` | constant: `True` → `False` | undecided | survived the tests run on it; not judged |
| 207 | `migrations/migrate.py:260` | drop-raise: `raise form_error(path, "the document does not open with its ` → `pass` | question | Q3 |
| 230 | `migrations/migrate.py:266` | drop-raise: `raise form_error(where, "a setext heading cannot move down o` → `pass` | question | Q3 |
| 184 | `migrations/migrate.py:269` | drop-raise: `raise form_error(where, "a second level-1 heading would open` → `pass` | question | Q3 |
| 391 | `migrations/migrate.py:276` | drop-raise: `raise form_error(path, "content before the title heading wou` → `pass` | question | Q3 |
| 323 | `migrations/move.py:128` | and-or: `directory and new_directory and directories.count(directory)` → `((directory) or (new_directory and direc` | hole, test written | test_move_survivors.py::test_ac131_a_template_without_a_directory_part_leaves_the_files_beside_each_entry |
| 208 | `migrations/move.py:196` | and-or: `name in self.files and self.files[name].endswith(name[len(pa` → `((name in self.files) or (self.files[nam` | hole, test written | test_move_survivors.py::test_ac131_a_link_to_a_directory_that_keeps_a_file_is_not_rewritten |
| 185 | `migrations/move.py:236` | constant: `1` → `2` | equivalent | only element 0 of the split is used |
| 162 | `migrations/move.py:248` | constant: `1` → `2` | equivalent | only the part from the first '?' or '#' is used, and a link starting there was skipped |
| 47 | `migrations/move.py:268` | negate: `before is None` → `(not (before is None))` | question | Q10 |
| 70 | `migrations/move.py:269` | drop-raise: `raise fail("E-MOVE-IDENTITY", path, "the entry's file has no` → `pass` | question | Q10 |
| 116 | `migrations/move.py:273` | drop-raise: `raise fail("E-MOVE-IDENTITY", path, "the link rewrites would` → `pass` | undecided | survived the tests run on it; not judged |
| 255 | `recovery/clear.py:162` | and-or: `state.remote != remote or state.default_branch != branch` → `((state.remote != remote) and (state.def` | hole, test written | test_clear_survivors.py::test_ac462_the_second_run_reads_the_remote_the_configuration_named_never_a_mirror |
| 347 | `recovery/clear.py:399` | bound: `<=` → `<` | hole, test written | test_clear_survivors.py::test_ac461_a_ledger_that_only_recorded_a_new_prefix_granted_no_number_and_adds_no_counter |
| 186 | `recovery/clear.py:554` | and-or: `plan.phase == LEDGERS and state is not None and state.coordi` → `((plan.phase == LEDGERS) or (state is no` | hole, test written | test_clear_survivors.py::test_ac462_the_first_run_ends_with_its_way_back_then_its_next_and_offers_no_number_to_free |
| 49 | `recovery/join.py:32` | constant: `1` → `2` | hole, no test written | AC-448 states it (a name any head records released stays released): test not written |
| 26 | `recovery/join.py:155` | bound: `>` → `>=` | hole, no test written | AC-448 states it (the plan lists a name two histories gave two successors): test not written |
| 348 | `recovery/join.py:190` | and-or: `prefix == registry.prefix and digits.isdigit()` → `((prefix == registry.prefix) or (digits.` | undecided | survived the tests run on it; not judged |
| 349 | `recovery/purge.py:114` | drop-raise: `raise remote_error(remote, "fetching the ledger, reset and f` → `pass` | undecided | the run passed its time limit under load with every finished test green; not run again |
| 96 | `recovery/purge.py:117` | drop-raise: `raise fail("E-PURGE-MOVED", ", ".join(moved), "the remote re` → `pass` | question | Q11 |
| 27 | `recovery/purge.py:227` | constant: `True` → `False` | question | Q7 |
| 350 | `recovery/reset.py:206` | drop-raise: `raise fail("E-RESET-MOVED", ", ".join(moved), "the remote re` → `pass` | question | Q11 |
| 5 | `recovery/reset.py:364` | constant: `1` → `2` | question | Q13 |
| 74 | `recovery/reset.py:387` | constant: `1` → `2` | hole, test written | test_reset_survivors.py::test_ac107_a_history_lost_whole_releases_every_number_from_1_to_the_floor |
| 97 | `recovery/reset.py:462` | and-or: `len(heads) == 1 and not released and not joined.unbound and ` → `((len(heads) == 1) or (not released and ` | undecided | survived the tests run on it; not judged |
| 212 | `recovery/reset.py:465` | constant: `1` → `2` | hole, test written | test_reset_survivors.py::test_ac273_the_plan_of_a_global_ledger_the_remote_lost_prints_the_push_that_restores_it |
| 189 | `recovery/reset.py:486` | constant: `0` → `1` | hole, test written | test_reset_survivors.py::test_ac273_the_plan_of_a_global_ledger_the_remote_lost_prints_the_push_that_restores_it |
| 235 | `recovery/reset.py:605` | drop-call: `carried.append(number)` → `pass` | question | Q14 |
| 282 | `recovery/restore.py:107` | constant: `False` → `True` | equivalent | a default no caller uses |
| 98 | `recovery/restore.py:133` | constant: `2` → `3` | undecided | survived the tests run on it; not judged |
| 213 | `recovery/restore.py:142` | constant: `0` → `1` | question | Q17 |
| 488 | `recovery/restore.py:146` | constant: `False` → `True` | equivalent | a default no caller uses |
| 30 | `registries/adoption.py:134` | constant: `False` → `True` | equivalent | the one caller that uses the default is a File registry's, answered before 'released' is read |
| 7 | `registries/adoption.py:425` | constant: `True` → `False` | hole, test written | test_adoption_survivors.py::test_ac25_a_staged_file_another_clone_adopted_meanwhile_is_moved_with_git_mv |
| 283 | `registries/adoption.py:448` | drop-call: `errors.append(_error("E-ADOPT-MISSING", argument, "no row of` → `pass` | hole, test written | test_adoption_survivors.py::test_ac39_a_row_no_key_of_the_file_names_is_refused_missing |
| 191 | `registries/adoption.py:817` | drop-call: `errors.append(_error("E-ADOPT-NUMBER-TAKEN", path, "the numb` → `pass` | question | Q16 |
| 489 | `registries/adoption.py:893` | and-or: `row.number is not None and row.number != number` → `((row.number is not None) or (row.number` | undecided | survived the tests run on it; not judged |
| 168 | `registries/adoption.py:906` | negate: `row is not None and row.state == RETIRED and by is not None` → `(not (row is not None and row.state == R` | undecided | survived the tests run on it; not judged |
| 214 | `registries/adoption.py:928` | negate: `entry.state not in states` → `(not (entry.state not in states))` | undecided | survived the tests run on it; not judged |
| 306 | `registries/adoption.py:934` | and-or: `entry.state == OTHER_KIND and entry.key is None` → `((entry.state == OTHER_KIND) or (entry.k` | undecided | survived the tests run on it; not judged |
| 124 | `registries/allocator.py:1016` | constant: `1` → `2` | equivalent | 'Minted.attempts' is overwritten before it is returned, and nothing reads it |
| 240 | `registries/attributes.py:78` | constant: `1` → `2` | question | Q12 |
| 33 | `registries/attributes.py:91` | negate: `eol == "\r\n"` → `(not (eol == "\r\n"))` | hole, test written | test_attributes_survivors.py::test_ac316_a_removed_line_comes_back_with_no_carriage_return_in_a_file_of_lf_lines |
| 126 | `registries/converge.py:163` | and-or: `read == state.horizon or git.is_ancestor(read, state.horizon` → `((read == state.horizon) and (git.is_anc` | question | Q8 |
| 310 | `registries/converge.py:689` | drop-call: `declared.append((state.names.key, state.names.prefix, "globa` → `pass` | hole, test written | test_converge_survivors.py::test_ac282_the_global_registry_taking_a_withdrawn_registrys_prefix_is_refused_at_global_prefix |
| 287 | `registries/converge.py:935` | constant: `0` → `1` | hole, test written | test_converge_survivors.py::test_ac461_a_reinstall_names_the_witness_its_counter_of_one_comes_from |
| 127 | `registries/drafted.py:136` | drop-call: `out.append((line.line.number, Diagnostic( "E-MOVES-LINE", mo` → `pass` | question | Q2 |
| 150 | `registries/drafted.py:266` | and-or: `line.generation == now and line in reasons` → `((line.generation == now) or (line in re` | question | Q6 |
| 12 | `registries/drafted.py:379` | and-or: `reading.names is not None and head.registry == reading.names` → `((reading.names is not None) or (head.re` | hole, test written | test_entries_survivors.py::test_ac29_a_retirement_drafted_where_no_global_registry_is_declared_reads_as_retired |
| 81 | `registries/drafted.py:509` | and-or: `(bound := head.binding(name)) is not None and bound.number =` → `(((bound := head.binding(name)) is not N` | undecided | survived the tests run on it; not judged |
| 13 | `registries/drafts.py:71` | drop-call: `tree.prepare(state.registries.values())` → `pass` | equivalent, cost only | 'prepare' batches reads that are made lazily after it |
| 128 | `registries/drafts.py:108` | negate: `data is not None` → `(not (data is not None))` | hole, test written | test_drafts_survivors.py::test_ac477_the_provisional_id_of_a_row_keyed_by_its_text_resolves_and_its_citation_is_no_error |
| 220 | `registries/drafts.py:110` | drop-call: `out.append(Draft(registry.declared_form(provisional), regist` → `pass` | hole, test written | test_drafts_survivors.py::test_ac477_the_provisional_id_of_a_row_keyed_by_its_text_resolves_and_its_citation_is_no_error |
| 198 | `registries/entries.py:83` | and-or: `self.state == RETIRED and self.path is not None` → `((self.state == RETIRED) or (self.path i` | hole, test written | test_entries_survivors.py::test_ac29_a_retired_entry_whose_file_is_deleted_still_resolves_as_retired |
| 175 | `registries/entries.py:265` | and-or: `not pending or not judgement.unregistered` → `((not pending) and (not judgement.unregi` | equivalent, cost only | with nothing pending no number matches; only extra reads |
| 313 | `registries/entries.py:308` | and-or: `head is not None and number is not None` → `((head is not None) or (number is not No` | hole, test written | test_entries_survivors.py::test_ac30_an_unregistered_file_staged_with_a_storage_change_after_a_committed_relink_is_refused |
| 221 | `registries/entries.py:539` | and-or: `moved is not None and moved != registry.repo_path(row.locato` → `((moved is not None) or (moved != regist` | question | Q4 |
| 37 | `registries/entries.py:573` | and-or: `template[0] is None and row.state != RETIRED` → `((template[0] is None) or (row.state != ` | undecided | survived the tests run on it; not judged |
| 267 | `registries/entries.py:644` | and-or: `number is not None and registry.id_number(key) == number` → `((number is not None) or (registry.id_nu` | equivalent | a numbered row's key is its own id, and a text key gives None on both sides |
| 83 | `registries/entries.py:681` | and-or: `row.number is not None and row_draft(registry, row) is None` → `((row.number is not None) or (row_draft(` | undecided | survived the tests run on it; not judged |
| 152 | `registries/entries.py:1217` | and-or: `stated is None and alone` → `((stated is None) or (alone))` | question | Q5 |
| 15 | `registries/fetchlines.py:68` | and-or: `newline and key.startswith(_KEY_START) and key.endswith(_KEY` → `((newline) or (key.startswith(_KEY_START` | equivalent | differs only for a 'fetch' key with no value, on which git itself exits 128 |
| 177 | `registries/granted.py:20` | constant: `40` → `41` | equivalent | a deletion's mode is 000000, already excluded by 'startswith("100")' |
| 85 | `registries/granted.py:51` | constant: `0` → `1` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 108 | `registries/granted.py:59` | swap-args: `"utf-8", "surrogateescape"` → `"surrogateescape", "utf-8"` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 246 | `registries/granted.py:73` | negate: `registry.is_file` → `(not (registry.is_file))` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 39 | `registries/granted.py:78` | and-or: `blob is None or data.get(blob) is None` → `((blob is None) and (data.get(blob) is N` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 62 | `registries/granted.py:84` | swap-args: `row.locator, timestamp` → `timestamp, row.locator` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 131 | `registries/granted.py:91` | drop-call: `first.setdefault(locator, timestamp)` → `pass` | equivalent | 'stamped_days' is called only with the numbers a reset releases as unknown, whose locator is empty, so no day it computes per file is ever used |
| 17 | `registries/history.py:83` | drop-raise: `raise fail("E-GIT", blob, "a blob the move walk compares can` → `pass` | question | Q15 |
| 201 | `registries/history.py:169` | constant: `0` → `1` | hole, test written | test_history_survivors.py::test_ac127_a_removed_file_names_its_removing_commit_after_a_later_commit_of_its_directory |
| 248 | `registries/index.py:246` | drop-call: `self._requested.clear()` → `pass` | equivalent, cost only | a stale budget count makes a cache keep fewer records |
| 18 | `registries/index.py:541` | constant: `16` → `17` | equivalent, cost only | the size of a digest cache |
| 41 | `registries/index.py:564` | drop-call: `self._held.popitem(last=False)` → `pass` | never ends | the loop that evicts the oldest digest never ends |
| 295 | `registries/ledger.py:794` | drop-call: `written.add(stated)` → `pass` | undecided | the run passed its time limit under load with every finished test green; not run again |
| 226 | `registries/ledger.py:833` | constant: `2` → `3` | question | Q1 |
| 65 | `registries/ledger.py:1114` | constant: `1` → `2` | equivalent | the 'reset <k>' line holds one space, so a second split changes nothing |
| 88 | `registries/ledger.py:1191` | and-or: `prefix is None or counter is None or not counter[1].strip().` → `((prefix is None) and (counter is None o` | undecided | the run passed its time limit under load with every finished test green; not run again |
| 66 | `registries/moves.py:181` | constant: `0` → `1` | hole, test written | test_moves_survivors.py::test_ac277_a_retire_line_in_the_former_prefix_retires_its_entry_after_the_prefix_change |
| 366 | `registries/names.py:529` | and-or: `judgement.head is None or not state.registries` → `((judgement.head is None) and (not state` | equivalent | 'check' refuses an undecided ledger before 'name_errors', its one caller, runs; with a head and no registry both forms return no finding |
| 343 | `registries/names.py:767` | drop-call: `own.add(key)` → `pass` | hole, test written | test_names_survivors.py::test_ac257_the_first_ledger_never_binds_one_name_of_two_registries_twice |
| 251 | `registries/names.py:773` | constant: `1` → `2` | question | Q9 |
| 228 | `registries/names.py:775` | bound: `>` → `>=` | undecided | survived the tests run on it; not judged |
| 68 | `registries/trees.py:569` | drop-raise: `raise fail("E-CLI-USAGE", "--tree", "editor buffers overlay ` → `pass` | undecided | read, not proved: the refusal of a request that carries buffers with another tree, which no command appears to send |
| 91 | `registries/trees.py:580` | drop-raise: `raise fail("E-CLI-USAGE", "--tree", "the judged tree names n` → `pass` | undecided | survived the tests run on it; not judged |

## Appendix: killed by an existing test picked by hand

| Mutant | Line | Mutation | Verdict | Why, or the test |
|---|---|---|---|---|
| 370 | `recovery/clear.py:202` | negate: `self.state is not None and self.phase == TREE` → `(not (self.state is not None and self.ph` | killed by an existing test | test_clear_horizon.py::test_ac354_a_clone_left_with_only_its_views_is_cleared_under_its_folders_name |
| 2 | `recovery/clear.py:291` | drop-call: `changes.append((name, after))` → `pass` | killed by an existing test | test_clear.py::test_ac354_the_apply_is_confirmed_removes_what_tessera_installed_and_keeps_the_documents |
| 140 | `recovery/clear.py:464` | and-or: `state is not None and state.local_mode` → `((state is not None) or (state.local_mod` | killed by an existing test | a test of test_clear*.py; its name was not kept |
| 278 | `recovery/clear.py:501` | and-or: `self.phase == TREE and nothing and state is not None` → `((self.phase == TREE) or (nothing and st` | killed by an existing test | test_clear_horizon.py::test_ac354_nothing_to_clear_applies_with_no_confirmation |
| 73 | `recovery/purge.py:294` | drop-call: `moves.guard_shared(self.git, "tessr ledger purge", self.stat` → `pass` | killed by an existing test | test_drafted_validation.py::test_ac469_the_engine_s_writers_refuse_in_a_drafting_tree |
| 211 | `recovery/purge.py:317` | drop-call: `self.runtime.drop_high_water(request.registry)` → `pass` | killed by an existing test | test_purge.py::test_ac130_purge_keeps_a_floor_and_the_floor_binds_the_prefix |
| 167 | `recovery/restore.py:163` | and-or: `bound.successor or None` → `((bound.successor) and (None))` | killed by an existing test | test_restore_names.py::test_ac446_restoring_a_renamed_name_leaves_its_successor_active_and_rewrites_no_file |
| 147 | `registries/allocator.py:264` | and-or: `not self.several or not parts` → `((not self.several) and (not parts))` | killed by an existing test | test_allocator.py::test_contention_gives_up_when_the_retry_budget_is_spent |
| 193 | `registries/allocator.py:366` | and-or: `found is not None and mark is not None and found.counter > m` → `((found is not None) or (mark is not Non` | killed by an existing test | test_fetchlines.py::test_ac11_a_ledger_forced_back_is_read_at_the_mark_and_refused_at_the_next_mint |
| 354 | `registries/allocator.py:516` | drop-raise: `raise fail("E-CONFIG-SOURCE", ref, f"the remote {self.remote` → `pass` | killed by an existing test | a test of tests/config/test_config_remote_head.py; its name was not kept |
| 216 | `registries/allocator.py:691` | drop-call: `moves.guard_shared(self.git, ledger.ledger_ref(key), self.st` → `pass` | killed by an existing test | test_drafted_validation.py::test_ac469_in_local_mode_the_same_commands_are_refused_alike_and_move_no_ref |
| 149 | `registries/converge.py:62` | bound: `<=` → `<` | killed by an existing test | test_purge.py::test_ac130_convergence_adopts_no_number_at_or_below_the_floor |
| 333 | `registries/converge.py:185` | and-or: `floor is None or row.number > floor` → `((floor is None) and (row.number > floor` | killed by an existing test | test_purge.py::test_ac338_a_number_above_the_floor_its_history_removed_is_recorded_removed |
| 172 | `registries/converge.py:327` | drop-call: `held.setdefault(number, set()).add(path)` → `pass` | killed by an existing test | test_converge_horizon.py::test_ac338_the_read_reads_no_tree_behind_the_horizon |
| 357 | `registries/drafted.py:302` | bound: `<` → `<=` | killed by an existing test | test_drafted_conflicts.py::test_ac456_two_merged_lines_with_two_successors_are_each_a_moves_conflict_and_neither_is_read |
| 311 | `registries/drafted.py:480` | negate: `successor.number != bound.number or successor.state != ACTIV` → `(not (successor.number != bound.number o` | killed by an existing test | test_drafted_validation.py::test_ac469_the_drafted_rename_binds_nothing_and_another_clones_binding_is_a_conflict |
| 243 | `registries/drafts.py:32` | negate: `match is not None and match.group("prefix") in prefixes` → `(not (match is not None and match.group(` | killed by an existing test | test_drafted_all.py::test_ac455_a_drafted_adoption_in_conflict_is_never_read_as_the_other_entrys_and_its_id_cites_it |
| 59 | `registries/drafts.py:85` | drop-call: `found.extend(lined(state, tree, rows))` → `pass` | killed by an existing test | test_drafted_all.py::test_ac455_a_drafted_adoption_in_conflict_is_never_read_as_the_other_entrys_and_its_id_cites_it |
| 174 | `registries/drafts.py:99` | negate: `registry.is_file` → `(not (registry.is_file))` | killed by an existing test | test_drafted_all.py::test_ac455_a_drafted_adoption_in_conflict_is_never_read_as_the_other_entrys_and_its_id_cites_it |
| 266 | `registries/drafts.py:100` | and-or: `registry is None or provisional_of(registry.prefixes, provis` → `((registry is None) and (provisional_of(` | killed by an existing test | test_drafted_all.py::test_ac455_the_staged_tree_reads_each_as_made_in_one_notice_and_the_hook_adopts_nothing |
| 60 | `registries/entries.py:1188` | and-or: `code == "E-CITE-REMOVED" and not registry.is_temporary` → `((code == "E-CITE-REMOVED") or (not regi` | killed by an existing test | test_converge_removed.py::test_ac338_convergence_writes_the_projected_commit_and_the_removed_numbers_stay_taken |
| 130 | `registries/fetchlines.py:74` | negate: `is_tesseras(line.value)` → `(not (is_tesseras(line.value)))` | killed by an existing test | test_fetchlines.py::test_ac354_the_clear_removes_every_line_of_tesseras_and_lists_each |
| 84 | `registries/fetchlines.py:80` | and-or: `line.remote != remote or not names_view_of(line.value, remot` → `((line.remote != remote) and (not names_` | killed by an existing test | test_fetchlines.py::test_ac11_a_line_under_another_remote_keeps_every_mark_where_it_is |
| 180 | `registries/ledger.py:775` | constant: `1` → `2` | killed by an existing test | test_reset_global.py::test_ac448_a_name_both_histories_recorded_alike_keeps_its_generation |
| 111 | `registries/ledger.py:880` | and-or: `dates is None or sorted(number for number, _ in dates) != so` → `((dates is None) and (sorted(number for ` | killed by an existing test | test_ledger_unreadable.py::test_ac449_every_command_that_reads_the_ledger_refuses_it |
| 158 | `registries/moves.py:77` | constant: `3` → `4` | killed by an existing test | test_moves_union.py::test_ac278_an_empty_body_field_is_a_moves_line_finding |
| 388 | `registries/moves.py:176` | and-or: `line.kind == DRAFTING and line.fields is not None` → `((line.kind == DRAFTING) or (line.fields` | killed by an existing test | test_drafted.py::test_ac453_a_line_is_read_as_made_in_the_trees_that_hold_it_and_nowhere_else |
| 181 | `registries/moves.py:555` | constant: `2` → `3` | killed by an existing test | test_drafted.py::test_ac453_each_act_writes_one_line_names_its_generation_and_leaves_every_ref_unchanged |
| 297 | `registries/names.py:344` | and-or: `bound.state == ACTIVE and bound.restored_from` → `((bound.state == ACTIVE) or (bound.resto` | killed by an existing test | test_names_declaring.py::test_ac254_a_name_dropped_with_no_ledger_act_is_unbound |
| 113 | `registries/names.py:367` | and-or: `row.state == RETIRED or unrestored_entry(judgement, bindings` → `((row.state == RETIRED) and (unrestored_` | killed by an existing test | test_names_retire.py::test_ac256_retiring_a_global_entry_retires_every_active_name_in_one_signed_commit |
| 21 | `registries/names.py:889` | and-or: `active_only and binding.state != ACTIVE` → `((active_only) or (binding.state != ACTI` | killed by an existing test | test_names_registries.py::test_a_declaration_and_a_first_name_change_compose_and_adopt_binds_each_part_alone |
