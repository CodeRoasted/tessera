# ADR-29 — Reading git objects: one batch reader per request

## 1. Context

Every git invocation goes through one class, `Git` (`src/tessr/foundation/gitio.py`), and every invocation is a
process. A `git rev-parse` costs about 1.1 ms on AC-225's reference machine; a process start costs more on Windows
(inferred, not measured).

Each read call starts its own `git cat-file`, for one object as for a thousand. Counted in process on 2026-11-14, the
engine's `Service` warm, git 2.43.0, on a clone of this repository with its Ledgers fetched:

| Request | git processes | of which `git cat-file` |
|---|---|---|
| `check --tree worktree` | 91 | 25 |
| `check --tree staged --changed`, the edit-time budget's row W edit staged | 105 | 41 |
| `brief ADR-24.2` | 24 | 7 |
| `resolve ADR-24.2` | 19 | 5 |
| `status` | 48 | 12 |

A full `check`'s ancestry questions are asked for the commits after the identity baseline the configuration declares
(ADR-6.2), so its count grows with the commits made after that baseline. On the test suite's fast half, on
2026-11-14, engines started 380 611 of its 472 809 git processes, about 147 per engine start.

## 2. Decision

### 2.1. One object reader per request

- **What reads through it.** Every read of a git object that an engine request makes: an object's bytes, its type,
  its id, whether it exists, a commit's parent. It is one `git cat-file --batch` process per request and object store,
  the clone's or a Scope's: the object reader, which runs in that store's object view (section 2.5). It starts at the
  request's first read of the store and never before, and it ends with the request. A request that reads no object
  starts none. Only an object that the store lacks can need one more (section 2.5).
- **What it is asked: object names alone.** A question is a full object id in the repository's object format,
  followed by any sequence of `^{<type>}`, `^<n>` and `~<n>` (`<n>` optional, as git reads it), then optionally by
  `:<path>`: `<id>^^{commit}`, the commit a parent names, is one. It is never a ref name, `HEAD`, an abbreviated id
  or an index path (`:<path>`, `:0:<path>`). A chain is admitted because each operator is a function of the objects
  and the object view alone, so a chain of them is too, and the invariant below holds for any length; `Git.resolve`
  appends `^{commit}` to a name its caller may already have suffixed (`<id>^`), which a single operator would refuse. `Git` refuses any other question as `E-ENGINE-INTERNAL` before writing
  it. Its answer depends only on the objects the repository holds and on the object view, never on when the request
  asks it.
  - A ref is resolved by `git rev-parse` to its id alone, and its object is then asked of the reader (section 2.5).
  - The staged tree is read by the blob ids of the index listing the Judged tree already reads, so one request reads
    the index of a tree once.
- **A question one line cannot carry.** `--batch` reads one question per line and drops a trailing carriage return.
  A question holding a line feed, or ending with a carriage return, is never written to the reader. It is answered by
  `git cat-file -t <question>`, then `git cat-file <type> <question>`, its bytes on the command line.
- **Its flags and environment.** The reader starts as every other command of the object view does (section 2.5), with
  `LC_ALL=C`, `GIT_OPTIONAL_LOCKS=0` and no prompt. A reader is identified by its view and its object directory. It
  reads no index path, so a commit hook and the clone share one reader.
- **One mode.** `--batch` alone. A question about an object's id, type or existence reads the header and drops the
  bytes. `--batch-check` is not used.
- **Shared within the request.** The request's threads share its reader, the attribution pool's workers included
  (ADR-3.3.8): one exchange at a time, an exchange being a list of questions written while their answers are read, so
  no exchange blocks on a full pipe, whatever the number of questions or the size of the answers.
- **Outside a request.** A read made outside an engine request, or on a thread that outlives its request, starts its
  own reader and ends it before the read returns. The scratch object directory that holds a converted blob (`Git`'s
  committed bytes) has a reader of its own, ended before the directory is deleted.
- **Only the object reads change.** Every other git invocation runs as it does without the reader: one process per
  call, asked each time a caller asks.

### 2.2. A failure is the request's answer

- **A reader that cannot start** is refused as any git start is: `E-GIT` when git cannot be run, and
  `E-ENGINE-EXHAUSTED` when the OS refuses a descriptor or a process (UG-19.1).
- **A reader that fails** is ended, with every process it started, and the request answers `E-GIT`, exit 2, located
  at `git cat-file`, quoting git's standard error. A reader fails when it:
  - ends before an answer is complete;
  - answers out of protocol: a header other than `<id> <type> <size>`, `<question> missing`, `<question> ambiguous` or
    `<id> submodule`, which git 2.56.1 answers for a submodule's path, or bytes not followed by a line feed;
  - exits with a status other than 0 within 1 s of its input being closed.

  *Amended* on 2026-12-17: a reader that has not exited 5 s after its input was closed no longer
  fails.
- **A reader that answered every question and exits late is ended, and the request's answer stands** (*amended* on
  2026-12-17). Once its input is closed, the reader's exit is awaited for 1 s. A reader still
  running then is ended with every process it started, as a failing reader is, and reaped before the request
  answers. Nothing is recorded in the request's scope, so its answer and its writes are those of a reader that exited
  0. A status the reader would have exited with after that second is never read.
  - **What is logged.** In the engine, one line in the engine log names `git cat-file --batch`, the request's method and
    path, the 1 s it waited and whether git wrote to its standard error, never what: git's text can hold a value of the
    command's environment (ADR-3.2.2). A second such line is written no sooner than 60 s after the one before it and
    counts the readers ended since, so a git that is late every time adds at most one line a minute. The answer carries
    no notice, since nothing in it is less true. A reader in a process with no engine log is ended the same way, and
    nothing is written.
  - **Nothing outlives the request.** The reader is ended and reaped inside the request, so no git process of a
    request is running when its answer reaches the client (AC-306), and there is no reaper and no process left
    behind. The engine's process budget (AC-244) is unchanged: a late reader holds its processes for at most 1 s
    longer than one that exits at once, two on Windows behind Git for Windows' launcher (section 4.1), and always
    inside the request that started it. A start refused because the budget is spent still answers
    `E-ENGINE-EXHAUSTED`.
  - **Why.** The answer is the exchange's, checked question by question: every header in protocol, every object's
    bytes counted and followed by a line feed. A late exit adds no doubt about bytes already read and checked, and
    the request's writes, made from those bytes before the reader is closed, already outlive it whatever its exit. On
    a hosted Windows runner, a reader that had answered every question had not exited 5 s after its input was closed,
    and the `adopt` it served answered `E-GIT` after its effect had happened (2026-12-16). Its standard error was
    empty. On a Linux desk the same close took a median of 1.5 ms and at most 68 ms under load. 1 s is more than ten
    times that maximum, and it bounds what a stall costs a user.
  - **Not chosen.** A background reaper that answers at once and ends the reader later. A reader outside the engine
    has no later: its process may exit first and leave the reader orphaned. In the engine, the process would outlive
    its request, so AC-306's "every git process has exited when the answer reaches the client" would no longer hold.
    The budget would also charge its process to no request, so a later request could be refused `E-ENGINE-EXHAUSTED`
    by a reader nothing owns. All of that to save at most 1 s, on the rare request that meets a stall. Keeping 5 s and
    serving the answer was not chosen either: the stall costs the user 5 s for the same outcome.
  - **What breaks if this is wrong.** A git that exits non-zero later than 1 s after its input closes, having
    answered every question in protocol, is served as if it exited 0. The only signal lost is a status that comes
    after a complete, checked exchange, and its bytes were already trusted by the request's writes. If the stall
    means git is about to fail on every read, the next request's exchange meets it as an answer cut short or out of
    protocol, and fails `E-GIT` as before.
- **That answer replaces the request's**, whatever the request's code did with the failure. A request during which
  a reader failed answers that failure, never a verdict, a brief, a status or a partial answer. Every later read of
  the same request fails the same way, and no reader is started again in that request.
- **Nothing that outlives the request is written once its reader failed**. From the moment a
  reader's failure is recorded in its request, no write of that request reaches state that outlives it: a record of
  the Derived index, on disk or in the record cache; the warm graph and anything a kept graph computes lazily; the
  hint's token sets; and every memo the `Service` keeps across requests. Each such write goes through one of a few
  stores, and each store drops a write made while its request's scope holds a failure. A failure is recorded before
  it is raised, so anything computed from a caught failure is computed after it, and dropped; a write computed from
  reads that all succeeded before the failure may be dropped too, and costs its recomputation on the next request.
  The Ledger refs a side effect writes are not such state: they are the side effect, and its phase says whether it
  happened (below).
  - **The runtime files are not such state either**, and their writes are not guarded. Each records a side effect
    or an order, not an answer a request computed:
    - the high-water marks (`high-water.json`): the Ledger heads a fetch moved, a mint's, a sync's or a read's lazy
      fetch, or that a reset or a purge wrote. The side effect has happened whatever the request answers, and a mark
      follows the refs it moved. A mark is set from the counter read at its head, and dropped once the floors and the
      commits read prove it purged; no call site between those reads and the write catches a failure, and every read
      after a recorded failure raises, so no mark is computed from a fallback.
    - the provisional sequence (`provisional.json`): the `k` a provisional mint takes, advanced before the draft is
      written. Dropping the advance after a failure would give the next mint the `k` a draft left on disk already
      holds, two drafts under one Provisional id; keeping it costs a gap, which nothing reads.
    - the door states (`doors.json`): the kill switch's order (UG-6.5), written from no git read, persisted before
      it applies.
  - **What breaks if this is wrong.** A runtime file written from a value a call site computed after catching the
    failure: a mark wrong that way refuses a later fetch `E-ALLOC-REGRESSION`, or misses a Ledger that moved
    backwards. So a runtime file stays outside the guard only as these three are, a side effect's own record or an
    order; any other a request writes from what it read goes through a store's guard.
  - **Why.** The failure replaces the request's answer whatever its call sites do (above), but a write made by a call
    site that caught the failure and carried on, of which there are 36 outside the doors (`except TesseraError`,
    counted on 2026-11-15), would outlive the request: a Derived index record survives the engine, and is read as an
    answer by every later request of the same build. Today that is guarded only by AC-307's last clause, proven
    request by request on one fixture's exchanges. Guarded at the stores, it holds for every call site, present or
    future, and its proof is one test per store.
  - **Cost.** One look at the request's scope per write, and no buffering: a write is made or dropped where it is
    made, so no record waits in memory and no second request can read a record a failed one wrote. The work is
    finding every store that outlives a request and routing it through a guard, and a census that refuses a new one
    that bypasses them. In return AC-307's engine sweep keeps one failure at the first exchange and one at the last
    per request kind, instead of one at every exchange's start.
  - **What breaks if this is wrong.** A store left outside the guard keeps a write computed from a fallback, and the
    next request of any client answers from it, with a stamp that names a coordinate its bytes never came from.
