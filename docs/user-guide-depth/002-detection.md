# UGD-2 — Detection: what `tessr setup detect` proposes

In depth for UG-2, and for the detection UG-15 names: the exact rules by which `tessr setup detect` chooses a
file-name template, an `exclude` list, a Document form and an Entry shape, every line it prints, the renames it
proposes, how it edits your file, and which existing files a new Ledger adopts.

## 1. When detection runs, and what it never changes

Tessera proposes a configuration in three places only: the draft of `tessr init`, for the folders it recognises;
`tessr setup declare`, for the folder you name; and `tessr setup detect`. Each proposes a diff that you review and
commit. Every other command reads only what is declared, or the defaults:

- a file's number depends only on its name and its Registry's template;
- a section's Address depends only on its document and its Registry's Document form.

So a file with an odd name, or a document with an odd shape, never changes how any other file is numbered or
addressed.

## 2. How the file-name template is chosen

Read this section when a proposal surprises you.

The files judged are the `.md` files under the Registry's storage path that the declared `exclude` does not cover. A
file it covers is judged by no template.

### 2.1. The candidates

The incumbent is the Registry's declared template, or the default `{PREFIX}-{n}.md` when it declares none. In the
draft of `tessr init`, the incumbent is the default. The challengers are these templates, in this fixed order, less
any equal to the incumbent:

1. `{PREFIX}-{n}.md`
2. `{PREFIX}-{n:0W}.md`
3. `{PREFIX}-{n:0W}-{title}.md`
4. `{PREFIX}-{n}-{title}.md`
5. `{n:0W}-{title}.md`
6. `{n}-{title}.md`
7. `p-{n}.md`
8. `p-{n:0W}.md`
9. `p-{n:0W}-{title}.md`
10. `p-{n}-{title}.md`
11. `{n:0W}-{title}/README.md`
12. `{n}-{title}/README.md`

In 7 to 10, `p` is the Registry's prefix in lowercase, written in the template as text. adr-tools and other tools
name records that way: `adr-001-use-adrs.md` gives `adr-{n:03}-{title}.md` for the prefix `ADR`. Such a template does
not follow a
change of the prefix.

In 11 and 12, each Entry is a folder, and its document is the folder's `README.md`: `753-sidecar-containers/README.md`
gives `{n}-{title}/README.md`, as kubernetes/enhancements names its proposals. A `README.md` such a template numbers is a
candidate like any other file (section 3).

Each padded candidate has its own W. W is read from the digits that its unpadded twin's number field reads in the
names, and never from a run elsewhere in a name. It is the length shared by every such run that begins with `0`. When
those runs differ in length, or none exists, that padded candidate is dropped. So `DN-021-a.md`, `DN-102-b.md` and
`DN-119-plan-v0.md` give `{PREFIX}-{n:03}-{title}.md`, which numbers all three: the `0` of `v0` is title, not number.

Each unpadded candidate has its padded twin. A name one candidate refuses for its padding, such as `SPEC-006.md` under
`{PREFIX}-{n}.md`, is therefore numbered by another, `{PREFIX}-{n:03}.md`.

### 2.2. The choice

Each candidate is judged over the files: N files numbered, R files refused, D files duplicated.

No template numbers a name led by a date. A date lead is `YYYY-MM` or `YYYY-MM-DD`, with YYYY from 1900 to 2099, MM
from 01 to 12 and DD from 01 to 31, such as `2026-08-18-v1.md`. Under every template, declared or a candidate, the file
is `not numbered (a date)`.

A challenger numbers none of the files it would give one number, such as `3-a.md` and `3-b.md` under
`{n}-{title}.md`: they are its duplicates, counted in D and refused by none. A number that a row of the Registry's
Ledger binds to one of those files is that file's, and no duplicate. So five dated audits beside `01-a.md` and
`02-b.md` are proposed `{n:02}-{title}.md`, which numbers the two and leaves the audits to the counter.

- A challenger is eligible when R is 0, N is greater than D, and it beats the incumbent. It beats the incumbent when
  it numbers more files, or as many while the incumbent refuses one.
- The eligible challenger that numbers the most files wins. On a tie, the earlier in the order wins.
- With no eligible challenger, the incumbent stays and the diff is empty, whatever its coverage. A template you
  declared is never dropped for not being in the list. When a challenger numbers more files than the incumbent, the
  coverage says why the one that numbers the most, the earlier on a tie, was not proposed: `not proposed: <template>
  numbers <N> files and refuses <R> (<first refused path> …)`, or, when R is 0, `not proposed: <template> numbers <N>
  files and finds <D> duplicates of them`.
