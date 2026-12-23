# ADR-draft-77aa66-1 — The first minute: init reads names before documents, answers yes, in part or no, and links are checked with no Registry

## 1. Context

A maintainer who runs `tessr init` in a project that exists wants one answer first: is this for my documents? `init`
answers another question, which folders to declare, and it answers it from a folder's name and from twelve file-name
templates. On thirty public projects tried on 2026-12-23:

- Enter at every question was right in 11, and in 9 of these 11 right meant that nothing happened. Three of the four
  projects that suit Tessera best got nothing by Enter.
- Twelve projects hold nothing Tessera manages. None was told. The `next:` line sent the owner to declare a folder.
- `init` said "none numbered" or "No folder of documents" over 749 `.rst` proposals, over 1 005 files whose names
  state a number, and over 67 AsciiDoc ones.
- It offered a treaty on dangerous goods as decision records, because its folder is named `adr`, and it created an
  empty `docs/adr` in four projects that had asked for none.
- The step it printed next gave documents a number other than the one their names state: `TECH-100` for
  `MASTG-TECH-0058.md`. An adopted number is for good.
- The link check, which found true defects in several of the twelve, needs a Registry, so a project with no number to
  keep had to declare one over an empty folder.

## 2. Decision

Decided, not built, every section of it.

### 2.1. Names first, then a verdict, then the questions

`tessr init` with no configuration in the working tree starts with a survey. It reads the names of the tracked files
that ADR-26.2.21 has it read, and opens no document. The survey ends in a verdict, printed before the first question:

| Verdict | When | Enter |
|---|---|---|
| **yes** | a folder passes section 2.3 | declares that folder |
| **in part** | no folder passes, and a series that is no place in an order holds one document in ten or more (section 2.2) | declares nothing |
| **no** | neither | writes nothing |

`init` opens documents only when a folder may pass section 2.3: it holds two numbered files or more, or its name is
recognised. The verdict and its counts are the same at a terminal, under `--plan` and under `--defaults`, and `--json`
gives them as `"verdict"`, `{"answer": "yes" | "part" | "no", "documents", "series"}`.

A repository whose only documents stand at its root and state no number, or that holds none, gets the verdict **no**
and, after it, the question of section 2.5.

### 2.2. The survey

- **A document** is a tracked file ending in `.md`, `.markdown`, `.rst`, `.adoc`, `.asciidoc`, `.org` or `.txt`, no
  component of its path starting with a dot.
- **A name** is the file's name less its extension. A document named `README`, `index` or `spec` also gives its
  folder's name.
- **A series** is the names that share the text before their first number and their format, when they hold five
  distinct numbers or more. A name led by a date or a year (ADR-4.2) states none. A number written `1.10` has two
  parts, and makes a series of its own.
- **A place in an order.** A series spread over three folders or more, in which a number occurs twice, and half of
  whose files stand in folders that count from 0 or 1 with at least eight numbers in ten used, numbers pages by their
  place. It is counted in the verdict's lines and never makes it **in part**.
- **A small series**, under one document in ten, is named in the verdict's lines and never makes it **in part**.

### 2.3. When Enter declares a folder

A folder is declared by Enter when the three hold:

1. **Its prefix is known**: its name is recognised, or its file names, its links or its tokens bind one prefix to it
   (ADR-26.2.26.2). A token or a link text preceded by `-`, as `SESS-03` in `WSTG-SESS-03`, binds nothing.
2. **Its numbers are its documents' own**: its name is recognised; or half of its numbered documents or more open with
   a title that states the document's own number; or three distinct numbers of the folder or more are bound by links or tokens.
3. **Its numbers are its own to give**: it holds fewer than ten numbers, or at least half of the numbers between its
   lowest and its highest.

