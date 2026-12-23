# ADR-15 — The kept state and its watch

## 1. Context

`tessr find`, `tessr brief` and the Prompt hint each build their view of the clone again at every question: 500 to
900 ms for a command on this repository (2026-12-22, AMD Ryzen 7 7800X3D under WSL2). ADR-3.2.1 states the time asked of
them.

An answer from memory meets that time only if the engine can prove at once that nothing it read has changed. Making
every read again takes 3 to 13 ms here and grows with the tree. On Linux the kernel can tell the engine what
changed instead.

## 2. Decision

Decided, not built: this whole section, the line `kept` of section 2.4 aside.

- **The engine keeps one state for three reads** (RUL-119). `tessr find`, `tessr brief` and the Prompt hint of the
  working tree, asked from the command line, the hook or the MCP door, answer from a **kept state**: the judged working
  tree with every table the three read. At each question the engine proves that state, or refreshes it first.
- **Nothing else reads it.** `tessr check`, every command that writes, every plan and every other read build afresh. A
  `brief` asked over an editor's buffers does too, since a buffer is on no disk.
- **Watch, never mint** (RUL-14). No event and no refresh moves a `refs/tessera/*` ref, and none writes a Derived index
  record that no request asked for (AC-31).

### 2.1. What an answer guarantees

- **Fresh, input by input.** Let a question be sent at instant `s` and answered at instant `r`. For every input, the
  answer uses what an engine started afresh would read of it at some instant between `s` and `r`. So a write that
  returned before `s` is in the answer. Two inputs may be taken at two instants, as by any engine that reads its files
  one after another.
- **One state per answer.** An answer reads one kept state from its first step to its last.
- **The same bytes.** On a tree that nobody writes, the answer is a fresh engine's, refusals and exit codes included,
  save in the cases below.
- **Slower, never different.** An engine that cannot prove its state reads again. The answer says nothing of it.

**Left out by decision.** In these cases an answer can differ from a fresh engine's. `tessr system engine stop` ends
each at once, and so does the engine's own stop, 10 minutes after its last request.

| Case | What the user gets | Until |
|---|---|---|
| an object that git still needs is removed by hand from this repository's store | the answer from before, where a fresh engine may refuse | the engine stops |
| git is replaced by another version | what the first git gave for an object id | the engine stops. A record of the Derived index stays, as for every command |
| a clone shows no fetch of its ledgers | in the MCP door's refusal, and in what its hint says of the fetch, the engine's memory of that fetch | the clone shows one |

**None of them gives a user more than he had.** The answer holds what the same account read in the same clone: only that
account can read the engine's key, and a request that names another git directory is refused (ADR-3.2). No gate and no
write reads the kept state. What they share with it, the Derived index and answers by object id, holds under any setting
(section 2.8).

**The engine's environment is no such case**: an engine that keeps no state answers a command of another environment in
the same way.

**One limit is the watch's own.** A write through a shared memory mapping counts once its writer has unmapped and
closed the file: until then the kernel's events do not show a second store to a page.

**An edit that git does not see is still in the answer**: one of a file marked `assume-unchanged` or `skip-worktree`, or
one that keeps the length and the times of the file. A fresh engine judges such a file from the index and shows its text
from the disk, so the kept state does too.

### 2.2. The inputs, and how each change is seen

**An input is what the engine read.** With each state the engine keeps its **record**: every read that made the state,
and the answer it got, an absence included. The **reread** (section 2.4) makes the same reads again, and proves the
state when each gives the same answer. So it needs no list of inputs, and none can be forgotten.

**Nothing else decides a state.** Given the answers in its record, an engine of the same build makes the same state,
with the disk and git out of reach, at any hour and with an empty Derived index. The Derived index and the record cache
are keyed by content. No read uses the network, save where git fetches an object that a partial clone lacks (section
2.8). ADR-3.3.15 checks the engine's own code at each request.

**One module reads.** The three reads, and what their door reads for them, reach the disk and git through one module,
which answers and records in one step. It gives a file's bytes, through any link; what a path is, a link followed or
not; a link's target; the names in a folder; and a git command's exit code and output, for its arguments, input and
environment. It answers a read that the record holds from the record, so a state has one content for each input.

