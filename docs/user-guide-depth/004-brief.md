# UGD-4 — Brief: lookup, blocks, text and JSON

In depth for UG-4: the order in which `tessr brief` reads its argument, how a refusal chooses its suggestions, the rules
of each block, the exact form of every text line, and the `--json` object.

## 1. Briefing a declared name

`brief` takes one argument: an Address, or a name your project declares. Here you brief the name `Cache`:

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
$ tessr brief Cache
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
resolved: name "Cache"
node: Cache · lexicon (Lexicon) · docs/glossary.md:5-5 · bound

== text ==
| Name | Aliases | Meaning |
|---|---|---|
| Cache |  | The read cache that DEC-2 decides. |

== cites (1) ==
DEC-2 "Cache reads" · decisions · docs/decisions/DEC-2-cache-reads.md:1 · bound

== cited by (2) ==
Cache
  DEC-2 "Cache reads" · docs/decisions/DEC-2-cache-reads.md:1 · by name "Cache"
  DEC-2.decision "Decision" · docs/decisions/DEC-2-cache-reads.md:5 · by name "Cache"

== coverage ==
beyond one hop: 1 address cited by neighbours, 2 citers of neighbours
case variants (1): src/cache.py:1 "cache"
equal titles: none
excluded from citation scope: 0 files, 0 hold case variants
```

- `resolved:` says the argument was read as the declared name `Cache`. A Global entry is shown by its name, never by its
  number. `tessr brief TERM-1`, the number `mint` printed, prints the same brief except for this line, which reads
  `resolved: address TERM-1`.
- The case and the spacing need not match. `tessr brief cache` finds the same Entry, since a name is also compared by
  its slug (UG-8.2).
- `== cited by` lists every line of markdown prose that writes `Cache` in its declared case, each ending
  `· by name "Cache"`.
- Case variants are the lines outside the Entry's own row that write the name in another case. Here that is `cache` in a
  comment of `src/cache.py`, and not the `cache` of the row's own Meaning. A case variant is reported, never refused,
  and cites nothing.

A typo is refused, with the nearest names or addresses to ask for:

```
$ tessr brief Cahce  # exits 1
tessr: error[E-BRIEF-TERM]: Cahce: no name of the global registry lexicon (docs/glossary.md, 1 name bound) is the argument or has its slug "cahce", and the argument is not an address of a declared prefix; expected a name of the global registry lexicon, or an address, found "Cahce".
  did you mean: tessr brief Cache
  next: tessr brief Cache
```

The exit is 1. A suggestion is never run for you. If `Cache` is what you meant, run the command it names, which the
`next:` gives too. No `next:` of a refused brief names a mint, so doing the `next:` first never declares the typo.

## 2. The order in which `brief` reads its argument

`tessr brief <address or name> [--tree <tree>] [--short | --list <block> [--offset <n>]] [--verbose] [--json]`

`brief` tries these in order:

| Order | The argument is | It briefs | Example |
|---|---|---|---|
| 1 | an Address of a declared prefix (UG-8.2) | that node, which must resolve in the Judged tree, the tree `brief` reads (UGD-7.2) | `tessr brief DEC-2.decision` |
| 2 | a name of the Global registry (UG-12), the same name, then a name with the same slug | the Entry the name is bound to | `tessr brief Cache`, `tessr brief cache` |
| 3 | neither | nothing: `E-BRIEF-TERM`, exit 1 | `tessr brief Postgres` |

Step 2 applies only when your project declares a Global registry.

### 2.1. Cases of step 1, an Address

- A Provisional id is an Address. It is the id a draft holds before `tessr sync` gives it its number (UG-3.3). `brief`
  answers the draft that states it in the Judged tree.
- An Address in a Former prefix (UGD-16.2) is refused `E-RESOLVE-ADDRESS`. Its `next:` names the brief of its rewrite, such
  as `next: DEC is a former prefix of registry decisions: tessr brief DR-1`.
- An Address in a prefix no Registry declares is refused `E-RESOLVE-ADDRESS`, by `brief`, `resolve` and the MCP door
  alike. Its `next:` names the declaration, `tessr setup declare <folder> --prefix <prefix>`. `<folder>` is filled when
  exactly one folder of your Default branch, as this clone last fetched it, holds numbered names that state that prefix.
  Those are the folders `tessr init` would find (UG-2.1). Otherwise it is left as `<folder>`.
- Text that is no Address under any prefix, such as `DEC 6`, is read as a name (step 2), and refused `E-BRIEF-TERM` when
  it is none. `resolve` refuses it `E-RESOLVE-ADDRESS`, as text that does not parse.
- An Address of a Registry whose Ledger is absent is read against its projection, as `check` judges it (UGD-7.1.19).
  Where the projection does not decide everything, `brief` is refused `E-CHECK-LEDGER`, exit 2, with the `found` and
  the `next:` `check` gives; where nothing shows the ledgers were fetched (the MCP door, a failed fetch), its `next:` is
  `tessr system fetch && tessr brief <address>`.
- An Address written in the wrong case is no Address, since step 1 reads declared prefixes only. `tessr brief dec-2` is
  refused `E-BRIEF-TERM`, and suggests `DEC-2`.
- An argument padded with zeros, `DEC-001` where `DEC` is a declared prefix, is read as `check` reads it, under its
  Registry's cite policy (UGD-8.2), never as a name.
  - Under `cite_policy = "strict"`, `brief` and `resolve` refuse it `E-RESOLVE-ADDRESS`,
    `DEC-001 reads as DEC-1 but for the zeros of its number`. Its `did you mean:` line names the brief of the Entry it
    reads as. The line under it gives that Entry's title, and its state when it is retired, removed or released.
  - Under `relaxed`, the default, it is the Address `DEC-1`, and the answer names it unpadded:

```
$ tessr brief DEC-001
stamp: worktree 782b927a36e8 · default branch 782b927a36e8 · ledgers c65b6f1e9f59
resolved: address DEC-1
node: DEC-1 "Use Postgres" · decisions (Decisions) · docs/decisions/DEC-1-use-postgres.md:1-5 · bound

