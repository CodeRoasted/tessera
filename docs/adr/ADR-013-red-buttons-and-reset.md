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
    is refused with the same code, `E-PURGE-MOVED` for a purge, never computed on the rest.
- **Four red buttons**: `tessr ledger reset` and `tessr ledger purge` (RUL-103), `tessr setup clear`
  (below), and `tessr ledger restore --now` (ADR-34.2.3). Drafted, a restore is no red button: the reviewed commit
  that lands its line confirms it (ADR-34.2.9). Others wait for evidence.
- **`tessr replace <registry>`, a quiet start-over** (RUL-153, decisions 1 and 8; the second step, not
  built). It makes a branch's numbering of one Registry its whole history from `counter_start`, and is one more
  red button.
  - *The branch states the new numbering in its moves file*: the line `replace\t<registry>`, then, in the
    order of the new numbers, one `keep\t<id>` per Entry of the old history it keeps, and the `draft` and
    `adopt` lines of the entries it adds. Each other Entry has a `drop\t<id>` line. An Entry listed by
    neither refuses the plan. `replace --plan --moves` prints the complete file, every Entry kept in its
    current order, to edit from.
  - *The plan* writes nothing and names its coordinate: the branch, the default branch's commit and the
    Ledger head. It lists each old id and its new one; every Citation it rewrites, a section suffix kept
    (`ADR-12.3` becomes `ADR-3.3`), and every link that follows a renamed file; each dropped Entry, with
    every Citation it leaves without a target; for the Global registry, each name and its new number. It
    scans the branches of the remote as last fetched, and lists each one holding a Citation of the Registry
    that its merge-base with the default branch does not hold, with its count. It states what is given up
    and the highest id granted again, and ends with its digest.
  - *It refuses* a map that changes or drops an Address another Ledger names as a successor (`retire
    --by`): a successor is never changed, and it would name another document.
  - *The apply* needs `--confirm <registry>`, the plan's `--digest` and `--forget <the highest id granted
    again>`, and the engine recomputes the plan. It writes one epoch of the Ledger, as `ledger reset` does, so no
    clone reads it as a Ledger moving backwards. The epoch's rows are the new numbering; its `map` holds the
    pairs of the drafts it numbers; it holds no confirmation of the old history; a Global registry's names
    follow their numbers, and a dropped Entry's names are released. It records that the Registry is being
    replaced from that branch. Then it writes the working tree: files renamed, id lines, citations and links
    rewritten, the consumed lines and every `section` line of the Registry deleted from the moves file, since
    they describe the old history.
  - *Until the branch lands*, nothing is granted in that Registry anywhere, and every other Registry is
    untouched. `tessr replace <registry> --abort`, confirmed by the Registry's name, writes an epoch that
    restores the rows, counter, confirmations and names of the epoch before the replace. It is exact, since
    nothing was granted in between. The working tree stays the user's to restore.
  - *It lands* when convergence reads a default-branch commit that resolves every row of the replacing
    epoch at its locator; that convergence writes the commit that ends the replace, and the Registry mints
    again.
  - *There are no generations.* `check` judges every Citation against the current history. A Citation the
    scan listed and nobody fixed, or that a branch the scan could not see wrote (unpushed, on another
    remote, rebased across the replace), resolves after the landing to the Entry that now holds its number,
    in silence; one whose number no Entry holds is refused, as any Citation of an unknown id.
  - **What breaks if this is wrong.** If the start-over is not quiet, an old Citation merged later names
    another document and no verdict says so; the scan and the typed `--forget` are the only rails. If it
    could not be aborted, a replace whose branch is rejected in review would block the Registry for good.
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
  - **A reset may stand below a purge's floor or a clear's counter**, and no number is given twice for it: a grant
    counts from the greatest of the three (ADR-2.2). The plan prints its own floor, and its witnesses, as before.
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
- **Publishing the floors and the witness that Local mode wrote** (AC-621). Every floor of the clone and its
  `refs/tessera/cleared` are published in the same push as the ledgers that wait and their reset refs. Where no Ledger
  waits, they have a push of their own. No Ledger is started, and no number given, before the read-back shows them.
  - **Only what the remote does not hold is published.** A floor is covered by a remote floor that holds each of its
    `purged` lines, and a witness by one that holds each of its deleted heads. The lists are compared, never the
    ancestry of a commit that this clone may lack. What is not covered goes as a child of the remote's, without force:
    both lists, the greater counter of each prefix with the newer commit, the newer start. A ref that does not read, on
    either side, stops the run.
  - **Once the read-back shows them covered**, and never before, the clone's own floors and witness are deleted: the
    remote's are the record, and a later clear there would otherwise be undone by the next convergence. In Local mode
    a clone counts from its own floors and witness and from its view of any remote's, the greatest of them.
  - **It asks nothing**, since a floor starts no numbers: it can only pass over some. A convergence prints `published
    floor DEC at 2` and `published the clear's witness`, its plan `would publish` each. A remote's ref that moved
    meanwhile is `E-ALLOC-PUBLISH`, as for a Ledger.
  - **What breaks if this is wrong.** In Local mode, `DEC-1` and `DEC-2` were given and the Ledger purged. A remote
    was declared, and `dec` started there with nothing to say that two numbers were taken, so `DEC-2` was given again.
