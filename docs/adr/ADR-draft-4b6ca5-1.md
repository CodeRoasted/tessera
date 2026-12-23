# ADR-draft-4b6ca5-1 — A row that states its own number keeps it, takes no other, and a repeated row holds back no other row

## 1. Context

Some tables are lists of numbers that somebody else chose: an applicant asks for coin type 1505 and adds its row, a
maintainer gives an architecture id. ADR-9 has two keys for a table row. Under `key = "id"` the cell holds a whole id,
as `COIN-60`. Under `key = "text"` the cell is text, and adoption numbers the rows in file order. A cell that reads
`60` is text to both, so the row gets another number than its own: in the published table of coin types, type 0
becomes `COIN-1` and type 60 becomes `COIN-61`.

Four more facts of table rows stand in the way:

- **A row bound by its key alone is anybody's.** The key of a numbered row is its number. A number granted to a row on
  one branch binds any row that states it on another, and the check is green.
- **A repeated key refuses the adoption of the whole file.** One pair holds back every other row.
- **Union merge keeps both rows of two branches that took one number**, where git alone would stop on a conflict.
- **One text key minted in two clones gives one row two ids**, with a green check.

## 2. Decision

- **A third key, `rows.key = "number"`.** The key cell of a table row, reduced to plain text, is the row's number, in
  decimal digits. The row is a numbered row, its Row key is its id, and its Locator is the one `key = "id"` gives,
  `#COIN-60`. Its `title_column` is required. Leading zeros are not part of the number. The Citation is the id,
  `COIN-60`; a bare number in prose cites nothing.
  - **A row that states 0** holds no number (RUL-199). It is no candidate and no finding, and an adoption names it
    once.
  - **A cell that is not decimal digits** is refused `E-FORM-ROWS`, for its row alone. Hexadecimal and numbers of
    several parts are such cells.
- **Adoption takes the number the row states**, never the next one, whatever the order of the rows.
- **`tessr mint` asks for the number.** `tessr mint <registry> "<title>" --number <n>` is granted `<n>` when no Ledger
  row holds it, and then writes the row. The grant is an adoption's: a number below the counter is granted, and the
  counter moves only up. Without `--number` the command is refused `E-MINT-NUMBER`, since the next number is the
  author's to choose. The row goes before the first row that states a greater number when the table's numbers ascend,
  else after the last row.
- **A granted number waits for its own row.** The Ledger records the title of the row a number is granted to, as the
  row's blob witness: the blob of its title cell's plain text. A row that states the number is that Entry's when its
  title is the recorded one, compared exactly, or when the Default branch's first-parent history held the number with
  that title. Any other row is unregistered, its number taken. An author who retitles the row before it lands says so
  with `tessr relink`. After the landing every cell but the number may change, with no act.
- **A retired number names no other row.** Once the Default branch has lost the row of a retired Entry, a row that
  states the number is unregistered, whatever its title. `tessr ledger restore` is the way back.
- **A key repeated in a table withholds its rows, and no other.** This holds for every table row and for unnumbered
  heading rows. The adoption names the withheld rows and exits 0; a repeated row named alone is refused
  `E-ADOPT-DUPLICATE`. `check` keeps its one finding, `E-FORM-ROWS`, which an ignore item with its count and reason
  accepts. A row with an empty key cell, or with another Registry's id, is withheld alone too. Under `key = "id"` a
  repeated id still refuses the Ledger's creation: Tessera writes those ids, so a repeat there is damage.
- **No union merge under `key = "number"`.** `tessr setup converge` writes no `merge=union` line for the file and
  removes the one a former key left. Git then stops on a conflict where two branches add a row at one place, as it
  does without Tessera.
- **A change of `rows.key` moves no id.** Each active Entry stays bound only when its own row, read under the former
  form, states its number under the new one. Otherwise it is unbound, and the change is refused.