`architecture-decision-record`, `architecture-decision-records` and `architecture-decisions` join the recognised
names, each as `adr`. A folder that fails point 3 alone keeps its question with `[y/N]`, the records at the repository
root included. Every other numbered folder is asked in one question for them all, not one each: `Declare one of these
folders? Its path, or Enter for none [none]`. A second numbering keeps its own question (ADR-26.2.21).

### 2.4. The three texts

**Yes.** One line for each folder that passes, then ADR-26.2.23's questions:

```
tessr fits docs/architecture: 62 numbered documents, 61 titled with their own number, 48 cited by it as ADR.
```

**In part.** The first line counts and gives the reason. The second says what follows from it. When several reasons
hold, the first of this table is printed for each series, three series at most:

| Reason | First line, after `tessr can hold these documents only in part: ` | Second line |
|---|---|---|
| format | `752 numbered files ending in .rst, a format tessr does not read as documents (peps/pep-0001.rst …)` | `No registry can hold them, and one declared here would start a second numbering beside theirs.` |
| two numbers | `most of 225 file names hold two numbers (5.0/en/0x10-V1-Encoding-and-Sanitization.md …)` | `tessr reads one number in a name and cannot tell which is the document's. Do not adopt this folder as it stands.` |
| several parts | `106 documents are numbered in two parts (src/rgaa/criteres/1.1 …)` | `A number of tessr has one part.` |
| `#` | `42 file names begin with # (doc/specs/#1142 - Keybinding Arguments.md …)` | `A file-name template cannot begin with #.` |
| same numbers | `828 documents named SA<n> hold the same numbers in 4 folders (documentation …)` | `A registry holds one folder. The others would stay outside it.` |
| several folders | `664 numbered documents share one numbering over 32 folders (keps/sig-node holds 139)` | `A registry holds one folder. tessr would call every other number unknown, and could give it again.` |
| given elsewhere | `91 documents use 89 of the numbers 2775 to 76331 (design/2775-binary-only-packages.md …)` | `Numbers this far apart are most often given elsewhere, by an issue or a pull request. tessr would hold these files, and tessr mint would give 76332, which that source may give to another document.` |

**No.** Word for word, the counts and the middle lines being the tree's:

```
tessr is not for this repository: its documents are not numbered one by one.
  read: the names of 1301 tracked files, 1037 of them documents
  numbers met: none
  not read: the inside of a file, so not a number in a table, in a heading or in a data file
One part of tessr needs no number, the link check: it refuses a commit that adds a relative link to a file or a
heading that does not exist, or that leaves a merge conflict in a document.
Check the links of these 1037 Markdown documents, with no registry and no number? [y/N]
```

`numbers met:` is `none`, or one line for each series, three at most: `167 files in 17 folders count from the start in
each (document/11-Injection/01-SQL_Injection.md …): a place in an order`, or `101 of 6637 documents
(l/luftvodv_106 …)`. A folder named like a recognised one that holds no record adds `a/adr is named like decision records and holds
one page, index.md`. Enter ends with:

```
nothing written
next: to check links alone: tessr init --links; if a folder does hold numbered documents: tessr setup declare <folder> --prefix <PREFIX>
```

At a terminal it exits 0. Under `--defaults`, and with no terminal, a verdict of **no** refuses `E-INIT-EMPTY`, exit
1, its message the first line above, and so does **in part** with its own first line. It is never `E-INIT-ASK`: there is no answer to write. `--plan` prints the same
text and exits 0. The link question also closes a verdict of **in part**.

### 2.5. No Registry is offered from a name alone

- **A recognised folder that holds documents and no record is not offered** when the only Markdown file the proposal
  leaves out is a page, `index.md` or `_index.md`. A folder that holds `README.md` alone is offered, as today.
- **`docs/adr` is offered with `[y/N]`** wherever it is offered. After **no**, it is offered only when no folder holds
  a document, in place of the link question when the repository holds no Markdown document but a root `README.md`.

### 2.6. Links with no Registry

```
[links]
alone = true
```

