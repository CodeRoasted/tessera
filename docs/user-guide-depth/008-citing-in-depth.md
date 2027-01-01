# UGD-8 — Citing: Addresses, the Citation grammar and the identity of cited sections

In depth for UG-8, in three parts: how headings and list items become Addresses, under the Default form or a
declared Document form (section 1); the exact token that reads as a Citation, and where citations are read
(section 2); and how a cited section keeps its identity from commit to commit (section 3).

## 1. The Default form and declared Document forms

This part holds the exact rule that turns a heading or a list item into an Address under the Default form, with its
edge cases A1 to A17, and every key, shape and refusal of a declared Document form.

Read it when you need the exact slug of a heading, when your project sets `slugs`, when your documents open with front
matter, when an Address is not the one you expected, or when your documents carry labels of their own and you cite by
them.

### 1.1. Which headings are sections

The Default form applies whenever a Registry declares no Document form. Tessera reads markdown as CommonMark 0.31.2.
Where it reads a file's links and citations, it also reads GitHub's tables, and a line opening `[^` as a GitHub
footnote definition: that line is text, never a link reference definition, and a link written in it is an inline link.

Only the top-level headings of the document are sections. A heading inside a block quote, a list item or fenced code
is not one. ATX and setext headings both count.

If the document has exactly one level-1 heading and it is the first heading, that heading is the Entry's title, and
its content is the Entry root. Otherwise every heading is a section, level 1 included.
A document with no such heading takes the title its front matter states, if any (section 1.6).

A section's parent is the nearest preceding heading of lower level. Skipped levels are allowed: an H4 under an H2 is
the H2's child.

### 1.2. The slug of a heading

A heading's slug is its text in lowercase and without accents. Each run of characters other than `a` to `z` and `0` to
`9` becomes one `-`, and a `-` at either end is dropped.

| Heading | Slug |
|---|---|
| `## Decision` | `decision` |
| `## 2. Options considered` | `2-options-considered` |
| `## Pros & Cons` | `pros-cons` |
| `## Décision finale` | `decision-finale` |
| ``## `tessr adopt` flags`` | `tessr-adopt-flags` |
| `## API v2.1` | `api-v2-1` |
| `## 2026` | `h2026` |
| `## ???` | `section` |
| `## Notes` then `## Notes` | `notes`, `notes-2` |

The exact rule is six steps, applied in this order:

1. Take the heading's inline plain text, with its Anchor (UG-8.3) removed first. Text and the content of code spans
   are kept. Emphasis markers are removed. A link contributes its text, and an image its alt text. Inline HTML is
   dropped. Backslash escapes are resolved. A soft break becomes one space.
2. Apply Unicode NFKD, drop the combining marks (category Mn), then apply full case folding.
3. Replace every maximal run of characters outside `[a-z0-9]` by one `-`, and trim `-` at both ends.
4. If the result is empty, use `section`. If it is all digits, prefix `h`.
5. Keep the first 255 characters, and drop a `-` at their end. Digits alone take an `h` in front, within the 255. Only
   an Address is cut: a link's `#anchor` keeps the whole.
6. Among siblings, which are the headings of one parent, go in document order. Each heading takes its slug if no
   earlier sibling's final slug equals it. Otherwise it takes the first of `<slug>-2`, `<slug>-3`, and so on, that
   none equals.

### 1.3. Addresses of sections and list items

The Address of a section is the Entry id, then the slugs of its ancestors, then its own. The root is left out:
`DEC-3.decision`, `DEC-3.options.option-a`.

List items are addressed by position. A section's direct body runs from its heading to the next heading of any
level. In it, the items of top-level lists are numbered 1, 2, and so on, across all such lists, in document order.
Nested items extend the path: `DEC-3.decision.2`, `DEC-3.decision.2.1`.

Positions count items. The printed marker of an ordered list, such as `5.`, is ignored. The lists of the Entry root
are addressed from the id: `DEC-3.1`.

Paragraphs, tables and code blocks are not addressable.

An Address is an id, then any number of segments, each after a dot. The id is the prefix, `-`, and the number in
decimal with no leading zero. A segment is one of four things:

| Segment | Grammar |
|---|---|
| an Anchor | `[A-Za-z][A-Za-z0-9-]{0,31}`, declared in the document as `{#id}` (UG-8.3) |
| a slug | `[a-z0-9]+ ( "-" [a-z0-9]+ )*`, not all digits; under `slugs = "unicode"`, runs of categories L, M and N, in NFC |
| a position | `[1-9][0-9]*` |
| a label part | one dot-separated part of a declared label (section 1.8) |

The Default form resolves anchors, slugs and positions. A declared form resolves its labels, and nothing else.

Addresses are case-sensitive. `DEC-1.Decision` does not resolve, and `E-RESOLVE-ADDRESS` names the existing Address,
`DEC-1.decision`.

### 1.4. What a reworded heading does

A reworded heading changes the Address, and is a new title: `tessr check` refuses each Citation of the former Address with
`E-CITE-IDENTITY`, and you say where the section is, with `tessr fix renumber` (UG-8.4). `tessr resolve` of the former Address
refuses `E-RESOLVE-SECTION`.

A heading or a list item inserted earlier shifts duplicate suffixes and positions the same way. An Anchor keeps an
Address through all of these.

The descendants of an anchored node are addressed from it: `DEC-3.d4.rationale`, `DEC-3.d4.2`. An anchored node has
one Address, and its slug path stops resolving. A document holding an Anchor error addresses nothing until it is
fixed.

### 1.5. The `slugs` option

`slugs` is declared once for the whole project, in the `[project]` table of `registries.toml` (UGD-15). It is never
declared per Registry, and a declared form (section 1.8) does not use it.

| Value | Effect on the slug rule of section 1.2 |
|---|---|
| `"ascii"`, the default | Step 3 keeps `[a-z0-9]`. |
| `"unicode"` | Step 2 runs NFKD, drops a combining mark only when its base is an ASCII letter, applies full case folding, drops such a mark again, then applies NFC. The order and the meaning of "base" are those UGD-16.1 states for a title's slug. Step 3 keeps characters of categories L, M and N. In step 4, "all digits" means category Nd. |

Tessera fixes the Unicode version (15.0.0), the duplicate suffix and the Anchor syntax. None of them is declared.

### 1.6. Front matter

A markdown file opens with front matter when its first line is `---` and a later line is `---` or `...`. The front
matter runs from the first line through the first such later line. Each delimiter may be followed by spaces and
tabs.

A file opens with no front matter when its first line is anything else, such as a blank line, a byte order mark,
`----` or `+++`, or when its `---` is never closed.

Tessera sets the block aside because CommonMark would read its first line as a thematic break and its last as a
setext underline, which turns the line above it into a heading.

For addresses, front matter is not markdown:

- Every Document form, the Default form and a declared one alike, reads its lines as blank lines. So do the rows of
  a File registry (UGD-12). It holds no heading, list item, table or code, so the first heading after it may be the
  Entry's title.
- Lines and bytes keep their numbers in the file, and the front matter belongs to the root (A17).
- No line of it is a field, a key or a `**<Name>:**` line, since an Entry's lead starts after its title heading
  (UGD-14).
- It may state the Entry's title. When the document has no title heading (section 1.1), the value of the front
  matter's `title` key is the Entry's title, as `brief`, `status`, the doors and a rename read it: one line
  `title: <value>` at the start of its line, the value a YAML scalar written on that line alone, plain
  (`title: Fee market change`), single-quoted or double-quoted. Front matter holding two `title` lines, a value
  continued on the next line, a block scalar (`|`, `>`), a flow collection, `~` or `null`, or a double-quoted escape
  other than `\\`, `\"`, `\/` and `\t`, states no title. A title heading wins over it, and it declares no id.

For citations, front matter is read whole, as a YAML file is (UGD-8.2):

- Every Address in it is a Citation, the Entry's own id included, since an Entry declares its id only on its title
  heading line.
- It holds no markdown link, so the link check C5 (UGD-7.1) judges none in it, and `tessr registry move` rewrites
  none.

#### 1.6.1. Front matter written for a site generator

Docusaurus, Hugo and MkDocs read front matter fields that often hold paths. A path whose file name is an id followed
by `.md`, such as `related: docs/spec/SPEC-1.md`, cites section `md` of `SPEC-1`. `check` refuses it
`E-CITE-SECTION`.

Write the Entry's Address instead, `related: SPEC-1`, and `check` passes. A path to the Entry's whole file name,
`related: docs/spec/SPEC-1-wire-format.md`, passes too, since it cites `SPEC-1`.

No setting leaves one field of the front matter out of the Citation scope: `citations.exclude` and
`citations.history` (UGD-15) take whole files.

### 1.7. The Default form's edge cases, A1 to A17

- A1 Suffixes skip every earlier sibling's final slug. `Notes`, `Notes`, `Notes 2` give `notes`, `notes-2`,
  `notes-2-2`, unique in one pass.
- A2 An anchored heading still takes its slug among its siblings, and an anchored item its position slot. Anchoring
  never moves a sibling's Address.
- A3 An Anchor is a whitespace-delimited token. `## Decision{#d5}` is text, with the slug `decision-d5`.
- A4 Anchors are recognised on the raw source, so `\{#d4}` is text: the escape writes a literal `{#x}`.
- A5 A token that is exactly `{#…}` and breaks the Anchor's grammar (section 1.3) is refused `E-FORM-ANCHOR`. `{# d4}`
  is text, as is any token that merely contains `{#…}` (A3).
- A6 An Anchor inside inline markup (`*x {#d4}*`, a code span, link text) is not the last token, so it is text.
- A7 Entity and numeric references are decoded as CommonMark does: `caf&eacute;` gives `cafe`. Inside a code span
  they stay literal.
- A8 A hard line break becomes one space, like a soft break.
- A9 An Anchor on the title is refused: the title is the root, addressed by the id alone.
- A10 Content before the title belongs to the root, and its items are numbered first.
- A11 Anchors are unique. They are compared to each other and to slugs case-insensitively, while resolution stays
  case-sensitive.
- A12 An Anchor may not equal any top-level section's final slug, suffixed or anchored included. Deeper slugs are
  not compared, since they have two segments or more. The anchored heading's own final slug is not compared either:
  `## Decision {#decision}` names one node by one Address, so nothing is ambiguous, and it is what the first
  migration of UGD-16.2 writes. Another heading's slug is still refused: `## Decision` then `## Other {#decision}`.
- A13 Only a list that is a direct child of an item extends the path. A list in a block quote in an item is not
  addressable.
- A14 An item's Anchor is the first token of a first block that is a paragraph, followed by whitespace. Otherwise the
  item has none.
- A15 The Unicode version is 15.0.0, fixed by Tessera, which carries its own tables and never reads the runtime's.
- A16 Two adjacent Anchor tokens on one node are refused.
- A17 A range covers whole lines. A section runs from its heading's first line to its last non-blank line before the
  next heading of the same or lower level, subsections included. An item runs from its marker line to its last
  non-blank line. The root is the whole file. Bytes are 0-based and half-open, lines 1-based and inclusive.

### 1.8. A declared form: label rules

A declared form states how your team writes its labels, and those labels are the Entry's only addresses. It is a list
of label rules, `registries.<key>.document.labels` (UGD-15). UG-16.3 gives the steps to declare one. Beyond
those steps:

- Your working tree is judged in the form it declares (UGD-7.1). So after the declaration, `tessr check` refuses each
  Citation whose Address the change moves with `E-CITE-STALE` and its new Address, and `tessr fix` rewrites it.
- To back out of a declaration once it landed, revert its commit: `git revert <commit>`, or `git revert -m 1
  <commit>` for a merge commit. The former addresses resolve again, and a Citation of a label is refused until you
  correct it back.

This declaration reads a Registry `spec` whose headings are numbered `## 1 Frames` and `### 1.1 Header`, and whose
items are written `- D1. The header is 8 bytes.`:

<!-- replay
git init -q --bare -b main spec.git
mkdir spec && cd spec && git init -q -b main
mkdir -p .tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "spec"' '' '[allocator]' 'remote = "origin"' '' '[registries.spec]' 'prefix = "SPEC"' 'title = "Specifications"' 'counter_start = 1' '' '[registries.spec.storage]' 'kind = "directory"' 'path = "docs/spec"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[registries.spec.document]' 'kind = "markdown"' '' '[[registries.spec.document.labels]]' 'on = "heading"' 'shape = "number"' 'syntax = "{label} "' 'required = true' '' '[[registries.spec.document.labels]]' 'on = "item"' 'shape = "code"' 'syntax = "{label}. "' 'scope = "parent"' > .tessera/registries.toml
mkdir -p docs/spec
printf '%s\n' '# SPEC-1 — Wire format' '' 'Every message is one frame.' '' '## 1 Frames' '' '### 1.1 Header' '' '- D1. The header is 8 bytes.' '- D2. The length is big-endian.' '' '### 1.2 Body' '' '## 2 Errors' > docs/spec/SPEC-1-wire-format.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../spec.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
-->
<!-- replay: in spec -->
<!-- replay: shows sed -n '/^\[registries\.spec\.document\]/,$p' .tessera/registries.toml -->

```toml
$ sed -n '/^\[registries\.spec\.document\]/,$p' .tessera/registries.toml
[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.spec.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"
```

