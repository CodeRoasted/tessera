# A table row that keeps the number it states

**The promise.** The choice weakens it nowhere, and closes three places where today's build breaks it for rows (section
2, facts 1 to 3). One case stays outside it, as today under `key = "id"`: a commit that puts another thing beside a number
in place, in one step, reads as an edited row. Nothing in the file tells it from a renaming.

## 1. The need, and its honest count

Need 7 of `needs.md` names four projects. Two can be served:

| Project | Rows | Served? |
|---|---|---|
| slips, `slip-0044.md` | 1,505, decimal, chosen by the applicant | Yes: 1,502 rows. Not type 0 (`RUL-199`, point 5), nor the two rows 1019 until one changes. Not beside its 23 proposals (section 8) |
| riscv-isa, `marchid.md` | 55, decimal | Yes, all |
| asvs, 5.0/en | 345, as `6.2.1`, in 17 files | **No.** A Ledger counts in integers, a File registry is one file, and each major release renumbers. Three limits, and this piece lifts none |
| multicodec, `table.csv` | 670, hexadecimal, in CSV | **No.** It is no Markdown table. No served project needs hexadecimal, so none is read |

Defects 8 and 9 of `defects.md` concern every table of rows, whoever chooses its numbers.

## 2. What I ran

Build `3a7544fe983f`, local remotes, a machine under load 12 to 14, so times are upper bounds. "slips rewritten" is `slip-0044.md`
at `465d3434` with `60` written `COIN-60`, less rows 0 and the second 1019: 1,503 rows under `key = "id"`.
It is the nearest thing to the design that runs today.

| # | Act | Result |
|---|---|---|
| 1 | Clone A mints `COIN-3` "Gamma", not landed. Clone B writes `\| COIN-3 \| D \| Delta \|` by hand, commits, pushes to `main` | B: `nothing to adopt`, hook passes, `✓ 0 findings`, `COIN-3 "Delta" … bound`. **A's number is Delta's on the Default branch.** Only A's later merge is refused, `E-FORM-ROWS` |
| 2 | `COIN-2` retired with `--force --now`, its row deleted and landed, a new row `COIN-2` "Zeta" added | Hook passes, `✓ 0 findings`; `COIN-2 … no file in this tree · retired`. The new row stands under a retired number, unseen |
| 3 | Rows `COIN-2` Alpha, `COIN-1` Beta adopted under `key = "text"` (`COIN-1` is Alpha), then the form changed to `key = "id"` | Hook passes, `✓ 0 findings`, and `COIN-1` is now Beta. **Every id changed rows in silence** |
| 4 | `tessr init` on slips rewritten | `E-ENGINE-LOST` after 90 s, and the engine does not stop when asked. With the 98 numbers above 100,000 brought down to just above it: 2.0 s, `adopted 1503`, `skipped 98595 numbers of COIN in 288 ranges`. `skipped_runs` in `converge.py` walks every integer up to the greatest (read; the second run fits it) |
| 5 | The first `git commit` after a mint, same table | `E-ENGINE-LOST` after 90 s; again, 40 s; the next mint's commit, 5 s. The hook was parsing versions of the file (`py-spy`: `keys_seen`, `_table_rows`); the file has 1,416 of them. 56 s of processor time in all |
| 6 | `tessr check`, same table | 1.1 s; `tessr mint` 2.0 s |
| 7 | The Ledger of 1,503 rows | `entries` 94,590 bytes, `granted` 23,231, written whole by each act: 48 kB compressed |
| 8 | Two rows `COIN-2` at the creation | `E-CONVERGE-DUPLICATE`, no Ledger |
| 9 | Two branches add a row 5 at the same place | git: `CONFLICT`. With `merge=union`: merged, both rows kept. Rows at two places merge with neither |

The history of the two files, by script over first-parent commits:

- **slips**, 1,417 commits: 13 deletions of a number. Ten numbers are still free. **Three went to another coin**: 1016 (Core,
  then *reserved*, the same day), 1017 (Osmosis, then Zenchain), 1031 (Orange, then Neptune, the same day). 149 changes of a
  coin's name in place. One pair of rows on one number, since 2026-04-13.
- **riscv-isa**, 62 commits: number 7 left SCR1 and came back as ORCA, in the first days. No duplicate, ever.

So reuse is real, rare, and what the promise is about. A change of name is common, and must cost nothing.

## 3. Three designs

### A. The cell is the number (`rows.key = "number"`)

