# UG-8 — Citing documents and sections

You write nothing special to cite: the id itself is the Citation. This chapter says what reads as a Citation, how to
point at a section, and what to do when a heading others cite is reworded.

In depth: UGD-8 (the Default form and declared forms, the grammar of a Citation, the identity of cited sections).

## 1. Where an id is a Citation

An id is `<PREFIX>-<n>`, the number without leading zeros: `DEC-12`. A file name may pad the number
(`DEC-012-cache.md`); write an id without padding. By default, `DEC-012` in prose is read as `DEC-12` (UGD-8.2.2).
An id whose prefix no Registry declares, such as `DCE-12` typed for `DEC-12`, is ordinary text, and nothing checks it.

Tessera reads every text file your repository tracks:

| Text | Read as citations |
|---|---|
| a markdown file's prose, headings, tables and link text | yes |
| a markdown file's code: code spans and code blocks | no |
| the destination of a markdown link | no: `check` judges whether the link's target exists |
| source code, YAML, plain text | yes, read whole: a comment that names `DEC-12` cites it |
| a file matched by `citations.exclude` | no |
| a line that a directive takes out (section 7) | no |
| a binary file | no. A `.md` file with a NUL byte is refused, since its citations would be hidden |

So in markdown, an id between backticks is an example. `[DEC-2](docs/decisions/DEC-2-cache-reads.md)` cites `DEC-2`
once, by its text.

## 2. Pointing at a section

An Address is an id, alone or followed by dot-separated segments that name a place inside the document. With nothing
declared, each heading is addressed by its slug and each list item by its position:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\n## Decision\n\n- Store jobs in Postgres.\n- Keep one database per service.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads go through a cache in front of the store DEC-1.decision chose.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
-->
<!-- replay: in acme -->
<!-- replay: shows cat docs/decisions/DEC-1.md -->

```markdown
$ cat docs/decisions/DEC-1.md
# DEC-1 — Use Postgres

## Decision

- Store jobs in Postgres.
- Keep one database per service.
```

`DEC-1.decision` is the section headed "Decision", and `DEC-1.decision.2` the second item of its list. `tessr resolve`
shows what an Address names before you write it. Here `DEC-2` cites `DEC-1.decision`:

```
$ tessr resolve DEC-1.decision
DEC-1.decision	docs/decisions/DEC-1.md:3-6	bytes 26-98	bound
stamp: default branch ce7697570146 · ledgers a4af55a40ffb
```

`tessr brief DEC-1 --short` lists the Address of every section (UG-4).

## 3. Keeping an Address when the heading changes

Give the section an Anchor, an id of your choice in braces at the end of the heading:

<!-- replay: not run: the syntax of an Anchor, written in a heading -->

```markdown
## Decision {#decision}
```

The section is then `DEC-1.decision` wherever it moves and however you reword it. Anchoring a heading with its own
slug changes no existing Citation. On a list item the Anchor comes first: `- {#jobs} Store jobs in Postgres.`

## 4. When a cited heading is reworded or moved

A Citation of a section means the section it named when its line was written. Tessera follows a section's title and
its place. Rewriting the text under the same title changes nothing, and a section nobody cites is never judged.

When Tessera can follow the change, each Citation left behind is refused with its new Address. Here the heading
"Decision" becomes "What we decided", and its text stays:

<!-- replay
sed -i.orig 's/^## Decision$/## What we decided/' docs/decisions/DEC-1.md && rm docs/decisions/DEC-1.md.orig
-->
<!-- replay: shows tessr check 2>&1 | grep -A1 E-CITE-STALE -->

```
$ tessr check 2>&1 | grep -A1 E-CITE-STALE
tessr: error[E-CITE-STALE]: docs/decisions/DEC-2.md:3:48: DEC-1.decision cites "Decision", which your change renames in place to "What we decided" at DEC-1.what-we-decided; expected DEC-1.what-we-decided, found DEC-1.decision.
  next: tessr fix
```

`tessr fix --plan` shows the rewrites, and `tessr fix` writes them. Commit the rewritten files with your change:

```
$ tessr fix
wrote docs/decisions/DEC-2.md (not committed)
fixed: 1 rewritten, 0 left
next: git add docs/decisions/DEC-1.md docs/decisions/DEC-2.md
```

Sometimes nothing tells which section a line means: a section moved twice before you commit, or, in a list of bare ids,
a row added with a repair. `tessr check` then asks, and `tessr fix` leaves the line. Do what the `next:` line says, and
answer all the rows it counts in one edit. Anchored items avoid the question.

`tessr check` compares your files with your last commit, and sees nothing of what you did in between. So make one
change, run `tessr fix`, and commit before the next one. If another section takes the title of the cited one in the same
commit, or in the same merge, of a branch into `main` or of `main` into your branch, the Citation goes with the title, and
nothing is said.

When Tessera cannot follow the change, because you changed the heading and the text in one go, or deleted the section,
you say what happened. Here the heading is reworded and its first item rewritten in the same change:

<!-- replay
git checkout -q -- docs
sed -i.orig -e 's/^## Decision$/## Storage/' -e 's/^- Store jobs in Postgres.$/- Store every job in Postgres./' docs/decisions/DEC-1.md && rm docs/decisions/DEC-1.md.orig
-->
<!-- replay: shows tessr check 2>&1 | grep -A1 E-CITE-IDENTITY -->