Under it, this document:

<!-- replay: shows cat docs/spec/SPEC-1-wire-format.md -->

```markdown
$ cat docs/spec/SPEC-1-wire-format.md
# SPEC-1 — Wire format

Every message is one frame.

## 1 Frames

### 1.1 Header

- D1. The header is 8 bytes.
- D2. The length is big-endian.

### 1.2 Body

## 2 Errors
```

has the addresses `SPEC-1` (the root, from the title to the end), `SPEC-1.1`, `SPEC-1.1.1`, `SPEC-1.1.1.D1`,
`SPEC-1.1.1.D2`, `SPEC-1.1.2` and `SPEC-1.2`. Once the declaration is on the Default branch:

```
$ tessr resolve SPEC-1.1.1.D2
SPEC-1.1.1.D2	docs/spec/SPEC-1-wire-format.md:10-10	bytes 113-145	bound
stamp: default branch 17caa6e9a971 · ledgers 5f776a4723fc
```

Tessera checks that every Address is unique. It does not check that `1.1` sits under `1`.

#### 1.8.1. The keys of a label rule

| Key | Meaning |
|---|---|
| `on` | the node kind carrying the label: `"heading"` (every heading except the root title, section 1.1), `"item"` (a list item at any depth) or `"paragraph"` (a paragraph of a section, outside a list and a block quote, that opens with a `code` label and `. `; a paragraph no rule matches is no node, rule S22, UGD-15.8) |
| `shape` | what a label is: one of the four shapes below |
| `syntax` | how the label is written: literals around exactly one `{label}` field, and at most one of each identity field of section 1.8.4; `{{` and `}}` are literal braces; any other brace is refused (`E-CONFIG-SCHEMA`, format `tessera-label-syntax`) |
| `at` | `"start"` (default): the node's text begins with the syntax; `"end"`: it ends with it |
| `scope` | `"entry"` (default): the Address is `<id>.<label>`; `"parent"`: the Address of the nearest labelled ancestor, then `.<label>` (with no labelled ancestor, `<id>.<label>`) |
| `required` | `true` (headings only): every non-root heading carries the label of one of the heading rules marked `required`. Once one heading rule is marked, every heading rule of the form must be: one left unmarked, or marked `false`, is refused `E-CONFIG-SEMANTIC` at that rule (rule S22, UGD-15.8) |

#### 1.8.2. The four shapes

| Shape | A label is | Examples |
|---|---|---|
| `"number"` | `[1-9][0-9]*(\.[1-9][0-9]*)*`, the author's own numbering | `4`, `4.1`, `4.1.2` |
| `"section"` | `[1-9][0-9]*[a-z]?(\.[1-9][0-9]*[a-z]?)*`, a numbering with at most one lowercase letter after each part, read as written | `7a`, `7a.1`, `5.4a`, `14a` |
| `"code"` | `[A-Za-z]+[1-9][0-9]*` | `D4`, `AC12`, `Q3` |
| `"token"` | `[A-Za-z][A-Za-z0-9-]{0,31}`, for a delimited syntax such as `{#…}` | `d4`, `decision-x` |

A label has at most 255 characters. A longer one is no label.

#### 1.8.3. How a rule matches a node

A node's text is its raw source before inline parsing, so `\{#d4}` never matches (as A4).

- For a heading, the text is the inline content without its ATX markers or setext underline, trimmed.
- For an item, it is the item's first block if that block is a paragraph, from its first character.

The syntax is matched anchored at the text's start (`at = "start"`) or end (`at = "end"`). Literals match exactly, and
`{label}` matches by its shape, leftmost-greedy.

The label is what `{label}` matched. It contributes one Address segment per dot-separated part: `4.1` gives `.4.1`.
Ancestry follows section 1.1, and an item's parent is its enclosing item, else its section.

| Team convention | Rule | Address |
|---|---|---|
| `### 4.1 Registry form` | heading, `number`, `"{label} "` | `DOC-2.4.1` |
| `## 4. Forms` | heading, `number`, `"{label}. "` | `DOC-2.4` |
| `- D4. Ledger is per registry.` | item, `code`, `"{label}. "` | `DEC-1.D4` |
| `## Decision {#d4}` | heading, `token`, `" {{#{label}}}"`, `at = "end"` | `DEC-1.d4` |
| `## DEC-6.D1 — Keep the index` | heading, `code`, `"{id}.{label} — "` | `DEC-6.D1` |
| `## DEC-006.D1 — Keep the index` | heading, `code`, `"{PREFIX}-{n:03}.{label} — "` | `DEC-6.D1` |

#### 1.8.4. Identity fields

A syntax may also hold the Entry's own identity:

| Field | Reads |
|---|---|
| `{PREFIX}` | the Entry's prefix, or a former one read as the declared one (UGD-15) |
| `{n}` | its number, `[1-9][0-9]*` |
| `{n:0W}` | its number rendered with at least W digits, as a file-name template renders it: `{n:03}` reads `006`, `119` and `1234`, never `0006` |
| `{id}` | `{PREFIX}-{n}` |

A syntax holds at most one number field and at most one prefix field, and `{id}` counts as one of each. A literal
stands between every two fields.

Only the label adds a segment: the identity fields add none. The text a rule reads as a node's label, its identity
fields
included, declares that node and cites nothing (UGD-8.2).

#### 1.8.5. Unlabelled nodes

An unlabelled node is not addressable: it has no slug and no position. Its bytes belong to the range of its nearest
labelled ancestor, or of the root. Ranges follow A17. Content before the first labelled node belongs to the root.

The `document` table takes `unlabelled`, whose default is `"none"`. With `unlabelled = "default"`, a node no rule
labels keeps the Address the Default form gives it (sections 1.1 to 1.3), computed as with no declared form. A team that
labels its decisions and leaves its other headings plain then keeps every Address. A labelled node has its label's
Address alone.

### 1.9. What `E-FORM-LABEL` refuses

`E-FORM-LABEL` is located at `<path>:<line>:<col>`. It refuses:

- two rules matching one node;
- two nodes reaching one Address, compared case-insensitively as A11 compares anchors, while resolution stays
  case-sensitive;
- a non-root heading that carries the label of none of the rules marked `required`, one finding per heading whatever
  the number of those rules;
- a heading rule matching the root title, since the root is addressed by the id alone (as A9);
- a label whose identity fields name another Entry: its prefix is neither the Entry's nor a former one, or its
  number is another. `## DEC-7.D1 — Copied` in `DEC-6` is refused at its line. Its `found` is `DEC-7.D1 in DEC-6`
  and its `next:` is `write DEC-6 in this heading's label, or move the section to DEC-7`. The heading is never left
  unlabelled;
- under `unlabelled = "default"`, an unlabelled node whose default Address equals a label's Address, compared as A11
  compares anchors. It is refused at the unlabelled node.

A document holding a label error answers no `tessr resolve` or `tessr brief` of its sections until it is fixed. Each
is refused with that error. Here a heading `## Notes` was added to `SPEC-1`:

<!-- replay
printf '\n## Notes\n' >> docs/spec/SPEC-1-wire-format.md
git add docs/spec
-->

```
$ tessr check --tree staged  # exits 1
1 finding in 1 file
tessr: error[E-FORM-LABEL]: docs/spec/SPEC-1-wire-format.md:16:4: a heading lacks a required label; expected every node at most one label, every address unique, every required label present, no label on the root title, every label naming its own entry, found Notes.
  next: write the label as "<label> " (number) in this heading
stamp: staged 17caa6e9a971, 1 path differs (c68c62c0c8d1) · default branch 17caa6e9a971 · ledgers 5f776a4723fc
```

The label error hides no other finding. `check` still judges every Citation of a section of `SPEC-1` against the
headings its form reads, each one labelled once and well.

- A Citation of an Address none of them holds is `E-CITE-SECTION`. Its message ends `; the entry's form is refused
  at docs/spec/SPEC-1-wire-format.md:16:4 (E-FORM-LABEL), and a heading its repair labels may hold it`. Its `next:`
  is `repair the form at docs/spec/SPEC-1-wire-format.md:16:4, then check again: tessr check; if no heading is meant
  to hold <segment>, correct the address`.
- An Address two of its headings hold is refused the same way, saying `two of its headings hold <segment>`.

#### 1.9.1. The `next:` line of `E-FORM-LABEL`

The `next:` writes the syntax as a document holds it, with `{{` and `}}` as single braces and `{label}` as `<label>`. A
syntax with another mark than UGD-20.1 lets a `next:` repeat stands in `found`, as the configuration writes it. The rule
`" {{#{label}}}"` reads `write the label as the syntax named above (token) in this heading`, and `found` ends `; the
label's syntax is " {{#{label}}}"`. With several rules marked `required`, it names each, in the order the form declares
them, the last after ` or `: `write the label as "<label>. " (section) or "<label> " (section) in this heading`.

When `check` judges a form change (UGD-7.1) that `tessr registry migrate` writes (UGD-16.2), and your working tree, its
configuration valid, declares the Registry in the form being judged, the `next:` is one step of the order of commits
that ends the change:

- For a file whose bytes are those of `HEAD`, it is `tessr registry migrate <registry>`, which labels every heading.
- For a file you changed, or a new one, it is `commit <path> in a commit that leaves out .tessera/registries.toml`.

The migration never writes a file that holds an uncommitted change. So that file's own lines are committed first,
judged by the form your Default branch declares, and the migration then labels them with the others (UG-16.3).

### 1.10. Two declarations to copy

#### 1.10.1. Anchors on every heading, required

This declaration reads `{#id}` anchors as the Default form does, and refuses a heading without one:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.decisions.document]
kind = "markdown"