- **`tessr ledger purge <registry>`** (RUL-103) cleans an **undeclared**
  Registry's history so a human never edits refs by hand: it deletes `refs/tessera/alloc/<registry>`
  and every `refs/tessera/reset/<registry>/*`, and, when the Ledger granted a number, writes a **floor**
  per prefix the Ledger recorded, `refs/tessera/floor/<PREFIX>`, in one atomic push judged by the `ls-remote` read-back. A floor
  commit's tree holds `prefix`, `counter` (the greatest of the purged Ledger's counter, every reset
  ref's, the clone's high-water mark and an existing floor's) and one `purged` line per purge,
  `<registry>\t<deleted head>\t<counter>\t<P>`, P the default-branch commit the purge read (ADR-6.2), carried by
  every later floor commit; a line without P is a malformed floor, refused as one, since only a pre-release build
  wrote it and no legacy reader is kept (ADR-1.2; built on 2026-11-19); a second purge of the
  same prefix pushes a child of the existing floor, without force, so a floor only rises. It follows the
  red-button contract (explicit, `--plan`, the Registry's name typed; `E-PURGE-CONFIRM`,
  `E-PURGE-MOVED`), and refuses a declared Registry (`E-PURGE-DECLARED`: withdraw it first, or
  `ledger reset` it). Its plan lists every row it forgets, active ones included (the undeclared Ledger that
  still owns active numbers is exactly the case a human would otherwise repair by hand). A copy of a Ledger under
  another name (ADR-1.2) is the one ref that a person deletes by git: the purge of its name, a key or not, is
  refused `E-ALLOC-REGRESSION` unless the Default branch declares that name, and its `next:` prints that deletion, since
  a floor would state numbers that the copy never gave. A clear deletes a copy, counts its numbers as any Ledger's, and
  prints no reset for its name.
- **A purge refuses a declared Global registry as it refuses any declared Registry** (decided and
  built on 2026-11-27). The exact lines, for a Global registry of key `lexicon`:

  ```
  tessr: error[E-PURGE-DECLARED]: global: a purge deletes only an undeclared registry's history; expected the global registry lexicon no longer declared on the default branch, found the global registry lexicon declared.
    next: remove [global] from the configuration on the default branch first
  ```

  The description of `tessr ledger purge -h` says `, the global registry's included`, after `a registry no
  longer declared`.
  - **The test.** With the Global registry declared on the Default branch, the purge and its
    `--plan` print those lines and exit 1, and no ref moves; with its table removed and landed, the plan is
    printed as for any undeclared Registry.
  - **What breaks if this is wrong.** Applied, the purge deletes the record of every name the Ledger retired or
    released while the rows that declare those names still stand. The next convergence would bind them all
    again, and a name the Ledger held retired would cite again in every line that writes it, with no act
    recorded.
- **The numbers are freed by the horizon, never by the purge** (RUL-158; built on 2026-11-18).
  `--forget-numbers`, `--floor`, `--forget` and `E-PURGE-FORGET` are gone. Every purge of a Ledger that granted
  numbers writes its floor, and each `purged` line holds a fourth field, the default-branch commit P the purge read, so
  that a horizon can tell a floor behind it. A Registry restarts its numbers by a move of the repository's horizon to P
  or after it, which no floor behind it binds (ADR-6.2). The confirmed purge's `next:` names that move, then the
  declaration, and the declaration that keeps the numbers taken.
