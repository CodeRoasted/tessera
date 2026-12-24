# ADR-draft-32c1f8-13 — A file that a stranger writes is read in bounded time, leads no write out of the clone, and hides nothing

## 1. Context

Whoever opens a pull request chooses the bytes of every file in it: markdown, code, `.tessera/registries.toml`,
`.tessera/moves`, the names of files, and links in the place of folders. A reviewer, an agent and a CI job then run
`tessr` on that tree. A person who can push a ref of a Ledger chooses its lines too.

Three things went wrong, on small files, measured on 2026-12-24 on a loaded Linux machine:

| What the file did | An example | What came of it |
|---|---|---|
| it ended the command | 1,000 `>` on one line; an id of 5,000 digits; 3,000 nested arrays in TOML | `E-ENGINE-INTERNAL`, for `check` and for the brief of any other Entry |
| it held the command | 40 KB of `[a](b`; an exclude pattern of 12 stars beside a name of 60 letters | over 60 s for the first; no end for the second, and the engine held for every later command |
| it led a write away | `docs/adr` replaced by a link to a folder outside | `tessr mint` wrote there, exit 0, and the number was spent |

A fourth is silence: a Citation that no reader reads, as in a `.md` file with one NUL byte, or an answer that is empty
since its Ledger was never fetched.

## 2. Decision

### 2.1. One limit of nesting, and what stands beyond it is said

- **The limit is 32**, for every construct that nests in a file `tessr` reads:

  | Construct | Beyond 32 |
  |---|---|
  | block quotes and list items inside one another, in markdown | no further one is opened: the rest of the line is read as the text of a paragraph, and `check` refuses the file |
  | parentheses inside a link destination that `<` and `>` do not enclose | it is no link, and its text is read as text |
  | arrays and inline tables inside one another, and the dotted parts of one key, in TOML | the file does not parse |

- **`check` refuses a markdown file nested deeper, `E-CHECK-DEPTH`**, exit 1, by C4, once a file, at the first line
  that passes the limit. In a debt file it is an error, as `E-CHECK-CONFLICT` is, and no item of the ignore list accepts
  it. Text read as a paragraph shows more ids than a page would, but two backticks of two blocks can pair there and take
  out a Citation that a page shows. So the file is refused, not only read otherwise.
- **No other command stops at such a file.** `brief`, `find`, `resolve` and `mint` read it as said above.

### 2.2. Time and output linear in the file

- **The bound.** The processor time of each reader grows as the size of what it reads, whatever the bytes: for four
  times the bytes, at most eight times the time, where a linear reader takes four and a quadratic one sixteen. It holds
  for a markdown file, a file read whole, a TOML file, the Moves file, a Ledger's files. A markdown line costs at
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
| the argument of `resolve`, `brief` or another command | `E-RESOLVE-UNKNOWN`, with no id suggested in its place |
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
- a command that reads the Citation scope before it rewrites files or grants a number, such as `fix`, `sync`, `draft
  stop`, `registry move`, `registry migrate` or the first grant of a Registry, is refused with the error of `check`. It
  would leave a dead id in the file it did not read. A mint that reads no other file goes on;
- the commit hook refuses it too, in a file the commit does not touch: a finding that exits 2 is never old (ADR-8.2);
- nothing about the file is kept in the Derived index, so the next run reads it again.

### 2.6. No link leads a write out of the clone, and no Registry is reached through one

What leads out, and the refusal, are those of ADR-draft-32c1f8-1.2.1, which rules the files that Tessera names itself.
This section rules the folders that a command writes in, wherever their names come from.

- **A file that a command creates, replaces or deletes** is under that refusal where the folder it is in leads out.
  Where the system can open a folder without following a link, the file is then named from the folder so opened. No
  folder is made outside either.
- **In a folder that is a link inside the clone**, the command writes at the true path, and every path it prints, those
  of its `git add` line among them, is the true one.