- **A side effect names its phase.** When the request is a side effect, `E-GIT`'s `found` names the phase, while or
  after the side effect ran, and its `next:` is to read the state (`tessr status`, `git status`) before sending it
  again, as `E-ENGINE-INTERNAL` does in those phases (UG-20.1): a mint whose grant landed is never sent again
  blindly.
- **No deadline of its own.** A read waits as long as any git invocation of the request does.

### 2.3. Supported git and platforms

- **git 2.34.1 and later** (ADR-6.2). `--batch`, its `missing` and `ambiguous` lines, and the object names of
  section 2.1 exist at that floor. `--batch-command`, `-z` and the flush of `--buffer` need later gits and are not
  used.
- **Objects that arrive during a request.** A reader that answered `missing` finds an object fetched afterwards: git
  reads its pack directory again when an object is missing (verified on git 2.43.0 with a new pack; not verified on
  2.34.1).
- **Windows.** The reader's input and output are binary pipes. Its standard error goes to a file the engine does not
  hold open, read when the reader fails or ends. A reader holds the pack files it opened for its request's duration
  alone, as a process per read call does. It starts in a process group of its own, as every git under a deadline
  does, and is ended with its Job object (amended on 2026-12-18; built on 2026-12-18, AC-307):
  - Git starts suspended and is put in a Job object of its own before its first instruction, so every process it
    starts is in the job. The engine ends the job from its own process (`TerminateJobObject`) and starts no program.
    It never ends a process found by its number, which Windows can give to a process outside the tree.
  - The job ends every process still in it when its handle closes, so a process git leaves running when it exits on
    its own is ended too: on Windows, no git the engine starts leaves a process behind. On POSIX such a process
    outlives git in git's session, and a git daemon leaves the session, where no group signal reaches it.
  - **What breaks with `taskkill /T /F`:** starting `taskkill.exe` on a loaded runner took up to 2.4 s (hosted
    windows-2025, 2026-12-18), and AC-307 gives a reader's request 3 s once its input closes. A walk of the system's
    process snapshots ends the wrong process when a child's number is given again between the snapshot and the end.
- **One file is git, on every platform** (RUL-195; built on 2026-12-05). Each Tessera process starts git
  by an absolute path: the first `git`, on Windows the first `git.exe`, among the absolute directories that the
  `PATH` of the git view's environment names, in the order `PATH` gives them. In the engine, it is found once in each
  environment (ADR-3.2.2). A relative or an empty entry of `PATH` is skipped, so the current directory, which is the
  clone's root for the engine, is never searched; on Windows a `git.bat` or a `git.cmd` is never git. No git found is
  `E-GIT`, and so is a file that no longer starts, and each is looked up again at the next git call.
  - **What breaks if this is wrong.** Started by its bare name, `git` on Windows is looked up in the current
    directory before `PATH`. A repository that carries a `git.exe` at its root then has it run by the engine, with
    the user's rights, at the first `tessr` command in a clone of it.
- **On Windows, the engine starts git's own binary for a subcommand that stays in the clone** (RUL-195;
  built on 2026-12-05). Git for Windows puts a launcher first on `PATH`, `<root>\cmd\git.exe` or
  `<root>\bin\git.exe`. The launcher sets `MSYSTEM`, sets `PLINK_PROTOCOL` and `HOME` when they are unset, prepends
  three directories to `PATH`, starts the real binary and waits for it, so every git started through it is two
  processes.
  Measured on 2026-12-04 (Windows 11, 16 logical CPUs, Python 3.12.10, Git for Windows 2.55.0), one `git rev-parse`
  started with its output piped and read to the end, 100 calls on one thread: 17.3 ms at the median through either
  launcher, 9.0 ms by the real binary. Under two doors a refused `resolve` took 359 to 406 ms at the median through
  the launcher and 187 ms by the real binary.
  - **Found by asking, never by naming a layout.** Call L the file the rule above finds. Once in each environment,
    before it starts a git by L, the engine asks L for `--exec-path`, whose answer a variable can change; call the
    answer E. The real binary is `R = E\..\..\bin\git.exe` when all four of these hold, and R is L otherwise:
    1. E is an absolute path with a drive or a UNC root;
    2. R is a file, and is not L;
    3. L is the same file as `<root>\cmd\git.exe` or `<root>\bin\git.exe`, `<root>` being `E\..\..\..`, compared
       by file identity, never by spelling;
    4. R, asked `--exec-path`, answers E byte for byte.
  - **Condition 3 keeps a launcher Tessera does not recognise in the path of every call**: a package manager's
    shim, a company's wrapper that sets a proxy or a `GIT_SSH`. Such an install costs a process more per call and
    behaves as it did; a Scoop install, a shim before the launcher, stays at three processes a call (read in
    Scoop's manifest, not measured).
  - **Condition 4 is a second producer.** The launcher and the candidate each say where the installation is, and
    they must agree before the engine trusts the candidate.
  - **Nothing in the rule names `mingw64`**, so an ARM64 or a UCRT64 build, whose binary sits in another directory,
    is found by the same four conditions. A Cygwin or an MSYS2 git has no launcher and answers a POSIX path, which
    condition 1 leaves alone.
  - **The engine starts R with `MSYSTEM` removed from its environment.** The launcher sets `MSYSTEM` and prepends
    its directories whatever the environment holds. The real binary does both only when `MSYSTEM` is unset or empty
    (read in both sources). A command sent from a session that exports `MSYSTEM`, Git Bash among them, hands it
    on to every git. Measured on 2026-12-05 on the same machine, two runs: started with `MSYSTEM` set and a `PATH`
    that names none of Git's folders, the real binary cannot run a shell (`cannot spawn`, exit 128, where both
    launchers succeed), so a filter, a hook or a `textconv` fails there; started with `MSYSTEM` removed, under that
    `PATH` and under a Git Bash session's, it gives its children the launcher's environment but for the order of
    `PATH`. The engine removes the one variable whose presence stops the real binary from setting itself up, and
    writes none of what Git for Windows computes.
- **Every git subcommand the engine runs is declared with its reach** (RUL-195; built on 2026-12-05). The
  catalog stands where git is started (`Git`), one line per subcommand. The reach is `remote` for `fetch`, `push`,
  `ls-remote`, `remote`, and any subcommand one of whose forms contacts a remote or runs a credential helper; it is
  `clone` for every other. A subcommand the catalog does not declare is refused `E-ENGINE-INTERNAL` before any
  process starts, on every platform, so the Linux suite fails on a subcommand added without its reach. On Windows the
  engine starts a `clone` subcommand by R and a `remote` subcommand by L. How a fetch or a push finds `ssh`, a
  credential helper, a proxy or a company's wrapper is then how a user's own `git` finds them, since it is the same
  process tree.
- **L and R are facts of one environment**, and the engine remembers them for it alone. The engine's log says once
  for each L, however many environments find it, whether git starts by R or by L, and names neither: each lies in a
  folder of `PATH` (ADR-3.2.2, *Secrets*). When the file of L or of R no longer starts, the request answers `E-GIT` naming that path, the
  engine forgets both, and the next git call of that environment resolves them again.
- **Only the engine looks behind the launcher.** A door or a command that runs a handful of gits would pay the two
  questions to save fewer process starts. The first rule above holds for every process, since it starts none.
- **What the reach does not cover.** A transport that git starts by itself inside a `clone` subcommand. An object
  command starts none, since it runs in a view, and the engine fetches what it lacks by L (section 2.5). In a partial
  clone, a `status` that looks for renames can still fetch a blob from the promisor remote, and that fetch is a child of
  R (the engine sets no `GIT_NO_LAZY_FETCH`). There the guarantee is Git for Windows' own design. Its real binary,
  started with `MSYSTEM` unset, sets the same three variables and prepends the same directories as the launcher (read in
  its sources from 2.26.0 to 2.48.1; measured on 2.55.0, where one of the 32 variables a child receives differs,
  `PATH`). Two differences remain: `%HOME%\bin` stands before the bundled tools in the `PATH` the real binary builds and
  after them under the launcher, and the launcher alone reads the `MSYS=` lines of `<root>\etc\git-bash.config`.
- **What breaks if this is wrong.** A local read behaves differently by R than by L: a filter, a `textconv` or a
  reference-transaction hook found in `%HOME%\bin` first. A Windows user then sees a `check` verdict or a hook's
  outcome differ from what their own `git` gives. No push, no fetch and no credential is in that set outside a
  partial clone.
- **Fewer gits per request is the larger lever, on every platform**, and another decision (section 5, deferred).
  This rule halves what each git costs on Windows and leaves their number as it is.

### 2.4. A configured value reaches git as a checked operand

