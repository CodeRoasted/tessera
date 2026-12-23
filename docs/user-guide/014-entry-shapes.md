# UG-14 — Entry shapes: what each document must hold

An Entry shape says what every document of a Registry must hold: the sections under its title, the labelled lines at
its top, how long it may be, and where it may be cited from. `tessr check` refuses a document that does not fit, and
`tessr mint` writes a new document with every required part, to fill in. A Registry with no shape requires nothing.

In depth: UGD-14 (sections, fields, the baseline, `check --propose`).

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
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml && rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers" && git push -q origin main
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

`enforce = "new"` in the shape judges new documents by all its rules. A document your Default branch already held when
you set it is judged by the shape's caps alone. Its limit is the cap, or the size it had when you set `enforce = "new"`
if that is larger, even for a cap you add later: you can shorten it, and never grow it past that limit. No document is
edited for you.

A move can lengthen an old document, for example by writing a longer relative link. A move that takes it past its limit
is refused: shorten the document first, in its own commit.

## 4. The other keys

| Key | What it does |
|---|---|
| `max_lines` | caps a document's length, or a section's |
| `max_entries` | caps how many documents the Registry holds |
| `cited_from` | lists the registries whose documents may cite this one, with `"unregistered"` for files outside every Registry |
| a field's `value` | `"text"`, `"date"`, `"granted"`, `"enum"` or `"addresses"` |

`tessr check --propose` judges a file's bytes as a commit would, before the file is written.

More: `tessr help setup detect`, `tessr help check`, `tessr explain UC-4.14`, `tessr explain UC-3.20`.
