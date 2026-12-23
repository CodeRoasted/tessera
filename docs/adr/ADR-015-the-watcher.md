# ADR-15 — The kept state and its watch

## 1. Context

`tessr find`, `tessr brief` and the Prompt hint each build their view of the clone again at every question: 500 to
900 ms for a command on this repository (2026-12-22, AMD Ryzen 7 7800X3D under WSL2). ADR-3.2.1 states the time asked of
them.

An answer from memory meets that time only if the engine can prove at once that nothing it read has changed. Reading
every input again, as the editor's warm graph does (ADR-25.2.10), takes 14 ms here and grows with the tree. On Linux the
kernel can tell the engine what changed instead.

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
closed the file: until then neither the kernel's events nor the file's times show a second store to a page.

**What git does not see, no read of `tessr` sees**, a fresh one included: an edit of a file marked `assume-unchanged` or
`skip-worktree`, or a rewrite that keeps the length and every time of the file (ADR-25.2.10).

### 2.2. The inputs, and how each change is seen

An input is a path whose bytes, listing or absence can change one of the three answers. The engine lists its inputs at
each full refresh, from three sources:

- **the working tree**, as git lists it: each tracked file, each untracked file not ignored, and each directory, save
  one that git ignores and that holds no tracked file;
- **the git directories**, the worktree's own, the common one and each Scope's store: every name in them, and everything
  under `refs/` and `reftable/`. Only these are left out: `objects/` save `info/alternates`, `logs/`, `hooks/`,
  `worktrees/`, lock files, and the files under `tessera/` that no answer reads;
- **what is named elsewhere**: each file git's configuration names, by `include.path` whether its condition holds or
  not, by `core.excludesFile` or by `core.attributesFile`; the files git reads where none is named; the target of a
  linked `.tessera/registries.toml`; and the installed package (ADR-3.3.15).

**One rule says how a change of an input is seen**, the first case that holds:

1. **It is watched.** The engine watches each directory from the input's root down to it. No link is on that path, the
   input included: a symbolic link, dangling or not, or a nested repository's `.git` file. The roots are the working
   tree, each git directory, and the folder two above the package. A file has a watch of its own too, the only one that
   sees a write through a hard link elsewhere. An absent path is watched at the deepest directory that exists.
2. **It is read again at each question**: a file, through any link, by its bytes or its absence, the package by
   ADR-3.3.15's witness.
3. **Otherwise the watch proves nothing**, and the engine uses the digest (section 2.4). This is the case of a directory
   behind a link or on a disk that is not watched, or of a path the engine may not read.

A folder above a root can be renamed with no event below it. So one `stat` at each question checks that each root's path
still leads to the directory watched. If not, the refresh is full and sets every watch again.

A repository inside the working tree that git lists as one untracked folder is watched at its `.git` alone, which
decides that listing. A file system mounted over a path is seen in the kernel's mount table, polled at each question.

**An input that no source names is a defect, and a test looks for it.** AC-601 traces every file that the
engine and each git it starts open during the three reads, and refuses one that this section does not place. What is
no input, and what is fixed for the engine's life, is as ADR-25.2.10 states.

### 2.3. The proof, the refresh and the question

The engine holds an **epoch**, a counter that goes up by one each time it reads events from the kernel's queue; for each
path, the epoch of its last event, never cleared; and the kept state, with the epoch at which its reading began and the
bytes, or the witness, that case 2 read.

**The proof.** Under one short lock, the engine reads every queued event. It then accepts the state when no path has an
event later than the state's epoch, case 2 reads the same, and the roots and the mount table have not changed. The
question takes a reference to the state and answers from it. An overflow of the queue marks every path.

This is sound because Linux queues the event inside the writer's call, once the bytes can be read: a queue read and
found empty means that no write returned since the last reading.

**The refresh.** One runs at a time:

1. Read the queue and note the epoch.
2. Watch a file or a directory before reading or listing it, until a listing names nothing unwatched. A directory that
   was renamed is watched again under its new name.
3. Read each changed input once, and derive everything from those bytes. A table computed later reads the state's own
   bytes and git's objects, never the disk.
4. Publish the state under the epoch of step 1, whatever came meanwhile. A later event makes it unproven by itself.

A published state never changes. A refresh makes a new one, shares the unchanged parts and replaces the old one in a
single assignment.

**A question waits for two refreshes at most**, and every question ends. A refresh serves each question that came before
it began: the question takes its result with no new proof, since each input was read, or proved unchanged, after the
question was sent. A question that came later waits for the end of the one under way and proves again. If that fails,
the next refresh began after the question came, so it serves it.

