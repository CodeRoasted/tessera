# UGD-12 — File registries, rows and declared names

In depth for UG-12: how a row is read from a heading or a table, which addresses it has, what the preview of a name
counts, a Registry as an Entry of the Global registry, the matching rules N1 to N8, the states of a name, and what
each command does with a name Citation.

## 1. Rows written as headings

- Every top-level heading of level `rows.level` opens a row. The row runs to the next heading of the same level or a
  shallower one, or to the end of the file (the range rule A17, UGD-8.1). Deeper headings inside it belong to the row.
- Text before the first row belongs to no row: a title, a preamble.
- A heading shallower than `rows.level` after the first row is refused `E-FORM-ROWS`. It would end a row without
  opening one.

A row is numbered when its heading text matches `rows.syntax`, anchored at the start. The text is first reduced to
plain text (step 1 of the slug of a heading, UGD-8.1). `{id}` stands for `<PREFIX>-<n>` of this Registry, with n written
without a
leading zero, and `{title}` for one or more characters. The Row key of a numbered row is its id.

- A syntax with a `{title}` must match the whole text.
- A syntax without one matches the start of the text, and the id must not be followed by a letter, a digit or `_`.
  Under `syntax = "{id}"`, `## WIP-1: done` is the row of `WIP-1`, and `## WIP-1a later` is an unnumbered row.
- `PREFIX` may be one of the Registry's former prefixes (UGD-16.2). After `notes` switches from `NOTE` to `NT`,
  `## NOTE-1 — One` is the row of `NT-1`, still bound by the Ledger's `#NOTE-1`, and so is `## NT-1 — One` once its id
  is rewritten.

Any other row heading is an unnumbered row. Its Row key is the slug of its plain text (steps 2 to 4 of the slug of a
heading, UGD-8.1, under `project.slugs`). It is adopted in file order.

A row heading whose text starts with `<OTHER>-<n>`, where `OTHER` is another Registry's prefix or one of its former
prefixes, is refused `E-FORM-ROWS`: `## DEC-1 follow-up` would read as a row of `DEC`. Write the id after the first
word, `## Follow-up of DEC-1`. It is then an unnumbered row, and `DEC-1` in it is a Citation (UG-8.1). Here is the
adoption once the heading is reworded:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' '' '[registries.risk]' 'prefix = "RISK"' 'title = "Risks"' 'counter_start = 1' '' '[registries.risk.storage]' 'kind = "file"' 'path = "docs/risks.md"' '' '[registries.risk.rows]' 'on = "table"' 'column = "Id"' 'key = "id"' 'title_column = "Risk"' '' '[registries.wip]' 'prefix = "WIP"' 'title = "Work in progress"' 'counter_start = 1' '' '[registries.wip.storage]' 'kind = "file"' 'path = "docs/wip.md"' '' '[registries.wip.rows]' 'on = "heading"' 'level = 2' 'syntax = "{id} — {title}"' > .tessera/registries.toml
printf '# DEC-1 — Use Postgres\n' > docs/decisions/DEC-1.md
printf '# Work in progress\n\n## WIP-1 — Cache reads\n\nStarted.\n' > docs/wip.md
printf '# Risks\n\n| Id | Risk | Owner |\n|---|---|---|\n' > docs/risks.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
tessr setup hooks > /dev/null
printf '\n## Follow-up of DEC-1\n\nRetry on failure.\n' >> docs/wip.md
-->
<!-- replay: in acme -->

```
$ tessr adopt docs/wip.md
adopted WIP-2	docs/wip.md#follow-up-of-dec-1
```

## 2. Rows written as table rows

A row table is a table at the top level of the file, inside no list item and no block quote, whose header row holds
exactly one cell equal to `rows.column`. Every other table belongs to no row and is never judged (UG-12.5).

Each body row of a row table is one Registry row. Its key cell is the cell under the key column, reduced to plain
text by step 1 of the slug of a heading (UGD-8.1), then trimmed. That step removes emphasis markers, drops inline HTML
such as `<a id="x"></a>`, keeps code-span content, resolves escapes, and reads `\|` as a literal `|`, as GFM does.