- **Clearing Tessera is one red button: `tessr setup clear`** (built on 2026-11-18; RUL-159.2). It removes what Tessera
  installed, in the repository and on the remote, so that nobody uninstalls and reinstalls Tessera to reset its state.
  It changes no document.
  - **What it removes:**
    - in the working tree and the git index: every tracked file under `.tessera/`, staged as deleted; the block `tessr
      setup converge` writes in `.gitattributes` (`# tessera:begin` to `# tessera:end`); the block `tessr setup agents`
      writes in `AGENTS.md`, `CLAUDE.md` and `llms.txt`, when its text is the one this build writes for the working
      tree's or the default branch's configuration, a file it leaves holding white space alone, or in `llms.txt` only
      the `# <project>` heading `setup agents` wrote above its block, being deleted; every file `tessr setup agents`
      writes whole (`.claude/skills/tessera/`, `.claude/skills/tessera-map/`, the plugin's files under
      `.claude/plugins/`) whose bytes are those this build writes; each change to a tracked file staged;
    - in the clone: the `pre-commit`, `pre-merge-commit`, `post-merge` and `post-rewrite` hooks whose bytes are the
      fixed script `tessr setup hooks` writes, every ref under `refs/tessera/` but, in Local mode, the witness, and
      `$GIT_DIR/tessera/` (the Derived index, the runtime state, the high-water marks), the engine stopped first. That
      directory is listed only when it holds more than the files any engine writes when it starts (its pid, lock and log
      files, the clone id and its lock, the Derived index's prune mark): the plan's own engine writes those, so without
      that rule no second run could plan `nothing to clear`;
    - on the remote, in one atomic push read back by `ls-remote`: every `refs/tessera/alloc/*`, `refs/tessera/reset/*`
      and `refs/tessera/floor/*` ref, and the creation of `refs/tessera/cleared`, or a child of it without force after
      an earlier clear: a commit whose `cleared` file lists each deleted ref and its head, so that another clone whose
      high-water mark the witness covers drops it instead of refusing `E-ALLOC-REGRESSION` (section 2, *A stale mark is
      judged by its counter*, rule 2), and whose `start` file holds the horizon in force, present only when one is
      declared: with none, the witness records the clear alone. The witness is written when the clear deletes a ref, or
      when the horizon in force is not the one it already records: a repository that holds no Ledger, reset ref or floor
      but declares a horizon still records it, so a branch carrying an older start is refused after the clear as before
      it (built on 2026-11-19). In Local mode the witness is the clone's own `refs/tessera/cleared`, written in the same
      transaction, and the clear keeps it. The gate reads that start as a source of the current start (ADR-6.2), so a
      branch that carries `.tessera/` with an older start is refused from the moment the clear lands, and a reinstall
      starts there. *Amended* (built on 2026-11-24; AC-354): a clone that has not fetched the witness, the clearing
      clone among them, since the clear removes its refs, judges such a branch against the newest start the default
      branch's history declares, the read a reinstall's draft makes (ADR-6.2); it learns the witness itself at its next
      fetch, and the clear keeps no local copy.
  - **What it keeps, and lists:** a hook or a file it did not write or whose bytes differ from those it writes, and a
    block, of `.gitattributes` or of an agent file, that holds any text it does not write, kept whole and never in
    part, each named on the plan as kept; the documents; the history, so a reinstall's first adoption reads it again
    from the newest horizon ever declared (ADR-6.2): retirements, successors, names, draft grants and reset epochs
    are not rebuilt, and the plan names each row whose state a reinstall cannot rebuild (a retired Entry whose file
    stands is adopted active again). **A clear frees no number** (RUL-159.1): a reinstall reads the history again
    from the start in force, or from the root with none, and records every number it holds. The plan's last line is
    `to also free the numbers behind this commit: tessr setup horizon <commit>`, the default-branch commit it read
    written in full, which runs as printed before the apply, while the configuration is there to hold the move; the
    move is the one act that frees numbers (RUL-158), and the clear then records it.
  - **The red-button contract.** `--plan` prints all of the above and a digest, and writes nothing; the apply needs
    `--confirm <project.name>` and that `--digest` (`E-CLEAR-CONFIRM`, `E-CLEAR-MOVED`), a prompt on a terminal; the
    MCP door refuses it `E-MCP-READONLY`. It never commits and never pushes a branch: its last line is `next: git
    commit -m "Clear Tessera" -- <each file it changed> && git push <remote> <branch>`, and in Local mode, which has no
    remote, `next: git commit -m "Clear Tessera" -- <each file it changed>`; the hooks it removed no longer judge that
    commit. In Local mode the remote part is one `git update-ref --stdin` transaction. The key is the default branch's
    `project.name`, else the working tree's, else, once no configuration remains anywhere, the name of the working
    tree's folder, the one name left; the plan's first line and the prompt print it. A plan with nothing to clear is
    applied with no confirmation, since it writes nothing.
  - **Idempotent.** A second run plans `nothing to clear`, exit 0, and touches nothing, the witness ref included; a run
    interrupted after the remote push and before the local part plans the local part alone.
  - **A clear records each prefix's counter, and a reinstall grants above it** (built on 2026-11-28; AC-461). A clear
    frees no number, but a number its Ledger granted that never reached the Default branch lives in that Ledger
    alone, and a reinstall that reads the history alone grants it again: a colleague's `ADR-3`, minted and not
    committed, was granted again after a clear and a reinstall.
    - **The record.** The witness commit gains a file `counters`, one line per prefix in byte order,
      `<PREFIX>\t<counter>\t<P>`. The counter is the greatest of: the counter of each Ledger the clear deletes whose
      `prefixes` record the prefix, of each reset ref of those Ledgers, of the head the clone's High-water mark names
      for each, of the floor of the prefix the clear deletes, where the start in force reads it, and of the parent
      witness's line. P is the Default branch commit the clear reads. A Ledger that granted no number, by the purge's
      test below, adds no line. Every later witness commit carries each line; a clear that records a prefix again
      rewrites its line, with its own P and a counter that never decreases. A `counters` line that is not a prefix, a
      decimal counter and a commit id, tab-separated, makes the commit no witness, as a malformed `cleared` line does.
    - **What reads it.** A Ledger created for the prefix starts at the greatest of `counter_start − 1`, the floor,
      the line's counter and the numbers its history states (ADR-5.2), so the next mint is above every number the
      cleared Ledger granted. A line whose P is at or behind the start in force is not read, as a floor whose purge
      read such a commit is not (ADR-6.2): a horizon moved past the clear frees its numbers, the one act that does
      (RUL-158). Unlike a floor, the line refuses no adoption: the reinstall's first adoption adopts the history's
      documents under the numbers they state, and a file the cleared Ledger granted, landed after the reinstall, is
      adopted under its own number. ADR-2.2's evidence reads the line as a record that explains every number up to
      it.
    - **What it prints.** The plan's witness line ends `recording the horizon <S> and the counter ADR 3`, or
      `recording no horizon and the counters ADR 3, PLN 12`, one per line of the file in its order. Each row the
      Ledger granted whose number no commit of the Default branch's history states is listed with the rows a
      reinstall cannot rebuild: `ADR-3 pending, its file never on main: the number stays taken; once its file lands
      after a reinstall: tessr adopt docs/adr/ADR-3.md`. The reinstall's `created ledger` line ends `, counter 3
      from refs/tessera/cleared` when the line raised it. A Global entry is listed the same way, when no commit of that
      history declares its name: `WORD-6 pending, its name "Alcove" never on main: the number stays taken; once its row
      lands after a reinstall, it takes a new number: tessr adopt docs/names.md#Alcove --plan`. A retired or released
      name whose Entry stays active is listed by itself, since the Entry is not ended: `the name "Gate" of WORD-1
      retired, it can be granted again; its successor "Portal" is forgotten`.
    - **What breaks if this is wrong.** Without the counter, the colleague's `ADR-3` lands beside another document
      the reinstall granted `ADR-3`, and only a clone that had fetched the old Ledger notices, by
      `E-ALLOC-REGRESSION`. Read as a floor, the counter refuses `E-ADOPT-FLOOR` on every document the history
      holds, and a reinstall never converges. Read behind the horizon, it keeps a team that moved its horizon past
      the clear from restarting its numbers.
  - **The clear deletes the ledgers only once the Default branch declares no Registry** (built on 2026-11-28;
    AC-462). Before, the confirmation deleted every Ledger on the remote while the Default branch still declared
    each, until the clear's commit landed. In that window a fresh clone's convergence created each Ledger again from
    the history and granted a colleague's uncommitted number again; and git refused the put-back of a mistaken clear
    (ADR-34.2.6) once that Ledger stood. A purge already refuses a declared Registry (`E-PURGE-DECLARED`); the
    clear takes the same order, in two runs of the same command:
    1. **The tree part**, while the Default branch, as the plan's fetch reads it, declares a Registry or a Global
       registry: what the clear removes in the working tree, the git index and the hooks, confirmed as before.
       Nothing on the remote, no ref of the clone and no runtime state moves, and the engine is not stopped. The
       plan lists the rest as waiting, outside its digest, one line per ref: `after main declares no registry:
       delete refs/tessera/alloc/adr at <head> on origin`. The apply ends: `if this clear was a mistake: git
       update-index -q --refresh && git diff-tree -p --binary --no-ext-diff <tree> <commit> -- <each tracked file it
       removed or edited> | git apply --index --whitespace=nowarn && tessr setup hooks` (ADR-26.2.24.2), then `next: git
       commit -m "Clear Tessera" -- <each file it changed> && git push origin main && tessr setup clear --plan`; in
       Local mode, `next: git commit -m "Clear Tessera" -- <each file it changed> && tessr setup clear --plan`.
    2. **The ledger part**, in any clone, once the Default branch, as the plan's fetch reads it, declares none: the
       one atomic push above, each deletion leased to the head the plan read and the witness written with its
       counters, then the clone's `refs/tessera/` and `$GIT_DIR/tessera/`, the engine stopped first. It is the
       clear of a clone left with refs after the clear landed (AC-354), the remote part added, confirmed as that one
       is. The apply ends: `if this clear was a mistake, on an up-to-date main with nothing uncommitted: git push origin
       <head>:refs/tessera/alloc/adr … && git revert --no-edit <K> && git push origin main`, K the commit that removed
       the configuration from the Default branch, so the ledgers stand again before the configuration lands; then `to
       free these numbers when Tessera is installed again, once tessr init has drafted its configuration: tessr setup
       horizon <P>`, P the commit this run read.
    - **Both runs, a purge and a reset ask the remote which branch is its default** (AC-622), the plan and
      the apply each, as convergence asks before it writes a Ledger ref (ADR-1.2). Where the remote's `HEAD` names
      another branch than the clone records, or no branch the remote holds, they are refused `E-CONFIG-SOURCE` at
      `refs/remotes/<remote>/HEAD`, with convergence's message, and delete, stage and write nothing. Where it names
      another branch, the `next:` is `git fetch <remote> && git remote set-head <remote> --auto`, after `git remote
      set-branches --add <remote> '*' && ` where the clone does not fetch every branch. A remote that does not answer is
      refused `E-ALLOC-REMOTE`, its `next:` the plan again. In Local mode no remote is needed, and one that
      does not answer refuses nothing: only the second run of a clear, with no configuration left to state the mode, may
      list the branches of a remote that the clone names. **What breaks if this is wrong:** a team makes `trunk` its
      default branch and keeps `main`, which no longer declares the Registry. In a clone that still records `main`, the
      clear and the purge each delete the live Ledger that `trunk` declares. A reset reads the
      `counter_start` that `main` states, and gives numbers below the one that `trunk` raised.
    - **A reset judges by the commit at which that branch stands on the remote**, as a purge and a clear do (AC-620),
      never by the clone's last fetch of it (AC-637). The plan brings that commit's objects and moves no ref
      of the clone. It reads there `counter_start`, the storage, the documents and their citations. The commit is in the
      plan's digest, and the push lands only while the branch stands there: any landing after the read voids the apply,
      `E-RESET-MOVED`, and it is planned again. An apply that lands moves the clone's view of that branch to the commit
      it read, as a fetch does. In Local mode the local default branch is read, and the transaction verifies it.
      **Offline there is no reset**: the plan and the apply are refused `E-ALLOC-REMOTE`, exit 2, and their `next:` is
      `check that this clone reaches the remote: git ls-remote origin; once it answers, run it again: tessr ledger reset
      <registry> --plan`.
    - **The window that remains, for the three.** The apply asks once. A `HEAD` changed between that answer and the
      push, the user's `pre-push` hook included, is not seen. Nor is a landing on the branch while git pushes (*The
      limit*, below): the floor of a reset that meets one misses a `counter_start` raised by that landing, and an
      unnumbered file that it renames to its number is read under its former name.
    - **Between the two runs** a plan prints `nothing to clear until main declares no registry: the commit that
      removes .tessera/ has not landed`, exit 0, and writes nothing. A mint, an adoption or a sync meanwhile grants
      on the Ledger that still stands; when one lands after the second run's plan read, that run's leases refuse
      its push, which deletes nothing. If the configuration lands again first, that run is
      refused and deletes nothing, unless it lands while git pushes (*The limit*, below).
    - **The plan's line `to also free the numbers behind this commit: tessr setup horizon <C>` goes.** A move
      written into the working tree before the first run is deleted with `.tessera/` by that run; the second run's
      line names P, which frees the counters too.
    - **AC-354** keeps every clause this bullet does not change; its clauses on the remote push at the first
      confirmation, on the clone's refs and on the plan's last line are rewritten by AC-462.
    - **Rejected: the ledgers deleted at once, and a Ledger created in the window above the witness's counter.**
      With AC-461 built, no number is granted twice there, but the Ledger created in the window stops the put-back,
      and every clone that mints in it writes on a Ledger the landing is about to leave undeclared.
    - **What breaks if this is wrong.** Deleted at the first confirmation, the ledgers leave a window in which a
      fresh clone grants a colleague's number again. Deleted after the landing without the lease, a mint landed
      between the second run's read and its push is deleted with its Ledger, its number above the counter the
      witness records, and the reinstall grants it again.
  - **What breaks if this is wrong.** A team resets Tessera by deleting refs and files by hand, missing one, and the
    reinstall refuses `E-ALLOC-REGRESSION` in every other clone, or reads its history from the first commit and gives
    a restarted number its old identity back.