```toml
[registries.coin.rows]
on = "table"
column = "Coin type"
key = "number"
title_column = "Coin name"
```

The row `| 60 | ETH | Ether |` is `COIN-60`, whatever its place. Nothing in the file changes. What slips would see:

```
$ tessr init
created ledger coin refs/tessera/alloc/coin
adopted 1502 in coin
not adopted: slip-0044.md#0 (an id's number is at least 1)
withheld slip-0044.md#COIN-1019: two rows state 1019, lines 1092 and 1093; change one, then tessr adopt slip-0044.md
$ tessr mint coin "Foo" --number 1505
COIN-1505	slip-0044.md
```

The line goes where the table's order puts it, which slips requires ("MUST remain sorted").

### B. Whole ids in the cells (`key = "id"`, exists today)

slips rewrites 1,504 cells as `COIN-60`. No code but the repairs of facts 1 to 5. Its own `check_slip44.py`, and every program that
reads the table, would break. riscv-isa's column would state `MARCHID-42` where the register holds 42.

### C. The file is the authority, with no Ledger

`key = "number"` and `ledger = false`. `tessr` checks that numbers are unique, that ids cited exist, and that no number
the file's history lost comes back. An applicant from a fork needs nothing: 22 of slips' 31 last commits are of that kind. A
number is taken by landing, so two pull requests learn it at the merge.

| | A | B | C |
|---|---|---|---|
| Opens | 1,502 and 55 rows, no edit | the same rows, all rewritten | the same rows, no edit |
| Costs | a key, an option, a title test | nothing new to learn | a second kind of Registry in every command |
| Breaks | nothing declared today | the project's own tools | "one Ledger per Registry"; `mint`, `retire` and drafts have no place |
| The outside author | needs someone who can push | the same | needs nobody |
| Two pull requests, one number | second refused at its grant, or on its branch | today: silent (fact 1) | refused at the merge |
| The promise | kept, and repaired for rows | broken today by facts 1 to 3 | kept on the Default branch only; `RUL-3` forbids it |

## 4. The choice: A

It is the only one that serves both projects with their files as they are and keeps `RUL-3`. It is small: a stated row is what
`key = "id"` already calls a numbered row, with the same Ledger locator, `#COIN-60`. C serves the outside author better, and its idea
belongs to `given-number`, which owns the landing of a number nobody could push. The rows take whatever it decides.