== text ==
# DEC-1 — Use Postgres

## Decision

Store jobs in Postgres.

== cites (0) ==

== cited by (1) ==
DEC-1.decision
  DEC-2.decision "Decision" · docs/decisions/DEC-2-cache-reads.md:5

== coverage ==
beyond one hop: 0 addresses cited by neighbours, 0 citers of neighbours
equal titles: none
excluded from citation scope: 0 files
```

### 2.2. Cases of step 2, a name

- A retired name resolves while a row or the tree's history declares it. The node is its Entry, which may be bound. The
  name's own state ends the `resolved:` line: `resolved: name "<name>" · retired · succeeded by "<successor>"`.
- A title is never a name. `tessr brief Postgres` is refused, although `DEC-1`'s title holds the word. An Entry whose
  title has the argument's slug is a suggestion of the refusal, never an answer.
- A name that no Ledger row binds has no Address yet. It is refused `E-ENTRY-UNREGISTERED`, and its `next:` names
  `tessr system fetch`, then, if it is still refused, `tessr adopt <file>#<name> --plan` (UG-12.2).

### 2.3. An argument no step finds

It is refused `E-BRIEF-TERM` (`tessr explain E-BRIEF-TERM`). Its `next:` depends on the case:

| Case | `next:` |
|---|---|
| one suggestion | its brief, `tessr brief <address>`. The example of section 1 prints `next: tessr brief Cache` |
| several suggestions | `next: run the did you mean line that names what you meant` |
| no suggestion | `next: list the declared names: tessr status <key>`, where `<key>` is the Global registry's |
| no Global registry declared | `next: brief an address, or declare a [global] table in .tessera/registries.toml` |
| the argument is an error code (`E-` and the rest), or a word of `tessr`'s own output that `tessr explain` defines | it hands the word over, as in `tessr explain E-CITE-IDENTITY`, in place of the list of names or the declaration. Such a word is no word of your project |

## 3. What a refusal suggests

A refusal of `brief` or of `tessr resolve` that has candidates adds one `did you mean:` line per suggestion before
`next:`.

- Each line is the command to run and nothing after it, so the item runs as typed or pasted (UG-20.1).
- The line under it holds the node's title in double quotes, and nothing else of the node.
- A retired number's line adds `(retired)`, or `(retired; superseded by <address>)` when the Ledger names its successor
  (UG-9.3).
- At most 5 suggestions are printed, nearest first.
- A refusal with no candidate prints no such line.
- The exit stays 1.

How the suggestions are chosen:

| Refusal | Candidates | Near when |
|---|---|---|
| `E-RESOLVE-UNKNOWN` | the Registry's allocated numbers that resolve or are retired; for the Global registry, its bound or retired numbers, titled by their row's primary name | Damerau-Levenshtein distance 1 on the digit string; ordered by numeric distance, then number |
| `E-RESOLVE-SECTION` | the Entry's descendants (none for a Global entry, a declaring row) | a title read as labelled by the argument's last segment, its slug, the Entry's id lead removed, beginning with that segment case-folded, then `-` or its end (`## DEC-6.D1 — Keep the index` for `D1`, never `D10`), the shorter slug first; then a title slug equal to the segment's; then the last segment at distance 1 from the argument's, a segment holding a letter never so matched to a segment of digits alone, a list position or a duplicate suffix; when none is, the Entry's top-level sections in document order |
| `E-RESOLVE-ADDRESS` | the declared prefixes, the argument's number and sections kept, when that Address (or a node equal to it under case folding) resolves | equal under case folding, or at distance 1 once case-folded |
| `E-BRIEF-TERM` | the global entries, bound or retired, by every name and alias of the Judged tree's name set (UGD-12), each Entry once, by its nearest name, titled by its primary name; entries whose title slug equals the argument's slug; and `E-RESOLVE-ADDRESS`'s candidates for the same argument | slug distance at most 1 (a slug of up to 5 code points) or 2 (longer), or one slug's hyphen-separated tokens contained in the other's; for an argument shaped `<prefix>-<n>[.<sections>]`, `E-RESOLVE-ADDRESS`'s rule |

