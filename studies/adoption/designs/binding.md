# `binding`: the document that a number names

**The promise, first.** Today a second document takes a number in green, by ordinary acts. This design does not stop them
all. Still green: **a table row replaced on a landed row by a rebase or a squash merge** (a notice, no refusal); a
replacement that keeps a line of the landed text, or its title; a tree that skipped the hook and CI; a false word of a
person.

**Its rate, next.** No edit that keeps its title is stopped. Over 11,199 edits in place it stops 5 additions, of which 2
wrongly at most, and 4 retitles of 173, all
four whole rewrites in this repository. One command clears each.

**State:** second version, after `binding-review.md` and beside `contract/ledger-trust-2` (5349298e). Evidence and prototype
only: the contract waits for a designer outside this epic, for whom `binding-note.md` is written. Nothing is built. The
record is `ADR-draft-3516c1-1`, the criteria `AC-draft-3516c1-2` to `-10`.

## 1. The need

Nine judged breaks: `defects.md` 1, 2, 8 and `defects-2.md` 1 to 5, 8. Six have one cause: `judge` and `_judge_file` bind
whatever stands at the recorded path or key. The projects do it themselves: with names that hold the number alone,
swift-evolution, jabref and wstg gave a used number to another document 126 times (section 4). `several-folders`,
`row-number` and `given-number` rest on this.

## 2. When is it the document?

| Case | What proves it | Verdict |
|---|---|---|
| An edit, under the same title | git: the place is modified, never added | the document |
| A retitle of a landed document | a line of the landed text is still there | the document |
| **A landed text replaced under a new title**, as a rebase or a squash that keeps the wrong side leaves it | none of its own lines is there | another |
| The same for a table row | nothing | passes, with a notice |
| **Minted, then retitled, then amended or squashed** | the line `given`, which travels with the commit | the document |
| The same with the line left out | the granted title, if it was kept | the document, or refused |
| A second document, while the first waits on another branch | an addition with neither bytes, title nor line | another |
| A merge that keeps "ours" | its text is that of the parent that never had the landed document | another |
| A row or file added after a deletion | an addition in the tree's own history | another, unless bytes or title are equal |
| A branch forked before that deletion | descent | the document |
| **A move and its stub, in two commits or one** | the old text stands, exactly, at one new path | the Entry follows; the stub is another |
| A renumbering in place, or two exchanged documents | the new title was another number's at the fork | another |

**The hard cases.** *Adopted long ago*: the Default branch is not judged against itself, and branches descend from it. *A
shallow clone*: `check` refuses it already; the reads answer as today, with a notice. *A squash on `main`*: the branch was
judged before it. *A cherry-pick, a revert*: the same bytes. *A regenerated file*: an edit, or the same title. *A staged
tree*: its parents are `HEAD` and the merged commits.

## 3. The designs

- **A. Compare with the granted blob.** A change of `Status:` in swift-evolution is refused until a sync.
- **B. Compare titles at every edit.** `0366-move-function.md` had three titles in its review: three refusals.
- **C. A line in the tree for each grant, alone.** Exact before the landing. It says nothing of a landed text replaced, or
  of a number used again after a deletion.
- **D. Descent, then the granted title** (the first version). It stops the authors who amend, and a rebase passes it.
- **E. Descent, then the line or the title; and "nothing kept"** (chosen). D with C as evidence, and one more question for
  a landed document whose title changed.

What the second author sees, for `defects.md` 1 under `{PREFIX}-{n}.md` (to be built):

```
error[E-ENTRY-OTHER]: docs/adr/ADR-2.md: ADR-2 was given to "First", and this file, added on this branch, is "Second" …
  next: take ADR-2 out of its name and its first line, then adopt it: tessr adopt <its path> --plan
```

## 4. The rates

**Additions, and other numbers' titles** (`binding_replay.py`, each commit of the default branch against its first parent).
"By number" pretends that a name holds the number alone. Number 0 is left out (`RUL-199.5`).

