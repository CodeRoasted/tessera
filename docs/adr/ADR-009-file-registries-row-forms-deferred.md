# ADR-9 — File registries, row forms deferred

## 1. Context

Some registries are short entries read together: a glossary, a list of rulings, a task list, the
acceptance criteria. One file per Entry would scatter them; real glossaries already exist as one
file of tables, and they must work by declaration alone, with no edit to the file.

## 2. Decision

- **A Registry may be one file** (`registries.<key>.storage.kind = "file"`, RUL-9, RUL-37), markdown parsed
  under CommonMark with GitHub tables. Its **Row form** (`registries.<key>.rows`) is mandatory:
  there is no default, because a file has no names to number and a default would infer a structure
  the team never declared.
- **Heading rows** (`on = "heading"`, a `level`, a `syntax` such as `"{id} — {title}"`): every
  top-level heading of that level opens a row, running to the next heading of the same or a lower
  level; text before the first row belongs to no row. A row whose heading matches the syntax is
  numbered (key: its id); any other row heading is unnumbered, keyed by its slug (RUL-32), adopted in
  file order.
- **Table rows** (`on = "table"`, a `column`, `key = "id"` or `"text"`): a row table is a top-level
  table whose header holds exactly one cell equal to the declared column; every other table is
  never judged. Each body row is one Registry row, its key cell reduced to plain text. Under
  `key = "text"` every row is keyed by its key cell's slug, and its key cell's plain text is its title.
- **A row is read as its own bytes**: its key, title and addresses are a function of the row alone
  (a link reference definition outside it does not apply).
- **States**: a row is bound while its key is present, whatever it contains, save where the key is an id and another
  document has taken the row (ADR-5.2, *A place keeps its Entry's document*), so reordering rows or
  tables keeps every row bound; a renamed unnumbered row is unbound plus one unregistered row,
  resolved by `relink`; there is no move inside a file. Locators are `#<row key>`; the blob witness
  is the row's bytes.
- **Mint** appends a heading row at the end of the file, or inserts a table row after the last body
  row of the last row table; a table Registry with no row table refuses before any number is
  allocated (`E-MINT-NO-TABLE`).
- **Two clones that mint into one file** write their rows at the same place, the end of the file or of its last row
  table. The file of a table-row Registry, and every file of the Global registry, merges by union: `tessr setup
  converge` writes its `merge=union` line in the root `.gitattributes`, so git keeps both rows, one line each, and
  `check` refuses a key kept twice, naming the row that is the Entry's. In a Registry keyed by its text, two titles can
  make one key, and the second mint is refused before it takes a number, since a place holds one Entry (ADR-2.2). A
  heading-row file gets no line, since union there can move an Entry's text under its neighbour's heading with no
  finding: its merge conflicts, and `check` refuses the markers until they are resolved (`E-CHECK-CONFLICT`,
  ADR-26.2.18).
- **Addresses inside a row**: a heading row is read in the Registry's Document form with the row
  heading as its root; a table row is one node, with no Address inside it.
- **Refusals** (`E-FORM-ROWS`, located): a heading of a lower level after the first row, another
  Registry's id as a Row key, an empty key cell, two rows with one key. Adoption refuses while any
  such defect stands.
- **Two rows with one id as their key.** One is the Entry's and the other another document's, as a union merge leaves
  them; or both are the Entry's, as such a merge leaves them where each branch edited the row. Where one alone has the
  title that the default branch gives the Entry's row, else the one its number was given under, the finding stands at
  the other, whichever comes first in the file: `two rows have one key, and COIN-3 is the one of line 8, "Gamma"`. Its
  author alone knows which case it is, so the `next:` is a choice, landed or not: `if it is COIN-3, edited: make the two
  rows one; if it is a new document: move its text into the row that this writes, delete it here, and change each
  citation of COIN-3 that means it: tessr mint coins Delta`. Where both have that title, or neither, the message and the
  `next:` say that two rows have one key, and no more. Adoption gives the same answers.
- **Deferred** (RUL-47): list-item rows and the detection of row forms wait for evidence from public
  repositories; until then `setup detect` proposes no Row form for a File registry, and `registry migrate` refuses
  one (a heading-row Registry's Document form is changed by hand and `check` judges the result). Moving a directory
  Registry into a file is the one supported migration pair.
  *Amended* on 2026-12-06 (RUL-118): this item said `setup detect` refuses a File registry. It reads the rows the
  Registry declares and proposes an Entry shape alone (ADR-21.2).

## 3. Why

- A real glossary (an opening table of another shape, then sections of term tables with HTML
  anchors and bold in the term cells) becomes a Registry by declaring three keys, with zero changes
  to the file: adoption numbers its rows in file order.
- Keying a row by its key, not its position, keeps identity independent of order; a positional
  suffix for duplicate keys would make identity depend on order, so duplicates are refused.
- Reading a row as its own bytes is what its blob witness and `--changed`'s changed nodes assume.

## 4. Consequences

- **Merge conflicts in text**: two branches minting into one file both append at its end (or after
  the same last table row) and conflict at merge; the ids never collide, the text does.
- **A heading using a definition placed outside its row** reads differently from a renderer that
  applies the whole file's definitions.
- **No Address inside a table row**: cells are fields, not nodes; a Citation with segments into a
  table row is refused.
- **Non-goal**: a form migration of a File registry.

## 5. Alternatives rejected

- **A default Row form.** Inference of a structure the team never declared.
- **Positional keys for unnumbered rows.** Zero refusals, but reordering would break identity.
- **List-item rows now.** Cheap to parse, more surface to test, and no evidence yet that bullet
  registries are common.

## 6. Acceptance criteria

- AC-35 — Rows
- AC-62 — File registry configuration
- AC-63 — Heading rows
- AC-64 — Table rows keyed by id
- AC-65 — A glossary by declaration alone
- AC-66 — Row refusals
- AC-67 — Mint without a row table