**If the choice is wrong**, it is because applicants never run `tessr`, and every pull request waits for a maintainer's `tessr
adopt`. The table then costs one act a row, for a check that slips already has in 132 lines. The way back is to remove the Registry; no
byte of the file ever changed.

## 5. The questions, answered

**How the configuration says it.** One value, `key = "number"`; `title_column` required, as for `"id"`. Decimal digits only.

**What `mint` does.** It asks for `--number <n>` and refuses without it (`E-MINT-NUMBER`). In slips the next number would be
1,869,902,948. In riscv-isa it would be right, and typing 56 is the price. The row is inserted in order when the table ascends.

**What a duplicate is.** Two rows with one key. Both are withheld; every other row is adopted. The pair keeps one finding, which
an ignore item with a count and a reason accepts (it lifts that finding today). `mint --number 1019` is refused. When one row changes, the other is adoptable.

**Two pull requests that both take 1505.**

| When | What is said |
|---|---|
| The second author mints or adopts, after the first grant | `E-ADOPT-NUMBER-TAKEN`, before anything is pushed |
| He writes the row by hand; the hook, or the check of his pull request | `E-ENTRY-UNREGISTERED`: 1505 was granted that day to another row; take another number |
| Nobody ran `tessr` on either | Both red, unregistered. The first one adopted wins, and the other becomes the line above |
| The second merges, rows at the same place, as order puts them | git's own `CONFLICT`, since no union line is written |
| The same, one row out of order | git merges; `check` of the merged tree refuses, `E-FORM-ROWS` |
| The second lands first, past a red check | The Default branch is red, and stays red |

The second line needs a proof that the row is another one. It is the title, recorded at the grant and compared exactly. The row's bytes
would not do: `mint` leaves the Symbol cell empty, so the author's own row would differ at once. The first
author pays one `tessr relink` if he retitles before landing. After it, every cell but the number is free.

**The cost of 1,500 rows.** 48 kB for each act and 1.1 s for a check are bearable. Facts 4 and 5 are not, and are in the
contract: no loop over numbers, and no parse of a version that does not hold the digits looked for. Fact 4 is a defect
today for `key = "id"`; by the same code, a folder with one very large number would meet it (not run).

**A row deleted** is refused until its Entry is retired. **Reused**: a retired number whose row has left the Default branch
binds no row, whatever its title; `tessr ledger restore` is the way back. slips would have been refused three times. **Edited**: bound, no act.

**Defect 8** is refused at the grant: the Ledger, just fetched, holds an active row at the same key. The author writes the row by hand and it is that
id. A Ledger that already holds two is told, `E-ENTRY-SHARED`. **Defect 9** is the withheld row, for all row forms.

## 6. Rulings and sentences to change

| Where | Old | New |
|---|---|---|
| `RUL-32` | "A row without a number is keyed by its heading slug, and duplicate keys are refused at adoption." | "A row without a number is keyed by its heading slug. Rows that share a key are withheld from adoption, each named, and hold back no other row." |
| `RUL-199`, point 5, **optional** | "An id's number is at least 1." | "An id's number is at least 1, but in a Registry whose rows state their own number, where 0 is one." |

If the owner refuses the first, the new key still works on a table with no repeat (riscv-isa), and slips waits for one cell. If the second is refused, Bitcoin, coin
type 0, has no id, and nothing else changes; the contract is written for that case. `RUL-47` stands: `init` still proposes no row form.

Sentences that change if the contract is accepted:

- `ADR-9`, section 2: two keys become three; "a row is bound while its key is present, whatever it contains" gains the title
  test before landing; the union line, and "adoption refuses while any such defect stands".
- `ADR-2.2` and `ADR-5.2`: a mint may state its number. `ADR-8.2`: what a change of the row form binds. `ADR-26.2.18`: converge removes
  a line of its block.
- `UG-17.2`: "A mint always gives the next number." gains "unless its Registry's rows state theirs". `UG-12.5`: the new key.
- `UGD-9.5`, `UGD-12.2`, `UGD-15` (rule S9) and the table of `UGD-20`. `AC-66`: the duplicate-key file no longer refuses whole.

## 7. What the prototype must prove, and where

1. **slips**, coins alone: `tessr init` on the file as it is, 1,502 ids equal to their cells, two rows withheld, no byte changed.
2. **riscv-isa** at `635f911c` and `a5a4b760`: 22, 20 and 21 each keep their number. The two pull requests on 56, both keys.
3. Facts 1, 2 and 3 of section 2 run again, each now refused. Defects 8 and 9 by their scripts in `defects.md`.
4. Facts 4 and 5 on slips' real history: no `E-ENGINE-LOST`; times beside those of section 2, on the same machine.
5. The replay of slips' last 31 commits, with the maintainer's `adopt` where a coin is added: 16 coins, no false refusal.
6. A repository that declares no such key: the same bytes from the same commands, and no slower `check`.

## 8. Left out

- **Numbers of several parts and hexadecimal**: no served project. **CSV**: not this piece.
- **One file that is both a document and a table.** Run: `slip-0044.md` as rows beside the registry of proposals is refused
  `E-CONFIG-SEMANTIC` (rule S3), even when that registry excludes the file. slips must choose. Lifting it for a file excluded by its exact path is one sentence of rule S3,
  and slips' one other obstacle. It is a question for `several-folders` or the owner.
- **Cells padded to the column's width**: a SHOULD of slips. **A next number on request**: only riscv-isa would use it.
- **Numbers that history lost before the first Ledger** (ten in slips) stay free, as for every File registry.

## 9. Doubts

- **The title test in a clean clone.** A row retitled since its grant needs the history to show that it landed. slips retitles about 150 in its
  life. The builder must measure it; a record written by `tessr sync` is the way out.
- **`relink` remains a way to take a number**, by an explicit act, as in defect 1. What repairs defect 1 should cover rows.
- **Between the declaration's landing and `tessr init`**, a row that lands makes the creation refuse, `E-ALLOC-ABSENT`, as if in
  a fork (run by accident). In a busy table that window matters. `converge --new-ledger` exists for it; the message speaks of forks alone.
- **Whether GitHub's merge button honours `merge=union`** was not tried. The choice does not depend on it.

## 10. The contract

`docs/adr/ADR-draft-4b6ca5-1.md`, and eight criteria at the end of `docs/acceptance-criteria.md`, `AC-draft-4b6ca5-2` to
`AC-draft-4b6ca5-9`. New codes: `E-MINT-NUMBER`, `E-ENTRY-SHARED`.