| Source, whole history | Edits in place: A stops | Retitles: B stops | E stops here | of these, another document |
|---|---|---|---|---|
| swift-evolution, by path | 5,748 | 82 | 2 | 1 (0519, a stub); 0200 is the same proposal |
| jabref, by path | 174 | 7 | 0 | |
| wstg, by path | 2,196 | 20 | 0 | |
| slips, rows of SLIP-0044 | 1,632 | 149 | 3 | 2 (1017, 1031); 1016 was emptied to "reserved" |
| this repository: criteria, rulings, records | 1,449 | 26 | 0 | |
| **Total** | **11,199** | **284** | **5** | **3** |
| swift-evolution, by number | 5,749 | 87 | 13 | 11; 0200 is not, 0184 is unclear |
| jabref, by number | 178 | 13 | 3 | 3 |
| wstg, by number | 2,347 | 174 | 112 | 112: 110 in three renumberings, 2 used again |

Six more additions pass because their title is equal: each is the same document, brought back with an edit.

**"Nothing kept"** (`binding_replaced.py`, and `binding_rows.py` for rows). First, landed documents retitled in
place, taken as honest (I did not read those of ember-rfcs and k8s-keps): how many keep no line of
their own. Then each document put at the place of its 20 neighbours, as a rebase that keeps the wrong side does: how many
are seen. A line that states the document's own number is left out: without that, 1 of the 110 of wstg was seen, since the
file at `04` says `WSTG-INPV-04` whichever it is.

| Source | Retitles | Stopped | Another document put in place | Seen |
|---|---|---|---|---|
| swift-evolution | 77 | 0 | 11,410 | 98.2 % |
| k8s-keps | 49 | 0 | 13,610 | 96.6 % |
| wstg, numbered files | 12 | 0 | 3,030 | 97.0 % |
| ember-rfcs | 10 | 0 | 5,330 | 96.9 % |
| jabref | 6 | 0 | 1,630 | 99.4 % |
| this repository: records, files | 2 | 1 (`ADR-15`) | 570 | 95.4 % |
| this repository: criteria and rulings, heading rows | 17 | 3 (`AC-337`, `AC-509`, `AC-510`) | 14,780 | 99.7 % |
| **Total** | **173** | **4** | files 35,580; rows 14,780 | 97.3 %; 99.7 % |

The four are real: 4 of this repository's 19 retitles came with a whole rewrite, by agents. Another team that writes so
would meet the refusal as often.

On the 110 renumbered documents of wstg it sees 103 alone; the rule on another number's title sees the 110.

**Authors who tidy a branch** (`binding_branch.py`): documents that a merge commit landed, their title where the branch first
held them against their title at the landing. A squash or an amend keeps the second one alone.

| Project | Landed by a merge | Text changed on the branch | First heading changed | Stopped by D if squashed | of these, with no title that `tessr` prints |
|---|---|---|---|---|---|
| ember-rfcs | 253 | 170 | 28 | **56** (22 %) | 30 |
| k8s-keps | 657 | 204 | 29 | **33** (5 %) | 7 |
| swift-evolution | 192 | 43 | 3 | **5** (3 %) | 2 |
| jabref | 3 | 1 | 0 | 0 | |

The review counted 26, 31 and 3 with its own reading of a title. With the line committed, E stops none of them: by
construction, not by a trial. With the line left out, E is D.

**The granted title, here** (`binding_witness.py`): 163 numbers minted in this repository, all with the granted title at the first commit of
`origin/main` that holds them, 98 with the granted bytes. This repository drafts, so its grants come after the writing.

**A move and its stub in one step**: no landed document of the five projects, in 10,624 edits, had its old text at one
new path and another text at the old one. So the rule stops nobody there, and it was seen in no project.

**What these numbers do not say.** One person sorted the stops. The titles of slips are the review's 149; my script reads
one column of a table whose columns changed. The replay judges landings, not each commit of a branch. A squash was
computed from the merges, not observed: those three projects mix both, and what a squash dropped is gone. The neighbours of
the second count are real documents, and no rebase was run.

## 5. The comparison

| | Closes | Stops wrongly | Cost for who never meets it | Writes in the tree |
|---|---|---|---|---|
| A | all | every edit | a sync for each edit | nothing |
| B | documents with another title | 284, nearly all | none | nothing |
| C | the time before a landing | a mint committed without its line | a line for each grant | one line |
| D | section 6, but for a rebase | 3 % to 22 % of new documents where branches are squashed | none | nothing |
| E | section 6 | 2 additions at most, 4 whole rewrites; a rewrite that also left out the line | a line for each grant | one line |

**The choice: E.** The line is the price: a second path in the commit of each mint, one bump of the schema. If the owner
refuses the line, D with a notice for an addition nothing proves: the authors go free, and `defects.md` 1 and
`defects-2.md` 1 and 5 stay open. If he refuses "nothing kept", a rebase stays green for files too, with a notice.