Nearest first means a case-folded equal Address before an equal title, an equal title before a distance, and a distance
before contained tokens. Ties are broken by Address in UTF-8 byte order.

The distance is the unrestricted Damerau-Levenshtein distance over the code points of slugs. The slugs are made by the
pinned slug and case-folding functions, so the distance is the same on every Python release.

## 4. The blocks of a brief

A brief prints its blocks in this order. Read the node line and `== cited by ==` first: they say what the node is, and
who relies on it.

| Block | What it holds |
|---|---|
| the node line | the node's Address, title, Registry key and title, path and line range, and state (UGD-9) |
| `== text ==` | the node's full text, the bytes of its range (UG-8.2); for a table row, its table's header and delimiter rows, then its line |
| `== cites (n) ==` | every Citation inside the node, by Address or by name, and every link edge from it, once per Address, in order of first occurrence |
| `== cited by (n) ==` | every Citation of the node or of an Address inside it, and every link edge to them, grouped by the Address cited |
| `== cited from outside its cite-from policy (n) ==` | for an Entry whose Registry has a Cite-from policy, the places its entries may be cited from (UG-14.4), the citers that policy does not allow; a Temporary registry has one by default (UGD-13); printed only when there are any |
| `== coverage ==` | what the brief does not contain, as counts and locations |

### 4.1. Titles

- An Entry document's title is its root title heading on one line, less the `<id> — ` lead that `tessr mint` writes. The
  heading of an adopted document is kept whole.
- A section's title is its heading.
- A row's title is its key cell.

### 4.2. The text block, and quoting a brief

Every line of `== text ==` is a line of the file, byte for byte, with its line ending as the file has it: LF, CR LF or
CR. An LF follows a line that has no LF of its own. So any excerpt of the node is found in its byte range. One exception
holds for every node: a byte sequence that is not valid UTF-8 is printed as U+FFFD.

For a table row, the header and delimiter rows are those of the table that holds the row, never the first table of the
file nor the last. Each of the three lines is the file's line, byte for byte. Only the row's own line is the node, so
quote the node from that line.

### 4.3. Cites

A cited node's state is `bound` or `retired`. A Citation that leads nowhere cannot reach the brief of a tree `check`
passes. In any other tree, it is printed with its error code.

A link edge is a relative markdown link whose destination lands on another Entry's document: on the Entry, or with a
fragment that is a heading's anchor, on the node that heading declares (UGD-8). It is no Citation: `check` gives it the
two findings of links and no other, and the Cite-from policy does not judge it. It is listed whether or not `check`
judges links in its file. A link inside the Entry it lands on is no edge, nor is a link whose own text cites that
Entry, which is listed once, as that Citation. A reference definition is one edge, at its own line.

### 4.4. Cited by

- The node's own Address comes first, then the addresses under it in document order.
- Under each, the citers are sorted by path, then line.
- A Citer is the smallest node that holds the Citation.
- A Citation written as a declared name ends `· by name "<span>"` (UGD-12). Each run of spaces, tabs and line endings in
  the span is shown as one space.
- A link edge ends `· link`.
- A Citation or a link edge in a record file ends `· history` (UGD-8.2).
- A line that cites a node by Address and by name is listed twice.

### 4.5. Coverage

The neighbours are the nodes the brief lists under `cites` and `cited by`.

| Line | Printed for | What it counts or lists |
|---|---|---|
| `beyond one hop` | every brief | the addresses the neighbours cite, and the citers of the neighbours, that are not in the brief |
| `case variants` | a Global entry | every line outside the node that writes one of the Entry's names in another case, such as `ledger` or `LEDGER` for `Ledger` (UGD-12); a line that cites the Entry, by its Address or by a name, is a Citer, never also a case variant |
| `equal titles` | every brief | the entries whose title has the node's title's slug, the node excluded; reported, never followed |
| `excluded from citation scope` | every brief | the files outside the Citation scope (UGD-8.2), and, for a Global entry, how many of them hold case variants |

- Case variants are searched in every tracked regular file of the Judged tree, markdown code included, except
  `.tessera/` and the files git deems binary.
- A case-variant line inside a neighbour ends `(in <address>)`, the smallest neighbour that holds it. A line in a file
  outside the Citation scope ends `(excluded)`.
- A whole word is one that no word character precedes or follows. A word character is `_`, or a letter, a mark or a
  number of the Unicode 15.0 table, whatever your Python release. A mark counts, so that a decomposed accent continues
  its word.
- The text lists at most 50 locations per coverage line, sorted, then `and <k> more (--json lists every one)`.

## 5. A retired or removed node

