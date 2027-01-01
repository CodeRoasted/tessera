# ADR-13 — Red buttons and reset

## 1. Context

Two human errors had no recovery that keeps "never twice": a bad adoption of unnumbered documents
(adoption is never recomputed, and `retire` burns a number but keeps the file tied to it, so the
document can never be adopted again), and a Ledger that lost its history (a deleted or force-pushed
ref, which hosts cannot protect, while a fresh clone may meanwhile have minted on a new Ledger). The
only remedy was a hand-made `git push`, which is exactly how numbers get granted twice.

## 2. Decision

- **The red-button contract.** A red button changes many Ledger rows at once or cannot be undone,
  and has three properties, each tested:
  - **explicit**: it runs only when a human names it; no verb, hook, policy, convergence step, door
    or configuration invokes it, and the engine refuses it to the MCP door;
  - **previewed**: `--plan` prints exactly what the apply would do, writes nothing, and ends with a
    digest of the plan;
  - **confirmed by typing the Registry's name**, at a prompt or as `--confirm <registry>` with the
    plan's `--digest` (RUL-56); the engine checks both and recomputes the plan, so the plan confirmed
    is the plan applied, or nothing is (`E-RESET-CONFIRM`, `E-RESET-MOVED`). A plan reads the commits the remote
    listed. Where a ref is forced to another history before the plan's fetch, a listed commit does not come: the plan
    is refused with the same code, never computed on the rest.
- **Two red buttons**: `tessr ledger reset`, and `tessr ledger restore --now` (ADR-34.2.3). Drafted, a restore is no
  red button: the reviewed commit that lands its line confirms it (ADR-34.2.9). Others wait for evidence.
- **Tessera deletes no Ledger** (RUL-103, RUL-158.4, RUL-159.1). No command deletes one. Once a Ledger exists, no act
  frees a number that it gave.
  - **A Registry that leaves the configuration keeps its Ledger** (ADR-1.2). Declared again under its key, it goes on
    counting, and its retired ids resolve retired again. Its numbers never restart: a team that wants to start at 1
    declares another key with another prefix, since the same key goes on counting under a new prefix. The Horizon frees
    no number that a Ledger gave (ADR-6.2).
  - **`tessr ledger purge` is no command.** Typed from habit, or from a line that an earlier build printed, it is
    refused `E-CLI-USAGE`, exit 1, before anything is read: `no command deletes a ledger: a registry that leaves the
    configuration keeps its numbers`, `next: tessr explain E-CONVERGE-REMOVED`, which says how a Registry leaves.
  - **Which declaration counts above** (RUL-103). The same key, over its kept Ledger, and any key, over an old record of
    its prefix (below). Another key over a kept Ledger that gave a number is refused, and gives none (ADR-1.2).
  - **Deleting a Ledger by hand.** Only a person can, with git: its `refs/tessera/alloc/<key>` and its
    `refs/tessera/reset/<key>/` refs, on the remote. No line that `tessr` prints gives that command, `tessr explain`
    included: this record and the User guide alone say it. A copy of a Ledger under another name is not one: the refusal
    that it causes prints its deletion, and one that stops nothing may stay (ADR-1.2). The price:
    - every number of that Ledger can be given again, to another document, and each Citation of an old one then leads
      there in silence;
    - each clone that saw it is refused `E-ALLOC-REGRESSION`, and any of them can put it back with one `y` to `tessr
      setup converge`. The clone that ran `tessr setup clear` is one of them, since it keeps its marks. To end it, each
      person takes a fresh clone;
    - **to erase a name that must not be public**, the refs are not enough. The Ledger's commits hold each title and
      each declared name. They stay in every clone, in its copies under `refs/tessera/fetched/`, in git's log of them
      and in its objects, in each fork, and on the host until it throws them away, which its owner must ask of it. The
      documents' own history holds the name too, and is rewritten apart.
    - **A Registry declared by mistake** needs none of this. Once it has given a number, its key and its prefix stay
      taken: withdraw it, and declare the right one under another key and another prefix. If it gave none, its prefix is
      free: declare it under the right key (ADR-1.2).
  - **What breaks if this is wrong.** A deleted Ledger takes with it every retirement, every successor and every name,
    and the numbers that were given and never landed. A record left in its place holds a counter alone. Each reader
    must then judge an old mark by that counter, and a record that is missing, unreadable, lower than a mark or not yet
    published.