- The proposed template's own duplicates are left out by its `exclude`, both files, and the coverage prints, whatever
  the options, `duplicate: <id> is stated by <k> files, none numbered: <path>, <path>`, in the order of the ids. No
  file is chosen for you: a number is granted for good, and the order of the names is no reason. The number stays
  free, and a file you later take out of `exclude` is adopted at the number it states. At a terminal, `tessr init` and
  `tessr setup declare` ask, once per such number, after the folder's key, prefix and title: `<folder>: <k> files state
  <id>. Which one is the record? [neither]`, each file on its own line below it, numbered from 1. Answer a number, and
  the other files alone go to `exclude`; answer `neither`, or press Enter, and every one does. `--defaults` and
  `--plan` take `neither`, and `tessr setup detect` asks nothing.
- Without a terminal, `tessr setup declare --record <path>` answers the question: the file named stays a candidate and
  the other files of its number go to `exclude`. `--record` may be given once per number. A file that holds no such
  number, or a second file of one number, is refused `E-DECLARE-RECORD`, and nothing is written. Under `--plan`, while
  a number has no record named, the coverage ends with `record: when one file of a duplicate is the record, name it:
  <the command as run> --record <path>`. Once a record is named, by `--record` or by the answer at a terminal, its
  `duplicate:` line says `only <path> numbered` in place of `none numbered`.
- A file of a duplicate whose body is a link to another file of it is marked a redirect: the `duplicate:` line, and
  its numbered line under the question, follow its path with ` (a redirect to <path>)`, the file it links. Its body,
  after the front matter it opens with, is one paragraph, link reference definitions aside, that writes at least one
  link, and every link it writes resolves, as `tessr check` resolves a relative link, to that one other file of the
  number. No word of the prose, no front-matter field, no size and no URL is read: a link to the file on its hosting
  site is external and marks nothing. Two files that link only each other are both marked. The mark chooses nothing:
  Enter, `--defaults` and `--plan` still answer `neither`, the proposed `exclude` still holds every file of the
  number, and `--record` may name a marked file.
- When every file whose name states no number lies in an Entry's own folder, a folder of the storage named as an
  Entry's file less `.md` (`text/3392-leadership-council/` beside `text/3392-leadership-council.md`), the proposal
  declares `candidates = "named"` and prints `candidates "named": every file the template does not name lies in an
  entry's own folder (<first folder>/ …)` in place of the hint of section 2.3. Those files are the Entry's annexes and
  translations, no records. It is proposed only while the Registry has no Ledger.
- A winner equal to the default is written as the removal of `file_name`.
- The choice is stable: the next `--plan` is empty.

### 2.3. Folders shared with other files

For a Registry with `candidates = "named"` (UGD-15), which includes one at the repository root, the coverage judges the
files
its template names. It prints the others on one line, `not candidates: <n> files the template does not name (<first>
…)`. They share the folder, and are not records.

For a folder `tessr init` does not recognise by name, all of its files are candidates. When files whose names state no
number stand beside two or more records that all match the template, the coverage prints `hint: <n> files of <folder>
are not numbered; if they are not records, declare candidates = "named"`. Each such file is adopted under the
counter's next number unless you declare `"named"`. The hint changes nothing. `tessr setup declare` ends its hint with
the command as typed and `--candidates named` instead, which writes the setting.

A template change on a Registry that already has a Ledger changes no recorded Entry. Its files are then judged under
the new template. To rename them to it, use `tessr registry move --template` (UG-16.2).

## 3. How the `exclude` list is proposed

Some files are no candidates, with or without an `exclude` (UGD-15): the files named `README.md`, `index.md`,
`template.md` or `_template.md`, at any depth, that the proposed template does not number. The proposal keeps every
pattern you declared. It appends, sorted, each such file that no declared pattern covers, and each file whose name
states 0 under the proposed template, such as `0000-use-records.md` under `{n:04}-{title}.md`: an id's number is at
least 1, so that file holds no number, and it counts against no candidate template. A pattern you wrote is never
removed.

A file of the four names is written into `include` instead (UGD-15), and into no pattern, when `init`'s draft has
both pieces of evidence for it: under the Document form proposed for its Registry it has at least one labelled node,
and a link or a Citation from another file of the Citation scope targets it. It prints `include [<name>]: <path>: <n>
labelled headings, <n> links from another file`. With one piece of evidence the file is excluded as above, and a
`held:` line names it, its counts and the `include` that brings it in. A file `include` lists is never proposed for
`exclude`.

## 4. How the Document form is proposed

The form is proposed over the Registry's candidate documents. The nodes judged are every heading below the title and
every list item that can carry an Address (UG-8.2). The candidate rules are tried in this fixed order:

| Order | On | Shape | Syntax |
|---|---|---|---|
| 1 | heading | `token` | `" {{#{label}}}"`, at the end |
| 2 | heading | `number` | `"{label}. "` |
| 3 | heading | `number` | `"{label} "` |
| 4 | item | `code` | `"{label}. "` |
| 5 | item | `code` | `"{label} "` |
| 6 | item | `token` | `"{{#{label}}} "` |

- For each node kind, the first candidate with the most matches is proposed, when it matches at least half of that
  kind's nodes and yields no `E-FORM-LABEL`.
- A heading rule that matches every heading below the title gets `required = true`.
- When no candidate qualifies for either kind, or the two kinds' rules do not read cleanly together, the proposal is
  the Default form: no `document` table.
- A declared form under which every document reads without a form error is kept.
- Every candidate carries `scope = "entry"`. A numbering that starts again in each section, such as `D1.` under each
  heading, is therefore not proposed. Declare `scope = "parent"` yourself (UGD-8.1).

Once a heading or item rule is proposed, or a declared form is kept, one more rule is tried: `on = "paragraph"`, shape
`code`, syntax `"{label}. "`. It is added when at least 2 of the documents' own paragraphs, outside lists and block
quotes, open with a label of it, every label is one run of letters then digits, such as `D3`, and every document reads
with no form error under the form with it. The half-of-the-nodes bar does not apply, since most paragraphs are prose.
The syntax without the dot is never tried for a paragraph: `S3 stores…` would match it. The coverage prints `document
paragraph code "{label}. ": <n> matched, 0 unmatched`, counting the matches. The rule adds nodes and moves no other
Address (UG-16.3), so it is never proposed alone, in place of the Default form.

### 4.1. Headings that hold the Entry's own id

After these six, detection tries the rules whose label syntax holds the Entry's identity (UGD-8.1). They fit a
convention such as `## DEC-6.D1 — Keep the index`. Each is `"<lead>.{label}<separator>"` on headings, with `scope =
"entry"`. They are tried in this order:

- the leads `{id}`, then `{PREFIX}-{n:0W}` when the proposed file-name template pads its number to W digits;
- for each lead, the shapes `code`, `number`, `section`;
- for each shape, the separators ` — `, ` – `, ` - `, `: `, `. ` and one space.

The first rule that matches the most headings is proposed when it matches at least one, and when:

- every heading it matches states its own Entry's id: in the file `006-a.md`, which is `DEC-6`, a heading `## DEC-7.D1
  — x` bars it;
- no heading is matched both by it and by the plain heading rule proposed above;
- the documents read under the whole form raise no form error.

The rule gets `required = true` when it matches every heading below the title. Otherwise the form gets `unlabelled =
"default"`, unless the plain heading rule labels every other heading. Each heading the rule leaves unlabelled, such as
`## Context`, then keeps the Address it has today (UGD-8.1), so a proposal that adds these labels drops no Address.

When the rule is barred, the coverage names the first heading that bars it, and the form is proposed without it.

## 5. How the Entry shape is proposed

A shape is proposed only on request, `tessr setup detect [<registry>…] --shape`, and only for a Registry that
declares none. It holds the fields and sections the Registry's entries hold (UG-14.1), read through the form the
proposal keeps. Without `--shape`, `tessr setup detect`, `tessr setup declare` and `tessr init` propose and write no
shape for such a Registry, and print no `shape:` line for it. For a declared shape, the coverage reports the entries
each rule refuses.

- A field's name is the bold text before its colon, with its trailing white space removed, a no-break space (U+00A0)
  or a narrow no-break space (U+202F) included: `**En clair :**` is the field `En clair`. The shape judge reads it the
  same way, and so reads a declared `name = "En clair "`.
- A shape `tessr setup validate --worktree` would refuse is not proposed. When two of its sections, or two sections of
  one Entry, would share a title, the coverage says `shape: not proposed: two sections share the title "Rules"`, and
  the declaration writes no `shape` table.

## 6. What `tessr setup detect` prints

The output has three parts:

1. a unified diff of `.tessera/registries.toml` in your working tree, or `no change to the configuration`;
2. the coverage, for each Registry;
3. the line naming the configuration it read.

### 6.1. The diff

The diff changes only the proposed keys: `file_name`, `exclude`, `check_links`, the `document` table and the `shape`
table. It keeps every other byte of the file. Section 10 says where each is written.

`check_links = false` is proposed for a Registry that your Default branch does not declare yet, when two things
hold: the Registry's table does not set `check_links`, and its documents hold a link that `check` would refuse
(UGD-15). The links already written
in those files are then left unjudged (UGD-7.1). Which registries the Default branch declares is read from its commit as
last fetched. A `check_links` you wrote is never changed or removed. To have the links judged, delete the line.

### 6.2. The coverage

