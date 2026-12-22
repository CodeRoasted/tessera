# ADR-15 — The watcher

## 1. Context

Agents wait on `tessr find`, `tessr brief` and the Prompt hint all day, and each of the three builds its view of the
clone again at every question: 500 to 900 ms for a command on this repository (2026-12-22, AMD Ryzen 7 7800X3D under
WSL2). The time asked of them is 1 ms in the engine and 10 ms for the whole command, warm.

An answer from memory meets that time only if the engine can prove, in a fraction of a millisecond, that nothing it
read has changed. Reading every input again, as the editor's warm graph does (ADR-25.2.10), takes 14 ms here and grows
with the tree. On Linux the kernel can tell the engine what changed instead.

## 2. Decision

- **The engine keeps one state for three reads, and watches its inputs** (RUL-119). `tessr find`, `tessr brief` and the
  Prompt hint of the working tree, asked from the command line, the hook or the MCP door, answer from a **kept state**:
  the judged working tree with every table the three read. At each question the engine proves that state, or refreshes
  it first.
- **Nothing else reads it.** `tessr check`, every command that writes, every plan and every other read build afresh. A
  `brief` asked over an editor's buffers does too, since a buffer is on no disk.
- **What stays withdrawn: a watcher that fills the Derived index.** The index is filled on demand, by the request that
  needs a record. The cost that watcher was meant for, the cold rebuild, came from the `fsync` of every index record.
- **Watch, never mint** (RUL-14). No event and no refresh moves a `refs/tessera/*` ref, and none writes a Derived index
  record that no request asked for (AC-31).

### 2.1. What an answer guarantees

- **Fresh.** Let a question be sent at instant `s` and answered at instant `r`. For every input, the answer uses a value
  that the input held between `s` and `r`. So every write whose system call returned before `s` is in the answer.
- **One state per answer.** An answer reads one kept state from its first step to its last.
- **The same bytes.** On a tree that nobody writes, the answer is a fresh build's, refusals and exit codes included.
- **Slower, never different.** Where the engine cannot prove its state, it answers more slowly. The answer says nothing
  of it, and `tessr system engine status` names the proof in use and why (section 2.4).

**The one limit: a write through a shared memory mapping.** It counts when its writer has unmapped and closed the file.
Until then neither the kernel's events nor the file's times show a second store to a page.

### 2.2. The inputs, and how each change is seen

The three reads have the inputs of ADR-25.2.10's table, without its buffers, and one more: the branch `HEAD` names. A
refusal's `next:` line can depend on it, and two branches at one commit give one key there. A row added to either table
needs its row in the other.

| Input | How a change is seen |
|---|---|
| Tracked files, and untracked files not ignored | a watch on each file and on its directory. The file's own watch sees a write through a hard link that lies elsewhere |
| Directories, empty ones included | a watch on each. One is left out only when git ignores the directory itself and it holds no tracked file |
| A repository inside the working tree that git lists as one untracked folder | a watch on its `.git`, whose `HEAD`, `objects` and `refs` decide that listing, and none on its files |
| The index, `HEAD`, `config`, `config.worktree`, `packed-refs`, `shallow`, `info/exclude`, `info/attributes`, `info/grafts`, `objects/info/alternates` | a watch on the directory of each, filtered by name, in the worktree's own git directory and in the common one |
| Refs, replace refs and each remote's `HEAD` | a watch on every directory under `refs/`, and on `reftable/` where the clone stores its refs there |
| `.gitignore`, `.gitattributes`, `.tessera/` | they are files of the tree |
| Every file outside the clone that git's configuration can name: the system's and the user's configuration, each `include.path`, whether its condition holds or not, the excludes and attributes files, git's default ones where none is named | its bytes, or its absence, read at each question |
| The file a linked `.tessera/registries.toml` leads to, wherever it lies | the same |
| Each Scope's store | watched as a git directory, with the folder that holds the stores |
| The High-water mark file | a watch on its directory, filtered by name |
| A file system mounted over a path of the tree | the kernel's mount table, polled at each question |
| The installed package (ADR-3.3.15) | a watch on its files and directories |

What is no input, and what is fixed for the engine's life, is as ADR-25.2.10 states. An imported Knowledge base is read
once, when its engine starts (ADR-30.2.6), so this section has nothing to watch there.

### 2.3. The proof

The engine holds three things:

- an **epoch**, a counter that goes up by one each time it reads events from the kernel's queue;
- for each path, the epoch of its last event, which is never cleared;
- the kept state, with the epoch at which its reading began and the bytes of the outside files it read.

