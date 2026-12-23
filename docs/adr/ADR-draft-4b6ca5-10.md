# ADR-draft-4b6ca5-10 — Rows of a File registry: a repeated key holds back its own rows, one key holds one id, a new key moves no id, and the cost follows the rows

## 1. Context

ADR-9 makes the rows of one file a Registry. Five things go wrong for its rows, whoever chooses their numbers:

- one repeated key refuses the adoption of every row;
- one text key minted in two clones gives one row two ids, with a green check;
- a change of `rows.key` from `"text"` to `"id"` binds each id to the row whose cell states it, which can be another
  row, with a green check;
- the creation of a Ledger counts every integer up to the greatest number stated;
- a tree that lacks a granted row has every version of the file parsed.

## 2. Decision

- **A key repeated in a file withholds its rows, and no other.** The adoption names them and exits 0; one of them
  named alone is refused `E-ADOPT-DUPLICATE`. `check` keeps its one finding, `E-FORM-ROWS`, which an ignore item
  accepts. A row with an empty key cell, or with another Registry's id, is withheld alone too. Under `key = "id"` a
  repeated id still refuses the Ledger's creation: Tessera writes those ids, so a repeat is damage.
- **One Row key, one active Entry.** A mint or an adoption is refused when the Ledger, as just fetched, holds an
  active row at the same Locator. The refusal names the id, and the row written by hand binds to it. A Ledger that
  already holds two is refused by `check`, `E-ENTRY-SHARED`, whose `next:` retires the later by the earlier.
- **A change of the Row form moves no id.** An Entry recorded under a text key stays bound only when the row that
  bears that key, read under the former form, states the Entry's number under the new one. Otherwise it is unbound,
  and the change is refused.
- **The cost follows the rows.** No act iterates over the integers between two numbers, and a number absent from a
  tree costs no parse of a version of the file that does not hold its digits.

## 3. Why

- **A repeat is the owner's to settle**, and refusing the other rows meanwhile protects nothing.
- **A text key is the row's identity** (RUL-32), so two clones that write it mean one row, and one number is enough.
- **A change of the form is loud, not silent** (RUL-78). Here it was silent.

## 4. Consequences

- **Three breaks stay open** under `key = "id"` and for heading rows: a row written by hand takes a number granted on
  another branch; it keeps one that landed meanwhile, by a conflict resolved for it; and a new row stands under a
  retired number. They need a witness of the row, and the same decision as the one for files.
- **A repository that holds two ids on one row turns red** until one is retired. The human decides that.

## 5. Alternatives rejected

- **Adopting the first of two repeated rows.** File order would decide who owns a number.
- **Debt for a file with a repeated key.** An ignore item already accepts that finding, with a count and a reason.
- **A silent merge of the two ids.** A Ledger row ends by an explicit act alone (RUL-13).

## 6. Acceptance criteria

- AC-draft-4b6ca5-3 — Rows that share a key are withheld from adoption, and hold back no other row of the file
- AC-draft-4b6ca5-7 — A change of the row form never gives an id another row
- AC-draft-4b6ca5-8 — One row key holds one active id: a second mint of the same row is refused, and a Ledger that holds two is told
- AC-draft-4b6ca5-9 — A row Registry costs its rows and never the size of its numbers or the length of its history
