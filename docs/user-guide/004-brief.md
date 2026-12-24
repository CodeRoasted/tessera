# UG-4 — Brief: what an Address holds

`tessr brief` prints everything your repository declares about one Address or one declared name: its text, what it
cites, every place that cites it, and what the brief leaves out. Run it before you cite a document, before you change
one, or when you need a term's definition. It reads and never writes.

Here the repository holds two decision records and a glossary, `docs/glossary.md`, that declares the name `Cache`:

<!-- replay
cat > build-acme.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
mkdir "$1" && cd "$1" && git init -q -b main
mkdir -p .tessera docs
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Lexicon"' 'files = ["docs/glossary.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' 'aliases = "Aliases"' > .tessera/registries.toml
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n' > docs/glossary.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
SCRIPT
cat > write-acme.sh <<'SCRIPT'
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Cache |  | The read cache that DEC-2 decides. |\n' > docs/glossary.md
printf '# DEC-1 — Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1-use-postgres.md
printf '# DEC-2 — Cache reads\n\n## Decision\n\nReads go through a Cache in front of the database DEC-1.decision chose.\n' > docs/decisions/DEC-2-cache-reads.md
mkdir -p src && printf '# The read cache of DEC-2.\n# Cache entries expire after 30 seconds.\nCACHE_SECONDS = 30\n' > src/cache.py
git add docs src && git commit -q -m "Cache reads" && git push -q origin main
SCRIPT
sh -e build-acme.sh acme
cd acme
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint lexicon "Cache" > /dev/null
sh -e ../write-acme.sh
-->
<!-- replay: in acme -->

```
$ tessr brief DEC-2
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
resolved: address DEC-2
node: DEC-2 "Cache reads" · decisions (Decisions) · docs/decisions/DEC-2-cache-reads.md:1-5 · bound

== text ==
# DEC-2 — Cache reads

## Decision

Reads go through a Cache in front of the database DEC-1.decision chose.

== cites (2) ==
Cache · lexicon · docs/glossary.md:5 · bound
DEC-1.decision "Decision" · decisions · docs/decisions/DEC-1-use-postgres.md:3 · bound

== cited by (2) ==
DEC-2
  docs/glossary.md:5 · not in a numbered document
  src/cache.py:1 · not in a numbered document

== coverage ==
beyond one hop: 0 addresses cited by neighbours, 0 citers of neighbours
equal titles: none
excluded from citation scope: 0 files
```

- The stamp says which tree the brief read, which configuration judged it, and a digest of the ledger heads it read.
- `== text ==` is the document byte for byte, the markdown as written.
- `== cites` lists what the document rests on. Here it cites a declared name, `Cache`, and a section of `DEC-1`.
- `== cited by` lists every place that cites it, each a Citer. Source code counts: a comment that names `DEC-2` is a
  Citer.
- `== coverage` says what lies beyond one hop, so you know what you have not read.

The brief of a retired document names the one that replaced it.

In depth: UGD-4 (how `brief` finds its argument, each block, the text and the JSON).

## 1. What you can ask for

- A document: `tessr brief DEC-2`.
- A section: `tessr brief DEC-2.decision`.
- A declared name: `tessr brief Cache` prints the row that defines it and every line that writes it (UG-12).

To go one hop further, brief a neighbour. When the brief is refused, its `did you mean:` lines name the nearest ids,
each as a command to run.

## 2. A shorter brief

In a code repository a name can be written on hundreds of lines. `--short` outlines the text and counts the
neighbours, then ends with the commands that list them:

```
$ tessr brief DEC-1 --short
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
resolved: address DEC-1
node: DEC-1 "Use Postgres" · decisions (Decisions) · docs/decisions/DEC-1-use-postgres.md:1-5 · bound

== outline (1 section) ==
DEC-1 · Use Postgres · lines 1-5 · 63 bytes
  DEC-1.decision · Decision · lines 3-5 · 37 bytes

== cites (0) ==

== cited by (1) ==
  decisions: 1

== coverage ==
beyond one hop: 0 addresses cited by neighbours, 0 citers of neighbours
equal titles: none
excluded from citation scope: 0 files
list: tessr brief DEC-1 --list cited-by
list: tessr brief DEC-1
```

Run a `list:` line as printed to read one block alone. The outline doubles as a table of the Address of every section,
ready to cite.

A declared name's row has no headings to outline. Its short brief keeps the row and lists what the row cites, each
with its path, its lines and its size, so you know which lines to read next:

```
$ tessr brief Cache --short
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
resolved: name "Cache"
node: Cache · lexicon (Lexicon) · docs/glossary.md:5-5 · bound

== text ==
| Name | Aliases | Meaning |
|---|---|---|
| Cache |  | The read cache that DEC-2 decides. |

== cites (1) ==
  DEC-2 · Cache reads · decisions · docs/decisions/DEC-2-cache-reads.md · lines 1-5 · 110 bytes

== cited by (2) ==
  decisions: 2

== coverage ==
beyond one hop: 1 address cited by neighbours, 2 citers of neighbours
case variants (1)
equal titles: none
excluded from citation scope: 0 files, 0 hold case variants
list: tessr brief Cache --list cited-by
list: tessr brief Cache
```

