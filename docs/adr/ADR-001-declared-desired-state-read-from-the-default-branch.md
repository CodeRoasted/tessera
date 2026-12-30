# ADR-1 — Declared Desired state, read from the default branch

## 1. Context

A project's registries (decision records, rulings, criteria, a glossary) need one statement of what
exists and where it lives, readable by every clone, every agent and every door, and identical for
all of them. A configuration each clone may edit and act on at once would let two clones disagree
about which registries exist, and so about which numbers they own.

## 2. Decision

- **The configuration is declared, by hand, in TOML, and it is the Desired state** (RUL-148, RUL-2).
  Tessera converges to it and never deletes anything to get there: it creates a missing storage
  directory and, on a person's word (ADR-2.2), initialises a missing Ledger, adopting the numbered files of the default
  branch's commit (ADR-5), so that Ledger is a function of the Desired state too, and
  refuses (`E-CONVERGE-REMOVED`) to drop a
  Registry that still owns an active number. Every convergence reads a committed Desired state:
  `tessr init` writes the configuration file and converges nothing (ADR-5).
- **Every side effect converges every Registry**, not only the ones its arguments name, so that no side
  effect runs on a Desired state that does not converge; a refusal about a Registry it does not name
  stops it, and says so. A Ledger that waits for a person's word (ADR-2.2) is none: it stops only what writes in it.
  Nor is what a copy of a Ledger under another name refuses (below): it stops the Registry refused, and no other.
- **Withdrawing a Registry** (RUL-103). A Registry whose Ledger holds
  no active row (every row retired, released or removed) may leave the declaration: convergence accepts
  the undeclared Ledger, `status` lists it as withdrawn, and its ref stays on the remote, so every number
  it granted stays granted. Never-twice survives a later declaration in two ways. **The same key**
  resumes the same Ledger: its counter continues and its retired ids resolve retired again. **The same
  prefix under another key** is refused by convergence and by every side effect (`E-CONVERGE-PREFIX`,
  naming the withdrawn Ledger), because a Citation carries the prefix, not the key. For that check every
  Ledger head records the prefixes it was declared under (a `prefixes` file, one line per prefix,
  carried by every later commit); convergence stamps a declared Registry's head that lacks it with one
  Ledger commit (`op` `prefix <P>`), and refuses to accept the withdrawal of a head that records none,
  whose prefix it could not guard. The guard covers **every prefix any other Ledger records**, withdrawn,
  undeclared and owning no number, or still declared (a declared Registry's former prefixes included), and every way
  of reaching it: a new Registry, an existing Registry switching its prefix, or a Registry declared again. The only
  way past an undeclared Ledger is the red button that purges it (ADR-13), which leaves a floor per prefix for a
  Ledger that granted numbers, and none for one that owns no number.
- **A copy of a Ledger under another name stops no clone** (AC-644). Whoever may push can put the head of one
  Ledger under another name of `refs/tessera/alloc/`. A Ledger head names its Registry's key in its `registry` file.
  Where that is not the ref's own key, the ref holds a **copy**, and no sentence of this section that says Ledger means
  it. A tag is read as the commit it names, and the deletion below names the tag. A ref that git cannot read, or whose
  head lacks an object in this clone, is not shown to be a copy: it is fetched or refused `E-GIT`, as ADR-29.2.5 says of
  any ref, and never read as absent.
  - *It stops these acts, each for the Registry concerned alone*, and nothing else:

    | The act | The refusal |
    |---|---|
    | one that writes in the declared Registry whose key is the ref's name | `E-ALLOC-REGRESSION` at that ref |
    | the start of a missing Ledger whose key the copy names, whatever prefix it records | `E-ALLOC-REGRESSION` at that ref |
    | the taking of a prefix that the copy records, by a Registry whose own Ledger does not record it and whose key the copy does not name | `E-CONVERGE-PREFIX` at the Registry's `prefix`, `next: choose another prefix` |

    Where two hold for one Registry, the first is given. Where several copies name the key of a missing Ledger, it is
    given at the one with the greatest counter, then the first ref in byte order. They come after a refusal of the
    High-water mark and of the Registry's own Ledger, and before a floor, a history cut short, a number that landed and
    any question (ADR-2.2). So nobody is asked, and `--new-ledger` lifts none.

    A copy whose end a floor or a clear's witness records (ADR-13.2), at its counter or above for each prefix that it
    records, stops only the Registry whose key its ref has, counts for nothing, and its way out is the deletion alone.
    That record counts only as the start in force reads it (ADR-6.2, ADR-13.2): one whose purge or clear read a commit
    at or behind that start is not read, so an old copy from before a Horizon holds up its one Registry until it is
    deleted.
  - *Every read answers as if the ref were absent*: `check`, `resolve` and `brief` judge a declared Registry whose ref
    holds a copy as one whose Ledger is missing (ADR-8.2), and no Citation is judged by a copy. So a push shuts no
    commit hook, and nothing passes that a deleted Ledger would not let pass. `check` gives none of the refusals above.
    `tessr init` alone still refuses a prefix that a copy records or its ref's key, and `tessr status` names each copy.
  - *A copy leaves no High-water mark*, and a mark on a head that names another key, as an earlier build left it, is
    read as none. Otherwise, the owner who deletes a copy would stop every clone that had fetched it. A mark whose
    commit git pruned counts as before, since nothing says what it names.
  - *It may hold numbers that its Registry's Ledger lost*, and each clone that has it in view passes over them (ADR-2.2,
    *A copy counts by its ref*).
  - *The way out* is one, in each `E-ALLOC-REGRESSION` above and in that of `tessr ledger purge <its name>`. Its `found`
    names the head and that key. Where the Ledger of that key, read on the remote in the same run, contains the copy, as
    the same commit or a descendant of it, nothing is lost with it: `delete that copy: git push
    --force-with-lease=<ref>:<head> <remote> :<ref>`. Otherwise, or where a history cut short hides it, Tessera asks:
    `if those numbers are this repository's: tessr ledger reset <key it names> --include <head> --plan; if they are not:
    <the same git push>`. Where that Ledger is missing, `--floor <a number above the last one given>` stands before
    `--plan`, since the copy may be behind what was lost, and the message adds that a clone that saw the Ledger puts it
    back: `tessr setup converge`. Where the Default branch does not declare that key, the first action is `declare <key>
    again and land it`; where no Registry could have that key, the way out is the deletion alone. In Local mode, the
    deletion is `git update-ref -d <ref> <head>`.
  - *Convergence publishes no copy.* A clone's own ref that waits to be published (ADR-2.2) and names another key is
    refused in the same way, for its Registry alone, with the deletion of Local mode, since it is the clone's.
  - *What it does not cover.* **A Ledger that names its own key** is no copy, whoever pushed it: one push of another
    repository's Ledger under the key that it names still stops commands, whether the Default branch declares that key
    now, before or never. While it holds an active row under a key not declared, every side effect is refused, as for a
    withdrawn Registry's: whether it is another repository's, only a person knows, and `tessr ledger purge` ends it.
    Under a declared key with no Ledger, it is that Registry's, as a colleague's would be, and what is refused of its
    prefix, its kind or its Horizon refuses every side effect. **A forced push of a copy over a Ledger** is the loss of
    that Ledger: a clone that saw it refuses, its `next:` the way out above, and any other judges it missing. If it was
    a withdrawn Registry's, the guard of its prefix is lost, as by a deletion. **A ref that holds no Ledger**, one that
    leads to no commit included, as a tree, a blob or a tag of either, stops nothing where the key is not declared. At a
    declared key, one push of it stops, for every Registry, each command that judges a tree: `check`, `resolve`,
    `brief`, `find`, `fix`, `adopt`, `retire`, `sync`, their plans, and the mint of a name. A mint in another Registry
    goes on. This rule is older than the copy's (item 6 of the compatibility code, below). The way out of one that leads
    to no commit is its leased deletion, as for a copy: the remote would refuse a reset on it. **A ref below a key**,
    `refs/tessera/alloc/<key>/<name>`, keeps git from creating the ref of that key: the refusal names the ref in the
    way, and its `next:` is that ref's leased deletion, or the way out above where it is a copy.
  - *Rejected*: that a copy stops every command until someone deletes it, since whoever is stopped may not be allowed to
    push; and that the history of the Default branch tells another repository's Ledger under its own key from a
    withdrawn Registry's, since a shallow clone, a rewritten history or a moved Horizon would each let through a
    Registry dropped with active entries.
  - **What breaks if this is wrong.** Too strict, one push stops a team. Too lax, a Ledger is started over numbers that
    only a copy still records, and they are given twice.
