# UGD-14 — Entry shapes: sections, fields and the baseline

In depth for UG-14: the keys of a section and of a field, where a field's value ends, when `check` judges a shape and
with which configuration, what `mint` writes, the baseline of `enforce = "new"`, `check --propose`, and two shapes to
start from.

## 1. Which headings an Entry must hold: sections

A section is a heading directly under the Entry's root: its nearest ancestor of lower level is the root (UGD-8.1). Each
`[[shape.sections]]` declares one.

| Key | Meaning |
|---|---|
| `title` | the heading's text, trimmed, its label removed when the Registry's Document form reads one (`## 1. Context` has the title `Context`); compared byte for byte after NFC |
| `label` | a label a heading label rule of the Registry's Document form reads (`1`, `4a`, `D2`) |
| `required` | `true` when absent, or `false` |
| `max_lines` | optional: the section's lines, from its heading to the last non-blank line of its range (UGD-8.1) |

A section declares `title`, `label` or both. With both, both must match. `check` refuses `E-SHAPE-SECTION` in these
cases:

| When | Located at |
|---|---|
| a required section is absent | the root |
| a declared section is present twice | the second |
| a declared section stands after one declared later than it: the declared sections present must follow the declaration's order | its heading |
| a required section holds nothing but its heading and blank lines | its heading |
| under `headings = "closed"`, a heading directly under the root matches no declared section | it |

Headings below a section, and every heading under `headings = "open"`, are never judged. A section over its
`max_lines` is `E-SHAPE-LINES` at its heading, naming the count and the cap.

## 2. Which labelled lines an Entry must hold: fields

A field is a line `**<Name>:** <value>` at the start of a line of the Entry's lead. The lead is the text from the
line after the root heading to its first child heading, or its end. A line in a code block, a block quote or a list
item is no field. A bold line naming no declared field is ordinary text.

White space between the name and its colon is not part of the name, a no-break space (U+00A0) or a narrow no-break
space (U+202F) included: `**En clair :**` is the field `En clair`.

Each `[[shape.fields]]` declares one field.