- **Written** by hand, by `tessr init --links`, or by a yes to the link question. The three give the same bytes:
  `schema`, `[project]`, `[allocator]`, `[links]`, and `[citations] debt` where files hold findings.
- **Valid exactly when `[registries]` and `[global]` are absent.** A configuration with neither a Registry nor the key
  is refused as today, so a table deleted by mistake never turns the check off. The key beside a Registry is refused
  `E-CONFIG-SEMANTIC`, its `next:` dropping the key.
- **What it promises.** `tessr check`, the hooks and the pull request check judge every tracked Markdown file for
  `E-LINK-TARGET`, `E-LINK-ANCHOR` and `E-CHECK-CONFLICT`, by the rules and the `citations` and `links` keys of
  ADR-8.2. The verdict line ends `(links alone: no registry is declared, so no id is judged)`.
- **What it does not promise.** It judges no id, no absolute URL, no path from a site's root and no link syntax of a
  site generator. It grants nothing, creates no Ledger and writes no ref.
- **Findings already there** are asked in one question, not one for each folder: `87 findings in 12 of 153 files. Keep
  these files as debt, or write nothing? [debt]`. `tessr init --links --plan` prints the count and writes nothing.
- **It ends by a declaration.** `tessr setup declare` removes `alone` in the diff that declares the first Registry.
  Until then `tessr mint` and `tessr adopt` refuse, their `next:` the declaration.

### 2.7. A name that states another number is never numbered in silence

A file its template does not number **states a number** when its name holds, between separators or its ends:

1. the Registry's prefix, in any case, followed by digits, directly or after one separator: `V6` in
   `0x15-V6-Authentication.md` under `V`, `TECH-0058` in `MASTG-TECH-0058.md` under `TECH`; or
2. a number of a series: three candidates or more of the Registry share the text before it, with different numbers.

An adoption of the folder withholds such a file, on a line of its own: `withheld<TAB><path><TAB>(the name states 58;
tessr would give TECH-100)`. Named by its own path, it is refused `E-ADOPT-STATED`: `<path>: the name states 58, and
the adoption would give TECH-100, for good; expected the number the name states, found another`. Its `next:` is the
template that reads the name, `if it is number 58: tessr setup detect <key>`, when one does; else `if it is number 58:
rename it to a name the template reads`; then `if its name only mentions 58: tessr adopt <path> --ignore-name`. The
rule on an id of another numbering stays (ADR-5.2). A root title that states another number than the name withholds
nothing: the plan names it, `the title states 12: <path>`, and the name decides (RUL-12).

### 2.8. What detection and the declaration see

- **The shared text is a candidate.** After its twelve templates, detection tries the text that the largest series of
  the folder shares, when it begins with a letter: `SA{n}.md`, `MASTG-TECH-{n:04}.md`, each with and without
  `-{title}`, under the choice rule of UGD-2.
- **A folder numbered in a format tessr does not read is refused.** `tessr setup declare`, with and without `--plan`,
  writes nothing and refuses a folder that holds two numbered files or more of such a format, itself or in folders named
  by a number, and no numbered file of a format it reads: `tessr: error[E-DECLARE-FORMAT]: peps: the folder's numbered
  files are in a format tessr does not read as documents; expected numbered files ending in .md, found 749 ending in .rst
  (pep-0001.rst …)`. Its `next:` is `if they are the documents to number, give them a name ending in .md; if not, name the
  folder that holds them: tessr setup declare <folder>`. Both lines name every format a Registry may hold, `.md` alone
  until another is decided. The formats counted as unread are `.txt`, `.org`, `.asciidoc`, `.textile` and `.html`, with
  `.rst` and `.adoc` while no Registry holds them.

### 2.9. What history changes is said before the draft

For each folder to be declared, `init` makes the history read of ADR-26.2.19 before it writes. It asks:

- `SE-50, SE-87 and 4 more named another document in the past. Let each name the document that holds it today? [Y/n]`.
  A yes writes `reused` as `--reused` does. A no leaves the folder undeclared, and prints the `history:` line.