**What is wrong if the choice is wrong.** Authors forget the line, and learn `tessr relink` as a reflex that proves nothing.
The trial to run: ten mints by someone who did not read this, half of them amended.

## 6. The judged breaks

| Break | Closed by E? | Under `ledger-trust-2` alone (*read*) |
|---|---|---|
| `defects.md` 1, second block; `defects-2.md` 1 and 5 | yes, on the second author's branch, once his clone has the Ledger | open |
| `defects.md` 1, first block | no more: a relink to another path is that contract's, a named choice | open, narrower |
| `defects.md` 2 | under names that hold the number alone, yes; the bare `relink` of an unbound number is that contract's | open |
| `defects-2.md` 2 | merges, yes. A rebase or a squash: files and heading rows, unless a line is kept; **table rows no**, a notice | open |
| `defects-2.md` 3 | an addition in a later commit, yes. In one commit: heading rows as above, **table rows no** | open |
| `defects-2.md` 8 | yes, in one commit too | open |
| `defects.md` 8 | settled there: a place holds one Entry | closed |
| `defects-2.md` 4 | `ADR-draft-4b6ca5-10` of `row-number` | open |

## 7. Rulings to change

**`RUL-13`**, one clause.
- Old: "an exact move is followed because git proves it; nothing else is inferred and no similarity matching is ever used".
- New: "an exact move is followed because git proves it; a document added at a recorded place is the Entry's when its bytes or
  its title equal, whole, what the Ledger granted or what landed there, or when its branch holds the line of the grant; a
  landed document given a new title is another one when no line of its own is left; nothing else is inferred and no
  similarity matching is ever used".

**`RUL-199.3`**: "The comparison of RUL-159's point 4 … stays exact" speaks of the history read before an adoption, and
stays. To add: "Once a number is an Entry's, a document brought back at its place with the same title is that Entry's."

`RUL-153`, as that contract rewords it, already reads titles and descent for drafts: a precedent for the first half.

**Sentences elsewhere**: `ADR-5.2` and `ADR-9`, "whatever its content"; `ADR-5.2`, a relink "while its recorded locator is absent";
the last clause of `ADR-2`'s limit on forks; `ADR-34.2.9`'s table of drafts and what sync deletes; `ADR-26.2.24.7`, one row for
`E-ENTRY-OTHER`; `AC-28`, the words of `E-CITE-PENDING`; `UGD-9.1`, `UG-9.2`, `UG-10`, `UG-20`; `UGD-17.9.2`, "a witness, never the
binding". `UG-6.1` and `UC-4.19` become true.

## 8. The review, point by point

| Points | Answer |
|---|---|
| 1 | "Nothing kept" for files and heading rows; the table row is in the first lines; criterion 4 tests rebase and squash |
| 2 | The line `given`; criterion 3 tests the four ways, hook and commit agreeing |
| 3 | A `next:` of its own, walked in criterion 7: the document goes back under its number |
| 4 | The Entry follows, in one commit too; criterion 6 |
| 5, 11, 14 | The words of the release for files; others for rows and `named`; one finding; `E-CITE-PENDING` without `relink` |
| 6 | An empty title proves nothing, and the line does; the path is printed |
| 7, 16 | A place is read under each commit's configuration; the Horizon and `reused` bound what landed |
| 8, 9 | Drafts and the `map` are the release's; two granted titles prove nothing |
| 10 | The `title` line in the Ledger is dropped |
| 12, 13 | One judgement for every reader, criterion 9; reads in a shallow clone keep today's answer |
| 15 | One order: landed, moved, descended, given |
| 17, 18 | The replay paragraph is dropped; criterion 10 counts calls, and has the branch that is behind |

## 9. What the prototype must prove, and doubts

1. The scripts of section 6 and a rebase, before and after, and the nine criteria, on the code of the release.
2. The cost on this repository and on swift-evolution's 7,708 commits, for a branch that is behind and one that edits.
3. That union merges of `.tessera/moves` with many `given` lines stay clean, and that `sync` empties it.

- **A repository that never runs `tessr sync`** keeps its lines. Harmless to the answers, and untidy.
- **A short document** has few lines of its own: a full rewrite with a new title is easier to reach there.
- **A second author who takes the first one's branch** has his line, and his document too: the merge rule decides.
- **A red with no new commit**, after a fetch, will surprise. It is right.