| Key | Meaning |
|---|---|
| `name` | the field's name as written, before its `:`, `^[A-Z][A-Za-z0-9 '-]{0,31}$`, unique in the shape; read without its trailing white space, so `"En clair "` is `En clair` |
| `value` | the value kind, below; `"text"` when absent |
| `values` | for `"enum"` only, required there: 1 to 64 unique values, each 1 to 64 characters with no comma or line break |
| `cites` | for `"text"` and `"addresses"` only: the Registry keys its addresses must belong to. The Global registry's key is refused `E-CONFIG-SCHEMA`: a name is cited by writing it (UG-12) |
| `required` | `true` when absent, or `false` |

| `value` | The value must be |
|---|---|
| `text` | not empty: on its line, or a block holding a non-blank line |
| `date` | `YYYY-MM-DD`, a calendar date that exists |
| `granted` | the Entry's grant day, `YYYY-MM-DD`, exactly as its Ledger records it (UGD-17) |
| `enum` | exactly one of `values`, compared byte for byte |
| `addresses` | one or more addresses separated by `, `, each a Citation (UGD-8.2), and nothing else |

### 2.1. Where a value ends

The value starts after `**<Name>:**`.

When the rest of the line holds text, the value is that text and the lines that continue its paragraph. It ends at
the first of these:

- a blank line;
- a line that starts another block: a heading, a code fence, a block quote, a list item or a thematic break;
- the next line shaped `**<Name>:**`, declared or not;
- the end of the lead.

Tessera trims the lines, joins them with one space, and drops one final full stop: `**Date:** 2026-10-28.` holds
`2026-10-28`.

When the rest of the line is empty, the value is the block below it, up to the next `**<Name>:**` line, the end of
the lead or the end of the Entry. Only a `text` field takes a block.

| Case | Result |
|---|---|
| a `date`, `granted` or `enum` value continued onto a second line, such as `**Date:** 2026-10-28` above `or later` | refused: the joined value holds a space, `"2026-10-28 or later"`. End the paragraph with a blank line |
| an `addresses` value broken after a comma | passes: the join restores `, ` |
| an `addresses` value broken anywhere else | refused: the join leaves a stray space |
| a field line directly above another field line, as `mint` writes them | each holds its own line only |

### 2.2. What `cites` judges

Every Citation in the value, on the field's line or a continuation line, must be an Address (UG-8.2) of one of the
named registries. An Address in a code span is an example, and is never judged. A name Citation (UGD-12) is no
Address, and `cites` ignores it. A `text` value with no Citation passes. Whether the Citation resolves is judged as
every Citation is (UGD-7.1).

### 2.3. The refusal, `E-SHAPE-FIELD`

`check` refuses `E-SHAPE-FIELD`, naming the field, what was expected and what was found.

| When | Located at |
|---|---|
| a required field is absent | the root |
| a field is present twice | the second |
| a value does not fit its kind or its `cites` | the field line |

A field line with nothing after its name reads `found no value`. A `text` field reads so when no block follows
either. A field of any other kind reads so whatever follows, and the message adds
`; the lines below are read only for a text field` when a block does. Its `next:` says how to write a value, by kind:

| `value` | `next:` |
|---|---|
| `text` | `write the value after the field's name, or in the lines below it: **<Name>:** <text>` |
| `date` | `write the date after the field's name: **<Name>:** YYYY-MM-DD` |
| `granted` | `write the grant day after the field's name: **<Name>:** <the day>`, the day the Ledger records, or `YYYY-MM-DD` when its row records none; `tessr fix` then writes nothing, there being no one day to write |
| `enum` | `write one of <values> after the field's name: **<Name>:** <v1>`, the values joined by `, `, `<v1>` the first |
| `addresses` | `write the addresses after the field's name, separated by ", ": **<Name>:** <PREFIX>-<n>`, the prefix the field's first `cites` key declares, or the Registry's own |

Here a task list's shape declares one `enum` field, `Size`, `S` or `M`. `tessr mint` writes the row `TK-1` with an
empty `**Size:**` line, and the line below it holds `Half a day.`:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[[registries.decisions.shape.fields]]' 'name = "Status"' 'value = "enum"' 'values = ["proposed", "accepted", "superseded"]' '' '[registries.tasks]' 'prefix = "TK"' 'title = "Tasks"' 'counter_start = 1' 'lifetime = "temporary"' '' '[registries.tasks.storage]' 'kind = "file"' 'path = "docs/tasks.md"' '' '[registries.tasks.rows]' 'on = "heading"' 'level = 2' 'syntax = "{id} — {title}"' '' '[[registries.tasks.shape.fields]]' 'name = "Size"' 'value = "enum"' 'values = ["S", "M"]' > .tessera/registries.toml
printf '# DEC-1 — Use Postgres\n\n**Status:** accepted\n' > docs/decisions/DEC-1-use-postgres.md
printf '# DEC-2 — Cache reads\n\n**Status:** accepted\n' > docs/decisions/DEC-2-cache-reads.md
printf '# DEC-3 — Queue jobs\n\n**Status:** proposed\n' > docs/decisions/DEC-3-queue-jobs.md
printf '# Tasks\n' > docs/tasks.md
git add . && git commit -q -m "Declare Tessera registries"
awk '/^remote = /{ $0 = "remote = \"\"" } { print } /^\[project\]$/{ print "default_branch = \"main\"" }' .tessera/registries.toml > ../local.toml
cp ../local.toml .tessera/registries.toml && git commit -q -a -m "Start the ledgers with no remote"
tessr setup converge > /dev/null
git reset -q --hard HEAD~1
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup hooks > /dev/null
tessr mint tasks "Cache reads" > /dev/null
printf 'Half a day.\n' >> docs/tasks.md
git add docs/tasks.md
-->
<!-- replay: in acme -->