- **One Row key, one active Entry.** A mint, an adoption and a validation are refused when the Ledger, as just
  fetched, holds an active row at the same Locator. The refusal names the id, and the row written by hand then binds
  to it. A Ledger that already holds two is refused by `check`, `E-ENTRY-SHARED`, whose `next:` retires the later one
  by the earlier.
- **The cost follows the rows, never the numbers.** No act iterates from the counter to a stated number, and a number
  absent from the tree costs no parse of a version of the file that does not hold its digits.

## 3. Why

- **The number is already an identity.** People cite coin type 60, wallets derive keys from it, and the table's own
  rules forbid changing it. A second number for the same row is an id nobody can use.
- **The recorded title is the smallest proof that tells two rows of one number apart.** The row's bytes do not serve:
  a mint leaves cells to fill, and authors align columns. Without a proof, the row that lands first takes a number
  granted to another, and the promise of ADR-2 is broken with a green check.
- **Asking for the number refuses a wrong grant.** After a coin type of 1,869,902,947, the next number is one that no
  applicant wants, and a grant is for good.
- **A conflict is the earliest word git can say**, and it comes before the merge. Under union the same fact is a
  finding after it.
- **A known repeat is the owner's to settle.** Refusing the other rows meanwhile protects nothing.

## 4. Consequences

- **A row replaced in place reads as edited.** One commit that writes another title and other cells beside a number
  keeps the Entry bound, as under `key = "id"`. Nothing in the file tells it from a renaming, and no similarity is
  ever used (RUL-13).
- **Two branches that add different numbers at one place conflict too**, as they do without Tessera. The resolution
  keeps both lines.
- **A number that history lost before the Ledger's creation is free**, as for every File registry.
- **An author who cannot push the Ledger** adds the row by hand, and the check refuses it as unregistered until
  someone who can push adopts it.
- **Whoever repeats `tessr relink` against the finding's first advice** can still take a number granted to a row that
  has not landed. It is one explicit act, in the diff, and the other branch then conflicts.
- **Zero stays without an id**, though a table may state it.

## 5. Alternatives rejected

- **Writing whole ids in the cells**, with `key = "id"`. It works today and rewrites every row of a table that other
  programs read.
- **The file as the only authority, with no Ledger.** An outside author needs no push right, and two branches that
  take one number learn it at the merge alone. A deleted number could be taken again. RUL-3 rules it out.
- **The next number when none is given.** Right for a list numbered in order, wrong for good for a list of requested
  numbers. A key that chooses between the two is one more question, and the option costs one word.
- **Comparing the row's bytes.** Every mint would need a second act once its other cells are filled.
- **Adopting the first of two repeated rows.** File order would decide who owns a number.
- **Hexadecimal, and numbers of several parts.** No Markdown table of the projects studied states one in hexadecimal.
  A number of several parts is no number of a Ledger, which counts in integers.
- **Keeping union merge and trusting `check`.** The finding then comes after the merge, on everybody's branch.

## 6. Acceptance criteria

- AC-draft-4b6ca5-2 — A table row whose cell states a number is adopted at that number, whatever its place, and zero, a word and a repeat are named
- AC-draft-4b6ca5-3 — Rows that share a key are withheld from adoption, and hold back no other row of the file
- AC-draft-4b6ca5-4 — tessr mint --number writes a row at the number its author gives, in the table's order, and refuses a number that is held
- AC-draft-4b6ca5-5 — Two branches that take one number for two rows: the second is refused at its grant, on its branch, at the merge and after it
- AC-draft-4b6ca5-6 — A row deleted, edited or stated again keeps its number's identity, and a retired number names no other row
- AC-draft-4b6ca5-7 — A change of the row key never gives an id another row
- AC-draft-4b6ca5-8 — One row key holds one active id: a second mint of the same row is refused, and a Ledger that holds two is told
- AC-draft-4b6ca5-9 — A row Registry costs its rows and never the size of its numbers, and one that does not state numbers is unchanged
