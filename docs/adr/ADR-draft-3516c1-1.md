# ADR-draft-3516c1-1 — A number binds one document: the tree descends from the text the Ledger granted, or a person says so

## 1. Context

A number never goes to two documents (ADR-2). The acts that give a number keep that promise. In a Judged tree the
document of a number is whatever stands at the recorded place, a file at the path or a row under the key, "whatever its
content" (ADR-5.2). A second document written at that place takes the number with every check green: by hand while the
first one waits on another branch, by a merge or a rebase that keeps the wrong side, or after a deletion.

The Ledger holds the blob it granted and, for a mint, the title. No judgement of a place reads either. An edit in place
is ordinary, so comparing a document with its granted text at every read would refuse ordinary work.

This record decides what a tree reads at a recorded place. It decides nothing of how a number is given, of a drafted
document, whose place is the draft's (ADR-34.2.9), or of a relink to another file.

## 2. Decision

### 2.1. When the place holds the Entry's document

A document is one life: it is added, then edited in place, moved exactly, and merged. The Judged tree is compared with the
Default branch's commit. The place holds the Entry's document when the first of these rules that applies says so:

1. **Landed.** The place holds the bytes that the Default branch's commit holds there. No history is read.
2. **Moved.** git shows the Entry's document moved exactly (ADR-5.2). The Entry follows it, and whatever stands at the old
   path is another document. So it is when one step does both: the text of the place before the step stands, the same
   entry under the move rule's two forms, at one new path, and the place has another text.
3. **Descended.** Going back from the tree through the commits that the Default branch lacks, by the parents that hold
   the place, the walk reaches a commit of the Default branch's history. At a merge whose text there is one parent's, it
   follows that parent alone. The document is the Entry's unless section 2.2 says that its text was replaced.
4. **Given.** The walk ends at an addition. The document is the Entry's when a text the walk passed has the bytes or the
   title that the Ledger granted, or that landed at that place since the grant, or when a tree that the walk passed holds
   the line `given<TAB><id>` (section 2.3).

Otherwise the document is another one, or cannot be told from another. It is refused `E-ENTRY-OTHER` at its file or row,
one finding and no other, and the Entry reads as it would without it: pending, unbound, followed or retired.

- **A place** is the one that ADR-2.2 compares, under full case folding and NFC. In each commit it is read under the
  configuration that the commit holds, so a moved Registry, a new prefix, Row form or storage kind adds nothing.
- **A title** is compared whole, as `tessr status` prints it. An empty title proves nothing. Two grants of one number
  under two titles, which a reset that joins two histories can leave, prove nothing by title.
- **What landed** is read since the Horizon and since the commit that a `reused` number names, never before.
- **A draft that a `map` line names** is the Entry's by ADR-2.2, read before rule 4.
- **A row keyed by its text** is its key, so nothing is compared.
- **A staged tree** has `HEAD` for parent and, during a merge, the commits being merged; a working tree, the same.
- **The Default branch is not judged against itself**: what landed is the document.

### 2.2. A text that was replaced

An edit keeps something of a text, and a rebase or a squash that keeps the wrong side of a conflict keeps nothing: git
shows both as one change of the place. A descended document whose title differs from the one it had where the branch left
the Default branch is another one when either is true:

- **Nothing kept.** The landed text had lines that no other Entry of the Registry had there, and the new text has none of
  them. Lines are compared whole, blanks at their ends removed. Headings do not count, nor does a line that states the
  Entry's own number.
- **Another number's title.** The new title was there the title of exactly one other Entry of the Registry, which no
  longer has it in the tree, and the document's own title there was not empty. A renumbering in place leaves this.

A row of a table is one line, so the first test cannot be made. A table row whose title changed on the branch is bound,
and `tessr check` prints a notice with both titles.

### 2.3. The line `given`

- **Every act that gives a number in a tree writes `given<TAB><id>` in its Moves file**: a mint, an adoption and a
  validation, one line per number. A first Ledger's adoptions write none, since their documents have landed.
- **The line travels with the text**: an amend, a squash of the branch, a rebase and a cherry-pick carry it, whatever
  became of the title. The hook and CI so give one verdict.
- **It proves nothing for a branch that received it.** A line that the Default branch's history holds is inert, and
  `tessr sync` deletes it from the working tree.
- **`tessr relink <id> <the recorded place>`** writes it, for the author whose tree lacks it. `tessr check` says no more
  of that document.