```
$ tessr check --tree staged 2>&1 | grep -A1 'error\[E-SHAPE-FIELD\]'
tessr: error[E-SHAPE-FIELD]: docs/tasks.md:5:1: TK-1's field Size holds no value; expected one of S, M, found no value; the lines below are read only for a text field.
  next: write one of S, M after the field's name: **Size:** S
```

## 3. When `check` judges a shape

`check` judges every Entry of every Registry that declares a shape, after its link checks (UGD-7.1).

| Tree | A shape finding, and `E-CITE-FROM` |
|---|---|
| your working tree | unfinished: listed as `notice[unfinished]`, never an error, but `check` prints no `✓` and exits 1, since a commit of those bytes would be refused (UGD-7.2) |
| a staged tree, a commit | refused |

`--changed` judges an Entry whose bytes changed and, for `E-SHAPE-COUNT`, every change to the Registry's set of
entries.

### 3.1. With which configuration

A shape added where there was none, and a shape that only adds requirements, are read from the Judged tree (UGD-7.1).
A requirement added is one of these:

- a required section or field;
- a cap lowered;
- a place taken off `cited_from`;
- `headings` closed;
- `enforce` raised to `"all"`.

Tessera compares keys one by one, with each key's default written out: a field with no `value` is compared as a
`"text"` field. Any other change to a shape, and any change that loosens one key beside tightening another, is judged by
the
configuration it replaces until it lands.

### 3.2. Which entries

`check` judges the entries bound or followed in the Judged tree, and a heading row bound across a change of storage
kind. An unregistered candidate is judged as unregistered first (UGD-9), and by its shape once it is an Entry.
`E-SHAPE-COUNT` counts every candidate of the Registry, registered or not. A document holding a form error is still
judged: a labelled section written twice is refused both `E-FORM-LABEL` and `E-SHAPE-SECTION`.

## 4. What `tessr mint` and `tessr sync` write

`tessr mint` writes, after the title heading and a blank line:

1. one line per required field, in the declared order, `**<Name>:**` with an empty value. A `granted` field holds the
   grant day;
2. a blank line;
3. one heading per required section, in the declared order, one level below the root, each followed by a blank line.
   It writes a section with a `label` in the first heading label rule of the form whose shape admits that label,
   followed by its `title`. A rule that reads its label at the end of the heading writes the title first.

The skeleton, unfilled, is refused at the commit that would add it.

A provisional mint (UGD-3) leaves a `granted` field empty, since no number is granted yet. `tessr sync` writes
the grant day on that line, in the pass that grants the draft its number, as `tessr mint` does:
`**<Name>:** YYYY-MM-DD`. The day is the one the draft's Ledger row records (UGD-17).

- Sync writes only a line whose value is empty. A line holding a value is the author's, and is judged as written.
- A file or row granted through an `adopt` line is never edited (`tessr help adopt`), so its `granted` field is the
  author's to write.
- `sync --plan` lists each such write, `would write <Name>: <day> <path>:<line>`, with the day a grant made now would
  record.

A `granted` value written by hand, empty or another day, has one fix: the day the Ledger records. So `tessr fix`
writes it, and rewrites the field line `**<Name>:** <day>`. `tessr fix` judges the shapes of the working tree as your
commit will (`tessr help fix`). It plans no other kind: a date, an enum value or a list of addresses is the author's
to choose.

## 5. A shape over existing entries: `enforce = "new"`

`enforce = "new"` judges by the whole shape only the entries its baseline does not hold, so you can declare a shape
over records that do not fit it. It never edits a document.

| | Judged |
|---|---|
| an Entry bound or followed in the baseline, the commit before the one that set `enforce = "new"`, or that commit when it declares the Registry | by the shape's caps alone (section 5.3): grandfathered, by its number, so an edit, a move or a relocation keeps it so |
| a Citation of the Registry whose line was written in the baseline or before, when the Registry declares `cited_from` | no: grandfathered |
| every other Entry and Citation | yes, against the shape your Default branch declares |
| the Registry's Entry count, `E-SHAPE-COUNT` | always: it counts a tree, not an Entry |