With `key = "id"`, a key cell equal to `<PREFIX>-<n>` of this Registry makes a numbered row, whose key is the id. Any
other non-empty key cell makes an unnumbered row, whose key is its slug, adoptable as in section 1. With a
`title_column`, Tessera reads the row's title from that column. Changing the title keeps the row bound, since only
the id cell is the key. Use it for a list whose titles change, such as risks:

```
$ tessr mint risk "Vendor lock-in"
RISK-1	docs/risks.md
$ tessr resolve RISK-1
RISK-1	docs/risks.md:5-5	bytes 45-76	bound
stamp: default branch d6929c83331b · ledgers cb5a18410cb2
```

Rewording the `Risk` cell to `Cloud vendor lock-in` leaves `RISK-1` bound, and `tessr check --tree staged` passes.

With `key = "text"`, every row is keyed by the slug of its key cell. Adoption assigns its id in file order,
and the Ledger records it. The key cell's plain text is the row's title.

A row's range is its own line. Its fields are its cells paired with their headers, in column order, and the hover
card shows them (UGD-5). `brief` prints the row once, verbatim, under its own table's header and delimiter rows
(UGD-4).

These are refused:

- an empty key cell: `E-FORM-ROWS`, located at the cell;
- a key cell holding another Registry's id under `key = "id"`: `E-FORM-ROWS`, located at the cell;
- two rows with one key in the file: `E-ADOPT-DUPLICATE` at adoption (`tessr help adopt`), and `E-FORM-ROWS` by
  `check` afterwards. When the key is an id and one row alone has its Entry's title, the message names that row. The
  `next:` then asks whether the other is the same Entry, edited, or a new document (UGD-9.1).

A row with fewer cells than the header is read as GFM reads it, its missing cells empty. A row with more drops the
excess, as GFM does.

Header and body cells are reduced with no link reference definition (section 3): a key cell written `[Ledger][ref]`
is keyed by that literal text.

## 3. Which addresses a row has

A heading row is read in the Registry's Document form, default or declared (UGD-8.1), with the row heading as its root:
`WIP-12.status`, `WIP-12.2`. It is read as its own bytes. A link reference definition outside the row does not apply
inside it, while one inside the row does, so a row's key, title and addresses depend on its own bytes alone. A
renderer such as GitHub's applies the whole file's definitions: keep each row's definitions inside the row.

A table row is one node. `LEX-4` resolves to its line, and no Address resolves inside a table row. A `document` table
on a table-row Registry is refused `E-CONFIG-SEMANTIC` (rule S9, UGD-15).

## 4. What the preview lists before a name is bound

`--plan` prints, for each name to bind, every Citation it would make in the working tree, and writes nothing: no
Ledger commit, no file. Without `--plan` the act prints the same lines in the present tense, after the Address it
bound.

For each name it prints the count, the number of files, and at most 50 of its lines,
`<path>:<line>:<column>: <the line>`, then `and <k> more (--json lists every one)`. `--json` lists every Citation, and
gives the text of a line once (UGD-21.14.9).

It lists three groups of lines first, then the others, each group in path, line and column order:

- the lines touching a hyphen compound, a `-` just before or after the name;
- the lines in a heading;
- the lines opening a sentence: nothing stands before the name in its paragraph but spaces, tabs and a list item's
  marker, or a `.`, `!` or `?` after them.

A homonym sits in those groups when it sits anywhere.

The preview is the name scan `check` runs (section 8), over the working tree as git would commit it, with the names
to bind added to the tree's name set. It is one scan, so the count you see is the count `check` then finds. It counts
the citations in history files (`citations.history`) too, since a history file holds name citations as it holds
addresses.

Every preview, plan and working-tree refusal of a name's commands reads the tree under the configuration
`check --tree worktree` chooses (UGD-7.1), and prints that line. Those commands are `mint`, `adopt`, its row lookup
included, and `retire`. During a declaration, a relocation or a schema bump, that configuration is the working tree's
own. So a name the working tree's configuration refuses, such as the title of a Registry it declares, is refused
`E-NAME-DUPLICATE` before the commit it prepares, never by that commit's `check`.

