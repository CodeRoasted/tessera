# ADR-draft-77aa66-1 — The first minute: init reads names before documents, says the fact that decided its answer, and links are checked with no Registry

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

### 2.1. One answer, and the fact that decided it

`tessr init` with no configuration in the working tree gives one answer before its first question. Three bars decide it,
and no other: **three** documents, **half**, **one in ten**. Every line that a bar decided prints the count and the bar.

| Answer | When | Enter |
|---|---|---|
| **yes**, `tessr fits <folder>` | a folder passes the three points of section 2.2 | declares it |
| **no**, `tessr is not for these documents as they stand` | none passes, and one of the four facts of section 2.3 holds | writes nothing |
| **choose**, `tessr can hold <folder>, and Enter does not declare it` | otherwise | writes nothing |

**The words used.**

- A **document** is a tracked file ending in `.md`, `.markdown`, `.rst`, `.adoc`, `.asciidoc`, `.org` or `.txt`, no part of
  its path starting with a dot. Its name is the file's, or its folder's when the file is a `README`, an `index` or a `spec`.
- A document is **numbered** when its name holds a digit and no date (`2021-09-19`, `2021-09`).
- The **formats held** are those a Registry of this build may hold: `.md` alone until another is decided. Every rule and
  every message below that speaks of a format takes this one list, so a format added to it is counted, read and named with no change here.
- A numbered document is **read** when its format is held and a template that detection tries, section 2.7's included,
  numbers its name. A **numbered folder** is one in which two documents or more are read, with two numbers or more.

**What it opens.** Names alone decide between **no** and **choose**. `init` opens documents, to look for a **yes**, only when the
tree holds a numbered folder, a recognised one, or a file named like a recognised one, such as `docs/roadmap.md`
(ADR-26.2.26.3, whose proposal counts as a **yes**). It then reads every document of a format held.

### 2.2. Yes: the three points

1. **The prefix is known.** The folder's name is recognised, or its file names state one prefix, or its links bind one
   (ADR-26.2.26.2). A link of a file to itself, by a fragment alone or by its own path, is no evidence, for a prefix or
   against one, here and wherever a prefix is read. A token in prose is no such proof: it may name another body's document of the same number.
2. **The numbers are the documents' own.** The folder's name is recognised, or its file names state the prefix of a recognised
   kind, as `adr-001-x.md` states `ADR`, or three of its documents have a title that
   opens with their number, or links name three of them by it, under the folder's prefix.
3. **Half of the numbers between its lowest and its highest are used.** A folder that holds `README.md` alone has no
   number, and passes.

A prefix that no recognised kind has, as `SEC` in `sec-001-x.md`, is known and proves nothing: pages carry such names too. The
line then holds `file names that state ADR` where it would hold `a folder name tessr knows`.

`adrs`, `architecture-decision-record`, `architecture-decision-records` and `architecture-decisions` are recognised, each as
`adr`. A folder whose one document is `index.md` or `_index.md` is not recognised, whatever its name: that is a page. A
recognised folder that holds documents beside its `README.md`, none of them read, fails: its pages show no number, and a name is no
proof of one. It is no numbered folder, so it is never the one `nearest:` names. It prints one line of its own, under every answer: `docs/design has a name tessr knows and holds 10
documents, none numbered in a way tessr reads`. Enter leaves it, and its path declares it. A folder that holds `README.md` alone is an empty
collection, and passes. The records at the repository root meet the same
three points.

```
tessr fits docs/architecture: 62 numbered documents; 61 titled with their number, 48 linked by it as ADR (3 are enough); 60 of the 75 numbers from 2 to 76 used (half is enough).
```

The first line has these forms, and no other. The proofs stand in this order, a count of 0 left out, and `(3 are enough)`
prints when one of the two counts is 3 or more:

- A recognised name: `tessr fits docs/decisions: 2 numbered documents; a folder name tessr knows; 2 of the 2 numbers from 1
  to 2 used (half is enough).` With counts: `…; a folder name tessr knows, 36 titled with their number, 2 linked by it as
  ADR (3 are enough); …`.
