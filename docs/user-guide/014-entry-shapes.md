# UG-14 — Entry shapes: what each document must hold

An Entry shape says what every document of a Registry must hold: the sections under its title, the labelled lines at
its top, how long it may be, and where it may be cited from. `tessr check` refuses a document that does not fit, and
`tessr mint` writes a new document with every required part, to fill in. A Registry with no shape requires nothing.

In depth: UGD-14 (sections, what the caps count, fields, the baseline, `check --propose`).

## 1. A shape that fits what you have

Ask Tessera which shape your documents already follow: `tessr setup detect` proposes one with `--shape`. On a branch:

Here `docs/decisions` holds three records. Each has a section `Context` and a line `**Status:**`, and two of them a
section `Decision`. The lines the plan would add to `.tessera/registries.toml`:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\n**Status:** accepted\n\n## Context\n\nJobs need a store.\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\n**Status:** accepted\n\n## Context\n\nReads are slow.\n\n## Decision\n\nCache reads.\n' > docs/decisions/DEC-2.md
printf '# DEC-3 — Queue jobs\n\n**Status:** proposed\n\n## Context\n\nJobs pile up.\n' > docs/decisions/DEC-3.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
git switch -q -c shape
-->
<!-- replay: in acme -->
<!-- replay: shows tessr setup detect decisions --shape --plan | grep -E '^\+([^+]|$)' -->

```
$ tessr setup detect decisions --shape --plan | grep -E '^\+([^+]|$)'
+
+[registries.decisions.shape]
+headings = "closed"
+
+[[registries.decisions.shape.sections]]
+title = "Context"
+
+[[registries.decisions.shape.sections]]
+title = "Decision"
+required = false
+
+[[registries.decisions.shape.fields]]
+name = "Status"
```

`Context` is in every record, so it is required. `Decision` is in two of three, so it is proposed with `required =
false`. `Status` is a field, a line `**Status:** <value>` at the top of every record. `headings = "closed"` refuses
any other heading directly under the title.

Run the command without `--plan` to write the shape, then land the configuration.

<!-- replay
tessr setup detect decisions --shape > /dev/null
git add .tessera && git commit -q -m "Shape decisions" && git switch -q main && git merge -q shape && git push -q origin main
-->

## 2. Tightening it

Edit the shape by hand. This makes `Decision` required and `Status` one of three values:

<!-- replay: not run: an excerpt of the configuration the reader edits; the steps below make the same edit -->

```toml
[[registries.decisions.shape.sections]]
title = "Decision"

[[registries.decisions.shape.fields]]
name = "Status"
value = "enum"
values = ["proposed", "accepted", "superseded"]
```

`tessr setup detect decisions --plan` then says what each rule would refuse:

<!-- replay
python3 - <<'PY'
import re
p = ".tessera/registries.toml"
t = open(p).read()
t = t.replace('title = "Decision"\nrequired = false\n', 'title = "Decision"\n')
t = t.replace('name = "Status"\n', 'name = "Status"\nvalue = "enum"\nvalues = ["proposed", "accepted", "superseded"]\n')
open(p, "w").write(t)
PY
-->
<!-- replay: shows tessr setup detect decisions --plan | grep 'shape rule' -->

```
$ tessr setup detect decisions --plan | grep 'shape rule'
  shape rule fields.Status: refuses no entry
  shape rule sections.Context: refuses no entry
  shape rule sections.Decision: refuses DEC-3
  shape rule headings: refuses no entry
```

and, once the configuration has landed, `check` refuses the document that does not fit:

<!-- replay
git add .tessera && git commit -q -m "Tighten the shape" && git push -q origin main
-->
<!-- replay: shows tessr check --tree HEAD 2>&1 | grep -A1 E-SHAPE-SECTION -->

```
$ tessr check --tree HEAD 2>&1 | grep -A1 E-SHAPE-SECTION
tessr: error[E-SHAPE-SECTION]: docs/decisions/DEC-3.md:1:3: DEC-3 lacks the required section Decision; expected a heading of Decision directly below the entry's root, found no such heading.
  next: add the section Decision to DEC-3, in the declared order (Context, Decision)
```

## 3. Requiring more than old documents hold

`enforce = "new"` in the shape asks new documents for more than your old ones hold:

- **A text your Registry held when you set `"new"` is never refused while it is unchanged**, whatever its number or
  place today.
- **An Entry is old when the Registry held it then**: one document alone stated its number, or a document held a text,
  or stood at a place, that its Ledger recorded for it. You can edit an old Entry within the shape's caps (section
  4), or within its size then where that is larger. No other rule judges it.
- **Everything else is new**, and meets the whole shape.

What was held is read on your Default branch, just before the commit that set `"new"`. No document is edited for you.

Some edits of an old document are refused as a new one's, because Tessera no longer finds the old one:

- you moved or renamed a document that had no number, and edited it before its number was granted. In a draft, the number
  is granted when the draft is validated;
- you wrote a new number in its heading or its row;
- its file name states no number, and you had moved it and edited it with no `tessr sync` since, or its Ledger was begun
  again, or a reset released its number and you edited it before you adopted it again;
- its file name states no number, and `tessr check` reads the files alone, as in a copy that has no Ledger.