| What was read | What the reread does |
|---|---|
| a file, a link, a folder, what a path is | reads it again and compares the bytes or the names, never a size or a time |
| `diff-files`, `ls-files --others` | runs it again |
| the blob ids of changed and untracked documents | asks for them again in one `git hash-object --stdin-paths`, and compares them with the ids the state uses. Git runs their clean filters again |
| refs, `HEAD`, symbolic refs | lists them in one `git for-each-ref`, and compares the names and prefixes that were asked for. A build answers them from one such listing too. `HEAD` is the branch that `%(HEAD)` marks; where none is marked, the engine asks git for `HEAD` alone |
| the configuration, `git remote` included | compares one `git config --list -z` whole. A build answers from the same listing |
| `ls-files -s` without `--others`, and `diff-index --cached` with a full object id | reads the index's bytes. A build runs both on a private copy of the bytes it read (`GIT_INDEX_FILE`). Where the bytes differ, the reread runs both on the new bytes and compares their output |
| `cat-file`, `log` or `diff-tree` without a patch, `rev-list`, `ls-tree`, `merge-base`, `blame`, `show -s`, each revision a full object id | nothing for an id that git held and that a ref, `HEAD`, the index, a commit or a tree named: an object never changes under its id, and git keeps what these lead to. It asks for the other ids in one `git cat-file --batch-check`, since each can arrive or be pruned with no ref moved. It asks for every id where `objects/info/alternates` names another repository, whose own prune does not know this one |
| `check-attr`, for the `filter` attribute | nothing: no answer depends on it. A refresh asks it only to know whether the watch can prove the state (case 3 below) |
| where git keeps its files, the object format, git's version, `check-ref-format` | nothing: the engine reads them once in its life, and again when `.git` or `commondir` changes, or they depend on the arguments alone |
| **any other git command** | runs it again |

The module knows a command by its name and the form of its arguments. So a read added later falls in the last row, and
is run again until its author gives it a row of its own.

**No setting changes what an object id gives**, in memory or in the Derived index, even one changed and put back while
the engine reads: git answers in the object view (section 2.8). Every record holds the bytes of `shallow` and
`info/grafts`, which that view copies. It also holds `.git`, `commondir` and `objects/info/alternates`, which decide
where git finds an object, never what the object holds.

**What the engine remembers from one state to the next** is keyed so. An answer taken from it joins the record as the
read it stands for. It is dropped when git no longer holds an id that the reread asks for.

**Git runs two kinds of program for these reads.** One is a clean filter, for a file that is changed, untracked, or as
new as the index. The other is the one that `core.fsmonitor` names. The reread has git run both again. A filter that
gives other text at each run makes each question wait for a refresh. The engine's status says so once two refreshes in a
row came from document ids alone, their bytes unchanged.

**A document is read once.** Git names the blob of a changed document from its path. Where that id is not the one of the
bytes the engine read, the engine asks again from those bytes (`--stdin --path`). So the text shown is the text judged.

**A Scope's store** is read the same way, with its own listing of refs, configuration and four files.

**The engine's own write.** A question can raise the High-water marks (ADR-2.2) to heads that its state read, which
changes no answer. The record then takes the new bytes, if it held those that the write replaced.

**The watch needs a list**, since a record does not name the files that git read. It holds each path in the record, and
three sources that cover every git command of the table, the last row aside:

- **the working tree**, as git lists it: each tracked file, each untracked file not ignored, each directory, save one
  that git ignores and that holds no tracked file, and each `.gitignore` and `.gitattributes` in these, ignored or not;
- **the git directories**, the worktree's own, the common one and each Scope's store: every name in them, and everything
  under `refs/` and `reftable/`. Only these are left out: `objects/` save `info/alternates`, `logs/`, `hooks/`,
  `worktrees/`, lock files, and the files under `tessera/` that no answer reads or that make an object view;
- **what is named elsewhere**: each file git's configuration names, by `include.path` whether its condition holds or
  not, by `core.excludesFile` or by `core.attributesFile`; the files git reads where none is named; the target of a
  linked `.tessera/registries.toml`; and the installed package (ADR-3.3.15).