- **A clear and a purge rest on the Default branch's commit that their plan read** (AC-620). That commit says
  which ledgers are dead. Any landing after it voids the plan, one that changes no configuration included: the apply is
  refused `E-CLEAR-MOVED` or `E-PURGE-MOVED`, deletes nothing, and its `next:` is the plan again. A purge whose
  Registry is declared again is refused `E-PURGE-DECLARED`, which says more. A clear given a digest is refused
  `E-CLEAR-MOVED` where a Registry is declared again, never answered `nothing
  to clear`.
  - **In Local mode** the transaction that deletes the refs verifies `refs/heads/<branch>` at that commit, so a commit
    made at any moment before it is seen.
  - **The limit, in remote mode: a landing while git pushes.** git compares the commit with what the remote advertises
    as the push opens, on the client alone, then runs the user's `pre-push` hook. A configuration that lands after that
    comparison still loses its Ledger, and the command exits 0. A `pre-push` hook that runs a team's tests makes that
    window as long as them.
  - **How it is seen.** The Default branch declares a Registry whose Ledger the command printed as deleted. After a
    purge, a convergence refuses the files that state a number at or below the floor, `E-ADOPT-FLOOR`, and names the way
    back: a new Ledger starts only once those files are gone. After a clear, nothing refuses: a convergence starts a new
    Ledger above the witness's counter. It holds no retirement, no successor and no retired name of the old one.
  - **How it comes back.** By the line that the command printed for that Ledger, run as it is in a clone that holds the
    old head (ADR-34.2.6). It gives a reset the old head and `--floor <the recorded counter>`. The recorded counter is
    the greatest one that still holds a number: that of the deleted head, of its reset refs, of this clone's mark, and
    of each floor or witness line that the start in force reads (ADR-6.2 for a floor, above for a witness line). One
    that the Horizon freed is left out: with it, a sound head would read as too low, and the reset would release the
    numbers of documents in use. The Ledger's own can be lower, where the remote was rewound before the command, and a
    head pushed back alone then gives a number twice. The old head is in the floor's `purged` line or in the witness's
    `cleared` file, so the line can be rebuilt. If another purge or clear came after that line was printed, its counter
    can be too low, and a number would be given twice: after `--floor`, write the counter that the remote keeps now,
    where it is higher.
    - Where no Ledger stands and the old head is at the recorded counter, the plan releases nothing, whatever the
      documents state, and ends on the push that puts the Ledger back.
    - Where a new Ledger started, or the old head is lower, its apply writes an epoch that joins what each holds. A
      document whose file states no number loses its number there, as in any reset: the plan lists it under `released`.
    - Without a clone or a remote that holds the old head, its rows are gone.
