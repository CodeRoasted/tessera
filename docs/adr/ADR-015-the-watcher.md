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
- **The same bytes.** On a tree that nobody writes, the answer is a fresh engine's, refusals and exit codes included.
  One exception: in a clone that shows no fetch of its ledgers, the MCP door's refusal, and what its hint says of the
  fetch, come from the engine's memory of that fetch.
- **Slower, never different.** An engine that cannot prove its state reads again. The answer says nothing of it.

**One limit is the watch's own.** A write through a shared memory mapping counts once its writer has unmapped and
closed the file: until then the kernel's events do not show a second store to a page.

**An edit that git does not see is still in the answer**: one of a file marked `assume-unchanged` or `skip-worktree`, or
one that keeps the length and the times of the file. A fresh engine judges such a file from the index and shows its text
from the disk, so the kept state does too.

### 2.2. The inputs, and how each change is seen

**An input is what the engine read.** With each state the engine keeps its **record**: every read that made the state,
and the answer it got, an absence included. The digest (section 2.4) makes the same reads again, and proves the state
when each gives the same answer. The engine would then take the same path and make the same state. So the digest needs
no list of inputs, and none can be forgotten.

**One module reads.** The three reads, and what their door reads for them, reach the disk and git through one module,
which answers and records in one step. It gives a file's bytes, through any link; what a path is, a link followed or
not; a link's target; the names in a folder; and a git command's exit code and output, for its arguments, input and
environment. It answers a read that the record holds from the record, so a state has one content for each input.

| What was read | What the digest does |
|---|---|
| a file, a link, a folder, what a path is | reads it again and compares the bytes or the names, never a size or a time |
| a git command that no row below names, such as `diff-files` and `ls-files --others` | runs it again |
| the blob ids of changed and untracked documents | asks for them again in one `git hash-object --stdin-paths`, and compares them with the ids the state uses. Git runs their clean filters again |
| refs, `HEAD`, symbolic refs | lists them in one `git for-each-ref`, and compares the names and prefixes that were asked for. A build answers them from one such listing too. `HEAD` is the branch that `%(HEAD)` marks; where none is marked, the engine asks git for `HEAD` alone |
| the configuration, `git remote` included | compares one `git config --list -z` whole. A build answers from the same listing |
| `ls-files -s` without `--others`, and `diff-index --cached` with a full object id | reads the index's bytes. A build runs both on a private copy of the bytes it read (`GIT_INDEX_FILE`). Where the bytes differ, the digest runs both on the new bytes and compares their output |
| `cat-file`, `log` or `diff-tree` without a patch, `rev-list`, `ls-tree`, `merge-base`, `blame`, `show -s`, each revision a full object id that git held | nothing: an object never changes under its id |
| the same, for an id that git did not hold | asks for these ids in one `git cat-file --batch-check`: an object can arrive and move no ref. A path that a commit git holds does not have is the row above |
| where git keeps its files, the object format, git's version, `check-ref-format` | nothing: the engine reads them once in its life, or they depend on the arguments alone |

A command leaves the second row only by its name and the form of its arguments, which the module checks. So a read added
later is run again until its author shows that it need not be.

**Five settings decide how git reads an object**: the configuration, `refs/replace/`, `shallow`, `info/grafts` and
`objects/info/alternates`. They are in every record. The engine reads them before it makes a state and again after. If
one changed, the state answers the questions that waited for it and is not kept. What the engine remembers from one
state to the next is keyed by object ids, and dropped when one of the five changes.

**A document is read once.** Git names the blob of a changed document from its path. Where that id is not the one of the
bytes the engine read, the engine asks again from those bytes (`--stdin --path`). So the text shown is the text judged.

**A Scope's store** is read the same way, with its own listing of refs, configuration and four files.

**The engine's own write.** A question can raise the High-water marks (ADR-2.2) to heads that its state read, which
changes no answer. The record then takes the new bytes, if it held those that the write replaced.

**Left out by decision**, each until the next refresh:

| Not seen | What the user gets |
|---|---|
| an object that git held is gone, by a prune or by hand | the answer from before, where a fresh engine may refuse |
| one of the five settings changed and put back while the engine reads | what git read under the other value |
| another git installed, `commondir` edited by hand, another environment | the answer from before, until `tessr system engine stop` |

**The watch needs a list**, since a record does not name the files that git read. The engine makes it at each full
refresh, from the paths in the record and three sources:

- **the working tree**, as git lists it: each tracked file, each untracked file not ignored, and each directory, save
  one that git ignores and that holds no tracked file;
- **the git directories**, the worktree's own, the common one and each Scope's store: every name in them, and everything
  under `refs/` and `reftable/`. Only these are left out: `objects/` save `info/alternates`, `logs/`, `hooks/`,
  `worktrees/`, lock files, and the files under `tessera/` that no answer reads;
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
3. **Otherwise the watch proves nothing**, and the engine uses the digest (section 2.4). This is the case of a directory
   behind a link or on a disk that is not watched, of a path the engine may not read, of an object asked for that git
   does not hold, and of a changed document that a program converts (its `filter` attribute is set).

