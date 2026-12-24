# ADR-draft-4b6ca5-1 — A table row may state its own number: the Ledger grants it that number once it lands, and a branch that takes a held number is refused

## 1. Context

Some tables are lists of numbers that an applicant chose: a pull request asks for coin type 1505 and adds its row.
ADR-9 has two keys for a table row. Under `key = "id"` the cell holds a whole id. Under `key = "text"` it is text, and
adoption numbers the rows in file order: in the published table of coin types, type 0 becomes `COIN-1` and type 60
`COIN-61`.

The record of given numbers, `ADR-draft-a47165-1`, decides the same question for documents: the author writes the
number he was given, no mint reserves one, the Ledger grants it once the document has landed, and a landed document
with no Ledger row is unrecorded. **This record depends on it.** It says only what a row changes.

## 2. Decision

- **`rows.key = "number"`**, on a File registry of table rows that declares `numbers_from`. Each of the two keys
  requires the other there, and `title_column` is required. No other File registry may declare `numbers_from`.
- **What a row states.** Its key cell, reduced to plain text, is its number in decimal digits, leading zeros aside.
  Its Row key is its id and its Locator `#COIN-60`, as under `key = "id"`. The Citation is the id; a bare number in
  prose cites nothing.
  - **A row whose title cell is empty is a free place**: no candidate and no finding. Filling it is adding a row.
  - **A row that states 0** is no candidate and no finding (RUL-199), and an adoption names it once.
  - **A cell that is not decimal digits** is refused `E-FORM-ROWS`, for its row alone.
  - **Two rows with one number** are refused `E-FORM-ROWS`, and neither is granted it. Every other row is.
- **The grant, the mint and the window are those of the given numbers.** `tessr mint` is refused `E-MINT-GIVEN`. A row
  at a free number passes with `notice[given]`. A landed row is recorded by a maintainer's `tessr sync`. What is
  unrecorded is read as there: since the last recording, each commit under its own form. While it is unrecorded, a
  branch that drops it is refused `E-ENTRY-UNRECORDED`.
- **A branch may not add a number that is held.** A tree adds the number `n` when one of its rows states it, with a
  title, and none does at the tree's merge base with the Default branch, or at the first parent for the Default
  branch's own commit. It is refused `E-ENTRY-TAKEN` when the Ledger holds `n`, active or retired, or when a landed
  row that states it is unrecorded, at the tip or gone from it. Two rows are the Entry's own and pass:
  - **The same row**: equal to the tip's, cell for cell. For the tip itself, its bytes are the blob witness that the
    Ledger recorded.
  - **The row put back**: the Default branch lost the Entry's row, and this one equals, cell for cell, the row that
    the removing commit took away. A retired Entry stays retired: its row lands as its Tombstone, and `tessr ledger
    restore` then makes it active (ADR-34.2.3).
- **Absence.** An active Entry whose row the tree lacks is pending when the Default branch's tip states its number and
  the merge base does not: the branch is older than the row. In any other tree it is unbound. A number is granted
  after its row has landed, so the tip that lacks one has lost it. Only the row put back asks for an earlier version
  of the file.
- **No union merge** for such a file: `tessr setup converge` writes no line for it and removes the one a former key
  left.
- **A row may be edited and moved.** A branch that changes the title of a held number passes with `notice[row]`, which
  shows the title at the merge base and the new one. The Ledger records no title, and the row's blob witness stays its
  bytes (ADR-9).
- **A row that goes is retired**, as any Entry. An emptied title is a row that went.

## 3. Why

- **The number is already an identity.** People cite coin type 60 and wallets derive keys from it. A second number for
  the row is an id nobody can use.
- **With no reservation, no witness is needed.** A number granted before its row lands binds whatever row states it on
  another branch, so a proof of the right row would have to be recorded, compared, and renewed at each change of the
  title. When the grant follows the landing, no row waits for its number.
- **The merge base says who adds a number**, exactly and from commits alone. A branch made before a deletion is not
  refused for holding the row, and a branch that adds a landed number is.
- **A conflict is the earliest word git can say.** Under union the same fact is a finding after the merge.
- **An empty row names nothing.** Granted a number, it would hide that two applicants fill the same place.

## 4. Consequences

- **Every way one number can still name two rows:**
  1. **Before the recording**, a landing that the record of given numbers does not see, as one that a forced push
     dropped, and another row lands with its number. That record holds the list.
  2. **Before the recording**, two rows land with one number, at two places of the file, and the owner keeps the
     second.
  3. **A row replaced in place**: a commit that writes another title beside the number, two rows that exchange titles,
     or a conflict resolved for the second applicant's row. A `notice[row]` says so on the branch, and nothing refuses
     it.
  4. **A number of a deleted row, stated again past a red check.** The check is red while that commit is the tip, and
     no longer; a push of several commits shows it only when the last one adds the row.
  5. **The history before the Ledger**, and behind a moved Horizon, is not read: a number that two rows held names the
     row of the day.
- **Two branches that add different numbers at one place conflict**, as they do without Tessera.
- **A long-lived branch that took a landed row by hand** is refused once the Default branch edits that row, until it
  merges it.
- **A number of several parts, or hexadecimal, is not served**, and zero has no id.

## 5. Alternatives rejected

- **A number reserved by `tessr mint --number`, its row's title recorded as the witness.** The landing disarms it, a
  retitled row needs an act no command has, and a Ledger already written holds other witnesses.
- **The title compared with the Default branch's, a difference refused.** Every correction of a name would need an
  act, to stop a replacement that the diff already shows.
- **Whole ids in the cells**, with `key = "id"`. It rewrites every row of a table that other programs read.
- **The file as the only authority, with no Ledger.** RUL-3 rules it out, and a deleted number could be taken again.
- **Reading the history for every number that may have come back.** Each fresh clone would parse every version of the
  file, for a row already refused on its branch and at its landing.

## 6. Acceptance criteria

- AC-draft-4b6ca5-2 — A table row that states its number is recorded at that number, and zero, a word, an empty title and a repeat are not
- AC-draft-4b6ca5-4 — A pull request that adds a row at a free number passes with no Tessera command run, and the landed row is recorded for good
- AC-draft-4b6ca5-5 — Of two pull requests that take one number for two rows, the second is refused once the first has landed, and git stops their merge
- AC-draft-4b6ca5-6 — A stated row may be edited and moved, a deleted one is retired, and no later branch takes its number