For each Registry, the coverage prints:

- the proposed template, with the declared one in parentheses, or `(unchanged)`;
- one line per outcome that holds a file, in the order of the table below, with its count: `<n> numbered, <first id>
  to <last id>`; `<n> excluded`; for every other outcome, its first file, then ` …` when it counts more than one, as
  `9 not numbered (unregistered until adopted): text/3392-x/a.md …`. With `--verbose`, `tessr init`, `tessr setup
  declare` and `tessr setup detect` print one line per file in their place, with its id or its outcome, and `tessr
  setup converge` one line per range of numbers it skips. The lines below, which name a defect, ask a decision or are
  run, print with the option and without it, and `--json` is the same bytes either way. Each outcome:

  | Line | Meaning |
  |---|---|
  | `SPEC-1` | the proposed template numbers the file |
  | `excluded` | the proposed `exclude` covers the file, so no template judges it and it never becomes an Entry |
  | `excluded (states 0, and an id's number is at least 1)` | the name states 0 under the proposed template, so it holds no number (UGD-16.1) and the proposed `exclude` covers it; the coverage then prints `to give such a document an id, rename it to a number no file states before you declare` once |
  | `not numbered (unregistered until adopted)` | the name holds no number the proposed template reads. `tessr adopt` gives it the counter's next number (`tessr help adopt`). |
  | `not numbered (a date)` | its name is led by a date, such as `2026-08-18-v1.md`, which no template numbers (section 2.2) |
  | `refused (E-FORM-NAME)` | the name states a number the proposed template cannot own (UGD-16.1) |
  | `numbered <n> by <template>, not by the proposed <proposed>` | another candidate of section 2.1 numbers it, and the proposed template does not. `tessr adopt` refuses it (`tessr help adopt`). |