A folder above a root can be renamed with no event below it. So one `stat` at each question checks that each root's path
still leads to the directory watched. If not, the refresh is full and sets every watch again.

A repository inside the working tree that git lists as one untracked folder is watched at its `.git` alone, which
decides that listing. A file system mounted over a path is seen in the kernel's mount table, polled at each question.

**A read past the module is a defect, and two tests look for it** (AC-601). One reads the source, and refuses a call
that reaches the disk or starts a process outside the module, save in the functions that a list names, each with its
reason. The other traces every file that the engine and each git it starts open, and refuses one that the proof does
not cover.

### 2.3. The proof, the refresh and the question

The engine holds an **epoch**, a counter that goes up by one each time it reads events from the kernel's queue; for each
path, the epoch of its last event, never cleared; and the kept state, with the epoch at which its reading began and the
bytes, or the witness, that case 2 read.

**The digest's proof** begins after the question came, and serves no question that came after it began. It starts the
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

Under the digest, steps 1 and 2 fall away. A file written meanwhile, even if it was then put back, is compared at the
next proof with what the refresh read of it.

A refresh makes a new state, shares the unchanged parts and replaces the old one in a single assignment. A published
state changes in one way: a text that no question needed before is read when one does, and joins the state and its
record in one step, where the first reader's bytes stay.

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
| The digest: every read of the record made again (section 2.2) | anywhere else: macOS, Windows, `/mnt/c`, a network disk, a refused watch | four git processes, 3 ms at best here and 5 to 13 ms on a busy machine, and more with the tree |
| None: a fresh build | git cannot list its configuration, or the state is over its memory bound | a build |

The digest starts one more process for each of these: a detached `HEAD`, changed or untracked documents, and ids that
git does not hold. It starts two more for each Scope's store.

A file system or a platform joins the watch when it passes AC-601. `TESSR_WATCH=0`, read when the engine starts, turns
the watch off. `tessr system engine status` names the proof on its line `kept`, and the engine's log says when it
changes.

### 2.5. The refresh, full or narrow

A **full** refresh judges the tree and reuses each part whose bytes, and whose facts read from the rest of its document,
are unchanged. A **narrow** one reads one piece of one document again. It gives, table by table, what a full one gives.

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
both, and the next engines of that build use the digest in that clone. It costs one build per engine life.

## 3. Why

- **No other exact proof fits the time.** Comparing the times of every path takes 1.2 ms at best here, in C, and at
  least 90 ms for 68 000 paths.
- **A record, not a list.** Two lists written by hand each missed inputs: a document edited behind git's back,
  `MERGE_HEAD`, a Scope's record that this build does not read, an object that arrives by its id. The record holds each
  because the engine read it.
- **The answers, not a digest taken before and after a build.** Two equal digests say nothing of what was read between
  them.
- **Bytes, not times.** Here the bytes of 143 files take 1.4 ms to read, and their times 0.4 ms. The difference buys an
  answer that trusts no clock, on any disk.
- **Git asked again, not its files read by the engine.** Reading them takes as long, and needs a list of what git reads.
- **Clean filters run again.** They cost no process of their own, and leaving them out would break section 2.1.
- **One process for several questions to git.** On a busy machine (2026-12-23, git 2.56.1, load 13 to 24, four runs of a
  prototype), the digest took 3 ms at best and 5 to 13 ms at the median, two thirds of the time of ADR-25.2.10's key in
  the same runs. With a process for each question, 11 or 12 of them, the median was 13 to 26 ms.
- **A proof at each question, not a flag.** A flag set by an event and cleared by a refresh is wrong as soon as a
  refresh fails or an event comes during it.
- **The watch's list is one rule, not file names.** Under it, a name nobody foresaw in a git directory costs a refresh,
  not a stale answer.
- **Two models check section 2.3**, in TLA+: `models/kept-record/KeptRecord.tla` the digest and its record, and
  `models/kept-answer/KeptAnswer.tla` the watch. A change to section 2.1 or 2.3 changes them in the same commit. The
  first one's bounds: one client and four writes, or two clients and two writes. That every question ends is checked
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
  with many clones or worktrees can reach the system's limit: the engines started last then use the digest.
- **What breaks if a read escapes the record**, or a file the watch's list: a stale answer until another input changes.
  The two tests of AC-601 look for it, the audit finds what they missed, and `tessr check` never depends on either.
- **An index as young as the files it lists**, as in a worktree just made, makes git compare their contents at each
  digest, 85 ms here, until a git command such as `git status` writes the index again.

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
- AC-607 — The model of the kept state is checked by CI when it or its record changes, and one broken variant must fail