- A recognised name over `README.md` alone: `tessr fits docs/decisions: a folder name tessr knows, and no numbered document
  yet.`
- The repository root, here and in section 2.4, is written `the repository root`: `tessr fits the repository root: 17 numbered
  documents; …`.
- One document (ADR-26.2.26.3): `tessr fits docs/roadmap.md: a document cited by section; 40 labelled headings, 40 links into
  them.`

One line prints for each folder that passes, in the byte order of their paths.

### 2.3. No: the four facts

The first that holds is the one printed, after `tessr is not for these documents as they stand: `:

| Fact | Words |
|---|---|
| Fewer than one document in ten is numbered | `15 of 1037 have a number in their names (one in ten is needed).` |
| Half of the numbered ones are in a format not held | `753 numbered files ending in .rst, a format tessr does not read as documents (peps/pep-0001.rst …), of 753 numbered (half is too many).` |
| Half of the numbered ones have a name no template reads | `225 of 225 numbered names have a form tessr cannot read (5.0/en/0x10-V1-Encoding-and-Sanitization.md …; half is too many).` |
| Of the documents read, one in ten or more is a repeat | `167 numbered documents share 26 numbers, so a number does not name one document (one repeat in ten is too many).` |

**The repeats** are the documents read less the distinct numbers they state, a number counted with the text before it: two
documents of one number are one repeat, three are two. The fact holds with one repeat or more, once ten times the
repeats reach the documents read, so exactly one in ten is a no, as the line says. Its two counts are all the documents read, and
those distinct numbers. The other bars of this section are met at their own value too: exactly one in ten is numbered
enough, and exactly half is too many. The whole text, its counts being the tree's:

```
tessr is not for these documents as they stand: 15 of 1037 have a number in their names (one in ten is needed).
  nearest: content/en/_common, 4 numbered documents: 0 titled with their number, 0 linked by it (3 are needed)
  not read: the inside of a data file or of a table, so not a number that stands there
Two parts of tessr work here all the same:
  adr     begin decision records in docs/adr: each gets a number that no other branch can take
  links   refuse a commit that adds a dead relative link or a merge conflict to a .md file, and number nothing.
          A link that starts with / is judged as a path of the repository. A file that holds a dead link today is kept
          as debt: its dead links are counted and never refuse a commit.
Type adr, links, or a folder to declare; Enter writes nothing [nothing]
```

`nearest:` is the numbered folder with the most documents read, the first in the byte order of its path when several hold
as many, and each point of section 2.2 it lacks, or `nearest:
none`. A folder named like a recognised one that holds a page alone is named too: `a/adr has a name tessr knows and holds
one page, index.md`. Enter prints `nothing written` and the written form of each answer, on one line:

```
next: to begin decision records: mkdir -p docs/adr && tessr setup declare docs/adr; to check links alone: tessr init --links; to declare a folder, with a prefix such as ADR: tessr setup declare <folder> --prefix <PREFIX>
```

**When `adr` is not offered.** The tree already holds decision records, numbered or not, when one of these is true: a folder recognised
as `adr` or `decisions` holds a document beside its `README.md`; or a folder, or the root, has the prefix `ADR` by its file names or
its links. The line `adr`, the word in the question and the first clause of the `next:` are then left out, and that folder's path is the way to
declare it. So `init` drafts no empty Registry of records beside records
that these conditions show. **The limit**: records under another folder name, in a format not held or in a hidden folder, whose names and links do not say
`ADR`, are not seen, and `adr` is offered beside them.

**A word is a folder first.** Where the tree holds a folder named `adr` or `links` at its root, the word typed is that folder, and the offer of that word
is left out. For `links`, the `next:` still names `tessr init --links`. With one offer left, the header reads `One part of tessr works here all the same:` and the question
`Type links, or a folder to declare; Enter writes nothing [nothing]`. With none, there is no header, and the question starts `Type a folder to declare;`.

