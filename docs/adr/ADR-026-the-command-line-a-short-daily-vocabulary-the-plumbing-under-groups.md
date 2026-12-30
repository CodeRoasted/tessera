# ADR-26 — The command line: a short daily vocabulary, the plumbing under groups

## 1. Context

`tessr -h` lists 29 top-level commands under seven headings, and their help texts declare 51 distinct options and
operands, 140 counted command by command (`--json` and `--color` on almost every one), on 2026-11-13. A
user who wants to number a document and cite it meets, on the same screen, the engine, the Derived index, the MCP and
LSP doors, the fetch of the ledgers, two red buttons and three rewriters. Three commands exist only to show the
clone's view of the ledgers (`kinds`, `list`, `fetch`). Four preview shapes coexist: `--plan` alone; `--plan |
--apply`, one required; `--plan` then `--digest`; `--plan`, then a typed key and `--digest`. And every `next:` that
meets a number above the clone's Ledger view sends the user to a separate fetch, then back to the command they ran.

No release existed when these names were decided, so no installed base held the former ones: a rename keeps no alias.

## 2. Decision

### 2.1. The surface

Sixteen top-level words. Five of them hold subcommands; `fix` also acts alone (section 2.5).

| New | Replaces |
|---|---|
| `tessr init [--preset <name>]` | `init` (the draft), then `validate`, `converge` and `hooks install`, run as one chain (section 2.3) |
| `tessr setup declare <path> [--key <key>] [--prefix <PREFIX>] [--title <title>] [--plan]` | the Registry tables written by hand from UG-2.1 (section 2.19) |
| `tessr setup detect [<registry>…] [--plan]` | `detect (--plan \| --apply)` |
| `tessr setup validate [--worktree]` | `validate` |
| `tessr setup converge [--plan]` | `converge` |
| `tessr setup hooks` | `hooks install` |
| `tessr setup agents` | `init --agents` |
| `tessr status [<registry> [--tree <tree>] [--offset <n>] [--verbose]]` | `status`, `list <registry>`, `kinds` (section 2.4) |
| `tessr sync [--plan]` | `fetch`, and `sync [--plan \| --digest <hex>]` (section 2.7) |
| `tessr mint`, `retire`, `adopt`, `relink` | the same; `adopt --staged-if-policy` leaves (section 2.6) |
| `tessr check`, `brief`, `resolve` | the same, each with `[--verbose]` (section 2.20); `check --fix-plan` leaves (section 2.5) |
| `tessr fix [--plan]` | `check --fix-plan` |
| `tessr fix renumber <from>=<to>… [--plan]` | `renumber (--plan \| --apply) [<from>=<to>…]` |
| `tessr fix confirm <address>… [--plan]` | `confirm` |
| `tessr fix name [<old> <new>] [--plan]` | `readdress (--plan \| --apply)` |
| `tessr registry move <registry> --path <path> [--template <t>] [--plan]` | `move (--plan \| --apply)` |
| `tessr registry migrate <registry> [--plan]` | `migrate (--plan \| --apply)` |
| `tessr ledger reset …`, `tessr ledger purge …` | `reset`, `purge`, their typed confirmation unchanged |
| `tessr system mcp`, `lsp`, `hint`, `engine status\|stop` | `mcp`, `lsp`, `hint`, `engine` |
| `tessr system index rebuild` | `index --rebuild` |
| `tessr system fetch [--plan]` | `fetch`, for CI and scripts (section 2.7) |
| `tessr system pre-commit` | `hooks run` |
| `tessr system completion <shell>`, `tessr system complete -- <word>…` | nothing: shell completion (ADR-31) |
| `tessr help [--all \| <command>…]` | `tessr -h` |

Every other word in a command's place is refused as an unknown word is (section 2.11).

*Amended* (built on 2026-11-20; RUL-167.6): a seventeenth word, `tessr explain [<word>]`.

*Amended* on 2026-12-06 (RUL-198): a top-level word, `tessr find [<registry>] …`
(ADR-36.2.3), listed in the short help under "Every day", after `brief`. It is a read, with `--tree`,
`--json` and the stamp of every read (section 2.20). It writes nothing, so its `--plan` previews a read: what a query
may filter on and what each filter leaves, with no text.

### 2.2. Help

- **`tessr`, `tessr -h`, `tessr --help` and `tessr help`** print the short help on standard output and exit 0, in
  fixed bytes at any terminal width; on a terminal its headings are bold and its command names cyan (section
  2.15), and stripping that colour gives the fixed bytes:

  ```
  usage: tessr <command> [<arguments>]

  Tessera keeps numbered, cross-referenced documents coherent, for people and
  agents: no two branches get the same id, and tessr check refuses a citation
  that leads nowhere. It reads its configuration, .tessera/registries.toml,
  from the default branch: a change to it takes effect once it lands there.

  Start a repository:
    init       set up this repository: configuration, ledgers, commit hook
    setup      declare, detect, validate, converge, hooks, agents, horizon, clear

  Every day:
    mint       take the next number and write the entry's file, or declare a name
    check      find what is broken: files with no number, citations to nowhere
    fix        repair what check finds, or: renumber, confirm, name
    brief      everything the repository declares about an address or a name
    find       search one registry by words, each hit in its entry
    status     the registries and their counters, or one registry's entries
    explain    what a word or an error code in tessr's output means

  Now and then:
    sync       fetch, give drafts their numbers, rewrite citations that moved
    retire     end an entry; its number is never given to another
    adopt      give existing files a number, in place, without changing them
    relink     tie a file moved and edited in one step back to its number
    resolve    the file and the lines one address points to
    draft      draft every act of a branch, shared only once validated
    registry   move a registry's files, or migrate them to a new form
    ledger     reset, purge or restore a ledger, once you type the registry's key
    kb         export one view of the knowledge base at a commit, or print a file
    system     what editors, agents, shells, the commit hook and CI run

  tessr help --all lists every command; tessr <command> -h describes one.
  tessr explain cases lists the questions users ask, by situation;
  tessr explain UC-3.3 prints one answer.
  ```

  *Amended* on 2026-12-04, from a newcomer's run (ADR-32.2.7): "Every day" listed eleven commands; it lists the six a
  day uses, `mint`, `check`, `fix`, `brief`, `status` and `explain`, and `sync`, `retire`, `adopt`, `relink` and
  `resolve` lead "Now and then".

  *Amended* on 2026-12-05, from a plain-language review of the printed output: `ledger`'s line says what its three
  actions do and what they ask, "reset, purge or restore a ledger, once you type the registry's key", where "red
  buttons, applied once you type its key" named a word `tessr explain` does not answer, and its "its key" had no noun
  to refer to.
  `ledger reset -h` and `ledger purge -h` no longer open on "A red button:", `ledger reset -h` adds "A reset cannot be
  undone." (UC-6.12), and `ledger restore -h` says that with `--now` it "writes the ledger at once".

  *Amended* on 2026-12-14 (ADR-36.2.3, ADR-30.2.8; decided): `find` joins "Every day", after `brief`, the read it
  stands beside; `kb` joins "Now and then", before `system`, since a view is exported on a release, not every day.
  `tessr kb`, alone, prints its own help as the other words that hold subcommands do.

- **`tessr help --all`** prints the same text with, under each word that holds subcommands, one line per
  subcommand, indented four spaces, its name padded to 10 characters, then two spaces and the description its own
  `-h` prints. `--all` takes no command word: `tessr help --all fix` is refused `E-CLI-USAGE`, since `tessr fix -h`
  already lists what `fix` holds. No line is longer than 79 characters.
- **Two name widths.** A top-level command's name is padded to 9 characters, the width of `registry` and a space; a
  subcommand's or an action's name, in `help --all` and in every `actions:` section, to 10, the width of
  `pre-commit`. One width of 10 everywhere would push the line of `mint` to 80 characters.
- **A word that holds subcommands, given alone** (`tessr setup`, `tessr registry`, `tessr ledger`, `tessr kb`, `tessr
  system`, `tessr system engine`, `tessr system index`) prints its own help, which lists its subcommands, on standard
  output, and exits 0. `tessr fix` alone is a command (section 2.5): `tessr fix -h` lists its subcommands.
- **`tessr help <command>…`** prints exactly what `tessr <command>… -h` prints.
- *Amended* (RUL-167.6, RUL-169.4, RUL-169.5): the short help's opening paragraph says the configuration is read
  from the default branch (built on 2026-11-18, the text above). Built on 2026-11-20: it lists `explain` under "Every
  day", and every command's help ends with its description paragraph, its `examples:`, read from the installed
  package, and its `see:` line, both headings lowercase.

### 2.3. `init` and `setup`

- **`tessr init` runs the chain, in this order, and stops at the first step that refuses**, with that step's exit
  code and its `next:`. Each step prints what its own command prints.
  1. **Draft.** When the working tree holds no `.tessera/registries.toml`, write it (section 2.14), then
     stop with exit 0 and a `next:` naming the commit, its landing on the default branch, and `tessr init` again.
     The configuration is read from the default branch (ADR-1), so no later step can run before that landing. Run on
     the default branch, the commit lands it in Local mode, and its push does with a remote. Run on another branch or
     a detached `HEAD`, a commit lands only there, so the `next:` names its landing on the default branch: a merge or
     a pull request with a remote, a merge or a cherry-pick in Local mode. The commit is named only while `git add
     .tessera` has a change to stage; once the configuration is committed on the branch checked out, the `next:` is
     its landing alone, since a `git commit` with nothing to commit fails, and every command after it with it.
     `--preset` when the file exists is refused: init never overwrites a configuration. Without `--preset`, a file
     already there is kept, and the draft prints `unchanged .tessera/registries.toml`, the line `tessr setup hooks`
     and `tessr setup agents` print for a file they leave as it is.
  2. **Validate** the default branch's configuration (`tessr setup validate`). A default branch that holds none stops
     the chain, exit 1, with the draft's `next:` for the branch checked out and `.tessera` as they stand. In Local
     mode the default branch is a branch of the repository itself, so one with no commit yet holds none and stops the
     chain the same way. With a remote, the default branch is read from the clone's record of the remote; a record
     that is absent or names a branch the clone does not hold is no empty branch but a stale view, refused as every
     command that reads the Desired state refuses it, with its own `next:` (UG-1.4).
     - *Amended* (built on 2026-11-24; AC-421): **a remote cloned empty is no stale view.** When the clone records
       no ref at all under `refs/remotes/<remote>/`, as `git clone` of a repository just created on a host leaves
       it, the remote is empty as last fetched: its default branch is the branch `HEAD` names, with no commit yet
       (ADR-8.2), and every command reads it so, the draft and step 2 included. Its push records no remote HEAD,
       so the landing adds the record after it: on that branch `main`, `git add .tessera/registries.toml <document>…
       && git commit -m "Declare Tessera registries" -- .tessera/registries.toml <document>… && git push origin main &&
       git remote set-head origin --auto && tessr init`, and `git push origin main && git remote set-head origin --auto
       && tessr init` once committed; on another branch, or a detached `HEAD`, the chain refuses as for a stale view. A
       record absent while the clone records some ref of that remote stays a stale view. **What breaks if this is
       wrong:** the commonest first contact, a repository created on a host and cloned, stopped `E-CONFIG-SOURCE` with
       the `next:` `git fetch origin && git remote set-head origin --auto`, which git refuses on an empty remote,
       `Cannot determine remote HEAD`, so every `tessr init` printed the same line again. Whether a remote the clone
       holds no ref of is empty is the remote's answer, never the clone's (below).
     - *Amended* (built on 2026-11-25; AC-421): **a remote the clone holds no ref of is asked, never presumed
       empty.** No local trace tells an empty remote from one never fetched, nor from one a teammate pushed to
       after the clone: `branch.<name>.remote`, which `git clone` writes and `git remote add` does not, proves
       only what the remote held when the clone was made. So while the clone holds no ref under
       `refs/remotes/<remote>/`, every command that locates the default branch, the commit hook included, asks the
       remote once, `git ls-remote --symref <remote> HEAD 'refs/heads/*'`, within the bound of check's fetch
       (ADR-33.2.3), and reads its answer:
       - **No branch:** the remote is empty, and the rule above holds: its default branch is the branch `HEAD`
         names, with no commit yet, and the landing is the push, then `git remote set-head <remote> --auto`.
       - **Some branch:** the clone has not fetched it. Each command refuses `E-CONFIG-SOURCE` at
         `refs/remotes/<remote>/HEAD`, `the clone holds no ref of remote <remote>, which holds branches: fetch it
         before Tessera reads its default branch`, `next: git fetch <remote> && git remote set-head <remote> --auto
         && tessr init`; `init` writes no file.
       - **No answer** (no network, no access): each command refuses `E-CONFIG-SOURCE` at the same place, git's
         words quoted, `next: git fetch <remote>`, which states git's own reason and records the remote once it
         answers.
         - *Amended* (built on 2026-11-25; AC-421): **the commit hook does not block a clone made empty and
           offline.** When the remote does not answer, the clone holds no ref of it, and the branch `HEAD` names
           records it as its upstream, `branch.<name>.remote` set to it as `git clone` sets it, the commit hook,
           `pre-commit` and `pre-merge-commit`, reads the remote as it was when cloned, empty: its default branch is
           that branch, with no commit yet. It judges the commit by that reading, so an unrelated commit passes and a
           commit staging the configuration is judged by its own (ADR-8.2), and it prints, whatever its verdict,
           `tessr: notice[config]: <remote> does not answer and this clone holds no ref of it: the hook reads it as
           empty, as it was when this clone was made, so a configuration landed there since is not seen`, then
           `  next: once <remote> answers, record it: git fetch <remote>`. Every other command keeps the refusal
           above, and a repository whose branch records no such upstream, as `git remote add` leaves it, keeps it in
           the hook too: a remote added and never fetched, a hosted one created with a README among them, is never
           presumed empty. **What breaks if
           this is wrong:** asked and silent, the remote refused every commit of a newcomer who cloned an empty
           repository, drafted, and went offline, and the refusal's `next:` failed offline too: `--no-verify` was
           the one way out. **Accepted:** a configuration a teammate landed on that remote while this clone was
           offline is not seen by the hook until the fetch; the notice says so on every such commit.

       Once a ref of the remote is in the clone, nothing is asked: a push or a fetch records one, so the network
       read lasts only from `git remote add` or an empty clone to the first push or fetch.
     - *Amended* (built on 2026-11-25; AC-421): **the draft's line integrates the default branch first.** On the
       default branch, when `<remote>/<branch>` exists and is no ancestor of `HEAD`, the draft's `next:` begins
       with its merge, so the push that follows is a fast-forward: `git merge --no-edit <remote>/<branch> && `,
       with `--allow-unrelated-histories` after `--no-edit` when `HEAD` has commits and no merge base with it, as a
       local repository of documents meets a hosted repository created with a README. A merge keeps every
       document and every commit of both sides and rewrites none; a rebase would replay each local commit, rewrite
       their ids and stop once per conflicting commit, so it is not proposed. A conflict, two `README.md` say,
       stops the line at git's own message; once the user commits the resolution, `tessr init` prints the rest of
       the line. On an unborn branch the merge takes the remote's commit as its first. In Local mode, and with no
       `<remote>/<branch>`, the line is unchanged. **What breaks if this is wrong:** read as empty, a remote
       added and never fetched, or one a teammate pushed to after an empty clone, got the push; git refused it,
       `fetch first`, and its advice, `git pull`, refused to merge unrelated histories: no printed line got the
       newcomer out of the commonest hosted start. **Accepted:** while no ref of the remote is in the clone, each
       command, the commit hook included, makes one network read, and offline it refuses; the state lasts until the
       first push or fetch.
  3. **Converge** (`tessr setup converge`), its `next:` held back to the end of the chain. Where a Ledger is
     missing, it asks at a terminal. On any answer but `y`, or with no terminal, the Registry waits: the step converges
     the others, prints ADR-2.2's refusal as `notice[ledger]`, and the chain goes on and exits 0 (AC-627).
  4. **Hooks** (`tessr setup hooks`): the four hooks of section 2.18.

  A step already satisfied does nothing and says so, so `tessr init` run twice is harmless. After the last step,
  when the files `tessr setup agents` writes are absent or differ from what this build writes, the last two lines
  are `for coding agents: instructions, skills and the Claude Code plugin`, then `next: tessr setup agents`
  (amended on 2026-11-14). While `.gitattributes` is not committed as the convergence wrote it,
  the last line is instead that step's `next:`, its commit (section 2.18), and the run after its landing names `tessr
  setup agents`. What a `next:` says of its command stands before it, never after
  it, so the line runs as pasted whole: a gloss in parentheses after the command is a shell syntax error.
- **The hooks come before the landing** (built on 2026-11-24; AC-421). Whenever the chain stops because the default
  branch, as last fetched, holds no configuration, at step 1 or at step 2, it runs step 4 before it stops, and
  prints that step's lines before the `next:`. The commit the `next:` names is then judged by the commit hook
  (ADR-8.2), whether the user pastes the line or types the commit, and a commit that holds no configuration passes
  the hook with nothing printed (ADR-8.2). `tessr setup declare`, when it creates the configuration file, installs
  the hooks the same way (section 2.19). Once the configuration has landed, step 4 is as above.
  - **A hook Tessera did not write is no refusal here**, nor anywhere (section 2.18). Step 4 keeps it, writes the
    other path when it may, and prints its `unchanged` line or its `notice[hook]` and that notice's `next:`, then
    the draft's `next:` last. The chain exits as it would with no hook there: 0 at step 1's stop, 1 at step 2's.
  - **`--json`** lists the step `hooks` after `draft`, its answer the one `tessr setup hooks --json` gives, `foreign`
    included. Its `next` is the draft's.
  - **What breaks if this is wrong:** with the hooks at step 4 alone, which runs only once the configuration has
    landed, the first configuration's commit is the one commit no hook judges. A configuration committed by hand or
    from an editor lands unjudged; step 2 then refuses it and stops the chain before step 4, so its repair lands
    unjudged too.
- **Every refusal before the first landing names step 2's line** (built on 2026-11-24; AC-421). A command refused
  `E-CONFIG-SOURCE` because the default branch, as last fetched, holds no configuration while the working tree holds
  one, `mint` (but a provisional mint), `sync`, `adopt`, `retire`, `status`, `setup converge` and `setup validate`
  included, keeps its code, location and message, and its `next:` is the line step 2 prints for the branch checked
  out and `.tessera` as they stand, the documents that section 2.24.2 adds included. With the remote `origin` and the
  default branch `main`:

  | Where, and `.tessera` | With a remote | In Local mode |
  |---|---|---|
  | on `main`, a change to stage | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr init` | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && tessr init` |
  | on `main`, committed | `git push origin main && tessr init` | none: the commit lands it |
  | on another branch or a detached `HEAD`, a change to stage | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml; then land that commit on main (merge or pull request), and set up this clone: git fetch origin && tessr init` | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml; then land that commit on main (merge or cherry-pick), and set up this clone: tessr init` |
  | on another branch or a detached `HEAD`, committed | `land the commit of .tessera on main (merge or pull request), and set up this clone: git fetch origin && tessr init` | `land the commit of .tessera on main (merge or cherry-pick), and set up this clone: tessr init` |

  The commit hook's `notice[config]` for the first configuration (ADR-8.2) prints the row the commit being made
  leaves: `.tessera` committed. The line ends with `tessr init`, never with the refused command: before the first
  landing no convergence has run, and the chain is what creates the ledgers and validates what landed. **What breaks
  if this is wrong:** `land .tessera/registries.toml on the default branch`, the line these commands printed, names
  no command to run, and a line per command would give one state as many routes as there are commands.
- *Amended* on 2026-12-07 (RUL-200): **the two rows off the Default branch are lines of
  section 2.24.7's grammar, and their words name what `tessr init` does.** The rows read as the table above writes
  them. After a command line, `, then ` reads `; then `, and the command the landing leads to follows `: `, as row 1
  of section 2.24.7's table of 2026-11-27 rules every landing line. The words before that `: ` are `set up this
  clone`, which say what `tessr init` does there, whichever command printed the line. The line built says `and run it
  again`, true of `tessr init` alone: `tessr setup declare`, the commit hook, and every command refused
  `E-CONFIG-SOURCE` print the same line, and none of them is the command it names.
  - **What breaks if this is wrong.** Written with `, then git fetch …`, the line is refused by AC-467's judge as a
    command in its prose: its one clause opens with a command word and goes on in words, so it is no command line,
    and nothing pastes. Written `run it again`, the words a reader refused `tessr mint` reads name the mint, and the
    command after them is `tessr init`: an agent that trusts the words re-runs the mint, refused again until the
    chain has run.
- *Amended* on 2026-12-06 (RUL-200): **a declaration's line is that line too, and `init`
  names what is left to adopt.**
  - **One order before the first landing.** While the Default branch, as last fetched, holds no configuration, the
    `next:` of `tessr setup declare` is the row of the table above for the branch checked out, with the `git add`
    operands of section 2.19: `.tessera/registries.toml`, then the documents that the declaration brings, those of a
    Registry that brings one with no number landed first.
    On `main` with a remote it is `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" --
    .tessera/registries.toml && git push origin main && tessr init`. It names no adoption. The declaration, the commit
    hook's `notice[config]`, the draft and every refusal then end on one command.
  - **`init` reports the documents that have no number.** After step 3, the chain reads the Default branch's commit
    for the candidates no Ledger row resolves to, the files `tessr check --tree default` refuses
    `E-ENTRY-UNREGISTERED`. For each Registry that holds one, in key order, it prints `not adopted: <n> files of
    <path> are not numbered (<first> …); if they are not records, declare candidates = "named"`, and `1 file of
    <path> is not numbered (<file>); if it is not a record, …` for one. Its last line is then `next: tessr adopt
    <path>… --plan; then, once adopted: tessr init`, the paths in that order.
  - **The order of the last line.** The commit of `.gitattributes` comes first, as above, then the adoption, then
    `tessr setup agents`. `--json` gives the same `next`, and the answer of the step `converge` lists the files under
    `unregistered`, each `{"registry", "path"}`. `next` is null only when no such file remains and the agents' files
    are as this build writes them, so null keeps its one meaning.
  - **`init` grants no number to a file that states none.** The first convergence adopts the files whose names state
    a number (ADR-5.2): it grants what the documents already say. A file that states none takes a new number, for
    good, so its adoption is named by its plan (section 2.21).
  - **Once a configuration has landed**, a further declaration's line is section 2.21's: it starts the Ledger with
    `tessr setup converge`, ends on the plan of its adoption, and on `tessr init` after it in a clone with no hook.
  - **What breaks if this is wrong.** On a fixture of 2026-12-06, a folder of two numbered documents and one that
    states no number, with a remote and no configuration landed, `tessr setup declare` prints `… && git push origin
    main && tessr adopt docs/specs --plan; then, once adopted: tessr init`, and the commit that line names prints
    `next: git push origin main && tessr init`: two orders for one state, seconds apart. Both orders reach the same
    Ledger, three entries bound to the same three files, so neither order is a constraint. After the second, `init`
    ends `next: tessr setup agents`, and once the agents' files are written `tessr init --json` answers `"next":
    null`, while `tessr check --tree default` refuses the third document `E-ENTRY-UNREGISTERED`: a set-up reported
    complete over a tree the gate refuses.
    - **With the adoption added to the hook's line**, the two lines agree, and a user who types `tessr init`, the
      command every other line names, still ends in that state. The line would also name an adoption where every
      file is numbered and the first convergence leaves nothing to adopt, as in four of the five public repositories
      adopted on 2026-12-06. In the fifth, rust-lang/rfcs, `init` ended `next: tessr setup agents` with nine files
      unregistered.
    - **With the declaration's line made conditional**, the lines agree only where no file is unnumbered, and the
      condition is read from the working tree at the declaration, which the commit that lands need not match.
    - **With `init` adopting such files**, each takes a number for good with no plan read. On rust-lang/rfcs as
      adopted that day, nine annexes of one record would have taken `RFC-4017` to `RFC-4025`. A second run of `init`
      would number whatever unnumbered file had landed since, so the chain would no longer be harmless to run twice.
  - **When built:** the clauses of AC-299 and AC-318 that state a declaration's line while the Default branch holds
    no configuration are restated to this line, with section 2.21's table, row 2, and the guide's first chapters.
    AC-519 holds the test.
- **`tessr init --json` answers the chain, not its last step.** `steps` lists each step that ran, in order, each
  `{"step", "answer"}` with the answer its own command gives; a draft that kept the file answers `{"drafted": false,
  "path"}`. A step that refuses adds `refused`, that step's name, then `error` and `exit` as every refusal carries
  them, and no `next`: the refusal's own `next` is the one to run. The steps before it changed what they changed, so
  the answer is never a bare refusal. Otherwise `next` is the `next:` the text prints last: the draft's when the
  draft ends the chain, the convergence's after the last step when it names one, else `tessr setup agents` when its
  files are absent or differ, and null once
  nothing is left to run. Null has that one meaning, so a script or an agent reads one field to know whether the
  set-up is complete.
- **`tessr setup <step>`** runs one step alone: `declare` (section 2.19), `detect`, `validate`, `converge`, `hooks`,
  `agents`.
- **`init --agents` becomes `tessr setup agents`, outside the chain.** It writes files the user owns and commits
  (`AGENTS.md`, `CLAUDE.md`, `llms.txt`, `.claude/`), and its bytes depend on the build, so it is redone at every
  upgrade: a redo step by nature, and one a user opts into. The chain writes only what the gate needs.
- **`converge` is a setup step, never a `ledger` subcommand.** It is idempotent, safe and part of every set-up;
  `ledger` holds nothing but the red buttons of a Ledger, so that the word means "a typed key follows"; `setup clear`,
  the one red button that is no Ledger's, sits with the acts it undoes (section 2.22).

### 2.4. `status`

- **`tessr status`** prints what it prints today.
  - *Amended* (RUL-168): and, when `citations.debt` lists a file, its `debt:` line (section 2.25).
  - *Amended* (decided on 2026-12-02, built; RUL-189): and, in every tree, its `drafting:` line, which says whether
    the tree drafts every act and by what (ADR-34.2.11.7).
- **`tessr status <registry>`** prints the Registry's line that `kinds` printed (lifetime, storage, counter, the
  counts by state, the address forms), then every number of the Registry as `list` printed it, with `--tree` and
  `--offset` as `list` takes them. `--tree` and `--offset` without a registry are refused `E-CLI-USAGE`.
  - *Amended* (built on 2026-11-24; AC-286): **a clone whose ledgers were never fetched says so.** With a remote, when
    no declared Registry's Ledger ref is in the clone, the test `check` reads as "the ledgers were not fetched"
    (UG-7.1), `tessr status` and `tessr status <registry>` print each such Registry's counter as `counter unknown
    (ledgers not fetched)` and no count of its numbers, list no number, and end with the `next:` below; `--json` gives
    `counter` null and `fetched` false. **What breaks if this is wrong:** a second clone reads an empty registry, stated
    as a fact, where it had only not fetched.
    - **Before the first convergence, `status` reads the projection**, as `check` does (ADR-8.2), and UGD-17.2 gives
      each line. In a repository of one Registry, a `next:` that named the fetch alone would lead back to itself.
      - **The fetch.** Run from the command line, `status` and `status <registry>` fetch the ledgers at most once, on
        `check`'s trigger (section 2.8): a declared Registry's Ledger is absent from the view and nothing shows the
        ledgers were fetched, the answer of the clone's last fetch included (ADR-22.2.5). An absent Ledger the
        projection does not decide, beside a present one, starts no fetch: every run would otherwise fetch until the
        item it names is fixed. When the fetch fails, the counter stays `unknown`, and the `next:` is `tessr system
        fetch && tessr status`, whose second command makes its own fetch.
      - **The counter.** A Registry whose Ledger is absent and of which this clone saw a head reads `-` (ADR-2.2, rule
        1), in Local mode too. Any other, the Global registry aside, whose Ledger is absent where the ledgers were
        fetched reads its projection's counter, and a line under the table says that no Ledger holds it yet (the Global
        registry's reads `-`); `--json` marks it `"projected": true`. Where the projection does not decide everything,
        the counter reads `-`, no number is listed, and the run ends with the `next:` of `check`'s `E-CHECK-LEDGER`. The
        exit code stays 0.
- **One answer, one coordinate.** `status <registry>` is served by one engine request, `POST /v1/registry`, a read,
  and carries one stamp: two requests could read two trees, and the header and the list would then describe
  different coordinates under one stamp. The MCP door does not call it: its `kinds` and `list` tools answer what it
  needs.
- **`--offset` is `list`'s**: the position of the first number listed, counted from 0, as the MCP door's `list` tool
  counts it. `--offset 2` starts at the third number. One position, one meaning, in every door.
- The engine rows that serve `kinds` and `list` stay, and the MCP door's `kinds` and `list` tools are unchanged: the
  MCP door is its own interface. The all-registries view of `kinds` leaves the command line.

### 2.5. `fix`

- **`tessr fix`** writes every rewrite of a finding whose `next:` names exactly one: the set the removed `check
  --fix-plan` planned, `E-CITE-STALE` to its proven Address, `E-CITE-PADDED` with no segment to the Address it resembles, and
  the `granted` field `E-SHAPE-FIELD` names. It judges the working tree, prints each file it wrote, then `fixed: <n>
  rewritten, <m> left (each offers a choice or no rewrite: tessr check lists them)`, the parenthesis only when `<m>` is not 0,
  then, when it wrote a file, `next: git add <each file it wrote>`, since `check --tree staged` and the commit hook
  judge the index until those files are staged (decided on 2026-11-29, from the third quickstart run), with each
  file whose change a rewrite follows and the index does not hold yet, as `sync`'s `next:` commits it (amended on
  2026-12-01: a section renamed in place and not staged left the index a Citation it cannot resolve),
  and exits 0 when `<m>` is 0, else 1. The parenthesis holds for every finding left: one whose `next:` offers a
  choice, and one whose `next:` names no rewrite of its text, as `E-CITE-UNKNOWN`'s. It plans no name rewrite: a name
  in prose carries grammar a rewrite can break, so `fix name` alone writes those.
  - **Run again, it changes no file** (AC-646): it compares the working tree with `HEAD`, never with what an
    earlier run left (ADR-6.2).
  - *Amended* (built on 2026-11-30; RUL-184): **`tessr fix [<path>…]` leaves debt files unless a path names them,
    and its `fixed:` line counts what it left in debt**: `fixed: <n> rewritten, <m> left (…)`, then `, <o> outside the
    paths (each has one rewrite: tessr check lists them)` when paths are given and `<o>` is not 0, then `, <d> left
    in debt (each has one rewrite: tessr check --debt lists them)` when `<d>` is not 0; it exits 0 when `<m>` and
    `<o>` are 0, else 1; its `next: git add` names the files it wrote, as with no path. The operand, the counts and
    the debt finding's `next:` are section 2.25.7's.
- **A rewrite onto a removed or retired Entry is withheld** (built on 2026-11-18; RUL-167.1): it is one of a choice,
  listed and never written, and `fix_plan.rewrites` marks each item `"planned"` (section 2.24.1).
- **`tessr fix --plan`** prints that diff and writes nothing, in `check --fix-plan`'s form, which `git apply`
  applies. `check --fix-plan` leaves: one verb repairs, and `check` only judges.
  - **The plan prints the plan, not the findings** (built on 2026-11-18; from the third dry run on a private documentation repository, where the
    plan reprinted 1 839 findings, 900 KB, around a diff of a few lines). `fix --plan` and `fix` print no finding: the
    diff or the files written, then the `fix:` or `fixed:` line, whose count of what is left and its `tessr check lists
    them` already name the rest. `--json` keeps `fix_plan` and drops `errors`, `ignored`, `unfinished` and
    `debt`.
    - **Its `not run:` line** names the arms that did not run, `not run: <arms> (tessr check says why)`: the reason was
      read from the dropped findings' codes (a shallow clone, a bump, a relocation, a declaration, a form change),
      and `tessr check` prints it.
    - **The rewrites a finding offers stay machine-readable** (built on 2026-11-18): `fix_plan` gains `rewrites`, one
      `{"location", "code", "rewrites"}` per finding that holds a rewrite, planned or one of a choice, in `check`'s
      order; a finding with none is not listed. No finding carries `rewrites` in `fix --json` any more.
- **`tessr fix renumber` takes one or more `<from>=<to>` pairs.** Its no-pair form, which rewrote every
  `E-CITE-STALE`, leaves: `tessr fix` does it, with the other single rewrites.
- **`fix` alone acts, though it holds subcommands.** The commonest repair a `next:` names is then two words,
  `tessr fix`, and the same rewrite no longer has two names (`renumber --apply` and `check --fix-plan`). `tessr fix
  -h` says so above its actions, so that a reader who meets a group that acts is told: `With no action, tessr fix
  writes every rewrite a finding's next: line names alone, and prints each file it wrote; --plan prints them as a
  diff and writes nothing. A finding that offers a choice is left to you: tessr check lists it.`
  - *Amended* (built on 2026-11-30; RUL-184): its usage line reads `tessr fix [<path>…] [--plan] [--json] [--color
    <when>]`, and the paragraph `With no action, tessr fix writes every rewrite a finding's next: line names alone,
    outside the files citations.debt lists, and prints each file it wrote; given paths, it writes inside the files
    they name alone, debt files included, a folder naming every file under it. --plan prints them as a diff and
    writes nothing. A finding that offers a choice is left to you: tessr check lists it.`
- **`tessr fix` is served by `POST /v1/fix`**, a side effect, and a read with `"plan": true` (and `"paths"`,
  RUL-184, section 2.25.7). The MCP door does not
  call it. The engine rows of `fix renumber`, `fix confirm` and `fix name` keep their names (`/v1/renumber`,
  `/v1/confirm`, `/v1/readdress`), as `registry move|migrate` keep `/v1/move` and `/v1/migrate`: a row names an
  operation of the engine's protocol, not a word of the command line, and renaming it would change the protocol
  reference for no reader.

### 2.6. `registry`, `ledger` and `system`

- **`tessr registry move|migrate`** take today's operands and options, `--apply` aside (section 2.9).
- **`tessr ledger reset|purge`** keep their flow byte for byte: alone, the plan, its digest and, on a terminal, the
  prompt for the typed key; `--confirm <registry> --digest <hex>` from a script; `--plan` the plan alone.
- **`tessr system`** holds what a program runs, never a person on an ordinary day: `mcp`, `lsp`, `hint`, `graph`
  (ADR-30.2.1), `engine status|stop`, `index rebuild`, `fetch`, `pre-commit`, `completion` and `complete`
  (ADR-31.2.1). `pre-commit` is the commit hook's whole behaviour,
  `hooks run` today, and it takes the hook's adoption with it: `adopt --staged-if-policy`, which only the hook
  calls, leaves the command line.
- **A door names itself by the command that starts it.** The notice `tessr system lsp` and `tessr system mcp` print
  on a terminal begins `tessr system lsp:` and `tessr system mcp:`, as every refusal's location names the command as
  typed. The door names (`lsp`, `mcp`, the `X-Tessera-Door` values) and the labels of the engine log stay as they
  are: they name a door, not a command, and no rename of a command moves them.

### 2.7. `sync` absorbs `fetch`

- **`tessr sync`** first fetches what `tessr fetch` fetched (the default branch, the ledgers, the reset witnesses and
  the floors, in one `git fetch --prune`, each Ledger head checked against the clone's high-water mark, ADR-2.2),
  then reads the configuration from the default branch as just fetched, then does what sync does today. It prints
  what `tessr system fetch` prints, its configuration line last, which names the configuration sync then reads, and
  then its own lines: with nothing to grant, rewrite or record, `nothing to sync`. In Local mode there is nothing to
  fetch, and it prints its own lines alone, as today: no fetch line and no configuration line.
- **`tessr sync --plan`** fetches, then previews, and writes no file of the tree, no index, no Ledger and no branch.
  The fetch moves only the clone's view of the remote (its fetched refs, the default branch's remote-tracking ref
  and the high-water marks), as `sync --plan` already does for the ledgers. It prints as `sync` does, its preview in
  place of its own lines.
  *Replaced* (built on 2026-11-18; RUL-167.4, RUL-167.8): `sync --plan` reads the remote and moves no ref (section 2.24.3).
- **`--json`.** `sync` and `sync --plan` answer their fields of today and two more: `"fetch"`, the object `tessr
  system fetch --json` answers without its `configuration`, `null` in Local mode; and `"configuration"`, the
  configuration sync read.
- **`sync --digest` leaves.** Sync prints each grant it makes. The digest guarded a reviewer's expectation of the
  ids, never the tree's integrity: every Citation sync rewrites follows the grant it made.
  *Replaced* by ADR-34.2.9: `tessr sync --digest <digest>` applies the plan it names, or refuses `E-SYNC-MOVED`.
- **`tessr system fetch [--plan]`** is `tessr fetch`, unchanged. The GitHub Action runs it (section 2.10): CI must
  fetch and never write (ADR-14), and `sync` writes.
- **Every `next:` that asks for a refresh names `tessr sync --plan`, never bare `tessr sync`.** A refresh must never
  grant: a draft is a choice the user made (ADR-2.2), and bare sync would make its number final as a side effect of
  following unrelated advice. `--plan` fetches and shows what sync would do, and the user then chooses.
  *Replaced* (built on 2026-11-18; RUL-167.8): a refresh names `tessr system fetch`, which fetches and never grants,
  since `sync --plan` no longer fetches (section 2.24.3).
- **The commit hook notices, never refuses for it, and fetches only as section 2.8 says.** `tessr system pre-commit` and
  `tessr check --tree staged` print one `notice[sync]` when the default branch, as last fetched, states a number above
  its Registry's Ledger view (the test `tessr status`'s view notice makes). `<n>` counts those numbers: each number once
  within its Registry, however many files state it, summed over the registries. The notice prints as the draft notice
  does, in two lines: `tessr: notice[sync]: <n> numbers on the default branch are above this clone's ledger view (tessr
  status lists them)`, `1 number … is` for one, then `  next: tessr sync --plan`. It changes no exit code and reads no
  network. `--json` holds `"sync": {"count": <n>}`, a key absent when no notice is printed.

### 2.8. The lazy fetch, and why equal stamps still mean equal answers

- **When.** `check`, `brief` and `resolve`, run from the command line, fetch the ledgers at most once, after a first
  judgement that holds a finding whose `next:` would name the refresh: a number above its Registry's Ledger view,
  as a Citation (`E-CITE-UNKNOWN`), as a candidate's stated number (`E-ENTRY-UNREGISTERED`), as the id or the
  successor that a drafted act names (`E-DRAFT-CONFLICT`, ADR-34.2.9) or as an Address asked for (`E-RESOLVE-UNKNOWN`),
  or a declared Registry with no Ledger in the view (`E-CHECK-LEDGER`). They then judge again, and answer the second
  judgement alone. With no finding, `check` fetches so where the view lacks the Ledger of a Global registry that the
Default branch declares, and `brief` where its answer holds the number of a name counted without it (ADR-23.2.6). A
staged tree never fetches for that, whoever judges it.
  - **A fetch that moves nothing is judged once** (built on 2026-11-17; from the measurement of the second dry run
    on a private documentation repository, where every `check` judged twice). When the fetch leaves every ledger, reset witness and floor ref of the
    view where the first judgement read it, the second judgement would read the same inputs and give the same
    verdicts. So the run judges nothing again: it answers the first judgement with the text of each finding whose
    `next:` or message depends on whether the ledgers were just fetched rewritten to the after-fetch form, the form
    `--fetched` gives, and the stamp ending ` (fetched by this run)`. Only a fetch that moves a ref judges again.
    The answer is the one the second judgement would give, so equal stamps still mean equal answers.
    `brief` and `resolve` refuse again in the after-fetch form, on what the first judgement read of the ledgers.
  - **A Ledger that rule 1 of ADR-2.2 refuses to read starts it too**, before any judgement
    (AC-628). The commit hook fetches there as for a Registry with no Ledger. So a Ledger repaired on the
    remote is read again by the next `check`, `resolve`, `brief` or commit, with nothing to run first. Every other
    read needs a fetch before it, by `tessr system fetch` or by git.
  - **The first judgement reads what the clone's last fetch answered** (ADR-22.2.5), in every run of this section, the
    commit hook included. So a Registry whose Ledger does not exist yet is judged from the files at once, and a team
    whose remote holds no Ledger makes one fetch each time its default branch moves, not one at each commit. Where that
    judgement still refuses for a number, or for a Registry with no Ledger, the run fetches as above, since the Ledger
    can have been started meanwhile.
    - **What it leaves.** Where a Ledger was started since and the default branch has not moved in the clone, a run that
      passes does not see it, as it does not see a number granted since. `tessr system fetch` ends that, and so does a
      pull that brings the ledgers. CI fetches before it judges.
- **No other finding starts it.** A finding the ignore list ignores (ADR-11.2) or `citations.debt`
  holds (section 2.25) starts no fetch, above the view or not: it stops no commit, and it would otherwise fetch
  at every run for as long as it is listed. Its message is its own at the stamp, as any finding's: `<id> is above
  this clone's view of the <key> ledger, last fetched at head <12 hex>` in a run that fetched nothing, and `<id>
  was never allocated, though the ledgers were just fetched` under `--fetched`, or when a refused finding of the
  same run started the fetch. An `ignored[…]` line takes no words of its own: one finding has one message at one
  stamp, ignored or refused, and the first says what this run knows, that it did not fetch.
- **Never.** In Local mode; with `--propose`; with `--fetched`; from the MCP door (read-only, ADR-12; decided and
  built on 2026-12-15: in a clone that never fetched its ledgers its read waits for the session's fetch instead,
  ADR-22.2.5); from the LSP door (a keystroke never reaches the network). The CLI client asks for the lazy fetch in its request, and the engine
  honours it from the CLI door alone. The staged tree (`--tree staged`, the commit's gate, whoever runs it, the
  pre-commit framework's entry included, and `tessr system pre-commit`) fetches as the proposal below says.
  - Proposed on 2026-12-01; decided on 2026-12-02 (RUL-187), and built on 2026-12-02: **the commit
    hook fetches as the command line does, only before it refuses a commit for numbers above the view.** It withdraws
    a guarantee this section gave, that no `git commit` reaches the network; a commit that passes still never does
    (RUL-187.2). With the lines of ADR-2.2 a pull brings the ledgers, and the hook passes offline on what was pulled. Three
    cases still cost the round `tessr system fetch && tessr check --tree staged --fetched` at a commit: an id granted
    since the clone's last fetch of any kind; a pull that named its own refspec, which brings no Ledger; and a typo'd id
    above the view, which no fetch brings, and which reads `was never allocated … correct the id` only under a fetch
    (section 2.24.7).
    - **The proposal.** `--tree staged` and `tessr system pre-commit` leave the list above. The hook's judgement then
      fetches the ledgers at most once, and only when every finding of its first judgement refuses for a number above
      the view or for a Registry with no Ledger in the view: a commit refused only for those (RUL-187.1), never one
      refused for anything else beside them. The fetch runs under the same 5 s deadline and the
      same 60 s pause, with git's prompts off, as for every git process Tessera starts. A commit that passes never
      fetches; offline, the answer and its stamp are today's.
    - **What a user loses.** Today a commit never waits on a remote. Under the proposal, a commit about to be refused
      for a number above the view waits for one fetch: 5 s at most, and once a minute at most while the remote does not
      answer.
    - **What a user gains.** The refused commit says, in one round, either nothing, because the id exists, or `correct
      the id`, because it does not.
    - **What breaks if it is adopted and wrong.** A remote that hangs costs 5 s on a commit that was refused anyway; a
      hook run where the network is forbidden fails soft, as it does offline.
    - **What breaks if it is not adopted.** Nothing is lost. The typo above the view, and the pull that named its
      refspec, keep the two-command round, which UG-1.1 teaches in its first hour.
    - **The argument for equal stamps** is the one below, unchanged: the staged tree's snapshot is the index, which
      point 2 already holds still across the fetch.
- **What it fetches.** The ledgers, the reset witnesses and the floors, as a mint fetches them: never the default
  branch, so the configuration and `--tree default` stay those the first judgement read. The fetch is atomic on the
  view (`git fetch --atomic`), checks each head against the high-water mark, and runs on the engine's serial queue,
  as every fetch does.
- **Offline, with no wait.** The fetch runs under a fixed deadline of 5 s, counted from the moment the run asks for it:
  the time it waits in the engine's queue, behind a side effect, counts. A fetch the queue has not started when the
  deadline passes is not run, and git runs for what remains of the 5 s. When the fetch fails or the deadline passes, the
  run answers the first judgement, with today's `next:` text and an unchanged stamp. After a fetch that a mark refuses,
  the run reads again by rule 1 of ADR-2.2. It ends on that fetch's `E-ALLOC-REGRESSION`, exit 1 (UG-20.1), where the
  rule reads nothing, or where a finding asks for a number above the refused Ledger. Else it answers, a rewound Ledger
  read at its mark (AC-628). The view keeps what the remote served, so a later run answers the same. Such a
  fetch did not fail, and opens no pause.
- **A pause after a failure.** After a lazy fetch that fails or passes its deadline, the engine attempts no lazy fetch
  for 60 s for a command of the same environment (ADR-3.2.2). Such a run in those 60 s answers exactly as a run whose
  fetch failed: the same output, the same stamp. The pause is held in the engine's memory, with no setting, so a stopped
  engine forgets it. `tessr sync` and `tessr system fetch` always fetch, since running one is asking for the network,
  and one that succeeds ends the pause. A lazy fetch that succeeds opens none, so online a run still fetches at most
  once. Without the pause an offline clone pays up to the 5 s deadline on every run that meets a number above the view;
  with it, at most once a minute.
- **The stamp.** The stamp's one line (section 2.20) ends with `ledgers <12 hex>`, the digest below, then ` (fetched by
  this run)` after a lazy fetch, ` (stated fetched)` under `--fetched`, where ADR-8.2 takes that statement, and `
  (fetched earlier)` where the view lacks a declared Ledger and the clone's last fetch answers for it. It is so for each
  command whose stamp holds that part: `check`, `brief`, `resolve` and `status <registry>`; `find`'s ends with the digest
  alone. `check` computes it from the heads its answer was judged at. Under `--verbose`, `check`'s `ledgers:` line becomes `ledgers: fetched by
  this run` after a lazy fetch, `ledgers: stated fetched (--fetched)` under `--fetched`, `ledgers: fetched earlier` in
  the third case, and stays `ledgers:` otherwise, the heads below it those the answer was judged at; `brief`, `resolve`
  and `status <registry>` end their block with one line, `ledgers: <12 hex>`, with the same words after it. The 12 hex
  digits are the first of the SHA-256 of one line `<key>\t<head>\n` per Ledger the configuration declares, in key order
  by bytes, `<head>` the full head the answer read, empty when the view holds none: two clones holding the same heads
  print the same digest.
- **`--json`.** `check` answers `"fetched"`: `"run"` after a lazy fetch, `"stated"` and `"earlier"` where the stamp says
  so, else `null`. `brief`, `resolve` and `status <registry>` answer `"ledger_digest"`, the 12 hex digits, and
  `"fetched"`, `"run"`, `"earlier"` or `null`. Every door answers these fields; the MCP door makes no lazy fetch, so it
  never answers `"run"`.
- **The argument.** Tessera's determinism is a property of the stamp, never of the command line: every answer is a
  function of the inputs its stamp names, so equal stamps mean equal answers. The command line never fixed the
  answer, since a mint or a fetch moves the Ledger view between two runs. The lazy fetch keeps the property because:
  1. it acts before any answer is given, and only on one input, the Ledger heads, which the stamp names after it;
  2. the second judgement reads the same tree snapshot and the same configuration as the first, and no branch is
     fetched. The stamp is computed from the bytes the judgements read, and the second judgement is answered only
     when the working tree, stamped again once the fetch ends, still has the first's stamp and the index still
     holds the entries the first read. A write to either while the fetch ran sends the run back to its first
     judgement, as a failed fetch does: the fetch adds no moment at which a write can reach an answer stamped
     before it. `resolve`, whose stamp names no tree, reads a file of the working tree when it first needs it, as
     every `resolve` does;
  3. the answer is exactly the answer of `--fetched` at those heads: the first judgement is discarded, never merged;
  4. the freshness the answer's `next:` lines depend on is named in the stamp, which closes a gap of the current
     build: `--fetched` changes those lines, and no stamp says it was given; `brief` and `resolve` read the
     ledgers, and their stamp names none;
  5. one fetch at most, atomic on the view, so the answer never mixes two moments of the remote;
  6. offline, the answer and the stamp are those of a run that never tried, so a failed fetch is invisible in the
     answer.

  What a lazy fetch brings depends on the remote at that moment, as a `git pull` before the run would: that is the
  input's provenance, and the stamp records the input.

  **What a stamp promises.** Equal stamps mean equal answers for runs that nothing writes into. A run reads the
  working tree and the index as a live file system, as git does: a write made while a judgement reads them, the
  stamp's own read included, can give an answer its stamp does not describe, a file's lines shown as written after
  the stamp among them. The stamp being taken from the judgement's own reads keeps that window as short as one
  judgement, and point 2 keeps the fetch out of it.

### 2.9. Two preview shapes

- **A command writes by default, and `--plan` previews**: it writes no file of the tree, no index, no Ledger and no
  branch, and prints what the write would do; it exits 0, except `fix --plan`, which exits as `check` judges the
  tree (section 2.5). `--apply` leaves every command: `setup detect`, `fix renumber`,
  `fix name`, `registry move` and `registry migrate` write without it.
- **A typed key confirms the red buttons only**: `ledger reset`, `ledger purge` and `setup clear` (section 2.22),
  whose key is the project's name. `sync --digest` takes
  no key (section 2.7).
- **No command keeps a required `--plan | --apply`.** That choice guarded a user who expected a preview and got a
  write. For the two commands that rewrite a whole Registry, `registry move` and `registry migrate`, the guard that
  matters is that git can undo the write exactly: each refuses `E-REWRITE-DIRTY`, writing nothing, when a file it
  would write, move or stage differs from `HEAD` in the index or the working tree, so `git restore` undoes any run of
  them. `fix`, `fix renumber` and `fix name` take no such guard: they are run mid-edit by design, and each rewrites
  Citation tokens only, which `git diff` shows one by one.
- **`registry migrate` never writes a file that holds an uncommitted change, a file that only lacks labels
  included.** Decided on 2026-11-26. Under a change of Document form, a document edited and not committed met two
  refusals that named each other: the commit hook refused its new heading `E-FORM-LABEL`, and `tessr registry migrate`
  refused to label it, `E-REWRITE-DIRTY`. The guard is not loosened for it. `git restore` after a migration of such a
  file would discard the user's own lines with the labels; a migration is one write over the whole Registry, the
  citations of its sections and `.tessera/moves`, never the labelling of one file; and a label written by hand records
  no `section` line, so it is no substitute for the migration on a heading that is cited.
- **The way out is an order of commits, which each refusal names.** Decided and built on 2026-11-26.
  1. A document's own changes are committed first, in a commit that leaves `.tessera/registries.toml` out. The hook
     judges that commit by the form the Default branch declares, so a heading with no label is not refused.
  2. `tessr registry migrate <key>` then labels every heading, the new ones with the others, and records each
     `section` line.
  3. The configuration change and the migration's rewrites are committed together.

  The `next:` lines, each one action:

  | Refusal | State | `next:` |
  |---|---|---|
  | `E-FORM-LABEL`, a heading lacks a required label, the Judged tree changing the form to one `registry migrate` rewrites | the file's bytes in the Judged tree are those of `HEAD` | `tessr registry migrate <key>` |
  | the same | the file's bytes in the Judged tree differ from those of `HEAD`, or `HEAD` holds no such file | `commit <path> in a commit that leaves out .tessera/registries.toml` |
  | `E-FORM-LABEL`, a heading lacks a required label, any other tree | | `write the label as "<the label's syntax>" (<shape>) in this heading`, as today, each required rule's syntax named where the form marks several (ADR-4.2) |
  | `E-REWRITE-DIRTY` of `registry migrate` | | `commit those changes in a commit that leaves out .tessera/registries.toml, then run it again: tessr registry migrate <key>` |
  | `E-REWRITE-DIRTY` of `registry move` | the working tree's configuration moves no Registry against `HEAD`'s | `commit those changes, then run it again: <the command as typed>` |
  | the same | it moves one: an earlier move is not committed | `commit the move in flight, then run it again: <the command as typed>` |

  The clause `, or run tessr registry migrate <key> --plan, which writes every missing label` leaves `E-FORM-LABEL`:
  a plan writes nothing. `restore` leaves `E-REWRITE-DIRTY`: it discards the work the refusal protects. The migration
  is named without `--plan` because the guard makes the write one `git restore` undoes.
  - **The test that proves it.** On a fixture whose Registry `decisions` holds `DEC-1.md` with a `## Decision`
    heading, committed, the working tree declaring a required heading label and adding `## Consequences` to
    `DEC-2.md`, uncommitted: `tessr check` gives `DEC-1.md`'s finding the first row's `next:` and `DEC-2.md`'s the
    second row's; `tessr registry migrate decisions` is refused with the fourth row's; then, following each `next:` as
    printed, the commit of `DEC-2.md` alone passes the hook, the migration writes `{#decision}` and `{#consequences}`
    and two `section` lines, and the commit of the three files with the configuration passes the hook. No `next:` of
    the route is printed twice, and none holds `--plan, which writes`.
  - **What breaks if this is wrong.** If the guard is loosened, one `git restore` after a migration loses work no
    commit holds. If the order is not named, an agent alternates between the two refusals, or bypasses the hook.

### 2.10. What launches the commands

| Place | Today | Under this record |
|---|---|---|
| Claude Code plugin manifest, `lspServers` (written by `src/tessr/registries/agents.py`; Tessera's copy `.claude/plugins/tessera/.claude-plugin/plugin.json`) | `tessr lsp` | `tessr system lsp` |
| Claude Code plugin manifest, `mcpServers` (the same two files) | `tessr mcp --client claude-code` | `tessr system mcp --client claude-code` |
| Claude Code plugin hooks, `UserPromptSubmit` and `SessionStart` (`agents.py`; `.claude/plugins/tessera/hooks/hooks.json`) | `tessr hint --hook claude-code [--session]` | `tessr system hint --hook claude-code [--session]` |
| VS Code extension: the server's `args` in `editors/vscode/extension.js`, the `tessera.command` setting's description and the extension's description in `package.json` | `tessr lsp` | `tessr system lsp` |
| The hooks `tessr setup hooks` writes (section 2.18) | `exec tessr hooks run`, the `pre-commit` hook alone | `exec tessr system <hook>`, each its own, `post-rewrite` with `$1` |
| The pre-commit framework's manifest, `.pre-commit-hooks.yaml` | `tessr check --tree staged --changed` | unchanged, its stages `pre-commit` and `pre-merge-commit`; its comment names `tessr setup hooks` ; *amended* (built on 2026-11-24; section 2.18): `tessr system pre-commit` |
| GitHub Action, `ci/action.sh`, step `ledgers` | `tessr fetch` | `tessr system fetch` |
| GitHub Action, `ci/action.sh`, step `judge` | `tessr check --tree <tree> --fetched` | unchanged |
| GitHub Action, `ci/action.sh`, step `stop` | `tessr engine stop` | `tessr system engine stop` |

The Claude Code mod in `editors/claude-code` reaches the engine by its protocol and launches no command.

### 2.11. What leaves, with no successor and no alias

The words `validate`, `converge`, `hooks`, `detect`, `fetch`, `list`, `kinds`, `renumber`, `confirm`, `readdress`,
`move`, `migrate`, `reset`, `purge`, `hint`, `mcp`, `lsp`, `engine` and `index` in a command's place, and the
options `--apply`, `check --fix-plan`, `init --agents`, `adopt --staged-if-policy` and
`index --rebuild`, are each refused as an unknown word or option is: `E-CLI-USAGE`, exit 1, the text naming what the
command does take. No refusal names where a word went: a table of former names would be dormant plumbing kept for an
installed base that does not exist.

**A marker is recognised by a part that names no command.** A later build recognises each hook it wrote by its
first two lines beginning `#!/bin/sh` and that hook's own marker, one of the four of section 2.18, none beginning with
another; the block it wrote into `AGENTS.md`, `CLAUDE.md` and
`llms.txt` by a line beginning `<!-- tessera:begin`; and the block of `.gitattributes` by a line beginning `#
tessera:begin` and a later one beginning `# tessera:end`. The rest of each marker line is a note for a reader, never
matched, and names no command: `# Tessera pre-commit hook (tessr <version>); edits are replaced.`, `<!--
tessera:begin (generated by tessr; edits inside are replaced) -->` and `# tessera:begin (registry files whose rows
git merges by union)`. A marker matched whole while it quoted a
command made the build's own files foreign at the command's rename: a hook refused, a block written twice. The former
markers begin with the recognised parts, so a hook or a block an earlier build wrote is replaced, never refused or
duplicated.

### 2.12. `setup agents`: the door opened, the commit named, the agents taught

Built on 2026-11-14, with ADR-12.2's last bullet, AC-112 and AC-285 rewritten to it.

Amended (built on 2026-11-18; RUL-167.5): before it adds its block to a file the project holds, it asks, and every
answer has a written form; the configuration is never asked about (section 2.24.4).

Amended (decided on 2026-12-02, built; RUL-189): at its first setup, in a repository that holds no `CLAUDE.md`, it
creates one that imports `AGENTS.md` (ADR-34.2.11.5); the block's rule on the line `drafting` gives way to four rules on
drafting, the `tessera` skill gains its section "Draft", and the plugin's `tessera-lookup` skill, the `llms.txt` block
and the command's own output each say that an agent drafts (ADR-34.2.11.8).

- **It opens the MCP door to Claude Code where the project has not decided.** `tessr setup agents` reads the working
  tree's `.tessera/registries.toml`, and its `mcp` answer is one of four:
  - `written`: the file holds no `[mcp]` table and its bytes equal the default branch's. It appends one blank line,
    `[mcp]` and `clients = ["claude-code"]`, each ending in LF, and changes no other byte. The file is printed
    `wrote .tessera/registries.toml`, the last file line.
  - `declared`: the file holds an `[mcp]` table whose `clients` holds `"claude-code"`. It writes nothing there.
  - `withheld`: the file holds an `[mcp]` table whose `clients` does not hold it. The project decided which clients
    the door admits, so it writes nothing there.
  - `deferred`: the file holds no `[mcp]` table and differs from the default branch's. A change in flight, such as a
    declaration, lands alone (ADR-8.2), so it writes nothing there.

  After the plugin's load lines, it prints for `written` `[mcp] admits claude-code once this commit lands on
  <branch>`, for `withheld` `[mcp] does not list claude-code: the plugin's MCP server is refused until mcp.clients
  lists it`, and for `deferred` `[mcp] not written: .tessera/registries.toml differs from <branch>; run tessr setup
  agents again once that change lands`; for `declared`, nothing. `<branch>` is the default branch. The line `add this
  table to .tessera/registries.toml on the default branch (tessr never writes it):` and the table after it leave.
  `[mcp]` is still read from the Desired state alone (ADR-12.2): the table admits Claude Code once the commit holding
  it lands on the default branch, reviewed with the files the plugin needs. An `[mcp]` table added is an ordinary
  configuration change, judged by the Desired state until it lands (ADR-8.2).
- **It ends with the commit.** While a file it manages is not committed as it is written, its last line is a `next:`
  naming their commit and its landing, in the shapes of `init`'s draft (section 2.3), the message `Set up Tessera for
  agents`:

  | Where | `next:` |
  |---|---|
  | on the default branch, with a remote | `git add <path>… && git commit -m "Set up Tessera for agents" -- <path>… && git push <remote> <branch>` |
  | on the default branch, in Local mode | `git add <path>… && git commit -m "Set up Tessera for agents" -- <path>…` |
  | on another branch or a detached `HEAD`, with a remote | `git add <path>… && git commit -m "Set up Tessera for agents" -- <path>…; land that commit on <branch> (merge or pull request)` |
  | on another branch or a detached `HEAD`, in Local mode | `git add <path>… && git commit -m "Set up Tessera for agents" -- <path>…; land that commit on <branch> (merge or cherry-pick)` |

  `<path>…` is each path it printed that git reports untracked, staged or changed against `HEAD`, whichever run wrote
  it, in the order printed, one space apart, each written as an operand of a suggested command is (UG-20.1);
  `.tessera/registries.toml` is one of them only while its one change is the `[mcp]` table, since a change of the
  user's own in flight is theirs to commit: the `next:` is then `git add <path>…` alone (section 2.24.2). When every
  file is committed as written but the default branch, as last fetched, holds them otherwise, the `next:` is the landing
  alone: `git push <remote> <branch>` on the default branch, `land the commit that holds them on <branch> (merge or pull
  request)`, or `(merge or cherry-pick)` in Local mode, elsewhere. When the default branch holds them all, it prints no
  `next:`. **Why the state and not the run:** a run repeated before its commit wrote nothing, and a `next:` taken from
  the run's writes then told no one to commit, so the plugin's door stayed shut with no line saying why; the state gives
  one answer whatever the number of runs. `--json` adds `"mcp"`, one of the four answers, and `"next"`, that line's
  command, or null; `"mcp_table"` leaves. With the build, every criterion that quotes `setup agents`'s output or its
  `mcp_table` is rewritten to it.
- **The block teaches the daily loop.** Its rules, in this order, the Global registry's after the first when one is
  declared:

  ```
  - Create an entry with `tessr mint <registry> "<title>"`, never by hand.
  - Never choose an id yourself: `tessr mint` allocates it and prints it.
  - Cite an entry by writing its id in plain prose, `<PREFIX>-<n>`, or `<PREFIX>-<n>.<section>` for a section; an id in backticks, as here, cites nothing.
  - Before you cite an id, run `tessr brief <id>` and read what it holds.
  - Run `tessr check` before you commit. When a `tessr` command refuses, do what its `next:` line says.
  - Commit the file `tessr mint` writes (an entry file, or the registry file it adds a row to), on your branch; the number is already owned.
  - `tessr status` lists the registries and their counters.
  - `tessr retire`, `tessr ledger reset` and `tessr ledger purge` end or rewrite what others rely on: run them only when the human asks, `ledger reset` and `ledger purge` only with `--plan`, and show the plan to the human, who decides.
  ```

  The placeholders stay in code spans: the block is written into files `check` judges, and a sample id in prose
  would cite an Entry the repository may not hold.
- **The `tessera` skill is the how-to, not a second copy of the block.** Claude Code loads `CLAUDE.md` whole and a
  skill on demand, so the skill holds what the block does not. Its `description` names the registries the
  configuration declares:

  ```
  description: "Create, cite and check this repository's numbered documents (<title>, <title>, …) through tessr. Use whenever a new entry is needed, before citing an id, and when a tessr command refuses."
  ```

  the titles of the declared registries in key order, then the Global registry's, joined by `, `. When the line would
  pass 1 024 characters, the list ends at the last title that fits, followed by `, …`. The value is a double-quoted
  YAML scalar, escaped as a JSON string is, so a title holding `: `, ` #` or a quote cannot break the front matter. Its body, after the
  front matter, is:

  ```
  # Tessera: create, cite and check

  ## Create
  - `tessr mint <registry> "<title>"` prints the new id and the file it wrote: write the document there, then commit that file on your branch.

  ## Cite
  - Write the id in plain prose: `<PREFIX>-<n>` for an entry, `<PREFIX>-<n>.<section>` for a section, the section as `tessr brief <PREFIX>-<n>` lists it.
  - An id in backticks or in a code block is an example: it cites nothing, and `tessr check` does not judge it.
  - Before you cite, run `tessr brief <id>`. A `did you mean:` line lists candidates, never the answer: brief the one you mean.

  ## Check and repair
  - `tessr check` judges your working tree; `tessr check --tree staged` judges what your commit holds, as the commit hook does.
  - Every finding ends with a `next:` line: do what it says. `tessr fix --plan` shows every finding that has exactly one repair, and `tessr fix` writes them.

  ## Ask the human first
  - `tessr retire <id>` ends an entry for good; its number is never reused.
  - `tessr ledger reset` rewrites a declared registry's ledger, and `tessr ledger purge` deletes the ledger of a registry no longer declared: only with `--plan`, and the human decides.
  - Never delete or rename an entry's file to remove or renumber it.
  ```

  then, when a Global registry is declared, the section `## Declare a name`, holding the block's rule for it and the
  line `` - `tessr mint <key> "<name>" --plan` lists every line the name would cite: read it before you declare the
  name. ``, `<key>` the Global registry's; then the block's table. The plugin's `tessera-lookup` skill is unchanged.
- **Why.** The door the plugin needs stayed shut until a hand edit landed, and the plugin's MCP server failed with no
  reason a user could read; running `setup agents` is the request for that plugin, and the commit that lands the
  table is the review that grants it. An agent given only the block minted correctly, cited in backticks, which
  cites nothing, met the hook's refusal with no rule for it, and was taught `ledger reset` but not `retire`, the
  destructive verb a `next:` can offer it. **What breaks if this is wrong:** written over an `[mcp]` the project
  wrote, the command would grant a consent the project withheld; written beside a declaration in flight, it would
  make that declaration's commit refused for carrying a second change.

### 2.13. `check` says its verdict first

Built on 2026-11-14.

- **The first line of `check`'s standard output is its verdict**, written before any finding reaches standard error:

  | Exit | Verdict |
  |---|---|
  | 0 | `✓ 0 findings` |
  | 1 | `<n> findings in <m> files` |
  | 2 | `cannot judge: <n> findings in <m> files` |

  `<n>` counts the findings, each counted once. `<m>` counts the distinct paths the findings are located in, the path
  each finding carries beside its location (ADR-8.2): a finding located in no file of the Judged tree (a ref, the
  clone's `.git/shallow`) counts none, and a finding that states no path is counted by its location, so that a
  producer that omits it never drops a file from the count. When `<m>` is 0, ` in <m> files` is left out: `cannot
  judge: 1 finding`. A count of 1 takes its noun in the singular: `1 finding in 1 file`. The engine counts `<m>` for
  the text a client prints, which asks for it; `--json` asks for none. An ignored finding is no finding: a run whose
  findings are all ignored prints `✓ 0 findings`, then its `ignored[…]` lines. The rest keeps its order (UG-7.5): the
  errors on standard error; on standard output, after the verdict, the notices, the `ignored[…]` lines, then the
  stamp.
- **What stays.** `--json` is unchanged: its `exit` and `errors` already state the verdict. The commit hook prints
  `check`'s output only when it does not exit 0 (UG-7.5), so its first line is the verdict. `tessr fix --plan` keeps
  its own `fix:` line and prints no verdict.
- **Why.** A passing run printed only its provenance, and a failing one gave no count, so a reader learned "nothing is
  wrong" by reading hashes. **What breaks if this is wrong:** a verdict on its own line among the findings would be
  read by a script as one; a script reads `--json`, which this line does not reach.
- *Amended* (built on 2026-11-18; RUL-167.6, ADR-32.2.10): with two findings or more, a summary by code and by
  folder before the stamp; `--code` and `--path` select the findings printed, and the verdict adds `, <k> shown`.
- *Amended* (decided on 2026-12-01, built on 2026-12-02; AC-298): **no tick, and exit 1, while the working tree holds a finding a
  commit refuses.** `tessr check` printed `✓ 0 findings (14 drafting findings a commit refuses)` and exited 0 on a tree
  whose commit the hook then refused. A script reads that exit, and an agent told to run `tessr check` before it commits
  reads that tick, as "commit". A run with no finding and `<d>` Unfinished findings (ADR-8.2) now has this verdict:

  | Exit | Verdict |
  |---|---|
  | 1 | `<d> unfinished findings in <m> files, which a commit refuses` |

  `<m>` counts the distinct paths of the Unfinished findings, as the table above counts a finding's, and ` in <m> files`
  is left out when it is 0; a count of 1 reads `1 unfinished finding in 1 file, which a commit refuses`. The untracked
  files' clause follows in its parenthesis, ` (1 untracked file checked)`. A run with findings keeps its line, its clause
  and its exit: `3 findings in 2 files (14 unfinished findings, which a commit refuses)`. So `✓ 0 findings` is printed, and
  exit 0 given, only where a commit of those bytes passes, a candidate the hook adopts aside (below). An Unfinished
  finding is still printed as its notice
  (ADR-8.2), is no error of `--json`, whose `errors` stays empty while `exit` is 1 and `unfinished` lists it, and starts
  no lazy fetch (section 2.8).
  - **A candidate the commit adopts is no Unfinished finding.** Under `policy.adopt_on_commit`, outside a schema bump,
    the commit hook adopts an Unregistered file before it judges (ADR-8.2), and the commit passes; the working tree
    printed that file as a finding a commit refuses, which was false (a run in a throwaway repository on
    2026-12-01). Such a candidate is
    neither counted nor listed, as `check --propose` already reads it. `check` prints one line for them all, `tessr:
    notice[adopt]: the commit hook adopts <k> candidates of this tree (policy.adopt_on_commit)`, `1 candidate` for one,
    which changes no exit.
    - **Only a candidate the hook would adopt is taken as adopted** (AC-298). One whose adoption the
      hook refuses or withholds (ADR-5.2), as this clone's view of the ledgers decides it, and every one where the tree
      drafts, since the hook then adopts nothing (ADR-34.2.9), is judged as without the policy: an Unfinished finding,
      exit 1, out of the notice's count. Three things show at the commit alone: a number another clone granted since
      the last fetch, and, of a candidate the hook adopts, a refused Document form and a broken Entry shape. The hook
      then adopts the candidate and refuses the commit, `E-FORM-LABEL` or `E-SHAPE-FIELD` for instance.
      The promise runs one way: but for those three, a commit of a green tree passes, and `check` may refuse a
      document that cites the id it is about to receive, a guess until the grant.
  - **What changes, and for whom.** The staged tree, a commit, the commit hook, the GitHub Action and `--tree default`
    hold no Unfinished finding: nothing moves there, nor in the dogfood criterion, which judges `--tree default`. A
    script that runs `tessr check` on a working tree and reads its exit now stops where the commit would be refused. One
    that asks whether what is written so far holds a defect reads `--json`'s `errors`. `tessr fix` keeps its own exit
    (section 2.25.7).
  - **Why exit 1, and no third state.** The exits are 0, 1 and 2, and there is no warning (ADR-8.2): a verdict with no
    tick and exit 0 would be one.
  - **What breaks if this is wrong.** With exit 0 kept, the rule "run `tessr check` before you commit" passes exactly
    the trees the hook refuses, and the first sign is the refused commit. With the tick kept, a reader takes the line
    for the hook's verdict. With exit 1 and the adoption still counted, a team that set `policy.adopt_on_commit` never
    sees exit 0 on a new document, though its commit passes.
  - **The User guide, once built.** UG-7.1's table of exits and its examples, and UG-14.1's, show the line and its exit.
- *Amended* on 2026-12-05, from a plain-language review of the printed output: the parenthesis's clauses read
  `<d> unfinished findings, which a commit refuses` and `<u> untracked files checked`, where they read `<d> unfinished
  findings a commit refuses` and `<u> untracked files judged`; the lines above and section 2.17's are quoted in the new
  form. The verdict with no finding already said `, which a commit refuses`, so the two forms now say it alike.

### 2.14. `init` drafts what it finds

Built on 2026-11-14, with section 2.3's draft and ADR-5.2's getting-started bullet rewritten to it. As built, a
folder's line says `(added)` only beside a preset's registries: without `--preset` there is nothing to add to.

- **Without `--preset`, the draft declares the registries detection finds, and `adr` alone when it finds none.** One
  Registry per recognised folder, as the draft recognises them today, each detected as `tessr setup detect` does;
  when no folder is recognised, `adr`, prefix `ADR`, title `Architecture decision records`, at `docs/adr`. No
  preset is applied by default. Amended by section 2.21 (built on 2026-11-16): a folder is recognised by its last component
  and reported when numbered; `adr` at `docs/adr` is drafted only in a repository holding no folder of documents, and
  with folders of documents and none recognised the draft refuses `E-INIT-EMPTY`.
- **`--preset <name>` declares the preset's registries and the recognised folders**, as the draft does today. With
  the build, every criterion that states `full` as the default preset is rewritten to it.
- **Every Registry the draft declares has its line**, before the `next:`: a Registry at a folder that holds no
  markdown file prints `drafted <key> at <path>: 0 files, <template>`, so the output names every prefix the `next:`
  makes permanent. `--json`'s `proposals` holds one item per declared Registry, `"files": []` for such a folder.
- **Why.** The default preset declared five registries nobody asked for, and once a Ledger records a prefix, the
  prefix stays taken. **What breaks if this is wrong:** a user who follows the `next:` owns registries and prefixes
  for good that no document of theirs needed.

### 2.15. Colour beyond the labels

Built on 2026-11-14, with section 2.2's help and UG-19.4's colour table rewritten to it.

- **On a stream that gets colour**, by the rules that decide it today (`--color`, `NO_COLOR`, `TERM=dumb`, a
  terminal), these spans are coloured, each opened and closed on its line:

  | Span | Colour |
  |---|---|
  | `check`'s verdict line, exit 0 | green, `ESC[32m` |
  | `check`'s verdict line, exit 1 or 2 | red, `ESC[31m` |
  | the `notice[<kind>]` label of every notice | yellow, `ESC[33m` (as today) |
  | the `error[<CODE>]` label of every refusal, the typed-key line of `ledger reset` and `ledger purge` | red, `ESC[31m` (as today) |
  | on every `next:` line, the text after `next: ` | bold, `ESC[1m` |
  | `status`'s header rows (`KEY PREFIX …`) | bold, `ESC[1m` |
  | `status`'s Registry keys, in the key column of each row | cyan, `ESC[36m` |
  | a help text's heading lines (`Start a repository:`, `Every day:`, `Now and then:`, and each heading a command's `-h` prints) | bold, `ESC[1m` |
  | a help text's command and action names, at the start of their lines | cyan, `ESC[36m` |

  Each span is followed by `ESC[0m`, and removing every escape sequence gives, byte for byte, the output under
  `--color=never`. Widths are counted on the plain text. Cyan marks a word you type; bold, what to read first.
- **AC-300 succeeds `AC-266`**, which is retired with the build.
- **Never coloured**, as today: `--json`; a stream that is no terminal; the served doors and the Prompt hint. A help
  text in a pipe keeps its fixed bytes.
- **The commit hook** (`tessr system pre-commit`) prints its captured run on one stream, and colours it as `check`
  does only when both its streams are terminals, as under git at a terminal they are; with either a pipe or a file,
  its bytes are the plain ones. A refused commit is where a reader meets red most often.
- **`--color`'s help line** in every command's `-h` reads `--color <when>    colour the text output: auto (default:
  on a terminal), always, never`, in place of "colour a notice's and an error's label".
- **Why.** Colour that marks only two labels left the passing run, the command to run next and the table's keys at
  the weight of the provenance around them. **What breaks if this is wrong:** colour in a pipe or a log corrupts
  what a script reads; the rules that decide colour are unchanged, so it reaches none.

### 2.16. `--version`, a prefix given as a Registry, and a clone with no hook

Built on 2026-11-14.

- **`tessr --version`** prints one line on standard output, `tessr <version>, build <12 hex>`, the version and the
  build `tessr system engine status` prints, and exits 0. It starts no engine and reads no repository, so it answers
  outside a git working tree. With any other argument it is refused `E-CLI-USAGE`: `--version takes nothing else`.
  `-V` and `version` stay unknown words (section 2.11).
- **A prefix or a case given as a Registry.** When `tessr mint`'s `<registry>` is undeclared and exactly one
  declared Registry, or the Global registry, has it as its prefix or as its key under case folding, the
  `E-MINT-REGISTRY` refusal's `next:` is the whole command with that key: `<argument> is the prefix of registry
  <key>: tessr mint <key> "<title>"`, or `<argument> is registry <key> written in another case: tessr mint <key>
  "<title>"`, followed by the request's other options in the order `--also "<title>"`…, `--alias <name>`…,
  `--in <path>`, `--provisional`, `--plan`, each operand written as a suggested command writes it (UG-20.1). Otherwise
  the `next:` is today's. A prefix is not accepted in a key's place: a word with two meanings would be an alias (section 2.11).
- **A clone with no commit hook is told.** `status`, `check` other than `--tree staged`, `mint`, `sync`, `brief` and
  `resolve`, when standard error is a terminal, not under `--json`, and when the command did not refuse, print two
  lines on standard error after their output when `git rev-parse --git-path hooks/pre-commit` names no file:
  `tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked`, then `  next: tessr init`.
  It is the CLI door's line, no part of any answer: no engine request carries it, and standard output stays a
  function of the stamp. A hook of any content at that path, a hook manager's included, silences it, but for a clone
  whose hooks an earlier build wrote (section 2.18).
  Where that git fails, neither line prints, and the command keeps its output and its exit code: a mint whose number is
  granted never ends as a failure for the sake of a notice.
  *Amended* (built on 2026-11-18; RUL-167.2): after a command that writes what a commit carries it prints whether or
  not standard error is a terminal, and its `next:` is `tessr setup hooks` (section 2.24.5).
- **Why.** The lazy user's first command was `--version`, and it was refused; the prefix is the word a user sees
  everywhere, and the refusal named only the declaration of a new Registry; a teammate's fresh clone commits
  unchecked until CI, if any, catches it, and nothing said so. **What breaks if this is wrong:** printed in a pipe,
  the hook line would reach every script and CI log of a repository that runs no hook by choice; a hook manager's own
  hook file keeps it silent.

### 2.17. `check` judges the untracked candidates of the working tree

Built on 2026-11-16, with the "One scope" bullet of ADR-7.2, the name scope's bullet of ADR-23.2.1, UG-8.1,
UG-7.1, UG-7.1, UG-4.3 and UGD-5 rewritten to it.

- **The working tree's Citation scope holds its untracked candidates.** Beside the files the index holds, it holds
  every file that the index holds at no stage and that is a candidate of a Registry the judging configuration
  declares (ADR-8.2: the Desired state, or the Judged tree's own during a declaration, a relocation, a form change
  or a schema bump):
  - for a directory Registry, a `.md` regular file under its storage path, at any depth, not matched by its
    `storage.exclude`, not ignored by git (`git ls-files --others --exclude-standard` lists it), its path holding no
    tab and no line break: the candidate UG-15.3 defines;
  - for a File registry, its file.

  `citations.exclude` and `citations.history` apply to such a file as to a tracked one. A Global registry's declaring
  file is no Registry's storage, so an untracked one stays outside the scope, and outside the stamp.
- **An unmerged path is a file of the working tree.** A path the index holds at stages 1 to 3 and not at stage 0,
  during a merge, is in the working tree's Citation scope, read from the disk as a modified tracked file is. Before
  this section no arm read its citations or its links (verified: `See JOB-99.` appended to an unmerged
  `docs/tasks.md` left `check` at `✓ 0 findings`), while the stamp already digested its bytes as they stand on the disk (verified: the
  digest equals the SHA-256 of its one line `docs/tasks.md\t<git hash-object docs/tasks.md>`). Section 2.18 refuses
  the markers such a file holds.
- **Every arm and every consumer of the working tree reads them.** One Citation table serves every consumer
  (ADR-7.2), so in the working tree C4 judges the citations of these files, C5 judges their links and lands a link
  on such a file as on a path of the tree, and the one name scan reads them (ADR-23.2.1), as do `brief`, `fix`,
  `fix name`, the rewrites of `sync`, the language server and the MCP door's `check`. C2 and C3 already read the
  untracked candidates, as drafts (UG-4.3). C6 is unchanged: it judges no Entry of the working tree.
- **The staged tree and a commit are unchanged.** Each holds what git records, and an untracked file is none of it:
  `--tree staged`, the commit hook and `check --propose` judge the files the index holds, the proposed path
  included, as today. A link from a tracked file to an untracked candidate lands in the working tree and is refused
  `E-LINK-TARGET` in the staged tree until the file is added, which is the commit's truth.
- **The verdict says when untracked files were judged** (section 2.13). When the Citation scope of a run holds at
  least one untracked candidate, the verdict line ends with ` (<u> untracked files checked)`, ` (1 untracked file
  checked)` for one:

  ```
  ✓ 0 findings (1 untracked file checked)
  2 findings in 1 file (1 untracked file checked)
  cannot judge: 1 finding (3 untracked files checked)
  ```

  `<u>` counts the untracked candidates of the scope, a file of history included, a file `citations.exclude` matches not. An
  unmerged path is no untracked file and is not counted. A run that stops before C4 prints no clause. On a terminal
  the clause takes the verdict's colour. `--json` adds `"untracked_judged"`, the list of those paths sorted as UTF-8
  bytes, present only when it holds one path, so the answer of a tree that holds none is unchanged byte for byte; an
  answer of the staged tree or of a commit never holds it.
- **Equal stamps still mean equal answers.** The stamp of the working tree already counts and digests every
  untracked regular file under a Registry's storage path that git does not ignore, a candidate or not (verified: an
  untracked `docs/specs/notes.txt` counted among `3 paths differ`; UG-4.3 says so). This section reads a subset of the files the stamp names, so the coordinate changes neither its form nor
  its value. Each such file
  is scanned from the bytes the tree read once and the stamp digested, the bytes git would commit, never from a
  second read of the disk: so the lazy fetch's second judgement, and the check that the working tree is still the
  one stamped (section 2.8, point 2), cover these files as they cover tracked ones. Their bytes are no git object:
  they are hashed as a modified tracked file is, never asked of the object reader (ADR-29.2.1), and their scan is
  cached under the SHA-256 of their bytes, as a modified file's is.
- **`--changed` gives the full check's verdict.** In the working tree, the change set already holds every untracked
  file, so `--changed` judges every untracked candidate, and gives the same findings, the same verdict and the same
  clause as the full check. A finding located in such a file carries its path beside its location (ADR-8.2), so
  `--changed` keeps it by that path and the verdict's `<m>` counts it by that path.
- **The lazy fetch** runs for an id above the Ledger view written in an untracked candidate as for one written in a
  tracked file (section 2.8); nothing else of it changes.
- **Why.** `tessr check` answered `✓ 0 findings` on the Entry `tessr mint` had just written, which held a typo'd
  Citation, and the commit hook refused the same bytes once they were added (the second lazy-user audit, on
  2026-11-15; reproduced the same day with an untracked `docs/specs/new.md` holding `SPEC-77` and a link to
  `missing.md`). The agents block tells an agent to run `tessr check` before it commits, and that run passed on
  exactly the file the agent wrote. Candidates alone are read: they are the drafts C3 already reads, and the files a
  commit of the draft holds; reading every untracked file would judge scratch files no commit holds, and the stamp
  would have to count them.
- **What breaks if this is wrong.** Read by `check` alone, outside the table every consumer reads, `check` would
  report a padded Citation in a new file that `tessr fix` then leaves unwritten, its `next:` naming a repair that
  does nothing. Read for address citations and not for names, one file would hold two scopes in the one table, the
  failure ADR-23.2.1 names. Read beyond the candidates, a scratch file would turn the working tree red with nothing
  the user means to commit.

### 2.18. A File registry of table rows merges by union, and `check` refuses a conflict

The merge hook below was decided on 2026-11-15. Built on 2026-11-16, with ADR-9.2, the arms of ADR-8.2,
section 2.3's chain, the hook row of section 2.10, the marker paragraph of section 2.11, UG-2.1, UG-12.5, UGD-7.1, UG-7.5,
UG-19.4 and UG-20.3 rewritten to it. The `next:` of a conflict ends on its one command, the staging of the file,
so that it pastes (AC-39, section 2.24.7); `--plan` names no `next:`; and
converge names the commit only while the block differs from `HEAD`'s, so a change of the user's own elsewhere in
`.gitattributes`, the block already committed, is never named.

- **Two clones that mint into one file conflict.** Each clone gets its own number, and both rows are written at
  the same place: the end of a file of heading rows, the end of the last row table of a file of table rows. Git
  then reports a conflict, and `tessr check` answers `✓ 0 findings` over the markers: no arm reads the unmerged file
  for citations or links, and none looks for markers (verified with two clones of one bare origin minting into a
  File registry of heading rows).
- **A union merge, tried on every Row form.** There are two, heading rows and table rows; no Row form writes list
  items. Each case below was run once, git 2.43.0, `merge=union` on the file, rows written by `tessr mint`, merged
  by `git merge` and, for concurrent mints, by `git pull` between two clones, then judged by `tessr check`:

  | Each side… | Heading rows | Table rows: `key = "id"`, `key = "text"`, the Global registry |
  |---|---|---|
  | mints a row, the two bodies unlike | both rows kept, the blank line between them lost; exit 0 | both rows kept, one line each; exit 0 |
  | mints a row, the two bodies ending alike (`### Status`, a blank line, `Open.`) | the first row keeps its heading and loses its body to the second; exit 0 | a row has no body |
  | edits one line of one row's body | both versions kept in the row; exit 0 | a row has no body |
  | edits one row's title | two rows with one id, `E-FORM-ROWS` | `key = "id"`, its title cell: two rows with one key, `E-FORM-ROWS`; `key = "text"`, whose title is its key: not run |
  | edits a cell of one row that is not its title | a row has no cells | two rows with one key: `E-FORM-ROWS` (`key = "id"`, `key = "text"`), `E-NAME-DUPLICATE` (the Global registry) |
  | edits the last row, while the other mints after it | not run | the old and the new row both kept, `E-FORM-ROWS` |
  | edits one line outside every row, the preamble | both versions kept; exit 0 | both versions kept; exit 0 |

  Git removes the lines both sides share at the edges of a conflict before union keeps the rest, so a heading row,
  which is many lines, can lose its body to its neighbour. A table row is one line: on the rows, union adds a row,
  which is right, or keeps one key twice, which `check` refuses. Under the default merge the same trimming happens,
  inside the conflict: keeping both sides of the hunk loses the first row's body too, while `git checkout
  --conflict=diff3 -- <path>` shows each side whole (verified), and discards any edit made to the file since the
  merge stopped (verified).
- **The rule, narrowed to table rows.** `tessr setup converge` writes a `merge=union` line for the file of every
  File registry whose Row form is `on = "table"`, and for every file of the Global registry, whose rows are always
  table rows. A File registry of heading rows gets none: union there loses an Entry's text with no finding.
- **Where it writes.** In the repository's root `.gitattributes`, inside one block, one line per file, sorted by
  path as UTF-8 bytes:

  ```
  # tessera:begin (registry files whose rows git merges by union)
  /docs/glossary.md merge=union
  /docs/names.md merge=union
  /docs/risks.md merge=union
  # tessera:end
  ```

  - A line is the path from the repository root, after a `/`, each `\`, `*`, `?` and `[` preceded by a `\`; a path
    holding a space, a `"` or a control character is written as a C-quoted string, `"/docs/my risks.md"
    merge=union`, git's quoted form of a pattern. `git check-attr merge` reports `union` for each form, and
    `unspecified` for `docs/x1.md` beside `/docs/x\[1\].md` (verified on git 2.43.0).
  - The block is recognised by a line beginning `# tessera:begin` and a later line beginning `# tessera:end`; the
    rest of each marker line is a note, never matched, and names no command (section 2.11).
  - Absent, the block is written at the end of the file, after one empty line when the file does not end with one;
    the file is created when absent. No other line of the file is changed.
- **What converge does.** Its action `merge-union`, taken for each Registry in key order, then for the
  Global registry, after their other actions: when a file of a table-row Registry has no line in the block, it adds that
  line. It prints `did merge-union <key> <path>` per line added, and `--plan` prints `would merge-union <key>
  <path>` and writes nothing. It removes no line, as convergence deletes nothing. A project that merges one of these
  files otherwise writes its own line after the block: git applies the last line that sets an attribute, and a
  `.gitattributes` in a deeper folder overrides the root's.
- **Only the setup steps write it.** `tessr setup converge` and the converge step of `tessr init` take
  `merge-union`. The convergence other commands run, a mint's included, never writes `.gitattributes`: a file the
  user commits is written by the command run to set up, which names its commit.
- **The commit, named.** While `.gitattributes` is not committed as written, converge's last line is a `next:` in
  the shapes and by the rules of `setup agents`' (section 2.12), the message `Merge registry rows by union`: on the
  default branch with a remote, `next: git add .gitattributes && git commit -m "Merge registry rows by union" --
  .gitattributes && git push origin main`. `.gitattributes` is named only while its one change against `HEAD` is the
  block; with another change of the user's in the file, the `next:` is `commit .gitattributes, then land it on
  <branch>`. In `tessr init`'s chain, this `next:` is printed last, in place of `next: tessr setup agents`, which the
  run after its landing prints; `--json`'s `next` is that line. A merge reads the attributes of the checkout it merges
  in, so a clone merges by union once the block is in its checkout: on the default branch, for every teammate who pulls.
- **`check` refuses a conflict**, `E-CHECK-CONFLICT`, exit 1, in every tree: the working tree, the staged tree and a
  commit.
  - **What it reads.** Every markdown file of the Citation scope, whole, its code and its front matter included.
    Other text files are not read for it: a test fixture holds markers on purpose, and a source file's
    conflict is its compiler's.
  - **What a conflict is.** A line that begins with exactly seven `<` followed by a space or the end of the line;
    then, on a later line, exactly seven `=` and nothing else; then, on a later line, exactly seven `>` followed by a
    space or the end of the line. A `|||||||` line between the first two, git's `diff3` style, belongs to the same
    conflict. One finding per conflict, located at its first line, column 1. A setext underline of seven `=` with
    no marker line before and after it is no conflict.
  - **When its markers are text.** A conflict is text only where one fenced code block, or one raw HTML block, holds it
    whole, from its first marker line to its last, as a guide to merging shows one. The blocks are those of the file as
    written, each marker line read as an ordinary line. The conflicts so shown are set
    aside first, by their marker lines alone, and the others are sought in the lines left: a marker that stands between
    two of them is still read, so a side that shows a conflict in a code block hides nothing of the conflict around it.
    A conflict nested in another is text where one block holds all of both.
    - **Why whole, and in one block.** Git writes its markers wherever the two sides differ, on the line that opens or
      closes a fence as on any other. Such a conflict has some of its markers inside a code block and some outside, or
      in two blocks, and a reader that skips code misses it.
    - **Accepted.** A real conflict inside one code block passes, since nothing in the file tells it from one shown. A
      text that shows the three markers in three blocks is refused: it shows them in one block, or indents each marker
      line by a space, as the `next:` says (below).
    - **What it does not see.** Where markers of git's and markers of an example stand together in one block, and read
      there as a whole conflict, they are set aside as one. Both sides change the opening line of a fence and the first
      marker of the example shown under it: git's `=======` and `>>>>>>>` stand in the block with the example's
      markers, its `<<<<<<<` is left alone in the prose, and the conflict passes `check` and the hook. Only a file that
      shows a `<<<<<<<` or `>>>>>>>` line of its own can hold one.
    - **What breaks if this is wrong.** In a file that shows no marker line of its own, a merge that conflicts on a
      fence's opening line passes `check` and the hook, and git's markers land.
  - **Its message:**

    ```
    tessr: error[E-CHECK-CONFLICT]: docs/tasks.md:3:1: the file holds an unresolved merge conflict; expected no conflict marker, found <<<<<<< at line 3, ======= at line 5, >>>>>>> at line 7.
      next: keep what each side means between the markers, delete the marker lines, then stage the file: git add docs/tasks.md
    ```

    In a file of a File registry of heading rows, the `next:` is `keep both sides' rows, each heading with its own
    lines, delete the marker lines, then stage the file: git add docs/tasks.md`. Where one of the three marker lines
    stands in a code block of the file as written, either `next:` begins `if the markers are text, show all three in one
    code block, or indent each by one space; else `. No text of Tessera names `git checkout
    --conflict=diff3`: that command rewrites the file in place and would lose a resolution already begun. The code's
    meaning names `git show :2:<path>` and `git show :3:<path>`, which print each side whole and write nothing.
  - **Never ignored.** `E-CHECK-CONFLICT` is not among the codes the ignore list takes (UG-7.3): a conflict is never
    a false positive, and markers meant as text belong in one code block that holds them all.
  - **`--changed`** keeps it by the path it carries: a merge changes that path, so the commit hook refuses a file
    added with its markers, which it passes today (verified: a merge commit holding `<<<<<<<` in `docs/tasks.md`
    passed the hook).
- **A merge git completes on its own is judged in two hooks.** Git runs no `pre-commit` hook for a merge that
  completes without a conflict: it runs `pre-merge-commit` before the merge commit, and `post-merge` after it.
  Without a hook there, a row union that keeps a number twice lands in the merge commit unjudged, and a later
  commit's hook, judging with `--changed`, sees it only when that commit changes the file. So `tessr setup hooks`
  writes these three hooks, and a fourth for a rebase (below), under `git rev-parse --git-path hooks`, so that
  `core.hooksPath` is honoured, each with mode 0755, and each runs its own command:

  ```sh
  #!/bin/sh
  # Tessera pre-merge-commit hook (tessr 0.1.0); edits are replaced.
  exec tessr system pre-merge-commit
  ```

  beside `# Tessera pre-commit hook`, whose gate line is `exec tessr system pre-commit`, and `# Tessera post-merge
  hook`, whose gate line is `exec tessr system post-merge`, and `# Tessera post-rewrite hook`, whose gate line is `exec
  tessr system post-rewrite "$1"`; each holds its guard line before the gate line (below).
  - **Each hook names itself by its command.** Git tells a hook nothing about which hook it is. `AUTO_MERGE`,
    `ORIG_HEAD` equal to `HEAD` and `GIT_REFLOG_ACTION` are what git leaves behind, not an interface, and no
    hook tells a merge from a commit by them. **What breaks otherwise:** one command for two hooks would have to guess,
    and a wrong guess either drops the history verdicts from every commit or reads every merge as a squash.
  - **`pre-merge-commit` gives the verdicts its tree decides.** `tessr system pre-merge-commit` judges the index git
    will record, which during the merge holds its result, with `--changed` against `HEAD`, the merge's first parent,
    so every path the merge changes is judged; under `policy.adopt_on_commit` it adopts as for a commit. It gives a
    conflict marker, a row union keeping a number twice, an Address never allocated, and every finding that reads no
    line's commit. It runs neither the judge of a cited section's identity nor the landing step (ADR-6.2), since every
    verdict of either reads the commit that wrote a line. That holds for a Citation that names no node of the merged
    tree too: it is refused in every history, but its code and its fix (`E-CITE-SECTION`, `E-CITE-STALE`,
    `E-CITE-IDENTITY`, `E-CITE-DROPPED`) depend on when its line was written, and a code the hook guessed would hand
    the user a `next:` that CI's own verdict contradicts. So the hook refuses no merge on a verdict that reads
    history and passes none on it either: it does not give one.
  - **Why the hook cannot read history.** Git runs `pre-merge-commit` before it writes `MERGE_HEAD`, so the hook
    knows `HEAD` and the merged tree, never the commits merged. Read as a squash, the merged lines uncommitted, it
    passes a merge that `tessr check --tree HEAD` and CI then refuse. Verified: a branch adds a line citing a
    section that `main` retitles afterwards, and `git merge --no-ff` of that branch on `main` passes such a hook,
    while the merge commit is refused `E-CITE-IDENTITY` at that line. A hook that passes what CI refuses is worse
    than no hook, because the user trusts its silence.
  - **`post-merge` gives the rest.** When `HEAD` is a merge commit whose first parent is `ORIG_HEAD`, `tessr system
    post-merge` judges `HEAD` as `tessr check --tree HEAD` does, every parent read, which is what CI judges. A
    fast-forward makes no merge commit and is not judged.
  - **`post-merge` says what a squash moved, while git still knows.** Git runs this hook after `git merge --squash` too,
    a squash that stopped on a conflict included. `SQUASH_MSG` then names the old commits (ADR-6.2), no `MERGE_HEAD`
    stands, and `HEAD` is `ORIG_HEAD`. The hook judges the staged tree, and prints each finding that the squash alone
    gives, with the choice that the commit hook offers, the notices beside them, then one line:

    ```
    tessr: the squash is staged: settle this before you reset, stash or switch branch, since git then forgets the squash and no later check repeats this
    ```

    - **A squash that moved nothing** prints nothing. The other findings of the staged tree are the commit hook's.
    - **With a conflict left**, the index holds no whole tree. Where the squash changes a path that ADR-6.2 judges, it
      prints `tessr: notice[squash]: this squash stopped on a conflict: what it moved is not checked yet`, `  next:
      resolve it and stage it, then: tessr check --tree staged`.
    - **When it cannot judge**, it prints the refusal, then `tessr: what this squash moved is not checked: once the
      above is settled, run: tessr check --tree staged --was <O sha12>`, one such line for each O.
    - **It needs no new hook and keeps nothing.** The `post-merge` hook of an earlier build runs the same command. Run
      on git 2.34.1, 2.43.0 and 2.56.1.
    - **What breaks otherwise.** `git reset` to cut the squash into commits, `git switch -c` because it was made on the
      wrong branch, and `git stash` each remove `SQUASH_MSG`, and a commit of a part of it does too. The lines then
      passed every check, and nothing had said a word.
  - **What the user sees.** A merge whose tree holds a finding stops at `pre-merge-commit`: `check`'s output, then
    git's own line `Not committing merge; use 'git commit' to complete the merge.`, exit 1, `MERGE_HEAD` kept and the
    result staged. The user repairs it, and `git commit` runs the `pre-commit` hook on the repair. Verified with a
    hook of this form: a union merge keeping `RISK-1` twice stopped, by `git merge` and by `git pull`, exit 1,
    `MERGE_HEAD` present; one row deleted, `git commit` completed it; a union merge of two minted rows completed,
    exit 0. A merge that passes is made, since git lets no `post-merge` hook undo it. Then, on a finding, the
    `post-merge` hook prints `check`'s findings, the line `tessr: CI will refuse this merge commit; undo or repair
    it before you push`, and `next: undo the merge: git reset --keep ORIG_HEAD; or repair the finding and commit the
    repair`. Git ignores its exit status. A merge holding no finding prints nothing more. The hook warns and enforces
    nothing: no Tessera hook judges a push, and CI is the gate that refuses the merge commit if it is pushed as it
    is. What the hook guarantees is that the user hears CI's verdict on their own machine before pushing, never
    first from CI.
  - **`post-rewrite` says what a rebase or an amend moved** (AC-641). Git runs this hook once a rebase or an
    amend is made, and gives it the word `rebase` or `amend` and one line `<old commit> <new commit>` for each commit
    rewritten. It is the one moment git names the old commits. `tessr system post-rewrite` judges `HEAD` with the
    rule of ADR-6.2.
    - **O is the tip git kept.** The list names no merge that a rebase dropped, nor a commit dropped after the last one
      kept, so its heads can miss the commit that corrected a line. Git keeps the tip the branch had: in `orig-head`,
      under `rebase-merge` or `rebase-apply`, while the hook runs, and in `ORIG_HEAD`. O is the first of these whose
      history holds every old commit listed. Neither file is an interface, so the list judges them: a tip that does not
      hold the whole list is not used, and each head of the commits listed is then an O. For an amend, O is the one
      commit listed.
    - **With no list, git's own record stands for it.** A hook that already read its input, or a tool that hides it or
      closes it, gives the command nothing. O is then `orig-head` for a rebase, and `HEAD@{1}` for an amend, where it
      has the parents of `HEAD`, as an amended commit has. Checked on git 2.34.1, 2.43.0 and 2.56.1. A rebase that ends
      in one go under `--apply` leaves no `orig-head`, and is then not checked, which is said (below).
    - **A list cut short never reads as a clean rebase.** The old commits it still names whole are read as the list.
      Where it names none, it counts as no list: git's own record stands for it, or the hook says that nothing is
      checked.
    - **What it prints.** Each finding that `tessr check --tree HEAD` does not give with the same code and the same
      `next:`, and no other finding, then one line:

      ```
      tessr: error[E-CITE-STALE]: notes.md:1:10: DEC-1.1 cites "Alpha.", which your rebase of 27c950ae529a moved unchanged to DEC-1.2; expected DEC-1.2, found DEC-1.1.
        next: if you meant "Alpha.": tessr fix --was 27c950ae529a; if you meant "New.": nothing to do
      tessr: the rebase is made, and no later check repeats this: settle it before you push
      ```

      `the amend is made` for an amend. Git shows the output to whoever ran the rebase, and ignores the exit, 1.
    - **The order** is the findings, the notices of ADR-6.2, the Anchor's notice (below), then that line. With no
      finding, the notices of ADR-6.2 are all that is printed, the Anchor's line after that of the lines alike, and the
      exit is 0.
    - **Where `check` refuses the place too.** An Address that holds nothing in the rebased tree is refused by every
      later `check`, as `E-CITE-SECTION`, whose `next:` can only say to correct it. The hook still prints its own
      finding there, which names the section and its repair. Where every finding printed is of that kind, the last line
      is `tessr: the rebase is made: settle this before you push`.
    - **It says it once.** The next `check`, commit, amend or rebase reads the lines as they stand, and does not repeat
      it. `tessr check --was <old tip>` asks again for as long as the clone holds that commit.
    - **When it says nothing.** No finding differs from `check`'s, and no notice of ADR-6.2 is due; the rebase was
      aborted, or rewrote nothing, for which git runs no hook; the amend is a step of a rebase still in progress, since
      the hook runs again at its end; `HEAD` holds no configuration, or shares no history with the old commits.
    - **When it cannot judge**, in a shallow clone, with a broken configuration, an absent Ledger or an engine that
      cannot start or be reached, silence would read as a pass. It prints the refusal and its `next:`, then `tessr: the
      rebase is made, and what it moved is not checked: once the above is settled, run: tessr check --was <old tip>`,
      one such line for each O. With no list and no record of git's either, it is refused `E-CLI-USAGE`: `git gives this
      hook one line per rewritten commit, and none came: what the rebase or the amend moved is not checked`. Its `next:`
      is `tessr check --was ORIG_HEAD` for a rebase, and for an amend `have the tool that runs this hook pass its
      standard input to the command`.
    - **An Anchor is offered where a list position moved.** When the item a finding names holds its Address by its
      position in a list, one line follows the findings of the `post-rewrite` hook, and of the commit hook that refuses
      a squash: `tessr: notice[anchor]: DEC-1.2 is a position in a list, so an item inserted above moves it: an Anchor,
      written {#<name>} before the item's text, keeps its citations on it`. For several items it opens `DEC-1.2 and 1
      more are positions in lists`, still one line. Any check prints it after a notice of the lines alike (ADR-6.2),
      where nothing could be proved. No other check does: it answers a surprise, and is no rule on how a list is
      written.
    - **What it costs.** It compares the old tip and `HEAD` with git first, and asks the engine nothing when no path
      that ADR-6.2 judges differs between them or changed on the way. Otherwise it reads the files the rewritten commits
      change, never the whole tree. The number of commits rebased adds no request.
    - **What breaks if this is wrong.** With the findings `check` gives anyway repeated, every rebase of a branch in
      repair prints a list, and the one line that no later check gives is lost in it. With silence where it cannot
      judge, a shallow clone reads as a clean rebase.
  - **`pre-commit` tells what a reset moved** (AC-642). `tessr system pre-commit` reads, with git alone, the
    commits that the branch went back from (ADR-6.2), and sends them with its request. After the findings stand the
    lines told, then the lines alike not checked, the Anchor's notice, once, and the last line. They change no exit
    code. `tessr check --tree staged` prints none of them: what it answers does not depend on what the clone did before.
    - **One rule for every error of this reading**: it is said on one line, `what a git reset may have moved is not
      checked`, with its cause and the command that asks (ADR-6.2), and the exit code stays the check's. Nothing it
      meets is a traceback, a refusal or a silence. Where the check itself could judge nothing, its refusal has said so,
      and the line is left out. The last line, which says that no check repeats this, is printed for lines told or not
      checked for their number, not for this one.
  - **What no hook judges.** A cherry-pick runs none of these hooks; `git merge --no-verify` skips
    `pre-merge-commit`, as `git commit --no-verify` skips `pre-commit`, and still runs `post-merge`. CI judges each
    of these on the pull request (UG-11.1), from the commits as they stand.
  - **What `setup hooks` prints** is four lines, in the order `pre-commit`, `pre-merge-commit`, `post-merge`,
    `post-rewrite`, each `wrote <path>` or `unchanged <path>`, and `--json` lists four items in that order. A
    `pre-merge-commit` hook carrying Tessera's marker and running `tessr system pre-commit` is Tessera's by its marker,
    so it is rewritten and prints `wrote`, and so is an absent `post-merge` or `post-rewrite` hook. `setup clear` and
    the uninstall recipe remove a hook of any of the four markers, in each form a build wrote.
  - **Not chosen.**
    - **A `pre-push` hook that judges the pushed commits again.** It would block a push that CI already refuses, so
      it adds no protection, and it would add a check on every push of every branch for a case that one warning
      already covers. For a rebase it would have to find the old tip in the reflog, by a guess.
    - **Reading the merged commits from `GIT_REFLOG_ACTION` or the parent process's arguments.** The first is a
      reflog message, not an interface. Both would need a second parser of git's options and revisions, and a `git
      pull` names `FETCH_HEAD`.
    - **Reading `.git/MERGE_MSG`.** Git writes it after this hook.
    - **Failing `pre-merge-commit` so that git writes `MERGE_HEAD` and leaves the merge to `git commit`.** That gives
      the exact verdict before the commit, but it would stop every merge that brings a citing line, a daily `git
      pull` among them, since the hook cannot tell which ones the history verdict changes.
    - **Refusing, in `pre-merge-commit`, a Citation that names no node of the merged tree.** Every history refuses
      it, so the merge would stop on a true finding; but the hook would name it with a code of its own reading, and
      the code decides the fix. The `post-merge` hook names it with CI's code at once, and `git reset --keep
      ORIG_HEAD` undoes the merge.
  - **Each hook is recognised by its own marker**, by section 2.11's rule: its first line `#!/bin/sh`, its second
    beginning `# Tessera pre-commit hook`, `# Tessera pre-merge-commit hook`, `# Tessera post-merge hook` or `# Tessera
    post-rewrite hook`; the rest of the line is a note, never matched. No marker begins with another, so no hook is
    taken for another.
  - **What `setup hooks` writes.** It reads the four paths before it writes any. It writes each hook whose bytes
    differ from this build's, a path that holds a hook Tessera did not write aside (below), and prints one line per
    hook, in the order above, `wrote <path>` or `unchanged <path>`:

    ```
    $ tessr setup hooks
    wrote .git/hooks/pre-commit
    wrote .git/hooks/pre-merge-commit
    wrote .git/hooks/post-merge
    wrote .git/hooks/post-rewrite
    $ tessr setup hooks
    unchanged .git/hooks/pre-commit
    unchanged .git/hooks/pre-merge-commit
    unchanged .git/hooks/post-merge
    unchanged .git/hooks/post-rewrite
    ```

    In a clone holding the `pre-commit` hook alone, `tessr init`'s hooks step, or `tessr setup hooks`, prints
    `unchanged .git/hooks/pre-commit`, then `wrote` for the other three. `--json` answers `"hooks"`, one `{"path",
    "changed"}` per hook in that order, and no `path` or `changed` at the top level.
  - **A hook Tessera did not write is kept, and never refused** (built on 2026-11-24; AC-421). Each path is
    judged alone, in the order above. A path that is free, or holds Tessera's hook, is
    written as above. A path that holds another hook is never written.

    *Amended* (built on 2026-11-24; AC-421): **the gate line must be the hook's first command.** A reader of
    single lines cannot see a function, a line continuation, a heredoc, `if …; then exit 0; fi` or `true && exit 0`,
    and each makes a line that never runs count. A hook is recognised as running the gate only when all of these
    hold, read in order from its first byte:
    - it holds no carriage return byte;
    - its first line is a `#!` line naming `sh`, `bash` or `zsh` and nothing after it: a path whose last component
      is that name, `#!/bin/sh`, or `/usr/bin/env` followed by that name, `#!/usr/bin/env bash`;
    - every following line up to the gate line is blank, or a comment, its first non-blank character `#`, or a
      line whose words are exactly one of `set -e`, `set -u`, `set -eu`, `set -ue`, `set -o
      errexit`, `set -o nounset`, a comment after them allowed: each only makes the shell stricter, and none can
      skip the gate line or change its verdict; the list is closed, so `set -o pipefail`, which `sh` refuses, and
      `set +e` are not in it;
    - the gate line's words, its indentation aside, are exactly `exec tessr system <hook>` or exactly `tessr system
      <hook> || exit $?`, `<hook>` the hook's own name, then nothing, or a comment, a word beginning with `#` and
      the rest of the line. For `post-rewrite`, `<hook>` is followed by `$1` or `"$1"`, the word git gives that hook.
      For the two hooks git runs once the work is made, the line printed is another (below).

    The first command of a script the named shell runs is reached, and either form carries its verdict to the
    hook's exit, whatever follows: `exec` replaces the shell, and `|| exit $?` leaves with the gate's code when it
    refuses. A line that runs the gate and goes on, `tessr system pre-commit; echo linted`, is neither form: the
    hook exits with `echo`'s 0, and the commit the gate refused is made. A recognised hook prints `unchanged
    <path>`, and `--json` lists it as `{"path", "changed": false}`. Every other hook is foreign, listed under
    `"foreign"`, and prints one notice, the first that applies:
    - a carriage return byte: `tessr: notice[hook]: <path>: its lines end in CR LF, which the shell cannot run as
      written`, `  next: convert that hook's line endings to LF, then: tessr setup hooks`; its path is also listed
      in `"crlf"`;
    - a line whose words, an `exec` before them aside, begin `tessr system <hook>`, a comment line aside, that is
      not the first command in one of those forms: `tessr: notice[hook]: <path>:<line>: this line runs tessr
      system <hook>, but only the hook's first command, in an exact form, is known to run with its verdict`, `  next:
      make it the first command of that hook, after its #! line: "tessr system <hook> || exit $?"`; `"lost"` lists it as
      `{"path", "line", "runs"}`, `line` the 1-based number of the line the notice names and `runs` the command that
      line runs, `tessr system <hook>`, the words the notice names. The door prints the notice from these fields alone
      and never reads the hook again: the judgement read the hook once, and a second reading could name a line the
      judgement did not see. A `pre-merge-commit` hook whose first command is `tessr system pre-commit`, in either form,
      gets this notice, its `runs` and its line naming `tessr system pre-commit` and its `next:` the merge's command:
      that gate would read the merge as a squash, which this section rules out;
    - otherwise, an interpreter other than `sh`, `bash` or `zsh` or no `#!` line included: `tessr: notice[hook]:
      <path>: a <hook> hook Tessera did not write, and tessr cannot see whether it runs tessr system <hook>: <what>
      checked here only if it does`, `<what>` being `commits are`, `merges are`, `merge commits are` or `rebases are`,
      with `  next: make this line the first command of that hook, or add it to the configuration of the tool that runs
      it: "tessr system <hook> || exit $?"`. The line to write stands between double quotes in both `next:` lines, as a
      value does (section 2.24.7).

    **A hook that git runs once the work is made keeps its own work.** Git ignores the exit of `post-merge` and of
    `post-rewrite`, so Tessera's verdict has nothing to stop there, and `|| exit $?` would only end the project's own
    hook at each finding. Both `next:` lines give `tessr system post-merge || true` for the first, and `tessr system
    post-rewrite $1 </dev/null || true` for the second: read from `/dev/null`, the command leaves the project's hook the
    list git gives it, and finds O in git's own record. Under `set -e` the hook goes on too. The hooks Tessera writes
    keep `exec`, and read the list. **What breaks if this is wrong:** put first as told, the line ended a project's
    `post-rewrite` hook at each finding, and with none left it an empty list, so whatever that hook carries from the
    old commits to the new was lost in silence.
    - **A line that still ends the hook is named.** In these two hooks, `tessr system <hook> || exit $?` is recognised
      only where no command follows it. Else `setup hooks` prints `tessr: notice[hook]: <path>:<line>: this line ends
      the hook at a finding, and the commands below it do not run`, its `next:` `write that line: "tessr system
      post-merge || true"`, or the line of `post-rewrite`. `"stops"` lists it as `{"path", "line", "runs"}`, and
      `"lost"` does not.
    - **With no `tessr` on the PATH**, the shell prints its own `tessr: not found` there, and the rest of the project's
      hook runs. The line does not name what was left unchecked, as the hooks Tessera writes do (AC-463): a line that
      told the two apart would be too long to paste.
    - **A tool that starts a command without a shell** takes the words before `</dev/null` and `||` alone, and gives the
      hook's own word, `rebase` or `amend`, in place of `$1`.

    No notice names a line that ends the script. **A hook a tool generates** (the pre-commit
    framework's, husky's from version 9, lefthook's) is rewritten by that tool, so a line put in it does not last:
    its gate goes in the tool's configuration. For the pre-commit framework, the hook ids `tessr-check` and
    `tessr-check-merge` in `.pre-commit-config.yaml`, then `pre-commit install --hook-type pre-commit --hook-type
    pre-merge-commit` (UG-7.5). Tessera reads no tool's configuration, so such a hook keeps the "cannot see" notice. **What breaks if
    this is wrong:** recognised anywhere in the file, a gate line inside a function, after a continuation, inside a
    heredoc, or after a conditional `exit 0` was reported `unchanged`, with no notice, and never ran: every commit
    through that hook went unjudged while the clone was told it was checked. **Accepted:** a hand-written hook that
    runs other checks before the gate is foreign until the gate line moves first; the notice says how.

    Either way `setup hooks`, and `init`'s step 4, exit 0: the step wrote what it may write, and no code refuses a
    hook Tessera did not write. Recognition reads the file git runs and nothing else: a hook manager whose file
    runs another
    script, lefthook, husky from version 9, the pre-commit framework, holds the line in its own configuration, and
    gets the notice, never a parser of that configuration. **What breaks if this is wrong:** refused, a project whose
    hook manager runs the gate from its own configuration could never complete `tessr init`, whose every `next:`
    before the landing ends with it (section 2.3), and adding the line the refusal names changed nothing: a loop. A
    parser per manager is a reader of formats Tessera does not own, each one stale at that manager's next release.
  - **The pre-commit framework runs the gate** (AC-421). The `tessr-check` entry of `.pre-commit-hooks.yaml` is
    `tessr system pre-commit`, at the `pre-commit` stage alone, and the `tessr-check-merge` entry is `tessr system
    pre-merge-commit`, at the `pre-merge-commit` stage, so a commit or a merge through the framework is judged by the
    program the hook `setup hooks` writes for it runs. The framework runs no `post-merge` or `post-rewrite` stage for
    this check, and a clone using it gets those two warnings only from `tessr setup hooks`. A commit through the
    framework keeps the commit hook's adoption, and its rule for a commit that holds no configuration before the first
    landing (ADR-8.2). Section 2.10's row follows. **What breaks if
    this is wrong:** `tessr check --tree staged --changed` keeps refusing a tree with no configuration, so, in a
    repository whose hooks the framework runs, every unrelated commit before the first landing is refused.
  - **The rest follows.** The `hooks` action's help line becomes `install the hooks: tessr check on what you commit
    or merge` (74 characters under `help --all`). `notice[hook]` keeps its test, the `pre-commit` hook alone: any
    file there silences it, a hook manager's included. One case is added: where that file is Tessera's own `pre-commit`
    hook and no `post-rewrite` hook stands, an earlier build wrote the hooks, and the same commands print `tessr:
    notice[hook]: this clone has no post-rewrite hook: what a rebase moves is not checked`, `  next: tessr setup hooks`.
    A hook manager runs `tessr system pre-merge-commit` from its
    `pre-merge-commit` list. `pre-commit install --hook-type pre-merge-commit` installs `tessr-check-merge`. The
    uninstall recipe deletes a hook whose second line begins with any of the four markers.
  - **A hook that finds no `tessr` refuses with a `next:`** (built on 2026-11-28; AC-463). Without it, in a clone
    whose PATH holds no `tessr`, a teammate who never installed it or a git client started with another PATH, the
    shell prints `exec: tessr: not found` and exits 127, and the commit stops with no word of why or of what to do.
    Each hook holds one line before its gate line, so the `pre-commit` hook `setup hooks` writes is:

    ```sh
    #!/bin/sh
    # Tessera pre-commit hook (tessr 0.1.0); edits are replaced.
    command -v tessr >/dev/null 2>&1 || { printf '%s\n' 'tessr: error[E-HOOK-TESSR]: pre-commit: this hook runs tessr, which is not on the PATH git gave it, so the commit is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.' '  next: uv tool install tessr' >&2; exit 1; }
    exec tessr system pre-commit
    ```

    The `pre-merge-commit` hook is the same, its own marker on the second line, its own gate line, and in its guard
    `pre-merge-commit:` as the location and `the merge` in place of `the commit`. The `post-merge` hook runs once the
    merge commit exists, so it cannot refuse, and its guard says what is true then: `tessr: error[E-HOOK-TESSR]:
    post-merge: this hook runs tessr, which is not on the PATH git gave it, so the merge it made is not checked;
    expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.`, then `  next: uv tool
    install tessr`. The `post-rewrite` hook's guard is the same, `post-rewrite:` as the location and `so what a rebase
    or an amend moved is not checked` in place of `so the merge it made is not checked`.
    - **What a commit then prints**, on standard error, the commit refused, exit 1, as a refusal of the gate is:

      ```
      tessr: error[E-HOOK-TESSR]: pre-commit: this hook runs tessr, which is not on the PATH git gave it, so the commit is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.
        next: uv tool install tessr
      ```

      `printf '%s\n'` prints each line as written, where an `echo` may read a backslash. The `next:` is one action
      (section 2.24.7), the install command UG-1.2 gives, and AC-463 runs it. The other way out, removing the hooks of a
      clone that is not to be checked, is in the message's `expected`, and in `tessr explain E-HOOK-TESSR`; UG-20.1
      lists the code, exit 1.
    - **Every form a build wrote is still recognised.** `setup hooks` recognises Tessera's hook by its marker
      (above), so a hook of the three-line form is replaced and prints `wrote <path>`. `setup clear` removes a hook
      whose bytes are either form, the three-line one or this one, of any version, and keeps any other as it does
      now. For a hook Tessera did not write, the guard line written for that hook's name, byte for byte, its
      indentation aside, joins the `set` lines that may stand between the `#!` line and the gate line: it ends the
      shell with 1 or does nothing, so it never skips the gate or changes its verdict. A hook that copies either
      form under another second line is therefore recognised as running the gate.
    - **What breaks if this is wrong.** Without the guard, a teammate without `tessr` meets `not found` at every
      commit, then removes the hook or commits with `--no-verify`, and the gate is gone from that clone with nothing
      to say so. Recognised by `setup clear` in its three-line form alone, every hook `setup hooks` rewrote is kept
      by a clear, listed as kept, and goes on running a gate in a repository that no longer holds Tessera.
    - **The install line is the package index's** (*amended* on 2026-12-17). The line is `uv tool install tessr`:
      the hook's `next:`, the block of UG-1.1 and the README's Quickstart, one string of the build as before. Without `uv`, the install is `python3 -m pip install tessr`
      into the virtual environment UG-1.1 names, with no clone. Both install the newest release, and a development
      release while the index holds no other.
      - **Hooks already written keep their line.** A hook a build wrote holds its guard as bytes, so it goes on
        printing `next: uv tool install git+https://github.com/CodeRoasted/tessera`. That line still installs a
        working `tessr`: the newest build of the source repository's `main`, never older than the newest release.
        Nothing tells its clone to rewrite it, since what it prints is not wrong. `tessr setup hooks` rewrites it to
        the new line, as it rewrites any hook of an earlier build, and prints `wrote`.
      - **Every guard a build wrote is recognised.** `setup clear` deletes a four-line hook whose guard holds either
        install line, of any version. A hook Tessera did not write may hold the guard of either line among its `set`
        lines. The build keeps the lines it ever wrote as a list beside the current one, so a later change of the
        line adds to the list.
      - **Main's build stays one sentence away.** UG-1.1 and the README give the new line as the install. Each adds one
        sentence after it: the newest build of `main`, ahead of the releases, is `uv tool install
        git+https://github.com/CodeRoasted/tessera`, and moving from it to the releases is `uv tool install
        --reinstall tessr`. That is the line a hook written before this change prints, so a reader who meets it there
        finds it named. It is never a block or a `next:`: a newcomer gets one command.
      - **Moving from main's build takes `--reinstall`** (amended on 2026-12-17, measured that day, `tessr
        0.1.0.dev1` on the index). Over an install of the `git+` line, `uv tool install tessr` exits 0 and prints
        `Installed 1 executable`, yet keeps the git build (`0.1.0.dev1+unreleased`). So does `uv tool install
        tessr==0.1.0.dev1`, since a version with a local label matches the release it labels (PEP 440). Only `uv tool
        install --reinstall tessr` replaces it with the index's wheel. Every sentence that tells an existing user to
        switch gives that command. The fresh install stays `uv tool install tessr`, since it is what a newcomer runs
        and what the hook prints where no `tessr` is found.
        - **What breaks if this is wrong.** Without `--reinstall` in the switching sentence, a user told to move to the
          releases runs a command that succeeds and changes nothing, and goes on running main's build with no word
          of it. With `--reinstall` in the fresh line too, the line works everywhere, but every install and every
          hook's `next:` carries a flag that only a user moving from another source needs. A user whose `tessr` is
          installed but off the hook's PATH gets nothing from either line, since the fix there is the PATH.
      - **Why.** The index serves a built wheel, so the install builds nothing and needs no git. It installs a
        release, not whatever `main` holds that minute, and it is the channel the cloud plugin pins.
      - **What breaks if this is wrong.** Recognised by its current guard alone, every hook written before the
        change would be kept by a clear, as above, and go on running a gate in a repository that no longer holds
        Tessera. Rewritten automatically, a hook would change in a clone that never asked, against the rule that only
        `setup hooks` writes one. Landed before the upload, the line would install nothing: it waits for the upload,
        and for the check that an empty `uv` cache installs the release.
- **What union leaves open.** A line outside every row, edited on both sides, is kept twice with no finding, in a
  file of table rows as in any file; such lines are a file's title and preamble.
- **Why.** The product's promise is that two branches never collide; with a File registry the ids did not, and the
  file always did. **What breaks if this is wrong:** written for heading rows, a merge moves one Entry's text under
  another Entry's heading, the Ledger binding both ids, and no gate says so. Written without the markers refusal,
  the conflict union does not remove passes `check` and the commit hook, and lands markers in the Entry.

### 2.19. `setup declare`: a Registry over a folder of existing documents

Built on 2026-11-16, with section 2.1's table, section 2.2's help text, UG-1.2, UG-2.1, UG-19.4 and UG-20.3 rewritten
to it. *Amended* (built on 2026-11-18; RUL-167.6, RUL-169.6, ADR-32.2.12): `--global` declares the Global registry over
a file.

- **It is `init`'s draft for one folder the user names.** It appends to the working tree's
  `.tessera/registries.toml` one Registry table at `<path>`, then what `tessr setup detect <key>` proposes for it,
  in one write. It writes no other file, never commits, never renames a file and never edits a document. For a
  folder `docs/specs` holding two unnumbered documents, the file gains, after one empty line:

  ```
  [registries.specs]
  prefix = "SPEC"
  title = "Specifications"
  counter_start = 1
  check_links = false

  [registries.specs.storage]
  kind = "directory"
  path = "docs/specs"
  ```

  followed by any key detection proposes: `file_name`, `exclude`, the Document form (UGD-2, UG-14.1).
  `check_links = false` is written as `init` writes it for a Registry it finds over existing documents (section
  2.14).
- *Amended* (built on 2026-11-24; AC-421): when `setup declare` creates the configuration file, it also writes the
  commit hooks, as `init`'s draft does before the landing, a hook Tessera did not write kept as section 2.18 keeps
  it, so that the first configuration's commit is judged on this route too.
- **`<path>`** is a folder of the working tree, relative to the working directory, written as `tessr adopt` takes
  a path. It is refused `E-DECLARE-PATH` when it is no folder, when it is the repository root or lies under `.git`
  or `.tessera`, or when it holds a tab or a line break. Any defect of the configuration the write would give, a
  folder inside another Registry's storage among them (UGD-15, S3), is refused as `tessr setup validate --worktree` refuses
  it, with its code and its `next:`, and nothing is written.
- *Amended* (built on 2026-11-29; RUL-182.1): **`.` is a path.** `tessr setup declare .` declares a Registry at the
  repository root with `candidates = "named"` (ADR-5.2) and the template `setup detect` proposes over the markdown
  files directly at the root, or `{PREFIX}-{n}.md` with no numbered file there. Its key is `--key`, else the key
  section 2.14's list gives the prefix the names state, else that prefix in lowercase; with no prefix stated and no
  `--key`, it is refused `E-DECLARE-PREFIX`, its `next:` naming both `--key` and `--prefix`, since the root has no
  last component to take a key from. `E-DECLARE-PATH` is no longer raised for the root, and stays for a file, a
  missing folder, `.git`, `.tessera`, a tab and a line break.
- *Amended* on 2026-12-06 (RUL-199): **`--candidates`, and the folder that holds
  another numbering.** `tessr setup declare <path> --candidates named` writes `candidates = "named"` in the storage
  table (ADR-5.2), and `--candidates all` writes no line, whatever the draft would propose. A value other than the
  two, or the option with `--global`, is `E-CLI-USAGE`.
  - **Without the option, the draft writes `"named"` in two cases**: the root, as above, and a folder that holds below
    it another Registry's storage, declared or drafted, or a sub-folder that holds a numbering of its own, as `init`'s
    draft reads one (section 2.14). It prints `candidates: named, since <sub-folder> holds a numbering of its own`,
    and the files of that sub-folder are in no `not numbered` count. So a nested numbering is declared by two
    commands, in either order: the outer folder, then `tessr setup declare <sub-folder> --key <key> --prefix
    <PREFIX>`, which S3 then accepts.
  - **The hint names the option.** The line built reads `hint: <n> files of <key> are not numbered; if they are not
    records, declare candidates = "named"`, which names an edit by hand. It becomes `hint: <n> files of <key> are not
    numbered; if they are not records: tessr setup declare <path> … --candidates named`, the command as typed with the
    option added.
  - **A Registry already declared keeps its line**: changing `candidates` on a landed Registry is an edit of the
    configuration, as it is today, and no command is decided for it.
  - **What breaks if this is wrong.** Written by default wherever a file is unnumbered, `"named"` would leave out a
    record that waits for its number, in silence; the two cases above are those where the tree itself shows that the
    other files belong to another numbering.
- *Amended* on 2026-12-06 (RUL-199): **`--reused`, and the history read before the
  write.** `tessr setup declare` makes the history read of the Registry it declares (ADR-5.2) before it writes. Where
  the read finds numbers given to two documents, the command refuses with every `E-HISTORY-NUMBER` finding and the
  `history:` line, writes nothing, and exits 1; `--plan` prints the same and exits 1.
  - **Its `next:` is the declaration that keeps the history**: the command as typed, with `--reused <id>` once for
    each number the findings name, ascending: `tessr setup declare proposals --key proposals --prefix SE --reused
    SE-50 --reused SE-87`. The move of the Horizon stands in the `history:` line, with what it leaves read.
  - **`--reused <id>`** (repeatable) takes an id of the Registry being declared, read whatever its padding. For each,
    the command writes the number and the commit that deleted its earlier document into `[registries.<key>.reused]`,
    in the same write as the declaration. A number the history read gave to one document is refused
    `E-HISTORY-REUSED`, nothing written: `<id>: the history read gives <n> to one document; expected a number
    E-HISTORY-NUMBER names, found <id>`. A number named by a finding and by no option keeps the refusal above.
    - *Amended* on 2026-12-07 (RUL-199): **each refusal of an option names a command that
      runs.**
      - **`E-HISTORY-REUSED`'s `next:`** is the line of the refusal above: the command as typed with `--reused`
        once for each number the read gives to two documents, ascending, and for no other; with none, the command
        as typed with no `--reused`. It never drops a `--reused` the read needs: the command with none at all is
        refused again, by `E-HISTORY-NUMBER`, for the numbers the owner had named rightly.
      - **A `--reused` that is no id of the Registry**, `--reused SE50` or `--reused XX-50` under `SE`, is refused
        `E-CLI-USAGE` before the read, nothing written: `--reused takes an id of the registry <key>; expected
        <PREFIX>-<n>, found <given>`. Its `next:` is the command as typed less each `--reused` that is no id of the
        Registry, every other option kept as typed. Run, it either writes the declaration, the history needing no
        more, or is refused with the line above. It holds no placeholder: `--reused <PREFIX>-<n>` is refused by the
        shell, which reads `<` and `>` as redirections.
      - **What breaks if this is wrong.** A `next:` that drops a right `--reused` leads to a second refusal; one that
        holds a placeholder fails as pasted.
  - **`init` refuses the same way** (decided, not built) for a folder its draft would declare: it leaves that folder undeclared, prints the
    findings and the `history:` line, and names the command above on the folder's `not declared:` line.
  - **What breaks if this is wrong.** A declaration written over such a history is refused at its commit, and its
    `next:`, which names that commit, leads to an error (section 2.24.2).
- **The key, the prefix and the title.**
  - A folder `init`'s draft recognises (section 2.14) takes the draft's key, prefix and title: `docs/rulings` is
    `rulings`, `RUL`, `Rulings`.
  - Any other folder takes its key from its last component: lowercased, each run of characters outside `a-z` and
    `0-9` made one `-`, a `-` at either end removed, cut to 32 characters. Its title is that key with each `-` a
    space and its first letter in capital: `design-notes` is `Design notes`. It takes no prefix by default, since a
    prefix stays taken once a Ledger records it (section 2.14): without `--prefix` it is refused, and the
    refusal's `next:` names the whole command with the prefix suggested, the key's letters and digits in capitals,
    cut to 8 characters:

    ```
    $ tessr setup declare docs/specs
    tessr: error[E-DECLARE-PREFIX]: docs/specs: tessr knows no prefix for this folder, and a prefix stays taken once its ledger exists; expected --prefix, found none.
      next: choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists: tessr setup declare docs/specs --key specs --prefix SPECS
    ```

  - `--key`, `--prefix` and `--title` replace what was derived. A key that derives to nothing the key grammar
    takes is refused `E-DECLARE-PREFIX` too, its `next:` naming `--key <key> --prefix <PREFIX>`.
  - A key or a prefix that a Registry or the Global registry declares, or that a Ledger records, is refused
    `E-DECLARE-TAKEN`, located at `registries.<key>`, its `next:` naming the whole command with `--key <key>` or
    `--prefix <PREFIX>` to choose.
- **A declaration lands alone** (ADR-8.2). The working tree's configuration may differ from the default branch's,
  as last fetched, only by registries it adds: another change in flight is refused `E-DECLARE-MIXED`, at
  `.tessera/registries.toml`, its `next:` `land or undo the configuration change in flight, which git diff --
  .tessera/registries.toml shows, then declare again: tessr setup declare docs/specs --prefix SPEC`, the command as it
  was run, so that the command ends the line (AC-39). Two folders declared one after the other make one declaration,
  landed by one commit.
- **What it prints**, in this order: `declared <key> at <path>: prefix <PREFIX>, title "<title>"`; the diff of
  `.tessera/registries.toml`, before the write against after it, in `setup detect`'s form; `wrote the working-tree
  configuration (not committed)`; the coverage lines `tessr setup detect <key> --plan` prints once the write is
  made; the `configuration:` line `setup detect` prints; then the `next:`. For `docs/specs`, with a remote, on the
  default branch:

  ```
  $ tessr setup declare docs/specs --prefix SPEC --title Specifications
  declared specs at docs/specs: prefix SPEC, title "Specifications"
  --- a/.tessera/registries.toml
  +++ b/.tessera/registries.toml
  @@ -14,3 +14,13 @@
   [registries.adr.storage]
   kind = "directory"
   path = "docs/adr"
  +
  +[registries.specs]
  +prefix = "SPEC"
  +title = "Specifications"
  +counter_start = 1
  +check_links = false
  +
  +[registries.specs.storage]
  +kind = "directory"
  +path = "docs/specs"
  wrote the working-tree configuration (not committed)
  specs: file_name {PREFIX}-{n}.md (unchanged)
    docs/specs/auth-handshake.md	not numbered (unregistered until adopted)
    docs/specs/wire-format.md	not numbered (unregistered until adopted)
    document form: the default (no document table)
    shape: 2 entries, the longest 1 line
    shape: no field and no section is held by two entries, so none is proposed
  configuration: working tree (detect proposes against it); declared set from default branch at 20dd8e32c610
  next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr setup converge && tessr adopt docs/specs --plan
  ```

  `--plan` prints `would declare` in place of `declared`, then the diff, the coverage and the `configuration:` line,
  and writes nothing; it prints no `next:`. `--json` answers `setup detect`'s object for the key, with `declared`,
  `{"key", "prefix", "title", "path"}`, and `next`, that line's text or null.
- **Its `next:`** follows the files, never the run, by the rule of section 2.12, the message `Declare Tessera
  registries`, `init`'s:

  | Where | `next:` |
  |---|---|
  | on the default branch, with a remote | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push <remote> <branch> && tessr setup converge && tessr adopt <path>… --plan` |
  | on the default branch, in Local mode | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && tessr setup converge && tessr adopt <path>… --plan` |
  | on another branch or a detached `HEAD`, with a remote | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml; then land that commit on <branch> (merge or pull request), and adopt its documents: git fetch <remote> && tessr setup converge && tessr adopt <path>… --plan` |
  | on another branch or a detached `HEAD`, in Local mode | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml; then land that commit on <branch> (merge or cherry-pick), and adopt its documents: tessr setup converge && tessr adopt <path>… --plan` |

  Each `git add` also names the documents that the declaration brings, below.
  `<path>…` is the storage path of each Registry the working tree declares and the default branch, as last fetched,
  does not, in key order. Committed but not landed, the line is the landing, then the adoption. When the proposal
  prints a `rename:` line, the `next:` starts `run each rename: line above, then `. `tessr setup converge` asks for the
  word that starts the Ledger (ADR-2.2) and adopts the numbered files under the numbers they state, then `tessr adopt`
  plans the others (UG-2.1). The `git fetch` of the other branches' rows is section 2.24.2's.
  - **The line names documents, never a folder.** An agent runs it unread, and on the default branch it pushes. `git add
    <folder>` would publish the `.env` that the folder holds, and for a Registry at the root the whole working tree. A
    declaration **brings** the documents that the default branch, as last fetched, does not hold: the candidates
    (ADR-5.2) of the registries it adds. `git add` names each one that git shows as untracked or changed, by the name
    that the `rename:` lines give it, and no other file of the folder: neither its `README.md`, nor an edit under way
    in a document that has landed. With `--global`, the names file is such a document, whether the command created it
    or found it untracked.
    - **More than ten.** For a Registry that brings more than ten, `git add` names `"<folder>/*.md"`, or `"*.md"` at the
      root, where that takes fewer operands. `":(exclude)<path>"` follows for each other markdown file under the
      folder that git shows as untracked or changed. Two hundred documents beside a new `README.md` read `git add
      "docs/specs/*.md" ":(exclude)docs/specs/README.md"`.
    - **What is staged stays staged.** Each `git commit` of the line ends with ` -- ` and the operands of its `git add`,
      then the old name of each renamed document the index holds. git then commits those paths alone, whatever the index
      holds when the line runs.
    - **Rejected:** a `git commit -m "…"` with no paths where nothing else is staged. The line is shorter, and commits
      what its reader stages before he pastes it. Also rejected: a file of paths for `--pathspec-from-file`. The reader
      would commit what the line does not show, from a list that ages.
    - **What breaks if this is wrong.** One pasted line pushes a key, and no later commit takes it back.
  - **Documents with no number land before the declaration.** The commit hook refuses a commit that declares a Registry
    and brings it an unnumbered document (AC-135). So when a Registry brings an unnumbered document, the line lands
    every document that Registry brings first. On the default branch it starts `git add <document>… && git commit -m
    "Add the documents" -- <document>… && git push <remote> <branch> && `, then the row above. On another branch, the
    declaration waits: `git add <document>… && git commit -m "Add the documents" -- <document>…; then land that commit
    on <branch> (merge or pull request), and run it again: git fetch <remote> && tessr setup declare <path>`, whose
    refusal, `E-DECLARE-KNOWN`, gives the row above. In Local mode there is no push and no fetch. Once the documents are
    committed, the line starts at their landing, `land the commit of the documents on <branch>` on another branch. The
    first landing's lines (section 2.12) start the same way. A branch with no commit keeps its one commit (ADR-8.2).
    **Rejected:** the configuration committed alone and the documents left untracked. The adoption then publishes
    `NOTE-1` for a file no other clone holds, what section 2.21 closed.
  Both shapes on the default branch were run pasted whole after the write this section describes, made by hand and
  by `tessr setup detect specs`: each ended with `adopted SPEC-1` and `adopted SPEC-2`, and `tessr check` then
  printed `✓ 0 findings`.
- *Amended* (RUL-168): before the `configuration:` line it computes the debt the declaration
  brings and asks, for each folder of a normal file that gains findings, whether it is debt, history, excluded, or
  fixed; it writes the answers in the same write, which the declaration carries in its one commit (section 2.25).
- **Run again on a folder already declared**, it is refused `E-DECLARE-KNOWN`, at the path, and its `next:` is the
  same line while the declaration is not landed, then `tessr status <key>` once it is.
  - *Amended* (decided and built on 2026-12-01): **given an answer, the refusal names the hand edit.** Run with `--debt`, `--history` or `--exclude` on a folder already declared, the owner asks to classify
    findings of a Registry that already exists, and no command does that before going public: one, `tessr setup detect
    --debt`, is kept for after. The refusal stands, and its `next:` names the edit of each list the options answer, in
    `.tessera/registries.toml`, committed alone on the Default branch, an outcome-only change (ADR-8.2). Once the
    declaration is landed, given `--debt docs/guides --history "CHANGELOG.md"`:

    ```
      next: add each file of docs/guides that holds a finding to citations.debt, and "CHANGELOG.md" to citations.history, in .tessera/registries.toml by hand, and commit that change alone on the default branch
    ```

    A folder given to `--debt` reads `each file of <folder> that holds a finding`, a file at the root `"<path>"`, and
    a pattern is quoted, as a value is (section 2.24.11). The lists come in the order `debt`, `history`, `exclude`,
    each option's operands in the order typed and joined by ` and `; three lists read `A to citations.debt, B to
    citations.history, and C to citations.exclude, in …`; with one list, `add "docs/old/**" to citations.exclude in
    .tessera/registries.toml by hand, and commit that change alone on the default branch`. While the declaration is
    not landed, the words stop before `, and commit`, and the landing line above follows them after `; `: the outcome
    lists ride in the declaration's one commit (section 2.25). `--fix` alone writes nothing and keeps the line above.
    The line holds no command: which branch the edit is committed on is the owner's, and a command line would commit
    on whatever branch the reader stands on. **What breaks if this is wrong:** the refusal names the landing or
    `tessr status`, which the owner has done, and an owner who asked for debt is given no route to it; a command
    offered instead is one built under pressure before going public, which this decision rules out.
- **The refusals that met the lazy user name it.** `tessr setup detect <operand>` and `tessr adopt <operand>`, given
  a folder of the working tree that no Registry's storage holds, refuse (`E-MINT-REGISTRY`, `E-ADOPT-OUTSIDE`), and
  their `next:` is the `setup declare` command for that folder: `tessr setup declare docs/rulings` for a folder the
  draft recognises, else `declare the registry first, its key permanent and its prefix taken for good once its ledger
  exists: tessr setup declare docs/specs --key specs --prefix SPECS`.
  - *Amended* (decided and built on 2026-11-27): **one code for an undeclared key, and a
    prefix that is taken, never called permanent.** `setup detect` refuses a key no Registry declares
    `E-MINT-REGISTRY`, the code every verb gives it, and `E-DETECT-REGISTRY` leaves the catalogue: one case has one
    code. The `next:` says `its key permanent and its prefix taken for good`: a Registry's key names its Ledger and
    never changes, while its prefix can be changed (UG-16.5), and a prefix a Ledger records stays that Registry's.
- **The help.** `setup`'s line in the short help becomes `one init step: declare, detect, validate, converge, hooks,
  agents` (78 characters with its indent), and `declare` is its first action: `declare     declare a registry over a
  folder of documents already there`.
- **Why.** Declaring a Registry over unnumbered documents took eight lines of TOML copied from UG-2.1, and both
  refusals the user met said "declare the registry first" without saying how. `setup` holds init's steps, and the
  draft is the step that declares; a declaration is the configuration change ADR-8.2 names, which lands alone.
  **Alternatives rejected:** `tessr setup detect <folder> --declare`, a flag that makes an operand a path where it
  is a key, the two meanings section 2.16 refuses a prefix in a key's place; `tessr registry add`, a group whose
  commands rewrite a declared Registry's files and refuse a dirty tree, while this one only declares. **What breaks
  if this is wrong:** a derived prefix written by default makes a guessed prefix permanent through one pasted line;
  a declaration written beside another change in flight makes its commit refused `E-CHECK-DECLARE`.

### 2.20. The stamp in one line, and in full under `--verbose`

Built on 2026-11-16, with section 2.1's table, ADR-8.2's stamp sentence, section 2.8's stamp bullet, UG-9.1, UG-4.4,
UG-7.1, UGD-4, UG-4.3, UG-19.4 and the `POST /v1/registry` row of UG-21 rewritten to it; `status
<registry>`'s Ledger digest was decided on 2026-11-15.

- **By default, `check`, `brief`, `resolve` and `status <registry>` print their stamp as one line**, where the
  block stands today: `check`'s last line, `brief`'s first, the last of `resolve` and of `status <registry>`. The
  commit hook prints what `check` prints (UG-7.5), so its refusal ends with the line too. `tessr fix --plan`, `sync`
  and the plans that print one `configuration:` line are unchanged.
- **The line:**

  ```
  stamp: <tree> · <configuration> · ledgers <digest>
  ```

  its parts separated by ` · ` (U+00B7 between two spaces), a part absent where today's block has no such line,
  but for the ledgers part of `status <registry>` (below):

  | Part | Form |
  |---|---|
  | `<tree>` | `commit <12 hex>`; `worktree <12 hex>` or `staged <12 hex>`, the first 12 hex digits of `HEAD` (twelve `0` with no commit), followed, when paths differ, by `, <k> paths differ (<12 hex>)`, `1 path differs` for one, the digest of UG-4.3; then, under `--propose`, `, proposed <path> <12 hex>`, the blob's first digits. `resolve` prints none, as today. |
  | `<configuration>` | `default branch <12 hex>`, followed by ` (your working tree differs)` when today's line names the files that differ, ` (your working tree differs, read once on <default branch>)` when they include `.tessera/registries.toml` (built on 2026-11-18; the CLI writes `<default branch>` from the `"branch"` key the default form of `--json`'s `configuration` carries, `{"source": "default", "commit", "branch", "worktree_differs"}`, filled by the engine from the Desired state's default branch, and in that form only); or the Judged tree's own configuration as today's line writes it: `staged (declares notes)`, `staged (relocates adr)`, `staged (reforms adr)`, `staged (default branch at schema <n>, this tool reads schema <m>)`. Absent when the run stopped before choosing one. |
  | `ledgers <digest>` | the 12 hex digits of section 2.8, over every Ledger the configuration declares, an absent one with an empty head; then ` (fetched by this run)` after a lazy fetch, ` (stated fetched)` under `--fetched`, ` (fetched earlier)` as section 2.8 says. `check` computes it from the heads its answer carries, so its `--json` is unchanged. `ledgers none read` when today's block says `ledgers: none read`. |

  The clause naming a tightening read from the tree, and the one naming the list-only ignore list, are printed under
  `--verbose` alone: each is a function of the Judged tree and the default branch's commit, both in the line.
- **Examples**, each the one line of an output whose block was taken in a throwaway repository on 2026-11-15:

  ```
  $ tessr check
  ✓ 0 findings
  stamp: worktree cc46b5ae2b7a · default branch cc46b5ae2b7a · ledgers 38519b3f8bc3
  $ tessr brief SPEC-1
  stamp: worktree 92de5e85ae8c, 3 paths differ (9b916b948f01) · default branch 92de5e85ae8c · ledgers 8b19faca4d54
  resolved: address SPEC-1
  …
  $ tessr resolve JOB-1.plan
  JOB-1.plan	docs/tasks.md:11-14	bytes 70-104	bound
  stamp: default branch cc46b5ae2b7a · ledgers 38519b3f8bc3
  $ tessr status risk
  risk RISK "Risks" · durable · file docs/risks.md · counter 4 · 4 active, 0 retired, 0 released, 0 removed · forms: id
  RISK-1 "Vendor lock-in" · bound · docs/risks.md:5
  …
  stamp: worktree cc46b5ae2b7a · default branch cc46b5ae2b7a · ledgers 38519b3f8bc3
  ```

  `38519b3f8bc3` is the digest `tessr brief` printed at the same four Ledger heads, recomputed from the four heads
  `tessr check` printed: one digest, whichever command reads the heads.
- **`status <registry>` names the Ledger heads it read** (decided on 2026-11-15). Its counter and its states are read
  from the Ledger, and its stamp named no head, so two runs at one stamp could show two counters. Its `--json` gains
  `"ledger_digest"`, the digest above, and `"fetched"`; its line ends with `ledgers <digest>`, and its `--verbose` block
  with the line `ledgers: <12 hex>`, each with the words that say how it was fetched, as `brief`'s does.
- **`--verbose` prints the block of today, byte for byte, in the same place**, `status <registry>`'s with its
  `ledgers:` line added. It is an option of these four
  commands alone, of `status` only with a Registry, as `--tree` and `--offset` are (section 2.4); on any other
  command, or on `status` alone, it is refused `E-CLI-USAGE` as an unknown option is. It changes no byte of
  `--json`. There is no short form, as no other option has one. Each of the four commands' `-h` lists it:

  ```
    --verbose         print the stamp in full: the coordinate, the configuration
                      and each ledger head
  ```
- **What the line keeps, and why that is enough.** An answer is a function of the Judged tree, the configuration,
  the Ledger heads and the build (section 2.8). The line names the first three: the tree by its `HEAD` and the
  digest of the paths that differ, the configuration by its source and commit, the heads by their digest, and the
  statement of freshness that changes `next:` lines. Two runs whose lines are equal read the same inputs, as two
  equal blocks do, unless two 48-bit prefixes collide; a reader who compares full ids reads `--verbose` or `--json`.
  `--json` is unchanged but for `status <registry>`'s `ledger_digest` and `fetched`.
  The line is uncoloured, as the block is.
- **Why.** A clean `check` printed five lines for one of verdict, one more per declared Registry, and `brief` three
  before its content (the second lazy-user audit). **What breaks if this is wrong:** a line without the Ledger
  digest shows two answers judged at different heads under one stamp, the gap section 2.8, point 4, closed; a line
  without `fetched by this run` hides why two runs' `next:` lines differ; a line without the digest of the paths
  that differ gives one stamp to two working trees.

### 2.21. Adopting documents already there: every `next:` of the route names a command that works

Decided (from the dry run on a private documentation repository of 2026-11-16, where 40 decision records were adopted with 0 documents
modified only by a route no `next:` named). Built: *Detection reads only what a template reads*, and *`detect` writes
no change the gate refuses* for a change in flight; *`registry move --plan` previews the configuration it
writes*; *`adopt` never numbers a file the working tree's configuration excludes or names otherwise*. The rule every
item below applies: a `next:` met on the way from `tessr
init` to an adopted Registry names a command that, run as printed, passes or moves to the next step, and never asks
for a true Citation or a document's name to change. As in every record (ADR-1.2), an item is built unless it is
marked decided, not built.

- **`init` finds folders by their name and by their numbered files** (section 2.14 amended). Built on 2026-11-16.
  - It reads the folders of the default branch's tracked files, or of the index in Local mode before a first commit,
    skipping every path with a component that starts with `.`.
    - **Before a first commit, it also reads what `git add` would add** (built on 2026-11-17; from the build of this
      item). With no commit on the branch it drafts on, `init` reads the index and the untracked files git does not
      ignore, `git ls-files --cached --others --exclude-standard`, one process: a user who runs `git init`, writes
      documents and runs `tessr init` before any `git add` gets the Registries of those documents, never `adr` at a
      `docs/adr` beside them. The draft's `next:` then adds each untracked document of a drafted Registry with the
      configuration, `git add .tessera/registries.toml <document>… && git commit -m "Declare Tessera registries" --
      .tessera/registries.toml <document>… && …` (section 2.24.2), so the first adoption, which reads the default
      branch's commit, finds them. An ignored file is never read, and a folder holding only ignored files is no folder
      of documents. Not chosen: refusing with `git add -A && tessr init`, a `next:` that stages every untracked file of
      the repository, secrets and build output included, to answer a question about markdown folders.
  - A folder is **recognised by name** when its last component, lowercased, each run of characters outside `a-z` and
    `0-9` made one `-` and a `-` at either end removed, is the last component of a folder of section 2.14's list:
    `adr`, `decisions`, `design`, `design-notes`, `acceptance`, `roadmap`, `rulings`, `wip`. `technical_docs/adr` is
    `adr` and `technical_docs/design_notes` is `design-notes`, each with the key, prefix and title of the list. Two
    folders recognised as one key keep the existing rule: the first in byte order is drafted, the other reported.
  - A folder is **numbered** when two or more markdown files directly in it are numbered by one of `tessr setup
    detect`'s candidate templates (UGD-2). `init` never declares a numbered folder it does not recognise by name: it
    prints its `tessr setup declare` line, with `--prefix` filled when every numbered name states one prefix
    (`CR-1-change.md` states `CR`), and `<PREFIX>` otherwise.
    - **A second numbering of a drafted prefix is never offered as a Registry** (built on 2026-11-17; RUL-156.3). When
      at least one numbered file of such a folder has a root title whose id lead (ADR-4.2) states a prefix the draft
      declares for another folder, and none states another prefix, the folder holds a second numbering of that
      prefix, a history renumbered since or a copy, and declaring it would give one prefix two numberings. Its line
      names no declaration: `not declared: technical_docs/history/adr-v1 holds 10 numbered documents titled under ADR,
      the prefix of adr at technical_docs/adr; if it is a history under another numbering, list
      "technical_docs/history/adr-v1/**" in citations.exclude`, the pattern being the folder's own path followed by
      `/**`.
      Once the draft holds the exclusion, the line says so rather than advise it (built on 2026-11-18; RUL-166.1):
      `excluded: technical_docs/history/adr-v1 holds 10 numbered documents titled under ADR, the prefix of adr at
      technical_docs/adr: "technical_docs/history/adr-v1/**" is in citations.exclude`, after the questions at a terminal
      and under `--defaults`, with the pattern as answered; `--plan` prints the same line with `would exclude:` in place
      of `excluded:`; an answer of `judge` prints `judged as it stands: <folder>`, and `declare` its `drafted` line.
      `init` writes the exclusion only as the default answer of its question (ADR-26.2.23, RUL-165.2): at a terminal
      the user confirms, widens or refuses it, `--defaults` takes it, and `citations.exclude` is the mechanism RUL-156.3
      names for it. `--json` gives `"reason": "second-numbering"`, `"prefix"` and
      `"exclude"`, that pattern, and no `"command"`.
      - **The title forms it reads** (built on 2026-11-17; RUL-162.3). A root title states a prefix P when its text, the
        heading's inline content trimmed, begins with P exactly, in its case, then `-` or one space, then one or more
        digits, padded or not, then either the end of the title or one of `:`, ` —`, ` –`, ` -`, `.` or a space. So
        `# ADR 0001: Use Postgres`, `# ADR-0042 — Cache` and `# ADR 7` state `ADR`, and `# Adr 1`, `# ADRs 1` and
        `# The ADR 1 review` state nothing. Only the root title is read, never the body, so no prose is taken for a
        numbering. The folder's numbers may overlap the drafted Registry's own: a history numbered 1 to 76 beside
        records numbered 1 to 40 is the case the line exists for.
  - **It never invents a Registry beside documents it did not recognise** (RUL-156, decided on
    2026-11-16). A **folder of documents** is a folder other than the repository root, with no component starting with
    `.`, holding directly a markdown file the reading above finds. Without `--preset`:
    - a repository holding no folder of documents gets the default, `adr` at `docs/adr`, as before: there is nothing
      a guessed folder could hide;
    - a repository holding folders of documents, none recognised, gets no draft: `init` prints its `not declared:`
      lines, writes no file and refuses `E-INIT-EMPTY`, exit 1, whose `next:` is `declare the folder that holds your
      documents, as a not declared: line above names it: tessr setup declare <folder> --prefix <PREFIX>; or create
      the conventional one: mkdir -p docs/adr && tessr setup declare docs/adr`. `tessr setup declare` then writes the
      configuration's `[project]` and `[allocator]` tables as the draft writes them when no
      `.tessera/registries.toml` exists;
    - a repository whose folders of documents are none numbered and none recognised, its documents prose, is
      asked the default Registry with no as its default, `<n> folders of documents, none numbered or recognised.
      Create docs/adr as a registry of decision records? [y/N]` (amended on 2026-12-04, from a newcomer's run on
      such a repository, which ended `nothing declared` with a `next:` that dropped `--prefix`, and whose `--plan`
      said it would write a configuration declaring nothing). A yes drafts `adr` at `docs/adr`; a no, Enter and
      `--defaults` refuse `E-INIT-EMPTY` as above, its `next:` the same less `as a not declared: line above names
      it`, since no such line prints; `--plan` prints the question, then `would write nothing: no registry
      declared` and that `next:`, exit 0;
    - a repository holding a recognised folder gets a Registry for each, and a `not declared:` line for every other
      numbered folder.

    A preset still declares its registries at their folders, since the user named it.
  - **Numbered records at the repository root are moved into a folder, never numbered a second time beside it**
    (decided and built on 2026-11-29, from the second quickstart run, where 17 decision records at the root,
    `adr-001-use-adrs.md` to `adr-017-…`, were left out and `adr` was drafted at `docs/adr` beside them). A Registry
    cannot live at the root, so the route is a move. When two or more markdown files directly at the root are numbered,
    `init` drafts no default Registry and prints `not declared: the repository root holds <n> numbered documents
    (<PREFIX>), which no registry can hold there; move them into a folder and declare it: mkdir -p docs/<key> && git mv
    <file>… docs/<key>/ && tessr setup declare docs/<key>`. The files are each numbered file by name, `mv` in place of
    `git mv` when the index does not hold them. `<key>` is the key section 2.14's list gives the prefix, else the
    prefix in lowercase, with `--key` and `--prefix`. With no prefix stated, it is `<folder>` and `--prefix <PREFIX>`.
    That command is `E-INIT-EMPTY`'s `next:` when no folder of documents is found, the `next:` of an `init` whose
    answers declared nothing, a comment of `--plan`'s draft, and `E-DECLARE-PATH`'s `next:` for `tessr setup declare .`.
    A name led by a prefix in lowercase states that prefix in capitals (`adr-001-use-adrs.md` states `ADR`), and `tessr
    setup detect`'s candidates 7 to 10 (UGD-2) write it as a literal of the template, so the declaration proposes
    `adr-{n:03}-{title}.md` and the adoption gives each file the number its name states. Not chosen: declaring the root
    with a template, which would make every markdown file of the repository a candidate; and an `init` that moves the
    files itself, since `init` never renames a file.
    - *Amended* (built on 2026-11-29; RUL-182.1): **the records at the root are adopted where they stand.** A Registry
      may live at the root (ADR-5.2), so the route is no longer a move. When two or more markdown files directly at
      the root are numbered and their names state one prefix, `init` drafts that prefix's Registry, its key the one
      section 2.14's list gives the prefix, else the prefix in lowercase, at `path = "."` with `candidates = "named"`,
      the template `setup detect` proposes over the root's markdown files (`adr-{n:03}-{title}.md`) and `check_links =
      false`, and no default `adr` at `docs/adr`. Its line reads `drafted: <key> at the repository root: <n> numbered
      documents named by <template>; the root's other markdown files are not candidates`, and the first convergence
      adopts each file under the number its name states. A folder recognised as the same key meets the existing rule:
      the first in byte order, the root, is drafted, and the other reported. Where the names state no prefix, the `not
      declared:` line names `tessr setup declare . --key <key> --prefix <PREFIX>`; where they state several, one
      folder holding one Registry (S3), nothing is drafted at the root and each prefix keeps the move line above, the
      fallback. On the second quickstart run's shape, 17 `adr-0NN-*.md` and a `README.md` citing `ADR-005`, `tessr
      init --defaults` drafts `adr` at `.`, and once the configuration lands the convergence adopts `ADR-1` to
      `ADR-17` with no file moved, `ADR-005` citing `ADR-5` under the default cite policy (ADR-7.2). **What breaks if
      this is wrong:** with the move kept, every link into the records from outside the repository, and every relative
      link between them and the root's other files, breaks at adoption; with the root drafted under `"all"`, the
      `README.md` becomes `ADR-18`. A Registry drafted at the root is a drafted Registry: `E-INIT-EMPTY` is raised
      only when nothing is drafted, so a root of one prefix no longer meets it. **When built:** AC-299's root bullet
      and AC-318's are restated to this route; AC-465 holds the test.
    - *Amended* (RUL-183): **what `init` prints of a second numbering and of a name off the template.**
      - **A second numbering drafts a strict cite policy** (RUL-183.1; ADR-7.2). The tree holds another numbering of a
        drafted Registry's prefix when a folder holds a second numbering of it (the `excluded:`, `would exclude:`,
        `judged as it stands:` or `not declared:` line of a second numbering above), or when two or more numbered
        files state the prefix outside every Registry the draft declares, the files ADR-2.2's `another numbering of
        <PREFIX>` line names. The draft then holds `cite_policy = "strict"` in that Registry's table, and `init`
        prints `drafted cite_policy = "strict" for <key>: the tree holds another numbering of <PREFIX> (<what shows
        it>), so a padded id is refused, never read as <PREFIX>'s; set cite_policy = "relaxed" to read every padding`,
        `would draft` under `--plan`, and `--json` gives the Registry `"cite_policy": "strict"` with `"reason":
        "second-numbering"`. A padded id shows none, whatever its width.
      - **A name off the template is named before the first check** (RUL-183.2; ADR-5.2). For a Registry drafted with
        `candidates = "named"`, `init` prints `off the template: <n> files state <PREFIX> and <template> does not name
        them (<first> …); tessr check refuses each with its rename`, so a root holding `ADR-018-cache.md` beside
        `adr-001-…` to `adr-017-…` is told before its first commit.
  - **The route from `E-INIT-EMPTY` ends with the hooks installed** (built on 2026-11-17). `tessr init` installs the
    commit hooks; a user who declares instead, after its refusal, never runs it again unless told. So while the clone
    has no `pre-commit` hook Tessera wrote, `tessr setup declare`'s `next:` ends with `&& tessr init`, after the
    adoption: on the default branch with a remote, `git add .tessera/registries.toml && git commit -m "Declare Tessera
    registries" -- .tessera/registries.toml && git push <remote> <branch> && tessr adopt <path>… && tessr init`. That
    `tessr init` validates, converges, installs the hooks and prints its own `next: tessr setup agents`, as on every
    route; with the hook installed, the line is section 2.19's, unchanged. The other rows of section 2.19's table gain
    the same tail.
    - *Amended* (built on 2026-11-24; AC-299): **the commit a declaration names holds the documents it adopts.**
      Its `git add` names, after `.tessera/registries.toml`, each document that the declaration brings, whatever the
      history, those of a Registry that brings one with no number landing first where a commit exists (section 2.19):
      `git add .tessera/registries.toml notes/NOTE-1.md && git commit -m "Declare Tessera registries" --
      .tessera/registries.toml notes/NOTE-1.md && … && tessr adopt notes`. **What breaks if this is wrong:** the
      adoption at the end of the line numbers an untracked document, `NOTE-1`, and publishes that number, while the
      commit before it holds the configuration alone: every other clone holds `NOTE-1` with no file, and nothing names
      the commit that would bring it.
    - *Amended* (built on 2026-11-24; AC-421, AC-299): **the route from `E-INIT-EMPTY` ends with the set-up
      complete.** `setup declare` writes the hooks when it creates the configuration file (section 2.19), so
      the clone has its hook before that route's first commit, and the tail can no longer hang on the hook alone.
      The line ends with `&& tessr init` while the default branch, as last fetched, holds no configuration, or the
      clone has no `pre-commit` hook that Tessera wrote or recognises as running the gate (section 2.18); otherwise
      it is section 2.19's, unchanged. After the first landing, that `tessr init` validates, converges and names
      `tessr setup agents`; in a clone with no hook it also installs them. **What breaks if this is wrong:** keyed
      on the hook alone, the declaration that writes the first configuration also writes the hook, so its `next:`
      drops `tessr init`: the route ends with no validation of what landed and no `next: tessr setup agents`.
    - *Amended* on 2026-12-06 (RUL-200; decided, not built): **before the first landing the line names no
      adoption.** While the Default branch, as last fetched, holds no configuration, the line ends `&& tessr init`
      straight after the landing, and `init` names the adoption plan of whatever the first convergence leaves
      unnumbered (section 2.3). Once a configuration has landed, the line is as above.
  - **One rule for `check_links`, one writer** (built on 2026-11-17; amended and built on 2026-11-17). Whatever writes a
    Registry's table, the draft of `init`, `tessr setup declare`, `tessr setup detect` for a Registry the default
    branch does not declare, or `tessr registry move` of a Registry with no entry (ADR-8.2), writes `check_links =
    false` exactly when a markdown file of the Registry's folder holds a link C5 would refuse, judged on the tree the
    writer reads, and no `check_links` line otherwise, through one writer shared by them. So the line stands only while
    a link it hides would be refused, which is when the links notice counts one, and `tessr status` never answers a
    draft with `notice[links]: <key>: no unjudged link would be refused` and `next: remove check_links = false`. A
    drafted line's headline still ends `links not judged`.
  - **What breaks if this is wrong.** `init` declared `adr` at a `docs/adr` that did not exist beside 41 decision
    records in `technical_docs/adr`, created the folder, initialised its Ledger, wrote agent instructions pointing
    there, and every later `next:` built on that mistake.
- **A Citation of a Registry that holds no Entry names the Registry's place, not the id.** Built on 2026-11-16, for
  `E-RESOLVE-UNKNOWN` too. A Citation above the
  counter of a Registry whose Ledger holds no row and whose storage holds no markdown file is `E-CITE-UNKNOWN` as
  before; its `next:` is `registry <key> holds no entry at <path>: if <PREFIX> documents live in another folder, move
  the registry there: tessr registry move <key> --path <folder>`, `<folder>` filled when `init`'s discovery finds
  exactly one folder recognised as `<key>`, and left `<folder>` otherwise. The `next:` that asks to correct the id
  stays for a Registry that holds an Entry.
- **`setup declare` names the move when the key is held by an empty Registry.** Built on 2026-11-16. When the key or prefix a declaration
  takes is held by a Registry of the working tree that holds no Entry, at a folder with no markdown file,
  `E-DECLARE-TAKEN`'s `next:` is `tessr registry move <key> --path <path>`. A refusal never suggests a key or prefix
  that is taken: `E-DECLARE-PREFIX`'s suggestion is checked against the working tree's configuration and the ledgers
  first, and a taken suggestion becomes `<PREFIX>` or `<key>`, with the reason.
- **`registry move --plan` previews the configuration it writes.** It prints the diff of
  `.tessera/registries.toml`, in `setup detect`'s form, then each move, or `no file to move`; `nothing to move` is
  printed only when neither the configuration nor any file would change. The move without `--plan` prints the same diff, then each file it moves,
  then `staged .tessera/registries.toml (not committed)`, since it stages what it writes.
- **`detect` writes no change the gate refuses.** Without `--plan`, `tessr setup detect` refuses `E-DETECT-MIXED`,
  writing nothing, when its write would turn the working tree's configuration into a change that `check` refuses
  as mixed (`E-CHECK-DECLARE`, `E-CHECK-RELOCATE`, `E-CHECK-FORM`, `E-CHECK-BUMP`) while it is not one before the
  write. Its `next:` names the change in flight, as `E-DECLARE-MIXED`'s does, then `tessr setup detect <key>`.
  - **A proposal mixed on its own is written part by part** (built on 2026-11-17). With no change in flight, a proposal
    for a Registry that holds entries may still mix a relocation (`file_name`), a form change (`document`) and other
    keys (`exclude`, `shape`), which `check` refuses together. `detect` then writes the first part in ADR-8.2's order:
    the patterns it adds to `exclude`, then the relocation, then the form change, then the other keys. The `exclude`
    comes first because a relocation or a form change is judged over the whole Registry, where a tracked file the
    pattern will exclude, such as `README.md`, is still an unregistered candidate and refuses the commit. It prints each other part as `would also propose <key>:
    <value>, after this part lands`; and its `next:` lands the written part, then runs `tessr setup detect <key>`
    again, which writes the next part. Written whole, the proposal's own `next:` would be a commit the gate refuses: the
    four refused commits of the dry run on a private documentation repository. A Registry with no entry is redeclared, not relocated (ADR-8.2), so
    its proposal is never split.
- **`adopt` never numbers a file the working tree's configuration excludes or names otherwise.** `tessr adopt`
  of a folder whose Registry's `storage` table differs between the working tree and the Desired state refuses
  `E-ADOPT-CONFIG`, writing nothing, naming the differing keys; its `next:` lands that change first, in the words of
  ADR-8.2's landing rule. An adoption grants for good, so it waits for the configuration the user wrote.
- **A number above the view that a file states is a file to adopt, never "a wrong id".** Built on 2026-11-16 for the
  view notice's words and `tessr sync --plan`'s line, and on 2026-11-17 for the `<claim>` below,
  `E-ENTRY-UNREGISTERED`'s words and the commit's `notice[sync]`. The view notice says
  `(still above after the fetch, it was never allocated: tessr adopt claims it)`, and its `next:` becomes `fetch the
  ledgers: tessr sync --plan; if this notice stays, claim the number: <claim>`. `tessr sync --plan` that finds nothing
  to sync while such numbers stand prints `nothing to sync; <n> numbers stand above the ledgers with no grant:
  <claim>`. `E-ENTRY-UNREGISTERED` above the view says `; still above after the fetch, it was never allocated: claim it
  with tessr adopt <member> --plan, or rename it`. The commit's `notice[sync]` keeps its count and gains the same
  reading: `next: fetch the ledgers: tessr sync --plan; if this notice stays, see each number and its claim: tessr
  status`, each command ending its clause (AC-39). "A wrong id" is said of a Citation alone. *Replaced in part* (built
  on 2026-11-18; RUL-167.8): each refresh here names `tessr system fetch` (section 2.24.3), and `E-ENTRY-UNREGISTERED`
  says "still above after the fetch" only after a fetch of the run's own (section 2.24.5).
  - **`<claim>` makes the file present first** (built on 2026-11-17). `tessr adopt` adopts what the working tree holds,
    and the number stands on the default branch C as last fetched. So `<claim>` is `tessr adopt <storage path>… --plan`
    when `HEAD` holds every file or row stating those numbers; `git merge --ff-only <remote>/<branch> && tessr adopt
    <storage path>… --plan` when the default branch is checked out behind C; and `git switch <branch> && git merge
    --ff-only <remote>/<branch> && tessr adopt <storage path>… --plan` on another branch. The merge reads the fetched C
    and touches no network, so the notice and its `next:` stay a function of `HEAD`, C and the view. A number C does not
    state, one only a branch, the index or the working tree states, is in the Judged tree already, so its claim is
    `tessr adopt <member> --plan` alone (built on 2026-11-17).
- **Detection reads only what a template reads** (UGD-2 and UG-14.1 amended).
  - W, the padding of the padded candidates, is read per candidate from the digit runs its number field parses, never
    from a run in the title: `DN-119-plan-v0.md` gives no W of 1, and `{PREFIX}-{n:03}-{title}.md` numbers
    `DN-021`, `DN-102` and `DN-119` with no rename.
  - No template reads a date lead as a number (ADR-4.2): a dated file is `not numbered (a date)`, for `detect` and
    `adopt` alike, and a candidate that numbers two files with one number refuses both.
  - A field name is the bold text before its colon with trailing white space removed, U+00A0 and U+202F included,
    read so by detect and by the shape judge alike: `**En clair :**` is the field `En clair`.
  - A proposal is validated before it is written or printed, and a part `setup validate --worktree` would refuse is
    not proposed: an Entry shape with two sections of one title is dropped, its coverage line `shape: not proposed:
    two sections share the title "<title>"`, and `declare` never refuses what it proposed.
- **A doubt about a name is settled at the declaration, by one question for the folder** (AC-draft-38e81b-4; decided, not
  built). `init`, `setup declare` and `setup detect` ask it, and no other command does.
  - **Six more fixed candidates**, after the others: `{n:0W}.md`, `{PREFIX}-{n:0W}/README.md` and `{n:0W}/README.md`,
    each with its unpadded twin.
  - **What is asked.** Two files or more hold a number that the proposed template does not read, or the template reads
    dates of eight digits as numbers. The question shows what was read: `docs/adr: 3 files hold a number that
    {PREFIX}-{n}.md does not read: adr002-x.md as 2, adr003-y.md as 3, adr005-z.md as 5. Take each number from its name?
    The next document would be ADR-6. [y/N]`. A yes writes `candidates = "numbered"`, or, for the dates, the template.
  - **With no answer, nothing is taken.** Enter, `--defaults` and a run with no terminal write neither, and print one
    line with the facts of the question and the key to write. An agent asks its human before it writes that key, a
    `reused` line, or a `tessr relink`, one that a `next:` prints too: each says for good whose a number is. The
    instructions of `tessr setup agents` say so.
  - **It is not asked** where the reading would give one number to two files, or at the root. One line says which. A
    file that is an Entry already is not counted, whatever its number.
  - **One numbered document makes no Registry.** A folder that `init` does not know by name and that holds one is told
    on one line, all such folders together, and never asked about. A folder that it knows, `docs/adr`, is drafted
    with one record or none, as before: `adr-tools init` leaves exactly one, `0001-record-architecture-decisions.md`.
  - **What gets no entry is told once**, on one line for a folder: its files that hold a number no Entry has, by their
    other ending, their subfolder or an exclusion.
  - **What breaks if this is wrong.** Fifteen records named `adr001-…` to `adr016-…` were adopted under other numbers,
    and `tessr check` was green.
- *Amended* (decided on 2026-12-01, built on 2026-12-02; AC-347, AC-366): **a number two files state bars no template: the
  template is proposed, and the two files are asked about.** On rust-lang/rfcs, 656 markdown files under `text`, `init`,
  `setup declare` and `setup detect` kept `{PREFIX}-{n}.md`, which numbers none of them, proposed 647 renames to it, and
  wrote a `next:` that runs them. `{n:04}-{title}.md` numbers 645 and was barred, with no line saying so, by one pair,
  `2071-impl-trait-existential-types.md` and `2071-impl-trait-type-alias.md`, which it refused as one number stated
  twice. Established on 2026-12-01 by removing one file of the pair, after which the template is proposed; the nine
  files under `text/3392-leadership-council/`, whose names state no number, bar nothing. The pair then surfaced at the
  first commit, as `E-CHECK-LEDGER` quoting `E-CONVERGE-DUPLICATE`, beside a `notice[config]` whose `next:` pushed the
  tree just refused.
  - **A candidate template numbers neither file of a duplicate, and no longer refuses them.** The files a candidate
    would give one number are its duplicates: `<D>` files, counted apart from the `<N>` it numbers and the `<R>` it
    refuses. A challenger is eligible when `<R>` is 0, it beats the incumbent as before, and `<N>` is greater than
    `<D>`. A folder of `3-a.md` and `3-b.md` alone is still proposed no template, and a numbering that repeats more than
    it numbers is no numbering.
  - **Only a number no Ledger row holds is a duplicate.** A number that a row of the view binds to one of the files is
    that file's, and the other file keeps the verdict it has today (ADR-5.2).
  - **The proposal leaves both files out, and says so.** For each duplicated number the coverage prints, whatever the
    options, `duplicate: <id> is stated by <k> files, none numbered: <path>, <path>`, in the order of the ids; and the
    proposed `exclude` holds each of those files, so the first convergence adopts neither and refuses nothing. No file
    is chosen for the user: a grant is for good (ADR-2.2), and byte order is no reason to give a number. No mint
    gives the number while a file bears it (ADR-2.2), and the file later taken out of `exclude` is adopted at the
    number it states (ADR-5.2). Once the
    owner names a number's record, by the answer at a terminal or by `--record`, its line reads `only <path> numbered`
    in place of `none numbered` (amended on 2026-12-08, as built): the proposed template then numbers that file alone,
    and the line still lists every file that states the number.
  - **`init` and `setup declare` ask, at a terminal** (section 2.23). After a folder's key, prefix and title, once per
    duplicated number, in the order of the ids: `<folder>: <k> files state <id>. Which one is the record? [neither]`,
    then each file on its own line, numbered from 1. The answer is one of those numbers, or `neither`. The file chosen
    stays a candidate, and the others go to `exclude`. `--defaults`, `--plan` and Enter take `neither`; `setup detect`
    asks nothing and proposes `neither`.
  - **Without a terminal, `setup declare --record <path>` answers it** (decided on 2026-12-06, to sign; from the
    adoption of rust-lang/rfcs and swiftlang/swift-evolution, where an agent's declaration, with no terminal, left
    RFC-2071 and SE-519 with no Entry and no way to name the record). `--record` names the file kept a candidate, once
    per number; the other files of that number go to `exclude`. A file that holds no duplicated number, or a second
    file of one number, refuses `E-DECLARE-RECORD`, nothing written. Under `--plan`, while a duplicated number has no
    record named, the coverage ends `record: when one file of a duplicate is the record, name it: <the command as
    run> --record <path>`. A number with no `--record` still takes `neither`: no file is chosen for the user. A
    record named turns that number's `duplicate:` line to `only <path> numbered`, and gives its `--json` item
    `"record": "<path>"`, a field present only when a record is named.
    **What breaks if this is wrong:** without the option, the only route to the record from a script is a hand edit of
    `exclude` the `next:` never names; refusing a duplicate left unanswered, as `E-DECLARE-ASK` refuses debt, would
    stop every agent's declaration over a folder holding one pair.
  - **A file of a duplicate whose body is a link to another file of it is marked a redirect, and the mark chooses
    nothing** (decided on 2026-12-08, to sign; from the adoption of rust-lang/rfcs, whose coverage listed both files
    of RFC-2071 alike, so the one-line `text/2071-impl-trait-type-alias.md` was named the record and the number
    granted to a one-line Entry with no finding; swiftlang/swift-evolution's SE-519 is the same pair, in four lines).
    - **What makes a redirect.** A file F of a duplicated number is a redirect to G when all three hold: its body, read
      in the working tree after the front matter it opens with, if any (UGD-8.1.6), holds exactly one block, a
      paragraph, link reference definitions aside; that body writes at least one link; and every link it writes, an
      image or a reference definition included, resolves as `check` resolves a relative link (ADR-8.2: the path
      before `?` or `#`, percent-decoded, against F's folder, or against the root for a leading `/`) to one same file
      G, another file of that duplicate. The mark is a function of F's path, F's bytes and the duplicate's list of
      paths, with no other input and no threshold.
    - **What it never reads, and so never claims.** No word of the prose ("Moved to", "renamed", "superseded"), no
      front-matter field, no size, no history, and no URL: a link with a scheme, one to the same file on its hosting
      site included, is external and marks nothing. A mark says what the file's body is. It never says which file is
      the record, that F holds nothing worth keeping, or that G is no redirect itself: two files that link only each
      other are both marked, and a chain is not followed. A number one file states, and a File registry's duplicate
      rows, are never marked. A `status: Moved` stub, as ethereum/EIPs keeps by the hundred, is no duplicate in its
      folder and links a URL of another repository: it gets no mark here. Where its proposal now lives is stated by
      its owner against the scope that holds it, and is never read from its front matter.
    - **How it is shown.** In every mode, the `duplicate:` line follows the marked file's path with ` (a redirect to
      <G>)`, G a path from the repository root; the question a terminal asks puts the same suffix after that file's
      numbered line. `--json` gives each item of a report's `duplicates`, `{"id", "paths"}`, a third field,
      `"redirects": [{"path", "to"}]`, one per marked file in the order of `paths`, and `[]` when none is marked.
      With a record named, the line reads `only <path> numbered` and still carries every mark, so a redirect named
      the record shows as `only <F> numbered: <G>, <F> (a redirect to <G>)`.
    - **It changes no default.** `neither` stays the answer of Enter, `--defaults` and `--plan`; the proposed
      `exclude` holds every file of the number; the `record:` line keeps `--record <path>`, naming no file; and
      `--record` naming a marked file is accepted, the mark printed on the `duplicate:` line of the same output.
    - **What breaks if this is wrong.** A mark that chose the record, or a `record:` line that named G, would grant a
      number for good (ADR-2.2) on a reading of a file's shape, and an agent runs a `next:` as printed: a repository
      whose record is one paragraph linking a companion of its number would see the companion take it. A threshold of
      lines or bytes would mark a short record that links nothing, miss a redirect written as one long paragraph, and
      give the reader a line that cannot tell the two apart. Reading words or a front-matter status would make one
      repository's vocabulary Tessera's. With no mark, the owner choosing between two paths has their names alone,
      which is how the redirect was named the record. A false mark costs a look at both files, and the suffix names
      its target, so the owner sees what the mark rests on.
  - **An Entry's own folder holds no records** (decided on 2026-12-06, to sign; from rust-lang/rfcs, whose
    `text/3392-leadership-council/` holds nine annexes and translations of RFC-3392). When every markdown file of the
    folder whose name states no number lies in a folder of the storage named as a numbered file less `.md`, the
    proposal declares `candidates = "named"` (ADR-5.2) and says why on one line, `candidates "named": every file the
    template does not name lies in an entry's own folder (<folder>/ …)`, in place of the hint. Only while the
    Registry has no Ledger: `detect` proposes no change of candidates to a Registry that holds entries. **What breaks
    if this is wrong:** under `"all"`, the first adoption gives each annex a number of its own, for good.
  - **An incumbent that stays says why.** When no challenger is eligible and one numbers more files than the incumbent,
    the coverage prints one line, for the challenger that numbers the most, the earlier of the order on a tie: `not
    proposed: <template> numbers <N> files and refuses <R> (<first refused path> …)`, or, when `<R>` is 0, `not
    proposed: <template> numbers <N> files and finds <D> duplicates of them`.
  - **The gate's line for a pair met later.** A tree whose initialisation is refused for a number stated twice prints
    one `next:`, a named choice (section 2.24.7), for its first pair: `if both are records, rename one to a name stating
    no number: git mv <second path> <new path>; if one is not: exclude it in registries.<key>.storage.exclude`. A run
    that refuses a tree prints no `notice[config]` that tells its reader to land that tree.
  - **What breaks if this is wrong.** With a duplicate counted as refused, one anomaly in 647 files decides the
    template, and the `next:` has an adopter rename every record. With one file of the pair chosen for the user, a
    number is given for good on a guess. With both left as candidates, the question waits for the first commit, where
    answering it costs a configuration change after the draft was read. A proposed `exclude` hides a record until its
    owner reads the `duplicate:` line: so that line is printed in every mode, never behind `--verbose` (section
    2.24.12).
  - **The User guide, once built.** UGD-2's choice counts `<D>`, and UGD-2's table gains the `duplicate:` and `not
    proposed:` lines.
- **A prefix nobody declared is named as such.** Built on 2026-11-16. `resolve`, `brief` and the doors refuse an
  Address in an undeclared prefix with `E-RESOLVE-ADDRESS`, its message `<PREFIX> is a prefix no registry declares`,
  `found` `<PREFIX>`, and `next:` `declare the registry of <PREFIX> first, its key permanent and its prefix taken for
  good once its ledger exists: tessr setup declare <folder> --prefix <PREFIX>`, `<folder>` filled when `init`'s
  discovery finds exactly one numbered folder whose names state that prefix. The sentence on the key and the prefix
  is section 2.19's, as amended on 2026-11-27. "It does not parse" is said only of text that is no Address under any
  prefix.
- **"Did you mean" reads a label as a label.** Built on 2026-11-16. For `E-RESOLVE-SECTION`, a descendant whose
  title's slug, its id lead removed (ADR-4.2), begins with the argument's last segment, case-folded, followed by `-` or its end, ranks first,
  the shorter slug first; a segment holding a letter is never matched by distance to a segment of digits alone, a
  list position or a duplicate suffix.
- **A changed configuration names the agent files it leaves stale.** Built on 2026-11-17. `registry move`, `setup declare` and `setup
  detect` start their `next:` with `tessr setup agents && ` when a file it writes differs from what this build would
  write for the working tree's configuration, the comparison `init` already makes, and `tessr status` prints
  `notice[agents]: <files> name another configuration`, `next: tessr setup agents`.
  - **`setup agents` writes from the configuration the commit will hold** (built on 2026-11-17; from the build of
    this item). It renders the block, the skill and `llms.txt` from the working tree's `.tessera/registries.toml`, as
    `setup validate --worktree` reads it, refusing as that command refuses when it does not validate. The agent files
    are committed with the configuration change they describe, by the line of the command that made the change, so every
    commit holds agent files that name its own configuration, on the default branch and on any branch (section 2.24.2).
    The `[mcp]` table keeps section 2.12's rule: `deferred` while the configuration differs from the default branch's,
    so no unlanded change carries an `[mcp]` table `setup agents` wrote, and the door reads `[mcp]` from the Desired
    state alone. `notice[agents]` compares the files with what that same rendering gives, so the one command it names
    clears it. **What breaks if this is wrong:** rendered from the default branch, `setup agents` after an uncommitted
    move rewrites nothing, the notice never clears, and the commit that lands the move carries instructions pointing at
    the folder it left.
  - **`declare` and `detect` chain `setup agents` into the commit they already name** (built on 2026-11-17). They write
    `.tessera/registries.toml` without staging it, as before, and `setup agents` stages no change of the user's own
    (section 2.12), so a bare `next: tessr setup agents` after them would commit agent files naming a configuration
    the commit lacks, and would drop the adoption `declare` names. Instead, when the default branch holds a
    configuration and an agent file that exists would be stale for the configuration just written, their `next:`
    starts with `tessr setup agents && ` and its `git add` adds, after `.tessera/registries.toml`, each agent file
    `setup agents` rewrites, in the order it prints them; the rest of the line is unchanged. For `declare` on the default
    branch with a remote: `tessr setup agents && git add .tessera/registries.toml CLAUDE.md llms.txt
    .claude/skills/tessera/SKILL.md && git commit -m "Declare Tessera registries" -- .tessera/registries.toml CLAUDE.md
    llms.txt .claude/skills/tessera/SKILL.md && git push <remote> <branch> && tessr adopt <path>…`, followed by ` &&
    tessr init` while the route from `E-INIT-EMPTY` above asks for it (built on 2026-11-24; until then while the clone
    has no hook). So one commit holds the configuration and the agent files that name it, and the adoption stays named.
    An absent agent file is never stale: a project that removed one is not asked to restore it.
  - **`setup agents` updates the agent files that exist, and writes them all only when none exists** (built on
    2026-11-17). The files it manages are `llms.txt`, the skills under `.claude/skills/`, the plugin's files under
    `.claude/plugins/`, and its block in `AGENTS.md` and `CLAUDE.md`, a block counting as existing when the file holds
    it. When at least one exists, `setup agents` rewrites each existing one that differs from what this build writes
    and creates none, so a project that removed one, `llms.txt` say, is never given it back, by `setup agents` or by
    the `declare` and `detect` chain, and no chain leaves an untracked file behind. When none exists, the first setup
    that `tessr init`'s last line names, it writes them all; `init` names `tessr setup agents` while none exists or an
    existing one differs. No flag restores one file: a user who wants it back takes it from git, `git checkout
    <commit> -- llms.txt`, and the next `tessr setup agents` updates it. **What breaks if this is wrong:** written
    whole on every run, a removed file comes back with each declaration, untracked, and the project's decision to drop
    it is undone by a tool that calls an absent file not stale. `setup agents` keeps refusing `E-CONFIG-SOURCE` while the default branch holds no configuration, so the
    chain is never added to a first declaration, whose route reaches `tessr setup agents` through `tessr init`.
- **What breaks if this is wrong.** An adopter who follows the `next:` lines literally is told to rewrite 5 204 true
  citations or rename 67 documents before meeting a working route, and the first hour breaks the promise of zero
  documents modified.

### 2.22. `setup horizon` and `setup clear`: moving the horizon, and clearing Tessera

Built on 2026-11-18 (RUL-158, RUL-159, the names `horizon` and `setup horizon` RUL-169.2's).

- **`tessr setup horizon <commit> [--plan]`** moves the repository's horizon (ADR-6.2): it writes `start =
  "<sha40>"` under `[horizon]` in the working tree's configuration, printing each `notice[horizon]` the move would
  make, then `wrote the working-tree configuration (not committed)` and the `next:` that commits and lands it alone,
  the rows of section 2.19's table with the message `Move the horizon to <sha12>`. Before writing it refuses
  what the gate would: `E-CHECK-START` for a commit that is no first-parent commit of the default branch or does not
  descend from the current start, `E-HORIZON-MIXED` for a working tree whose configuration holds another change. A
  `<commit>` is any revision git resolves; the key holds the 40 hexadecimal digits.
- **`tessr setup clear [--plan] [--confirm <project> --digest <hex>]`** clears what Tessera installed, the red
  button of ADR-13.
- **Why under `setup`.** `setup` holds the acts that install Tessera into a repository and change its declaration:
  `declare`, `detect`, `validate`, `converge`, `hooks`, `agents`. Moving the start is a declaration, as `declare` is,
  and clearing undoes exactly what those acts installed, so both are `setup` actions. **Alternatives rejected:**
  `tessr ledger clear`, since `ledger` holds the red buttons of one Ledger and clearing also removes the
  configuration, the hooks and the agent files; a top-level `tessr clear`, a daily word for a once-in-a-lifetime act;
  `tessr setup start`, which reads as starting an engine.
- **The help.** `setup`'s line in the short help becomes `setup      declare, detect, validate, converge, hooks,
  agents, horizon, clear`, 79 characters with its indent of two spaces, its actions in that order in `tessr setup -h`.
- **The key.** `[horizon] start` is a key schema 11 does not admit, so it arrives with schema 12, whose bump lands
  alone (ADR-1.2).

### 2.23. `init` asks: the draft's decisions are the user's

Decided (RUL-164, RUL-165); built on 2026-11-18. The draft holds decisions: which folders become registries, under
which keys and prefixes, and what Tessera does not read. RUL-164.3 makes an unknown folder the user's to decide, and
RUL-164.1 asks that an adoption end safe and true: on the third dry run on a private documentation repository, a history read as advice left
`next: tessr fix` rewriting 22 frozen history files. `init`'s other steps, validate, converge and hooks, and `tessr setup agents`, stay
mechanics anyone may run.

- **The command:** `tessr init [--preset <name>] [--plan] [--defaults] [--json]`.
- *Amended* (built on 2026-11-18; RUL-167.2): `E-INIT-ASK` carries the options given and tells an end of input from no
  terminal, `init` checks what would refuse before it asks, `--plan` prints an unrecognised folder as a commented
  table rather than refuse `E-INIT-EMPTY`, and a session whose answers declare nothing ends `nothing declared`
  (section 2.24.2).
- **When it asks.** `tessr init` with no `.tessera/registries.toml` in the working tree asks when its standard input and
  standard output are both terminals and `--json` is not given. Once a draft exists, `init` asks none of the questions
  below: it runs the mechanics, whose one question is a missing Ledger's (ADR-2.2). `--plan` never asks.
- **Where nobody can answer, it refuses** (RUL-165.1). With no terminal and no draft,
  `init` writes nothing and refuses **`E-INIT-ASK`**, exit 1: `tessr: error[E-INIT-ASK]: .tessera/registries.toml: the
  draft holds decisions its owner makes, and no terminal is here to ask them; expected a terminal, or the answers
  written, found neither.`, its `next:` `to take every default, when the repository's owner
  chose them: tessr init --defaults; to answer in writing, print the proposal for the repository's owner and save the
  answers as .tessera/registries.toml: tessr init --plan`, each command ending its clause (AC-39).
  `tessr init --defaults` accepts every default without asking, for a script or CI whose owner chose them; this
  `next:` alone names it, with that condition, and the agents' skill says to use it only when the user asked.
  *Amended* on 2026-11-28: the `next:` named the terminal and the written answers, and no `--defaults`, so a
  newcomer's script with no terminal found the option only in UC-1, which no command opened. A named choice holds two
  clauses (section 2.24.7), and the terminal is the one a reader with no terminal cannot take. Every criterion whose fixture drafts with `tessr init` outside a terminal runs it as
  `tessr init --defaults`. The alternative, defaults applied in silence where nobody can answer, is
  the behaviour this section replaces.
- **`tessr init --plan` is the proposal, written.** It asks nothing and writes nothing. It prints the `not declared:`
  lines, each a question with its default, then `would write .tessera/registries.toml:`, then the exact bytes
  `--defaults` would write; it prints no `drafted` line, which the bytes hold, and no `next:`, since it writes nothing. `--json` carries them as `"draft"`. An agent shows the proposal, the user answers, and the agent writes the
  answers into that text and saves it as `.tessera/registries.toml`: the written form of RUL-164.4.
  - **It lists every question it took the default of first** (decided and built on 2026-11-29, from the second
    quickstart run: an agent showing the plan to its owner never showed the project's name, its scope, nor where the
    Registry would live, `Create docs/adr?`). Its first line is `init would ask, and this plan takes each default in
    brackets:`, then each question of the list below the terminal would ask, in its order and words, its default in
    brackets, indented by two spaces: `  Project name [acme]`, `  Scope [acme] (from origin's URL)` (the source named since 2026-12-04), `  docs/adr: 2 files. Declare it as a
    registry? [Y/n]`, then that folder's key, prefix and title. The debt line and its questions follow, after the `not
    declared:` lines, as section 2.25.4 says. `--json` carries the questions as `"questions"`, each its words.
- **The questions, in this order, each showing its default in brackets; Enter keeps it.**
  1. The project's name, `[<derived name>]`, and, only when the clone has two remotes or more, the remote that holds
     the ledgers, `[origin]` or the first `git remote` lists.
  2. Each recognised folder, in byte order: `<folder>: <n> files. Declare it as a registry? [Y/n]`, `<n>` counting the
     files its `drafted` line counts, those the proposed `exclude` leaves (built on 2026-11-18), or `[y/N]` when an
     earlier folder or a Ledger already holds its key or its prefix, so Enter keeps the draft's old outcome; then, when
     declared, its key `[<key>]`, its prefix `[<PREFIX>]` and its title `[<title>]`, each editable: `ROAD` in place of
     `RM` is an answer.
  3. Each numbered folder `init` does not recognise, in byte order, the second numbering of ADR-26.2.21 included:
     `<folder>: <the not declared: line's facts>. Declare it, exclude it, or judge it as it stands? [<default>]`.
     Declaring asks a key `[<derived key>]` and a prefix, `[<PREFIX>]` when the names state one, with no default
     otherwise. Excluding asks the pattern, `[<folder>/**]`, editable, so `technical_docs/history/**` may widen
     `technical_docs/history/adr-v1/**`. The default is `exclude` for a second numbering, whose titles state a drafted
     prefix, and `judge` otherwise (RUL-165.2), the outcome a folder had before this section: declaring makes a prefix permanent,
     and excluding hides real findings, so neither is taken without the user.
  4. Only when the repository holds no folder of documents: `No folder of documents. Create docs/adr as a registry
     of decision records? [Y/n]`. When it holds folders of documents, none numbered and none recognised: `<n> folders of
     documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]`, whose no
     refuses `E-INIT-EMPTY` (section 2.21).
  The detected template, `exclude` list and Document form of each declared folder are shown as `detect` proposes
  them, and not asked: `tessr setup detect` changes them later.
- *Amended* (RUL-168): a fifth question follows the fourth, once the declarations are answered:
  for each folder the declared registries leave with findings, whether it is debt, history, excluded, or fixed
  (section 2.25).
- **Each answer is checked where it is given,** and a refused answer is asked again, the reason on its own line:
  a key outside `[a-z][a-z0-9-]{0,31}`, a key or a prefix that an earlier answer, a Ledger or a floor already holds,
  a prefix outside the configuration's grammar, an empty title, a pattern that is no valid wildmatch or matches no
  tracked file, and an answer to a choice that is none of its words. An end of input writes nothing and refuses
  `E-INIT-ASK` as above; an interrupt writes nothing.
- **The answers are the draft, written one way.** A declared folder is its `[registries.<key>]` table; an excluded
  folder is its pattern in `[citations] exclude`, in answer order; a declined folder, a folder judged as it stands and
  a declined default Registry write nothing. One writer renders the answers, so the same answers, given at a terminal,
  by `--defaults` or by Enter on every question, give byte-identical files, and a `--plan` text edited by hand to the
  same decisions gives the same configuration. When every answer declines, `init` writes no file, prints `nothing
  declared`, and exits 0 with `next: to run it again: tessr init; to declare a folder: tessr setup declare <folder>
  --prefix <PREFIX>`.
- **The route after it is unchanged in kind.** The draft's `next:` commits, lands and runs `tessr init` again, which
  converges and installs the hooks; every later step is a `next:`. AC-351's replay writes its answers: it saves `tessr
  init --plan --json`'s `"draft"` with the second numbering's pattern widened to `technical_docs/history/**`, the one
  written answer a user of that repository gives, then runs only `next:` lines; its end state holds no finding under
  `technical_docs/history`, and `tessr fix --plan`'s diff touches no file there.
- **The horizon is shown, not asked** (built on 2026-11-18; ADR-6.2): the
  draft also holds `[horizon] start` as ADR-6.2 writes it, shown with the detected templates and not asked.
- **What breaks if this is wrong.** A draft decided for the user declares a prefix he did not want, for good, or
  judges a frozen history, and the first `next: tessr fix` on the route rewrites it.

### 2.24. What the output alone teaches: every `next:` runs, a plan is inert, a held file is asked for

Decided (RUL-167); sections 2.24.1 to 2.24.3 and 2.24.5 built on 2026-11-18;
sections 2.24.7 to 2.24.10 decided on 2026-11-26, sections 2.24.8 to 2.24.10 built on 2026-11-26, section 2.24.7 in
part, as it says, each amendment on the date it states; section 2.24.11 decided on 2026-11-27, each item built or
not as it says. A newcomer given the binary and a large
documentation repository, and no guide, learned `tessr` from its help, its refusals and their `next:` lines, and did
what they said. Each rule below closes a place where that made the repository worse, or stopped the newcomer with a line
that was false. The help with examples (RUL-167.6) is designed apart. Whether findings older than an adoption stop a
commit (RUL-167.7) is decided apart, not here; section 2.24.6 lists where these rules meet it.

#### 2.24.1. No rewrite onto a removed or retired Entry is applied by itself

- **The rule** (RUL-167.1). A rewrite whose new text names an Entry the Judged tree reads removed or retired, or a
  section of one, is one of a choice, whatever finding offers it (`E-CITE-PADDED`, `E-CITE-STALE`, or any other that
  carries a rewrite). `tessr fix` and `tessr sync` never write it. `fix --plan`'s `fix_plan.rewrites` lists the finding
  with its rewrite, and the plan's diff holds none of it.
- **The finding names the target's state.** `E-CITE-PADDED` of `DN-001`, where `DN-1` was removed:

  ```
  tessr: error[E-CITE-PADDED]: docs/dn/DN-002.md:3:5: DN-001 reads as DN-1 but for the zeros of its number, so it cites nothing, and DN-1 was removed by commit b0e0ed8d6882; expected an address without leading zeros, found DN-001.
    next: if it means the removed DN-1, read it first, then write DN-1: tessr brief DN-1; if it is an example, write it in a code span
  ```

  Where `DN-1` is retired, the message ends `, and DN-1 is retired`, then `, superseded by DN-7` when a successor is
  recorded, and the `next:` reads `if it means the retired DN-1, write DN-1; if it means its successor, write DN-7;
  read them first: tessr brief DN-1`, the finding then carrying both rewrites. In text read whole, the example
  clause is the fixture clause ADR-7.2 gives that text, `if it is a fixture, write tessr:ignore <reason> on its line, or
  list its file in citations.exclude`.
  The same clause about the target's state ends the message of every other finding whose rewrite this rule
  withholds, and its `next:` is the one above without the example clause, which is a lookalike's: `E-CITE-STALE` of
  `DN-1` written in a former prefix, where `NOTE-1` was removed, reads `if it means the removed NOTE-1, read it first,
  then write NOTE-1: tessr brief NOTE-1`.
- **An Entry's own id is never withheld** (built on 2026-11-18; RUL-167.1). The id an Entry's own title heading, label
  or row states is its declaration, no Citation of another Entry: under a prefix change, the heading `# DN-3 — Note 3`
  of a retired `DN-3` is `E-CITE-STALE` with its one rewrite `NOTE-3`, planned and written by `tessr fix` and `tessr
  sync` as for an active Entry, and never offers the successor. **What breaks if this is wrong:** the withheld form
  offered `write NOTE-2` at `DN-3`'s own heading, a `next:` that makes one file claim another Entry's id, and left
  every retired Entry's heading in the former prefix until a person rewrote each by hand.
- **Each item of `fix_plan.rewrites` carries `"planned"`**, true when the plan's diff holds its rewrite: a finding with
  one rewrite and no choice. A reader of the JSON then tells a withheld rewrite from a planned one without comparing
  the diff, for every rewrite a choice withholds, the fixture case of ADR-7.2 among them.
- **The counts say why a finding is left.** `fix:`'s and `fixed:`'s parenthesis becomes `(each offers a choice or no
  rewrite: tessr check lists them)`: "none has a single rewrite" is false of a finding this rule withholds, and of
  the fixture case of ADR-7.2, an `E-CITE-PADDED` in text read whole whose one rewrite is one of a choice.
- **What breaks if this is wrong.** On the newcomer's clone, `tessr fix` rewrote 122 padded ids onto removed entries,
  and `E-CITE-REMOVED` rose from 506 to 662: the one command a `next:` named turned a finding about zeros into a
  Citation of a deleted document, in 122 places, with no line saying so. A retired target is withheld too: the text
  may mean the Entry it cited when it was written, or its successor, and only a person knows which.

#### 2.24.2. Every `next:` runs as printed, from the state its finding describes

RUL-167.2. Each item is a line that was false where the newcomer met it. Built on 2026-11-18: `retire`'s
`E-RETIRE-STATE`, `brief` and `resolve` of a padded id, and the "did you mean" of an unknown command; the items of
`setup declare` and `init`, as each says.

- **A second `setup declare` before the configuration's first landing adds to the draft.** Built on 2026-11-18. When the default branch
  holds no configuration, the working tree's file is the whole draft (ADR-1.2, a draft carries structure): `setup
  declare` adds its Registry to it, as the first declaration did, and is never refused `E-DECLARE-MIXED` for the keys
  the first one wrote (`schema`, `[project]`, `[allocator]`). `E-DECLARE-MIXED` is refused only against a
  configuration the default branch holds, and its `next:` names the diff that shows the change in flight against
  that branch, `git diff <default ref> -- .tessera/registries.toml`, `origin/main` with a remote, `main` in Local
  mode: `git diff -- <file>` shows nothing for an untracked file, nor for a staged or committed change.
- **A printed command never destroys work, never commits or pushes a file that it does not name, and runs to its end.**
  Work is what no commit holds: an edit, a staged version, an untracked file, an ignored one. Where no command can keep
  the three promises, the line says in words what to do, and holds no such command. A command that follows words in its
  line keeps the three promises once those words hold, and destroys no work where its reader skipped them. Where it
  would, the line holds the words alone. The items below apply this rule, but for the limits below.
- **A printed commit holds the files that its line names, and nothing else.** Its reader runs it unread. `git add` names
  each file that the command wrote, or that its act brings, never a folder: `.tessera/registries.toml`, not `.tessera`,
  whose `kb/` may hold another repository's export. Every commit that a command prints follows section 2.19's rules for
  more than ten files and for a file staged for something else. A file the command staged itself, or removed, is named
  after `git commit … --` alone, since `git add` refuses a path that is gone.
  - **Each printed `git commit` names its files**: `git add <file>… && git commit -m "…" -- <file>… && git push origin
    main`. After ` -- ` come the operands of its `git add`, then each file that the command staged itself, then the old
    name of each file that moved and the name of each one removed. More than ten documents of a folder are its pattern,
    in both places (section 2.19), and so are the old names of a Registry's move. It is so whether something else is
    staged or not, pushed or not, since the line is pasted later than it is printed, and a commit made on a branch lands
    too.
    - **What it gives.** A file staged since stays staged. During a merge or a cherry-pick begun since, git refuses the
      commit with exit 128, and nothing is pushed.
    - **The tables of section 2.24.7** rule the clauses of a line. The commits that they quote end so too.
    - **The limit: a pattern** takes a markdown file that is written in its folder before the line is pasted.
    - **The limit: an exact move.** `E-ENTRY-UNBOUND`'s `git commit -m "Move ADR-1"` names no file: with names, it would
      take the edit of the moved file that is not staged, which is to be committed after it. So it takes what is staged
      since, and ends a merge begun since, under its own message. It pushes nothing, and the commit can be undone. The
      guide says to run it before anything else is staged (UGD-7.3.4.5).
    - **What breaks without it.** A line printed over a clean index and pasted after `git add keys.txt` published
      `keys.txt`. Pasted during a merge begun since, it ended that merge under its own message.
  - **`tessr init` prints a declaration's line** for all the registries it drafts, at each run before the landing. With
    a commit, a Registry that brings a document with no number lands its documents first, and the command to run again
    is `tessr init`. In a repository with no commit, one commit holds everything: `git add .tessera/registries.toml
    docs/adr/0001-a.md docs/adr/notes.md && git commit -m "Declare Tessera registries" -- .tessera/registries.toml
    docs/adr/0001-a.md docs/adr/notes.md && tessr init`.
  - **`tessr registry move` ends on its own commit**, and names the files it staged: `git commit -m "Move adr to
    docs/decisions" -- docs/decisions/ADR-1-one.md .tessera/registries.toml docs/adr/ADR-1-one.md && git push origin
    main`. Where it leaves agent files stale, the line starts with `tessr setup agents && git add <each stale file> &&
    `, as a declaration's does. A folder's pattern takes its markdown files alone, so a moved image is named beside it.
  - **`tessr setup agents` commits its own files alone.** Where the working tree's configuration differs from `HEAD`'s
    by more than the `[mcp]` table, its `next:` is `git add <path>…`, and the commit of that change takes them. So no
    commit holds agent files that name another configuration than its own.
  - **`tessr sync` leaves its reader's change to its reader.** Where a section moves in a file and no commit holds that
    move, sync rewrites each Citation of it. The commit hook takes the two only together, and that file may rest on
    more of the reader's work. So the line is the `git add` that `tessr fix` prints, then words: `git add README.md
    docs/adr/ADR-2-two.md; commit that with your change to docs/adr/ADR-1-one.md`. The words name every such file. The
    `git add` names one too where it holds an unstaged change. Several are joined by ` and `: `commit that with your
    change to docs/adr/ADR-1-one.md and docs/adr/ADR-4-four.md`. No push follows. `.tessera/moves` is no such file,
    since Tessera writes it.
    - **A validation's line can take this form too.** A tree with a stale Citation that a commit refuses is refused
      `E-DRAFT-FINDINGS` first, but one in a file of `citations.debt` is not counted, and the validation rewrites it.
      Its line keeps `until this commit, the branch still drafts and cannot land` after that clause, and names neither
      the landing nor the `tessr sync` that records a drafted act. Nothing is lost: the hook says both at that commit,
      and `tessr status` and `tessr check` name the sync until it has run.
    - **Rejected:** that file named after `git commit … --`. Where it was also renamed and relinked, the commit left out
      the relink and the links mended by hand, and the hook refused it. Rejected too: the reader's change committed
      first, which the hook refuses, since the Citations are then stale.
  - **Two moves can share one commit** (AC-125), and that commit is the reader's. `tessr registry move` runs over an
    uncommitted `.tessera/registries.toml` whose only changes are earlier moves, or redeclarations of a Registry that
    holds no Entry (ADR-8.2). Where they are another Registry's, its line holds no commit and no push: `commit the moves
    of adr and spec together`, each Registry whose table differs from `HEAD`'s, in key order. With stale agent files,
    that clause follows `tessr setup agents && git add <each stale file>; `.
    - **Any other change of the configuration**, or a file that this move would write and that an earlier one changed,
      refuses it `E-REWRITE-DIRTY` (section 2.9). Over an earlier move, the `next:` starts `commit the move in flight,
      then run it again: `, since the hook refuses a commit of the named files alone.
    - **No undo is printed after a move.** `git restore` of the configuration would take back both moves there, and the
      files of neither. A reader who may want to undo the second alone commits the first before it.
    - **Rejected:** a printed commit for the two. git does not say which staged files are the first move's: a page whose
      link it mended was left out, and a file staged beside it was taken.
  - **No commit of ours enters a git operation under way.** An operation is under way while the clone's git directory
    holds `rebase-merge`, `rebase-apply`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD` or `sequencer`, while
    something is staged and it holds `SQUASH_MSG`, or a `MERGE_MSG` whose first line is `Squashed commit of the
    following:`, or while the index holds a path in conflict. The first of these that holds names it. The line is then
    `finish the <operation> first; then: <the same line>`, the operation `rebase`, `git am`, `merge`, `cherry-pick`,
    `revert`, `squash merge` or `conflict`.
    - **It names no git command for the operation.** `git commit --no-edit` is refused while a conflict stands, and a
      rebase goes on with another command. `git status` names the right one. git refuses `git rebase --continue` over a
      changed file, so the reader first sets ours aside: `git stash push -- <our files>`. A plain `git stash` takes the
      resolved conflict too, and the rebase then drops that commit.
    - **Run too soon**, that line's commit, which names its files, is refused by git in a merge or a cherry-pick, and
      elsewhere takes no file of the operation. In a merge, its `git add` has then staged our file, and the hook may
      refuse the merge's commit for it.
    - **A refusal of the hook that splits a change in parts** (ADR-8.2) says first how to leave that state, since git
      commits no part of a merge: `if you staged a change of your own in this merge: take it out of the index, keep what
      the merge brought, finish the merge, then commit that change alone; if the merge brought it all: undo the merge,
      then <the everyday words>`, with the operation's own name. The words that it adds hold no command. `git restore
      --staged -- <our file>` is the way out only where the operation did not change that file. Where it did, the
      merge's commit would lose what the other side brought.
    - **A horizon moves alone**, and a declaration may need two commits: neither fits in the operation's own commit.
    - **`registry move` and `setup clear`**, which stage what they write, are refused there (`E-REWRITE-DIRTY`): `finish
      the merge first; then run it again: <the command as typed>`.
    - **A line that holds no commit takes no such words**: `tessr fix`'s, a conflict's, and `tessr sync`'s beside its
      reader's change. The operation's commit takes those files.
    - **A squash whose author keeps its lines** (ADR-6.2) has its text in `MERGE_MSG` alone. A commit of ours made first
      would delete that file, and with it the squash's message and the choice.
    - **The limit:** either file outlives a squash merge whose changes were unstaged. A file staged later for another
      reason then reads as that squash merge, until a commit or `git reset` removes the file. What `git
      cherry-pick -n` stages from a commit with such a message reads so too. No work is lost.
    - **What breaks if this is wrong.** A commit of ours during `git revert -n` or `git merge --squash` ended the
      operation in git's eyes, and left its changes staged with no message and no `--continue`.
  - **A line that answers a refused commit** holds a commit only while the index holds nothing else than what the line
    is about. For `E-ENTRY-UNBOUND`'s exact move, that is the two names of the moved file, and the commit is of the
    whole index. For a storage change (ADR-8.2), it is `.tessera/registries.toml`, once the line's `git restore
    --staged` has run, and the commit names it. Elsewhere the words stand alone: `to keep the move git proves, commit it
    alone, then the edit`, and `land the change to registries.adr.storage alone first, then adopt again: <the adoption's
    plan>`. While an operation is under way, such a line holds no commit, no `git restore --staged` and no `finish`
    words, only its words: the hook refuses the commit that would finish the operation, and a document that a merge
    brings, once unstaged, is deleted by the merge commit. **What breaks if this is wrong:** beside a staged `keys.txt`,
    `git commit -m "Change the storage of adr" && git push origin main` published it.
  - **The limit:** `git push <remote> <branch>` publishes the branch, so a commit that the reader made earlier and never
    pushed goes with it. A file that the line names is committed whole, with the edits that its reader made there. Where
    such an edit cites a document that no commit holds, the hook refuses the commit. The line stops there: nothing is
    committed or pushed.
  - **What breaks if this is wrong.** After `git add notes.txt`, `tessr sync`'s line published `notes.txt` under
    `Record what tessr sync wrote`.
- **A path in a printed command names one file.** git reads `*`, `?`, `[` and `\` in an operand as a pattern, and a
  leading `:` as a rule of its own. So a path that holds one of these, in the name of a folder too, or that starts with
  `-`, is written `":(literal)<path>"` in each command that reads patterns: `git add`, `git commit`, `git checkout`,
  `git restore`, `git rm`, `git diff` and `git rev-list`. `git mv` and `mv` read none. The one pattern printed is a
  folder's own (section 2.19).
  - **What breaks without it.** With a Registry at `docs/[ab]`, `git checkout origin/main -- "docs/[ab]/DEC-3.md"` wiped
    an unsaved edit of `docs/a/DEC-3.md`, a file of no Registry, and exited 0.
- **A printed command writes over no work.** Each kind that could has one form.
  - **A command that puts a file back**, `git checkout <commit> -- <path>`, is printed only where the path is free:
    nothing stands there in the working tree, neither an ignored file nor a folder, and the index holds there no version
    that `HEAD` does not. Elsewhere the line keeps its other clauses, and this one is words:

    | Refusal | Words |
    |---|---|
    | `E-ENTRY-UNBOUND` | `origin/main binds ADR-1 at docs/adr/ADR-1-one.md: put its document there and stage it, keeping the work that stands there` |
    | `E-RESTORE-UNBOUND` | `commit ADR-1's document at docs/adr/ADR-1-one.md, keeping the work that stands there`, then its landing |
    | `E-CONFIG-SOURCE`, the file deleted and a change of it staged | `restore the file: put .tessera/registries.toml back as you staged it` |
    | `E-CONFIG-SOURCE`, a folder at its path | `restore the file: move the folder at its path aside, then put .tessera/registries.toml back as HEAD holds it` |
    | the same, a change of the file staged | `restore the file: move the folder at its path aside, then put .tessera/registries.toml back as you staged it` |

  - **A move between modes is undone in words**, since the file always stands there: `to undo the change, put
    allocator.remote and project.default_branch back as refs/remotes/origin/main has them` (ADR-8.2).
  - **A command that moves an untracked file** is `mv -n`, which replaces no file. `git mv` refuses by itself. No
    command that follows it may rely on its exit status, which is 0 on some systems where it moved nothing. The lines
    that repair git's own store move files by ADR-29.2.5.
  - **The undo of `setup clear`** applies the clear in reverse, and git refuses it over later work: `if this clear was a
    mistake: git update-index -q --refresh && git diff-tree -p --binary --no-ext-diff <tree> <commit> --
    .tessera/registries.toml CLAUDE.md llms.txt | git apply --index --whitespace=nowarn && tessr setup hooks`.
    `<commit>` is `HEAD` when the clear ran, and `<tree>` the index that the clear left, as `git write-tree` writes it.
    The line names each tracked file that the run removed or edited, by its name however many they are. The refresh
    keeps git from refusing a file whose date alone changed.
    - **After a later edit**, git merges a staged one that touches other lines. Otherwise it refuses the whole patch and
      changes no file: an edit not staged, one of the same lines, a deleted file written again. The hooks then stay
      removed. It is the undo after the clear's commit too, and leaves the files staged.
    - **The limit:** a folder standing where the clear deleted a file stops git midway, and keeps what it holds. git has
      then written some files and left the index as it was, so it refuses the same line again. Once the folder is moved
      aside, the line with `--cached` in place of `--index` puts the index back, and `git checkout-index --` with the
      same files writes those that are missing (UGD-18.14). It writes over nothing: `git restore` deletes the folder,
      and what it holds, where it was not moved.
    - **Rejected:** `git restore --staged --worktree -- <path>…`, which wiped an edit of `CLAUDE.md` made after the
      clear. Rejected too: `git stash push -- <path>…`, which fails on a path that the index no longer holds.
  - **The undo of the clear's second run says where to run it**: `if this clear was a mistake, on an up-to-date main
    with nothing uncommitted: git push origin <head>:<ref> … && git revert --no-edit <K> && git push origin main`
    (ADR-34.2.6). `git revert` refuses over a staged file, over an edit of a file that it writes, and during an
    operation. On another branch it makes its commit there, and `main` stays cleared. The words hold in every clone,
    whatever its state when the clear ran, since the reader runs the line later. Run elsewhere, it loses nothing: the
    ledgers are back, git takes the same push again, and the line can run again once the words hold.
    - **The limit:** where a later commit on `main` changed the same lines as K, `git revert` stops on a conflict, the
      ledgers already pushed. No work is lost. The reader resolves it, then runs `git revert --continue` and `git push
      origin main`, not the line again, whose revert would find nothing left to do.
    - **Rejected:** words chosen by the clone's state when the clear prints them, which is not the state the reader
      runs the line in. Rejected too: the revert before the ledgers' push. A push that fails then leaves the revert
      made, and the second run of the line stops on it.
  - **`setup clear` and `registry move` refuse `E-REWRITE-DIRTY`** where a file they would write holds an uncommitted
    change: their commit would take it. git reports no change in a file marked `--assume-unchanged` or
    `--skip-worktree`, so a marked file that stands in the working tree is refused too: `git update-index
    --no-skip-worktree -- CLAUDE.md; then run it again: <the command as typed>`. Each mark takes its own command, joined
    by ` && `, `--no-assume-unchanged` first: given both options at once, git clears the first mark alone. An untracked
    agent file that the clear deletes is written again by `tessr setup agents`.
  - **The undo of a merge**, printed by the `post-merge` hook, is `git reset --keep ORIG_HEAD`, which keeps a file
    staged since. `--merge` deleted it.
  - **The limits.** git replaces an ignored file that stands where a merge, a switch or a pull brings one, so a printed
    `git merge` loses it. `tessr setup agents`, which several lines hold, writes again each file that Tessera writes
    whole, such as `.claude/skills/tessera/SKILL.md` (section 2.24.4): an edit of one that no commit holds is lost, and
    UG-6 says so. A version that was staged, and that the file no longer holds, leaves the index at a `git add`, a `git
    restore --staged` or a `git reset --keep`: only `git fsck --lost-found` still finds it, until git prunes it.
  - **What breaks if this is wrong.** `git checkout HEAD -- .tessera/registries.toml`, printed after "once the folder at
    its path is moved aside" and pasted before that, deleted the folder and what it held, and exited 0. After `git rm
    --cached`, `E-ENTRY-UNBOUND`'s line wiped the edit still in the file. `E-RESTORE-UNBOUND`'s replaced a draft that
    its reader was writing at the same path.
- **A printed command runs from the folder where its reader stands.** Every path of a command that Tessera prints is
  written from the top of the working tree. Run anywhere else, `tessr` opens each command line it prints with `cd <top>
  && `, the top an absolute path: `next: cd /home/me/acme && tessr adopt docs/specs --plan`. At the top, no line
  changes. A line of several clauses takes the `cd` in each clause that holds a command, since the reader runs them at
  different times.
  - **The client writes it, in one place**, on every command line of a text answer: `next:`, `rename:`, and the lines
    of `setup agents` that load the plugin. It alone knows where it was run. Section 2.24.7's grammar says where each
    command starts, at the start of a clause or after its last `: `. No producer of a line knows of it.
  - **Where the reader stands** is the folder the client was run in. Git runs a hook, and an alias such as `!tessr
    status`, at the top, and puts the folder where its command was typed in `GIT_PREFIX`: the client reads it there. In
    a folder above its clone (ADR-37.2.3), the top is the clone's.
  - **An operand that the client repeats**, as an adoption's plan does, is written from the top too.
  - **Rejected:** `cd ../..`, which leaves the clone when the line runs twice. Rejected too: each path rewritten from
    the reader's folder, which every producer would have to do for every operand, and `git show <commit>:<path>` reads
    from the top in any case. And the `cd` on the lines that hold a path alone: that takes a list of commands to keep,
    and one missed shows an empty `git diff`.
  - **The limits.** `--json` and the MCP door write their commands from the top, with no `cd`. The door's `instructions`
    say so when its folder is not the top: `Run every command its answers name from <top>.` And a reader whose shell
    returns to another folder after each command stands where the client cannot see, and must repeat his own `cd`.
  - **What breaks if this is wrong.** From `docs/`, `git add docs/specs/a.md` and `tessr adopt docs/specs --plan` fail,
    and `git diff -- .tessera/registries.toml` prints nothing and exits 0: a reader sent to look at a change is told
    that there is none.
- **After a landing in words, the command starts with the fetch.** On another branch, a line says `land that commit on
  main (merge or pull request), and <words>: `, then a command of Tessera. With a remote, the landing is made there, and
  the clone does not hold it. So the function that writes the landing opens the command with `git fetch <remote> && `,
  whichever command it is; `E-ADOPT-CONFIG` and the storage change's `adopt again:` take that function too. Two commands
  need none, since each fetches the default branch before it reads it: `tessr sync` and `tessr ledger restore`. In Local
  mode there is none. **What breaks if this is wrong:** the command reads the default branch from before the landing.
  `tessr mint` is refused `E-MINT-REGISTRY` for a Registry that has landed, and `tessr adopt` `E-ADOPT-CONFIG`, whose
  `next:` asks for the landing just made.
- **`tessr setup converge` converges the default branch that its own fetch brings.** It fetches that branch beside the
  ledgers. Where the fetch moves it, the same run converges what the branch now declares, and so does its `--plan`. So
  `converged: no action` is true of the remote as that fetch read it, and a second run finds nothing to do. **What
  breaks if this is wrong:** after a names file landed by a pull request, the run printed `converged: no action`, exit
  0, and bound no name, while the fetch it had just made held the declaration; the same command, run again, started the
  Ledger. **The limit:** `--new-ledger <key>` is refused `E-CLI-USAGE`, before that fetch, for a key that this clone's
  view of the default branch does not declare; the command without the option fetches the declaration, and asks.
- **`retire` of an Entry the working tree's moves file relinks** is refused `E-RETIRE-STATE` with a `next:` that names
  both routes and repeats the command as typed, each operand written as UG-20.1 writes an operand: `to retire it now,
  delete that line of .tessera/moves, then run again: tessr retire ADR-3 --reason obsolete --force; to keep the move,
  land the line on main, then record it: tessr sync, then retire it: tessr retire ADR-3 --reason obsolete --force`.
  "Land it first" named neither the landing nor `tessr sync`, which records the relink. The relink line guards the
  write; it does not decide the retirement. So this refusal comes after every refusal that decides it, `E-RETIRE-BOUND`,
  `E-RETIRE-BY`, `E-RETIRE-NAME` and the Entry's own state among them (built on 2026-11-18): the command it repeats is
  then refused by nothing but the line it names. A bare `tessr retire ADR-3` of an Entry the default branch binds is
  refused `E-RETIRE-BOUND` first, whose `next:` adds `--by` or `--force`, and the command so completed meets this
  refusal and repeats as typed. **What breaks if this is wrong:** the relink of a bound Entry is the common case of
  this refusal, and checked first it repeated a bare `tessr retire ADR-3`, which both of its routes then ran into
  `E-RETIRE-BOUND`: "to retire it now" was false.
- **`E-INIT-ASK` carries the options given.** Built on 2026-11-18. Its two commands repeat `--preset <name>` when it was given: `to answer
  at a terminal: tessr init --preset planning; to answer in writing, print the proposal for the repository's owner and
  save the answers as .tessera/registries.toml: tessr init --preset planning --plan`.
- **An end of input is not the absence of a terminal.** Built on 2026-11-18. At a terminal, an end of input before the last answer, Ctrl-D,
  refuses `E-INIT-ASK` with its own message: `the input ended before every question was answered, and nothing was
  written; expected an answer to <the question>, found the end of input.`, the `next:` unchanged. The message "no
  terminal is here to ask them" stays for a standard input that is no terminal.
- **`init` checks what would refuse before it asks.** Built on 2026-11-18. Every refusal `init`'s draft or mechanics read before the
  answers, `E-CONFIG-SOURCE` for a remote whose HEAD the clone does not record among them, is given before the first
  question, so no answer is asked for a run that cannot use it.
- **`init --plan` is never refused `E-INIT-EMPTY`.** Built on 2026-11-18. It is the written form of the questions, and the terminal asks
  about a folder `init` does not recognise rather than refuse. When the draft `--defaults` would write declares at
  least one Registry, `--plan` is unchanged: its `not declared:` lines carry the questions, and its bytes are exactly
  those `--defaults` writes (ADR-26.2.23). Only when that draft declares no Registry, the case `--defaults` refuses
  `E-INIT-EMPTY`, does `--plan` print, for each such folder, its question and, in the bytes, its table commented out,
  with the two other answers as comments. The table is the one `tessr setup declare` writes for that folder,
  drawn by the same drafting, the shape it proposes included, and the terminal's answer `declare` writes the same
  table: one answer, one configuration, whichever route gives it:

  ```
  # docs/dn: 2 numbered documents (DN). Declare it, exclude it, or judge it as it stands? [judge]
  # To declare it, delete the "# " that starts each line of the table below.
  # To exclude it, add "docs/dn/**" to exclude under [citations] instead.
  # [registries.dn]
  # prefix = "DN"
  # title = "Dn"
  # counter_start = 1
  #
  # [registries.dn.storage]
  # kind = "directory"
  # path = "docs/dn"
  # file_name = "{PREFIX}-{n:03}.md"
  ```

  The table is the one `setup declare` would write for that folder. A draft saved with every such table still
  commented declares nothing: `tessr init` then refuses `E-INIT-EMPTY`, its `next:` `uncomment the table of each
  folder to declare in .tessera/registries.toml, then run again: tessr init`.
- **A terminal session whose answers declare nothing ends `nothing declared`** (built on 2026-11-18), exit 0, with ADR-26.2.23's `next:`,
  never `E-INIT-EMPTY`, whose `next:` asks the user to declare the folder the user just chose to judge as it stands.
  `E-INIT-EMPTY` stays the refusal of `--defaults` and of a saved draft that declares nothing.
- **`E-INIT-EMPTY`'s `next:` names the folders' commands when each runs as printed.** Built on 2026-11-18. When every `not declared:`
  line's command holds no placeholder, its key and prefix stated by the folder's names, the `next:` is those commands:
  with one folder, that line's command, `tessr setup declare docs/dn --key dn --prefix DN`; with several, each line's
  command, `;`-separated, in the order the lines print. When any of them holds a placeholder, `--prefix <PREFIX>` for a
  folder whose names state no prefix, the `next:` stays the generic one, which names the `not declared:` lines above
  it: a `next:` that starts with a command is pasted whole, and a placeholder in it would not run (AC-39).
- **`brief` and `resolve` of a padded id read it as `check` does.** An argument that would be an Address of a declared
  prefix but for the zeros of its number is refused `E-RESOLVE-ADDRESS` with `<arg> reads as <Address> but for the
  zeros of its number`, and its `did you mean:` names `tessr brief <Address>` with the Entry's title, or its state when
  it is removed, retired or released; `brief` never answers such an argument `E-BRIEF-TERM`, whose `next:` sent the
  newcomer to declare a Global registry for `ADR-003`.
- **An unknown command gets a "did you mean".** A word that is no command at its position (`tessr mnit`, `tessr setup
  delcare`) is refused `E-CLI-USAGE` as today, and above its `next:` prints `did you mean: tessr mint`, one line per
  command of that position whose name is within an edit distance of 2 (an insertion, a deletion, a substitution or a
  swap of two adjacent letters each counting 1), at most three, nearest first, then by name. With none, no line.
- **What breaks if this is wrong.** A `next:` is the one line an agent obeys without reading further. False, it
  sends the agent to `git diff` on an untracked file, to "land it first" with no command, to a `--plan` that refuses,
  or to declare a Global registry for a padded id, and the agent either stops or invents the step.

#### 2.24.3. A `--plan` changes nothing, and refuses only what its command refuses

RUL-167.4, RUL-167.8. `--plan` is the newcomer's safe first move; a plan that writes or refuses wrongly teaches the newcomer to
skip it.

- **A plan reads the remote, and never moves the clone's view of it.** `sync --plan`, `retire --plan` and `mint
  --plan` read the default branch and the ledgers of the remote as `ledger reset --plan` reads them: one `git fetch`
  with `--no-auto-maintenance`, `--no-write-fetch-head` and `--refmap=`, which adds objects that no ref names and
  moves no ref, no remote-tracking ref and no high-water mark. The plan is computed against the heads that fetch
  read, which its stamp names, and prints `read from origin (not fetched): default branch main <old12>..<new12>` in
  place of `fetched from origin: …`. A head behind the clone's high-water mark is refused as the command refuses it.
  In Local mode there is nothing to read. Section 2.7's bullet on `sync --plan`, which fetched, is replaced by this
  one.
- **A refresh names the command that refreshes** (RUL-167.8). `sync --plan` no longer moves the clone's view, so every `next:` that
  asks for a refresh, `FETCH_NEXT` among them, names `tessr system fetch`, which fetches and never grants: the `next:`
  of `E-CITE-UNKNOWN` and `E-ENTRY-UNREGISTERED` above the view, of `E-CITE-PADDED` above the view, of `E-CHECK-LEDGER`,
  of `notice[sync]` and of `tessr status`'s `notice[view]`. A `next:` that previews a grant keeps `tessr sync --plan`.
  Section 2.7's rule that a refresh names `tessr sync --plan` is replaced: what it guarded, that no refresh grants,
  `tessr system fetch` keeps.
  - *Each refresh ends its clause.* The above-the-view `next:` of `E-CITE-UNKNOWN` put prose after its command, `fetch
    the ledgers with tessr sync --plan and run again before minting anything (an id still unknown then is a wrong
    id)`, which fails AC-39. It becomes `if ADR-9999 is a typo, correct it; else this clone's adr ledger was last
    fetched at head <head12>, and an id still unknown after a fetch is a wrong id: before minting anything, fetch the
    ledgers and run check again: tessr system fetch`, the command ending the line; in text read whole, the fixture
    clause of ADR-7.2 stands before `else`, and in a markdown body the example clause ends the clause before `else`,
    so that the command still ends the line. Every other refresh `next:` this bullet names is written the same way.
    `E-RESOLVE-UNKNOWN` above the view, which shares this `next:`, names the verb that refused in place of `check`:
    `fetch the ledgers and run resolve again: tessr system fetch`, `run brief again` for `brief`, the MCP door's
    `resolve` and `brief` the same (built on 2026-11-18): after a refused `resolve`, "run check again" names a
    command the reader never ran, whose answer is not the one they asked for.
  - *AC-39 is judged on the text as printed.* The static reading of the `next:` templates read a value formatted into
    a template, `FETCH_NEXT` here, as a placeholder, and so passed a command followed by prose. AC-39's test also
    judges each `next:` the error-code fixtures print, as rendered, by the same rules, so a value formatted into a
    template is judged as the words it holds.
- **A plan computes what it can, then gives the refusal its command would give.** `registry move --plan` and `registry
  migrate --plan` with a file they would write modified print the plan, then the `E-REWRITE-DIRTY` refusal the command
  gives, its `next:` included, and exit 1. The rule holds for every refusal that guards a write rather than decides
  the plan: the reader sees the change and what to do before it. A refusal that decides the plan, an unknown Registry
  for one, is given alone, as today. `retire --plan` takes the rule for its two guards of the working tree (built on
  2026-11-18): the relink line of `E-RETIRE-STATE` (section 2.24.2), and `E-RETIRE-RELEASE`, a release whose name the
  working tree still declares (ADR-23.2.4), whose plan the release computes all the same, since a release lands with
  the commit that removes the name. `E-RETIRE-BOUND` and `E-RETIRE-NAME` decide the retirement, and are given alone.
- **`mint <registry> "<title>" --plan` works for every Registry.** For a Registry other than the Global registry it
  prints `would mint <id>	<path>`, the id being the next number of the Ledger as the plan read it, then the bytes
  the file, or the row, would hold; it writes nothing and grants nothing, so another clone may take that number
  first. It refuses what `mint` refuses. The Global registry's plan is unchanged. `mint --provisional --plan` is
  refused `E-CLI-USAGE`, as `adopt --provisional --plan` already was: a provisional mint grants nothing and writes
  only the working tree, its draft and at most a line of the moves file, which `git` undoes, so the draft is its own
  preview, and the `next:` names the preview of what grants, `tessr sync --plan`. This reads RUL-167.4's "refuses
  nothing it would not refuse for real" as a rule on what a plan judges, not on which options combine.
- **`retire --plan` works for every form**, an id, `--name` and `--release`, and prints what the retirement would
  record. Its help reads `--plan  print what it would record, write nothing`.
- **What breaks if this is wrong.** A plan that fetches moves the refs a user compares before they choose; a plan that
  refuses a dirty tree hides the change it guards; a `mint --plan` that works only for the Global registry tells the
  newcomer the project declares no Registry it plainly declares.
- **`init --plan` says what `tessr init` would do from this state, and nothing a later run would do.** Decided and
  built on 2026-11-26. The run is right and the plan was wrong: with a Global registry declared in the working tree, or in
  a commit the Default branch does not hold, the plan printed `would init-ledger lexicon`, and `tessr init` answered
  `converged: no action`, since a Ledger is created only for a Registry the Default branch declares (ADR-1.2).
  - With a configuration file in the working tree, the plan runs the chain as the run does and prints each step's
    line in the run's order: a line the run prints for a write (`did …`, `wrote …`) is printed with `would`, and a
    line the run prints for no write (`unchanged …`, `valid (…)`, `converged: no action`) is printed as it is. So a
    Registry the Default branch declares and this clone holds no Ledger of prints `would init-ledger <key>
    refs/tessera/alloc/<key>`, as `tessr setup converge --plan` prints it, the lines of the names it binds under it,
    and `would merge-union <key> <path>` where the run writes `.gitattributes`; and a hook the run would write prints
    `would write <path>`.
  - A Global registry the working tree's configuration declares and the Default branch's does not is no step of the
    run. The plan prints its creation after the steps, under one line that says when: `once
    .tessera/registries.toml lands on <default ref>, tessr init would init-ledger <key>`, then the lines of the names
    it would bind. The preview stays because a name bound at the creation is bound for good (ADR-23.2.4), and the
    rows can still change before the landing.
  - The plan ends with the configuration line `tessr setup converge --plan` prints, which says that the working
    tree's configuration differs and takes effect once it lands.
  - With no configuration file, the plan is the draft, as today: the run stops there too.
  - Where the run would ask a question, the plan prints it, as ADR-2.2 says (AC-627).
  - **The test that proves it.** In three states of one fixture (the Global registry declared in the working
    tree; committed and not pushed; landed), `tessr init --plan` then `tessr init`: every line of the run that starts
    `did ` or `wrote ` is in the plan with `would` in its place, in the same order; the plan holds no `would` line
    for a write the run did not make, but for the lines under `once … lands`; and in the first two states the plan
    holds `converged: no action` and no line starting `would init-ledger`.
  - **What breaks if this is wrong.** The plan is what a newcomer reads before a write that binds names for good. One
    that promises a Ledger the run does not create sends them to look for a failure that did not happen; one that
    prints `unchanged` while the run creates ledgers and writes hooks teaches them that a plan is not the run.

#### 2.24.4. `setup agents` asks before it edits a file the project holds

RUL-167.5, as `init` asks (ADR-26.2.23). Built on 2026-11-18.

- **What it asks about.** A file the project holds: one that exists before the run, that the run would change, that
  the project owns and that Tessera does not write whole, as `CLAUDE.md`, `AGENTS.md` and `llms.txt` when it adds its
  block where none stands. A block between Tessera's markers is Tessera's, rewritten without a question, as its
  marker says; a file Tessera writes whole (the skills, the plugin, the marketplace) and a file it creates are written
  without one.
- **The configuration is never asked about.** `.tessera/registries.toml` is Tessera's own configuration, not a file
  the project holds in RUL-167.5's sense: the `[mcp]` table is written by section 2.12's four answers, with no
  question, at a terminal or not. The consent it carries is given where section 2.12 puts it, by the review of the
  commit that lands it on the default branch, never by a prompt. So a first run with no terminal, in a repository
  whose agent files Tessera created or holds between its markers, asks nothing and refuses nothing, and a route of
  `next:` lines run by a script passes through it.
- **At a terminal**, standard input and standard output both terminals and no `--json`: for each such file, in the
  order it prints its files, it shows the lines it would add as a unified diff, then asks `Add this to <path>? [Y/n]`.
  A file answered no is left byte-unchanged and printed `left <path> unchanged`; the rest run as today, and the
  `next:` commits only what was written. An end of input writes nothing and refuses `E-AGENTS-ASK`.
- **With no terminal**, a run that would edit such a file and has no written answer for it writes nothing and refuses
  **`E-AGENTS-ASK`**, exit 1: `tessr: error[E-AGENTS-ASK]: CLAUDE.md: setup agents would add Tessera's block to a file
  this project holds, and no terminal is here to ask; expected a terminal, or an answer for each such file, found
  neither.`, its `next:` `to answer at a terminal: tessr setup agents; to answer in writing, read what it would add:
  tessr setup agents --plan, then answer each file: tessr setup agents --edit CLAUDE.md`, every such file named, with
  `--leave` in place of `--edit` for a file the owner keeps as it is.
- **The written answer** is `--edit <path>` or `--leave <path>`, repeatable, one per file that needs one. An answer for a
  file that needs none is refused `E-CLI-USAGE`, so an answer never reads as consent to something else. With an answer
  for every such file, `setup agents` asks nothing, terminal or not.
- **`tessr setup agents --plan`** asks nothing and writes nothing: it prints each file it would write, and under each
  file that needs an answer the diff and the question, its default in brackets. An agent shows it to the user, and
  runs the command with the user's answers.
- **What breaks if this is wrong.** `setup agents` appended 22 lines to a project's `CLAUDE.md` without a word: a file
  the project's agents read whole, every session, changed by a tool the user ran to install a plugin.

#### 2.24.5. The hook notice, and the wording

- **A clone with no hook is told where it writes.** Built on 2026-11-18. Section 2.16's notice prints, on standard error, whether or not
  standard error is a terminal, after the commands that write what a commit will carry: `mint`, `sync`, `adopt`,
  `relink`, `fix` and its subcommands, `setup agents`, `registry move` and `registry migrate`. `status`, `check`, `brief`
  and `resolve` keep printing it on a terminal only, so a script or CI that only reads stays quiet. It is never printed
  under `--json` or after a refusal. Its `next:` is `tessr setup hooks`, the one step a teammate's clone lacks, in
  place of `tessr init`. **Why:** an agent runs every command with standard error a pipe, so the notice never reached
  the one user most likely to commit unchecked.
- **A notice never fails the command it follows.** The exit code is that of the command's own work. Where what a notice
  reads once that work is done cannot be read, a hook or a floor ref for instance, the notice is left out, and the
  answer and the exit stay as they are. A failure of git's object reader is no such case: it replaces the answer, and
  names the phase of the act that it met (ADR-29.2.2). **What breaks if this is wrong:** `tessr mint` ends in an error
  after its grant, so an agent sends it again and is given a second number.
- **The wording slips, each with its replacement** (built on 2026-11-18, as the hook notice above is):
  - `E-ENTRY-UNREGISTERED` above the counter says one thing: before a fetch, `ADR-9 stands above this clone's ledger
    view at counter 2, so it may have been granted since the last fetch`, its `next:` the refresh; after one,
    `still above after the fetch, it was never allocated: claim it with tessr adopt <path> --plan, or rename it`. A
    message never holds both. "After one" is a fact of the run, never of the clone's past: the run's own fetch of the
    ledgers (section 2.8's lazy fetch, which a number above the view starts) read the remote, or `--fetched` states the
    ledgers fetched. A run whose fetch failed, a staged run that starts no fetch (section 2.8), and a run after a `tessr
    system fetch` it cannot repeat say "may have been granted since the last fetch", which stays true. Its `found`
    follows the message: `ADR-9 above this clone's ledger view at counter 2`, with `; it may have been granted` before a
    fetch alone.
  - `setup detect`'s line for a file another template numbers names both templates: `numbered 7 by
    {PREFIX}-{n}.md, not by the proposed {PREFIX}-{n:03}.md`. It compared against the proposed template, so "a template
    this registry does not declare" was false where the Registry declares it.
  - `fix --plan`'s configuration line reads `; tightened by the working tree: <key>, …`, `the staged tree` for the
    staged tree, never "the worktree tree".
  - The `offset` refusal of `/v1/brief` names every list `list` takes: `name the list it reads with list, one of
    coverage.case_variants, coverage.equal_titles, cites, cited_by, outside_policy`.
  - `E-MINT-NO-TABLE` says which column it lacks, and when the Global registry declares no aliases column it is
    `E-CLI-USAGE` at `--alias`, `[global.rows] declares no aliases column, so a name has no place for an alias`, its
    `next:` `mint the name without --alias, or declare aliases under [global.rows]`.
  - The record cache's description in `registries/index.py` states the eviction the code makes, the least recently
    requested record not held by a request in flight, never "least recently used".
- **What breaks if this is wrong.** A message that says both "never allocated" and "may have been granted" leaves the
  reader to pick, and the `next:` under it fetches whichever they picked.
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **a notice's line ends with no full stop, and an
  `unfinished` notice ends as its error does.**
  - The first line of a notice, `tessr: notice[<kind>]: <text>`, ends with no full stop, whatever its kind. It often
    ends with a path, a number or a command, which a reader copies, and a full stop after one reads as part of it.
  - `notice[unfinished]` is the one exception, and it is no second rule: its line is an error's own line with
    `notice[unfinished]: <CODE>: ` in place of `error[<CODE>]: ` (ADR-8.2), so it ends `; expected <x>, found <y>.`, full
    stop included, byte for byte the line the commit prints.
  - No notice of a kind other than `unfinished` ended with a full stop when the rule was decided: nothing was
    rewritten, and a test holds the rule.
  - **The test that proves it.** Over every notice text the package's source holds, read as AC-39's collector reads
    the `next:` texts: none of a kind other than `unfinished` ends with `.`; and on a fixture, an `unfinished` notice's
    line, with `error[<CODE>]: ` read for `notice[unfinished]: <CODE>: `, equals the error line `check --tree staged` prints
    for the same finding.
  - **What breaks if this is wrong.** Nothing is lost. A reader who sees both endings takes the full stop for a
    difference of meaning, and a path pasted with its full stop names no file.
  - **The User guide, once built.** UG-20.1 gains one sentence beside the error's shape: a notice's line ends with no
    full stop, and an `unfinished` notice is its error's line.

#### 2.24.6. Where these rules meet findings older than an adoption

RUL-167.7 decides apart whether findings older than an adoption stop a commit. These rules do not decide it:
section 2.25.8 settles each place below, for a repository adopted through debt's question.

- Section 2.24.1 leaves in place every padded id onto a removed or retired Entry: on the newcomer's clone, 122
  findings `tessr fix` no longer clears, each a finding older than the adoption.
- Section 2.24.4: the `next:` of `setup agents` commits the block it added to `CLAUDE.md`, `AGENTS.md` or
  `llms.txt`; when that file holds an older finding, the commit hook refuses the commit of what Tessera itself wrote.
- Section 2.24.5: a teammate who follows `next: tessr setup hooks` meets the hook, and every older finding in a file
  they touch.
- ADR-8.2's way out for a refused configuration: no check can judge a base whose configuration is refused, so nothing
  is old there, and every older finding of the tree stops the repair, in the hook as in CI. Its judging of a move to a
  remote is stopped by no older finding of a file the commit does not touch.
- ADR-8.2's no-hidden-finding rule and ADR-22.2's unresolved items show findings, and spans, that were silent: more
  older findings on an adopted repository, never fewer.

#### 2.24.7. A `next:` is one action

Decided on 2026-11-26; built on 2026-11-26 for `E-CITE-UNKNOWN`'s table, `E-ENTRY-UNREGISTERED`'s first row and `E-RESOLVE-UNKNOWN`; the rule over the other 155 and its test, not built. The guide says a `next:` is the one action that fixes a finding (UG-7.1), and an
agent acts on that line alone. A read of every `next:` text of the build, by the collector of AC-39's test, found a
choice in 158 of 747: the line names two actions or more, and leaves the reader to pick. The longest is
`E-CITE-UNKNOWN`'s, about 65 words and four options, which a newcomer meets in the first hour (UG-1.1).

- **One action.** A `next:` names one action: one command line, or one clause of prose that names one edit and at
  most one command, which ends it. It offers no alternative: no `, or `, no `if …; else …`, no `to …; to …`. The
  steps of one route are one action: joined by ` && ` in a command line, by `, then ` in prose.
- **A command when one exists.** When the action is a command that runs as printed, the `next:` is that command line
  and nothing else, as AC-39 writes a command line. A `next:` reduced to one action keeps its command.
- **A command in parentheses is one command line**, whatever `;` it holds and whichever word it starts with, as the ones
  that ADR-3.2.2 prints. It ends its clause as any other does, so what comes after it, such as sending the refused
  command again, is said in the words before its `: `.
- **Which action, when several would clear the finding.** The first of these that applies:
  1. the command that brings what this clone may lack (a fetch of the ledgers, an unshallow, a merge of what has
     landed), before any edit: an edit made against a stale Ledger view is the costly mistake;
  2. the rewrite the engine has proven, `tessr fix`;
  3. the edit that makes the text at the finding's location say what is declared: correct the id, write the label,
     shorten the section;
  4. for a refused command, that command, corrected, as it was typed.

  Never the action that changes the configuration so that the finding is no longer one (`citations.exclude`, a
  raised limit, an opened shape), never the removal of the text, and never a grant (`tessr mint`, `tessr adopt`) for
  a finding located at a Citation. Each of those is a decision above the finding; `tessr explain <code>` names them.
- **Where the rest goes.** What is true of this finding goes in its message. What else the finding may be, and the
  other ways out, go in the code's meaning, which `tessr explain <code>` prints, and in the "what to do" cell of the
  guide's error tables. A `next:` carries no reason after its action.
- **`E-CITE-UNKNOWN`.** For a Citation of one of this repository's own registries; the places ADR-33 adds, for a
  Citation of another repository, are among the 155 below:

  | The id is | Message | `next:` |
  |---|---|---|
  | above the Ledger view of a clone of a remote, and the answer's `fetched` is `null` (ADR-26.2.8): no lazy fetch ran in this request, or it failed, passed its deadline or fell in the pause, and `--fetched` was not given | `ADR-7 is above this clone's view of the adr ledger, last fetched at head <12 hex>` | `tessr system fetch && tessr check --fetched`, the `check` repeating the tree of the request (`tessr system fetch && tessr check --tree staged --fetched` from the commit hook) |
  | above the Ledger view, and the answer's `fetched` is `run` or `stated` | `ADR-7 was never allocated, though the ledgers were just fetched` | `correct the id` |
  | at or below the counter with no row, or in Local mode, or decided by a declaration's projection (ADR-8.2) | `ADR-7 was never allocated in registry adr`, as today | `correct the id` |
  | in a Registry that holds no Entry | as today | AC-341's, unchanged: it is one action |

  *Amended* on 2026-11-30 (built on 2026-12-01): a number no Ledger row holds is said with one verb, `allocated`, in
  every message: the second row's message reads `was never allocated, though the ledgers were just fetched`, in
  place of `was never granted`, and `E-ENTRY-UNREGISTERED`'s `still above after the fetch, it was never granted`
  reads `it was never allocated`. Both rows state one fact, so two verbs read as two acts;
  `granted` stays the word of a mint's act.

  *Amended* (proposed on 2026-12-06, from the adoption of five public repositories, to sign): **a number the counter
  skipped is said skipped.** In the third row, a number from `counter_start` to the counter that no row holds is one
  the counter moved past without granting it, as an adoption's `skipped` line says (ADR-5.2). Its message adds `,
  whose counter skipped it`: `ADR-7 was never allocated in registry adr, whose counter skipped it`;
  `E-RESOLVE-UNKNOWN` of such a number adds the same clause to its message. Any number at or below the counter, one
  below `counter_start` included, which was never in the numbering and takes no clause, expects `an id the adr ledger
  holds`, in place of `an id up to ADR-<counter>` and of `E-RESOLVE-UNKNOWN`'s `an allocated id of adr (counter <n>)`,
  since that range holds the number refused. A foreign Citation (ADR-33) reads the same. A number above the counter
  keeps its words. **What breaks if this is wrong:** ethereum/EIPs, adopted with 762 skipped ranges
  between EIP-1 and EIP-8530, refuses `EIP-90` with `expected an id up to EIP-8530`, a range that holds `EIP-90`: the
  reader is told the number is in range and is left to guess why it is refused.

  The first row's message always names a head: no Citation is judged against a Ledger this clone never fetched.
  With no Ledger of its Registry in the clone, `check` stops at `E-CHECK-LEDGER` before any Citation's verdict; a
  number of the Global registry is `E-CITE-NAME-NUMBER`, whatever its Ledger; and `resolve` and `brief` judge that
  Ledger as `check` does, reading its projection or refusing `E-CHECK-LEDGER` (*amended* on 2026-12-08, to sign; not
  built; ADR-8.2: they refused `E-RESOLVE-UNKNOWN` with a counter of 0, which told the reader to correct an id nothing
  had decided).

  The `expected` and `found` of the message are unchanged. The example in a code span, the fixture's file in
  `citations.exclude` and `tessr mint` leave the line. The catalog's meaning becomes: `A Citation names an id the
  Ledger view of its Registry does not hold. Above the view, the number may have been granted in another clone since
  the last fetch, so fetch before anything else, and never mint to make it resolve: a mint grants the next number,
  never the one cited. An id written as an example goes in a code span, a line of fixtures takes tessr:ignore
  <reason>, and a file of fixtures goes in citations.exclude.`
  - **The fetch is followed by the judgement that states it.** `tessr system fetch` alone would be printed again by the
    next commit: the hook fetches only when every finding is one a fetch may clear (ADR-26.2.8), and no verdict reads
    the age of a Ledger view, since equal stamps mean equal answers. The second command, `check --fetched`, states the
    fetch, so its answer is the second row's, and the route ends. When the fetch fails, `&&` stops the line at the
    fetch's own refusal.
    - *Amended* on 2026-12-07 (to sign): **a debt finding's route lists debt.** From the adoption of a
      public proposals repository on 2026-12-07, where `tessr check --debt` listed an id above the view in a debt
      file, a closed pull request's number in a vendored script, with `next: tessr system fetch && tessr check
      --fetched`: that second command lists no debt finding, so the route ended on a verdict that did not name the
      number, and the finding read as gone. A debt finding's `next:` of this row is `tessr system fetch && tessr check
      --fetched --debt`, with the `--tree` of the run, wherever it is printed. The second command then lists the
      finding as fetched, with `correct the id` when the number was never granted. **What breaks if this is wrong:**
      the owner of a debt file follows a `next:` and gets no answer about the number it was given for.
  - **No near id is named in the `next:`.** `correct the id` names no id. A near number that resolves is a
    suggestion, never an answer: written into a `next:`, it would be pasted, and a Citation of the wrong record
    verifies. *Amended* on 2026-11-28: the near ids are `did you mean:` lines (section 2.24.8), each `tessr
    brief <id>` with its title under it, in every row of the table above, so the first message of a typo names what
    it most likely meant while the `next:` stays the fetch where one is due. They are `E-RESOLVE-UNKNOWN`'s
    candidates, the ids one edit away from the cited number, and a fetch changes none of them.
- **The same rule for the other findings above the view.** `E-ENTRY-UNREGISTERED` takes the first row's `next:`;
  its line under a fetch, which offers the correction or the adoption, is among the 155 below. *Amended* on 2026-11-28:
  a candidate, a file or a row, whose `next:` would otherwise be `tessr adopt <path>`, stating a
  number no commit of this clone states, neither `HEAD` nor the Default branch as last fetched, takes that adoption
  at once, its message saying `<id> stands above this clone's ledger view at counter <n>, in no commit: tessr adopt
  checks the remote's ledger before it grants it`. No fetch can make it resolve: no other clone granted that number
  to a candidate this clone alone holds. And `tessr adopt` reads the remote's Ledger before it grants, refusing
  `E-ADOPT-NUMBER-TAKEN` for a number another clone took and `E-ADOPT-KNOWN` for a file already numbered there. A
  file another numbering tool just wrote, adr-tools' `adr new`, is this case; a file a pull brought keeps the fetch. `E-RESOLVE-UNKNOWN`, which `brief` and `resolve` raise, takes
  `tessr system fetch && tessr brief <the Address as typed>` (`resolve` for `resolve`), the command line's read
  fetching as ADR-26.2.8 says, and under a fetch `correct the address`.
- **`E-ENTRY-UNREGISTERED`: the adoption stays the one action.** Decided on 2026-11-26. A file in a Registry's
  folder that no Ledger row resolves to keeps `next: tessr adopt <path>`, which gives it a number for good.

  | The candidate | `next:` | |
  |---|---|---|
  | is named by an `adopt` line of the Moves file | `tessr sync` | as built |
  | is a moved Entry's file, by git's proof or by the number its name states | `tessr relink <id> <path>` | as built |
  | states a released number | `rename it to a name stating no number, then adopt it there: git mv <path> <new path> && tessr adopt <new path>` | as built: one route |
  | is a retired Entry's file, moved byte for byte | `git mv <path> <its recorded path>` | built on 2026-11-26: the move back alone; the adoption under a new number leaves the line |
  | stands in a Registry holding an unbound Entry whose number its name does not state | the named choice of the table below | built on 2026-11-26: its second half reads `if it is a new document, tessr adopt <path>`, so each action follows `if` and the test below reads the line as a choice |
  | states a pending Entry's id, in its name or in its first line `# <id> — <title>`, under the title its number was given under | `tessr relink <id> <path>` | an adoption would give the document a second number, or be refused `E-ADOPT-NUMBER-TAKEN` where the name states the number |
  | states a pending Entry's id under another title, or with none | the named choice of the table below: `if it is <id>, "<title it was given under>": tessr relink <id> <path>; if it is a new document: take <id> out of its name and its first line, adopt it with this, then change each citation of <id> that means it: tessr adopt <its path> --plan` | the number may be another clone's, and its document not landed yet |
  | states a pending Entry's id under another title than the one its document has on the Default branch | `take <id> out of its name and its first line, adopt it with this, then change each citation of <id> that means it: tessr adopt <its path> --plan` | the number has landed with its document, so no relink is offered to another |
  | stands at an Entry's place and is another document (ADR-5.2, *A place keeps its Entry's document*) | the named choice of the table below, where the Default branch holds no document at the place and the Entry is not retired; else its second action alone, never a relink | what landed, and what is retired, is no question; before that, the writer alone knows |
  | holds the text of an Entry whose own file holds another (ADR-5.2, *A text left beside its home*), or may be its document as that file may (*Two files for one Entry*) | the named choice of the table below | a document renamed over a stub, and a page rewritten whose old text is kept, leave one tree |
  | is listed in `citations.debt` | the named choice of the table below | built on 2026-12-01 (the amendment after that table) |
  | any other | `tessr adopt <path>` | as built |

  - **Another document at a place.** The message is the first below where the Default branch holds the Entry's document,
    the second where it held it and deleted it, the third where it never held it, and the fourth for a retired Entry;
    `row` is `file` in a directory Registry:

    ```
    tessr: error[E-ENTRY-UNREGISTERED]: docs/coins.md:7:3: COIN-3 is "Gamma" on origin/main, and the row added at its place is another document; expected COIN-3's document, found "Delta".
    tessr: error[E-ENTRY-UNREGISTERED]: docs/coins.md:6:3: COIN-2 was "Beta" on origin/main, and the row added at its place is another document; expected COIN-2's document, found "Zeta".
    tessr: error[E-ENTRY-UNREGISTERED]: docs/coins.md:7:3: COIN-3 was given to "Gamma", and the row added at its place is another document; expected COIN-3's document, found "Delta".
    tessr: error[E-ENTRY-UNREGISTERED]: docs/coins.md:6:3: COIN-2 was "Beta" and is retired, and the row added at its place is another document; expected COIN-2's document, found "Zeta".
    ```

    The way out names what must follow the document, and ends on its command:
    - for a row, `move its text into the row that this writes, delete it here, and change each citation of COIN-3 that
      means it: tessr mint coins Delta`. Taking the id out of the row would lead nowhere: its empty key cell is
      `E-FORM-ROWS`, and a title typed there is adopted with no id to read;
    - for a file, `take COIN-3 out of its name and its first line, adopt it with this, then change each citation of
      COIN-3 that means it: tessr adopt <its path> --plan`.

    The choice is `if it is COIN-3, "Gamma": tessr relink COIN-3 <its place>; if it is a new document: <the way out>`.
    `E-CITE-PENDING`, `E-RESOLVE-PENDING`, the `E-ENTRY-UNBOUND` of `resolve` and `E-ADOPT-NUMBER-TAKEN` give the same
    `next:` while another document stands at the place. None of them names a relink or a restore that the place does not
    admit.
  - **Whose title a relink is offered under.** `tessr relink <id> <path>` stands alone, at a file or a row, only where
    the candidate has the Entry's last title: the one its document has on the Default branch, else the one its number
    was given under. `E-ENTRY-UNBOUND` names a candidate under the same condition, and else writes `<its file>`. Where
    one of the two has no title, the answer is the one the rows above give. A row whose key states no number is outside
    this condition: its key is its text, so a renamed key is a new title (AC-28).
  - **Why the adoption, which cannot be undone.** The finding is that a file of the folder has no number, and the
    folder is declared to hold entries: the adoption is the one action that makes the tree say what is declared,
    and it runs as printed. A grant is Tessera's daily act, never a red button: `tessr mint` grants at every new
    record, and a number given by mistake is ended by `tessr retire` (UG-9.3). The actions that end or rewrite what
    others rely on are `retire`, `ledger reset` and `ledger purge` (ADR-13.2), and no `next:` names one alone.
  - **Why not the move out of the folder.** It clears the finding by taking the document out of what is judged, as
    `citations.exclude` does, and no command runs it as printed, since the engine knows no destination. Followed
    without reading, on a finished record, it leaves the record with no number and no finding: nothing asks for
    it again. A number given to a note is one row, visible for good, that a retirement ends with its reason.
  - **Why not `tessr mint` from its title.** It grants a number to a new file and leaves the candidate where it
    is: the finding stays, and the text is twice in the folder.
  - **Why not `tessr adopt <path> --provisional`.** It defers the grant to `tessr sync`, which only a branch
    makes later than the commit: on the Default branch the next refusal names `tessr sync`, and the grant
    follows. It adds a sync and a commit to every adoption to spare one row in the rare one.
  - **Whether the file is an entry is a decision above the finding**, as an id written as an example is. The
    code's meaning says it, built on 2026-11-26: `A staged tree or a commit holds a file its Registry's template
    numbers that no Ledger row records. Adopt it, or relink it if it is a moved Entry's file. A file that is no
    entry does not belong in the folder: move it out, since a number is given for good.`
  - **The message says the adoption is for good.** Decided and built on 2026-11-26. Wherever the `next:` names `tessr adopt`,
    alone or in the named choice, the message ends `; adopting it gives it a number for good`, before `;
    expected`. The first line then reads `tessr: error[E-ENTRY-UNREGISTERED]: docs/decisions/expiry.md: the file
    is a candidate of registry decisions and no ledger row resolves to it; adopting it gives it a number for
    good; expected every candidate an entry, found an unregistered file.`, and for a row of a File registry `the
    row <key> of registry <registry> is not registered: no ledger row resolves to it; adopting it gives it a
    number for good`. Where the `next:` names no adoption, a relink, `tessr sync`, the move back or the fetch,
    the message is unchanged. A `next:` says nothing after its command (AC-39): what a reader must know of the
    command before pasting it stands in the line read first.
  - **The named choice has `E-CITE-IDENTITY`'s form.** `if it is that entry, tessr relink <id> <path>; if it is a
    new document, tessr adopt <path>`: two actions, each after its condition. With one unbound Entry both commands
    run as printed, the id and the path written in full, as UGD-20 shows for a row. With several, the relink
    holds one placeholder, `<its id>`, which only the writer can fill, as `E-CITE-IDENTITY`'s first action holds
    `<its new address>`; the adoption runs as printed.
  - **A candidate that states a pending Entry's id is that Entry's.** Decided and built on 2026-11-26. An Entry
    minted on a branch and whose file was renamed before its first commit is pending, since the tree never held
    the recorded file, and its document is an unregistered candidate. `next: tessr adopt <path>` alone then gives
    the document a second number, and under `policy.adopt_on_commit` the commit hook gives it without asking.
    - A candidate that states a pending Entry's id, by the number in its name or in its first line, `# <id> — <title>`
      as `tessr mint` writes it, under the title that the Ledger commit of its number states, gets `tessr relink <id>
      <path>` alone. Under another title, or with none, it gets the named choice, which names the recorded title:
      nothing else tells the document that a clone minted and has not landed from a file someone numbered by hand. An
      Entry with no recorded title (ADR-5.2) gets the choice, less the title. Neither message says anything
      of an adoption being for good. The commit hook's adoption withholds both, its reason `(the file states <id>,
      pending)` and its `--json` item `{"registry", "path", "pending": [<id>]}`. The title is read by one walk of that
      Ledger's commits, for such a candidate alone.
    - Every other candidate keeps `tessr adopt <path>` alone, with the words that say an adoption is for good,
      whatever the Registry holds pending, and the hook adopts it as before. The choice of the table below stays
      that of an unbound Entry.
    - **Why no choice for a file that states no id.** A branch of a busy repository always holds entries pending
      from other branches. Asked of every new file there, the question would make a choice of the one-action line
      on most of them, and would print `tessr relink` onto another branch's Entry for a file that has nothing to
      do with it: followed, it binds that Entry to the wrong document.
    - **The residue, accepted.** A document that was minted, then written again under another name with its id
      line removed, states no id: it is told to adopt, and takes a second number. Both show: the first stays
      pending, every Citation of it refused `E-CITE-PENDING`, until it is retired.
    - **What breaks if this is wrong.** Followed as printed, the relink of a file numbered by hand binds another clone's
      Entry to it: `DEC-1`, minted and not landed in clone a, became clone b's document, and a's next check asked for it
      back. With the same title in both, it still does. The line is written in the tree's Moves file, which the change's
      review reads, and it records nothing in the Ledger before it lands.
  - **What breaks if this is wrong.** An agent that writes a scratch file into a Registry's folder and follows
    `next:` gives it a number on the remote, before any review. That costs one retired row. The other default
    costs a record that is in no Registry and that no check reports.
  - **The User guide.** The learning path follows `next:`: the opening of UG-7.1 shows a finished record, written
    by hand with no number, adopted as its `next:` says; the draft that is no decision yet, moved out of the
    folder or written as a draft with `tessr mint --provisional`, goes below UG-2.1's Reference mark with the
    code's meaning. UG-1.3's "do that first" then holds on every page of the path.
  - *Amended* (decided and built on 2026-11-29): **the adoption a `next:` names is its plan.**
    `E-ENTRY-UNREGISTERED`'s `next:` names `tessr adopt <path> --plan` wherever it names `tessr adopt <path>`: alone,
    after `git mv <path> <new path> && `, as the second action of the named choice, and in the line the amendment of
    2026-11-28 above prints at once. The plan writes nothing and lists the number each file would get, as built, then
    ends on a `next:` that is the apply, `tessr adopt <path>`, its operands those typed, written from the top, as `tessr
    ledger restore --plan` ends on its own. A plan that refuses, or adopts nothing, prints no apply line. The message
    keeps `adopting it gives it a number for good`. The rest of this section stands: the action is still the adoption,
    and only its first step changes.
    - **Why.** The adoption is the one `next:` that grants for good, and UG-1.3 tells the reader to run every `next:`
      as printed. With the adoption named bare, the guide must teach that rule and an exception to it, UG-1.3's step 4 and UG-7.1's
      opening, which plans by hand first: a reader learns to paste, and the one paste with no way back is the one
      the prose asks them not to make. With the plan, every `next:` runs as printed, and the grant comes one
      reviewed step later.
    - **What it costs.** One more command on the daily path of a record written by hand, and an agent that follows
      `next:` lines reaches the grant on the second line, with the plan read in between.
    - **What breaks if this is wrong.** With the adoption named bare, the grant stays one paste away: a reader or an agent that
      follows `next:` gives a number for good to a scratch file, or a second number to a document, before anyone
      reads what is granted. Built without the apply line, the plan is a dead end: an agent stops, and a person
      retypes the command, so the plan's `next:` is held byte for byte. The commit hook's adoption under
      `policy.adopt_on_commit` prints no `next:`, and is unchanged.
    - **The test that proves it.** Over every `next:` text AC-39's collector reads, none of
      `E-ENTRY-UNREGISTERED` names `tessr adopt` without `--plan`. On a fixture, the finding's `next:` pasted whole
      runs the plan, the plan's `next:` pasted whole adopts the file, and `tessr check --tree staged` then passes.
    - **The User guide, once built.** UG-1.3's "run it as printed" holds for the adoption too: its fourth step and
      its first form of a `next:` lose the exception they state until then. UG-7.1's opening example runs the
      `next:` as printed, then the apply line its plan prints. The other chapters take the new lines from the replay.
- **A named choice.** A `next:` names two actions only for a code of the table below. A code enters it through this
  section, when both hold: no input the engine reads says which action the writer means; and neither action is the
  one the order above selects, so a default would be a guess. Its form is two actions, each after its condition, `if <condition>, <action>; if <condition>, <action>`, or
  `to <end>, <action>; to <end>, <action>`, and `tessr fix` plans no rewrite for it (UG-8.4). A condition that would
  quote a text that is not plain takes the words of section 2.24.14 in its place.

  | Code | The two actions | Why two |
  |---|---|---|
  | `E-CITE-IDENTITY` | `tessr fix renumber --plan <from>=<to>`, `tessr fix confirm <address>` | whether a section moved or was renamed is the writer's knowledge, and each wrong answer is recorded: a false confirmation, or citations rewritten to another section (ADR-6.2) |
  | `E-RETIRE-STATE`, for an Entry the Moves file relinks | the retirement now, the move kept and landed first | section 2.24.2 (RUL-167.2): the refusal stands between two commands the user gave |
  | `E-INIT-ASK` and `E-AGENTS-ASK` | the answer at a terminal, the answer in writing | section 2.24.2 and section 2.24.4: who answers is the owner's choice |
  | `E-RETIRE-BY`, for a successor that a `retire` line ends | the Entry that replaced it, the deletion of its `retire` line | whether the successor was replaced or stays is the writer's knowledge, and each wrong answer is recorded: a chain to the wrong document, or a retirement lost |
  | `E-ENTRY-UNREGISTERED`, in a Registry holding an unbound Entry whose number the file's name does not state | `tessr relink <id> <path>`, `tessr adopt <path>` | whether the file is that Entry moved or a new document is the writer's knowledge, and each wrong answer is recorded: an Entry bound to another document, whose citations then verify, or one document under two numbers. The commit hook's adoption withholds such a file for the same reason (AC-30) |
  | `E-ALLOC-ABSENT`, where nothing shows that the numbers are taken (AC-627) | `tessr explain E-ALLOC-ABSENT`, the owner starting the Ledger at a terminal | whether a Ledger ever gave these numbers is the owner's knowledge; a wrong default starts a second numbering (ADR-2.2) |
  | `E-ALLOC-LANDED` (AC-621) | `tessr explain E-ALLOC-LANDED`, the claim of the landed number, or its relink where this run was just given that number | whether it was written by hand, is a mistake or was lost by the Ledger is known to who landed it; a claim is for good, and over a lost grant it leaves the others lost (ADR-2.2) |
  | `E-ALLOC-REGRESSION`, where the remote holds no Ledger (AC-628) | the route from a fork, the owner putting the Ledger back at a terminal | whether the remote is a fork, and whether another clone saw later numbers, is the user's knowledge; a wrong put-back gives numbers twice (ADR-2.2) |
  | `E-ALLOC-REGRESSION`, where the remote's Ledger is behind the mark or on another history (AC-11) | the push, or the plan of a reset, by the owner; a fresh clone | whether the Ledger lost the head or its owner took it back is the owner's knowledge, and a wrong push or reset brings a mistake back for everyone (ADR-2.2) |
  | `E-ALLOC-REGRESSION`, where the remote holds no Ledger and no one head of the clone records every number, and `E-RESET-HISTORY` for a head that git still holds (AC-636) | the plan of a reset with one `--include <sha>` for each such head, the same with `--unknown released` | the same knowledge: a wrong default frees a lost number, or raises the floor for good (ADR-2.2) |
  | `E-ALLOC-REGRESSION`, a copy of a Ledger that the Ledger does not contain (AC-644) | the plan of a reset that includes it, or the declaration of its Registry again; its deletion | whether its numbers are this repository's or another's is the owner's knowledge: a wrong deletion loses numbers for good, a wrong reset brings in another repository's (ADR-1.2) |
  | `E-ENTRY-UNREGISTERED`, a candidate that states a pending Entry's id, under another title than its number was given under, or in a clone that did not give the number | `tessr relink <id> <path>`, the id taken out, `tessr adopt <its path> --plan`, and its citations changed | whether it is that Entry's document is the writer's knowledge; a wrong relink gives another clone's number to this file |
  | `E-ENTRY-UNREGISTERED`, another document at the place of an Entry whose document the Default branch does not hold | `tessr relink <id> <its place>`, a number of its own for the document and its citations | a new number whose title changed and whose first commit a squash or an amend erased leaves the tree that a second document leaves (ADR-5.2) |
  | `notice[title]`, a changed title whose document the Default branch does not hold, in a tree without the relink line | the same two, the first after `if it is still that document` | the notice stands beside every retitle of a new number, and a line obeyed for a second document would give it the number (ADR-5.2) |
  | `E-FORM-ROWS` and `E-ADOPT-DUPLICATE`, two rows of one id, one of them under its Entry's title | the two rows made one, a number of its own for the other and its citations | a union merge leaves the same two rows where one branch retitled the row and the other edited it; a wrong mint gives the document a second number (ADR-9.2) |
  | `E-ENTRY-UNREGISTERED`, a file that holds the text of an Entry whose own file holds another | that own file taken away and `tessr relink <id> <path>`, `tessr adopt <path> --plan` | whether the document was renamed, or rewritten with its old text kept, is the writer's knowledge; a wrong adoption gives the document a second number, a wrong relink takes the number from the page filled in (ADR-5.2) |
  | `E-ENTRY-UNREGISTERED`, a file that may be the document of an Entry bound to another, the Ledger knowing neither that other file's text nor its title | the same two; where an active Entry is unbound beside them, its relink between the two | the document went back to a name or changed it, and was edited, or a page was written there: the same files, and a wrong answer gives the number to the page (ADR-5.2) |
  | `E-ENTRY-UNBOUND`, where names changed hands and the files can mean two things: an exchange or a turn, a shift whose first name holds another text, one document put over another's | the two of the table in ADR-5.2, *A number stays with its document when names change hands* | whether the files changed names, or a text was written where it stands, is the writer's knowledge; a wrong relink moves a number that was right, a wrong new title leaves it on the other document (ADR-5.2) |
  | `E-ENTRY-UNREGISTERED`, a landed candidate that states the number of an Entry bound to another landed file that does not state it | `tessr relink <id> <path> --now`, the id taken out and `tessr adopt <its path> --plan` | whether the number was written by hand before the other file was given it, or after, is the knowledge of who landed it (ADR-2.2) |
  | `E-GIT-VERSION` of root's git, `E-ENGINE-UNREACHABLE` of root's remote on this machine (ADR-3.2.2) | the command run as another account; what root does for itself, the update of git or the name of the remote's path in `safe.directory` | `tessr` knows neither whether another account can do the work nor whom root trusts |
  | `E-CITE-STALE`, a line of `HEAD` with no other alike that now cites another section of the Entry, where its own has moved (ADR-6.2) | the Address its section has now, a word added to the line | whether an earlier repair or the author wrote that Address is the writer's knowledge; a wrong rewrite moves a right Citation, and passes every check |
  | `E-CITE-STALE`, a Provisional id that has two final ids | the rewrite to one, the rewrite to the other | which document the Citation means is the writer's knowledge; a wrong rewrite names another document and passes every check (ADR-2.2) |
  | `E-CITE-STALE`, `E-CITE-IDENTITY` and `E-CITE-DROPPED`, of a line that a rebase, an amend or a squash rewrote (ADR-6.2) | the repair, `tessr fix` or `tessr fix renumber --plan <address>=<its new address>`, with `--was <O sha12>` but in a squash, or `correct or remove the citation` for a section that was dropped; what keeps the line, `nothing to do`, or in a squash the `mv` and the commit of ADR-6.2, where no finding of a number's document stands | the old commit held one section there and the new one holds another, and the author saw both: which he meant is his knowledge, and a wrong repair moves a Citation he placed. For one line the conditions name the two titles, `if you meant "<old title>"` and `if you meant "<new title>"`. For several, each says what it takes: `to repair all 3 lines`, `to repair each line that has a rewrite` or `to repair the citations of <address>`, then `to keep all 3 as written, <address> being "<new title>" now`. Where the Address holds nothing now, the first action stands alone, `if the section moved:` before a `tessr fix renumber` |
  | `E-ENTRY-UNREGISTERED`, a candidate listed in `citations.debt` | `tessr adopt <path> --plan`, the exclusion in `registries.<key>.storage.exclude` | the owner declared the file older material, kept as it is, and whether it is a record is his knowledge; each wrong answer is recorded: a page numbered for good, one retired row; or a record excluded, one line of the configuration's diff (the amendment below) |

- *Amended* (decided and built on 2026-12-01): **`E-ENTRY-UNREGISTERED` of a file listed in
  `citations.debt` names the exclusion beside the adoption.** A candidate that `citations.debt` lists, and that no
  earlier row of the first table names, takes the named choice of the row above, as `E-FORM-NAME`'s names the
  exclusion after its rename (ADR-5.2), above the view in no commit included:

  ```
    next: if it is a record: tessr adopt docs/decisions/expiry.md --plan; if it is not: exclude it in registries.decisions.storage.exclude
  ```

  - **Why.** A file `init` keeps as debt inside a storage folder is a candidate (section 2.25): debt covers its
    Citations' findings and never `E-ENTRY-UNREGISTERED`, so every commit that changes it is refused, and the one
    route the line offered numbers it for good. The ruling of 2026-11-26 above rejected the move out of the folder,
    which no command runs and which leaves a finished record silent. The exclusion is another act: an edit of the
    configuration, which lands alone on the Default branch and is read in its review (ADR-8.2), and which the line
    offers only under its condition. Neither action is the one the order above selects, one granting a number and
    the other editing the configuration, so the code enters the table.
  - **Why only a file listed in `citations.debt`.** The list is the owner's own word, given to `init` or `setup
    declare`, or written by hand, that the file is older material kept as it is: whether it is a record is open,
    and the engine reads that word. Every other unregistered candidate is a file written into a folder of records
    since, almost always a record, and the ruling of 2026-11-26 stands for it: its `next:` stays `tessr adopt <path>
    --plan` alone, the line of a candidate above the view in no commit included.
  - **The grammar holds.** Split at `; `, the first clause's text after its last `: ` is `tessr adopt <path>
    --plan`, a command line naming the adoption with `--plan`; the second's, `exclude it in
    registries.<key>.storage.exclude`, starts with no command word, so that clause is words: it names no command
    and offers no alternative, holding no `, or ` and opening with no `or `. The test of a named choice as first
    built, each clause `<prose>: <command>` or prose holding no `: `, reads the second clause as prose after its last
    `: `; the re-ruled grammar below, under which prose may hold `: `, reads it as words: the test of a named choice
    reads a choice opening `if it is a record: ` with it, and is proven on this line.
  - **The rest stands.** The rows with a relink, `tessr sync`, the move back and the rename of a released number
    keep their lines. The choice beside an unbound Entry keeps its two clauses, the relink or the adoption: a third
    breaks the form of two. The message keeps `adopting it gives it a number for good`. The code's meaning, which
    `tessr explain` prints, keeps its last sentence, `A file that is no entry does not belong in the folder: move it
    out, since a number is given for good.`: it stays true of a debt file, which the exclusion takes out of the
    Registry's candidates where the move takes it out of the folder, both leaving it unnumbered.
  - **`init` and `setup declare` say the same** for such a file. Wherever they print the question of a unit
    (section 2.25.3), each file of the unit that would be an unregistered candidate of a Registry the run declares
    gets one line after the question, whatever the answer: in a plan after the question's line, at a terminal once the
    question is answered the first time. The unit's `--json` item lists those files under `"unregistered"`, each
    `{"path", "registry"}`, and a terminal's question carries their lines as `"after"`:

    ```
    doc/adr/legacy-notes.md is a candidate of registry adr that debt does not cover, so every commit that changes it is refused; if it is a record, adopt it once the declaration lands: tessr adopt doc/adr/legacy-notes.md --plan; if it is not: exclude it in registries.adr.storage.exclude
    ```

  - **What breaks if this is wrong.** With the adoption alone, a page `init` kept as debt blocks every edit, and an agent that
    follows the line numbers it for good. Followed without reading, the second clause leaves a finished record with
    no number and no finding; the configuration's diff, which lands alone, is the one place that shows it. Widened
    to every unregistered candidate, the choice would sit on the commonest finding a newcomer meets, a record just
    written by hand, and an agent that reads past the first condition would exclude it.

- **The other 155**, the table's own texts among them. Each is reduced to one action by the order above, or enters
  the table through this section, with its reason. The order decides most without a judgement: a clause that only names a read (`; to list them:
  tessr status`) leaves the line, or is the action when the edit needs what it prints; a pair of which one edits the
  configuration, removes the text or grants a number keeps the other. A pair of two edits of the configuration
  itself, or of two forms of one request, is not decided by the order: it is decided here, code by code, before it
  is built.
- **The test that proves it.** Over every `next:` text AC-39's collector reads from the package's source: none
  holds `, or `, `; or `, `; else`, `, else `, `; if `, `; to `, `either` or `; otherwise`, except a text whose code
  is in the table, which holds exactly two conditions. The judge is proven first on planted texts, one per pattern.
  And on fixtures: the four rows of `E-CITE-UNKNOWN`'s table, each `next:` byte for byte, the first run pasted whole
  from the commit hook's output and ending with the second row's.
- **What breaks if this is wrong.** An agent takes the first clause of a choice. In `E-CITE-UNKNOWN`'s line today
  that is `correct it`, on an id another clone may have been granted an hour ago; in others it is `remove the
  citation`, which deletes a true sentence to clear a finding. And if the order above picks wrongly for a code, the
  line prescribes the wrong edit with the confidence of a single action: so a pair the order does not decide is
  never reduced by the implementation's own choice.
- **The User guide, once built.** UG-1.3 and UG-7.1 stand as written. UG-8.4 names the table above in place of
  `E-CITE-IDENTITY` alone. UG-1.2's row and every chapter that shows `E-CITE-UNKNOWN` take the new lines from the
  replay.
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **the command of a `next:` follows its last `: ` and ends
  its clause.** The guide tells the reader to run the `next:` line (UG-1.3), and a reader, a person or an agent, must
  find the command in it by one rule: a command never follows `, `, as in `if the section moved, tessr fix renumber
  --plan …`. The amendment after this one holds the grammar of a line, the clause of the test that judges it and the
  sentence for UG-7.1.
  - **A condition is prose.** A `next:` that names its case writes it before the command, and `: ` between them,
    never `, `:

    ```
      next: if the section moved: tessr fix renumber --plan DEC-1.decision=<its new address>; if it was taken out: take this citation out
    ```

  - **A named choice is two such clauses**, joined by `; `, each of the form `<prose>: <command>` or `<prose>` alone.
    The rule then holds per clause: a clause's command follows the clause's last `: ` and ends the clause. The form of
    the table above reads `if <condition>: <action>; if <condition>: <action>` and `to <end>: <action>; to <end>:
    <action>`, in place of its commas.
  - **`E-CITE-IDENTITY` plans both routes.** The guide's steps run `tessr fix confirm --plan` before `tessr fix
    confirm` (UG-8.4), and the `next:` skips that plan while it plans the other route. Both clauses plan. The exact
    line:

    ```
      next: if the section moved: tessr fix renumber --plan DEC-3.decision=<its new address>; if it is the same section renamed: tessr fix confirm --plan DEC-3.decision; if it was taken out: take this citation out
    ```

    The table's row reads `tessr fix renumber --plan <from>=<to>`, `tessr fix confirm --plan <address>`.
    *Amended*: its third clause is for a section taken out. The two others are false then, and an agent that obeyed one
    confirmed another section in its place (ADR-6.2). It has no command: the edit is the author's, and nothing is
    recorded.
  - **`E-BRIEF-TERM` never names a mint.** A `next:` that reads `if you meant Cache, tessr brief Cache; else
    tessr mint lexicon "Cahce"` offers, by its `else`, to declare the typo as a name, for good. A refused `brief` is
    answered by the brief the reader meant (the order above, item 4), and a grant is a decision above the refusal.
    The exact lines, with one suggestion, with several, and with none in a project whose Global registry has the key
    `lexicon`:

    ```
      next: tessr brief Cache
      next: run the did you mean line that names what you meant
      next: list the declared names: tessr status lexicon
    ```

    The line with no Global registry declared, and the hand-over to `tessr explain` for a code or a word of
    `tessr`'s own output, are unchanged; the first is a pair of two forms of one request, decided with the other 155.
    This replaces ADR-10.2's sentence on the `next:` of a refusal with suggestions.
  - **The test that proves it.** Over every `next:` text AC-39's collector reads, and over each `next:` the error-code
    fixtures print, as rendered: no text holds `, tessr ` or `, git `; a text of the table above holds exactly one `; `,
    that of `E-CITE-IDENTITY` two where a section holds the Address, and each clause passes alone, by the clause's test
    of the amendment after this one. The judge is proven first on planted texts: a command after a comma, and a title
    that holds `: `. And on fixtures, the three lines of `E-BRIEF-TERM` and the line of `E-CITE-IDENTITY` above, byte
    for byte; no `next:` of `E-BRIEF-TERM` holds `tessr mint`.
  - **What breaks if this is wrong.** An agent that cuts a `next:` at its last `: ` runs half a title as a command,
    which is why a separator counts outside quotes (the amendment after this one). And a command after a comma is
    found by no rule: the same agent runs nothing, or the words before it.
  - **The User guide, once built.** UG-7.1's third item takes the sentence of the amendment after this one.
    UG-4.1 loses its sentence on
    the brief named before the mint, and its example, UG-8.4's and UG-9.3's take their lines from the replay.
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **a clause of a `next:` carries a command or carries none,
  and its text says which.** Prose may hold `: `: of the 923 `next:` texts and parts of texts AC-39's collector
  read on 2026-11-27, 93 held prose after their last `: `, a reason, a value to write or a list (`nothing to do: the
  row's names are bound`), and they stay as written, since a reader needs one rule that finds the command, not a
  line without colons. The 28 that named a command inside prose, after no `: ` (`run tessr setup converge`), are
  reworded below. This amendment holds the grammar of a line, the clause of the test that judges it and the
  sentence for UG-7.1; the rest of the amendment above stands.
  - **A line is one clause, or several joined by `; `.** Each clause has one of three forms:

    ```
      <command>
      <prose>
      <prose>: <command>
    ```

  - **The command words** are a closed list: `tessr`, `git`, `mv`, `mkdir`, `pip`, `lsof` and `uv`. A clause starts with
    a command word when it starts with one of them and a space. A program enters the list through this section.
  - **How a clause is read**, by the first of these that holds:
    1. it starts with a command word: the clause is a command line, whole;
    2. the text after its last `: ` starts with a command word: that text is the clause's command line, and ends
       the clause;
    3. else the clause is prose. It carries no command, and may hold `: `.

    A command line is AC-39's: commands joined by ` && `, each starting with a command word, and nothing after the
    last, neither `, then …`, `, or …` nor a gloss.
  - **A separator counts outside quotes.** A `; ` or a `: ` inside a quoted operand separates nothing: `tessr mint
    decisions "Cache: reads"` is one command. An operand that holds either holds a space, so the function that
    writes every operand of a suggested command (UG-20.1) has quoted it: no writer of a line has a rule to keep.
  - **Prose names no command.** No clause holds a command word followed by one of its program's commands anywhere
    but at its start or after its last `: `. A step with no command to give is said in words, and may name a verb
    of `tessr` as a word: `retire the number`, `converge once`, `by a push`.
  - **A reader runs the command a clause ends on, so the clause is written for that:**
    - a clause that offers an alternative carries no command. A clause that holds `, or ` outside quotes, or
      opens with `or `, is prose: a command after its last `: ` would be one branch's, and the reader would run
      that branch;
    - the command does no harm run first. It is the first step of the route the prose names, or it refuses until
      the steps before it are done.
  - **A line to write is a value, and no command.** Where a clause ends on text the reader writes into a file,
    and that text starts with a command word, it stands between double quotes, as a value does (section 2.24.11):
    the reader would run it otherwise. The two lines of `notice[hook]`, each before and as ruled:

    ```
      next: make it the first command of that hook, after its #! line: tessr system pre-commit || exit $?
      next: make it the first command of that hook, after its #! line: "tessr system pre-commit || exit $?"
      next: make this line the first command of that hook, or add it to the configuration of the tool that runs it: tessr system pre-commit || exit $?
      next: make this line the first command of that hook, or add it to the configuration of the tool that runs it: "tessr system pre-commit || exit $?"
    ```

    Run as a command, the line ends the reader's shell when the check refuses. The other values the build writes
    after a last `: ` start with no command word: a field's label starts with `**`, a table with `[`, a line of the
    Moves file with its own first word.
  - **A route of two commands with a step between them is two clauses**, the second opening with `then`. The
    second command comes after a landing, an edit or a reading, so ` && ` cannot join them, and each ends its own
    clause. A named choice stays two clauses, each after its condition, as above.
  - **The 28 lines that named a command in prose**, each before and as ruled, with the values of one run. A line
    that offers an alternative becomes prose (rows 11, 15, 19, 22 and 25), or keeps the command both branches lead
    to in a `then` clause (rows 12 and 13): its reduction to one action is decided with the other 155.

    | | Code | Before | Ruled |
    |---|---|---|---|
    | 1 | the landing line of `setup agents` and `setup converge` | `git add AGENTS.md && git commit -m "Set up Tessera for agents" && git push origin main` | unchanged: a command line, whole. On another branch, `git add AGENTS.md && git commit -m "Set up Tessera for agents", then land that commit on main (merge or pull request)` reads `git add AGENTS.md && git commit -m "Set up Tessera for agents"; land that commit on main (merge or pull request)` |
    | 2 | `E-MCP-CLIENT` | `add "claude-code" to [mcp] clients in .tessera/registries.toml on the default branch, then git fetch` | `add "claude-code" to [mcp] clients in .tessera/registries.toml on the default branch, then fetch it: git fetch`; with no `[mcp]` table, `add an [mcp] table with clients = ["claude-code"] to .tessera/registries.toml on the default branch, then fetch it: git fetch` |
    | 3 | `E-MCP-CLOSED` | `a human runs tessr system mcp open, then the agent host starts the server again` | `a human opens the MCP door, then the agent host starts the server again` |
    | 4 | `E-CHECK-CONFLICT`, in a File registry of heading rows | `before you edit it, show each side whole with git checkout --conflict=diff3 -- docs/tasks.md; keep both sides' rows, each heading with its own lines, delete the marker lines, then git add docs/tasks.md` | `keep both sides' rows, each heading with its own lines, delete the marker lines, then stage the file: git add docs/tasks.md` |
    | 5 | `E-MIGRATE-STATE`, three places | `bind each first, a moved entry with tessr relink <id> <path>, a new document with tessr adopt <path>` | `bind each first, as its own finding says: tessr check --tree worktree`; after `rename each unnumbered file to its id, and`, the same words |
    | 6 | `E-REWRITE-FILTER` | `edit the citation by hand, then run tessr check --tree worktree` | `edit the citation by hand, then check it: tessr check --tree worktree` |
    | 7 | `notice[links]` | `fix them, each listed by tessr status --json, then remove check_links = false from [registries.notes]` | `list them: tessr status --json; then fix each, and remove check_links = false from [registries.notes]` |
    | 8 | `notice[shape]` | `fix them, each listed by tessr status --json, then set enforce = "all" in [registries.tasks.shape]` | `list them: tessr status --json; then fix each, and set enforce = "all" in [registries.tasks.shape]` |
    | 9 | a rewrite onto a retired Entry that has a successor (section 2.24.1) | `if it means the retired DN-1, write DN-1; if it means its successor, write DN-7; read them first with tessr brief DN-1` | `if it means the retired DN-1, write DN-1; if it means its successor, write DN-7; read them first: tessr brief DN-1` |
    | 10 | a rewrite onto a removed or a retired Entry (section 2.24.1) | `if it means the removed DN-1, read it first with tessr brief DN-1, then write DN-1, which cites a removed entry` | `if it means the removed DN-1, read it first, then write DN-1: tessr brief DN-1`; the example clause and the fixture clause follow it as built |
    | 11 | `E-MINT-EXISTS` | `keep it as ADR-7, or move it away and run tessr retire ADR-7` | `keep it as ADR-7, or move it away and retire ADR-7` |
    | 12 | `E-CHECK-LEDGER`'s undecided row of a File registry, on a branch | `land the declaration without the unnumbered rows of docs/tasks.md, or with each row stating its number; then tessr setup converge, and tessr adopt docs/tasks.md` | `land the declaration without the unnumbered rows of docs/tasks.md, or with each row stating its number; then converge and adopt it: tessr setup converge && tessr adopt docs/tasks.md` |
    | 13 | the same, for a file of a directory Registry | `land the declaration without docs/notes/kickoff.md, or with a name stating its number; then tessr setup converge, and tessr adopt docs/notes/kickoff.md` | `land the declaration without docs/notes/kickoff.md, or with a name stating its number; then converge and adopt it: tessr setup converge && tessr adopt docs/notes/kickoff.md` |
    | 14 | `E-MOVE-KIND` | `move its one file with tessr registry move tasks --path <path>` | `move its one file: tessr registry move tasks --path <path>` |
    | 15 | `E-PURGE-DECLARED` | `remove [registries.decisions] from the configuration on the default branch first, or run tessr ledger reset decisions --plan` | `remove [registries.decisions] from the configuration on the default branch first, or reset it and keep it declared` |
    | 16 | `E-RESET-HISTORY`, in Local mode | `restore commit 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e, then tessr ledger reset decisions --plan --include 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` | `restore commit 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e, then plan the reset with it: tessr ledger reset decisions --plan --include 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` |
    | 17 | `E-SYNC-CONFLICT` | ``restore the first line `# DEC-draft-3f9a1c-2 — <title>`, then run tessr sync`` | `restore the first line "# DEC-draft-3f9a1c-2 — <title>", then sync again: tessr sync`, its value between double quotes (section 2.24.11) |
    | 18 | `E-PURGE-PREFIX` | `restore [registries.decisions] on the default branch and converge once, which records its prefix, then remove its declaration and tessr ledger purge decisions --plan` | `restore [registries.decisions] on the default branch and converge once, which records its prefix, then remove its declaration and plan the purge again: tessr ledger purge decisions --plan` |
    | 19 | `E-ALLOC-REGRESSION`, a malformed floor | `restore refs/tessera/floor/DEC to a floor commit this build wrote with git push, or purge again` | `restore refs/tessera/floor/DEC to a floor commit this build wrote, by a push, or purge again` |
    | 20 | `E-ALLOC-REGRESSION`, a floor ref that holds no floor | `restore refs/tessera/floor/DEC to the last floor commit of its prefix with git push` | `restore refs/tessera/floor/DEC to the last floor commit of its prefix, by a push` |
    | 21 | `E-ALLOC-REGRESSION`, a counter ref that holds another Ledger | `restore refs/tessera/alloc/decisions to the last ledger commit of decisions with git push` | `restore refs/tessera/alloc/decisions to the last ledger commit of decisions, by a push` |
    | 22 | `E-CLI-USAGE`, `retire --name` beside an id or a reason | `retire the entry with tessr retire <id>, or the name with tessr retire --name "<name>"` | `retire the entry by its id alone, or the name with --name alone` |
    | 23 | `E-CLI-USAGE`, a command line no command takes | `run tessr --help` | `tessr --help` |
    | 24 | `E-LSP-RENAME` | `run tessr check, then rename again` | `check the tree, then rename again: tessr check` |
    | 25 | `E-CONFIG-SOURCE`, the working tree's file absent | `run tessr init, or restore the file` | `restore the file, or declare the registries again with init` |
    | 26 | `E-ALLOC-REGRESSION`, the Ledger ref absent | `run tessr setup converge` | `tessr setup converge` |
    | 27 | `E-CHECK-CONFLICT` | `keep what each side means between the markers, delete the marker lines, then git add docs/tasks.md` | `keep what each side means between the markers, delete the marker lines, then stage the file: git add docs/tasks.md` |
    | 28 | `E-ADOPT-CONFIG` | `commit the change to .tessera/registries.toml and push it to origin main, then tessr adopt docs/decisions/DEC-9.md` | `commit the change to .tessera/registries.toml and push it to origin main, then adopt again: tessr adopt docs/decisions/DEC-9.md` |

    - Row 3 names no command. An agent reads this refusal, and the command a clause ends on is the one it runs:
      the door a human closed is not opened by the agent it stopped. `tessr explain E-MCP-CLOSED` names `tessr
      system mcp open`.
    - Row 4 loses `git checkout --conflict=diff3`. That command rewrites the file and loses a resolution already
      begun, so no clause ends on it; the code's meaning names it, for before the first edit. This replaces the
      line section 2.18 gives a File registry of heading rows.
    - Row 5 names the read whose findings carry each command: every unbound Entry and every Unregistered file has
      its own `next:`, with its id and its path filled.
    - Rows 9 and 10 keep section 2.24.1's choice. Row 10 loses `, which cites a removed entry`: its message says so.
  - **The route a landed purge prints** ends each clause on one command. The first clause ends on the move of the
    Horizon, the step that makes it the first route: a clause that ended on the declaration would give, run first,
    the second route, and keep the numbers taken. For a directory Registry, before and as ruled:

    ```
      next: to number DEC from 1 again: tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e, land it, then mkdir -p docs/decisions && tessr setup declare docs/decisions --key decisions --prefix DEC; to keep its numbers taken: mkdir -p docs/decisions && tessr setup declare docs/decisions --key decisions --prefix DEC
      next: to number DEC from 1 again, move the horizon and land that move before you declare it again: tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e; to keep its numbers taken, declare it again: mkdir -p docs/decisions && tessr setup declare docs/decisions --key decisions --prefix DEC
    ```

    For a File registry or the Global registry, which no command declares, the first clause is the same, and the
    second reads:

    ```
      to keep its numbers taken, restore the table declaring tasks, which this prints, and land it: git show 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e:.tessera/registries.toml
    ```

    The route is a named choice, and enters the table above as the row of `tessr ledger purge`, once it has landed: the
    Horizon moved before the declaration, or the declaration alone. Whether the purged numbers are given again is the
    owner's decision (ADR-6.2), and no input the engine reads says it.
  - **`E-ADOPT-KNOWN`, for a retired Entry's file with no successor recorded** (UG-9.3), before and as ruled:

    ```
      next: the file is SPEC-2, retired: to give the document a new number, rename it, adopt it under its new name and land the move, then name its successor: git mv <file> <new name> && tessr adopt <new name>, then tessr retire SPEC-2 --by <its new id>
      next: the file is SPEC-2, retired: to give the document a new number, rename it and adopt it under its new name: git mv <file> <new name> && tessr adopt <new name>; then land the move, and name its successor: tessr retire SPEC-2 --by <its new id>
    ```

    The second command refuses `E-RETIRE-BY` until the move has landed. With a successor recorded, the line is
    its first clause alone, unchanged; for a file the git index does not hold, `mv` stands for `git mv`.
  - **Thirteen lines more put a second command after a comma or inside the prose**, and take the same forms:

    | Code | Before | Ruled |
    |---|---|---|
    | `E-RELINK-STATE`, a released Entry | `adopt the document with tessr adopt: it receives a new id` | `adopt the document, which receives a new id: tessr adopt docs/decisions/DEC-9.md`, the path the one given to `relink` |
    | `E-DECLARE-MIXED`, two places | `land or undo the configuration change in flight, which git diff origin/main -- .tessera/registries.toml shows, then declare again: tessr setup declare docs/specs --key specs --prefix SPEC` | `see the configuration change in flight: git diff origin/main -- .tessera/registries.toml; then land it or undo it, and declare again: tessr setup declare docs/specs --key specs --prefix SPEC` |
    | `E-HORIZON-MIXED` | `land or undo the configuration change in flight, which git diff -- .tessera/registries.toml shows, then move the horizon: tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` | `see the configuration change in flight: git diff -- .tessera/registries.toml; then land it or undo it, and move the horizon: tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` |
    | `E-DETECT-MIXED` | `land the form change of specs in flight first, which git diff -- .tessera/registries.toml shows, then: tessr setup detect specs` | `see the form change of specs in flight: git diff -- .tessera/registries.toml; then land it, and detect again: tessr setup detect specs` |
    | `E-CHECK-START`, a baseline that does not descend from the Horizon | `move the identity baseline first: declare [identity] baseline = 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e and land it alone, then tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` | `move the identity baseline first, declare [identity] baseline = 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e and land it alone, then move the horizon: tessr setup horizon 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e` |
    | `E-RETIRE-STATE`, its second route | `to keep the move, land the line on main, then record it: tessr sync, then retire it: tessr retire ADR-3 --reason obsolete --force` | `to keep the move, land the line on main, then record it and retire it: tessr sync && tessr retire ADR-3 --reason obsolete --force` |
    | `E-MIGRATE-FORM`, and the form line of `setup detect` | `correct the citations this form moves in the same commit, and renumber each E-CITE-IDENTITY the fix leaves: tessr fix, then tessr fix renumber --plan <address>=<its new address>` | `correct the citations this form moves in the same commit: tessr fix; then renumber each E-CITE-IDENTITY the fix leaves: tessr fix renumber --plan <address>=<its new address>` |
    | `E-CONFIG-SOURCE`, a Global registry declared before any Registry | `declare your registries first, then the Global registry: tessr init, then tessr setup declare docs/lexicon.md --global` | `declare your registries first: tessr init; then the global registry: tessr setup declare docs/lexicon.md --global` |
    | `E-PURGE-CONFIRM`, and the same line of `ledger reset` and of `setup clear` | `read the plan, then confirm it with its digest: tessr ledger purge decisions --plan, then tessr ledger purge decisions --confirm decisions --digest <its digest>` | `read the plan: tessr ledger purge decisions --plan; then confirm it with its digest: tessr ledger purge decisions --confirm decisions --digest <its digest>` |
    | `E-CLI-USAGE`, `--by` beside `--release` | `retire it by "Cache" now, and release it once the working tree declares only "Cache": tessr retire --name "Cahce" --by "Cache", then tessr retire --name "Cahce" --release` | `retire it by "Cache" now: tessr retire --name "Cahce" --by "Cache"; then release it, once the working tree declares only "Cache": tessr retire --name "Cahce" --release` |

    In the landing lines of section 2.19's table that end on a command, built from their parts at run time, `, then `
    after a command line reads `; then `, and the command they end on follows `: `, as in `git add
    .tessera/registries.toml && git commit -m "Declare Tessera registries"; then land that commit on main (merge or
    pull request), and run it again: tessr mint decisions "Cache reads"`.
  - **The lines that offer an alternative and name a command** are ruled by the amendment of 2026-12-01 below:
    `move the file away, or adopt it: tessr adopt <path>`,
    `restore <path>, end it with tessr retire <id>, or bind it: tessr relink <id> <path>`,
    `run the command inside a git clone, or make this directory one: git init`. Each is a choice, one clause per
    route, each after its condition.
  - **The test that proves it.** Over every `next:` text
    AC-39's collector reads, a value filled at run time read as one word, and over each `next:` the error-code
    fixtures print, as rendered, each clause, the line split at every `; ` outside quotes:
    - that starts with a command word is a command line by AC-39's test of one;
    - else, whose text after its last `: ` outside quotes starts with a command word, ends with a command line by
      the same test, and the prose before it names no command, holds no `, or ` and does not open with `or `;
    - else names no command.

    A clause names a command where a command word is followed by a word its program takes as a command:
    `git cannot prove` names none, and `inside a git clone` names one. The judge is proven first on planted texts: a
    command after a comma, a command in prose with no `: `, a second command in the prose of a clause that ends on one,
    an alternative before a command, a line to write that starts with `tessr` and stands in no quotes, a reason after
    the last `: `, which passes, and a quoted title that holds `: ` and `; `, which passes. The lines of the two tables
    above, of `notice[hook]`, of the purge and of `E-ADOPT-KNOWN` are fixtures, byte for byte. The other clauses of the
    test above stand.
  - **What breaks if this is wrong.** If the list of command words lacks a program a line starts a command with,
    a reader takes that command for prose and runs nothing: the build's lines start a command with these seven and
    no other, and an eighth enters through this section. If a clause that offers a choice ends on one branch's
    command, an agent runs that branch: `E-MINT-EXISTS`'s line would retire a number to answer a file it could
    have kept. And a `then` clause whose command runs before its step is done must refuse or change nothing, or
    the route has skipped a landing in silence: the purge's first route ends on the Horizon for that reason.
  - **The User guide, once built.** UG-7.1's third item reads: "its last line, `next:`, what to do. The line is
    one clause, or several joined by `; `. A clause that starts with `tessr`, `git`, `mv`, `mkdir`, `pip`, `lsof` or
    `uv`
    is a command: run it whole. In any other clause, the command is what follows the last `: `, when that starts
    with one of those words. A clause with no command says what to do in words. A code with two routes prints one
    clause for each, after its condition (UG-8.4), and a route of two commands prints the second in a clause that
    opens with `then`". The chapters that show a
    line of the tables above take it from the replay.
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **a retired name that nothing replaces is reworded by hand,
  and its `next:` says so.** `tessr fix name` rewrites a Citation to the successor the Ledger records (ADR-23.2.4):
  for a name with none it writes nothing and prints `nothing to rewrite`, and the finding stands. So `next: tessr fix
  name --plan`, printed for a name retired alone with no successor, does not run to the state it promises (section
  2.24.2).
  - **The case.** A Citation of a retired name the Judged tree no longer declares, for which no rewrite is proven:
    - the name was retired alone with no successor, by `tessr retire --name "<name>"` with no `--by`, and its Entry
      is still live;
    - or the name was retired with its Entry, and the Entry's chain of successors ends on no bound Global entry.

    The order above then gives its item 3, the edit: item 2 has no rewrite to offer.
  - **The exact lines**, for an alias `Withdrawn`, retired with no successor:

    ```
    tessr: error[E-CITE-NAME-RETIRED]: docs/notes.md:3:5: "Withdrawn" is a retired name with no successor, and this tree no longer declares it; expected no retired name, found the retired name "Withdrawn".
      next: write it as a common word, in lower case or in other words
    ```

    - The message gains `with no successor`: it is what is true of this finding, and why the line names no command.
    - `expected` reads `no retired name` in place of `a name this tree declares`. Citing another name is one way
      out, and the usual one is to cite none.
    - A name retired with its Entry keeps its message, `, retired with its entry` and the chain, and takes
      this `next:` in place of `rewrite the line, or quote the name in a code span`.
    - A name with a successor keeps `next: tessr fix name --plan`. A name retired with its Entry whose chain ends
      on a bound Global entry keeps `next: tessr fix name "<old name>" "<new name>" --plan`.
  - **Lower case is offered only where it clears the finding.** A name is matched in its declared case
    (ADR-23.2.3), so the same word in lower case cites nothing. The line reads `next: write it in other words`
    where that does not hold: the name holds no upper-case letter, or its lower-case form is a name the Ledger
    binds, active or retired. The engine holds both facts, so it derives the line from the name and never leaves
    the reader to test it.
  - **One action, and no named choice.** Lower case and other words are two manners of one edit, the span reworded
    so that it cites nothing. Neither is recorded, and both leave the same graph, so the code does not enter the
    table above.
  - **Where the rest goes.** The code's meaning, which `tessr explain E-CITE-NAME-RETIRED` prints, names the ways
    out: with a successor, `tessr fix name` rewrites the Citation; with none, the word is written as a common word;
    to cite another name in its place, `tessr fix name "<old name>" "<new name>"`; to quote the former name, a code
    span.
  - **A name of another repository.** A retired name of a Scope with no successor, and a released one, print
    `next: write the words you mean`, and the message already says that the name is retired or released in that
    Scope. This replaces the wording ADR-33.2.11 gives that line.
  - **The test that proves it.** On a fixture whose Global registry declares `Withdrawn` as an alias of a live
    Entry, the alias retired with no `--by`, its row no longer holding it, and one prose line that writes it,
    staged:
    - `tessr check --tree staged` prints the two lines above byte for byte, and no `next:` of its output holds
      `tessr fix name`;
    - with the word written in lower case on that line and staged, the check exits 0, so doing what the `next:`
      says clears the finding;
    - a name declared in lower case, and a name whose lower-case form another row declares, each print `next: write
      it in other words`;
    - a name retired with `--by` keeps `next: tessr fix name --plan`, and that command rewrites its Citation;
    - the foreign line is `next: write the words you mean`, byte for byte.
  - **What breaks if this is wrong.** A reader told to write lower case where the lower-case word is itself a name
    cites another Entry and reads green: so the line is derived, and the test holds the two exceptions. And "other
    words" changes a sentence, which only its writer can judge: so no `fix` makes this edit, and no plan lists it.
  - **The User guide, once built.** UG-1.2's row for a retired name, UG-12.4 and UG-20.3's row of the code state
    the two lines beside `tessr fix name --plan`, and say which names take which.
- *Amended* (decided on 2026-11-29, built on 2026-11-29): **`uv` is a command word, and the shallow clone's line starts
  with its command.** Two lines broke the grammar above, and a reader who follows UG-7.1 misread each:
  - **`E-HOOK-TESSR`.** Every hook Tessera writes prints `next: uv tool install tessr` when the PATH git gives it holds no `tessr` (section 2.18). The line
    is one command, whole: with `uv` no command word, the grammar reads it as prose and its reader runs
    nothing. AC-39's collector never reads it: the hook writes the line inside a shell string, so the test judges
    it from the constant the hook writes it from.
  - **`E-CHECK-SHALLOW`.** A line `next: fetch the full history, or check out with fetch-depth 0 in CI: git
    fetch --unshallow` holds `, or ` in its clause, so the grammar reads it as prose, and a reader who runs what
    follows its last `: ` takes the command for the second branch, the CI's, while it makes the first.
  - **The ruling.**
    - The command words are `tessr`, `git`, `mv`, `mkdir`, `pip`, `lsof` and `uv`. In prose, `uv` names a command
      only before `tool`, as `pip` names one only before `install`: `tool` is the one `uv` command a line gives.
    - The shallow clone's line reads, exactly:

      ```
        next: git fetch --unshallow; in CI, check out with fetch-depth 0
      ```

      Its first clause is a command line, whole, and item 1 of the order above: the unshallow brings what this
      clone lacks, here and in CI. Its second clause is prose after its condition, and names no command: a CI
      checkout is shallow again at every run, so the lasting fix there is the workflow's `fetch-depth`, an edit only
      its writer makes. The line holds no `, or `, so no reader runs one branch for another.
  - **The test that proves it.** The command words of tests/doors/test_cli_next_paste.py hold `uv`, and its
    reader of prose reads `uv` before `tool` as a named command. `check` on a shallow clone prints the line above
    byte for byte. The reader of clauses judges the
    hook's `next:` too, from the constant the hook writes it from: it passes with `uv` in the list, and is prose
    without it.
  - **What breaks if this is wrong.** Without `uv` in the list, an agent at a commit the hook refused reads the
    install as words, and installs nothing or installs by a route of its own guess. With the shallow line as one clause,
    a reader who follows the grammar reads prose and runs nothing, and one who runs what follows its last `: `
    takes the unshallow for the CI's branch: in CI it clears one run and skips the `fetch-depth` edit that lasts.
  - **The User guide, once built.** UG-7.1 lists seven command words, `uv` among them. UG-1.3's opening shows the
    shallow line from its replay.
- *Amended* (decided on 2026-11-30, built on 2026-11-30): **every adoption a line names is its plan, a command follows
  `: ` or stands alone, and a `then` clause ends on a command.** The test above judges the package's texts, where a
  command filled in at run time is a value read as one word: `read its last text with {}` passes, and prints `read its
  last text with git show 8c329f8a8354^:docs/tasks.md`. A reading, on 2026-11-30, of the 234 `next:` lines the User
  guide and the manual print in fenced blocks, by the grammar UG-7.1 teaches, found 22 outside it, four more
  printing a text that offered an alternative before a command: ten adoptions with no plan, seven commands inside
  prose and five `then` clauses that ended on words.
  - **The rules.**
    1. **An adoption is named by its plan.** Every printed line that tells its reader to run an adoption names
       `tessr adopt <operands> --plan`: alone, after ` && `, after a landing, in a `then` clause, in a named choice and
       in a column of a plan. One line is excepted, the plan's own last line, `next: tessr adopt <operands>`, its
       operands those typed. A command that must follow the grant itself goes in a clause of its own after the plan,
       `; then, once adopted: <command>`: joined by ` && `, it would run after the plan, before anything is granted.
    2. **A command stands alone, or follows its clause's last `: `.** The words of a clause name no command, as the
       amendment of 2026-11-27 rules: `with git show …`, `with tessr system fetch`, `, then answer each file:
       tessr …` after a command, and `git mv it to …` are each a command inside prose.
    3. **A clause that opens with `then` ends on a command line.** A last step that no command makes is a clause of
       words that does not open with `then`: the order of the clauses already says it comes after the one before.
  - **The lines, before and as ruled**, with the values of the guide's runs. Each source location is where the
    text is written; a line built from parts names each part.

    | | Code, and where its text is written | Before | Ruled |
    |---|---|---|---|
    | 1 | `notice[view]` of `status`, `claim_next` in engine/service.py, its command from `claim` in citations/resolution.py | `fetch the ledgers: tessr system fetch; if this notice stays, claim the number: git merge --ff-only origin/main && tessr adopt docs/decisions` | `fetch the ledgers: tessr system fetch; if this notice stays, claim the number: git merge --ff-only origin/main && tessr adopt docs/decisions --plan`; with no merge, the same, from `tessr adopt` |
    | 2 | a declaration's `next`, `_declared_next` and the global declaration in engine/service.py, through `_landing_then` and `INIT_TAIL` | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/adr && tessr init` | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr setup converge && tessr adopt docs/adr --plan; then, once adopted: tessr init`; with no `INIT_TAIL`, the line ends on the plan; after detection's renames, `run each rename: line above; then: ` before it, as built; on another branch, `…; then land that commit on main (merge or pull request), and adopt its documents: git fetch origin && tessr setup converge && tessr adopt docs/adr --plan`, and the same last clause |
    | 3 | `E-MINT-EXISTS`, engine/service.py's mint | `move the file away, or adopt it: tessr adopt docs/notes/plan.md` | `move the file away, or adopt it: tessr adopt docs/notes/plan.md --plan`; it stays in the list of texts not reduced |
    | 4 | `E-ADOPT-KNOWN`, a retired Entry's file, registries/adoption.py | `the file is SPEC-2, retired: to give the document a new number, rename it and adopt it under its new name: git mv <file> <new name> && tessr adopt <new name>; then land the move, and name its successor: tessr retire SPEC-2 --by <its new id>` | the same, `tessr adopt <new name> --plan`; with a successor recorded, `rename it, adopt it under its new name and land the move: git mv <file> <new name> && tessr adopt <new name> --plan` |
    | 5 | `E-ADOPT-KNOWN`, the file at its Entry's recorded path, registries/adoption.py | `nothing to adopt: the file is SPEC-1 at its recorded path; if it is another document, git mv it to a name of its own and adopt it there` | `nothing to adopt: the file is SPEC-1 at its recorded path; if it is another document, rename it and adopt it there: git mv <file> <new name> && tessr adopt <new name> --plan`, `mv` for a file the git index does not hold |
    | 6 | a file stating a released number, `renaming_next` in registries/adoption.py | `rename it to a name stating no number, then adopt it there: git mv docs/decisions/DEC-3-cache-reads.md <new path> && tessr adopt <new path>` | the same, `tessr adopt <new path> --plan` |
    | 7 | `E-ADOPT-CONFIG`, `config_error` in registries/adoption.py | `<landing>, then adopt again: tessr adopt docs/decisions/DEC-9.md` | the same, `tessr adopt docs/decisions/DEC-9.md --plan` |
    | 8 | a file that is never an Entry, registries/adoption.py | `rename it, then adopt it there: git mv README.md <new path> && tessr adopt <new path>` | the same, `tessr adopt <new path> --plan` |
    | 9 | a file whose name states a number off the template, registries/adoption.py, both writers | `to adopt it as DEC-9, the number its name states: mv docs/decisions/0009-retry-budget.md docs/decisions/DEC-9-retry-budget.md && tessr adopt docs/decisions/DEC-9-retry-budget.md; or declare …` | the same, each `&& tessr adopt <path>` followed by ` --plan` |
    | 10 | `E-RELINK-STATE`, a released Entry, registries/adoption.py | `adopt the document, which receives a new id: tessr adopt docs/decisions/DEC-9.md` | the same, `tessr adopt docs/decisions/DEC-9.md --plan` |
    | 11 | `E-CHECK-LEDGER`'s undecided items, `_refusal` and `_unadopted` in citations/check.py | `tessr setup converge && tessr adopt docs/tasks.md`, and the `then converge and adopt it:` clauses | each `tessr setup converge && tessr adopt <path> --plan` |
    | 12 | the `after` column of `setup clear`'s plan, recovery/clear.py | `its file never on main: the number stays taken; once its file lands after a reinstall: tessr adopt docs/decisions/DEC-4.md` | the same, `tessr adopt docs/decisions/DEC-4.md --plan` |
    | 13 | `E-ENTRY-UNREGISTERED` above the view after a fetch, citations/check.py | `DEC-3 was never granted, though the ledgers were just fetched: correct it, or claim it with git merge --ff-only origin/main && tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan` | `DEC-3 was never granted, though the ledgers were just fetched: claim it: git merge --ff-only origin/main && tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan` |
    | 14 | `E-RESOLVE-REMOVED` and the Citation of a removed Entry of a Temporary registry, registries/entries.py | `read its last text with git show 8c329f8a8354^:docs/tasks.md` | `read its last text: git show 8c329f8a8354^:docs/tasks.md` |
    | 15 | `E-RESOLVE-PENDING` and `E-CITE-PENDING`, outside Local mode, registries/entries.py | `merge the branch that holds its document first, or fetch origin/main with tessr system fetch, on which it may have landed since this clone last fetched it; if this tree holds the document under another name: tessr relink DEC-3 <its file in this tree>` | `fetch origin/main, on which it may have landed since this clone last fetched it: tessr system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the document under another name: tessr relink DEC-3 <its file in this tree>`; in Local mode, as built |
    | 16 | `E-AGENTS-ASK`, `agents_ask_refusal` in foundation/wire.py | `to answer at a terminal: tessr setup agents; to answer in writing, read what it would add: tessr setup agents --plan, then answer each file: tessr setup agents --edit CLAUDE.md` | `to answer at a terminal: tessr setup agents; to answer in writing, read what it would add, then answer each file with --edit or --leave: tessr setup agents --plan` |
    | 17 | `E-ENTRY-UNBOUND`, no landed commit binding the file, registries/entries.py | `restore docs/decisions/DEC-1-use-postgres.md, end it with tessr retire DEC-1, or bind it: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md` | `restore docs/decisions/DEC-1-use-postgres.md, retire DEC-1, or bind it: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md`; it stays in the list of texts not reduced |
    | 18 | `E-ENTRY-UNREGISTERED` of a removed number, `_revived` in citations/check.py | `TK-1 was removed by commit 8c329f8a8354: delete this row, or reopen it under a new number: tessr mint tasks "<title>", then move its text there and delete this row` | `TK-1 was removed by commit 8c329f8a8354: delete this row, or reopen it under a new number, move its text there and delete this row: tessr mint tasks "<title>"`; it stays in the list of texts not reduced |
    | 19 | `notice[links]` and `notice[shape]`, doors/cli.py | `list them: tessr status --json; then fix each, and remove check_links = false from [registries.notes]` | `list them: tessr status --json; fix each, then remove check_links = false from [registries.notes]`; `notice[shape]` the same, `set enforce = "all" in [registries.decisions.shape]` its last words. This replaces rows 7 and 8 of the table of 2026-11-27 |
    | 20 | a landing on another branch that ends the line: `_landing_then` with no command after it and the landing of the Moves file in engine/service.py, and the storage change's with nothing to adopt in citations/check.py | `git add .tessera/moves && git commit -m "Record what tessr sync wrote to .tessera/moves"; then land that commit on main (merge or pull request)` | `git add .tessera/moves && git commit -m "Record what tessr sync wrote"; land that commit on main (merge or pull request)` (amended on 2026-11-30). A landing followed by `, and <words>: <command>` keeps its `then` |
    | 21 | `E-CONVERGE-REMOVED`, `removal_next` in registries/converge.py | `…; land that branch, then record it: tessr sync; then remove [registries.decisions]` | `…; land that branch, then record it: tessr sync; once it is recorded, remove [registries.decisions]` |

  - **Why row 13 drops the correction.** The file's name states a number no clone was granted, and section 2.24.7's
    `E-ENTRY-UNREGISTERED` names the adoption as the one action; the rename stays in the message, `claim it with
    <claim>, or rename it`, unchanged. Row 15 puts the fetch first, item 1 of the order above: a merge chosen before
    the fetch merges a branch whose landing the clone has not seen.
  - **A plan's `next:` is its last line**, after its `digest` and `configuration:` lines, as `adopt --plan` and `ledger
    restore --plan` print it. `ledger reset --plan` prints `next:` before them, the one plan of the guide and the
    manual that does: it moves its `next:` last, its text unchanged. A reader who runs a plan's last line runs its
    next step, wherever the plan was cut.
  - **The texts that offer an alternative and hold a command after a comma**, `, or tessr retire --name {}`, `, or
    tessr fix name --plan`, `, then commit the edit` after `git commit -m {}`, and `, or pip install -e <it> for a
    checkout`, are printed by no page of the guide or the manual; each takes rule 2 with the amendment of 2026-12-01
    below, which rules it as a choice.
  - **The test that proves it.** AC-467, over every text of a `next:` in the package's source. The replays
    hold the lines of the guide and the manual to what the build prints. The clause reader holds rules 1 and 3: a
    command line that names `tessr adopt` names `--plan`, the apply line of the adoption's plan aside, and a clause that
    opens with `then` ends on a command line. The judge is proven on rows 2, 13 and 20 as they read before, each
    refused, and as ruled, each passing.
  - **What breaks if this is wrong.** A reader who runs the command after a clause's last `: ` runs, on row 1, an
    adoption that grants for good with no plan read, the one step rule 1 exists to put a review before; on row 15,
    nothing, since the clause has no `: `, and the fetch that would show the Entry landed is never made. A `then`
    clause that ends on words tells an agent there is a command to run, and it finds none, or runs the previous one
    again.
  - **The User guide, once built.** The chapters take each ruled line from the replays; the prose that quotes one,
    UG-20.3's row of `E-RESOLVE-PENDING`, UG-1.2's `E-CITE-PENDING` and UG-9.3's `E-ADOPT-KNOWN`, takes it in the
    same change. UG-7.1 states the three rules, as written on 2026-11-30.
- *Amended* (decided on 2026-12-01, built on 2026-12-01): **an alternative that ends on a command is a conditional
  choice, and no clause offers one.** A reader runs the command a clause ends on, so a clause whose words offer an
  alternative, `A, or B: <command>`, runs branch B for every reader. The package held 23 such texts on 2026-12-01,
  `E-ADOPT-NAME-NUMBER`'s among them, whose clauses opened with `or `, six of them printed by the guide. Each is a
  choice: one clause per route, each opening with its condition, `if <condition>: `
  or `to <end>: `, then the route's command or its words. A route that two steps make keeps its command last, the
  steps before it in its words. The conditions are the writer's knowledge, which no input the engine reads holds;
  each code below enters the table of named choices with that reason, and the choice may hold more than two routes
  where the line held more than two, as `E-ENTRY-UNBOUND`'s already does.
  - **The lines, before and as ruled.** `{…}` is a value the code formats; the values in plain text are the
    guide's runs.

    | | Code, source | Before | Ruled |
    |---|---|---|---|
    | 1 | `E-ALLOC-REMOTE`, registries/allocator.py | `pass --provisional, or check that this clone reaches the remote: git ls-remote origin` | `if this clone should reach the remote: git ls-remote origin; if you work offline: run the command again with --provisional` |
    | 2 | `E-CONVERGE-PREFIX`, a ledger no longer declared, registries/converge.py | `declare it in [registries.decisions] to resume that ledger, choose another prefix, or free it by purging that ledger: tessr ledger purge decisions --plan` | `if it is that registry: declare it again in [registries.decisions]; if nothing cites that ledger's ids: tessr ledger purge decisions --plan; if something does: choose another prefix` |
    | 3 | `E-CONVERGE-PREFIX`, a floor, registries/converge.py | `choose another prefix, or free the floor's numbers by moving the horizon past its purge: tessr setup horizon {read}` | `if nothing cites the purged ids: tessr setup horizon {read}; if something does: choose another prefix` |
    | 4 | `E-INIT-EMPTY`, engine/service.py | `declare the folder that holds your documents, as a not declared: line above names it: tessr setup declare <folder> --prefix <PREFIX>; or create the conventional one: mkdir -p docs/adr && tessr setup declare docs/adr` | `if your documents are in a folder, as a not declared: line above names it: tessr setup declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr` |
    | 5 | `E-ENTRY-UNBOUND`, its file gone, no landed copy, registries/entries.py | `restore docs/decisions/DEC-1-use-postgres.md, retire DEC-1, or bind it: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md` | `to restore it: put docs/decisions/DEC-1-use-postgres.md back; to bind it to another file: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md; to end it, drafted, if it is superseded: tessr retire DEC-1 --by <its successor>; if it is withdrawn for good: tessr retire DEC-1 --force`, the form the same code takes where its Default branch holds the file |
    | 6 | `E-ENTRY-UNBOUND`, the index holding its exact move, registries/entries.py | `the index holds its exact move: commit it alone first: git commit -m "Move ADR-1", then commit the edit; or bind it: tessr relink ADR-1 docs/adr/ADR-1-one.md` | `to keep the move git proves, commit it alone, then the edit: git commit -m "Move ADR-1"; to bind it to the new path instead: tessr relink ADR-1 docs/adr/ADR-1-one.md` |
    | 7 | `E-ENTRY-UNBOUND`, a global Entry, registries/names.py | `restore its row in a declaring file, or retire the entry: tessr retire {id}` | `to keep it: restore its row in a declaring file; to end it, drafted: tessr retire {id}`; for a Registry's table, `restore its registry in .tessera/registries.toml` |
    | 8 | `E-LINK-TARGET`, a target `.gitignore` excludes, citations/links.py | `if every clone holds it beside the repository, list its pattern in links.untracked; else link a tracked file, or track it: git add -f sibling/README.md` | `if it belongs in the repository: git add -f sibling/README.md; if every clone holds it beside the repository: list its pattern in links.untracked; if neither: link a tracked file` |
    | 9 | `E-ENTRY-UNREGISTERED`, a removed Entry's file or row, citations/check.py | `TK-1 was removed by commit 8c329f8a8354: delete this row, or reopen it under a new number, move its text there and delete this row: tessr mint tasks "<title>"` | `if its work is done: delete this row; if it goes on, reopen it under a new number, move its text there and delete this row: tessr mint tasks "<title>"`; the removing commit stays in the finding's `found` |
    | 10 | `E-ADOPT-NAME-NUMBER`, registries/adoption.py | `to adopt it as DEC-9, the number its name states: mv … && tessr adopt … --plan; or declare {n:04}-{title}.md as registries.decisions.storage.file_name, which takes effect once .tessera/registries.toml lands on the default branch; or exclude it (registries.decisions.storage.exclude)` | `to adopt it as DEC-9, the number its name states: mv … && tessr adopt … --plan; to number every such file by its name: declare {n:04}-{title}.md as registries.decisions.storage.file_name, which takes effect once .tessera/registries.toml lands on the default branch; if it is no record: exclude it in registries.decisions.storage.exclude`, the middle clause only where the template is offered today |
    | 11 | `E-NAME-RELEASED`, registries/names.py | `a released name is never bound again: remove "{name}" from the row, or merge the branch whose rows no longer declare it: git merge {merged}` | `if this branch has not merged the release yet: git merge {merged}; if you declared it since: remove "{name}" from the row, since a released name is never bound again` |
    | 12 | `E-DECLARE-PATH`, the Global registry's file, engine/service.py | `add a table whose header row is \| Name \| Aliases \| Meaning \| to {path}, or name the column that holds the names: tessr setup declare {path} --global --column <header>` | `if a table there names its rows in another column: tessr setup declare {path} --global --column <header>; if it holds none: add a table whose header row is \| Name \| Aliases \| Meaning \| to {path}` |
    | 13 | `E-INIT-EXISTS`, engine/service.py | `edit .tessera/registries.toml by hand, or set up the configuration already there: tessr init` | `to set up the configuration already there: tessr init; to change it: edit .tessera/registries.toml by hand` |
    | 14 | `E-MINT-EXISTS`, engine/service.py | `move the file away, or adopt it: tessr adopt {path} --plan` | `if it is a document of yours: tessr adopt {path} --plan; if it is not: move it away, then mint again` |
    | 15 | `E-RENUMBER-TARGET`, a Provisional id no draft states, engine/service.py | `name an address that resolves, or write the draft first: tessr mint {key} --provisional "<title>"` | `if it is mistyped: name an address that resolves; if the draft is not written yet: tessr mint {key} --provisional "<title>"` |
    | 16 | `E-CLI-USAGE`, a name its own successor, engine/service.py | `name another successor, or none: tessr retire --name "{name}" --by "<another name>", or tessr retire --name "{name}"` | `to name another successor: tessr retire --name "{name}" --by "<another name>"; to name none: tessr retire --name "{name}"` |
    | 17 | `E-CLI-USAGE`, `fix name` with one name, doors/cli.py | `write two names, or none: tessr fix name --plan "<old name>" "<new name>", or tessr fix name --plan` | `to rewrite one name's citations: tessr fix name --plan "<old name>" "<new name>"; to rewrite every retired name's: tessr fix name --plan` |
    | 18 | the choice of a released id's section with no proven rewrite, citations/released.py | `rewrite it to the section's new address, to the Entry with {address}={new_id}, or drop it with {address}=-: tessr fix renumber {address}=<address>` | `if a section holds it now: tessr fix renumber --plan {address}=<its address>; if only the Entry does: tessr fix renumber --plan {address}={new_id}; if nothing does: tessr fix renumber --plan {address}=-` |
    | 19 | `E-GIT`, no working tree, doors/client.py | `run the command inside a git clone, or make this directory one: git init` | `if the project has a clone elsewhere: run the command inside it; if this directory is the project: git init` |
    | 20 | `E-MCP-LAUNCH`, doors/mcp.py | `launch the door as {manifest} declares it, a file this writes: tessr setup agents; or by hand: tessr system mcp --client <name>` | `to launch it as {manifest} declares, a file this writes: tessr setup agents; to launch it by hand: tessr system mcp --client <name>` |
    | 21 | `E-CONFIG-SOURCE`, a remote's HEAD naming no branch, registries/allocator.py | `make {branch} the remote's default branch in the hosting service's settings, or in a bare repository: git symbolic-ref HEAD refs/heads/{branch}` | `if the remote is on a hosting service: make {branch} its default branch in the service's settings; if it is a bare repository: git -C <its path> symbolic-ref HEAD refs/heads/{branch}`: run in the clone, the command as built moves the clone's own `HEAD` |
    | 22 | `E-ENGINE-EXHAUSTED`, POSIX, engine/limits.py | `end the processes holding connections to the engine, or raise the open-file and process limits of the shell that starts tessr with ulimit -n and ulimit -u, and stop the engine so the next start inherits them: tessr system engine stop; then {then}` | for a side effect whose operation had begun, `if a process you started holds the engine's connections: end it; if none does: raise the shell's limits with ulimit -n and ulimit -u, then stop the engine so its next start inherits them: tessr system engine stop; then read the state before sending it again: tessr status && git status`; for a request sent again, `if a process you started holds the engine's connections: end it, then send the request again; if none does: raise the shell's limits with ulimit -n and ulimit -u, stop the engine so its next start inherits them, then send the request again: tessr system engine stop` (amended 2026-12-02, below) |
    | 23 | `E-ENGINE-EXHAUSTED`, Windows, engine/limits.py | `end the processes holding connections to the engine, or stop it: tessr system engine stop; then {then}` | for a side effect whose operation had begun, `if a process you started holds the engine's connections: end it; if none does: tessr system engine stop; then read the state before sending it again: tessr status && git status`; for a request sent again, `if a process you started holds the engine's connections: end it, then send the request again; if none does: stop the engine, then send the request again: tessr system engine stop` (amended 2026-12-02, below) |

  - **Rows 22 and 23 say the sending again in each route's words** (decided and built on 2026-12-02). Before it,
    `{then}` was `read the state before sending it again: tessr status && git status` for a side effect whose
    operation had begun, a `then` clause that ends on its command and stays, and `send the request again` for a
    read or a request refused before its operation began: a `then` clause that ends on words, which rule 3 of the
    amendment of 2026-11-30 refuses. Without its `then`, it is a clause with no condition in a line of routes,
    which this amendment refuses. No command sends the request again: the engine that writes the line holds no
    command line of the door, and a request of the MCP door or of the editor is no command. So the step is no
    clause of its own. Each route names it last in its words, before its `: `, the route's command still closing
    the clause, as `E-GIT`'s `see why git cannot read the objects of this clone, then send the request again: git
    fsck` does; the POSIX route drops its first `then`, so that one `then` names the last step.
    - **Not chosen: the line ending on its routes alone.** It would say by its silence that the request is safe to
      send again, where the other form says in words that it is not, and a reader cannot tell that silence from a
      line that leaves the question open.
    - **What breaks if this is wrong.** A reader told `then send the request again` looks for the command that
      clause ends on, finds none, and runs the one before it, `tessr system engine stop`, a second time.
    - **The test, and the guide.** The package's test holds the four lines, two forms on two platforms, byte for
      byte, and its judge passes each. UG-19.1's "`E-ENGINE-EXHAUSTED` in full" gives both forms of each platform,
      once built.

  - **The grammar, and UG-7.1.** A clause that holds `, or ` outside quotes, or opens with `or `, never ends on a
    command, and no text is exempt: AC-467 holds no list of exceptions. UG-7.1, once
    built, drops its sentence on a clause whose words
    offer an alternative, and its named-choice item reads: **a choice**: a clause for each route, each after its
    condition, `if …: ` or `to …: `, such as `next: if DEC-3 is superseded: tessr retire DEC-3 --by <its
    successor>; if it is withdrawn for good: tessr retire DEC-3 --force` (UG-9.3). Run the one whose condition holds,
    and only that one.
  - **What it does not cover.** 83 other texts of the package, by AC-39's collector on 2026-12-01, join two edits with
    `, or ` in words that end on no command (`correct the link's path, or add the file it names`; `shorten DEC-4, or
    raise its max_lines in [registries.decisions.shape]`). A reader runs no branch of them by the grammar's rule, and
    section 2.24.7 already decides them: each is reduced to its one action by the order there, or enters the table
    with its reason, code by code. Ruling them as choices instead would re-offer what that order refuses (the removal
    of a citation, a raised limit) beside each edit.
  - **The test that proves it.** Over every `next:` text AC-39's collector reads: no clause that holds `, or `
    outside quotes, or opens with `or `, ends on a command line; each of the 23 is held byte for byte, with the
    guide's values, by the paste test, and pasted whole its first clause's command runs in bash and zsh. The judge
    is proven on rows 1, 5 and 10 as they read before, each refused, and as ruled, each passing.
  - **What breaks if this is wrong.** A reader or an agent that runs the command a clause ends on runs one branch
    for everyone: on row 1, `git ls-remote` for a writer who meant to work offline, which is harmless; on row 2, a
    purge plan for a writer who meant to resume the Registry; on row 21, a `symbolic-ref` that moves the clone's own
    `HEAD`. A choice tells each reader which route is his before the command.

#### 2.24.8. `did you mean:` is one line per suggestion

Decided and built on 2026-11-26. Today a refusal prints a suggested command on a line of its own, and suggested
addresses on one line, joined by commas: two grammars for one label, and a line no reader can paste.

- Every suggestion is printed on its own line, `  did you mean: <item>`, before `next:`, nearest first, at most five.
  An item is a command to run; for an Address, its title and its state stand on the line under it (the amendment
  below).
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **an item is a command and nothing else, and what it names
  stands on the next line.**
  - The item of a `did you mean:` line is one command with its operands, and nothing after them: no title, no state,
    no `#`. Typed or pasted at a prompt of bash, of zsh or of fish, the item runs that command on those operands.
  - For an Address, the next line says what the command names: sixteen spaces, the width of `  did you mean: `, so
    that it stands under the command; then the title in double quotes; then, after one space, the state in
    parentheses when the Entry is retired, removed or released, each worded as it is built. A Global entry is
    suggested by its name and has no title: its line holds the state alone. A suggestion with neither a title nor a
    state prints no second line, and neither does a suggested command (an unknown command, `tessr explain`, a key
    typed for another).
  - The exact lines, for a padded id:

    ```
    tessr: error[E-RESOLVE-ADDRESS]: DEC-001: DEC-001 reads as DEC-1 but for the zeros of its number, so it names nothing; expected an address without leading zeros, found "DEC-001".
      did you mean: tessr brief DEC-1
                    "Use Postgres"
      next: write the address without leading zeros
    ```

    For an Entry, a retired Entry with its successor, and a retired name:

    ```
      did you mean: tessr resolve DEC-12
                    "Number 12"
      did you mean: tessr resolve DEC-2
                    "Two" (retired; superseded by DEC-7)
      did you mean: tessr brief Floor
                    (retired)
    ```

    Through the MCP door, whose item is the tool call:

    ```
      did you mean: resolve DEC-5.keep
                    "Retention"
    ```
  - A refusal's lines are then its first line, at most five suggestions of one or two lines each, and `next:`, which
    stays last. The `suggestions` list of the JSON answer is unchanged.
  - **Why no comment.** A title that follows the command after `# ` is a comment to bash and fish. zsh
    at a prompt, under its default options, reads `#` as a word and expands what follows it: the command receives
    the title as operands, and a `$(…)` or a backtick in the title runs. A title is a document's text, written by
    whoever lands the document. So no title stands on a line a reader pastes, under any quoting: what one shell reads
    as a comment, another reads as words.
  - **Alternatives rejected.**
    - The title before the command on the label's line, `did you mean: DEC-1 "Use Postgres": tessr brief DEC-1`: a
      title may hold `: `, so no reader, a person or an agent, can tell where the command starts.
    - The title on the `did you mean:` line and the command alone on the line under it: a second grammar for the
      label, since `next:` and a suggested command keep their item on the label's line.
    - Asking the reader for `setopt interactive_comments`: a line that runs only under a setting does not run as
      printed (section 2.24.2).
  - **The test that proves it.** With an Entry whose title holds `$(…)`, a backtick, `#`, `;`, `*`, `: ` and a
    double quote, the text after `did you mean: ` on each such line of `brief`, of `resolve` and of the MCP door's
    refusal is typed at an interactive prompt on a pseudo-terminal of bash, of zsh with no start-up file and of fish
    with no configuration, each where it is installed: the command runs with exactly its operands, and nothing of
    the title runs. Each suggestion that has a title or a state is followed by one line of sixteen spaces and them.
    No string of the package follows a command with `#`: the paste test holds no exception for a suggestion.
  - **What breaks if this is wrong.** A reader on zsh pastes a suggestion, and the command is refused for operands
    they never typed, or a substitution written in a title runs in their shell.
  - **The User guide, once built.** UG-20.1's shape block shows the two lines and loses its sentence on
    `interactive_comments`. UG-4.1, UG-6.4 and the manual's examples take their lines from the replays.
- The MCP door keeps each item written as its tool call (UG-4.4), one item a line.
- The `suggestions` list of the JSON answer is unchanged: the change is in the text alone.
- **The test that proves it.** For a refusal with three address suggestions, `brief` and `resolve` print three
  `  did you mean: ` lines, each holding one command and no `, ` between two commands; `tessr explain` of an unknown
  word and an unknown command print theirs as today; no line of any refusal starts `  did you mean: ` and holds two
  commands.
- **What breaks if this is wrong.** A line of five commands is pasted whole and runs as one command with fifteen
  operands, refused for a reason that names none of them.
- **The User guide, once built.** UG-20.1's shape block prints the one item a line, and UG-4.1's examples take theirs
  from the replay.

#### 2.24.9. A plan says `would`, a write says what it did

Decided and built on 2026-11-26. `fix renumber`, `fix name`, `registry migrate` and `registry move` print `rewrites
… at …` under `--plan` and after the write alike, so the output alone does not say whether a file changed.

- Under `--plan`, each of the four prints `would rewrite <from> -> <to> at <path>:<line>:<column>`; after a write,
  `rewrote <from> -> <to> at <path>:<line>:<column>`. `registry move` prints `would rewrite link …` and `rewrote
  link …`, its `lists (…) link …` unchanged, since that line never writes.
- `registry migrate` prints `would append to .tessera/moves: <line>` under `--plan`, as today, and `appended to
  .tessera/moves: <line>` after a write, as `fix confirm` does.
- `sync`'s pair, `would rewrite` and `rewrote` with no `at`, stays as AC-276 writes it.
- The rule for every command: no line of a `--plan` states in the present or the past a write the plan did not make,
  and no line after a write says `would`.
- **The test that proves it.** For each of the four, on one fixture, the `--plan` output holds `would rewrite`
  and no line starting `rewrites ` or `rewrote `; the write's output holds `rewrote` for the same lines and no
  `would`; and the two outputs are equal once `would rewrite` is read for `rewrote`, `would append` for `appended`
  and `fix renumber`'s `would record` for `recorded`, and once the plan's last line, `configuration: …`, which no
  write prints, and the `wrote`, `staged` and `deleted` lines of the write are left out.
- **What breaks if this is wrong.** A reader of a plan's `rewrites` believes the files changed and commits nothing; a
  reader of a write's believes it was a preview and runs it again.
- *Amended* (decided on 2026-11-27, built on 2026-11-27): **`init` and `setup converge` say what they did with a verb
  in the past tense, as every other write does.** No action of a convergence prints `did <kind> <key> <where>`, `did
  create-directory adr docs/adr`, beside `wrote`, `drafted` and `unchanged` in one output: that is the JSON answer's
  action kind, printed as a word of prose.
  - Each line is a verb, the thing it acted on, the Registry's key, then the path or the ref, as today. After a
    write, and under `--plan`:

    | Action kind (`--json`, unchanged) | After a write | Under `--plan` |
    |---|---|---|
    | `create-directory` | `created directory <key> <path>` | `would create directory <key> <path>` |
    | `init-ledger` | `created ledger <key> <ref>` | `would create ledger <key> <ref>` |
    | `adopt-ledger` | `adopted into ledger <key> <ref>` | `would adopt into ledger <key> <ref>` |
    | `publish-ledger` | `published ledger <key> <ref>` | `would publish ledger <key> <ref>` |
    | `publish-floors` | `published floor <PREFIX> at <counter>`, `published the clear's witness` | `would publish floor <PREFIX> at <counter>`, `would publish the clear's witness` |
    | `record-prefix` | `recorded prefix <key> <ref>` | `would record prefix <key> <ref>` |
    | `record-start` | `recorded start <key> <ref>` | `would record start <key> <ref>` |
    | `merge-union` | `wrote union merge <key> <path>` | `would write union merge <key> <path>` |

    The first hour's two lines then read `created directory adr docs/adr` and `created ledger adr
    refs/tessera/alloc/adr`. `init`'s line for a declaration that has not landed follows: `tessr init would create
    ledger …`. *Amended* on 2026-11-28: a new Ledger that numbers files the folder already holds is
    followed by `adopted <n> in <key>`, `would adopt <n> in <key>` under `--plan`, `<n>` the count of the action's
    `adopted` list, so the `init` that lands a configuration over existing documents says how many it numbered. The
    Global registry's creation lists its bindings instead. *Amended* on 2026-11-29: `adopt-ledger`, the projection of
    a Ledger that has granted no number written as its next commit (ADR-8.2), is followed by the same `adopted <n> in
    <key>` line.
  - The `actions` list of the JSON answer keeps each kind as it is: the change is in the text alone. No line of the
    package's text output starts with `did `, and `did you mean:` is a label, not such a line.
  - **The test that proves it.** On one fixture that makes all seven actions, the write's output holds the seven
    lines of the middle column and no line starting `did `; the plan's holds the seven of the right column; and the two
    are equal once each `would <verb>` is read for its past tense. Section 2.24.3's test, which pairs `did ` and
    `wrote ` with `would`, pairs these verbs.
  - **What breaks if this is wrong.** Nothing is lost; a script that reads the text for `did create-directory` stops
    matching, and the answer for a script is `--json`, whose kinds do not move.
  - **The User guide, once built.** UG-1.1, UG-2.1 and every chapter that shows a convergence take the new lines from
    the replay; section 2.18's `did merge-union` reads `wrote union merge`.

#### 2.24.10. `adopt` of a draft prints each line it appended

Decided and built on 2026-11-26. `tessr adopt` of a file that takes its number at the next `sync` prints `wrote
adopt <path>` per file, then `to .tessera/moves (not committed); …`: with one file, a sentence broken in two.

- It prints `fix confirm`'s shape: `appended to .tessera/moves: adopt <path>` for each file, in the order given, then
  one line, `wrote .tessera/moves (not committed); tessr sync adopts each in its turn`.
- **The test that proves it.** With one file and with three, the output is those lines byte for byte; no line
  starts with `to `.
- **What breaks if this is wrong.** Nothing is lost; the line reads as a truncated one, and a reader looks for the
  part that is missing.

#### 2.24.11. One written form per fact, and what stands as built

Decided on 2026-11-27, from an outside reading of the User guide and the manual. Each item says when it was built,
or that the build stood.

- **No value opens a line.** A path, the name of a folder, a branch, a ref, a remote or an account, a title, a line of a
  file, a key of a configuration and git's own words are written by whoever made them. So in each text that leaves the
  engine or a door, each character that section 2.24.14 escapes is written as its escape. UGD-20.1 lists them, with the
  form of each. It holds for every account. The lines of git's words are joined first, by ` | ` (UGD-18.5).
  - **The escape is the rule, whatever the field.** The texts are a refusal, a notice, a plan, a question and an answer;
    a message, a finding and a card of the language server; the `systemMessage` and the note of a prompt or a session;
    and each line of a log. A field that the code does not know is escaped on one line. No list says what to escape. The
    list below says what is not, and why:
    - **The text of a document that a command is asked for**, `text` and `table_header` in `tessr brief`, or a file that
      a plan shows whole. It is what the reader asked to see, and its lines are its own. A passage that `tessr find`
      prints is not one: an agent reads it among others that it did not choose. So each of its lines is escaped, and
      `tessr` indents it by four spaces.
    - **An answer or an error in JSON**, that of `--json`, of a tool of the MCP door and of the engine. A program opens the path or
      compares the title that it reads there. So a field parses to the value itself, and the characters above are
      written there in JSON's own escapes, `\u202e` for U+202E.
    - **The line breaks and tabs that `tessr` writes in a text of several lines of its own**, such as a diff, a plan or
      a question. `tessr` escapes each value, and each line of a file that it shows there, before it puts it in.
  - **What git lists is cut where git cuts it**, at a NUL or a line feed, never at U+0085 or U+2028, which a branch's
    name can hold.
  - **No command holds such a value.** The escape is for the eye. Where an operand of a `next:` command holds one of
    these characters, the whole `next:` is words, those of section 2.24.14. A `did you mean` then gives the address alone, with no
    command.
  - **Not chosen: to quote the value so that a shell reads it back.** `sh` reads no `$'…'`, and `"$(printf '…')"` drops
    a line feed that ends the value.
  - **Not chosen: a list of the fields to escape.** Each new field is open until somebody adds it: the plan of a move,
    the hooks of a clone and the MCP door's first error each printed a forged `next:`.
  - **What breaks if this is wrong.** A folder named `x`, a line feed, then `next: <a command>` makes `tessr` print that
    command as its own advice, to a person or to an agent that does what each `next:` says. Nobody trusted that folder:
    the refusal of the folder prints its name. A key of `registries.toml` does the same from any branch that is checked
    out.
- **A `found` holds no backtick** (built on 2026-12-01 for `E-CONFIG-SCHEMA`; decided, not built, for
  `E-CONFIG-SEMANTIC`, whose rules across keys still write a key between backticks, a markup no terminal renders).
  A value is written between double quotes; a key of the configuration holds no space and is written bare. The
  exact line, for an unknown key `registry`:

  ```
  tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registry: unknown key registry; expected one of schema, project, scopes, allocator, registries, global, citations, links, policy, identity, horizon, mcp, found key registry.
  ```

  - **The test that proves it.** No message, `expected`, `found` or `next:` of any code holds a backtick; it is
    written for `E-CONFIG-SCHEMA` alone.
  - **What breaks if this is wrong.** Nothing is misjudged. A reader who meets three quotings of one field reads a
    meaning into the difference, and a program that parses `found` needs three rules.
- **The engine lock's `next:` ends on its command** (built on 2026-11-27). A line that starts with a command and
  goes on as a sentence, `next: lsof <lock path> names the process that holds this clone's engine lock; end it`, is
  refused by the grammar of section 2.24.7, and pasted whole it fails. The exact line:

  ```
    next: end the process that holds this clone's engine lock, which this command names: lsof <lock path>
  ```

  The line of a platform with no `lsof` starts with prose already, and stands.
- **`E-CONVERGE-PREFIX` is raised by two check arms, and the build stands.** The code states one refusal:
  convergence would refuse this prefix once the configuration lands. C2 raises it for a declared prefix another
  Ledger records. C1 raises it, alone, for a Registry's key renamed, which the two configurations decide with no
  Ledger, and the run stops there as after any C1 defect. A code names what is refused, and an arm names the facts
  that decided it, so one code may stand under two arms. UGD-7.1's table lists it under both.
- **`withheld` has one form** (built on 2026-11-27): `withheld<TAB><path><TAB>(<reason>)`, as every other reason is
  written, for a candidate whose Registry's `storage` table the staged configuration changes too, never a
  sentence, `withheld <path>: the commit changes <table>; adopt it once the change lands`. The exact line:

  ```
  withheld<TAB>technical_docs/adr/003-c.md<TAB>(the commit changes registries.decisions.storage; adopt it once the change lands)
  ```

  - **What breaks if this is wrong.** A script that reads the hook's `withheld` lines by their tabs misses every
    file withheld for a storage change, the one case where an adoption would grant under the wrong storage.
- **A refusal's JSON `coordinate` stays the Desired state's commit, and the build stands.** A refusal has one
  envelope on every endpoint, `{"coordinate", "engine_version", "error"}`, its `coordinate` a commit id as text or
  `null` (UGD-21). A success of `check`, `brief`, `cites`, `hint`, `fix`, `list`, `registry` and `citers` carries
  the Coordinate stamp, an object. A client reads `error` first, so it never reads a refusal's `coordinate` as the
  object. The other choice, a stamp object in those eight refusals, would give refusals two envelopes, and a
  refusal met before a tree is chosen has no stamp to carry. UG-4.4 says it beside the refusal it shows.
- **`help --all` lists every command, its actions included** (built on 2026-11-27). Listing two levels alone, its
  last line, `tessr help --all lists every command`, would be false of `system engine status`, `system engine
  stop` and `system index rebuild`, each of which has its manual entry. Each action is printed on a line of its
  own under its subcommand, indented two spaces more, with the one-line summary its subcommand's `-h` prints under
  `actions:`. The last line stands.
  - **The test that proves it.** Every command line that has an entry in the examples registry is a line of
    `tessr help --all`.
- **`appended to .tessera/moves: adopt <path>` keeps its space, and the build stands** (section 2.24.10). The line
  is a sentence for a person, and names the line appended; the file holds `adopt<TAB><path>`, which UG-3 gives.
- **A step is labelled `your merge of <12 hex>` during a merge, and the build stands.** UG-8.4 named
  `your change` alone; it now gives both labels.
- **`POST /v1/hooks` takes `{}`**, as every side effect carries a body: the build stands, and UGD-21's table
  said `none`.
- **A message writes a declared name as a common word** (built on 2026-11-27). A message is text Tessera ships
  into other repositories, which stays plain English (ADR-23.2.5.1). `E-CITE-NAME-NUMBER` reads `a number of the
  global registry <key>`, and `E-CONVERGE-PREFIX` reads `a registry's key is permanent: <key> names the ledger
  <ref>`, as `E-BRIEF-TERM` does.
- **The adopt `next:` of a file that states no id stays one action** (section 2.24.7), whatever the Registry
  holds pending. No signal says that a pending Entry was minted on this branch, and the one that says which
  clone minted it is not reliable:
  - a Ledger commit names no branch, and the Moves file and a clone's drafts record a draft, a relink and an
    adoption, never a mint;
  - a Ledger commit does name the clone that wrote it, in its `minter` file, `<clone-id> <nonce>`. That is the
    clone, not the branch: every branch of a clone shares it, so a new file on one branch would be offered the
    pending Entry another branch of the same clone minted, the wrong relink this section refuses to print;
  - a line that depends on the clone id is no function of what is judged. Two clones judging one tree at the same
    ledger heads, a commit hook and CI among them, would print two `next:` lines, against the byte-identical
    output UG-19.3 states.

  So the residue of section 2.24.7 stands, and the guide carries the warning: UG-1.3's steps and UG-7.1's opening
  say to read `tessr status <registry>` and `tessr adopt <path> --plan` before an adoption.
- **A retired name whose row a Declaring file still holds is a Tombstone, and no finding, and `status` prints its
  state: the build stands** (ADR-34.2.8). A retired Entry's file may stay, and a Citation of it resolves to the
  Tombstone (UG-9.3); a retired name's row is the same thing for a name. A finding would order the row deleted, and
  `tessr explain` reads the words `tessr` prints from those rows (AC-407). What shows the state is
  `tessr status <global registry>`:
  - It prints a retired Global entry with its row, as it prints a retired Entry's file in any other Registry, and
    one no row declares with the primary name its Ledger row records, when it records one:
    `TERM-84 "Folder outcome" · retired`. A row that declares it gives its place:

    ```
    TERM-84 "Folder outcome" · retired · src/tessr/manual/words.md:47
    ```

    With `--json`, the item's `title`, `path` and `line` hold the row's. The line starts with the number as every
    other line of the build does; RUL-174.2, once built, changes them all.
  - Under each Global entry, it prints one line per name of it that is not active, whether a row still declares it
    or not: `  "<name>" · retired`, then ` · succeeded by "<name>"` when a successor is recorded;
    `  "<name>" · released`; or `  "<name>" · restored from <state>` while its restore is not in effect in the
    tree judged:

    ```
    TERM-80 "Retired" · bound · src/tessr/manual/words.md:80
      "Withdrawn" · retired
    ```

    With `--json`, the item's `names` holds each, `{"name", "state", "successor", "restored_from"}`.
  - **What breaks if this is wrong.** A name retired by mistake reads green everywhere, and nobody learns that the
    Ledger ended it until a branch drops the row and every Citation of the name turns red at once. The state
    lasts until `tessr ledger restore` undoes it (ADR-34.2.3), a red button: its plan printed, then applied with
    the plan's digest and the Registry's key typed, it returns the name to the Entry it was always bound to, by one
    Ledger commit that records it.

#### 2.24.12. Counts by default, each list under `--verbose`

Decided on 2026-12-01, built on 2026-12-02 (AC-45, AC-181). On a repository of 656 documents, `tessr setup declare --plan` printed
1 504 lines, 119 KB: 656 lines of files, 647 renames, and a proposed table of 155 lines, 130 of them an Entry shape of
32 optional sections. The audit of the same day counted 1 496 lines for `tessr setup detect --plan` and 508 for the
`tessr init` that converged, 500 of them `skipped` lines. The three facts a reader needed, the template kept, the pair
that barred another, and the findings the declaration brought, stood among them.

- **A coverage prints one line per outcome, with its count.** Under a Registry's template line, `tessr init`, `tessr
  setup declare` and `tessr setup detect` print one line for each outcome of UGD-2's table that holds a file, in the
  table's order: `<n> numbered, <first id> to <last id>`; `<n> excluded`; `<n> not numbered (unregistered until
  adopted): <first path> …`; `<n> not numbered (a date): <first path> …`; `<n> refused (E-FORM-NAME): <first path> …`;
  and `<n> numbered by another template, not by the proposed <proposed>: <first path> …`. The ` …` is left out when the
  count is 1. `--verbose` prints today's line per file in their place.
- **A line that names a defect, asks a decision or is run is never counted away.** The template line, `duplicate:` and
  `not proposed:` (section 2.21), `hint:`, `not candidates:`, each proposed `exclude` file, the form lines, the debt
  line and its questions, and every `next:` print with the option and without it. So does each `rename:` line: it is a
  command the `next:` has its reader run, and a command behind an option is not run.
- **The Entry shape is proposed on request.** `tessr setup detect [<registry>…] --shape` proposes the Entry shape of a
  Registry that declares none, by the rules of UG-14.1: its `shape` table in the diff, its `shape:` lines in the
  coverage. Without `--shape`, `setup detect`, `setup declare` and `init` propose and write no `shape` table for such a
  Registry, and print no `shape:` line for it. A declared shape keeps its report of the entries each rule refuses, with
  the option and without it. A shape is a rule a team writes on purpose; one read from 656 documents that agree on no
  place for their `Summary` states their disagreement, and nobody had asked for it.
- **Skipped numbers are one line.** A convergence that creates a Ledger prints `skipped <n> numbers of <PREFIX> in <r>
  ranges, <first range> …: tessr mint never grants them; a file that states one is still adopted at it`, the first range
  written as today's line writes it, `RFC-4 to RFC-7` or `RFC-41`. One range alone keeps today's line. `--verbose`
  prints today's line per range, and a plan says `would skip` (section 2.24.9).
- **`--verbose`** is taken by `init`, `setup declare`, `setup detect` and `setup converge`. It changes no byte of
  `--json`, which holds every file, rename and range as today.
- **What breaks if this is wrong.** A count hides the one file that matters: so every line that names a defect or asks a
  decision stands outside the counts, and each count names its first file. A script that read the lines of files reads
  `--json`. A shape no longer drafted is a rule not enforced from the first day; `--shape` proposes it the day a team
  wants one.
- **The User guide, once built.** UGD-2 shows the counted coverage and names `--verbose`; UG-14.1 and UG-14.1 name
  `--shape`.

#### 2.24.13. Four lines the output lacked

Decided on 2026-12-01, built on 2026-12-02. Each was met in a run in a throwaway repository on 2026-12-01, with no line where one was due.

- **A line of the Moves file that waits for `tessr sync` is said** (AC-265). A retirement drafted, committed and pushed
  on the Default branch left `tessr status` and `tessr check` silent: only `tessr sync --plan` named it. `tessr status`,
  `tessr check` of the working tree and of the staged tree, and the commit hook now print one notice when `tessr sync
  --plan`, run in that tree against the Default branch and the Ledger view as last fetched, would record, grant or adopt
  a line of the Moves file: `tessr: notice[moves]: .tessera/moves holds <n> lines tessr sync has not recorded`, `1 line`
  for one, then its `next:`, `tessr sync --plan`. `status` prints it as it prints its notices, without `tessr: `. It
  reads no network and changes no exit; `--json` holds `"moves": {"count": <n>}`, a key absent when no notice is
  printed. A line `tessr sync` would leave, as a branch's before the branch lands, makes no notice: the branch's
  `notice[draft]` already says it. **What breaks if this is wrong:** a retirement reviewed and landed is never recorded,
  its Entry stays active for every reader, and no command says so; printed for a line `tessr sync` cannot record yet,
  its `next:` is an order that does nothing.
- **`tessr retire --name` names the row to edit** (AC-256). The act retires the name in the Ledger, or drafts that, and
  leaves the row that declares it; a retired name is refused only where the tree no longer declares it (ADR-23.2.4). So
  until the row is edited nothing changes for a reader, and no line said so: an alias retired, recorded by `tessr sync`
  and still declared left `tessr check` at `✓ 0 findings`. While the working tree's row declares the name, the act,
  drafted or `--now`, ends with one `next:`, a clause of words that names one edit and its place. For an alias: `remove
  "<name>" from the aliases of its row at <path>:<line>`. For a row's name retired with `--by`: `write "<successor>" in
  place of "<name>" as the name of its row at <path>:<line>`. For a row's name retired without it: `write another active
  name of <id> in place of "<name>" as the name of its row at <path>:<line>`. Tessera does not edit the row: its Meaning
  cell is prose that often quotes the name, and a drafted act writes nothing but its line of the Moves file. **What
  breaks if this is wrong:** a retirement that changes nothing a reader sees is forgotten half done; with the row edited
  by the tool, a Meaning cell that quotes the name is left saying it.
- **A drafted `tessr ledger restore` ends with its commit** (AC-445). Without `--now`, a restore prints `drafted in
  .tessera/moves (not committed):` and its line, then nothing, where its plan had ended on a `next:`. It now ends with
  the `next:` that commits the Moves file, in the four shapes of section 2.12's table, the message `Restore <id>`, or
  `Restore "<name>"` for a name: on the Default branch with a remote, `git add .tessera/moves && git commit -m "Restore
  <id>" -- .tessera/moves && git push <remote> <branch>`. Once the line is on the Default branch, the notice above names
  `tessr sync`. The rule is the restore's alone: a retirement travels with the change it belongs to, whose commit is its
  author's. **What breaks if this is wrong:** a restore drafted and never committed restores nothing, and the last word
  its reader had was the plan's `to draft it`.
- **`tessr setup horizon --plan` prints what the run would** (AC-352). For a move that frees no number, the plan printed
  nothing, and the run nothing before `wrote the working-tree configuration (not committed)`: the output that names what
  a move frees (ADR-6.2) had no line for nothing. The run now prints `the horizon <sha12> frees no number` in that case,
  and the plan `the horizon <sha12> would free no number`; every plan ends `would write the working-tree configuration`
  (section 2.24.9). **What breaks if this is wrong:** a plan that prints nothing reads as a command that did not run.

#### 2.24.14. What somebody else wrote is no word of a command, nor of ours

An agent does what a `next:` says, and reads it in haste. These rules hold for a `next:` of every kind, a shape's
included, for every line of a finding, a refusal or a notice, and for what a door says at its start: the MCP
instructions, the session's start and the header of the Prompt hint, which hold no text but as a `next:` does. The text
is one that Tessera did not write: a title, the name of a file, a folder or a branch, a key or a value of a TOML file, a
declared name, or the words of a commit. An item of the Prompt hint keeps the form of ADR-22.2, and a double quote
inside its title is printed as a single one.

- **In a command**, such a text stands only as an operand, quoted so that a shell reads it as one argument, one that
  begins with `=` or `~` too. The program reads it as that name, never as an option or a pattern (ADR-29.2.4). Where git
  reads patterns, section 2.24.2 gives its form. Elsewhere, where one begins with `-`, the operands stand last, after
  the options and `--`: `tessr adopt --plan -- -a.md`.
- **In the rest of a `next:`, it stands only where it is plain.** A plain title has 80 code points at most. Any other
  text is plain whatever its length. Both hold nothing but:
  - letters and digits of any script (Unicode's Lu, Ll, Lt, Lo and Nd), two modifier letters that Japanese writes, `ー`
    (U+30FC) and `々` (U+3005), and the marks that follow a letter, three at most on one, less each character that
    Unicode calls default-ignorable, which can be blank or unseen;
  - the ASCII space, and `,`, `.`, `?`, `'`, `-`, `_`, `/`, `(`, `)`, `&` and `:`, with no `''`, no `&&`, and no colon
    before a space or at the end.
- **A plain text of one word**, of letters, digits, `-`, `_`, `.` and `/` alone, stands there bare, with the colon of a
  drive at its head, as in `C:/work`. Any other plain text, a title and a declared name stand between double quotes. The
  line and the column of a place follow, as in `"my notes.md":3:1`. A TOML string that a line gives is written whole,
  its quotes included. The name of a field that the author writes stands between its own marks, `**Done when:**`.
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
  | the name of an Entry's file, in `rename or delete <file>, then: tessr relink <id> <path>` | `the file that <id> is bound to` |
  | the first name of a shift, in `if <file> is a new document` | `the file that holds another text` |
  | the names in `give <files> each a new title`, where one or more is not plain, or more than 20 files changed names | `the files that changed names` |
  | a declared name | `the name above` |
  | the syntax of a label, in `write the label as "<syntax>" (<shape>)` | `the syntax named above` |
  | a file-name template, in `rename it as <template> names a record` | `its registry's file_name` |
  | an argument of the command | `what was typed` |
  | a TOML string | `"<what it is>"` |
  | any other text | `the <what it is> named above` |

  Where neither held the text, `found` ends with it: `; <address> cited "<old title>" before`, then `; <address> cites
  "<new title>" now`, or `; <id> was granted as "<title>"`. For an unbound Entry that has a title on the Default
  branch, that last ending is `; <id> was titled "<title>"`. Where three files or more changed names, and one name is
  not plain or the files are more than 20, each finding names two of them, and only the whole output names them all.
- **Between double quotes, outside a `next:`**, a text has a backslash before each double quote and each backslash that
  it holds. A line that the reader is told to write, such as the first line of a file, is given as he must write it,
  and the title under `did you mean:` as it is, alone on its line: its own quotes end nothing there.
- **An answer's text stands on one line**, a line feed in it escaped, but for a text whose lines are Tessera's or a
  document's own: a diff, a passage, a question with its choices.
- **A character that can act on the reader's screen is escaped**: a control character, a format character, a separator
  of lines or paragraphs (Unicode's Cc, Cf, Zl and Zp), and a byte that is no UTF-8. Each is written as a refusal writes
  it in the name of a ref: `\n`, `\x1b`, `\x9b`, `\u2028`, and `\udc9b` for the byte 0x9B. Any other is printed as it
  is, a no-break space among them.
- **No command holds a name so escaped**, since it names no file. The whole `next:` is then `rename what is written
  above with an escape, then run the command again`. For a ref, ADR-29.2.4 holds. The `next:` is judged on the name
  itself, before anything escapes it.
- **The annotation of the CI Action** escapes the same characters in the same way, in its message and its properties,
  and no byte of a name makes it fail.
- **Two things are printed as they are written**: the text of a document that a command is asked for, as by `brief`, and
  `--json`, which has JSON's own escapes. JSON holds no byte that is no UTF-8: 0x9B is `\udc9b` there, and is read back
  as that code point.
- **One set of helpers writes each value of a `next:`.** A test reads the source, and refuses a value that passes
  through none of them, but for a short list of exemptions, each with its reason.
- **Why a list of what is plain, and not of what is refused.** Too many characters look like a quote, a colon or a
  space, and nobody lists them all. This list does not close them all either: a letter of some script can look like one.
  So what bounds a plain text is its quotes, or that it is one word, and the words around it, which are ours.
- **Rejected:** every title repeated, its double quotes escaped, since a reader in haste takes what follows an escaped
  quote for words of ours; no title repeated, since the two titles tell the author which line to take, and most are
  plain; and a file named by its escape in a command, since `git diff` prints nothing for a name that no file has, which
  reads as no difference.
- **What breaks if this is wrong.** An agent runs, as Tessera's advice, a command that somebody wrote in a title.

### 2.25. Debt: what `init` and `setup declare` ask, and what `check` and `status` print

Built (RUL-168, RUL-169), but for the adoption counts' cache of section 2.25.6, measured first. Whether findings older than an adoption stop a commit (RUL-167.7) is decided:
the owner gives each folder one of four outcomes, exclude, history, debt or normal (ADR-7.2), when a Registry is
declared. A debt finding is judged and counted and never blocks, and debt that grows is said (ADR-8.2). This section
is the command line's side of it.

The three questions this contract left open are decided by RUL-169. Debt is held per file while the owner
answers per folder (RUL-169.1, section 2.25.2). The commit Tessera never reads behind is named the horizon, so that
history names the folder outcome alone (RUL-169.2, ADR-6.2). A file's debt is counted from the commit that first made
it debt, and nothing resets that count (RUL-169.3, section 2.25.6).

#### 2.25.1. The configuration: schema 14

- **Three lists under `[citations]`**: `exclude` and `history`, git wildmatch patterns, and `debt`, repository paths
  of files (ADR-7.2). A `debt` entry is refused `E-CONFIG-SCHEMA` at its key when it is empty, starts with `/` or `./`,
  ends with `/`, or holds a `..` component; a path listed twice is refused `E-CONFIG-SEMANTIC` at the second, by the
  rule across keys S15, `citations.debt` names each file once (UGD-15, after ADR-1.3's S1 to S14). Its
  characters are matched byte for byte, so `*` in an entry is a character, never a wildcard.
- **`citations.record` leaves, with no alias.** At schema 14 it is an unknown key, refused `E-CONFIG-SCHEMA` as any
  is. Removing a key is a change of shape, so this is a schema bump, from 13 to 14, and it lands alone (UG-15.1): the
  bump's shape renames `citations.record` to `citations.history`, its patterns unchanged, and nothing else. A bump
  commit holding that rename is a bump alone; one that also adds a `debt` entry, or changes a pattern while renaming
  the key, is refused `E-CHECK-BUMP`, as any other change beside a bump is. Debt is accepted after the bump lands.
- **How Tessera writes `debt`.** One path per line, in byte order, inside the brackets, so that a diff of the list
  shows one line per file accepted or paid:

  ```toml
  [citations]
  exclude = ["technical_docs/history/**"]
  history = ["CHANGELOG.md"]
  debt = [
    "README.md",
    "technical_docs/journal.md",
  ]
  ```

  A list written another way by hand is read the same; Tessera rewrites it only when it adds to it, and then in
  this layout.

#### 2.25.2. What the owner is asked about, and when

- **When.** Each time a Registry is declared (RUL-168.4): by `tessr init`'s draft, its fifth question, and by `tessr
  setup declare`. Both compute the same thing, the debt the declaration brings, and ask the same question.
- **What is computed.** The check the declaration would give, on the working tree, with the configuration it would
  write, each declared Registry judged as its initialisation (ADR-8.2), its untracked candidates included. For `init`,
  every debt finding of that check (the C4 and C5 findings ADR-7.2 counts as debt) located in a file that is neither
  excluded, by the third question's answers included, nor history. For `setup declare`, only the findings of the
  registries it declares (ADR-8.2's attribution), located in such a file: a finding the default branch already holds
  was classified when it arose, and is not asked again.
  - *Amended* (proposed on 2026-12-06, from the adoption of five public repositories, to sign): **while the default
    branch holds no configuration, `setup declare` asks what `init` asks**, every debt finding of that check located
    in such a file, its Registry's or not. No configuration has judged the tree, so no finding of it was classified
    when it arose: a dead link in a root `README.md` or a template's placeholder link exists before any declaration,
    is no Registry's, and was never asked. Once a configuration has landed, the attribution above stands. **What
    breaks if this is wrong:** rust-lang/rfcs, swiftlang/swift-evolution and ethereum/EIPs, each declared by `setup
    declare` as its plan proposed, every question answered, had `tessr check` exit 1 on the first run after the
    adoption (2, 6 and 6 link findings outside the declared folder), with no question ever offered for them.
- **The unit asked about is a folder** (RUL-169.1): the folder that directly holds the files with findings, or, for a file at the
  repository root, that file alone, since a root folder's pattern would cover the repository. Units are asked in byte
  order; a unit that an earlier answer's pattern covers whole is not asked. A finding in a file that is already debt
  is not asked about either: `setup declare` prints, per such file, `adds <a> findings to the debt of <path> (<b> →
  <c>)`, in the commit notice's form (ADR-8.2), before the questions.
  - *Amended* (built on 2026-12-07; AC-395): **a file already debt that the declaration pays leaves the
    list in the same diff.** The other half of the line above: each `citations.debt` entry the check this section
    computes finds paid, its file holding no finding that check judges, or whose file present the written
    configuration's own `citations.exclude` or `citations.history` matches, is dropped from the list the declaration
    writes, and the run prints `dropped debt: <path> (no finding left)`, as `setup detect` does (ADR-8.2, *a
    declaration drops the entries it pays*). Without it, a second declaration whose `check_links = false` leaves
    the first one's debt files with no finding names a commit the gate refuses `E-DEBT-STALE`.
- **When it cannot be computed**, because that check cannot judge (exit 2) or its configuration is refused, the run
  prints `debt: not computed: <CODE>: <the finding's message>`, asks nothing about debt, and writes no list for it.
  The owner classifies later by an outcome-only change (ADR-8.2), which needs no question.
  - *Amended* (proposed on 2026-12-08, to sign): **the line names the stop's cause, not only its code.** It is
    `debt: not computed: <CODE>: <message>; found <found>`, the stop's three fields. When the stop wraps a
    finding, it starts with that finding: an absent Ledger whose initialisation convergence would refuse
    (UG-7.1) stops at `E-CHECK-LEDGER`, and its found is that refusal,
    `<CODE> at <location>: <message> (found <found>)`, several joined by `; `. The line is then `debt: not
    computed: <found>, so <CODE>: <message>`, with the wrapped code first. If the stop wraps several findings,
    the line gives the first one in full and counts the rest: `debt: not computed: <first>, and <n> more, so
    <CODE>: <message>; read them all: <command> --plan --json`. Here `<n>` is the number of the others, and
    `<command>` is the run's command as typed, `--plan` written once. An absent Ledger left undecided by a
    candidate or a citation wraps no finding and keeps the first form. Every form is one line. `--json`'s
    `"reason"` holds what follows `debt: not computed: ` with every wrapped finding in full, and no count and
    no `read them all:`. **What breaks if this is wrong:** on swiftlang/swift-evolution the plan printed `debt:
    not computed: E-CHECK-LEDGER: the ledger of registry proposals is not in this clone, …`, which points the
    owner at a fetch. The cause was six `E-HISTORY-NUMBER` from the history read, and nothing on the line said
    so. Printing all six in full makes a line of 1,656 characters that nobody reads.
    - **The debt record carries the stop as data, and the line is rendered from it.** When `computed` is false,
      the record also holds `"stop"`, the stopping finding in the wire form of a finding (`code`, `location`,
      `message`, `expected`, `found`, `next`); `"wrapped"`, each finding it wraps in that same form, in the
      stop's order, `[]` when it wraps none; and, only when `"wrapped"` holds two or more,
      `"wrapped_next"`, the command `<command> --plan --json` that lists them all. When `computed` is true the
      record is unchanged: `computed`, `reason` and `units`. The text line and `"reason"` are each rendered
      from `"stop"`, `"wrapped"` and `"wrapped_next"`, with a wrapped finding written `<code> at <location>:
      <message> (found <found>)`. The line is never stored, and no reader parses `"reason"` to find the cause.
      `"reason"` stays as the joined full form for the readers that already take it; it adds no fact the
      structured keys lack. A stored `"line"` key was the other option. It would hold a second text of the
      same fact, and a JSON reader would still have to parse a string to find the cause's code.

#### 2.25.3. The question

- **First, one line** states what is at stake and the four answers, so the question needs no guide:

  ```
  debt: the registries declared above give 630 findings in 121 files, in 33 folders and 1 file at the repository root. For each one asked below: debt (judged and counted, never blocks a commit), history (read, never judged), exclude (not read), or fix (judged, blocks a commit until fixed).
  ```

  It counts the findings the questions below ask about, never those already in debt. It counts the units as what they
  are, folders and files at the repository root, each part left out at 0 (amended on 2026-11-29: a line that said
  `in 10 folders` before ten questions on ten files at the root read as a promise the questions broke). `setup declare` prints
  `declaring <key> gives` in place of `the registries declared above give`. A count of 1 takes the singular.
- **Then, per unit**, its findings counted by code, most first, then by code in byte order, every code shown:

  ```
  technical_docs: 14 findings in 1 file (E-CITE-REMOVED 9, E-LINK-TARGET 5). Keep it as debt, record it as history, exclude it, or fix it? [debt]
  README.md: 3 findings (E-CITE-UNKNOWN 3). Keep it as debt, record it as history, exclude it, or fix it? [debt]
  ```

  The answers are the words `debt`, `history`, `exclude` and `fix`. `history` then asks `Pattern to record as
  history? [<folder>/**]`, and `exclude` asks `Pattern to exclude? [<folder>/**]`, each editable as the third
  question's pattern is, the default the file's own path for a file at the root. A pattern is refused and asked
  again, the reason on its own line, when it is no valid wildmatch, or leaves a file of the unit that holds a finding
  unmatched: `the pattern leaves technical_docs/journal.md unmatched, which holds 14 findings`.
- **The default is `debt`, for every unit.** Debt is the one answer that hides nothing and blocks nothing: every
  finding stays judged and visible, and the owner moves a folder to history or out of the scope later by an
  outcome-only change. History stops judging what is written there next, and exclude drops it from the graph, so
  neither is taken without the owner: Tessera does not guess a folder's intent (RUL-164.3), and a folder whose every
  finding cites a removed Entry is as likely a page nobody corrected as a done log. `fix` is the owner's refusal of
  the debt: his commits are blocked until he fixes it.
- **What each answer writes.** `debt`: each file of the unit that holds a finding, into `debt`; `history` and
  `exclude`: the pattern, into that list, after the patterns the third question wrote, in answer order; `fix`:
  nothing. The second numbering keeps its third-question default, `exclude` (section 2.23): history would resolve its
  `ADR-6` to today's `ADR-6` and put a false link in the graph.

#### 2.25.4. The written forms

Every answer has a written form (RUL-164.4).

- **`tessr init --defaults`** answers `debt` for every unit.
- **`tessr init --plan`** prints the debt line and one question per unit, each with its default, after the `not
  declared:` lines and before `would write .tessera/registries.toml:`. The bytes it prints are those `--defaults`
  writes, with one comment line above each unit's paths in `debt`, which the owner edits to his answers:

  ```toml
  debt = [
    # technical_docs: 14 findings in 1 file. For history, add "technical_docs/**" to citations.history, or to exclude it, to citations.exclude, and delete these lines; to fix it, delete them.
    "technical_docs/journal.md",
  ]
  ```

  A saved draft edited to the same decisions gives the same configuration as the terminal; its comments are inert.
  `--plan --json` adds `"debt"`: `{"computed", "reason", "units"}`, `computed` false with `reason` the line's
  `<CODE>: <message>` when it could not be computed, `units` one `{"unit", "findings", "files", "codes", "paths",
  "default"}` per question, in the order asked, `codes` an object of code to count, `paths` the files holding
  findings, `default` `"debt"`.
- **`tessr setup declare`** takes the answers as options, each repeatable: `--debt <unit>`, `--fix <unit>`, `--history
  <pattern>` and `--exclude <pattern>`, a pattern answering every unit it matches whole. With an answer for every unit
  it asks nothing, terminal or not; an answer for a unit that needs none, or a pattern that leaves a unit's file
  with findings unmatched, is refused `E-CLI-USAGE`, so an answer never reads as consent to something else.
- **With no terminal** and a unit unanswered, `setup declare` writes nothing and refuses **`E-DECLARE-ASK`**, exit 1,
  as `init` refuses `E-INIT-ASK`:

  ```
  tessr: error[E-DECLARE-ASK]: docs/specs: declaring specs gives findings in 2 folders whose outcome its owner decides, and no terminal is here to ask; expected a terminal, or an answer for each such folder, found neither.
    next: to answer at a terminal: tessr setup declare docs/specs --prefix SPEC; to answer in writing, read the findings it brings: tessr setup declare docs/specs --prefix SPEC --plan, then answer each folder: tessr setup declare docs/specs --prefix SPEC --debt README.md --debt docs/guides
  ```

  The last command repeats the command as run and answers each unit with its default, in the order asked, each
  command ending its clause (AC-39).
- **`setup declare <file> --global` takes no debt option** (built on 2026-11-20): given `--debt`, `--fix`, `--history`
  or `--exclude`, it is refused `E-CLI-USAGE` before anything is written, as an answer for a unit that needs none is,
  never ignored in silence; the Global registry's own findings are classified by an outcome-only commit after it.
- **An end of input is not the absence of a terminal**, as for `init` (section 2.23): at a
  terminal, an input that ends before the last folder is answered writes nothing and refuses `E-DECLARE-ASK` with its
  own message, `the input ended before every folder was answered, and nothing was written; expected an answer to
  <the question>, found the end of input.`, the `next:` unchanged; "no terminal is here to ask" stays for a standard
  input that is no terminal.
- **`setup declare --plan`** prints `would declare`, the diff with every unit at its default, the growth lines, the
  debt line and the questions with their defaults, and writes nothing; `--json` adds the `"debt"` object above and
  `"grown"`, one `{"path", "added", "before", "after"}` per debt file that grows.
- **The declaration carries its outcomes.** The entries `setup declare` adds to the three lists are the
  declaration's own: they do not make the change in flight `E-DECLARE-MIXED`, its `next:` lands them with the
  declaration in one commit, and the gate reads them from that commit for the declared registries' findings
  (ADR-8.2).

#### 2.25.5. What `check` prints

- **The verdict is unchanged.** A debt finding is no finding of the verdict: `✓ 0 findings` with debt still means a
  commit of those bytes passes.
- **One line, after the `untracked links:` line and before the stamp**, printed by a full check whenever
  `citations.debt` lists a file:

  ```
  debt: 630 findings in 121 files, not counted in the verdict (tessr check --debt lists them)
  ```

  With none left, `debt: 0 findings`, and each entry is `E-DEBT-STALE`. Under `--changed` the line is not printed: the
  count is a fact of the whole tree.
- **`tessr check --debt`** lists every debt finding of the run on standard error, after the findings and the unfinished
  notices and before the `notice[debt]` lines, each in the shape of a finding with `debt[<CODE>]` for `error[<CODE>]`,
  its `next:` below it, so the owner pays it down from the list; its `debt:` line then ends `not counted in the
  verdict`. With `--changed`, it lists those in the files the change holds, though the run reads every file that
  `citations.debt` names (ADR-8.2). The help line reads `--debt  list each finding counted as debt, which never blocks a
  commit`.
- **`--json`** adds `"debt"`, every debt finding of the run, under `--changed` those in the files the change holds, each
  an item of `errors`' shape, in `check`'s order, present whenever `citations.debt` lists a file, with or without
  `--debt`; and `"debt_grown"`, `{"base", "files"}`, `base` the base commit's 40 hex digits and `files` one `{"path",
  "added", "before", "after"}` per notice line, present whenever there is a base and `citations.debt` lists a file.
- **History, renamed.** The `record:` line becomes `history: <n> citations in <m> files, <k> do not resolve (tessr check
  --json lists them)`; `--json`'s `records` becomes `history`, its items unchanged; `brief`'s `· record` becomes `·
  history`, and its JSON `"record"` field `"history"`. Two more outputs name the same thing, a Citation in a file
  `citations.history` lists, and take the same word: the field `"record"` of each Citation the Knowledge graph lists
  (ADR-30.2.1, UG-21) becomes `"history"`, and the release plan of `tessr retire --name --release` (UG-21) gives
  such a line the `verdict` `history` in place of `record`. One meaning, one word: a reader of the JSON never meets
  `record` for what the configuration calls history.
- **The language server** publishes a debt finding as a diagnostic of severity Information, its code the finding's,
  so a file being paid down shows what is left without red. **The GitHub Action** annotates `errors` alone, and its
  severity input never counts debt, as it never counts an ignored finding. **The MCP door's** `check` answers the JSON
  above.

#### 2.25.6. What `status` prints

- **One line, after the unowned Ledger refs and before the notices**, whenever `citations.debt` lists a file:

  ```
  debt: 630 findings in 121 files (+2 since adoption)
  ```

  `+0` when nothing moved, `-3` when it fell. It reads the default branch's commit C, as the links notice does, with
  C's configuration and the Ledger view as last fetched; it never fetches.
- **The adoption of a debt file, derived, never stored**, as A_K is (ADR-6.2). D_f, for a debt file f, is the
  commit that first made f debt (RUL-169.3): the oldest first-parent commit of the default branch, at the horizon or
  after it, whose configuration lists f in `citations.debt` while its first parent's does not. Nothing resets it: an
  entry removed and listed again keeps its first D_f, and an entry a commit rewrites from g to f, a debt file moved
  whole (ADR-8.2), keeps g's, so D_f is D_g. The one path-limited walk that derives A_K derives it. For a file first
  listed behind the horizon, D_f is the horizon; past a shallow boundary or a graft, it is unknown.
- **Since adoption** is the sum, over the files C lists, of f's debt findings at C less its debt findings at D_f,
  under the path it held there, each tree judged with its own configuration and the Ledger view `status` reads.
  Judged with its own, D_f counts what the owner accepted when he first accepted it. A later declaration that adds findings to f counts as growth, which its
  `setup declare` printed when it was made. A count at D_f is a function of D_f and the view's digest, so the Derived
  index may keep it under those two and never changes an answer by doing so; whether it must is measured, not
  assumed: `status` with `citations.debt` judges each distinct D_f, and the cache is built when that costs more than
  the rest of `status` warm, on this repository and on the replay on a real documentation repository with its debt listed (decided, not built). When any D_f is unknown, the parenthesis reads `(since adoption: unknown for <n> files, beyond this clone's
  history)`.
- **`--json`** adds `"debt"`: `{"findings", "files", "since_adoption", "commit", "by_file"}`, `since_adoption` null
  when unknown, `commit` C's 40 hex digits, `by_file` one `{"path", "findings", "adopted", "at_adoption"}` per
  listed file in path order, `adopted` D_f or null.
- *Amended* on 2026-12-08 (to sign): **a commit no check can judge counts nothing, and says so.** From the
  build of `status`'s debt on `check`'s one source, re-observed on ethereum/ERCs: every debt file became debt at one
  commit that `check --tree <it>` refuses, exit 2 (a candidate its Ledger's initialisation does not decide, fixed two
  commits later), and `status` read `debt: 82 findings in 37 files (+82 since adoption)`. The count at D_f had been
  taken as 0, so the line reported growth of 82 that nothing measured.
  - **Judged or not.** The debt of a file at a commit is a count only when the judgement of that commit, with its
    own configuration and the view `status` reads, gives a verdict on its Citations and links. A commit whose configuration does not validate, or whose judgement stops at a refusal of exit 2
    (`E-CHECK-LEDGER` among them), has no count, never 0, and the Derived index keeps it as such under the same
    key.
  - **D_f not judged.** Its files have no `at_adoption`, and `since_adoption` is unknown, as for a D_f beyond the
    history; the parenthesis names each cause with its count: `(since adoption: unknown for <n> files, whose
    adoption commit cannot be judged)`, `(since adoption: unknown for <n> files, beyond this clone's history)`, or,
    both present, `(since adoption: unknown for <n> files: <a> beyond this clone's history, <b> whose adoption
    commit cannot be judged)`, `<n>` the sum. No partial sum over the files whose D_f was judged is printed: under
    the words `since adoption`, it would read as the whole.
  - **C not judged.** No finding of C is counted, so the line gives the files listed and nothing else: `debt: <m>
    files listed, findings unknown (tessr check --tree default cannot judge the default branch's commit)`, with no
    movement since adoption, whatever each D_f gives.
  - **`--json`.** `"debt"` adds `"judged"`, false when C is not judged, `findings` and `since_adoption` then null and
    each `by_file` item's `findings` null; each `by_file` item adds `"unknown"`, null when its `at_adoption` is a
    count, `"history"` for a D_f beyond this clone's history (`adopted` null), and `"unjudged"` for a D_f no check can
    judge (`adopted` that commit, `at_adoption` null). `at_adoption` is computed whether C is judged or not.
  - **Rejected: the first judged commit after D_f as the base.** It gives a number, but one measured since a later
    commit under the words `since adoption`, and the findings added in between disappear from the growth.
  - **What breaks if this is wrong.** A 0 for a commit not judged prints a false number either way: at D_f, growth
    the owner never caused (`+82`), which sends him to pay down debt that did not grow; at C, a fall to zero (`-82`),
    which tells him his debt is paid while nothing was judged. Either is a figure a reader acts on. The unknown line
    costs a number nobody could measure, and names the command that says why.

#### 2.25.7. `fix`, and the other rewriters

- **`tessr fix` rewrites inside debt files** as anywhere, each finding with exactly one rewrite, and never inside
  history: the owner pays debt down with it. A rewrite it withholds onto a removed or retired Entry stays withheld in
  a debt file too. It never writes the configuration, so a file it pays off is `E-DEBT-STALE` at the next check,
  the commit hook's included, whose `next:` removes the entry.
  - *Amended* (built on 2026-12-07; AC-392): **before the first landing, `fix` judges the tree by its
    own first configuration**, as `check --tree worktree` does (ADR-8.2), so a `next: tessr fix` printed before the
    landing does what it says. Its judgement stopped at C1, `E-CONFIG-SOURCE`, and a tree `check` passed got `fix:
    0 planned, 1 not planned`, exit 1.
  - *Amended* (built on 2026-11-30; RUL-184): **`tessr fix` leaves debt files unless a path names them.** A bare
    `tessr fix` is the commonest `next:` (section 2.5), run for one finding in a file being written; it must not
    rewrite the older documents the owner keeps as debt, as `init` keeps them by default (section 2.25.3). Paying
    debt down is an act the owner names.
    - **The operand.** `tessr fix [<path>…]` and `tessr fix --plan [<path>…]`. With no path, `fix` writes the rewrites
      located in every file `citations.debt` does not list, and none inside a debt file. With paths, it writes the
      rewrites located in the files the paths name, and nowhere else, debt files included. Either way it judges the
      whole working tree, since a Citation resolves against every file; the scope chooses where it writes,
      never what it judges.
    - **A path** is relative to the working directory, as `tessr adopt` takes a path. It names a file, or a folder,
      which names every file under it, at any depth; `.` at the repository root names every file. A folder names its
      files because the owner answered debt per folder (RUL-169.1, section 2.25.2): he pays down the unit he accepted
      without listing its files. A path is a path, matched as the working tree holds it, never a pattern. A path that
      names no file or folder of the working tree, lies outside the repository or under `.git` is refused
      `E-CLI-USAGE` before anything is written, its message `<path> names no file or folder of the working tree`. A
      path naming only history or excluded files is no error: nothing there is judged, so nothing is rewritten.
    - **An action's word is the action.** A first operand `renumber`, `confirm` or `name` is that action; a file of
      that name at the working directory is named `./name`.
    - **The `fixed:` line counts what it left in debt**, each count after its own words:

      ```
      fixed: <n> rewritten, <m> left (each offers a choice or no rewrite: tessr check lists them), <o> outside the paths (each has one rewrite: tessr check lists them), <d> left in debt (each has one rewrite: tessr check --debt lists them)
      ```

      `<n>` counts the rewrites written. `<m>` is unchanged: the findings of the verdict left whose `next:` offers a
      choice or no rewrite, its parenthesis printed when it is not 0. `<o>` is the findings of the verdict holding
      one rewrite in a file no path names, printed only when paths are given and it is not 0. `<d>` is the debt
      findings holding one rewrite in a debt file the run left, every debt file with no path, those no path names
      with paths, printed only when it is not 0. A debt finding that offers a choice or no rewrite is counted nowhere
      on the line, as `<m>` never counts debt: `tessr check --debt` lists it. The exit is 0 when `<m>` and `<o>` are
      both 0, else 1: debt never sets it. `fix --plan` prints the same counts after `fix: <n> planned, <m> not
      planned`, its clauses `<o> outside the paths` and `<d> in debt not planned`, each with the same parenthesis.
      A bare `tessr fix` on a tree whose only single rewrites are in debt files prints `fixed: 0 rewritten, 0 left, 7
      left in debt (each has one rewrite: tessr check --debt lists them)`, exit 0.
    - **A debt finding's `next:` is `tessr fix <its path>`.** Wherever a debt finding's `next:` names the action
      `tessr fix`, the finding's path follows it, from the repository root as the finding locates it, quoted as a
      shell word as UGD-2 quotes a path: `next: tessr fix docs/journal.md`, and `tessr system fetch && tessr fix
      docs/journal.md` for the line of an id above the Ledger view. A bare `tessr fix` would leave the file it is
      printed for, so the line would not do what it says (section 2.24.2). The finding carries the line, so `check
      --debt`, `--json`'s `debt` items, the language server and the MCP door's `check` all print it; a finding of a
      normal file keeps `tessr fix`.
    - **`--json`.** `fix_plan` gains `"paths"`, the operands as the door resolved them, from the repository root, `.` for
      the root, `[]` with none; `"outside_left"`, `<o>`; and
      `"debt_left"`, `<d>`. Each item of `fix_plan.rewrites` gains `"outside"`, true when its file is outside the
      run's scope, its `"planned"` then false, so that `planned` false with `outside` false keeps meaning one of a
      choice (section 2.24.1). **`POST /v1/fix`** takes `"paths"`, a list of repository paths the door resolved, `[]`
      or absent for none.
    - **What breaks if this is wrong.** A bare `fix` that rewrites debt turns a one-line repair into a rewrite of
      every older document, under a commit about something else, and debt, accepted as never blocking, becomes a
      file Tessera edits unasked; a path that narrowed nothing for normal files would make `tessr fix <path>`, the
      line a debt finding prints, rewrite files its reader never named.
- **`sync`, `fix renumber`, `registry migrate` and `registry move`** rewrite debt files as normal ones, and leave history
  byte-unchanged. `registry move` and `registry migrate` also rewrite each debt entry naming a
  file they rename (ADR-8.2).
  - *Amended* (built on 2026-11-30; RUL-184.3): **they keep rewriting inside debt files**, with no path operand: a
    stale Provisional id `sync` records, a section `fix renumber` moves, or a Registry moved or migrated would
    otherwise leave each debt file citing what no longer resolves, debt that grows by a rewrite the owner ran.
    Only `tessr fix` asks for a path.
- **No `next:` offers debt.** A finding's `next:` never says to list its file in `citations.debt`: a branch's own
  finding cannot be debt in its own commit, so the line could not run as printed. `E-CITE-REMOVED`'s history clause
  reads `if <path> records history, list it in citations.history`.

#### 2.25.8. Where debt meets the findings older than an adoption

The newcomer's contract (RUL-167) lists the places where its rules meet findings older than an adoption. Each is
settled here, for a repository adopted through the question above:

- **Padded ids onto removed or retired entries that `tessr fix` no longer rewrites** stay where they are. In a debt
  file they are debt: counted, listed, never blocking.
- **The commit of the block `setup agents` adds to `CLAUDE.md`, `AGENTS.md` or `llms.txt`.** A root file with findings
  is its own unit, and its default is debt, so the hook passes the commit of what Tessera wrote; the block adds no
  finding, so it prints no notice.
- **A teammate who installs the hook** meets the findings of a debt file as debt, never as a refusal; a file answered
  `fix` blocks, as its owner chose.
- **The repair of a refused configuration, and a configuration change judged as the full check judges it**, are
  blocked only by findings in normal files: by the units answered `fix`, and by findings arising after adoption.
- **Findings that were silent and are shown now**, by the no-hidden-finding rule or the hint's unresolved items, land in
  debt where their file is debt. They raise no `notice[debt]` and no movement since adoption: the base and each D_f
  are judged by the same build.

#### 2.25.9. The User guide, once built

The guide holds what is built, so these are written when the build lands, as stated here:

- **UG-1.2, under the questions of `tessr init`**, a paragraph "Folders with findings: four outcomes", which holds the
  table of ADR-7.2 as written there, one sentence per outcome (exclude: not read, its citers gone from `tessr brief`;
  history: read and listed, never a finding, never rewritten; debt: judged, listed by `tessr check --debt`, counted by
  `tessr status`, never blocks a commit, and a commit that adds to it says so; normal: judged, and a finding blocks
  the commit), and the question with its default. It is the place a user meets the choice (RUL-168.5).
- **UG-8.1**: its "Records" paragraph becomes "History and debt", with the key names, the precedence and the rules
  of each; it points to UG-1.2 for the table rather than repeat it.
- **UG-15.3**: the rows `citations.history` and `citations.debt` replace `citations.record`'s; **UG-15.1**: "From schema
  13 to 14, `citations.record` is renamed `citations.history`; nothing else changes."
- **UG-7.1** (the `debt:` line, `--debt`, the JSON keys), **UG-7.5** (`--changed`), **UG-7.5** (the notice on a
  passing commit), **UG-17.1** (the `debt:` line of `status`), **UG-1.2** and **UG-2.1** for `setup declare`'s options,
  and **UG-20.3** for `E-DEBT-STALE` and `E-DECLARE-ASK`.
- **The word "debt"** is defined where the output uses it, in the help of `check --debt` and in the question's first
  line, as RUL-167.6 asks.

#### 2.25.10. Rewritten in place when built

The term is renamed now: what RUL-113 called records is history (RUL-169.7), and the decision records and criteria
say history wherever they name the outcome. What the build holds keeps its bytes until the build that brings schema
14, and is rewritten in the commit that builds it: the key `citations.record`, which becomes `citations.history`, in
ADR-1.2, ADR-7.2, ADR-8.2 (the keys that loosen, the tightening lists, the split order and the bump's comparison),
ADR-23.2 and section 2.17; and the `record:` line, `· record` and the JSON fields and value section 2.25.5 renames,
in ADR-30 and UG-21 too. The amended
bullets of this record then lose their marks.

- **What breaks if this is wrong.** An adoption that asks nothing leaves every older finding blocking, and the first
  file Tessera itself writes cannot be committed; one that accepts debt in silence makes the gate a bypass; one whose
  answers have no written form leaves an agent to invent them.

### 2.26. The drafts propose what the tree's own citations show, and print what they saw

Decided on 2026-12-10, and built but for the value `cite_separator = "space"` (2.26.2). An adoption run on 2026-12-10 ran `tessr init` on a generated documentation set of 57
files and 228 cross-references: 40 records in the adr-tools layout, 15 unnumbered design documents with numbered
sections and `D<n>.` decision paragraphs, and one roadmap file. The draft proposed the prefix `DEC` from the folder's
name, where the corpus writes `ADR-0028` 24 times and links a record as `[ADR 29](0029-….md)` 34 times. It proposed
nothing for `docs/roadmap.md`, which 28 links cite by section. It had no rule for the decision paragraphs. And it left
`docs/design/index.md` out by its name, though that file is a design document like its 14 siblings and a section
link cites it. Of the 142 citations of a section or a slot, 22 resolved. This section rules how `init`, `setup
declare` and `setup detect` read the tree's own evidence. Section 2.26.6 names what no proposal can fix.

#### 2.26.1. The rule over every proposal: evidence or today's default, and the evidence printed

- **A draft departs from today's default only on evidence counted in the tree it reads.** Evidence is what the
  documents themselves state: the tokens and the links of the Citation scope, the names of the files, and the
  headings and paragraphs the candidate rules match. It is counted at the draft's coordinate, with no network, no
  model and no similarity measure, so one tree gives one draft, byte for byte.
- **Every value that evidence sets prints its evidence**, in the form the width's line has (ADR-4.2): what was
  counted, and how many of the tokens or links counted agree. In `--json` each proposal carries an `evidence` list of
  `{ "key", "value", "line", "counts" }`.
- **Evidence below the bar changes nothing and is printed.** A `held:` line names the file or the key, what the draft
  saw and the declaration that would act on it. A draft never leaves out a file, a prefix or a label in silence.
- **When two values have evidence, the draft proposes neither.** It keeps today's default, prints both values with
  their counts, and lets the user choose, as `init` already asks a prefix (section 2.23).
- **Why.** A draft's value becomes permanent fast. A prefix stays taken once a Ledger records it (section 2.14), a
  number adopted under a wrong reading is given for good, and an excluded document gets no finding. **What breaks if
  this is wrong:** if a value comes from a guess, the adopter learns of it only when a citation resolves to the wrong
  document. If held evidence is dropped in silence, a document stays unaddressable and nothing says so, which is what
  that run measured.

#### 2.26.2. A prefix from the ids the corpus's own citations use

For each numbered folder the draft declares, with N the set of numbers its proposed template reads in the names:

- **A link names the prefix.** A link of the Citation scope is an *anchored* binding of prefix P to the folder when its
  destination is a file of the folder whose name states the number n, and its text holds exactly one token of P
  followed by `-`, by nothing or by one space, then digits that read as n, whatever their padding. `[ADR 29](0029-….md)`
  binds `ADR` to `docs/decisions`. Such a link is the author's own statement that `P n` is that file.
- **Dashed tokens name the prefix.** Without an anchored binding, the dashed tokens `P-<digits>` of the Citation scope
  are an *unanchored* binding of P when they name at least 3 distinct numbers, every number they name is in N, and they
  meet the same test for no other numbered folder. `UTF-8` names one number. `RFC-9110` names a number outside a
  folder of 40 records. Neither binds. Tokens of P that name a single number are no evidence at all, and get no
  `held:` line, so `UTF-8` and `H-1` stay out of the plan. Tokens that name two distinct numbers, all of them in N,
  are held.
- **The order of the evidence.** A prefix the names state (`ADR-001-x.md`, `Folder.prefix` today) comes first. An
  anchored binding comes next, then an unanchored binding, and last the prefix of the recognised folder name
  (`decisions` gives `DEC`). A value of a later rank never overrides an earlier one. When the two disagree, the earlier
  value is proposed and the later one gets its `held:` line.
- **Proposed only when it holds whole.** An anchored binding is held when a link of the folder writes P with a
  number that is not its file's, when P is bound to a second folder, or when a second prefix is bound to the folder.
  The prefix must also pass every rule of the configuration: the prefix grammar, no other Registry's prefix or Former
  prefix, not the Global registry's, and rules S17 and S18. A held binding proposes nothing and prints why.
- **The width follows the prefix.** With the evidenced prefix, ADR-4.2's width rule counts that prefix's tokens, so
  `ADR-0028` written 24 times proposes `id_width = 4`. The spellings no key reads are counted and printed, never
  proposed. In that run, this gives `held: 28 tokens write ADR <n> with a space; Tessera reads an id with a dash or with
  nothing, so they cite nothing`.
  - *Amended* on 2026-12-10 (RUL-210; decided, not built): **a spelling with a space has a key once `cite_separator =
    "space"` is built.** The tokens of the evidenced prefix written with a space are then counted by ADR-4.2's rule
    for that value, and are no longer held: in that run, 62 tokens, the 28 in prose and the text of the 34 links,
    name 32 numbers, each a record of the folder, and the draft proposes `cite_separator = "space"` with its line
    `ids: also cited with a space, as ADR <n>: …`. Below that rule's bar they are printed with their counts, as any
    held evidence is. Until the value is built, the `held:` line above stands.
- **The line:** `prefix [ADR]: 34 links name a file of docs/decisions as ADR <n>, each its own number; 24 tokens
  ADR-<n> name 18 numbers the folder holds (the folder's name gives DEC)`.
- **What breaks if this is wrong.** A wrong prefix makes another family's tokens citations of this Registry. A token
  whose number is in N then resolves to a record it never meant, silently, in every hover and every brief. A token
  outside N is refused on the first `check`. Both last, since the Ledger keeps the prefix. That is why an unanchored
  binding needs three distinct numbers, all of them the folder's: a single external token of P withholds the
  proposal, because declaring P would refuse that token on day one.

#### 2.26.3. A document of its own file: `storage.include`

- **The key.** `registries.<key>.storage.include` is optional, directory storage only, a list of paths relative to
  `path`. Each path is exact and not a pattern. Each names a candidate whatever `candidates = "named"` and the four
  names of ADR-5.2 say. A path that `exclude` also covers is refused `E-CONFIG-SEMANTIC`, rule S21 of the rules
  across keys, after ADR-33's S20. A listed path that the tree
  does not hold, or that is no `.md` file, is no candidate and raises no finding, as an `exclude` pattern that covers
  nothing does. One key serves the two cases below. A path brings a file in by its name and never by its content, so
  what is a candidate stays a function of the configuration and the file names (UGD-2.1).
- **A single file as a Registry.** For a markdown file that no proposed Registry holds and that is none of the four
  names, the draft proposes a Registry when all three hold:
  - the recognised-name table (`declare.RECOGNISED_FOLDERS`) knows its stem, as `roadmap` gives `RM`. An unknown stem
    is reported, as an unrecognised folder is (section 2.21), with the command that declares it;
  - the Document-form candidates (UGD-2.4), run over that file alone, propose a heading rule;
  - at least one link from another file of the Citation scope targets a heading of the file by its anchor.

  The draft is a directory Registry at the file's folder, with `candidates = "named"`, `include = ["<file>"]` and the
  proposed Document form. The file is adopted as one Entry, and its sections become nodes. The links into it then
  become link edges to those nodes (ADR-7.2), as the section links into a design document already do. `setup declare
  <file>` writes the same declaration, in place of the refusal `E-DECLARE-PATH`.
- **Why not a File registry of rows.** The corpus writes `roadmap §6`: a section of one document, not an id. ADR-9.2
  keys an unnumbered row heading by its slug and numbers it in file order. So `## 12. Title` would be an Entry with a
  number other than 12. Each of the 30 headings would take a number for good, and the detection of Row forms stays
  deferred until public repositories show it (RUL-47). **What breaks if this is wrong:** read as rows, a roadmap that
  is renumbered or reordered (a roadmap often is) leaves Ledger rows that no longer match their headings. Read as one
  document, the same edit changes only section labels, which the identity rules of ADR-6 already follow.

#### 2.26.4. A document never left out by its name

- **The drafts bring a file of the four names in when the evidence says it is a document.** A `README.md`,
  `index.md`, `template.md` or `_template.md` in a folder the draft declares, that the template does not number, is
  written into `include`, and not into `exclude`, when both hold:
  - under the Document form proposed for its Registry it has at least one labelled node, so it holds addressable
    sections, as its siblings do;
  - at least one link or Citation from another file of the Citation scope targets it.

  When one holds and not the other, the file goes into `exclude` as today, and a `held:` line names it, the evidence
  it has and the line that brings it in. In that run, `docs/design/index.md` has 10 numbered headings and 3 decision
  paragraphs, and one section link cites it, so it is included.
- **ADR-5.2's rule holds otherwise.** A file of the four names that `include` does not list is no candidate, at every
  judgement, as decided on 2026-11-26.
- **What breaks if this is wrong.** Two errors are possible, and they do not cost the same.
  - *A real document left out.* It gets no Address, its sections no Citation can reach, and nothing says so. That
    error is silent.
  - *An index brought in.* It gets a number for good and appears in `status`, and `retire` ends it. That error is
    visible.

  The rule takes the visible error over the silent one, and only on both pieces of evidence. A file with one piece is
  never brought in in silence either: it gets its `held:` line.

#### 2.26.5. A label for decision paragraphs: `on = "paragraph"`

- **The Document form reads a paragraph slot** (amending ADR-4.2). A label rule may declare `on = "paragraph"`, shape
  `code` only, with the syntax `"{label}. "` at the start. A paragraph of a section whose text begins with a label of
  that shape is a node. Its parent is the section it stands in, its Address is `<id>.<label>`, its range is the
  paragraph's lines, and it is labelled under `scope`, as an item is. A paragraph inside a list item or a block quote
  is no such node. Labels are unique as item labels are (`E-FORM-LABEL`). A paragraph rule is never `required`.
  These constraints are rule S22 of the rules across keys, refused `E-CONFIG-SEMANTIC` (ADR-4.2).
- **A paragraph matched by no rule is no node.** No paragraph takes a default Address. So declaring a paragraph rule
  adds nodes and changes the Address of no other node: the node table of a document under the form with the rule is
  the node table without it, plus the paragraph nodes.
- **Detection proposes it** when at least two paragraphs of the Registry's documents match `"{label}. "` with the
  shape `code`, every match uses one run of letters, and the form reads with no form error together with the heading
  and item rules proposed. The rule "half of that kind's nodes" does not apply, since most paragraphs are prose. The
  syntax without the dot, `"{label} "`, is no paragraph candidate: a paragraph opening on `S3 stores…` or `H2
  headings…` would match it.
- **What breaks if this is wrong.** A spurious paragraph label, such as `Q1.` opening two paragraphs of a report,
  adds Addresses that nobody cites. It raises no finding, since the rule is never `required`, and it moves no other
  Address. A slot that is missed costs the adopter the decision as a unit: they cannot cite `DN-5.D3`, and a brief
  cannot show it.

#### 2.26.6. What no proposal fixes: the corpus's own spellings that are not citations

Measured on that run's corpus with the rules above applied by hand (inferred, not run on a build):

| Reference written as | Count | After this section |
|---|---|---|
| a section link into a design document | 23 | 23 resolve (22 today, and `index.md`'s one) |
| a link into the roadmap, `[roadmap §6](../roadmap.md#6-…)` | 28 | 28 resolve, as link edges |
| `web-client.md §4.1`, a file name and a section | 28 | none, for good |
| `scheduler.md D3`, a file name and a slot | 39 | none, for good |
| `roadmap §14`, a word and a section | 24 | none, for good |
| `ADR-0028` | 24 | 24 resolve, under the prefix `ADR` |
| `ADR 29`, and `[ADR 29](…)` as text | 28 and 34 | the 34 links resolve as link edges; all 62 resolve as citations once `cite_separator = "space"` is built and proposed (2.26.2) |

The run's count would read 51 of 142, from 22. The other 91 name a document by its file name or by a word. *Amended*
on 2026-12-10 (RUL-210): they are no Citation, for good, a non-goal ADR-7.2 states: they cite a file, which may be a
Registry's, and no Entry of a Registry. The writer writes the Address, or links the file and its heading. The tokens
written with a space, outside the 142, are read where a Registry declares `cite_separator = "space"` (ADR-4.2,
ADR-7.2), which the draft proposes on this corpus. No proposal of this section depends on it.

#### 2.26.7. Built in one change, in this order

The criteria are AC-539 to AC-543.

1. The evidence rule and the `held:` lines (2.26.1). Nothing below prints its evidence without them.
2. The prefix (2.26.2), with the width rule of ADR-4.2 when that rule is built.
3. `storage.include`, with the four names (2.26.4) and the single file (2.26.3), its schema key and `setup declare
   <file>`. The key arrives as ADR-1.2 rules a key added.
4. The paragraph label (2.26.5), last. It moves none of that run's resolved counts, since the corpus cites its slots by
   file name.

The User guide (UG-2.1, UG-15.4, UG-16.3) and UGD-2 (sections 2.3 and 2.4, and a new section on the prefix) are
rewritten in the commit that builds each step.

## 3. Why

- **Fewer words for the daily task, and every word a user meets names a task.** A user numbers, cites, checks and
  repairs; the Ledger is how Tessera keeps its promise, not a thing the user operates. `mint`, `retire`, `adopt` and
  `relink` stay top-level because users think in entries.
- **One line per word in the short help, with its description.** The approved block names eleven entries without a
  description. The short help is the only text most first-time users read, and `relink`, `fix` or `sync` alone say
  nothing of what they do. *What breaks if this is wrong*: a user who knows the commands scans fifteen lines instead
  of seven.
- **`init` as a chain that stops.** A first hour is four commands today (init, the push, converge, hooks install);
  the push between them cannot be removed, since the configuration is read from the default branch, so `init`
  runs as far as it can and says what is next. *What breaks if this is wrong*: a chain that ran past a refusal
  would install a hook that refuses every commit against a configuration that did not validate.
- **A refresh is never a grant.** *What breaks if this is wrong*: a user drafting on purpose follows an unrelated
  `next:`, and a number becomes final on a draft they meant to merge or delete: a gap in the Ledger, and a final id
  in a document still in flux.
- **The Action keeps a fetch of its own.** CI judges twice, once for the exit code and once for the annotations, at
  one set of heads; a lazy fetch in each run could judge two. *What breaks if this is wrong*: annotations that
  disagree with the job's verdict.
- **The staged tree never fetches.** The commit's gate must give one verdict for one clone, offline or not, inside
  the edit-time budget. *What breaks if this is wrong*: a commit that waits on a remote, and a commit refused online
  and passed offline. *Replaced* by section 2.8: the hook fetches once, only before it refuses a commit for numbers
  above the view, and a commit that passes never fetches.
- **No required `--plan | --apply`.** *What breaks if this is wrong*: an agent that runs `tessr registry migrate adr`
  to see what it does rewrites the Registry; the guard of section 2.9 makes that run undoable by `git restore`,
  which a required flag never guaranteed.

## 4. Consequences

### 4.1. What breaks at the upgrade

- **An installed hook refuses every commit until it is reinstalled.** A hook `tessr hooks install` wrote runs `exec
  tessr hooks run`, which the new build refuses `E-CLI-USAGE`, exit 1. Every clone runs `tessr setup hooks` once;
  hook managers (husky, lefthook) that call `tessr hooks run` change by hand.
- **A plugin written by an earlier build launches removed commands.** Its language server, MCP server and hint
  hooks fail to start until `tessr setup agents` rewrites it; `tessr init`'s last line names that step whenever the
  files differ from this build's.
- **The VS Code extension and `tessr` move together**: an extension built before this record cannot start the
  language server of a build after it.
- **Three licences name `tessr init --agents`** in the scope of their MIT-0 grant, clause (c), at line 20 of each:
  `LICENSE`, `editors/claude-code/LICENSE` and `editors/vscode/LICENSE`. Their text changes to `tessr setup agents`
  only by the copyright holder's own edit: each is a licence.

### 4.2. The change set

Counted on 2026-11-13 over tracked files: occurrences of a command or option this record removes or
moves (the forms of section 2.11, and `tessr <word>` for each moved word), not counting mentions of `init` and `-h`,
which change only where their output is quoted.

| Place | Files | Occurrences |
|---|---|---|
| User guide chapters | 25: every chapter but UG-13.1 | 848 |
| Acceptance criteria, `docs/acceptance-criteria.md` | 1 | 384 |
| Decision records | 15: ADR-1 to ADR-8, ADR-12 to ADR-14, ADR-22 to ADR-25 | 108 |
| `src/` | 31 modules; 138 of the occurrences sit in strings a user reads (`next:`, messages, help), in 21 modules | 240 |
| `tests/` | 97 | 552 |
| `README.md` | 1 | 35 |
| Editors (`editors/vscode`, `editors/claude-code`: READMEs, `extension.js`, `package.json`, `preview.js`, a comment of `register.tsx`, LICENSE files) | 8 | 14 |
| Agent files (`AGENTS.md`, `llms.txt`, `.claude/skills/tessera`, `.claude/skills/tessera-map`) | 4 | 10 |
| GitHub Action (`ci/action.sh`; `action.yml` names no command) | 1 | 5 |
| `.pre-commit-hooks.yaml`, `LICENSE`, `tools/measure` | 8 | 20 |
| `CONTRIBUTING.md` | 0 | 0 |

- **Citations.** 18 User guide sections carry a removed or moved command in their title (UG-17.1, UG-15.1, UG-1.2,
  UG-6, UG-15.1, UGD-2, UG-9.1, UG-8.4, UG-8.4, UG-8.4, UG-15.1, UG-18, UG-18.3, UG-16.3 to UG-16.2, UG-14.1),
  cited 396 times. Each retitle lands in a commit of its own with its body unchanged (ADR-24.2.2), so those
  citations follow it, and none breaks.
- **The fixed help texts.** UG-19.4's code blocks, which `tests/doors/test_cli_help.py` reads, are rewritten to
  section 2.2. `AC-267` is retired, its successor AC-283: AC-283 states the short help, `help --all` and each group's
  help, and AC-284 the absence of the old words. It rewrites AC-268's cases that
  name a moved word, a bare group or an operand `status` now takes (`tessr`, `tessr engine`, `tessr hooks`, `tessr
  index`, `tessr migrate`, `tessr status extra`, `tessr status extra more`): `tessr status <registry> extra` is the
  refusal of a word not taken, and `tessr status extra` the refusal of an undeclared Registry (AC-286). Its other
  cases stand.
- **Criteria that quote a moved form**, AC-2's list of notices for `notice[sync]`, AC-216 and AC-219 for the refresh
  `next:` among them, are rewritten in the build, each to its new form.
- **Decision records rewritten in place by this record, when it lands:** ADR-2.2 (the fetch bullet becomes section
  2.7's), ADR-14.2 (the Action's fetch step), ADR-13 (the red buttons' names), ADR-8.2 and
  ADR-7 (`check --fix-plan` becomes `tessr fix`), ADR-6.2 (`renumber`, `confirm`), ADR-23 (`readdress`, `init
  --agents`), ADR-12, ADR-22 and ADR-25 (the doors under `system`), ADR-1, ADR-4 and ADR-5 (`init`, `detect`,
  `migrate`), ADR-3 (`engine`, the root help), ADR-24.2.2 (`renumber`).
- **History stays as written.** Audits, measurements, baselines, rulings and tasks quote the old names 196 times in
  48 files; each was true at its coordinate.

### 4.3. The cost

- **The build.** The command table, parser and help rendering of `src/tessr/doors/cli.py`; in
  `src/tessr/engine/service.py`, `sync` with its fetch, the lazy fetch and its door gate, `fix`, `init`'s chain,
  `status <registry>` as one request, the `E-REWRITE-DIRTY` guard and `notice[sync]`; the stamp clause in the check
  and resolution modules; the launchers of section 2.10. Estimated at three implementation slices, each with its
  criteria's tests: the surface and its help (sections 2.1, 2.2, 2.4 to 2.6, 2.9 to 2.11), sync and the lazy fetch
  (sections 2.7 and 2.8), `init` (section 2.3); then one mechanical pass over the 97 test files.
- **The documentation pass.** 25 chapters, 15 decision records, the criteria file and the README, rewritten in
  batches under ADR-24.2.6, the 18 retitles first, each in its own commit.
- **The gate.** The edit-time budget (ADR-3.2) is measured again with `notice[sync]`'s test in the staged run: it
  reads the default branch's numbered candidates, which the Derived index holds per tree.

## 5. Alternatives rejected

- **`fetch` gone entirely.** CI needs a fetch that never writes, and `sync` writes. `system fetch` keeps it off the
  daily surface.
- **The Action's fetch as `tessr sync --plan`.** A preview run for its side effect, which also plans grants and can
  refuse for reasons the judgement does not depend on.
- **A refresh `next:` naming bare `tessr sync`.** It grants drafts (section 3).
- **`check --fetch`, a fetch inside the judging run, for CI.** The Action judges twice, and two fetches could judge
  two sets of heads.
- **A lazy fetch that also fetches the default branch.** The configuration would change between the two
  judgements, and `--tree default` would judge another commit than the one the run started on.
- **`tessr fix` alone listing its subcommands**, as the other groups do. The commonest repair would need a
  subcommand name that says nothing (`all`), or stay under `check`.
- **The approved block's eleven bare entries as the short help.** Section 3.
- **`converge` under `ledger`.** It would put a safe, idempotent step beside the red buttons, and the word `ledger`
  would stop meaning "a typed key follows".
- **`init --agents` kept, or `agents` inside the chain.** A mode flag that makes `init` another command, or a chain
  that writes `AGENTS.md` and `CLAUDE.md` into a repository that did not ask for them.
- **Keeping `--plan | --apply` required for `registry move` and `registry migrate`.** It guards the expectation,
  not the undo; the guard of section 2.9 guards the undo.
- **Keeping `sync --digest`.** A third preview shape, guarding ids no Citation in the tree depends on. *Replaced* by
  ADR-34.2.9, which keeps it.
- **A refusal naming each removed word's new place.** No installed base needs it, and it would outlive its use.
- **A setting for the lazy fetch's deadline.** A fixed 5 s until a measured case needs another; a slow remote then
  gets today's message, and `tessr sync --plan` fetches with no deadline.
- **A deadline on the git process alone.** A `check` queued behind a `sync` whose fetch hangs offline, with no
  deadline of its own, would wait as long as that fetch: the bound a user reads in "no wait" would bound nothing.
- **A second judgement that does not look at the working tree again.** A write made during the fetch, which may last
  5 s, would reach an answer stamped before it: two runs with equal stamps could then give different answers.
- **Every later read pinned to the stamp, in place of the check after the fetch.** The bytes a brief shows, the
  index listings read beside the tree's own, the configuration's pointers to the default branch: each is a read in
  its own module, and each one missed lets a write through. One check of the stamp and the index covers them all,
  and a write during the fetch costs only the fetch's benefit.

## 6. Acceptance criteria

- AC-177 — tessr fix --plan plans each single rewrite and gives every finding its rewrites
- AC-283 — tessr help prints the short help, and help --all every command and subcommand
- AC-284 — A removed command, subcommand or option is refused as any unknown word is, with no alias
- AC-285 — tessr init runs the setup steps in order and stops at the first that refuses
- AC-286 — tessr status with a registry lists its entries, as one answer at one coordinate
- AC-287 — check, brief and resolve fetch the ledgers once, at the first id above the view, and their stamp says so
- AC-288 — tessr sync fetches before it syncs, tessr system fetch only fetches, and a refresh names tessr system fetch
- AC-289 — tessr fix rewrites every finding that has exactly one rewrite, and --plan prints that diff
- AC-290 — A command writes by default and --plan writes nothing; only ledger reset, ledger purge and setup clear ask for a typed key
- AC-291 — The plugin, the extension and the commit hook launch the commands where this surface puts them
- AC-296 — tessr setup agents writes the [mcp] table the project has not written, and its next line commits what it wrote
- AC-297 — The agents block teaches minting, citing, checking and following next lines, and the tessera skill is the how-to, described by the declared registries
- AC-298 — check prints its verdict as the first line of its standard output, with the count of findings and of files
- AC-299 — tessr init without a preset drafts the registries it recognises by name, reports the numbered folders it does not, and drafts adr at docs/adr only where no folder holds documents
- AC-300 — On a terminal, check's verdict, next lines, status and help are coloured, and stripping the colour gives the plain bytes
- AC-301 — tessr --version prints the version and the build, and needs no repository
- AC-302 — tessr mint given a registry's prefix or its key in another case refuses with the whole command under the key
- AC-303 — In a clone with no pre-commit hook, the commands that write what a commit carries name tessr setup hooks, and the reads name it on a terminal only
- AC-314 — tessr check judges the untracked candidates of the working tree, and its verdict line counts them
- AC-315 — In the working tree every reader of the Citation table reads the untracked candidates, and the staged tree reads none
- AC-316 — tessr setup converge writes merge=union in .gitattributes for each file of a table-row registry and of the Global registry, and none for heading rows
- AC-317 — check refuses an unresolved git conflict in a markdown file of the Citation scope, in every tree
- AC-618 — A conflict is text only where one code block holds it whole
- AC-318 — tessr setup declare declares a registry over a folder of existing documents, and its next line commits, lands and adopts them
- AC-319 — check, brief, resolve and status of one registry print their stamp as one line, and the full block under --verbose
- AC-641 — The post-rewrite hook says once what a rebase or an amend moved, and nothing otherwise
- AC-320 — tessr setup hooks installs four hooks, and a merge git completes on its own is refused when its tree holds a finding
- AC-341 — A Citation of a Registry that holds no Entry names the Registry's place, never a correction of the id
- AC-342 — registry move --plan prints the configuration diff it would stage, and nothing to move only when nothing would change
- AC-344 — setup detect refuses a write that would make the working tree's configuration a change the gate refuses
- AC-348 — A changed configuration names the agent files it leaves stale
- AC-349 — An Address in a prefix no Registry declares is refused as such, its next line the declaration
- AC-draft-38e81b-4 — A declaration asks once for a folder whether its names give the numbers, and shows what it read
- AC-draft-38e81b-5 — Before the first numbers are started, a number that only the history bears is named
- AC-366 — tessr init asks on a terminal: each drafted line is a default the user confirms or changes, every answer is checked where it is given, and the same answers write the same file
- AC-367 — tessr init with no terminal refuses to decide for the user, --plan prints the proposal and the bytes it would write, and --defaults accepts every default
- AC-368 — tessr fix and fix --plan print what they rewrite and a count of what they leave, never the findings
- AC-371 — tessr fix never writes a rewrite onto a removed or retired entry: the finding names the target's state, and fix_plan lists the rewrite unplanned
- AC-372 — A second setup declare before the configuration's first landing adds to the draft, and E-DECLARE-MIXED names a diff that shows the change
- AC-373 — retire --plan previews every form of retirement, its help says so, and E-RETIRE-STATE names both routes as commands that run
- AC-374 — tessr init checks its preconditions before it asks, carries the options it was given into E-INIT-ASK, tells an end of input from no terminal, and its plan never refuses E-INIT-EMPTY
- AC-375 — brief and resolve read a padded id as check does, and an unknown command names the commands within two edits
- AC-376 — A --plan reads the remote without moving a ref, refuses only what its command refuses, and mint --plan previews every registry
- AC-377 — tessr setup agents asks before it adds its block to a file the project holds, and every answer has a written form
- AC-385 — The wording of a refusal says one thing, and names the template, the tree, the list and the column it means
- AC-39 — Error shape
- AC-647 — What git keeps of a stranger's branch is no part of a command, hides no line and stops no check
- AC-219 — The fetch for a number above the Ledger view
- AC-248 — setup detect writes the Document form and the shape through the statement reader
- AC-265 — tessr status prints its head, a padded registries table with titles, and short notices
- AC-268 — A missing or unknown argument is refused naming what the command takes, judged from the parser's declarations
- AC-269 — tessr system engine status reports this clone's engine without starting one
- AC-270 — tessr system engine stop waits for an engine still starting, and names the working tree when none runs
- AC-271 — A door served from a terminal says what it is, Ctrl-C stops it quietly, and every session leaves a log a person can read
- AC-279 — detect reads an excluded file as excluded, and prints a form next only for a Registry the default branch declares
- AC-281 — a count of 1 takes its noun in the singular, in every output
- AC-390 — check counts debt apart from the verdict, check --debt lists each debt finding with its next line, and --json carries debt always
- AC-391 — tessr status shows the debt and how it moved since each file first became debt, derived from the default branch's history and never stored
- AC-394 — tessr init asks, for each folder its declared registries leave with findings, debt, history, exclude or fix, debt by default, and writes each answer one way
- AC-395 — tessr setup declare computes the debt it brings, asks per folder or takes --debt, --history, --exclude and --fix, refuses E-DECLARE-ASK with no terminal, and lands in one commit
- AC-396 — tessr fix rewrites inside a debt file only when a path names it, never inside history, and no next line offers to list a file in citations.debt
- AC-463 — A commit hook that finds no tessr on PATH refuses the commit with a next: that installs it, and every form a build wrote is still recognised
- AC-467 — Every next: line tessr prints follows the grammar
- AC-514 — setup declare writes candidates named on request and where the folder holds another numbering, so a Registry nested in another's folder is declared by commands alone
- AC-519 — Before the first landing every next line ends on tessr init, a declaration's included, and init names the adoption plan while a document of a declared Registry has no number
- AC-539 — A draft departs from its default only on evidence counted in the tree, prints that evidence, and holds in a printed line what falls below the bar
- AC-540 — init proposes the prefix that the corpus's links and dashed tokens bind to a numbered folder, and none on a contradiction
- AC-541 — storage.include makes the listed paths candidates, and the drafts declare a single file cited by section as a document Registry
- AC-542 — A README.md or index.md with labelled sections that another file cites is drafted into include, and one with only one of the two is held
- AC-543 — A paragraph label rule addresses decision paragraphs and moves no other Address, and detection proposes it
