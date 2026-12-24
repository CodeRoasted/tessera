# ADR-draft-32c1f8-1 — A file that a stranger writes is read in bounded time, leads no write out of the clone, and hides nothing

## 1. Context

Whoever opens a pull request chooses the bytes of every file in it: markdown, code, `.tessera/registries.toml`,
`.tessera/moves`, the names of files, and links in the place of folders. A reviewer, an agent and a CI job then run
`tessr` on that tree. A person who can push a ref of a Ledger chooses its lines too.

Four things went wrong, on small files, measured on 2026-12-24 on a loaded Linux machine:

| What the file did | An example | What came of it |
|---|---|---|
| it ended the command | 1,000 `>` on one line; an id of 5,000 digits; 3,000 nested arrays in TOML | `E-ENGINE-INTERNAL`, for `check` and for the brief of any other Entry |
| it held the command | 40 KB of `[a](b`; an exclude pattern of 12 stars beside a name of 60 letters | over 60 s for the first; no end for the second, and the engine held for every later command |
| it led a write away | `docs/adr` replaced by a link to a folder outside | `tessr mint` wrote there, exit 0, and the number was spent |
| it copied a text in | `AGENTS.md` replaced by a link to a file outside | `tessr setup agents --edit AGENTS.md` wrote that text into the tree, and its `next:` line commits and pushes it |

A fifth is silence: a Citation that no reader reads, or an answer that is empty since its Ledger was never fetched.

## 2. Decision

### 2.1. One limit of nesting, and what stands beyond it is said

- **The limit is 32**, for every construct that nests in a file `tessr` reads:

  | Construct | Beyond 32 |
  |---|---|
  | block quotes and list items inside one another, in markdown | no further one is opened: the rest of the line is read as the text of a paragraph, and `check` refuses the file |
  | parentheses inside a link destination that `<` and `>` do not enclose | it is no link, and its text is read as text |
  | arrays and inline tables inside one another, and the dotted parts of one key, in TOML | the file does not parse |

- **`check` refuses a markdown file nested deeper, `E-CHECK-DEPTH`**, exit 1, by C4, once a file, at the first line
  that passes the limit. It is judged wherever `E-CHECK-CONFLICT` is, and no item of the ignore list accepts it. Text
  read as a paragraph shows more ids than a page would, but two backticks of two blocks can pair there and take out a
  Citation that a page shows. So the file is refused, not only read otherwise.
- **No other command stops at such a file.** `brief`, `find`, `resolve` and `mint` read it as said above.

### 2.2. Time and output linear in the file

- **The bound.** The processor time of each reader is at most proportional to the size of what it reads, whatever the
  bytes: a markdown file, a file read whole, a TOML file, the Moves file, a Ledger's files. A markdown line costs at
  most its length and its depth, which section 2.1 bounds.
- **A pattern** of the configuration is matched against a path in time bounded by the product of their lengths, with no
  backtracking.
- **The answer** is linear too. Several directives can take out one line. The first of them, in line and column order,
  lists what the line holds in `unread`. Each later one has `unread` empty and `same_as`, the `<line>:<column>` of the
  first. Its verdict is the one it would have alone (ADR-8.2).
- **A bound is no time limit.** A file of many megabytes takes its time, and nothing here cuts it.

### 2.3. A number too long names no Entry

A number of more than 4,300 digits, leading zeros left out, is the number of no Entry. Each reader gives the verdict it
has for a number never granted, or for a line it cannot read:

| Where it stands | What it is |
|---|---|
| a Citation | `E-CITE-UNKNOWN` |
| the heading or the file name of a candidate | no number: the file states none |
| a line of the Moves file | `E-MOVES-LINE` |
| a file of a Ledger | no Ledger commit: `E-ALLOC-REGRESSION` |
| an integer of a TOML file | the file does not parse |
| an option, such as `--n` of `tessr find` | the refusal of a value that does not parse, `E-FIND-RANGE` there |

### 2.4. A TOML file is read by one reader

Every TOML file that `tessr` reads goes through one function. It has one refusal for a file that does not parse,
`E-CONFIG-SYNTAX` where the file is Tessera's own, and the limits of sections 2.1 and 2.3 are part of it.

### 2.5. A failure to read one file is that file's

A reader can still hold a defect that nobody has met. Where one file of the Citation scope makes it fail:

- `check` gives `E-ENGINE-INTERNAL` at that file, `<path>:1:1`, exit 2, beside every other finding of the run: it cannot
  judge the tree, and it says which file stopped it;
- every other read goes on without the file, and says so: `notice[unread]` on standard error, naming the file, and
  `unread`, the list of such paths, in `--json`;
- a read whose answer is that file, such as the brief of the Entry it holds, is refused with the error of `check`;
- nothing about the file is kept in the Derived index, so the next run reads it again.

### 2.6. No link leads a command out of the clone

