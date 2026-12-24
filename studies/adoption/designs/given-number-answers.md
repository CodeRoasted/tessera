# `given-number`: what became of each point of the review

The design changed: the Ledger alone holds a number, and a landing is recorded by a job, `tessr adopt --landed`, or by
`tessr sync` (design 4). *Record* is `docs/adr/ADR-draft-a47165-1.md`; *C5* is the criterion `AC-draft-a47165-5`. Every point
is accepted; none is refused.

| Point | What changed | Where |
|---|---|---|
| B1 | Table rows are out, and the key is refused on a File registry. For a file: once recorded, a deleted document keeps its number; before, its deletion is refused on a branch, and seen on the Default branch (N2) | Record 2.1 to 2.3, 4; C2, C5, C7, C17; design, first lines |
| B2 | The history chooses no holder. A row holds whatever the order shows (tried by hand with today's `adopt`). Unrecorded, two files are both red and neither is granted. The job names the pushed commit, so the first landing is granted in any order of the jobs | Record 2.2, 2.4; C6, C7, C15 |
| B3 | After the recording, the row stands through each change. Before, a change of path, template, `exclude`, key or the removal of the Registry is refused on a branch, and seen on the Default branch (N1) | Record 2.2, 2.3; C5, C7, C17 |
| B4 | The row records the path of the commit read, and the moves proven there. A tree binds the document where the Default branch's tip binds it, before the recorded path | Record 2.3, 2.4; C5, C15 |
| B5 | `E-ENTRY-TAKEN` lists the Citations of the id that the change adds, and its `next:` corrects them with the rename. Left in place after the rename, they pass: a stated limit, since such a line can also mean the first document | Record 2.3, 4; C6 |
| B6 | A foreign judgement reads the Ledger, as today, and is refused until the recording. ADR-33.2.4 does not change | Record 2.5; C11 |
| B7 | `--force`, and only once the wrong number is recorded | Record 2.3; C12 |
| B8 | Such a Registry gives no evidence of a lost Ledger. With none, the check judges by the one its creation would write, and the Default branch's own check asks for it. A fork's check answers the same | Record 2.5; C13 |
| R1 | The first lines give the window's length with the job and without it. Without it, the Default branch's check is red until `tessr sync`, and three cases stay unseen | Design, first lines; Record 2.4; C4 |
| R2 | `tessr sync` and `tessr adopt --landed` alone record, and both fetch the Default branch. A mint beside such a Registry is unchanged | Record 2.4, 5; C5, C14 |
| R3 | A row for a branch older than the landing: nothing is said, and a Citation is pending | Record 2.3; C16 |
| R4 | A number that its document left by an unchanged move, before any row, is not due. Left with an edit, it is recorded and spent | Record 2.4; C16 |
| R5 | No fetch runs for a number above the Ledger's highest. The notice names the commit of the Default branch it read | Record 2.3; C4 |
| R6 | Before the row, only the moves git proves are followed. An edited rename of an unrecorded document is refused, and a recorded one has `relink` as built | Record 2.3; C7, C8 |
| R7 | The `next:` has a second choice: the number is spent, ask for another | Record 2.3; C6, C8, C12 |
| R8 | A document under a Provisional id when the key lands is refused by the validation, with the rename | Record 2.5; C3 |
| R9 | Recorded, landed again under its own name: the same Entry, as built; retired meanwhile, see the second review's R1 | C5, C18 |
| R10 | The list is rewritten: RUL-13 and RUL-199.5 change, RUL-3 no longer does; records, criteria and guides are listed | Design, "Rulings and sentences to change" |
| R11 | 12 of 36. swift-evolution and mastg are out, and are told not to declare the key | Design, "The need"; Record 1 |
| R12 | Removed | Design |
| R13 | A frozen transcript and a frozen trace on the fixture. The two clones go to the judge | C14; design, the prototype's point 5 |
| M1 | Done: no rows. C11 now holds the Scope | Record 2.1; C2, C11 |
| M2 | One sentence: `tessr sync` records from the clone's own Default branch | Record 2.4 |
| M3 | The floor wins | Record 2.5 |
| M4 | Both bullets are gone | C9, C13 |

**Still open.** No host was tried: that a run's own token may push a ref under `refs/tessera/` is inferred. A repository with
`policy.draft = "all"` cannot use the job.

## The second review

| Point | What changed | Where |
|---|---|---|
| N1 | What is unrecorded is read from the first-parent commits since the last recording, each under its own configuration, never from the tip alone. A change of configuration merged on an old green leaves the number due, the Default branch red, and the number refused to another document. `--at` reads the same way | Record 2.2, 2.3, 2.4; C15, C17 |
| N2 | The same read: a direct push that deletes the file is red, at that commit and after it, until the number is recorded; the row is written though the file is gone. Its cost is one path-limited `git log` per stretch of configuration, cached. **Still not seen**: a forced push; a deletion hidden by a pull and push that changes the first-parent line; an unchanged move to another number | Record 2.2, 4; C17; design, first lines |
| N3 | The clause is gone | C12 |
| R1 | A notice names `tessr ledger restore`, after the landing, since it is refused before (tried: retire, sync, land again, restore, sync gives `bound`) | Record 2.3; C18 |
| R2 | The check runs whatever the recording answered | Record 2.4; design, the job |
| R3 | "Until the next job that succeeds", with a start by hand and by a schedule | Record 2.4; design, the job |
| R4 | On a branch, the `next:` begins with waiting for the Default branch, then says who may run `tessr sync`. In a tree that drafts, `sync` records nothing | Record 2.3, 2.4; C7 |
| R5 | RUL-209.5 is quoted in the design's first lines and in the record, with the answer and with what stands without the job. The owner decides | Design, first lines; Record 2.4, 3 |
| R6 | The branch removes the `exclude`, and the file is named under the new folder | C5 |
| R7 | A tree that merges both branches is refused at each file | C6 |

## What the tester could not test as written

The numbers are those of the last section of `given-number-tests.md`.

| Point | What the contract now says | What changes in a test |
|---|---|---|
| 2, 3 | C3 names neither the MCP door, which has no mint, nor a mint of two registries | nothing |
| 4 | The recorded path decides. A file back at the retired document's own path passes with the notice; at any other path it is `E-ENTRY-TAKEN`. As C18 was written, another document could land green at a retired number | **`test_ac_draft_a47165_18_another_document_at_a_retired_number_is_told_both_choices`**: it now expects `E-ENTRY-TAKEN` at `text/4033-other.md`, its `next:` naming `text/4033-x.md`, and the notice only for a file at `text/4033-x.md` |
| 5 | For the rows of record 2.3 alone, the branch's own configuration is read beside the Default branch's | nothing |
| 6 | The location is `rfcs`, the Registry's key | nothing; the location may be asserted |
| 7 | `tessr sync` records the rest, names the contested documents and exits 1; `--plan` exits 0 | nothing; the exit code may be asserted |
| 8 | C17 counts the difference, as the test does | nothing |
| 9 | A finding on a commit tree alone; the working tree and the staged tree get the notice, on `main` too | nothing; one can be added |
| 10 | Read for a Ledger that names an R, so also for a Registry that dropped the key | nothing |

## The owner's answer: no job for now

"Design the way with a maintainer's `tessr sync` after the merge, and write the job as an alternative with its risk"
(2026-12-23). `tessr adopt --landed` and `--at` leave the contract. What the tables above say of them, in B2, B3, B4, R1, R2, R3, N1, N2
and R5, now holds for `tessr sync` at the tip alone. Two documents that land with one number between two recordings are
always contested: a person chooses, and no order of runs decides.

*A* is `tests/registries/test_adoption_given.py`, *B* `test_adoption_given_races.py`, *C* `test_converge_given.py`. Names are given without
`test_ac_draft_a47165_`.

| Test | What becomes of it |
|---|---|
| A, `15_the_first_of_two_landings_gets_the_number_in_any_order_of_the_jobs` | dropped |
| A, `15_a_commit_main_does_not_contain_is_refused` | dropped, with `--at` |
| B, `15_the_first_landings_late_job_still_finds_it_under_a_pull` | dropped; B, `7_two_landings…[pulled-under]` keeps the case |
| A, `15_sync_records_the_rest_before_it_refuses_a_contested_number` | its plan is `tessr sync --plan` |
| A, `15_a_landing_is_read_under_its_own_configuration` | `tessr sync`, after the merge of `cfg`: one case, no `C1` |
| A, `15_a_document_deleted_a_minute_later_has_spent_its_number` | `tessr sync` |
| A, `15_it_records_no_ending_no_other_registry_and_writes_no_file` | `tessr sync`; the retirement is recorded, as today, and only the counting Registry's part and "no document changed" stay |
| A, `15_it_records_the_moves_git_proves`, `15_it_pushes_the_ledger_alone_and_quotes_a_refusal` | `tessr sync` |
| A, `15_a_tree_that_drafts_records_nothing`, `15_a_repository_whose_every_branch_drafts_has_no_such_job` | `tessr sync` alone: it prints the validation and moves no ref; no `E-DRAFT-SHARED` |
| A, `16_a_number_left_between_two_commits_of_one_push` | the case `job` is dropped |
| B, `5_two_recordings_that_meet_at_the_push_grant_the_number_once` | the pairs with `job` are dropped |
| C, `13_the_first_recording_creates_the_ledger` | the case `landed` is dropped |
| new, C15's first bullet | a day with no recording: three landings, what each branch gets, one `tessr sync` |
| new, C15's sixth bullet | `tessr sync` from another branch with edited files |

## The judgement

| Point | Decision | Where |
|---|---|---|
| Cases 1, 2, 7 | Rules: the commit that declares the key lands all it brings; nothing lands while the key is dropped | Record 2.2; C19 |
| Case 3 | The first R is written by the first `tessr sync` after the key landed, even with nothing to grant, and the Default branch is red until then. **Admitted** before that: a drop of the key hides a landing. Reading every configuration's history would cure it, at the cost of every Registry that counts | Record 2.2, 4; C17, C19; design, first lines |
| Cases 4, 5 | Rules: the first readable configuration after an unreadable one that has none before it; an R that the tip does not descend from is set aside | Record 2.2; C20 |
| Case 6 | Rule: the loser of the race is refused | Record 2.4; C7 |
| A document at a retired path | A finding on the Default branch, not a notice alone | Record 2.3; C18 |
| `mint with --provisional` | The `next:` names `tessr sync`. Exit 2 is kept, and C15 corrected | Record 2.4; C15 |
| The surviving faults | Each has a bullet | C7, C19, C20, C21 |

**Tests this asks for**: C19, C20 and C21, all new; in C7 the two people and `--changed`; in C15 the exit code and the `next:`; in
C17 a fourth stated limit; in C18 the red `main`, and a `main` that must be red before the restore, not green.