Its brief prints its state on the node line, lists its citers, and prints its last text, marked. Where the text comes
from depends on what the tree still holds.

A retired file still at its recorded path, or a retired row its file still holds, which no commit has deleted since: the
brief prints its text from the tree, under `== text (retired) ==`, and its cites.

A node the tree no longer holds: the brief prints its text where the tree's history last held it, and no cites.

- Its head is `== last text, commit <sha12> (retired) ==`.
- For a removed Entry the head is `== last text, commit <sha12> (removed by <sha12>) ==`, and the text is that of the
  commit before the one that removed it. A removed Entry ended by leaving its file, without `tessr retire` (UGD-13).
- Read from the index, the head says `index` in place of `commit <sha12>`. A removal not yet committed says `(removed)`.
- A retired Entry whose file or row was deleted counts as gone even when its path or key holds something again: a row
  minted again under the same key, or another Entry's file moved onto the path. The brief prints the Entry's own last
  text, from the commit before the newest one that deleted it, never the bytes that took its place. With no such state,
  it prints no text.

Past a shallow clone's boundary: the brief prints the line
`last text: needs history this shallow clone lacks (git fetch --unshallow)`, and no text.
With `--json`, and in the MCP door's `brief`, `node.text` is `null` there. Where Tessera
refuses root the remote that this command would contact (`E-ENGINE-UNREACHABLE`, UGD-20), `node.next` holds what root is
to do in its place, and the printed line shows it. No other answer holds `node.next`.

The brief of a removed Entry's Address with segments, `TK-1.notes`, reads as a retired Entry's does: a task may cite a
closed task's section, and its brief answers. `resolve` of either still refuses `E-RESOLVE-REMOVED`.

When the Ledger names a successor, the node line is followed by the chain, one `superseded by:` line per hop, and
`next: tessr brief <last>` (UG-9.3). Here `DEC-1`'s file was removed with `git rm`, so its last text is the one `HEAD`
holds:

<!-- replay
tessr mint decisions "Use SQLite" > /dev/null
printf '# DEC-3 — Use SQLite\n\n## Decision\n\nStore jobs in SQLite.\n' > docs/decisions/DEC-3-use-sqlite.md
git add docs && git commit -q -m "Use SQLite" && git push -q origin main
git rm -q docs/decisions/DEC-1-use-postgres.md
-->

```
$ tessr retire DEC-1 --by DEC-3 --reason "SQLite replaces Postgres" --now
DEC-1	retired	SQLite replaces Postgres	(superseded by DEC-3)
$ tessr brief DEC-1
stamp: worktree f134e37e408a, 1 path differs (e2fa28a8b903) · default branch f134e37e408a · ledgers 1d1eab8a3b5a
resolved: address DEC-1
node: DEC-1 · decisions (Decisions) · no file in this tree · retired
superseded by: DEC-3 "Use SQLite" · bound
next: tessr brief DEC-3

== last text, commit f134e37e408a (retired) ==
# DEC-1 — Use Postgres

## Decision

Store jobs in Postgres.

== cites (0) ==

== cited by (1) ==
DEC-1.decision
  DEC-2.decision "Decision" · docs/decisions/DEC-2-cache-reads.md:5

== coverage ==
beyond one hop: 0 addresses cited by neighbours, 0 citers of neighbours
equal titles: none
excluded from citation scope: 0 files
```

`DEC-2.decision` still cites `DEC-1.decision`. It resolves, and it is the line to review.

## 6. The text output, line by line

| Line | Form |
|---|---|
| stamp | `stamp: <tree> · <configuration> · ledgers <12 hex>` (UGD-7.2) |
| resolution | `resolved: address <address>`, or `resolved: name "<name>"`; a name the tree does not read active ends with its state, ` · retired`, ` · released` or ` · restored from <state>`, then ` · succeeded by "<name>"` when its successor is recorded |
| node | `node: <address> "<title>" · <registry> (<registry title>) · <path>:<first line>-<last line> · <state>`; a retired or removed node has no title and no lines, and `no file in this tree` in place of the path when its document is gone; a Global entry's has its primary name in place of `<address> "<title>"` |
| successor | `superseded by: <address> "<title>" · <state>`, one per hop, then `next: tessr brief <last>` |
| a cited node | `<address> "<title>" · <registry> · <path>:<line> · <state>`; a Global entry's, `<primary name> · <registry> · <path>:<line> · <state>` |
| a cited Address | `<address>`, or a Global entry's primary name, alone on its line, under `== cited by` |
| a Citer that is an Entry | two spaces, then `<address> "<title>" · <path>:<line>` |
| any other Citer, a row of the Global registry's Declaring file included | two spaces, then `<path>:<line> · not in a numbered document` |
| an outlined node of `--short` | `<address> · <title> · lines <a>-<b> · <n> bytes`, two more spaces of indent per level below the node (UG-4.2) |
| a count of `--short` | two spaces, then `<registry>: <count>`, or `not in a numbered document: <count>` (UG-4.2) |
| a row's cited node under `--short` | two spaces, then `<address> · <title> · <registry> · <path> · lines <a>-<b> · <n> bytes`, the ranges `tessr resolve` gives; a node given no range, retired or removed, `<address> · <title> · <registry> · <state>`; a node the tree shows no title for, with none; an Address that does not resolve, `<address> · <code>` (UG-4.2) |
| `--short`'s last lines | `list: tessr brief <address> --list <block>`, then `list: tessr brief <address>` (UG-4.2) |

