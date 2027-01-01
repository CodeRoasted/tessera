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
13. `{n:0W}.md`
14. `{n}.md`
15. `{PREFIX}-{n:0W}/README.md`
16. `{PREFIX}-{n}/README.md`
17. `{n:0W}/README.md`
18. `{n}/README.md`

In 7 to 10, `p` is the Registry's prefix in lowercase, written in the template as text. adr-tools and other tools
name records that way: `adr-001-use-adrs.md` gives `adr-{n:03}-{title}.md` for the prefix `ADR`. Such a template does
not follow a
change of the prefix.

In 11 and 12, each Entry is a folder, and its document is the folder's `README.md`: `753-sidecar-containers/README.md`
gives `{n}-{title}/README.md`, as kubernetes/enhancements names its proposals. A `README.md` such a template numbers is a
candidate like any other file (section 3). In 15 to 18, the folder's name is the number alone, or the prefix and the
number: `CIP-0001/README.md`.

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

A day written with no separator, `20240901-a.md`, is digits like any other, and the number it would give raises the
counter for good. So a challenger that reads such a day as a number never wins by itself: you are asked first (section
2.4).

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
  `--plan` take `neither`, and `tessr setup detect` does not ask it.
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

### 2.4. Names that hold a number the template does not read

When the files of a folder hold numbers that the proposed template does not read, `tessr init`, `tessr setup declare` and
`tessr setup detect` ask once for the folder, at a terminal: `<folder>: <k> files hold a number that <template> does not
read: <name> as <n>, <name> as <n>, <name> as <n>. Take each number from its name? The next document would be <id>.
[y/N]`. The line shows three files, those whose number is a day first, and counts them all.

- `y` writes `candidates = "numbered"` (UGD-15). Where the names are days and a template reads each of them, it writes
  that template instead: `file_name = "{n}-{title}.md"`.
- Enter, `--defaults`, `--plan` and a run with no terminal take no number. The coverage prints the same facts on one
  `names:` line, which ends with the declaration that takes them: `to take them: candidates = "numbered" in
  [registries.<key>.storage]`.
- `tessr setup declare --candidates numbered` is the `y`, and `--candidates all` the `n`: neither asks.
- Nobody is asked where one file alone holds such a number, or where one number would go to two files. The `names:` line
  then says so.

An Entry's file is not counted. A Registry that declares `candidates = "numbered"`, or a template that reads the days, is
never asked about, and detection leaves its template as it is.

### 2.5. Files that hold a number and get no Entry

A file that is no candidate can hold a number too: `0003-c.rst` beside `0002-b.md`, or a file that `candidates = "named"`
leaves out. No new document gets that number, so the coverage says it on one line: `no entry: <n> files hold a number and
get none: <path>, <path>, <path> (2 are not markdown, 1 lies outside the naming); no new document gets these numbers`. A
file whose number an Entry holds is not listed.

`tessr init` also says on one line which folders hold one numbered document each, since one is no numbering: `not
proposed: <n> folders hold one numbered document each (<folder>, <folder>); to declare one: tessr setup declare <folder>
--prefix <PREFIX>`.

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
- one line per outcome that holds a file, in the order of the table below, with its count: `<n> numbered, <first id> to
  <last id>`; `<n> excluded`; for every other outcome, its first file, then ` …` when it counts more than one, as `9 not
  numbered (unregistered until adopted): text/3392-x/a.md …`. Three files whose names hold a number that the template
  does not read (UGD-16.1.2.3) come before that first file, as `ERCS/eip-1.md (holds 1)`. With `--verbose`, `tessr init`, `tessr
  setup declare` and `tessr setup detect` print one line per file in their place, with its id or its outcome, and `tessr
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
  | `numbered <n> by <template>, not by the proposed <proposed>` | another candidate of section 2.1 numbers it, and the proposed template does not. `tessr adopt` leaves it aside (section 7). |

- `duplicate: <id> is stated by <k> files, none numbered: <path>, <path>` for each number two files state, `only
  <path> numbered` in place of `none numbered` once its record is named, each redirect's path followed by ` (a redirect
  to <path>)`, and `not proposed:` for a challenger kept out (section 2.2);
- the `names:` line (section 2.4) and the `no entry:` line (section 2.5);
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

`--json` carries the line's text as each Registry's `form_next`, or `null`. Where the line is printed, no `next:` at the
end commits the configuration: it lands with the corrections below.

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

## 7. A name that holds a number the template does not read

Detection renames nothing, and proposes no rename. A file whose name holds such a number keeps its name, and the
declaration says what the number means (UGD-16.1.2.3): `candidates = "numbered"` takes each number from its name, and
without it the file is left aside until you decide.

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
and every clone writes the same first Ledger, byte for byte. `tessr check` judges a tree against that first Ledger
before it exists (UGD-7.1).

Commit your documents before `.tessera/`, or with it. Once the declaring commit lands, run `tessr init` again, as its
`next:` says, and answer `y`: it creates the Ledger from your Default branch (UG-1.2). A numbered file not in that
commit, or a file the template does not number, is not adopted. Once the Ledger exists, it is an unregistered candidate,
for `tessr adopt` (UG-2.1).

The numbers the folder's history removed are recorded too, as `removed`. Such a number is never given to another document (UGD-17.8), the
counter counts it, and `tessr status <registry>` lists it. A Citation of it, or `tessr resolve`, is refused with the
commit that removed it.

A record of history, such as a changelog, cites removed numbers on purpose: list it in `citations.history` (UGD-15).
`tessr init`'s draft writes no `citations.history`: it keeps the citing file as debt (UG-2.2). After the second `tessr init`,
the `E-CITE-REMOVED` of such a Citation is then listed by `tessr check --debt`, and blocks no commit. To record the file
as history instead, add it to `citations.history` and run `tessr fix`.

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
    next: if both are records, rename one to a name stating no number: git mv docs/rfc/RFC-1-b.md <new path>; if docs/rfc/RFC-1-a.md is no record: add exclude = ["RFC-1-a.md"] under [registries.rfc.storage] in .tessera/registries.toml; if docs/rfc/RFC-1-b.md is no record: add exclude = ["RFC-1-b.md"] under [registries.rfc.storage] in .tessera/registries.toml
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