Put the text back, and it passes. A row that you renumbered has no text to put back, since its text holds the number.
To make a document old, have the Ledger record its old text before you edit: `tessr adopt` if it has no number, else land
a move of its file and run `tessr sync`. Otherwise make the text fit the shape, or declare the shape again: remove it in
one commit of your Default branch, and put it back in the next. Every document that stands there is then old.

Once `tessr sync` has recorded a move, an edit that was refused may pass, and none that passed is refused. A Ledger
reset that joins two histories is an exception. So is a draft, when another clone adopts its file first with another
text, or when it is granted a number that an old file name states.

A document can also pass within the limits of another one:

- a new document written over an old file, adopted at an old name, or moved to an old name once the move is recorded;
- a document adopted from a copy of an old text, or relinked to an old document;
- an old Entry that you had moved and edited before you set `"new"`, when another document stood then at a place it had
  left. Its limit may be smaller than its own size then.

A cap you add later judges old entries too:

- **Under `section_max_bytes`**, the cap applies to each heading's own text, up to the next heading. An old text over
  the cap passes only while it is unchanged. Once you change it, it must meet the cap. With `section_max_bytes = 8000`,
  an old text of 9,000 bytes passes as it is, in another place, or under a new heading of at most 300 bytes. If you
  correct one word in it, the commit is refused until the text holds at most 8,000 bytes: shorten or divide it.
- **Under every other cap**, the limit is the cap, or the size the document had when you set `enforce = "new"` if that
  is larger. You can shorten the document, and never grow it past its limit. With `max_bytes = 8000`, an old document of
  9,000 bytes passes at 8,500 bytes, passes at 9,000 again, and is refused at 9,001.

`tessr registry move`, `tessr registry migrate` and `tessr fix` can change an old document, for example by writing a
longer relative link. A change that takes the document past its limit, or that changes an old text and leaves it over
`section_max_bytes`, is refused. First shorten the document, or bring the text within the cap, in its own commit.

## 4. The other keys

| Key | What it does |
|---|---|
| `max_lines` | caps the lines of a document, or of a declared section with its subsections |
| `max_bytes` | caps the bytes of the same lines |
| `section_max_bytes` | caps the bytes of each heading's own text: the heading and the lines under it, up to the next heading of any level |
| `max_sections` | caps how many headings stand directly under the title |
| `max_entries` | caps how many documents the Registry holds |
| `cited_from` | lists the registries whose documents may cite this one, with `"unregistered"` for files outside every Registry |
| a field's `value` | `"text"`, `"date"`, `"granted"`, `"enum"` or `"addresses"` |

A byte count is the text's size in UTF-8, each line break counted as one byte: `é` is 2 bytes.

The document's title is a heading too, so `section_max_bytes` also caps the text between the title and the next heading.
Here the shape declares `section_max_bytes = 120`, and `DEC-1` gains a second paragraph under `## Decision`:

<!-- replay
python3 - <<'PY'
p = ".tessera/registries.toml"
t = open(p).read()
t = t.replace('[registries.decisions.shape]\n', '[registries.decisions.shape]\nsection_max_bytes = 120\n')
open(p, "w").write(t)
PY
printf '\n## Decision\n\nRun jobs from a queue.\n' >> docs/decisions/DEC-3.md
git add . && git commit -q -m "Cap each heading's own text" && git push -q origin main
-->
<!-- replay
printf '\nA job that fails three times moves to the table dead_jobs, and a person reads it there.\n' >> docs/decisions/DEC-1.md
git add docs/decisions/DEC-1.md
-->
<!-- replay: shows tessr check --tree staged 2>&1 | grep -A1 E-SHAPE-BYTES -->

```
$ tessr check --tree staged 2>&1 | grep -A1 E-SHAPE-BYTES
tessr: error[E-SHAPE-BYTES]: docs/decisions/DEC-1.md:9:4: the own text of "Decision" in DEC-1 holds 125 bytes, over its shape's section_max_bytes; expected at most 120 bytes up to the next heading of any level, found 125 bytes.
  next: shorten "Decision" and the text under it to at most 120 bytes
```

Under `enforce = "new"`, an old text that stays over the cap is refused as soon as you change one word of it (section 3).

Shorten the text, as the `next:` line says, or divide it with headings, which loses no text:

<!-- replay: not run: an excerpt of the document the reader edits; the steps below make the same edit -->

```markdown
## Decision

Store jobs in Postgres.

### Failed jobs

A job that fails three times moves to the table dead_jobs, and a person reads it there.
```

`Decision` now holds 36 bytes and `Failed jobs` 104, so `check` passes the document. If a title or a required
field's line is longer than the cap on its own, raise the cap. `tessr setup detect <registry> --shape --plan` prints the
largest own text your documents hold.

<!-- replay
python3 - <<'PY'
p = "docs/decisions/DEC-1.md"
t = open(p).read()
t = t.replace("\nA job that fails", "\n### Failed jobs\n\nA job that fails")
open(p, "w").write(t)
PY
git add docs/decisions/DEC-1.md
tessr check --tree staged > /dev/null
-->

`tessr check --propose` judges a file's bytes as a commit would, before the file is written.

More: `tessr help setup detect`, `tessr help check`, `tessr explain UC-4.14`, `tessr explain UC-3.20`.
