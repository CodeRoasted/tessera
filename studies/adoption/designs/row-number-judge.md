Verdict: refused

One rule of the record is not kept, one green check is new, and one act that the record refuses passes. Three of the four criteria
are otherwise sound: the withheld rows, the one id for one key, and the search by digits held against all that I tried. Judged at
`8be589d9`, prototype build `757019cae389`, against main's build `3a7544fe983f`, 2026-12-23, load 25 to 40.
Scripts and logs: `S/trials/row-number/judge/`.

## What must change

**1. A changed column under `key = "text"` gives an id another row, with a green check.** The record: "A change of the Row form moves no id. This holds for a change of
`rows.key`, of `rows.column`, or of both." The prototype's report says the same of all three. `entries._reformed` returns at once
unless the key is `"id"`, and `_rekeyed` sees only the keys that are absent. A key that another row bears under the new column binds there.
- `form.py new L_text_columns`: rows `Alpha, Beta` and `Beta, Alpha`, `column` from the first to the second. `check --tree HEAD`: `✓ 0 findings`.
  `COIN-1` goes from the first row to the second.
- `form.py new N_text_to_id_other_column`: the key and the column both changed, the new cells being words: the same, green.
- `lm.py new`, one collision, in the words of slips (symbol `NANO`, another coin named `Nano`): `COIN-1` moves with no finding of its own, and
  the `next:` of `COIN-2` says `tessr relink COIN-2 docs/coins.md#zclassic`, the row that was `COIN-1`: the advice completes the exchange.
  In slips' table at `465d3434`, 18 pairs of rows have such a symbol and name (a script over the file).
- Main does the same in the three. So it is no regression, but it is the fault that this repair names, and criterion
  `AC-draft-4b6ca5-7` is titled "never gives an id another row" while its cases leave the text key out.
- *To do:* compare every Entry that a changed form binds, whatever its key, with the row that bore its key under the form of the merge base; a case
  in the criterion, and a red test. Or the record says that the text key is left out, and the report too.

**2. A deletion that main refuses is green.** An id whose digits are split by markup, `COIN-1**5**`, is adopted as `COIN-15` by both builds. The commit that deletes its row:
main `E-ENTRY-UNBOUND`, exit 1; prototype `✓ 0 findings`, `COIN-15 · pending` (`md2.py new`, `old`), the tree before it green on both. A rare cell, and it needs `COIN-1` to exist, else the cell is red as a citation. The report states the limit, and
not that it turns a red check green. The cause is in criterion `AC-draft-4b6ca5-9`, which forbids to parse such a version.
- *To do:* the criterion lets a version be parsed where its bytes could split a number (a digit beside markup or an entity), or the reader
  refuses such a cell as an id. If neither, the record states the limit in these words and the owner accepts it.

**3. A row deleted in the commit that changes the form passes.** The record: "Otherwise it is unbound, `E-ENTRY-UNBOUND`, and the change is refused." From
`"text"` to `"id"`, Alpha's row deleted, Beta's cell right: `✓ 0 findings`, `COIN-1 · pending` (`form2.py new D4`, `D5`). With a wrong cell
beside it, `E-CITE-PENDING` says of Alpha "a row this tree never held", which is false: its parent held it. The history is read under the new form alone.
Two retitled rows give the same: no word that `COIN-1` and `COIN-2` are lost, and `tessr adopt` gives them 3 and 4 (`D3`). Main does the same.
- *To do:* look for an absent text key in the history under the former form too.

## What held

| Attack | Space | Result |
|---|---|---|
| Three clones mint or adopt one row at once | 16 rounds, 4 mixes: three mints; one in a batch `--also`; one or two adoptions | one active Entry each time, never two |
| One clone, 4 worktrees or one tree, one title at once | 16 rounds | one Entry each time |
| A refused title beside 4 good ones in one engine | 8 rounds | it alone is refused |
| Two drafts of one key, both planned, both validated (a throwaway remote) | 1 | the second `E-DRAFT-FINDINGS`, nothing granted |
| `numbers_held` against the fold of every version: merges, reverts, a missing file, a former prefix, bold, links, entities, headings, answers kept and asked again | 145 histories, 5,287 numbers asked, 1,841 held | 0 differ. The same driver finds the planted fault 10 in 7 of 20 histories |
| A form change with a new path; a shallow clone | 2 and 1 | `E-CHECK-FORM`; `E-CHECK-SHALLOW` |
| A changed column under `"id"`, with a deletion | 1 | red |