While the working tree's `.tessera/` is unreadable, each of those commands refuses with the configuration errors of
rule C1 (UGD-7.1), with `--plan` or without it. The number and the names record still come from the Ledger of the
Desired state, the configuration committed on your Default branch (UG-10.3).

## 5. Each Registry as an Entry of the Global registry

Where a project declares a Global registry, a Registry is one of its entries when you give it names. Its `names`
(UGD-15) are its names, and the first is its primary name. Its `description` is its meaning. Its `title` is a display
string, and a name only when `names` lists it. The Global registry's own `title` is no name either. A Registry's
prefix is no name unless `names` lists it, where rule N1 keeps `AC-12` an Address.

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.dec]
prefix = "DEC"
title = "Decisions"
names = ["Decisions", "DR"]
description = "The decision records."
```

A Registry with no `names` is no Entry of the Global registry. A title a global ledger already binds, that `names` no
longer lists, is refused `E-NAME-UNBOUND` at its `title` line. List it in `names` to keep it, with no Ledger act, or
retire it (UG-12.4).

### 5.1. The declaration

A Registry's table in `.tessera/registries.toml` declares its Entry, as a declaring row declares a row's.
`E-NAME-SHAPE`, `E-NAME-DUPLICATE` and `E-NAME-UNREGISTERED` stand at the line that writes the name in `names`. The
registries a tree declares are those of the configuration that judges it (UGD-7.1).

The history pass of section 7 reads every version of `.tessera/registries.toml` too. From each
`[registries.<key>]` table it reads the `names`, and the `title` when the Global registry's Ledger binds that exact
title to the Registry's Entry, whatever the version's schema. A title the Ledger binds to nothing, or to another
Entry, was a display string in every version.

`resolve` and `tessr status <key>` locate the Entry at its `names` line. `brief` prints its description as the node's
text, at the lines that write it, and nothing when it has none. Its Ledger row's Locator is
`.tessera/registries.toml#<key>`, and its blob is the `names` line's.

### 5.2. What the global ledger's creation binds

The global ledger's first commit binds every Registry's names, then every declaring row.

