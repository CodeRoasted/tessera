# ADR-3 — One engine per clone, thin doors

## 1. Context

Tessera is reached by many clients at once: a human at the command line, a commit hook, an editor,
several agents. Each mint, adoption or migration is a side effect on shared state (the ledgers, the
working tree), and each read must answer the same question the same way whichever client asks.

## 2. Decision

- **One engine per clone** (RUL-4). An OS file lock on `$GIT_DIR/tessera/engine.lock` makes it
  exclusive: a second engine start exits without serving, and its client connects to the running
  one. The engine is started on demand by any client when none answers, and exits after an idle
  period (10 minutes by default, set per user, never per project).
- **An engine serves one clone, and proves which** (from a usage audit of UG-4).
  A copied clone, `cp -r` of its directory, carries the original's `engine.json`, its key included, and its
  `clone-id`; a client that trusted them reached the original's engine, which minted on the original's remote and
  wrote into the original's working tree.
  - *The lock decides first.* A client trusts `engine.json` only while the OS lock on its own
    `$GIT_DIR/tessera/engine.lock` is held. A copy's lock file is another file that no process holds, so in a copy
    the client starts its own engine, which takes the lock and writes its own `engine.json`.
  - *The proofs bind the clone, and the engine judges its identity.* The engine records at start its clone id and the
    device and inode of its `$GIT_DIR`, the ones `clone-id`'s second line holds. Each request names the client's
    `$GIT_DIR` as the client spells it, in `X-Tessera-Git-Dir`, its bytes percent-encoded, and both proofs carry that
    header's value as sent, as they carry the request target: the client's is computed over `tessera client` LF
    `<nonce>` LF `<clone id>` LF `<git dir>` LF `<method>` LF `<path>`, the engine's over `tessera engine` LF
    `<nonce>` LF `<clone id>` LF `<git dir>`. The engine admits a request only when the directory the header names and
    the `$GIT_DIR` path it recorded at start both have, at that request, the device and inode it recorded; finding its
    own path no longer names its directory (the clone moved or deleted while it ran), it refuses the request and stops,
    as an idle exit does, so the client starts the engine of the clone where it now stands. The identity is read on
    the engine's side alone, by Python's `os.stat`, on every operating system the engine runs on: no door computes it,
    so a door that cannot read a device or an inode, the Claude Code mod, sends the path git prints. An identity, not
    a spelling: two spellings of one directory (a symbolic link, `/var` and `/private/var` on macOS, a short or long
    name on Windows, a drive letter's case) name one identity, and no two producers of a path need agree. A copy has
    another inode wherever it stands, at the path its original's running engine recorded included (the original
    moved or deleted and a copy put in its place, before any command in the copy), the one place a path compared as
    a string would let it through, since the mod draws no clone id and tests no lock. A door and an engine on two
    operating systems sharing one clone's directory (WSL and Windows) name paths the other does not resolve to its
    directory, so each reaches its own. An engine that receives another clone's proof refuses it as any unproven
    request, and a client that receives another clone's proof counts the request as not sent, so even an engine that
    holds the right key never serves a request meant for another clone. Not chosen: the device and inode in the
    proofs, which every door must then read itself, and the mod's runtime gives no device or inode; a path compared
    as a string, which two spellings of one directory break and a copy put at its original's path passes.
  - *A copy gets its own identity.* `clone-id` records the clone id with the device and inode of the `$GIT_DIR` it
    was drawn for, two lines, `<id>` then `<st_dev> <st_ino>`. The file is written under an OS lock on
    `$GIT_DIR/tessera/clone-id.lock`, to a temporary file of the same directory then moved over `clone-id`, so a
    reader never sees it torn. A `clone-id` that does not hold those two
    lines, whoever wrote it, is drawn again under that lock: there is no earlier format to read
    (ADR-1.2), so this repository's one-line files, written before the binding, are each drawn
    again once, the original's and its copies' alike, and no two clones keep one id. A
    clone whose `$GIT_DIR` has another device or inode, a copy, draws a new clone id at its first
    command and rewrites the file; a clone moved within one file system keeps its inode, so its id. Its high-water
    marks are kept: the copy saw the heads the original saw. A copy whose remote URL still names the original's
    remote still writes there: that is the copy's configuration, which `git remote -v` shows, and no check of the
    engine can change it.
  - *The upgrade from an unreleased build.* No release carries the earlier proof form: the first one, 0.1.0.dev1,
    carries this rule's. So this rule keeps no earlier form (ADR-1.2): an engine of the build before it answers a client
    of this rule with a proof the client does not take, and is stopped once by hand, `tessr engine stop` run with the
    build that started it, or left to its idle exit, 10 minutes after its last request.
  - **What breaks if this is wrong.** A copy, a common move when a user experiments, writes numbers into another
    repository's Ledger and files into another working tree, in silence: the one failure a gate cannot see.
- **One product version** (from a usage audit of UG-11.1). The version of Tessera is the
  package's, `[project] version` in `pyproject.toml`, the number the package is built and installed under, and a release's once there is one.
  It is a static string the tree states: a release's tag names it and never supplies it, and no build reads git for
  it, so a tree with no `.git` states the same version as its clone (ADR-32.2.6).
  `ENGINE_VERSION` is that number, read from the package's own metadata, never written a second time, and every
  output that names a version prints it: the Action's install step, `tessr system engine status`, the engine's and the
  doors' log lines, `engine.json`'s `engine_version`, the API's `engine_version` and the MCP `serverInfo`.
  `API_VERSION` stays a separate number: it names the wire protocol, not the product.
  - **Version skew is unchanged by it.** No comparison between a client and an engine reads the version number:
    they compare the build digest and `API_VERSION`. The number now lives in the package's metadata (the
    installed `dist-info`, outside the package directory the digest hashed), so the digest hashes it first: the
    SHA-256 of `<version> NUL` then every file of the package as before (UG-21.1). A new product number is then a
    new build, and an engine of the old one is replaced as any other build is. **What breaks without it:** a bump
    of the version alone leaves the digest unchanged, and an engine of the old number keeps serving the new
    package's clients until its idle exit, every output naming a version that is no longer installed.
  - **A copy of the package that was never installed has no version, and is refused by name.** `import tessr`
    reads no metadata, so it succeeds; the first command that needs the version, every command, since each sends
    its build, refuses `E-INSTALL`, exit 2, located at the package directory, `expected` `an installed package`,
    `found` `a copy of the package with no metadata`, `next` `install it: pip install <the project directory>, or
    pip install -e <it> for a checkout`. No fallback number is kept: a second source of the version is what this
    rule removes, and a copy run without installing is no supported way to run Tessera, a test rig that runs
    a snapshot through `PYTHONPATH` included, which installs it instead. **What breaks with a raw import error:**
    a door, an agent or the Action reads a Python traceback with no `next:`, against the rule that every refusal
    says what to do.
  - **What breaks if this is wrong.** Two numbers for one build: a bug report naming `0.4.0` matches no release,
    and an agent's `serverInfo` names a version no one can install.
- **Every side effect runs on one serial queue**, one at a time. A read waits there only for a fetch that it needs
  itself: 5 s at most for a command's (ADR-26.2.8), and the first fetch of the ledgers for the MCP door (ADR-22.2.5).
  For anything else it never waits there, the move of a High-water mark included (ADR-2.2). A side effect is judged
  against the clone as it stands when its turn comes, never as it stood when it was sent: the tree, whether it drafts
  (ADR-34.2.11.3) and the Ledgers are read then (amended on 2026-12-14).
- **The engine defends its availability against connections that have not proved the key** *(decided on 2026-11-05, on the
  connection-flood audit of that day; UG-21.1, AC-245)*, another account of the machine included. A
  connection's whole head has one deadline, 5 s from its acceptance, and one size, 8 192 bytes, before its credential is
  read; only a connection admitted by the proof holds the stop and the idle exit, and the stop closes the others; the
  engine serves at most N connections at once, N its descriptor budget less its own needs, and a connection accepted
  when N are open displaces the oldest unadmitted one. Why, measured on 2026-11-05 on Linux under one account with no
  credential: one connection trickling a byte every 2 s held the stop 57 s, every door failing `E-ENGINE-UNREACHABLE`
  meanwhile and a pre-commit check failing closed; 1 100 such connections spent a 1 024-descriptor limit and every door
  waited for the flood to end; each held 6.2 MiB of headers and a thread of the user's account.
  On a machine shared by accounts, that is one account stopping another's commits, and a bill that reaches the host
  (memory, the OOM killer) and the account (its process limit). The concession that availability was not defended
  was written before these costs were measured; it is withdrawn. Still not defended: a process of the engine's own
  account, which can kill the engine, and a squatter on a dead engine's port (section 4).
- **Thin doors, one implementation.** The CLI, the commit hook, the language server (RUL-5,
  RUL-40) and the MCP door are thin clients of one versioned engine API: they parse, call and
  print, and no client duplicates logic. Every response carries the coordinate it was computed
  at (the default-branch commit the Desired state was read from).
- **Transport** (RUL-7): HTTP on `127.0.0.1`, an ephemeral port, the port and a random key of 256
  bits in `$GIT_DIR/tessera/engine.json`; the engine refuses a request without the key's proof
  (compared in constant time) or with a `Host` header other than `127.0.0.1:<port>`.
- **The key's boundary is the account** (2026-10-28, AC-193). The key guards the whole API,
  every read of the repository and every side effect, a Ledger push under the user's git
  credentials included, against every other local account and against the pages the user's
  browser loads. It does not separate the processes of one account, and it guards nothing against
  an account that can already write the clone, save an engine of root's (section 2.2).
  So, on every OS and from the file's creation,
  `engine.json` is readable by the engine's account only: mode 0600 on Linux and macOS; on Windows,
  where the mode is not enforced, a protected DACL holding one ACE, full control for the engine
  process's user SID, given by `CreateFileW` before any byte is written and never inherited from
  the directory. The listening socket admits no second bind of its address: `allow_reuse_address`
  is off on every OS, and Windows sets `SO_EXCLUSIVEADDRUSE`.
- **The client authenticates its engine** (2026-11-05, AC-241). `engine.json` names an engine only while that engine
  lives: one that dies without its exit path leaves the file behind, and a process that binds its port afterwards would
  receive the next client's request and answer it. So the engine draws at each start a **key** of 256 bits, which
  `engine.json` holds and which no client and no engine ever sends. A client draws a **nonce** of 128 bits for each
  connection and sends it with its **proof**, an HMAC-SHA256 of the nonce, the method and the path under the key. The
  engine answers every request that proof admits with its own proof, an HMAC-SHA256 of the nonce under the key, on its
  go-ahead and on its final answer, and gives no proof to a request it refuses. A client sends no request body before a
  go-ahead has proved the key: every request that carries a body but `shutdown`, whose body is `{}`, waits for the
  go-ahead, a read as a side effect. A client takes no go-ahead and no answer that does not carry the proof. A peer that
  does not prove the key is not that file's engine: the client sends it nothing more, takes nothing from it and counts
  the request as not sent, reading `engine.json` and the lock again within its start deadline, and starting no engine
  while the lock is held; past the deadline, `E-ENGINE-UNREACHABLE`, its `found` naming the port and how many answers
  did not prove the key. No token is drawn or admitted: an `engine.json` that names no key, no answer bound or no build,
  is an earlier build's, which a client treats as a peer that does not prove the key (ADR-1.2, nothing kept for
  compatibility with what no release has carried). A client's wait for the lock after any `shutdown` it sent also ends
  when `engine.json` names another engine than the one it sent the stop to (the file is there and its bytes are not
  those the client read before sending): that stop reached no engine of the file's, and the client counts it as not
  sent, the time waited being the stop's, not the start deadline's. The engine writes every connection without Nagle's
  delay (`TCP_NODELAY`), so a request sent in two steps waits for no delayed acknowledgement.
- **One build per engine** (RUL-68). The engine computes at start a build digest over its own
  package files and writes it to `engine.json`; every client sends its own digest. A client of
  another build stops the engine and starts its own instead of being refused; `shutdown` is
  accepted from a client of any build. Only an engine that will not stop makes the client fail,
  `E-ENGINE-VERSION`, its `next` the step that finds the lock's holder, never a pid (AC-242, section 3.6). An
  engine whose package on disk is no longer of its build serves no request and stops (section 3.15). The
  digest is of the package's bytes as installed, so
  tessr's own repository declares a `.gitattributes` that makes a checkout hold its commit's bytes on
  every OS: `* text=auto eol=lf`, and `-text` on the test fixtures and the recorded evidence (the
  baselines' corpora, raw outputs and runs, the measurements' JSON and JSON Lines records, the audits'
  logs), whose bytes are what was recorded. One commit then has one build digest on every runner.
  - **The same digest, taken without the cost of finding it.** Every command that sends a
    request takes its build once, so the digest's cost is paid by every CLI process. The digest itself is unchanged:
    its bytes, its order and its version are the definition above, so no engine of an earlier build is replaced by
    this one for any other reason than its bytes. Its computation changes in two places:
    - *The walk.* The package directory is walked by `os.scandir`, each entry's relative path built as bytes with
      `/` between its components, a symbolic link and `__pycache__` skipped as the definition says, the files sorted
      by those bytes and each read once. Measured on 2026-11-15 (Python 3.12.3, WSL2, 80 files, 2 448 869 bytes,
      page cache warm, median of 15): 11.8 ms for the current walk, 2.4 ms for this one, the two digests equal. The
      current walk's cost is `pathlib`'s per-path objects, not the reading (2.2 ms) nor the hashing (1.1 ms).
    - *The version.* An installed package reads the `Version:` line of the `METADATA` file of the one
      `tessr-<version>.dist-info` directory beside its package directory, the distribution the imported package was
      installed from; none, or several, is the copy with no version, refused `E-INSTALL` as today. A package imported
      from its source tree reads `pyproject.toml` with `tomllib`, as today. `importlib.metadata` is no longer read: on
      the same desk, `metadata.version` of an installed distribution (`pytest`, 44 entries in its `site-packages`; no
      wheel of tessr was installed to measure) costs 27 to 30 ms per process, its import and its search of every
      path entry, and reading that distribution's `METADATA` beside its package 0.06 ms.
    - **Not chosen.** (a) A cache of the digest keyed by each file's size and modification time: a file rewritten
      with the same size and time keeps the old build, so a client of new code is served by an engine of the old,
      the failure this rule exists to prevent; the build is the bytes. (b) A digest stamped into the package when it
      is built: a checkout and an editable install change without a build, and the stamp is a second source of the
      build, as a second source of the version was (above). (c) A hand reader of `pyproject.toml` in place of
      `tomllib` in a checkout: it saves about 2.5 ms on the developer's path alone, and is a second TOML reader that
      must agree with the build backend on the one number every output names.
    - **What breaks if this is wrong.** A walk that orders or spells one path differently from the definition gives
      another digest for the same bytes on some platform or file system: every client then replaces the engine its
      peers started, one engine start per request. So the digest is proven against the definition computed
      independently, on a package tree that holds each case the walk must skip or order.
- **A start is bounded by one deadline** (2026-10-28). A request that has to start an engine waits at
  most the start timeout, 15 s, counted from its first start and never moved by a later one; within
  it the client starts at most one engine every 2 s, and only while that whole interval fits before the deadline,
  so no start is cut short by it (2026-12-04); past it, `E-ENGINE-UNREACHABLE`, whose `found`
  names how many engines it started and whose `next` names the engine log.
- **A setting is checked before any engine starts** (2026-11-12). The engine's numeric settings,
  `TESSR_ENGINE_IDLE_SECONDS` (a number of seconds greater than 0), `TESSR_MINT_RETRY_SECONDS` (a number of seconds,
  0 or more) and `TESSR_RECORD_CACHE_BYTES` (a whole number of bytes, 0 or more), are read by the client before it
  starts an engine, since the engine inherits its environment, and again by the engine before it takes its lock. The
  engine reads the second one again in each request that writes a Ledger (section 2.2), and refuses it the same way.
  A value that is not one, `bogus`, `inf` and `nan` included, is refused `E-CONFIG-ENV`, exit 1, located at the
  variable's name, `found` its value, `next` `set <variable> to <kind>, or unset it for the default (<default>)`:
  the client starts no engine, and an engine started by an earlier client writes that refusal as one log line and
  exits, so the client's `E-ENGINE-UNREACHABLE` names the log that holds it. **What breaks if this is wrong:** the
  engine fails on its first statement that reads the value, every start dies, and the user waits out the 15 s start
  deadline for an `E-ENGINE-UNREACHABLE` that names no variable (measured: section 3, one deadline).