- **A Registry is never reached through a link.** Git records a link as one name and lists no file below it. So an
  Entry written through `docs/adr`, a link to `docs/kept`, is at no path the Registry reads, and its number is lost.
  Each command that would write a document of that Registry is refused before it takes a number. Where the link leads
  out, it is the refusal above. Inside the clone it is `E-CONVERGE-PATH`, and its `next` names the folder to declare:
  `set path = "docs/kept"` in the Registry's storage table, and land that change.
- **For root, ADR-3 holds where it is stricter**: root follows no link, inside the clone either, and writes no hook
  outside it.

### 2.7. An empty answer never stands for a Ledger not read

`tessr find` fetches as `brief` does (ADR-26.2.8) when the clone holds no Ledger of a Registry the query reads. It then
answers from the registries it can read, and names the others. It is refused `E-CHECK-LEDGER` where it can read none
(ADR-36.2).

### 2.8. A markdown file with a NUL byte is a finding

Git calls a file binary when its first 8,000 bytes hold a NUL, and the Citation scope leaves out binary files (ADR-7.2).
One such byte in a file whose name ends in `.md` hides every Citation it holds, those of an Entry among them. So `check`
refuses it, `E-CHECK-BINARY`, exit 1, by C4, once a file, at the line of its first NUL.

- **It is judged where `E-CHECK-DEPTH` is.** A file that `citations.exclude` or `citations.history` matches gives no
  finding, one that `citations.debt` lists gives an error, and no item of the ignore list accepts it.
- **A markdown file saved as UTF-16 is one of them**, and its text reads as nothing today. The way out is to save it as
  UTF-8.
- **A link is none.** It holds no text of its own, and a file of the tree that it names is read under its own name.
- **Another name is none.** A file whose name does not say markdown can be binary for good reason.

### 2.9. No link stands in the place of a file that Tessera names itself

A pull request can link such a file to a secret inside the clone: an ignored `.env`, or the credential file that a CI
job writes there. So where one of the files of ADR-draft-32c1f8-1.2.1 is itself a link, it is refused as one that leads
out is, wherever the link leads.

- **Nothing else is asked**: neither whether git tracks the link or its target, nor whether git ignores it, nor who made
  the link. The file is opened with no link followed at its name.
- **The link between two files that `setup agents` manages stays** (ADR-draft-32c1f8-1.2.1), such as `CLAUDE.md`, a link
  to `AGENTS.md`.
- **A link in the place of a folder above the file** is followed inside the clone. The file at its end still bears the
  name that Tessera gave, which a secret does not.
- **The way out never names the target.** The `next` is to make the file one of the clone. A line that proposed to add
  the target would have an agent commit a secret.
- **What it does not hold off.** A CI job that writes a secret over a file that the pull request carries has given it to
  that pull request, with no link at all.

### 2.10. A knowledge folder in a git working tree is read through no link

A pull request can carry a knowledge folder whole, its `trust.toml` included, and that file says which files are read
unsigned. So the rule that a person writes the trust file holds nothing off there.

- **The rule.** Where the path of the folder, as it is given, lies in a git working tree, no link stands on that path
  below the top of the tree, nor in the place of the `trust.toml`, of a `*.kb.zip` or of a signature that is read there.
  It is so wherever the link leads, and whoever named the folder: `.tessera/kb`, `TESSR_KB_DIR`, `--kb` or `tessr kb
  merge`. A person who names a folder does not know the links that a pull request put in it.
- **The refusal** is that of ADR-draft-32c1f8-1.2.1. For the folder or its `trust.toml`, the command is refused. For a
  file or its signature, `tessr kb merge` is refused and writes nothing. The engine that serves the folder leaves that
  file out, serves the others, and names it among those it refused, as it does for every file it cannot use.
- **Outside a git working tree** links are followed. The person or the deployment made that folder, and a container
  platform mounts each file of a volume as a link.

## 3. Why

