# Answers to the review of `row-number`

**The witness is dropped, and with it the grant before the landing.** No title is recorded, no number reserved: a row follows `given-number`. What
replaces the title is the merge base: who *adds* a number that is held. The record is split: the key alone (`ADR-draft-4b6ca5-1`), and the repairs of all rows (`ADR-draft-4b6ca5-10`).

## What blocked

| # | Answer |
|---|---|
| B1 the landing disarms the rule | **Accepted, gone.** The rule starts at the landing: a branch that adds 1505 is refused once the tip states it, after a `git fetch` alone (criterion 5). The conflict resolved for Delta passes, with `notice[row]`: stated as a limit in the design's first lines, and in the criterion. Refusing it only at the merge commit would be undone by a rebase or a squash |
| B2 which keys | **Accepted.** The new record names `key = "number"` alone. `"id"` and heading rows stay broken: run again, D1 to D3 of `row-number-defects.md`, not repaired here, with the reason |
| B3 the relink of a retitled row | **Gone.** A row that has not landed holds nothing, so its author retitles it freely. No `relink` anywhere in the record |
| B4 a witness that is no title | **Gone.** The witness stays the row's bytes. From `"id"` to `"number"` the locator is the same and every row stays bound; a change of `title_column` changes only which rows are free places |
| B5 branches made before a deletion | **Accepted.** They do not add the number, since their merge base states it: green (criterion 6). A branch that adds it after the deletion is refused |
| B6 the empty rows | **Accepted.** A row with an empty title is a free place, no candidate. Filling it adds a row, so two applicants on one place are judged as on 1505. The count is 1,400, not 1,502; I found the same 102. An emptied title is a row that went: 760 and 932 were emptied before any Ledger, so they are free |

## Section 3, the cases

- **Two rows exchange titles**: green, with two notices. It is refusable exactly, as the review says; left out because it never happened in 1,417 commits and the diff shows it. Listed.
- **A merge keeps both rows**: `E-FORM-ROWS`. **Two rows with one title**: no rule compares titles across rows any more.

## To repair

| # | Answer |
|---|---|
| R1 | The first lines name the window and the replacement in place; section 4 lists five cases |
| R2 | The `next:` is to write another number in the cell. No mint, no second row |
| R3 | Gone: nothing writes a stated row |
| R4 | Rewritten: `UGD-9.1` is listed; `UGD-17.9.2`, `UGD-17.8` and `ADR-5.2` on relinks now stand |
| R5 | A held number is refused whether its Ledger row is active or retired, so a drafted retirement not yet recorded changes nothing (criterion 6) |
| R6 | My code was wrong. Run: today's validation already answers `E-DRAFT-CONFLICT`, with a way out, to delete the drafted line. Criterion 8 keeps it and walks it |
| R7 | Gone: no title witness for a reset to keep |

## Remarks

- `RUL-78`: cited in the second record. The repairs apart: done. `E-ENTRY-SHARED` and the human: said in its consequences. `mint --number`: dropped, so both pieces now say the same.

## The coordinator's questions

- **Can a row follow the same rule?** Yes, with one difference: a file has a path beside its number and a row has none. The merge base stands for the path.
- **What remains undetected?** Section 4 of the design. Beyond the neighbour's own cases: a row replaced in place is wider, and a number of a deleted row restated past a red check goes quiet at the next commit.
- **Should the record depend on that one?** Yes, wholly: section 5 of the design.

## Answers to the tester (`row-number-tests.md`)

| # | Settled as | What changes in a test |
|---|---|---|
| 1 the restore | A lost row put back as it was passes even when its Entry is retired, and lands as its Tombstone; the restore follows, as for a file. `ADR-34.2.3` stands | `test_a_retired_number_is_taken_by_no_later_branch`: the branch `ether` passes, before and after the recording, and `COIN-60` stays retired. Its docstring, and the planted fault "a retired number passes when the row is as it was", go. New: Ether with another Symbol is refused `E-ENTRY-TAKEN`; the row landed, then restored, is active |
| 2 `rows.column` | A changed column is judged as a changed key: the row that bore the id must be the row that bears it. The former form is read at the merge base | `test_a_change_of_the_column_alone_gives_no_id_the_other_row_in_silence` asks for `E-ENTRY-UNBOUND` at both ids. New: two columns that agree pass; a header renamed in the file and the declaration passes; the exchange under `"number"` (in the key's file) |
| 3 the code | `E-DRAFT-FINDINGS`, then `E-DRAFT-CONFLICT` by `tessr check` after a fetch | none: the test takes that road |
| 4 the judged file | Set aside in the criterion | none |
| 5 `1506` | The citations are corrected with the cell | none |
| 6 the older branch | The row is `1505` | none |
| 7 the wordings | Row 0: its line and `an id's number is at least 1`. The pair: `withheld`, `1019`, both lines. The first `next:` begins with `keep` | may be tightened: `withheld` for the pair at `init`, `keep` as the first word |

The mark "Decided, not built" of a criterion leaves with the change that builds it: the builder's, not mine.

## Answers to the judge (`row-number-judge.md`) and to the builder

On paper alone, 2026-12-24: nothing of it was run.

| Point | Settled as | Where |
|---|---|---|
| 1 a changed column under a text key | Every active Entry is compared, whatever its key: its own row, by the form of the merge base, must be the row that binds it. A text table whose keys change with its column is refused, with no `relink` offered | Record 2; criterion 7 |
| 2 split digits | The cell is refused, `E-FORM-ROWS`, so the search by digits is exact and criterion 9 stands. Reading the versions where a digit stands beside markup was the other way; it would read nearly all of them | Record 2, 3; criterion 9 |
| 3 a row gone in the commit that changes the form | Not bound, and the history is read under the form each commit declares: unbound, never pending | Record 2; criterion 7 |
| Criterion 9 and text keys | The title and the body say ids alone; the first missing text key reads every version once | Record 2, 4; criterion 9, retitled |
| `ADR-3.2`, `AC-66` | The old and the new text | Design, 6 |
| The reserves: the withheld line, the `next:` after a relink, the push of two commits | A clause each; the third is a stated limit | Record 2, 4; criteria 3 and 8 |
| "No act" counts up to a number | The creation, an adoption, a mint and a check. The three places that count to a floor are named | Record 2, 4 |
| The surviving faults | A clause for each but the staged file, which asks for a test | Design, 11 |

**The tests that change**: those of criterion 4 that run `adopt --landed` run `tessr sync`, and its case `adopt-landed` goes. New ones: every clause named in section 11 of the design.
