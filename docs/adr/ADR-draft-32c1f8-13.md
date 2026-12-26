# ADR-draft-32c1f8-13 — A file that a stranger writes is read in bounded time, leads no write out of the clone, and hides nothing

## 1. Context

Whoever opens a pull request chooses the bytes of every file in it: markdown, code, `.tessera/registries.toml`,
`.tessera/moves`, the names of files, links in the place of folders, and the messages and dates of its commits. A
reviewer, an agent and a CI job then run `tessr` on that tree. A person who can push a ref of a Ledger chooses its lines
too.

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
  | block quotes and list items inside one another, in markdown | no further one is opened: the rest of the line is read as the text of a paragraph |
  | parentheses inside a link destination that `<` and `>` do not enclose | it is no link, and its text is read as text |
  | images inside the text of one another | counted from the innermost, each one past the 32nd is no image and no link, and its text is read as text |
  | arrays and inline tables inside one another, and the dotted parts of one key, in TOML | the file does not parse |
  | arrays and objects inside one another, in the JSON of a Knowledge base file | the file cannot be read (section 2.9) |

- **`check` refuses a markdown file that passes any of the three limits of markdown, `E-CHECK-DEPTH`**, exit 1, by C4,
  once a file, at the first line that passes one: for an image or a link, the line where it begins. A destination passes
  as soon as a 33rd parenthesis opens inside 32, closed or not. In a debt file it is an error, as `E-CHECK-CONFLICT` is,
  and no item of the ignore list accepts it. What is read as text shows more ids than a page would, but a backtick there
  can pair with a later one and take out a Citation that a page shows. So the file is refused, not only read otherwise.
- **No other command stops at such a file.** `brief`, `find`, `resolve` and `mint` read it as said above.

### 2.2. Time and output linear in the file

- **The bound.** The processor time of each reader grows as the size of what it reads, whatever the bytes: for four
  times the bytes, at most eight times the time, where a linear reader takes four and a quadratic one sixteen. It holds
  for a markdown file, a file read whole, a TOML file, the Moves file, a Ledger's files. A markdown line costs at
  most its length and its depth, which section 2.1 bounds.
- **A pattern** of the configuration is matched against a path in time bounded by the product of their lengths, with no
  backtracking. So is a list of patterns. The paths of a storage's `include` are each matched against the patterns of
  its `exclude`, so that pair costs the product of the two lists, and the eight times above do not hold for it.
- **The answer** is linear too. What several items of one answer would each say of one line, the first of them says, in
  line and column order. Each later one has `same_as`, the `<line>:<column>` of the first in the same file.
  - **The directives that take out one line**: the later ones have `unread` empty, and each has the verdict it would
    have alone (ADR-8.2).
  - **The names cited on one line**, in the previews of an act on names (ADR-23.2.2), whether they are of one name or of
    several: the later ones have `text` null. The terminal prints each line as before.
  - An `E-MOVES-CONFLICT` names five other lines at most (ADR-6.2).
  - **Of the registries on one path, or that list one file in `include`**, each after the first, in key order, is
    refused once, naming the first. The first alone is compared with the other paths.
- **An Address is bounded**, since each section below a heading repeats its slug, and each node below a label repeats
  the label. In an Address, a slug of more than 255 characters is its first 255, less a `-` at their end. Digits alone
  take an `h` in front, within the 255. The suffix of a repeated slug comes after, so two headings that differ only past
  the cut are as two equal titles. A declared label of more than 255 characters is no label. The `#anchor` that a link
  names keeps the whole slug.
- **What git gives of a branch** is under the same bound: the message of a commit, in its size, and the text of a squash
  (ADR-6.2), in its size and in the commits it names.
- **The git processes of a squash** do not grow with the commits it lists, only with its heads, which are 32 at most. A
  head is a commit listed that is the parent of no other one listed, and git gives one for each branch squashed. Past
  32, none is judged and no exit code changes. `check` and the hooks print `tessr: notice[squash]: this squash takes <n>
  separate works, more than 32: neither the citations it moved nor the documents of its numbers are checked against
  them`, then `  next: ask for each branch that you squashed: tessr check --tree staged --was <branch>`.
- **No number of files stops a command.** Names of files whose number a branch decides go to git on its standard input,
  or are not given to it. They never stand on a command line, whose length the system bounds.
- **The commits that the clone does not hold** are named in their notice (ADR-6.2) five at most, then `and <n> more`.
- **A bound is no time limit.** A file of many megabytes takes its time, and nothing here cuts it.

