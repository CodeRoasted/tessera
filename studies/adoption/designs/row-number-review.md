# Review of `row-number`, against what the repository holds

Read: the design, its draft record and its eight criteria, whole, against `ADR-9`, `ADR-2.2`, `ADR-5.2`, `RUL-3`, `RUL-13`,
`RUL-32`, `RUL-78`, `RUL-199`, `RUL-209`, `UGD-9`, `UGD-12`, `UGD-17`, `UGD-20`, `AC-64` to `AC-67`, and `rows.py`, `moves.py`,
`adoption.py`. **V** is run, on build `3a7544fe983f` with local bare remotes, or read at the place named. **I** is
inferred from the contract's text: nothing of it is built, so no rule of it could be run.

**Verdict.** The three breaks are real. The key `"number"` is sound. The rule of the recorded title is not ready: it
stops the second author only until the first one's row lands, and it leaves five cases to the builder. Six points block.

## 1. The three breaks, run again from nothing (V)

| Fact | Holds? | What I saw |
|---|---|---|
| 1 | Yes | A minted `COIN-3` "Gamma" on a branch. B wrote `COIN-3` "Delta" by hand: `nothing to adopt`, hook passed, pushed to `main`, `✓ 0 findings`, `brief` says `COIN-3 "Delta" … bound`. A's merge is refused, `E-FORM-ROWS` |
| 2 | Yes, and further | After the retirement and the deletion, "Zeta" at `COIN-2` passes hook and check. `brief` says `no file in this tree · retired`, but `tessr status coin` prints `COIN-2 "Zeta" · retired · docs/coins.md:6`: one command does name the new row |
| 3 | Yes | `COIN-1` was the row Alpha; after `"text"` became `"id"` it is Beta, `other-kind`, `✓ 0 findings`. `tessr sync` then records it for good |

**Two more that the design does not have:**

- **1b, the other order.** B's branch holds Delta, A's Gamma lands first. B's `check` is green before the merge. The merge
  conflicts (union line overridden, as the contract wants); B keeps his own line; the hook passes, the push passes,
  `✓ 0 findings` in both clones. A landed number has gone to another coin.
- **1c, heading rows.** The same as fact 1 under `on = "heading"`: `## COIN-2 — Delta`, by hand, takes a number minted for
  Gamma, `✓ 0 findings`. This repository's rulings and criteria are such rows.

## 2. What blocks

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| B1 | "… or when the Default branch's first-parent history held the number with that title." | **The landing disarms the rule (I).** Once Gamma has landed, the history holds `1505` with its title, so every row 1505 binds in every tree. B's branch, red the day before, turns green after a `git fetch`, still unmerged; then break 1b follows, one careless conflict away. `AC-draft-4b6ca5-5` tests the branch before the landing and the merge, never this. `UGD-9.1` reads "the tree's history" for a pending Entry, not the Default branch's | Read the landing in the history of the Judged tree: B's row stays unregistered until B holds A's commit. For the merge, say what is judged when one parent holds the number under the landed row and the result keeps the other parent's row. A criterion for each: after `git fetch` alone, and after a conflict resolved for Delta |
| B2 | "The choice … closes three places where today's build breaks it for rows"; "facts 1, 2 and 3 run again, each now refused" | Facts 1 and 2 were run under `key = "id"`. The record's bullets name no key, the fixtures of `AC-draft-4b6ca5-5` and `-6` are `"number"` alone, and `AC-draft-4b6ca5-9` wants `"id"` unchanged. Under `"id"`, and for heading rows (1c), the breaks may stay. If instead the rule covers `"id"`, every Ledger written so far holds the blob of the row's bytes (`UGD-17.9.2`), which equals no title | Name the keys and the row kinds of each bullet. Either the first lines say that `"id"` and heading rows stay broken, or the rule covers them, with what an older witness means |
| B3 | "An author who retitles the row before it lands says so with `tessr relink`." | The act is refused or inert by what is ruled. `ADR-5.2`: an Entry is relinked "while its recorded locator is absent", and a line whose Entry is bound at its recorded locator "is `E-MOVES-LINE` and inert". `moves.py`, `relinks`, leaves out "a line naming the entry's recorded locator". Here the target **is** the recorded locator. The line holds no title, so it would bind any row 1505. Nothing says that `sync` records the new title: if it does not, then once the line is deleted the history never held "that title", and the landed row turns red | Define the line: does it carry the title, when is it inert, what `sync` writes. List `ADR-5.2`, `UG-9.2`, `UGD-9.1` as changed. A criterion: retitle, relink, squash, land, sync, check, in a second clone |
| B4 | "The Ledger records the title of the row … as the row's blob witness" | The witness is undecided wherever a Ledger already exists. From `"id"` to `"number"` the locator does not change, so `sync` records nothing and the witness stays a row's bytes: no title equals it, every row is unregistered (I). A change of `title_column` alone passes today (V: `Name` to `Sym`, commit accepted, every title changed), and would give each row another title than its witness, in a history read under the old form | Say which title a history version is read with, what a witness that is no title means, and when it is rewritten. Add both changes to `AC-draft-4b6ca5-7` |
| B5 | "Once the Default branch has lost the row of a retired Entry, a row that states the number is unregistered, whatever its title." | It refuses branches that did nothing. A branch forked before the deletion still holds the row; green today (V). When the deletion lands, every open branch turns red until it merges `main` (I). `RUL-209`, point 1, was made because a refusal "reached every branch at once" | Judge it on the Judged tree's own history: only a row added after the deletion. A criterion with a branch forked before it |
| B6 | "Two pull requests that both take 1505" as the race to stop; "149 changes of a coin's name in place" | **slips' rule sends an applicant to an empty row**: "If the coin type already appears in the table with an empty symbol and an empty coin name, then the pull request fills in that row instead." V, by script to `465d3434`: 114 of the 149 changes fill an empty name, and 102 of 1,505 rows are empty today. Each would be adopted as an Entry with an empty title (V: `"id"` adopts one). For them `mint --number` is refused `E-ADOPT-NUMBER-TAKEN`, the fill reads as an edit, and two applicants on one empty row are both green until git's conflict. 760 and 932 were named, then emptied, and wait for another coin | Decide whether a row with an empty title is a candidate. Withholding it until it has a title keeps the number free, and the first fill is then a grant like any other. Correct the count of 1,502 and the replay's expected result |

