# ADR-draft-3516c1-1 — A number binds one document: the tree descends from the text the Ledger granted, or a person says so

## 1. Context

A number never goes to two documents (ADR-2). `tessr mint` and `tessr adopt` keep that promise when they grant. In a
Judged tree the document of a number is whatever stands at the recorded place: a file at the path, a row under the key,
"whatever its content" (ADR-5.2). A second document written at that place takes the number with every check green: by
hand while the first one waits on another branch, by a merge that keeps the wrong side, or after a deletion.

The Ledger holds the blob it granted and, for a mint, the title. No judgement reads either. An edit in place is
ordinary, so comparing a document with its granted text at every read would refuse ordinary work.

## 2. Decision

### 2.1. What is compared, and when

A document is one life: it is added, then edited in place, moved exactly, and merged. **An edit never makes another
document. An addition may, and only an addition is compared.**

An active Entry whose recorded place the Judged tree holds is bound when one of these is true, read in this order:

1. **Landed.** The place holds the bytes that the Default branch's commit holds there. No history is read.
2. **Descended.** Going back from the tree through the commits that the Default branch lacks, by the parents that hold
   the place, the walk reaches a commit of the Default branch's history. At a merge whose bytes at the place are one
   parent's, the walk follows that parent alone.
3. **Witnessed.** The walk ends at an addition, and a text it passed has the bytes or the title that the Ledger granted,
   or that the Default branch's history held at that place.
4. **Stated.** The tree's Moves file holds `relink<TAB><id><TAB><the recorded place>` (section 2.4).

Otherwise the document is another one, or one that cannot be told from another. It is refused `E-ENTRY-OTHER` at its
file or row, and it is an Unregistered file or an unregistered row. The Entry reads as it would without it: pending,
unbound, followed or retired.

- **A title is compared whole**, as `tessr status` prints it, without the id lead of a first line. Two titles are equal
  or they are not: nothing is matched by resemblance (RUL-13). An empty title is no evidence.
- **At a merge that meets two lives** and holds neither parent's bytes, the title decides: that of a parent whose life
  is the Entry's binds, any other is refused.
- **A row keyed by its text** (`key = "text"`) is its key: the same words are the same row, and nothing is compared.
- **A staged tree** has `HEAD` for parent and, during a merge, the commits being merged; a working tree, the same.
- **The Default branch is not judged against itself.** What landed is the document. A squash there loses the branch's
  history, and the branch was judged before it.

### 2.2. A moved document goes before a new file at its old path

An Entry whose document git shows moved exactly (ADR-5.2) follows it, even when a later commit adds a file at the
recorded path. That file is refused `E-ENTRY-OTHER`, whatever its title.

### 2.3. A title that belongs to another number

A document whose title changed since the fork from the Default branch is refused `E-ENTRY-OTHER` when three things are
true: it had a title at the fork; its new title is, there, the title of exactly one other Entry of the Registry; and
that Entry no longer has it in the tree. It holds the other Entry's document. This is what a renumbering in place leaves.

### 2.4. What the refusal offers, and `tessr relink`

- **`E-ENTRY-OTHER` names both titles**, the one the Ledger granted or that landed, and the one found. Its `next:` gives
  the new document a number of its own: for a file, the rename and the adoption; for a row, `tessr mint`. It never
  prints `tessr relink`. `tessr explain E-ENTRY-OTHER` gives the other way out, for the author who changed the title
  and the text before the first commit. Obeyed by mistake, the `next:` spends one number and rebinds none.
- **`tessr relink` is the `next:` of an Unregistered file that states a number only on evidence**: the file has the
  bytes or the title that the Ledger granted that Entry, or the last title the Entry had in the tree's history, or it
  stands at a path the Ledger once recorded for it. A file
  that has the last title of another unbound Entry is told to state that Entry's number again. With no evidence, a
  pending Entry's number gives the way out above, and an unbound Entry's gives the named choice of ADR-26.2.24.7.
- **`tessr relink` refuses `E-RELINK-OTHER`** a target with no evidence for a pending Entry, and a target that has the
  title of another Entry, unless the command carries `--force`. It prints both titles.
- **`tessr relink <id> <the recorded place> --force`** states that the document there is the Entry's. Its line is in
  force until the Default branch holds it; then `tessr sync` records the document's bytes and deletes the line.

### 2.5. What the Ledger records

A commit that records adoptions, outside a Ledger's initial commit, holds one line `title <n> <title>` per document it
adopts, beside its `adopt` line. A Ledger that holds no such line is read by the bytes alone. Nothing is rewritten.

### 2.6. Limits

- **A person can state a falsehood.** `--force` on another document moves the number, and the line shows in the review.
- **A tree that skipped the hook and CI** can land another document, which the Default branch then holds as landed. The
  branch that holds the granted text stays bound, and prints a notice that the Default branch holds another one.
- **A document replaced in place in one commit** by another whose title no Entry had reads as a rewrite.
- **Two documents with one title at one number** read as one.

## 3. Why

- **git proves descent.** Whether a branch holds the commit that brought a document is a fact, and no edit changes it.
  The rule asks for evidence only where git shows an addition, so a retitle, a rewrite or a change of status costs
  nothing.
- **The bytes alone would refuse ordinary mints.** An author fills in what `tessr mint` wrote. Of 163 numbers granted in
  this repository by 2026-12-23, 65 landed with other bytes than the granted ones, and all 163 with the granted title.
- **The rate.** Replayed on 2026-12-23 over the whole history of four public projects and of three registries of this
  repository, 11,199 edits in place, the rule stops 5 documents: 4 are other documents, and 1 is a proposal withdrawn
  and rewritten under a new title.
- **The refusal takes the side of the number.** When the tool cannot know, one spent number is the smaller loss.

**What breaks if this is wrong.** Too strict, it stops an author whose title changed between the mint and the first
commit, and `--force` becomes a habit that proves nothing. Too loose, a citation reads another document, in green.

## 4. Consequences

- **`tessr check` reads history for the places a branch changed**, and only for those; a full clone is already required.
- **A branch can turn red without a new commit** when a fetch brings the Ledger that granted its number elsewhere. It
  held a number that was never its own.
- **A retired number stays its document's**: a new row or file at that place is refused.
- **ADR-34.2.9 leaves the row's blob and the tree's history out of the reading of a drafted name.** Names are rows keyed
  by their text, so that reading stands.

## 5. Alternatives rejected

- **Comparing with the granted blob at every read.** It stops each of the 11,199 edits until a sync.
- **Refusing any change of title in place.** It stops 284 retitles in the same histories, nearly all legitimate.
- **A line in the Moves file for every grant.** It needs no title and doubts nothing, but every mint of every repository
  would write one, and a file taken from a branch alone would lose it.
- **A measure of resemblance.** RUL-13 excludes it, and a template makes two new documents alike.
- **Repairing the advice alone.** `tessr relink` would no longer be printed to a second document, but a file or a row
  written at the recorded place needs no advice to take the number.
- **Judging the Default branch too.** A squash of a retitled document would turn it red after its review.

## 6. Acceptance criteria

- AC-draft-3516c1-2 — The second document
- AC-draft-3516c1-3 — Ordinary edits
- AC-draft-3516c1-4 — Merges
- AC-draft-3516c1-5 — After a deletion
- AC-draft-3516c1-6 — After a move
- AC-draft-3516c1-7 — Another number's title
- AC-draft-3516c1-8 — `tessr relink`
- AC-draft-3516c1-9 — The adopted title
- AC-draft-3516c1-10 — The cost