- **`tessr ledger reset <registry>`** writes a new **epoch** of the
  Ledger: one commit whose parents are every known history (the remote head, the clone's last-seen
  head, each `--include` commit; RUL-54), pushed atomically with a create-only
  `refs/tessera/reset/<registry>/<k>` ref, both or neither, judged by an `ls-remote` read-back, never
  by the push's per-ref report: the reset ref at the reset commit, the Ledger ref at it or at a commit that descends
  from it (ADR-2.2, never twice). It then moves this clone's High-water mark to that commit, and never back from a head
  that a read told meanwhile (ADR-2.2, rule 2).
- **The rows rule** (RUL-53): across those histories, whose `map` lines the reset commit all carries, a retired number
  stays retired, and one that an earlier reset released in any of them stays released. An active number is **released**
  in two cases alone: its document does not state it, or two histories gave it to two documents. Every other is kept. A
  released document is an unregistered candidate again, adopted with `tessr adopt` under a number above the floor.
  - **Its document states the number** (AC-637) where a run of digits in its path under the storage, read as
    a number, is that number (`DEC-3.md`, `R003.md`, `10-tips-3.md`, `3/README.md`), or where its row's key is its id,
    under the Registry's prefix or any that a joined history records. No configuration is asked. The one that named the
    file may since have changed, lie behind the Horizon, or be of a schema this build does not read, and a reset that
    asked it would release numbers in use.
  - **The place read is the recorded one.** Where that one does not state the number and the commit read holds nothing
    there, it is the place where `check` follows the Entry in that commit (ADR-5.2): the path of a landed `relink` line,
    or the end of a move that git proves. A clone too shallow to tell is refused `E-RESOLVE-SHALLOW`, and nothing is
    released.
  - **A number given once is never released for two places.** It was given once where a Ledger commit that every history
    recording it holds already records it. Its place is then the one that a history changed since that commit. Where two
    changed it, it is the one of them that the commit read holds, and where it holds both or neither, that of the first
    parent that records the number.
  - **With no such commit, the two are one document** where both record one place, or where a move that git proves leads
    from one place to the other, as when a Ledger was started again from files renamed since. A `relink` line proves
    nothing there, since it names an id and not a document.
  - **A kept row holds a recorded place**, and the next `tessr sync` records a move the reset met, as it would have
    without the reset.
  - **What it keeps by chance.** A file adopted by mistake, whose name happens to hold the number it was given, such as
    `chapter-3.md` given `DEC-3`, is kept. So is a file in a folder that holds the number, since a template may number
    a folder. Beside each number that the path states and the configuration's template does not, the plan says why it
    is kept: `kept DEC-3: its path holds 3`, then the path. `tessr retire` ends it.
  - **What it tells and does not judge.** Two documents that two histories gave one number, at one path, are one place,
    and are kept as one. Where the histories gave it under titles that differ, the plan says so: `kept DEC-7: two
    histories gave it to docs/adr/DEC-7.md, as "Harbour gate" and as "Day shift"`. git stops the merge of the second,
    and a person chooses there. After the reset nothing refuses either of them, since the Ledger holds both titles for
    the number.
  - **What it cannot tell.** An unnumbered file renamed to its number and
    edited in the same commit, with no `relink` line, has moved where nothing proves it, and is released.
  - **Rejected: each name read by the declaration that numbered it**, sought back through the configuration's history.
    That search ends at the Horizon and at a schema this build does not read, so it needs a reason, a printed step and a
    rename for the numbers beyond. It can also meet a template that reads another number in the same name first.
  - **What breaks if this is wrong.** A team lands a new `file_name` and moves its files. `check` finds nothing, and
    before anyone runs `tessr sync`, a reset releases every number for good. After a new prefix, so does one in a clone
    that never fetched the ledgers, or whose Ledger is gone or on another history: its view holds no former prefix.
    Where the reset is what a regressed Ledger asks for, no sync can run first.
