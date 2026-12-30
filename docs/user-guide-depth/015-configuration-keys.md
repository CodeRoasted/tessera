# UGD-15 — Configuration: every key and rule

In depth for UG-15: the exact rule of each key of `.tessera/registries.toml`, the rules that hold across keys, where
an error points, what `tessr setup converge` creates from the file, and what a clone keeps outside it.

## 1. A file that `tessr init` writes

`tessr init --preset decisions` writes this file, here in a repository named `acme` whose remote is `origin` and whose
Default branch is `main`:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
git commit -q --allow-empty -m "Start"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --preset decisions --defaults > /dev/null
-->
<!-- replay: in acme -->
<!-- replay: shows cat .tessera/registries.toml -->

```toml
$ cat .tessera/registries.toml
schema = <schema>

[project]
name = "acme"
scope = "acme"

[allocator]
remote = "origin"

[registries.design-notes]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/design-notes"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
```

Every key in it is required except `scope` (section 4). In Local mode, `init` also writes `default_branch =
"<branch>"` under `[project]`. That is the branch your repository integrates on, and the key is then required too.

One Registry is enough. Remove `scope`, and `[registries.design-notes]` with its storage table, and you have the
minimum file.

## 2. A full file

The file below declares a directory Registry with a Document form, a Temporary registry kept in one file, a File
registry of table rows, a Global registry, the Citation scope and the MCP door. Each comment says what its table does.

<!-- replay: not run: a configuration the reader writes -->

```toml
# .tessera/registries.toml
# the shape of this file: this tool reads schema <schema> only (UG-15.5)
schema = <schema>

# the project; with a remote, its Default branch is the remote's HEAD (UG-10.3)
[project]
name = "acme"

# the remote that holds every Registry's Ledger, or "" for Local mode (UG-17)
[allocator]
remote = "origin"

# decision records DEC-1, DEC-2…, numbered from 1 (UG-17)
[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

# one file each in docs/decisions, named like DEC-001-cache.md; README.md there is no Entry (UG-16)
[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n:03}-{title}.md"
exclude = ["README.md"]

# positions inside a record are addressed by the labels below, not by heading text (UGD-8.1)
[registries.decisions.document]
kind = "markdown"

# every heading below the title starts "1. ", "2. "…, so DEC-12's sections are DEC-12.1, DEC-12.2… (UGD-8.1)
[[registries.decisions.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true

# tasks TK-1, TK-2…, meant to be closed and removed (UG-13)
[registries.tasks]
prefix = "TK"
title = "Task list"
counter_start = 1
lifetime = "temporary"

# every task lives in one file, docs/tasks.md (UG-12)
[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

# each task is a heading "## TK-1 — <title>" (UGD-12)
[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

# risks RISK-1, RISK-2…, numbered from 1, each a row of one file with its own Address (UG-12)
[registries.risks]
prefix = "RISK"
title = "Risk register"
counter_start = 1

# every risk lives in one file, docs/risks.md (UG-12)
[registries.risks.storage]
kind = "file"
path = "docs/risks.md"

# each risk is a table row, keyed by the text of its "Risk" cell (UGD-12)
[registries.risks.rows]
on = "table"
column = "Risk"
key = "text"

# writing a declared name cites it: exact case, whole word, never in a path, the longest name first (UGD-12)
# a Registry's title above stays a display string; only a name its `names` lists would cite it (UGD-12)
[global]
key = "lexicon"
prefix = "TERM"
title = "Lexicon"
files = ["docs/names.md"]

# each row of docs/names.md declares a name, TERM-<n>, in "Name", and its other spellings in "Aliases" (UG-12)
[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

# ids written in the test fixtures are not checked; CHANGELOG.md is a history file,
# its citations listed, never a finding (UGD-8.2)
[citations]
exclude = ["tests/fixtures/**"]
history = ["CHANGELOG.md"]

# the MCP door answers Claude Code, and no other client (UG-6.4)
[mcp]
clients = ["claude-code"]
```