- **Why 32.** The deepest of 4,953 markdown files, of this repository and of ten public ones, nests 7 deep. The time of
  a line grows with the depth, so a limit of 100, which two common parsers of markdown take, costs three times as much:
  90 list items inside one another, then 120,000 empty lines, took 25 s to 50 s. GitHub's parser already limits the
  parentheses of a destination to 32. One number for all is one thing to know.
- **Why a refusal, and not a notice.** A depth no document needs, in a file that may hide a Citation, is for a person
  to look at. A notice would leave the check green.
- **Why no link at the file's own name, and not one to a tracked file.** Git can track a file in cipher that a filter
  puts in clear on the disk, and `setup agents` then copied the clear text into a file that `git add` takes. A question
  about the link alone fails too: after `git reset`, the link of a pull request stays in the working tree and git no
  longer tracks it.
- **Whom that refuses.** Of 735 public projects with an `AGENTS.md` or a `CLAUDE.md` at their root, read on 2026-12-24,
  102 link one to the other, which stays. 5 link one or both to another file of the clone, and none links one out of it.
  Followed, such a link had `setup agents` turn one text into several copies.
- **Why root is stricter about links.** Another account can change a link while root's command runs.
- **Why one file's failure is not swallowed.** `check` still exits 2, so no gate turns green on a file nobody read.
- **Why a NUL byte is a finding, and not a notice.** A notice leaves the check green, and a page of the hosting service
  may still show the text. None of 22,461 files named `.md`, of eleven public projects, holds one.

**What breaks if this is wrong.** A reader left out of section 2.2 lets one pull request hold a CI job until its time
limit. A write left out of section 2.6 puts a file where nobody looks for it.

## 4. Consequences

- A repository that nests deeper than 32 sees `check` refuse the file after it upgrades. None of the public files read
  for this record does.
- A markdown file saved as UTF-16 turns `check` red until it is saved as UTF-8, or excluded.
- A project whose `AGENTS.md` or `CLAUDE.md` is a link to another file puts the text in `AGENTS.md`, and makes the other
  names links to it, before `tessr setup agents` serves it.
- A configuration that is a link to another file of the clone is refused, by every command that reads the working tree.
- A knowledge folder in a git working tree holds the files themselves, copied or downloaded there.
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
- **Leaving a linked knowledge file out, with no word.** An answer would look whole while a part is missing.
- **Refusing links in every knowledge folder.** It would end every folder that a container platform mounts.
- **Following a link to a Registry's folder.** Two paths would then name one document, and the Ledger records one.
- **Refusing any link in a path that is written, for every account.** It would end the use that ADR-draft-32c1f8-1.3
  gives.

## 6. Acceptance criteria

- AC-draft-32c1f8-2 — A markdown file nested past 32 levels is refused at its line, and stops no other answer
- AC-draft-32c1f8-3 — Every reader's time is linear in the file it reads
- AC-draft-32c1f8-4 — A number of more than 4300 digits names no Entry, and fails no command
- AC-draft-32c1f8-5 — A failure to read one file is said at that file, and other answers go on
- AC-draft-32c1f8-6 — No command writes a file outside the clone through a link
- AC-draft-32c1f8-7 — A Registry whose storage is reached through a link is refused before a number, its next line naming the folder to declare
- AC-draft-32c1f8-8 — An id in underscores is a citation where markdown shows emphasis, and only there
- AC-draft-32c1f8-9 — tessr find fetches the ledgers a query lacks, and names each registry it could not read
- AC-draft-32c1f8-10 — A declared name in underscores cites its Entry where markdown shows emphasis, and only there
- AC-draft-32c1f8-11 — A markdown file that holds a NUL byte is a finding, not a file left unread
- AC-draft-32c1f8-14 — A file that Tessera names itself is never read through a link, inside the clone either
- AC-draft-32c1f8-15 — A knowledge folder in a git working tree is read through no link