### 2.3. A number too long names no Entry

A number of more than 4,300 digits, leading zeros left out, is the number of no Entry. Each reader gives the verdict it
has for a number never granted, or for a line it cannot read:

| Where it stands | What it is |
|---|---|
| a Citation | `E-CITE-UNKNOWN`, or `E-CITE-NAME-NUMBER` under the prefix of the Global registry |
| the argument of `resolve` or `brief` | `E-RESOLVE-UNKNOWN`, with no id suggested in its place; padded, under the `strict` cite policy, `E-RESOLVE-ADDRESS` (AC-375) |
| the argument of another command | its answer for an id never granted, such as `E-RETIRE-STATE` of `retire` |
| the heading or the file name of a candidate | no number: the file states none |
| a line of the Moves file | `E-MOVES-LINE` |
| a file of a Ledger | no Ledger commit: `E-ALLOC-REGRESSION` |
| an integer of a TOML file | the file does not parse |
| an integer in the JSON of a Knowledge base file | the file cannot be read (section 2.9) |
| the date of a commit | the date 0, 1970-01-01, as git shows one that it cannot hold: it shortens no reading, and the parents of the commit are read as those of any other |
| an option, such as `--n` of `tessr find` | the refusal of a value that does not parse, `E-FIND-RANGE` there |

**Two more things that a person can write by hand** in a commit end no command either: a file of a Ledger that is not
UTF-8, and a date that is no day of the calendar, past the year 9999 for one.

- **At the head of a Ledger**, such a file, or such a date of the person who signed the commit, makes it no Ledger
  commit: `E-ALLOC-REGRESSION`.
- **In an older commit of a Ledger**, below a sound head, the text is read with replacement characters, and such a date
  gives neither a signer nor a day. The Ledger keeps that commit for good, so a refusal would have no way out.
- **A floor that is not UTF-8** is no floor commit: it stops only what writes under its prefix (ADR-13.2).
- **The `start` of a clear's witness** that is no commit id is `E-CHECK-START` (ADR-6.2).
- **The date of any other commit** that is no day is the date 0, as above.

### 2.4. A TOML file is read by one reader