- **A client that cannot create its socket fails at once**. A client creates the socket it reaches
  its engine with as a step of its own, before it connects and before it starts an engine. When the OS refuses that
  step, the request fails `E-ENGINE-UNREACHABLE`, exit 2, located at `engine.json`, with no wait: its message is `this
  process cannot create a socket`, its `expected` `a TCP socket to reach the engine at 127.0.0.1`, its `found` the
  refusal as the OS words it, `<error type>: <error text>`. On Windows with no `SYSTEMROOT` in the environment, where
  the socket provider is not found (`[WinError 10106]`), `found` ends `, with no SYSTEMROOT in this command's
  environment` and `next` is `set SYSTEMROOT to the Windows directory (C:\Windows on most machines) in the environment
  that runs this command, then run it again`. In every other case `next` is `let this command create a TCP socket, which
  is how it reaches its engine at 127.0.0.1, then run it again`. The client starts no engine and sends nothing. The hook
  door and the completion callback, which wait for no engine, start none either and answer as for an engine that does
  not answer. A stop with no engine running needs no socket and answers as it does.
  - **Why at once.** Creating a socket asks nothing of any engine. Its refusal is the caller's own, of its environment,
    its sandbox or its open-file limit, and no engine start, no later attempt of the same request and no stop changes
    it. The start deadline's 15 s, which a connection that could not be opened is granted, buy nothing here, and their
    refusal, `no engine answers` after `0 engine starts`, sends the reader to an engine log that holds nothing about it
    (the Windows run of 2026-12-02).
  - **Told by the call, never by the error's number.** A connection the OS refuses, resets or times out says something
    of the peer, an engine not listening yet or one just gone: it stays a request not sent, tried again within the start
    deadline. The two are told apart by which call failed, the socket's creation or its connection. A list of error
    numbers differs from one OS to the next and is wrong on the first number it leaves out.
  - **Why before any start.** The client could not reach the engine it started, and that engine inherits the environment
    that refused the socket.
  - **Not closed.** A sandbox that lets a process create a socket and refuses its connection to `127.0.0.1` still waits
    out the start deadline. Which error such a refusal raises, on each OS, is not measured, so it is not ruled.
  - **What breaks if this is wrong.** Without it, every command in such an environment waits 15 s and names the engine,
    which is sound, as the fault. With it, a refusal that would have passed within the request, a descriptor freed in a
    long-lived door, fails one request that the next one serves.
- **A directory in place of `engine.json` is refused at once**. An engine cannot write its file over a directory, and
  no process of Tessera makes or removes one there, so no start and no later look changes it. Every client in the
  `tessr` package but `tessr system engine stop` looks for it before it reads the lock: one that finds it fails
  `E-ENGINE-UNREACHABLE`, exit 2, located at `engine.json`, with no wait, and starts no engine. `tessr system engine
  status` fails the same way, since its answer with no engine running, that the next command starts one, would be
  false. `tessr system engine stop` reads the lock first: with the lock free it answers that no engine runs, which is
  true. The hook door and the completion callback answer as they do where no socket can be created.
  - **What `next` names.** With the lock free, the removal of the directory. With the lock held, that removal, then the
    step that finds the lock's holder (section 3.6). The holder's port and key were in the file the directory replaced,
    so no client can reach that engine or stop it. Removing the directory alone would leave every client waiting out
    the start deadline until the engine exits idle.
  - **A link is not a directory.** A symbolic link to a directory is treated as a file the client cannot read, since an
    engine's write replaces the link.
  - **Not chosen.** Taking the directory for a file that cannot be read: 15 s of wait, then a `next` that names an
    engine log, which never says to remove it. An engine that writes its file again when it is gone: a mechanism every
    engine would carry for a fault this rare.
  - **What breaks if this is wrong.** A directory that would have gone within the start deadline fails one command, and
    the next run of it succeeds.
- **An internal failure says what completed.** An unexpected defect answers `E-ENGINE-INTERNAL`
  naming the phase that failed and whether the side effect had completed, so no reader retries a
  non-idempotent mint blind.
- **A file is written whole, or not at all** (AC-629). A write that replaces a file fills a temporary file beside it, to
  its last byte, syncs it, then renames it over the file. `os.write` may take fewer bytes than it was given and raise
  nothing, as a nearly full disk makes it do, so the write goes on until every byte is taken. A step that fails deletes
  the temporary file and is raised: the command never reports a write that did not happen. The rule holds for the files
  of the working tree and for the clone's own state. A log, which is appended to, is outside it, and the Derived index,
  a cache, is renamed without the sync (AC-194).
  - **A file created where none may stand** never replaces one that appeared meanwhile, and a write of it that fails
    leaves nothing at its path. A process killed there leaves an empty file at most, never a part of a document.
  - **The directory is not synced.** The rule holds when a step fails and when the process dies. After a power cut, the
    order in which a rename and a deletion reach the disk is the file system's.
  - **What a kill leaves.** A process killed between the two steps leaves its temporary file,
    `.<name>.<pid>.<thread>.tmp`, beside the document. Nothing removes it and git does not ignore it: `git status`
    shows it, `git add -A` takes it, and it is deleted by hand.
  - **No command writes in a folder that a link leads out of the clone** or into its git directory: it is refused
    (ADR-40.2.6).
  - **A symbolic link is replaced, never followed.** Where the file to write is one, the whole file takes the link's
    place, and the target, inside the repository or outside, keeps its bytes: nothing is lost, and git shows the change
    of kind. Written through, a command could change a file that no repository holds. A command is refused where a file
    that Tessera names itself is a link, and it leaves the link of `AGENTS.md` and `CLAUDE.md` to each other
    (ADR-39.2.1, ADR-39.2.2). It is refused too where a File registry's file is one (ADR-40.2.6).
  - **What breaks if this is wrong.** A command cuts a document to the bytes that were free, prints that it wrote it,
    and exits 0: what the file held and no commit holds is lost.
- **A full disk is a limit, never a defect** (AC-632). A write the disk has no room for (`ENOSPC`, `EDQUOT`; on Windows
  `ERROR_DISK_FULL` or `ERROR_HANDLE_DISK_FULL`) is refused `E-ENGINE-EXHAUSTED`, naming the file, as an engine out of
  descriptors is. A write that fails for another reason stays `E-ENGINE-INTERNAL`, naming the file. A file written for a
  number already granted has a refusal that names the grant instead: `E-SYNC-CONFLICT` for a sync, `E-MINT-WRITE` for a
  mint (ADR-2.2).
  - **A record of the Derived index is a cache**, so one that cannot be written, for any reason, is left out and the
    read answers as it would have. Refused instead, `tessr check` and `tessr status` would answer nothing on a full
    disk, where their reader most needs them.
  - **An engine that has no room for its files cannot start**, and on a full disk it cannot say why in its log either.
    So a client writes and deletes a file of 64 KiB beside `engine.json` before it starts one, and is refused
    `E-ENGINE-EXHAUSTED` at once where the disk has no room for that file, or for `clone-id`, the lock or the log. An
    `E-ENGINE-UNREACHABLE` 15 s later would send its reader to a log that says nothing.
  - **A client that cannot write one of those files for another reason**, an I/O error on `clone-id` for instance, is
    refused `E-ENGINE-UNREACHABLE` at that file, at once, its `found` the OS error, never a traceback.
  - **Not chosen: a code for the full disk alone.** What the reader does is the same as for the other limits: free what
    is short, then read the state and send the request again.
- **Platforms** (RUL-116): Linux, macOS and Windows as a Python package, Windows by its own
  track ahead of the signed binaries, which add signing and distribution on all three. A minimal VS Code extension is built with the language server and published
  with distribution (RUL-48).
- **The language is Python** (RUL-119): the engine, the doors and the CLI are one Python package,
  with no Rust port and no native extension (a PyO3 module, a C parser, a compiled JSON codec) but the parts of
  section 2.1. Performance is met by removing work, since most measured gaps are counts (git processes, history logs,
  `fsync`s), which no language changes: the Derived index's records are written without `fsync`
  (AC-194), the entries of a Judged tree are read in one batch (AC-195), every Entry's timeline comes from one
  history pass per storage path and tip (AC-196), and the engine keeps decoded records in a bounded cache
  (AC-197). The cache resists a scan (built on 2026-11-17; from the second dry run on a private documentation repository, where a 96 MiB identity
  working set under the 64 MiB default budget, evicted least recently used first, was served nothing). A request may
  evict, to admit a record it missed, only a record that neither it nor the request before it has read or stored,
  least recently requested first; when no such record is left, the miss is not admitted. So a working set over the
  budget keeps a budget's worth of it, the next identical request is served every record of that share it asks for,
  whatever order it asks in, since its own misses can no longer evict what the request before it kept, and a record
  no request asks for twice in a row leaves at the next miss that needs its room: the cache follows a changed working
  set within two requests. The budget stays 64 MiB by default: sized from the working set, the engine's memory would follow the
  repository with no bound. Outside section 2.1, the question reopens only on one of the evidence thresholds of the
  performance audit of 2026-10-28, measured after those four fixes with the audit's generator and rows:
  - **a native extension, for one routine**: a re-measured row that misses its budget and spends more than half
    of the engine's time in one pure-Python routine (the candidates the audit names: the CommonMark parse of the
    Citation scan, and the decoding of index records);
  - **a rewrite**: a product requirement for other one-shot CLI calls under 50 ms, or a row that misses its budget
    with a Python-bound share above half of the engine's time after the audit's items 1 to 7 and a
    commit-graph.
- **The edit-time budget**: `check --tree staged --changed` after a one-file change, warm Derived index,
  under 2 s at the 95th percentile on this repository, on the reference machine. **At scale it is a target,
  not a gate**: on the audit's generated corpora of 1 000 and 5 000 documents and on large public repositories
  (the largest measured, rust-lang/rust, holds 65 262 tracked files and 351 353 commits), the warm rows are held to
  the same 2 s at the 95th percentile and published as measured against it with each fix: staged W, worktree V,
  after a commit P, and the full check D (`check --tree default`, nothing changed since the run before). D is
  held because a full check is what a person or an agent runs before a commit, and a warm full check drifting
  toward the cold rebuild is the regression the Derived index exists to prevent: with no budget, a D that
  doubled would still read as measured. One scale row is a gate, because it misses today for one reason a fix
  removes: the staged row at 1 000 documents (2.2 s, AC-195). The cold rows (index deleted: the worktree row I and
  the full check C) get no budget: they grow with the tracked text the Citation scan reads and parses, and with the
  one record written per scanned file, not with the history's depth. One cold read has a budget, the first answer
  in a fresh clone (below). Git's blame runs only on the cited lines a
  check attributes, bounded below by the identity baseline (ADR-6.2), so it grows with the history written since
  adoption, not with the history before it. Having no budget, a cold row fires none of the evidence thresholds
  above, whatever share of it the scan takes.
- **The editor's budget at scale** (AC-225): under 25 ms at the median and 50 ms at the 95th percentile is stated
  on this repository only. At scale the editor's reads are published as measured, with no budget: a hit pays the
  warm graph's key, whose listing of the working tree (ADR-25.2.10) walks every tracked file and directory, and no
  input leaves that key to save time. A budget at scale would need the key told of changes instead of reading them,
  as ADR-15 decides for three other reads.