At each question, under one short lock, the engine reads every queued event, then accepts the state when no path has
an event later than the state's epoch, the outside files hold the same bytes and the mount table has not changed. It
takes a reference to the state, releases the lock and answers from it. An overflow of the queue marks every path.

**Why this is sound.** Linux queues the event inside the writer's call, once the bytes can be read. A write that has
returned has its event in the queue, so a queue read and found empty means that no write returned since the last
reading. A platform joins the watch only when this order is measured there.

**The order inside a refresh.**

1. Read the queue and note the epoch.
2. Watch a file or a directory before reading or listing it, until a listing names nothing unwatched.
3. Read each changed input once, and derive everything from those bytes. A table computed later, at a question's
   demand, reads the state's own bytes and git's objects, never the disk.
4. Publish the state under the epoch of step 1, whatever came meanwhile. A later event makes it unproven by itself.

An error at any step publishes nothing, and the old state stays unproven. The question that ran the refresh answers
from its result. One that waited for another's proves again.

**A published state never changes.** A refresh makes a new one, shares the unchanged parts and replaces the old one in a
single assignment. An answer under way keeps the one it took. One refresh runs at a time.

### 2.4. When the watch cannot prove

| Proof | Used when | Cost at each question |
|---|---|---|
| The watch | on Linux, WSL included, every watched path on ext4, tmpfs or overlayfs, no submodule checked out, and every watch granted within a quarter of the user's limit | about 0.1 ms |
| The key: ADR-25.2.10's, with no buffer, and the branch `HEAD` names | anywhere else: macOS, Windows, `/mnt/c`, a network disk, a refused watch | 14 ms here, and more with the tree |
| None: a fresh build | the key cannot be taken, or the state is over its memory bound | a build |

Under the key, a state is kept as the warm graph is: only when the key taken after its build equals the one taken
before. A file system or a platform joins the watch when it passes the tests of section 6. `tessr system engine status`
names the proof on its line `kept`, and the engine's log says when it changes.

### 2.5. The refresh, full or narrow

A **full** refresh judges the tree and reuses each part whose bytes, and whose facts read from the rest of its document,
are unchanged. A **narrow** one reads one piece of one document again. It gives, table by table, what a full one gives.

A narrow refresh applies when the old document is `P + W + S`, the new one is `P + W' + S`, and all of these hold:

1. `P` and `S` are the same bytes in both, and each of `P`, `W` and `W'` is empty or ends with a line feed.
2. The parser is between blocks at both ends of `W'`. Parsed after the piece before it, the first line of `W'` opens a
   block at the top level or an item of a top-level list, and so does the real first line of `S` parsed directly after
   `W'`, a block of the same kind as before.
3. The facts of the whole document are the same in both: its link reference definitions, its front matter, its headings
   and item numbers, the names it declares and its declared field values. Neither `W` nor `W'` holds a directive, whose
   effect can reach the line after it.
4. Git reads the file as the disk holds it: `git diff-files` lists it, its index entry has neither `assume-unchanged`
   nor `skip-worktree`, and git converts nothing in it, by an attribute or by `core.autocrlf`.
5. Nothing else moved: one regular file's bytes, a document's, and no other input.

**Why this is enough.** The parser reads line by line, and its state decides how it reads the next line. A block that
opens at the top level closes every block before it. So the parser meets `S` in one state in both documents, and reads
the same `S` the same way, moved by an offset. When a condition cannot be shown, the full refresh runs, and that is no
error.

### 2.6. When a refresh runs, and what it may cost

- **At a question**, at once, whatever was spent before. No answer's correctness rests on any other refresh.
- **Early, after a write**, so that the next question finds the work done. It starts once the writer has closed the file
  or renamed it into place, and one runs at a time.
  - For 60 s after a question, an early refresh follows each write.
  - After that, early refreshes take at most a tenth of one core: one that used `c` ms is followed by a pause of
    `9c` ms. When the pause ends with something changed, a refresh runs, so the state always catches up with the
    writers.
  - They are no activity: the engine still stops 10 minutes after its last request.
  - One gives way to questions, except to a question that waits for it.
- **Memory.** One kept state holds at most 256 MiB, by the engine's own count (`TESSR_KEPT_STATE_BYTES`). A larger one
  is not kept. The engine holds the current state, the one being built and those that answers under way still read.
- **Files.** An early refresh writes none.

### 2.7. The audit

An engine about to stop for idleness proves its state, builds a fresh one and compares the two. If they differ, it logs
both digests, and the next engines of that build use the key in that clone. A request that arrives ends the audit. It
costs one build per engine life, on a machine nobody is waiting on.

## 3. Why

