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
main …; it is granted once it lands`. A maintainer's `tessr sync` records it after the merge.

**B. Whole ids in the cells** (`key = "id"`, today). slips rewrites 1,504 cells, and every program that reads the table breaks.

**C. The number is granted before the merge**, by `tessr mint --number` or `tessr adopt` (the first version). A granted number whose row has not landed
binds any row that states it elsewhere, so each grant needs a witness of its row, renewed at each retitle.

| | A | B | C |
|---|---|---|---|
| Opens | 1,400 and 55 rows, no edit | the same, all rewritten | the same, no edit |
| The outside author | nothing to run, green | needs a pusher | needs a pusher, red until then |
| New in the tool | one value, two checks at the merge base | nothing | an option, an insertion order, a witness, its renewal |
| Unprotected | from the landing to the `tessr sync` | D1 to D3 of the defects | before the landing, unless the witness is sound |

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
| 1 | In the window, a landing that `given-number` does not see (its record lists them: a forced push that dropped it, and the rest). Another lands | nobody |
| 2 | In the window, two rows land with one number, at two places, and the owner keeps the second | both red first |
| 3 | A row replaced in place; two rows that exchange names; a conflict resolved for the second applicant | `notice[row]` on the branch, and the diff |
| 4 | A row deleted, then its number stated again **past a red check** | red while that commit is the tip; never, when a push of several commits adds it before its last one |
| 5 | Numbers given twice before the Ledger, or behind a moved Horizon | nobody; the id names today's row |

Cases 1, 2 and 5 are those of `given-number`. Case 3 is wider than for files, since a row has no path beside its number. Case 4 is a row's alone: a second file has another path.

## 5. Should this record depend on the other?

**Yes, wholly.** Alone it would restate the key, the refused mint, the recording, the fork and the citation of a number nobody holds. The dependence costs that record one sentence: "A File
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
- **For the repairs**: `ADR-9` (section 2, refusals), `ADR-8.2` (what a changed form binds), `UGD-9.5`, `UGD-12.2` (a split number too), `UGD-20`, and the two below. The owner's change of `RUL-32` comes first.

**`AC-66`**, new text: "Each row-form refusal (a level-1 heading after the first row of a level-2 form, another Registry's id as a Row key, an empty key cell, two rows with one
key) exits 1 with `E-FORM-ROWS` at its `<path>:<line>:<col>` from `tessr check`. Adopting the file with the lower heading exits 1 and leaves the Ledger head unchanged. Adopting
each of the three others exits 0, grants every sound row, and names each row it withholds; the withheld row named alone exits 1 and leaves the Ledger head unchanged." Its four tests change with it.

**`ADR-3.2`**, "A file Registry's history is folded as keys":

| Old | New |
|---|---|
| "That is read from the `row-history` record, the fold of every key each version of the file held." | "For a Locator that is a text key, that is read from the `row-history` record, the fold of every key each version of the file held, each read under the form its commit declares. For an id, only the versions whose bytes hold its digits are read, newest first, and the answer is kept under the commit it was asked at; a later commit asks again from there." |
| "The fold reads no Ledger, so it starts at admission beside the fetch, in the pool." | the same, then: "It starts for a Registry whose Row keys are text alone." |
| Not chosen: "Stopping the fold once every absent key is found: a key never held still walks the whole history, and the record would hold a partial fold that differs with the question asked." | the same, then: "For ids the digits remove both reasons: a version without them is not parsed, and the record holds the answer to one number." |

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
- **There is no job**: every landing leaves the Default branch red until a maintainer's `tessr sync`. For a check that slips already has in 132 lines, that may be too much; the Registry is then removed, and no byte had changed.
- The neighbour's prototype was refused, on its window: section 10 says what a row inherits.

## 10. What of this rests on `given-number`

Its judge refused the prototype on 2026-12-24 and its designer is amending the contract. Until that is settled, criteria 2, 4, 5 and 6 are not to be built.

| Of the row's contract | Rests on | If it moves |
|---|---|---|
| The pair `numbers_from` and `key = "number"`; no `counter_start`; `E-MINT-GIVEN`; `notice[given]`, `E-ENTRY-UNRECORDED`, `E-ENTRY-TAKEN` | its key and its codes | names alone |
| When a row is unrecorded, and since when it is read | its read since the last recording. Its judge's cases 3, 4 and 5 (a key dropped before a first recording, a schema this build no longer reads, a forced push) would lose a row's number too (inferred) | case 1 of section 4 grows or shrinks with its list |
| The commit that declares the key and changes the rows as well | his cases 1 and 2. For a row: `"text"` to `"number"` with a row renumbered in the same commit | criterion 4 needs that case |
| Two rows landed with one number | its rule for a contested number. A row differs: `tessr adopt` cannot name one of two equal keys, so one cell changes first | criterion 4, last bullet |
| Who records | a maintainer's `tessr sync`; `adopt --landed` and its job left on 2026-12-23, here too | criterion 4 |
| The cost before a first recording | its read of every landing since the key was declared; each one parses the table | measure on slips |
| `RUL-13` | the same change, for a row | the key is not built |

**It does not rest on it**: what a row states and what is no number, the merge base that says who adds one, no union merge, `notice[row]`, the row put back, and the whole record of the repairs.

## 11. For who lands it

No code of the prototype is on the way to main. It was refused, and the contract has moved since: **criteria 3, 7, 8 and 9 hold clauses that no code meets and no test plays**, though their mark "Decided, not built" is gone from this
branch. Put it back until they are built.

**What the prototype does otherwise than the record now says**

| The record | The prototype (`8be589d9`) |
|---|---|
| A changed column under a text key is judged for every Entry | Green, and the id moves; the key and the column together, with words in the new cells, the same |
| Its own row deleted or retitled in the commit that changes the form is unbound | `pending`, green; `E-CITE-PENDING` says that the tree never held it |
| History is read under each commit's form | Read under the new form alone |
| Split digits are refused | Adopted, then their deletion is green where main is red |
| No `next:` offers the key of another active Entry | It prints `tessr relink` to the other Entry's row |
| A `relink` not recorded: the mint's `next:` is `tessr sync` | "Write it by hand", which moves the id |
| The withheld line names the Entry that has the key | It says to change all but one, and the older row may be the one changed |

**The planted faults that no test caught** (the judge's numbers), and the clause that now asks for the test

| | Fault | Clause |
|---|---|---|
| 10 | An answer "not held" hides the versions that came later: a deletion is green | 9, asked twice |
| 14 | An Entry whose row states no number binds to another row that states it | 7, a row that states no number |
| 5, 6 | On the Default branch the form is compared with itself; on a branch, with the tip | 7, which form is compared |
| 12 | Digits in a sentence make a number held | 9, the history of the file |
| 13 | `mint --plan` does not judge the key | 8, the plan |
| 1 | A row with no key is never named | 3, an empty key cell |
| 11 | The staged file is not read | none asked: light, the hook's own run shows it. One test: a row staged, then taken out of the index, is not pending |

**Also**: the red test of the ignore item lacks the line `schema = 1` in its file; the four tests of `AC-66`; the two tests that build a wheel need `pip`; `test_entries.py` and the whole suite were never run to their
end; the times of ids on slips (13.7 s, 1.0 s of processor) were not run again by the judge.