## 3. Briefing what you are about to commit

A brief describes your working tree unless you say otherwise. `--tree staged` reads what your next commit records,
`--tree default` reads your Default branch as this clone last fetched it, and `--tree HEAD` or `--tree <sha>` reads a
commit. A Citer listed by the staged brief and missing from the default one is a place your change adds.

## 4. Its neighbour, `tessr resolve`

`tessr resolve <address>` answers one narrower question: which file and which lines an Address names.

```
$ tessr resolve DEC-1.decision
DEC-1.decision	docs/decisions/DEC-1-use-postgres.md:3-5	bytes 26-63	bound
stamp: default branch 782b927a36e8 · ledgers c65b6f1e9f59
```

Run it before you write an Address, to be sure it names what you mean.

## 5. Searching a Registry by words

When you do not know the id, `tessr find <registry> <word>…` searches one Registry and prints each passage that holds
every word, inside its Entry: its Address, the kind and depth of the part it stands in, the Entry's state, then its
file and lines.

```
$ tessr find decisions cache
stage filter              entries    parts passages
0     registry decisions        2        4        6  by state: bound 2
4     cache                     1        2        2  any word 2; cache 2
1  DEC-2 · entry · depth 0 · bound · docs/decisions/DEC-2-cache-reads.md:1-1
    # DEC-2 — Cache reads
2  DEC-2.decision · heading · depth 1 · bound · docs/decisions/DEC-2-cache-reads.md:5-5
    Reads go through a Cache in front of the database DEC-1.decision chose.
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
```

The table above the hits counts what each filter kept: Entries, parts and passages. A filter that keeps nothing shows
on its own row, so you see which one to loosen.

When you do not know the Registry either, `tessr find --every-registry <word>…` searches every Registry and ranks the
passages as one list. Every operand is then a word, and each hit names its Registry, so the next query can name it. A
word matches inside longer words: write its stem, as `sign` finds `signs` and `signing`. A retired Entry stays in the answer with its state, and `superseded by`
names what replaced it.

Each layer a Registry declares gives you a filter. `tessr find --plan` lists them for every Registry, and reads no
document:

```
$ tessr find --plan
decisions DEC "Decisions" · durable · directory docs/decisions · 2 entries
declared:
  1 Registry form   {PREFIX}-{n}-{title}.md  ->  --n, --title
  2 Document form   default; no section declared (open)  ->  --section, --heading, --depth, --kind
  3 Entry shape     no field declared; Ledger: state, superseded-by  ->  --where
  4 content         words, or --regex
lexicon TERM "Lexicon" · durable · global docs/glossary.md · 1 entry
declared:
  1 Registry form   table column "Name"  ->  --n, --title
  2 Document form   a row is one node
  3 Entry shape     no field declared; Ledger: state, superseded-by  ->  --where
  4 content         words, or --regex
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
```

- `--n 10..20,35` keeps the Entries of those numbers, and `--title <pattern>` those whose title matches.
- `--section <selector>` keeps a section and everything under it; `--heading <pattern>`, `--depth 1..2` and
  `--kind heading` choose parts by title, depth and kind.
- `--where '<field> <operator> <value>'` keeps the Entries whose declared field holds a value. `state` and
  `superseded-by` are read from the Ledger, so `--where 'state = active'` works in every Registry.
- The words keep the passages that hold all of them; `--any` keeps a passage that holds one, and `--regex <pattern>`
  one a line of which matches. A word in lowercase matches any case, and a word with a capital only its own case.

```
$ tessr find decisions --section decision --where 'state = active' database
stage filter                  entries    parts passages
0     registry decisions            2        4        6  by state: bound 2
2     --section decision            2        2        4
3     --where state = active        2        2        4  not written 0, off shape 0
4     database                      1        1        1  any word 1; database 1
1  DEC-2.decision · heading · depth 1 · bound · docs/decisions/DEC-2-cache-reads.md:5-5
    Reads go through a Cache in front of the database DEC-1.decision chose.
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
```

`tessr find` never guesses. A Registry it does not know, a field the Registry does not declare, a value outside a
field's set: each is refused, and the `next:` line lists what is declared.

```
$ tessr find src cache  # exits 1
tessr: error[E-FIND-REGISTRY]: tessr find: src is a path, and a query reads a registry; expected one declared registry, by its key or its prefix, found "src".
  next: search code and undeclared files with grep; for a registry, name one registry: decisions (DEC), lexicon (TERM)
```

In a fresh clone, the first query fetches the ledgers. A Registry it cannot read, as when you are offline, is named on a
last line, `not read:`, so an answer without hits never hides one.

An answer holds 12 hits unless you ask otherwise, best match first, and at most 3 of one Entry. `--list` prints up to
100 hits, each on one line without its text. `--order address` sorts by Address and leaves out no hit of an Entry. The
lines under a cut answer say how to read on.

An agent reads the same brief and runs the same search through the MCP door (UG-6), and your editor shows the brief
for the id under the cursor (UG-5). `--json` prints either as one object for a script.

More: `tessr help brief`, `tessr help find`, `tessr help resolve`, `tessr explain UC-2.4`, `tessr explain stamp`.
