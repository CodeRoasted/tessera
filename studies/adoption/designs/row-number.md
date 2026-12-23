# A table row that keeps the number it states

**Second version.** The first recorded the title of a row as its witness; the review showed five ways past it. **This one records
no title and reserves no number: a row follows the rule of `given-number`, and depends on it.** The Ledger grants the number once the row has landed.

**The promise is weakened in one window, as there**: between a landing and its recording, a row that leaves the Default
branch past the check frees its number. **And a row replaced in place stays the same Entry**, a conflict resolved for the second applicant
included: a notice says so, nothing refuses it. Section 4 lists every case.

Contract: `docs/adr/ADR-draft-4b6ca5-1.md` with 4 criteria (2, 4, 5, 6), and apart from it `docs/adr/ADR-draft-4b6ca5-10.md`, repairs for all rows,
with 4 (3, 7, 8, 9). What is broken on main today is in `row-number-defects.md`, with its commands. `row-number-answers.md` answers the review.

## 1. The need, and its honest count

| Project of need 7 | Rows | Served? |
|---|---|---|
| slips, `slip-0044.md` | 1,505, decimal, chosen by the applicant | Yes: **1,400** get an id. 102 have no name and are free places (its rules send an applicant there first), type 0 has no id (`RUL-199`, point 5), and the two rows 1019 wait for one to change. Not beside its 23 proposals (section 7) |
| riscv-isa, `marchid.md` | 55, decimal | Yes, all |
| asvs, 5.0/en | 345, as `6.2.1`, in 17 files | **No.** Several parts, several files, and each major release renumbers |
| multicodec, `table.csv` | 670, hexadecimal, in CSV | **No.** No served project needs hexadecimal |

The history of the two files (by script, first-parent commits): slips, 1,417 commits, 13 deletions of a number, three numbers given to another coin (1016,
1017, 1031), 149 names changed in place, 114 of them an empty name filled. riscv-isa, 62 commits, one number given again (7).

## 2. Three designs

**A. The row states its number, and the landing gives it.** Files as they are.
```toml
[registries.coin]
prefix = "COIN"
title = "Coin types"
numbers_from = "the pull request that asks for the coin type"
[registries.coin.storage]
kind = "file"
path = "slip-0044.md"
[registries.coin.rows]
on = "table"
column = "Coin type"
key = "number"
title_column = "Coin name"
```
The applicant, from a fork, adds `| 1505 | FOO | Foo |` and runs nothing. His check: `notice[given]: slip-0044.md:… states COIN-1505, which no row holds at
main …; it is granted once it lands`. The job of `given-number` records it after the merge.

**B. Whole ids in the cells** (`key = "id"`, today). slips rewrites 1,504 cells, and every program that reads the table breaks.

**C. The number is granted before the merge**, by `tessr mint --number` or `tessr adopt` (the first version). A granted number whose row has not landed
binds any row that states it elsewhere, so each grant needs a witness of its row, renewed at each retitle.

| | A | B | C |
|---|---|---|---|
| Opens | 1,400 and 55 rows, no edit | the same, all rewritten | the same, no edit |
| The outside author | nothing to run, green | needs a pusher | needs a pusher, red until then |
| New in the tool | one value, two checks at the merge base | nothing | an option, an insertion order, a witness, its renewal |
| Unprotected | from the landing to the job | D1 to D3 of the defects | before the landing, unless the witness is sound |

**The choice: A.** It is smaller by everything a reservation needs, and serves the 22 of slips' 31 last commits that come from outside. What it loses: nobody can hold
1505 before his merge. slips and riscv-isa do not promise that today.

## 3. The rules

1. A row states a number when its cell is decimal digits and its title is not empty. Zero is no number. A word, or a
   number on two rows, is refused for those rows alone.
2. No mint. A free number passes; a landed row is recorded; an unrecorded one may not be dropped. All as for
   documents.
3. **A branch may not add a held number.** It adds `n` when it states it and the merge base with the Default branch
   does not (for the tip itself, its first parent). Held: by the Ledger, active or retired, or by the tip. The same
   row, cell for cell, passes; so does a lost row put back as it was, which stays retired if its Entry is.
4. No union merge: git stops where two branches add a row at one place.
5. Every cell but the number may change. A changed title gives a notice.

Two pull requests on 1505: both green while neither has landed. One lands; at its next check the other is red, `E-ENTRY-TAKEN`, take another number.
Merged on its old green, git's conflict stops it, or, at another place of the file, the merged tree has two rows 1505, `E-FORM-ROWS`.