**One rule says how the watch sees a change of an input on its list**, the first case that holds:

1. **It is watched.** The engine watches each directory from the input's root down to it. No link is on that path, the
   input included: a symbolic link, dangling or not, or a nested repository's `.git` file. The roots are the working
   tree, each git directory, and the folder two above the package. A file has a watch of its own too, the only one that
   sees a write through a hard link elsewhere. An absent path is watched at the deepest directory that exists.
2. **It is read again at each question**: a file, through any link, by its bytes or its absence, the package by
   ADR-3.3.15's witness.
3. **Otherwise the watch proves nothing**, and the engine uses the reread (section 2.4). This is the case of a directory
   behind a link or on a disk that is not watched, and of a path the engine may not read. It is also the case of a state
   whose record holds a git command of the table's last row, an object id that the reread asks for, or an answer for
   which git may run a program (above).

So a read added later cannot make the watch wrong unnoticed. A path joins the list by itself, and a git command sends
the state to the reread, until its author gives it a row and shows that the three sources hold every file it opens.

**Whether a filter applies** is asked at a refresh, in one `git check-attr -z --stdin filter` over the changed and
untracked files and those as new as the index. It is asked only where the watch could prove the state and the
configuration gives a filter a program. So an edit costs no such process in a clone without filters.

A folder above a root can be renamed with no event below it. So one `stat` at each question checks that each root's path
still leads to the directory watched. If not, the refresh is full and sets every watch again.

A repository inside the working tree that git lists as one untracked folder is watched at its `.git` alone, which
decides that listing. A file system mounted over a path is seen in the kernel's mount table, polled at each question.

**A read past the module is a defect, and so is a row of the table that is wrong.** Two tests look for them (AC-601).
One reads the source, and refuses a call that reaches the disk or starts a process outside the module, save in the
functions that a list names, each with its reason. The other traces every file that the engine and each git it starts
open. It runs once for each proof, and refuses a file that this proof does not cover.

### 2.3. The proof, the refresh and the question

The engine holds an **epoch**, a counter that goes up by one each time it reads events from the kernel's queue; for each
path, the epoch of its last event, never cleared; and the kept state, with the epoch at which its reading began and the
bytes, or the witness, that case 2 read.

**The reread's proof** begins after the question came, and serves no question that came after it began. It starts the
git commands together, reads the files while they run, and stops at the first answer that differs.

**The watch's proof.** Under one short lock, the engine reads every queued event. It then accepts the state when no path
has an event later than the state's epoch, case 2 reads the same, and the roots and the mount table have not changed.
The question takes a reference to the state and answers from it. An overflow of the queue marks every path.

This is sound because Linux queues the event inside the writer's call, once the bytes can be read: a queue read and
found empty means that no write returned since the last reading.

**The refresh.** One runs at a time:

1. Read the queue and note the epoch.
2. Watch a file or a directory before reading or listing it, until a listing names nothing unwatched. A directory that
   was renamed is watched again under its new name.
3. Read each changed input once, and derive everything from those bytes.
4. Publish the state under the epoch of step 1, whatever came meanwhile. A later event makes it unproven by itself.

Under the reread, steps 1 and 2 fall away. A file written meanwhile, even if it was then put back, is compared at the
next proof with what the refresh read of it.

A refresh makes a new state, shares the unchanged parts and replaces the old one in a single assignment. A published
state changes in two ways. A text that no question needed before is read when one does, and joins the state and its
record in one step, where the first reader's bytes stay. And the record takes the engine's own write of the High-water
marks (section 2.2).

**A question waits for two refreshes at most**, and every question ends. A refresh serves each question that came before
it began: the question takes its result with no new proof, since each input was read, or proved unchanged, after the
question was sent. A question that came later waits for the end of the one under way and proves again. If that fails,
the next refresh began after the question came, so it serves it.