```
$ tessr check 2>&1 | grep -A1 E-CITE-IDENTITY
tessr: error[E-CITE-IDENTITY]: docs/decisions/DEC-2.md:3:48: DEC-1.decision cites "Decision"; your change removes it and no section is proven to be it; expected "Decision", found no section at DEC-1.decision.
  next: if the section moved: tessr fix renumber --plan DEC-1.decision=<its new address>; if it was taken out: take this citation out
```

| What happened | Command |
|---|---|
| the section moved, was renamed and rewritten, or was split | `tessr fix renumber --plan <from>=<to>`, then the same without `--plan` |
| the section kept its Address, by an Anchor or a declared label, and was rewritten | `tessr fix confirm --plan <address>`, then the same without `--plan` |
| it was dropped on purpose | `tessr fix renumber <from>=-`; each Citation of it is then refused until its author cites something else |

Here the section is the same one, under a new heading:

```
$ tessr fix renumber DEC-1.decision=DEC-1.storage
--- a/docs/decisions/DEC-2.md
+++ b/docs/decisions/DEC-2.md
@@ -1,3 +1,3 @@
 # DEC-2 — Cache reads
 
-Reads go through a cache in front of the store DEC-1.decision chose.
+Reads go through a cache in front of the store DEC-1.storage chose.
rewrote DEC-1.decision -> DEC-1.storage at docs/decisions/DEC-2.md:3:48
recorded DEC-1.decision -> DEC-1.storage
wrote docs/decisions/DEC-2.md (not committed)
wrote .tessera/moves (not committed)
wrote .tessera/.gitattributes (not committed)
$ tessr check
✓ 0 findings
stamp: worktree ce7697570146, 4 paths differ (4e83be071d35) · default branch ce7697570146 · ledgers a4af55a40ffb
```

Stage what the commands wrote, `.tessera/moves` included, and commit it with your change. When another branch that still
cites the old Address merges yours, the check refuses those citations. If git found no conflict, the refusal comes after
the merge. Run `tessr fix` there.

On a branch, a merge or a squash lands your commits as one step. `tessr fix confirm` writes the line that step needs
beside its own, and when a section your branch renamed needs one, `tessr check --tree staged` prints a
`notice[move]` whose `next:` is `tessr sync`, which writes it (UGD-8.3.4).

## 5. Citing another repository

Each repository has a Scope, its name for the others. Declare the other repository under its Scope in your
configuration (`scopes.<scope>.url`), and cite its documents with that name in front: `acme::DEC-4`. Each repository
keeps its own numbers.

## 6. Addressing your own labels

When your documents number their sections and items themselves, such as `SPEC-1.1.1.D2` for the item `D2.` under the
heading `1.1`, declare a Document form for the Registry, and those labels become the addresses (UG-16).

More: `tessr help resolve`, `tessr help fix`, `tessr help fix renumber`, `tessr help fix confirm`, `tessr explain
UC-2` (questions 2, 3 and 14 to 17), `tessr explain UC-3.4`.

## 7. Taking one line out

A token that reads like an id may be none: a constant in a script, a fixture of a test, a placeholder in a template.
In a markdown file's body a code span says so. Anywhere else, a directive takes one line out of what Tessera reads:

| Directive | The line it takes out |
|---|---|
| `tessr:ignore <reason>` | its own |
| `tessr:ignore-next-line <reason>` | the next line of the file, whatever it holds |

Write it in a comment of the file's language, and in a markdown file in an HTML comment, so that it does not render:

<!-- replay: not run: a line of the reader's own script -->

```python
FIXTURE = "DEC-99"  # tessr:ignore a fixture of the parser's test
```

<!-- replay: not run: a line of the reader's own document -->

```markdown
<!-- tessr:ignore-next-line the old tracker's numbering, quoted -->
The old tracker filed it as DEC-0123.
```

- **A word of its own.** The directive is read with a space, a tab or the edge of the line on each side, in that
  case and no other, outside a markdown file's code. `#tessr:ignore`, `<!--tessr:ignore-->` and a directive between
  quotes are none.
- **Nothing on the line is read.** No Citation, name or link of that line is in `tessr check`, `tessr brief` or the
  editor's answers, and no rewrite changes it. What the line declares stays: an Entry's own id in its title still
  declares the Entry.
- **A reason is required.** Write after the directive, on its line, why the line cites nothing. A directive with no
  reason is refused `E-IGNORE-REASON`. The reason is read by nothing, so it may name the token.
- **A directive that takes nothing out is refused**, `E-IGNORE-UNUSED`: remove it and its reason, since it would take
  out whatever is written there next. A token in its own reason is not taken out: it was never read.
- **Every run counts them.** `tessr check` prints `directives: <n> lines unread in <f> files, <t> tokens on them`
  when the files it reads hold one, and `tessr check --json` lists each with its reason and what it takes out.

A directive acts in the change that writes it. A Citation that is one, whose finding you accept, takes an item of
the ignore list instead (UG-7.3); a whole file of fixtures takes `citations.exclude`.
