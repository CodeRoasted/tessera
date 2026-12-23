# `binding`: the document that a number names

**The promise, first.** Today a second document takes a number in green, by ordinary acts. This design stops each way
that git or the Ledger can prove. It leaves three: a person who says so falsely, with `--force`; a tree that skipped the
hook and CI; and a document replaced in place, in one commit, by another whose title no Entry had.

**Its rate, next.** Over 11,199 edits in place, in four projects and this repository, it stops 5 documents: 4 are other
documents, and 1 is the same proposal, withdrawn and rewritten under a new title. No plain edit is stopped.

**State:** designed, contract drafted, not reviewed, nothing built. The record is `ADR-draft-3516c1-1`, the criteria are
`AC-draft-3516c1-2` to `AC-draft-3516c1-10`.

## 1. The need

Eight judged defects: `defects.md` 1, 2, 8 and `defects-2.md` 1 to 5, 8. Six have one cause: `judge` and `_judge_file`
bind whatever stands at the recorded path or key. `remedy` adds the wrong advice, `tessr relink`, for a file that states
a number. The projects do it themselves: with names that hold the number alone, swift-evolution, jabref and wstg gave a
used number to another document 126 times (section 4). `several-folders`, `row-number` and `given-number` rest on this.

## 2. When is it the document?

| Case | What proves it | Verdict |
|---|---|---|
| A retitle, a rewrite, a status, a template filled in after a landing | git: the place is modified, never added | the document |
| A template filled in between the mint and the first commit | the Ledger's granted title | the document |
| The same, and the title changed too | nothing | **cannot know**: refused, a person says so |
| A second document, while the first waits on another branch | an addition the Default branch lacks, with neither bytes nor title | another |
| A merge that keeps "ours" | its bytes are those of the parent that never had the landed document | another |
| A row or file added after a deletion | an addition in the tree's own history | another, unless bytes or title are equal |
| A branch forked before that deletion | descent: it holds the landed commit | the document |
| A stub at the old path of a moved document | the exact move | another |
| A renumbering in place, or two exchanged titles | the new title was another number's at the fork | another |
| Another text in place, in one commit, with a new title | nothing: git shows what it shows for a rewrite | passes, a limit |

**The hard cases**
- *A repository adopted long ago*: its Default branch is not judged against itself, and its branches descend from it.
  Nothing is read, nothing turns red.
- *A shallow clone*: `check` already refuses it, `E-CHECK-SHALLOW`. No new refusal.
- *A squash*: the branch was judged with its own commits. Its landing is the document, even retitled. A branch stacked on
  the squashed one has the granted title, or a text that `main` held.
- *A cherry-pick, a revert*: the same bytes. *A regenerated file*: an edit; or, deleted then written, the same title.
- *A staged tree*: its parents are `HEAD` and, during a merge, the merged commits. No commit is needed.

## 3. The designs

**A. Compare with the granted blob.** The Ledger has it. For swift-evolution, a change of `Status:` in
`proposals/0519-…md` is refused until a sync writes the new blob.