- **A Ledger that granted no number purges with nothing to keep.** A Ledger has
  granted no number when its head is a root commit holding no row, no `refs/tessera/reset/<registry>/*`
  exists, and the clone's high-water mark for the Registry, if any, names that head: the test convergence
  already applies to an undeclared Ledger that owns no number, plus the two witnesses a purge already
  reads. Its purge writes no floor and raises none, whether or not its head records a prefix: a floor holds the
  highest number granted under a prefix, and this Ledger granted none. A floor already held for a prefix it records
  stays as it is. The plan says `no number granted: no floor written`, and its
  JSON carries `"granted": false` (`true` for every other Ledger).
- **A Ledger that granted numbers and records no prefix is refused** `E-PURGE-PREFIX` before any plan: without the
  prefix, the floor cannot be named. Only a Ledger written before ledgers recorded their prefix, and withdrawn without converging
  since, can be in this state; its way out is to restore the declaration and converge once, which stamps
  the prefix, then withdraw and purge it.
- **A floor binds every later declaration of its prefix**: convergence initialises the new Ledger at
  the floor's counter (or `counter_start − 1`, whichever is greater), so the next mint is above it;
  adoption refuses a file or row stating a number at or below the floor (`E-ADOPT-FLOOR`); a clone whose
  high-water mark of a Registry records a counter at or below the counter of a `purged` line of that Registry, in
  any floor, drops that mark instead of refusing `E-ALLOC-REGRESSION`, whatever heads the mark and the line name and
  whether or not the clone holds them (*A stale mark is judged by its counter*, below). The allocator fetches
  `refs/tessera/floor/*` beside the ledgers.