### 5.1. The baseline

The baseline is read from your Default branch's first-parent history. Take the unbroken run of versions of
`.tessera/registries.toml` that declare `enforce = "new"` for the Registry, ending at your Default branch. The
baseline is the first parent of the oldest commit of that run. Every clone at one coordinate grandfathers the same
entries.

- An adoption sets what is old. When the commit that set `enforce = "new"` also declares the Registry, the baseline
  is that commit itself, a root included: every Entry it adopts or adds is grandfathered.
- A tree that declares the Registry under `"new"`, on a Default branch that does not declare it or has no commit yet,
  is its own baseline until it lands.
- A file in `citations.debt` (UGD-8.2) has its entries grandfathered as any other: a shape finding is never debt.
- A tree that declares `enforce = "new"` while your Default branch does not has its baseline at your Default branch's
  commit, as the Default branch has once the tree lands. So the shape and the entries it would refuse land in one
  commit: those entries are grandfathered, and the ones the commit adds are judged.
- A shape tightened later keeps the baseline. The entries bound in the baseline stay grandfathered, and those added
  since it meet the tighter shape at the next full `check`.
- A Temporary registry's default policy, rooting, is never grandfathered. A line not yet committed is never
  grandfathered either.
- A `max_entries` is never grandfathered. Over a list that already holds more open tasks, it refuses every commit
  until enough are closed.

`check --json` names each baseline under `"baselines"`: one key per Registry the judging configuration declares under
`"new"`, its value the baseline's 40-hex id, or `"tree"` when the Judged tree is its own baseline. The key is absent
when no Registry declares `"new"`. `tessr status --json` names the baseline in its notice, as `"baseline"`.

### 5.2. The notice

`tessr status` prints one notice per Registry under `"new"`. A notice changes no exit code.

| Case | Notice |
|---|---|
| some grandfathered entries or citations would be refused | `notice[shape]: <key>: <n> grandfathered entries and <m> citations would be refused`, a count of 0 left out, a count of 1 in the singular; `next: list them: tessr status --json; fix each, then set enforce = "all" in [registries.<key>.shape]` |
| none would be | `notice[shape]: <key>: no grandfathered entry or citation would be refused`; `next: set enforce = "all" in [registries.<key>.shape]: every entry fits` |

### 5.3. The caps of a grandfathered Entry

Each cap judges a grandfathered Entry against the larger of two numbers, its limit: the cap, and the size the Entry had
in the baseline. A section directly below the root is judged the same way, against the size it had there. The Entry is
never refused for a missing, misplaced or undeclared section, nor for a field.

| Case | Result |
|---|---|
| the Entry shrinks, or grows back to its limit | passes |
| the Entry or a section grows past its limit | refused `E-SHAPE-LINES`, `E-SHAPE-BYTES` or `E-SHAPE-SECTIONS`, naming the cap and the size in the baseline when that size is the limit |
| a section is added, or retitled when it has no label | the section is new: the plain cap judges it |
| a cap is declared after the baseline | the limit is still the larger of the cap and the size in the baseline, so an Entry that grew past it since is refused |
| a move lengthens the Entry past its limit | refused, though nobody edited the Entry |

`tessr registry move` lengthens an Entry when it rewrites a relative link to a longer path. `tessr registry migrate`
lengthens it when it writes a heading one level deeper, adds a label, writes a title or a label in a longer syntax, or
rewrites a Citation to a longer Address. Each command can also lengthen an Entry of another Registry, which links to or
cites what changes. If a move would take an Entry past its limit, first land a commit that shortens the Entry or raises
the cap.

## 6. Judging a file before it is written: `check --propose`

<!-- replay: not run: a synopsis -->

```
tessr check --propose <path> [--json] < proposed-bytes
```