## 4. Every case left where one number can name two rows

| # | Case | Who sees it |
|---|---|---|
| 1 | In the window, a landed row leaves the Default branch: a forced push, a direct push, a declaration changed on an old green. Another lands | nobody |
| 2 | In the window, two rows land with one number, at two places, and the owner keeps the second | both red first |
| 3 | A row replaced in place; two rows that exchange names; a conflict resolved for the second applicant | `notice[row]` on the branch, and the diff |
| 4 | A row deleted, then its number stated again **past a red check** | red while that commit is the tip; never, when a push of several commits adds it before its last one |
| 5 | Numbers given twice before the Ledger, or behind a moved Horizon | nobody; the id names today's row |

Cases 1, 2 and 5 are those of `given-number`. Case 3 is wider than for files, since a row has no path beside its number. Case 4 is a row's alone: a second file has another path.

## 5. Should this record depend on the other?

**Yes, wholly.** Alone it would restate the key, the refused mint, the recording, the job, the fork and the citation of a number nobody holds. The dependence costs that record one sentence: "A File
registry cannot declare it" gains "unless its rows state their number (`rows.key = "number"`)", and its criterion 2 the same exception.
- **If the owner keeps `RUL-13` as it is**, rows take that record's fallback: red until a maintainer's `tessr adopt`, before the merge. The number then binds
  a second branch's row until the first lands: defect D1, open there too. So in that case I would not build the key.
- **If that record is refused**, so is this one. `ADR-draft-4b6ca5-10` stands alone.

## 6. Rulings and sentences to change

| Where | Old | New |
|---|---|---|
| `RUL-32` | "A row without a number is keyed by its heading slug, and duplicate keys are refused at adoption." | "A row without a number is keyed by its heading slug. Rows that share a key are withheld from adoption, each named, and hold back no other row." |
| `RUL-13` | as `given-number` writes it, with "a file whose name states a number" | the same, with "a file or a table row that states a number" |
| `RUL-199`, point 5, **optional** | "An id's number is at least 1." | "An id's number is at least 1, but in a Registry whose rows state their own number, where 0 is one." |

- **For the key**: `ADR-9` (a third key; the union line), `ADR-26.2.18` (converge removes a line), `UGD-9.1` (pending and unbound by the merge base, for this key), `UG-12.5`,
  `UGD-12.2`, `UGD-15` (S9, `counter_start`), `UGD-20`. `AC-64`, `AC-65` and `UGD-17.9.2` stand: the witness stays the row's bytes.
- **For the repairs**: `ADR-9` (section 2, refusals), `ADR-8.2` (what a changed form binds), `UGD-9.5`, `UGD-12.2`, `UGD-20`, `AC-66` (the duplicate-key file no longer refuses whole).

## 7. Left out

- `mint --number`, a place in the table's order, padded cells: the author writes the row.
- **One file as document and as table.** Run: `slip-0044.md` as rows beside the proposals is refused `E-CONFIG-SEMANTIC` (S3), even when they exclude it. slips must
  choose, unless S3 lets pass a file excluded by its exact path. A question for the owner.
- D1 to D3 of the defects, for registries that count. Several parts, hexadecimal, CSV.

## 8. What the prototype must prove, and where

1. slips, coins alone: 1,400 ids equal to their cells, 102 free places, two rows withheld, no byte changed, an answer within the engine's bound.
2. slips' last 31 commits, recorded after each landing: a green check for each of the 16 coins, or the reason. 1031 was given again on 2026-11-19: say what its two commits get.
3. riscv-isa at `635f911c`, then `a5a4b760`: 22, 20 and 21 keep their number. Two pull requests on 56.
4. The five cases of section 4, played: each as the table says, and no sixth.
5. The time of `check` on slips against today's, in a fresh clone (1.1 s for 1,503 rows, warm, on a loaded machine).

## 9. Doubts, and what is wrong if the choice is wrong

- **The merge base is as good as the last fetch.** A branch judged against an old Default branch is green; so is any check today.
- **Case 3 is one careless conflict.** If owners find a notice too weak, the way on is to refuse a changed title until an act confirms it: 35 acts in slips' whole history, fills aside.
- **Without the job**, every landing leaves the Default branch red until a `tessr sync`. For a check that slips already has in 132 lines, that may be too much; the Registry is then removed, and no byte had changed.
- The neighbour's second review has three open points, all in the window. Rows inherit their answers.