- **A stale mark is judged by its counter** (decided and built on 2026-12-13). A clone's high-water mark of a
  Registry R names a head S and records the counter C that S holds. When R's Ledger ref is absent, or holds a commit
  that does not descend from S, the fetch drops the mark when a floor or the clear's witness covers it, and refuses
  it otherwise:
  1. **A floor covers it.** Some floor carries a `purged` line of R whose counter is C or more. The line's head, S,
     and whether this clone holds either play no part. Every number S granted is C or less, so it is at or below
     that floor, and no later declaration of the prefix grants it again. The rule takes the line's counter, never
     the floor's: the purge of another Registry can raise one prefix's floor alone, which then says nothing of R's
     numbers under R's other prefixes, while the line's counter is the same in every floor R's purge wrote. A mark
     whose head is the line's head or an ancestor of it is covered as well, since a Ledger chain's counter never
     decreases (section 3).
  2. **The clear's witness covers it.** The witness lists R's Ledger ref as deleted, and either it lists it
     deleted at S or at a head that descends from S, or this clone holds S and the witness records, for every
     prefix S's Ledger records, a counter of C or more. A reinstall grants no number at or below the witness's
     counter for the prefix. The witness records counters by prefix, not by Registry, so S's prefixes are read
     from S; a clone that does not hold S cannot place its mark by counter.
  3. **A floor records R's purge, below the mark**, and the witness does not cover it: every `purged` line of R
     records a counter below C. Refused `E-ALLOC-REGRESSION`, the mark kept. The numbers above the line were
     granted by S's history, and nothing holds them: a later declaration of the prefix would grant them again.
     This takes a remote rewound or forced to an older Ledger head before the purge. The refusal's `next:` raises
     the floor from this clone, the one witness of those numbers (*A purge raises a floor its Registry's mark
     outruns*, below), and never offers to push S back:

     ```
     tessr: error[E-ALLOC-REGRESSION]: refs/tessera/alloc/plan: the ledger regressed: it is not the last-seen head or a descendant of it; if you may not push, ask the repository's owner to repair it, and take a fresh clone if they leave it as it is; the floor refs/tessera/floor/PLN records its purge at counter 7, below this clone's mark at 9; expected <S> or a descendant, found no ref.
       next: raise the floor to this clone's mark: tessr ledger purge plan --plan
     ```

     With R's Ledger ref holding a commit of another history (R declared again and converged), the `next:` is
     the choice of another history (ADR-2.2), whose reset's plan joins both and lists each number granted twice.
  4. **The witness lists R's Ledger deleted, and no floor records its purge**, the mark not covered: refused
     `E-ALLOC-REGRESSION`, its `next:` the reset's plan, `tessr ledger reset <R> --plan`, as when S is gone from the
     clone, and never the push of S. Before a reinstall declares R, the reset refuses with its own `next:`; after
     it, the plan joins S's history into the reinstalled Ledger.
  5. **Neither records R's Ledger as deleted**: refused. For a Ledger rewound by hand, its `next:` is the push of S.
     For one deleted by hand, it is the route out of a fork, then `tessr setup converge`, which asks a person before it
     puts S back (ADR-2.2). A reset there writes only with a `--floor` above every other witness, and where the one
     typed is not, its `next:` says above which number.

  No `next:` of an `E-ALLOC-REGRESSION` refusal offers a push or a `git update-ref` that writes a Ledger ref a
  floor's `purged` line or the witness's `cleared` list names. The way back from a purge made by mistake stays the
  reset's plan once the Registry is declared again (ADR-34.2.6): a red button with its plan, never a bare push.
  - **Why the counter is enough.** `E-ALLOC-REGRESSION` protects one property, that no number is granted twice.
    Once R is purged, its rows are forgotten by the purge's own plan, and the floor is the only guarantee left: a
    number at or below it is never granted again under its prefix, whatever history granted it, linear, forked or
    rewound. A floor behind the horizon is read too: the horizon's move is the act that frees those numbers, so a
    mark it covers has nothing left to protect.
  - **Why not ancestry.** Ancestry needs both heads in the clone's object store. A clone that last saw the Ledger
    before its final mints never fetched the deleted head, and a clone whose objects git collected after the
    prune no longer holds its own. The verdict then depends on which objects a clone happens to hold, and the
    refusal offers the push that recreates the purged Ledger. The counter makes the verdict a function of the
    mark and the floor alone.
  - **What breaks if this is wrong.** Dropped above the line, a mark loses the one record of numbers the floor
    does not hold, and a Registry declared again under the prefix grants them a second time, to a document other
    than the one already citing them. Kept on ancestry, the refusal blocks every fetch of the clone and offers a
    push that recreates a Ledger its owner purged with a red button.
  - **The test that proves it.** AC-130.