- **Can the number of an id wrongly "pending" be granted again? No.** Its Ledger row stays active and the counter never goes down. What is lost is the red
  check of its deletion, and a citation then reads "pending".
- **Can a withheld row take a number later?** Yes, as intended: once told apart, each gets a new one. Under `"id"`, two rows typed `COIN-4` and
  ignored are red by `E-CITE-UNKNOWN` until another clone is granted 4; then the first is `COIN-4`, green (`wh.py Q1`). Main ends
  the same: it is the first break that the record leaves open.
- **A withheld pair hides which row holds the id.** With `COIN-2` at `zeno` and a second `zeno` written above it, the line says "change the key of all but one".
  Change the older one: the newcomer is `COIN-2`, `✓ 0 findings` (`Q3`). Main's words lead there too. The line should name `COIN-2`; a reserve.
- **One `next:` is unsound.** After `tessr relink COIN-2 …#ether-classic`, not yet recorded, a mint of `ether` is refused: "write it by hand … and it is `COIN-2`".
  Done, the check is red and `COIN-2` stands on the new row (`Q5`). Main grants a second id there, which is worse. A reserve.
- **A push of two commits whose first changes the column is never red on the Default branch** (`more.py CR`). The branch is red. The record's limit, "red
  while that commit is the tip", should say so.

## Planted faults: 14, one at a time, 6 caught

Caught: 2 (a withheld pair unregistered too), 3 (a lower heading refuses nothing), 4 (the number under the new column not compared), 7 (a changed key
binds by the number), 8 (the key judged on the first push alone), 9 (a retired row holds its key).
The 20 runs, the transcript and the red test of the ignore item were left out of these runs. **Survivors:**

| | Fault | Weight |
|---|---|---|
| 1 | A row with no key is adopted around and never named | the record says "the adoption names them" |
| 5 | On the Default branch, the commit's form is compared with itself | the record's rule for that branch has no test |
| 6 | The form is compared with the tip, not the merge base | the same |
| 10 | An answer "not held" kept for an older commit hides the newer versions: a deleted row reads "pending" | heavy: a green check. No test asks twice |
| 11 | The staged file is not read | light |
| 12 | The digits in a sentence make a number "held": a false red | medium |
| 13 | `mint --plan` does not judge the key | medium: a plan that the mint refuses |
| 14 | A changed form whose row states no number binds another row that states it | heavy: an id on another row |

## The red tests: they are what the builder says

- The four files of the criteria: 34 pass, 1 fails, the ignore item without `schema = 1`. With that line I had exit 0 for the pair and exit 1 with a second.
- `test_rows.py`: the four of AC-66 fail here, all five pass on main. Each expects a refusal of the whole file where criterion 3 adopts the sound rows. **Three of the four are not the
  duplicate key** but the empty cell and another Registry's id, which section 6 of the design does not list: AC-66 must change for them too.
- `test_no_criterion_marked_not_built_has_a_test`: criteria 2, 4, 5 and 6 alone, by its output.
- The wheel: `pip` is absent from the shared environment (`No module named pip`), and `tests/support/builds.py` calls it. I did not run the two tests.
- `test_criteria_coverage`, `test_adoption`, `test_ledger`, `test_entries_relink`, `test_rows` together: 149 pass, 5 fail, those above. No older test was changed by these commits;
  `tests/support/world.py` gained two allowed notices for the key, and nothing else.

## Trials, cost and words

- slips again: 1,503 adopted, `h1019` withheld at 1092 and 1093, one `E-FORM-ROWS`; the second mint refused. The first `check` of a clone that lacks a row: `E-ENGINE-LOST` after 101 s, as
  reported. The title of `AC-draft-4b6ca5-9`, "never … the length of its history", is false for a text key: its body or its title must say so.
- riscv-isa again: 55 adopted, `MARCHID-56` refused the second time; cells 22, 20 and 21 get 20, 21, 22, as reported.
- StyleCop, not named by the design, `DocumentationRules.md` by `Identifier`: 56 adopted, 0 findings, both builds; the column changed to `Name` is red in both.
- Who does not use it, govuk-aws, warm, five alternate runs: 246 ms of processor on main, 260 here, the same bytes. Within the noise.
- `RUL-32` says that duplicate keys are refused at adoption. The code and `UGD-9.5` already say the contrary: nothing lands before the owner changes the ruling.

## Not covered

The whole suite; `test_entries.py`; the two wheel tests; `tessr retire --restore` onto a taken key; a clone with a graft or a moved Horizon; slips' history with whole ids (13.7 s, 1.0 s) and this repository's own cost; Temporary registries; `ledger reset`.
