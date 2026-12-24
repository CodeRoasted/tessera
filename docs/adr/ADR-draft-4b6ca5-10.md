# ADR-draft-4b6ca5-10 — Rows of a File registry: a repeated key holds back its own rows, one key holds one id, a changed form moves no id, and no number is counted up to

## 1. Context

ADR-9 makes the rows of one file a Registry. Six things go wrong for its rows, whoever chooses their numbers:

- one repeated key refuses the adoption of every row;
- one text key minted in two clones gives one row two ids, with a green check;
- a change of `rows.key` from `"text"` to `"id"` binds each id to the row whose cell states it, which can be another
  row, with a green check;
- a change of `rows.column` does the same under `"id"` and under `"text"`;
- the creation of a Ledger counts every integer up to the greatest number stated;
- a tree that lacks a granted row has every version of the file parsed.

## 2. Decision

- **A key repeated in a file withholds its rows, and no other.** The adoption names them and exits 0; one of them
  named alone is refused `E-ADOPT-DUPLICATE`. `check` keeps its one finding, `E-FORM-ROWS`, which an ignore item
  accepts. Where an active Entry has that key, the line names its id. A row with an empty key cell, or with another
  Registry's id, is withheld alone too, and named. Under `key = "id"` a repeated id still refuses the Ledger's
  creation: Tessera writes those ids, so a repeat is damage.
- **One Row key, one active Entry.** A mint or an adoption is refused, its `--plan` too, when the Ledger, as just
  fetched, holds an active row at the same Locator. The refusal names the id, and the row written by hand binds to it.
  Where a `relink` not recorded yet gives that Entry another row, the `next:` is to record it first. A Ledger that
  already holds two is refused by `check`, `E-ENTRY-SHARED`, whose `next:` retires the later by the earlier.
- **A change of the Row form moves no id.** The former form is the one declared at the merge base with the Default
  branch, or at the first parent for that branch's own commit. A tree whose form differs, by `rows.key`, by
  `rows.column` or by both, is judged for every active Entry, whatever its key under either form, both forms read in
  the judged file:
  - **The Entry's own row is there**: the row that its Locator names under the former form. The Entry is bound when
    that row bears its Locator under the new form too, or states its number. Otherwise it is unbound, and it binds to
    no other row.
  - **Its own row is not there**, and its Locator is an id: it is bound by the number, as where the commit renames the
    column's header.
  - **Its own row is not there**, and its Locator is a text key: it is not bound, a row deleted or retitled in that
    commit included. The history says whether it is unbound or pending.
  - **An unbound one is refused**, `E-ENTRY-UNBOUND`, its first `next:` to keep the declared form. No `next:` offers
    it a row whose key is the Locator of another active Entry.
- **History is read as it was declared.** Whether the file ever held a Row key, which tells unbound from pending, is
  read from each first-parent commit's file under the form that this commit declares, or the nearest later one that
  this build can read. Once a change from a text key to an id has landed, an Entry whose Locator is still the text key
  binds by its number until `tessr sync` records the new Locator.
- **An id's digits stand together.** A key cell or a row heading whose id has markup or a character reference between
  two of its digits is refused `E-FORM-ROWS`, and its row is withheld. Emphasis around the whole id is no fault.
- **No act counts up to a number.** The creation of a Ledger, an adoption, a mint and a check never iterate over the
  integers between two numbers. A missing id is looked for only in the versions of the file whose bytes hold its
  digits. A missing text key has no digits: the first check that lacks one still reads every version once, and the
  answer is kept.

## 3. Why

- **A repeat is the owner's to settle**, and refusing the other rows meanwhile protects nothing.
- **A text key is the row's identity** (RUL-32), so two clones that write it mean one row, and one number is enough.
- **A change of the form is loud, not silent** (RUL-78). Here it was silent.
- **Refusing split digits is what makes the search by digits exact.** Reading each version where a digit stands beside
  markup would read nearly all of them, for a cell that nobody writes on purpose.

## 4. Consequences

- **Three breaks stay open** under `key = "id"` and for heading rows: a row written by hand takes a number granted on
  another branch; it keeps one that landed meanwhile, by a conflict resolved for it; and a new row stands under a
  retired number. They need a witness of the row, and the same decision as the one for files.
- **Limits of the form's rule.**
  - A commit that changes the declared column and removes the former one from the file leaves nothing to compare,
    under ids.
  - A changed form pushed past its red check is red while that commit is the tip. A push of several commits whose last
    one does not change the form is never red there; its branch is.
  - Rows of a table turned into headings, or back, are no row of both forms: ids bind by the number, and text keys are
    unbound.
- **A text table changes its column only where every key stays.** Otherwise the way is another Registry under another
  prefix. Text cells become ids in two commits: first a column of ids beside them, then the form.
- **A cell with split digits, accepted before, turns red** until it is written whole.
- **Still read or counted in full**: every version, for the first missing text key, for the brief of a retired row,
  and for a Temporary registry; every number up to a Reset floor, by the Horizon's plan and by a reset with `--unknown
  released`.
- **A repository that holds two ids on one row turns red** until one is retired. The human decides that.

## 5. Alternatives rejected

- **Adopting the first of two repeated rows.** File order would decide who owns a number.
- **Debt for a file with a repeated key.** An ignore item already accepts that finding, with a count and a reason.
- **A silent merge of the two ids.** A Ledger row ends by an explicit act alone (RUL-13).
- **An Entry that follows its row to a new text key by itself.** Until a recording, its old Locator can be the key of
  another row, and nothing would say under which form it was written.

## 6. Acceptance criteria

- AC-draft-4b6ca5-3 — Rows that share a key are withheld from adoption, and hold back no other row of the file
- AC-draft-4b6ca5-7 — A change of the row form never gives an id another row
- AC-draft-4b6ca5-8 — One row key holds one active id: a second mint of the same row is refused, and a Ledger that holds two is told
- AC-draft-4b6ca5-9 — A File registry never counts up to a number it states, and looks for a missing id only in the versions that hold its digits