Every TOML file that `tessr` reads goes through one function. It has one refusal for a file that does not parse,
`E-CONFIG-SYNTAX` where the file is Tessera's own, and the limits of sections 2.1 and 2.3 are part of it. A value of
another type than its key takes, anywhere in `.tessera/registries.toml`, is `E-CONFIG-SCHEMA` at that key. So is a
string that holds a control character (Unicode's Cc) other than a tab, a line feed or a carriage return. In a string
that names something for git or for the disk, or that is matched against such a name, those three are refused too. A
stricter rule of a key stands, such as that of a title (UGD-15.7).

### 2.5. A failure to read one file is that file's

A reader can still hold a defect that nobody has met. Where one file of the Citation scope of the Judged tree makes it
fail:

- `check` gives `E-ENGINE-INTERNAL` at that file, `<path>:1:1`, exit 2, beside every other finding of the run: it cannot
  judge the tree, and it says which file stopped it;
- every other read goes on without the file, the Prompt hint and the hooks included, and says so: `tessr:
  notice[unread]: <path>: <reason>; this answer leaves it out` on standard error, `<reason>` being the error, and in
  `--json` an item of `unread_files`, `{"path", "commit", "reason"}`, its `commit` null;
- a read whose answer is that file, such as the brief of the Entry it holds, is refused with the error of `check`;
- a command that reads the Citation scope before it rewrites files or grants a number, such as `fix`, `sync`, `draft
  stop`, `registry move`, `registry migrate`, `setup detect` or the first mint of a Registry that holds no number, is
  refused with the error of `check`. It would leave a dead id in the file it did not read. So are `fix name` and each
  act on a name, its mint first, since the act records how many citations the name has (ADR-23.2.4). A mint that reads
  no other file goes on;
- no item of `citations.debt` or of the ignore list is stale for that file: nobody read whether its findings are gone;
- the commit hook refuses it too, in a file the commit does not touch: a finding that exits 2 is never old (ADR-8.2);
- nothing about the file is kept in the Derived index, so the next run reads it again.

**An older version of a file** is one that the Judged tree does not hold: that of an old tip, of a base or of a landed
commit, of a document, of a File registry's file or of the names file. Nobody can edit history, so one that makes a
reader fail refuses no command and changes no exit code. A file at the tip of a foreign Scope is judged as one, its path
written `<scope>::<path>`.

- **It is never left out in silence.** Every command that reads it, `check` and the hooks included, prints `tessr:
  notice[unread]: <path> at <commit12>: <reason>; what it would have shown is not checked`, and `unread_files` has its
  item, `commit` the whole id. An old tip has its own id, though no branch holds it. A staged version below the working
  tree has none: `the index` stands there, in both. The text names five at most, the newest first, then `tessr:
  notice[unread]: and <k> more (--json lists every one)`.
- **The verdict and the answer are as if it were not there**, and the notice says so. An advice that rests on what
  history held says instead that the history could not be read.
- **One exception, since no number is ever given twice.** A command that starts a Ledger, resets one or gives a number
  asks the Default branch's history which numbers were given. While a version that it must read for that fails, it is
  refused, its `--plan` too, before it asks any question and with nothing written: `E-ENGINE-INTERNAL` at `<path> at
  <commit12>`, exit 2. `tessr init` prints that refusal as `notice[ledger]` and does the rest (ADR-2.2).
  - **Which versions.** To start a Ledger: those of a File registry's file since its declaration, and the two documents
    on the sides of a number's gap (ADR-5.2). To give a number in a File registry: the file at the Default branch's tip.
    To reset one: that file, and for the Global registry the names file at the tip of each branch. Any other document
    of a directory Registry states its number in its name, which is always read.
  - **The way out.** `next` is `move the horizon past it: tessr setup horizon <sha40>`, the commit of the Default branch
    that replaced or deleted the newest version that fails. No read looks behind the Horizon (ADR-6.2), and the version
    that stands at it reads. A number that a version behind it alone states is then free: `found` ends with `; to keep
    the numbers that it states, raise counter_start above them`. For a version at the tip of a branch, `next` is `commit
    a version of <path> that reads on <branch>, then run the command again`.

A file's name is no such failure. Each name that git gives is read whole, whatever bytes it holds, and the file is
judged as any other.

A damaged record of the Derived index can cause such a failure. So the engine first deletes the index and runs the read
again, as ADR-29.2.5 says, and the rules above hold for what still fails. It does so for a file of the Judged tree
alone: an older version is read again without its record, and no index is deleted for it. Only an error that the reading
itself raised counts. A full disk, a lack of memory or a worker that was stopped is none, nor is an object that the
clone lacks: that request is `E-GIT` (ADR-29.2.5).

### 2.6. No link leads a write out of the clone, and no Registry is reached through one

What leads out, and the refusal, are those of ADR-39.2.1, which rules the files that Tessera names itself. This section
rules the folders that a command writes in, wherever their names come from.

- **A file that a command creates, replaces, moves or deletes** is under that refusal where the folder it is in leads
  out. Where the system can open a folder without following a link, the file is then named from the folder so opened,
  and a move is from one such folder to another. No folder is made outside either. A `..` that follows a folder that is
  not there leads out.
- **In a folder that is a link inside the clone**, the command writes at the true path, and every path it prints, those
  of its `git add` line among them, is the true one. The clone's root is a true folder as any other.
- **A Registry is never reached through a link.** Git records a link as one name and lists no file below it. So an
  Entry written through `docs/adr`, a link to `docs/kept`, is at no path the Registry reads, and its number is lost.
  So every folder on the way to a document is judged, those that the template makes below the storage's among them, for
  each document that the command would write or move, before it takes a number and before it moves a file. Where a link
  leads out, it is the refusal above. Inside the clone it is `E-CONVERGE-PATH`:
  - **At the storage's folder or above it**, `next` names the folder to declare: `set path = "docs/kept"` in the
    Registry's storage table, committed with every file of that folder, since the hook refuses the one without the
    other, and land that change.
  - **Below the storage's folder**, `next` is `make <link> a folder of the clone, not a link, then run the command
    again`. So it is where no `path` can declare the true folder: the clone's root, a folder of another repository, a
    name that the configuration refuses.
  - **A draft stands in the storage's own folder**, so a link below it does not refuse `mint --provisional`. The grant
    of its number is judged.
- **A File registry's file that is a link** is refused alike, its `next` naming the file to declare. A write would
  replace the link, and leave the rows in two files, one of them without the new row.
- **A command so refused creates and moves no Ledger.** Where a move is refused after it began, it puts each file back,
  and names each that it could not, with the place where it stands.
- **A refusal names the link**, and no file that is not there.
- **For root**, where ADR-3 gives a stricter rule about links or hooks, that rule holds in the place of this one.

### 2.7. An empty answer never stands for a Ledger not read

`tessr find` fetches the ledgers once where the clone lacks one that a fetch could bring. Where it still lacks one that
the query needs, it is refused `E-CHECK-LEDGER` (ADR-22.2.5).

### 2.8. A markdown file with a NUL byte is a finding

Git calls a file binary when its first 8,000 bytes hold a NUL, and the Citation scope leaves out binary files (ADR-7.2).
One such byte in a file whose name ends in `.md` hides every Citation it holds, those of an Entry among them. So `check`
refuses it, `E-CHECK-BINARY`, exit 1, by C4, once a file, at the line of its first NUL.

- **It is judged where `E-CHECK-DEPTH` is.** A file that `citations.exclude` or `citations.history` matches gives no
  finding, one that `citations.debt` lists gives an error, and no item of the ignore list accepts it. No item of either
  list is stale for the file, as in section 2.5.
- **A markdown file saved as UTF-16 is one of them**, and its text reads as nothing today. The way out is to save it as
  UTF-8.
- **A link is none.** It holds no text of its own, and a file of the tree that it names is read under its own name.
- **Another name is none.** A file whose name does not say markdown can be binary for good reason.

### 2.9. A knowledge folder found is the account's own or root's, and one in a git working tree is read through no link

The `trust.toml` of a knowledge folder says which files are read unsigned (ADR-30.2.7). So whoever makes the folder
chooses what an agent takes for true. Two strangers can make one: another account of the machine, and a pull request.

**Whose folder it is.** Tessera looks for `.tessera/kb/` from the current folder up. So another account can put one
above the place where somebody works, as in `/tmp`.

- **The rule.** A knowledge folder that Tessera finds by itself is read only where three folders belong to the account
  that runs the command, or to root: the one that holds `.tessera/`, `.tessera/` itself and `kb/`. Where one is reached
  through links, so do each link met, the folder that each stands in, and the folder at the end. The owner is asked of
  the folder once it is open, and the files are read from the `kb/` so opened, by the engine too. A folder that the
  account may only pass through is judged as any other.
- **When it is asked.** At each folder, as soon as something stands at `.tessera/kb`, or a link at `.tessera`, and
  before the links are judged as those of a git working tree. A `.tessera` that passes and leads to no `kb` is passed,
  and the search goes up. A `kb` that passes and is no folder is refused, as one that a person names is.
- **The refusal** is `E-ENGINE-UNREACHABLE`, exit 2. The command opens no file there, starts no engine and looks no
  further up. Its location is the first of the three that fails, by its full path. `expected` is `a knowledge folder
  that you or root own, with the folders that hold it, or one that you name`. `found` is `<path>, which belongs to
  <owner>`. For a link it is `<path>, a link of <owner> to <target>, which belongs to <owner>`, `<target>` the first
  thing on its way that fails, or else its end; where nothing stands there, it ends after `<target>`. An owner with no
  name is given by number. `next` is `run it outside <folder>, and leave it to a person to name this knowledge folder in
  TESSR_KB_DIR`, `<folder>` the one that holds `.tessera/`; where that is `/`, only the second half. It gives no command
  that trusts the folder, since an agent does what `next` says.
- **Where the system does not answer** what stands at `.tessera/kb`, as in a `.tessera/` or below a folder that is
  closed to the account, the command is refused with the same code. `expected` is `a path that this account may look
  at`, `found` the path and the system's words, and `next` is `run it outside <folder>, or have a person open it to this
  account`.
- **The Prompt hint** prints its line for a prompt that `tessr` refused, with the code (ADR-22.2.4), and nothing at the
  session's start. `tessr system hint <text>` is refused as any command.
- **A folder that a person names is read, whoever owns it**: by `--kb`, `TESSR_KB_DIR` or `tessr kb merge <folder>`.
  Git's `safe.directory` is not asked. Nor is who owns the files of a folder, or who may write in it.
- **The number that stands for every account left out**, where the system maps only some of them, as in a sandbox or a
  container without root's rights, is never taken for the account's own.
- **For root**, that leaves root's own folders. Where ADR-3 says which folder root trusts, ADR-3 holds in the place of
  these rules.
- **On Windows** the rule is the same (AC-draft-bcb275-2), with what the system has in the place of a number. Python
  gives no owner there, so `tessr` asks the system through `ctypes`, with no new dependency.
  - **How.** `CreateFileW` opens the folder with the rights `READ_CONTROL` and `FILE_TRAVERSE` and the flag
    `FILE_FLAG_BACKUP_SEMANTICS`, and a link itself with `FILE_FLAG_OPEN_REPARSE_POINT` too. `GetSecurityInfo` then
    reads the owner from that handle, never from a path. A junction is a link, though `os.path.islink` says no.
  - **Opened once.** Python opens no file from a folder's handle there. So the handle of each folder and link judged is
    shared for reading and writing and not for deletion, which stops a rename, and is closed once the files are read.
    With `READ_CONTROL` alone, the system would not count how a handle is shared.
  - **The account** is the user of the process's token (`TokenUser`), not the owner that the token gives to new files.
  - **For root stand** LocalSystem (`S-1-5-18`), the Administrators group (`S-1-5-32-544`) and TrustedInstaller
    (`S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464`), compared by these numbers, since names are
    translated. An administrator's own account does not, nor does any other group.
  - **An elevated command's folders belong to the Administrators group**, so every account of the machine reads them, as
    it does root's. For the same reason, the folders of the cache from `tessera/` down may belong to one of the three:
    else a command that ran elevated once would shut the account out of its own cache.
  - **Where the call fails**, the system does not answer, as above. A folder with no owner, or with another, is refused.
    So a volume that keeps none, such as FAT, is refused whichever way the system says it, and a person names the
    folder.
  - **What is printed.** An owner is `<domain>\<name>`, or its `S-1-…` number where the system finds no name. The
    refusal of the cache folder names `LOCALAPPDATA`, which stands before `XDG_CACHE_HOME` there (ADR-30.2.7).
- **The cache folder** (ADR-30.2.7) is asked by each command that reaches the engine of a knowledge folder, named or
  not; `tessr kb merge` uses none. It belongs to the account or to root, or, where it is not there, the nearest folder
  above it does. Each folder from `tessera/` down belongs to the account. Links are judged as above, and the files are
  read and written from the folders so opened. Else the command is refused with the same code, its location the first
  folder that fails and `found` as above. `expected` is `a cache folder that you or root own, and in it a tessera/ of
  yours`, and `next` is `set XDG_CACHE_HOME to a folder of yours, then run the command again`.
  - **An account shown as the number of those left out** has its cache served, or no knowledge folder would be, one that
    a person names included. The cost: another account left out that shares this cache passes too.
- **A running engine answers for the `kb/` that it opened.** Where a folder of another device or inode stands at that
  path, it refuses the request and stops, as for a clone (ADR-3.2), and the client starts another.

**Links in a git working tree.** A pull request can carry a knowledge folder whole, its `trust.toml` included. So the
rule that a person writes the trust file holds nothing off there.

- **The rule.** No link that stands in a git working tree is followed to a knowledge folder, nor to its `trust.toml`, a
  `*.kb.zip` or a signature. Each link met is judged by the folder that it stands in: a `.git` is there or above,
  whether git opens that tree or not, or the folder is in the working tree that git gives as the command is run, by its
  configuration (`core.worktree`) or its environment, for a path that a person names too. A bare repository has none. It
  is so wherever the link leads, and whoever named the folder: a person who names one does not know the links that a
  pull request put on its path.
- **The refusal** is that of ADR-39.2.1. For a trust file, which is a text that a person writes, its `next` is that of
  ADR-39.2.2. Where the folder's engine gives it, the restart follows, as after each refusal of the import (ADR-30.2.7).
  For another file its `next` is `if you made this link, copy the file itself to <file>; if someone else's change
  brought the link, remove it, and copy nothing from where it leads`. For the folder or its `trust.toml`, the command is
  refused. For a file or its signature, `tessr kb merge` is refused and writes nothing. The engine that serves the
  folder leaves that file out, serves the others, and names it among those it refused, as it does for every file it
  cannot use.
- **A file given by its path is under the same rule**, whatever its name: the file of `tessr kb text`, `tessr kb verify`
  and `tessr kb import`, that of the MCP door's `import`, the signature read beside it, and the trust file of
  `--trust`. Whoever gives the path does not know of the link either. Followed, `text` prints a private file whole,
  `import` answers from it, and `verify` vouches for a file that the tree does not hold. The command or the call is
  refused, and the engine serves what it served.
- **Each call of the MCP door is judged**, for the links and the owner alike, and reaches the engine of the folder that
  it judged, never one found before.
- **Any other link** is followed. The person or the deployment made that folder, and a container platform mounts each
  file of a volume as a link.
- **A knowledge folder that a pull request carries with no link is read**, deliberately. It shows nothing but what the
  tree holds, as any document of it does.

**A file that cannot be read.** Whoever writes a Knowledge base file chooses its bytes and its name.

- **It is left out whole, whatever is wrong with it**: its rights, a name that is not UTF-8, JSON past the limits of
  sections 2.1 and 2.3, a missing key or a value of another type. One place takes every such failure. The engine
  names the file among those it refused and serves the others. A command that is given the file, or that merges its
  folder, is refused. The code is `E-KB-MEMBER` where no other says more, never `E-ENGINE-INTERNAL`.
- **So is a file whose signature stands beside it and cannot be read**, `E-KB-SIGNATURE`, though the trust file marks it
  trusted.
- **What is no ordinary file is refused at once**: a pipe, a socket or a device given by its path, or standing for a
  trust file or a signature, with the code of one that cannot be read. So is a path that holds a NUL.
- **What the shell opened is read**: `/dev/stdin` and `/dev/fd/<n>`, given to `tessr kb text`, `verify` or `--trust`,
  whatever it is and wherever it stands. The engine has none of it, so `import` refuses these paths.
- **A refusal names a path as it was given**, with no `..` taken out.

### 2.10. What a stranger wrote is no part of a command that Tessera prints

An agent does what a `next:` says, and reads it in haste. These rules hold for every `next:`, and for every line of a
finding, a refusal or a notice, of every command. The text is one that a stranger may have written: a title, the name of
a file, a folder or a branch, a key or a value of a TOML file, a declared name, or the words of a commit. The Prompt
hint keeps its own rule (ADR-22.2), but for the characters that are escaped.

- **In a command**, such a text stands only as an operand, quoted so that a shell reads it as one argument. One that
  begins with `=` or `~` is quoted too, since a shell can expand it. The program reads it as that name, never as an
  option or a pattern (ADR-29.2.4). Where one begins with `-`, the operands stand last, after the options and `--`:
  `tessr adopt --plan -- -a.md`. Git is given `:(literal)<path>` where it could read a pattern.
- **In the rest of a `next:`, it stands only where it is plain.** A plain title has 80 code points at most. Any other
  text is plain whatever its length. Both hold nothing but:
  - letters and digits of any script (Unicode's Lu, Ll, Lt, Lo and Nd), two modifier letters that Japanese writes, `ー`
    (U+30FC) and `々` (U+3005), and the marks that follow a letter, three at most on one, less each character that
    Unicode calls default-ignorable, which can be blank or unseen;
  - the ASCII space, and `,`, `.`, `?`, `'`, `-`, `_`, `/`, `(`, `)`, `&` and `:`, with no `''`, no `&&`, and no colon
    before a space or at the end.
- **A title, and a text that holds a space**, stand there between double quotes.
- **A text that is not plain** stands in the message or in `found` alone, and the `next:` says which one is meant:

  | In place of | The `next:` says |
  |---|---|
  | `if you meant "<old title>"` | `if you meant what <address> cited before` |
  | `if you meant "<new title>"` | `if you meant what <address> cites now` |
  | `<address> being "<new title>" now` | `<address> being what it cites now` |
  | `if it meant "<title>"` | `if it meant what <address> holds there` |
  | `if it is <id>, "<title>"` | `if it is <id>` |
  | `if it means "<title>"` | `if it means the document of <id>` |
  | the name of a file, a folder, a branch or a key | `the file named above`, `the folder named above`, `the branch named above`, `the key named above` |
  | a declared name | `the name above` |

  Where neither held the text, `found` ends with it: `; <address> cited "<old title>" before`, then `; <address> cites
  "<new title>" now`, or `; <id> was granted as "<title>"`.
- **Between double quotes, outside a `next:`**, a text has a backslash before each double quote and each backslash that
  it holds.
- **A character that can act on the reader's screen is escaped**: a control character, a format character, a separator
  of lines or paragraphs (Unicode's Cc, Cf, Zl and Zp), and a byte that is no UTF-8. Each is written as the escape that
  a refusal already gives the name of a ref: `\n`, `\x1b`, `\x9b`, `\u2028`, and `\udc9b` for the byte 0x9B. Any other
  is printed as it is, a no-break space among them.
- **No command holds a name so escaped**, since it names no file. The whole `next:` is then `rename what is written
  above with an escape, then run the command again`. For a ref, ADR-29.2.4 holds. The `next:` is judged on the name
  itself, before anything escapes it.
- **The annotation of the CI Action escapes the same characters in the same way**, in its message and its properties,
  and no byte of a name makes it fail.
- **Two things are printed as they are written**: the text of a document that a command is asked for, as by `brief`, and
  `--json`, which has JSON's own escapes. JSON holds no byte that is no UTF-8: 0x9B is `\udc9b` there, and is read back
  as that code point.

**The text of a squash** is read from `SQUASH_MSG`, or from `MERGE_MSG` where its author keeps the lines (ADR-6.2).

- **One reader gives both files, to every account and to every part of Tessera.** No link is followed at the file's
  name, and only an ordinary file is read. The answer is its bytes, or that nothing stands there. Anything else is
  refused `E-GIT` (ADR-29.2.5) at the path of the file, with `a file of the git directory cannot be read`, expected `its
  bytes`, `found` `a symbolic link`, `a folder`, `a named pipe`, `a socket`, `a device` or the system's words, and
  `next` `make it a file that you can read: <path>`. For root, the rule of ADR-3 holds, as in section 2.6.
- **A commit's message that opens as a squash does is taken for one in `MERGE_MSG`.** Git can leave such a message
  there, and nothing in the file tells it from the text that the author moved. It can add a notice, or the finding of a
  number's document. It takes no finding away, since the lines it keeps have the verdict of a check told nothing.

**The commits after a `git reset`** are read from the clone's files for every account but root, since a git process for
each would break the cost that AC-642 sets. What cannot be read so is asked of git, for that commit alone.

- **No date proves that a step did not go back.** The hook asks, in this order: whether the step adds one commit or
  replaces the last one; whether it goes forward, as a pull does; whether a branch's own reflog holds it. Only then does
  it look for the commit reset to among the ancestors of the commit left, by their parents alone.
- **A date can order a reading**, and end one whose wrong answer only adds a notice.
- **The limit that stays** is one of cost. The hook reads 1,000 commits at most for each of these questions, then asks
  git once. So a commit after a pull of more than 1,000 commits, or after a reset to a commit of another line of
  history, can start git once more, though nothing went back (AC-642).

## 3. Why

- **Why 32.** The deepest of 4,953 markdown files, of this repository and of ten public ones, nests 7 deep. The time of
  a line grows with the depth, so a limit of 100, which two common parsers of markdown take, costs three times as much:
  90 list items inside one another, then 120,000 empty lines, took 25 s to 50 s. GitHub's parser already limits the
  parentheses of a destination to 32. One number for all is one thing to know.
- **Why a refusal, and not a notice.** A depth no document needs, in a file that may hide a Citation, is for a person
  to look at. A notice would leave the check green.
- **Why a rule for root may be stricter.** Another account can change a link while root's command runs.
- **Why one file's failure is not swallowed.** `check` still exits 2, so no gate turns green on a file nobody read.
- **Why a NUL byte is a finding, and not a notice.** A notice leaves the check green, and a page of the hosting service
  may still show the text. None of 22,461 files named `.md`, of eleven public projects, holds one.
- **Why `MERGE_MSG` is read at all.** Left unread, a squash whose lines are kept would lose the finding of a number's
  document, and pass.
- **Why 32 heads.** Somebody squashes one branch, or a few. Each head costs git processes of its own.
- **Why a list of what is plain, and not of what is refused.** Too many characters look like a quote, a colon or a
  space, and nobody lists them all. The list of what is plain does not close them all either: a letter of some script
  can look like one.
- **What bounds a plain text is its quotes, and the words around it, which are ours.** Its own words can still read as
  an order.
- **Why the owner of the folder decides.** A folder of the account's was made by it, or by a program that it ran. Root's
  is taken since root can change every file anyway, and since an image or a deployment often leaves its files to root.
- **Why the folder that holds `.tessera/` too.** Its owner can put another folder at that name.
- **Why the Administrators group stands for root.** Each of its members can take any folder of the machine, and Windows
  gives it what an elevated command makes: refused, an administrator's own knowledge folder would not be read.
- **Why the cache folder may be root's.** A container platform mounts an empty volume as root's, for every account to
  write in.
- **Why the account names a folder, and does not trust it in git.** `safe.directory` also lets the owner's programs run,
  and is often `*` in a container or a CI job, which would let every account's folder in.

**What breaks if this is wrong.** A reader left out of section 2.2 lets one pull request hold a CI job until its time
limit. A write left out of section 2.6 puts a file where nobody looks for it. With another account's knowledge folder
read, an agent works from documents that this account wrote.

## 4. Consequences

- A repository that nests deeper than 32 sees `check` refuse the file after it upgrades. None of the public files read
  for this record does.
- A markdown file saved as UTF-16 turns `check` red until it is saved as UTF-8, or excluded.
- A knowledge folder in a git working tree holds the files themselves, copied or downloaded there.
- A service, a CI job or a teammate that works from the `.tessera/kb/` of another account names it in `TESSR_KB_DIR`.
  Where root owns the three folders, every account of the machine reads it by itself.
- An account that can write in `/tmp` can have the commands that others run below it, outside a clone, refused, and
  never answered.
- The brief of an Entry no longer depends on the health of every other file.
- A project whose Registry folder is a link declares the true folder once. Its numbers and its citations stay.
- A number with a very long run of digits costs no reader a failure, and names nothing.
- A Citation of a section whose slug passes 255 characters, written whole by an older `tessr`, is a finding that says
  why and offers the cut Address.
- The way out for a file whose text should cite nothing stays `citations.exclude`.

## 5. Alternatives rejected

- **A time limit for each file.** The verdict would then depend on the machine and on its load, and two runs of one
  tree could differ.
- **A limit on the size of a file or of a line.** Generated files have long lines, and a limit would leave citations
  unread for no fault of theirs.
- **Reading any depth.** The time of a line grows with its depth, so a file of `n` bytes could cost `n` squared.
- **Leaving a linked knowledge file out, with no word.** An answer would look whole while a part is missing.
- **Passing over another account's knowledge folder**, to one above it or to none. The answer would come from another
  base than the nearest one, or say that there is none, with no word of why.
- **Reading it, with a notice.** An agent has then read the documents.
- **Asking the owner of each file.** An archive that root unpacks keeps the numbers of the accounts that made it, and
  only somebody whom the owner of the folder let in can put a file there.
- **Refusing a folder below one that others can write.** It would end every use below `/tmp`.
- **Refusing links in every knowledge folder.** It would end every folder that a container platform mounts.
- **Following a link to a Registry's folder.** Two paths would then name one document, and the Ledger records one.
- **Refusing any link in a path that is written, for every account.** It would end the use that ADR-39.3 gives.

- **Repeating every title in a `next:`, its double quotes escaped.** A reader in haste, as an agent can be, takes what
  follows an escaped quote for words of ours.
- **Repeating none.** The two titles are what tells the author which line to take, and most titles are plain.
- **Naming a file by its escape in a command.** `git diff` prints nothing for a name that no file has, which reads as no
  difference.

## 6. Acceptance criteria

- AC-draft-32c1f8-2 — A markdown file nested past 32 levels is refused at its line, and stops no other answer
- AC-draft-32c1f8-3 — Every reader's time is linear in the file it reads
- AC-draft-32c1f8-4 — A number of more than 4300 digits names no Entry, and fails no command
- AC-draft-32c1f8-5 — A failure to read one file is said at that file, and other answers go on
- AC-draft-32c1f8-6 — No command writes a file outside the clone through a link
- AC-draft-32c1f8-7 — A Registry whose storage is reached through a link is refused before a number, its next line naming the folder to declare
- AC-draft-32c1f8-8 — An id in underscores is a citation where markdown shows emphasis, and only there
- AC-draft-32c1f8-9 — tessr find fetches the ledgers a query lacks, and is refused where it still lacks one
- AC-draft-32c1f8-10 — A declared name in underscores cites its Entry where markdown shows emphasis, and only there
- AC-draft-32c1f8-11 — A markdown file that holds a NUL byte is a finding, not a file left unread
- AC-draft-32c1f8-15 — A knowledge folder in a git working tree is read through no link
- AC-draft-b5b3dd-1 — What git keeps of a stranger's branch is no part of a command, hides no line and stops no check
- AC-draft-bcb275-1 — A knowledge folder that Tessera finds by itself is read only where it belongs to the account or to root
- AC-draft-bcb275-2 — On Windows, a knowledge folder that Tessera finds by itself is read only where it belongs to the account or to root