The command reads from standard input the bytes `<path>` would hold, and judges your working tree with that file in
place. It judges the tree as `check --tree staged --changed` would once those bytes were written and staged. The working
tree's
allowances are off, so a shape finding and `E-CITE-FROM` are refused. It writes nothing. A tool about to write a
file, such as an agent, asks it whether the commit would take the file:

<!-- replay
printf '# Tasks\n\n## TK-1 — Cache reads\n\n**Size:** S\n\nHalf a day.\n' > docs/tasks.md
git add docs/tasks.md && git commit -q -m "Add TK-1" && git push -q origin main
tessr mint decisions "Retry jobs" > /dev/null
printf '# DEC-4 — Retry jobs\n\n**Status:** draft\n' > proposed.md
echo proposed.md >> .git/info/exclude
-->

```
$ tessr check --propose docs/decisions/DEC-4-retry-jobs.md < proposed.md  # exits 1
1 finding in 1 file
tessr: error[E-SHAPE-FIELD]: docs/decisions/DEC-4-retry-jobs.md:3:1: the field Status of DEC-4 does not fit its shape; expected one of proposed, accepted, superseded, found "draft".
  next: write the value of **Status:** as one of proposed, accepted, superseded
stamp: worktree 9ef6872b7531, 1 path differs (9a28393a95c9), proposed docs/decisions/DEC-4-retry-jobs.md 5fd035b55ae5 · default branch 9ef6872b7531 · ledgers 5a278ada93f6
```

- Its output and its exit are `check`'s: 0, 1 or 2.
- The stamp's tree part ends `, proposed <path> <12 hex>`, the first digits of the proposed bytes' blob id. Under
  `--verbose`, its coordinate line ends `; proposed: <path> <blob id>`.
- `<path>` is relative to the repository root. An absolute path inside the working tree is read relative to it.
- A path the disk does not hold is judged as a file the commit would add.
- Under `policy.adopt_on_commit = true` (UG-15.3), an unregistered candidate is not refused, since the commit would
  adopt it.
- A path under `.tessera/` is judged as a staged configuration is (UGD-7.1).
- A path under `.git` or outside the working tree, bytes that are not UTF-8, or `--propose` with `--tree`, is refused
  `E-CLI-USAGE`.

The language server judges your unsaved buffers the same way (UGD-5). UGD-21 gives the Tessera engine's request.

## 7. Two shapes to start from

### 7.1. A log of decisions with fixed fields

This shape fits a File registry of heading rows. Each row holds four fields, a date, the words recorded, the decision
and the entries it informs, and no heading of its own:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.rulings.shape]
headings = "closed"

[[registries.rulings.shape.fields]]
name = "Date"
value = "date"

[[registries.rulings.shape.fields]]
name = "Words"

[[registries.rulings.shape.fields]]
name = "Decision"

[[registries.rulings.shape.fields]]
name = "Informs"
cites = ["decisions", "acceptance"]
```

`tessr setup detect --shape` proposes the fields (UG-14.1), but no `cites` that spans several registries: naming them is your
choice.

### 7.2. A task list, a Temporary registry

Every task carries `Done when`, and some carry `After`, whose values cite other tasks:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.tasks.shape]
headings = "closed"

[[registries.tasks.shape.fields]]
name = "After"
required = false
cites = ["tasks"]

[[registries.tasks.shape.fields]]
name = "Done when"
```

Its owner might tighten it with a `Size` that every new task must carry. `Size` is added to the shape above, and the
tasks written before it are grandfathered (UG-14.3). Tessera's source repository keeps its task list under this shape:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.tasks.shape]
enforce = "new"
headings = "closed"

[[registries.tasks.shape.fields]]
name = "Size"
value = "enum"
values = ["S", "M", "L"]

[[registries.tasks.shape.fields]]
name = "After"
required = false
cites = ["tasks"]

[[registries.tasks.shape.fields]]
name = "Done when"
```