B1, B3, B4 and B5 have one cause: the rule compares a title with a history that is not the tree's, through a witness
that no line of the contract follows over time. The design's own doubt 1 (a retitled row needs the history) is the same place.

## 3. The recorded title, case by case

| Case | Before the landing | After it |
|---|---|---|
| Retitle, or a typo corrected | Refused; B3 is the only way out, and must be done by someone who runs `tessr` | Bound, no act. Sound |
| A change of emphasis or code span only | Bound: plain text is compared. Sound | Bound |
| Two rows change places | Bound, sound | Bound, sound |
| **Two rows exchange titles** | Both refused, and each finding says "granted to another row; take another number", which is wrong for both | **Both bound, green** (V today under `"id"`). "Nothing in the file tells it from a renaming" is false here: each title is, exactly, the one recorded for the other number, so no similarity is needed (`RUL-13`). slips never did it in 1,417 commits, so a refusal would have cost nothing there |
| A merge keeps both rows | `E-FORM-ROWS`. Sound | `E-FORM-ROWS`; but when Gamma was retitled after landing, neither title is the recorded one and both bind by history: `brief` has no rule to choose |
| A merge keeps one row | The other's row: refused | **Green, whichever was kept**: B1 |
| Two rows with one title | Bind alike. 12 names stand on more than one row in slips, `*reserved*` on 11, the empty one on 102 | the same |

## 4. To repair

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| R1 | First lines: "The choice weakens it nowhere" | The exchange of titles above, 1b, and B2 are open cases of the promise. The first lines name one | Name them there, or refuse them |
| R2 | The first `next:` of the refused row: `tessr mint coins "Delta" --number <n>` | Followed as written, it leads to a refusal: B's row 1505 is still in the file, and a second Delta is added | "write a free number in the cell, then `tessr adopt <file>`" |
| R3 | `AC-draft-4b6ca5-4`: "exactly the line `\| 45 \| \| Vault \|`" | `table_row_bytes` joins empty cells as `\|  \|`, two spaces, and `AC-64` fixes that form | Write two spaces, on one unbroken line |
| R4 | The list of sentences that change (section 6 of the design) | It misses `UGD-17.9.2` ("the content is the row's bytes"), `UGD-17.8` ("returns the counter plus 1"; "`tessr mint` never returns it"), `ADR-9` ("the blob witness is the row's bytes", and its reason in section 3), `ADR-5.2` on relinks, `UGD-9.1` (bound "whatever its content"), and `AC-64` or `AC-66` beside the new forms | Add them |
| R5 | `AC-draft-4b6ca5-6`: "a new row `60` … is refused" after a deletion | A drafted retirement lands with the deletion and is recorded later (`RUL-209`, point 2). Between the two, the Ledger says active: no line says whether a new row 60 is refused | A line for that window |
| R6 | `AC-draft-4b6ca5-8`: "Both clones drafting, the second validation is refused `E-MINT-EXISTS`" | It gives no `next:`. The second author's file and Moves file still hold his draft | Say the way out, and walk it |
| R7 | `UG-18` and `UGD-18`: what a reset keeps | A reset rebuilds rows from histories. Whether the title witness survives it is not said | One sentence and one criterion |

## 5. Remarks

- `RUL-78` calls a change of the Row form "loud, not silent". Fact 3 shows that it is silent. The ruling supports
  `AC-draft-4b6ca5-7`; the design could cite it.
- `E-ENTRY-SHARED` prints `tessr retire`, which `AGENTS.md` keeps for the human. True of other refusals today.
- Repairs for all rows (withheld repeats, one key for one id, the skipped loop) do not need the new key. As a contract of
  their own they could be accepted while the title rule is worked out again.
- `mint --number` agrees with `given-number`, which leaves it out and sends table rows here.

## 6. Checked and found sound

- The two files, by my own script (V): 1,505 rows, 98 above 100,000, ascending, one repeat; 1,417 commits, 13 deletions, 10
  numbers still free, 1016, 1017 and 1031 given again, 149 name changes; `check_slip44.py` 132 lines; "MUST remain
  sorted". riscv-isa: 55 rows, 62 first-parent commits, 22 at `635f911c`, then 20 and 21 at `a5a4b760`.
- The trial's report carries the 22 outside commits of 31 and the 16 coins (read, not counted again).
- A shallow clone is no open case: `check` exits 2, `E-CHECK-SHALLOW`, before it judges (`UGD-7.2.11.1`).
- `tessr ledger restore COIN-2 --plan` answers for a retired row, so that way back exists (V, plan only).
- `RUL-32` and `RUL-199` are quoted exactly, and the design stands without the second change.
- Decimal only, no new question at `init`, no required key for others, no byte of the file changed: rules 3 and 4 are met.
- Not run again: the times and `E-ENGINE-LOST` of facts 4 and 5, and facts 6 to 9.
