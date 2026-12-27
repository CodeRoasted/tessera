# UG-12 — Glossaries and declared names

Tessera can check your terms as it checks your ids. A declared name written in your prose is a Citation of its row,
and a name you retire is refused wherever it is still written.

In depth: UGD-12 (rows, the Global registry, how names match and their states).

## 1. Declaring a glossary

A project may have one Global registry, whose entries are names: terms, product names, acronyms. One command declares
it over a markdown file, and creates the file when it does not exist:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
printf '# acme\n\nThe Knowledge base is rebuilt after every fetch. A knowledge base of recipes is something else.\n\n## Knowledge base\n\nEach Knowledge base answers for one repository.\n' > README.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
-->
<!-- replay: in acme -->

```
$ tessr setup declare docs/glossary.md --global
declared the global registry lexicon over docs/glossary.md: prefix TERM, title "Lexicon", names column Name, aliases column Aliases
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -15,3 +15,14 @@
 [registries.decisions.storage]
 kind = "directory"
 path = "docs/decisions"
+
+[global]
+key = "lexicon"
+prefix = "TERM"
+title = "Lexicon"
+files = ["docs/glossary.md"]
+
+[global.rows]
+on = "table"
+column = "Name"
+aliases = "Aliases"
created docs/glossary.md:
| Name | Aliases | Meaning |
|---|---|---|
wrote the working-tree configuration (not committed)
configuration: working tree; declared set from default branch at ba995bfe3e03
next: git add .tessera/registries.toml docs/glossary.md && git commit -m "Declare the global registry" -- .tessera/registries.toml docs/glossary.md && git push origin main
```

Run the `next:` line it prints, which commits the declaration and lands it. Then run `tessr setup converge`, which asks
before it starts the numbers of your names: answer `y` when they are yours to start (UG-1.2). The file holds one table,
one row per name, as section 2 shows.

## 2. Declaring a name

A name is minted like a document. Ask first for the lines it would cite:

<!-- replay
git add . && git commit -q -m "Declare the global registry" && git push -q origin main
tessr setup converge > /dev/null
-->

```
$ tessr mint lexicon "Knowledge base" --plan
would bind into lexicon, row in docs/glossary.md
"Knowledge base" would make 3 citations in 1 file
  README.md:5:4: ## Knowledge base
  README.md:3:5: The Knowledge base is rebuilt after every fetch. A knowledge base of recipes is something else.
  README.md:7:6: Each Knowledge base answers for one repository.
configuration: default branch at 605e30554798
```

Without `--plan`, the mint binds the name, writes its row at the end of the table, and prints the same lines. You
write the meaning in the row and commit the file. `--alias <name>` declares another spelling of the same Entry, and is
repeatable:

```
$ tessr mint lexicon "Knowledge base"
TERM-1	docs/glossary.md
"Knowledge base" makes 3 citations in 1 file
  README.md:5:4: ## Knowledge base
  README.md:3:5: The Knowledge base is rebuilt after every fetch. A knowledge base of recipes is something else.
  README.md:7:6: Each Knowledge base answers for one repository.
$ tessr mint lexicon "Acceptance criteria" --alias AC
TERM-2	docs/glossary.md
"Acceptance criteria" makes 0 citations in 0 files
"AC" makes 0 citations in 0 files
```

<!-- replay
sed -i.orig -e 's/^| Knowledge base |  |  |$/| Knowledge base |  | What Tessera derives from your documents. |/' docs/glossary.md && rm docs/glossary.md.orig
sed -i.orig -e 's/^| Acceptance criteria | AC |  |$/| Acceptance criteria | AC | What a design must prove. |/' docs/glossary.md && rm docs/glossary.md.orig
-->
<!-- replay: shows cat docs/glossary.md -->

```markdown
$ cat docs/glossary.md
| Name | Aliases | Meaning |
|---|---|---|
| Knowledge base |  | What Tessera derives from your documents. |
| Acceptance criteria | AC | What a design must prove. |
```

A name matches in its exact case and as a whole word, which is why `knowledge base` above cites nothing. The longest
declared name wins: `Global registry` never also cites `Registry`. Written as code, a name cites nothing.

## 3. What a declared name gives you

- `tessr brief "Knowledge base"` prints the row that defines it and every line that writes it (UG-4).
- Your editor shows the meaning when you point at the name, and completes it (UG-5).
- The Prompt hint points your agent at the name when a prompt uses it, whatever the case (UG-6).
- `tessr check` refuses a retired name wherever it is still written, once its row no longer declares it.

Judge each name with the preview before you bind it. Every exact use of a declared name becomes an edge of the
graph, and nothing measures a name's precision afterwards. For a common word, declare the unambiguous form ("Medium
severity", not "Medium"), or the capitalised form your prose writes only for the concept ("Ledger", while "a ledger
of costs" stays lowercase). Declare each expansion of an acronym that has two meanings as its own Entry. To make a
case variant cite, add it as an alias.

## 4. Renaming or correcting a name

A name is bound to one Entry for good, as a number is. To rename, retire the old spelling and name the new one as its
successor:

<!-- replay: not run: a synopsis, whose names are the reader's -->

```
tessr retire --name "<old>" --by "<new>"
```

Both then belong to the same Entry. Correct the row, and let `tessr fix name` rewrite the lines that used the old
spelling. The old spelling stays taken.

To bring back a name retired by mistake, first put its row back in the file, then run `tessr ledger restore --name
"<name>" --plan`, then the restore. While no row holds the name, the restore is refused
`E-RESTORE-TREE`. A name given to the wrong Entry cannot move: the right one takes another spelling.

## 5. Other files of rows

The Global registry is one kind of File registry, a Registry whose entries are the rows of one markdown file instead
of one file each. A list of rulings or of tasks (UG-13) fits the other kind. You declare where the rows are, headings
of one level or the rows of a table with one named column, and Tessera numbers them without changing a byte:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.rulings]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2
```

`tessr mint rulings "<title>"` then appends a row. A row of such a Registry is cited by its number, as a document is,
and writing its key in prose cites nothing.

More: `tessr help mint`, `tessr help fix name`, `tessr help setup declare`, `tessr explain UC-2.11`, `tessr explain
UC-6` (questions 8 and 9).