- **One prefix, one owner.** A Ledger **owns** a prefix when it granted a number under it: a commit of its
  first-parent chain first records the number, minted or adopted, while that prefix is the last line of its
  `prefixes` file (a number recorded before the Ledger records any prefix counts under the first prefix it records).
  The record read is each commit's `op` file, its `mint <n>` and `adopt <n>…` lines: the Ledger's own statement of
  what each commit granted, read in one batch with the `prefixes` files. A history a reset epoch includes as a
  further parent is not walked, so a number granted only there makes no owner: a stated limit, met only where a
  reset joined histories of a Ledger that shares a prefix with another.
  Ownership is history, so it never changes once written: a Ledger that records a prefix it does not own stays inert
  for that prefix whatever it grants later under another.
  - *A Ledger that records a prefix it does not own is inert for it*, in a state where another Ledger records it
    too: no verdict reads the prefix as its, no refusal is located at its Registry, and no message tells its user to
    purge it. A Registry may keep, or take again, a prefix its own Ledger records, unless another Ledger owns it.
  - *Two owners* is a state only a build before the guard could leave: one id of the prefix may name two
    documents. No owner wins in silence. A declared Registry that declares the prefix is refused
    `E-CONVERGE-PREFIX` at its `prefix` key, naming every owning Ledger, its `next:` to declare it under another
    prefix and then rewrite each token; the other Registries are not refused. While it still declares the prefix,
    each token is read as that Registry's, never stale: no fix rewrites a token into a Registry it may not mean,
    and the configuration's refusal is the one that says what to do. Each token of the prefix is refused
    `E-CITE-STALE` with one rewrite per declared owner, and for an owner no Registry declares, the advice to write
    it as code; a person chooses, and `tessr fix` writes none.
  - *`check` and convergence read the same facts*, the judged configuration and each Ledger's history as the clone
    holds it, so a configuration `check --tree staged` refuses is refused by convergence once it lands, at the same
    key with the same message, and the reverse, save for a copy, which convergence alone refuses (above). `check` runs
    these refusals on every Judged tree, the default branch's included, so a repository already in a refused state fails
    `check` and CI. Ownership is computed only for a prefix two Ledgers record.
  - **What breaks if this is wrong.** A rule that ranked the two Ledgers by key, by an empty head or by a missing
    stamp would refuse a Registry by the accident of its name or its age, could tell a user to purge a Ledger that
    granted ids, and in the state where both granted would pick a winner no one chose.
- **A prefix may change, a key may not.** A Registry's key names its Ledger, `refs/tessera/alloc/<key>`, which
  holds every number the Registry granted, and no command renames a Ledger: **a Registry's key is permanent**. A tree
  that removes a Registry and declares, under another key, a prefix the removed Registry's Ledger records is refused
  `E-CONVERGE-PREFIX`, its message saying that the key is permanent, before any Ledger is required. A Registry's
  prefix, title, storage and forms may change under its key, and so may the Global registry's prefix.
  - **A key keeps its kind** (AC-623). A Ledger that holds a row, in any state, numbers documents or binds
    names, and its key resumes it for that kind alone. A number released as unknown names no document and no name
    (ADR-13.2), so a Ledger whose rows are all such says no kind, as one with no row. A Ledger that binds a name is the
    Global registry's, whatever other rows it holds; any other is a Registry's. Where `[global]` takes the key of a
    Registry's Ledger, or `[registries.<key>]` that of the Global registry's, `check` and convergence refuse
    `E-CONVERGE-REMOVED`, whether or not a row is active, and write nothing. The `next:` is another key for the new
    table; while a row is active, it first restores the declaration. Where that Ledger already records the new table's
    prefix, another key alone is refused `E-CONVERGE-PREFIX`: the table takes another prefix too, or the Ledger is
    purged. A directory Registry and a File registry are one kind. A purge frees the key, and its floor keeps the
    numbers taken (ADR-13.2). **What breaks if this is wrong:** a Registry `dec` is withdrawn with every Entry retired,
    and `[global]` takes its key under the prefix `TERM`. `tessr resolve DEC-1` then gives `TERM-1` as its rewrite, a
    name nobody declared. The other way round, `tessr check` finds nothing, and the retired name `TERM-1` reads as
    `DEC-1`.