**B. Compare titles at every edit.** `0366-move-function.md` had three titles in its review ("Move Function", "`take`
operator", "`consume` operator"): three refusals of one document.

**C. A line in the tree for each grant.** `tessr mint` writes `grant<TAB><id>` in the Moves file; without the line, the
document is another. Exact, even when the title changed. Every mint of every user writes a line and `sync` removes it. A
file taken from a branch without its line is refused, and all the documents of open branches are, on the day it ships.

**D. Descent, then evidence** (chosen). An edit is never judged. An addition is the Entry's when it has the bytes or the
title that were granted or that landed. Else a person says so with one line.

What B's author sees, for the first defect of `defects.md` under `{PREFIX}-{n}.md` (to be built):

```
error[E-ENTRY-OTHER]: docs/adr/ADR-2.md: ADR-2 was granted to "First", and this file, added on this branch, is "Second" …
  next: git mv docs/adr/ADR-2.md docs/adr/second.md && tessr adopt docs/adr/second.md
```

## 4. The rates

`binding_replay.py`, beside this file, walks the whole commit graph and applies D to each commit of the default branch
against its first parent. "By path" is the project's own file names. "By number" pretends that a name holds the number
alone, the case where a path hides a second document. Number 0 is left out: it is never an Entry (`RUL-199.5`).

| Source, whole history | Edits in place: A stops | Retitles: B stops | D stops | of these, another document |
|---|---|---|---|---|
| swift-evolution, by path | 5,748 | 82 | 2 | 1 (0519, a stub at the old path) |
| jabref, by path | 174 | 7 | 0 | |
| wstg, by path | 2,196 | 20 | 0 | |
| slips, rows of SLIP-0044 | 1,632 | 149 | 3 | 3 (1016, 1017, 1031) |
| this repository: criteria, rulings, records | 1,449 | 26 | 0 | |
| **Total** | **11,199** | **284** | **5** | **4** |
| swift-evolution, by number | 5,749 | 87 | 13 | 11; 0200 is not, 0184 is unclear |
| jabref, by number | 178 | 13 | 3 | 3 (0018, 0019, 0040) |
| wstg, by number | 2,347 | 174 | 112 | 112 (three renumberings, and 2 numbers used again) |

So by number D stops 128 in 8,274 edits, and 126 are other documents. Of the 112 of wstg, 110 are found by the rule on
another number's title alone. Six more additions are let through because their title is equal: each is the same document,
brought back with an edit. For all six, "exact bytes" would have been a false alarm.

**The witness at the first commit** (C's one advantage), measured on this repository's own Ledgers: 163 numbers minted
since their creation. At the first commit of `origin/main`'s history that holds it, the document has the granted title
163 times in 163, and the granted bytes 98 times. So bytes alone would have refused 65, and bytes or title none.

**What these numbers do not say**
- This repository drafts: a number is granted when the text is finished. An author who mints first and retitles before
  the first commit was not observed. No project of the thirty used `tessr mint`, so none can show it.
- The adopted documents have no recorded title today, so the same measure is not possible for `adopt`.
- I alone sorted the stops, by reading the titles and, for 0519, 0184, 1016 and 1031, the commits.
- The retitles of slips are the 149 changes of a coin's name counted by the review of `row-number`. My script reads one
  column, and the table changed its columns. At least 3 of them empty a row to `reserved`: D does not see those.
- The replay judges each landing. The hook judges each commit of a branch too, and that was not counted apart.

## 5. The comparison

| | Closes | Stops wrongly | Cost for who never meets it | The promise |
|---|---|---|---|---|
| A | all, the replacement in place too | every edit | a sync for each edit | kept, unusable |
| B | second documents with another title | 284, nearly all | none | same title passes |
| C | second documents before the landing; not after a deletion | copies without the line | a line for each mint | kept, but for a copied line |
| D | see section 6 | 1 in 11,199, and a title changed before the first commit | none measured; to be proved | kept, but for the three ways above |
| The advice alone | `defects.md` 1 (first block) and 2 | none | none | broken by hand and by merge |

**The choice: D.** It is the only one whose refusals are mostly right. If the owner refuses the equality of titles
(section 7), C is the fallback: D with bytes alone would refuse 65 mints of 163.

**What is wrong if the choice is wrong.** If authors often change the title before the first commit, `--force` becomes
routine and proves nothing. The trial to run: ten mints by hand, by someone who did not read this.

## 6. The judged breaks

| Break | Closed? |
|---|---|
| `defects.md` 1, both blocks; `defects-2.md` 1 and 5 | yes, on the second author's branch, once his clone has the Ledger |
| `defects.md` 2 | yes: the title was the other Entry's; the `next:` puts its number back, and `relink` refuses |
| `defects-2.md` 2 | yes, both ways: "ours", and a union merge with the wrong row changed |
| `defects-2.md` 3 | yes for an addition in a later commit. **No** when one commit deletes the row and adds another under its number |
| `defects-2.md` 8 | yes, on the branch that adds the stub |
| `defects.md` 8, one key with two ids; `defects-2.md` 4, a changed `rows.key` | **left** to `ADR-draft-4b6ca5-10` of `row-number`, which decides both: a second rule here would contradict it |
| `defects.md` 7, a fork's own Ledger | the case with a name of the number alone is closed: the upstream refuses the fork's file |

Not closed, and not closable by a check: a landing that skipped the hook and CI. The first author's branch stays bound
and gets a notice, so he learns that the number was his.

## 7. Rulings to change

**`RUL-13`**, one clause.
- Old: "an exact move is followed because git proves it; nothing else is inferred and no similarity matching is ever used".
- New: "an exact move is followed because git proves it; a document added at a recorded place is the Entry's when its bytes
  or its title equal, whole, what the Ledger granted or what landed there; nothing else is inferred and no similarity
  matching is ever used".

**`RUL-159.4`** and **`RUL-199.3`** say that a document restored with an edit is another one. They speak of the history
read before an adoption, and stay so there. One sentence to add to `RUL-199.3`: "Once a number is an Entry's, a document
brought back at its place with the same title is that Entry's." If the owner says no, six documents of section 4 are
refused and need `relink --force`; the rest stands.

`RUL-3` and `RUL-209` need no change. `RUL-209.2`: a drafted ending is read as made, and `AC-draft-3516c1-5` tests it.

**Sentences elsewhere that would change**
- `ADR-5.2`: "**bound**: the recorded locator exists in the tree, whatever its content"; a relink holds "while its
  recorded locator is absent"; the line at the recorded locator "is `E-MOVES-LINE` and inert".
- `ADR-9`: "a row is bound while its key is present, whatever it contains". `ADR-2`: the last clause of the fork's limit.
- `ADR-26.2.24.7`: "A candidate that states a pending Entry's id is that Entry's", now on evidence.
- `ADR-34.2.9`: "its witness is the recorded locator, absent from the tree".
- `AC-28`: relinking a bound Entry is refused, but for the recorded place with `--force`. `AC-26` stands as written.
- `UGD-9.1`, the rows bound, relinked and pending; `UG-9.2`; `UG-10`; `UGD-17.9.2`: "It is a witness, never the binding",
  and the new `title` line; `UG-20` and `tessr explain`, two codes. `UG-6.1` and `UC-4.19` become true.

## 8. What the prototype must prove

1. Every script of section 6, before and after, and the nine criteria.
2. The cost: `check` on this repository and on swift-evolution's 7,708 commits, cold and warm, with and without the rule,
   for a branch that changes nothing and one that edits 20 documents (`AC-draft-3516c1-10`).
3. The same stops as `binding_replay.py`, so that the script and the product check each other.
4. The month of jabref, swift-evolution, wstg and slips replayed again: the refusals of the first trial, plus none.
5. That a reader of today's build accepts a Ledger with `title` lines. The readers of `op` in `ledger.py`
   skip a verb they do not know (read, not run). If one does, the title needs a schema bump, or goes without.

## 9. Left out, and doubts

- **Left out**: a check of the Default branch itself; a repair of numbers already taken; names, whose key is their text.
- **The granted title is found by walking the Ledger's commits.** It is read only for an addition whose bytes differ. Not
  measured. A reset rebuilds rows: whether the `mint` line before it is still read must be settled by the reviewer.
- **Old Ledgers hold no title for adoptions**: a document adopted, then edited before its first commit, is refused once.
- **A red with no new commit**: a fetch that brings another author's grant turns the second author's branch red. It is
  right, and it will surprise.
- **A merge that blends two documents** by hand is decided by its title alone.

To run the replay: `python3 -I binding_replay.py <clone> HEAD files proposals '(\d{4})-.*\.md$' [--by-number]`; the other
patterns are `docs/adr` and `docs/decisions` with the same expression, `document` with
`'((?:4-Web_Application_Security_Testing/)?\d+-[^/]*/[\d.]+)-.*\.md$'`, and `rows slip-0044.md
'\|\s*(\d+)\s*\|[^|]*\|[^|]*\|([^|]*)'`; here, `heads docs/rulings.md '## (RUL-\d+) — (.*)'`.