**After an error, nobody tries the refresh again.** An error is a read that git or the system refused; a tree that earns
a refusal is none, and its state is kept. The refresh publishes nothing, and the old state stays unproven. Each
question that was waiting for it reads the disk for itself, as an engine that keeps no state, and ends with that
reading's answer or refusal. The next early refresh waits for a new event.

### 2.4. When the watch cannot prove

| Proof | Used when | Cost at each question |
|---|---|---|
| The watch | on Linux, WSL included, every watched path on ext4, tmpfs or overlayfs, no submodule checked out, no input in case 3, and every watch granted within a quarter of the user's limit | about 0.1 ms, and 0.8 ms more where the package is in case 2 |
| The reread: every read of the record made again (section 2.2) | anywhere else: macOS, Windows, `/mnt/c`, a network disk, a refused watch | four git processes, 3 ms at best here and 5 to 13 ms on a busy machine, and more with the tree |
| None: a fresh build, or a refresh where a filter gives other text at each run | git cannot list its configuration, or the state is over its memory bound, or two refreshes in a row came from document ids alone, their bytes unchanged, until a question is proved again | a build, or a refresh |

The reread starts one more process for each of these: a detached `HEAD`, changed or untracked documents, and ids that it
asks git for. It starts two more for each Scope's store.

A file system or a platform joins the watch when it passes AC-601. `TESSR_WATCH=0`, read when the engine starts, turns
the watch off. `tessr system engine status` names the proof on its line `kept`, and the engine's log says when it
changes.

### 2.5. The refresh, full or narrow

A **full** refresh judges the tree and reuses each part whose bytes, and whose facts read from the rest of its document,
are unchanged. A **narrow** one reads one piece of one document again. It gives, table by table, what a full one gives.
Only the watch, which names every change, allows one. Under the reread every refresh is full.

Call `W` the piece that changed, `W'` its new text, `P` everything before it and `S` everything after it. A narrow
refresh applies when all of these hold:

1. `P` and `S` are the same bytes in the old and the new document, and each of `P`, `W` and `W'` is empty or ends with a
   line feed.
2. `W'` starts and ends between two blocks. Its first line, parsed after the piece before it, opens a block at the top
   level or an item of a top-level list. So does the first line of `S`, parsed directly after `W'`, and it opens the
   same kind of block as before.
3. The facts of the whole document are the same in the old and the new: its link reference definitions, its front
   matter, its headings and item numbers, the names it declares and its declared field values. Neither `W` nor `W'`
   holds a directive, whose effect can reach the line after it.
4. Git reads the file as the disk holds it: `git diff-files` lists it, its index entry has neither `assume-unchanged`
   nor `skip-worktree`, and git converts nothing in it, by an attribute or by `core.autocrlf`.
5. Nothing else moved: one regular file's bytes, a document's, and no other input.

**Why this is enough.** The parser reads line by line, and its state decides how it reads the next line. A block that
opens at the top level closes every block before it. So the parser meets `S` in one state in both documents, and reads
the same `S` the same way, moved by an offset.

### 2.6. When a refresh runs, and what it may cost

- **At a question** that waits, at once, whatever was spent before.
- **Early, after a write**, under the watch alone, once the writer has closed the file or renamed it into place.
  - For 60 s after a question, an early refresh follows each write.
  - After that, early refreshes take at most a tenth of one core: one that used `c` ms is followed by a pause of
    `9c` ms. When the pause ends with something changed, a refresh runs, so the state always catches up with the
    writers.
  - They write no file and are no activity: the engine still stops 10 minutes after its last request.
  - One gives way to questions until a question waits for it.
- **Memory.** One kept state holds at most 256 MiB, by the engine's own count (`TESSR_KEPT_STATE_BYTES`). A larger one
  is not kept. The engine holds the current state, the one being built and those that answers under way still read.

### 2.7. The audit

An engine about to stop for idleness proves its state, builds a fresh one and compares the two. If they differ, it logs
both, and the next engines of that build use the reread in that clone. It costs one build per engine life.

### 2.8. The object view

This section needs nothing else of the kept state, and can be built before it.

Tessera remembers what git says of an object named by its full id, in memory and in the Derived index, and `tessr check`
trusts it. Any git command may read any setting: `log.follow=true` adds commits to a `git log` of one file. So the
engine lists no setting. It asks where git finds none.