- **A former prefix reads as the Registry's and is refused as written.** A prefix a Registry's Ledger records,
  in its `prefixes` record and owns, and that the configuration judging the tree no longer declares for it, is a
  **former prefix** of that Registry: on the default branch once a prefix change has landed, and in the tree that changes
  it, which is judged by the structure it declares (ADR-8.2), since the Ledger has recorded the old prefix from its
  creation. The guard above makes each one the former prefix of exactly one Registry and the declared prefix of
  none; ownership keeps that reading true in the state a build before the guard could leave, where two ledgers
  record one prefix: it is the former prefix of the one that owns it, and of none of the others (above). Where the
  tool reads a prefix
  to number something (a file name under a `{PREFIX}` template, a row's id, a recorded `#<id>` locator), a former
  prefix reads as the declared one, so every binding survives the change. Where a person or an agent wrote an
  Address (a Citation, an Entry's own id, an argument of `resolve` or `brief`), a former prefix is refused with its
  one rewrite, the declared prefix in its place (ADR-7.2).
- **One file** (RUL-148). `.tessera/registries.toml` declares the project, its registries, the remote that holds
  the ledgers (`[allocator]`) and the Global registry (ADR-23). A Registry's table states **what** it is (key,
  prefix, title, first number, forms, lifetime), and its `storage` table **where** its entries live: `kind`
  (`"directory"` or `"file"`), `path`, and for a directory `file_name` and `exclude`. The Global registry's
  declaring files are its table's `files`. No other file in `.tessera/` is configuration, and none is read as one.
- **Git is the only storage** (RUL-148). A Registry's entries are files in the repository's tree, its Ledger is a
  ref on its remote, and a cited section's identity is proven by `git blame` (ADR-6); no other backend is
  supported, since one would have to reinvent that history.
- **Only the default branch's version is the Desired state.** Tessera reads the file from the
  commit at `refs/remotes/<remote>/<branch>` as last fetched, `<branch>` the remote's HEAD as the clone records it
  (in Local mode, `refs/heads/<branch>`, `<branch>` the `project.default_branch` the file names). A working-tree or
  feature-branch edit takes effect when it lands there; `tessr setup validate --worktree` checks a
  candidate without converging it. A purge, a clear and a reset read it as the branch stands on the remote (ADR-13.2).
  `allocator.remote`, and in Local mode `project.default_branch`, are read from the
  working tree's own `.tessera/registries.toml`.
- **A draft carries structure** (RUL-153, decision 9; the second step, not built). A structural change is
  part of drafting, so a tree is judged by the structure it declares, and one branch may hold several
  structural changes at once, in any order, beside its provisional ids and its moves. ADR-8.2 already judges a
  declaration or a prefix change by the tree's own configuration when it is the tree's only structural change;
  the second step lifts "only".
  - *Read from the Judged tree:* each Registry's declaration, a new one or a withdrawn one; its storage, a
    relocation; its prefix; its Registry form and its Document form. A tree is read in the forms it declares.
  - *Read from the default branch until they land:* the keys that loosen judging, `check_links`, a Cite-from
    policy, a shape's `enforce`, `citations.exclude` and `citations.history`, `policy.*` and the ignore list.
    Such a change lands alone, as today, so a branch never grants itself leniency.
  - *A Registry the tree declares and the default branch does not* has no Ledger until its declaration lands (ADR-2.2).
    It is judged as its initialisation, as ADR-8.2 judges a declaration today, never `E-CHECK-LEDGER`, whatever else the
    tree changes. One exception: `tessr system graph` and `tessr kb export` are refused with that code while the tree
    declares a Global registry so, since a file outlives the notice that its numbers are a count (ADR-23.2.6). `tessr sync` and `tessr draft stop` grant nothing in it: with a draft of it in the tree, they are
    refused, their `next:` the landing of the declaration. When the default branch holds no configuration at all, every
    declared Registry is such a Registry: `status`, `check` and `mint --provisional` read the working tree's
    configuration instead of refusing `E-CONFIG-SOURCE`, and every side effect, `sync` included, still refuses until it
    lands. A user can therefore get the registries right before any Ledger exists, and the first Ledgers hold only what
    the landed configuration declares.
  - *Before a change lands, the Ledger gains only grants.* No prefix is stamped, no withdrawal accepted
    and no move recorded from a branch: convergence writes those once the change is on the default branch.
  - *A prefix change* is read as it is today when it is the only change: the old prefix is a former prefix
    of the Registry (above), every token in it is `E-CITE-STALE` with its one rewrite, every binding survives
    and every file keeps its name, and a Registry's key is permanent. In a draft it may sit beside the other
    structural changes, and `sync` makes those rewrites, as `tessr fix` does.
  - *A form change*: `registry migrate` writes the Address map of the nested addresses it changes as `section` lines
    of the moves file, and writes no Ledger.
  - **What breaks if this is wrong.** Read from the default branch only, a structural refactor is several
    landings in an order Tessera imposes, and a user cannot draft a Registry before its Ledger exists. Read
    from the branch for
    every key, a branch could switch off its own judging and pass review green.
- **In remote mode, the default branch is the remote's HEAD, and the configuration names none.** The default branch
  is the branch the clone records as the remote's HEAD, `refs/remotes/<remote>/HEAD`, and nothing else; every verb
  that reads the Desired state refuses a clone that records no HEAD for the remote, or records a branch it does not
  hold (`E-CONFIG-SOURCE`, at that ref). The record is read like every other remote-tracking ref, as last fetched, so
  the read is offline. Tessera never writes that ref: `git clone` or `git remote set-head <remote> --auto` does.
  `project.default_branch` beside a non-empty `allocator.remote` is refused `E-CONFIG-SCHEMA` at
  `project.default_branch`, its `next:` `remove project.default_branch from [project]: in remote mode the default
  branch is the branch refs/remotes/<remote>/HEAD names`. Before convergence writes a Ledger ref, it reads the
  remote's own HEAD and refuses when it names another branch than the clone records, or no branch the remote holds.
  The configuration at the default branch must declare the same `allocator.remote`. In Local mode no remote names a
  default branch: `project.default_branch` is required and is its only statement, `init` writes the checked-out
  branch, and the configuration at the default branch must declare the same two values. `init` prints `default
  branch: <branch>` in both modes.
  - *Amended* (built on 2026-11-25; AC-272): **in Local mode `init` writes the branch the repository integrates on,
    when it holds one.** The draft's `project.default_branch` is the first branch the repository holds, in this
    order: the one git's `init.defaultBranch` names, `main`, `master`; else the branch checked out, and in a
    repository with no commit the branch `HEAD` names. Run on another branch, the draft's `next:` is the one for "on
    another branch, in Local mode" (ADR-26.2.3): its commit, then its landing on that branch by a merge or a
    cherry-pick. No notice is printed: the `default branch:` line and the `next:` say where the commit lands, and a
    user whose default branch is another edits the key before the commit. **What breaks if this is wrong:** run
    on a branch made to prepare the set-up, `init` wrote that branch as the default, silently; the configuration
    then landed by its own commit on a branch nobody integrates on, and every clone's hook read a draft branch as the
    default, refusing unrelated work on `main`. In remote mode the remote's `HEAD` already decides, whatever the
    branch checked out; Local mode now takes the same stance from what the repository holds.
  - *Amended* (decided and built on 2026-12-15; AC-272): **a clone that records no HEAD for the remote and holds
    a ref of it asks the remote, and records nothing.** A clone made by `git clone --branch <b> --single-branch`, by
    `--branch <b> --depth <n>`, or by `git init`, `git remote add` and a fetch with an explicit refspec, as CI
    checkouts and hosted agent sessions make it, holds branches of the remote and no record, and a fetch with such a
    refspec never adds one. Every command that reads the record (`config.recorded_head`), the doors and the commit
    hook included, then asks the remote once, with the question, bound and parsing of ADR-26.2.3 (`git ls-remote
    --symref <remote> HEAD 'refs/heads/*'`, 5 s), and reads the branch its `HEAD` names as the record:
    - **It names a branch the clone holds** (`refs/remotes/<remote>/<branch>`): that branch is the default branch,
      read as last fetched, as a record naming it would be. Nothing is written: no ref, no configuration.
    - **It names a branch the clone does not hold**, as a single-branch clone of another branch leaves it:
      `E-CONFIG-SOURCE` at `refs/remotes/<remote>/HEAD`, `the clone records no HEAD for the remote <remote>, whose
      HEAD names <branch>, a branch this clone does not hold`, its `next:` the fetch and the record of ADR-8.2's
      hook: `git remote set-branches --add <remote> '*' && git fetch <remote> && git remote set-head <remote>
      --auto` when the remote's fetch refspecs do not cover `refs/heads/*`, else `git fetch <remote> && git remote
      set-head <remote> --auto`.
    - **It names no branch the remote holds**, or **does not answer** (no network, no access): the refusal of the
      bullet above stands, at the same ref, with the same message. Where the remote does not answer, the found is
      git's words, and the `next:` is `once <remote> answers: git remote set-head <remote> --auto; offline: git
      remote set-head <remote> <branch>, <branch> the branch <remote>'s HEAD names`.

    The answer that names a branch the clone holds is kept by the process that asked, the engine for every door,
    for the commands of the environment that asked (ADR-3.2.2), while the clone's refs under `refs/remotes/<remote>/`
    stay as they were when it asked: one ask per fetch in each environment, and two of its requests over the same refs
    read one default branch. A refused answer is not kept. A record, once present, is read first, and the remote is not
    asked. Convergence's own question before a Ledger ref's write (above) compares the remote's HEAD with the kept
    answer as it compares it with a record. The commit hook's reading of a clone with no configuration, every remote's
    record, is unchanged (ADR-8.2). **What breaks if this is wrong:** refused, every such clone stopped every verb and
    every door at start, and a door a plugin starts cannot run `set-head` first, so a hosted agent session never reached
    its tools. Written by Tessera, the record would break the rule that no verb writes a ref outside `refs/tessera/`, a
    door would no longer be read-only, and `set-head --auto` itself fails where the clone does not hold the branch.
    Declared in `.tessera/registries.toml`, the default branch would be read from the file whose authority it locates, a
    branch could name itself, and the key schema 10 removed would return. **Accepted:** in such a clone a command reads
    the network once per fetch, and offline it refuses until the record exists.
  - *Amended* (on 2026-12-17; AC-590): **a read in a clone that holds no ref of
    the default branch is served from the checked-out tree.** Where every verb above refuses `E-CONFIG-SOURCE` at
    `refs/remotes/<remote>/HEAD` in remote mode, the default branch's commit cannot be located. The cases are: the
    remote names a branch the clone does not hold, the remote does not answer, the clone holds no ref of the remote,
    or the record names a pruned branch. In each of them, a read is served instead of refused: every read verb of the
    command line but the two that "What still refuses" names below, the MCP door, the hint's door and the language
    server.
    - **What it reads.** The checked-out tree, as the read's tree names it, judged by its own configuration, as RUL-77
      judges a tree whose Desired state the tool cannot read. History, identity and the states of entries are read
      along that tree's commit and its first-parent history. The Ledger view is the clone's, fetched from the
      allocator remote the working tree's configuration names, after the checks of ADR-29.2.4. The MCP door's
      admission reads `[mcp]` from that configuration too (ADR-12): the door is read-only, and the tree it would
      admit a client to is one the session already reads with the command line, which no admission guards.
    - **What it says.** Every such answer is stamped as judged against no default branch: its stamp names no
      default-branch commit, says the configuration is the judged tree's, and gives the `next:` of the refusal
      above, which fetches and records the default branch. It never names another branch as the default: the
      checked-out branch is not a guess at it.
    - **What still refuses.** `check`, from every door, the commit hook and every side effect: mint, sync, adopt,
      retire, relink, restore and the draft's validation. Each judges or writes against the Desired state, and
      judged by the branch's own configuration, a branch could switch off its own judging and pass green (above).
      `--tree default` refuses as before. *Amended* on 2026-12-17: two reads refuse too.
      - **`tessr status` naming no Registry.** Its answer is a report on the Desired state: the drafting policy, the
        debt at the default branch's commit, the notices and the waiting moves. Read from the branch, each would pass
        for the default branch's. Its refusal's `next:` fetches and records the default branch, which is what an
        agent about to act needs, since every side effect refuses here anyway. The tree's Registries and counters stay
        readable: `kinds`, `list`, and `status` naming a Registry. **What breaks if this is wrong:** a session that
        runs `status` first stops there, told the one fetch that serves everything after it, and loses no read.
      - **`tessr system graph`, and with it `tessr kb export`.** The graph carries `check`'s verdict, and an export
        publishes a view. Judged by the branch's own configuration, a branch could publish a view that loosens its
        own rules. The Publish template already checks out the whole history (ADR-30.2.7), so the full clone an
        export needs costs nothing new. **What breaks if this is wrong:** an export from a single-branch clone is
        refused, as one from a shallow clone already is.
    - **The ledger fetch runs.** The session's fetch (ADR-22.2.5), the door's first admission and `tessr system
      fetch` need the remote alone. They fetch the ledgers as before, and never a branch or the default branch.
    - **Why.** A hosted agent session on any branch but the default gets a single-branch checkout with no record:
      measured on 2026-12-17 with `tessr 0.1.0.dev1`, the door refused `initialize` with `E-CONFIG-SOURCE` and the
      session had no tools. That is every pull request's session and every agent's branch. A read's answer is a
      function of the tree it reads, its configuration and the Ledger view. With the stamp saying which
      configuration judged it, it is as true there as anywhere.
    - **Not chosen.** Naming the default branch from the remote and fetching only its ref: it widens ADR-22.2.5's
      fetch, bounded to the ledgers, to a branch the user did not fetch. It writes a ref outside `refs/tessera/`, or
      keeps a second record of the default branch beside git's. It puts a fetch of history on the first answer's
      path, and it still refuses offline. Refusing, with the plugin or the project's server configuration running
      the `next:` fetch first: that is a set-up script inside a client's configuration, writing refs at every start,
      and it too fails offline.
    - **What breaks if this is wrong.** One commit can answer differently in two clones. A branch that changes its
      configuration is read under that change where `main` is not held, and under `main`'s where it is. The stamp
      says which, and a reader comparing answers must compare stamps. An entry landed on `main` after the branch
      forked reads `pending` here, true of this tree but not of `main`. If `check` were served the same way, a CI
      job or a hook in a single-branch clone would pass a branch that loosens its own judging; so it refuses.
- **Strict, and fatal.** The configuration is validated against a published JSON Schema; any
  defect is a hard failure naming the file, the key, what was expected and what was found. There
  are no warnings in any verdict: `setup validate`, `check`, the hook, CI and every refusal are binary, and a
  defect is refused or it is not a defect. A draft on a branch other than the default is no defect there,
  only work that has not landed (RUL-153): `check --tree staged` counts it in the draft notice, and the same
  draft is refused wherever it would land.
- **One schema number names one shape.** `schema` states it, and a tool judges with exactly one schema, refusing every
  other with no compatibility path. In history and at a foreign tip alone, it also reads a released one (ADR-6.2,
  ADR-33.2.3). A schema no release has carried absorbs a key added to it: every reader refuses an unknown key, so an
  older tool of that schema refuses the new key and never misreads it. A key moved or removed, or a configuration file
  added or removed, bumps the schema whether or not a release has carried it: the tool that reads the new shape cannot
  read the old one, and only a new number lets it tell a bump in flight from a broken configuration and judge the commit
  that makes it (ADR-8.2). **Schema 9** is the merge of `storage.toml` into `registries.toml`; no release carried
  schema 8. **Schema 10** is schema 9 less `project.lexicon`, and less `project.default_branch` in remote mode (item 8
  below).
  **Schema 11** is schema 10 with the label syntax's identity fields and the Document form's `unlabelled` key (ADR-4.2).
  **Schema 12** is schema 11 with `[horizon] start` (ADR-6.2), **schema 13** is schema 12 with `project.scope` and
  `[scopes]`, and **schema 14** is schema 13 with `citations.record` renamed `citations.history` and `citations.debt`
  added (ADR-7.2).
  Schema 14 also absorbs `registries.<key>.storage.candidates` (ADR-5.2), and `registries.<key>.cite_policy`
  with `global.cite_policy` (ADR-7.2), each optional with its default, since no release had carried schema 14 then
  (RUL-182). Schema 14 took the Entry shape's `max_bytes`, `section_max_bytes` and `max_sections`
  (ADR-21.2), after 0.1.0.dev6, which reads schema 14 and refuses each as an unknown key.
  **Schema 15** is schema 14 with the ratchet: under `enforce = "new"`, each cap but `section_max_bytes`
  judges an old Entry against the larger of the cap and its size in the baseline's tree, where schema 14 does not
  judge it (ADR-21.2). It also changes which entries are old. It changes no key. It is a
  bump so that a build of 14, 0.1.0.dev6 included, which judges such an Entry as grandfathered whole, refuses a
  configuration of 15 at its `schema` key and never misreads it. `"new"` keeps its spelling, so the guide's text on it
  changes once, after the bump lands, as Tessera's own bump carries no document (RUL-213). Schema 15 also absorbs a new
  meaning of `section_max_bytes`: what it counts, and how it judges an old text (ADR-21.2, RUL-215).
  It takes the value `"numbered"` of `storage.candidates` (ADR-5.2, AC-draft-38e81b-1; decided, not built), after
  0.1.0.dev7, which reads schema 15 and refuses that value.
  - **A new meaning of a value already accepted bumps a schema a release has carried** (RUL-204, as
    RUL-205 amends it). A released build of the same number would read the file without a refusal and
    judge its documents another way, so no unknown key protects it, and only a new number makes it refuse the file
    once, at `schema`. A schema no release has carried absorbs a new meaning as it absorbs a key: its only readers
    are builds of Tessera's source repository, and the meaning lands only when no configuration those builds are known
    to judge holds the value under its earlier meaning. A key moved or removed still bumps the schema before any
    release, since the tool that reads the new shape cannot read the old one, where a new meaning leaves the old file
    readable. **Schema 14 also absorbs the heading rules marked `required` read as one set, and a heading rule outside
    the set beside it refused** (ADR-4.2).
- **Two changes of shape never share a bump.** Each lands with its own build, alone, numbered in the order the
  builds land, so that no build waits for another to carry its key, and the commit that makes a bump holds one
  shape's change. A contract that names a schema's number names that order, and is amended when the order changes.
- **A file of another schema gets one error, at its `schema` key.** When `schema` holds a value other than the one
  this tool reads, validation reports that key alone, and reads no
  other key of the file against its own shape. Its `next:` sets the schema this tool reads when the file's is older, and
  asks for a newer `tessr` when the file's is newer (ADR-8.2; AC-615, decided, not built). **Why**: every
  other finding would judge the file against a shape it does not declare,
  so one cause would read as many defects, one more per Registry, against the rule that one planted defect yields
  one error (AC-1); and a writer or an agent fixing them one by one would add schema-9 keys to a file that still
  says 8. **The cost**: a migration made by hand meets its own slips, a key left behind or misplaced, only on the
  run after `schema` is set to 9, each then one error at its key.
- **The migration from schema 8** is one commit, the bump, that changes nothing else: `schema = 9`; each
  `storage.<key>` entry becomes `registries.<key>.storage`, with the same keys and values; `[allocator]` and the
  `files` of `storage.toml`'s `[global]` move into `registries.toml` as written; `storage.toml` is deleted. It is
  made by hand, and judged by its own configuration (ADR-8.2).
- **A state that the graph can compute is never written in prose** (RUL-198). Whether a criterion is built is computed
  from the tests that cite it. One word is written, `postponed`, because it states an intention that the graph cannot
  know. A test of this repository's own suite judges every criterion:

  | Written | In the graph | Verdict |
  |---|---|---|
  | nothing | a test cites it | built |
  | `postponed` | no test cites it | postponed, on purpose |
  | nothing | no test cites it | forgotten: refused |
  | `postponed` | a test cites it | a false mark: refused |

  - **What cites it** is the line `# refs:` under the header of a test, or of its class. The line holds the criterion's
    id, or the Address of one of its clauses, which counts for the whole criterion. An id elsewhere in a test file is a
    Citation that `tessr check` judges, and it makes no criterion built.
  - **How it is written:** `**Status:** postponed`, a paragraph of its own under the criterion's title. It is a field
    that the shape of the criteria declares (ADR-21.2), an `enum` of that one value, so `tessr check` refuses any other,
    and `tessr find acceptance --where 'Status = postponed' --kind entry` lists the criteria that wait. A field is no
    list item, so no clause's Address changes when it is written or removed.
  - **The criterion is the unit.** A clause holds no mark. A clause, or the half of one, whose build has not come moves
    to a postponed criterion, a new one or one that already waits for the same build. The other choice was a mark on a
    clause. A clause whose mark is removed too early would then pass as built, since other tests cite its criterion.
    To refuse it, a test would have to cite each of about 3,000 clauses.
  - **A decision record, a ruling and a guide hold no mark.** What a decision record's part decides is as built as the
    criteria it cites. A part whose build has not come cites the postponed criterion that states it, and `tessr brief`
    and the hover card show `postponed` beside that criterion (AC-609, ADR-10.2). A guide says nothing of it
    (ADR-24.2.2).
  - **What still shows nothing** is a file read without Tessera, as on the host's pages, and a part that describes an
    unbuilt behaviour and cites no criterion. No check refuses the second. On 2026-12-23, 141 of the 231 parts of the
    Decision sections cite no criterion, so a rule that each part cites one, or says that it needs none, would add 141
    lines and still not find a part that cites the wrong one. The shape of the decision records requires the list of
    criteria of each record (ADR-21.2). A reviewer asks which criterion states a new part.
  - **What no test judges** is whether the tests that cite a criterion prove all of it, or run at all on a given
    platform. A reviewer does. **What breaks if this is wrong:** a criterion with one clause that no test proves reads
    as built.
  - **It is no rule of the product.** A `check` rule that reads tests would be a feature with one user.
  - **The migration ends when AC-509 and AC-510 are built, and until then the mark `Decided, not built` that opens a
    criterion's first paragraph means `postponed`, and a test named `test_ac<n>_…` cites that criterion.** The suite
    reads both. A mark inside a clause marks that clause alone and stays until the clause moves to a criterion of its
    own, so its criterion still needs its test. A writer writes the mark until the configuration declares the field, and
    the field from then on. The migration also rewords each sentence that says `not built` or `not yet built` of what a
    running engine does, since AC-510 refuses the words wherever they stand. The marks of decision records, rulings and
    guides leave only once AC-609 is built, so that a reader never loses the state.
- **Nothing is kept for compatibility with what no release has carried** (decided on 2026-11-12). The first release
  is 0.1.0.dev1: a development version on the package index is a release, since anyone can install it. Each one, up to
  0.1.0.dev6, carries schema 14. A history, file, Ledger or engine that only an earlier build wrote exists nowhere
  outside this repository: no compatibility code, no legacy reader and no transition path is kept for one. This
  repository's own history is settled by a one-time pass when such code leaves. What a release has carried is kept as
  the decision on each part says, its schema by a reader (ADR-6.2).
  The code already built for pre-release states leaves, each item with its pass:
  1. **The fallback for an unproven form step**, `citations/identity.py` (`_read_before`, `_first_form_step`, and
     the `unproven` loop of `_verdict`). A form step the follower cannot prove breaks there like any step:
     `E-CITE-IDENTITY` unless a confirmation or a section move covers it (ADR-8.2). **Pass:** none. Counted on
     the default branch on 2026-11-12: since the first commit of schema 9 (2026-11-07), which is the readable boundary
     (ADR-6.2), one first-parent commit changes a Document form or a Row form, the Lexicon's conversion (2026-11-08),
     whose table rows hold no section Address; every earlier step lies before the boundary, where `E-CITE-HISTORY`
     answers, and since the identity baseline declared at the default branch's tip (ADR-6.2), no step before it is
     read at all.
     **If the count is wrong:** a Citation across a step it missed is `E-CITE-IDENTITY`, a loud finding, never a
     false pass.
  2. **The Ledger's `confirms` record**, read by the follower (`citations/identity.py`, `head.confirms`), parsed and
     written by `registries/ledger.py` (`confirms`, `parse_confirms`, `confirms_text`) and carried through a reset
     (`recovery/reset.py`). Confirmations live in the moves file (built on 2026-11-11); this item lands
     after it. **Pass:** this repository's Ledgers hold two records, `ADR-22.2.1` (`Decided, not built: a title run
     holds the title's least-used word` to `A title run holds the title's least-used word`) and `UG-4.2`
     (`` `--short`: the knowledge cache's composition `` to `` `--short`: the coverage as counts ``): with the build
     that drops the reading, `tessr fix confirm ADR-22.2.1 UG-4.2` appends their `confirm` lines, bodies included, and
     they land with that build. A head's `confirms` file is carried by no later Ledger commit and read by none.
     **If the pass is skipped:** the citations those records covered are `E-CITE-IDENTITY` again, loud.
  3. **The token**, `engine/engine.py` (the token drawn at start, written to `engine.json`, admitted for `shutdown`)
     and `doors/client.py` (the token's `shutdown` to an `engine.json` that names no key). A peer that does not
     prove the key is no engine of this clone, whatever `engine.json` holds (ADR-3.2). **Pass:** every engine of an
     earlier build serving a clone of this repository is stopped once, by its own build's `tessr engine stop` or by
     its idle exit. **If it is wrong:** a client meeting such an engine fails `E-ENGINE-UNREACHABLE` at its start
     deadline until the engine idles out, 10 minutes at most.
  4. **The 90 s answer bound for an `engine.json` that names none**, `doors/client.py` (`DEFAULT_ANSWER_SECONDS`,
     `_answer_seconds`). An `engine.json` without `answer_seconds` is no engine of this build's: the client treats it
     as one that does not prove the key (item 3). **Pass:** item 3's.
  5. **The transition from schema 8**, `config/config.py` (`STORAGE_FILE`, `STORAGE_SCHEMA`, `MERGE_MOVES`, the
     refusal of a `.tessera/storage.toml`, a `schema = 8`'s `next:` naming the moves), the bump's comparisons that
     set `storage` tables and the Global registry's `files` aside (`citations/check.py`), and the history reader of
     `storage.toml` at past commits, and `.tessera/storage.toml` among the configuration files the identity
     baseline's advance and a bump's read point cross (ADR-6.2, UGD-7.1). A configuration of another schema gets
     the one error every other schema gets,
     with no moves named, and a stray `storage.toml` is read by nothing. **Pass:** none: this repository is at
     schema 9 and holds no `storage.toml`; `AC-264` is retired with the build, by the Ledger act that ends a
     criterion. **If it is wrong:** a stray `storage.toml` is silently unread, which no clone of this repository holds.
  6. **The `record-granted` convergence action**, `registries/converge.py`, which stamps grant days on a Ledger head
     written before them. A head with rows and no `granted` file is no Ledger: it is refused as a declared ref that
     holds no Ledger is in a clone that never saw that Registry's Ledger, in every clone (`E-ALLOC-REGRESSION`,
     UG-17.5), its scope that Registry, never the verb: `check`, `setup converge` and its `--plan` refuse that Registry at its
     ref, and a command of that Registry refuses once its own preconditions pass, while a mint in another Registry but
     the Global one, and convergence of the others, go on. A command that judges a tree is refused, whatever Registry it
     names. It is no regression: the head is the one the clone saw, its prefixes and rows readable, so no guard of
     another Registry loses a fact through it. **Pass:** none: each of this repository's nine Ledger heads holds
     `granted`.
  7. *withdrawn:* a relinked Entry's earlier file, `registries/entries.py` (`earlier_files`), is no compatibility
     code. This build reaches the same state: a `relink` line `sync` records in the Ledger, then the default branch
     rewound past it by a force push, leaves the Entry pending at the recorded path while the tree holds its earlier
     file; without the code, the commit hook would adopt that file under a second number. It stays (ADR-5.2).
  8. **The Lexicon model and its conversion to the Global registry.** A project declares names one way: the Global
     registry (ADR-23), whose names cite their Entry wherever prose writes them. `project.lexicon`, which made a File
     registry of table rows a term lookup for `brief` that cites nothing, leaves the schema, and with it every reader
     of a Lexicon and the conversion that turned one into the Global registry, with its way back:
     - the key and its rule S7 (`config/config.py`, `config/schema/`), `DesiredState.lexicon` and
       `DesiredState.converts`;
     - `brief`'s step that resolves a term to a Lexicon row, the `term` resolution and `earlier entries of this term`,
       the coverage's undeclared mentions of a term (`coverage.term`, `coverage.mentions`, and `coverage.mentions`
       among the lists the MCP door's `brief` reads), and a Lexicon row's keys among the suggestions and the Prompt
       hint's name class (`citations/brief.py`, `suggestions.py`, `hints.py`);
     - the conversion and its revert as configuration changes, `Conversion` and `Reversion`, `E-CHECK-CONVERT`, and
       their full check under `--changed` (`citations/check.py`);
     - the rows act and the Registry binding of a conversion (`Service._converting`, `adopt_converted`,
       `_converted_bindings`), migration pair 4 (`_migrate_lexicon`, `migrations/migrate.py`), and a File registry's
       row whose locator is `.tessera/registries.toml#<key>` read as pending (`registries/entries.py`);
     - the local Lexicon row among `E-NAME-DUPLICATE`'s collisions and among `tree_refusal`'s alternatives
       (`registries/names.py`).

     A text-keyed File registry stays: it is a File registry, its rows addressed by number. `E-BRIEF-TERM` is the
     refusal of an argument that is neither an Address nor a name. With no Global registry declared, its `next:` is
     `brief an address, or declare a [global] table in .tessera/registries.toml`. Rule S7's number is not given to
     another rule. With the build, `AC-260` is retired, the sub-criteria `AC-80.a` and `AC-81.a` leave AC-80 and AC-81, `AC-158` is retired
     for AC-293, and every other criterion that names a Lexicon is rewritten to a Global registry or a text-keyed File
     registry: AC-62, AC-78, AC-80 to AC-83, AC-88, AC-95 to AC-97, AC-125, AC-197, AC-199, AC-201, AC-220, AC-261
     and AC-281.

     **The schema, and the default branch it no longer names** (decided on 2026-11-14). A key removed
     bumps the schema (above): the configuration this build reads is **schema 10**, schema 9 less `project.lexicon`,
     and less `project.default_branch` in remote mode, in the same bump:
     - **In remote mode the configuration names no default branch** (the bullet above). The check that compared
       the two, and its `E-CONFIG-SOURCE` at `project.default_branch`, leave: there is nothing left to disagree. A
       clone that records no HEAD for the remote is refused at `refs/remotes/<remote>/HEAD`.
     - **In Local mode it stays, and is required**: no remote names a default branch, so `project.default_branch` is
       its only statement.
     - `tessr init` writes `project.default_branch` in Local mode only, and prints `default branch: <branch>` in both.
       A repository published to a remote later removes the key in the commit that sets `allocator.remote` (UG-17.4).
     - **Why:** in remote mode the key could only repeat the record, and every verb refused when the two differed,
       so a rename of the remote's default branch took a configuration commit judged by the configuration it
       replaced. Read from the record alone, the rename needs none.

     A schema-9 file is another schema, refused at its `schema` key alone, as every other schema is.

     **Pass:** this repository declares its names under `[global]`, key `lexicon`, prefix `TERM`, and no
     `project.lexicon`; it is in remote mode and declares `project.default_branch = "main"`. Its pass is two commits,
     each landed alone:
     1. `[identity] baseline` set to the default branch's tip and `vouched` removed, verified by the gate as every
        declaration after the first is (ADR-6.2). The effective identity baseline advances only across commits that change no judged path (ADR-6.2), and this repository's documents
        change in nearly every commit, so the baseline it declares today does not reach a bump, which `check` would
        refuse `E-CHECK-BUMP` with this step as its `next:`.
     2. The bump: `schema = 10` and `default_branch` removed from `[project]`, nothing else, judged by its own
        configuration (ADR-8.2). It changes only `.tessera/registries.toml` and leaves the node keys equal, so the
        identity baseline is carried to its tree and every Citation it covers is read there (ADR-6.2).

     **What reads the history at the bump.** After it, every commit before the bump holds a configuration of
     another schema, which no reader of this build reads:
     - *The identity judge* (the readable boundary, the declarations at a Citation's introduction) reads none of it
       for a line the identity baseline covers; step 1 makes it cover every line the tip holds. Without step 1, every
       Citation whose line predates the bump would be `E-CITE-HISTORY`: 1 300 on this repository on 2026-11-14, in a
       simulation that read every commit but the tip as unreadable and carried no baseline.
     - *Every other reader of a past configuration*, which reads one through `registries_at`: the earlier
       declarations of a relocated or re-formed Registry (`registries/entries.py`), the Registry set at `--changed`'s
       base, the grandfathered entries at a shape's baseline, and `setup detect`'s form `next:`. Each already reads a
       configuration of another schema as declaring nothing, or falls back to the declaration that judges the tree. In the same
       simulation, with those readers reading every commit but the tip as unreadable (240 configuration reads),
       `check --tree default` and `status` gave byte-identical answers. The shape baseline's own search reads each
       version as plain TOML, whatever its schema, so `enforce = "new"` keeps its baseline.

     So no reader of a schema-9 configuration is kept. The pass is verified when `check --tree default` and `status`
     answer the same before the bump and after it, as the simulation predicts. The Meaning of Lexicon is rewritten to the
     one sense the house wording rule gives the name: this repository's declaring file, `docs/lexicon.md`
     (ADR-23.2.5.1).

     **If it is wrong:** a project holding a Lexicon would have no way to the Global registry but by hand. No release
     has carried a Lexicon, so no such project exists outside this repository, whose own conversion has landed.

  Kept, as no compatibility with a pre-release state: the MCP door's legacy era (UGD-6), which follows the MCP
  protocol's own versions that external clients speak; the reading of a schema bump in flight (ADR-8.2), which every
  future bump uses; a former prefix, which is a feature of a prefix change. The documents each item governs (its
  ADR and guide sections, its criteria) are rewritten with its build.
- **One advisory class, outside every verdict** (RUL-113, RUL-115, RUL-128): the
  **notices** of `tessr status`, four kinds. The **age notice**: a Temporary registry may declare `max_age` (days);
  `status` then lists each of its entries present in the default branch's commit it reads whose Ledger
  grant date is more than `max_age` days before that commit's committer date (ADR-16). The **links
  notice**: for each Registry declaring `check_links = false`, `status` names it with the count of its
  links C5 would refuse in that commit (ADR-8). The **shape notice**: for each Registry whose Entry
  shape is enforced on new entries only, `status` names it with the count of grandfathered entries and
  citations the shape would refuse in that commit (ADR-21). The **view notice**: for each Registry with
  a Ledger in the clone's view, when that commit states a number above the view's counter, `status`
  names the Registry, the greatest such number and the fetch that refreshes the view. A notice carries no error code, changes no exit code, is
  printed by no other verb, and no gate reads it; it is a function of that commit and the Ledger heads,
  never of the wall clock or the working tree. **The branch notices** are the only notices of another verb:
  `check --tree staged` and the commit hook print them on a branch other than the default branch. The draft
  notice counts the drafts the staged tree holds (ADR-2.2); the move notice names each Entry the branch follows to
  a file that is not the same Entry as on the default branch and that no `relink` line covers, which a merge
  commit or a squash would leave unbound (ADR-5.2). Each is a function of that tree, the branch `HEAD` names,
  the default branch's commit and the Ledger heads.
- **`tessr status`'s text is a table for a person.** Each Registry's row gives its title beside its key, since a
  key such as `acceptance` is a word of the configuration and the title says what the Registry holds. Its columns
  are padded with spaces, never separated by tabs, since a tab's width is the terminal's. Padding makes a row
  depend on the others, which `check`'s stamp avoids for its Ledger lines (ADR-8.5); `status`'s text is read by a
  person, and a script reads `--json`.
- **Deterministic.** The same declaration and the same files give byte-identical results on any
  machine and at any absolute path.
- **Local.** Nothing leaves the machine but git traffic, to the team's own remote and, to fetch alone, to the
  repository of each declared Scope (ADR-33): no telemetry, no licence call, no vendor service.

## 3. Why

- The remote's HEAD is the one statement of the default branch that every clone shares: `git clone` checks it
  out, and a hosting service calls it the default branch. A name one clone writes, unchecked, can name a feature
  branch: convergence then pushes ledgers for an unreviewed declaration, burns numbers on the shared Ledger,
  adopts from an unreviewed tree, and leaves every clone pointing at a branch deleted after its merge. The
  check closes that for an `init` run off the default branch and for a hand edit alike.
- The record is checked offline, so `check`, the commit hook and the doors stay offline and deterministic: their
  result is a function of the clone's refs. The live read is paid only where a stale record would do lasting
  harm, a Ledger ref's write by convergence; a `mint` in a converged clone pays nothing.
- The key at the default branch is not compared because the commit hook judges with the configuration a commit
  replaces: after the remote's default branch is renamed, that comparison would refuse the very commit that
  sets the new name.
- A remote must name its HEAD: two clones of a remote with none could each record a different branch by hand,
  and act on two Desired states.
- **One prefix names one Ledger**, even a Ledger that granted no number. Nothing is granted twice when an empty
  Ledger's prefix is reused, but the former-prefix reading and the purge floors both read a prefix as naming one
  Ledger. With two Ledgers recording one prefix, declaring the empty Registry again under another prefix made that
  prefix a former prefix of one Registry and the declared prefix of another, and `check` then refused the other's
  true citations `E-CITE-STALE`, each with a rewrite into the wrong Registry (measured in a throwaway clone). Freeing an
  empty Ledger's prefix costs one purge, which leaves no floor.
- **A changed prefix must not turn citations into text.** The numbers are kept and the Ledger records the old
  prefix, so each old token has exactly one rewrite: refusing it with that rewrite is a proof, never a guess. Read as
  plain text, as a withdrawn Registry's ids are, the old tokens let a prefix change pass `check` while every Citation
  of the Registry stopped being one, and `brief` lost every edge to it. Reading the old prefix as the declared one
  where the tool numbers keeps the bindings, since a row keyed by its id records its prefix in its locator, and every
  file name a `{PREFIX}` template rendered states it.
- **A key is the name of a Ledger.** Renaming it would make a second Ledger for one numbering, or a Ledger move
  that some clones see and others do not.
- Declaring the Desired state, and converging to it, is the model infrastructure teams already
  trust (GitOps): the repository says what should be true, the tool makes it so, and the diff of
  the declaration is the review.
- One Desired state for every clone is what makes allocation safe: a Registry declared on a
  feature branch would otherwise be minted into before anyone agreed it exists, and two branches
  could declare the same Registry differently.
- An Entry's identity is its prefix and number, never its path. The `storage` table keeps where a Registry lives
  apart from what it is inside one file, so a relocation edits that table alone (ADR-8.2) and no id changes. A
  second file added nothing to that separation and cost a split in everything else: a declaration, a removal and
  the Global registry each edited both files in one commit, every reader read both, and a rule (S2) existed only
  to keep them in step. S4, one `schema` in both files, existed for the same reason, and schema 9 retires both.
- Git is already the store every guarantee rests on: the Ledger's compare-and-swap is a ref update, and a
  section's identity is a blame (ADR-6). A storage layer for other backends would have to rebuild both, for no
  user who asked for one (RUL-148).
- A bump by hand is three moves of text that the strict schema then checks: a key left behind or misplaced is
  refused, never misread. A converting verb would read schema 8 for one transition, the compatibility path
  ADR-8.5 rejects, for the projects that hold a `storage.toml` before any release: this repository, its presets
  and its fixtures, converted by the commit that builds schema 9.
- TOML is strictly typed, has no significant indentation, and is parsed by Python's standard
  library.
- A warning is a defect someone decided not to fix; refusing makes every verdict binary and every
  output comparable across runs.
- An old Entry in a list of things meant to end is not a defect: it may be waiting on purpose. Refusing
  it would red a tree nobody broke ("I dont want a user getting reds for this kind of stuff", RUL-113),
  and a warning inside `check` would teach readers to ignore `check`; a notice in `status`, the verb a
  human or an agent runs to see the state, informs without judging.

## 4. Consequences

- **A new Registry is usable only once its declaration is on the remote's default branch.** This
  is deliberate and reads as friction: `init` prints the commit, and the `tessr init` run again after it,
  between itself and the first mint, and until that commit lands nothing exists on the remote.
- **A configuration change is judged by the configuration it replaces**, as every clone sees it,
  until it lands; how `check` handles the commits that change the configuration itself (schema
  bumps, relocations, declarations, form changes) is the gate's decision (ADR-8.2).
- **Convergence never removes** a directory, a file or a ref; a Ledger whose Registry is no longer
  declared and that still owns an active number blocks every side effect until the declaration is
  restored or the Entry retired.
- **A withdrawn Registry's ids stop being citations**: its prefix is no longer declared, so a token of
  it is ordinary text, judged by nothing. Write such ids as code before withdrawing, or keep the
  Registry declared.
- **A withdrawn Ledger keeps its prefix** for good: reusing the prefix for a new Registry needs the
  purge red button, whose floor keeps the old numbers burned.
- **A repository made with `git init` and `git remote add` needs `git remote set-head <remote> --auto` once per
  clone**, since without it `check`, `status` and every write refuse while the remote does not answer, and a remote with
  no default branch gets no Ledger.
- **The Desired state cannot come from a branch other than the remote's default**, such as an integration
  branch kept beside a release branch: make that branch the remote's default.
- **Runtime state is per clone** (`$GIT_DIR/tessera/`: the clone id, the engine's lock and
  endpoint, the high-water marks, the provisional ledger) and never in a branch; deleting the clone
  deletes it.
- **Non-goal: inference.** Tessera never infers a Registry, a template or a form from the files at
  runtime; detection proposes a declaration diff only when asked.
- **Risk: Python distribution.** A Python package suits developers, not locked-down desktops; a
  signed single binary per platform is the answer at distribution.

## 5. Alternatives rejected

- **Exempting from the guard an undeclared Ledger that owns no number.** It grants nothing twice, and it lets two
  Ledgers record one prefix, the state in which a former prefix can name two registries (section 3).
- **A former prefix as an alias that keeps resolving.** Two spellings of one Address would live in the tree for
  good, each a token `check` accepts, and a reader could not tell which one the project uses.
- **Rewriting the old tokens at convergence.** Convergence writes ledgers, never the tree, and no review would see
  the rewrite.
- **YAML.** Significant indentation and implicit typing make a hand-written declaration easy to
  get subtly wrong; TOML was chosen (RUL-2).
- **A storage file of its own**, `.tessera/storage.toml`, as schema 8 had it. Every declaration and every removal
  edited two files in one commit, the Global registry was split across two tables, and the abstraction it served,
  storage behind other backends, is out of the product (RUL-147, RUL-148).
- **Storage keys flat in the Registry's table** (`[registries.adr] kind = "directory"`, `path = …`). Where a
  Registry lives would no longer be one named part a relocation edits, `kind` would sit beside the Document form's
  own `kind` with another meaning, and the migration would rename every key instead of moving each entry whole.
- **Schema 8 absorbing the merge.** One number would name two shapes: a tool would refuse the other shape with a
  missing or unknown key instead of naming the schema it reads, and, since the Desired state would carry the same
  number, no gate could tell the bump in flight from a broken configuration, so the merge commit could be judged
  by neither configuration and would land only past its hook.
- **A verb that converts schema 8.** A reader of the previous schema kept correct for one transition (ADR-8.5),
  where three moves by hand are checked by the schema that refuses any mistake.
- **The checked-out branch as the default branch**, when the clone records no HEAD for the remote. `init` run on
  a feature branch of a repository made with `git init` declares that branch, and nothing reads the remote to
  catch it.
- **`init` asking the remote with `git ls-remote --symref`** when the clone records no HEAD. It writes the right
  name into a clone where every later verb still finds no record, so the record is needed anyway, and `init`
  would touch the network for one verb's convenience.
- **Tessera recording the remote's HEAD itself**, by `git remote set-head` at a fetch. `init` writes no ref
  (RUL-111), and no verb writes a ref outside `refs/tessera/`; git's own command records it once per clone.
- **A warning on a mismatch.** A verb that warns still pushes the ledgers, and the configuration has no warnings.
- **Deriving the default branch from the remote, with no `project.default_branch` in remote mode.** It removes the
  mismatch at its root, but the key would be required in Local mode only, a removed key bumps the schema, and every
  reader of the two names changes. The check gives the same guarantee, since nothing reads the Desired state past
  a mismatch.
- **The working tree's configuration as Desired state.** Each clone would act on its own edits,
  and two clones could allocate under different declarations.
- **Warnings for soft defects.** They accumulate and teach readers to ignore output.
- **The age limit as a `check` finding, or as a warning of `check`.** A red for time passing, or the
  first warning inside the one gate.
- **An age measured against the wall clock.** Two runs of `status` on one commit would differ by the day
  they ran; measured against the commit's own date, the notice is reproducible.
- **Refusing every undeclared Ledger that owns a number, retired ones included.** A Registry that has
  served its purpose could never leave the declaration, and the only way out would be deleting refs by
  hand, which is how numbers get granted twice.
- **Guarding withdrawn numbers by key alone.** A new Registry declaring the old prefix under a new key
  would grant `<PREFIX>-1` again, and every old Citation of it would resolve to another document.

## 6. Acceptance criteria

- AC-1 — Strict parse
- AC-2 — No warnings
- AC-3 — One configuration file
- AC-4 — Desired state is the default branch
- AC-5 — Convergence
- AC-6 — Never delete
- AC-7 — Determinism
- AC-15 — Locality
- AC-17 — Dogfooding
- AC-129 — Withdrawing a fully retired Registry
- AC-216 — The view notice of tessr status
- AC-272 — In remote mode the default branch is the remote's HEAD: init takes it from there, every verb reads it, and convergence asks the remote before it writes a Ledger ref
- AC-282 — A former prefix reads as its Registry's and is refused as written, and a Registry's key is permanent
- AC-644 — A copy of a Ledger pushed under another name stops no clone, and none of its numbers is given again where it is in view
- AC-623 — A key whose Ledger holds a number is never given to the other kind of Registry
- AC-292 — A configuration declares names through the Global registry alone, and brief resolves an argument as an address or a name
- AC-304 — In remote mode the configuration names no default branch and every verb reads the remote's HEAD, and in Local mode it names one
- AC-509 — Every criterion of Tessera is cited by a test or holds the word postponed, never both
- AC-510 — No document of Tessera holds `not built`, `not yet built` or `built in part` outside code, the field Status stands on a whole criterion alone, and a decision record lists every postponed criterion
- AC-590 — A read in a clone that holds no ref of the default branch is served from the checked-out tree, judged by its own configuration and stamped so, while check and every side effect still refuse