**After an error, nobody tries the refresh again.** It publishes nothing, and the old state stays unproven. Each
question that was waiting for it reads the disk for itself, as an engine that keeps no state, and ends with that
reading's answer or refusal. The next early refresh waits for a new event.

### 2.4. When the watch cannot prove

| Proof | Used when | Cost at each question |
|---|---|---|
| The watch | on Linux, WSL included, every watched path on ext4, tmpfs or overlayfs, no submodule checked out, no input in case 3, and every watch granted within a quarter of the user's limit | about 0.1 ms, and 0.8 ms more where the package is in case 2 |
| The digest: ADR-25.2.10's, over every input read again, with no buffer and with the name of the branch `HEAD` names, on which a refusal's `next:` line can depend | anywhere else: macOS, Windows, `/mnt/c`, a network disk, a refused watch | 14 ms here, and more with the tree |
| None: a fresh build | the digest cannot be taken, or the state is over its memory bound | a build |

Under the digest, a state is kept only when the digest taken after its build equals the one taken before. A file system
or a platform joins the watch when it passes AC-601. `TESSR_WATCH=0`, read when the engine starts, turns the
watch off. `tessr system engine status` names the proof on its line `kept`, and the engine's log says when it changes.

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
- **Early, after a write**, once the writer has closed the file or renamed it into place.
  - For 60 s after a question, an early refresh follows each write.
  - After that, early refreshes take at most a tenth of one core: one that used `c` ms is followed by a pause of
    `9c` ms. When the pause ends with something changed, a refresh runs, so the state always catches up with the
    writers.
  - They write no file and are no activity: the engine still stops 10 minutes after its last request.
  - One gives way to questions until a question waits for it.
- **Memory.** The kept states hold at most 256 MiB together, by the engine's own count (`TESSR_KEPT_STATE_BYTES`). A
  state that alone is larger is not kept. Beside them, the engine holds the states being built and those that answers
  under way still read.

### 2.7. The audit

An engine about to stop for idleness proves its state, builds a fresh one and compares the two. If they differ, it logs
both, and the next engines of that build use the digest in that clone. It costs one build per engine life.

### 2.8. One state for each environment

A kept state belongs to the environment that it was made in (ADR-3.2.2), with its proof, its refresh and the questions
that wait for it (AC-draft-7f91a5-1).

- **A refresh serves the questions of its environment alone**, and one runs at a time in each. So a question waits for
  two refreshes of its own environment at most, and never for another's.
- **A state holds its environment**, in which its early refreshes and its audit run. Early refreshes are made for each
  environment that asked in the last 60 s, then for the one that asked last. The tenth of a core of section 2.6 is for
  all of them together. The audit takes the state of the environment that asked last.
- **To make room**, the engine drops states in the order that ADR-3.2.2 gives for memories. It drops the state alone,
  and the rest of that environment's memory stays.
- **What it costs** (inferred). Three environments, such as an agent's shell, its MCP door and its hook, build three
  states and refresh three after a write. What is keyed by content, a document's blocks among it, is made once for all.
- **What breaks if this is wrong.** Shared, a state gives one command the documents that another's ignore rules or
  clean filter show.

## 3. Why

- **No other exact proof fits the time.** Comparing the times of every path takes 1.2 ms at best here, in C, and at
  least 90 ms for 68 000 paths.
- **A proof at each question, not a flag.** A flag set by an event and cleared by a refresh is wrong as soon as a
  refresh fails or an event comes during it.
- **One rule for the inputs, not a list of files.** A list misses names, such as `commondir`. Under the rule, a name
  nobody foresaw in a git directory costs a refresh, not a stale answer.
- **The protocol of section 2.3 is checked by a model**, `models/kept-answer/KeptAnswer.tla`, in TLA+. A change to
  section 2.1 or 2.3 changes the model in the same commit. Its bounds: one input of each kind; two clients with one
  question each and three writes, or one client with two questions and four writes, or either with a restart and one
  write less; a queue of one event, or of two in the run with four writes; any number of errors. That every question
  ends is checked with two writes. Nothing is proved beyond these bounds, and the file says what it leaves out.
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
- **What breaks if section 2.2 misses an input**: a stale answer until another input changes. The trace of
  AC-601 stops a new read from joining unlisted, the audit finds what the trace missed, and `tessr check`
  never depends on either.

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
- AC-draft-7f91a5-1 — A kept state serves the commands of its own environment alone
- AC-607 — The model of the kept state is checked by CI when it or its record changes, and one broken variant must fail