- **A reset reaches the Global registry as a join by its names** (ADR-34.2.4; built on 2026-11-28). A Global
  entry's row states no number (ADR-23.2.2), so the rows rule would release every active Entry of the Global registry
  and unbind every name it declares: for that Registry the join of its histories by their names replaces it, and no
  Entry is released for stating no number. A reset is no way to undo a name's retirement or its release: the join
  keeps each in the most ended state a history records. Only `tessr ledger restore` undoes either (ADR-34.2.3): it
  returns the name to the Entry it was always bound to, by one Ledger commit that records it. Drafted, the reviewed
  commit that lands its line confirms it; with `--now` it is a red button, its plan printed, then applied with the
  plan's digest and the Registry's key typed.
- **The floor** is the greatest of every counter and recorded number in the histories, the clone's
  high-water mark, every reset ref's history, the numbers the Registry's storage states at every
  branch tip the clone holds, and a human's `--floor` (which can only raise it: `--floor 0` changes nothing). It
  is never below `counter_start − 1`, the least a new Ledger's counter starts at (AC-624). A high-water mark
  pointing at a history no parent holds refuses `E-RESET-HISTORY`, unless `--unknown released` burns
  every unrecorded number up to the floor.
  - **A reset may stand below the counter of an old record** (*What an earlier build left*, below), and no number is
    given twice for it: a grant counts from the greatest of them (ADR-2.2). The plan prints its own floor, and its
    witnesses, as before.
- **A Citation of a released id is refused** `E-CITE-RELEASED` in every tree (RUL-55), naming the
  reset and the document's last locator; `resolve` and `brief` refuse `E-RESOLVE-RELEASED`.
- **Local mode**: the same verb, one `git update-ref --stdin` transaction in place of the atomic push.
- **Publishing a reset made in Local mode.** When a remote is declared, `setup converge` publishes the
  Ledger and its reset refs in one `git push --atomic` without force, judged by the read-back of the refs the push
  changes, never by git's report. A reset name the remote holds at another commit is never pushed
  over: the publish leaves it out and pushes the rest. A push that landed in part is
  `E-ALLOC-REMOTE`, exit 2, naming what landed and what did not; a push that landed nothing while a
  ref moved is `E-ALLOC-PUBLISH`; a refusal that moved nothing quotes the remote. A Ledger published
  beside a reset name of another history, held before the push or met at the read-back, is
  `E-ALLOC-REMOTE`, exit 2, and its `next` gives the reset plan that includes that history's
  commits. `setup converge` never pushes a missing reset name on its own: the `next` gives the `git push`
  that does. Reset refs are listed by epoch, as a number, and the plan's `--include` commits come
  greatest ref first.
- **A reset asks the remote which branch is its default** (AC-622), the plan and the apply each, as convergence asks
  before it writes a Ledger ref (ADR-1.2). Where the remote's `HEAD` names another branch than the clone records, or no
  branch the remote holds, it is refused `E-CONFIG-SOURCE` at `refs/remotes/<remote>/HEAD`, with convergence's message,
  and writes nothing. Where it names another branch, the `next:` is `git fetch <remote> && git remote set-head <remote>
  --auto`, after `git remote set-branches --add <remote> '*' && ` where the clone does not fetch every branch. A remote
  that does not answer is refused `E-ALLOC-REMOTE`, its `next:` the plan again. In Local mode no remote is needed.
  **What breaks if this is wrong:** a team makes `trunk` its default branch and keeps `main`. In a clone that still
  records `main`, a reset reads the `counter_start` that `main` states, and gives numbers below the one that `trunk`
  raised.
- **A reset judges by the commit at which that branch stands on the remote**, never by the clone's
  last fetch of it (AC-637). The plan brings that commit's objects and moves no ref
  of the clone. It reads there `counter_start`, the storage, the documents and their citations. The commit is in the
  plan's digest, and the push lands only while the branch stands there: any landing after the read voids the apply,
  `E-RESET-MOVED`, and it is planned again. An apply that lands moves the clone's view of that branch to the commit
  it read, as a fetch does. In Local mode the local default branch is read, and the transaction verifies it.
  **Offline there is no reset**: the plan and the apply are refused `E-ALLOC-REMOTE`, exit 2, and their `next:` is
  `check that this clone reaches the remote: git ls-remote origin; once it answers, run it again: tessr ledger reset
  <registry> --plan`.