**The `next:` names the folder.** On a **no** and a **choose**, its last clause is the command that declares the folder of `nearest:`, whole: `to declare cr: tessr
setup declare cr --key cr --prefix CR`, the prefix the known one, or `<PREFIX>` where none is. The form with `<folder>` prints only where `nearest:` is `none`. For the repository
root, the command is `tessr setup declare .`, or the `git mv` route of ADR-26.2.21 where its names state two prefixes.

### 2.4. Choose: a folder can be held, and something is missing

The folder named is the one `nearest:` would name. One line follows for each point of section 2.2 it fails, then one when
other folders hold numbered documents too:

```
tessr can hold design, and Enter does not declare it:
  89 of the 73557 numbers from 2775 to 76331 are used (half is needed). Numbers so far apart are most often given elsewhere, by an issue or a pull request. tessr mint would give 76332, and that source may give it to another document.
```

- `0 titled with their number, 2 linked by it (3 are needed): too few documents state their number, or are linked by it.`
- `no folder name, file name or link gives their prefix.` Where links give one and it is barred (ADR-26.2.26.2), the line says why instead, naming the first
  link in byte order of its file: `links disagree on their prefix: teps/0090-matrix.md:12 names a file of another number as TEP.`, `links disagree on
  their prefix: they give ADR and REC.`, or `links disagree on their prefix: they give KEP to 2 folders.`
- `it holds 139 of the 695 numbered documents read. A registry holds one folder: tessr would call every other number unknown.`

The lines from `Two parts` to the question of section 2.3 follow, with the same `next:`.

### 2.5. The questions, and the doors

**The order.** The answer comes first. The project's name, its Scope and the remote are asked only when something is to be
written, just before the first key.

- **yes**: each folder that passes, `[Y/n]`, with its key, prefix and title; a second numbering (ADR-26.2.21); `Declare
  another folder? Its path, or Enter for none [none]`, only where another numbered folder exists, asked again after each
  path; the history question (section 2.8); the debt.
- **no** and **choose**: the one question above. `adr` drafts `adr` at `docs/adr`. A path is declared with its key, prefix
  and title, its history and its debt. A path that `tessr setup declare` refuses is refused in its words, and the question
  comes again.

On a **yes**, each numbered folder left undeclared keeps its `not declared:` line, whose command declares it. On a **no** and a **choose** no such
line prints: the `next:` names the one folder, and `--json` lists them all in `proposals`. Leaving a folder out of every
judgement is written in `citations.exclude`. Judging it as it stands is what happens with no answer.

| | yes | choose, no |
|---|---|---|
| terminal | asks | asks; Enter: `nothing written`, the `next:` above, exit 0 |
| `--defaults` | drafts the folders that pass | `E-INIT-EMPTY`, its message the first line, that `next:`, exit 1 |
| `--plan` | the answer, then the plan of ADR-26.2.23 | the answer, `init would ask, and this plan takes the default in brackets:` and the question, `would write nothing`, that `next:`, exit 0 |
| no terminal, or `--json` alone | `E-INIT-ASK`, as today, exit 1 | `E-INIT-ASK`, its message the first line, that `next:`, exit 1 |
| `--links` | asks nothing, writes the file of section 2.6, exit 0 | the same |

`--json` holds `"verdict"`: `{"answer", "fact", "folder", "counts", "lines"}`. `fact` is `few`, `format`, `name` or `repeat`
on a **no**, the first of `range`, `own`, `prefix` that fails on a **choose**, `folders` when none does, and null on a **yes**. `lines` is the text
printed before the question.

- **`folder`** is the path of the folder that the first line names, or on a **no** the one `nearest:` names: `.` for the
  repository root, the file's path for one document, null for none.
- **`counts`** always holds six integers over the tree: `documents`, `numbered`, `format` (numbered, in a format not held),
  `name` (numbered, in a format held, by a name no template reads), `read`, and `numbers` (the distinct ones among them). Six more describe
  `folder`, each null when it is null or one document: `held` (its documents read), `used` (their distinct numbers),
  `lowest`, `highest`, `titled` and `linked`.