*Decided and built on 2026-12-13 (AC-561, AC-562).*

**The problem.** Two values a commit writes reach git's command line: `[allocator] remote`, the name of the remote
that holds the Ledgers (ADR-1), and a scope's `url` (ADR-33.2.3). git reads an argument that begins with `-` as an
option wherever it stands before the repository operand, and no `fetch`, `push` or `ls-remote` Tessera starts marks
where its options end. The remote's name reached `git ls-remote` before Tessera checked that the clone has that
remote, and a scope's URL was checked only for being non-empty.

**The rule.**

- **A remote's name is checked before git takes it.** A remote's name that Tessera places on a git command line,
  `[allocator] remote` and each name that `git remote` lists for the clone, is used only when it does not begin with
  `-` and is a valid ref component, as `git check-ref-format` judges `refs/remotes/<name>/HEAD`, which also refuses
  a control character, a space, `*` and `:`; `[allocator] remote` must also be one of the remotes `git remote` lists.
  The checks run in that order, before any git process takes the name as an argument: the first needs no git, and
  `git remote` takes no operand. The empty name is Local mode, as before.
- **A scope's URL is one of the forms ADR-33.2.3 admits**, checked when the configuration is validated, before any
  fetch.
- **Refused at the key, once.** An `[allocator] remote` that fails the first check is refused at
  `.tessera/registries.toml#allocator.remote`: message `the configuration names a remote whose name Tessera does not
  give git: it begins with - or is no valid ref component`, `found` the value, `next:` `set allocator.remote to the
  name of one of this clone's remotes, or to "" for Local mode, and land it`. A name the clone does not have keeps its
  refusal and its `next:` (the remote's rename or addition), now given before any git process that takes the name.
  The code is that of the reading that meets the name first. A command that judges a tree's configuration, `check`
  and the commit hook, refuses it `E-CONFIG-SCHEMA` by the remote's format, as it refuses every key of that tree, and
  states it once (ADR-8.2). A command that locates the coordinate without judging a tree, `tessr system fetch`, `tessr
  mint` and `tessr sync` among them, refuses it `E-CONFIG-SOURCE`, before the configuration is validated, as every
  refusal of the coordinate. Message, `found` and `next:` are the same under both codes. A scope's URL is refused
  `E-CONFIG-SCHEMA` at its key (ADR-33.2.3).
- **A `next:` line carries only checked values.** Every operand of a command a `next:` line writes is fixed text or a
  value that passed this section's checks. A refused value is written only in the refusal's `found`, between double
  quotes (UGD-20.1).
- **No ref's name stops a command** (AC-610). A ref's name is written by whoever may push. Git lets it hold U+0085,
  U+2028, U+2029 and bytes that are no UTF-8, so a list that git prints is cut at its line feeds and nowhere else, and a
  name that is no UTF-8 is still read. A ref under `refs/tessera/` with such a name is judged as the same commit under a
  name such as `x;y` is, and is printed as ADR-26.2.24.11 rules. **What breaks if this is wrong:** one push stops
  `fetch`, `status`, `check` and `mint` in every clone that fetches it.
- **A remote the clone lists and cannot name is skipped.** Where a command reads every remote the clone lists, as the
  search of the other remotes for a Ledger, a clear's default branches and the commit hook's reading of a clone made
  empty do, a name that fails the first check is read as if the clone did not have it. The engine's log says once per
  engine that it skipped one, without its name, which a variable can give (ADR-3.2.2, *Secrets*).
- **Each remote command marks the end of its options.** Every `fetch`, `push` and `ls-remote` Tessera starts writes
  `--end-of-options` immediately before its repository operand, and every argument before it is an option written as
  one argument (`--depth=1`, never `--depth` then `1`). In any other git command, an argument that begins with a
  configured value is built from an object id instead.
- **The spawn point refuses an unchecked operand.** The one place every git process starts (section 2.3), which
  already refuses an undeclared subcommand, refuses a `fetch`, `push` or `ls-remote` whose repository operand did not
  pass this section's checks: an internal error, and no process starts. A call site that misses the check fails in
  the tests rather than at a user's.
- **A plan prints what it runs.** `tessr system fetch --plan` prints the git command it would run, `--end-of-options`
  included. A `next:` line writes the command a user types, without it: a checked value cannot begin with `-`.
- **Every schema.** The checks apply to every configuration schema this tool reads, with no bump: a bump would leave
  the configurations of the earlier schemas unchecked.

**Why.**

- The check gives the user a refusal located at the key, and keeps an unchecked value out of every `next:` line,
  which an agent is told to run. The marker makes a call site that misses the check fail closed. Either alone leaves
  the other's gap.
- `--end-of-options` exists in git since 2.24, below the 2.34.1 floor (section 2.3), and `fetch`, `push` and
  `ls-remote` read their options with the parser that honours it (from git's documentation; run here on git 2.56.1
  alone, not on 2.34.1). `--` is not the marker, since for some git commands it starts a list of paths.

**What breaks if it is wrong.**

- **Too strict.** A remote whose name begins with `-`, which `git remote add -- <name>` accepts, cannot hold the
  Ledgers until it is renamed, and is skipped where a command reads every remote: a Ledger held only on it is not
  found by the search of the other remotes. A scope served only over plain http or the git protocol must be served
  over https or ssh.
- **Too loose.** A call site the check misses would hand git a value from a commit where git reads options. Two
  producers stand against it: the spawn point's refusal, and the criterion's recorded argument lists, which hold the
  marker before every repository operand.

**Alternatives rejected.**

- **Shell quoting alone**, as `next:` lines quote every operand: it keeps a value one word for the shell, and git still
  reads that word.
- **The marker alone.** git would no longer read the value as an option, but the refusal would come from git, not
  located at the key, and a `next:` line could still print an unchecked value.
- **Refusing a listed remote that cannot be named.** One such remote in a clone would stop the commit hook there,
  for a remote the configuration does not name.
- **A notice for a skipped remote.** A new notice family, printed on every command, for a remote that no other
  command of Tessera reads.

### 2.5. The object view

Tessera remembers what git says of an object named by its full id, in memory and in the Derived index, and `tessr check`
trusts it. Any git command may read any setting or ref: `log.follow=true` adds commits to a `git log` of one file, and a
replace ref gives a blob another text. So the engine lists none of them. It asks where git finds none.

- **The object view is a git directory of the engine's own, one for each object store**: the clone's, and that of each
  Scope (ADR-33.2.3). It holds a `HEAD` that names no commit, an empty `refs/`, copies of the store's `shallow` and
  `info/grafts`, and a `config` of fixed lines: the object format, `core.bare`, `core.longPaths`, `core.attributesFile`,
  which is `/dev/null`, and `core.commitGraph`, which is `false`. So git finds there no setting, replace ref, mailmap,
  `.gitmodules` or attribute of the clone.
- **No git that Tessera starts reads a commit-graph.** Git checks the header of this file and trusts the rest, so one
  changed byte gives a commit another tree or another parent. The view's `config` turns it off. For a command that runs
  in the clone, `core.commitGraph=false` stands beside the settings that ADR-6.2 fixes in the environment.
- **A git on a repository of Tessera's own gets a short, relative name for it.** Git for Windows refuses a `GIT_DIR` of
  more than 220 characters. So for a view, git starts in the git directory that the view serves, and `GIT_DIR` is
  `tessera/view/<name>`. For the client's own view (below), it starts in the folder that holds the view. For a Scope's
  store, its `git init` included, git starts in the store, and `GIT_DIR` is `.`. A fetch apart (below) starts in the
  working tree, from which a relative URL counts, and its repository is named from there. In a linked worktree, that
  name goes up by `..`, so git starts at the tree's path with every link resolved. Where the full path is shorter, or on
  another drive, git gets that. A relative folder of the caller's `GIT_ALTERNATE_OBJECT_DIRECTORIES` still counts from
  the top of the working tree: the engine writes it in full.
- **Such a repository lies deeper than the clone, so Tessera handles its long paths itself.** Without
  `core.longPaths=true`, Git for Windows opens no path of 260 characters or more. A view's `config` sets it. For a
  Scope's store and a fetch apart, Tessera adds it to the settings in the environment (ADR-6.2). Git reads the `config`
  of a repository before it obeys the setting, so a view has a short name (below). Tessera's own reads and writes of a
  view and of a fetched pack use the `\\?\` form of Windows, which no setting of the machine changes. The clone's own
  `core.longPaths` stays the user's.
- **No path of a clone that the build before the object view accepts is refused.** Measured on Windows with git 2.56.1,
  at 11 lengths from 100 to 220 characters (2026-12-25), with Windows' own long paths on and off:
  - a clone that lacks no object answers up to 220, and up to 215 with them off;
  - a partial clone answers up to 215, and git itself makes none at 220;
  - a clone with a Scope named `pub` answers up to 200, where the build before stops at 150. At 210, `tessr system
    fetch` is refused, since git no longer finds the view of the Scope's store.
- **In a view, git has an environment of its own.** `GIT_DIR` names the view, and `GIT_OBJECT_DIRECTORY` the store's
  objects. `GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL` and `GIT_ATTR_NOSYSTEM` leave out the files of the system and the
  user. The engine drops every other variable of the command's (ADR-3.2.2) whose name starts with `GIT_`, save
  `GIT_ALTERNATE_OBJECT_DIRECTORIES`, which says only where objects are, and those that start with `GIT_TRACE`, which
  change no answer.
- **For root, git starts in the repository itself and finds it there** (ADR-3.2.2): a view, that of a fetch apart or a
  Scope's store. So `GIT_DIR` names none of the three, and each variable that names a store of the clone or of a Scope
  does it by a path from that folder. Root's `tessr` runs no `git init`, and makes an empty store itself.
- **A git that Tessera runs on a repository of its own is led to no other.** Such a repository is a view, that of a
  fetch (below) or a Scope's store. `GIT_DIR` names it, save for root (above). The engine drops `GIT_NAMESPACE`, `GIT_QUARANTINE_PATH`,
  `GIT_REFERENCE_BACKEND` and each variable that `git rev-parse --local-env-vars` prints, save those that Tessera sets
  and, for a fetch, the caller's settings (`GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`). Else a `GIT_OBJECT_DIRECTORY`
  or a `GIT_COMMON_DIR` of the caller's makes the `git gc --prune=now` of a Scope's store delete the clone's own
  objects, commits that were never pushed included.
- **Eight commands always run in it**: `blame`, `cat-file`, `diff-tree`, `log`, `ls-tree`, `merge-base`, `rev-list` and
  `show`. None of them ever runs in the clone, where git fetches what it does not find. The table of git commands
  (section 2.3) says of each command whether it runs in the view or in the clone. One function starts git and reads that
  table, and it refuses a command that the table does not name. `HEAD` or a branch does not resolve in the view, so the
  engine turns a name into its id first.
- **Text not yet committed is blamed there too, as a commit.** The engine writes the commit, its trees and its blobs in
  a folder of their own, which git reads beside the store, and then deletes the folder. For root, a path from the view's
  folder names the store there too (ADR-3.2.2). The commit's tree is the index's, with the judged text of each file. A
  file that a merge leaves unresolved, and that is not judged, stays in it with a version that the index holds: were it
  absent, git would take a new file of the same text for that file renamed. The commit's parents are the commit of
  `HEAD` and those that `MERGE_HEAD` names. Its date is 2100-01-01, so git reads it before the commits it follows. A
  line that git credits to it is the Judged tree's. In a repository with no commit yet, every line is, and git is not
  asked.
- **Every other command runs in the clone**, since it needs the index, the working tree, a ref or a remote. As for every
  git that Tessera starts, `GIT_NO_REPLACE_OBJECTS` in its environment hides the replace refs (ADR-5.2). `diff-index`
  also takes `--ignore-submodules=none`, or `dirty` for root (ADR-3.2.2): no other setting changes what it says of the
  index.
- **Of what git says of objects, only an answer given in the view is used again without asking git.** The client keeps
  nothing of its question (below). An answer of another command, given in the clone, serves only a later request of the
  same environment (ADR-3.2.2), once the engine has proved that the clone's own files are the same (ADR-25.2.10).
  AC-639 holds each new command to these rules.
- **The engine trusts no view that it did not write.** It writes and deletes none before it holds its lock. Then it
  deletes those it finds, the Scopes' and those of another account's engine included, whatever stands in the place of
  their folder, and writes the clone's. Where it may not delete a folder of views, such as one that root's engine left,
  it renames that folder to `.view.<n>` beside it, `<n>` being the first free number, and the command is answered. It
  never reads such a folder, and each engine that starts deletes those that it may. Where it may not rename it either,
  the command is refused as ADR-3.2.2 says. It writes each other view at its first use, in a folder beside, then renames
  it into place, so a view is there whole or not at all.
- **A view lies in the git directory it serves**, at `tessera/view/<name>/`: the worktree's, which the engine opened
  when it started, for the clone's objects, and the store itself for a Scope's. The name is the first 40 bits of the
  digest of its files, names and bytes, in 8 characters of base32. The key of a record holds the whole digest. A view
  never changes: other bytes in `shallow` or `info/grafts` make another one. Its files name no path of the machine, so
  two clones have the same digest. A view is no state of Tessera, so `tessr setup clear` has nothing to clear where
  views alone are left.
- **A view belongs to no environment, and where a store lies belongs to one** (ADR-3.2.2). The digest covers every byte
  of a view, so all environments use it. One `git rev-parse`, in the clone or in the Scope's store, says where the
  objects, `shallow` and `info/grafts` lie, and the object format, once for each store in each environment that an
  engine answers in. An engine asks it once more for itself, in its own environment, before its first request. So a `git` that answers for another clone misleads its own environment alone, and no view is
  written there.
- **A request keeps the view it chose first**, until it runs `fetch` or `gc`, which can rewrite `shallow`. So a `git
  fetch` that the user runs meanwhile changes nothing under it.
- **Each record says which stores it was read through.** The Derived index is opened for one object store or more: the
  clone's, a Scope's, or both. The key of each record holds the digest of the view of each of these stores, unless its
  kind is listed. The list names the kinds made from texts alone, each with its id or digest in the key, as `scope`,
  whose key is a blob's id. An index opened for no store finds and keeps the listed kinds alone. What the engine
  remembers in memory from one request to the next follows the same rule, whether one environment or all find it again
  (ADR-3.2.2). So a kind that its author forgets to list costs time, and is never wrong. The view does not make an
  answer true for ever: one given while `shallow` cut the history is wrong once `git fetch --unshallow` has run.
- **A record that stops the engine is made again.** A record can be whole and still wrong, as one written when git read
  a damaged file. A read that ends in a defect of the engine may have met one. So the engine deletes the Derived index
  and what it remembers of it, says so in its log, and answers the read again, once. If the second run fails too, the
  index was not the cause: the request is `E-ENGINE-INTERNAL`, save where one file, or an older version of one, is the
  cause (ADR-40.2.5), and this engine deletes the index for a defect no more.
  After a side effect that ends in a defect, the engine deletes the index in the same way, and never runs the side
  effect again.
- **Where the engine asks for a base, it asks `merge-base` for all of them** (`--all`), and takes the one with the
  latest committer date, then the smallest id. Of several, git alone names one or another as a commit-graph comes or
  goes. A base whose committer line holds no date has the date 0, as in git.
- **An object that the store lacks is fetched or refused, never read as absent.** A partial clone lacks objects that its
  trees name. So does a clone that borrows from one, and a damaged one. The engine never asks which clone it is in. It
  proves each absence:
  - **A path.** `missing` says both that no tree holds the path and that an object is not there. So the engine reads the
    trees of the path, from the commit down, by the same reader. The path is absent where a tree that the store holds
    has no such entry, or where the path goes on below a file or a submodule. A submodule's commit is no object of the
    store, so it is absent too. In every other case the store lacks an object, whose id the last tree gives. A path that
    `git cat-file -t` reads (section 2.1) is proved the same way.
  - **A parent**, `^<n>` or `~<n>`, is absent only where the commit has no such parent as the view gives them: none for
    a commit that `shallow` lists, those of its line in `info/grafts`, or else its own `parent` lines. An id in capitals
    in either file is the same id, as git reads it. So a commit whose parent was lost is never read as the first of the
    history.
  - **An id alone, or with `^{<type>}`,** names an object that must be there, since a tree, the index or a ref named it.
    It is absent only where the object is there and is of another type. The text of the working tree can have an id that
    no store holds, so the engine takes that text from its file, and never reads it by its id.
  - **An object command in the view, other than the reader,** has failed when it exits with another status than 0, or
    prints a line that starts with `error:` or `fatal:` and names an object's id, whatever its status. An id that is
    part of a path, as in the name of a pack, is none. `merge-base` alone can also exit 1 without such a line, which
    says that there is no such ancestor.
  - **The reader, and any other command,** has failed by its status.
- **A ref is read in the clone for its id alone, and its object must be there.** The engine gives `git rev-parse` the
  name of the ref or `HEAD`, with no `^{commit}` and no path after it, then asks the view for the object. Where
  `rev-parse` gives no id, the engine proves that the ref does not exist:
  - **`HEAD`.** `git symbolic-ref --quiet HEAD` exits 0 and names a branch. Only then has the repository no commit yet.
  - **Another ref.** `git for-each-ref` lists nothing at its name, and does not print `ignoring broken ref`. Git leaves
    out a folder that it may not open, and exits 0. So the engine also proves that the folders of refs that a listing
    covers can be opened.
  - **A revision that the user writes**, `main~2` for one, is refused where `rev-parse` gives no id. So its silence is
    read as no answer.
  - **The client, which has no engine yet,** asks one question: whether the commit of `HEAD` holds the configuration
    file, where the working tree holds none. It gets the id of `HEAD` as above. Then it writes a view of its own in the
    system's temporary directory, asks `git cat-file --batch` there for `<id>:.tessera/registries.toml`, and deletes the
    view. It proves an absence and fetches what the store lacks as the engine does. Where the object is still lacking,
    or lies in a damaged pack, the command is `E-GIT`, the commit hook's included, with the `next:` of the clone, below.
  - **A file of the git directory**, `MERGE_HEAD` or `shallow` for one, is absent only where the system says that there
    is no such file. Another failure to read it is `E-GIT`, and each id in `MERGE_HEAD` names an object that must be
    there.
  - **A damaged `MERGE_HEAD`**, which is empty or holds a word that is no id, is `E-GIT`. Over an empty one, git makes
    the next commit with one parent and says nothing. The `next:` keeps the merge a merge:
    `write in .git/MERGE_HEAD, one on a line, the id of each commit that you were merging, which .git/MERGE_MSG names;
    to read an id, where that branch has not moved since: git rev-parse <the branch merged>; if you cannot find it, keep
    every file and let the next commit be no merge: git merge --quit`. Each of the two paths is written in full, the
    worktree's own.
    - **The reader names the commit**, since no other file of git's is sure to hold its id: `ORIG_HEAD` is the commit of
      `HEAD` before the merge, and `MERGE_MSG` most often names a branch. The commit made then has its two parents.
    - **Why the line warns of a branch that moved.** With the id of its new tip in the file, git counts the later
      commits as merged, and their changes never come: the next `git merge` says `Already up to date.`
    - **`git merge --quit` is the last way.** It takes `MERGE_HEAD` away and keeps the index and every file, a conflict
      resolved or not, a staged edit and a new file included. The next commit then holds the other side's changes with
      one parent, so the next merge of that branch stops on the same conflicts.
    - **Rejected:** `git merge --abort`. It deleted a new staged file and wiped a staged edit (2.56.1). Rejected too:
      the file moved aside, which has the effect of `--quit` and does not say it.
  - **A broken ref**, as a crash leaves it with an empty file, is `E-GIT`, and so is any listing in which git calls a
    ref broken. `symbolic-ref` that exits with another status than 0 or 1 is `E-GIT` too. `next:` moves the ref's
    file, whose path `git rev-parse --git-path` gives, into the folder `<git dir>/<ref>.aside`, with a `-` for each `/`
    of the ref and a number where that name is taken (below). Then it gives the command that writes the ref again: `git
    fetch <remote>` under `refs/remotes/`, `tessr system fetch` for a fetched ref of Tessera's and for a Scope's, and
    `git update-ref <ref> <id>` for any other. That id is the last of the ref's reflog, else of `HEAD`'s for its branch,
    or that of the High-water mark for a Ledger. Where there is none, `<id>` stands there, and the line says that `git
    fsck --no-reflogs` lists the lost commit as `dangling commit`.
  - **Where `symbolic-ref` fails**, git does not name the broken ref. The engine reads the file of `HEAD`, then the file
    of the ref that its `ref:` line names, and so on, five refs at most, as git does. The last one is the broken ref.
    The engine follows a line only to a name that starts with `refs/` and that `git check-ref-format` accepts: `ref:
    refs/../config` is a broken line of the ref that holds it.
  - **Where the broken ref is `HEAD` itself**, `next:` moves no file. It says to name the branch of the worktree again:
    `git symbolic-ref HEAD refs/heads/<branch>`. So no line names the file of `HEAD`, nor one outside `refs/`.
- **Whether a store holds an id is a question of its own.** It fetches nothing, its `missing` is an answer, and that
  answer serves the request alone. No read of an object is made this way. Eight callers ask it, and each treats a no as
  a reason to write, to compute again, to refuse, or to leave out a commit that git threw away:
  - the commit of uncommitted text and the converted blobs, for the trees and blobs that they need not write;
  - a plan or a sync, after its fetch, for each commit that the remote listed;
  - the reads of the High-water mark, of the clear's witness and of a purge, for a head that the clone may have pruned;
  - the reads of a Horizon and of a floor, for a commit that a shallow clone may not have;
  - the search of lost Ledger heads (ADR-2.2), for each commit that git's log of a view names and that the engine has
    not read before, and for each on the way from a head to the Ledger. Git may have thrown it away, and no remote is
    asked for it. The head then counts for nothing;
  - the Derived index, for the tip of an earlier record, and the reading of an id that the user gave;
  - a refusal, for each id that git names in a failure;
  - the reading of a text that a Ledger recorded, whose blob the Ledger names: the last text of a released Entry, and
    each text by which the rule on names knows a document (ADR-5.2). That text may never have been committed, so it can
    be in no repository, and no fetch would repair the clone. On a no, the engine fetches the blob, as below, then asks
    again. After a second no, the refusal about a released Entry says `not in this clone` and asks for a rewrite by
    hand. That is safe while the remote cannot be reached: the refusal stays one, and the next request asks again. The
    rule on names compares texts by their ids, so a no hides a title alone, and it takes the one that the number was
    given under.
- **To fetch, git runs in an empty repository of the engine's own, never in the clone.** It lies beside the views, holds
  a copy of the view's `shallow`, and is deleted after the fetch. An engine that starts deletes one that was left. For
  each promisor remote of the clone, until one gives the objects, the engine runs the line below. `GIT_DIR` names that
  repository. The command starts in the working tree, so a remote whose URL is a relative path is the clone's own:

  ```sh
  git -c include.path=<shared git dir>/config -c remote.<remote>.promisor=true -c fetch.negotiationAlgorithm=noop fetch -q \
      --no-tags --no-write-fetch-head --no-auto-maintenance --recurse-submodules=no --filter=blob:none --stdin <remote>
  ```

  - `include.path` gives it the settings of the git directory that all worktrees share, so the clone's login. The ids
    come on its standard input. The repository has no other object, so nothing damaged is in its reach, and one
    `git fetch` is enough.
  - What comes is one pack. The engine moves its files into the folder `pack` of the store, the `.idx` last, so git
    never finds half a pack. Where a file of that name is there, the new pack takes the checksum at its own end as its
    name. Where the store lies on another disk, each file is first copied there under a name that starts with `tmp_`,
    which git's own upkeep deletes.
  - A clone with no promisor remote starts no fetch.
  - It is a git of the command's environment, as one that runs in the clone is (ADR-3.2.2): the command's `git`, its
    access to the remote, and for root the owner checked. A login can be in the settings that the command's variables
    hold, so this fetch keeps them (above), for a Scope's store too.
  - **For root, git starts in that repository and finds it there**, with no `GIT_DIR`, as in a view (ADR-3.2.2). Its own
    `config` names the clone's by a path from its folder (`include.path = ../../../config` in a main working tree),
    since a path from the root of the disk could lead to the settings of a clone put there since, and they can name a
    program. Git takes such a path from a file, not from `-c`. That `config` also gives the whole path of a remote whose
    URL is a relative path (`url.<path>.insteadOf`). A program that the settings name by a relative path is not found
    there, and the request is `E-GIT`.
  - The files of a lost Ledger head are fetched there too, with `--filter=tree:2`, from the Ledger's remote alone
    (ADR-2.2).
- **Git's log of a ref is read from its file**, `logs/<ref>`, whose path `git rev-parse --git-path` gives. For root,
  that file is named from the git directory that `tessr` opened, with no link followed (ADR-3.2.2). `git log -g` looks
  the ref up, and a view has none. In the clone, it would fetch what it lacks. A clone of the `reftable` format has no
  such file. There, `git --no-lazy-fetch reflog show` tells the log in the clone, and fetches nothing. It leaves out
  each entry whose commit git threw away.
- **What it asks for, each by its id.** For a question, the id where the proof stopped. A command that failed in the
  view is never run elsewhere. The engine takes, from its failure:
  - each id that git names and that the store lacks;
  - where there is none, the first object that the store lacks on the way of what the command reads: each commit that
    git or the command's arguments name, its tree, and each path that the arguments give, all proved as above. Git can
    say only `not a tree object`, or name the commit whose tree is lost;
  - with these, for `blame`, `log` and `rev-list`, each id that `git rev-list --objects --missing=print` calls missing
    in the view, for the same revisions and paths. Where it names none, the engine asks for the same revisions with no
    path and `--filter=blob:none`, which gives the trees. This list only saves turns, so its own failure counts for
    nothing.

  Then the engine runs the command in the view again. It goes on as long as a turn asks for an id that no turn asked
  for.
- **It fetches nothing for an object that git finds in a damaged pack.** Before each fetch, the engine asks the view for
  the ids that the first two points give. Where git names a `.pack` file in what it says of them, or in the command's
  failure, the request is `E-GIT`, and its `next:` repairs the pack (below). Where git names the `.idx` file alone, it
  does not find the object in that pack, and the object is fetched.
- **What the system denies the account is not damaged**, and no line may delete or move it. Where the account may not
  open or write a file or a folder of the git directory that the command needs, such as an object's own file, a pack or
  a folder of refs, the request is `E-GIT`. `found` names the path and its owner, and `next:` is that of ADR-3.2.2: a
  copy of the folder where that is enough, else a copy of the whole clone, whose missing objects the next rule brings.
  What lies under `tessera/`, a Scope's store included, has a rule of its own there.
- **Git's upkeep is stopped where a fetch could make it delete what is needed, or run on a damaged store**
  (`--no-auto-maintenance`). So it is on each fetch that the engine starts, that of `tessr system fetch` and of its
  `--plan` included, and on the lines below that fetch one object. In a partial clone that holds a damaged pack and more
  than 50 packs, the `git gc --auto` of 2.34.1 starts the chain of fetches that section 3 tells of. Every other printed
  fetch is git's ordinary command, with no such option: `git fetch <remote>` and `git fetch --unshallow` run in the
  clone, where upkeep finds all of its refs, and the pack's repair fetches into a folder whose refs name all that came.
- **A command that runs in the clone and reads a commit's trees is started once they are proved.** These are
  `diff-index`, `diff`, `status` and `rm`. For each commit that one of them reads, `HEAD` included, the engine first
  runs `git ls-tree -r` in the view, once per request. What it lacks is fetched as above, and a damaged pack makes the
  request `E-GIT` before the command starts.
- **What the store still lacks makes the request `E-GIT`**, as a reader that fails does (section 2.2): that answer
  replaces the request's, and nothing that outlives the request is written. So no record is made from an object that was
  not there. `found` names the first id that git names and that the store lacks: git can also name a commit that is
  there, whose tree is not. Where it names none, `found` quotes what git says. `next:` repairs the store when it is run
  as printed, with git 2.34.1 or later. Root, in the clone of another account, is told to have its owner run it
  (ADR-3.2.2). The line deletes only what git or Tessera makes again: the index of a whole pack, and a Scope's store.
  Every other file that is in the way is moved into `<git dir>`, the git directory that all worktrees share, so what it
  still holds is kept. Each line runs in bash, zsh and fish, save the `unset` below:
  - **A line moves a file into a folder that it makes**: `mkdir <git dir>/<name>.aside && mv <file> <git
    dir>/<name>.aside/`. The name is free when the line is printed: `<name>.aside`, else the first of `<name>.aside-2`,
    `<name>.aside-3` and so on that nothing in `<git dir>` has. So a second repair keeps what the first one kept, and
    `mkdir`, which has no `-p`, stops a line that is pasted a second time. It also keeps apart `refs/heads/a/b` and
    `refs/heads/a-b`, whose `<name>` is the same. The folder of a pack's repair is chosen in the same way (below).
    - **What breaks without it.** A plain `mv <file> <name>.aside`, pasted again after a commit, replaced the file that
      the first run kept. `git update-ref` then set the branch back to the commit before, with exit 0.
    - **`mv -n` is no guard here.** Where the target exists, coreutils 8.32 and busybox move nothing and exit 0, so the
      line goes on over a file that is still in the way.
    - **A move into the folder of a pack's repair is a plain `mv`.** That folder is new or empty when the line is
      printed. Pasted a second time, `mv` refuses a folder `pack` that is not empty, and the line stops with the store
      whole. With a silent `mv -n`, the last move would put the new pack inside the damaged store's folder, where git
      does not read it.
    - **The limit:** a line pasted once its ref is healthy again, and with no folder of that name, sets the branch back
      to the id that it holds. So does one whose ref has no file of its own. The commit that the branch had is in its
      reflog.
  - **A line that runs `git init`, `git update-ref`, `git symbolic-ref`, `mv` or `rm` first unsets each variable that
    would lead it elsewhere.** These are `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_COMMON_DIR`, `GIT_NAMESPACE`,
    `GIT_OBJECT_DIRECTORY`, `GIT_QUARANTINE_PATH`, `GIT_REFERENCE_BACKEND` and `GIT_WORK_TREE`.
    - **Why.** Each can stop the line, and two also harm. Under `GIT_COMMON_DIR`, the `git init` of 2.56.1 sets
      `core.bare=true` in the clone, and `tessr` then finds no working tree there. Under `GIT_REFERENCE_BACKEND`, the
      fetch of a pack's repair writes its refs in the clone. Where that variable names another clone, a command in a
      linked worktree calls a healthy branch broken: the line would move its file aside, then write the branch in the
      other clone.
    - **What is printed.** Where one is set, the line starts with `unset <each that is set> && `. `GIT_DIR` is among
      them if it is set too: left alone, it would tie the shell to the wrong working tree. Where none is set, the line
      has no `unset`.
    - **What the engine knows.** It names the variables that the request's `environment` holds (ADR-3.2.2), never its
      own.
    - **Nothing in the line depends on them.** `GIT_COMMON_DIR` can name another clone, whose store is then the one that
      `next:` repairs. So each git of the line runs from the top of that clone or names its git directory, by `-C <git
      dir> --git-dir=.` or, for a fetch, from the top. Else, once the variable is gone, `git pack-objects` would pack
      the objects of the folder that the shell is in, and the moves take the other clone's packs away. For a ref, that
      directory is the one that holds the file moved: `git rev-parse --git-path` can name the other clone's, which the
      line then writes again as it was.
    - **In fish**, `unset` is an unknown command, so the line stops there and has changed nothing. After its commands,
      it says `; in fish, set -e stands for unset`.
  - **In the clone**,
    `git -c core.commitGraph=false -c fetch.negotiationAlgorithm=noop fetch --no-tags --no-write-fetch-head --no-auto-maintenance <remote> <id>`.
    It brings the object in a partial clone and in a whole one, there with all that lies below it, and changes no ref
    and no setting. `<remote>` is the promisor remote, else the one that the configuration file of the working tree
    names, else `origin`, else the first that git lists. The line ends by saying that the path or URL of another
    repository that holds the object can stand there, since a remote can lack it too. With no remote, `<repository>`
    stands there.
  - **Where a ref, or the `HEAD` of a worktree, names an object that the store lacks**, that fetch can bring `<id>` and
    still exit 1, since git then checks every ref. So the line fetches through a repository that has none:

    ```sh
    git init -q --bare <git dir>/no-refs &&
    GIT_OBJECT_DIRECTORY=<git dir>/objects git -C <top> --git-dir=.git/no-refs -c include.path=<git dir>/config fetch -q --no-tags --no-auto-maintenance <remote> <id>
    ```

    `<top>` is that of the working tree, from which a relative URL of `<remote>` counts. Each path is in full, save the
    repository that `--git-dir` names: from `<top>`, as the engine names one for itself (above). In a SHA-256 clone,
    `git init` also takes `--object-format=sha256`. The folder stays, and the next such line uses it again. Git's upkeep
    would find no ref there, and delete the clone's old packs.
  - **Where the clone's store has a multi-pack-index**, each line here but a Scope's first moves it into the folder
    `<git dir>/multi-pack-index.aside`, or its numbered name, whatever git names. A damaged one can stop every git
    command, the fetch and `git fsck` included, and git does not say which file it is. Nothing is in it alone: git can
    write it again from the indexes of the packs. The folder `multi-pack-index.d`, which a newer git writes, is moved in
    the same way.
  - **Where the object's own file is there and git cannot read it**, the line first moves that file into the folder
    `<git dir>/<id>.aside`, or its numbered name: git refuses to write beside it.
  - **In a Scope's store**, the line says to delete the folder of the store, then `tessr system fetch`, which makes it
    again (ADR-33.2.3).
  - **Where a pack or its index is damaged**, `next:` is one of the four lines below, made of ordinary commands that a
    person can read. It is so where git names one of the two, beside an id or not, where the store's folder `pack` holds
    one of them without the other, and where the checksum at the end of an index is not that of its bytes. The engine
    looks for the last two itself, in the clone's own store, before it prints any line here but the last move's: git can
    read a damaged index and say only that an object is missing.
    - **Where the line puts things.** `<folder>` is the first of `repair`, `repair-2` and so on, in `<git dir>`, that
      does not exist or is empty, nor the folder of that name in the store, so nothing of an earlier repair is in it.
      The lines below show the first, `.git/repair`. In the main working tree, a line starts with `cd <its top>` and
      writes each path from there, as below. In a linked worktree, it has no `cd`, writes each path in full, gives `git
      pack-objects` the options `-C <git dir> --git-dir=.`, and fetches with `git -C <its top> --git-dir=<folder>`,
      `<folder>` named from there. The configuration's path is always in full, since git takes no other there. A
      `multi-pack-index` is moved just after the `cd`.
    - **The index alone.** Where an index is missing or has a wrong checksum, the engine reads its pack whole, and
      compares the pack's own checksum. If it is wrong, the pack is damaged too, and `next:` is one of the lines below.
      If it is right, `next:` writes the index again, and nothing is fetched:

      ```sh
      cd <top> && mkdir -p .git/repair &&
      GIT_OBJECT_DIRECTORY=.git/repair git index-pack .git/objects/pack/<name>.pack
      ```

      Git replaces the index once it has read the whole pack. The empty folder keeps git from comparing each object with
      the one that the damaged index leads to, which can stop it.
    - **The pack.** `next:` takes the history again from `<remote>`, as above. It starts with `while no other git runs
      in this clone, take again what is damaged: `, and the command is one line:

      ```sh
      cd <top> && git init -q --bare .git/repair &&
      git --git-dir=.git/repair -c include.path=<top>/.git/config fetch -q <remote> '+refs/*:refs/all/*' &&
      mkdir -p .git/objects/repair &&
      GIT_ALTERNATE_OBJECT_DIRECTORIES=.git/repair/objects git -c core.commitGraph=false pack-objects --all --keep-unreachable .git/objects/repair/pack < /dev/null &&
      mv .git/objects/pack .git/repair/ &&
      mv .git/objects/repair .git/objects/pack
      ```

      - The first two commands bring all that the remote holds into an empty repository, with the clone's own settings,
        so with its login. Git compares nothing with the damaged store there. In a SHA-256 clone, `git init` also takes
        `--object-format=sha256`.
      - `git pack-objects` then writes a pack of every object that the clone's packs hold, and of all that its refs
        reach. It reads what it needs in either place. It writes in the store, in a folder with the name of `<folder>`,
        since git cannot move a pack to another disk.
      - **The line takes no object out of the store that the new pack lacks**, whatever names it: a branch, a merge, a
        rebase or a cherry-pick in progress, or nothing. Where git can read one in neither place, `pack-objects` names
        it and fails, so the line stops before its two moves.
      - Git passes over a pack that has a `.keep` file, and stops at an index that it cannot read. So the line first
        moves into `<folder>` each `.keep` file, and the index of each pack that is damaged with its index.
      - A path that holds a `:`, which separates the folders of `GIT_ALTERNATE_OBJECT_DIRECTORIES` (`;` on Windows),
        stands there in double quotes, as git reads it. So does each folder that the engine itself puts in that
        variable.
      - The two moves put the clone's packs aside, whole, and the new ones in their place.
      - A clone that borrows from another repository, its lender, then holds its whole history itself. The lender's files
        are read and never changed. Where the damaged pack is the lender's, `git fsck` still reports it, since git reads
        the lender's packs too.
      - The line goes on with `; <folder>/pack keeps the damaged pack; where the line stops at pack-objects, follow
        <guide>`. `<guide>` is UGD-20.5, written as `tessr explain` writes a page (ADR-32.2.6). For a pack whose index
        is damaged or missing too, it also says `; no list of what <name> held is left: to look in it, follow <guide>`,
        since nothing then tells that an object is lost.
    - **In a partial clone**, a pack that has a `.promisor` file holds only what the remote gave, and git fetches again
      what it lacks. `next:` moves that pack alone, naming those of its files that exist:

      ```sh
      cd <top> && mkdir -p .git/repair/pack &&
      mv .git/objects/pack/<name>.pack .git/objects/pack/<name>.idx .git/objects/pack/<name>.promisor .git/repair/pack/
      ```

      A pack with no such file holds the clone's own commits: `next:` is then `follow <guide>`.
    - **With no remote**, `<repository>` stands in the place of `<remote>`, and the line ends with `; <repository> is
      the path or URL of a repository that holds this history; where there is none, follow <guide>`.
    - **A line that is stopped can be run again.** Until its two moves, it has taken nothing out of the store but a
      multi-pack-index, a `.keep` file or a damaged index, and added at most temporary files and its own folder there,
      which git never reads. A killed `git fetch` can leave a lock in `<folder>`: the line that the next request prints
      takes a new one. Between the two moves, the store has no folder `pack`. Where it has none, and a `<folder>` holds
      `pack` while the store holds the folder of the same name, `next:` is the last move alone.
    - **Its limit: `objects` is a link to another disk.** There the first `mv` copies the packs, then deletes them one
      by one. Killed as it deletes, it leaves a folder `pack` that lacks some, and the lines that the next requests
      print can fail, with `bad object` for one. Nothing is lost: the old packs are whole in `.git/repair/pack`, and the
      new one in `.git/objects/repair`. Where both folders are there, the reader ends the repair by hand:

      ```sh
      mkdir .git/objects/pack.aside && mv .git/objects/pack .git/objects/pack.aside/ &&
        mv .git/objects/repair .git/objects/pack
      ```

      Once `git fsck` finds no fault, `pack.aside` can be deleted with `.git/repair`.
    - **What it costs.** The download of a whole clone, one `git pack-objects`, and the room of three copies of the
      history until `<folder>` is deleted and `git gc` has run. On a history of 50 000 objects and 52 MB, the fetch took
      5 to 8 s where a clone takes 4 to 6, and the rest 1.2 s (2026-12-23, 8 cores under load). A shallow clone
      downloads the whole history too, and stays shallow.
  - **Where git names neither a pack nor an id that the store lacks**, the engine reads each pack of the clone's store
    and compares its checksum. Git 2.56.1 can crash on a damaged object, and then says nothing. For a damaged pack,
    `next:` is one of the lines above. With none, it is `git fsck`, then the first line above with each id that it lists
    as missing.
- AC-638 holds the rules above, from the object that a store lacks on.

**What the view does not cover**: the program `git` itself, replaced or found by another `PATH`; what the object stores
hold, and what the stores that `objects/info/alternates` or `GIT_ALTERNATE_OBJECT_DIRECTORIES` names hold; and a view
rewritten while the engine runs. Each takes the rights of the account that runs `tessr`. A pull request brings none of
them, unless the pipeline's `PATH` names a folder of the checkout, where it can replace any program.

**After an upgrade, no record of an earlier build is read.** An earlier build may have written one under a replace ref
or a setting. The index holds the records of one build under its digest (AC-295), so a new build starts with none. It
makes each record again, of every kind, once, when a command first needs it. What an earlier build wrote in a Ledger is
no part of the index and stays.

## 3. Why

- **The processes are the cost.** On the census of section 1, the reader removes 13 to 39 processes from a `check`,
  6 from a `brief`, 4 from a `resolve` and 10 from a `status` (section 4.1). On Windows each saved process saves more
  (inferred).
- **Per request, never per engine.** A reader alive across requests would hold pack files open while the engine idles,
  and on Windows `git gc` and `git repack` then cannot delete them. Its death would need a restart, so a retry rule, and
  a failure would reach requests that never caused it. Per request, a reader lives no longer than the request it serves.
- **Object names alone, so the reader needs no invalidation.** An object id names the same bytes forever, and the
  object view is fixed per reader. No write, fetch or concurrent request can make a reader's answer differ from a
  fresh process's, except an object that arrives after a `missing`, which git finds (section 2.3). A ref or an index
  path would make the answer depend on the moment the reader is asked, and a long-lived reader could then answer
  from a moment the request has left behind.
- **The failure replaces the answer.** The package catches a `TesseraError` in 43 places on 2026-11-14, and some
  carry on: `Service.coordinate` returns no coordinate, `brief` falls back. A long-lived reader that dies fails every
  later read of its request; were one of those failures caught and carried on, the request could answer from a
  partial read. Replacing the answer makes "never a wrong answer" hold whatever the call sites do.
- **The same answers.** In a repository nothing writes into, every answer is byte-identical to the answer of a
  process per read call. When something writes during a request, the staged tree's bytes now come from the index
  listing the request read, so they mix fewer moments than before: this stays within what a Coordinate stamp
  promises (ADR-26.2.8, *What a stamp promises*).
- **One mode.** A second mode would double the processes and the protocols per view. Its saving is a large blob's
  bytes on an id question, and the id questions ask for a Registry's directory or file.
- **The object view, not a list of settings.** Lists written by hand each missed some. 1200 settings were tried on 25
  forms of the engine's commands, one value at a time, with git 2.56.1. Ten of them change what a form prints in the
  clone, and none does in the view. Git's plumbing obeys settings too: `submodule.<name>.ignore` removes lines from
  `diff-tree`. It also takes two processes where `log` takes one. A digest of the configuration in each key would miss a
  setting changed and put back while git reads. In a clone that holds every object, no command needs one more process.
- **A proof of each absence, not a test of the clone.** `git clone --reference` from a partial mirror leaves a clone
  that has a promisor remote and none of its packs. `git clone --shared` from a partial clone leaves one that has
  neither. A test that looks at the clone's configuration, its packs and its alternates misses the next form, and a
  damaged clone is none of them. Read as absent, a cited document's blob makes a document with no Citation in it, and a
  Ledger's blob makes `check` propose `tessr ledger reset`. The proof costs no process: a `check` of this repository
  proves 113 absences by one tree each, in 25 to 34 ms (2026-12-23, 8 cores under load).
- **The status of a command is not enough, and not every error line is a failure.** Each object of a small history was
  taken away in turn, then damaged in five ways, under 36 forms of the eight commands, with git 2.34.1 and 2.56.1
  (2026-12-23). `git blame` gave a wrong answer with status 0, when it could not read a commit, and `merge-base` of
  2.34.1 a wrong 1. Each printed `error: Could not read <id>`, and no form gave a wrong answer with a status that passes
  and without a line that names an id. But git also prints `error:` in a clone that holds every object: for an alternate
  whose folder is gone, for a damaged multi-pack-index or pack index that it does without, and for a damaged copy of an
  object that it reads elsewhere. None of these lines names an id outside a path. Their words change with git's version,
  so a list of them would not hold.
- **The proof covers the refs.** `git rev-parse --verify --quiet <name>^{commit}` exits 1 in silence for a branch with
  no commit yet, for one whose commit is lost and for one whose file is empty. Read as the first, each of the others
  makes `check` judge a change as if there were no history. Without `^{commit}`, it gives the id of the lost commit.
- **One line that repairs, on every supported git.** `git cat-file -t <id>` fetches in a partial clone alone, a plain
  `git fetch` brings nothing that the clone's refs say it has, and `git fetch --refetch` needs git 2.36. Making the
  remote a promisor for one command brings the object, and leaves the clone partial. The line needs git's protocol 2,
  its default since 2.26.
- **A damaged pack is replaced, not mended.** A script that lists the readable objects of the pack, packs them again and
  fetches the rest gets more out of it. It takes 900 characters: nobody can read what they paste, and it would have to
  be kept right on every shell and git. A fetch into the clone itself stops where git compares an object with the
  damaged one. A `git clone` of the remote's URL leaves the clone's login and settings behind, and the URL can hold a
  token. To move the new packs in first is unsafe: a new pack can have the damaged one's name. The line was run on each
  damage of AC-638 with git 2.34.1 and 2.56.1, in SHA-1 and SHA-256 clones. It was also
  killed about 1,000 times, at random moments, and the next line then run (2026-12-23). The clone was repaired each time
  but one: in an early run, `git fsck` failed after it. That failure was not reproduced, and its cause is not known.
- **Every object of the old packs, not those that something names.** `git repack -a` takes what refs, reflogs and indexes
  reach. It left out the commit that `CHERRY_PICK_HEAD` alone names, and the changes that a stopped `git rebase
  --autostash` had put away: `git rebase --continue` then said `Successfully rebased` without them. A list of the files
  that name a commit would miss the next one. With `git pack-objects`, a cherry-pick, a rebase and a merge so stopped
  each went on with every change, on both gits, and it takes the same time (2026-12-24). The price: a damaged object
  that no repository holds stops the line even where nothing uses it.
- **A fetch apart, not an object command in the clone.** In a partial clone, an object command that finds a damaged
  object fetches it. Git names a pack that it fetched for one object by what it holds, so the new pack has the damaged
  one's name, git keeps the old one, and the fetch, which reads that object too, starts the next. Git 2.34.1 goes on
  until its environment is too long to start one more process: 1,617 fetches for one object, in 5 to 22 s (2026-12-24, 8
  cores). It does so before it reaches the network, so to refuse it every transport changes nothing, and
  `GIT_NO_LAZY_FETCH` needs a later git. To run in the clone only a `cat-file` of the lacking id is not enough: the
  fetch that it starts reads the commits of the clone's refs. With one object lacking and another in a damaged pack,
  that had not ended after 8 s in 9 of 228 pairs with 2.34.1, and the object did not come in 21 more. With 2.56.1, it
  did not come in 76 of 480. Apart, it came at the first fetch in all 546 pairs tried with 2.34.1 and all 526 with
  2.56.1.
- **The trees proved before `diff-index`, not after its failure.** In the clone these commands start the same chain.
  With one object damaged, or one damaged and others lacking, none did in 2,470 runs with 2.34.1 once the trees were
  proved. The proof took 0.01 s on this repository, at 1,412 files. A git command that is the clone's to run keeps the
  fault: a `git fetch` or a `git push` of refs reads the commits of the clone's refs, and beside a damaged one it takes
  those 5 to 22 s, then fails and names the pack.
- **Upkeep is left to the ordinary lines.** Each printed form ran in clones whose packs were ten years old and too many,
  on both gits (2026-12-24). The clones held a branch that was never pushed, a stash, a Ledger, a staged file and a
  linked worktree, with and without reflogs, some with a broken ref. Upkeep deleted one object that a user needs: the
  commit of a merge in progress that `MERGE_HEAD` alone names. The user's own next fetch or pull deletes it too, so an
  option on our line would only put it off. With 2.34.1, a linked worktree whose `HEAD` file is empty lost its commit in
  the same way. The pack's repair lost nothing, with upkeep forced during it or after its repack.
- **By ids, not by the command.** 28 forms of the seven other commands ran on a history of 42 objects, with each object
  lacking alone, with half of them, all blobs, all trees and all objects lacking, and with one damaged beside the half
  that lacked, on both gits (2026-12-24). Each answer was the whole clone's, or the refusal of the damaged pack, in 7
  fetches at most, save where git 2.56.1 crashed on a damaged object. The ids that git names are not enough: with one
  object lacking, git named no lacking one in 19 of 1,176 runs. It is faster as well, since git fetches the objects of a
  command one by one. In a clone of this repository made with `--filter=blob:none`, the blame of its largest file took
  278 s when run in the clone, and 6.6 s so. In one made with `tree:0`, a `git log` of one file took 67 s, and 0.9 s so
  (the remote on the same disk).
- **No commit-graph, not a checked one.** Of 100 changes of one byte in a commit-graph, 21 changed what the commands
  that the engine runs in the clone print with git 2.56.1, `diff-index` first, and 6 with 2.34.1. With the setting, none
  did. Beside a damaged pack, 20 of 28 stopped `git repack -a`, and one made it leave out an object. The engine could
  compare the checksum of the file at each request, but the file can still change before git reads it, and a lender has
  its own. The cost, on this repository, at 2,204 commits and with a commit-graph that holds Bloom filters: git takes
  6.7 s of processor time in a cold `check` in place of 2.7 s, beside 17 s of the engine's, and no more in a warm one
  (2026-12-24, 8 cores). It grows with the history and the number of files that cite. On 8,137 commits, 60 blames took
  7.8 s of processor time in place of 0.5 s with Bloom filters, and of 6.6 s with the commit-graph that `git gc` writes.
  It is paid once per clone, and a fresh clone has no commit-graph.
- **A commit for the text not yet committed, not `blame --contents`.** That option needs `HEAD`, `MERGE_HEAD`, the index
  and a working tree, and converts the text again by the attributes it finds. The commit needs objects alone. It gave
  the same commit for each line in 7 664 blames of random edits, renames and merges, some with unresolved files (git
  2.56.1).
- **The digest by default, not in every key.** In every key, each fetch that moves a Scope's tip would have all its
  documents parsed again, since its `shallow` names that tip.

## 4. Consequences

### 4.1. Expected process counts

Inferred from the census of section 1, each `git cat-file` counted as one reader with
`--no-replace-objects` and one without, so at most these; to be measured:

| Request, this repository on 2026-11-14 | Today | With the reader |
|---|---|---|
| `check --tree worktree` | 91 | 68 |
| `check --tree worktree --changed` | 50 | 37 |
| `check --tree staged` | 114 | 76 |
| `check --tree staged --changed`, row W | 105 | 66 |
| `brief ADR-24.2` | 24 | 18 |
| `resolve ADR-24.2` | 19 | 15 |
| `status` | 48 | 38 |

- **On Windows a git is not always one process.** Through Git for Windows' launcher each git is two processes; by
  section 2.3, a `clone` subcommand is one process and a `remote` subcommand two. The gits below were counted on
  2026-12-05 from git's own trace, on a Linux desk (WSL2, 8 CPUs, git 2.56.1), with a warm engine on this repository
  and its Ledgers fetched: one run each after a warm-up, and four of the requests twice more with the same counts.
  The two Windows columns are computed from those counts and were not counted on Windows:

  | Request | Gits | Of reach `remote` | Processes on Windows, each git through the launcher | Processes on Windows, by section 2.3 |
  |---|---|---|---|---|
  | `check --tree worktree` | 27 | 1 | 54 | 28 |
  | `check --tree worktree --changed` | 20 | 1 | 40 | 21 |
  | `check --tree staged` | 31 | 1 | 62 | 32 |
  | `check --tree staged --changed` | 24 | 1 | 48 | 25 |
  | `brief ADR-24.2` | 15 | 1 | 30 | 16 |
  | `resolve ADR-24.2` | 13 | 1 | 26 | 14 |
  | `status` | 32 | 1 | 64 | 33 |
  | `resolve` of an Address never allocated, refused | 31 | 3 | 62 | 34 |

  The one `remote` git of a read is `git remote`, a listing that contacts nothing; it stays behind the launcher
  because the subcommand has forms that do. A refused `resolve` fetches once before it refuses, which adds a `fetch`
  and a second `git remote`. The counts are lower than the first table's: this repository's history after its
  identity baseline is short, and the build is not that of 2026-11-14.
- **To prove the trees takes one git more** (section 2.5), once per request, where a command that runs in the clone
  reads a commit. The counts above are older than this rule. The bounds of AC-309 hold with it.
- **What is left is refs, history work and the working tree.** A full `check` keeps 18 reads of refs and repository
  facts, 22 `rev-list`, 9 `merge-base`, 8 `diff-tree` and its index and working-tree reads.
- **A cold first request still blames every file.** The cold full `check` on this repository started 925 processes,
  369 of them `git blame`; the reader removes its 461 `git cat-file`, not its blames.

### 4.2. Descriptors

- A request holds one reader for each object store it reads. Each holds two descriptors in the engine (its input and its
  output); its standard error goes to a file the engine does not hold. The budget's arithmetic is unchanged: requests
  draw on the descriptors left after N connections and the engine's own needs, as their git processes already do
  (UG-21).
- Under a flood of concurrent requests, `E-ENGINE-EXHAUSTED` comes at fewer requests than before, since each holds its
  readers' descriptors for its whole duration (inferred).

### 4.3. What changes for a reader of the code

- `Git.resolve` resolves names alone; an object name followed by an operator is asked of the reader.
- The staged tree reads by blob id.

## 5. Alternatives rejected

- **One reader per engine, with a coordinate per request.** It holds pack files open while idle, which blocks `git gc`
  on Windows, and a reader's death needs a restart rule shared by every request.
- **One reader per judgement.** A lazy fetch between two judgements changes no answer of a reader asked object names
  alone, so a second reader buys nothing.
- **`git cat-file --batch-command`.** It needs git 2.36, above the 2.34.1 floor. It would let one process serve both
  modes; with one mode there is nothing left for it to save.
- **Reading objects in process**, with a library or by parsing packs in Python. The package stays free of
  dependencies (ADR-3), and a second reader of packs, deltas, alternates, replace refs, partial clones and the SHA-256
  format would have to agree with git on every one; the answers must be git's.
- **Restarting a reader that failed.** It would hide a fault the request would otherwise report, and a restart within
  one request has no test that can prove it never mixes two readers' views.
- **Asking each question about refs, configuration and history once per request (deferred).** A cache in `Git`
  answering a repeated `for-each-ref`, `rev-parse`, `remote`, `rev-list` or `diff-tree` from its first answer, and
  every pattern under `refs/tessera/` from one listing, guarded by a count of the engine's own writes. On the census
  of section 1 it would remove 6 to 27 more processes per request, 24 from a full `check` (about 26 ms at 1.1 ms
  each, inferred). Its risk is a wrong answer: a write the guard does not count, an invocation filed as a read, would
  leave a stale ref in a request. It is deferred until a measurement shows git processes are the bottleneck again.

- **The `git` that PATH names for every call on Windows.** Nothing breaks, and every Windows user pays two
  processes for each git, on every command, for as long as the product lives. The Windows leg of the tests workflow
  pays it on every run.
- **Git's own binary for every call on Windows**, a fetch and a push included. Git for Windows designs its real
  binary to find `ssh` and the credential helpers as its launcher does, and the two agreed where they were measured
  (section 2.3), but a fetch would no longer run in the process tree of the user's own `git`. If the equality
  fails, a mint's push fails in the engine while the same command works in the user's terminal, and the refusal the
  user reads, `E-ALLOC-REMOTE`, points away from the cause.
- **Setting the launcher's environment in the engine** (`MSYSTEM`, `PATH`, `MSYS`), so that both process trees are
  equal today. It is a second producer of an environment Git for Windows owns, and it drifts silently at the
  launcher's next change. Removing `MSYSTEM` for the real binary (section 2.3) computes none of those values.
- **The launcher whenever the command's environment holds `MSYSTEM`.** It is correct, and it gives up the gain in
  every session started from Git Bash. Which process tree serves a request would then depend on the terminal it
  is sent from.

## 6. Acceptance criteria

- AC-306 — A request reads each object store of a clone that holds every object through at most one git cat-file --batch, started at its first read and ended with it
- AC-307 — A batch read that fails, stops early or answers out of protocol makes the request answer E-GIT, never an answer
- AC-308 — A question that one line of git cat-file --batch cannot carry is read outside the batch, and the batch's later answers stay aligned
- AC-639 — No setting and no replace ref changes what tessr remembers of a git object
- AC-638 — A git object that a clone lacks is fetched or refused, never read as absent
- AC-309 — Each request kind starts no more git processes than its bound on the decisions fixture
- AC-312 — A request whose git object reader failed leaves no record, graph or memo that a later request reads
- AC-484 — On Windows the engine starts git's own binary for a clone subcommand and PATH's git for a remote one, bypasses no launcher it does not recognise, and refuses an undeclared subcommand
- AC-561 — A configured remote name reaches git only once checked, and each remote command marks the end of its options
- AC-610 — A ref's name stops no command, whatever bytes it holds