With `--verbose`, the stamp is printed in full, its three lines in place of its one:

| Line | Form |
|---|---|
| coordinate | `coordinate: <tree>` (UGD-7.2) |
| configuration | `configuration: default branch at <12 hex>`, the configuration that judged the tree (UGD-7.1), followed by `; your working tree's .tessera/registries.toml differs, and takes effect once it lands on <default branch>` when that file of your working tree differs from that commit's. A changed `.tessera/registries.toml` is named; a changed `.tessera/ignore.toml` is not. When the Judged tree's own configuration judged it, its part as the stamp writes it: `configuration: staged (declares notes)` |
| ledgers | `ledgers: <12 hex>`, the digest of the ledger heads the brief read (UGD-7.2), followed by ` (fetched by this run)` when `brief` fetched them. `brief` prints the digest alone, where `tessr check --verbose` lists each head on its line |

The blocks are separated by one empty line, and printed in the order of section 4. The separator `·` is U+00B7. The text
is UTF-8, with LF line endings between lines.

## 7. The `--json` output

`--json` prints the Tessera engine's response unchanged. The MCP door's `brief` tool answers the same JSON, with no
bound on a table row's `node.text` and `node.table_header` (UGD-6).

<!-- replay: not run: the shape of the answer, its fields written without their values -->

```
{"coordinate", "configuration", "ledger_digest", "fetched", "engine_version",
 "resolved": {"argument", "by", "address", "row", "name"?, "name_state"?},
 "node": {"address", "entry", "title", "registry", "registry_title", "path", "lines", "state", "table_header",
          "text", "text_from"?, "removed_by"?, "superseded_by"?},
 "cites": [{"address", "entry", "title", "registry", "path", "line", "state", "code"}],
 "cited_by": [{"address", "entry", "citers": [{"path", "line", "address", "entry", "title", "registry", "kind",
                                               "span"?, "outside_policy", "history"}]}],
 "coverage": {"beyond": {"addresses", "citers"}, "case_variants", "equal_titles",
              "excluded": {"files", "mentioning"}}}
```

| Field | Value |
|---|---|
| `coordinate` | `{"tree", "head", "differ", "digest"}`: the stamp of UGD-7.2 as fields, `digest` `null` when no path differs |
| `configuration` | the configuration that judged the tree (UGD-7.1) |
| `ledger_digest` | the 12 hex digits of the stamp's ledgers part: the first of the SHA-256 of one line `<key>\t<head>\n` per Ledger the configuration declares, in key order by bytes, `<head>` the head the brief read, empty when the clone's view holds none |
| `fetched` | `"run"` when this run fetched the ledgers, `"earlier"` where the stamp says `fetched earlier` (UGD-7.2), else `null` |
| `unread_files` | the files Tessera failed to read, which `notice[unread]` names (UGD-20.2), each `{"path", "commit", "reason"}`, present only when there is one (UGD-21.13) |
| `engine_version` | the engine's version (UGD-21) |
| `resolved.by` | `address`, or `name` (with `name`, the name matched) |
| `entry` | in `node`, in each item of `cites` and in each group of `cited_by` and each of its citers: the Address of the Entry of the node the item names by `address`, equal to `address` when that node is an Entry, `null` where the item names no node, as a dangling Citation's item or a citer outside every Entry. A reader cites it as it cites an Address the brief returned, never one it derived by cutting a section's labels |
| `resolved.name_state` | for a name the tree does not read active, `{"state", "successor", "restored_from"}`: the state the names record holds, its successor, `null` when none is recorded, and for a name whose restore is not in effect in the tree, the state the tree reads it in, else `null` (UG-9.6); absent for an active name |
| `node.lines` | `[first, last]`, 1-based; `null` for a retired node |
| `node.text` | the bytes of the node's range; for a table row, its line. For a retired or removed node, the bytes of its range where it last stood: in the Judged tree, else in the newest state of that tree's history that holds its Locator (the index, then the first-parent commits; for a removed node, the first parent of the removing commit); `null` past a shallow boundary; `""` when no state of that history holds the node's own range. Its cites are listed only for a text read from the tree; its citers always |
| `node.text_from` | for a retired or removed node, the commit its text was read from, or `index`; `null` for the tree's own bytes, and past a shallow boundary |
| `node.removed_by` | for a removed node, the commit that removed it, which its text head names; `null` while the removal is not committed |
| `node.table_header` | for a table row, `{"lines": [h, h + 1], "text"}`: its table's header and delimiter rows and their bytes with their line endings; `null` for every other node and for a retired row |
| `node.superseded_by` | for a retired node whose Ledger names a successor, the chain, one `{"address", "title", "state"}` per hop |
| `cites[].code` | `null`, or the error code of a Citation that leads nowhere |
| a Citer's `kind` | `address`, `name` or `link`; a name Citer carries `span`, exactly as written, a line ending included |
| a Citer's `address`, `title` | `null` for a Citer outside every Registry |
| `registry`, on every item of `cites` and every Citer | the key of the Registry whose Entry it is, the Global registry's for a name; `null` for a file of no Registry |
| a Citer's `outside_policy` | `true` for a Citer the cited Entry's Cite-from policy does not allow (UGD-13) |
| a Citer's `history` | `true` for a Citation in a record file (UGD-8.2) |
| `coverage.case_variants` | `[{"path", "line", "excluded", "in", "spans"}]`; `null` for a node that is no Global entry |
| `coverage.equal_titles` | `[{"address", "title", "path"}]` |