This is the rule that ADR-3 gives root, for every account and for each file of the working tree that a command
creates, replaces or deletes.

- **The folder.** The command resolves the links of the folders above the file. Where they lead outside the working
  tree, or into its git directory, the command is refused before it writes a file and before it takes a number:
  `E-ENGINE-UNREACHABLE`, `found` naming the link, and `next` `make <path> a folder of the clone, not a link, then run
  the command again`. Where the system can open a folder without following a link, the file is then named from the
  folder so opened. No folder is made outside either.
- **A link to a folder of the clone is followed**, except by root, which follows none. The command writes at the true
  path, and every path it prints, those of its `git add` line among them, is the true one.
- **The file itself.** A link in its place is replaced and never followed (ADR-3). But a command that reads the file to
  write it back, as `setup agents --edit`, `draft start` and `setup converge` do, would put the text of the target into
  the tree. So where that target is outside the working tree, the command is refused as above, `next` saying `a file of
  the clone`.
- **A hooks folder** below the working tree follows the rule. One that `core.hooksPath` names outside the clone is the
  account's own choice, which no pull request makes, and is written as before.
- **A Registry is never reached through a link.** Git records a link as one name and lists no file below it. So an
  Entry written through `docs/adr`, a link to `docs/kept`, is at no path the Registry reads, and its number is lost.
  Each command that would write a document of that Registry is refused before it takes a number. Outside the clone it is
  the refusal above. Inside, it is `E-CONVERGE-PATH`, and its `next` names the folder to declare: `set path =
  "docs/kept"` in the Registry's storage table, and land that change.

### 2.7. An empty answer never stands for a Ledger not fetched

`tessr find` fetches as `brief` does (ADR-26.2.8) when the clone holds no Ledger of a Registry the query reads, and is
refused `E-CHECK-LEDGER` where that fetch brings none (ADR-36.2).

## 3. Why

- **Why 32.** The deepest of 4,953 markdown files, of this repository and of ten public ones, nests 7 deep. The time of
  a line grows with the depth, so a limit of 100, which two common parsers of markdown take, costs three times as much:
  90 list items inside one another, then 120,000 empty lines, took 25 s to 50 s. GitHub's parser already limits the
  parentheses of a destination to 32. One number for all is one thing to know.
- **Why a refusal, and not a notice.** A depth no document needs, in a file that may hide a Citation, is for a person
  to look at. A notice would leave the check green.
- **Why the rule of links stops at the edge of the clone.** Some repositories keep `.claude/skills` as a link to a
  folder that several agents share. Refusing every link would end a use that harms nobody. Root is stricter since
  another account can change the link while root's command runs.
- **Why one file's failure is not swallowed.** `check` still exits 2, so no gate turns green on a file nobody read.

**What breaks if this is wrong.** A reader left out of section 2.2 lets one pull request hold a CI job until its time
limit. A write left out of section 2.6 puts a file, or a secret, where nobody looks for it.

## 4. Consequences

- A repository that nests deeper than 32 sees `check` refuse the file after it upgrades. None of the public files read
  for this record does.
- The brief of an Entry no longer depends on the health of every other file.
- A project whose Registry folder is a link declares the true folder once. Its numbers and its citations stay.
- A number with a very long run of digits costs no reader a failure, and names nothing.
- The way out for a file whose text should cite nothing stays `citations.exclude`.

## 5. Alternatives rejected

- **A time limit for each file.** The verdict would then depend on the machine and on its load, and two runs of one
  tree could differ.
- **A limit on the size of a file or of a line.** Generated files have long lines, and a limit would leave citations
  unread for no fault of theirs.
- **Reading any depth.** The time of a line grows with its depth, so a file of `n` bytes could cost `n` squared.
- **Following a link to a Registry's folder.** Two paths would then name one document, and the Ledger records one.
- **Refusing any link in a path that is written, for every account.** Section 3 gives the use it would end.
- **Reading a file through a link and marking the text as foreign.** The text would still be in a commit.

## 6. Acceptance criteria

- AC-draft-32c1f8-2 — A markdown file nested past 32 levels is refused at its line, and stops no other answer
- AC-draft-32c1f8-3 — Every reader's time is linear in the file it reads
- AC-draft-32c1f8-4 — A number of more than 4300 digits names no Entry, and fails no command
- AC-draft-32c1f8-5 — A failure to read one file is said at that file, and other answers go on
- AC-draft-32c1f8-6 — No command writes, or copies in, a file outside the clone through a link
- AC-draft-32c1f8-7 — A Registry whose storage is reached through a link is refused before a number, its next line naming the folder to declare
- AC-draft-32c1f8-8 — An id in underscores is a citation where markdown shows emphasis, and only there
- AC-draft-32c1f8-9 — tessr find fetches the ledgers a query lacks, and refuses rather than answer without them