### 2.4. What the refusal says

`E-ENTRY-OTHER` names the number, the title that the Ledger granted or that landed, and the title found; the path where a
title is empty. `tessr explain` gives the relink of section 2.3. The `next:` never does:

| The document | `next:` |
|---|---|
| a file | the words of ADR-26.2.24.7 for a new document: `take <id> out of its name and its first line, then adopt it: tessr adopt <its path> --plan` |
| a file, where the Registry holds only the names of its template | `move its text out of the folder, delete it, then take a number: tessr mint <registry> "<title>"` |
| a row | `move its text out of the file, delete the row, then take a number: tessr mint <registry> "<title>"` |
| one that holds another number's title | `give <the other id> its document back, under its own number, as it stands in <Default branch>` |

A second document so gets a number of its own, and a moved one keeps the number it had. Obeyed by mistake, the first
three spend one number and rebind none.

### 2.5. One judgement for every reader

`check`, the hook, `resolve`, `brief`, `status`, `find`, the graph, the editor, the MCP door, the Prompt hint,
completion, a Scope and an export answer from this one judgement. `tessr adopt` of such a document no longer says that it
already resolves. In a shallow clone, where `check` is refused, a read whose walk leaves the clone answers `bound` as it
does without this rule, with the notice that the history is missing.

### 2.6. Limits

- **A table row replaced on a landed row** passes with a notice.
- **A replacement that keeps a line, or the title**, reads as an edit, and so do two documents with one title.
- **A person can state a falsehood**, with `tessr relink`. The line shows in the review.
- **A tree that skipped the hook and CI** can land another document. The branch that holds the granted text stays bound,
  and prints a notice that the Default branch holds another one.

## 3. Why

- **git proves descent, and the Ledger proves a grant.** Evidence is asked only of an addition or of a changed title.
- **The title alone would stop authors who tidy a branch.** Where a branch is squashed before it lands, the title
  changed since its first commit for 56 of 253 documents of ember's proposals, 33 of 657 of Kubernetes's and 5 of 192 of
  Swift's, on 2026-12-23. The line proves each of them.
- **A replaced text keeps nothing.** Of 173 landed documents retitled in place in five public projects and this
  repository, read on 2026-12-23, 4 kept no line of their own, all in this repository, whose author clears each with one
  command. Another document of the same folder, put in the place of a file, keeps none in 97 cases of 100.
- **The refusal takes the side of the number.** When nothing can tell, one spent number is the smaller loss. ADR-2.2
  chooses the same way for a draft, which takes a new number.

**What breaks if this is wrong.** Too strict, an author is stopped at a rewrite, and `tessr relink` becomes a habit that
proves nothing. Too loose, a Citation reads another document, in green.

## 4. Consequences

- **Each grant adds one line to a commit.** An author who leaves it out is stopped only when the title and the bytes both
  changed before the first commit that git still shows.
- **An older build refuses the line** as one it cannot read, so it comes with a schema bump.
- **A branch can turn red without a new commit** when a fetch brings the Ledger that granted its number elsewhere.
- **A retired number stays its document's**: a new row or file at that place is refused.
- **`tessr check` reads history for the places a branch changed**, and for no other.

## 5. Alternatives rejected

- **Comparing with the granted blob at every read.** It stops every edit until a sync.
- **Refusing any change of title.** It stops 284 retitles in 11,199 edits, nearly all legitimate.
- **A notice in place of each refusal.** A notice in CI is read by nobody, and the number moves in green.
- **Evidence by title alone, with no line.** It writes nothing in the tree, and stops the squashed branches of section 3.
- **The clone that gave the number, as the advice of ADR-26.2.24.7 reads it.** CI is never that clone.
- **A share of common lines, or any measure of resemblance.** RUL-13 excludes it, and it needs a threshold. "None" is a
  fact.
- **Judging the Default branch too.** It would turn red after a review that passed.

## 6. Acceptance criteria

- AC-draft-3516c1-2 — The second document
- AC-draft-3516c1-3 — Ordinary work
- AC-draft-3516c1-4 — Merges and rebases
- AC-draft-3516c1-5 — After a deletion
- AC-draft-3516c1-6 — Beside a moved document
- AC-draft-3516c1-7 — Another number's title
- AC-draft-3516c1-8 — The line `given`
- AC-draft-3516c1-9 — One judgement
- AC-draft-3516c1-10 — The cost