- `duplicate: <id> is stated by <k> files, none numbered: <path>, <path>` for each number two files state, `only
  <path> numbered` in place of `none numbered` once its record is named, each redirect's path followed by ` (a redirect
  to <path>)`, and `not proposed:` for a challenger kept out (section 2.2);
- the `rename:` lines (section 7);
- each proposed `exclude` file;
- `document form: the default (no document table)` when the proposal declares no Document form, else each proposed
  form rule, with its matched and unmatched counts. Under `unlabelled = "default"`, the second count is the nodes no
  rule labels, which keep their Address: `document heading code "{id}.{label} — ": 4 matched, 1 unlabelled, kept by the
  default form`;
- a heading rule holding the Entry's id that is barred, with the heading that bars it: `document heading code
  "{id}.{label} — ": 5 matched, not proposed: docs/decisions/006-a.md:19 states DEC-7`;
- the number of nodes that have an Address today and would have none under the proposal, such as `1 node addressable
  today would have no address under the proposal`;
- a `next:` line for the Document form (section 6.3);
- the shape lines (UG-14.1).

### 6.3. The `next:` line for the Document form

The line is printed only when your Default branch declares the Registry with a Document form other than the proposed
one. A Registry the Default branch does not declare yet has no Address to move, and gets no such line. The line is one
of two:

| Line | When | What to do |
|---|---|---|
| `next: tessr registry migrate <registry> --plan` | `tessr registry migrate` supports the change of form (UGD-16.2) | run the plan, then `tessr registry migrate <registry>`, and commit its output with the configuration. The plan rewrites each Citation the change moves, and refuses a change that would leave a Citation without its node (UG-16.3). |
| `next: in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr fix renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix` | no migration supports the change, such as the Default form to a `number` form (UGD-16.2 lists the three pairs it supports, the Default form to a required `token` form among them) | follow the steps below this table |

`--json` carries the line's text as each Registry's `form_next`, or `null`.

A form change lands in one commit with its corrections. The commit holds the configuration and the rewrite of every
Citation the form moves, and it is judged by the form it declares (UGD-7.1). UG-16.3 walks through it. Stage the new form,
run `tessr check
--tree staged`, then `tessr fix` for each `E-CITE-STALE` and `tessr fix renumber` for each `E-CITE-IDENTITY`
(UG-8.4). A branch that cites a former Address gets the same `E-CITE-STALE` once it merges the change, and `tessr
sync` makes the rewrite there.

For a Registry your Default branch does not declare yet, `tessr registry migrate <registry> --plan` refuses
`E-MINT-REGISTRY`, with `next: land the declaration of <registry> on the default branch: until then it has no entry to
migrate or move`.

### 6.4. The configuration line

The configuration line ends the output:

<!-- replay: not run: the shape of a line, written with a placeholder -->

```
configuration: working tree (detect proposes against it); declared set from default branch at <12 hex>
```

The commit it names is the one the declared set was read from, for `check_links`. While the Default branch has no
commit, the line stops before `;`.

## 7. The rename lines

After each Registry's coverage, `tessr setup detect` prints one `rename:` line per file that needs one, with or
without `--plan`. It moves nothing: each line is a command you run from the root of your repository. A second `--plan`
then lists only the withheld files.

Here are the lines of three registries: `decisions` under the default template `{PREFIX}-{n}.md`, `notes` under
`{n:04}-{title}.md` and `rfc` under `{PREFIX}-{n}/README.md`.

<!-- replay
git init -q --bare -b main three.git
mkdir three && cd three && git init -q -b main
mkdir -p .tessera docs/decisions docs/notes docs/rfc/RFC-1 docs/rfc/RFC-2
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "three"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' '' '[registries.notes]' 'prefix = "NOTE"' 'title = "Notes"' 'counter_start = 1' '' '[registries.notes.storage]' 'kind = "directory"' 'path = "docs/notes"' 'file_name = "{n:04}-{title}.md"' '' '[registries.rfc]' 'prefix = "RFC"' 'title = "Requests for comments"' 'counter_start = 1' '' '[registries.rfc.storage]' 'kind = "directory"' 'path = "docs/rfc"' 'file_name = "{PREFIX}-{n}/README.md"' > .tessera/registries.toml
for n in 1 2 3 4 5; do printf '# DEC-%s — Decision %s\n' $n $n > docs/decisions/DEC-$n.md; done
printf '# First note\n' > docs/notes/0001-first.md
printf '# Second note\n' > docs/notes/0002-second.md
printf '# RFC-1 — One\n' > docs/rfc/RFC-1/README.md
printf '# RFC-2 — Two\n' > docs/rfc/RFC-2/README.md
git add . && git commit -q -m "Declare Tessera registries"
awk '/^remote = /{ $0 = "remote = \"\"" } { print } /^\[project\]$/{ print "default_branch = \"main\"" }' .tessera/registries.toml > ../local.toml
cp ../local.toml .tessera/registries.toml && git commit -q -a -m "Start the ledgers with no remote"
tessr setup converge > /dev/null
git reset -q --hard HEAD~1
git remote add origin ../three.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
printf '# DEC-7 — Seven\n' > docs/decisions/DEC-7.md
printf '# DEC-7 — Replay order\n' > docs/decisions/DEC-07-replay-order.md
printf '# DEC-12 — Twelve\n' > docs/decisions/DEC-012.md
printf "# NOTE-9 — O'Brien\n" > "docs/notes/NOTE-9-o'brien.md"
printf '# RFC-3 — Three\n' > docs/rfc/RFC-3.md
git add docs && git commit -q -m "More documents"
printf '# DEC-6 — Auth flow\n' > docs/decisions/DEC-0006-auth-flow.md
-->
<!-- replay: in three -->

```
$ tessr setup detect --plan | grep '^  rename:'
  rename: mv -- docs/decisions/DEC-0006-auth-flow.md docs/decisions/DEC-6.md
  rename: git mv -- docs/decisions/DEC-012.md docs/decisions/DEC-12.md
  rename: docs/decisions/DEC-07-replay-order.md: states 7; duplicate
  rename: docs/decisions/DEC-7.md: states 7; duplicate
  rename: git mv -- 'docs/notes/NOTE-9-o'\''brien.md' 'docs/notes/0009-o'\''brien.md'
  rename: mkdir -p -- docs/rfc/RFC-3 && git mv -- docs/rfc/RFC-3.md docs/rfc/RFC-3/README.md