A table row's JSON carries its text once, as `node.text` and `node.table_header`. No field holds its cells. To read each
cell under its header, split the row's line by GFM's cell rules, `\|` being an escaped pipe.

### 7.1. With `--short`

- The node of an outlined text holds `outline` in place of `text`: one
  `{"address", "title", "depth", "lines": [a, b], "bytes": [start, end]}` per line of the outline, in its order. `depth`
  is 0 for the node. `lines` and `bytes` are the ranges `tessr resolve` gives.
- `coverage.case_variants` and `coverage.equal_titles` are counts. `case_variants` stays `null` for a node that is no
  Global entry.
- `cites` and `cited_by` are replaced by `{"total", "counts": [{"registry", "count"}]}`, the counts in the text's order,
  `null` for no Registry. `cited_by` counts the citers within the cited Entry's Cite-from policy alone.
  `outside_policy`, in the same shape, counts the others.
- A row's `cites` (a Global entry's, or a File registry's table row) stay a list, in the row's order, its own Address
  left out: one `{"address", "title", "registry", "state", "path", "lines": [a, b], "bytes": [start, end]}` per cited
  node, `lines` and `bytes` the ranges `tessr resolve` gives, and absent from a node given no range. An Address that does
  not resolve keeps its `code`, and a foreign one its `scope`. No `list` command lists a row's cites.
- `list` holds the `list:` commands, in order. Each names the node by its Address, a Global entry's number included, as
  a program passes back what an answer gave it: `"tessr brief TERM-1 --list cites"` for `Cache`.

### 7.2. A page of `--list`

A page of `--list` answers `{"coordinate", "configuration", "ledger_digest", "fetched", "engine_version", "node"}`, with
the node's line fields alone, and:

- the page's items under `cites`, `cited_by` or `outside_policy`, each Citer carrying `cited`, the Address it cites;
- `page`: `{"field", "total", "offset", "next_offset"}`, where `next_offset` is `null` on the last page.

### 7.3. A refusal

A refusal's JSON adds `suggestions` to its error, one `{"argument", "address", "title", "why", "name"?}` per item.
`name` is a Global entry's primary name, which the text's suggestion names:

```
$ tessr brief Cahce --json  # exits 1
{"coordinate":"f134e37e408a2d60425664946afb5f379674a1b9","engine_version":"<version>","error":{"code":"E-BRIEF-TERM","expected":"a name of the global registry lexicon, or an address","found":"\"Cahce\"","location":"Cahce","message":"no name of the global registry lexicon (docs/glossary.md, 1 name bound) is the argument or has its slug \"cahce\", and the argument is not an address of a declared prefix","next":"tessr brief Cache","suggestions":[{"address":"TERM-1","argument":"Cahce","name":"Cache","title":"Cache","why":"distance 1"}]},"exit":1}
```

- `coordinate` is a refusal's (UGD-21): the Default branch's commit the Desired state was read from, as text, and not
  the object of the table above.
- `argument` is the refused argument.
- `title` is `null` for a retired Entry whose document is gone.
- `why` is `distance <d>`, `case`, `label`, `title`, `tokens` or `top-level section`, followed by `; retired` for a
  retired number.
- A retired suggestion whose Ledger names its successor adds `superseded_by`, the chain (UG-9.3).
- A refusal with no candidate has no `suggestions` key.

The MCP door passes the `did you mean:` lines through in its error result, each written as the tool call,
`brief <address>`.

## 8. `tessr find`

`tessr find <registry> [<word>…]` searches one Registry of the Judged tree and answers each passage it keeps inside its
Entry (UG-4.5). It never writes, and it fetches only the ledgers your clone lacks (UGD-6.8.5). The MCP door's `find`
takes the same query and answers the bytes `tessr find --json` prints (UGD-6.3.1).

### 8.1. What is searched