`--links` with `--preset` or `--defaults` is `E-CLI-USAGE`. Beside a configuration it is `E-INIT-EXISTS`.

### 2.6. Links with no Registry

```
[links]
alone = true
```

- **Written** by hand, by `links` at the question or by `tessr init --links`: the same bytes, `schema`, `[project]`,
  `[allocator]`, `[links]`, and `citations.debt` with every file that holds a finding. No question is asked about the debt.
  The count is printed, `debt: 87 findings in 12 of 153 .md files`, before the `next:`. `--plan` prints it and writes nothing.
- **Valid only with no `[registries]`, `[global]` or `[scopes]`.** Beside one, it is refused `E-CONFIG-SEMANTIC`, its
  `next:` dropping the key. A configuration with neither a Registry nor the key is refused as today, so a table deleted by
  mistake never turns the check off. The schema in force takes the key (ADR-1.2).
- **What it promises.** `tessr check`, the hooks and the pull request check judge each tracked `.md` file for
  `E-LINK-TARGET`, `E-LINK-ANCHOR` and `E-CHECK-CONFLICT`, by the rules of ADR-8.2. The verdict line ends `(links alone:
  no registry is declared, so no id is judged)`. It grants nothing, creates no Ledger and writes no ref.
- **What it does not.** It judges no id, no absolute URL and no file of another ending, `.markdown`
  included, as `tessr check` does everywhere. The offer and the count say `.md` for that reason. It reads `/x/` as a path, right or wrong on the site.
- **The second `init`** validates, installs the hooks and ends `nothing left to run`. It does not name `tessr setup
  agents`, whose text teaches to mint. `tessr setup clear` removes the file as any other.
- **It ends by a declaration.** `tessr setup declare` removes `alone` in the diff that declares the first Registry. That
  removal is the one change of `[links]` that a declaration may carry (ADR-8.2). Until then `tessr mint` and `tessr adopt`
  refuse, their `next:` the declaration.

### 2.7. Detection reads the text the names share, and an adoption refuses a number that is not the name's

- **The shared text is a template.** After its twelve templates, detection tries the text that the most names of the folder
  share before their number, when it starts with a letter: `SA{n}.md`, `MASTG-TECH-{n:04}.md`, each with and without
  `-{title}`, under the choice rule of UGD-2.
- **`E-ADOPT-NAME-NUMBER` covers one case more** (ADR-5.2). A name that no template numbers, and that
  holds the Registry's prefix, in its own case and followed by digits, directly or after one separator, states that
  number. A separator is `-`, `_` or a space, as in the rule on another numbering. The prefix must follow one or start the
  name, and the digits must be followed by one or end it, `.md` left out: `0x15-V6-Authentication.md` states 6 under `V`, and `MASTG-TECH-0058.md` states 58 under `TECH`.
  The code, the refusal of the folder as of the path, and the ways out of its `next:` are those built. `v2-plan.md` and
  `notes-on-adr-3.md` still state nothing. The refusal reads the name alone, so the shared text, which reads a folder, is
  no part of it: it is what `tessr setup declare` proposes, and what the `next:` offers.
- **An id of another numbering** keeps its rule whole: withheld from the folder, adopted by its own path.
- **A title never decides.** Where a root title states another number than the name, the plan says so, `the title states 12:
  <path>`, and the name's number is given (RUL-12).
- **A folder numbered in a format not held is refused.** `tessr setup declare`, with and without `--plan`, writes nothing
  and refuses a folder that holds two numbered files or more of such a format, itself or in folders named by a number, and
  no document of a format held but a `README.md`: `tessr: error[E-DECLARE-FORMAT]: peps: the folder's numbered files are in
  a format tessr does not read as documents; expected numbered files ending in .md, found 749 ending in .rst (pep-0001.rst
  …)`. The file named is the first in byte order, its path read from the folder declared: `1/README.org` for `jep`. Its `next:` is `if they are the documents to number, give them a name ending in .md; if not, name the folder that
  holds them: tessr setup declare <folder> --prefix <PREFIX>`. Both lines name every format held. The formats counted here as not held
  are those of `.markdown`, `.rst`, `.adoc`, `.asciidoc`, `.org`, `.txt`, `.textile` and `.html` that no Registry of the build may hold.