```

- A file the git index holds gets `git mv -- <from> <to>`.
- An untracked file gets `mv -- <from> <to>`, since `git mv` refuses it. It stays untracked under its new name, and is
  adopted as any other untracked candidate (UGD-9).
- When the target's folder does not exist, the command starts with `mkdir -p -- <folder> && `, as under a template
  with a folder part, `{PREFIX}-{n}/README.md`.
- Paths are relative to the repository root. A path holding a character other than `A` to `Z`, `a` to `z`, `0` to
  `9`, `.`, `_`, `/` and `-` is single-quoted, and a `'` in it is written `'\''`. The lines are POSIX shell commands,
  for `sh`.
  On Windows, run them in Git Bash, which Git for Windows installs.
- The lines are sorted by `<from>`, as UTF-8 bytes.
- A withheld file reads `rename: <path>: states <n>; <reason>`.

To run every command at once, keep only the lines that start with a command, and pipe them to `sh`:

```
$ tessr setup detect decisions --plan | sed -n -E 's/^  rename: ((mkdir -p|git mv|mv) -- )/\1/p' | sh -e
```

The filter drops the withheld lines and every other line of the output. `sed -E` works in GNU and BSD `sed` alike, so
on Linux and macOS. `sh -e` stops at the first command that fails. `--json` carries the renames as fields, not as
commands (section 9).

### 7.1. Which files get a line

A file is eligible when all of these hold:

- it is a `.md` candidate of the Registry's storage, not excluded under the proposed `exclude`;
- it is unregistered in your working tree (UGD-9). To rename a registered Entry, use `tessr registry move --template`
  (UG-16.2);
- the proposed template P does not number it;
- its name states a number n of at least 1, under the first of these two readings that applies:
  1. P refuses it `E-FORM-NAME` with digits d, and n is d read as a decimal number. Examples: `DEC-012.md` under
     `{PREFIX}-{n}.md`, `DEC-0006-auth-flow.md` under `{PREFIX}-{n}-{title}.md`.
  2. A candidate template of section 2.1 numbers it, the first in that order, with W read from the name's own digit
     run that begins with `0`, as `tessr adopt` reads it. These are the files the coverage labels `numbered <n> by
     <template>`. A name a candidate refuses for its padding is read by its padded twin: `SPEC-006.md` under
     `{PREFIX}-{n}-{title}.md` states 6, read by `{PREFIX}-{n:0W}.md`.

Number 0 is never stated. A name P refuses with digits reading 0, such as `DEC-0.md` or `0000-x.md`, stays `refused
(E-FORM-NAME)` and gets no line, since no id is 0.

A file that neither reading numbers gets no line. Examples: `adr_02.md`, `spec-2-wire-format.md`, `Spec 03.md`,
`Decision 3 - cache policy.md`. The file stays `not numbered`, and `tessr adopt` would give it the counter's next
number. Rename it by hand, or exclude it, before you adopt.

### 7.2. The target

The target is P's rendering of n (UGD-16.1), with the title `tessr registry move --template` uses:

- when the template that read the old name has a `{title}`, its text in the old name, kept as written;
- otherwise, the slug of the document's title heading, less a leading id such as `DEC-4 — `, under `project.slugs`. So
  `DEC-4.md`, titled `# DEC-4 — Search`, becomes `0004-search.md` under `{n:04}-{title}.md`.

## 8. Why a rename line is withheld

An eligible file gets no command when one of these applies, the first in this order:

| Reason | When | What to do |
|---|---|---|
| `shallow` | your clone is shallow, or holds `info/grafts`, and a row of the Registry has no file at its recorded path. Every eligible file is then withheld, since Tessera cannot tell which files are unregistered without the history. The Registry's lines end with `next: git fetch --unshallow`, or `next: git replace --convert-graft-file` for grafts. A Registry whose every row is at its recorded path is judged as in a full clone. | run the `next:` command, then plan again |
| `date` | the digits that stated n are exactly four and read 1900 to 2099, a year, whatever follows them. This reason is wider than the date lead, a year then a month, that no template numbers (UGD-16.1): `2024-roadmap.md` under `{n}-{title}.md`, `DEC-2026-q1.md` under `{PREFIX}-{n}-{title}.md`. Such a file states nothing for the other files' `duplicate`. A Registry whose entries are numbered 1900 to 2099 under another template gets no line for them either. | rename it by hand, or exclude it: `tessr adopt` refuses it `E-ADOPT-NAME-NUMBER` |
| `duplicate` | another file of the Registry states n too, a file P already numbers n included: `DEC-7.md` beside `DEC-07-replay-order.md`. Every file stating n is listed. | choose which document keeps n, and rename the other by hand |
| `taken` | the Registry's Ledger, as last fetched, already has a row numbered n | rename it by hand to a free number, or exclude it: `tessr adopt` refuses its name |
| `no-title` | the target needs a title, and the document has no title heading, or its title is only its id, as in `# DEC-2 —`. `tessr registry move --template` refuses such a file `E-MOVE-TITLE`. | add a title heading, then plan again |
| `target` | the target exists in your working tree, tracked or untracked, or equals a tracked path under case folding and NFC, or is not a portable name, or has a component over 255 bytes (UGD-16.1) | move the file in the way, or rename this one by hand |

## 9. The renames in `--json`

`--json` carries, for each Registry:

| Field | What it holds |
|---|---|
| `renames` | `{"from", "to", "number", "tracked", "mkdir"}` per line, `mkdir` the folder to create or `null` |
| `withheld` | `{"path", "number", "reason"}` per withheld file, the reason one of `shallow`, `date`, `duplicate`, `taken`, `no-title`, `target` |
| `renames_next` | the command of the `next:` line that ends the Registry's rename lines, when its files are withheld `shallow`: `git fetch --unshallow`, or `git replace --convert-graft-file` in a clone holding `info/grafts`. Otherwise `null`. A file withheld for another reason gets no command: the table of section 8 says what to do |