- **No other exact proof fits the time.** Comparing the times of every path takes 1.2 ms at best here, in C, and at
  least 90 ms for 68 000 paths. It also misses a second write inside one tick of a coarse clock.
- **A proof at each question, not a flag.** A flag set by an event and cleared by a refresh is wrong as soon as a
  refresh fails or an event comes during it. An epoch that is only compared has no such moment.
- **The design is checked by a model**, `models/kept-answer/KeptAnswer.tla`, in TLA+. It holds sections 2.1 and 2.3 and
  the early refresh of section 2.6. A change to one of these changes the model in the same commit.
  - **What it proves**: every answer is fresh and reads one state, a question runs one refresh of its own, and every
    question ends. Beside it, each `pass-*.cfg` is a run that must pass, and each `broken-*.cfg` takes one rule out and
    must fail.
  - **Its bounds**: four inputs, one of each kind that section 2.2 tells apart; two clients with three writes, or one
    with four; a queue of one or two events; one engine restart and one failed refresh. That every question ends is
    checked with two writes. Nothing is proved beyond these bounds.
  - **The checker**: TLC 1.7.4 and a build of 1.8.0 give the same verdict on every run, and the same number of states on
    each that passes.
  - **What it leaves out**: the parser and the narrow refresh, the key, the audit, and the bounds of time and memory.
- **The kernel was measured** (2026-12-22, Linux 6.18 under WSL2): 20 000 writes and renames by another process on each
  of ext4, tmpfs and overlayfs, none without its event when the call returned.
- **The rule of the narrow refresh was checked** with the product's own parser on every document of up to three lines
  before the cut and three after it, from 15 kinds of line: 2 496 142 cases accepted, none wrong. That check covers
  condition 2 and the front matter. The other conditions are proved by the third criterion below.
- **Why early work follows each write near a question.** A full refresh costs about half a second. Under a flat tenth of
  a core with a cap on the total, a simulated clone where agents write every 5 s and ask every 10 minutes makes 94 % of
  its questions wait for a whole refresh, and 40 % when they ask every 30 s. With this section's rule, 34 % and 13 %
  wait. The rest is the price of the full refresh itself, and falls only as more kinds of edit become narrow.
- **The platform code is Linux's alone.** macOS and Windows have their own event interfaces, with their own order of
  events, to measure and to keep correct for good. The key gives them the same answers with no such code.

## 4. Consequences

- **The first question of an engine still builds a state**, and a change of `HEAD`, of a ref, of the configuration or of
  the ignore rules costs a full refresh.
- **The first answer just after an edit costs what is left of its refresh**, on top of the warm time.
- **A clone with a submodule checked out, or on a disk of the network, is answered under the key.**
- **An engine holds a watch on each file of its working tree.** A user with many clones, or many worktrees, can reach
  the system's limit: the engines started last then use the key.
- **An input that both tables miss gives a stale answer until another input changes.** The fence of the first criterion
  below stops a new read from joining unlisted, the audit finds what the fence missed, and `tessr check` never depends
  on either.

## 5. Alternatives rejected

- **A watcher that fills the Derived index.** It moves the cold rebuild's writes earlier instead of removing them, and
  it cannot keep the per-tip records warm while each costs one history log per Entry.
- **Comparing every path's times at each question, alone or beside the watch**: section 3's cost, for a second look that
  the watch on each file already gives.
- **The key everywhere, with no watch.** It is exact, and takes 14 ms where the engine has 1.
- **Writers that tell the engine**, by hooks: an editor or a `git checkout` tells nobody.
- **An answer given at once and marked as perhaps stale.** An agent acts on it all the same.
- **Git's own `fsmonitor`**: a second daemon and a setting in the user's repository, for the listing alone.
- **One state edited in place under a lock.** An edit waits for the longest answer under way, every question waits
  behind the edit, and one forgotten lock gives a mixed answer.
- **Refreshing only at a question.** The question after each edit pays the whole refresh.
- **Refreshing before the writer closes the file.** It reads half-written files, for work that is thrown away.

## 6. Acceptance criteria

- AC-draft-feeced-1 — find, brief and the Prompt hint answer from the kept state what a fresh engine answers, a write that returned before the question included
- AC-draft-feeced-2 — Where no watch proves the kept state, find, brief and the Prompt hint give the same bytes more slowly, and the engine's status names the proof
- AC-draft-feeced-3 — A narrow refresh of the kept state equals a full one, and is taken only where its conditions hold
- AC-draft-feeced-4 — The kept state is bounded in memory, processor time, watches and files
- AC-draft-feeced-7 — The model of the kept state is checked by CI when it or its record changes, and one broken variant must fail