- **No grant gives a number that a file states and does not hold.** Every grant passes over such a number: a mint's, a validated draft's, the
  adoption of a file with no number, each at each attempt. It takes the next number that no such file states, and names what it passed over, one
  line for each: `passed over PEP-10: peps/pep-0010.rst states it`. The files are those under the storage path, in the working tree or in the default
  branch's commit last fetched, tracked by git or not, whose ending is `.md`, `.markdown`, `.rst`, `.adoc`, `.asciidoc`, `.txt`, `.org`, `.textile` or `.html`, in capitals or not, and is not the Registry's.
  The number is the one the name states under the Registry's template, or under a shape that `tessr setup detect` tries for its prefix, read with the file's own
  ending. A name that a date leads states none. The number stays free for its file. So a folder of `.rst` files with one `notes.md` is
  declared, and its first mint takes the number after theirs. The rule holds in every Registry, declared by hand or not.
  **A file of the Registry's own format counts too** when `E-ADOPT-NAME-NUMBER` would refuse it: the number passed over is the one that refusal names, by the
  same reading, so a mint never gives what an adoption has just read. `ADR-4-x.md` beside `0001-a.md` to `0003-c.md` leaves 4 free, and the mint gives 5. Once the file is
  excluded, renamed to a name that states nothing, or adopted, it passes nothing over. **The limit**: other endings (`.mdx`, `.tex`, `.pdf`), names no shape reads
  (`4.rst`, `0004_x.rst`), and files in a folder for each record or in another folder below the storage are not seen. The record on reStructuredText and AsciiDoc states
  the same rule, in these words: where both land, it is stated there, and here by a Citation.

### 2.8. What history changes is said before the draft lands

For each folder to be declared, `init` makes the history read of ADR-26.2.19 before it writes.

- **A number given twice is asked**: `SE-50, SE-87 and 4 more named another document in the past. Let each name the
  document that holds it today? [Y/n]`. A yes writes `reused` as `--reused` does, and `--defaults` takes it. A no leaves
  the folder undeclared, with its `history:` line. When no other folder is declared, `init` then ends as it does when every
  folder is declined: `nothing declared`, today's `next:`, no file, exit 0. This replaces the refusal that ADR-26.2.19 decides for `init`.
- **A next number set by a deleted file is said, never asked.** After the draft: `history: the next number will be SE-832,
  not SE-576: proposals/0831-substring-affordances.md, deleted on 2017-07-18, stated 831. A later horizon would free it, and
  every number deleted before it, in every registry. To see them all: tessr setup horizon <commit> --plan`. The commit is
  the one of the Default branch's first-parent history that deleted the file. One such line prints for each folder. `init`
  moves no Horizon, so no answer to it frees a number.
- **A shallow clone** is told `history: not read, this clone is shallow: git fetch --unshallow`, and drafts as today.
  Before a first commit there is no history, and nothing prints.

### 2.9. What a run builds

The whole draft, its judgement included, is built twice in a run that ends in a draft: once after the last title, once to write. The first gives
every question that follows, those of history and those of debt, in one answer. The terminal asks them in order, checks each word, leaves out a debt question that an
earlier pattern covers, as today, and sends the answers together. One case builds it again: a `no` to a history question, which leaves a folder out. No answer is kept in the
engine between two requests, so a tree that changes meanwhile is read as it is when the draft is written: a finding it gained is not asked again, and is
printed as the `next:` of `tessr check` would.

## 3. Why

- **One sentence, one fact, one bar.** A maintainer one file under a bar learns it from the line that sends him away. An
  agent reads the same in `fact` and `counts`.
- **Evidence in the documents, not in the folder's name.** Decision records state their number in their title, or are
  linked by it. Pages in an order do neither. On the thirty, the rule declares six folders, all right.