- A query reads one Registry, named by its key or its prefix. Any other first operand is refused `E-FIND-REGISTRY`,
  and for a path the `next:` line names `grep`. `tessr find --plan` alone lists what every Registry declares.
- `tessr find --every-registry <word>…`, or `--every-registry --regex <pattern>`, reads every Registry, and every
  operand is a word. A filter of stages 1 to 3 reads one Registry's declarations, so with no Registry it is refused
  `E-FIND-REGISTRY`, and so is a query with no Registry, no word, no pattern and no `--plan`. Row 0's filter is
  `every registry`, and it counts the Entries of every Registry.
- A part is an addressed node of an Entry with text of its own: the Entry itself, at depth 0 with kind `entry`, then
  each heading (`heading`) and each addressed list item (`item`) under it, one deeper a level. A table row is one part,
  its Entry's.
- A passage is a run of non-blank lines of one part, the lines of its child nodes left to them. A run over 4,000
  characters is split at line ends.
- Where the clone lacks a Ledger that the query needs, and the fetch fails, as offline, the query is refused
  `E-CHECK-LEDGER`, exit 2, `next: tessr system fetch && tessr status <key>`. A query that names no Registry needs every
  Ledger. After a fetch that succeeds, an absent Ledger is read as `brief` reads it (UGD-7.1.19.6).
- An Entry the tree holds no text of has no part: row 0 counts it by its state, and no later row does.
- The operands are read wherever they are typed, the first as the Registry and the others as words; a word that begins
  with `-` goes after `--`.

### 8.2. The four stages

Each stage reads one layer the Registry declares, and each filter written prints one row of counts, in this order:

| Stage | Reads | Filters |
|---|---|---|
| 0 | the Registry | none: every allocated number, counted by state |
| 1 | the Registry form | `--n <ranges>`, `--title <pattern>` |
| 2 | the Document form | `--section <selector>` (repeatable), `--heading <pattern>`, `--depth <ranges>`, `--kind <kind>` (repeatable) |
| 3 | the Entry shape and the Ledger | `--where <predicate>` (repeatable, every one must hold) |
| 4 | the content | the words, or `--regex <pattern>` |

- A range list is `10..20,35,40..`: closed ranges, an end left out open. Anything else is refused `E-FIND-RANGE`.
- `--section` takes what follows the id in the Address of a section (`2`, `decision`, `2.1`), or a declared section's
  title, and keeps that section and every part under it. Repeated, it keeps the parts of any. In a Registry whose
  headings are closed, a selector that names no declared section is refused `E-FIND-SECTION`, and the `next:` line
  lists the declared sections.
- `--heading` keeps each heading whose own title matches and every part under it, `--depth` those at these depths,
  `--kind` those of these kinds.
- In a Registry of table rows, a filter of stage 2 is refused `E-FIND-SECTION`: a row is one node.
- The words keep the passages that hold every word; `--any` keeps those that hold one. A word matches as a substring
  of the text, so `sign` finds `signs` and `signing`, and `signing` does not find `signs`. A word in
  lowercase is compared whatever the case of the text, and a word with a capital as written. A word of several terms,
  typed in quotes, is held where its terms stand next to one another. `--regex` keeps the passages a line of which
  matches, and is written without words.

A filter removes hits and never adds one, and a row that keeps nothing is printed with its zeros.

### 8.3. Predicates

A predicate is `<name> <operator> <value>`, `<name>` alone (the field is written) or `!<name>` (it is not). The name
is a field the Registry's Entry shape declares, written as declared, or one of the two names the Ledger gives every
Registry, `state` and `superseded-by`.

| The name's kind | Operators | Value |
|---|---|---|
| `enum` | `=`, `!=`, `in` | a declared value; for `in`, several separated by commas |
| `date`, `granted` | `=`, `!=`, `<`, `<=`, `>`, `>=` | a calendar date, `2026-01-31` |
| `addresses` | `cites` | an Address of a Registry the field may cite |
| `text` | `~`, `!~`; `cites` when the field declares what it cites | a pattern; an Address |
| `state` | `=`, `!=`, `in` | `active`, or a state `tessr resolve` prints |
| `superseded-by` | `=`, `!=` | the Address of an Entry of the same Registry |

- A name the Registry does not declare is refused `E-FIND-FIELD`, an operator its kind does not take `E-FIND-OP`, a
  value it cannot hold `E-FIND-VALUE`, and any other writing `E-FIND-WHERE`. Each `next:` line lists what is declared.
- A field an Entry does not write fails every comparison but `!=` and `!~`, which it passes, and the row counts those
  Entries as `not written`. A value that does not fit its kind fails too, counted as `off shape`.

### 8.4. Patterns

`--title`, `--heading`, `--regex` and the operators `~` and `!~` read one dialect, matched in time linear in the line:

- literals; `.`; classes with ranges and negation, over ASCII; `^` and `$` at the ends of a line; `|`; groups `( )` and
  `(?: )`; `?`, `*`, `+`, `{m}`, `{m,}` and `{m,n}`, each number at most 255;