- **The window that remains.** The apply asks once. A `HEAD` changed between that answer and the push, the user's
  `pre-push` hook included, is not seen. Nor is a landing on the branch while git pushes: git compares the commit with
  what the remote advertises as the push opens, on the client alone, then runs that hook. The floor of a reset that meets
  such a landing misses a `counter_start` that it raised, and an unnumbered file that it renames to its number is read
  under its former name. In Local mode the transaction verifies the branch, so a commit made at any moment before it is
  seen.
- **`tessr setup clear` removes Tessera from a repository, and leaves the Ledgers where they are** (RUL-159; AC-354). It
  is one run, and everything that it does can be undone, so it asks for no key and prints no digest. It changes no
  document.
  - **A person runs it, its plan shown first.** It prints its plan, then asks `Clear Tessera from this clone? [y/N]` at a
    terminal. On any other answer, or with no terminal, it writes nothing and is refused `E-CLEAR-CONFIRM`, its `next:`
    the plan, `tessr setup clear --plan`, which asks nothing. The MCP door refuses it `E-MCP-READONLY`.
  - **What it removes:**
    - in the working tree and the git index: every tracked file under `.tessera/`, staged as deleted; the block `tessr
      setup converge` writes in `.gitattributes` (`# tessera:begin` to `# tessera:end`); the block `tessr setup agents`
      writes in `AGENTS.md`, `CLAUDE.md` and `llms.txt`, when its text is the one this build writes for the working
      tree's or the default branch's configuration, a file it leaves holding white space alone, or in `llms.txt` only
      the `# <project>` heading `setup agents` wrote above its block, being deleted; every file `tessr setup agents`
      writes whole (`.claude/skills/tessera/`, `.claude/skills/tessera-map/`, the plugin's files under
      `.claude/plugins/`) whose bytes are those this build writes; each change to a tracked file staged;
    - in the clone: the hooks whose bytes are the fixed script `tessr setup hooks` writes; the lines of Tessera's in
      `remote.<name>.fetch`; the clone's copies of what the remote holds, `refs/tessera/fetched*/`; and `$GIT_DIR/tessera/`
      but the High-water marks, the engine stopped first. That directory is listed only when it holds more than the marks
      and the files any engine writes when it starts (its pid, lock and log files, the clone id and its lock, the Derived
      index's prune mark): the plan's own engine writes those, so without that rule no second run could plan `nothing to
      clear`.
  - **What it keeps, and lists:** the Ledgers and their reset refs, on the remote and in the clone; a hook or a file it
    did not write or whose bytes differ from those it writes, and a block that holds any text it does not write, kept
    whole and never in part; the documents. Of the Ledgers the plan says `kept: the ledgers of adr, plan on origin, so an
    installation later goes on counting`. It prints no command that deletes one.
  - **What it asks of the working tree.** An uncommitted edit of a file it would write is refused `E-REWRITE-DIRTY`
    (ADR-26.2.24.2). It never commits and never pushes. Its last lines are the undo, `if this clear was a mistake:`
    (ADR-26.2.24.2), then `next: git commit -m "Clear Tessera" -- <each file it changed> && git push <remote> <branch>`,
    without the push in Local mode.
  - **Until that commit lands**, every other clone works as before. After it, `git revert` of the commit puts the
    configuration back, and the Ledgers go on. In another clone, the same command removes what is the clone's.
  - **Idempotent.** A second run plans `nothing to clear`, exit 0, and touches nothing.
  - **An installation starts from the last configuration, if there was one.** Where neither the working tree nor the
    Default branch has a configuration, and that branch's first-parent history held one, `tessr init` and `tessr setup
    declare` are refused `E-INIT-EXISTS`, exit 1: `main held a configuration until <12 hex>, and its ledgers go on from
    it`, `next: put the files of .tessera back as that commit held them; its configuration is printed by: git show
    <C>:.tessera/registries.toml`, C the last commit that held it, in full. Putting them back writes in the user's files,
    so it is said in words (RUL-167.2). Put back, or written by hand, it is changed as any configuration is.
    - **Where the clone's history is cut** and shows no configuration, the refs tell. Where the remote, or this clone in
      Local mode, holds none under `refs/tessera/`, no number is there to go on from, and the two answer as in a new
      repository. Where it holds one or does not answer, they are refused `E-RESOLVE-SHALLOW`, `next: git fetch
      --unshallow`.
    - **A configuration of an older schema**, put back, is refused `E-CONFIG-SCHEMA` by each command, as in any
      repository that an upgrade reaches (ADR-1.2). The user makes the bump that this refusal names, by hand, in the
      same commit. The Ledgers have no schema of their own to bring up: each registry's key and prefix alone tie it to
      them.
    - **What breaks if this is wrong.** `plan` gave `PLN-1` to `PLN-3`, and its folder is empty now. A draft made from
      the folders misses it, lands, and every command that writes is then refused `E-CONVERGE-REMOVED`.
  - **What breaks if this is wrong.** A clear that deletes the Ledgers loses each retirement and each name, and needs a
    second run after the landing, a lease against a mint that lands meanwhile, and a way back for each of the two.
- **What an earlier build left is read for ever** (AC-130). No command writes one, but to publish those of Local mode.
  Builds up to `0.1.0.dev7` could delete a Ledger. Two kinds of record stand in its place, for ever, on the remote, in
  the clone's copy of it, or in a clone in Local mode:

  | Record | What it holds |
  |---|---|
  | a **floor**, `refs/tessera/floor/<PREFIX>`, for each prefix of a purged Ledger | `prefix`; `counter`; `purged`, a line `<registry>\t<deleted head>\t<counter>\t<commit>` for each purge |
  | the clear's witness, `refs/tessera/cleared` | `cleared`, a line `<ref>\t<deleted head>` for each ref; `counters`, a line `<PREFIX>\t<counter>\t<commit>` for each prefix; `start`, the Horizon then in force |

  - **They count, whatever the Horizon says.** Each grant counts from the greatest of the Ledger's own counter, its
    prefix's floor and the witness's line for the prefix (ADR-2.2). A move of the Horizon past a purge frees nothing
    any more. Where an earlier build restarted a Registry at 1 that way, its Entries keep their numbers, and the next
    grant is above the floor.
  - **A number at or below the floor that no row holds is refused**, `E-ADOPT-FLOOR`, to a file or a row that states it,
    since the purge forgot who had it. The witness refuses none: the documents of a cleared Registry are adopted under
    the numbers they state.
    - **Stated limit: a number that a clear forgot can go to another document.** A number given before an old clear, and
      never landed, or whose file was removed behind the Horizon, has no row and no history that Tessera reads. A
      cleared Registry counts as having no Ledger (RUL-158.4), so a move of the Horizon names what it leaves unread
      there. No mint gives such a number, but a file that states it is adopted, whoever's it is. While a clone holds the
      head that the witness lists, the way back of ADR-34.2.6 brings each row back.
  - **An old mark is dropped where a record covers it**, so a clone that slept through a purge or a clear is not
    refused. A record covers a mark of a Registry where it lists the Ledger of that Registry deleted at the mark's head or
    after it, or where, for each prefix that the mark's Ledger records, it holds the mark's counter or more: a `purged`
    line of that Registry in the prefix's floor, or the prefix's line in a witness that lists that Ledger deleted. The
    line's counter is taken, never the floor's, since the purge of another Registry can raise one prefix's floor alone.
    The mark's head says which prefixes its Ledger recorded. Where the clone no longer holds it, or where it records
    none, only a record that lists that head covers the mark.
    - **What breaks if this is wrong.** `plan` is purged at `PLN-7`, then starts again under `QRS`. Its Ledger goes back
      from `QRS-2` to `QRS-1`. The old line drops the mark at 2, and the next mint gives `QRS-2` again.
  - **Any other mark is the mark of a lost Ledger** (ADR-2.2). Where no Ledger stands, `tessr setup converge` asks a
    person, and puts back the head that the clone saw, whether or not the configuration declares the Registry. Where
    another history stands, the reset joins both.
  - **A record that cannot be read is never taken for absent.** Where `refs/tessera/floor/<PREFIX>` holds no floor of
    that prefix, or the witness does not read, each act that would write under a prefix it may speak of is refused
    `E-ALLOC-REGRESSION` at that ref, `next: restore <ref> to its last commit, by a push`. Another prefix's acts, and
    every command that writes nothing, go on without a word. A name under `floor/` that is no prefix is not read. On
    a disk that folds case, git may keep one file for `floor/pln` and `floor/PLN`: whoever pushes the first by hand can
    hide the second.
  - **A Ledger that gave numbers never takes a prefix that an old record counts**, a floor or the witness
    (`E-CONVERGE-PREFIX`, `next: choose another prefix`), since its own numbers would read as the old ones.
  - **Records of Local mode are published at the greater counter** when a remote is declared, before any Ledger starts.
    A floor that the remote lacks goes as it stands. Where the remote has one that lacks one of its `purged` lines, a
    child of the remote's goes, without force: the lines of both, the greater counter. The witness is joined so by its
    deleted heads and its prefixes. A ref that does not read, on either side, stops the run. Once the read-back shows
    them, the clone's own are deleted. Until then it counts from its own and the remote's, the greatest. It asks
    nothing, and prints `published floor DEC at 9` and `published the clear's witness`.
  - **The way back** from a purge or a clear, while a clone holds the head, is ADR-34.2.6's.
  - **Stated limit: a clone of `0.1.0.dev7` at work beside newer ones.** It does not read a floor that the Horizon has
    passed. Where no Ledger stands for that prefix, it starts one at 1, and gives the old numbers again. A Ledger that a
    newer clone started stands above the floor from its first commit (ADR-2.2), and both count from it. So take every
    clone to this build before a Registry is declared again on a purged prefix. Between a purge by such a clone and its
    undo, ADR-2.2 has its own limit.
  - **Stated limit: a count that an earlier build's clear forgot.** That clear deleted each floor that the Horizon had
    passed, and kept its counter nowhere. So after a purge, a move of the Horizon and a clear, no ref says what `PLN`
    gave, and its next Ledger starts at 1. No build can read what is gone. The question that precedes each new Ledger
    says that a new one gives its numbers again, and the owner who remembers `PLN-7` raises `counter_start` first
    (ADR-2.2).
  - **What is proved.** `models/number-endings` lets clones of an earlier build purge and clear at any moment, and
    `models/no-ledger-deleted` adds a second key and prefix, an upgrade, and a Horizon moved before it. Each says in its heading
    what it leaves out.
  - **What breaks if this is wrong.** With a floor that a later Horizon frees, the ruling is false for the
    repositories that have one. With the records turned into Ledgers once and no longer read, a clone of an earlier build
    that purges afterwards frees the numbers.
  - *Rejected: a Ledger rebuilt from a floor.* It would have a counter and no row, and a purge by an earlier build could
    still follow it, so the floor would be read all the same.

## 3. Why

- Releasing a number the document itself states is impossible without breaking never-twice: the
  document would keep stating a number nothing may grant it, unadoptable and refused at every
  commit. A number nothing in the document states can be released, because the document survives
  under a new one. The rule is forced, not chosen.
- Making every known history a parent keeps every old Ledger reachable and lets one operation both
  repair a bad adoption and reconcile divergent histories.
- The proof across clones: the reset records every number any history granted, the counter starts
  at the floor, every later grant is above it, and a clone whose history the reset did not include
  refuses `E-ALLOC-REGRESSION` and grants nothing until a reset includes it. In full, with H every
  Ledger commit reachable from the reset commit E's parents, a number **granted** in a history when
  some commit of it records a row for it, and s(K) the last-seen head of a clone K:
  1. E records every number of H: the rows rule gives each number with a row anywhere in H exactly
     one row in E, and `--unknown released` gives one to every number up to the floor without one.
  2. No verb grants a recorded number to another binding: `mint` returns `counter + 1` and E's
     counter is at least every number of H (W1); a numbered adoption claims n only when no row
     records n; an unnumbered adoption receives `counter + 1`; `relink` refuses retired and released
     rows, so a Released number never binds again; a kept row is the same binding, not a second grant.
  3. Every later grant is above the floor: a Ledger chain's counter never decreases, and every chain
     after E descends from E.
  4. Every clone builds on E or refuses: when s(K) is in H, E descends from it and K's next fetch
     accepts E; when it is not, K's next fetch refuses `E-ALLOC-REGRESSION` and K grants nothing
     until a reset with `--include s(K)`; a clone that never fetched the Ledger grants only on a head
     it fetches.
  5. A concurrent writer that moves the head first makes E's push, without force, lose, and the reset
     is refused, never rebased; two resets from one head compute one epoch, and the atomic push lets
     exactly one create the reset ref and move the Ledger.
- A refused push's words are quoted by stream, not by prefix: a list of prefixes (`remote:`,
  `error:`, `fatal:`, `!`) drops the line that names the cause when it carries none (over SSH a host
  can write `ERROR: ...` before git's `fatal:`), and quoting the whole output brings in the per-ref
  report, which on GitHub can name a ref that did not land. On git 2.43.0 under `LC_ALL=C`, `git push
  --porcelain` writes the `To` line, the per-ref lines and `Done` to standard output, and `error:`,
  `fatal:` and `remote:` lines to standard error; a silent `pre-receive` hook's refusal gives its
  reason only on its `!` line.
- The plan's fetch is `git fetch --no-auto-maintenance --no-write-fetch-head --refmap= <remote> <ref>…`, so that
  `--plan` writes nothing: a fetch otherwise ends with git's automatic maintenance, which in a clone over its threshold
  packs refs and rewrites reflogs (26 writes outside `objects/`, measured with git 2.43.0 on 2026-10-26), and without
  `--refmap=` a user who maps `refs/tessera/*` in `remote.<name>.fetch` would have the plan move a local ref. Both flags
  exist in git 2.29, below Tessera's 2.34.1 floor.
- The rows rule reads each parent head's table, while the number set and W1 range over every commit
  of H: a head already holds every row its history wrote, since every Ledger commit holds its whole
  table, and a later act on a row, a retirement or its restore (ADR-34.2.3), is a later commit of the same history;
  but a counter is per commit.
- Ties between witnesses go to the newest commit in rev-list order, then the first ref in sorted
  order, so the witness a plan names is a function of the refs alone.
- A terminal-only confirmation blocks scripted recovery and is bypassed by any program driving a
  pseudo-terminal, so it buys no safety; the digest is what makes the applied plan the reviewed one.
- Measured on GitHub: a failed atomic push's report lists the ref it did not refuse as updated, while
  the read-back shows it unmoved, in 100 of 100 losing races; hence the read-back.
- **Publishing a reset made in Local mode:**
  - *A held name is left out of the push.* Git's client checks each ref of a push against the
    remote's advertisement before it sends any command, and under `--atomic` one ref that is not a
    fast-forward fails every ref, on every host. Pushed, the name would refuse the Ledger with it,
    and every later convergence the same way, so every mint, which converges first.
  - *One fetch, then the read-back.* A second fetch before the push narrows the window in which a
    name can arrive and never closes it. A name that arrives during the push, or that only the
    remote holds, is the same evidence as a name held before it, and the read-back decides every
    case with one read.
  - *Convergence never pushes a missing reset name on its own.* Once the remote Ledger descends from
    the reset commit, the Ledger's own tree records the reset's epoch, so no number depends on the
    name; and convergence, which every mint runs first, must not stop minting on a host that refuses
    a name that protects nothing.
  - *A name of another history is a failure, not a success.* A success would make a name held by
    another history quieter than a name merely absent. The publishing clone is the first placed to
    see that the remote holds two histories of the Registry, and when no live clone holds the other,
    the only one. Its `next` names a step, since an exit-2 failure with no step teaches its reader to
    ignore the code.
  - *The publish goes ahead rather than refusing.* Refusing would leave the same remote state
    published or unpublished by whether the name arrived before the fetch or during the push. The
    Ledger is the authority and no number depends on the name; the two histories exist in the two
    clones whether or not this one publishes; so refusing would stop every mint of the Registry until
    a human resets, while the reset plan answers the open question either way.
  - *The `next` runs the reset plan.* Only the plan says whether a number was granted twice. It
    reads the other history only as far as the commits it includes, so a name only the remote holds
    is included too: a plan of the names this clone shares would miss every number that history
    granted after them. A left-out name that the remote deleted during the push still gets the plan,
    since deleting a ref does not delete the history, and this clone may be the last placed to say
    so. It also gets the `git push`, since no reset of another history stands under the name any
    more, and a push without force is refused, never forced, if one arrives there first.
  - *Reset refs are listed by epoch, as a number.* The epoch counts resets and is read as a number;
    byte order would put `/10` before `/2`.
  - *The `--include` commits come greatest ref first.* One history reset several times holds its
    earlier resets in the history of its later one, and a reset leaves out a candidate parent that
    is an ancestor of an earlier parent. Greatest first, the plan keeps one parent per history the
    remote shows; ascending, it would keep every one. The order changes no number, since the commits
    reachable from the parents are the same in any order.
  - *Each failure says what moved.* A message that says the Ledger moved when it did not sends its
    reader looking for a concurrent writer that does not exist.

## 4. Consequences

- **Released citations red the default branch** until rewritten; the plan lists them before the name
  is typed.
- **Numbered documents survive a reset**: a team expecting a reset to forget everything will find
  them kept.
- **A reset races a concurrent mint**: a mint that wins first makes the reset refuse
  `E-RESET-MOVED`; it never retries a plan confirmed against another head.
- **`--atomic` does not cover a refusal made before the ref transaction** (a hidden ref); a host
  hiding `refs/tessera/` would break both-or-neither, and the read-back reports what landed.
- **No server guards a Ledger ref's fast-forward rule**; never-twice rests on Tessera never forcing
  and on the receive side's compare-and-swap.
- **Stated limit**: a number granted in a history no parent contains, no live clone holds and no
  branch tip states is known to no one.
- **A remote keeps `refs/tessera/` after a clear.** Section 2, *Deleting a Ledger by hand*, says what taking them away
  costs.
- **A record deleted by hand** re-opens the numbers that it held, as a deleted Ledger ref does. Hosts cannot protect it,
  so it is a stated limit, as for every ref under `refs/tessera/`.
- **Non-goals**: no other red button (a single-entry release, an undo of `fix confirm`) until evidence
  shows the need; no undo of a reset. A retirement, of an Entry or of a name, and a name's release
  are undone only by `tessr ledger restore` (ADR-34.2.3): it returns the Entry or the name to the holder the Ledger
  always recorded, never to another, by one Ledger commit that records it. Drafted, the reviewed commit that lands its
  line confirms it; with `--now` it is a red button, its plan printed, then applied with the plan's digest and the
  Registry's key typed.

## 5. Alternatives rejected

- **A `--only <id>…` subset of the releasable rows.** A selection surface no evidence asks for yet.
- **Release nothing** (reset as a reconciler only). A bad unnumbered adoption would stay permanent.
- **Resolve a released id as a tombstone.** It hides that the document lives on under another id.
- **Interactive confirmation only.**
- **Reset handles only bad adoptions**, lost histories keeping the hand-made push.
- **A Ledger deleted once its Registry is withdrawn**, a counter left in its place, and a move of the Horizon that frees
  it. Every Citation of an old id kept anywhere, on an old branch, in a ticket or in another repository, would then lead
  to another document in silence. That is the one defect Tessera exists to prevent.
- **A numbering replaced whole** by a branch's own, with no undo, for a refactoring of a registry. Numbers are drafted
  ahead of the Ledger, and come back by a merge (RUL-153). Nothing is renumbered.

## 6. Acceptance criteria

- AC-103 — The rows of a reset
- AC-104 — Previewed: `--plan` writes nothing
- AC-105 — Never twice, with a concurrent writer
- AC-106 — Never twice across clones, after a lost history
- AC-107 — The witnesses
- AC-108 — Atomic refs
- AC-109 — Local mode
- AC-110 — Confirmed
- AC-111 — Explicit
- AC-130 — What an earlier build recorded of a deleted Ledger is read for ever, and no command deletes a Ledger
- AC-132 — A prefix switch never reaches a granted number
- AC-133 — A Ledger that granted no number purges with nothing to keep
- AC-354 — tessr setup clear removes what Tessera installed and keeps every Ledger, and an installation starts from the last configuration
- AC-461 — A clear records each prefix's counter in its witness, and a reinstall grants above it
- AC-462 — A clear deletes the ledgers only once the Default branch declares no Registry
- AC-620 — A clear or a purge is refused once the Default branch has moved past its plan, in Local mode up to the deletion itself, and a Ledger deleted under a declaration comes back
- AC-622 — A reset changes nothing while the remote's default branch is another than the one the clone records
- AC-624 — A reset never starts below counter_start, and its plan never lists as released a number that an earlier reset released
- AC-637 — A reset judges by the commit the remote's default branch stands at, and a landing after that read voids its apply