UGD-21 gives the rest of the answer.

## 10. How `tessr setup detect` edits your configuration file

It keeps every byte of `.tessera/registries.toml` outside the proposed keys, comments included.

| Your Registry is declared | What the write does |
|---|---|
| in its own `[registries.<key>]` table | writes `file_name` and `exclude` into the storage table, and `check_links` into the `[registries.<key>]` table. A `[registries.<key>.storage]` table gets one line per key. Writes the `document` and `shape` tables after the last line of the Registry's own tables, before the next table. |
| by dotted keys under `[registries]` | writes `file_name`, `exclude` and `check_links` as dotted keys, one line each, after the Registry's last one. Writes the `document` and `shape` tables at the end of the file. |
| as an inline table, `<key> = { … }` | refuses `E-CONFIG-LAYOUT` at `registries.<key>`, whichever key the proposal changes, and writes nothing |

An inline storage table stays on its one line. A key it already holds keeps its place, with its new value. A new key
is added before the closing brace, after `, `. Here are the two lines of the diff:

<!-- replay
cd ..
git init -q --bare -b main inline.git
mkdir inline && cd inline && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "inline"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' 'storage = { kind = "directory", file_name = "{n:04}-{title}.md", path = "docs/decisions" }' > .tessera/registries.toml
printf '# Decisions\n' > docs/decisions/README.md
printf '# Use Postgres\n' > docs/decisions/01-use-postgres.md
printf '# Cache reads\n' > docs/decisions/02-cache-reads.md
printf '# Queue jobs\n' > docs/decisions/03-queue-jobs.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../inline.git && git push -q origin main && git remote set-head origin --auto > /dev/null
-->
<!-- replay: in inline -->

```
$ tessr setup detect --plan | grep '^[-+]storage'
-storage = { kind = "directory", file_name = "{n:04}-{title}.md", path = "docs/decisions" }
+storage = { kind = "directory", file_name = "{n:02}-{title}.md", path = "docs/decisions", exclude = ["README.md"] }
```

It also refuses `E-CONFIG-LAYOUT` and writes nothing when it must replace a Document form or a shape that the Registry
declares by dotted keys or as an inline table. An inline Document form is refused at `registries.<key>.document`.
`--plan` refuses in each of these cases too. Rewrite the declaration as tables, then plan again.

`tessr setup declare` appends its two tables after the file's last line, then writes the proposal into them as above.
A `registries` declared as an inline table, `registries = { … }`, cannot be extended by a table: the command refuses
`E-CONFIG-LAYOUT` at `registries.<key>`, and writes nothing.

## 11. Which existing files a new Ledger adopts

When convergence creates a Registry's Ledger, it adopts every file of the Registry's storage whose name the file-name
template numbers (UGD-16.1). It adopts each one in place, under the number its name states. No file is renamed or
rewritten. The counter starts at the highest number adopted or removed, or at `counter_start − 1` when that is higher.
Gaps are allowed (UGD-17).

It reads the Default branch's commit, never your working tree. An untracked file or an unpushed edit changes nothing,
and every clone writes the same first Ledger, byte for byte. Once your clone holds another declared Registry's Ledger,
or runs in Local mode, `tessr check` judges a tree against that first Ledger before it exists (UGD-7.1). On a first
declaration, with no Ledger yet, it cannot.

Commit your documents before `.tessera/`, or with it. The draft creates no Ledger. The first command that converges
after the declaring commit lands creates the Ledger from that commit. That command is `tessr init` run again, as its
`next:` says. A
numbered file not in that commit, or a file the template does not number, is not adopted. Once the Ledger exists, it
is an unregistered candidate, for `tessr adopt` (UG-2.1).

The numbers the folder's history removed are recorded too, as `removed`. Such a number is never granted again, the
counter counts it, and `tessr status <registry>` lists it. A Citation of it, or `tessr resolve`, is refused with the
commit that removed it.

A record of history, such as a changelog, cites removed numbers on purpose: list it in `citations.history` (UGD-15).
`tessr init`'s draft writes no `citations.history`. Its question on debt (UG-2.2) counts such a Citation as one of a
number never allocated, and its default answer writes the citing file into `citations.debt`. After the second `tessr
init`, its `E-CITE-REMOVED` is then debt, listed by `tessr check --debt`, and it blocks no commit. Answer `history` to
that question to record the file as history instead.

Three refusals stop the creation, and nothing is written:

- two files that state one number:

  <!-- replay
  cd ..
  git init -q --bare -b main rfcs.git
  mkdir rfcs && cd rfcs && git init -q -b main
  mkdir -p .tessera docs/rfc
  printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rfcs"' '' '[allocator]' 'remote = "origin"' '' '[registries.rfc]' 'prefix = "RFC"' 'title = "Requests for comments"' 'counter_start = 1' '' '[registries.rfc.storage]' 'kind = "directory"' 'path = "docs/rfc"' 'file_name = "{PREFIX}-{n}-{title}.md"' > .tessera/registries.toml
  printf '# RFC-1 — A\n' > docs/rfc/RFC-1-a.md
  printf '# RFC-1 — B\n' > docs/rfc/RFC-1-b.md
  git add . && git commit -q -m "Declare Tessera registries"
  git remote add origin ../rfcs.git && git push -q origin main && git remote set-head origin --auto > /dev/null
  -->
  <!-- replay: in rfcs -->

  ```
  $ tessr setup converge  # exits 1
  tessr: error[E-CONVERGE-DUPLICATE]: rfc: two files carry the same number; expected one file per number, found RFC-1 in docs/rfc/RFC-1-a.md and docs/rfc/RFC-1-b.md.
    next: if both are records, rename one to a name stating no number: git mv docs/rfc/RFC-1-b.md <new path>; if one is not: exclude it in registries.rfc.storage.exclude
  ```

  A run that refuses a tree for it prints no `notice[config]` telling you to land that tree. `tessr init`, `tessr setup
  declare` and `tessr setup detect` see the pair first, and propose to exclude both files (section 2.2).

- a name that states a number the template cannot own, `E-FORM-NAME` (UGD-16.1);
- a name not every OS can create, `E-FORM-PORTABLE` (UGD-16.1).

A draft is a file named after a Provisional id, or a row carrying one. It is not adopted, whichever clone minted it:
`tessr sync` gives it its number (UGD-3).

## 12. How `tessr init` proposes a prefix, and the lines that show its evidence

`tessr init` drafts each folder it declares with a prefix: the one its file names state, else the one the recognised
folder name gives (UG-2.1). It departs from that default only on evidence counted at the draft's coordinate, in the
Citation scope, with no network: one tree gives one draft, byte for byte. Its evidence for a prefix P and a numbered
folder, whose numbers are N, ranks in this order:

1. the file names state P;
2. links: a link whose destination is a numbered file of the folder, whose text holds exactly one token of P (`P-29`,
   `P 29` or `P29`) and whose number is that file's own;
3. dashed tokens `P-<n>` naming at least 3 distinct numbers, all of them in N, when no other numbered folder holds
   every one of them;
4. the recognised folder name.

The first rank that has evidence sets the prefix, and its line prints what every rank counted:

<!-- replay: not run: a tree the reader holds, its counts their own -->

```
    prefix [RFC]: 34 links name a file of docs/decisions as RFC <n>, each its own number; 24 tokens RFC-<n> name 18 numbers the folder holds (the folder's name gives DEC)
```

The draft keeps its default, and prints a `held:` line naming the evidence and the key that declares it, `held: prefix
<P> for <folder>: <why>; prefix = "<P>" declares it`, when:

- the tokens name 2 distinct numbers of the folder, below the bar of 3; tokens naming one number are no evidence and
  get no line;
- a token names a number outside N, or another numbered folder holds every number the tokens name;
- a link names a file as `P <n>` with another number than the file's;
- links bind P to two folders, or two prefixes to one folder;
- two prefixes have evidence at one rank;
- a later rank names another prefix than the one set: the line says which rank comes first;
- the configuration refuses the prefix, as one already declared.

The default is never held. A token of a prefix another numbered folder's names state is that folder's evidence only.
Tokens of the proposed prefix written with a space, `RFC 29`, cite nothing: `held: <n> tokens write RFC <n> with a
space; Tessera reads an id written with a dash, so they cite nothing`. The token in a document's level-1 heading, where
a record states its own id, is no Citation and is not counted.

A markdown file that no proposed Registry holds, none of the four names, whose stem the recognised names know (as
`roadmap` gives `RM`), whose headings the Document-form candidates read with a heading rule, and into whose headings at
least one link from another file points by its anchor, is drafted as a Registry of that one document: a directory
Registry at its folder, `candidates = "named"`, `include = ["<file>"]` and the proposed form. Its line is `<path>: a
document cited by section: <n> labelled headings and <n> links into them`. Without such a link, or with a stem the
names do not know, a `held:` line names the counts and the command that declares it, `tessr setup declare <path>`,
with `--prefix <PREFIX>` for an unknown stem. Once declared, the file is adopted by `tessr adopt <path>`, which the
second `init` names.

In `--json`, each proposal carries `evidence`, a list of `{ "key", "value", "line", "counts" }`, and `held`, the
lines held for it; the draft's answer carries `held`, the lines held for no proposal.