- `\d`, `\w`, `\s`, `\b` and their negations, over ASCII; `\n` and `\t`; a backslash before a punctuation sign.

A pattern with no upper-case letter ignores ASCII case; one with an upper-case letter is exact. A back-reference, a
look-around, a named group, an inline flag and a lazy or possessive quantifier are refused `E-FIND-PATTERN`, and so is
a pattern whose expanded size passes 4,096.

A query's patterns have one work budget: the bytes each would read, times its expanded size, sum to at most
67,108,864. A query over it is refused `E-FIND-BUDGET` before any pattern is matched, and its `next:` line names the
filters that narrow what the pattern reads.

### 8.5. Order and bounds

- With words, hits are ranked: first by how many of the query's words the passage holds, then by the passage's score,
  then in Address order. `--order address` sorts them in Address order instead. Without words, the order is Address
  order, and `--order rank` is refused `E-FIND-ORDER`.
- Across registries, Address order takes the registries in the order `tessr kinds` lists them, then each Registry's
  numbers. The score is counted over every declared document of the tree, so two passages of two registries compare
  as two passages of one.
- In rank order an Entry enters at most 3 passages. The answer says how many were left out, and names the query that
  reads them.
- An answer holds 12 hits, 100 under `--list`; `--max-results` asks for 1 to 100.
- A hit's text holds at most 1,500 bytes, cut to whole lines around its first matching line and marked `[…]`.
- The hits' text holds at most 12,000 bytes in all; `--max-bytes` asks for 1,500 to 150,000.
- `--offset <n>` reads on from a cut answer, at the same coordinate.

Through the MCP door the door's own bounds hold as well (UGD-6.4): no more hits than its count, and the last hits are
left out until the answer fits its bytes.

### 8.6. The text output, line by line

1. Under `--plan`, each Registry's line, then `declared:` and one line per layer with the filters it gives. For one
   Registry, and with `--every-registry` and words, the rows of the stages follow.
2. The rows of the stages: `stage`, `filter`, then the counts of `entries`, `parts` and `passages`, and what the row
   adds. Row 0 adds the Entries by state; row 3 `not written` and `off shape`; row 4 the count for any word and for
   each word.
3. One line per hit: its place, its Address, its kind, its depth, the Entry's state, `superseded by <address>` for a
   retired Entry with a successor, each declared field as `<name>: <value>`, then its path and lines. Under it, the
   text, indented four spaces. `--list` prints the line alone.
4. For a cut answer, `hits <a> to <b> of <total>; --offset <n> reads on`.
5. The Coordinate stamp.

### 8.7. The `--json` output

`{"registry": {"key", "prefix", "title"}, "stages", "total": {"entries", "parts", "passages"}, "hits", "bounds",
"coordinate", "configuration", "ledger_digest", "fetched"}`. With `--every-registry`, `registry` is `null`. `fetched` is
`"earlier"` where the stamp says `fetched earlier` (UGD-7.2), else `null`.

- A stage is `{"stage", "filter", "entries", "parts", "passages"}` with what its row adds: `"by_state"` at stage 0,
  `"not_written"` and `"off_shape"` at stage 3, `"any_word"` and `"per_word"` at stage 4.
- A hit is `{"n", "registry", "address", "entry", "kind", "depth", "section", "state", "superseded_by", "fields",
  "path", "lines", "matched", "text", "cut"}`. `n` is its place, counted from 1 across pages. `registry` is its
  Registry's key, which a narrower query takes. `section` holds the titles from the Entry
  down to the part. `fields` maps each declared field of kind `enum`, `date`, `granted` or `addresses`, and each
  field a predicate names, to `{"value", "from", "default", "off_shape"}`: `value` is `null` where the Entry does not
  write the field, and a value is read at the Entry itself, so `from` is `null` and `default` is `false`. `lines` is the
  first and last line shown. `matched` holds the query's words the passage holds, and is there for a query with words or
  a pattern. Under `--list`, `text` is `null`.
- `"uncertain"` and `"unregistered"` are added as UGD-12.5.2 says.
- `"next"` is added when several words are asked for and no passage holds them all: the query to run with `--any`.
- `bounds` is `{"max_results", "max_bytes", "truncated"}`. A page that is not the last adds the Truncation record
  `{"field": "hits", "total", "offset", "returned", "next_offset"}`, and passages left out by the cap of 3 an Entry add
  `{"field": "hits", "cap": "entry", "left_out", "next"}`.
- Under `--plan`, the answer holds no `hits`, and adds `"kind"`, the Registry's row as `tessr find --plan` prints it,
  with `"highest"`, the Address of the highest-numbered Entry `tessr list` gives of that Registry, `null` where it
  gives none, and `"declared"`. Without a Registry, it is `{"registries": [...]}`, one such row per Registry; with
  `--every-registry` and words, it adds `registry` `null`, `stages` and `total`.