[[registries.decisions.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true

[[registries.decisions.document.labels]]
on = "item"
shape = "token"
syntax = "{{#{label}}} "
```

Its anchored addresses equal the Default form's (`DEC-3.d4`). Unlike the Default form, it gives an unanchored item
no Address. `tessr registry migrate` moves a Registry from the Default form to this one, and rewrites every
Citation whose Address changes (the first migration of UGD-16.2).

#### 1.10.2. Labels in HTML comments

No renderer shows an HTML comment. When your documents are read on a site that shows a `{#id}` Anchor as text, write
your labels as comments at the end of the line:

<!-- replay
cd ..
git init -q --bare -b main note.git
mkdir note && cd note && git init -q -b main
mkdir -p .tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "note"' '' '[allocator]' 'remote = "origin"' '' '[registries.note]' 'prefix = "NOTE"' 'title = "Notes"' 'counter_start = 1' '' '[registries.note.storage]' 'kind = "directory"' 'path = "docs/notes"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[registries.note.document]' 'kind = "markdown"' > .tessera/registries.toml
printf '%s\n' '' '[[registries.note.document.labels]]' 'on = "heading"' 'shape = "token"' 'syntax = " \074!-- #{label} --\076"' 'at = "end"' '' '[[registries.note.document.labels]]' 'on = "item"' 'shape = "token"' 'syntax = " \074!-- #{label} --\076"' 'at = "end"' 'scope = "parent"' | sed 's/\\074/</; s/\\076/>/' >> .tessera/registries.toml
mkdir -p docs/notes
printf '# NOTE-1 — Retention\n\n## Decision \074!-- #decision --\076\n\n- Keep logs 30 days. \074!-- #logs --\076\n- Drop traces after a week.\n\n## Context\n' > docs/notes/NOTE-1-retention.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../note.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
-->
<!-- replay: in note -->
<!-- replay: shows sed -n '/^\[\[registries\.note\.document\.labels\]\]/,$p' .tessera/registries.toml -->

```toml
$ sed -n '/^\[\[registries\.note\.document\.labels\]\]/,$p' .tessera/registries.toml
[[registries.note.document.labels]]
on = "heading"
shape = "token"
syntax = " <!-- #{label} -->"
at = "end"

[[registries.note.document.labels]]
on = "item"
shape = "token"
syntax = " <!-- #{label} -->"
at = "end"
scope = "parent"
```

<!-- replay: shows cat docs/notes/NOTE-1-retention.md -->

```markdown
$ cat docs/notes/NOTE-1-retention.md
# NOTE-1 — Retention

## Decision <!-- #decision -->

- Keep logs 30 days. <!-- #logs -->
- Drop traces after a week.

## Context
```

```
$ tessr resolve NOTE-1.decision
NOTE-1.decision	docs/notes/NOTE-1-retention.md:3-6	bytes 24-120	bound
stamp: default branch d4f0dd5be4d5 · ledgers 01c6c280f771
$ tessr resolve NOTE-1.decision.logs
NOTE-1.decision.logs	docs/notes/NOTE-1-retention.md:5-5	bytes 56-92	bound
stamp: default branch d4f0dd5be4d5 · ledgers 01c6c280f771
```

Put an item's comment at the end, as here. A list item whose text starts with `<!--` begins an HTML block, which is
no paragraph, so a label at its start is never read.

This is a declared form, so an unlabelled node has no Address: `NOTE-1.context` and the second item resolve to
nothing.

### 1.11. When no migration covers the change

`tessr registry migrate --plan` refuses the change `E-MIGRATE-FORM`. Go on with `tessr check`, then `tessr fix`, as
steps 3 and 4 of UG-16.3 say.

## 2. Citations: the grammar, and where they are read

This part holds the exact token that reads as a Citation, what leading zeros mean, how a Citation of another
repository is judged, which files and which parts of a file are read, and how history and debt files differ.

Read it when a token is not read as you expected, when you cite another repository, when a link or an id should cite
nothing, or when a file's citations are history or debt.

### 2.1. The token

A Citation is a declared prefix, a hyphen and a number, then any number of segments, each after a dot: `DEC-12`,
`DEC-12.decision`, `DEC-12.options.2`. Exactly, it is a maximal match of

<!-- replay: not run: the grammar of a Citation, which no command prints -->

```
(?<![A-Za-z0-9_-]) PREFIX "-" [1-9][0-9]* ( "." segment )*
```

`PREFIX` is a declared prefix, a Registry's or the Global registry's (UG-12), matched case-sensitively. `segment`
follows the grammar of an Address (UGD-8.1). A match that follows `::` belongs to a Citation of another repository
(section 2.4).

The rules at the token's edges:

- The token starts where no letter, digit, `_` or `-` stands just before it, so neither `XDEC-12` nor `my-DEC-12`
  cites anything.
- The match is extended segment by segment only while the next `.` is followed by a character a segment can start
  with. A final `.` followed by whitespace, a closing bracket or the end of the line is punctuation, never a
  segment: `see DEC-3.` cites `DEC-3`.
- A number of more than 4,300 digits, leading zeros left out, is the number of no Entry: `E-CITE-UNKNOWN`.
- The character after the match must not be `[A-Za-z0-9_]`, so `DEC-1x` and `DEC-11` never yield `DEC-1`. A `-` may
  follow: `DEC-1-use-postgres.md` cites `DEC-1`.
- A range cites its two ends. `DEC-5–DEC-13`, with an en or em dash, spaced or not, is two citations, `DEC-5` and
  `DEC-13`, exactly as `DEC-5 to DEC-13` is. The entries between them are not cited, since an Address is never
  inferred. Cite an Entry by its own Address when its citers matter. A hyphen is no range separator: `DEC-5-DEC-13`
  reads `DEC-5` alone, because a token never starts right after `-`.

#### 2.1.1. A segment that does not resolve

A segment that does not resolve is still part of the token. `DEC-12.md` written in prose is a Citation of section
`md` of `DEC-12`, and `check` refuses it `E-CITE-SECTION`. No segment is ever read as a file extension. The `next:`
depends on where the token is written:

| Where the token is written | Its `next:` |
|---|---|
| a markdown file's body | `correct the address`; where the token is the name of a file git tracks, such as `DEC-1.md` under a `{PREFIX}-{n}.md` template, ``correct the address; a file name in prose is written in a code span (`DEC-1.md`)`` |
| a file other than markdown, or a markdown file's front matter, both read whole (section 2.5) | `correct the address; the text is read whole, so no markup exempts a token` |

In a YAML file:

<!-- replay
cd ..
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p .tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' > .tessera/registries.toml
mkdir -p docs/decisions
printf '%s\n' '# DEC-1 — Use Postgres' '' '## Decision' '' 'Store jobs in Postgres.' > docs/decisions/DEC-1-use-postgres.md
printf '%s\n' '# DEC-2 — Cache reads' '' '## Decision' '' 'Reads go through a cache.' > docs/decisions/DEC-2-cache-reads.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
mkdir deploy && printf 'source: DEC-1.md\n' > deploy/db.yaml
git add deploy && git commit -q -m "Deploy the database"
-->
<!-- replay: in acme -->

```
$ tessr check --tree HEAD 2>&1 | grep -A 1 E-CITE-SECTION
tessr: error[E-CITE-SECTION]: deploy/db.yaml:1:9: DEC-1.md: DEC-1 resolves, its section does not, and did not where the line was written; expected an address under DEC-1 (decision), found DEC-1.md.
  next: correct the address; the text is read whole, so no markup exempts a token
```

#### 2.1.2. A Former prefix

A Registry's Former prefix is one its Ledger records and the configuration no longer declares (UGD-16.2). A token
written in a Former prefix is scanned as a Citation is, in the same scope, an Entry's own id included. It is that
Registry's Citation, refused `E-CITE-STALE` with its one rewrite, the declared prefix in its place. In a history
file it is listed with that code and is never a finding. A zero-padded lookalike in a Former prefix is not read.

### 2.2. Leading zeros: `cite_policy`

The cite policy of the prefix's Registry says what leading zeros mean. Each Registry declares `cite_policy` for its
own prefix, and the Global registry declares it in `[global]`.

| `cite_policy` | A number written with leading zeros |
|---|---|
| `"relaxed"`, the default | is read as the number: `DEC-5`, `DEC-05` and `DEC-005` all cite `DEC-5`, and `DEC-005.2` cites `DEC-5.2`. The digits in the grammar above are `0*[1-9][0-9]*`. A segment is read as written, so `DEC-5.02` cites section `02`. Every reader reads it so: `check`, `brief`, `resolve` given `DEC-005`, the editor and the MCP door. A finding on it names the token as written, then the Address it reads |
| `"strict"` | is no Citation: it is a zero-padded lookalike, reported (section 2.3) |

Set `strict` when the tree holds another numbering of the prefix, such as a history of records numbered before
Tessera. Under `relaxed`, a padded id written for that numbering cites today's Entry of the same number. `tessr init`
writes `cite_policy = "strict"` for a Registry whose prefix the tree numbers a second time in documents, and says so
(UGD-15).

A token whose digits are all `0`, `DEC-000`, cites nothing under either policy. A rewrite keeps the digits as
written: `tessr fix renumber` turns `DEC-005.2` into `DEC-005.3`.

### 2.3. Zero-padded lookalikes

A zero-padded lookalike exists under `cite_policy = "strict"` alone. It is a token that would be a Citation but for
leading zeros in its number: `DEC-001.2`, `DEC-007`. Outside markdown code it is no Citation, and `check` reports it.

The finding depends on the width its Registry's file-name template pads to. `{n:03}` pads to 3 digits.

| The lookalike | Its finding | `tessr fix` |
|---|---|---|
| padded to the template's width, `DEC-007` where the template pads to 3 | `E-CITE-PADDED` | rewrites it, as section 2.3.3 says |
| padded to another count of digits, `DEC-0015` or `DEC-05` where the template pads to 3, or any padded token where the template pads no number (a File registry's and the Global registry's included) | `E-CITE-WIDTH`: it may cite another numbering of the same prefix, such as a history written before Tessera | never rewrites it |

In a history file (section 2.10) a lookalike is no finding. An ignore item accepts one by its code and its token as
written (UGD-7.3).

#### 2.3.1. `E-CITE-WIDTH`

In a markdown file's body, the `next:` of `E-CITE-WIDTH` offers a code span, as the `notes.md` example of section 2.3.3
shows. In a text read whole (YAML, front matter, source or plain text), no markup exempts a token, so it offers a
directive on the token's line, `tessr:ignore <reason>` (UG-8.7), or the exclusion of its file. Under a `{n:03}` template and `cite_policy = "strict"`, in a YAML file:

<!-- replay
cd ..
git init -q --bare -b main padded.git
mkdir padded && cd padded && git init -q -b main
mkdir -p .tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "padded"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' 'cite_policy = "strict"' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n:03}-{title}.md"' > .tessera/registries.toml
mkdir -p docs/decisions
printf '%s\n' '# DEC-001 — Use Postgres' '' '## Decision' '' '- Store jobs in Postgres.' '- Keep one database.' > docs/decisions/DEC-001-use-postgres.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../padded.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
mkdir deploy && printf 'name: jobs\n  ref: DEC-0001\n' > deploy/db.yaml
git add deploy
-->
<!-- replay: in padded -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 E-CITE-WIDTH
tessr: error[E-CITE-WIDTH]: deploy/db.yaml:2:8: DEC-0001 reads as DEC-1 but for a padding of 4 digits, where registry decisions pads the numbers of its file names to 3 digits, never those of its ids, so it may cite another numbering of DEC; expected an address without leading zeros, found DEC-0001.
  next: if it means DEC-1, write DEC-1; if it cites another numbering, write tessr:ignore <reason> on its line, or list its file in citations.exclude
```

#### 2.3.2. The two exemptions

A `{n:03}` template renders file names that hold such a token, `DEC-001-declared-desired-state….md` or
`SPEC-001-…/README.md`, and those names appear in links, paths and scripts. Two exemptions keep them silent, and no
others:

| Exemption | The token | Examples |
|---|---|---|
| E1, a path component | follows `/` | `docs/decisions/DEC-001-x.md`, `](docs/spec/SPEC-001-x/README.md)`, `/DEC-007.md` |
| E2, a rendered title follows | its number is followed by `-` and a character a slug can begin with, under the project's slug policy | `DEC-001-declared-…`, `SPEC-001-minting-…` |

An Address never continues with `-`, so the shape E2 exempts is a file name, never a mistyped Address.

Every other lookalike is reported: `see DEC-001.2`, `(DEC-007)`, `DEC-007,`, `DEC-007` at the end of a line, and a
padded file name written bare in prose with no title, `DEC-007.md`. Its `.md` reads as a segment, never an
extension: `DEC-007.md` resembles `DEC-7.md`, Entry `DEC-7`, section `md`.

#### 2.3.3. `E-CITE-PADDED` and its repairs

The `next:` of an `E-CITE-PADDED` names the Address it resembles, segments included, with how that Address reads
(`DEC-1.2`: Entry `DEC-1`, section `2`).

Two cases name no plain rewrite:

- The Ledger your clone holds never granted the Entry the token resembles. The finding says so and names no rewrite.
  Its `next:` is to correct the number, and `tessr fix` leaves the token.
- The number is above the counter of your clone's view of a remote's Ledger. The Entry may have been granted since your
  last fetch, so the `next:` is to fetch, then to judge again, `tessr system fetch && tessr check --fetched`, which
  names the rewrite.

The repairs that the `next:` names, and that `tessr fix --plan --json` lists for the finding under `fix_plan.rewrites`:

| The lookalike | Where | Its repairs |
|---|---|---|
| with segments, such as `DEC-001.2` or `DEC-007.md` | a markdown file's body | the Address it resembles (`DEC-1.2`), the Entry alone (`DEC-1`), or the file name in a code span |
| with segments | a file other than markdown, or front matter | the Address it resembles, or the Entry alone; `next:` says the text is read whole, offers no code span, and ends `; if it is a fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude` |
| with no segment, such as `DEC-007` | a markdown file's body | the Address it resembles (`DEC-7`) alone: it is no file name, and `tessr fix` rewrites it, once the Ledger granted `DEC-7` |
| with no segment | a file other than markdown, or front matter | the Address it resembles, a directive on its line, or the exclusion of its file: it may be a deliberate fixture, so `next:` is `if it means DEC-7, write DEC-7; if it is a fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude`, `fix_plan.rewrites` lists the rewrite, and `tessr fix` plans none |

Under `file_name = "{PREFIX}-{n:03}-{title}.md"`, the same lookalike in a YAML file, then in a markdown file's body,
beside `DEC-0001`, padded to 4 digits:

<!-- replay
printf 'name: jobs\n  ref: DEC-001.2\n' > deploy/db.yaml
printf '# Notes\n\nsee DEC-001.2 and DEC-0001\n' > notes.md
git add deploy notes.md
-->

```
$ tessr check --tree staged 2>&1 | grep -A 1 'error\[E-CITE-'
tessr: error[E-CITE-PADDED]: deploy/db.yaml:2:8: DEC-001.2 reads as DEC-1.2 but for the zeros of its number, so it cites nothing; expected an address without leading zeros, found DEC-001.2.
  next: write the address DEC-1.2 (entry DEC-1, section 2) or the entry DEC-1 alone; the text is read whole, so no markup exempts a token; if it is a fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude
tessr: error[E-CITE-PADDED]: notes.md:3:5: DEC-001.2 reads as DEC-1.2 but for the zeros of its number, so it cites nothing; expected an address without leading zeros, or a file name in a code span, found DEC-001.2.
  next: write the address DEC-1.2 (entry DEC-1, section 2) or the entry DEC-1 alone, or put a file name in a code span (`DEC-001.2`)
tessr: error[E-CITE-WIDTH]: notes.md:3:19: DEC-0001 reads as DEC-1 but for a padding of 4 digits, where registry decisions pads the numbers of its file names to 3 digits, never those of its ids, so it may cite another numbering of DEC; expected an address without leading zeros, found DEC-0001.
  next: if it means DEC-1, write DEC-1; if it cites another numbering, list its file in citations.exclude, or write it in a code span
```

### 2.4. Citing another repository

A Citation of another repository is written `<scope>::<Address>`: a Scope, which follows the grammar of
`project.scope` (UGD-15), two colons, then an Address of any prefix, as in `logcraft::DEC-10.2`.

- It is one token. No Citation of this repository starts inside it, and no declared name is matched inside it, the
  Scope word included. So `logcraft::DEC-10` never cites your own `DEC-10`.
- It is read where a Citation is, a markdown link's destination included. In markdown code it cites nothing.
- Written with your repository's own Scope, it cites your own Entry: `tessr::DEC-1`, in a repository whose Scope is
  `tessr`, is a Citation of your `DEC-1`. A padded id or a Provisional id after it gets the finding the bare id gets,
  located at the id, and a rewrite keeps the `tessr::`.

A repository cites only the scopes its `[scopes]` tables declare (UGD-15). Any other is refused:

<!-- replay
cd ..
git init -q --bare -b main tessr.git
mkdir tessr && cd tessr && git init -q -b main
mkdir -p .tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "tessr"' 'scope = "tessr"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[scopes.logcraft]' 'url = "https://example.invalid/logcraft.git"' > .tessera/registries.toml
mkdir -p docs/decisions
printf '%s\n' '# DEC-1 — Use Postgres' > docs/decisions/DEC-1-use-postgres.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../tessr.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
printf '# Notes\n\nSee logcraft::DEC-10, other::DEC-2.\n' > docs/notes.md
git add docs/notes.md
-->
<!-- replay: in tessr -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 E-CITE-SCOPE
tessr: error[E-CITE-SCOPE]: docs/notes.md:3:23: other::DEC-2 cites scope other, which the configuration declares no table for, so this repository does not cite it; expected a scope a [scopes] table declares (logcraft), or tessr, this repository's own, found other::DEC-2.
  next: to cite other, declare it in .tessera/registries.toml: [scopes.other] with its url; else correct the scope
```

#### 2.4.1. How such a Citation is judged

`tessr sync` and `tessr system fetch` fetch each declared Scope: its Default branch tip at depth 1, and its ledgers
whole. They fetch into a store of the Scope's own, `$GIT_DIR/tessera/scopes/<scope>.git`, and never into your clone's
own objects, so your clone's shallow file never changes.

A command-line `check`, `brief` or `resolve` fetches once when its first judgement holds a Citation of a Scope never
fetched, or one refused at the fetched tip. The commit hook fetches only for a commit refused for nothing but numbers
above the view (UGD-7.1). The doors and `check --fetched` never fetch.

Each Citation of a declared Scope is then one of three things:

- Verified, when its Address resolves at the Scope's fetched tip. It is read with the Scope's own configuration and
  ledgers, as a local Address resolves. A retired Entry's Citation passes, as a local one does. The tip is read as
  the Scope's own `check` of its Default branch reads it: the retirements, restorations and relinks its
  `.tessera/moves` drafts apply over its ledgers, so an Entry retired with its file removed reads as retired from the
  landing on, before any validation records it. A line the Scope's own judgement refuses is not applied.
- Refused, when it does not resolve, with the local codes (`E-CITE-UNKNOWN`, `E-CITE-SECTION`, `E-CITE-PENDING`)
  and the token written `logcraft::DEC-10`. Before this run fetched the Scope, the `next:` of such a refusal names
  `tessr system fetch` first, since the Address may be newer than the fetch. A section the Scope's `.tessera/moves`
  records as moved is `E-CITE-STALE`. Its `next:` names the rewrite with the Scope kept, then `tessr fix`, which writes it
  in your text alone.
  - The rewrite is offered only where those lines lead to one section that still has the title they record.
    Otherwise the refusal is `E-CITE-SECTION`: it says where the lines stop, and `tessr fix` leaves the citation.
- Unverified, when the Scope was never fetched, or its configuration at the tip is one this build does not read.
  There is no finding and one notice per Scope, and `check --json` lists each under `unverified`.

The stamp names each Scope cited on a line of its own, `scope logcraft at <tip, 12 hex>, ledgers <digest>`, or `scope
logcraft not fetched`. `check --json` holds a `scopes` object with each Scope's tip, its Ledger digest and the
verdict of each of its citations.

#### 2.4.2. A Scope that cannot be fetched

A Scope that cannot be fetched is never an error.

- `system fetch`, `sync` and `check` keep its last store and print `tessr: notice[scope]: logcraft: fetching failed
  (<git's first line of error>)`, with the user and password of a URL removed. They exit as they would without it.
- A fetch waits 5 s at most for the remote's first answer, then fails only when no byte arrives for 30 s. `tessr
  system fetch` and `tessr sync` have no total bound, and wait for as long as bytes arrive (UGD-21).
- The fetch a command-line `check`, `brief` or `resolve` makes by itself also stops after 60 s. It leaves the store
  as it was, and prints
  `tessr: notice[scope]: logcraft: the fetch takes longer than a check waits: run tessr system fetch`.
- After a failure, that fetch skips the Scope for ten minutes in the same environment, and its notice adds `not fetched
  again until <time>`. `tessr system fetch` and `tessr sync` always try.
- A tip of an older schema is read and judged as any other when a version of `tessr` on the package index has carried
  that schema. So you may upgrade `tessr` before the Scope's own repository does.
- A tip your build cannot read is kept out: its schema is newer than your build's, or older and never released. Its
  citations are judged at the last readable tip, or stay unverified without one, and the notice names that schema.
  `tessr system fetch` says `scope logcraft: kept at <tip>: its configuration at <new tip> is schema <n>, which this
  build does not read`, without `kept at <tip>:` when your clone holds no readable tip.
- The `next:` below each says what brings a verdict:
  - For a newer schema, it is `upgrade tessr to a build that reads schema <n>; then see whether this project
    needs a schema bump too: tessr check`. Your new `tessr` asks for the bump of your configuration first (UG-15.5).
    Its next `tessr check` fetches the Scope by itself.
  - For an older one, it is `move logcraft's configuration to schema <schema> in its own repository, then fetch it:
    tessr system fetch`.
- `check --json` gives a tip kept out as the Scope's `unread`, `{"tip", "schema", "next"}`, and `null` when there is
  none.
- `brief` and `resolve` answer at the last readable tip when the fetch they make fails after an upgrade of `tessr`, and
  print the notice `check` prints.

While a Scope is being fetched, a `mint` or a `sync` never waits for it, and a `check` judges at the store as it
stands, which its stamp names. `tessr system fetch` deletes the store of a Scope your configuration no longer
declares.

#### 2.4.3. A name of another repository

A name of another repository is written `<scope>::<name>` in markdown prose: `logcraft::Desired state`.

- After a declared Scope's `::`, the token is the longest name or alias that Scope declares at its fetched tip, or a
  retired or released name its Ledger records. It is compared case folded, and an exact-case match wins, so
  `logcraft::desired   state` cites `Desired state`.
- Before a fetch the token is the head alone, `logcraft::Desired`, unverified.
- A local name is never matched inside it, and a Scope's names are never matched bare.
- It is verified, or refused with one of three codes: `E-CITE-NAME-RETIRED` (its `next:` is the rewrite to the
  successor's name with its Scope, else `write the words you mean`), `E-CITE-PENDING` (declared and not yet bound),
  or `E-CITE-UNKNOWN` at its head, whose `did you mean:` lists the Scope's names within an edit distance of 2.
- A name's number written with its Scope, `logcraft::TERM-3`, is refused `E-CITE-NAME-NUMBER`. Its `next:` is the
  name with its Scope, or `cite logcraft::DEC-1` where an entry of another Registry succeeded the name.
- Written after your own Scope, a name is your own name, matched case folded the same way.
- A bare `tessr brief <name>` that no name of yours holds names `tessr brief <scope>::<name>` for each fetched Scope
  that declares it.

#### 2.4.4. Reading another repository's node

`tessr resolve logcraft::DEC-10.2` and `tessr brief logcraft::DEC-10` answer from the Scope's store at its fetched
tip, with `"scope"` and the stamp's line for that Scope, `scope_stamp`.

- The brief's cites are the Scope's, as it resolves them, each written with the Scope (`logcraft::DEC-3`, Registry
  `logcraft::decisions`).
- Its citers are your repository's citations of the node alone, never the Scope's own.
- A node of yours lists its citations of another repository among its cites, written with the Scope, and never
  among the citers of a node of yours. Each such item holds its `scope` and its `verdict`, the one `check` gives it
  (2.4.1): `verified`, `refused` or `unverified`, and `null` for a Scope your configuration does not declare and for a
  citation in a record file (UGD-8.2), which `check` does not judge.
- `brief` and `resolve` take a name the same way: `tessr brief "logcraft::desired state"`.
- A Scope whose tips your build cannot read is refused `E-SCOPE-UNFETCHED`, its `next:` the one of section 2.4.2.
- A Scope never fetched is refused `E-SCOPE-UNFETCHED`, `next: tessr system fetch`, which a command-line read runs
  once by itself.

The MCP door answers the same, its `cites` and `citers` of `logcraft::DEC-10` included, and the Prompt hint lists a
foreign Address it resolves.

Your own Scope written before an Address or a name reads your own node: in a repository whose Scope is `tessr`,
`brief`, `resolve`, `cites` and `citers` of `tessr::DEC-1` answer as for `DEC-1`, the Address given bare, and a brief
keeps the argument as written in `resolved.argument`. So does a `--where` value of `tessr find`, `Informs cites
tessr::DEC-1` reading as `Informs cites DEC-1`; a value written with another Scope is refused `E-FIND-VALUE`, since a
field cites your own registries, and its `next:` names the registries the field cites: the value bare would be
another repository's number read in yours. In the Prompt hint, a span `tessr::dec-01` is
read as the span `dec-01` alone, case folded and padding read as for any span, each item naming the span as written.

The language server colours a foreign token as one. It opens the node only where your git configuration names a
clone of the Scope, `git config tessera.scope.logcraft.clone /path/to/logcraft`, which is never committed. Its
definition then opens that clone's file at the node's heading. Without the setting, definition opens nothing, and
the hover card ends with the line `Open in a clone of logcraft: git config tessera.scope.logcraft.clone <path>`.
References need no setting: they list your Citations of the Address, and with the setting, when the declaration is
asked for, its heading in that clone first. That clone judges nothing: a refused section the clone holds unlanded
says so in its `found`, and its `next:` is to land it and fetch.

### 2.5. Where citations are read

The Citation scope is the set of files where citations are read: every tracked text file of the Judged tree, less
what this section leaves out. The Judged tree is the tree a command judges: your working tree, your staged tree or a
commit (UGD-7.1). A tracked text file is a file git does not consider binary, with no NUL in its first 8,000 bytes,
which is git's own rule.

In the working tree, a Registry's new files that you have not added yet are read too (section 2.9). The staged tree
and a commit hold what git records, and no untracked file.

| Text | Read as citations |
|---|---|
| a markdown file's prose, headings, tables and link text | yes |
| a markdown file's code: code spans, fenced and indented code blocks, raw HTML blocks | no |
| the destination of a markdown inline link or image, and of a reference definition | no: `check` judges the link itself, whether its target and anchor exist (UGD-7.1). A Citation of another repository, `<scope>::<Address>`, is the one token read there (section 2.4) |
| a markdown file's front matter (UGD-8.1) | yes, read whole: it holds no markdown code and no link, and every token in it is a Citation |
| every other text file: source code, YAML, plain text | yes, read whole: a test that names `DEC-12` cites it |
| a file matched by `citations.exclude` (UGD-15) | no |
| a file matched by `citations.history` | yes, as history: listed and resolved, never a finding, never rewritten (section 2.10) |
| a file `citations.debt` lists | yes, as debt: judged, its Citation and link findings counted apart and never blocking a commit (section 2.10) |
| `.tessera/` and the Ledger refs | no: they are not text of the tree |
| a binary file | no. One whose name ends in `.md` is refused, `E-CHECK-BINARY` (section 2.8.4) |

A markdown file is read with the GitHub table extension. A table's cells are split first, with `\|` read as `|`, so
an Address in a cell is a Citation, and one in a cell's code span is code.

So `[NOTE-11](notes/NOTE-11.md)` cites `NOTE-11` once, by its text, and no `E-CITE-SECTION` or `E-CITE-PADDED` arises
from `notes/NOTE-11.md`.

### 2.6. A link's destination cites nothing

Only a link's text cites. A link written `[see](docs/decisions/DEC-1-use-postgres.md)` is no Citation of `DEC-1`:
`check` judges it as a link alone, and no Cite-from policy applies to it. `tessr brief DEC-1` still lists it, as a link
edge, its line ending `· link` (UGD-4). Here a `README.md` at the root of the repository holds a title and two links:

<!-- replay
cd ../acme
git rm -q deploy/db.yaml && git commit -q -m "Drop the deploy file"
printf '%s\n' '# acme' '' 'The database choice: [see](docs/decisions/DEC-1-use-postgres.md).' 'The cache: [DEC-2](docs/decisions/DEC-2-cache-reads.md).' > README.md
-->
<!-- replay: in acme -->
<!-- replay: shows cat README.md -->

```markdown
$ cat README.md
# acme

The database choice: [see](docs/decisions/DEC-1-use-postgres.md).
The cache: [DEC-2](docs/decisions/DEC-2-cache-reads.md).
```

`check` passes, and judges both destinations as links. Once you commit it, `README.md` is a Citer of `DEC-2`, by the
second link's text, listed once, and `DEC-1` lists the first link as a link edge:

```
$ git add README.md
$ git commit -m "README: link the decisions"
$ tessr brief DEC-2 | grep README
  README.md:4 · not in a numbered document
$ tessr brief DEC-1 | grep README
  README.md:3 · not in a numbered document · link
```

### 2.7. Writing an id that cites nothing

- In a markdown file, write an example Address in a code span: `` `DEC-12` ``.
- In markdown prose, write a short file name in a code span: `` `DEC-1.md` ``. A path to the Entry's whole file name,
  `docs/decisions/DEC-1-use-postgres.md`, needs none: it cites `DEC-1`, the Entry it names.
- A file name rendered by a `{n:03}` template, such as `DEC-007-cache.md` or `docs/decisions/DEC-001-x.md`, cites its
  Entry under `cite_policy = "relaxed"`, the default: `DEC-007` reads as `DEC-7`. Under `cite_policy = "strict"` it
  cites nothing and is never refused, as long as its title or its directory stays next to its number (section 2.3.2).
- In a file other than markdown, and in a markdown file's front matter, no markup exempts a token. Write the Entry's
  Address, or its whole file name, in place of a short file name. To leave one line unread, write `tessr:ignore
  <reason>` in a comment on it (UG-8.7). To leave a whole file unread, such as a script of deliberate fixtures, list it
  in `citations.exclude` and land that change on your Default branch first (section 2.10.5, steps 1 and 2).

`tessr fix --plan` prints, as a diff, the rewrite of each finding that has exactly one, and writes nothing. `git apply`
applies that diff to files that are UTF-8; it shows any other byte as U+FFFD, so it is then only to be read. An example
is `DEC-001` to `DEC-1` in a markdown file's body under a `{n:03}` template and `cite_policy = "strict"`. Under
`relaxed`, `DEC-001` cites `DEC-1` and is no finding. Write each rewrite with `tessr fix`, or edit by hand.

### 2.8. Prefixes and files that need care

#### 2.8.1. A prefix that is also ordinary text

A declared prefix is read in every tracked text file, source code, YAML and changelogs included. If your project
declares the prefix `RFC`, every `RFC-2119` written outside markdown code is a Citation, and `check` refuses each one
whose number was never minted.

Before you declare a prefix, search your tree for it: `git grep -nE '(^|[^A-Za-z0-9_-])RFC-0*[1-9]'`. Each match that
Tessera reads (section 2.5) is a Citation once the prefix lands. The remedies are a code span in markdown,
`citations.exclude` or `citations.history` for a whole file, or another prefix.

A Global registry's declared names are read in markdown files alone, outside code (UGD-12). A name written in source
code or YAML cites nothing.

#### 2.8.2. Vendored code, generated code and lockfiles

Leave them unread from the start. Their text is not yours to correct, and an id in it, such as a version string or a
hash, may read as a Citation. List them in `citations.exclude` when you first write the configuration, naming the
directories your generators write to:

<!-- replay: not run: a configuration the reader writes -->

```toml
[citations]
exclude = ["vendor/**", "**/generated/**", "**/package-lock.json", "**/*.lock"]
```

`**/*.lock` covers `Cargo.lock`, `poetry.lock` and `yarn.lock`, at the root and below. Once the configuration lands on
your Default branch, a token in `vendor/lib/x.txt`, `src/generated/api.py`, `package-lock.json` or `Cargo.lock` is no
Citation, and `tessr brief` ends with `excluded from citation scope: 4 files`.

To read a file again, first correct its citations that lead nowhere, since each one is refused once the pattern is
gone. Then remove its pattern, and land that change on your Default branch.

#### 2.8.3. A file nested very deep

Block quotes and list items are read up to 32 inside one another. Past that, the rest of the line is read as plain
text, and `check` refuses the file, `E-CHECK-DEPTH`, at the first such line. Nest it less. A file that is test data, and
should cite nothing, goes in `citations.exclude`, a change that lands on your Default branch first (UGD-7.1.10.1). A
link destination that `<` and `>` do not enclose holds at most 32 parentheses inside one another, and images
stand at most 32 inside one another: past that it is no link or no image, and the file is refused in the same way.

#### 2.8.4. A markdown file with a NUL byte

A `.md` file with a NUL in its first 8,000 bytes is binary for git, and its citations are not read. `check` refuses it,
`E-CHECK-BINARY`, at the line of the NUL, so that no broken Citation hides there. A file that an editor or a shell
saved as UTF-16 is the usual case: save it as UTF-8. One that should cite nothing goes in `citations.exclude`.

### 2.9. The untracked files the working tree reads

Two kinds of file are read beside the tracked ones, as `git add` would add them:

- The untracked candidates of every declared Registry. One kind is a `.md` file under a directory Registry's storage
  path, at any depth, that git does not ignore and its `storage.exclude` does not match (UG-15.4), a draft's file
  included. The other is a File registry's file (UGD-12). So `tessr check` reads the file `tessr mint` just wrote,
  before `git add`, and its verdict line counts these files (UGD-7.2). Any other untracked file is outside the scope,
  a Global registry's Declaring file included: only `sync`'s rewrite of a Provisional id reaches it (UGD-3).
- The unmerged paths of a merge in progress, read from the disk.

The staged tree and a commit hold what git records, and `check --propose` judges what a commit would hold (UGD-14).
An untracked file is none of it. So a link to an untracked candidate is accepted in the working tree, and is refused
`E-LINK-TARGET` in the staged tree until the file is added.

### 2.10. History and debt

Three lists under `[citations]` give a file its outcome (UGD-15): excluded, history, debt, or normal when no list
names it. UG-2.2 sets the four side by side.

`exclude` and `history` hold git wildmatch patterns. `debt` holds the repository paths of files, each one file
exactly. The lists are read in this order:

1. A path `exclude` matches is excluded.
2. Else a path `history` matches is history.
3. Else a path `debt` lists is debt.
4. A file no list names is normal: judged, and a finding blocks the commit.

A `debt` item that `exclude` or `history` also covers counts nothing and is no fault. Once the pattern goes, the file is
debt as before.

#### 2.10.1. A history file

A file matched by `citations.history` is history, such as a changelog, a done log or a record of past decisions. Its
citations are in the one table of citations (section 2.11), and are resolved. But:

- they are never a finding, and never judged by a Cite-from policy (UG-14.4);
- they are never rewritten: `sync`, `fix`, `fix renumber`, `registry migrate` and `registry move` leave a history
  file byte-unchanged, and so do the language server's rename and `sync`'s rewrite of a Provisional id;
- a history file's markdown links are not judged (C5, UGD-7.1);
- a zero-padded lookalike in a history file is no finding either.

`brief` lists a history Citer with `"history": true`, and its text form ends the line `· history`. A history Citer is
never `"outside_policy": true`.

#### 2.10.2. A debt file

A file `citations.debt` lists is debt, such as an older journal whose citations you mean to pay down. Its citations
are judged as a normal file's.

- A finding of C4 or C5 located in it, `E-CITE-PROVISIONAL`, `E-CHECK-CONFLICT`, `E-CHECK-DEPTH` and `E-CHECK-BINARY`
  aside, is a debt finding. `check` counts it and lists it apart from the verdict (UGD-7.2), and it never blocks a
  commit.
- Every other finding located in it, an Entry's (C2, C3) or a shape's (C6), is judged as in a normal file.
- `sync`, `fix renumber`, `registry migrate` and `registry move` rewrite a debt file as a normal one. `registry
  migrate` and `registry move` also rewrite a `debt` item naming a file they rename.
- `tessr fix` rewrites inside a debt file only when a path names it: `tessr fix <path>`, the `next:` each debt
  finding prints. A bare `tessr fix` leaves every debt file, so that a repair of one finding never rewrites the
  documents you keep as debt.

#### 2.10.3. Which commit may list a file as debt

Debt is held per file. It is what the Default branch already holds, or what a declaration brings.

A commit that lists a file in `citations.debt` passes in two cases: its tree differs from your Default branch by the
three lists alone, or it declares the Registry whose findings the file holds (UGD-7.1). On a branch that holds other
commits, land the lists first, on the Default branch, then merge them into the branch.

Any other commit is judged with the Default branch's lists. A file it both adds and lists is no debt: its findings
are errors, and its item is refused `E-DEBT-STALE`. A file you add later is fixed, recorded as history or excluded.

A commit that adds findings to a debt file passes and says so (UGD-7.3).

#### 2.10.4. A history written under an earlier numbering

A history file's citations resolve against the numbers its Registry holds today. A folder of history may cite an
earlier numbering of the same prefix, such as decision records renumbered since. Its `DEC-6` named another document
than today's `DEC-6`, yet history resolves it to today's. List such a folder in `citations.exclude`, as `exclude =
["docs/history/**"]`: its citations are then not read at all.

#### 2.10.5. Keeping a changelog as history

A changelog cites ids that may since have been retired, or never existed.

1. Add the pattern to `.tessera/registries.toml`, and run `tessr setup validate --worktree` until it prints
   `valid (worktree)`:

   <!-- replay: not run: a configuration the reader writes; a step below writes the same -->

   ```toml
   [citations]
   history = ["CHANGELOG.md"]
   ```

2. Commit the configuration alone, and land it on your Default branch. Until it lands, every command reads the former
   configuration (UG-15.1), and `check` on your branch refuses each changelog Citation that leads nowhere. When your
   Default branch is protected, land the commit through a pull request, then run `git fetch`.
3. Write the changelog, and stage it. Here `CHANGELOG.md` reads:

   <!-- replay
   printf '%s\n' '' '[citations]' 'history = ["CHANGELOG.md"]' >> .tessera/registries.toml
   tessr setup validate --worktree > /dev/null
   git add .tessera && git commit -q -m "Keep the changelog as history" && git push -q origin main
   printf '%s\n' '# Changelog' '' '## 0.2' '- DEC-1: jobs in Postgres.' '- DEC-2: a read cache.' '- DEC-9: dropped.' > CHANGELOG.md
   -->
   <!-- replay: shows cat CHANGELOG.md -->

   ```markdown
   $ cat CHANGELOG.md
   # Changelog

   ## 0.2
   - DEC-1: jobs in Postgres.
   - DEC-2: a read cache.
   - DEC-9: dropped.
   ```

   `DEC-9` was never minted, yet `check` passes, and prints one line about the changelog after its verdict:

   ```
   $ git add CHANGELOG.md
   $ tessr check --tree staged
   ✓ 0 findings
   history: 3 citations in 1 file, 1 does not resolve (tessr check --json lists them)
   stamp: staged 100d63fa72b9, 1 path differs (04add65f966d) · default branch 100d63fa72b9 · ledgers 79504d19552a
   ```

4. Commit it. `tessr brief` then lists the changelog among the citers, its line ending `· history`:

   ```
   $ git commit -m "Changelog"
   $ tessr brief DEC-1 | grep history
     CHANGELOG.md:4 · not in a numbered document · history
   ```

#### 2.10.6. The `history:` line and the `history` JSON

`check` prints one line, `history: <n> citations in <m> files, <k> do not resolve (tessr check --json lists them)`.
A count of 1 is in the singular: `1 citation in 1 file, 1 does not resolve`.

Its `--json` lists each history Citation under `history`, in path, line and column order. The changelog above gives
three, the last of them:

```
$ tessr check --json | grep -o '{"address":"DEC-9"[^}]*}'
{"address":"DEC-9","code":"E-CITE-UNKNOWN","kind":"address","line":6,"path":"CHANGELOG.md","resolves":false}
```

| Field | Value |
|---|---|
| `path`, `line` | where the Citation is written |
| `kind` | `address`, or `name` for a name Citation (UGD-12), which adds `span`, the text written |
| `address` | the Address cited |
| `resolves` | `true` unless its `code` says the Address names no node; `E-CITE-STALE` and `E-CITE-IDENTITY` name a node whose identity changed, so they resolve |
| `code` | the code C4 would give it in a staged tree, or `null`; a Provisional id is `E-CITE-PROVISIONAL` in every tree |

The line and `history` appear exactly when the configuration declares `citations.history`. They cover what the run
covers: `--changed` lists the history citations it would judge.

#### 2.10.7. Backing out of a history

Revert the configuration commit that declared it, in two moves.

1. Correct each history Citation that does not resolve (`tessr check --json` lists them under `history`), or put the
   file in `citations.exclude` in the revert's commit. The revert's own pull request passes, since its checks read
   the configuration of your Default branch, which still declares the history. Once it lands, each history Citation
   that does not resolve turns your Default branch red, and your required checks refuse every pull request based on
   it (UG-11).
2. Revert: `git revert <commit>`, or `git revert -m 1 <commit>` for a merge commit, such as GitHub's default merge of
   a pull request. When your Default branch is protected, land the revert through a pull request.

### 2.11. One set of citations for every command

Every command reads one Citation table (UGD-19), built with the definition of sections 2.1 to 2.10:

- `check` (UG-7);
- the rewriters of exact tokens: `registry migrate`, `fix`, `fix renumber`, and `sync`'s rewrite of a Provisional
  id;
- the identity judge (UGD-8.3);
- `brief`'s cites and citers (UG-4);
- the language server's references and diagnostics (UG-5), and the MCP door (UG-6).

So a token `check` judges is exactly a token the rewriters read, and a Citer the language server lists is a Citer
`brief` lists. Whether a rewriter rewrites a token depends on its finding: `tessr fix` never rewrites an
`E-CITE-WIDTH`.

The table holds two kinds of rows: address citations and, when the project declares a Global registry, name
citations (UGD-12). `brief`, `check`'s records and a declaration's preview read the name citations, and no rewriter
of addresses touches them.

### 2.12. An Entry's own id is a declaration

An Entry's own id, written where its Registry writes the id, declares what the Entry is. It is no edge, and it is
absent from the Citation table.

| The Entry | Its declaration |
|---|---|
| an Entry document | the first token on its root title heading line that reads the Entry's own id, with or without leading zeros: the `<id> — ` lead `mint` writes, that id anywhere on an adopted document's root heading line, or the id padded, whatever its width (`# DEC-029 — …` and `# DEC-0029 — …` in `029-x.md`, never a finding of itself) |
| a heading row (UGD-12) | the first token on the row's heading line that is exactly the row's id |
| a table row keyed by id (UGD-12) | its key cell's id |

Exactly that one token is removed. Three things stay citations: another token on the same line, the own id with
segments (`DEC-3.2`), and the own id anywhere else in the Entry. A padded token anywhere else stays a lookalike
(section 2.3).

Under a declared Document form, the text a label rule reads as a node's label, its identity fields included (UGD-8.1),
declares that node too. Under `"{id}.{label} — "`, the heading `## DEC-6.D1 — Keep` of `DEC-6` declares `DEC-6.D1`
and cites nothing.

Which files declare their own id:

| The file | Declares |
|---|---|
| a bound or followed Entry | yes: the id the Judged tree resolves it to |
| a retired Entry whose recorded file or row the Judged tree still holds | yes: retiring leaves the file untouched (UG-9.4), so it still declares the id it carries |
| an unregistered candidate of a Registry, a file its template numbers or a heading or id-keyed row of a File registry, whose own id position holds an id of that Registry | yes: a never-allocated row is one defect, `E-ENTRY-UNREGISTERED`, never also `E-CITE-UNKNOWN` |
| a file that is not an Entry: unregistered, excluded, outside every Registry, or a retired Entry's file moved away from its recorded path | no: its tokens are citations |

## 3. Identity of cited sections

This part holds which citations of a section are judged, which commit gives a Citation its meaning, how a section is
followed by its title from commit to commit, the verdict of each case, and the exact git calls behind them.

Read it when a verdict on a reworded or moved section surprises you, when you run Tessera in CI or on a large
history, or when you must reproduce a verdict.

### 3.1. Which citations are judged, and what is read

- A Citation of a section is judged here: an Address with at least one segment, `DEC-3.decision`, in a tracked text
  file. It is an exact token of the Address grammar for a declared prefix (UGD-8.1, UGD-8.2), and these are the tokens
  the rewriter of `tessr registry migrate` matches.
- A Citation of a whole Entry, `DEC-3`, is not judged here. An Entry's identity is the Ledger's (UG-17, UG-9).
- The Derived index knows citers in both directions (UGD-19): the citations a file makes, and the citers of an
  Address.
- Only cited sections are judged. A section no Citation names can be renamed, renumbered, moved or rewritten in
  silence. A cited section whose text changes while its title stays is silent too, unless the page holds that title
  several times (section 3.3).
- Only a Citation that resolved where it was written is judged here. A Citation that named nothing when its line
  was written is refused by `check` itself, `E-CITE-SECTION` (UGD-7.1).
- A table row of a File registry is no section. A Citation of it is judged as an Entry's.

What is read is the bytes git would commit:

- Each file is read as its normalised blob, with its clean filter, `text`, `eol` and `core.autocrlf` applied. A
  Windows checkout under `core.autocrlf=true`, with CR LF on the disk, judges exactly as its `HEAD` when nothing is
  edited. Locations are lines and characters, the same in the disk's bytes and git's when the conversion is line
  endings only.
- A Citation's location is counted as the markdown reader splits lines (CR LF, LF or a bare CR), and every message
  reports it. Blame counts lines on LF only, so the two differ in a file holding a bare CR alone.
- A tracked symbolic link is a link, whatever the disk holds. With `core.symlinks=false` git checks it out as a
  small file, and its kind is read from the index.

### 3.2. What a Citation means

A Citation's meaning is the title (section 3.3) of the node its Address resolved to, in the tree of the commit that
introduced the Citation's line.

#### 3.2.1. The commit that introduces a line

- That commit is found by plain blame of the citing line: no `-M`, no `-C`, no `-w`, no `--first-parent`, no ignored
  revisions, and every setting that changes blame's answer pinned (section 3.6). A line rewritten in a commit is
  introduced by that commit, so rewriting a citing line re-affirms its Citation.
- A line not yet committed means what its Address holds in the Judged tree: your working tree, your staged tree or a
  commit (UGD-7.1). A Citation you write now means what its Address holds now. There are two exceptions:
  - A line of `HEAD` in which you, `tessr fix` or `tessr sync` changed Addresses alone is read against `HEAD`
    (section 3.2.8).
  - A line of a rebase, an amend or a squash that `check` is told is read as in the old commits (section 3.2.2.1).
- A line written on a merged branch is introduced by that branch's commit, never by the merge. That commit's tree is
  the one its author was reading (section 3.3).
- Blame follows a whole-file rename of the citing file, so a line keeps its original introducing commit across the
  rename.

#### 3.2.2. A tree judged during a merge

A tree judged during a merge is judged as the merge commit it becomes.

- While a merge is in progress, `MERGE_HEAD` names one commit, or several for an octopus merge. It is read at `git
  rev-parse --git-path MERGE_HEAD`, which is a linked worktree's own. The staged tree and the working tree are
  judged as the commit whose parents are `HEAD`, then those commits, in that order.
- Blame may attribute a line to a commit I that is an ancestor of a `MERGE_HEAD` commit (I itself included), and not
  of `HEAD`. That line was written on the merged branch. It means its Address's title at I, as on any merged branch.
- A line attributed to a commit that is an ancestor of neither, and that no old tip told to `check` holds (section
  3.2.2.1), is answered `E-ENGINE-INTERNAL`, never a verdict.

So the commit hook and the check of the committed merge give one verdict, but in one case. When you merge your Default
branch into a branch that began before the Registry was adopted, a row the branch wrote by the old numbers is silent in
the hook, and is asked about once the merge is committed.

##### 3.2.2.1. After a rebase, an amend or a squash

Each of these writes your lines again, in commits whose history no longer holds the old ones. Told the old tip O,
`check` judges the new commits as the merge of the same work:

- a line that a rewritten commit N brings, and that is one of O's lines unchanged, is introduced by the commit that
  wrote it in O. That commit and N are compared as one step, labelled `your rebase of <12 hex>`, `your amend of`, `your
  squash of`, or `your rewrite of` under `--was`. If you put the line before the commit that brings its section, that
  later commit takes the place of N, where the section has the title and the text that it had for you. Else you are asked;
- any other line is your new writing, unless an earlier commit of the old work wrote it (below). It means what its
  Address holds in N;
- the rewritten commits are those of the Judged tree's history that neither O nor the Default branch holds.

A line is one of O's by its place among the lines alike, never by its bytes alone, since the repair of `- DEC-1.1`
writes the bytes of the row `- DEC-1.2`. Two lines are alike here when they differ only in the Addresses of sections
they hold. In one file, the lines alike are matched in order with O's, those older than your branch too, and a line is O's
when its bytes are its match's. When the other side wrote in that file, or the two are not as many, only the lines alike
that the rewritten commits brought are matched, with those that O's own commits wrote. An older row beside them can then
be wrong with nothing said: compare the list yourself. When these are not as many either, because you added or dropped a
line alike, no line of that shape is matched there, and each is read as your new writing. One dropped and one added leave
as many: the question can then come for a line you have just written.

A rebase drops a merge, and `git rebase -i` any commit you take out. What that merge or commit had corrected comes back
as it was. So a line that O does not hold is looked for in the earlier commits of the old work, in the same file under
each name it had, by its bytes and its place among the lines alike. The commit that wrote it there introduces it, when
every version that the old work gave this line leads to one section now. When the old work cited one section on it, then
another, nothing says which you mean, and the line is not judged. So a repair, run twice, changes nothing more. When O
holds another number of such lines, one old commit must account for all of them. When an old commit wrote the line's
bytes, but among another number of such lines, the line is not judged either. The notice below names a line not judged.
Only a committed line is looked for so: a line you have not committed yet, a squash's included, is compared with O
alone. In a squash not yet committed, `tessr fix` can write in a line the very bytes that `HEAD`'s line has, for another
section: `check` then asks which one you mean, and a second `tessr fix` leaves the line.

Lines that are not matched are named by a `notice[rewrite]` when an Address they hold has another title in the
Judged tree, or none, than in O or in the old commit that wrote one of them. It gives the file, how many lines, and the
`git diff` that shows the file and the documents these lines cite. It changes no exit code, and `check --was` finds
nothing more on them. When one of these Addresses is a position in a list, a `notice[anchor]` follows and offers the
Anchor that would settle it. When no title changed, nothing is printed.

After a branch is squashed a second time, the notice also counts its rows that read the same as a row of the Default
branch, as when you repaired the first squash there. When you added or dropped a row too, the two sides can hold as many
again. Such a row can then be wrong with no notice: compare the list yourself.

A line can also be right and refused. `git rebase -i` can put it before the change that gives its section the Address it
holds: `check` then follows another section, and its `tessr fix` would make the line wrong. Told O, `check` gives no
finding there and prints a `notice[rewrite]` that names the line. Write that line with one more word, and commit it:
every later check then reads it as it stands.

A line older than your branch, that the other side changed and you put back, counts as your new writing. The merge of
the same work refuses it, and `check` told O does not. When your Default branch and your branch each add a row for one
item that moved, the merge asks about your row. `check` told O knows that the row is yours, and `tessr fix --was`
repairs it.

O is told in one of three ways:

| What tells it | Which trees |
|---|---|
| `--was <commit>`, given once, on `tessr check`, `tessr fix` and `tessr fix renumber` | the tree the command judges, its lines not yet committed included |
| the `post-rewrite` hook, from what git tells it and keeps: the tip your branch had, dropped commits included (UGD-7.3) | `HEAD`, once, when the rebase or the amend is made |
| `SQUASH_MSG`, which `git merge --squash` writes, its first line `Squashed commit of the following:` | the staged tree and the working tree, until a commit, a switch of branch or a `git reset` with no path; never during a merge |

Each head of the commits `SQUASH_MSG` lists is an O of its own. A shape that two of them hold in one file is matched for
neither, and the notice gives that as its reason, unless both hold the same lines, written by the same commits. A commit
it lists that your clone does not hold cannot be read, and a `notice[squash]` says that what it moved is not checked.
With more than 32 heads, none is read, and the notice gives the command that asks for each branch.
`git restore` and `git checkout HEAD -- .` do not remove the file.

The same text under the name `MERGE_MSG`, where the choice of a refused squash puts it, says that you keep the lines as
written: they are read as your new writing, and a `notice[squash]` says how many, with the command that asks again. It
says nothing while a cherry-pick, a revert or a rebase is in progress, when git writes that file itself. Git can also
leave there the message of a commit that was itself a squash. It is then read the same way, so the notice, or the
finding of a number's document, can come for a squash that you did not make.

The `post-merge` hook judges the squash as soon as it is staged, while `SQUASH_MSG` stands (UGD-7.3). A commit of a part
of it, `git stash`, `git switch` and a `git reset` with no path remove that file. What is left is then read as your new
writing, unless you run `tessr check --tree staged --was <branch>`, with the branch you squashed.

**After a `git reset`, nothing is said.** You go back over some commits, insert a section, and commit it all: a line you
wrote before can then name another section, and no check says it. Ask for it: `tessr check --tree staged --was ORIG_HEAD`
just after the reset, and `tessr check --was <the commit you left>` once you have committed. `git reflog` shows that
commit. `tessr fix --was` with the same commit repairs the lines it names.

Told nothing, `check` reads the commits as they stand: a line means what its Address held in the commit that now brings
it. CI reads them so, and so does your clone after a cherry-pick, a revert or `git am`. UG-10.2 gives the command for
each. A revert has none: the commit that wrote the line is still in your history, so no old tip brings it. A Citation of
a draft that has no number yet keeps its own verdict.

#### 3.2.3. Where the cited document is read

The Entry's document at the introducing commit is located by following the Ledger Locator back through the chain of
exact moves (UGD-9). It is read in the Document form (UG-8) that the Desired state (UG-15) declares today. `tessr
registry migrate` rewrites every Citation whose Address it changes, so the rewritten line carries a new
introduction.

If the Entry's document did not exist there, or the Address did not resolve there, the Citation is "unresolved at
introduction" and outside this judgement.

Where your history does not lead to the document in that commit, because a commit moved it and edited it, say, Tessera
looks for it in what the Ledger recorded: the texts and the titles of each Entry, and the grants of drafts. A file's name
alone is no proof, and neither is the number in it.

- One file is recorded for this Entry: the Citation means the section that file held.
- Every file is recorded for another Entry: the document did not exist there.
- The record names no one file, and the commit came with a merged branch: the document is the file that the merge brought
  in, of the same name, or whole under another one, unless it is recorded for another Entry.
- Anything else: nothing tells, and the Citation is refused `E-CITE-HISTORY`. Its message says that nothing tells which
  file the document was. If it meant the section that stands at the Address now, `tessr fix confirm <address>` records it.

A document that was a draft in that commit is read under the number it has now.

A cited section is followed back across a relocation of its Registry (UG-16.2), at the Entry's path under the
declaration before it, and across a commit that changed the Document form: a label is no part of a title (section 3.3).

#### 3.2.4. History this build cannot read

In history, a build reads the configurations of its own schema and of every released one (UGD-7.1). A commit is
history it cannot read when its `.tessera/registries.toml` does not parse, declares any other schema, or holds a schema
defect in a key `check` reads (UGD-15). A Citation whose line was introduced in such a commit, before the build's
readable boundary, is refused `E-CITE-HISTORY`. The message names the boundary and the title the Address holds there.
`tessr fix confirm <address>` re-affirms it, and so does rewriting the citing line.

A commit with no `.tessera/registries.toml`, from before your repository adopted Tessera, is read in the
configuration of the first commit after it, on the first-parent chain, that holds one.

#### 3.2.5. The identity baseline

A configuration that declares `[identity] baseline = "<commit>"` (UGD-7.1) reads no history
behind that commit. A line the commit holds is introduced there, and means the title its Address holds there. The
identity baseline advances by itself along the Default branch across the commits that touch no judged path. A line
it covers is never `E-CITE-HISTORY`.

#### 3.2.6. The adoption commit

A Registry's sections are judged from its adoption on. A Registry's adoption commit is the
commit of the Default branch's first-parent history whose configuration declares the Registry while the commit
before it does not. When the Registry was no longer declared, then declared again, it is the latest such commit.

- No history behind it is read for a Citation of that Registry's entries. A line the adoption commit holds is
  introduced there, and means the title its Address holds there.
- So a rename made before you declared the Registry is never judged, and every rename after it is. A Citation whose
  Address holds nothing at the adoption commit is refused `E-CITE-SECTION`.
- Where an identity baseline is declared too, the later of the two commits counts.
- The adoption commit never makes history readable that this build cannot read: `E-CITE-HISTORY` stays where it
  was.

#### 3.2.7. A shallow clone

`check` refuses a shallow clone as a whole, `E-CHECK-SHALLOW`, before judging anything. One fetched down to the Horizon
(UG-18.5) is judged as a full one. `tessr sync` refuses each Citation whose line was introduced beyond the clone's
boundary, `E-RESOLVE-SHALLOW`. Fetch the full history: `git fetch --unshallow`, or in GitHub Actions `actions/checkout`
with `fetch-depth: 0` (UG-11).

#### 3.2.8. A line whose Addresses alone changed

`tessr check` and `tessr fix` compare your tree with `HEAD`, never with what an earlier command left. Two lines are
alike when they are equal once each Address of a section is taken out, and any `,`, `;` or `.` that ends the line. So
the last element of a JSON list, which has no comma, is alike to those above it. A line of your tree that is alike to a
line of `HEAD` in the same file is that line, and each section it cited in `HEAD` is followed to your tree. A file you
renamed with `git mv` is the same file, unless you also changed more than half of it. So a file whose one line changed
is a new file, and nothing is asked: commit the rename first. A file renamed without git is new until `git add`.

A line that no other line of the file is alike to is read Citation by Citation:

- As in `HEAD`: the Citation keeps its commit and its verdict, though `tessr fix` rewrote another one beside it.
- The Address that its section has now: it is repaired.
- Another section of the same Entry, while its own has moved: `tessr check` asks which one you mean.
- Anything else is what you wrote, and means what its Address holds now.

Lines alike are the rows of a list of bare ids, or of a table. The repair of one row has the bytes of the row below, so
they are read together. Take the rows of `HEAD` whose section moved:

- When each is there as it was, and no other row has the same bytes, `tessr fix` repairs them.
- When each is there as `tessr fix` writes it, they are repaired.
- When neither is true, or both are, `tessr check` asks about every row, and `tessr fix` leaves them. So it is when you
  add a row for the new item, take a row out beside an insertion, or exchange two items.
- When the section of one row is gone, that row is refused, and `tessr fix` leaves the rows that would take its bytes.
  Take that row out or correct it, then run `tessr fix`.
- When two rows have the same bytes and can mean two sections, `tessr check` asks about both. When their Address holds
  nothing any more, both are refused.

Any row beyond these is one you added.

To answer, write on each line the Address you mean and a word that no such line holds. Answer all the rows in one edit.
In a data file such as JSON, where a word would change a value, take out the rows asked about, commit, then write them
again with the Addresses you mean, and commit. A squash would make one commit of the two and be asked about again: merge
that branch without one, or open two pull requests, one after the other. The message names the sections that such lines
of `HEAD` cite, and where each is now.

A commit is read by blame. A line that blame refuses, or that may have taken the bytes of another row since, is read by
this rule, each commit against its parent, and the message then names the commit. Answer in a new commit. A squash that
folds a repair and an added row into one commit is asked about so, and stays so when the list is one row again.

A merge is read against each of its parents, and the answer is the same before you commit it and after, but on a branch
that began before the Registry was adopted (section 3.2.2). A row means what the sides say it means, and the side that
rewrote it since the two parted is believed. When you take one side's old rows over the other side's repair, `tessr
check` asks about them. When they say two sections, `tessr check` asks, even where git merged the line with no conflict.
When git merged a repaired row and an added row into one, that row is asked about: answer it, and write the lost row
again. A line you make in a merge from the Address of one side and the words of the other is asked about when its
Address held another section on one of the sides than it holds in the merge, unless it is also the other side's own
line, as it was or repaired, all its Addresses or some: check that one yourself. Read again, too, a list whose rows you
mixed by hand from two sides that each moved items.

Two merges say nothing, and git reports no conflict on the lines. Look at them yourself:

- You repair a line, then write it for another section, and it reads again as it did before your branch. The other side
  repaired it too. Git takes the other side's line, and your choice is lost.
- Both sides rewrite one list, and git joins their rows. Read the list again.

`tessr check` compares your files with your last commit, and sees nothing of what you did in between. Two changes in one
commit can read as another change, and it then says nothing. So make one change, run `tessr fix`, answer what is asked,
and commit before the next. These are yours to look at:

- You write or reword a line, then move the item it cites. Commit the line first.
- You take an item out, take it back, or exchange two items, and repair rows by hand in the same commit.
- You take an item out, leave its refused row, and take the row of the item below out instead; or you take one row out
  and add another.
- You repair a list, then add a row at an Address that `HEAD` had for another row.
- You answer only some of the rows asked about.
- You commit a line past the hook while it is asked about.

A squash, a rebase, a cherry-pick or a patch has one more. A row that a branch wrote before it held a move made on your
Default branch keeps the branch's number, and nothing in the commit tells. In your own clone, Tessera's hooks tell
`check` what a rebase or a squash rewrote (section 3.2.2.1). Before a squash on your host, merge the Default branch into
the branch, run `tessr fix` there and answer what is asked; do it again if the Default branch moves. For a rebase, a
cherry-pick or a patch, check the rows it adds yourself, and each conflict that you answered.

### 3.3. How a cited section is followed from commit to commit

Every node of an Entry document, a section or an item with an Address (UGD-8.1), has two parts. The root is never
judged.

| Part | What it is |
|---|---|
| title | the text of its first line: a heading's content (ATX markers and closing sequence removed, a setext underline excluded), or an item's text after its marker, with its label or Anchor removed and spaces and tabs trimmed. A setext heading's lines are joined by one space, so a title is one line. |
| body | everything after the title line, its descendants included. Bodies compare with every line ending written as LF, so a body whose line endings alone changed is the same body. Its body hash is the git blob id of those bytes. A body is empty when it holds only whitespace. |

The page is read version by version along the Judged tree's first-parent history, as an Entry's file is followed (UGD-9),
from the commit that wrote the line to the Judged tree. At each version that changes the page:

| The title | Where the section is |
|---|---|
| each of the two versions holds it once | where it stands in the second one, whatever happened to the text |
| one of them holds it several times, or the section has no title | at its Address, if its title and its text have not changed and no other section has both, before or after; else nothing tells |
| the second version does not hold it | nothing tells: you are asked, once |

How it applies:

- **A label is no part of a title.** A label is a number in front that ends with a dot or a parenthesis (`2. `, `2.1. `,
  `2) `), or what the Document form of either version reads as one. So a section keeps its title when a section is
  inserted above it, and when a form declares its labels.
- **Link destinations are not compared.** Two titles are equal when they differ only in the destinations of their inline
  links and images. `tessr registry move` rewrites destinations (UG-16.2), and a cited title stays followed through it.
- **A one-line item**, such as `- D4. Ledger is per registry.`, is all title: a typo fixed in it is a new title, and costs
  one `tessr fix confirm`.
- **Your own change is a step too.** For the staged tree and the working tree, the last steps are `HEAD` to the index,
  and the index to the working tree. Messages call them "your change".
- **A merged branch is one step.** A Citation written on a merged branch enters the first-parent chain at the first
  commit of the chain that holds its introducing commit. The two are compared as one step, as a squash would make them.
  During a merge, that step ends at the Judged tree itself, and is labelled "your merge of `<12 hex>`", the commit being
  merged, where any other step of the Judged tree is "your change". The committed merge judges the same step, from the
  same document to the same bytes.

### 3.4. The verdict for each case

Take a Citation of Address A with meaning m, a title, in a Judged tree T.

| Case | Condition | Verdict |
|---|---|---|
| followed, Address kept | the section is followed to T, by its title (section 3.3), an answer or a section move, and its Address in T is A | resolves |
| followed, Address changed | it is followed, and its Address in T is A′ ≠ A | red, `E-CITE-STALE`, with the exact fix: `tessr fix` rewrites A to A′ |
| followed to the Entry | a section move ends at the Entry E | red, `E-CITE-STALE`, with the exact fix: rewrite A to E |
| dropped | a section move ends at `-` | red, `E-CITE-DROPPED`, naming the title the Citation meant; no rewrite is offered |
| asked | at one step nothing tells where the section is, and no answer or section move covers the step; or its Address in T is shared with another section, while one section holds A | red, `E-CITE-IDENTITY`, with the named choice of UG-8.4, both commands taking the Address where the section last stood; where the page holds the title several times, `next:` first asks to give the other section another title, and where two sections share the Address, to repair the form |
| the page or the section not told | nothing tells which file was the document where the line was written (section 3.2.3), or two sections held A there | red, `E-CITE-HISTORY` |
| not placed | the line is one of `HEAD`'s in which Addresses alone changed, and it reads neither as it did nor as repaired, or its list reads as neither or both (section 3.2.8) | red, `E-CITE-STALE`, asking which section you mean; `tessr fix` leaves the line |

**An answer** says that the section which stood at A with one title is the one that stands here now. `tessr fix confirm
<addresses>` writes a `confirm` line in the Moves file, `.tessera/moves`, for all the addresses you give: A, the title
before the step, the title now, and the body hash before the step.

- **It goes from the version that asks to the first one that brings it**, and the Citation goes on from there. A version is a
  commit of the first-parent history that changes the page or the Moves file, or a step of T. The one that asks is the last
  before the step that does not tell.
- **A version brings a line** when it holds it more times than the version that asks and each one since, and no more than T
  holds. So an answer says nothing of a later step: if another section takes the same title at A years later, you are asked
  again, and the same line is written once more. Do not take out a line that stands twice.
- **In a merge, the answer that you give there counts.** Do what `next:` says while the merge is in progress, add
  `.tessera/moves`, and commit. The command writes the line once more than the two sides hold it together, which is how
  `tessr check` knows it for the merge's own. Do not take out a copy.
- **An answer that a branch brings into a merge was given for another change**, so the merge asks if one of its parents
  asks. A parent where `tessr fix` has an Address to rewrite does not ask. Only a parent that has the page of the merge,
  and that does not ask, settles it: so a branch can answer a question of `main`. Where your host makes the merge and it
  asks, first merge the Default branch into your branch.
- It holds for every Citation of A, in every tree that holds the line, whoever wrote the Citation. It names no commit,
  so it outlives a rebase, a squash and a later edit of the section.
- **One answer serves one question.** When two changes of A are asked about, or one change from two versions, the Citations
  may mean two sections, and both commands refuse. On each line that means what A holds now, add a word that no such line
  holds. On each other line, cite the section it meant, or take the Citation out.
- The answers that one version brings are read one after the other: `Two` to `Three`, then `Three` to `Four`, cover one
  step from `Two` to `Four`. Where they lead to two places, in the page or out of it, that version does not answer.
- **It counts only where the page holds the title once.** When two sections share the title that you confirm, `tessr fix
  confirm` refuses: first give the other section another title. Do not retitle the cited one: in the same commit, its
  Citation would go to the other. If you cannot edit that page, rewrite the citing line (section 3.2.1).
- 0.1.0.dev7 reads these lines. It can ask again where one line answers several steps: upgrade that clone, or that CI.

**A section move** covers a break at a step when the Moves file of T holds the line `section` (A, title before the step,
A′, t′, body before the step) for the Address A that held the node before the step. The section is then the node of A′
whose title is t′. When A′ is the Entry, it ends at the Entry. When A′ is `-`, it ends dropped.

- A move is keyed by its addresses and titles, never by a commit, and is read as an answer is: from the step that breaks
  to the first version that holds the line. It changes nothing in a tree that holds no such step.
- Only T's own Moves file counts. A move on another branch covers nothing here until T merges it.
- A′ can be A: the section moved to A, took a new title there, and a Citation still has its older Address. `tessr fix
  renumber <A>=<A>` rewrites that Citation. Under `--was` it is the way to say so, since `tessr fix confirm` takes no old
  tip. Where every Citation has A already, the pair is refused: do what `tessr check --tree worktree` says.
- Titles chain. A Citation's meaning advances through every answer and every section move from its introduction to T.
- Only the first refusal of a Citation is reported. The judgement never guesses a successor.
- A Citation written in a Registry's Former prefix (UGD-16.2, UGD-8.2) is refused `E-CITE-STALE` before any of these
  cases. Its one rewrite is the same Address with the declared prefix, its number and segments kept.

### 3.5. What the judgement does not follow

Tessera says nothing in these cases, and the Citation can be wrong:

- **Another section takes the cited title in the same step**, and the cited one has it no more. The title is the meaning,
  so the Citation goes with the title. Where the page holds the title twice, that is a section which takes the title
  and the text. One step is a commit, a branch merged into `main`, and `main` merged into your branch: swap two titles in
  two commits, and whoever merges them sees one swap. Two sections with the same title and the same text that change
  places leave the page as it was, so there is nothing to see.
- **The page changes after your answer, before you commit it.** Commit the answer with the change that it answers for.
- **The page changes before the line has its first commit.** Nothing records what stood at the Address when you typed it.
  Commit the line, then change the page.
- **A rebase, a squash or a reset that nobody tells to `check`.** A line then means what its Address holds in the new
  commit (section 3.2.2.1), and an answer of the branch holds for `main`, even if the branch still asked. Squash what `check`
  passes.
- **A document cites one of its own sections while it is a draft**, and the section moves before the draft has its number.
  A Citation of a draft is not judged. Read those lines before you validate the draft.

Tessera asks more than once, or asks somebody else, in these:

- **A merge can ask what no commit of the branch asked.** On the branch, you edit the cited section, then give another
  one the same title. Each step tells, and the one step of the merge does not. On the branch, give the other section
  another title.
- **Nobody cited the section when it was retitled**, and a branch opened before that cites it. Whoever merges the two is
  asked.
- **An answer is for the Address, not for one line.** Two lines that cite one Address, and whose meaning was not told, or
  whose title the page held twice, get the same answer. If they meant two sections, rewrite one of them.

And these are the judgement's bounds:

- A rewritten citing line is re-affirmed (section 3.2.1). Rewrapping a citing line in the commit that re-points its
  Address is therefore silent. A line `tessr sync` rewrites is introduced again too: a Citation of a dropped section
  on it reads `E-CITE-SECTION` where it read `E-CITE-DROPPED`. It stays refused, and only the dropped title is no
  longer named.
- Two git versions may disagree on an ambiguous line, such as one of two identical lines moved within a file.
  Blame's settings are pinned (section 3.6), and this case remains.
- The judgement needs git 2.34.1 or later. Below it, or when `git --version` cannot be read, every judgement of a
  cited section exits 2 with `E-GIT-VERSION`, before any blame, and gives no verdict on an unmeasured git. A tree
  with no Citation of a section runs no blame, and is not refused.

### 3.6. Git settings that never change a verdict

Git blames in a directory of the engine's own, where it finds none of your settings, attributes or replace refs. The
command line fixes each input that changes blame's answer, and the environment those of a command that needs your clone.
So a verdict depends on the repository alone, however you set yours: in a file git reads, by `GIT_CONFIG_COUNT`, or by
`git -c <setting> commit`, which reaches the commit hook. A `.git-blame-ignore-revs` file that lists your formatting
commits is not read, and there is nothing to do: a commit that rewraps a citing line re-affirms its Citation at that
commit (section 3.2.1).

| Your setting | What the judgement does | Pinned by |
|---|---|---|
| `blame.ignoreRevsFile`, at any level, and `.git-blame-ignore-revs` | not read | `--no-ignore-revs-file`: an empty `-c blame.ignoreRevsFile=` clears nothing, and `--ignore-revs-file=` (empty) leaves a configured file that does not exist fatal |
| `diff.algorithm` | pinned to `myers` | `-c diff.algorithm=myers` |
| `diff.indentHeuristic` | pinned to `true`, git's default | `-c diff.indentHeuristic=true` |
| a `textconv` driver on the citing files | not applied | `--no-textconv` |
| `blame.showRoot` | not applied | `--no-root`: `true` would attribute every shallow-boundary line to the cut commit |
| replace refs, `git replace` | ignored by every git that Tessera starts (ADR-5.2) | the engine's own directory, which holds none, and `GIT_NO_REPLACE_OBJECTS=1` in the environment |
| `log.showSignature` | pinned to `false`: `true` would print a signed commit's verification among the fields read | the engine's own directory, and the environment |
| `log.diffMerges` | pinned to `separate`, git's default | the engine's own directory, the environment, and `--diff-merges` where a merge's files are listed |
| `i18n.logOutputEncoding`, `i18n.commitEncoding` | pinned to `UTF-8`, git's default: another one changes the author's name a finding gives | the engine's own directory, and the environment |
| the pathspec modes, `GIT_LITERAL_PATHSPECS`, `GIT_GLOB_PATHSPECS`, `GIT_NOGLOB_PATHSPECS` and `GIT_ICASE_PATHSPECS`, which `git --literal-pathspecs commit` and its like also set | not applied | the environment, which holds none of them |
| `blame.blankBoundary`, `blame.showEmail`, `blame.date`, `blame.markUnblamableLines`, `blame.markIgnoredLines`, `diff.renames`, `diff.renameLimit`, `core.autocrlf` | no effect on an attribution | nothing |

A shallow clone is refused (section 3.2.7). A repository holding a non-empty `$GIT_DIR/info/grafts` is not judged
either. The judgement exits 2 with one `E-RESOLVE-SHALLOW` located at the grafts file, whose `next:` is `git replace
--convert-graft-file`. That command turns the grafts into replace refs, which the judgement then ignores.

### 3.7. What the judgement costs, and when

The first judgement of every citing file at a commit blames each of them once, on as many workers as the Tessera
engine's CPUs and descriptor budget allow (UGD-21). After that, each check blames only the files the new commits
touched, and the commit hook only the files you changed.

The full pass is paid once per clone. It is paid again after the history changes under it: a tip off the
first-parent chain of the last one judged, a change of the index's keys, or a deepened clone.

- In CI, a fresh clone pays the full pass on every run. Restoring the Derived index (UG-19.2),
  `$GIT_DIR/tessera/index/`, from a CI cache is safe. A record naming a commit this checkout lacks, such as another
  pull request's, is a miss: it is rebuilt,
  and is never an error. A restore speeds up only what it matches. The records that match turn that run's build
  into a range call (section 3.8.1).
- Tessera reads no commit-graph and writes none, so `git commit-graph write` makes no pass faster.

### 3.8. The exact attribution

#### 3.8.1. The invocation

Every blame the engine runs is exactly this command, in the directory of section 3.6:

<!-- replay: not run: the git command the engine runs, written with placeholders -->

```
git -c diff.algorithm=myers -c diff.indentHeuristic=true \
    blame --porcelain --no-ignore-revs-file --no-textconv --no-root \
    -L <a>,<a> [-L <b>,<b> …] [^<floor>] <revision> -- <path>
```

`<revision>` is one of:

| `<revision>` | The call |
|---|---|
| `<tip>` | the full call |
| `<last-seen>..<tip>` | the range call |
| `^<head> <judged>` | the staged or the working tree against `<head>`, the commit of `HEAD` |

`<judged>` is a commit that the engine makes for the call, outside your repository. It holds the index's tree, with the
judged text of each file. Its parents are `<head>` and, during a merge, `MERGE_HEAD`'s commits.

`^<floor>` is the commit no history behind which is read for the cited Registry (sections 3.2.5 and 3.2.6): the effective
identity
baseline or the Registry's adoption commit, whichever is later. It is given when there is one.

There is one call per citing file, with all of the file's Citation lines as `-L n,n` ranges.

Under an adoption commit, the call may credit a line to a commit that does not descend from the adoption commit, one
that a branch forked before the adoption brought in. That line is blamed again by the same call with
`--first-parent` added. It is introduced at the commit that call credits, which is where it entered the first-parent
chain.

Every git call of the engine that reads an object by its id runs in that directory. That covers the calls that walk
history and the others too: the walk that follows a moved file (UGD-9), the changed-set call, the meaning lookup
(`cat-file --batch`) and rule 4's root test (`cat-file commit`). The files, the attributions and the meanings are
judged on one history.

#### 3.8.2. Reading a Citation line

The porcelain output gives each Citation line a commit S, its original path and line, and the `boundary` flag. The
first rule that applies decides:

1. Not `boundary`: S introduced the line.
2. `boundary`, range call, S is the last-seen tip L: the line is unchanged since L. It takes the attribution cached
   at L for its original path and original line. If the cache holds none there, the fallback applies.
3. `boundary`, S listed in the clone's shallow file (`git rev-parse --git-path shallow`; the file is absent in a
   full clone): the introduction lies beyond the clone's history. The answer is `E-RESOLVE-SHALLOW`, exit 2, at the
   Citation. This is checked before rule 4 because git reads a shallow cut as parentless.
4. `boundary`, S's commit object has no `parent` line: S is a true root commit and introduced the line. Git marks it
   `boundary` in a full clone too.
5. `boundary`, any other S.
   - In a range call, S is an ancestor of L reached through a branch merged after L. An example is a branch forked
     before L that keeps a line its mainline changed before L, merged after L with the branch's version. The
     fallback applies.
   - In the call against `HEAD` during a merge (section 3.2.2), S is an ancestor of `HEAD` reached through a `MERGE_HEAD`
     commit: a line the merged branch keeps in the version `HEAD`'s side changed after the fork. The fallback
     applies.
   - In a full call this cannot occur (inferred: an unbounded blame stops only at roots and shallow cuts). If it
     does, the engine answers `E-ENGINE-INTERNAL`, never a verdict.

#### 3.8.3. The fallback

The file is blamed again with the full call at the tip, and every Citation line of that file is taken from it, under
rules 1, 3 and 4.

For the staged tree and the working tree, the full call is the same blame of `<judged>` alone. A line it attributes to
`<judged>` is the Judged tree's. It equals the full build.

#### 3.8.4. The changed set

A range call needs L on the tip's first-parent chain, the same condition as for following a moved file (UGD-9).
Otherwise the full build runs. The files re-blamed are the files touched by any commit of the range, against any
parent:

<!-- replay: not run: the git command the engine runs, written with placeholders -->

```
git log -m --name-only --no-renames --format= <last-seen>..<tip>
```

intersected with the files holding Citation lines at the tip. `-m` lists a merge's files against each of its
parents, and `--no-renames` lists both sides of a rename. Every other citing file keeps its attributions at L,
copied by path and line.

The rule is "touched", never "blob changed". A file edited then reverted inside the range has the same blob at both
tips and a new introducing commit.

#### 3.8.5. The working tree and the staged tree

- The changed set is `git --no-replace-objects diff-index --ignore-submodules=none --name-only --no-renames HEAD`
  (working tree) or the same with `--cached` (staged), intersected with the files holding Citation lines in that tree.
  For root, `none` is `dirty` (UG-19.1).
- `HEAD`'s attributions are first brought current from the last-seen tip, for the lines of `HEAD`'s Citation table
  in the paths of the judged lines and no other. The judged lines are the judgement's own: for a `--changed` check,
  the citations `--changed` selects (`tessr help check`).
- The restriction changes which call answers a line, never its answer. A line on the boundary at `HEAD` takes the
  fallback, as rule 2 says, when its original path is not a judged path (the judged file was renamed from it in the
  Judged tree), or when `HEAD`'s record lacks its original line.
- Nothing else of the judgement reads `HEAD`'s attributions. `HEAD`'s tree, its Entry states and each cited Entry's
  lineage (the walk of UGD-9, then the steps `HEAD` to index to working tree) are read whole.
- `HEAD`'s record keeps every line attributed there. A `--changed` check of the staged or working tree, which is the
  commit hook's and the diagnostics of the editor door (UG-5), pays for its judged files alone. It runs two blames
  for a file on a record at `HEAD` that holds none of its lines (`HEAD`'s full call, then the tree's call against `HEAD`),
  and one on a record that holds them.
- The call is the one against `HEAD`. A line whose commit is `<judged>` is not committed and is attributed to the Judged
  tree. A line on the boundary at `HEAD` takes `HEAD`'s cached attribution (rule 2 with L = `HEAD`).
- A line attributed to the Judged tree is compared with `HEAD`'s version of its file (section 3.2.8). Each Citation on
  it that stands as in `HEAD` takes the attribution of `HEAD`'s line, and each other one stays the Judged tree's.
- During a merge, `<judged>` has `MERGE_HEAD`'s commits as further parents after `HEAD`, so the call reaches the merged
  branches' commits that `HEAD` lacks. A line brought by a merged branch, and not `HEAD`'s, is
  attributed to the commit of that branch that introduced it (section 3.2.2), or falls back under rule 5. Each line
  present in `HEAD`'s version is attributed through `HEAD`, its first parent.

#### 3.8.6. Workers and determinism

Every blame runs on the engine's one pool of worker processes, one blame per task (UGD-21). The results are merged
in the Citation table's order (path, line, column), so the index bytes do not depend on the number of workers or the
order of completion. The pool shares its workers among the requests' batches, so a commit hook's few blames are not
queued behind another request's full build.