1. It binds each Registry the Default branch's commit declares with names, in key order, to the next number from the
   counter (the counter of the prefix's floor ref, else 0): its `names`, each once.
2. It binds every row the declaring files hold in that commit, in the order of `files`, then of the rows in each
   file, each to the next number, as `tessr adopt <file>` binds a row: its names in the order the row writes them.

A row the tree refuses is not bound: a name the grammar refuses, or one colliding with another row's or a
Registry's. It keeps that finding, and none of its names is `E-NAME-UNREGISTERED`. Once corrected,
`tessr adopt <file>#<name>` binds it.

Only the creation binds rows. A row added once the Ledger exists, and every row of a Declaring file added to `files`
later, is bound by `mint` or `adopt`.

The creation is a function of that commit, authored by Tessera's fixed identity, `Tessera <tessera@invalid>`, so two
clones build the same object. It is attributed to the author of the commit that declared the registries (UGD-17). Its
message gives each name's citations in that commit.

A name the grammar refuses, or colliding with another Registry's, makes convergence refuse to create the Ledger
(`E-NAME-SHAPE`, `E-NAME-DUPLICATE`, at that line). `check` then refuses `E-CHECK-LEDGER`, exit 2, whose `found`
names that refusal. Change the Registry's names first, in a commit of its own.

Before a clone creates the Ledger, `check` judges against this creation's projection on the Judged tree. `--json`
names it under `projected`, the commit convergence will write once the declaration has landed.

Without the Ledger, a name's number is only a count of the rows. A read that needs the number fetches first: `find`,
`tessr status <key>`, `brief` and `resolve`. Offline it is refused `E-CHECK-LEDGER`, whose `next:` names the fetch and
the start of the numbers, and `tessr status <key>` prints `counter unknown (ledgers not fetched)`. Once a fetch found no
Ledger, in Local mode, and on a branch whose declaration has not landed, the read answers with the count, and `tessr
status <key>` lists no number and reads `counter none (no ledger: its numbers here only count the rows)`. `--json` then
lists the Registry under `missing`, and a text that prints a number adds `notice[ledger]`.

`tessr check` fetches too. When that fetch fails, it judges the files alone and says so with `notice[ledger]`: a retired
name then reads as bound. It lists nothing under `missing` for a declaration that has not landed. `tessr kb export` and
`tessr system graph` write no count: they are refused `E-CHECK-LEDGER`.

In JSON, each object that holds a number so counted adds `"uncertain"`, the list of those numbers: `["WORD-1"]`. Never
write one down, nor store it. `check` and your editor then name no name for a number.

In a fork, or when the Ledger was lost, read `tessr explain E-ALLOC-ABSENT` first: it says how to reach the Ledger that
gave the numbers. Only where nobody ever started them does their owner run `tessr setup converge`, or validate the draft
in a tree that drafts, `tessr draft stop --plan`.

Your clone may also hold a Ledger older than the file. When you ask `find` or `tessr status <key>` for a name it does
not hold, the answer leaves the name out and says so, with `notice[ledger]` and, in JSON, `"unregistered"`: the
Registry, the first 20 names, how many `more` there are, and the `next:`, which is `tessr system fetch`, then the
adoption if the name is still unbound. `brief` refuses such a name with the same two steps.

### 5.3. A Registry declared, edited or removed

Such a change is judged with its own configuration (UGD-7.1), and each part has its Ledger act before the commit lands.

| Change | The act before it lands | Without the act |
|---|---|---|
| a Registry added | `tessr adopt .tessera/registries.toml#<name>` | `E-NAME-UNREGISTERED` at each name |
| a name in `names` changed | `tessr retire --name "<old>" --by "<new>"`, then `tessr fix name` of the prose | `E-NAME-UNREGISTERED` for the new, `E-NAME-UNBOUND` for the old, and `E-ENTRY-UNBOUND` when no other name of the Registry declares its Entry, each `next:` naming `tessr retire --name "<old>" --by "<new>" --plan` |
| a title changed, not listed in `names` | none: it is a display string | |
| an alias added to `names` | `tessr adopt .tessera/registries.toml#<alias>` | `E-NAME-UNREGISTERED` |
| an alias removed from `names` | `tessr retire --name "<alias>"`, and the prose rewritten or quoted | `E-NAME-UNBOUND` |
| a description changed | none: it is the Entry's meaning | |
| a Registry removed | `tessr retire <id> --force --now` of its Global entry and of every active Entry of its own, or the same retirements drafted, landed and recorded before the removal (UGD-16.2) | `E-CONVERGE-REMOVED`, naming `tessr retire <id>` of its first active row; `E-ENTRY-UNBOUND` and `E-NAME-UNBOUND` for each active name, each `next:` the restore of the Registry in `.tessera/registries.toml` while your Default branch declares it, else naming `tessr retire <id>` of the Global entry |

A Registry removed while its Ledger, as last fetched, holds an active row is refused `E-CONVERGE-REMOVED` by `check`
(C2, at `.tessera/registries.toml`, naming the rows), as convergence would refuse it once landed (UGD-16.2).

A Registry declared again under its key resumes its Ledger, and does not resume its Entry. A retired name stays
bound to the retired Entry, which it still resolves to, and `adopt` binds nothing for it. List other names in
`names` to give the Registry a new Entry.

`tessr retire <id> --release --force` of its Global entry, run once the working tree no longer declares the Registry,
returns its names to plain words in the removing commit itself. A name retired without it is released later by
`tessr retire --name "<name>" --release`.

### 5.4. `tessr adopt .tessera/registries.toml[#<name>]… [--plan]`

This command binds a Registry's names. `#<name>`, any one of a Registry's names, bound or not, names the Registry.
The file alone names every Registry, in key order.

Its `--plan` previews each name it would bind with the lines it would cite, as UG-12.2 shows. For each Registry that
has a title and no `names`, it prints
`<key>: "<title>" is a display string, no name; list it in names to declare it`, and binds nothing for it.

It reads the registries of the configuration `check --tree worktree` selects. During a declaration that is the
working tree's, named on its configuration line:
`configuration: default branch at <commit>, <key>… as the working tree declares it`. The line names each key the
declaration adds, or whose title, names, description or prefix it edits, as the table of UGD-7.1 lists. Otherwise it
reads the Desired state's.

It binds every name of the Registry no Ledger row binds. It chooses the Entry by the first of these that applies:

1. the Entry its other names are bound to;
2. for a Registry the Desired state declares under the same key, the Entry that declaration is bound to, so a
   Registry whose names changed keeps its number;
3. the next number.

It writes one Ledger commit, attributed and previewed as a row's adoption is (UGD-17). It refuses what a row's
adoption refuses, by the same codes, and two more:

- `E-ADOPT-MISSING` when the configuration it reads declares no Registry holding `<name>`;
- `E-ADOPT-KNOWN` when every name of the named Registry is bound. The whole file writes nothing then.

The commit hook never runs it.

Where the Default branch declares no Global registry, the working tree that declares one gets the plan of the
Ledger's creation, each binding marked `(at ledger creation)`. An apply is refused `E-MINT-REGISTRY`: the creation
binds them once the declaration lands. `tessr adopt <declaring file>[#<name>] --plan` lists the rows the creation
binds the same way, `would bind the row <file>:<line> to <id> (at ledger creation)`. Its apply is refused
`E-MINT-REGISTRY` while the Default branch declares no Global registry.

Where the Global registry's Ledger is not started, the act and its plan are refused `E-ALLOC-ABSENT` (UGD-17.7). Its
creation binds the Desired state's registries, then the act binds the new one.

### 5.5. The Default branch does not change

The act grants a number of the Global registry, which the Default branch declares, and creates no Ledger. The Entry
is pending there until the declaration lands, and convergence creates the new Registry's own Ledger after it.
Two branches declaring registries named alike collide when the second binds (`E-NAME-TAKEN`), never at the merge.

## 6. When a written name is a Citation: N1 to N8

A Citation of a name is an occurrence matched by the conditions N1 to N8 below, in a tracked markdown file of the
Citation scope (UGD-8.2).

The name scope is every line but those of code blocks, HTML blocks, block quotes and the front matter. Inside a line,
it is every character but code spans and link destinations. The name and aliases cells of every declaring row declare
and cite nothing. Headings, table cells and link text are in scope. A file read whole holds no Citation.

| Rule | Condition |
|---|---|
| N1 | No match inside a token the Address lexer recognises (a Citation, a zero-padded lookalike, reported or exempt, or a Provisional id), so `AC-1` is no Citation of a name `AC`. |
| N2 | The code points before and after the match are not word characters. |
| N3 | No match followed by `-` and an ASCII digit (`Engine-2`). |
| N4 | No match with `/` or `\` just before or after it, or followed by `.` and a word character (`tools/Ledger.py`, `Ledger.md`). `Ledger.` ending a sentence and a name holding a dot (`Node.js`) match. |
| N5 | Code points are compared exactly, so `ledger` is no Citation of `Ledger`. |
| N6 | A space of a name matches one or more spaces or tabs, or one line ending with the spaces and tabs around it inside one paragraph or heading, never across a blank line or a block boundary. The Citation is located at its first code point. |
| N7 | At each position the longest name that matches is taken, then the scan resumes after it. A match refused by N1, N2, N3, N4 or an excluded range falls back to the next shorter name at its position. |
| N8 | `'`, `’`, `-` and `.` end a word, so `ubCode's` and `ubCode-based` match and `Ledgers` does not. |

The names matched beside the names to bind are the tree's name set (section 8), so a name inside a longer declared
name keeps its matches. A name's preview counts the citations of that name only.

## 7. The states of a name and of its Entry

`check` judges the declaring files and the registries in every Judged tree, against the global ledger as last
fetched, or the local one. A clone with no global ledger yet judges against its creation on the Judged tree, which
binds every Registry's `names`, then every declaring row (section 5.2). A declaring row cannot be ignored: the ignore
list refuses every `E-NAME-*` code (UGD-7.3).

### 7.1. An Entry

An Entry is bound where a row declares one of its names. It is pending where no version of a Declaring file in the
Judged tree's history declared one of them: it was minted on another branch, which has not landed. Otherwise it is
unbound, and refused `E-ENTRY-UNBOUND`, located at the Declaring file that held its name.

- The `next:` of that refusal, and of each `E-NAME-UNBOUND` of its names, says to restore its declaration. When your
  Default branch does not declare the Entry, it also says to retire it, `tessr retire <id>`.
- For a name changed in a Registry's `names`, the `next:` is the rename's act (section 5.3).

The tree's history is every commit reachable from it, the other side of a merge as much as its first parent. A File
registry row's history differs: it reads first-parent history alone. Beneath a staged or working tree, the history is
every commit reachable from `HEAD` and, during a merge, from each `MERGE_HEAD`, and the staged files count too. So a
merge commit, such as GitHub's default merge of a pull request, hides no declaration from either side.

### 7.2. A name

- A name the Ledger binds `active` that the tree does not declare is pending by the same history, and
  `E-NAME-UNBOUND` otherwise. A name is removed by a Ledger act, never by deleting it.
- A name a declaring row holds that no Ledger row binds is `E-NAME-UNREGISTERED`. It is refused in a staged tree and
  a commit, and allowed in the working tree as an unfinished finding. Its `next:` is the
  `tessr adopt <file>#<name> --plan` that binds it.
- A declaring row holding a `released` name is `E-NAME-RELEASED` when the Default branch's tree no longer declares
  it. While the Default branch's tree declares it too, the release is not in effect in that tree yet, and the name
  reads as a retired name the row still declares (UG-12.4).
- A retired name a row still declares resolves.

### 7.3. The tree's own refusals

In every tree:

- `E-NAME-SHAPE` stands at a name breaking the grammar.
- `E-NAME-DUPLICATE` stands at the second of two rows (in path, then line order) holding colliding names, or names of
  one Entry, and at a row holding names of two entries.

A Registry's names are a row's, located at the line of `.tessera/registries.toml` that writes each, and the
configuration file sorts first. A name refused for its shape or as a duplicate gets no other finding.

### 7.4. Declaring the Global registry

A `[global]` table the Desired state lacks is a declaration, as the table of UGD-7.1 lists. Its tree is judged with its
own configuration, the Global registry as its creation. The creation binds the `names` of every Registry the tree
declares, then every row its declaring files hold (section 5.2). A declaring row in that tree is no finding.

- A row added once the Ledger exists is `E-NAME-UNREGISTERED` in a staged tree or a commit, with
  `next: tessr adopt "<file>#<name>" --plan`.
- `mint` and `adopt` bind no name before `[global]` lands, since they take the Global registry and its Ledger from
  the Desired state.
- Any other configuration change alongside is refused `E-CHECK-DECLARE`, and a schema bump that changes `[global]`
  `E-CHECK-BUMP`.
- Every other change to `[global]` is judged by the Desired state, as every configuration change is.
- A Declaring file moves in three commits, since `files` is a list: add the new path, move the rows, drop the old
  path.

`tessr status` lists the Global registry beside the registries, its path the declaring files.

## 8. What each command does with a name Citation

A name Citation is a row of the one Citation table (UGD-8.2), of the kind `name` beside the kind `address`. The row
holds its file, line and column (of its first code point), the name it matches, the span as written (a span that
crosses a line ending holds it, N6), and the Address of the Entry the name is bound to.

A name Citation gets no identity judgement. It resolves to its Entry's Address by its name alone: it needs no blame,
and no change of a section's title affects it.

### 8.1. A number is no way to cite a name

`check` refuses each `<PREFIX>-<n>` of the Global registry outside markdown code, `E-CITE-NAME-NUMBER`, in every
tree, its former prefixes included. In a file `citations.history` lists, the check lists it under `history` and never
refuses it. The ignore list cannot accept it. The hint, `brief` and the language server's hover show a name by its
name. Their `--json` keeps its `address`, and a command still takes a number as its argument.

### 8.2. The name set

The name set of a Judged tree is what the matcher holds:

- every name its declaring rows declare in a form the grammar admits, less the names the Ledger records as released;
- the Ledger's retired names the tree no longer declares that a version of a Declaring file in its history declared
  (UG-12.4).

A name declared on another branch, not merged, is plain text in this tree: a branch made before a name was minted
holds no Citation of it. A name a row declares that no Ledger row binds is matched, so a shorter name inside it stays
unmatched (N7). It cites no Entry, and is no row of the table.

### 8.3. `check`

`check` judges each name Citation by the rows for names of UGD-7.1. It resolves, unless its name is retired and the
Judged tree no longer declares it. A staged tree or a commit refuses that case `E-CITE-NAME-RETIRED`, naming the
successor the Ledger records, with `next: tessr fix name --plan`.

It lists the name citations of a history file under `history`, each
`{"path", "line", "kind": "name", "address", "span", "resolves", "code"}`, beside its address citations
(`"kind": "address"`).

A name the tree declares and no Ledger row binds is no Citation and no finding of its own. Its row's
`E-NAME-UNREGISTERED` is the one finding (section 7.2), and `brief` of the name answers `E-ENTRY-UNREGISTERED`.

A name Citation's verdict depends on its name's state in the Ledger, on whether the tree declares the name and on
where it stands. So a commit that changes no declaring row changes no verdict outside its own files.
`check --changed`, which the commit hook runs (UGD-7.3), then matches names in the files it judges whole, and reads no
other file's names record. They are the changed files, each file that an ignore item or a debt item names, and each that
becomes a document's or stops being one.

A commit that adds, removes or edits a declaring row changes its Global entry's node. `check --changed` then matches
names in every in-scope markdown file and judges every Citation of that Entry, by name and by Address, wherever it
stands. The commit that removes a retired name from its row is therefore refused at the prose it left unchanged
elsewhere, as the full check refuses it. A finding that was there before stays out (UGD-7.3.2).

No name Citation is refused `E-CITE-FROM`. The Global registry declares no Cite-from policy, and a `[global.shape]`
table is refused `E-CONFIG-SCHEMA`, so a name is never refused for where it is written.

### 8.4. `brief` and the MCP door

`brief` resolves a name and lists name citers under *cited by*, each marked `by name "<span>"` (UGD-4). A Global
entry's coverage lists its case variants. Its cites list the entries the node cites by name beside those it cites by
Address. The MCP door's `brief`, `cites` and `citers` serve the same citers.

### 8.5. The language server

The language server answers hover, definition, references and semantic tokens on a name Citation as on its Entry's
Address (UGD-5). It shows the card and the declaring row's line of the Entry the name is bound to, and the Entry's
citers by Address and by name.

- A name split across a line ending has one range, from its first code point to its last, and one semantic token per
  line it covers, each with the same modifiers. `check` and `brief` still locate it at its first code point.
- References with the declaration included list the declaring row's line first.
- A declared name no Ledger row binds cites nothing, so it gets no token and no reference.
- No name Citation carries the `refused` modifier.

A rename on a name is refused `E-LSP-RENAME` at the cursor,
`"<span>" is a declared name of <address>: a name is never renamed by an edit`, the span shown with each run of
spaces, tabs and line endings as one space. Its `next:` is
`a name changes only by a ledger act, and the language server writes no ledger: tessr retire --name "<name>" --by "<new name>"; then write "<new name>" in the name's row, and rewrite its citations: tessr fix name --plan`.

### 8.6. The Prompt hint

The Prompt hint's name class (UGD-6) matches every name and alias a Global entry's row declares and its Ledger
binds. It uses the hint's own matching, slug tokens in any case, and N1 to N8 do not apply to it.

## 9. The Global registry's addresses

The Global registry's prefix is lexed as every declared prefix is (UGD-8.2), and `check` refuses each
`<PREFIX>-<n>` written outside markdown code (section 8.1).

The commands answer for such an Address as follows:

- `tessr resolve <PREFIX>-<n>` answers the bound Entry located at its declaring row (`kind` `root`, `row` its primary
  name).
- `brief` briefs it, a name and its Address giving one node.
- `tessr status <key>` lists its numbers, each titled by its row's primary name, after the Registry's line: its
  storage `global`, its path the declaring files, and the id form alone.
- `tessr status` lists the Global registry after the registries, under `global registry:`.
- The language server opens a Citation of `<PREFIX>-<n>` at its declaring row.

A field's `cites` (UGD-14) cannot name the Global registry's key, which is refused `E-CONFIG-SCHEMA`: a name is cited
by writing it, never by its number.