- **A purge raises a floor its Registry's mark outruns** (decided and built on 2026-12-13). `tessr ledger purge
  <registry>`, where no Ledger of the Registry is held, a floor carries a `purged` line of it, and this clone's
  high-water mark of it records a counter C above every such line's counter, plans the rise of each floor that
  carries a line of the Registry: a child of that floor commit, without force, its counter the greater of its own
  and C, its `purged` lines kept and one added, `<registry>\t<S>\t<C>\t<P>`, S the head the mark names and P the
  Default branch commit the purge reads. The plan prints each floor ref with its counter before and after, and a
  digest, and writes nothing. The act deletes no ref but the Registry's reset refs still held, as any purge does.
  It follows the purge's red-button contract (`--confirm <registry>`, `--digest`, `E-PURGE-CONFIRM`,
  `E-PURGE-MOVED`, `E-PURGE-DECLARED` on a declared Registry) and is judged by the `ls-remote` read-back; in Local
  mode it is one `git update-ref --stdin` transaction. The added line names S at C, so the next fetch drops the
  mark by rule 1 above. Where no Ledger is held and no such mark exists, the purge is refused `E-MINT-REGISTRY`
  as before.
  - **Why the purge, and not a verb of its own.** The purge is the one writer of floors, and its counter already
    takes the purging clone's high-water mark. A rewound remote hid this clone's mark from the purge; raising the
    floor from the clone that holds it is a second purge of the same Registry's history, and a second purge
    already pushes a child of the existing floor, so that a floor only rises.
  - **What breaks if this is wrong.** With no way to raise the floor, every fetch of the clone is refused until
    someone edits its high-water file by hand, which loses the numbers only it records, or pushes the purged
    Ledger back. A raise only burns numbers: a floor too high costs numbers, never an identity.
  - **The test that proves it.** AC-130.
- **A ref under `refs/tessera/floor/` whose name is no prefix is no floor, and is ignored.** Decided and built on
  2026-11-26. A floor is read by its prefix, and
  a prefix is an upper-case letter followed by at most seven upper-case letters or digits, the one shape a
  Registry can declare. A ref `refs/tessera/floor/<suffix>` whose suffix has another shape (`pln`, `PLN/old`, a
  ninth character) names the floor of no prefix: no purge, convergence, mint, adoption, check or horizon reads it,
  whatever its commit holds, it is no input of a purge's plan or digest, and it is never refused. It is fetched
  with the floors, and `setup clear` deletes it with them, since both take every ref under that name. A nested
  name such as `refs/tessera/floor/PLN/old` is ignored the same way; git itself then refuses to create
  `refs/tessera/floor/PLN` beside it, and a purge that writes that floor reports its push refused, as any push
  git refuses.
  - **A name that differs from a prefix only in case** (decided on 2026-12-02), `refs/tessera/floor/pln` beside the
    prefix `PLN`, is ignored like any name that is no prefix wherever the ref store tells the two names apart:
    every reader takes a floor by the exact name the store lists, and none folds case. Where the store keeps loose
    refs on a disk that folds case, the two names are one file, and the name stands as a nested name does: a
    purge that writes the floor of `PLN` prints its plan, which read no floor of that prefix, then reports its push
    refused, git refusing to create `refs/tessera/floor/PLN` (`reference already exists`). A clone on such a disk
    keeps one file for the two mirrors of a remote that holds both names, and which of the two commits it reads
    as the floor of `PLN` is git's to say, not Tessera's. No ref Tessera writes is in this case (ADR-2.2):
    only a ref pushed by hand is. AC-130's stray name therefore differs from every prefix of its fixture by more
    than case, and the criterion holds on every disk.
    - **What breaks if this is wrong.** Promised as ignored on every disk, the rule is false on Windows and macOS,
      where git cannot hold the two names apart, and its criterion states a property no build can have there. Read
      under case folding instead, `pln` would be taken for the floor of `PLN` on every disk, and the stray ref this
      rule ignores would stop that prefix's purges, convergence and mints everywhere, for a ref the guide already
      forbids writing by hand.
    - **Not closed.** On a clone whose disk folds case, a hand-pushed ref that differs only in case from a floor on
      a remote that holds both can leave that floor unread, and its numbers open to a Registry declared there under
      the prefix. The guide's rule that no ref under `refs/tessera/` is written by hand is what covers it.
  - **Why ignored, when a floor ref holding no floor commit is refused.** `refs/tessera/floor/PLN` is a claim
    about a prefix a Registry can declare: a commit there that is no floor of `PLN` would drop a guarantee without
    a word, so every command that writes under `PLN` refuses it `E-ALLOC-REGRESSION` (*A floor ref holding no floor
    commit*, below). A name no prefix can have claims nothing: no Registry can declare it, so no number can be
    granted under it, and reading or refusing it protects no number.
  - **What breaks if this is wrong.** Refused, one stray ref on the remote, pushed by hand or by a later build
    whose prefixes are wider, stops every purge of every Registry, and this build has no command that removes
    it but `setup clear`. Ignored, a floor pushed by hand under a misspelt name guards nothing, and nothing says
    so: the guide's rule that no ref under `refs/tessera/` is written by hand is what covers it.
- **A floor ref holding no floor commit** (decided and built on 2026-12-13). A ref `refs/tessera/floor/<PREFIX>`,
  its name a prefix, holds no floor commit of that prefix when its commit is no floor commit (`ledger.read_floor`
  finds no `prefix` or no decimal `counter`) or its `prefix` file names another prefix. The refusal follows the
  claim, prefix by prefix:
  - **Every command that would write under that prefix refuses** `E-ALLOC-REGRESSION` at that ref, and writes
    nothing: the convergence of a Registry that declares the prefix or whose Ledger records it (refused as
    convergence refuses one Registry, the others converging), a mint, an adoption, the grants of `sync` and of
    `draft stop`, and a purge that writes that prefix's floor; each command's `--plan` refuses as its act does.
    The fetch reads it too, only when it would otherwise refuse a mark: a floor it cannot read may be the one that
    recorded the mark's purge, so the fetch refuses at that ref, the first in ref order, in place of the mark's
    own refusal. The lines:

    ```
    tessr: error[E-ALLOC-REGRESSION]: refs/tessera/floor/PLN: the floor ref does not hold a floor commit; expected a floor commit whose `prefix` file names PLN, found <commit>.
      next: restore refs/tessera/floor/PLN to the last floor commit of its prefix, by a push
    ```
  - **A command that writes nothing under that prefix answers as if the ref were absent**, and prints one notice
    per such ref, on standard output, after its answer, its exit code unchanged: `tessr check`, `tessr status`,
    `tessr setup horizon`, and every command above when it writes under other prefixes only. A purge of a Registry
    whose prefixes are others does not refuse, and that ref is no input of its plan or its digest.

    ```
    tessr: notice[floor]: refs/tessera/floor/PLN holds <commit>, which is no floor commit of PLN: every write under PLN is refused until it is restored
    ```
  - **Why the writers refuse.** Read as absent by a writer, the ref drops its guarantee without a word: a Registry
    declared again under `PLN` converges at `counter_start − 1` and grants `PLN-1` onwards, ids the purged
    Registry granted, and an adoption accepts a file numbered at or below the lost floor.
  - **Why the readers do not.** `tessr check` is the gate of every pull request. A ref under `refs/tessera/` is
    no part of any tree, so no pull request can cause or repair it, and a refusing check would fail every one of
    them until someone pushes a ref. Every number under the prefix is refused at its writer, so a reader's answer
    read without that floor can never become a number granted twice.
  - **Why prefix by prefix.** A floor is a claim about one prefix. Refused by every command, one ref pushed by
    hand stops the mints of every Registry, the harm the rule on names that are no prefix already refuses.
  - **What breaks if this is wrong.** Skipped by the writers, a ref pushed by hand reopens
    every number the floor held, with no word. Refused everywhere, it stops every check and every mint of the
    repository, for a state only a push under `refs/tessera/` repairs.
  - **The test that proves it.** AC-130.
- **A floor binds an existing Ledger too.** A declared Registry whose
  Ledger already exists and takes a prefix its `prefixes` record lacks, while a floor holds that prefix,
  is refused by convergence and every side effect (`E-CONVERGE-PREFIX`, naming
  `refs/tessera/floor/<PREFIX>` and its counter), unless the Ledger has granted no number (its counter
  is `counter_start − 1` and it has no row), in which case the commit that records the prefix also
  raises its counter to the floor. Raising a Ledger that has granted numbers would not help: its own
  numbers 1 to its counter would read `<PREFIX>-1` onwards, ids the purged Registry already granted.
  The way out is another prefix, or a move of the horizon past the purge (ADR-6.2), which `E-CONVERGE-PREFIX`'s
  `next:` names when the floor records the commit its purge read.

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
- **A move of the horizon past a purge breaks never-twice on purpose** (RUL-158): the next Registry of that prefix
  starts at its `counter_start`, so an old id outside the repository now points at a different document (an old
  branch, a ticket, another repository). It is the one act in Tessera that may grant a number twice, and only by a
  reviewed commit whose notices name every id it frees.
- **A purge deletes history for good**: the Ledger's rows, locators, confirmations and reset epochs
  are unreachable from any ref once purged (git may still hold the objects until it collects them);
  only the floor survives. A purged Registry's numbers are never granted again, unless the horizon moves past the
  purge.
- **Purging a Ledger that granted no number frees nothing and guards nothing**: it needs no prefix,
  writes no floor, and leaves a floor an earlier purge wrote untouched.
- **A floor ref deleted by hand** re-opens the purged numbers, as a deleted Ledger ref did before;
  hosts cannot protect it, so it is a stated limit, as for every ref under `refs/tessera/`.
- **Non-goals**: no other red button (a single-entry release, an undo of `fix confirm`) until evidence
  shows the need; no undo of a reset or of a purge. A retirement, of an Entry or of a name, and a name's release
  are undone only by `tessr ledger restore` (ADR-34.2.3): it returns the Entry or the name to the holder the Ledger
  always recorded, never to another, by one Ledger commit that records it. Drafted, the reviewed commit that lands its
  line confirms it; with `--now` it is a red button, its plan printed, then applied with the plan's digest and the
  Registry's key typed. The way back from a purge while a clone holds
  its head is decided in ADR-34.2.6 (built on 2026-11-27).

## 5. Alternatives rejected

- **A `--only <id>…` subset of the releasable rows.** A selection surface no evidence asks for yet.
- **Release nothing** (reset as a reconciler only). A bad unnumbered adoption would stay permanent.
- **Resolve a released id as a tombstone.** It hides that the document lives on under another id.
- **Interactive confirmation only.**
- **Reset handles only bad adoptions**, lost histories keeping the hand-made push.
- **A purge that deletes everything, leaving no floor, by default.** A re-declared Registry of the same
  prefix would start at 1, and every Citation of an old id kept anywhere (an old branch, a ticket,
  another repository) would silently resolve to a different document: the one defect Tessera exists to
  prevent. A restart from 1 is a move of the horizon past the purge instead (RUL-158).
- **A floor for a Ledger that granted no number** (a floor at its counter, as for any Ledger). It guards
  no granted number, refuses a later prefix switch of a Ledger that has granted numbers
  (`E-CONVERGE-PREFIX`) for no reason.
- **A prefix typed by the human (`--prefix <P>`) for a Ledger that granted numbers and records none.**
  Nothing could check it, and a floor written under a wrong prefix guards nothing while the right one
  re-opens. Reading the prefix from the declarations in the default branch's history was rejected too: it
  is new machinery for a state that only a Ledger older than the `prefixes` record can be in.
- **A purge of a declared Registry.** Its entries would lose their numbers while their files still
  state them; `ledger reset` is the button for a declared Registry, a purge comes after a withdrawal.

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
- AC-130 — Purging a Registry's history
- AC-132 — A prefix switch never reaches a granted number
- AC-133 — A Ledger that granted no number purges with nothing to keep
- AC-354 — tessr setup clear removes what Tessera installed, plan first and idempotent, and a reinstall starts from the newest horizon ever declared, reopening no number
- AC-461 — A clear records each prefix's counter in its witness, and a reinstall grants above it
- AC-462 — A clear deletes the ledgers only once the Default branch declares no Registry
- AC-620 — A clear or a purge is refused once the Default branch has moved past its plan, in Local mode up to the deletion itself, and a Ledger deleted under a declaration comes back
- AC-622 — A purge, a clear and a reset change nothing while the remote's default branch is another than the one the clone records
- AC-624 — A reset never starts below counter_start, and its plan never lists as released a number that an earlier reset released
- AC-637 — A reset judges by the commit the remote's default branch stands at, and a landing after that read voids its apply