- When a deleted file states a number above every living one: `The next number would be SE-832, not SE-576:
  proposals/0831-substring-affordances.md, deleted on 2017-07-18, stated 831. Read history from after that deletion,
  and give SE-576? [y/N]`. A yes writes the Horizon of `tessr setup horizon`. This question comes first.

Neither is asked where history holds no such number.

## 3. Why

- **The no is the most useful answer for two projects in five of the thirty**, and it costs only names. Reading names
  took at most 0.4 s on each, where `tessr init` took 144 s on the largest.
- **Evidence in the documents, not in the folder's name.** Decision records state their number in their title, or are
  cited by it. Pages in an order do neither. On the thirty, the rule declares six folders, all right, and none of the
  30 other numbered folders that `init` sees and that hold no records.
- **A number given elsewhere is the one case where a right adoption makes a wrong mint.** `init` cannot know who gives
  the numbers. It can see that most of them are missing.
- **The key `alone` is written, not inferred.** An empty configuration that checks nothing and prints green is the
  worst answer a gate can give.
- **The guard stands at the grant**, because an adopted number is never taken back. A warning in a plan is read by the
  owner who already knows to doubt it.

## 4. Consequences

- A repository that holds a configuration sees no change but sections 2.7 and 2.8.
- A new repository that wants decision records presses `y` once more, or runs the printed command.
- The numbered records of a project whose numbers are far apart are no longer drafted by Enter, at the root included.
  A key that says who gives the numbers would let Enter declare them again.
- **What breaks if this is wrong.** A false **no** sends away a project that Tessera suits. It happens to a set of
  numbered records in a folder of another name, that nothing cites, whose titles hold no number, and that is under a
  tenth of the documents. The text then names the set and the command that declares it.
- The bars, one in ten, one half, five and three, were chosen on the same thirty projects that show them right.

## 5. Alternatives rejected

- **Better words over the same decisions**: the traps and the unread folders stay, and Enter stays wrong.
- **Every numbered folder declared by Enter, to be sorted later**: on the thirty it declares 30 folders that hold no
  records, each with a prefix that is for good.
- **A score of fit**: a number nobody can check, in place of a count and a file name.
- **`tessr check` with no configuration at all**: a typo in a path would then read as a green check.
- **A refusal with no way through for a stated number**: `notes-on-adr-3.md` only mentions one.
- **The horizon moved by default past a deleted number**: that number named a document once.

## 6. Acceptance criteria

- AC-draft-77aa66-2 — tessr init answers from file names alone where nothing is numbered, and opens no document before that answer
- AC-draft-77aa66-3 — Where a repository numbers no document by its name, tessr init says that tessr is not for it, writes nothing on Enter, and offers the link check alone
- AC-draft-77aa66-4 — Where tessr can hold numbered documents only in part, tessr init names the reason, with its count and one example, and Enter declares nothing
- AC-draft-77aa66-5 — A numbered folder is declared by Enter only where its documents state or are cited by their own numbers under one prefix, with at least half of the numbers in its range used
- AC-draft-77aa66-6 — A recognised folder that holds one page and no record is not offered, and a repository with no folder of documents is offered docs/adr with no as its default
- AC-draft-77aa66-7 — A configuration that declares no Registry and says links.alone = true is valid, and tessr check judges links and conflict markers under it
- AC-draft-77aa66-8 — A repository that checks links alone holds no Ledger and grants no number, and declaring a Registry ends that state in one diff
- AC-draft-77aa66-9 — No adoption gives a file a number other than the one its name states beside the prefix, and a file of a numbered series is withheld from the adoption of its folder
- AC-draft-77aa66-10 — Detection proposes a template with the text the file names share, and setup declare refuses a folder whose numbered documents are in a format no Registry holds
- AC-draft-77aa66-11 — tessr init names, before it writes the draft, each number history gave to two documents and a next number that a deleted file sets