- **The first answer in a fresh clone** (*amended* on 2026-12-16; AC-589). Every cloud
  session starts in a fresh clone, so its first question pays the cold build. On a repository of Tessera's size, on
  8 CPUs, the MCP door's first `brief` answers within 4 s of the door's start and the same `brief` warm within 1 s,
  byte for byte the answer one worker gives.
  - **The cold build starts with the session.** In a clone that never fetched its ledgers, the door's first admission
    (and the session hook's `POST /v1/session`) starts, in the environment that the request brings (section 2.2), beside
    the ledger fetch (ADR-22.2.5), the cold Citation scan of the working tree and every other record the first read
    derives without reading a Ledger, and waits for none of them. A read of that environment that needs one joins its
    derivation in flight. A read that derives Citation scans, a File registry's row history or the cold build's address
    tables first claims each record, then looks for it again, because another derivation may have ended since it first
    looked: it does not derive again what that one wrote. The read of one address table or one row table claims nothing,
    so it can derive that table a second time, to the same bytes.
  - **The scan runs in a pool of processes.** A file's scan record is a pure function of its bytes and of the
    configuration's scan inputs, its key in the Derived index (prefixes, slugs, the object's id). The engine scans
    the files no record holds in a pool of worker processes, as many as the attribution pool has workers, w (section
    3.8), which is never 0 and costs each worker a descriptor within the 8 that w's formula already counts, started
    by forkserver on Linux and by spawn on macOS and Windows, never by fork of the threaded engine. The engine
    alone writes the records and assembles the table in the order the table defines, so the bytes do not depend on
    which worker scanned which file or in what order they finished. Each record received counts as the judgement's
    progress (ADR-3.4, a judgement that derives records is progress too). A file whose parsed reading the request
    already holds, an editor's buffer, stays on the request's thread. At w = 1 the pool still runs one process, so
    one worker is a pool, as the criterion's comparison needs. A worker the OS refuses to start is answered
    `E-ENGINE-EXHAUSTED`, as a refused git process is (AC-244), never scanned on the thread instead: a path taken
    only when the machine is short would be tested by nothing.
  - **A lost worker fails the request.** A worker that dies fails the request `E-ENGINE-INTERNAL`, which says which
    files were scanned; the request never answers from a table missing a file. The records already written stand,
    and the next request scans the rest.
  - **A cold validation uses the same pool, and the answer bound stays fixed.** Every cold judgement scans through
    the pool, so the validation of drafts in a fresh clone, which reads every file of each view it judges, divides
    its scan the same way; starting with the session does not apply to it, since no session precedes it. The answer
    bound keeps its value and formula (section 3.4). Since a judgement that derives records sends interim answers,
    the bound is a ceiling on a judgement's longest silence, not on its length, so a validation that grows with its
    history needs no larger bound. A bound scaled by the history's size would turn work into seconds by a constant,
    the defect section 3.4 removes; a stretch that derives nothing and outlasts the bound is the defect to fix, by
    deriving a record or by shortening the stretch.
  - **Why.** Measured on 2026-12-16 on the 8-CPU machine of the scale rows (one exploratory run each, under load), the
    door's first answer in a fresh clone of the public repository at `feae07a` took 8.68 s: `initialize` 0.36 s, the
    ledger fetch 1.45 s, then the `brief` 6.84 s. Of the `brief`, 5.71 s was the cold citation table: 4.09 s of
    scanning 817 files one after another on the request's thread, bound by the CPU, and about 1.6 s of git object
    reads and record writes. Threads would not help, since the interpreter's lock serialises the scan. Python stays
    the language (above): a pool divides the work, and no file is scanned in a faster language.
  - **Not chosen.** Starting the scan with the session alone: it hides at most the fetch's 1.45 s, and leaves the
    answer near 7 s. Optimising the parser first: a gain nobody has measured, on code whose every byte is an
    answer; it stays open to a measured change that keeps the bytes. A Derived index shared across clones, keyed
    by content: the records are already keyed by content, but a cloud session starts on a machine that holds no
    such cache, so it would not reach the case this budget is for; fetched from the remote, it would be computed
    records nobody reviews, trusted to answer, and a key that holds the build digest misses on every new build.
  - **What breaks if this is wrong.** The pool's start costs time and memory on every cold scan: on a machine with
    few CPUs, or on Windows, where spawn re-imports the package in each worker, it may cost more than it saves, and
    those platforms are measured, not held to the budget. A defect that makes a record depend on its worker breaks
    the determinism every answer rests on; the criterion compares the bytes at 1, 2 and one worker per CPU. The
    fetch and the rest of the `brief` stay on the path: `initialize`, the fetch and the part of the `brief` that
    reads the Ledgers take about 3 s whatever the scan costs, so a budget of 3 s would have had no margin, and 4 s
    is the figure the evidence gives. A prototype of the pool and the early start, measured quiet on 2026-12-16 (5
    fresh clones at `feae07a`, 8 CPUs), answered first in 3.78 s at the median (3.41 to 3.82 s) against 7.73 s on
    main, and warm in 0.38 s: `initialize` 0.30 s, the fetch about 1.55 s, and a remainder of about 1.1 to 1.2 s that
    waits for the Ledgers, mostly the name matcher's compile (about 0.63 s), the name scan (about 0.31 s, 148
    files) and the link edges (about 0.26 s).
  - **The name matcher may start before the fetch ends.** The matcher's compile and the name scan read the declared
    names, which the working tree's rows give, and the Ledger only binds them. In a clone that never fetched, they may run beside the fetch on the names the
    working tree declares, keyed in the Derived index by the digest of that name set, as every record is keyed by
    what it was derived from. Once the Ledgers arrive, the read computes the name set it answers from; it reuses the
    matcher and the name records when that set's digest equals the early one, and derives them again when it
    differs. No answer is given before the fetch ends (ADR-22.2.5 stands), and no answer reads a record keyed by a
    name set other than its own, so an early guess that proves wrong costs time, never a byte. **What breaks if
    this is wrong:** where the Ledgers bind a set the tree does not declare as is (a name released, or one still
    pending), the early work is thrown away and the first answer pays it in full, as now.
  - **A file Registry's history is folded as keys** (*amended* on 2026-12-17). A row the Ledger
    records and the judged file lacks is `unbound`, or `removed`, when the file once held its key on the judged
    tree's first-parent history, and `pending` when it never did. That is read from the `row-history` record, the
    fold of every key each version of the file held. The fold now derives each version's keys alone, and so does
    every other walk of the file's versions that reads only its rows' keys and numbers (the `row-removals` record,
    and the fold of the rows a Ledger's convergence reads):
    - **One key function.** A version's keys, each with the number its row states, are those its full row table
      would hold. They are read by the same reading of the file (its top-level headings, or its tables' key cells)
      and keyed by the same function, which `read_rows` also builds its rows from. The rest of the table is not built
      for a version such a walk alone reads: titles, spans, fields, errors and duplicates. A heading's key is a pure function of its content lines and of
      the Row form, prefixes and slugs it is read under, so the fold computes it once per distinct heading. The fold
      reads no Ledger, so it starts at admission beside the fetch, in the pool. A worker returns a version's keys,
      never its table.
    - **What the Derived index records.** The `row-history` and `row-removals` records are unchanged in key and
      value. No such walk writes a `rows` record for a version it reads. The `rows` kind still records the full table of every version
      an answer reads as a table: the judged file, the staged file, and the versions a row Citation's identity or a
      relink reads (ADR-6). Each of those derives its table, keyed by its content, when it first reads it, where a
      walk used to have derived it already. No record kind is added: the `row-history` records the fold keeps at the
      newest commit that changed the file, and at the tip, already spare a later fold the walk.
    - **Why.** The build measured 4.239 s at the median (4.124 to 4.431 s) against the 4 s of AC-589 (fresh clones at
      `feae07a`, 8 CPUs, 2026-12-17). A trace put 3.1 to 3.5 s of the `brief` in the fold. It built the full row table
      of each of about 160 versions of the criteria file, and wrote each as a record, to read only its keys.
    - **Not chosen.** A key scanner of its own, matching heading lines by pattern: a second grammar of one file,
      wrong on a heading in a fence or a setext heading, and it decides an Entry's state. Stopping the fold once
      every absent key is found: a key never held still walks the whole history, and the record would hold a partial
      fold that differs with the question asked. Classifying the absent rows only when an answer reads one: the
      judgement classifies every Entry of a Registry at once, and changing that for every request to spare a cold one
      moves the risk into the graph.
    - **What breaks if this is wrong.** Two copies of the key function, rather than one shared, could give an Entry
      one state on a cold read and another on a warm one. The criterion compares the walks' keys and numbers with the
      full tables' on every version. If the cost is the reading of the headings, not the table and its record, the
      median stays above 4 s. The build measures the gain before it lands, and the budget does not move without a
      ruling. A reader of a historical version's table pays its derivation where a walk used to pay it, but only for
      the versions it reads. One walk left on full tables would build every version's table anyway, and the gain
      would be lost.

### 2.1. Native parts, for three reads

Decided, not built (RUL-119): this whole section, the line `native` of the engine's status aside. `tessr find`, `tessr
brief` and the Prompt hint are held to **1 ms in the engine and 10 ms for the whole command**, warm, on the machine and
by the method of AC-606. Just after an edit, what is left of the refresh comes on top (ADR-15.2.6). Each part
is one measured routine:

| Part | What it does | What stays in Python |
|---|---|---|
| `command` | is the `tessr` on `PATH`: finds the clone, proves the engine's key, sends the command line of one of the three reads and prints the bytes it receives | the options, the refusals, the texts, and every other command |
| `search` | matches and scores passages for `find`, in the engine | what a query means, the limits, and the answer's text |
| `hint` | matches a prompt against the tables, in the engine | the rules, the tables and the note |

- **Python defines each rule, and a native part repeats it**, with the same bytes for every state and question. A part's
  tables and constants are generated from Python.
- **`command` hands over in doubt.** It prints only an answer the engine gave whole. Otherwise it starts the Python
  command, with the same arguments and before it writes a byte. This is the case of any other command, a fetch, an
  engine to start or replace, an engine of another account, `sudo`, a peer that does not prove its key, or a folder
  where it finds no clone by reading `.git`, a linked worktree's file included.
- **Python answers for a part** that is missing, does not load, was built for another `tessr`, was running when an
  engine died, or is not in `TESSR_NATIVE`, the list of the parts that may run native, all by default. `tessr system
  engine status` names each such part, and why.
- **A part that exists and does not load is a fault to repair, never a stop**.
  `tessr status` prints one `notice[native]` with the part, the system's error and the repair. A platform with no build
  gets no notice.
- **A part stays for what it gains.** One that fails the test of AC-606 is removed.
- **The parts lie outside the package directory**, since each holds the build digest, which covers every file there.
- **C, with no library but the platform's own.** A wheel carries its platform's parts. An install from source compiles
  nothing and runs in Python.
- **What breaks if this is wrong.** A native part that differs from Python gives two machines two answers. A defect of
  memory in `search` or `hint` ends the engine for every door of the clone.

### 2.2. The environment of a command

**The rule.** Each command brings its environment, which is its variables and its working tree. The engine runs git, and
every program that git starts, in it. What the engine remembers from a command belongs to that environment, and only a
command of the same environment finds it again. Two things are apart: one declared to depend on content alone, and what
the clone's last fetch of the ledgers answered, which belongs to the view that it wrote (ADR-22.2.5).

So a command's answer is the one of an engine that only its own environment had ever asked, save where *Left out* says.
No difference of environment stops or restarts an engine.

**Nothing is sorted, and nothing is listed.** The variables that can change an answer cannot be listed: git alone reads
more than sixty for these commands, and a clean filter may read any. Nor can the things that an engine remembers: it
holds more than twenty. A thing that nobody declared is made again in each environment. That costs time, and is never
wrong.

**What travels.** The body of a request holds `environment`, the client's variables, and `worktree`, its working tree.

- The client leaves out `PWD`, `OLDPWD`, `SHLVL` and `_`, which a shell changes at each step; `GIT_COMMITTER_DATE`,
  since Tessera's commits have a date of their own; and `GIT_INDEX_FILE`, which `index_file` stands for. It writes
  `GIT_DIR` and `GIT_WORK_TREE` as the absolute folders that git found, each only where its caller sets it. So a repair
  line names what the caller's shell holds, and no more (ADR-29.2.5).
- Where a request holds one of the two, the engine gives git both: with the second alone, a git that starts in that
  folder finds no git directory. The client starts an engine with both.
- **A `GIT_DIR` that is not the engine's own is refused.** No client sends one, since it asks the engine of the git
  directory that git found. A `worktree` is not compared with anything: `GIT_WORK_TREE` ties any folder to a clone, and
  git keeps no list of them.
- **The engine sets `GIT_AUTHOR_DATE` aside.** Git gives each commit's hook a new one, and each commit would be a new
  environment. So it is no part of the environment, and one git alone gets it: the one that names the signer of a Ledger
  act, whose date the act records (UGD-17.9.1). The client starts an engine without it. The gits that a client runs
  itself are its caller's, and are not concerned.
- A request that needs them and lacks one is refused. `shutdown`, the engine's status, reading or setting the MCP
  door's switch, and a knowledge folder's engine run no git, and need neither. The door's admission needs both: it reads
  the configuration, and starts the session's fetch.

**What the engine remembers.** It keeps one memory for each environment, one for what is declared, and that one answer.

- **Two environments are the same** when they send the same names, values and working tree. The engine compares a
  digest, made in memory and never written.
- **What is declared to depend on content alone** is shared by all. Its key names everything that it was made from, the
  program `git` aside (*Left out*): the ids and digests of ADR-29.2.5, or the bytes themselves. The function that makes
  it is given its key and the object view, and nothing of the environment that can change its answer. It asks git
  nothing in the clone. An object that the store lacks is fetched (ADR-29.2.5) by the environment of the command. The
  Derived index holds nothing else.
- **What is under way is remembered too.** A command joins the work that another started, such as a fetch, a scan or a
  refresh, only in the same environment. In another, it does its own, and never receives the other's result or failure.
- **A failure is its environment's**, with its text and the pause that follows it, for a Scope's fetch as for that of
  the ledgers. No file holds them.
- **Files have one writer at a time**, whatever the environments. The serial queue orders the writers of the clone, a
  lock of their own those of the High-water marks (ADR-2.2), held in the engine's memory and no file, and one lock those
  of a Scope's store (ADR-33.2.3): with a lock for each environment, two `git fetch` would write one store at once. A
  command can wait there for its turn, one that must fetch behind another's fetch for example. Then it reads the files
  as they stand, and does its own work if any is left: an MCP door that finds the ledgers there fetches nothing. One
  that has nothing to write or to fetch does not wait there. Nor does the fetch of an object that a store lacks, nor the
  writing of an object view (ADR-29.2.5): each adds whole files, and changes none that is there.
- **Work that no command waits for** has the environment of what it serves: an early refresh and the audit that of their
  state (AC-draft-7f91a5-1), the cold build and the session's fetch that of the request that asked for them, a start
  that carries the session's request included (ADR-22.2.5).
- **The files are the clone's.** Refs, git's logs, the index and what lies under `$GIT_DIR/tessera/`, the High-water
  marks and the lost Ledger heads found (ADR-2.2) among it, are read as they stand, whichever command wrote them, as git
  reads them. So is the answer of the clone's last fetch, which says of a Ledger absent from these refs that the remote
  held none (ADR-22.2.5).
- **The memory is bounded.** The engine keeps the memories of 16 environments. To make room for another, it drops the
  one that asked least recently among those that sent one request only, or none for 10 minutes. Where there is none, it
  drops the one that asked least recently of all. The kept states make room in the same order (ADR-15.2.8,
  AC-draft-7f91a5-1).
  - **Two things are not dropped.** The memory of an environment whose work is under way, such as an answer, a fetch or
    a mint in the queue, stays until that work ends, even as a seventeenth. A pause stays until it ends, its
    environment's memory dropped or not: it is a digest, a time and, for a Scope, one line of git's.
  - **Why this order.** A shell that changes a variable at each command does not push out the memory of an agent, and an
    environment that nobody uses any more does not hold a place.
  - **What it costs.** A dropped memory costs its environment the first question's time again, and changes no answer.
- The engine's log and its status speak of the engine, and are no answer: a line that it writes once stays so.

The model `models/engine-environment/EngineEnvironment.tla` checks the rule, and shows the wrong answer that follows
where it is left out: for the kept state, a refresh, a pause, a push, or a thing declared by mistake.

**The engine's own environment reaches no answer.** One function starts git. Once the engine serves, it refuses to start
one for which no environment is named. The engine reads in its own only where its clone is, and settings that change a
time or a size. `TESSR_MINT_RETRY_SECONDS` decides whether a write is refused, so it is read in the request. A `~` in a
setting is the request's `HOME`. Scratch files go in the request's temporary folder: the first of `TMPDIR`, `TEMP` and
`TMP` that names a folder where the engine can write, and the system's where none does. So a `TMPDIR` that does not
exist is no refusal, and changes no answer. What outlives a request goes in the system's.

**No locale changes an answer.** Every Python of Tessera's runs in UTF-8 mode, so it reads the name of a file, an
argument and a variable alike everywhere.

- The client starts the engine with `-X utf8`. Without it, an engine under a Latin-1 locale reads another name than
  git's for a document whose name has an accent, does not find it, and `tessr check` passes what it must refuse.
- A command, a hook or a door cannot choose how its own Python starts. So where that Python reads names in another
  encoding, it first starts itself again with `-X utf8`, in the same process, before it reads an argument or its input.
  Without it, a client under a Latin-1 locale asks the engine for `Ã©tÃ©` where its caller typed `été`, and reaches no
  engine in a clone whose path has an accent.
- It starts again by the command line that started it, with the option added. Written anew with `-m`, that line would
  have Python look for modules in the current directory first, and run a `json.py` of the checkout.
- The option is on the command line, not in a variable, so what the client sends stays its caller's.

**A write is its own environment's.** The queue serves the environment whose request waits first, with every mint that
then waits in it. One push serves the entries among them. Each name makes its own, since the commit that binds it is
signed by one author, at one date.

**A refusal that comes after an act has landed names what landed**, as far as the clone knows it. So it is for a file
that cannot be written (AC-631), for a High-water mark that cannot (AC-633), and for a Ledger that went to another
history meanwhile (ADR-2.2). That Ledger may be one that the act did not push to, and the read-back may show it, or a
mark. The `next:` never sends a mint again, which would take a second number.

**Another account**, on Linux and macOS. A command is root's where its effective account is root, as git reads it. So a
setuid program of root's runs root's commands, whichever account started it.

- **`sudo` is refused everywhere.** Root's command that needs a clone or a knowledge folder fails `E-ENGINE-UNREACHABLE`
  where `SUDO_UID`, which `sudo` sets, holds anything but `0`. Its `next` is `run it from your own account's shell,
  without sudo; if this is a shell that sudo opened, leave it first`. It fails before `tessr` starts a git, writes a
  file or starts an engine. So do the hook of a `sudo git commit` and each request of a door. An engine of root's
  refuses such a request too, so it never remembers such an environment. In a command of any other account, the variable
  says nothing.
  - **Why.** With that variable, a git of root's trusts a clone of the account that it names, and runs as root each
    program that the clone's configuration names, such as `core.fsmonitor`. Any process of that account can write that
    configuration. Where the clone is root's but its folder is the account's, it can also put a clone of its own at the
    same path, while the command runs or later.
  - **What it costs.** A clone that root owns, such as one of `/etc`, is served to a login of root's, not to `sudo`.
- **Root is refused where its git does not check who owns a clone.** With such a git, somebody who can write in the
  folder that holds a clone, root's own included, can put another clone in its place, and root's git runs the programs
  that this one names. So each command of root's that would start git first asks whether the `git` of its `PATH` has the
  whole check: that of the working tree and that of the git directory. Where it does not, or where no clear answer
  comes, the command fails `E-GIT-VERSION` before it reads or writes anything of the clone or starts an engine. So do
  the hook of root's `git commit` and each request of a door. No option, variable or setting changes that. What starts
  no git still answers, as `tessr --version` and the help do. Every other account is served with any git that `tessr`
  takes.
  - **From its version, or from a trial.** Git has the whole check since 2.34.4, 2.35.4, 2.36.2 and 2.37.1, each with
    what follows it in its line, and since 2.37.1 in every later line. `git --version`, run in `/`, tells it. A lower
    version proves nothing: Ubuntu 22.04 added the check to its 2.34.1. There `tessr` tries that very program.
  - **The trial.** `tessr` makes a folder of mode 0700 where its scratch files go, and two small clones in it, by itself
    and without `git init`: root gives the working tree of the first to the account 65534, and the git directory of the
    second. It runs `git rev-parse --git-dir` in each, with the command's environment less `SUDO_UID` and every `GIT_…`,
    in the C locale, no configuration read but the clone's, and deletes the folder. Git has the check where each of the
    two exits 128 with `safe.directory` in its text. Any other end is no clear answer: a clone that opens, another
    error, 5 s without an end, or a folder that root may not give away, as in a container with one account.
  - **Nothing is remembered.** Each run of a client, a door or a hook asks, and an engine of root's asks again at each
    request. The program on `PATH` can be a wrapper that starts another git from one moment to the next, with no change
    of its own.
  - **Each git of root's starts in `/`**, the trial's included, and is told its folder by `-C`. So a wrapper that picks
    its git by the folder it starts in, as some version managers do, gives the git that was tried, and never one that a
    file of the clone names. Git's answers are the same, a store named by a path from an object view included (2.34.1
    and 2.56.1).
  - **What it leaves.** The check is made when a request arrives, not before each git. Where root puts a git without the
    check in place of the one that was judged, while a command of root's runs, the gits that this command starts
    afterwards are not judged, and one of them can run another account's program as root. Nobody but root can make that
    change, and the next request is refused. `tessr system engine stop`, run before the change, ends once the engine has
    answered the request that it serves, and no git of that engine starts afterwards. What a command still asks goes to
    a new engine, which judges git again. UG-19.1 says when to change git.
  - **What it costs.** `git --version` takes 2 ms at the median, and the trial 9 to 16 ms (2026-12-25, 50 runs each). A
    command that an engine serves pays twice, once in the client and once in the engine. Git 2.34.1 as it was released
    opened both clones. Ubuntu's 2.34.1-1ubuntu1.18, 2.43.0 and 2.56.1 refused both, with `safe.directory` set to `*` in
    root's settings.
  - **The refusal.** Its location is the program's path. Its message is `this git does not check who owns a clone, so
    somebody else's program could run with root's rights` where one of the two opened, else `tessr cannot tell whether
    this git checks who owns a clone, and without that check somebody else's program could run with root's rights`.
    `expected` is `a git that refuses a clone of another account, as 2.34.4, 2.35.4, 2.36.2, 2.37.1 and later do`.
    `found` is `git <version>, which opened another account's clone`, or `git <version>, which could not be tried:
    <why>`, with `git of an unknown version` where `git --version` gives none. `next` is `if git can be updated here:
    update it, then run the command again; if another account owns the clone: run the command as that account`.
  - **What breaks if this is wrong.** Refused for nothing, a container or a job that runs as root stops until its git is
    updated. Served for nothing, root runs another account's program: 9 times in 273 with git 2.34.1 as it was released,
    where the clone was replaced under a command, and never in 286 with 2.56.1.
- **Root without `sudo` is served as any account**, as in a container or a CI job that runs as root on a checkout of
  another account, where root's `safe.directory` names that checkout.
  - **Where it does not, root is refused** `E-ENGINE-UNREACHABLE`, before `tessr` writes a file or starts an engine.
    `expected` is `a clone that root owns, or one that root's own git configuration trusts`, `found` names the folder
    and its owner, and `next` is `run it as the account that owns the clone (<owner>); in a container or a CI job, start
    the job as that user`. So it is for a Scope's store, which `next` calls `the store of the scope`.
  - **No line of `tessr`'s gives root a `safe.directory` command.** Nor does one name that setting to add a value, but
    for the refusal of a remote, after a condition (below). Another account can have put its own clone at the path a
    moment before, or before the command began. `tessr` cannot tell that clone from a checkout that root was meant to
    serve, and an agent does what `next` says. UG-19.1 gives the command, after what it grants and how to see whose the
    clone is.
  - **Nor does `tessr` quote git's.** Git's own refusal of an owner ends with that command. So where a git of root's
    fails and its text holds `safe.directory`, the command has the refusal above in the place of `E-GIT`, for the clone,
    a Scope's store or a view, whichever git of a command it is. Where the folder at the path is root's by then, `found`
    names it alone, and `next` is `run it as an account that is not root`.
  - **Root is refused at a remote on this machine.** A push runs the hooks of that repository with root's rights, and a
    fetch can run a program that its settings name. So root's command is refused at each remote that git takes for a
    repository on this machine, whoever owns it, before a git contacts it. It is served where root's own
    `safe.directory` names that repository.
    - **Not chosen: to serve it where nothing in it is another account's.** Three reviews each found one more place to
      judge: a folder that git passes over, a second file of settings, a folder of hooks, the promisor of the remote. To
      miss one is to run another account's program as root.
    - **Git holds the rule.** Each git of root's `tessr` has a `GIT_ALLOW_PROTOCOL` that lists `https`, `http`, `ssh`
      and `git` alone, less each that git's settings refuse, or that the list which the command holds lacks. No setting
      of the clone's adds to it. So a remote helper, such as `ext::`, is refused as well, whatever `safe.directory`
      names, and `next` then asks for an address of https or ssh. Git opens no repository on this machine: not the one
      that it is given, nor one that it goes to by itself, such as the promisor of a partial clone, a member of a group
      of remotes, or either while an engine starts (tried on 2026-12-26 with 2.34.1, 2.43.0 and 2.56.1). So an address
      that `tessr` misreads is refused by git, never contacted.
    - **`tessr` reads the address to name it, and to know whether root did.** It takes the addresses of the git that is
      about to run, `insteadOf` applied: the first `url` for a fetch, each push address for a push. An address is on
      this machine where it is a path, or starts with `file://`, whose `%` escapes are decoded and whose host is passed
      over. `~` is a home folder, and a path that starts with `..` counts from the working tree. No link is followed,
      and nothing in the repository is read.
    - **Root names it by the exact path, or by `*`.** A value that ends in `/*` does not count here. Git tries `<path>`,
      then `<path>.git`, so root names each of the two at which something stands. For either, the `.git` in it counts as
      well. That git's list then holds `file` too, provided that root has named each promisor and each member of a
      group that is on this machine. From there on root vouches for the repository, and for each account that can write
      there. Its owner, its settings, its hooks and what it borrows are not judged.
    - **The refusal** is `E-ENGINE-UNREACHABLE`, located at the remote's name, or at the Scope's: `the remote is a
      folder of this machine, and git would run its programs with root's rights`. `expected` is `a remote reached by
      https or ssh, or a folder that root's own git configuration names`, `found` is the path to name, and `next` is `if
      another account can do this: run the command as that account; if root trusts each account that can write in that
      folder: name it in root's safe.directory`. Git 2.56.1 can still refuse a push where root named another path than
      its own, `<path>/.git` for a working tree. The refusal is then the same, `found` being git's path.
    - **It holds no command**, though root could paste one. An agent does what `next` says, and it cannot know whom root
      trusts. UG-19.1 gives the command after what it grants.
    - **No line leads him there.** Where a line that `tessr` gives root to type would contact a remote that it refuses
      him, the `next` of that refusal stands in its place, after `root is refused the remote <name>, at <path>: `, or `by
      <protocol>: `. So it names the remote that is refused, where `found` can tell of another. In a partial clone, a git that needs an object fetches it from
      a promisor by itself. So there, each line that names a git command is judged at each promisor too.
    - **A remote by https, by ssh or by git's daemon is served**: the git at the other end runs under the account that
      the address logs in to, or the server's. An address that logs in as root by ssh gives root's rights there, and
      `tessr` cannot see whose the repository is.
  - **Two ways need no remote.** A fetch starts a git in each repository that the clone borrows objects from, so root's
    `tessr` sets `core.alternateRefsCommand` to a word of the shell that does nothing. And `status`, `diff-index` and
    `diff-files` start one in each submodule, where git checks no owner and runs what its `config` names (2.34.1, 2.43.0
    and 2.56.1), so they have `--ignore-submodules=dirty`, and a fetch or a push `--recurse-submodules=no`.
    - **What it costs.** Root's `tessr` does not count a submodule whose files are changed and not committed among the
      paths that differ. One that stands at another commit still counts.
    - **For root alone.** In any other account's command, `tessr` does what that account's own `git status` does in the
      same clone, with the same rights.
  - **Git's text can come from another machine**, as from the git of a remote reached by ssh, and it can name any
    folder. So where it names neither the clone nor a folder here that another account owns, the refusal is the one of
    any git that fails, and `(a command that tessr does not repeat)` stands in `found` for each line of git's that holds
    `safe.directory`.
  - **`tessr` reads the owners itself**: that of the working tree, of its git directory and of the one that a linked
    worktree shares. So the refusal names the owner, and comes before a git runs in the clone. And where git finds no
    clone, root's `tessr` looks for the nearest folder above that holds a `.git`, before it says that there is no
    repository: the `next` of that refusal is `git init`.
  - **Git reads `safe.directory` for it.** Root's `tessr` runs `git config --show-scope --type=path -z --get-all
    safe.directory` in `/`, in the command's environment, and leaves out the values whose scope is `local` or
    `worktree`. So it has those of the system's files, of root's own, of the files that they include and of
    `GIT_CONFIG_COUNT`, and none that a clone holds. Status 1 says that there is none. Any other failure is `E-GIT`. It
    asks only where one of these folders is not root's or a remote is on this machine, so elsewhere it costs no process.
  - **The forms are those of the newest git.** `*` and `.` name every folder, `<folder>/*` each one below it, and any
    other value the folder itself. An empty value cancels those before it. Both paths are compared once their links are
    resolved. An older git takes the exact path and `*` alone: where it refuses a clone or a Scope's store that another
    form names, root gets the refusal above, and UG-19.1 says to name the full path.
  - **Where `SUDO_UID` is missing, every other rule here holds.** It is after `su`, `doas`, `pkexec` or `runuser`, in a
    cron job, in a setuid program, and under a `sudo` that is told to drop it. The variable is what makes git trust the
    account's clone. Without it, root's clones alone are trusted, and nothing is left to refuse.
  - **What it leaves.** Root's command can hold the account's `HOME`, `PATH` or `GIT_CONFIG_GLOBAL`, as after `su -m`.
    The account then chooses root's `git`, or the settings that it reads: they can name a program, and name the clone in
    `safe.directory`. So the account's programs run as root, as they do at any `git status` that root types there.
    `tessr` does not refuse it: a CI job in a container can run as root with a `HOME` that belongs to another account.
- **For root, git finds the git directory itself.** Git checks the owner of one that it finds, not of one that `GIT_DIR`
  names. So a `tessr` of root's, its engine or not, gives neither `GIT_DIR` nor `GIT_WORK_TREE` to any git, though the
  command holds them. The folder that `-C` names is the working tree, a Scope's store or an object view (ADR-29.2.5),
  with `GIT_CEILING_DIRECTORIES` naming the folder above, or git would go up from an empty store to the clone. So the
  git that was judged checks the owner at each call, those of the audit and of an early refresh included, whatever
  stands at the path by then.
  - In an object view, git checks the owner of the view, not of the objects. So each variable that names a store of the
    clone or of a Scope for git, `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES` alike, names it by a path
    from the view's folder, such as `../../../objects`. So it is where git reads the commit of uncommitted text beside
    the store (ADR-29.2.5), whichever of the two is the alternate. `tessr` writes no `objects/info/alternates`, whose
    paths count from another folder. By a path from the root of the disk, a clone put in the place of root's while git
    runs would give its own bytes for an id, and a record would keep them.
  - **A path that holds a `:` is refused**, since `GIT_CEILING_DIRECTORIES` is a list that `:` separates, and git has no
    way to quote it there. From an empty store, git then went up to the clone, exit 0 (git 2.56.1). Where the path of
    the working tree, of its git directory or of the shared one holds a `:`, its links resolved, root's command fails
    `E-ENGINE-UNREACHABLE` before it writes a file, `found` naming the path. `next` is `run it as <owner>` or, where the
    owner is root, `move the clone to a path that holds no ":", then run the command again`.
  - Where root's command holds `GIT_DIR`, `GIT_WORK_TREE` or both, they must tie the working tree to the git directory
    that git finds from it. Otherwise it fails `E-ENGINE-UNREACHABLE`, `next` being `run it in the clone's
    working tree, with GIT_DIR and GIT_WORK_TREE unset`.
  - **What it costs.** Root's `safe.directory` must also name each Scope's store that another account made. Where the
    file system gives root's files to another account, git refuses the views, and `tessr` does not serve root.
- **In a clone of another account, that account can read what git and the clone need of what root's `tessr` leaves, and
  neither root's `engine.json` nor its locks and logs.**
  - **No other account ever reads root's `engine.json`, nor a lock or a log that root's `tessr` made.** Whoever reads
    that `engine.json` runs programs with root's rights. So root's `tessr` makes each of these files with mode 0600,
    whatever the umask: `engine.json`, `engine.lock`, `clone-id.lock`, `engine.log` and the logs of the doors. No rule
    here gives one of them another mode or another owner. A log that the account made before stays its
    own, and root's engine adds its lines there: they hold no value of a variable (*Secrets*).
  - **The rest is readable.** `tessr` and its git have root's umask without the bits that take reading away: 022 for 027
    and for 077. Otherwise git lists none of the refs in a folder that root made, and exits 0, and the account cannot
    replace a pack that root fetched.
  - **In the working tree, what root's `tessr` makes is not root's.** A file belongs to the account of the one that it
    replaces, and any other file or folder to the account that owns the folder it is made in. `tessr` gives it by its
    open descriptor, when it has just made it: a file before it takes its name, a folder while it is empty and still
    root's. Otherwise the account cannot write the text of an Entry that root minted, nor mint another in a folder that
    root made. Set aside there, that folder would stay for good, since its owner alone can empty it, and the next `git
    add -A` would add it. Where the system refuses the gift, as in a container without that right, the file stays root's
    and the command goes on.
- **Trust in a clone is whole.** Whoever can write in the git directory of a clone that root trusts has root's rights
  there: a line in its `config` names a program, and root's next git runs it. No rule of `tessr` takes that back. So the
  rules below bind what `tessr` itself opens, reads and writes. They hold against a link that a commit brings, and
  against a clone that is put in the place of another. What git does by path in the git directory is a limit (*What it
  leaves*, below), and UG-19.1 says so where root is told how to trust. Two of these limits cost little to close:
  - **A fetch of Tessera's writes no `FETCH_HEAD`**, for any account (`--no-write-fetch-head`), so none goes through a
    link there. Nothing of Tessera's reads that file.
  - **Root's command that would have git change the clone's `config` looks at it first**, as `tessr setup hooks` does
    before it writes the fetch lines. Where a link stands there, it fails `E-ENGINE-UNREACHABLE` before it writes
    anything, `next` being `make <path> a file of the clone, not a link, then run the command again`. For another
    account, a link there is its own affair. A second name needs no rule: git replaces the file by a new one.
- **Root's `tessr` writes in the clone that it opened.** The engine, a client and a door each open the git directory
  once, with the one that a linked worktree shares, and the engine opens the working tree of each command. Each file of
  the clone that they create, replace or delete is named from that open folder, never by a path from the root of the
  disk. So where another clone is put at the path, they write nothing there, and still delete their own files in the
  first.
  - **What they open is root's, or `safe.directory` names it.** They read the owner from the folder once it is open.
    That git served the path is no proof, since another clone can have been put there after. Otherwise root's command is
    refused as above, `found` naming the owner.
  - **No link is followed below it.** Root's command that meets one in the place of a folder, on the way to a file that
    it writes, fails `E-ENGINE-UNREACHABLE`, `found` naming the link, `next` being `make <path> a folder of the clone,
    not a link, then run the command again`. A mint opens the folder of its Entry before it takes a number, and a sync
    each file that it will write, with its folder, so no number is granted for a command that a link refuses. Where the
    link is put there later, the number stays granted (*Once a number is granted*, below). One place is apart: an
    engine that starts deletes whatever stands in the place of a folder of views, the link and not what it names
    (ADR-29.2.5).
  - **A file is replaced, never written in place**, save a log and a lock. The new file is made under a name that no
    file has, then renamed over the old one. A link in the place of one that `tessr` makes anew, such as `clone-id`,
    `engine.json` or a record of the Derived index, is replaced too.
  - **It reads there too.** Each file of the clone that root's `tessr` reads, each folder that it lists and each name
    that it looks for is named from an open folder, with no link followed, at its last name either. So are the files of
    the git directory and of a Scope's store. Of git's own, `tessr` reads `shallow`, whose text goes into a view,
    `commondir`, `packed-refs`, `info/grafts`, `objects/info/alternates`, the files of the branches, the reflogs,
    `MERGE_HEAD`, `MERGE_MSG`, `SQUASH_MSG` and the `orig-head` of a rebase. An account can put a link there for a
    moment, and a commit can hold one. Read by its path, it would lead to a file that root alone may read.
    - **A link is a link, and `tessr` looks at nothing that it names**, not even whether it exists. Where root's command
      needs the text of a file and meets a link, it is refused as above, `next` being
      `make <path> a file of the clone, not a link, then run the command again`. A file that Tessera names itself is
      refused to every account in the same words, and `AGENTS.md` and `CLAUDE.md` may be a link to each other
      (ADR-39.2.2): root's `tessr` reads the text of that link alone.
    - **In the clone of another account, root's `tessr` opens no file whose owner and mode keep it from that account.**
      `tessr` asks the open file, before it reads a byte: the owner of the folder that `tessr` opened must own it, or
      its mode must let everyone read it, or let its group read it where that group is the folder's. Otherwise root's
      command fails `E-ENGINE-UNREACHABLE`, `found` naming the path and the owner of the file, `next` being `run it as
      <owner>`, the owner of the folder. So a second name of a file of root's gives nothing away. The number of its
      names is no proof, since the account can delete its own once root has opened the file.
    - **What git quotes, `tessr` opens first.** Where git cannot read `packed-refs`, `shallow`, `commondir`,
      `info/grafts` or `objects/info/alternates`, its words quote the file, and every line of it for the last two (20 of
      git's files tried as links, git 2.56.1). So root's command opens each of them in the clone, and in each Scope's
      store that it uses, by the two rules above, before it starts a git that reads it. So it is for the
      `info/alternates` of each folder that `objects/info/alternates` names, and of those that this one names, as far as
      git follows them.
    - **Two kinds of file are apart**, since they are root's own and mode 0600: `engine.json`, the locks and the logs,
      whose text `tessr` never shows; and the mark of a pack that root's git fetched (`.promisor`), which `tessr` makes
      readable only where it holds nothing but what git writes in one.
    - **Nothing of what is refused comes out.** No byte of it is in a document, an answer, a message, a log, a view, a
      scratch file, a record of the Derived index, a git object that `tessr` writes or a Ledger. A read that is refused
      ends the command, and is never taken for a file that is absent. A reflog is apart: what it would tell is said not
      to be checked, and the commit goes on, as for a user who cannot read it (ADR-6.2).
    - **Root's `tessr` reads no git object from its file.** Another account can have written it, and git alone reads
      these formats for root.
    - **`tessr` asks git for no text that git reads by a path.** Where root's `tessr` needs what git makes of a file, by
      a clean filter for example, it reads the file itself, and gives git the text on standard input (`hash-object
      --stdin --path=<path>`). A git that reads the working tree itself, such as `diff-files`, gives `tessr` ids, names
      and line numbers alone.
    - **A file that root rewrites** gives its owner and its mode to the new one, both read from the descriptor that gave
      its text. `tessr` reads it again just before the rename. Where its bytes are no longer those that the command
      read, nothing is written over them, and the command fails `E-ENGINE-UNREACHABLE`: `the file changed after this
      command read it`, `expected` `the text that the command read`, `found` `<path>, which holds other text` or
      `<path>, which is gone`, `next` being `run the command again`.
    - **Once a number is granted, no refusal of a write says to run a mint again**, since that takes a second number. A
      link, or a file that has changed, is then told as any file that `tessr` could not write: `tessr mint` is
      `E-MINT-WRITE`, and `next` says what to write by hand (AC-631). `tessr sync` is `E-SYNC-CONFLICT`, and the next
      sync writes what is left. `found` says what stands there, in the words above.
  - **Root's `tessr` reads, writes and deletes no hook outside those folders.** `core.hooksPath` can name any folder,
    such as `/etc/git-hooks`, and a link at its last name can lead anywhere. Where that folder is not below one that `tessr`
    opened, root's `tessr setup hooks` treats each hook there as one that Tessera did not write: it is listed under
    `foreign`, and the notice gives the line to add (ADR-26.2.18). `tessr setup clear` leaves it, and no notice says
    that the clone has no hook. A folder in the clone, such as `.husky`, is written as any other.
  - **A log or a lock is written only where it is a regular file with one name**, since another name can lie outside the
    clone. Root's command that meets anything else in the place of the engine's log or of a lock fails
    `E-ENGINE-UNREACHABLE` without waiting on it, as a named pipe would have it do. `found` says what stands there, and
    `next` is `once no tessr engine runs in this clone, by default 10 minutes after its last request: move <path> out of
    the way, then run the command again`. The wait is there because an engine holds its lock by the file, not by the
    name. A door that meets it in the place of its own log goes on with no log, as where it may not write one.
  - **Git goes by path**, and checks the owner of a clone that it finds. It does not where `git init` makes one, nor
    where it writes a trace. So root's `tessr` runs no `git init`: it writes an empty Scope's store itself, as it writes
    an object view. A trace that it asks of git is a scratch file.
  - **What it needs of Python**: `os.supports_dir_fd` holding `open`, `mkdir`, `rename`, `rmdir`, `stat` and `unlink`,
    and `os.O_NOFOLLOW`. Linux has them, and so has macOS since 10.10. Where one is missing, root's command fails
    `E-ENGINE-UNREACHABLE`, `found` naming it, `next` being `run it as an account that is not root`.
  - **A scratch file goes in the system's folder**, `/tmp`, then `/var/tmp`. The one that a variable names serves only
    where root can write in neither. `su` keeps the account's `TMPDIR`: in a folder of its own, the account can put a
    link at the path by which git opens a trace.
  - **A git that serves a notice alone fails nothing.** After a mint, the command asks git where the hooks are
    (ADR-26.2.16), and git refuses a clone that was put there meanwhile. The number is granted by then, so the command
    prints it and exits 0, without the notice.
  - **What it leaves.** A file outside the clone that root itself names, such as the call log of the MCP door, stands
    where root says. A link to another clone of root's, put in the place of a folder just before a git starts there,
    leads that git to the other clone. In the place of a Scope's store, its fetch then moves the refs under
    `refs/tessera/` there and prunes objects that no ref reaches. The `git add` of a `tessr registry move` or of a
    `tessr setup clear` reads by path. It runs in the folder whose owner git checked, so a link can mislead it only
    where someone else can write in that clone, and git gives them root's rights there already. A `next` that root runs
    goes by path, as does each command that root types there. A file is judged by its own mode, not by that of its
    folder: one that everyone may read, in a folder of root's that is closed to others, is read. Only root can have put
    that folder in the clone, since Linux lets no account move another's folder into a folder of its own. A link put at
    `config` after `tessr` looked leads git's write out. One put then at a file that git quotes, such as `packed-refs`,
    shows lines of a file of root's in `E-GIT`: only git's own open could refuse it, and it takes the right to write in
    the git directory, which gives root's rights there already. Git waits for ever on a named pipe that stands in the
    place of a file that it reads, such as `HEAD`, `config` or `commondir`, and on a link to `/dev/zero` in some of
    these places. So does `git status`, and `tessr` waits with it until it is stopped, under any account. No commit can
    put one there: it takes the right to write in the git directory. To look before git starts would not hold, since a
    pipe can be put there after.
- **A knowledge folder has no git, and the same rules.** Its engine's files lie in the cache folder that the command's
  environment names (ADR-30.2.7), which is the account's where root holds the account's `HOME`. So for root,
  `tessera/kb/<id>/` in that cache folder stands for `.git/tessera/` in the rules above. What is read in the knowledge
  folder goes only into root's own answer and into that cache folder, where each file that root's `tessr` makes has mode
  0600. The cache folder must be root's own, since no `safe.directory` names one. Where it does not exist, the nearest
  folder above it that does must be. Otherwise root's command fails `E-ENGINE-UNREACHABLE` and writes nothing there,
  `found` naming the owner, `next` being `set XDG_CACHE_HOME to a folder of root's, then run the command again`.
  - **A knowledge folder that root names** by `--kb` or `TESSR_KB_DIR` is read as any account's is, whoever owns it
    (ADR-40.2.9).
  - **One that `tessr` finds is trusted as a clone is.** `.tessera/kb/` is looked for from the current folder up
    (ADR-30.2.7), so any account can put one above the place where root works. Before root's `tessr` reads a file there,
    the folder that holds `.tessera/`, `.tessera/` itself and `kb/` must each be root's, a link among them included,
    and so must the folder that the link names. Or root's `safe.directory` must name the folder that holds `.tessera/`,
    in the forms above. Otherwise the command fails `E-ENGINE-UNREACHABLE`, starts no engine and looks no further up.
    `expected` is `a knowledge folder that root owns, or one that root's own git configuration trusts`, `found` names
    the folder and its owner, and `next` is `run it as the account that owns the folder (<owner>); in a container or a
    CI job, start the job as that user`. The message says that a file there could stop root's command or fill its memory.
    Where they are all root's, the files are read as ADR-40.2.9 says, which follows a link outside a git working tree,
    since a container platform mounts them as links. Where `safe.directory` was needed, they are read as those of a clone of another
    account: from the open folder, through no link, and never one that is no regular file.
  - **What breaks if this is wrong.** With no trust given, a link at `trust.toml` to `/dev/zero` fills the memory of
    root's engine, and a named pipe there stops each of root's commands for ever.
- **An engine of another account is left alone.** While the lock is held and `engine.json` belongs to another account, a
  command fails `E-ENGINE-UNREACHABLE` at once. The account is the owner of the file that the command read, and not of
  what stands at its path before or after. Where the system refuses the read, as it does of root's, it is the owner of
  the file at the path. The command sends that engine nothing, and does not stop it. With the lock free, the command
  starts its own engine, which replaces the file, whether it could read it or not. It deletes
  the file first, while it holds the lock itself, so no command takes it for the new engine's, however late that one is.
  - **A lock that the account may not open says nothing**: neither that it is held nor that it is free. It is a file
    that may not be opened, as any other under `$GIT_DIR/tessera/` but `engine.json`. The command is refused the same
    way as soon as it meets one that it may not open or write, and `next` is the second below.
  - `found` names the other account by its name with its number, `ana (1001)`, or by its number where it has no name.
- **No `next` asks anyone to act as root.** The account can write the program `tessr` and the files of the clone, so
  root would run, or give away, what any process of the account had put there. For what lies under `$GIT_DIR/tessera/`,
  `next` is:
  - in a git directory of the caller's own, where the lock is held: `run the command again once that engine has ended,
    by default 10 minutes after its last request`;
  - there, where a file or a folder may not be opened or written: `once no tessr engine of <account> runs, by default 10
    minutes after its last request, put a copy of your own in its place, then run the command again: ( cd <git dir> &&
    mkdir tessera.1.new && cp -RP <names> tessera.1.new && mv tessera tessera.1 && mv tessera.1.new tessera )`. The
    owner of the git directory needs no other right for it.
    - `<names>` are those directly under `tessera/` that the account may read whole, such as `tessera/high-water.json`.
      Where there is none, the line has no `cp`. `1` stands for the first number that is free, and each path is quoted
      for a POSIX shell.
    - **The copy comes first**, and holds only what `cp` can read. So any error of `cp` stops the line before anything
      has moved, that of a full disk included, and the High-water marks and the MCP door's state are where they were.
    - The engine writes again what is left out: its own files, the Derived index, and a Scope's store, which it fetches;
  - in the git directory of another: `run it as <owner>`, or, where the owner is root, `work in a clone of your own`.
  - Views alone need no `next`: the account's engine moves aside those that it may not delete (ADR-29.2.5).
- **Root repairs nothing in the clone of another account.** Root's command can meet damage there, a link in the place of
  a folder or of a file, or a log that is no regular file. Its `next` is then the usual line, after `have <owner> run
  this: `, the owner being that of the git directory. So it is for each repair of ADR-29.2.5, for a configuration file
  that is gone, and for a file or a row to be written by hand once its number is granted. In the knowledge folder of
  another account, the owner is the folder's, and a link there is to become a file `of the knowledge folder`.
- **Elsewhere in the git directory, the account's way out keeps its work.** Root's git makes folders in which the
  account cannot write, such as `objects/3a`, and files that git writes in place, such as `FETCH_HEAD`. The account's
  own `git add` then fails for one id and not for another, and a mint can lose its number.
  - **Who looks, and when.** In a git directory of the caller's own, the commit hook looks before it judges, and each
    command that writes there before it takes a number. They look at the folders that git uses under `objects/`, at
    those under `refs/` and `logs/`, and at the files that git writes in place: those under `logs/`, `FETCH_HEAD` and
    `COMMIT_EDITMSG`, with those of each linked worktree, such as `worktrees/<id>/FETCH_HEAD`. A **place** is what
    belongs to another account and may not be written. Under `refs/` and `logs/` it is the whole of `refs` or `logs`,
    since git reads as refs what is left beside a folder of refs. Elsewhere, it is the topmost folder that is not the
    account's, or the file.
  - **The first answer is a copy.** Where there is a place, the command is `E-GIT`, `found` naming the first one and its
    owner. `next` is: `while no other git or tessr runs in this clone, put a copy of your own in their place, then run
    the command again: ( cd <git dir> && for p in <places>; do [ ! -e "$p.1.new" ] && cp -RP "$p" "$p.1.new" && mv "$p"
    "$p.1" && mv "$p.1.new" "$p" || exit 1; done )`. `<git dir>` is the one that the worktrees share, and each place is
    a path from it. `1` stands for the first number that is free beside every place.
  - **Why the copy comes first.** A disk that is full stops the line before a folder has moved, and each path holds
    what it held. Nothing is deleted: each object, branch and stash is in the copy, and in what stands aside. What another git
    writes in `refs` between its copy and its move, or a `tessr` that grants a number there, would be left aside. So
    neither may run.
  - **A line that is killed between its two moves** leaves no `<place>`, but `<place>.1` and the whole copy,
    `<place>.1.new`. Without `refs`, git says that there is no repository, and a `git init` would then show a clone with
    no commit. Without `logs`, the stashes are gone from `git stash list`. So a command that finds the two names and no
    `<place>` is `E-GIT`, `next` being `end the copy that was stopped between its two moves, then run the command again:
    mv <place>.1.new <place>`, both by their whole path. It looks for them where it looks for places. It also does
    before it makes a new `tessera/`, and before it says that there is no repository, in the nearest folder above that
    holds a `.git`.
  - **The last answer is a copy of the whole clone**, where a copy of the places is not enough: the account may not read
    a file or a folder that the command needs or that the line would copy, as after a `git gc` of root's own under a
    umask of 077. It is also the answer where the command must write in a folder of the working tree that belongs to
    another account and that it may not write. A mint looks there too before it takes a number. The command is `E-GIT`,
    `found` naming the path and its owner. `next` is `while no other git or tessr runs in this clone, copy it whole: (
    cp -RP <clone> <copy> ); go on without each file that the copy names as one you may not read; at any other error,
    delete <copy>, make room and copy again; then tie to the copy what names the old clone: ( printf 'gitdir: %s\n'
    <dir> > <each>/.git; git -C <copy> worktree repair <each>; printf '%s\n' <copy> > <git dir>/tessera/left ); run the
    command again in <there>, and work no more in <clone>`. Each path is quoted for a POSIX shell.
    - `<clone>` is the folder whose `.git` is the git directory that the worktrees share, or that directory itself where
      it has another name. For a submodule, it is the working tree of the outermost repository. For a folder of a linked
      worktree, it is that worktree.
    - `<copy>` is the first free name of `<clone>.1`, `<clone>.2` and so on or, where the account may not write beside
      `<clone>`, of the same name in its `HOME`.
    - `<each>` is each linked worktree whose folder exists, by its path inside `<copy>` where the copy holds it, such as
      `<copy>/.claude/worktrees/x`, else by its own path. `<dir>` is its folder under `worktrees/` in the git directory,
      that of `<copy>` where the copy holds one. The first `printf` stands once for each, and `repair` names them all.
      Where the copy holds no git directory, `<each>` is only the worktrees that it holds. With none, neither step is
      there. For a submodule, `-C` names its working tree in `<copy>`.
    - **Each link is written before `repair`.** A copied worktree still names the old clone, so a commit made there
      would land in the old one. `git worktree repair` without a path ties the old clone's worktree to the copy. With
      the path, git 2.34.1 ties the copy's worktree to the old clone. With the link written first, 2.34.1 and 2.56.1
      both tie each copied worktree to the copy, and leave the old clone's own as they were.
    - The last `printf` is there in Local mode alone, or where the mode cannot be read, and only where the copy holds
      the git directory. `<git dir>` is the one that the worktrees of `<clone>` share.
    - `<there>` is the working tree of the command in `<copy>`. In a linked worktree that the copy does not hold, it is
      that worktree itself, now tied to `<copy>`.
  - **In Local mode, the old clone is marked, and grants no more numbers.** The two would hold the same Ledgers, so each
    would grant the next number. Where `tessera/left` is in the shared git directory, each command that would write a
    Ledger is `E-ALLOC-ABSENT`, from each worktree of that clone, before it takes a number or writes a file. `found` is
    the path that the mark holds. `next` is `if <copy> took the place of this clone: run it there; if that copy was
    abandoned: delete <git dir>/tessera/left, then take the worktrees back, then run the command again: git -C <clone>
    worktree repair`. The mark counts by its presence, so an empty one, as a full disk leaves it, refuses too: `found`
    is then `<git dir>/tessera/left, which names no copy`, and `next` starts with
    `if a copy took the place of this clone: run it there`. Reads are served, and so is `tessr mint --provisional`. A
    marked clone is offered no second copy: `next` is then this one. The `repair` takes back the linked worktrees that
    lie outside the clone.
    - **Where the account may not write in that `tessera/`,** the command first gives the refusal and the line of
      `.git/tessera/`, above. The copy is offered once that is done, so the mark can be written. Where the folder does
      not exist, `tessr` makes it before it prints the line.
    - An older `tessr` does not read the mark, and still grants numbers there. So does any `tessr` where the second step
      was not run, or where the shell says that it could not write the mark.
  - **What only the clone holds is carried**, since `cp` takes all that the account may read, and no list can miss one:
    - branches, tags, notes, a detached `HEAD`, the stashes in their order, the reflogs, and what is staged;
    - uncommitted and ignored files, and each submodule with its own commits;
    - the configuration, the hooks and `info/exclude`;
    - where the repository has no remote, its Ledgers, which are nowhere else;
    - what lies under `tessera/`: the High-water marks, the lost Ledger heads found (ADR-2.2), the next provisional
      number and the MCP door's state. The copy draws a clone id of its own (section 2).
  - **What `cp` leaves out is not lost in silence.** An object that the remote holds comes back by the `next` of
    ADR-29.2.5, and a Ledger's view by the next fetch. `git restore` brings back a committed file of the working tree.
    The rest is in `<clone>`, and its owner alone can read it.
  - **No copy is offered where it would hide a loss.** Without `packed-refs`, git shows a clone with no commit, and one
    with no remote would grant its numbers again. So the look also covers `HEAD`, `config`, `packed-refs`, `index`,
    `logs/refs/stash` and the refs, those under `refs/remotes/` aside, and those under `refs/tessera/` where the clone
    has a remote. Where the account may not read one, `next` is `commit nothing here, nor in a copy: <path> holds what
    only this clone has, and only <owner> can read it. Once your account can read it, run the command again`. Git says
    that there is no repository where it may not read `HEAD`, so `tessr` looks at the nearest folder above that holds a
    `.git` before it says so.
  - **What it leaves.** The linked worktrees of another repository inside `<clone>`, such as a submodule's, stay tied to
    the old clone: the line names those of the command's repository alone. A git directory made with
    `--separate-git-dir` is copied without its working tree. A `git gc` of root's own under a umask of 077 packs the
    account's refs and commits where it cannot read them, so root alone can give them back. No git of `tessr`'s does,
    since it drops the bits of root's umask that take reading away.

**Secrets.** The values can hold tokens. They go only to a peer that proved the key, over `127.0.0.1`. The engine writes
none to its log, nor to a file that outlives the request, nor a part of one: a folder of `PATH`, or the name of a
remote, which `GIT_CONFIG_COUNT` can give. Git's text can hold one: the engine quotes it only to the
environment whose git wrote it, in `E-GIT` or in the notice of a Scope. It drops them once the request's work is done,
save those that a kept state was made with, which an early refresh needs: they go with that state. The boundary stays
the account.

**The other clients.** The native command sends every variable too (AC-draft-7f91a5-2). The Claude Code mod can only ask
its host for one by name: it sends `PATH`, `HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_GLOBAL`, and on Windows `USERPROFILE`,
`HOMEDRIVE`, `HOMEPATH`, `PROGRAMDATA`, `SYSTEMROOT` and `TEMP`. It draws links, and decides no gate. A mod that sends
none, of an older source clone, is refused as any request that lacks `environment`. It shows no refusal, so each Address
in a reply stays plain text. UG-5.3 and UGD-5.2 say why, and how to update it. It leaves another account's engine alone
too: it does not contact it, sends it nothing and draws no link. Its host names no owner of a file, so on Linux and macOS
it runs `test -O` on `engine.json`, once for each engine; where it finds no `test`, it draws no link. On Windows it runs
nothing: the file is readable by its engine's account only, and that the mod read it is all it can tell.

**Left out.** None of these gives an account more than it has.

- **A sandbox that lets the engine be reached.** A process of the same account, confined, that can read `engine.json`
  and connect to `127.0.0.1` makes the engine run any program, in any folder, outside its sandbox: a variable names one,
  such as `GIT_SSH_COMMAND`. The account has these rights, and the sandbox meant to withhold them. One that must hold
  denies the file or the connection. On Linux, Claude Code's sandbox gives each command a loopback of its own, so the
  engine is out of reach. On macOS, its setting `allowLocalBinding`, false by default, lets the command connect. Leave it
  off, or name the file in `sandbox.filesystem.denyRead`: `~/**/.git/tessera/engine.json` for the clones below the home
  folder, and one entry for each folder of clones elsewhere, such as `/srv/clones/**/.git/tessera/engine.json`. With no
  `~/` nor `/` in front, a path of the user's settings is read below `~/.claude` and protects no clone. This was not
  tried.
- **The `git` that made a shared thing.** A key names contents, not the program that read them (ADR-29.2.5). Where two
  environments find two programs `git` that answer otherwise about one object, the answer that came first serves both,
  that of `check` included. The key cannot name the program: a `git` on `PATH` can be a script or a launcher that starts
  another.
- What a process inherits beside its variables: an engine started in a sandbox that has no network cannot push for a
  command outside it. Nor does the Python that runs the engine count, between two installs of one build.
- `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES`. What is declared stays true of its
  id. So a command that holds one of them can be answered from an object that git, alone, would say is missing.
- Time. A command can wait behind another's work, and a fetch whose time passes in the queue or at a Scope's lock then
  fails.
- Any program that git starts and that reads the author's date, or one of the variables that the client leaves out: a
  clean filter or a pre-push hook, for example.

**What it costs.** Measured on 2026-12-23, on an AMD Ryzen 7 7800X3D under WSL2 at load 37 to 39, save where a line says
inferred.

- **To send**: the 77 variables of an agent's shell, 7 KB, took 36 µs at the median to copy and write, and 11 µs to
  read.
- **A new environment**, on this repository, with one `Service` for each and one Derived index: 7 MB for each, and a
  first Prompt hint of 0.4 s where the next takes 0.1 s. A first `check` took no longer than a repeated one. A kept
  state is more (ADR-15.2.8).
- **How many there are.** Two commit hooks of one shell differ in `GIT_AUTHOR_DATE` alone, so without it they are one
  environment. Two commands of one agent's shell were one too, and its MCP door another. A shell history that sets a
  variable at each command makes each a new one: nothing is remembered between them.
- **A remote that does not answer** is asked again by each environment, 5 s at most for a lazy fetch, once a minute.
- **Mints.** `k` environments that wait together make `k` pushes, 3.3 s each on GitHub (ADR-2.4), where one push served
  them all. So the last of four waits about 13 s (inferred).

**Not chosen.**

- A table of what the engine remembers, with a rule for each row. It had five rows, and missed the branch that the
  remote's `HEAD` names, the session's fetch and the binary behind Git for Windows' launcher.
- Comparing environments, and replacing the engine where they differ. Two terminals differ, so it needs a list of the
  variables that count, and a wait, or two commands can stop each other's engine for ever.
- A fixed environment for git, save to reach the remote. A container that sets `HOME` loses its `safe.directory`, and a
  `git-lfs` outside the system's folders is not found.
- Programs started by the client. A push would wait for its client under the engine's lock.
- One engine for each environment: two would write in one clone (RUL-4).
- A refusal of every account that does not own the git directory. It refuses root in a container on a mounted checkout,
  and a volume that belongs to root and that a group may write. Git already asks for a `safe.directory` there.
- Folders of `objects/` and `refs/` moved one by one, then copied back. A line that stops between the two leaves the
  clone without them, and `refs/tessera.1` is read as refs.
- A new clone as the last answer, into which the account pushes its branches and its stashes. Each kind of thing that
  only the old clone holds needs its own command, and the list missed the Ledgers of a repository with no remote, which
  has nothing to clone from. The index, the hooks and the ignored files have no command.
- The copy of the whole clone put in its place by two moves, as for a folder. `cp` exits 1 for a file that it may not
  read and for a full disk alike, so the line could not tell a whole copy from a part of one. It also takes the right to
  write in the folder that holds the clone.
- The whole of `objects/` copied: a second copy of every pack, where a few small folders are in the way.
- A `next` that gives the `safe.directory` command, with what it grants. Once a clone of another account stands at the
  path, that line asks root to trust it. A refusal that says `run the command again` where the owner changed under a
  command gives the same line one command later.
- `/proc/self/cwd/..` in `GIT_CEILING_DIRECTORIES`, which holds no `:` and which git resolves. It works on Linux alone,
  so macOS would need the refusal too.
- Root served with a git that does not check owners, with the danger told in the guide. Nobody reads a guide before a
  program runs with root's rights, and root is no usual case.
- Root refused by git's version alone. Ubuntu 22.04's git would be refused, though it has the check.
- `safe.directory` asked of git by `GIT_TEST_ASSUME_DIFFERENT_OWNER`: it is a variable of git's own tests. Or read by
  `tessr` in git's files: it would follow the includes and the places of each file as git does, and miss one.
- Root served with no engine and no file left behind. A mint needs the clone's one writer, so this is a second way to
  run every command. Under `sudo`, the clone's configuration would still name programs that run as root.
- `sudo` served in a clone of root's. Git would have to start without `SUDO_UID`, so not in the command's environment.
  Refused everywhere, `sudo` needs neither that nor the owner of the clone, which only a git can find.
- Root refused where another account can write a folder on the path of the clone. A GitLab job in a container runs
  `umask 0000` by default. So root's clone there, which git serves with no setting, lies in folders that every account
  can write, and each such job would be refused.
- A `next` that repairs with `sudo`, by a stop of root's engine and a `chown -R`. It runs as root a program that the
  account can write. On a system that lets an account link to a file of root's, it can also give that file away.

**What breaks if this is wrong.** A git that runs in the engine's own environment, or a thing declared that an
environment changes, brings back a gate that passes because of who asked first.

## 3. Why

- Serialising side effects in one process is what makes concurrent agents in one clone safe
  without locks in every client, and what gives group commit a queue to batch.
- A thin client cannot disagree with another: the same question reaches the same code, so a
  verdict in the editor is the verdict at commit time and in CI.
- Localhost HTTP works the same on Linux, macOS and Windows, and the MCP door can speak it
  directly; a Unix domain socket has no uniform Windows story in Python's asyncio.
- Comparing only a version number let an engine started before an upgrade serve the new code's
  clients for up to the idle period, and the old refusal's own advice (`tessr engine stop`) could
  not work, since the client refused the endpoint before sending the shutdown. A digest of the
  package's bytes covers every version number it contains.

- **One deadline**: an engine that dies at start was otherwise restarted forever, each restart
  moving the deadline 2 s on, so `E-ENGINE-UNREACHABLE` never fired. Measured on 2026-10-28 on Linux:
  `TESSR_ENGINE_IDLE_SECONDS=bogus tessr status` was still waiting when killed at 30 s, after 15
  engine starts; on Windows 11 on the same day, more than 5 minutes and 99 starts. Any
  start failure became a hang, the worst failure a CI step or a hook can have.
- **The checkout's bytes**: without `.gitattributes` a Windows checkout under the installer's
  default `core.autocrlf=true` holds CR LF, so one commit had two build digests (measured on
  Windows, and on Linux with `git -c core.autocrlf=true clone`: `8c490b50b7a5…` against
  `a11d43ef12c3…` on 2026-10-28, equal once the attributes apply). A recorded artifact under `text=auto`
  would have its CR LF rewritten on `git add`, altering evidence silently, hence `-text` there.

- **The account as the boundary**: an account that can read the clone but not write it must
  not gain the engine's verbs through the key, while one that can write the clone already holds
  everything the key gives, through `.git/hooks`, unless the engine is root's
  (section 2.2). Measured on Windows 11 on 2026-10-28: the 0600
  mode reads back as 0666 and enforces nothing; `engine.json` inherits its directory's ACL, which in
  a clone under the user's profile names only SYSTEM, the Administrators and the user, but in a
  clone below `C:\` grants `BUILTIN\Users` read and Authenticated Users modify, so every account of
  the machine read the file. A protected one-ACE DACL given at creation read back as the user
  alone, and stayed so through `os.replace`. Linux at the same date: `engine.json` 0600 and
  `engine.lock` 0600 under a 022 umask, the socket on `127.0.0.1` only.
- **The socket**: Windows lets a second socket that sets `SO_REUSEADDR` bind the exact address and
  port of a listening socket that did not set `SO_EXCLUSIVEADDRUSE` (measured on the same host,
  as `http.server` ships: the bind succeeded, and it drew 0 of 200 connections while the engine
  listened, which leaves it waiting for the engine's socket to close). With the option set, that
  bind is refused `WSAEACCES`; a wildcard bind of the port still succeeds and draws no connection
  to `127.0.0.1`. Linux refuses every such bind `EADDRINUSE`, with the option or without it;
  macOS is BSD, where a second bind of the same address and port needs `SO_REUSEPORT` on both
  sockets and the engine never sets it (read, not run: no macOS host).
- **The engine proves itself** (measured 2026-11-05, Linux under WSL2, one account):
  with a killed engine's `engine.json` left behind, the lock held and a foreign listener on the dead
  port, `tessr check --tree HEAD` exited 0 on a forged answer for a tree the real engine refused with
  exit 2; in the natural race, 6 of 50 trials sent the check to the listener, and each exited 0. The
  listener read the check's body and, past an unauthenticated `100 Continue`, a mint's. A bearer
  credential could not stop it: it proves the client to the engine, never the engine to the client, and a
  client that sends it hands it to whoever listens. Another account can bind a free port of
  `127.0.0.1` above 1023 and read every listening port's owner in `/proc/net/tcp` (inferred, not
  reproduced: one account).
- **A key no one sends, not a bearer credential**: a client sends a bearer credential in clear, so a squatter that
  received a dead engine's credential from one client could prove it to every later client reading the same stale
  file. The key is sent by no one, so a squatter never holds it.
- **A proof bound to the nonce, once per connection, not a MAC over each answer**: a nonce fresh per
  connection makes a proof given on another connection worthless, and the engine proves nothing to a
  request it did not admit, so it is no oracle. Once a go-ahead or an answer's headers prove the key,
  every byte of that connection comes from the process that proved it: on `127.0.0.1` no other
  unprivileged account can write into a connection or read it, the premise the account boundary
  rests on. A MAC over the answer's bytes would hash every answer, up to hundreds of kilobytes,
  against a writer that premise excludes.
- **The go-ahead for reads, and no Nagle**: a read carries the LSP door's open buffers, unsaved text
  included, so a read's body waits for the proof as a side effect's does. Measured on 2026-11-05,
  Linux under WSL2, through the client against a real engine, 200 timed requests per row
  (load average 4.4 to 9.9): the same read, `POST /v1/list`, took 220.1 and 224.0 ms at the median
  in two steps against 177.5 and 177.8 ms in one, the 42 to 46 ms of the client's delayed
  acknowledgement that Nagle's algorithm makes the engine wait for, after a go-ahead, before its
  answer's body; every side effect pays it today (inferred for a mint: the same path). With
  `TCP_NODELAY` on the engine's connections, 178.5 and 179.5 ms against 179.6 and 178.4 ms: no
  difference within the noise. A loopback pair standing in for the client and the engine, 500 timed
  requests with a 199 KB body (the overlay of `docs/acceptance-criteria.md`): 0.91 ms at the median
  in two steps with both proofs against 0.63 ms in one step, so about 0.3 ms per read against
  AC-225's 25 ms median.
- **Not sent, rather than failed**: the squatter is met while a new engine holds the lock and has not
  yet written its file (the client polls every 50 ms), and reading the file again finds the
  new engine's within that start; failing at once would fail every client in that instant.
- **A stop's wait ends on another engine's file** (2026-11-05, found building AC-241): a client whose
  stop reached no engine of the file's waited 15 s for a lock that a new engine held, an engine that had
  written its own file meanwhile, and failed `E-ENGINE-VERSION` with `next: kill <pid>`, the pid of the
  dead engine, which the OS may since have given to an unrelated process of the user. The file is the
  evidence: an engine writes `engine.json` only once it holds the lock, so a file whose bytes differ
  from those the stop was sent to names the engine that holds the lock now, and the stop was not that
  engine's. For a stop the proof admitted the condition never fires, the proven engine holding the
  lock until it exits; a file removed is not another engine (an engine removes its own at its exit,
  before it releases the lock), so the wait for an engine that stops in order is unchanged.
  What stays: a lock held 15 s by a process that writes no `engine.json` (a process of the user's own
  account, an account that can write the clone, an engine stuck before its file) still fails
  `E-ENGINE-VERSION`, the classes this record leaves undefended (section 4).
- **The mod's own SHA-256** (2026-11-05, found building AC-241, Claude Code 2.1.318): the kit that
  runs a mod's tests (`claude plugin test`) settles the mod's asynchronous work by its mock clock,
  and `crypto.subtle.digest` completes outside it, on a pool the clock does not track (a chain of 2
  digests finished within one `settle` in 4 of 5 runs, of 4 digests in 0 of 5), while the kit makes
  `crypto.subtle.digest` read-only, so no test can replace it. The mod hashing by its runtime: 7 of
  10 runs of its kit tests failed (answers out of order, late work reaching a closed environment);
  the same mod over a synchronous SHA-256 of its own, FIPS 180-4 in TypeScript held to RFC 4231's
  vectors: 0 of 10. A test whose verdict the clock does not decide proves nothing about the mod, and
  AC-229's gate would be red at random. A SHA-256 written by hand is a risk of correctness, not of
  secrecy: the key is in the mod's memory either way, and a wrong hash fails closed, every request
  refused 403 and no link drawn, never a link drawn from an unproven peer. Its cost: four SHA-256
  digests of at most three 64-byte blocks each per request (inferred, not measured).
- **Python, measured** (2026-10-28, Linux under WSL2): on the commit hook's row the Python-bound share of
  the engine's time is 35 % on this repository and 12 % at 5 000 documents, and 1 % to 20 % on cold rows; the rest is
  git processes spawned per Entry (0.55 to 1.2 ms each, 5 010 of them on the 5 000-document staged row), history logs
  run once per cited Entry, `fsync` per record and the network. A Rust engine would cut the hook's row by 11 % to 32 %
  where batching the reads cuts it by 39 % to 90 %; what only a native binary buys, a one-shot call without an
  interpreter (about 40 ms instead of 100 for `resolve`), the MCP and LSP doors already avoid by keeping one process (19
  to 30 ms per `resolve`). Python keeps the package dependency-free and the code one implementation that every door,
  test and measurement reads.
- **Native, where Python cannot reach the time** (2026-12-22, a trial on the same processor, under load). An interpreter
  that loads only what the key's proof needs starts in 21.7 ms at the median, twice the whole command's 10 ms; the
  trial's native command took 1.8 to 3.6 ms for a `find`. Over the kept state, the search for ten words took 8.4 ms in
  Python and 0.93 ms in C.
- **The scale budget as a target**: after the four fixes the audit infers the 5 000-document staged row at
  about 2 s and the row after a commit at about 2.5 s, so a gate there would be set on an inference; the
  measurement each fix publishes is what turns a target into a gate or restates it.
- **The scale rows, measured** (2026-12-09, Linux under WSL2 on an 8-CPU AMD Ryzen 7 7800X3D, git 2.56.1, at heads
  adopted one to three commits earlier): on rust-lang/rust, W, V and P stay at or under 1 425 ms at the 95th
  percentile with or without a commit-graph; D takes 1 783 ms with one, and took 2 170 ms without, over its target,
  while a full check of a tree nothing changed read the default branch's first-parent history whole. Pull request
  114 bounded that read by the distance to the tip; measured the same day after it, on the same clone without a
  commit-graph, D takes 1 589 ms at the median and 1 673 ms at the 95th percentile, within its target. D with a
  commit-graph was not measured again. The cold full check C takes 52.7 s there, 7.9 s on ethereum/EIPs (1 474
  tracked files) and 12.4 s on ethereum/ERCs (3 120), and a missing commit-graph moves it by 1 % to 5 %. On
  rust-lang/rust, reading and parsing text is about four fifths of it and record writes 13 %; history logs take
  0.1 % and no blame runs, where the audit's figures above, before its fixes, put the cold rows' Python-bound share
  at 1 % to 20 %. The editor's hover there took 184 ms at the median, 180 ms of it the key's one listing of the
  working tree, which takes 14 ms on this repository. Pull request 115 split that listing in two, started together;
  measured the same day after it, the hover there takes 88.0 ms at the median and 93.0 ms at the 95th percentile.
- **Not `icacls`**: it runs after the file exists, so the key is readable for a moment, it is one
  process per engine start, and its output is in the machine's language (French on the host
  measured).

The reasons below stand behind the engine protocol and limits UG-20.1 states; each section names the rule, why, what
was not chosen, and what breaks if it is wrong.

### 3.1. A side effect's body waits for the engine's go-ahead

A client sends a side effect's request line and headers with `Expect: 100-continue`, and its body only once the
engine answers `100 Continue` with its proof; the engine gives that go-ahead only on a connection its stop will answer.
- **Why.** A connection that reaches an engine in its last instant, after its stop's drain or in the queue of the
  listening socket it closes, is closed unanswered or reset, and a client cannot tell that from an engine killed while
  it served. A side effect sent then failed `E-ENGINE-LOST`: the pre-commit hook's `adopt` did, twice on 2026-11-04
  (`the connection failed before any answer (ConnectionResetError)`), refusing two commits while other clients
  replaced the engine. No order of the stop removes that instant, since the kernel completes a connection the process
  has not accepted. The go-ahead makes it harmless: a body never sent is never served, whatever the timing.
- **Not chosen.** Answering such a connection `the engine is stopping`: a write after the drain is one the process can
  exit in the middle of (section 3.2), and the listening socket's queue is reset all the same. A record of each stop
  that a client reads after a loss: tying a connection to it takes a per-connection identity written to disk and read
  within a lock wait, to infer what the go-ahead makes structural, and one connection given up by its client spoils
  a record kept for the whole stop. A retry in the hook: the hook has no logic of its own (section 2, thin doors), and
  every side effect, a mint first, meets the same instant.
- **What breaks if this is wrong.** A commit refused, or a mint reported lost, whenever its request meets an engine's
  last instant, which every replacement of an engine of another build creates.

### 3.2. A stop answers what it accepted

The engine exits only once every connection it accepted before its stop has its answer written whole; from the stop
on, every answer carries `Connection: close`. A connection holds the stop, and the idle exit, only while its peer
moves: 5 s for each next byte of its request, and 5 s to write its answer.
- **Why.** An answer counted only once its request's body was read let the process exit between a refusal's headers
  and its body (`IncompleteRead(0 bytes read, 254 more expected)`, three failures under load on 2026-11-04).
- **Why 5 s.** A client writes its request whole as soon as it connects, so no pause of its own comes near it, and a
  stop held 5 s still ends within the 15 s a client replacing the engine waits for its lock.
- **What breaks if this is wrong.** Without the drain, an answer is cut off in the instant of a stop; without the
  per-byte bound, one connection that sends nothing holds every stop and the idle exit for ever.

### 3.3. Only a read is sent again after a lost answer

After a lost answer, a client sends its request again only when doing so cannot change the clone: when the
connection was refused or failed to open, when the side effect's body was never sent (section 3.1), and when the
request is a read, as the endpoint table declares it.
- **Why.** An answer cut off after its status says it was served: a `200` on a mint granted a number, and the mint sent
  again grants a second, so a number is wasted and the agent sees only the second.
- **Not chosen.** Idempotence: an effect that is the same when applied twice still answers differently the second
  time (`init --preset` answers `E-INIT-EXISTS`, `sync` no mapping, `hooks` `changed: false`), so the answer would
  misreport the first sending. A request id the engine remembers: once a stop answers what it accepted (section 3.2), a served
  request's answer is lost only when the engine dies, and the id dies with it; written into the Ledger, it would put a
  transport value into every Ledger commit (AC-237).
- **What breaks if this is wrong.** A side effect sent twice acts twice: a second number granted, beside an Entry the
  agent never saw.

### 3.4. The client's wait is bounded, and the engine names the bound

Once connected, a client waits at most the engine's **answer bound** for each operation of its socket: twice the sum
of the mint retry budget the engine was started with and 15 s, 90 s at the default budget, written to `engine.json`. A
client whose own environment names a larger budget waits by that one.
- **Why twice.** Where one environment mints, a side effect waits on the serial queue for at most the operation running
  ahead of it, the mints that arrive meanwhile being served together by the next one (UG-10.2), then for its own. Where
  several do, it can wait for more, and progress keeps its client waiting (*An operation that ends is progress too*,
  below). Each operation is counted as one Ledger write that waits out the budget, plus 15 s for what the budget does
  not count: the cycle that crosses it, the yield wait of at most one cycle, and the Entry's write, about four cycles of
  the 3.3 s one takes on GitHub (ADR-2.4).
- **Why the larger of two.** Each mint retries by the budget of its own command (section 2.2). A client that waits behind
  another's mint needs no longer bound: each lost attempt sends it an interim answer, which starts its wait again.
- **Why a bound and not a liveness signal.** An engine whose `git push` hangs and one whose push is slow send the same
  nothing, and a heartbeat sent before the outcome would commit the answer's status before it is known, so a `200`
  cut off would no longer say the request was served.
- **One exception, progress rather than liveness** (ADR-33.2.3). A request whose foreign scope
  fetch has no total bound, `tessr system fetch` and `tessr sync`, receives an interim answer, `102 Processing`, each
  time the fetch has received bytes since the last one, at most every 10 s, and each resets the client's wait. It
  commits no final status, and a hang sends none.
- **A Ledger write that retries is progress too** (decided on 2026-12-07; built on 2026-12-07; AC-520). A write
  that goes on after a lost attempt has no total bound in seconds: it is refused at its eighth lost attempt at the
  earliest, whatever each attempt took (ADR-2.2, *The bound*). Every request that write serves, and every request
  waiting behind it on the serial queue, receives `102 Processing` each time an attempt has ended lost since the
  last one, at most every 10 s, and each resets the client's wait. An attempt that ended lost is an outcome, read
  back from the remote: it commits no final status, a push that hangs ends no attempt and sends none, and a write
  that wins its first attempt sends none.
  - **What the bound then covers.** Its value and its formula stand. It no longer has to hold a whole write that
    retries, only the longest silence of an engine that is not hung: the 10 s after an interim answer, the attempt
    in flight when they end, then, for a request queued behind that write, the wait and the first attempt of its
    own. That is 10 s and three attempts, so the default 90 s leaves an attempt 26 s. The slowest measured took
    12.8 s (a hosted Windows runner, 2026-12-07).
  - **Why not a longer margin.** The 15 s stand for two cycles of the machine and the Entry's write. At 12.8 s an
    attempt, a write that retries until the budget is crossed lasts 51 s where one operation is given 45 s, and
    eight attempts after a wait last 115 s. A margin sized for that would be a constant of 85 s, measured on one
    runner and wrong on the next slower one, and every client would wait almost four minutes for an engine that
    hangs, instead of 90 s. Seconds that stand for a count of attempts are the defect this replaces.
  - **What it leaves.** An attempt that alone lasts longer than the bound leaves it reads as a hang: its client
    fails `E-ENGINE-LOST` while the engine serves it, the false alarm below. No signal tells a slow push from a
    hung one before either ends.
  - **What breaks if this is wrong.** With no interim answer, the count of ADR-2.2 moves a clean refusal, which
    wrote nothing, to `E-ENGINE-LOST` on a mint that may have been granted, on the machines the count was meant
    for. With an interim answer sent before an attempt's outcome, a hung push keeps every client waiting for ever.
- **A judgement that derives records is progress too** (decided on 2026-12-14; built on 2026-12-14; AC-587). A
  request that writes Derived-index records it did not hold receives `102 Processing` each time it has written at
  least one since the last, at most every 10 s, and each resets the client's wait. A record is an outcome: its key is
  the content it was derived from, and only the first write of a key counts. A record written again under a key the
  index holds, as a history walk's is, counts no more (amended on 2026-12-14). A cold judgement grows with the tracked
  text it reads and
  parses, and section 2 gives it no budget, so a silence bound alone would have made 90 s a ceiling on a
  repository's size. Every job of a host is a fresh clone, and a repository's first command after a clone is cold.
  - **Why it ends.** A repository at one coordinate yields a finite number of distinct records, so no engine keeps a
    client waiting without end on this signal. A deadlock, an I/O that blocks, or a loop that derives again what it
    already holds writes no new record and sends nothing, so the bound fires as before. A view that writes no record
    sends none.
  - **A request waiting behind it receives it too** (amended on 2026-12-14). A request waiting
    behind such an operation on the serial queue receives that operation's interim answers, at most every 10 s, as a
    request behind a Ledger write that retries does. Otherwise a mint queued behind a cold validation fails
    `E-ENGINE-LOST` while the operation ahead of it progresses. A read waits behind no operation: it runs on its own
    thread and derives its own records. Its one wait is for a worker of the attribution pool, which serves the
    batches waiting in turn (AC-250), so that wait lasts at most one blame task, not one operation (amended again on
    2026-12-14).
  - **What the bound then covers.** Its value and its formula stand. It bounds the longest silence of a judgement
    that is not hung: the derivation of one record, or a stretch of the judgement that derives none. It also bounds
    the wait behind it, as above.
  - **Why not a budget of files or bytes.** A budget computed before the request would turn the work into seconds
    by a constant. That constant cannot hold:
    - The cost is not linear in files: a Markdown file goes through the block parser, a Python file is read by
      lines, and a cited document costs its history again, each version that changes a cited node.
    - It is not linear in bytes: on this repository, 21.2 MB of tracked text are scanned and 27.1 MB of versions
      of cited documents are derived.
    - Measured on one machine, it is wrong on a slower runner, whose time runs 3 to 3.7 times as long. That is
      the defect the paragraph above removes from the retry budget.
  - **What it leaves.** One record whose derivation alone outlasts the bound, or a stretch of the judgement that
    derives none and outlasts it, reads as a hang. Its client fails `E-ENGINE-LOST` while the engine serves it, the
    false alarm below. A file so large that its derivation alone outlasts the bound is such a case.
  - **Reviewed when the engine's protocol is frozen.** The exception widens what the bound waits for while that
    protocol still changes, so the freeze reviews it with the rest of this section.
  - **What breaks if this is wrong.** If a hung engine could send it, a client would wait for ever: the criterion
    holds a stalled judgement that writes no record to the bound. Without it, every cold judgement longer than the
    bound fails `E-ENGINE-LOST`. On `tessr draft stop`, that error comes on a request that grants numbers, so its
    owner cannot tell whether the validation was served.
- **An operation that ends is progress too.** Mints of several environments wait for several pushes (section 2.2). A
  request on the serial queue receives `102 Processing` each time an operation ahead of it has ended since the last one,
  at most every 10 s, and each resets the client's wait. One that ends sooner is told when the 10 s are over, as a
  record is. So the bound covers one operation ahead and its own, however many wait. It ends: the queue takes first the
  environment whose request waits first, so a request that comes later adds nothing ahead of it but a mint to a push
  that was due. An operation that hangs ends nothing and sends nothing.
- **What it does not bound.** A side effect whose own operation holds several Ledger writes that each wait out the
  budget (a group of mints to several registries, a `sync` of several drafts) can outlast the bound; its client then
  fails `E-ENGINE-LOST` while the engine serves it, a false alarm the stop and the state read clear. Once a write that
  retries sends its interim answers, it does not outlast the bound by losing races: what stays unbounded is an operation
  that is long without losing an attempt.
- **What breaks if this is wrong.** Unbounded, a client waits for ever on an engine that hangs; bounded below the
  queue's worst case, a client reports lost a side effect the engine is about to serve.

### 3.5. A stale client fails, and its shutdown is not refused

A client whose package on disk has changed under it, so that its own build is no longer the package's, starts and
stops no engine and fails `E-CLIENT-STALE`.
- **Why.** A client whose package changed under it stopped every engine it started as one of another build, and
  started another, until its start deadline (`E-ENGINE-UNREACHABLE`, `after 8 engine starts`), on every request for
  the rest of its life, stopping each time an engine of the current build that served other clients. Taking the
  client's build afresh from disk instead would let old code be served by a new engine under the new build's name.
- **Why an earlier client's `shutdown` is not refused.** The engine sees only the client's build, which it cannot tell
  from the build of another install of tessr, whose alternation is correct (section 4). A refusal keyed on what it
  sends refuses another install too; one keyed on a header that only clients of this build send refuses, for good,
  every earlier client of another install the stop every build is promised, to guard a population that ends with
  the clients started before the rule, after which it guards nothing.
- **What breaks if this is wrong.** One long-lived door upgraded under it, an editor's `tessr system lsp`, stops the engine
  of every other client of the clone on each of its requests.

### 3.6. No refusal names a pid

`E-ENGINE-VERSION` and `E-ENGINE-STOP` report a lock still held after a stop by the step that finds the lock's
holder, `lsof <lock path>` on Linux and macOS and Resource Monitor's handle search on Windows, never a pid (AC-242).
On Windows, `E-ENGINE-STOP` reports an engine that released its lock and whose process still runs by the step that
finds the engine log's holder, the same search for `engine.log`, never a pid either (section 3.14).
- **Why.** The pid `engine.json` names is the lock holder's only while the engine that wrote the file lives. An engine
  that died without its exit path leaves its file, the OS may since have given its pid to an unrelated process of the
  user, and the lock may meanwhile be held by a process that writes no file; and a client in a Linux container that
  shares the host's loopback, or in another WSL2 distribution, reads a pid of another pid space. The lock's step lists
  only processes that hold the clone's lock file, in the pid space where it runs, so it finds the right process in
  each of these cases, and the one who ends the process sees it first. A `next:` is run by a person or an agent,
  often verbatim, so it must be right every time.
- **What it costs.** One reading step in a refusal that comes after a 15 s wait on a stop, or at once where a directory
  stands in place of `engine.json` (section 2), and on Windows a step only a person takes, Windows having no command
  that names a file's holder.
- **Not closed.** Between the reading and the end, the listed process can exit and the OS give its pid to another,
  the gap of every pid a person types; the step puts the reading at the moment of the act, by the one who acts.
- **Not chosen.** Naming the pid once a fresh `GET /v1/door` has proved the engine's key and an `engine.json` field
  `pid_space` matches the client's: one step fewer, for a field and a probe every later build must keep, and the gap
  from the proof to the act left open. The kernel's lock table, which only Linux has (section 5).
- **What breaks if this is wrong.** A pid named from a stale file ends whatever process the OS gave that number, an
  editor holding unsaved work or a running build, and an agent that runs the step unread shows the name to nobody.

### 3.7. The descriptor budget is at most 1 024

The engine's descriptor budget, from which N, the connections it serves at once, is derived, is the soft open-file
limit or 1 024, whichever is less, and 1 024 on Windows and under an infinite limit (AC-251). It is the engine's own
count, never a limit it sets: every git and hook it starts inherits the limit its user set.
- **Why.** The count exists to bound what an unproven peer makes the engine hold, and a limit above 1 024 states
  nothing about that. Many systems set one by default: 1 048 576, soft and hard, under WSL2 on the machine where N was
  found to be 1 048 448 (8 CPUs); container runtimes commonly do the same (inferred). A flood would then be displaced
  only past a million connections, each holding a descriptor, its socket's kernel memory and up to 8 192 bytes of
  head. AC-245 verified the flood's bounds at a budget of 1 024 (896 connections, memory within 32 MiB), and no
  larger N was ever measured: the ceiling keeps every engine inside the verified envelope, with one constant and one
  reason for Windows, an infinite limit and a large finite one.
- **Not chosen.** A ceiling on N alone, the workers still taking a large limit: it buys workers past 118 only on
  machines with more than 118 CPUs, none measured, for a second constant, and puts hundreds of git processes against
  the account's process limit, which no rule reads. No ceiling, there being no reason for one: the count bounds
  nothing at N = 1 048 448.
- **What breaks if this is wrong.** Without it, an engine under such a default holds a flood of up to N connections:
  their heads alone can reach 8 GiB at N = 1 048 448, and AC-245's 32 MiB for 896 connections allows about 37 KiB each,
  so up to about 37 GiB (inferred, the growth taken as linear, never measured past 896), the OOM killer then picking
  any process. With it, a machine with more than 118 CPUs whose user raised the limit builds cold up to c / 118 times
  slower than its limit would allow, if blame scales linearly (inferred).

### 3.8. The attribution workers are capped by the budget

The attribution pool has one worker per CPU, c, but no more than the budget leaves once N's floor of 16 is kept:
w = min(c, max(1, ⌊(budget − 64 − 16) / 8⌋)) (AC-249). The pool is the engine's, not a request's.
- **Why.** The engine's own `capacity()`, computed on 2026-11-05, shows that an engine at its platform's
  default limit started below the floor: from 23 CPUs at macOS's 256, so every Mac with M2 or M3 Ultra, and from 119 at
  Linux's 1 024 and Windows' budget. With a pool per request, k requests at once ran k × w blames and threads, so the
  budget held for one request at a time.
- **Not chosen.** Raising the soft limit toward the hard one at start: it cannot reach Windows, whose budget is the
  engine's own constant, so a cap is needed regardless; macOS's hard limit is unlimited by default while `setrlimit`
  refuses a soft limit above `kern.maxfilesperproc`, so the raise needs a ceiling of its own per platform; and every
  git and hook the engine starts would inherit a limit its user never set. Refusing to start: every door of a Mac with
  M2 or M3 Ultra at default settings would fail until its user raised `ulimit -n`.
- **What it costs.** Only where it applies, and only on work with more files to blame than workers: a cold full build
  or a long range call takes at most c / w as long if blame scales linearly, 1.45 times on a 32-CPU Mac at 256
  (inferred, not measured).
- **What breaks if this is wrong.** Uncapped, a default Mac with M2 or M3 Ultra keeps N's floor with no descriptor left
  for it, and a door's request is answered `E-ENGINE-EXHAUSTED` on a machine whose user set nothing. Capped too tight,
  a large machine's cold full build slows by c / w.

### 3.9. The pool shares its workers in a line

The batches with blames waiting stand in a line; a free worker takes the next blame of the batch with the fewest
blames running, the first in the line among those, and that batch goes to the line's end (AC-250). The order decides
only when a blame runs, never what it answers (AC-31).
- **Why.** In submission order, a commit hook's batch sent during another request's cold full build waited for that
  build's remaining blames. Measured on python/peps at `018ddd7` (589 citing files by a Citation proxy), 8
  workers, git 2.43.0, a shared machine at load 3 to 10, in a throwaway prototype of the pool with UG-19.2's git
  invocation, not the engine, 3 runs each order: the hook's batch (the range call `HEAD~10..HEAD`, 15 files, 50 to
  54 ms serially alone), sent 0.3 s after the full build began, took 10.3 to 15.8 s in submission order and 37 to
  61 ms in the line; the full build took 10.3 to 10.8 s in the line against 10.7 to 16.1 s, within the desk's noise.
  With 2 workers the hook took 65 ms, with 1 worker 909 ms (one run each).
- **Not chosen.** A priority by request class: it needs a class declared for every endpoint, while a batch's size is
  not its class (a hook on a commit staging hundreds of citing files, a door's request on a whole tree), and it starves
  the build under a steady stream of the higher class, so it needs aging besides. A reserved worker: it takes one of w
  from every full build, adds a case where w is 1, still queues a second small batch behind the first, and needs the
  same class. Full builds cut into chunks that yield: they already are, one blame per file, and a cut within a file
  multiplies the calls, one per line costing 5 times one per file (UG-19.2).
- **What breaks if this is wrong.** In submission order, the pre-commit hook waits out another request's full build,
  10 s at python/peps' size on 8 workers and up to 56 s on 1 (inferred), while a person waits on `git commit`. With a
  priority, a stream of small batches can hold a full build back for as long as it lasts. The line costs the full
  build the share it gives the others, and nothing when it runs alone.

### 3.10. The help is rendered from the table

`tessr --help`, `tessr help --all` and the help of each command that takes an action are fixed texts rendered from
the command table, no line longer than 79 characters, the same in a terminal of any width, in a pipe and on every supported Python.
- **Why.** argparse's formatter wraps to the terminal's width, lists the commands in one brace (`{status,kinds,…}`)
  twice, changed its option layout in Python 3.13 and can colour its help from Python 3.14: one help would read
  differently on each machine, and no test could pin it.

### 3.11. A missing or unknown argument is a refusal, not the help

A command line with a missing or unknown argument is refused `E-CLI-USAGE` in Tessera's error shape, its `next:`
`run tessr <command> --help` (AC-268), judged from the parser's own declarations, never from argparse's message text,
which differs between Python versions.
- **Why.** The refusal keeps one shape on standard error and one JSON object under `--json`, which an agent reads;
  help text on either stream would break both. The help is one step away, in `next:`.

### 3.12. `--json` anywhere answers in JSON

A usage refusal is printed as JSON on standard output, standard error empty, when the word `--json` is written
anywhere on the command line before a `--`, in its place or not.
- **Why.** An agent that wrote `--json` reads standard output as JSON whatever else it got wrong; a refusal in text
  there is one it cannot parse, for the one mistake it most needs told.

### 3.13. The log's time stamp is on the streams

Every line the engine writes through Python's `sys.stdout` and `sys.stderr` starts with the UTC time it was written;
the stamp is installed on those streams, not on the file descriptors beneath them, and no child process inherits
the descriptors, the engine capturing each child's output.
- **Why.** A byte written straight to a descriptor, what the interpreter or a C library writes as the process dies
  (`Fatal Python error`, a `faulthandler` dump), is then unstamped, and placed in time by the stamped lines around it.
  Stamping the descriptors (a pipe the engine reads and stamps, or a stamping parent process) adds a thread or a
  process to every engine to cover output written when it is already dying, and a pipe's reader dies with the
  process whose fatal error it would stamp.

### 3.14. A stop is reported once the engine holds nothing the next command needs

`tessr system engine stop` prints `engine stopped` once the engine has released its lock and, on Windows, once the
engine's process has also ended.
- **Why the lock.** The lock is what the next engine takes: once it is released, the next command starts an engine
  of its own, and the stop has nothing more to wait for on Linux and macOS, where a file a process holds open can
  still be deleted and its directory moved.
- **Why the process too, on Windows.** There a file a process holds open cannot be deleted, nor a directory it
  stands in moved, until the process ends, and an engine holds its log as its standard streams and the working tree
  as its working directory from the release of its lock to its exit. A stop reported at the release makes the acts
  a stop is run for fail on a file the engine still holds (`WinError 32`): deleting or moving the clone, and `tessr
  setup clear`, which then leaves `engine.log` behind.
- **The engine is one process.** A virtual environment's `python.exe` on Windows is a launcher: it runs the base
  interpreter as its child, holds the same log and working directory, and ends after it. The client starts the
  engine as the base interpreter itself, told the environment by `__PYVENV_LAUNCHER__`, as the launcher tells it.
  The process `engine.json` names is then the only one that holds the clone, and its end is the end of the wait.
- **One bound for both.** The process is waited for within the 15 s the stop waits for the lock, counted from the
  same instant: the stop's answer, its loss, or the answer bound passed with no answer. A process that still runs
  at that bound fails the stop `E-ENGINE-STOP`, exit 2, located at the engine log,
  its `found` ending `the engine released its lock and its process still runs 15 seconds later`, its `next` the
  step that finds the log's holder: `Resource Monitor (resmon), CPU, Associated Handles, searching engine.log, lists
  the processes that hold an engine log; end the one whose handle name is <log path>`. The log is what such a
  process still holds once the lock is released, so the step lists it, as the lock's step lists the holder of a
  lock still held.
- **The pid is waited on, never named.** The client opens the process `engine.json` names before it sends the
  stop, while the lock is held and the file names a key, and waits on that handle, which names its process whatever
  pid the OS gives out afterwards. Section 3.6's doubt about that pid costs a wait and no more: where no process of
  that number can be opened, the stop waits for the lock alone, as elsewhere; where the number is another process's,
  the stop waits out the bound and fails `E-ENGINE-STOP` for an engine that has ended. In neither case does a
  refusal name the pid, and in neither is a process ended.
- **Only a stop waits for the process.** A client that replaces an engine of another build waits for the lock
  alone: it needs the lock, and moves or deletes nothing the engine held.
- **The process is waited for whatever else it runs.** The stop waits for the
  process `engine.json` names, whoever asks and whatever that process is. Ten tests serve the engine on a thread of
  their own process, to hold it at a named point, and stop it with `tessr system engine stop`: their process outlives
  the engine, so on Windows each stop waits out the bound and fails (the Windows run of 2026-12-02). The contract stands and the tests
  change.
  - **The caller's pid decides nothing.** A stop that skipped the wait when `engine.json` names the caller's own pid
    would skip it nowhere: the process that runs `tessr system engine stop` is never the one that serves. In use the
    engine is a process of its own, and in these tests the command is a child of the test's process.
  - **The client holds no other fact.** Only the engine could say that its process outlives it, in a field of
    `engine.json`. No engine a client starts would set it, every later build would keep it, and it would let a process
    answer for itself that it holds nothing of the clone, which is the one thing the stop waits to see.
  - **Such a process is reported as what it is.** An engine served inside a process that keeps running is an engine
    whose process still runs: its stop fails `E-ENGINE-STOP` at the bound, the lock released. That is the refusal's own
    test, which the build lacked (AC-192).
  - **The tests' side.** A test that serves the engine on a thread of its own process ends it as the suite's teardown
    does, by the stop request and the release of the lock, and asserts the serving thread's end. None runs `tessr system
    engine stop` against it for an exit 0 (AC-189).
  - **What breaks if this is wrong.** The wait skipped on a pid, or on the engine's word: a stop reported for a process
    that still holds the log, the failure this section exists to end, in exchange for ten tests whose subject is not the
    stop. The tests left as they are: 15 s lost in each on Windows, and ten failures in every Windows run of the suite.
- **What breaks if this is wrong.** Reported at the lock's release, a stop on Windows is followed by a deletion or
  a move that fails on a file the caller cannot see is held: a script that stops the engine, then removes the
  clone, fails whenever the removal comes before the process's end. Waited for with no bound, a process that never
  ends holds the stop for ever.

### 3.15. An engine whose package changed on disk serves nothing

Before it serves a request, the engine compares its build with its package on disk, the package directory it
imported and the version its metadata states, by the build digest's own definition. When they differ, the package
was upgraded, reinstalled or edited after the engine started: the engine refuses the request `E-ENGINE-VERSION`, 409,
before the request's body is read, its `found` naming the package's build, and stops, its log's stop line naming the
client's build, its own and the package's. `shutdown` is served as before.
- **What follows.** A client of the engine's build is then stale (section 3.5): it fails `E-CLIENT-STALE` and starts
  nothing, and a language server exits, which VS Code restarts as a server of the new build. A client of the new build
  never reaches this engine: `engine.json` names another build, and it replaces the engine as before. So after an
  upgrade no request is answered by the old code, whichever door sent it, and a long-lived door says so at its next
  request.
- **Who notices: the engine, at each request.** The engine is the one process every door's request reaches, and the
  only one that knows which code serves it. A check in each door would cover only the doors that carry it. A check
  when the engine is idle would change nothing: an idle engine answers no one.
- **The definition is the digest; the cost is a stat.** The verdict is the build digest taken again from disk, which
  costs 3.75 ms at the median for the 145 files of the installed package (measured on 2026-12-08, Python 3.12, WSL2,
  page cache warm, median of 31). The engine may skip it while a witness shows no file changed: each file's path,
  size, modification and change times and file id, and the metadata file's, taken once with the digest, read
  again at each request (0.55 ms at the median, same run). A witness that differs takes the digest again; an equal
  digest keeps the engine serving and the new witness, so a file touched or rewritten with its own bytes changes
  nothing.
- **The watch stands for the witness in three reads alone** (decided, not built): `find`, `brief` and the Prompt hint,
  where ADR-15.2.2 watches the package. The witness of its 184 files would take 0.8 of their 1 ms (2026-12-22, under
  load). An event there has the digest taken again. A wheel, an editable checkout, and a wheel `uv` hard-links from its
  cache (its ext4 default) are watched alike. Every other request, `check` and every write among them, reads the
  witness, and so do these three where nothing watches the package.
- **Why a request is refused, not served with a notice.** An engine whose package changed on disk may run a mix of
  builds: a module it imports after the change is the new one's. A notice would still answer with that code.
- **What breaks if this is wrong.** A door and an engine both started before an upgrade keep answering from the old
  code with no notice, until the idle exit or a client of another build replaces the engine; the editor shows
  verdicts the installed build no longer gives. Refusing on a stat alone would stop an engine for a touched file.

## 4. Consequences

- **Every command works with no engine running**: the first call starts one.
- **Two builds of tessr used on one clone restart each other** on every alternation: correct,
  and costly only in engine starts, each logged.
- **Not authentication against the user's own processes**: the owner-only `engine.json` protects the engine
  from other users and from browsers, not from a program the same user runs.
- **Not a repair of the clone's permissions**: a clone that other accounts can write (below `C:\`
  by its default inheritance, or a group-writable `.git` on Linux) is theirs through its hooks,
  and the owner-only `engine.json` does not change that.
- **What a squatter gets**: a process that holds the port of an engine that died, by its own stop or
  without its exit path, receives a request's line and headers, that is the
  endpoint, a nonce, a proof under a key no engine holds any more, the build and a door's names, and
  neither a body nor the key; no answer it gives is taken. What it costs: the clients
  that meet it wait until a new engine writes its file, or fail `E-ENGINE-UNREACHABLE` at their
  deadline when none does. The engine's availability against another account is defended (section 2).
- **The proof is part of what every build keeps, from the first release on**: an engine of a later build is still
  stopped by a released build's proof, so a change of the proof's form
  after the first release is a change of this record, which keeps the old form admitted for `shutdown`. Before it, a
  change of the form keeps none, and this repository's engines are stopped once by hand.
- **A client of another implementation**: the Claude Code mod (`editors/claude-code`, TypeScript) is
  one. It reads `engine.json` and keeps the same proof, computing HMAC-SHA256 by RFC 2104.
  Its SHA-256 is its own, FIPS 180-4 in TypeScript, synchronous:
  the mod calls no `crypto.subtle`, so each proof is computed in the turn that builds its request,
  and every step of its kit tests is one the kit's clock settles (why: section 3, the mod's own
  SHA-256). Its kit tests settle by that clock alone, and verify the mod's proofs with an HMAC of the
  tests' own, held to RFC 4231's vectors and to Python's `hmac`. Its `fetch` sends a body with its headers and
  shows it no go-ahead, so it sends a request without a body first and sends its body, on a new
  connection, only once that answer proved the key; every answer it takes carries the proof. Its one
  residue: a body sent in the instant between those two connections, should the engine die and its
  port be bound in that instant; that answer is still not taken.
- **Non-goal:** a shared engine across clones or machines.

## 5. Alternatives rejected

- **A library each client embeds.** Concurrent clients in one clone would race on the ledgers and
  the index, and every client would carry its own copy of the logic.
- **A Unix domain socket.** No port and file-permission access control, but no uniform Windows
  story. *(Reconsidered 2026-11-05.)* A socket in `$GIT_DIR/tessera` would keep another
  account from taking the endpoint on Linux and macOS through the directory's permissions, but
  Windows still needs the named pipe below, its path is bounded (104 bytes on macOS, 108 on Linux)
  where a clone's `$GIT_DIR` is not, and an `engine.json` that names no port leaves every client of
  an earlier build unable to send the `shutdown` every build is promised. It would change RUL-7's
  transport rather than prove the engine on it, and the proof closes the same gap on every OS.
- **Defending availability by the bound alone, closing the newest connection when N are open** (2026-11-05). The
  kernel's backlog then queues every client behind the flood, a slot freeing only at a deadline, so the denial
  becomes a race the flood wins. Closing the oldest unadmitted connection lets a client, admitted
  within a millisecond, displace the flood instead.
- **Admitting by the peer's account** (2026-11-05): the uid of a loopback TCP peer is readable only through
  `/proc/net/tcp` on Linux, `GetExtendedTcpTable` on Windows and `libproc` on macOS, three platform readings for a
  check the key's proof already makes on every OS, and it would still leave the engine's own account unbounded.
- **A named pipe on Windows.** The pipe's own DACL and the client's identity would come with it,
  but it is a second transport beside the HTTP every door speaks, and the owner-only `engine.json`
  already draws the boundary at the account.
- **Checking the listener's account** (2026-11-05): the owner of the port read from `/proc/net/tcp`
  on Linux, from `GetExtendedTcpTable` through `ctypes` on Windows, from `libproc` on macOS. Three
  platform readings, two outside Python's standard library; it names an account, not the engine, so
  a stale port of the same account still answers; and under WSL2's mirrored networking a listener of
  the Windows host can hold a loopback port the Linux table does not list (inferred, not run).
- **Tying the file to the lock's holder**: no OS but Linux (`/proc/locks`) names who holds an
  `flock`, none names who holds a `msvcrt` byte lock, and a pid that holds the lock names no
  listening socket.
- **A challenge round trip, then a MAC over every answer.** The round trip duplicates
  the go-ahead that side effects already wait for, and the MAC hashes every answer's bytes against a
  writer the loopback premise excludes (why, above).
- **Removing a stale `engine.json` once an engine takes the lock, or reading it again after
  connecting**: each narrows the instant and neither closes it, since a squatter answers
  before either check runs. The first would also make a client in that instant, finding no file,
  start an engine that only loses the lock.
- **The mod hashing by its runtime's `crypto.subtle`** (2026-11-05). Kept, its kit tests need
  waits the clock does not decide: rounds that await a digest of the test's own behind the mod's
  (the build's tests gave 8, and its 7 of 10 runs failed with them, inferred from its tests as
  committed) cannot remove the failures, since how many rounds suffice is a property of the
  host's pool, not of the test. A hash the tests substitute for the runtime's would test a mod that
  is not the one shipped, and the kit forbids the substitution anyway. Its `sign` with an HMAC key is
  asynchronous in the same way.
- **A Rust rewrite of the engine** (profiled on 2026-10-28). It leaves the process spawns, blame, `fsync` and
  the network as they are, which are most of every measured gap, and an engine that embedded a git implementation
  instead of running git would re-open every attribution pinned against git's own blame (UG-19.2).
- **A native extension elsewhere** (PyO3, `cmarkgfm`, `orjson`). The available gains (4.2x on the parse, 14x on
  canonical JSON) fall on routines that are not dominant in any measured row once the four fixes land, and
  each adds a compiled dependency to every platform the package runs on.
- **The three reads in Python alone**: the engine would answer most questions in time, and no
  command could.
- **The alternatives to each reason of sections 3.1 to 3.13** are stated beside it, under *Not chosen*.
- **A stale engine found by each door, or by the engine when idle, or serving with a notice** (section 3.15): a
  door's check covers only the doors that carry it, an idle engine answers no one, and a notice still answers
  from the old code.
- **Refusing an engine of another build** (the former rule). It served stale code until the idle
  timeout and its own fix could not run.

## 6. Acceptance criteria

- AC-14 — One engine
- AC-14.a — Build handshake
- AC-14.b — Internal failure phases
- AC-16 — Install
- AC-183 — An engine that cannot start ends the wait
- AC-186 — A checkout holds its commit's bytes
- AC-188 — The commands run on Windows and write true bytes
- AC-189 — The test suite runs honestly on Windows
- AC-190 — Concurrent readers and writers on Windows
- AC-191 — Byte determinism across Linux and Windows
- AC-192 — The package runs on Windows as on Linux
- AC-193 — Only the engine's own account reads its key or takes its port
- AC-194 — Derived-index records are written without fsync
- AC-195 — Entry reads do not grow the process count
- AC-196 — One history pass per storage path and tip
- AC-263 — A commit off the first-parent chain is placed by one history walk per tip, and read in one batch
- AC-197 — The engine's record cache
- AC-233 — A check after an edit asks git once per tree and writes no object
- AC-310 — Importing the CLI, and every command that ends before an engine request, loads only the CLI's own modules
- AC-311 — The build digest is the package's bytes and version, taken without a search of the installed metadata
- AC-522 — An engine whose package changed on disk after it started serves no request and stops
- AC-234 — A client whose package changed on disk stops no engine and fails once
- AC-236 — A refused engine start retries the lock before it reports another engine
- AC-237 — A lost answer is sent again only for a read, and a silent connection holds the stop 5 s at most
- AC-238 — A client waits for an engine's answer no longer than its bound, the longer of its engine's and its own, and a stop reports only a released lock
- AC-240 — A side effect's body waits for the engine's go-ahead, and an engine's stop names its cause
- AC-241 — A client sends no body to and takes no answer from a peer that does not prove its engine's key
- AC-242 — No refusal names a pid; an engine that keeps its lock is reported by the step that finds the lock's holder
- AC-draft-6aa761-1 — A command's answer is that of its own environment, whichever command started the engine
- AC-draft-7f91a5-2 — The native command sends the environment that Python sends, and refuses sudo as Python does
- AC-244 — An engine out of descriptors, threads or processes pauses its accepts, refuses with the limit, and logs a vanished peer in one line
- AC-629 — A file Tessera writes holds its old bytes or all of its new ones, whatever step of the write fails
- AC-632 — A full disk is refused E-ENGINE-EXHAUSTED naming the file, never as a defect
- AC-605 — The native parts give the Python path's bytes, and a part that runs in Python is named
- AC-606 — find, brief and the Prompt hint take 1 ms in the engine and 10 ms for the whole command, warm
- AC-608 — A read's answer states what it cost the engine, in its Server-Timing header
- AC-245 — An unproven connection neither holds the engine's stop nor denies its doors: one head deadline, one head size, a bounded count that evicts the oldest unproven
- AC-249 — An engine's attribution workers keep N's floor: capped by the descriptor budget, one pool for every request
- AC-250 — The attribution pool shares its workers among the requests waiting: a hook-sized request is not queued behind a full build
- AC-251 — An open-file limit above 1 024 gives the engine a descriptor budget of 1 024
- AC-563 — A body field of another JSON type is refused E-CLI-USAGE at the field, naming the endpoint and the type sent, before anything runs
- AC-564 — No body a peer sends is answered E-ENGINE-INTERNAL: every declared field of every endpoint, sent with every other JSON type, is refused as a caller's mistake
- AC-565 — A field the endpoint does not declare is refused, null is an optional field left out, and an integer is neither a boolean nor a fraction
- AC-566 — Each endpoint's request line in the engine protocol's chapter agrees with its declared body fields, both ways
- AC-587 — A judgement that derives records tells its client, and one that derives none is lost at the bound
- AC-589 — The MCP door's first answer in a fresh clone of a repository of Tessera's size arrives within 4 s on 8 CPUs, and the same answer warm within 1 s, byte for byte whatever the parallelism