- **The object view is a git directory of the engine's own.** It holds a `HEAD` that names no commit, an empty `refs/`,
  copies of `shallow` and `info/grafts`, and a `config` of fixed lines: the object format, `core.bare`,
  `core.longPaths`, and `core.attributesFile`, which names an empty file. So git finds there no setting, replace ref,
  mailmap, `.gitmodules` or attribute of the clone.
- **Git starts in it with an environment of its own.** `GIT_DIR` names the view, and `GIT_OBJECT_DIRECTORY` the clone's
  objects. `GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL` and `GIT_ATTR_NOSYSTEM` leave out the files of the system and the
  user. The engine drops every other variable it inherited whose name starts with `GIT_`, save
  `GIT_ALTERNATE_OBJECT_DIRECTORIES`, which says only where objects are.
- **Eight commands always run in it**: `blame`, `cat-file`, `diff-tree`, `log`, `ls-tree`, `merge-base`, `rev-list` and
  `show`. The table of git commands (ADR-29.2.3) says of each command whether it runs in the view or in the clone. One
  function starts git and reads that table, and it refuses a command that the table does not name. A call that needs
  the clone, such as the blame of text not yet committed, says so. `HEAD` or a branch does not resolve in the view, so
  the engine turns a name into its id first.
- **Of what git says of objects, only an answer given in the view is used again without asking git.** AC-draft-5d50f5-1
  holds each new command to these rules.
- **A view never changes.** It lies in the worktree's git directory, at `tessera/view/<digest>/`, the digest of its
  files. The engine writes it in a folder beside, then renames it into place. Other bytes in `shallow` or `info/grafts`
  make another view. The key of an answer that depends on history holds the digest. An engine that starts compares its
  view's files with what they must be, and deletes the other views.
- **A partial clone.** The view names no remote, so git cannot fetch there: a command that lacks an object fails, or
  says `missing`. Where the clone has a promisor remote, the engine then runs the same command in the clone, which
  fetches, drops its output, and asks the view again.

The view replaces `--no-replace-objects` (ADR-6.2) and the two replace views of ADR-29.2.1. No command needs one more
process.

## 3. Why

- **No other exact proof fits the time.** Comparing the times of every path takes 1.2 ms at best here, in C, and at
  least 90 ms for 68 000 paths.
- **A record, not a list.** Two lists written by hand each missed inputs: a document edited behind git's back,
  `MERGE_HEAD`, a Scope's record that this build does not read, an object that arrives by its id. The record holds each
  because the engine read it.
- **The answers, not a digest of the inputs before and after a build.** Two equal digests say nothing of what was read
  between them.
- **Bytes, not times.** Here the bytes of 143 files take 1.4 ms to read, and their times 0.4 ms. The difference buys an
  answer that trusts no clock, on any disk.
- **The object view, not a list of settings.** Four lists written by hand each missed some. 1200 settings were tried on
  25 forms of the engine's commands, one value at a time, with git 2.56.1. Ten of them change what a form prints in the
  clone, and none does in the view. Git's plumbing obeys settings too: `submodule.<name>.ignore` removes lines from
  `diff-tree`. It also takes two processes where `log` takes one. A digest of the configuration in each key would miss a
  setting changed and put back while git reads.
- **Git asked again, not its files read by the engine.** Reading them takes as long, and needs a list of what git reads.
- **Clean filters run again.** They cost no process of their own, and leaving them out would break section 2.1.
- **Few object ids are asked for again.** Asking for all 895 that the three reads name here takes a fifth process at
  each question, 1.5 ms at best. Git already keeps those that it still needs.
- **No narrow refresh under the reread.** It would have to finish the comparison to know that one document alone
  changed. The first version does without: after an edit on macOS or Windows, the next question waits for a full
  refresh.
- **One process for several questions to git.** On a busy machine (2026-12-23, git 2.56.1, load 13 to 24, four runs of a
  prototype), the reread took 3 ms at best and 5 to 13 ms at the median, two thirds of the time of ADR-25.2.10's key in
  the same runs. With a process for each question, 11 or 12 of them, the median was 13 to 26 ms.