- **Tokens in prose do not count for Enter.** In one of the thirty, 44 ids of another body all fall among the 75 numbers of
  a folder, and would have given it that body's prefix, for good.
- **A number given elsewhere is the one case where a right adoption makes a wrong mint.** `init` cannot know who gives
  the numbers. It can see that most of them are missing.
- **A name proves a kind, never a number.** A folder `docs/design` of named pages would be `DN` for good, and each new page
  refused until it takes a number.
- **The key `alone` is written, not inferred.** An empty configuration that checks nothing and prints green is the
  worst answer a gate can give.
- **The refusal of a wrong number stands at the grant**, because an adopted number is never taken back.
- **The Horizon stays out of the questions.** It is one for the repository, so a yes about 831 would free number 40 of
  another folder as well.

## 4. Consequences

- A repository that holds a configuration is asked nothing new and its check is no slower. Its `adopt`, the adoption by its
  hook and its `setup detect` change by section 2.7: a name that states a number beside the Registry's own
  prefix is refused where it took the counter's next number, and detection proposes templates it did not.
- A recognised folder of named documents, none numbered, is no longer drafted by Enter or by `--defaults`. `tessr setup declare`
  declares it as before.
- A new project that wants decision records types `adr` where it pressed Enter.
- A folder of few numbers with wide gaps, such as 21 and 102, is no longer declared by Enter, whatever its name. Nor are
  the records at the root whose numbers are far apart. A key that says who gives the numbers would let Enter declare them.
- **What breaks if this is wrong.** A false **no** sends away records that Tessera suits, in a folder of another name, not
  titled or linked by their numbers. `nearest:` names their folder and what it lacks only when it is the largest.
- The three bars were chosen on the same thirty projects that show them right.

## 5. Alternatives rejected

- **Better words over the same decisions**: the traps and the unread folders stay, and Enter stays wrong.
- **Every numbered folder declared by Enter, to be sorted later**: on the thirty it declares 30 folders that hold no
  records, each with a prefix that is for good.
- **An answer "in part" over documents no Registry can hold**: a promise of nothing.
- **Six bars and seven reasons**, series, places in an order and editions told apart: right on the same projects, and
  nobody could foretell the answer.
- **A score of fit**: a number nobody can check, in place of a count and a file name.
- **`tessr check` with no configuration at all**: a typo in a path would then read as a green check.
- **A name judged by its neighbours**, withheld once three share its lead: a file's status would change when another file
  is added (ADR-5.2).
- **A question that moves the Horizon**: it frees numbers its words do not name.

## 6. Acceptance criteria

- AC-draft-77aa66-2 — tessr init reads names alone, and opens documents only where the tree holds a numbered folder, a recognised one or a recognised file name
- AC-draft-77aa66-3 — Where no folder can be held as it stands, tessr init says so with one fact, its count and its bar, and keeps two ways open: decision records and links alone
- AC-draft-77aa66-4 — Where a folder can be held and Enter does not declare it, tessr init names the folder and each point it lacks, with its count and its bar
- AC-draft-77aa66-5 — Enter declares a folder only where its prefix is known, its numbers are shown to be its documents' own, and half of the numbers in its range are used
- AC-draft-77aa66-6 — Every door of tessr init gives one answer in one order of questions, and never asks for a name before something is to be written
- AC-draft-77aa66-7 — A configuration that declares no Registry and says links.alone = true is valid, and tessr check judges links and conflict markers under it
- AC-draft-77aa66-8 — A repository that checks links alone holds no Ledger and grants no number, and declaring a Registry ends that state in one diff
- AC-draft-77aa66-9 — No adoption gives a file a number other than the one its name states beside the prefix, with or without a folder's other files
- AC-draft-77aa66-10 — Detection proposes a template with the text the file names share, and setup declare refuses a folder whose numbered documents are in a format no Registry holds
- AC-draft-77aa66-11 — tessr init asks about each number history gave to two documents, and says, without asking, which deleted file sets the next number