You may also write a storage table inline in its Registry's table, as `storage = { kind = "file", path =
"docs/tasks.md" }`, or as dotted keys, as `storage.path = "docs/tasks.md"`. `setup detect` and `registry move`
rewrite a storage table, and each edits the three layouts in place (UG-16.2).

## 3. The keys every configuration holds

The schema is a JSON Schema, `src/tessr/config/schema/tessera-config-<schema>.json` in Tessera's source repository. It ships
inside the `tessr` package. An unknown key is refused everywhere. A storage key written directly in a Registry's table
is an unknown key, and so is a top-level `[storage]` table.

These are the keys every configuration holds, and the ones each Registry needs:

| Key | Rule |
|---|---|
| `schema` | Required; must equal `<schema>`. Another value is refused `E-CONFIG-SCHEMA`; UG-15.5 says how to move to a new one. |
| `project.name` | Required; `^[a-z][a-z0-9-]{0,63}$`. |
| `project.default_branch` | In Local mode, required: the branch that holds the Desired state. It must be a valid git branch name. When it is missing, the file is refused `E-CONFIG-SCHEMA` at `project`. With a remote, the key is refused `E-CONFIG-SCHEMA` at `project.default_branch`, and its `next:` reads `remove project.default_branch from [project]: in remote mode the default branch is the branch refs/remotes/<remote>/HEAD names` (UG-10.3). |
| `allocator.remote` | Required: a remote configured in the clone, or `""` for Local mode (UG-17.4). Its name must not begin with `-` and must be a valid ref component: no space, control character, `~^:?*[\`, `..` or `@{`, and no part that begins with `.` or ends with `.lock`. Any other name is refused at the key before any git process is given it: `E-CONFIG-SCHEMA` where `check` and the commit hook judge the configuration, `E-CONFIG-SOURCE` where a command locates the remote without judging it, as `tessr system fetch`, `mint` and `sync` do. A remote of the clone whose name fails this rule is read as if the clone did not have it. |
| `registries.<key>` | Key `^[a-z][a-z0-9-]{0,31}$`; at least one Registry. The key names the Registry's Ledger and is permanent (UGD-16.2). |
| `registries.<key>.prefix` | Required; `^[A-Z][A-Z0-9]{0,7}$`. It may change under its key, in a commit of its own that rewrites the old ids (UG-16.4). |
| `registries.<key>.title` | Required; a display string (section 7), never a name, so changing it needs no Ledger act. Where the project declares a Global registry, the title is a name of the Registry's Entry only when `names` lists it (UGD-12). |
| `registries.<key>.counter_start` | Required; at least 1. |
| `registries.<key>.storage` | Required table: where the Registry's entries live (section 6). |

## 4. The keys that address and check documents

| Key | Rule |
|---|---|
| `project.slugs` | Optional, project-wide, never per Registry: `"ascii"` or `"unicode"`, default `"ascii"` (UGD-16.1). |
| `project.scope` | Optional: this repository's Scope, the name another repository writes before `::` to cite it, as `acme::DEC-4` (UG-8.5). A Scope is lowercase letters and digits with inner `-`, 1 to 64 characters. The rest of its rule follows this table. |
| `scopes.<scope>.url` | Optional table per Scope, `url` required: the git URL of another repository this one may cite, as `<scope>::<Address>` (UG-8.5). A repository cites only the scopes these tables declare. The URL is an `https://` or `ssh://` URL, git's short form `[<user>@]<host>:<path>`, an absolute local path (on Windows also `<drive>:\…`, `<drive>:/…` or `\\<server>\…`), or `file://` followed by an absolute path; a host does not begin with `-`. Any other value is refused `E-CONFIG-SCHEMA` at the key, `http://`, `git://`, `<transport>::…` and relative paths among them: a check fetches the URL without your typing it, plain http and the git protocol let the network rewrite what it fetches, and a relative path would be read from the Scope's store, not from your clone. |
| `registries.<key>.lifetime` | Optional: `"durable"` or `"temporary"`, default `"durable"` (UG-13). |
| `registries.<key>.max_age` | Optional integer, 1 to 3,650 (days), temporary registries only: the age past which `tessr status` gives a notice (UG-13.4). |
| `registries.<key>.cite_policy` | Optional: `"relaxed"` or `"strict"`, default `"relaxed"`: how a number written with leading zeros is read (UGD-8.2). |
| `registries.<key>.reused` | Optional table, directory registries only: the numbers history gave to two documents. Each key is a number, each value the full 40-digit id of the commit that deleted its earlier document. `tessr setup declare --reused` writes it (UG-18). |
| `registries.<key>.document` | Optional table: a declared Document form. Without it, the Registry uses the Default form (UGD-8.1). When present, it holds `kind = "markdown"`, at least one `labels` entry, and optionally `unlabelled`, which is `"none"` (the default) or `"default"`. It is refused on a Registry of table rows. |
| `registries.<key>.document.labels[]` | Required: `on` (`"heading"`, `"item"` or `"paragraph"`; a paragraph rule is of shape `code` and syntax `"{label}. "` at the start, and never `required`, S22), `shape` (`"number"`, `"section"`, `"code"`, `"token"`) and `syntax` (the format `tessera-label-syntax`, section 9). Optional: `at` (`"start"` or `"end"`), `scope` (`"entry"` or `"parent"`) and `required` (boolean, headings only; marked on one heading rule, it is marked on every heading rule of the form, S22). |
| `registries.<key>.rows` | Required for a File registry, refused otherwise: `on = "heading"` with `level` (1 to 6) and `syntax` (default `"{id} — {title}"`), or `on = "table"` with `column`, `key` (`"id"` or `"text"`) and, with `key = "id"`, `title_column`. |
| `registries.<key>.check_links` | Optional boolean, default `true`. `false` leaves the links written in this Registry's files unjudged by `check`'s link check (UGD-7.1). `tessr status` then gives a links notice. `init`, `setup declare`, `setup detect` and `registry move` write `false` for a Registry they declare over documents that hold a link `check` would refuse. Otherwise they write no line (UGD-2). |
| `citations.exclude` | Optional list of git wildmatch patterns relative to the repository root; matched files are outside the Citation scope. |
| `citations.history` | Optional list of git wildmatch patterns. Matched files are history: their citations are resolved and listed, never a finding, never rewritten (UGD-8.2). A path also matched by `citations.exclude` is excluded. |
| `citations.debt` | Optional list of files whose findings are debt. Debt is judged and counted apart, and never blocks a commit (UG-2.2). Each item is the path of one file relative to the repository root, matched byte for byte. It is never a pattern and never a folder. Four paths are refused `E-CONFIG-SCHEMA`: an empty one, an absolute one, one ending in `/`, and one holding a `.` or `..` component. A file listed twice is refused by S15. |
| `links.untracked` | Optional list of git wildmatch patterns relative to the repository root, default `[]`. C5 does not judge a link, target or fragment, whose resolved destination matches a pattern and is no tracked path of the Judged tree (UGD-7.1). The key loosens judging, so a pattern you add takes effect once it lands on the Default branch. |
| `identity.baseline` | Optional: a full commit id. It is a first-parent commit of the Default branch, and a Citation's judgement reads no history behind it (UGD-7.1). `check` verifies it when a change declares it (`E-CHECK-BASELINE`). It advances by itself across commits that touch no Registry's storage, nothing under `.tessera/` and no `.gitattributes`, and across configuration-only commits that leave every node key equal. |
| `horizon.start` | Optional: a full commit id, the Horizon. It is a first-parent commit of the Default branch, and no read of Tessera looks behind it (UG-18.5). When it is absent, every read starts at the first commit. It only moves forward. `tessr setup horizon` writes it, and `check` verifies the commit that moves it (`E-CHECK-START`). `tessr init` and a first `tessr setup declare` write the newest Horizon ever declared on the Default branch. |
| `identity.vouched` | Optional: the Address of the ruling under which a repository's first identity baseline is declared without its verification (UGD-7.1). It is refused beside any later declaration. |

A list of patterns, or a storage's `include` (section 6), holds at most 128,000 characters in all its strings, and the
`include` and the `exclude` of one storage hold as many together. More is refused `E-CONFIG-SCHEMA` at the key.

`project.scope` has a default, and `tessr init` asks for it:

- On a terminal, `tessr init` asks it as `Scope [<default>] (from <remote>'s URL)`, naming where the default comes
  from. Press Enter to keep the default.
- The default is the repository's name on its remote, the name others already know it by, and never your clone's
  folder name. It is the last path segment of the remote's URL, `.git` dropped, lowercased, each run of other
  characters made one `-`. A clone of `git@host:Org/My_Repo.git` gets `scope = "my-repo"`.
- Once declared, the Scope does not follow a rename of the repository on its host, so no Address written with it
  changes.
- With no remote, `init` asks no Scope and writes none. A repository with no Scope cites no other Scope.

## 5. The keys for shapes, names, the MCP door and policy

These keys hold Entry shapes (UG-14, UGD-14), the Global registry and a Registry's names in it (UG-12, UGD-12), the
MCP door (UG-6.4) and the commit hook's policy.

| Key | Rule |
|---|---|
| `registries.<key>.names` | Optional array of distinct display strings (section 7): the names of the Registry's Entry in the Global registry, the first its primary name (UGD-12). Without it, the Registry is no Entry there. |
| `registries.<key>.description` | Optional non-empty string: the meaning of the Registry's Entry in the Global registry, which `brief` prints as the node's text (UGD-12). |
| `registries.<key>.shape` | Optional table, the Entry shape (UG-14): `enforce` (`"all"` or `"new"`, default `"all"`, UGD-14), `headings` (`"open"` or `"closed"`, default `"open"`), `max_lines` (1 to 10,000), `max_bytes` and `section_max_bytes` (1 to 16,777,216), `max_sections` (1 to 1,000), `max_entries` (1 to 1,000) (UG-14.4 says what each caps), `cited_from`, `sections`, `fields`. |
| `registries.<key>.shape.cited_from` | Optional list of unique values, each a declared Registry key or `"unregistered"`: where this Registry's entries may be cited from (UG-14.4). Without it, a Durable registry's entries may be cited from anywhere, and a temporary one's from the entries of every Temporary registry. `check` refuses a Citation from anywhere else, `E-CITE-FROM` (UGD-7.1). |
| `registries.<key>.shape.sections[]` | 0 to 32 tables: `title` (a display string, section 7) and `label` (1 to 32 characters of `[0-9A-Za-z.-]`), at least one of them; `required` (boolean, default `true`); `max_lines` (1 to 10,000); `max_bytes` (1 to 16,777,216) (UGD-14). |
| `registries.<key>.shape.fields[]` | 0 to 16 tables: `name` (`^[A-Z][A-Za-z0-9 '-]{0,31}$`, required); `value` (`"text"`, `"date"`, `"granted"`, `"enum"` or `"addresses"`, default `"text"`); `values` (1 to 64 unique strings of 1 to 64 characters with no comma or line break); `cites` (1 to 32 unique Registry keys); `required` (boolean, default `true`) (UGD-14). |
| `global` | Optional table: the project's one Global registry (UG-12). Without it, the project has none, and `tessr init` writes none. |
| `global.key` | Optional, default `"global"`; `^[a-z][a-z0-9-]{0,31}$`: the key of its Ledger, `refs/tessera/alloc/<key>`, which no Registry may hold (S14). |
| `global.prefix` | Optional, default `"GLOBAL"`; `^[A-Z][A-Z0-9]{0,7}$`, unique with the registries' prefixes (S1). It changes as a Registry's prefix does (UG-16.4). |
| `global.title` | Optional, default `"Names"`; a display string (section 7), never a name. |
| `global.cite_policy` | Optional, as `registries.<key>.cite_policy` (section 4), for the Global registry's own prefix. |
| `global.files` | Required in the table: 1 to 64 unique storage paths, the Global registry's declaring files, each a `.md` file outside every Registry's storage path, distinct under case folding and NFC (S14). Its order is meaningful: `tessr mint` writes into the first file unless `--in` names another (UG-12.2). |
| `global.rows` | Required: `on = "table"` and `column`, the header of the primary name's column, both required; `aliases`, optional, the header of the aliases' column, not `column` (S14). |
| `policy.adopt_on_commit` | Optional boolean, default `false`: the commit hook adopts staged unregistered files (UG-7.5). |
| `policy.draft` | Optional, `"endings"` or `"all"`, default `"endings"`: which acts a tree drafts (UG-3.4). `"endings"` drafts the acts that end or rebind what a Citation reads, retirements, releases, restores and relinks, each a line of the Moves file that lands with its branch. `"all"` makes every tree of every clone draft every act, on every branch: it refuses there what a tree that holds the line `drafting` refuses, `tessr draft stop` alone then writes a Ledger, and the policy is turned off by a commit that sets it back, landed on the Default branch. |
| `mcp` | Optional table. Without it, the MCP door admits no client (UG-6.4). It holds `clients` (required in the table: 0 to 32 names of 1 to 64 characters of `[A-Za-z0-9._-]`, no duplicates), `max_results` (1 to 1,000, default `100`), `max_bytes` (4,096 to 1,048,576, default `48000`), `max_calls_per_minute` (1 to 6,000, default `130`). |

`policy` and `mcp` are read from the Desired state only. A branch cannot turn on the commit hook's adoption for
itself, or admit an MCP client for itself.

## 6. Storage keys

A Registry's `storage` table is `[registries.<key>.storage]`.

| Key | Rule |
|---|---|
| `registries.<key>.storage.kind` | Required: `"directory"` or `"file"`. |
| `registries.<key>.storage.path` | Required; the format `tessera-storage-path` (section 9), or `.` alone for the repository root. For a File registry, one `.md` file. |
| `registries.<key>.storage.file_name` | Directory only; a file-name template (UGD-16.1), default `"{PREFIX}-{n}.md"`. |
| `registries.<key>.storage.exclude` | Directory only; git wildmatch patterns relative to `path`; excluded files are outside the Registry. |
| `registries.<key>.storage.include` | Directory only; optional list of unique exact paths, relative to `path`, each a candidate whatever `candidates` and the four names say (UG-15.4). A path the tree does not hold, or no `.md` file, is no candidate and raises no finding. A path `exclude` covers is refused (S21). |
| `registries.<key>.storage.candidates` | Directory only; `"all"`, the default, `"named"` or `"numbered"`. `path = "."` takes `"named"` alone. |

Under `candidates = "all"`, a directory Registry's candidates are the `.md` files under its path, at any depth. Under
`candidates = "named"`, they are exactly the files the file-name template names (UGD-16.1). That includes a name whose
digits are not written the template's way, and leaves out a name led by a date. The Registry then shares its folder
with files that are not its own, and those files are judged as any other file of the repository.

Under `candidates = "numbered"`, they are the `.md` files whose name holds a number, in any form. The template reads a
name first, and it names the new files. In any other name, the number is the one that follows the Registry's prefix or
a Former prefix, in any case, with at most one of `-`, `_`, `.` and a space between them; where there is none, it is
the first number of the name. So `adr002-x.md` holds 2 and `0229a.md` holds 229. For a `README.md` or an `index.md`,
the name read is its folder's. A date written `2024-01-12` or `2024-01` is no number, and a name that such a date opens
holds only the number after the prefix. A day written `20240901` is a number. Nor is a 0, a provisional id or the ending of the name a number.

A candidate is a regular file, tracked or untracked, neither ignored by git nor excluded. A path holding a tab or a
line break is never a candidate.

A file named `README.md`, `index.md`, `template.md` or `_template.md`, at any depth, is never a candidate either,
whatever `exclude` says, unless the file-name template numbers it, as `{n}-{title}/README.md` numbers
`7-auth/README.md`. Such a file describes its folder. It is no Entry, it is never unregistered, and it is judged as
any other file of the repository. `tessr adopt` passes over it. `init`'s draft and `tessr setup detect` still write
it into `exclude`, for the reader of the configuration.

The repository root holds a Registry as any folder does, with `path = "."` and `candidates = "named"`. Its records
stay where they stand. The template `adr-{n:03}-{title}.md` at the root makes `adr-001-use-adrs.md` a candidate, and
never the `README.md` beside it.

## 7. Display strings

A display string is 1 to 80 characters. It holds:

- no control character (U+0000 to U+001F, U+007F to U+009F) and no line or paragraph separator (U+2028, U+2029),
  anywhere;
- no space separator at its start or its end: category Zs of the pinned Unicode 15.0 table, U+0020 among them, nor
  U+FEFF.

A string that breaks the rule is refused with `E-CONFIG-SCHEMA` at its key. A title is printed as declared, in `tessr
status` (UGD-17) and as a name in `brief`. Where a Global registry is declared, the strings a Registry's `names` lists
are judged as names too (UGD-12).

## 8. The rules across keys, S1 to S22

These rules are checked after the schema. Each break is refused with `E-CONFIG-SEMANTIC`.

- S1. Prefixes are unique across registries and the Global registry.
- S3. No storage path equals, contains or is contained by another, compared under full case folding and NFC (UGD-16.1):
  `docs/Decisions` and `docs/decisions` are one directory on Windows and on macOS by default. A storage with
  `candidates = "named"` contains another in one case only: the first path component of its template, matched the way
  a file name is matched (UGD-16.1), matches that storage's first component below it. So `adr` at `.` with
  `adr-{n:03}-{title}.md` and `rulings`
  at `docs/rulings` both validate, and `{title}/{PREFIX}-{n}.md` at `.` beside `docs/rulings` is refused. A storage at
  `.` declares `candidates = "named"`. No path `include` lists is a candidate of another directory Registry (section 6),
  its folder compared as this rule compares it: what that Registry leaves out, by its `exclude`, by the four names or
  by its template under `"named"`, the outer one may list (UG-15.4). Of several registries on one path, or that list one
  file, each after the first, in key order, is refused once, naming the first.
- S5. `file_name`, `exclude`, `candidates` and `include` are refused on a file storage.
- S6. A Registry has a `rows` table if and only if its storage is a file.
- S8. A File registry's path is not a candidate of any directory Registry, by its folder or by `include`, compared as in
  S3.
- S9. A `rows` table carries only the keys its `on` allows and requires (`title_column` exactly when `key = "id"`). A
  Registry of table rows declares no `document` table.
- S10. Every key a `shape.cited_from` or a field's `cites` names is declared (`cited_from` also takes
  `"unregistered"`).
- S11. `max_age` and `shape.max_entries` are allowed only on a Temporary registry.
- S12. On a Registry of table rows, `shape` holds only `cited_from`, `max_entries`, `max_bytes` and `enforce`. There,
  `max_sections` and `section_max_bytes` are refused `E-CONFIG-SCHEMA`.
- S13. In one shape, section titles (compared after NFC), section labels and field names are each unique. `values` is
  present exactly when `value = "enum"`. `cites` comes only with `value` `"text"` or `"addresses"`. A section has a
  `label` only when the Registry's Document form declares a heading label rule whose shape admits it.
- S14. The Global registry's key is no Registry's key (the two would share one Ledger). Each Declaring file is a `.md`
  file, named once under case folding and NFC. It equals no Registry's storage path and sits inside none. For this
  rule, a storage with `candidates = "named"` holds only the files its template names and those `include` lists. The
  Global registry's `rows.aliases` is not its `rows.column`.
- S15. `citations.debt` names each file once.
- S21. No path `storage.include` lists is covered by a pattern of the same storage's `exclude`.
- S22. A label rule carries only what its `on` allows:
  - `required = true` stands only on a heading rule;
  - where one heading rule of a Document form is marked `required = true`, every heading rule of it is. One not
    marked, or marked `required = false`, is refused at that rule, `registries.<key>.document.labels[<i>]`, one error
    per rule, and its `next:` is `add required = true to this rule, or remove required from every heading rule of
    registries.<key>.document`;
  - a rule `on = "paragraph"` is of shape `code`, its syntax `"{label}. "`, read at the start.

A field's `cites` that names the Global registry's key is refused `E-CONFIG-SCHEMA` at that key. No rule of this list
refuses it: a name is cited by writing it (UG-12.2).

S2, S4 and S7 are retired. No rule bears those numbers. S16 to S20 are decided and not built: the keys they relate
are not in this schema.

## 9. Where an error points, and what each format accepts

Read this section when you write a tool around the published schema.

An error is located at a key path in its file, as `.tessera/registries.toml#registries.rulings.prefix`. An array
element is written with its index, as `registries.decisions.document.labels[0].syntax`. A duplicate element is located
at its own index, the later of the two.

Two rules hold beyond the published schema, refused with `E-CONFIG-SCHEMA`: the length of a list (section 4), and a
shape's section declares `title`, `label` or both. The error is located at the section. The published schema admits
`required` and every shape and syntax on each label rule: what a rule carries under its `on` is S22 (section 8).

The published schema uses eleven formats of Tessera's own:

| Format | Rule |
|---|---|
| `tessera-git-branch` | `git check-ref-format refs/heads/<value>` accepts it |
| `tessera-git-remote` | `""` (Local mode) or a remote configured in the clone |
| `tessera-storage-path` | relative POSIX path, no empty, `.` or `..` component, not under `.git` or `.tessera`, every component a portable name (UGD-16.1) |
| `tessera-name-template` | the template breaks none of T1 to T7 (UGD-16.1); the message names the rule |
| `tessera-label-syntax` | literals around exactly one `{label}` field, at most one number field (`{n}` or `{n:0W}`, W one digit 1-9) and at most one prefix field (`{PREFIX}`), `{id}` counting as one of each, and a literal between every two fields; `{{` and `}}` literal braces; no other brace |
| `tessera-exclude-pattern` | a git wildmatch pattern: not empty, no leading `/`, no line break, balanced brackets, no trailing backslash |
| `tessera-citation-pattern` | the same rules, relative to the repository root |
| `tessera-include-path` | the path of one file relative to the storage path, matched byte for byte; never a pattern or a folder |
| `tessera-debt-path` | the same rule, relative to the repository root: the rule of `citations.debt` (section 4) |
| `tessera-git-url` | the rule of `scopes.<scope>.url` (section 4) |
| `tessera-row-syntax` | literals around exactly one `{id}` and at most one `{title}` after it; `{{` and `}}` literal braces; no other brace |

## 10. What `tessr setup converge` creates

`tessr setup converge` makes your working tree and your remote hold what the configuration on your Default branch
declares. It creates what is missing and never deletes (UGD-16.2). `tessr init` runs it for you, once your configuration
is on your Default branch (UG-2.1).

<!-- replay: not run: a synopsis -->

```
tessr setup converge [--plan] [--new-ledger <key>]… [--json]
```

- It prints one line per action it takes: a verb in the past tense, what it acted on, the key and the target (the
  last column of the table below). With nothing to do it prints `converged: no action`. It then prints a
  `next:` that names the commit of `.gitattributes`, for as long as that file is not committed as converge wrote it
  (section 11).
- `--plan` prints, in order, each action the run would take, as `would` and the verb's base form (`would create ledger
  <key> <target>`), then the `configuration:` line. It writes no file, no index, no Ledger and no branch. It still
  fetches the ledgers into your clone's view (UG-17.1).
- At a terminal, it asks before it creates a missing Ledger, one question for them all. Elsewhere it refuses
  `E-ALLOC-ABSENT` (UGD-17.7). So it asks before it puts back one that was deleted, else `E-ALLOC-REGRESSION`.
- `--new-ledger <key>` is that answer, typed, for one Registry, and repeats for each. It is refused `E-CLI-USAGE` for a
  Registry that has its Ledger.

Convergence visits each declared Registry in key order, then the Global registry (UG-12) when one is declared. It
takes these actions where they are needed:

| Action | When | What it does | Its line |
|---|---|---|---|
| `create-directory` | a directory Registry's storage folder is missing | creates the folder in your working tree. Git does not track an empty folder, so nothing is staged, and a fresh clone lacks the folder until one of its commands converges, `tessr mint` included. | `created directory` |
| `init-ledger` | the Registry has no Ledger, and you answered `y` | creates its Ledger, adopting the numbered files already there (UGD-2) | `created ledger` |
| `publish-ledger` | a Ledger made in Local mode, with no remote (UG-17.4), and a remote now declared | pushes the Ledger to the remote unchanged | `published ledger` |
| `publish-floors` | your clone holds floors or a clear's witness of Local mode, and a remote is now declared | pushes them, the greatest counter of each prefix standing | `published floor`, `published the clear's witness` |
| `record-prefix` | the Ledger's head does not record the declared prefix, as after you change a Registry's prefix | records the prefix, in one Ledger commit | `recorded prefix` |
| `adopt-ledger` | the Registry's Ledger has granted no number, and your Default branch holds numbered files it does not record | adopts those files under their numbers, in one Ledger commit (UGD-2) | `adopted into ledger` |
| `record-start` | the Ledger's head records another Horizon than `[horizon] start` declares, an older one | records the declared start, in one Ledger commit (UG-18.5) | `recorded start` |
| (the landed acts) | your Default branch's Moves file holds a drafted act, or a `relink` line, that its Ledger does not record yet | records each, in the order of the lines, as `tessr sync` records them (UGD-3). Every run that writes records them, and a plan never does: `tessr setup converge`, and every command that writes a Ledger. An act with `--now` therefore reads every ending already landed. No line is printed for it. | none |
| `record-removed` | your Default branch's history holds a document that is gone, its number at or below the counter and in no row; `tessr setup converge` alone takes it | records each such number as removed, in one Ledger commit (UGD-17.8) | `recorded removed numbers` |
| `merge-union` | the block of the root `.gitattributes` lacks the line of a file whose rows merge by union: the file of a File registry of table rows (UG-12), or a Declaring file of the Global registry. It is taken after every other action, each Registry in key order, then the Global registry. | adds that file's `merge=union` line to the block, so git merges its rows by union | `wrote union merge` |

The Global registry's Ledger is created the same way. Its creation gives each declared Registry that lists `names` an
Entry in the Global registry, bound to those names. It then binds every row your declaring files hold, so a glossary
you already have is adopted with the Ledger (UGD-12).

`tessr setup converge --plan` lists each name it would bind under its `would create ledger` line, with its citations,
as `  would bind "Ledger" to TERM-1: 2 citations in 2 files`. So does `tessr init --plan`.

The Global registry may be declared only by your working tree, or by a commit your Default branch does not hold yet.
In that case no step of `tessr init` creates its Ledger. The plan prints its steps as the run would. It then prints the
creation under
`once .tessera/registries.toml lands on <default ref>, tessr init would create ledger <key>`, with the names it would
bind, then the configuration line.

## 11. The block of `.gitattributes`

Take a configuration that declares the file registries `risk` (`docs/risks.md`) and `lex` (`docs/glossary.md`) of
table rows, `tasks` (`docs/tasks.md`) of heading rows, and a Global registry `lexicon` declaring `docs/names.md`. The
ledgers are already created. The first converge on `main` prints:

<!-- replay
cd ..
git init -q --bare -b main rows.git
mkdir rows && cd rows && git init -q -b main
mkdir -p .tessera docs
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rows"' '' '[allocator]' 'remote = "origin"' '' '[registries.lex]' 'prefix = "LEX"' 'title = "Glossary"' 'counter_start = 1' '' '[registries.lex.storage]' 'kind = "file"' 'path = "docs/glossary.md"' '' '[registries.lex.rows]' 'on = "table"' 'column = "Term"' 'key = "text"' '' '[registries.risk]' 'prefix = "RISK"' 'title = "Risks"' 'counter_start = 1' '' '[registries.risk.storage]' 'kind = "file"' 'path = "docs/risks.md"' '' '[registries.risk.rows]' 'on = "table"' 'column = "Risk"' 'key = "text"' '' '[registries.tasks]' 'prefix = "TK"' 'title = "Tasks"' 'counter_start = 1' 'lifetime = "temporary"' '' '[registries.tasks.storage]' 'kind = "file"' 'path = "docs/tasks.md"' '' '[registries.tasks.rows]' 'on = "heading"' 'level = 2' 'syntax = "{id} — {title}"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Names"' 'files = ["docs/names.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' > .tessera/registries.toml
printf '# Glossary\n\n| Term | Meaning |\n|---|---|\n' > docs/glossary.md
printf '# Risks\n\n| Risk | Owner |\n|---|---|\n' > docs/risks.md
printf '# Tasks\n' > docs/tasks.md
printf '# Names\n\n| Name | Meaning |\n|---|---|\n' > docs/names.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../rows.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup hooks > /dev/null
tessr setup converge > /dev/null && rm .gitattributes
tessr mint tasks "Cache reads" > /dev/null
git add docs/tasks.md && git commit -q -m "Add TK-1" && git push -q origin main
-->
<!-- replay: in rows -->

```
$ tessr setup converge
wrote union merge lex docs/glossary.md
wrote union merge risk docs/risks.md
wrote union merge lexicon docs/names.md
next: git add .gitattributes && git commit -m "Merge registry rows by union" -- .gitattributes && git push origin main
```

It writes the block at the end of `.gitattributes`, after one empty line when the file does not end with one. It
creates the file when it is absent.

<!-- replay: shows cat .gitattributes -->

```
$ cat .gitattributes
# tessera:begin (registry files whose rows git merges by union)
/docs/glossary.md merge=union
/docs/names.md merge=union
/docs/risks.md merge=union
# tessera:end
```

- The block has one line per file, sorted by path. A line matches that path from the repository root and nothing
  else. Each `\`, `*`, `?`, `[` and `]` of the path is written after a `\`. A path holding a space, a `"` or a control
  character is written in git's quoted form, `"/docs/my risks.md" merge=union`.
- `docs/tasks.md` gets no line. A File registry of heading rows merges as any file does, and you resolve a conflict in
  it by hand, which `check` holds you to (UGD-7.1).
- No other line of the file is changed, and no line of the block is removed. A line you remove from the block comes
  back at the next converge. To merge one of these files otherwise, write your own line after the block: git applies
  the last line that sets an attribute, and a `.gitattributes` in a deeper folder overrides the root's.
- Only `tessr setup converge` and `tessr init` write the block. A mint, or any other command that converges, never
  writes `.gitattributes`, a file you commit.
- The `next:` is printed while the block the file holds differs from `HEAD`'s. It names the commit and its landing,
  in the shapes `tessr setup agents` uses for its own (`tessr help setup agents`). On `main` with a remote, it is the
  line above. Once
  committed, it is `git push origin main`. Once your Default branch holds the block, there is none. When the file
  holds another change of yours too, it reads `commit .gitattributes, then land it on main`.
- A merge reads the attributes of the checkout it merges in, so every teammate who pulls the block merges these files
  by union.

## 12. When convergence runs, and what it asks your remote

Convergence reads your Default branch only. It acts on the configuration committed there, as last fetched (UG-10.3).
Until your configuration lands there, every command that converges refuses `E-CONFIG-SOURCE`, with the `next:` that
lands it.

It runs before every write to a Ledger. After the first time, you rarely run `tessr setup converge` yourself. `tessr
mint`, `adopt`, `sync`, `relink`, `retire` and `fix confirm` each converge every declared Registry first, and so does
the commit hook when it adopts (UG-7.5). A Registry you declare later gets its folder from the next of these commands,
whichever Registry it names, and its Ledger once you answer `y` (UGD-17.7). `tessr mint --provisional` is the exception:
it reads the ledgers and creates none (UGD-3).

A command converges every Registry, including the ones it does not name, and stops when one of them is refused, save for
a missing Ledger, or a copy of another key's Ledger (UGD-16.2), each of which holds up that one. The error then starts
`while converging registry <key> (not among your arguments)`. `tessr setup converge` and `tessr sync` name no Registry,
so their errors carry no such words.

Before it creates or publishes a Ledger, or records a start in it, convergence asks your remote which branch its HEAD
names. In two cases it refuses with `E-CONFIG-SOURCE`, located at `refs/remotes/<remote>/HEAD`, and writes nothing.
`--plan` refuses the same way.

- The remote's HEAD names another branch than your clone records:

  <!-- replay
  cd ..
  git init -q --bare -b main moved.git
  mkdir moved && cd moved && git init -q -b main
  mkdir -p .tessera
  printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "moved"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' > .tessera/registries.toml
  git add . && git commit -q -m "Declare Tessera registries"
  git remote add origin ../moved.git && git push -q origin main && git remote set-head origin --auto > /dev/null
  git push -q origin main:trunk
  git -C ../moved.git symbolic-ref HEAD refs/heads/trunk
  -->
  <!-- replay: in moved -->

  ```
  $ tessr setup converge  # exits 1
  tessr: error[E-CONFIG-SOURCE]: refs/remotes/origin/HEAD: the remote origin's HEAD names another branch than the clone records; expected "main", the branch refs/remotes/origin/HEAD names, found "trunk", the branch the remote's HEAD names.
    next: git remote set-head origin --auto
  ```

- The remote's HEAD names no branch the remote holds. The `next:` says to make your Default branch the remote's
  default: in your hosting service's settings, or, for a bare repository, with `git -C <its path> symbolic-ref HEAD
  refs/heads/<branch>`, which moves the bare repository's `HEAD` and never your clone's.

A convergence with nothing to write, or in Local mode, asks nothing, so a mint in a converged clone makes no extra
request.

When your remote's Default branch is renamed, say from `master` to `main`, each clone still records `master`. In a
converged clone, `tessr mint`, `tessr sync` and `tessr setup converge` then refuse `E-ALLOC-REMOTE`. After a fetch with `--prune`, the clone
no longer holds `master`. `tessr check`, `tessr status` with no Registry and every command that writes a Ledger then
refuse `E-CONFIG-SOURCE` at `refs/remotes/origin/HEAD`. `tessr brief` and `tessr resolve` still
answer, from the tree you have checked out. Run `git fetch origin && git remote set-head origin --auto` in that clone:
it is the whole change, and it needs no commit.

## 13. What your clone keeps to itself

Each clone keeps its own state in `$GIT_DIR/tessera/`, which is `.git/tessera/` in an ordinary clone. The folder
lives in no branch, no command pushes it, and deleting the clone deletes it.

| File | What it holds |
|---|---|
| `clone-id`, `clone-id.lock` | the clone id and its lock. A Provisional id and each Ledger commit's `minter` carry the clone id (UGD-3, UGD-17). The file also holds the device and inode of the `$GIT_DIR` the id was drawn for, so a copied clone draws its own at its first command (UGD-21) |
| `engine.json`, `engine.lock`, `engine.log` | this clone's Tessera engine: its endpoint, its lock and its log (UG-21.3) |
| `high-water.json` | the last Ledger head the clone saw, per Registry (UG-17.5) |
| `provisional.json` | `{"next": k}`, once you draft: the `k` this clone's next Provisional id takes, a local counter and nothing else (UGD-3) |
| `doors.json` | the MCP door's state, once you close or open it (UG-6.5) |
| `lsp.log`, `mcp.log` | the logs of the language server and of the MCP door, once one has run (UGD-5, UGD-6) |
| `index/` | the Derived index, a cache (UGD-19) |
| `left` | the path of the copy that took this clone's place, once you ran the line that copies a clone with no remote (UG-19.1): no number is granted here while it stands |

To delete `.git/tessera/` yourself, stop the engine first, with `tessr system engine stop`. The next command creates
the folder again, with a new clone id. The Derived index is rebuilt.

The high-water marks are lost for good. Your clone then accepts each remote Ledger head as a fresh clone does, so it
no longer refuses a Ledger moved backwards (UG-17.5). A mint on a rewound Ledger then succeeds, and can grant again a
number that the lost commits granted.

Your drafts are not lost. They live in your tree, and any clone syncs them, in the order the `draft` and `adopt` lines
of your `.tessera/moves` state (UGD-3). `provisional.json` holds neither, and the new clone id starts a new run of
provisional ids, so none can repeat an old one.