- **A proof at each question, not a flag.** A flag set by an event and cleared by a refresh is wrong as soon as a
  refresh fails or an event comes during it.
- **The watch's list is one rule, not file names.** Under this rule, a name nobody foresaw in a git directory costs a
  refresh, not a stale answer.
- **Two models check sections 2.2 and 2.3**, in TLA+: `models/kept-record/KeptRecord.tla` the reread and its record, and
  `models/kept-answer/KeptAnswer.tla` the watch. A change to section 2.1, 2.2 or 2.3 changes them in the same commit.
  The first one's bounds: one client and four writes, or two clients and two writes. That every question ends is checked
  with one client and three writes. The second one's: one input of each kind; two clients with one question each and
  three writes, or one client with two questions and four writes, or either with a restart and one write less; a queue
  of one event, or of two in the run with four writes; any number of errors. That every question ends is checked with
  two writes. Nothing is proved beyond these bounds, and the file says what it leaves out.
- **The kernel was measured** (2026-12-22, Linux 6.18 under WSL2): 20 000 writes and renames by another process on each
  of ext4, tmpfs and overlayfs, none without its event when the call returned. Then 20 000 through a hard link
  elsewhere: the file's own watch saw each, the directory's none.
- **The rule of the narrow refresh was checked** with the product's own parser on every document of up to three lines
  before the cut and three after it, from 15 kinds of line: 2 496 142 cases accepted, none wrong. That check covers
  condition 2 and the front matter. AC-603 proves the others.
- **Why early work follows each write near a question.** A full refresh costs about half a second. In a simulated clone
  where agents write every 5 s and ask every 30 s, a flat tenth of a core with a cap on the total makes 40 % of the
  questions wait for a refresh, and section 2.6's rule 13 %.

## 4. Consequences

- **The first question of an engine still builds a state**, and a change of `HEAD`, of a ref, of the configuration or of
  the ignore rules costs a full refresh.
- **Each watched file takes a watch of its own**: an engine holds about 1 400 here, 207 of them for the package. A user
  with many clones or worktrees can reach the system's limit: the engines started last then use the reread.
- **What breaks if a read escapes the record**, or a file the watch's list: a stale answer until another input changes.
  The two tests of AC-601 look for it, the audit finds what they missed, and `tessr check` never depends on either.
- **What breaks if something of the clone reaches the object view**: a wrong record in the Derived index, which `tessr
  check` trusts until `tessr system index rebuild` or another build of `tessr`.
- **An index as young as the files it lists**, as in a worktree just made, makes git compare their contents at each
  reread, 85 ms here, until a git command such as `git status` writes the index again.

## 5. Alternatives rejected

- **A watcher that fills the Derived index** stays withdrawn. The index is filled on demand, and the cost that watcher
  was meant for, the cold rebuild, came from the `fsync` of every index record.
- **Writers that tell the engine**, by hooks: an editor tells nobody.
- **An answer marked as perhaps stale.** An agent acts on it all the same.
- **Git's own `fsmonitor`**: a second daemon and a setting in the user's repository, for the listing alone.
- **One state edited in place under a lock.** An edit waits for the longest answer under way, every question waits
  behind the edit, and one forgotten lock gives a mixed answer.
- **Every waiting question proves again after each refresh.** A writer can then make one question wait without end.
- **Refreshing only at a question.** The question after each edit pays the whole refresh.

## 6. Acceptance criteria

- AC-601 — find, brief and the Prompt hint answer from the kept state what a fresh engine answers, a write that returned before the question included
- AC-602 — Where no watch proves the kept state, find, brief and the Prompt hint give the same bytes more slowly, and the engine's status names the proof
- AC-603 — A narrow refresh of the kept state equals a full one, and is taken only where its conditions hold
- AC-604 — The kept state is bounded in memory, processor time, watches and files
- AC-draft-5d50f5-1 — No setting and no replace ref changes what tessr remembers of a git object
- AC-607 — The model of the kept state is checked by CI when it or its record changes, and one broken variant must fail
