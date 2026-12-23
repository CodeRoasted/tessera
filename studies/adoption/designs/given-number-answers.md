# `given-number`: what became of each point of the review

The design changed: the Ledger alone holds a number, and a landing is recorded by a job, `tessr adopt --landed`, or by
`tessr sync` (design 4). *Record* is `docs/adr/ADR-draft-a47165-1.md`; *C5* is the criterion AC-draft-a47165-5. Every point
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
