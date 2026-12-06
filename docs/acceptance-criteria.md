# Acceptance criteria

## AC-1 — Strict parse

For each `E-CONFIG-*` class, a fixture with exactly one planted
defect makes `tessr setup validate` exit 1 with that code and the planted location; a fixture
with *k* planted defects reports exactly *k* errors, in a fixed order: file, then dotted key path,
then rule id.

## AC-2 — No warnings

No command's output, on any fixture, contains a diagnostic that is
not an error, notices aside. `tessr status`'s notices, `notice[age]` (AC-166), `notice[links]` (AC-173),
`notice[shape]: <key>: …` (AC-180) and `notice[view]` (AC-216), appear in the output of no other command. The notices
of another command are `notice[draft]` (AC-277), `notice[move]` (AC-28) and `notice[shape]: this change edits …`
(AC-160, a shape edit held for the default branch), printed by `tessr check --tree staged` and the commit hook on a
branch other than the default branch, and by no other command or tree; and `notice[sync]` (AC-288), printed by the
same two on any branch, and by no other command or tree; and `notice[unfinished]` (AC-350), printed by `tessr check` on
the working tree, and by no other tree; and `notice[debt]` (AC-389), printed by `tessr check` and the commit hook on
a tree that has a base, on standard error with the findings, as `notice[unfinished]` is. The two `notice[shape]` forms are told apart by the text after the tag, and
neither command prints the other's. No notice changes an exit code, and every notice but `notice[unfinished]` carries no
error code: `notice[unfinished]` names, by its code, the finding a commit of the same bytes refuses.

## AC-3 — One configuration file

On a fixture whose `.tessera/` holds `registries.toml` alone, at `schema = 11`, declaring `[allocator]`, a directory
registry `adr` whose `[registries.adr.storage]` holds `kind = "directory"`, `path`, `file_name` and `exclude`, a File
registry `notes` whose `storage` table holds `kind = "file"` and `path`, and a `[global]` table with `files`,
`tessr setup validate --worktree` exits 0. Each of these, made alone on that fixture, makes it exit 1 with one error:
- `[registries.notes.storage]` removed: `E-CONFIG-SCHEMA` at `.tessera/registries.toml#registries.notes.storage`;
- `path` written directly under `[registries.notes]`, or a top-level `[storage]` table: `E-CONFIG-SCHEMA` at that
  key, an unknown key;
- `files` removed from `[global]`: `E-CONFIG-SCHEMA` at `.tessera/registries.toml#global.files`;
- `schema = 8`: `E-CONFIG-SCHEMA` at `.tessera/registries.toml#schema`, expecting 14, its `next:` `set schema = 14`, which holds no backtick, as no message, `expected`, `found` or `next:` of `E-CONFIG-SCHEMA` does: a key is written bare, a value that is not a key between double quotes.

## AC-4 — Desired state is the default branch

A Registry declared only in the working tree
or on a feature branch is unknown to `mint` (`E-MINT-REGISTRY`) and accepted by
`validate --worktree`.

## AC-5 — Convergence

From an empty repository holding only the example configuration,
`tessr setup converge` creates exactly the six directories and six counter refs, each ref's
`counter` equal to `counter_start - 1`; a second run's action list is empty. On the same repository before that
run, the lines `tessr setup converge --plan` prints before its `configuration:` line are, in order, the lines
`tessr setup converge` then prints, each `would` read as `did`.

## AC-6 — Never delete

After removing a declared Registry whose counter is past its initial
value, `setup converge` exits 1 with `E-CONVERGE-REMOVED`, and the directory, its files and the
ref are byte-unchanged.

## AC-7 — Determinism

Two clones at different absolute paths, on two machines, converging
the same declaration produce byte-identical results: the same sorted directory listing,
the same counter-ref commit SHAs, and byte-identical `status --json` and
`converge --plan --json` output.

## AC-8 — Atomic mint, two clones

(no retry by the test harness: every call succeeds). Two clones on two branches, each minting 500 entries in
one Registry concurrently against one remote, receive 1 000 distinct numbers; after both
branches merge into the default branch the Registry holds 1 000 files with the ids 1 to 1 000, and the
Ledger's counter is 1 000.

## AC-9 — Atomic mint, one clone

16 concurrent clients minting 100 entries each through one
engine receive 1 600 distinct numbers, with no gap among them.

## AC-10 — False-win guard

Two minters that fetched the same parent push simultaneously:
exactly one reports success and the other retries and receives the next number; and a
minter whose push exits 0 while the read-back remote head is neither its own commit nor a descendant of it
(injected by the test) reports a loss, not a win.

## AC-11 — Regression refused

Force-pushing the Ledger to an ancestor, or deleting it,
makes the next `mint` exit 1 with `E-ALLOC-REGRESSION` naming the last-seen SHA, its `next:` the push `git push
origin <last-seen>:refs/tessera/alloc/<key>` with no `--force`, which then succeeds. When another clone has minted
on the rewound Ledger, so that the remote head carries a commit the last-seen head lacks, the refusal's `next:` is
`tessr ledger reset <key> --plan`, it names no `git push` and no `--force`, and the plan it names lists the numbers both
histories granted; no `next:` of any `E-ALLOC-REGRESSION` contains `--force`.

The High-water mark follows what a command reads, and no command reads behind it. In a clone that
holds the four `remote.origin.fetch` values of AC-320, its mark of `adr` at the head `A`:

- another clone mints, which moves the remote's Ledger to `B`; `git fetch` moves the view to `B` and no mark; `tessr
  sync --plan` then moves no mark; `tessr check`, `tessr status`, `tessr brief` of an id and the commit hook's run each
  leave the mark at `B`;
- the remote's Ledger is then forced back to `A`, and `git fetch` run: the view's ref holds `A` and the mark stays at
  `B`; `tessr status` prints the counter of `B`; `tessr check --tree staged` of a file citing the id `B` granted exits
  0, its stamp's `ledgers` digest the one printed at `B`, and the commit of that file passes the commit hook; the next
  `tessr mint adr "<title>"` exits 1 with `E-ALLOC-REGRESSION`, naming `B` and the push that puts it back, and grants
  no number;
- the same sequence with no command of Tessera's run between the two fetches leaves the mark at `A`, and the mint grants
  on `A`;
- a `git fetch` that read the remote before a mint of this clone pushed, and wrote the view after it: the view's ref
  holds the head before the mint, and `tessr check` of a file citing the id minted exits 0;
- with a `fetch` value under another remote whose destination starts with `refs/tessera/fetched/`, no command moves a
  mark;
- the check a mint's fetch makes reads the refs as fetched: a remote head behind the mark is refused as above, whatever
  the view held before.

## AC-12 — Provisional

With the remote unreachable, `mint` exits 2 without `--provisional`. With `--provisional`, `mint` returns a
Provisional id `<PREFIX>-draft-<clone6>-<k>` in each of three modes: the remote unreachable, the remote reachable,
and Local mode, each in two fixtures: one whose declared Registries are converged, and one whose default branch
declares three Registries and whose remote, or repository in Local mode, holds no ref under `refs/tessera/`. In
each, nothing is granted and no Ledger is created, published or stamped: the set of Ledger, reset and floor refs
(`refs/tessera/alloc/*`, `refs/tessera/reset/*`, `refs/tessera/floor/*`) and each of their values are byte-unchanged
on the remote, and in Local mode in the repository. With the remote reachable, the mint reads the remote first, so
the clone's view of the remote (`refs/tessera/fetched/<remote>/*`, `refs/tessera/fetched-reset/<remote>/*`,
`refs/tessera/fetched-floor/<remote>/*`) and its high-water marks may move to the remote's heads, and only to them;
with the remote unreachable they are byte-unchanged. With the remote reachable and a Ledger the clone saw rewound
on the remote, the mint exits 1 with `E-ALLOC-REGRESSION` and writes no file. A directory Registry's draft is written at `<storage>/<id>.md`,
whatever the file-name template. Without `--provisional`, the same mint with the
remote reachable, and in Local mode, returns a final id.

## AC-13 — Mint output

The Entry file is byte-identical to `# <id> — <title>` followed by one newline, for the returned
id and title; the call never creates a commit on any branch (all branch heads unchanged).

With the counter of `adr` at 2 and an untracked `docs/adr/ADR-3-queue.md` present, `tessr mint adr Queue` exits 1
with `E-MINT-EXISTS` located at that path, its `next:` `if it is a document of yours: tessr adopt
docs/adr/ADR-3-queue.md --plan; if it is not: move it away, then mint again`, and the Ledger head of `adr` is unchanged; `tessr adopt docs/adr/ADR-3-queue.md` then
adopts it as `ADR-3`. When the same file appears only at the number the mint wins (another clone took the number
it expected), the mint exits 1 with `E-MINT-EXISTS`, the number granted, its message saying the file at its path is
now that Entry's document and its `next:` `keep it as ADR-<n>, or move it away and retire ADR-<n>`; `tessr
resolve` reads the Entry bound at that file. No message of either says `gap`.

**With `--also`**, on a remote whose Registry `dec` holds no number, in a clone that does not draft:

- `tessr mint dec "Gamma" --also "Alpha" --also "Beta"` exits 0 and prints `DEC-1`, `DEC-2` and `DEC-3` on three
  lines, in that order, granted to `Gamma`, `Alpha` and `Beta`; the Ledger of `dec` gains one commit, whose `op` is
  `mint 1 Gamma`, `mint 2 Alpha`, `mint 3 Beta`; the batch pushes once and reads that push back once. Its `--json`
  answer is `DEC-1`'s Entry with `also`, the Entries of `DEC-2` and `DEC-3` in order;
- with one of the titles empty, padded with whitespace or holding a newline, the mint exits 1 with `E-MINT-TITLE`;
  with a file at the path the second title's number would take, it exits 1 with `E-MINT-EXISTS` located at that
  path, and a mint of the first title alone then takes `DEC-1`; with `max_entries` lower than the count the batch
  would reach, it exits 1 with `E-MINT-COUNT`; in each case no ref of the remote moves, and the working tree is
  unchanged;
- in a File registry whose rows are keyed by their text, a batch repeating a key exits 1 with `E-MINT-EXISTS` and
  writes no row, and a batch of two keys writes their two rows in the order typed;
- `--plan` with `--also` prints `would mint`, then the bytes, of each title at the numbers it would take, in order,
  and writes nothing; it refuses what the mint refuses;
- queued in one engine between single mints, a batch takes consecutive numbers in the one Ledger commit of the
  group, the mints after it the numbers after it; a batch refused at the grant leaves its numbers to the mints
  queued after it, each judged again on the number it then expects; a batch refused for a repeated row key leaves
  that key to a mint queued after it;
- a clone minting batches of three while another clone mints single titles at the same moment on the same remote
  gets consecutive numbers for each batch, and no number is granted twice;
- under `policy.draft = "all"`, the batch writes each title's file under a Provisional id, the `k` of each one more
  than the last in the order typed, and no ref of the remote is written; a batch with a refused title writes nothing;
- given the Global registry's key, `--also` exits 1 with `E-CLI-USAGE` located at `--also`, with or without
  `--plan`, its `next:` the mint of the first name alone with its options, and nothing is written;
- given a Registry's prefix for its key, the `E-MINT-REGISTRY` refusal's `next:` keeps every `--also` title.

## AC-14 — One engine

Starting a second engine in a clone exits without serving; the CLI
connects to the first. Every CLI command works with no engine running (started on demand).

### AC14a — Build handshake {#a}

With two copies of the package that differ in one
byte: an engine started by copy A, then a request from copy B, is answered by a new engine whose
`engine.json` names B's build; A's engine exited after draining its queue, and a `mint` queued on
it before B's shutdown completed exactly once. `tessr system engine stop` from copy B stops A's engine,
exit 0. An engine that ignores the shutdown makes B fail `E-ENGINE-VERSION`, its `next` the
step that finds the lock's holder, naming no pid (AC-242).

### AC14b — Internal failure phases {#b}

A fault injected in the response's
Coordinate stamp after a `mint` completes answers `E-ENGINE-INTERNAL` whose `found` says the mint
completed and whose `next` says to read the state first, and the Ledger holds the minted number
exactly once; a fault injected inside the operation says the effect may be partial; a fault in a
read says nothing changed.

## AC-15 — Locality

During the full AC-5–AC-13 suite, network connections go only to the
configured remote (verified by a connection trace).

## AC-16 — Install

On a machine with `uv` and Python 3.12+, `uv tool install` from the
repository yields a working `tessr` whose `status` succeeds in a configured repository.

## AC-17 — Dogfooding

Tessera's repository holds `.tessera/registries.toml`, its one configuration file, declaring nine
registries, with the prefixes `AC`, `ADR`, `AUD`, `BASE`, `TERM`, `MEAS`, `RUL`, `TASK` and `UG` (the `spec`
and `design-notes` registries, prefixes `SPEC` and `DN`, are withdrawn). For the three minted directory
registries, `adr` (`docs/adr`), `audit` (`docs/audit`) and `user-guide` (`docs/user-guide/registries`): the
storage names their numbering `file_name`, `{PREFIX}-{n:03}-{title}.md` for `adr`,
`{PREFIX}-{n:03}-{title}/README.md` for `audit` and `{n:03}-{title}.md` for `user-guide`; every name in the
storage directory is an Entry file so named, or, under a template with a directory part, an Entry's folder
holding its `README.md` (the folder's other files are that Entry's own); an Entry file is one
whose locator has an active row in that Registry's Ledger, or to which such a row is followed through an
exact move that `tessr sync` has not recorded yet (the file resolves bound or followed, at its own path,
on the default branch); and the Ledger's counter is ≥ the highest
id among those files. For the three file registries of heading rows, `acceptance`
(`docs/acceptance-criteria.md`), `rulings` (`docs/rulings.md`) and `tasks` (`docs/tasks.md`): the
storage is exactly that one file; every row `## <PREFIX>-<n> — <title>` is an Entry with an active
Ledger row; the rows are in id order; and the Ledger's counter is ≥ the highest row id. (Ledger ids
without a landed file or row are allowed gaps.) The adopted documents of the other registries are
judged by AC-88.

## AC-19 — Local mode

In a repository with no remote, `tessr init --defaults` then 100 mints succeed
with distinct numbers; after a remote is added, `setup converge` publishes each Ledger
unchanged (same commit SHAs) and the next mint uses the remote protocol; a remote holding a
different Ledger for the same Registry makes publishing exit 1 with `E-ALLOC-PUBLISH`. Every commit of this fixture,
the one that sets `allocator.remote` and removes `project.default_branch` included, is made through the commit hook
`tessr init` installed, never with the hook skipped or absent, and passes it.

## AC-20 — Init

From an empty repository, `tessr init --defaults --preset decisions` followed by one
`tessr mint adr "<title>"` produces a valid configuration and one Entry, with no file
written by hand and no commit made by Tessera. `init`
writes only `.tessera/registries.toml` and the two commit hooks (AC-421): after it, `git
for-each-ref refs/tessera` is empty in the repository (and, with a remote, `git ls-remote <remote> 'refs/tessera/*'`
is empty), no storage directory exists that did not exist before, its `--json` response has no
`actions`, and its `next` is `git add .tessera && git commit -m "Declare Tessera registries" && tessr
init` in Local mode (`… && git push <remote> <branch> && tessr init` with a remote, run on the default branch).

`init` drafts a Registry for every folder it recognises. With `tessr init --defaults --preset
decisions`, whose preset declares `adr` at `docs/adr` and `design-notes` at `docs/design-notes`:
- a repository holding `docs/decisions/0001-use-postgres.md` and `docs/adr/0001-record.md`: the written
  `registries.toml` declares `decisions` with prefix `DEC`, title `Decisions`, `counter_start = 1` and a
  `storage` table holding `kind = "directory"`, `path = "docs/decisions"` and the `file_name` detection proposes for
  its file; `--json`'s proposal for `docs/decisions` has `"declared":
  true` and `"drafted": "added"`; `adr` stays at `docs/adr` with no `drafted` key;
- a repository holding `doc/adr/0001-record.md` and no `docs/adr`: `registries.adr.storage.path` is `doc/adr`, and
  its proposal has `"drafted": "moved"` and `"from": "docs/adr"`;
- a repository holding both `adr/0001-a.md` and `docs/adr/0001-b.md`: `registries.adr.storage.path` stays
  `docs/adr`, no other Registry is declared, and the proposal for `adr` has `"declared": false` and
  `"reason": "adr already declared at docs/adr"`;
- in each case the written files pass `tessr setup validate --worktree`, the text output prints one line per
  recognised folder and one per Registry of the preset at a folder that holds no file (AC-299), and the repository's
  refs, directories and files other than `.tessera/` are as before `init`.

## AC-21 — Agents

`tessr setup agents` writes the marked block naming the declared
registries, and a second run leaves every file byte-unchanged.

When the configuration declares a Global registry, the table of the instruction block and of the `tessera` skill
names it in one last row, after every Registry, with its key, prefix, title and each declaring file in the order
declared, and their rules give its mint form `tessr mint <key> "<name>"`, followed by `[--alias <name>]…` exactly
when an aliases column is declared; with none declared, they hold no row and no rule line beyond the registries'.

## AC-22 — Adoption in place

A directory holding `0001-a.md`, `0003-b.md` under a declared
`file_name = "{n:04}-{title}.md"` converges to a Ledger recording `ADR-1` and `ADR-3` with their paths and blob hashes,
the next mint returns `ADR-4`, and `git status` shows no change in the working tree; two
files numbered `0003` make convergence exit 1 with `E-CONVERGE-DUPLICATE`.

## AC-23 — Zero-change adoption

A fixture with `0001-a.md`, `0003-b.md` (`file_name = "{n:04}-{title}.md"`),
`intro.md`, `zeta.md`, `alpha/notes.md`: `tessr adopt docs/adr` records `ADR-1`, `ADR-3`, then
`ADR-4` `alpha/notes.md`, `ADR-5` `intro.md`, `ADR-6` `zeta.md`, in one Ledger commit; the working
tree's file hashes, `git status` and the git index are byte-identical before and after.

An adoption's plan names the numbers it skips (amended on 2026-12-01). `tessr adopt
docs/adr --plan` on that fixture prints, after its `would adopt` lines and before the Registry's `computed against
ledger` line, `would skip ADR-2: tessr mint never grants it; a file that states it is still adopted at it`, and the
apply prints the same line with `skipped` in place of `would skip`; with the Ledger's counter at 11 and a file
`0019-c.md` added, `tessr adopt docs/adr/0019-c.md --plan` prints `would skip ADR-12 to ADR-18: tessr mint never
grants them; a file that states one is still adopted at it`; `--json` lists them under `skipped`, `[{"from": "ADR-2",
"to": "ADR-2"}]` and `[{"from": "ADR-12", "to": "ADR-18"}]`; once `ADR-19` is adopted, a file `0015-d.md` is adopted at
`ADR-15` and the next mint grants `ADR-20`; a plan that skips no number prints no such line.

## AC-24 — Recorded, never recomputed

Adding `aaa.md` later and adopting it yields `ADR-7`; `ADR-1` to `ADR-6`
are unchanged; `adopt --plan` against an unchanged head prints exactly the ids the apply returns.

## AC-25 — Adoption refusals

Each of a symlink, a known path, a taken number, a duplicate number,
a case-colliding pair, an excluded file and a name the template refuses is refused with its own
code (`E-ADOPT-SYMLINK`, `E-ADOPT-KNOWN`, `E-ADOPT-NUMBER-TAKEN`, `E-ADOPT-DUPLICATE`,
`E-ADOPT-CASE`, `E-ADOPT-OUTSIDE`, and `E-FORM-NAME` for `03-x.md`), and the Ledger head is
unchanged.

Each `next:` is true of the file it names. On a Registry `spec` (prefix `SPEC`, `file_name = "{PREFIX}-{n}-{title}.md"`,
`exclude = ["README.md"]`):
- `E-ADOPT-KNOWN` for a file whose Entry is not retired: `nothing to adopt: the file is SPEC-6 at its recorded path; if
  it is another document, rename it and adopt it there: git mv <path> <new name> && tessr adopt <new name> --plan`,
  `<path>` the file it refuses, with `mv` in place of `git mv` for a file the git index does not hold. An untracked file
  written by hand at `docs/spec/SPEC-6-seven.md`, the path another clone's mint of `SPEC-6` records, gets the `mv` form,
  never `nothing to do`. For an Entry followed to the file, `at its recorded path` reads `, followed from <its recorded
  path>`: `nothing to adopt: the file is SPEC-6, followed from docs/spec/six.md; if …`. A row bound to an Entry:
  `nothing to adopt: the row is SPEC-6; if it is another entry, change its key and adopt the row under its new key`;
- `E-ADOPT-KNOWN` for a retired Entry's file at its recorded path: `the file is SPEC-3, retired: to give the document a
  new number, rename it and adopt it under its new name: git mv <path> <new name> && tessr adopt <new name> --plan; then
  land the move, and name its successor: tessr retire SPEC-3 --by <its new id>`. When the Ledger already names a
  successor of `SPEC-3`, the line is `the file is SPEC-3, retired: to give the document a new number, rename it, adopt
  it under its new name and land the move: git mv <path> <new name> && tessr adopt <new name> --plan`. Either line has
  `mv` in place of `git mv` for a file the git index does not hold. A retired row: `the row is SPEC-3, retired: to give
  it a new number, change its key and adopt the row under its new key`;
- `E-ADOPT-NUMBER-TAKEN` for `docs/spec/SPEC-2-second.md`, moved from `docs/spec/SPEC-2-two.md` and edited in one
  step, `SPEC-2` unbound in the tree the adoption judges: `tessr relink SPEC-2 docs/spec/SPEC-2-second.md`. For a
  number whose Entry is bound elsewhere, pending, retired, released or removed, the `next:` stays `rename the file to
  another number, or adopt it without a number in its name`. A row stating the number of an unbound Entry reads the
  same, `tessr relink <id> <file>#<key>`; any other taken row keeps `change the row's id, or adopt it without one`;
- `E-ADOPT-OUTSIDE` for `docs/spec/README.md`, which the declared pattern covers: the message reads `the path is not a
  candidate document (README.md, index.md, template.md and _template.md are never entries)` and the `next:` `rename it,
  then adopt it there: git mv docs/spec/README.md <new path> && tessr adopt <new path> --plan`, as for any of the four
  names below, a pattern or not.

Four names are never a candidate. On a fixture whose Registry `spec` (`file_name =
"{PREFIX}-{n}-{title}.md"`, no `exclude`) holds `SPEC-1`, landed, with `docs/spec/README.md`, `docs/spec/index.md`,
`docs/spec/template.md`, `docs/spec/old/_template.md` and `docs/spec/notes.md` added and staged:
- `tessr check --tree staged` exits 1 with one finding, `E-ENTRY-UNREGISTERED` at `docs/spec/notes.md`; with
  `notes.md` left out, the commit passes the hook, and under `policy.adopt_on_commit = true` the hook adopts none of
  the four;
- `tessr adopt docs/spec --plan` lists none of the four, and `tessr adopt docs/spec/README.md` is refused
  `E-ADOPT-OUTSIDE`, exit 1, writing nothing, its message `the path is not a candidate document (README.md, index.md,
  template.md and _template.md are never entries)` and its `next:` `rename it, then adopt it there: git mv
  docs/spec/README.md <new path> && tessr adopt <new path> --plan`;
- a Citation of an id never allocated written in `docs/spec/README.md` is still refused `E-CITE-UNKNOWN`;
- on a Registry `reviews` whose template is `{PREFIX}-{n:03}-{title}/README.md`, `docs/reviews/REV-002-x/README.md`,
  staged and not adopted, is refused `E-ENTRY-UNREGISTERED` as before, and an adopted one stays bound;
- a `README.md` adopted before this rule, whose name its template does not number, stays bound, and `tessr check`
  gives it no finding for its name;
- with `exclude = ["README.md", "drafts/**"]` declared for `spec` and landed, `tessr adopt docs/spec/README.md` is still
  refused `E-ADOPT-OUTSIDE` with the message that names the four and the `next:` `rename it, then adopt it there: git mv
  docs/spec/README.md <new path> && tessr adopt <new path> --plan`, in place of the excluded file's message this
  criterion gives it above: its `next:` never names the pattern; and that `git mv` to `docs/spec/overview.md`, then
  `tessr adopt docs/spec/overview.md`, adopts it;
- `tessr adopt docs/spec/drafts/x.md`, a file outside the four that the pattern covers, keeps the message
  `(excluded by registries.spec.storage.exclude)` and the `next:` `remove its pattern from
  registries.spec.storage.exclude, and land that change, to adopt it`;
- `tessr init --defaults` and `tessr setup declare docs/spec` on a folder holding a `README.md` write `exclude =
  ["README.md"]` for it and print its line `excluded`, as before.

## AC-26 — State matrix

In committed, staged and working-tree variants: edit in place → bound;
exact `git mv` → bound (followed) at the new path; move and edit in one commit → unbound plus one
unregistered; move then edit in two commits → bound (followed); deletion → unbound; an Entry
minted on another branch → pending; `check --tree staged` exits 1 only for the red rows.

## AC-27 — No inference

A file copied to two new paths with its original deleted, and a file at
95 % similarity, are never followed: unbound in both cases.

## AC-28 — Relink

After a move-and-edit, `relink ADR-5 new.md` makes `ADR-5` bound at `new.md`, and
`resolve ADR-5` returns it; relinking a bound or retired Entry, or onto a bound target,
is refused. A target another Entry holds is refused `E-RELINK-TARGET` with `found` naming that Entry and its state:
`a file of ADR-3 (retired)` for a retired Entry's file at its recorded path, `a file of ADR-4 (bound)` for a bound
one, and `a row of <id> (<state>)` for a row, never `bound to` a retired Entry.

On a fixture whose default branch `main` binds `ADR-5` at `docs/adr/old.md`, cited from `docs/plan.md`, a branch
`refactor` moves and edits it in one commit to `docs/adr/new.md`:
- **In the tree.** `tessr relink ADR-5 docs/adr/new.md` appends exactly `relink\tADR-5\tdocs/adr/new.md` to
  `.tessera/moves` and writes no Ledger: every Ledger head on the remote and in the clone is byte-unchanged, and the
  same apply exits 0 with the remote unreachable. Its text output is `ADR-5\tdocs/adr/new.md\t(was
  docs/adr/old.md)`, then `relink line in .tessera/moves (not committed): stage it with the file`; its JSON answer
  adds `"line"`, the line it appended. Committed on `refactor`, `check --tree HEAD` exits 0 there, with
  `ADR-5` bound at `docs/adr/new.md`. On `main`, unmerged, `check --tree default` in this clone and in another gives
  exactly the findings it gave before the relink, and no `E-CITE-PENDING`.
- **Recorded once landed.** After `refactor` lands on `main`, by a merge commit and in a repeat by a squash,
  `check --tree default` binds `ADR-5` at `docs/adr/new.md` before any Ledger write; `tessr sync` in another clone
  then writes one Ledger commit of `adr`, `op` `relink 5`, the row's locator `new.md`, prints `recorded move ADR-5
  docs/adr/old.md -> docs/adr/new.md`, and lists it as one item of its JSON `"moves"`; a second `tessr sync` writes
  none and prints no such line. Before that sync, `tessr sync --plan` lists `would record move ADR-5 docs/adr/old.md
  -> docs/adr/new.md`, never `nothing to sync`. The sync that records the line deletes it from the working tree, which
  the user commits, prints `deleted relink line ADR-5 docs/adr/new.md (recorded)`, and lists `{"id": "ADR-5",
  "path": "docs/adr/new.md"}` under its JSON `"deleted_lines"`: an applied sync reports every write it made. Its
  plan lists the Ledger records in the order moves, removals, then the lines it would delete, and the applied sync
  prints its `deleted relink line` lines after its recorded moves and removals, in the order the lines sit in the
  moves file.
- **Abandoned.** With `refactor` deleted unmerged, no Ledger ref has moved, and every verdict of `main` equals the one
  before the relink.
- **Squash-proof.** On a branch that moves `docs/adr/old.md` to `docs/adr/new.md` in one commit and edits it in the
  next, `tessr sync --plan` lists `would relink ADR-5 docs/adr/new.md` and `tessr sync` appends that line, printing
  `relinked ADR-5 docs/adr/new.md (line in .tessera/moves)` and listing `{"id": "ADR-5", "path":
  "docs/adr/new.md"}` under its JSON `"relinks"`; the branch
  squash-merged onto `main` binds `ADR-5` at `docs/adr/new.md`. A branch whose move needs no line, or whose moved
  file is the same Entry as its file on `main`, gets none. Squashed without the line, `main` reads `ADR-5` unbound and
  `docs/adr/new.md` unregistered, and `tessr relink ADR-5 docs/adr/new.md` on `main` writes the line whose commit
  binds it.
- **Two branches.** Two branches relinking `ADR-5` to `docs/adr/new.md` and to `docs/adr/other.md`, merged into one
  tree, make `check` exit 1 with two `E-MOVES-CONFLICT`, at `.tessera/moves:<line>:1` of each line, and `ADR-5`
  judged as with neither line; two identical lines count as one. `tessr relink ADR-5 docs/adr/other.md` on a tree
  holding the first line exits 1 with `E-MOVES-CONFLICT` before any write, its `expected` `one path per entry, as
  this relink says docs/adr/other.md`. While the two lines stand, the
  `E-ENTRY-UNREGISTERED` of each relinked file and the `E-ENTRY-UNBOUND` of `ADR-5` give the `next:` of the
  conflict, `keep the one line that says where ADR-5 is: edit or delete the line in .tessera/moves`, and never
  `tessr relink`, which would write a third line.
- **A stale line.** A `relink` line whose Entry is bound at its recorded locator (`docs/adr/old.md` restored), or
  retired, or whose path the tree does not hold, is `E-MOVES-LINE` at its line, and `ADR-5` is judged as without it.
- **Retire.** `tessr retire ADR-5` in a working tree whose moves file relinks `ADR-5` exits 1 with `E-RETIRE-STATE`,
  and no Ledger ref moves; with the line deleted, it retires `ADR-5`.
- **Under the hook.** On `refactor` with the commit hook installed, the staged move-and-edit is refused
  `E-ENTRY-UNREGISTERED` and `E-ENTRY-UNBOUND`, each `next:` naming `tessr relink ADR-5 docs/adr/new.md`; after that
  relink and `git add .tessera/moves`, the commit passes. A row of a text-keyed File registry whose key changed on a
  branch is refused the same way, and `tessr relink RISK-2 docs/risks.md#<new key>` with the moves file staged lets
  the commit pass, while `main`'s verdicts stay those before it.
- **Merged with a merge commit.** On a branch that moves `docs/adr/old.md` in one commit and edits it in the next,
  with no `relink` line: `tessr check --tree staged` exits 0 and prints `tessr: notice[move]: branch refactor moves
  and edits ADR-5: a merge or a squash will not follow it until tessr sync writes its relink line` then `  next: tessr sync`;
  `check` of the merge commit `git merge --no-ff` makes on `main` refuses `ADR-5` `E-ENTRY-UNBOUND`; after `tessr
  sync` on the branch, the notice is gone and the same merge commit binds `ADR-5` at `docs/adr/new.md`. A
  fast-forward needs no line. The notice's `--json` holds a top-level `"branch": "refactor"` beside `"unfollowed":
  [{"id": "ADR-5", "path": "docs/adr/new.md"}]`. An Entry is named when its file at the new path is not the same
  Entry as its file on `main` under the move rule's two forms, canonical and masked: a move whose only other
  change flips line endings or rewrites link destinations gets no notice and no line. Several notices come in the
  order of their Registry's prefix (UTF-8 bytes), then of the number.
- **Left pending by an earlier build.** In a repository whose Ledger records `ADR-5` at `docs/adr/new.md`, a file
  `main` never held (a relink written to the Ledger from a branch since abandoned), `check --tree default` refuses
  each Citation of `ADR-5` `E-CITE-PENDING`, its message naming `docs/adr/new.md` and saying it was minted or
  relinked on a branch that has not landed, its `next:` naming `tessr relink ADR-5 <its file in this tree>`; `tessr
  relink ADR-5 docs/adr/old.md` on `main` exits 0 and appends its line, with which `check` binds `ADR-5` at
  `docs/adr/old.md`, and `tessr sync` records it once the line has landed.
  Before that relink, with `policy.adopt_on_commit = true`, a commit staging `docs/adr/old.md` has it withheld by the
  hook, named as the earlier file of the pending `ADR-5`, no row written, and the check refuses it
  `E-ENTRY-UNREGISTERED` with `next: tessr relink ADR-5 docs/adr/old.md`, never `tessr adopt`; `tessr resolve ADR-5`
  exits 1 with `E-RESOLVE-PENDING`, its `next:` `fetch origin/main, on which it may have landed since this clone last
  fetched it: tessr system fetch; if it has not landed there, merge the branch that holds its document; if this tree
  holds the document under another name: tessr relink ADR-5 <its file in this tree>`. On a File registry in Local
  mode, a row minted on a branch that is then dropped reads `its row docs/tasks.md#JOB-4 is not in this tree`, never
  `its file`, with the same `next:` naming `<its row in this tree>` and no fetch, and after `tessr retire JOB-4` it
  resolves as retired. No `next:` of a pending Entry names `tessr retire`. An Entry pending because it was minted on
  an unmerged branch withholds no candidate.
- **Behind the default branch.** In a clone of a remote whose `main` is one commit behind `origin/main`, the commit
  holding `docs/adr/ADR-6.md`, which another clone minted and landed: before the clone fetches `main`, a Citation of
  `ADR-6` is `E-CITE-PENDING`, its message saying it was minted or relinked on a branch that has not landed on
  `origin/main` as last fetched, its `next:` naming `tessr system fetch`. Once `tessr system fetch` has fetched `main`,
  the Citation's message and `tessr resolve ADR-6`'s say `origin/main holds it, so this tree is behind the default
  branch`, and their whole `next:` is `git merge origin/main`; no output of `check`, `resolve` or `brief` names
  `tessr retire`; that merge, run as written, binds `ADR-6`. In Local mode, a row of a File registry minted on `main`
  after a branch forked from it reads, on that branch, `main holds it, so this tree is behind the default branch`,
  `next: git merge main`. A Citation of a Global entry that `main` declares, on a branch made before the declaration,
  reads the same.
- **Refusals.** `tessr relink ADR-5 docs/adr/new.md` on a bound `ADR-5` exits 1 with `E-RELINK-STATE`, its `next:`
  `relink an entry whose file is gone, or that is pending; to see its state: tessr resolve ADR-5`. A `relink` line naming
  `ADR-99`, never granted, or `FOO-1`, of no declared Registry, is `E-MOVES-LINE` at its line. A `relink` line naming
  an Entry of the Global registry is inert: a Global entry is bound by its names, never by a locator, so the line
  binds nothing, gives no finding and changes no verdict. In a Registry `memos` whose prefix changed from `MEMO` to
  `NOTE`, `tessr relink MEMO-3 docs/memos/q3.md` exits 1 with the former prefix's refusal, its `next:` `MEMO is a
  former prefix of registry memos: tessr relink NOTE-3 docs/memos/q3.md`, the lead AC-282 gives `resolve`'s, then
  the whole command.

## AC-29 — Retire

`retire ADR-6` makes `resolve ADR-6` exit 0 with state retired; the next mint
does not return 6; deleting a file never yields retired.

A retired Entry does not follow a move. `git mv docs/spec/four.md docs/spec/old/four.md`, the file of the retired
`SPEC-3`, byte-unchanged, leaves `SPEC-3` retired, and `check --tree staged` exits 1 with one `E-ENTRY-UNREGISTERED` at
`docs/spec/old/four.md`: its `found` reads `the file of SPEC-3, retired, moved from docs/spec/four.md`, and its `next:`
`a retired entry does not follow a move, so move it back or out of docs/spec: git mv docs/spec/old/four.md
docs/spec/four.md; to give the document a new number instead: tessr adopt docs/spec/old/four.md`. The same move committed as a later step
of the branch, and read in a commit, gives the same finding. The same file moved and edited in one step is no proven
move: its finding is any unregistered candidate's.

That `next:` is the move back alone, the command line `git mv docs/spec/old/four.md
docs/spec/four.md`, which runs as printed and after which `check --tree staged` exits 0; it names no adoption.

## AC-30 — Commit gate

With the hook installed, a staged unregistered file or an unbound Entry
refuses the commit; the same unregistered file in the working tree passes
`check --tree worktree`; with `adopt_on_commit = true` the commit succeeds and the file is in
the Ledger.

With `adopt_on_commit = true`, the hook adopts no candidate an existing Entry may own, and writes no Ledger row for
it. On AC-25's `spec`, with `SPEC-2` at `docs/spec/SPEC-2-two.md` and `SPEC-3` at `docs/spec/four.md`, both landed:
- `git mv docs/spec/four.md docs/spec/fourth.md`, an edit of it and `git add -A`, then `git commit`: the hook's first
  line is `withheld`, a tab, `docs/spec/fourth.md`, a tab and `(spec holds unbound SPEC-3)`, and it exits 0; the
  check exits 1 with `E-ENTRY-UNBOUND` for `SPEC-3` and `E-ENTRY-UNREGISTERED` for `docs/spec/fourth.md`, whose `next:`
  is `if it is that entry: tessr relink SPEC-3 docs/spec/fourth.md; if it is a new document: tessr adopt
  docs/spec/fourth.md`; the Ledger head is unchanged. After that relink, the same commit
  passes and the hook prints `nothing to adopt`;
- the same with `docs/spec/SPEC-2-two.md` moved to `docs/spec/SPEC-2-second.md` and edited: the hook prints the file
  `withheld`, never `E-ADOPT-NUMBER-TAKEN`, and the check's `next:` is `tessr relink SPEC-2 docs/spec/SPEC-2-second.md`;
- with both moves in one commit, and a new file `docs/spec/new.md` beside them, every candidate of `spec` is withheld,
  `docs/spec/new.md` included, each line naming `(spec holds unbound SPEC-2, SPEC-3)`. The `next:` of
  `docs/spec/SPEC-2-second.md`, whose name states an unbound Entry's number, is `tessr relink SPEC-2
  docs/spec/SPEC-2-second.md`; that of `docs/spec/fourth.md` is `if it is one of the unbound entries SPEC-2,
  SPEC-3: tessr relink <its id> docs/spec/fourth.md; if it is a new document: tessr adopt docs/spec/fourth.md`, and `docs/spec/new.md`'s
  reads the same with its own path. With one unbound Entry, a candidate whose name states no number reads `if it
  is that entry: tessr relink <that id> <path>; if it is a new document: tessr adopt <path>`, its id and path written
  in, so a new file committed beside one unbound Entry is never told to relink alone. `tessr relink <id> <path>` alone
  is given only to a candidate whose name states that unbound Entry's number, and `next: tessr adopt <path>` alone
  only in a Registry holding no unbound Entry, or for a candidate whose name states a number that no unbound Entry
  has. A candidate of another Registry in
  the same commit is adopted as before;
- AC-29's move of a retired Entry's file, byte-unchanged: the hook prints `withheld`, `docs/spec/old/four.md` and
  `(the file of SPEC-3, retired, moved from docs/spec/four.md)`, and the check refuses it with AC-29's finding;
  `tessr adopt docs/spec/old/four.md`, run by hand, adopts it under a new number;
- in a shallow clone, every candidate of a Registry holding an Entry whose state or move needs history the clone lacks
  is withheld, its reason `(git cannot prove which entry it is: this clone is shallow)`, and `(git cannot prove which
  entry it is: this repository holds info/grafts)` in a repository holding `info/grafts`; its `--json` item is
  `{"registry", "path", "unproven"}`, `unproven` being `shallow` or `grafts`;
- a renamed row of a File registry, its key changed, is withheld the same way while its old row is unbound: on a
  File registry `chores` (heading rows) whose row `Water the plants`, `CHORE-1`, becomes `Water the plants weekly`, the
  line is `withheld`, `docs/chores.md#water-the-plants-weekly` and `(chores holds unbound CHORE-1)`, and the row's
  `next:` is `if it is that entry: tessr relink CHORE-1 docs/chores.md#water-the-plants-weekly; if it is a new document:
  tessr adopt docs/chores.md#water-the-plants-weekly`, since its key states no number;
- the hook prints its `adopted` lines first, in registry-key order as today, then its `withheld` lines in path order
  (UTF-8 bytes), each path a file's or a row member's `<file>#<key>`. A `withheld` line is the word `withheld`, a tab,
  the path, a tab and the reason in parentheses; every `withheld` line this criterion names reads so. `nothing to adopt` is printed only when it
  adopts nothing and withholds nothing;
- `--json` carries, beside `registries`, `withheld`: one `{"registry", "path", "unbound": [<id>…]}` or `{"registry",
  "path", "retired": <id>, "from": <path>}` per file, in path order, present only when one is withheld.

A candidate in a Registry that holds no unbound Entry keeps `next: tessr adopt <path>`: on the fixture above, a new
file `docs/spec/notes.md`, staged, is refused `E-ENTRY-UNREGISTERED` with that line alone, naming no move, no `tessr
mint` and no `--provisional`.

Each `next:` of this criterion that offers the relink or the adoption reads `if it is that entry:
tessr relink <id> <path>; if it is a new document: tessr adopt <path>` (`if it is one of the unbound entries <ids>:
tessr relink <its id> <path>; if it is a new document: tessr adopt <path>` with several), each of its two actions
after `if`; and `tessr explain E-ENTRY-UNREGISTERED` prints a meaning whose last sentence reads `A file that is no
entry does not belong in the folder: move it out, since a number is given for good.`

The message of an `E-ENTRY-UNREGISTERED` whose `next:` names `tessr adopt`, alone or as the second
action of the choice, ends `; adopting it gives it a number for good` before `; expected`: for `docs/spec/notes.md`,
`the file is a candidate of registry spec and no ledger row resolves to it; adopting it gives it a number for good;
expected every candidate an entry, found an unregistered file.` The message of one whose `next:` is a relink alone,
`tessr sync`, a move back or a fetch holds no such words.

A candidate listed in `citations.debt` is offered the adoption or the exclusion (amended on 2026-12-01). On the fixture above, with `docs/spec/notes.md` listed in `citations.debt` on the Default branch,
`docs/spec/notes.md` staged is refused `E-ENTRY-UNREGISTERED` with `next: if it is a record: tessr adopt
docs/spec/notes.md --plan; if it is not: exclude it in registries.spec.storage.exclude`, its message unchanged, a
line the `next:` grammar's test passes; its first clause, run as printed, plans the adoption; with
`docs/spec/notes.md` also in `registries.spec.storage.exclude`, the file raises nothing; `docs/spec/other.md`,
listed by no list, staged beside it, keeps `next: tessr adopt docs/spec/other.md --plan` alone; the meaning `tessr
explain E-ENTRY-UNREGISTERED` prints is unchanged; the choice beside an unbound Entry keeps its two clauses, the
relink or the adoption.

A candidate that states a pending Entry's id is that Entry's. On a fixture whose Registry
`decisions` (`file_name = "{PREFIX}-{n}-{title}.md"`) holds `DEC-1`, landed, on a branch where `tessr mint decisions
"Shard"` granted `DEC-2` and its file was renamed, before any commit, to `docs/decisions/shard.md`, its first line
still `# DEC-2 — Shard`, and staged:
- `tessr check --tree staged` refuses `docs/decisions/shard.md` `E-ENTRY-UNREGISTERED` with `next: tessr relink DEC-2
  docs/decisions/shard.md` alone, its message holding no word of an adoption;
- that line, run as printed, then the commit of the file with `.tessera/moves`, passes the hook: `DEC-2` is relinked,
  and the Ledger's counter is still 2;
- renamed to `docs/decisions/DEC-2-sharding.md`, its first line removed, its `next:` is `tessr relink DEC-2
  docs/decisions/DEC-2-sharding.md`, never an adoption `E-ADOPT-NUMBER-TAKEN` would refuse;
- `docs/decisions/cache.md`, whose name and first line state no id, staged beside it, keeps `next: tessr adopt
  docs/decisions/cache.md` alone, its message ending `; adopting it gives it a number for good`, with `DEC-2` pending
  and with six entries pending alike; no `next:` of the run offers a relink of an Entry the file does not state;
- `docs/decisions/shard.md` with its first line rewritten `# Shard` keeps `next: tessr adopt docs/decisions/shard.md`
  alone: the residue the decision accepts;
- under `policy.adopt_on_commit = true`, the commit of `shard.md`, its first line `# DEC-2 — Shard`, and `cache.md`:
  the hook prints `adopted`, a space, the id it gives `cache.md`, a tab and its path, then `withheld`, a tab,
  `docs/decisions/shard.md`, a tab and `(the file states DEC-2, pending)`; no Ledger row is written for `shard.md`,
  and `--json` lists it `{"registry", "path", "pending": ["DEC-2"]}`; the check then refuses `shard.md` with the
  relink above;
- the choice between the relink and the adoption is given for an unbound Entry alone, as above.

## AC-31 — Derived index

After deleting `$GIT_DIR/tessera/index/`, every `status`, `resolve` and
`check` answer is byte-identical; across 1 000 file edits, each followed by a `status`, `resolve`
or `check`, no `refs/tessera/*` ref changes; two clones' index files are byte-identical. With
`$GIT_DIR/tessera/index/` copied from a checkout of another pull request, whose recorded commits this checkout does
not hold, `tessr check --tree HEAD` gives, byte for byte and with the same exit code, the answer it gives with no
index, and no `E-GIT`; the index is then rebuilt for this checkout.

## AC-32 — Slug golden

A published fixture of at least 60 headings (every slug and Address rule of the default Document
form, duplicates,
nesting, skipped levels, setext, non-ASCII, rulings A1 to A17) produces, under the default form
options, an Address and range table byte-identical to its published golden files, and every
refusal case it lists exits with the code listed for its form (`E-FORM-ANCHOR` under the default
form, `E-FORM-LABEL` under the declared anchored form); every other declared option value
(`slugs = "unicode"`) has its own golden.

## AC-33 — Rename moves the Address

Renaming `## Decision` to `## Outcome` makes `ADR-3.decision`
exit 1 with `E-RESOLVE-SECTION` and `ADR-3.outcome` resolve.

## AC-34 — Anchor stability

A section `{#d4}` moved under another parent and reworded resolves at
`ADR-3.d4` with its new byte range; its former slug path no longer resolves.

## AC-35 — Rows

Adopting an existing rows file changes no byte; mint appends exactly
`\n## RM-<n> — <title>\n`; reordering rows keeps every row bound; `RM-<n>.status` resolves.

## AC-36 — Migration

With the working-tree `registries.toml` declaring for `adr` (default form
on the default branch) the former `markdown-anchored` form: a heading rule of shape `token`, syntax
`" {{#{label}}}"`, `at = "end"`, `required = true`, and an item rule of shape `token`, syntax
`"{{#{label}}} "`,
`migrate adr --plan` leaves the tree, index and refs unchanged; the apply's `git diff` equals the
plan's diff; a second plan is empty; every nested Citation listed in the plan is rewritten and
resolves afterwards; a cited list position with no item label makes the plan exit 1 with
`E-MIGRATE-ORPHAN` naming the citing site; a second fixture migrating `{#d4}` → `D4.` (a change of
label syntax alone) rewrites every label and no Citation, and every Address resolves to the same range as
before.

## AC-37 — Validators never write

After every read verb and every `--plan` on every fixture, the
working tree, the git index and all refs are byte-unchanged, except the clone's view of the remote (its fetched refs,
the default branch's remote-tracking ref and its high-water marks), which a fetch moves.

## AC-38 — Mapping skill

`setup agents` installs `tessera-map` byte-identically on two machines;
a second run changes nothing.

## AC-39 — Error shape

For each of the error codes of adoption, Entry states, document forms, resolution, migration and the
identity of cited sections listed below, a fixture produces exactly that code, in the one message shape
(`tessr: error[<CODE>]: <location>: <what is wrong>; expected <x>, found <y>.` then
`  next: <the one action that fixes it>`; a `next:` that says something of the command it names says it before
the command, or in the message, never in a gloss after the command, in parentheses or after `#`; a `next:` that starts
with a command is a command line, its commands joined by ` && ` and holding no placeholder, so it runs pasted whole in
bash and zsh; in a `next:` that starts with prose, each command ends its clause or the line, may hold a placeholder
such as `<title>`, and parses in bash and zsh once its placeholders are filled; each `next:` is judged as printed,
every value formatted into it read as the words it holds, never as a placeholder), with its exit
code: exit 1 for `E-ADOPT-OUTSIDE`,
`E-ADOPT-MISSING`, `E-ADOPT-SYMLINK`, `E-ADOPT-KNOWN`, `E-ADOPT-NUMBER-TAKEN`, `E-ADOPT-DUPLICATE`,
`E-ADOPT-CASE`, `E-RELINK-STATE`, `E-RELINK-TARGET`, `E-RETIRE-STATE`, `E-ENTRY-UNBOUND`,
`E-ENTRY-UNREGISTERED`, `E-ENTRY-NAME`, `E-FORM-ANCHOR`, `E-FORM-LABEL`, `E-FORM-ROWS`,
`E-RESOLVE-ADDRESS`, `E-RESOLVE-UNKNOWN`, `E-RESOLVE-SECTION`, `E-RESOLVE-PENDING`, `E-MIGRATE-FORM`,
`E-REWRITE-DIRTY`, `E-MIGRATE-STATE`, `E-MIGRATE-ORPHAN`, `E-CITE-STALE`, `E-CITE-IDENTITY`,
`E-CITE-DROPPED`, `E-RENUMBER-TARGET`, `E-RENUMBER-SOURCE` and `E-CONFIRM-STATE`; exit 2 for `E-RESOLVE-SHALLOW` and
`E-GIT-VERSION`.

Decided, not built: a `next:` is one action. Over every `next:` text the collector of this criterion's
test reads from the package's source, none holds `, or `, `; or `, `; else`, `, else `, `; if `, `; to `, `either` or
`; otherwise`, except a text of a named choice, `E-CITE-IDENTITY`, `E-RETIRE-STATE` for an Entry the Moves file
relinks, `E-INIT-ASK`, `E-AGENTS-ASK` and `E-ENTRY-UNREGISTERED` of a candidate listed in `citations.debt`,
which holds exactly two actions, each after its condition; the judge is proven first on one planted text per pattern, each refused, and on a planted
one-action text, passed. A `next:` whose action is a command that runs as printed is that command line alone.

Every suggestion of a refusal is printed on its own line, `  did you mean:
<item>`. On a fixture where `tessr brief` and `tessr resolve` are each refused with three address suggestions, each
prints three such lines before `next:`, nearest first, each holding one command and nothing after it, its title and
its state on the line under it, after sixteen spaces; no line of any refusal holds two suggested commands; the `suggestions` list of `--json` is unchanged; the MCP door's
error result holds one item a line, each written as its tool call.

## AC-40 — Shallow honesty

In a depth-1 clone, an Entry whose state needs history yields exit 2
with `E-RESOLVE-SHALLOW`, never bound, pending or unbound. This holds for an Entry the Ledger records under the
other storage kind: after a directory Registry `adr` of two entries is relocated to a File registry with heading
rows and the relocation lands, a depth-1 clone of the remote, its Ledgers fetched, before `tessr sync`, answers
`tessr resolve ADR-1` and `tessr brief ADR-1` with exit 2, `E-RESOLVE-SHALLOW`, its `next:` `git fetch --unshallow`; no output names `tessr relink`, and `tessr status adr`
prints neither Entry `unbound`. After `tessr sync` in a full clone, the same depth-1 clone, its Ledgers fetched
again, resolves both, `bound`.

## AC-42 — Template grammar

A fixture holding one template per broken rule of the file-name template grammar is refused with
exactly one `E-CONFIG-SCHEMA` per template, located at its
`registries.<key>.storage.file_name`, its message naming the broken rule. The rules: T1 exactly one number field (`{n}` or `{n:0W}`); T2 at most
one `{title}` and at most one `{PREFIX}`; T3 the number field and `{title}` are never adjacent, and
when `{title}` comes first what separates them is not ASCII digits only; T4 the literal right
after the number field does not begin with a digit; T5 the literals form a relative POSIX path
(no leading `/`, no `\`, no empty, `.` or `..` component); T6 the template ends with `.md`; T7 no
other brace. The three templates `{PREFIX}-{n}.md`, `{n:04}-{title}.md` and
`{n}-{title}/README.md` validate.

## AC-43 — Reversible template

Every name below yields exactly its outcome (prefix `ADR`):

| Template | Numbered | Not numbered | `E-FORM-NAME` | Mint #4, "Use Postgres" |
|---|---|---|---|---|
| `{PREFIX}-{n}.md` | `ADR-12.md` → 12 | `notes.md`, `ADR-x.md` | `ADR-012.md`, `ADR-0.md` | `ADR-4.md` |
| `{n:04}-{title}.md` | `0003-use-postgres.md` → 3; `12345-x.md` → 12345 | `README.md`, `0003-.md` | `03-x.md`, `0000-x.md` | `0004-use-postgres.md` |
| `{n}-{title}/README.md` | `7-auth/README.md` → 7 | `7-auth/notes.md` | `07-auth/README.md` | `4-use-postgres/README.md` |

For every n in 1..100 000 and every heading text of the AC-32 fixture that is a valid mint title
(1–200 characters, no newline, no leading or trailing whitespace), `parse(render(n, t)) = n`; with
`ADR-3` adopted under `{n:04}-{title}.md`, `tessr mint adr "Use Postgres"` writes
`docs/adr/0004-use-postgres.md` holding `# ADR-4 — Use Postgres` and one newline.

### AC43a — Strict T3, NFC slugs {#a}

`{title}0{n}.md` is refused
(`E-CONFIG-SCHEMA`, its message naming T3); `{title}-0{n}.md` and `{title}{PREFIX}{n}.md` validate;
over generated valid templates and n in 1..100 000, `parse(render(n, t)) = n`. Under
`slugs = "unicode"`, the title U+1FC6 renders the slug U+1FC6 (the former order rendered
U+03B7 U+0342), the title `Stra` U+00DF U+0301 `e` renders `strasse` (formerly `strass` U+0301
`e`), and every slug of the AC-32 fixture equals its own NFC and its own slug.

## AC-44 — Default naming, no runtime inference

With no `file_name`, mint writes
`<PREFIX>-<n>.md`. Adding
`notes.md` and `ADR-007.md` to a Registry directory leaves every other file's row of
`tessr setup detect --plan --json` byte-identical; the two added files show as not numbered and
refused (`E-FORM-NAME`) respectively.

## AC-45 — Detect

In a Registry declared without `file_name` whose directory holds `0001-a.md`,
`0002-b.md` and `0010-c.md`, `tessr setup detect --plan` prints a diff adding
`file_name = "{n:04}-{title}.md"` and leaves the working tree, the git index and every ref
byte-unchanged; without `--plan` it writes exactly that diff, creates no commit and changes no
`refs/tessera/*` ref; a second `--plan` prints an empty diff; the output is byte-identical in two
clones at different absolute paths; `tessr init --defaults --preset decisions` with the same three files in
`docs/adr` drafts the same `file_name`. A Registry declaring
`file_name = "{n:04}_{title}.md"` (not a challenger) over `0001_a.md` and `0002_b.md` gets an
empty diff; adding `0003-c.md` still gives an empty diff (no zero-refusal challenger numbers
more than 2 files). Over `adr-001-use-adrs.md`, `adr-002-configuration.md`, `adr-017-simplify.md` and `README.md`, a
Registry of prefix `ADR` is proposed `file_name = "adr-{n:03}-{title}.md"`, numbering the three as `ADR-1`, `ADR-2` and
`ADR-17`; `ADR-001-a.md` and `ADR-002-b.md` are proposed `{PREFIX}-{n:03}-{title}.md`. Neither `--plan` nor the write fetches: with the remote's default branch and the Registry's
Ledger each one commit ahead of what the clone last fetched, every `refs/remotes/*` and `refs/tessera/fetched/*` ref
is byte-unchanged after each.

The coverage is counted by default. On a Registry `rfc` of prefix `RFC` over a folder `text` of 656
files, 645 of them numbered by the proposed template from 1 to 4016, 2 stating one number and 9 whose names state none:

- `tessr setup detect rfc --plan`, `tessr setup declare text --prefix RFC --plan` and `tessr init --plan` print, under
  the template line, `645 numbered, RFC-1 to RFC-4016`, `2 excluded` and `9 not numbered (unregistered until adopted):
  text/3392-x/a.md …`, one line per outcome and none per file; a count of 1 ends at its path, with no ` …`;
- with `--verbose`, each prints in their place the line per file it prints today;
- `duplicate:`, `not proposed:`, `hint:`, `not candidates:`, each `rename:` line, each proposed `exclude` file, the debt
  line and every `next:` are printed with `--verbose` and without it;
- `--json` is byte-identical with `--verbose` and without it;
- the convergence that creates the Ledger prints one line for the numbers the files leave unstated, `skipped <n> numbers
  of RFC in <r> ranges, <first range> …: tessr mint never grants them; a file that states one is still adopted at it`,
  and under `--verbose` today's line per range; a single range keeps today's line.

## AC-46 — Detect proposes both forms

On a fixture holding a folder of decision records named by four digits and a title beside a `README.md`, and a
folder of documents written with numbered sections and `D<n>.` slots, `tessr setup detect --plan` prints a declaration
diff proposing `file_name = "{n:04}-{title}.md"` and `exclude` for the decision records, and a
declared form (heading `number`, item `code`) for the documents written with numbered sections
and `D<n>.` slots; working tree, index and refs are byte-unchanged; the output is byte-identical
in two clones; the write then a second `--plan` gives an empty diff; `tessr init --defaults` on the same
fixture drafts the same declaration.

## AC-47 — Native numbering

Under the `SPEC` registry's declared form (a heading rule of shape `number`, syntax `"{label} "`,
`required = true`, and an item rule of shape `code`, syntax `"{label}. "`, `scope = "parent"`), the
Entry `# Spec 2 — Adoption` / `Intro.` / `## 4 Forms` / `### 4.1 Registry form` / `- D1. Two forms.`
yields exactly the addresses `SPEC-2` (the root), `SPEC-2.4`, `SPEC-2.4.1` and `SPEC-2.4.1.D1`, each
with its range in whole lines (a section from its heading's first line to its last non-blank line
before the next heading of the same or lower level, an item from its marker line to its last
non-blank line, the root the whole file); `SPEC-2.registry-form` (a slug) and `SPEC-2.4.1.1` (a
position) exit 1 with `E-RESOLVE-SECTION`.

## AC-48 — Label conventions

Each team convention below, in a one-entry fixture, resolves at its Address: `### 4.1 Registry
form` (heading, `number`, `"{label} "`) at `SPEC-2.4.1`; `## 4. Forms` (heading, `number`,
`"{label}. "`) at `SPEC-2.4`; `- D4. Ledger is per registry.` (item, `code`, `"{label}. "`) at
`ADR-1.D4`; `## Decision {#d4}` (heading, `token`, `" {{#{label}}}"`, `at = "end"`) at `ADR-1.d4`; a `code` rule with `scope = "entry"` addresses `ADR-1.D4`
wherever the item sits; an item `- Decision. Rationale follows.` under item `code` `"{label}. "`
carries no label (the `code` shape needs digits).

## AC-49 — Label refusals

Each declared-form label refusal (two rules on one node, two nodes with one Address
differing only in case, a missing required label, a label on the root title) exits 1 with
`E-FORM-LABEL` at its `<path>:<line>:<col>`. A missing required label under the rule `token` `" {{#{label}}}"` at
`end` has the `next:` `write the label as " {#<label>}" (token) in this heading`, and no `next:` of any
`E-FORM-LABEL` holds `{{`, `}}` or `{label}`; when the working tree declares that form and the default branch the
default form, the `next:` is the one the paragraph below names for the file's state; with that
working tree also changing another configuration key, or failing `tessr setup validate --worktree`, no `next:` holds
`tessr registry migrate`.

Under a change of Document form, the two refusals of an uncommitted document name the order of
commits that ends them. On a fixture whose Registry `decisions` holds `DEC-1.md` with a `## Decision` heading and
`DEC-2.md`, both committed, the working tree declaring a required heading label for `decisions` and adding `##
Consequences` to `DEC-2.md`, neither change committed:
- `tessr check` gives the `E-FORM-LABEL` of `DEC-1.md`, whose bytes are those of `HEAD`, `next: tessr registry migrate
  decisions`, and the one of `DEC-2.md`, whose bytes differ, `next: commit docs/decisions/DEC-2.md in a commit that
  leaves out .tessera/registries.toml`; the same two lines from the commit hook when both changes are staged;
- no `next:` of the run holds `--plan, which writes`;
- `tessr registry migrate decisions` is refused `E-REWRITE-DIRTY` naming `docs/decisions/DEC-2.md`, exit 1, writing
  nothing, its `next:` `commit those changes in a commit that leaves out .tessera/registries.toml, then run it again:
  tessr registry migrate decisions`;
- a commit of `DEC-2.md` alone, `.tessera/registries.toml` not staged, passes the hook;
- `tessr registry migrate decisions` then writes `## Decision {#decision}` and `## Consequences {#consequences}` and
  appends two `section` lines to `.tessera/moves`;
- the commit of the two documents, `.tessera/moves` and `.tessera/registries.toml` passes the hook;
- on a Registry whose form the Default branch already declares, a new heading with no label keeps `next: write the
  label as " {#<label>}" (token) in this heading`;
- `tessr registry move` refused `E-REWRITE-DIRTY` has `next: commit those changes, then run it again:` then the
  command as it was typed.

## AC-50 — Runtime never infers a Document form

Adding to a default-form Registry a document
written entirely with `## 4.1`-style headings and `D4.` items changes no Address of any other
Entry, and that document's addresses are slugs and positions (a top-level `## 4.1 Registry form`
is `ADR-9.4-1-registry-form`, never `ADR-9.4.1`), until a declared
form lands on the default branch.

## AC-51 — Renumbering is visible

Under the `SPEC` form,
renumbering `### 4.1` to `### 5.1` makes `resolve SPEC-2.4.1` exit 1 with `E-RESOLVE-SECTION` and
`SPEC-2.5.1` resolve; in a second fixture where another section is renumbered into `4.1`,
`resolve SPEC-2.4.1` returns that other section (resolve answers the Address; the judgement of
its citations is AC-55); under the default form, renumbering an ordered list's markers changes no
Address.

## AC-52 — Only cited nodes are judged

In a `SPEC` registry fixture, renaming, renumbering and
rewriting (title and body in one commit) three uncited sections leaves `check --tree staged`
at exit 0; editing only the body of a cited multi-line section, title unchanged, leaves it at
exit 0.

## AC-53 — Meaning by plain blame

A Citation of `SPEC-2.4.1` committed when `4.1` was titled
"Registry form" has that meaning; after a later commit rewrites the citing line (same token),
its meaning is `4.1`'s title at that later commit. Each of these yields the same verdicts and
messages: a `blame.ignoreRevsFile` listing the introducing commit; a
global `blame.ignoreRevsFile` naming a file that does not exist; `diff.algorithm=histogram`;
`diff.indentHeuristic=false`; `blame.showRoot=true`; a `textconv` driver on the citing file; a
replace ref over the introducing commit. Renaming the citing file in a later commit, contents
unchanged, keeps the original introducing commit. After deleting `$GIT_DIR/tessera/index/`,
every verdict and every message is byte-identical.

### AC53a — Incremental equals full {#a}

With the index current at a last-seen
tip L, each of these histories advanced to a tip T yields, at T, attributions and verdicts
byte-identical to a full build after deleting the index: (a) a citing file edited then reverted
by two commits inside L..T; (b) a branch forked before L that keeps a Citation line its mainline
changed before L, merged after L with the branch's version of that line (the fallback: a full re-blame of the
file); (c) a citing file renamed inside L..T; (d) under `--tree staged`, a staged change
adding one Citation line and leaving another unchanged: the added line is attributed to the
Judged tree, the unchanged one to its commit; (e) a tip T on which L is not on the first-parent
chain (a rebase); (f) under `--tree staged` and under `--tree staged --changed`, with L = T =
`HEAD`, a citing file renamed in the index and a line added above its Citation lines: each Citation line keeps the introducing commit it had before the rename, and its verdict, whether
`HEAD`'s record holds every line of `HEAD` (after `check --tree HEAD`, rule 2 answers) or the index was deleted (the
fallback answers, `HEAD`'s attributions restricted to the judged files).

## AC-54 — Renamed in place, Address kept

Changing only the title of cited `### 4.1 Registry form`
to `### 4.1 Naming`, body byte-identical, exits 0, and the index records "Naming" as the
Citation's effective meaning; a second such rename in a later commit exits 0. Under the default
form, an anchored cited heading `## Decision {#d4}` retitled with its body unchanged exits 0.

A Citation of `ADR-3.decision`, written while the heading read `## Decision`, survives an anchor added later: one
commit makes the heading `## Decision {#decision}`, body unchanged, and a later commit retitles it `## The decision
{#decision}`, body unchanged; `check` exits 0 at every commit, `tessr resolve ADR-3.decision` answers the anchored
node, and no message of any commit says the body changed.

## AC-55 — Followed to a new Address

(a) Under the default form, renaming cited `## Decision` to
`## Outcome`, body identical, refuses with `E-CITE-STALE` at the Citation, expected
`ADR-3.outcome`; (b) under `SPEC`, renumbering cited `4.1` to `5.1` unchanged while another
section takes `4.1` refuses with `E-CITE-STALE`, expected `SPEC-2.5.1`. In both, `fix
--plan` prints exactly that rewrite and leaves the tree, index and refs unchanged; `fix`
writes it; `check` then exits 0; a second `--plan` is empty.

## AC-56 — Unprovable change, named choice

Changing title and body of cited `4.1` in one commit,
rewriting a cited one-line item `- D4. …` (its whole content is its title line, so its body is
empty), and swapping two cited sections
while editing both, each refuse with `E-CITE-IDENTITY` at every Citation of the changed node, naming
the old and new titles and both commands. In the swap, only the two
swapped sections refuse `E-CITE-IDENTITY`; a cited `D4` slot left byte-unchanged under a swapped
parent is moved by the exact-match rule (the one node with its unchanged title and body, found at a
new Address) and refused `E-CITE-STALE` with its new Address. `fix confirm SPEC-2.4.1` appends exactly the line
`confirm\tSPEC-2.4.1\tRegistry form\tNaming\t<body>` to `.tessera/moves`, moves no Ledger ref, leaves the git index
byte-unchanged, and `check` of the working tree then exits 0; in a copy of the fixture, `fix renumber SPEC-2.4.1=SPEC-2.7` rewrites
every refused Citation and `check` exits 0. `fix confirm --plan` writes nothing. A Citation added
in the same commit as the change, naming the new `4.1`, is not refused.

## AC-57 — Confirmations outlive history rewrites

A confirmation made on a feature branch for its
re-pointed `4.1` keeps `check --tree default` at exit 0 after the branch is squash-merged, and
after it is rebased then merged. `tessr fix confirm` appends exactly one line `confirm\t<address>\t<from-title>\t<to-title>\t<body>`
to `.tessera/moves`, `<body>` the body hash of the node before the breaking step, and moves no Ledger ref,
with the remote unreachable too; committed with the change, it covers the break in every tree that holds both;
reverted with its commit, the break is `E-CITE-IDENTITY` again. With the working tree relocating a Registry, `fix confirm` judges with that configuration and writes its line, as
`fix renumber` does. Its text is `would append to .tessera/moves: <line>` under `--plan`, and `appended to .tessera/moves:
<line>` then `wrote .tessera/moves (not committed)` when applied; its JSON is `{"plan", "registry", "address",
"lines"}`, with `"configuration"` on a plan. A confirmation whose line would share an Address, title and body with a
`section` or `confirm` line of the file and name another target exits 1 with `E-MOVES-CONFLICT` before any write.
A `confirm` or `section` line whose `<body>` field is empty is `E-MOVES-LINE`: an empty body has a
hash too.

## AC-58 — Refusals of the new verbs

`fix renumber --plan SPEC-2.4.1=SPEC-2.99` (absent) exits 1 with
`E-RENUMBER-TARGET`; `fix renumber --plan SPEC-2.3=SPEC-2.5` with no refused Citation of `SPEC-2.3`
exits 1 with `E-RENUMBER-SOURCE`; `fix renumber --plan SPEC-2.4.1=SPEC-2.4.1`, a pair with no `=`, and two pairs
with one `<from>` each exit 1 with `E-CLI-USAGE`, the first naming `tessr fix confirm SPEC-2.4.1`; `fix confirm` on an
Address that does not resolve, or whose citations all resolve, exits 1 with `E-CONFIRM-STATE`; the Ledger head,
the working tree and the moves file are unchanged in each case. `fix renumber --plan SPEC-2.4.1=SPEC-draft-<a6>-9.1`
with no draft of the working tree stating `SPEC-draft-<a6>-9` exits 1 with `E-RENUMBER-TARGET`, its `found` `no draft
of this tree states it`; `fix renumber --plan SPEC-2.4.1=FOO-1.2`, `FOO` no declared prefix, and
`fix renumber --plan SPEC-2.4.1=not-an-address` each exit 1 with `E-RENUMBER-TARGET`, the first `found` `FOO, a prefix
no registry declares` with `next` `name an address of a declared prefix (SPEC)`, the second `found` `"not-an-address",
no address, no Provisional id and not -`; no operand of any pair makes `fix renumber` exit 2 or answer
`E-ENGINE-INTERNAL`. `fix confirm --plan SPEC-draft-<a6>-1.1`, a draft's Address, exits 1 with `E-CONFIRM-STATE`, never
`E-ENGINE-INTERNAL`, and writes no Ledger commit: a confirmation is recorded in a Ledger by Address, and a Provisional
id names no Entry of it until `sync` grants it. A `draft` line naming a draft whose number `sync` granted before it
stopped (its rename refused `E-SYNC-CONFLICT`, its number kept) is read as written, never through the map, and the
resumed `sync` renames that draft under its kept number and deletes the line.

## AC-59 — Shallow honesty for citations

In a depth-1 clone of AC-56's fixture, the identity judge, run through `tessr fix renumber --plan`,
exits 2 with `E-RESOLVE-SHALLOW` located at each Citation whose blame ends on the boundary, and
`check` exits 2 with `E-CHECK-SHALLOW` before judging, never 0 or 1, with `blame.showRoot` unset and with it `true`, and the `next:` line
`git fetch --unshallow`. In a full clone, a Citation line introduced by the root commit is
judged like any other (not `E-RESOLVE-SHALLOW`); after `git fetch --unshallow` the depth-1 clone
gives the full clone's verdicts; a full clone holding a non-empty `info/grafts` exits 2 with
one `E-RESOLVE-SHALLOW`, located at the grafts file, whose `next:` is `git replace --convert-graft-file`.
With a git older than 2.34.1 first on `PATH`, `check --tree default` on the full clone exits 2
with `E-GIT-VERSION`, never 0 or 1.

## AC-60 — Messages

Every `E-CITE-STALE` and `E-CITE-IDENTITY` message is in the one message shape (as AC-39 states),
located at the Citation, and names the Address, the old title, the new title or the absence of a
node, and the step ("your change" under `--tree staged`, `commit <12 hex> (<author name>)` under
`--tree <rev>`), with its `next:` line: for `E-CITE-STALE`, `tessr fix`; for `E-CITE-IDENTITY`, `if the section moved,
tessr fix renumber --plan <address>=<its new address>`, followed, when a node still holds the Address, by
`; if it is the same section renamed: tessr fix confirm --plan <address>`; the output is byte-identical in two
clones.

## AC-61 — No shared forms

Two registries declaring identical label tables resolve the same
addresses in their own entries; a `registries.toml` holding a top-level `forms` table, or a
Registry key referencing another Registry's form, exits 1 with `E-CONFIG-SCHEMA`.

## AC-62 — File registry configuration

One fixture per rule, each refused with exactly one error at
its location: a `file` storage without `rows` and a `directory` Registry with `rows` (S6); `file_name` on a
`file` storage (S5); `rows.level` on a table form, `key = "id"` without `title_column`, and a
`document` table on a table-row Registry (S9); `rows.syntax` with two `{id}`, and storage kind
`"rows"` (`E-CONFIG-SCHEMA`). A configuration declaring both row forms validates.

## AC-63 — Heading rows

A file holding a preamble, `## RM-1 — A`, `## Unnumbered B` with a `###
Status` subsection, under `on = "heading"`, `level = 2`: adoption records `#RM-1` and
`#unnumbered-b` and changes no byte of the file; reordering the two rows keeps both bound;
`RM-1` and `RM-2.status` resolve; mint appends exactly `\n## RM-<n> — <title>\n`. Under
`level = 3`, `syntax = "{id}: {title}"`, mint appends exactly `\n### RM-<n>: <title>\n`.
A row whose heading is `## [Later][l]` and whose subsection heading
uses `[x][l]`, with `[l]: /url` defined after the last row: the Row key is the slug of the literal
`[Later][l]` and the subsection's slug is that of the literal `[x][l]`; editing the definition
changes no key, no Address and no state; moving the definition inside the row changes both.

## AC-64 — Table rows keyed by id

A file holding `| Id | Title | Status |` with rows `RM-1`, `RM-2`
and one row whose key cell is `Later`, under `on = "table"`, `column = "Id"`, `key = "id"`,
`title_column = "Title"`: adoption records `#RM-1`, `#RM-2`, `#later` and changes no byte; mint
inserts exactly `| RM-<n> | <title> |  |` after the last body row; a title holding `|` is
written `\|` and reads back as the same title.

## AC-65 — A glossary by declaration alone

The published glossary fixture (an opening table
of another shape, three sections of `Term | Meaning | Status` tables, term cells with
`<a id>` anchors, bold and code spans, one escaped `\|`), under `on = "table"`, `column = "Term"`,
`key = "text"`: every term row is a row, keyed by the slug of its plain text, ids assigned in file
order; the opening table yields no row; no byte of the file changes; a row/key/range table is
byte-identical to the fixture's golden.

## AC-66 — Row refusals

Each row-form refusal (a level-1 heading after the first row of a level-2 form,
another Registry's id as a Row key, an empty key cell, two rows with one key) exits 1 with
`E-FORM-ROWS` at its `<path>:<line>:<col>`; adopting the duplicate-key file exits 1 with
`E-ADOPT-DUPLICATE` and leaves the Ledger head unchanged.

## AC-67 — Mint without a row table

Minting into a table-row Registry whose file holds no row table
exits 1 with `E-MINT-NO-TABLE`, and the Ledger head is unchanged (no number allocated).

## AC-68 — The token

A fixture of at least 40 lines covering: `ADR-1` beside `ADR-11`, `XADR-1`,
`ADR-1x`, `adr-1`; a trailing period and a trailing `).`; a code span, a fenced block, an indented
block and a raw HTML block; `ADR-12.md` in prose and in a code span; a Citation in a `.py` file and
in a file excluded by `citations.exclude`. The Citation table (path, line, column, Address) is
byte-identical to its golden; `fix renumber --plan` and `registry migrate --plan` on the same fixture touch
exactly the golden's tokens.

## AC-69 — Dangling refused

In one fixture, staged citations of an id never allocated, of a section
that never existed, of an Entry minted on another branch, and of a Provisional id make `check
--tree staged` exit 1 with exactly `E-CITE-UNKNOWN`, `E-CITE-SECTION`, `E-CITE-PENDING` and
`E-CITE-PROVISIONAL` at their locations, in location order; citations of a retired Entry and of
a bound whole Entry produce no error; under `--tree worktree` the provisional Citation produces
no error while a draft of the working tree states its Provisional id, and `E-CITE-PROVISIONAL` once none does. A stale clone is never told to mint: in a clone of a remote whose fetched
Ledger's counter is 3 while another clone has since been granted 4, the Citation of 4 under `check --tree staged` has
the message `<id> is above this clone's view of the <key> ledger, last fetched at head <12 hex>` and `next: tessr
system fetch && tessr check --tree staged --fetched`; that line, pasted whole, exits as the second `check` does. With
`--fetched`, its message is `<id> was never allocated, though the ledgers were just fetched` and its `next:` is `correct
the id`. The Citation of 2, below the counter, has `next: correct the id`. Each of these, in its first message and
whatever its `next:`, carries one `did you mean: tessr brief <id>` line, its title on the line under it, for each id
of its Registry that resolves or is retired one edit away from the cited number (the candidates of
`E-RESOLVE-UNKNOWN`), nearest first; a number no id is one edit away from carries none. No `next:` of `E-CITE-UNKNOWN` holds `tessr
mint`, `citations.exclude` or `code span`; `tessr explain E-CITE-UNKNOWN` names all three. `resolve` and `brief` of 4
are `E-RESOLVE-UNKNOWN`, with `next: tessr system fetch && tessr resolve <id>` and `tessr system fetch && tessr brief
<id>`. After the fetch, the Citation of 4 is `E-CITE-PENDING`. The output is byte-identical in two runs over the same
tree, ledgers, configuration and flag. A candidate file `docs/adr/ADR-4-x.md`, its number above the fetched counter,
is `E-ENTRY-UNREGISTERED`, its `next:` `tessr system fetch && tessr check --fetched` in the working tree; with
`--fetched`, `ADR-4 was never allocated, though the ledgers were just fetched: claim it: tessr adopt
docs/adr/ADR-4-x.md --plan`.

## AC-70 — One verdict per Citation

Over AC-26's, AC-55's, AC-56's and AC-69's fixtures, no Citation
yields more than one error, and a Citation of an unbound Entry yields none besides that Entry's
`E-ENTRY-UNBOUND`.

## AC-71 — One run, every arm

A commit holding one planted defect per arm (a configuration defect
that leaves the configuration readable, an unbound Entry, an `E-FORM-LABEL`, an unregistered
file, a dangling Citation, an `E-CITE-IDENTITY`) makes `check --tree <rev>` exit 1 with exactly
those six errors, sorted by location then code; a configuration syntax error stops after C1 and
`--json`'s `arms_run` is `["C1"]`, its standard output under `--verbose` then ending with the coordinate line and
`ledgers: none read`, with no `configuration:` line; a clean commit exits 0 and prints only its verdict and its stamp,
which under `--verbose` is one fact per line, each ending in LF with no trailing whitespace:
- `coordinate: commit <40 hex>`, the commit judged;
- `configuration: default branch at <12 hex>`, byte-identical to the line `tessr status` prints in the same clone;
- `ledgers:`, then one line per declared Registry in key order, two spaces, its key, one space and the Ledger head
  `--json`'s `ledgers` names for it; on a fixture declaring `dec` and `spec` the stamp is exactly five lines, the
  last two `  dec <40 hex>` and `  spec <40 hex>`.

`--json` carries the same facts as its `coordinate`, `ledgers` and `configuration` fields, and holds no stamp
text.
In a shallow clone, `check --tree <rev>` of the same commit exits 2 with
`E-CHECK-SHALLOW` as its one error, and a clean commit exits 2 there too.

## AC-72 — `check` never writes

After every `check` variant on every fixture, the working tree,
the git index and every ref are byte-unchanged, except the clone's view of the remote (its fetched refs and its
high-water marks), which the fetch of a number above that view moves.

## AC-73 — Determinism

`check --json` is byte-identical in two clones at different absolute paths,
and after deleting `$GIT_DIR/tessera/index/`.

## AC-74 — `--changed` is the full verdict, restricted

Over a scripted sequence of 30 edits on the
AC-71 fixture, after each edit the errors of `check --changed` equal the full check's errors
located in changed files or citing a node whose bytes changed, byte for byte.

In a clone holding a non-empty `info/grafts`, where an Entry minted with its file never committed is pending: with a
staged file citing that Entry, `check --tree staged --changed` exits 2 with the full check's `E-RESOLVE-SHALLOW` of
the Entry, located at its file, which no staged change touches; with a staged file citing nothing, it exits 0 with no
error.

## AC-75 — The hook judges what the commit records

After `tessr setup hooks`: a commit staging a
dangling Citation is refused with its message; the same Citation unstaged does not refuse a commit
of another file; `git commit -- <clean path>` succeeds while a defective file is staged, and
`git commit -- <defective path>` is refused; a second install changes no byte; an existing foreign
pre-commit hook is kept byte-unchanged and install exits 0, listing it under `foreign` with its `notice[hook]`,
unless one of its lines is exactly `exec tessr system pre-commit` or `tessr system pre-commit || exit $?`, which
install reports `unchanged`; a line running `tessr system pre-commit` in any other form gets the notice that names
that line, and a commit the gate refuses through a recognised hook is refused. The installed script runs `exec tessr system pre-commit` after the guard AC-463 states; `tessr system pre-commit` called from
a foreign hook, as husky or lefthook call it, prints nothing on a passing commit but the lines of a `notice[draft]`
or `notice[move]`, prints `check`'s whole output when it refuses, and exits with the hook's code, byte for byte as
the installed hook does on the same staged trees, with no colour escape even on a terminal.
The hook script is byte-identical with the policy on and off; with
`policy.adopt_on_commit = true` on the default branch, a commit staging an unregistered file
succeeds and the file has a Ledger row (AC-30); with the policy `true` only in the staged
`.tessera/`, the same commit is refused `E-ENTRY-UNREGISTERED` and no Ledger head moves.

With the policy absent, a passing hooked commit prints
no byte from the hook, standard output and standard error alike; a refused one prints `check`'s full output,
its findings, `next:` lines and stamp, byte-identical to `tessr check --tree staged --changed` run by hand on
the same index but for trailing newlines, which become one, and the commit's exit status is `check`'s, 1 for a
finding and 2 when it cannot judge; with the policy `true`, the adoption step's line is printed on a pass and
`check`'s output is not.

## AC-76 — No Ledger, no verdict

In a fresh clone that did not fetch `refs/tessera/alloc/*`,
`check --tree default` exits 2 with `E-CHECK-LEDGER`, never 0 or 1.

## AC-77 — Edit-time budget

On Tessera's repository with its own documentation in its registries (AC-88), `check --tree staged --changed`
after a one-file edit, warm index, takes under 2 s at the 95th percentile over 20 runs on the
reference machine.

## AC-78 — The long brief

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture where the Global entry `LEX-3`, the row of a Global registry declaring the name `Ledger`, cites `ADR-1`
and `ADR-2.d4` and is cited by its name, `Ledger`, from `NOTE-1.2` and from a line of `README.md`, `tessr brief
Ledger` prints bytes equal to its golden, which names the Global entry by its name where it would print its Address
(AC-433): stamp, resolution, node, verbatim text, cites in first-occurrence order, citers grouped and sorted,
coverage. `brief LEX-3` and the name in another case print the same body. The row's text is its own table's header row
and delimiter row, then its line, and no other line (AC-78.b).

### AC78a — A declaration is not a Citation {#a}

On the AC-78 fixture, where every
Entry was written by `mint`, and on its variant whose File registry is a heading-row or id-keyed Registry: no brief lists
its own node under cites, no Entry is its own Citer by its heading, row heading or id key cell
alone, and a retired Entry whose file is still on disk is not its own Citer by its heading; summed over every node of the fixture, the briefs' citers equal the fixture's hand
list of citations without declarations; a
body line of `ADR-1` naming `ADR-1`, and a heading `# ADR-1 — after ADR-2`'s `ADR-2`, stay
citations; `sync` of a provisional Entry and `fix renumber` produce bytes equal to their goldens. In a directory
Registry whose template is `{n:03}-{title}.md`, the file `029-x.md` bound as `ADR-29` and titled `# ADR-029 — X` is
not its own Citer, `check` reports nothing at its line 1, and `tessr fix --plan` prints no rewrite of it; a title
`# ADR-029 — after ADR-007` reports `ADR-007`, `E-CITE-PADDED`, alone; `ADR-029` written in `ADR-30`'s body stays
`E-CITE-PADDED`, with `next: tessr fix`. `ADR-0015` written there, padded to 4 digits where the template pads to 3, is
`E-CITE-WIDTH`: `ADR-0015 reads as ADR-15 but for a padding of 4 digits, where registry adr pads the numbers of its
file names to 3 digits, never those of its ids, so it may cite another numbering of ADR; expected an address without leading zeros, found ADR-0015.`, with `next: if it means ADR-15,
write ADR-15; if it cites another numbering, list its file in citations.exclude, or write it in a code span`;
`tessr fix --plan` prints no rewrite of it, and so is `ADR-05`; written in a YAML file or a markdown file's front
matter, its `next:` reads `if it means ADR-15, write ADR-15; if it cites another numbering, list its file in
citations.exclude: the text is read whole, so no markup exempts a token`; in a registry whose template is `{PREFIX}-{n}.md`,
`ADR-007` is `E-CITE-WIDTH`, its message ending `where registry adr pads no number, …`; in a file `citations.history`
matches, neither is a finding; the title `# ADR-0029 — X` of `ADR-29` declares, as `# ADR-029 — X` does. Under the label rule `"{id}.{label} — "`, the heading `## ADR-6.D1 — Keep`
of `ADR-6` is not a Citation of `ADR-6.D1`, and `brief ADR-6.D1` lists no Citer for it.

### AC78b — A table row printed once {#b}

On a fixture of a File registry of table rows keyed by text, its file holding, in this order, a table that is not a
row table, a row
table whose header row is indented by two spaces, holds emphasis in a header cell and is followed by a delimiter
row with alignment colons, and a second row table with another header and a third column, each row table with a
row whose cells hold emphasis, inline HTML, an escaped `\|` and a code span; and on a copy of that file with CR LF
line endings:
- `tessr brief` of a row of each row table prints under `== text ==` exactly three lines, the header row and the
  delimiter row of that row's own table, then the row's line, each equal byte for byte to the file's line with its
  line ending; no `Header: value` line, and no cell printed twice;
- `--json`: `node.text` equals the file's bytes over the row's byte range and `node.lines` names the row's line
  alone; `node.table_header` is `{"lines": [h, h + 1], "text"}`, `h` the row's own table's header line and
  `text` the file's bytes over lines h and h + 1; the response holds no `node.fields`; `node.table_header` is
  `null` in the brief of an Entry document, a section, a heading row and a retired table row;
- `brief --short` prints the same three lines and carries the same two fields; the MCP `brief` answers
  `node.text` and `node.table_header` equal to `--json`'s;
- a row on the file's last line with no line ending prints its bytes followed by one LF, and a row holding a byte
  sequence that is not valid UTF-8 prints U+FFFD in its place and every other byte as the file's.

## AC-79 — Deterministic and stamped

The brief is byte-identical in two clones at different
absolute paths and after deleting the Derived index; its stamp names `HEAD` and the count of
differing paths, and adds a digest that differs for two different working-tree edits of the same
path. A tracked file replaced by a symbolic link is counted at the blob of its target's text, staged or not, so its
digest is not a deleted path's. An untracked file outside every Registry's storage and outside `.tessera/`, citing the briefed Entry, is
neither counted nor digested: the stamp is the one of the tree without it, and `git add` of that file changes the
count, the digest and the citers together. An untracked draft file in a Registry's storage is counted and
digested, as it is read.

## AC-80 — Coverage

On the AC-78 fixture extended with four case variants of the name `Ledger` (one inside a neighbour node, one in an
excluded file), a 2-hop chain, and an Entry titled as the name, the coverage lines equal the golden; with 60 case
variants the text lists 50 then `and 10 more`, and `--json` lists 60. A line `# ledger, the Ledger`, which also writes
the declared name, is listed under cited by and not among the case variants.

## AC-81 — No guess

An argument that is no Address and no name of the Global registry exits 1 with `E-BRIEF-TERM`, and the output names
the Global registry and its count of bound names and contains no node's text: a suggestion names an Entry by its
Address and title only, a Global entry by its name alone (AC-293), and none is ever resolved; with no Global registry
declared, a non-address argument exits 1 with `E-BRIEF-TERM` stating that none is declared; an Address never allocated
exits 1 with `E-RESOLVE-UNKNOWN`. A refusal may name the nearest addresses to ask for, never their content.

## AC-82 — Brief of a commit

`brief --tree <rev>` stamps `commit <rev>`, and on a clean working tree
at that commit its body equals the worktree brief's.

### AC82a — Retired node {#a}

`brief` of a retired Address prints its node line
with state `retired` and lists every Citer, golden-pinned. Its file still at its recorded path, it prints the file's
text under `== text (retired) ==` and its cites, and `--json` carries `node.text_from` `null`; with the file deleted
in a later commit, it prints the text of the last commit that held it under `== last text, commit <sha12> (retired)
==`, no cites, and `node.text_from` that commit; in a depth-1 clone of that history, it prints `last text: needs
history this shallow clone lacks (git fetch --unshallow)`, no text, and `node.text` `null`. Every row of a File
registry of table rows keyed by text retired, `brief` of each row's Address prints the row's text, marked retired.

## AC-83 — Conformance and thinness

A scripted LSP session over stdio: `initialize` advertises
hover, definition, references, rename with prepare, and completion with trigger characters `-` and
`.`, and names pushed diagnostics under `experimental.tessrDiagnostics` (LSP 3.17 has no capability
for them); for every Citation of the AC-78 fixture, hover's card fields, definition's
location and references' locations equal the corresponding fields of `tessr resolve --json`,
`tessr brief --json` and the Citation table; on a node's own line (a bound Entry's heading, a
retired Entry's heading still on disk) references answer that node, and on
a line holding a Citation the Citation under the cursor answers; on a node's own line, off a
Citation, hover and definition answer `null`.
Definition on a Citation of a retired id whose recorded file is still on disk returns
that file's declaration line (the root title heading line holding its id, which is not line 1 when
text precedes the heading), column 0; for a retired table row still in its file, the row's line; after
the file is moved away from its recorded path or deleted, or the row removed, the same request returns
no location (`null`).

With the working tree's
`.tessera/registries.toml` made unreadable (a syntax error), hover, definition and references still
answer, with the default branch's configuration, and the hover card carries the line
`configuration: default branch (the working tree's .tessera/ is unreadable)`; the server publishes the
`E-CONFIG-SYNTAX` diagnostic on that file; `tessr resolve --tree worktree` refuses `E-CONFIG-SYNTAX`. In Local
mode, with the working tree's `project.default_branch` naming a branch the clone does not hold, the reads answer the
same way, the default branch then
located from the committed `.tessera/` at `HEAD`; the `E-CONFIG-SOURCE` error, located in no file the tree
holds, is shown with `window/showMessage` rather than as a diagnostic, and `tessr resolve --tree worktree`
refuses `E-CONFIG-SOURCE`; with a schema error instead, every read answers and
`E-CONFIG-SCHEMA` is published; with `HEAD`'s committed `.tessera/` unreadable as well, the reads
answer nothing and only the diagnostic is published.

In an Entry document whose title heading is not its first line (an HTML
comment and a blank line before it), references on the title heading line answer the root, and on line 1 answer
nothing; hover and definition answer `null` on both lines; definition on a Citation of that Entry, bound or
retired, opens the title heading line, column 0, so definition equals `tessr resolve --json`'s first line except for
such a root; `includeDeclaration` lists that line first; hover on that Citation gives a card whose line stays
`resolve`'s, 1; the root's definition token (AC-220) lies on that line. Hover, definition and references on a Citation that does not resolve, in a converged clone
and in a clone whose ledgers do not exist yet, answer `null`, and none answers an error response; on a Citation of
a retired id whose declaration site is gone, hover and definition answer `null`. Hover answers on exactly the
citations that hold an AC-217 token. References list their locations by path (UTF-8 bytes), then line, then column,
after the node's own line when `includeDeclaration` asks for it.

`workspace/executeCommand` `tessr.brief` with the arguments `[{"address": <a>}]`, `<a>` an Address or a declared
name, answers, as text, the brief of `<a>` in the window's one candidate clone, as `tessr/terminalLinks` without a
`cwd` reads a line (AC-228); `null` otherwise; with `[<uri>,
<position>]` it answers the brief of the Address or name at that position, `null` where no served clone holds the
document, and at a position with no Address and no name the `E-BRIEF-TERM` refusal as an error response (`-32803`);
any other arguments, `[{"term": <a>}]` among them, are refused InvalidRequest (`-32600`), and any other command
MethodNotFound (`-32601`).


**Every red token says why.** In a clone whose `docs/plan.md` cites `SPEC-1.4.1`, committed and unchanged, after a
`git pull` brings a commit that moves that section: `didOpen` of `docs/plan.md`, with no file of the working tree
changed, publishes for it the `E-CITE-STALE` that `tessr check --tree worktree` reports at that Citation, the same
code, range and message; its semantic token is `refused` exactly when that diagnostic stands at a Citation that opens
nothing, and that diagnostic's range is the token's, so it covers every character the token paints; hover answers no
diagnostic, the card on a Citation that opens and `null` on a token marked `refused`. A finding the
ignore list ignores publishes no diagnostic and marks no token `refused`. Closing the buffer clears its diagnostics.
A file neither open nor changed gets no `publishDiagnostics`.

**A pull with the file open.** With `docs/plan.md` open and unchanged, in a client that declares
`workspace.didChangeWatchedFiles.dynamicRegistration` and `workspace.semanticTokens.refreshSupport`: after
`initialized` the server sends one `client/registerCapability` registering `workspace/didChangeWatchedFiles` with the
one watcher `**/*`; a `git pull` that moves `SPEC-1.4.1`, then the `workspace/didChangeWatchedFiles` the client sends
for the paths it changed, and no `textDocument/*` notification, publishes for `docs/plan.md` the `E-CITE-STALE` above,
then sends `workspace/semanticTokens/refresh`, and the next `semanticTokens/full` marks that token `refused`. An
event whose only path lies under the clone's git directory (`.git/tessera/engine.log`) publishes nothing and sends no
refresh. A client that declares no dynamic registration receives no `client/registerCapability`, and the `client`
line of `lsp.log` ends `working tree not watched`.
## AC-84 — Rename

Renaming declared label `4.1` to `5.1` returns a `WorkspaceEdit` editing the
label and every Citation of `SPEC-2.4.1` and its descendants; the working tree is unchanged until
the edit is applied, after which `check` exits 0; prepare-rename on an Entry id and on a slug
segment returns `E-LSP-RENAME`.

## AC-85 — Completion

After `ADR-` the items are every allocated number ascending, with titles,
retired ones marked; after `ADR-3.` they are the Entry's next segments; a Registry of 250 entries
returns 200 items and `isIncomplete`. A retired item's `detail` is its title followed by ` (retired)`
(each item's `kind`, `labelDetails` and `detail` are AC-442's, in which an item with no title is
detailed by its state alone and no `detail` names a state twice).

## AC-86 — Diagnostics are `check`

Opening a buffer whose unsaved text adds a dangling Citation
publishes one Error diagnostic whose code equals `check --tree worktree`'s error once the buffer is saved and whose
range starts at that error's location and covers the Citation, as AC-224 says; correcting the buffer clears it; no
diagnostic of any other severity is ever published. An unsaved buffer that renames an anchor another file cites
publishes that other file's diagnostic at the Citation, and undoing the rename publishes that file with no
diagnostic.

## AC-87 — Agent plugin

`tessr setup agents` writes the Claude Code plugin files, byte-identically
in two clones; a second run changes nothing; the plugin passes the plugin validation Claude Code
ships, at the Claude Code version installed when the test runs.

The repository-local
marketplace file `setup agents` writes passes `claude plugin validate ./.claude/plugins`; in a scratch
home directory, `claude plugin marketplace add ./.claude/plugins` then `claude plugin install
tessera@tessera-<project.name>` exit 0 and `claude plugin list` shows the plugin enabled; `claude
--plugin-dir .claude/plugins/tessera` loads it for one session; all at the Claude Code version
installed when the test runs.

The marketplace file carries a byte-determined
`description`, and `claude plugin validate --strict ./.claude/plugins` passes, as the plugin's own
`--strict` validation does.

The test validates the Claude Code version
installed at each run and fails only when a validation fails. The last version a green run validated
is recorded in the committed `tests/fixtures/validated-claude-code-version.json`; a green run at another version passes
and prints one loud drift line naming both versions and asking for the record to be refreshed.

## AC-88 — Dogfooding complete

On Tessera's default branch, with its own documentation in its registries: every specification,
design note, ADR, user-guide Entry, measurement document, baseline document and audit document resolves by path to an Entry id, and a Ledger row of those registries whose Entry is
pending on the default branch (minted or adopted, its locator never in the branch's history: work another
branch has not landed yet) is no document of the branch and is not judged, while a row in any other state
that does not resolve bound at its path is red (a Citation of a pending Entry is still refused by `tessr check --tree
default`, below); every
acceptance criterion is a row `## AC-<n> — <title>` of `docs/acceptance-criteria.md`, its text
stands alone (it cites no Address of the ADR, user-guide, measurement, baseline, rulings or tasks
registries, only names of the Global registry and other criteria; a mention inside a code span or a fenced block is
not a Citation, by tessr's Citation rule), and exactly one criteria-list item (`- AC-<n> — `) under
`docs/adr/` or `docs/user-guide/registries/` cites it, sub-criteria included; `tessr check --tree default` exits 0; `tessr brief registry` exits 0 through the
Global registry.

## AC-89 — Migration findings published

The measurement document of the documentation migration lists every place the
registries did not fit while Tessera's own documentation moved into its registries, each with its disposition (fixed in the tool, with the commit;
or a stated limit).

## AC-93 — Thin door

`tessr system mcp` imports no module outside those the CLI and the LSP door import
(the LSP door's import test's method); over a scripted session calling each tool once, the engine receives
exactly one request per tool call, to its endpoint (`resolve` → `POST /v1/resolve`, `cites` →
`POST /v1/cites`, `citers` → `POST /v1/citers`, `brief` → `POST /v1/brief`, `check` → `POST
/v1/check`). `initialize` answers the pinned revision, capabilities `tools` only, and the fixed
`instructions`; `tools/list` returns exactly the five tools in that order, `resolve`, `cites`,
`citers`, `brief`, `check`, with their schemas and the four annotations (`readOnlyHint: true`,
`destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`).

In a modern session
(`2026-07-28`), `server/discover` answers `supportedVersions` `["2026-07-28", "2025-11-25",
"2025-06-18"]`, capabilities `tools` only, the fixed `instructions` and the `serverInfo` `_meta` key;
`tools/list` returns the same five tools with `resultType: "complete"`. In a legacy session,
`initialize` answers the client's requested revision when it is `2025-11-25` or `2025-06-18`, else
`2025-11-25`. In both, the engine receives exactly one request to the tool's endpoint per tool call; in the modern era each `tools/list` and `tools/call` is also preceded by its own admission. An unversioned `ping` before `initialize` is answered with an empty result and does not fix the era.

A modern `tools/list` result
carries `"ttlMs": 3600000` and `"cacheScope": "private"`; a modern `ping` answers `-32601`.

## AC-94 — The engine's answer, verbatim

On the AC-78 fixture, for every tool and every Address of
the fixture, the tool result's single text item equals, byte for byte, the canonical JSON of the
engine's response to the same request with the same bounds; with bounds large enough to cut
nothing, that response equals the CLI's `--json` output for the same verb plus a `bounds` object
whose `truncated` is `[]`.

## AC-95 — The count bound

On a fixture where one Address has 250 citers, with `max_results = 100`:
`citers` returns the first 100 in canonical order and a Truncation record `{"field": "citers",
"total": 250, "offset": 0, "returned": 100, "next_offset": 100}`; offset 200 returns 50 items and
no record for `citers`; the 250 items read over offsets 0, 100, 200 equal the unbounded list.
On a Global entry with 250 case variants, `brief` returns 100 of them under `coverage.case_variants` and a
Truncation record `{"field": "coverage.case_variants", "total": 250, "offset": 0, "returned": 100, "next_offset":
100}`; `brief` with `list` = `"coverage.case_variants"` and `offset` 100, then 200, returns the brief's coordinate and
node line and that list alone, and the 250 items read so equal the unbounded list; `coverage.equal_titles` is read the
same way. `brief` with `offset` and no `list`, or `list` with `short` true, is a tool result with
`isError: true`, `E-CLI-USAGE` at `brief.offset` or `brief.list`, and sends nothing to the engine.

## AC-96 — The size bound

For `max_bytes` in {4 096, 65 536, 1 048 576}, the response body is at most `max_bytes` bytes, or
the request is refused `E-MCP-BOUND`: through the MCP door, for every tool on six fixtures (the AC-78
brief fixture and its extended form, the AC-68 citation-token fixture, a fixture whose entries cite
one another, the 300 KiB text fixture and a fixture whose Global entry has 1 200 case variants), and through the engine
API for every bounded endpoint on the AC-78 extended fixture and a fixture with many citers, at
`max_results` 1, 100 and 1 000. These fixtures exercise every bounded field of every
endpoint.
- A brief of an Entry document whose text is 300 KiB, at 65 536 bytes: the response holds the node's
  cites and citers in full, `node.text` cut after a whole line, and a record `{"field":
  "node.text", "total_bytes": ..., "returned_bytes": ...}` whose values equal the measured byte
  lengths.
- A brief of a Global entry with 1 200 case variants, at 16 384 bytes: `coverage.case_variants` is cut, and its
  record's `total`, `returned` and `next_offset` equal the measured counts.
- In both, the kept units are a greedy fill in fill order (units added one by one while the whole
  response stays within the bound): adding the next unit in fill order exceeds the bound.
- A table row is not bounded: a row whose line (`node.text`) and table header (`node.table_header`) make the
  emptied response exceed the bound is refused `E-MCP-BOUND`, naming its size, and no response holds a table row's
  `node.text` cut or emptied.

## AC-97 — Bounds configuration

`max_results` 0 and 1 001, `max_bytes` 4 095 and 1 048 577, an
unknown key in `[mcp]`, a duplicate client name and a client name holding a space are each refused
`E-CONFIG-SCHEMA` at their key; absent keys give 100 and 48 000. A row of a File registry keyed by text whose
key cell is 5 000 bytes, briefed by its Address at `max_bytes = 4 096`, refuses `E-MCP-BOUND`.

`max_calls_per_minute` 0 and 6 001, and
a non-integer value, are each refused `E-CONFIG-SCHEMA` at their key; absent, it gives the default
gate G9 published; a configuration declaring none of the `[mcp]` keys is byte-for-byte valid under
the build before and after the key (schema 5, no bump).

## AC-98 — The allowlist

With `clients = ["claude-code"]` on the default branch: a door launched `tessr system mcp --client
claude-code` is served; one launched `--client other` receives a JSON-RPC error to `initialize`
carrying `E-MCP-CLIENT` and the server exits 1 without answering any tool; with no `[mcp]` table,
every client is refused, each refusal located at `.tessera/registries.toml#mcp.clients`, as every location in the
configuration file is written; a name added only in the working tree or on a feature branch is refused;
after the name is removed on the default branch and the clone fetches, the next tool call of an open
session answers `E-MCP-CLIENT`.

The name is the launch
argument in both protocol eras, never `clientInfo`:
- a door launched `--client claude-code` whose legacy `initialize` carries `clientInfo.name = "other"`
  is served; one launched `--client other` whose `clientInfo.name` is `"claude-code"` is refused
  `E-MCP-CLIENT`;
- in a modern session, every `tools/list` and `tools/call` is admitted on the launch name, with or
  without `io.modelcontextprotocol/clientInfo`, and a launch name not in `clients` refuses the first
  gated request (`tools/call`: `isError: true`; `tools/list`: `-31000`) and exits 0;
- a door launched without `--client`, or with `--client "a b"`, exits 1 before reading its input,
  writes nothing to its standard output, and prints `E-MCP-LAUNCH` on its standard error.

## AC-99 — The kill switch

With two open MCP sessions and one LSP session on one engine: `tessr system mcp
close` exits 0; the next tool call of each MCP session answers `isError: true` with `E-MCP-CLOSED`
and its server process exits 0 within 1 s of that reply; a tool call that was running when the
switch was thrown (held by an injected delay) answers `E-MCP-CLOSED`, never data; meanwhile `tessr
brief`, `tessr check` and an LSP hover succeed, served by the same engine pid; after an engine
restart the door is still closed and a new `tessr system mcp` refuses `initialize`; after `tessr system mcp open`
a new session is served.

A modern session
behaves as the legacy one after `tessr system mcp close`: the next `tools/call` answers `isError: true` with
`E-MCP-CLOSED` and the process exits 0 within 1 s; a `tools/list` refused at a closed door is
JSON-RPC error `-31000` carrying the diagnostic. A modern door started while the door is closed
answers `server/discover`, refuses its first `tools/list` or `tools/call` with `E-MCP-CLOSED`, and
exits 0; the legacy `initialize` refusal keeps exit 1.

## AC-100 — Read-only

The engine's endpoint table declares the MCP door's endpoints as eleven rows, each a read whatever its body:
`GET /v1/status`, `GET /v1/kinds`, `POST /v1/list`, `POST /v1/validate`, `POST /v1/resolve`, `POST /v1/cites`,
`POST /v1/citers`, `POST /v1/brief`, `POST /v1/check`, `GET /v1/door` and `POST /v1/door/admit`. A request carrying
`X-Tessera-Door: mcp` to any other method and path is refused `E-MCP-READONLY`, whatever its body, and queues nothing:
each other row of the table, and a path the engine does not serve. After those refusals, and after a scripted session
calling every tool, the working tree, the git index, every ref and the runtime state are byte-unchanged.

## AC-101 — Determinism

A scripted MCP session's transcript (every byte the server writes) is
identical in two clones at different absolute paths, and after deleting the Derived index.

The same holds for a
scripted modern session (`server/discover`, `tools/list`, every tool) and for a scripted legacy
session, each compared with its own golden.

## AC-102 — Errors

A tool call the engine refuses (an Address never allocated) is a result with
`isError: true` whose text is the diagnostic in the one message shape; an unknown tool and a call
missing `address` are JSON-RPC errors `-32602`.

In both eras, a call
missing `address`, or with an input failing its schema, is a tool result with `isError: true` whose
text is `E-CLI-USAGE` naming the property (no longer `-32602`); an unknown tool stays `-32602`.

## AC-103 — The rows of a reset

A directory Registry under `{n:04}-{title}.md` holding `0001-a.md`
to `0005-e.md` (numbered), three unnumbered files adopted as 6–8, and Entry 3 retired, counter 8:
`ledger reset --plan` lists 1, 2, 4, 5 kept, 3 retired, 6–8 released `unnumbered`; after the apply, E's
rows are exactly those, its counter is 8, its epoch 1, its parent the former head, and
`refs/tessera/reset/<registry>/1` points at E; the next mint returns 9; adopting the three files
gives 10–12; a numbered adoption of a file named `0007-x.md` is refused `E-ADOPT-NUMBER-TAKEN`;
`relink` of 6 is refused `E-RELINK-STATE`; a staged Citation of Entry 6 is refused
`E-CITE-RELEASED` naming epoch 1 and the file's path, and `resolve` of it `E-RESOLVE-RELEASED`. A
File registry keyed by text (the AC-65 glossary) releases every row; one keyed by id keeps every
numbered row.

## AC-104 — Previewed: `--plan` writes nothing

After `ledger reset --plan` on every AC-103–AC-109 fixture, in
remote and Local mode, the working tree, the git index, every ref (local and remote) and the files
under `$GIT_DIR/tessera/` are byte-unchanged; the plan's text and JSON equal their goldens; two
clones with the same refs and high-water marks print the same plan and digest. The plan's fetch
passes `--no-auto-maintenance`, `--no-write-fetch-head` and `--refmap=`: in a clone with `gc.auto=1` and more
loose objects than that, no file under `$GIT_DIR` outside `objects/` is added, removed or changed
by `--plan`.
With `remote.origin.fetch = +refs/tessera/*:refs/remotes/origin/tessera/*` configured, `--plan` moves no ref.

## AC-105 — Never twice, with a concurrent writer

Clone B mints between clone A's `--plan` and its
apply: A's apply exits 1 `E-RESET-MOVED`, and the remote Ledger and reset refs are B's; two clones
applying a reset planned on one head concurrently: exactly one succeeds, the other exits 1
`E-RESET-MOVED`, and exactly one `refs/tessera/reset/<registry>/1` exists. Each apply's verdict
equals what `ls-remote` shows after both exit: the winner's two refs at its E, the loser's
neither, whatever the loser's push report printed.

## AC-106 — Never twice across clones, after a lost history

Clones A and B have seen a Ledger at
counter 20; the remote ref is deleted; fresh clone C converges a new Ledger and mints 3 entries;
A's mint refuses `E-ALLOC-REGRESSION`; A runs `ledger reset` (parents: the remote head, then A's
last-seen head); afterwards A, B and C each mint 50 entries concurrently and receive 150 distinct
numbers, all above 20; no number at most 20 receives a new binding in any Ledger commit after E; a
clone D whose last-seen head is a third history refuses `E-ALLOC-REGRESSION` until `reset
--include <D's head>`, after which D mints above every number of the three histories. Numbers that
C granted on a locator the old history granted differently are `released` and listed *granted
twice before this reset*.

## AC-107 — The witnesses

A branch tip holding `ADR-30.md` while every reachable Ledger is at
counter 20 gives F = 30 and the next mint 31; `--floor 40` gives F = 40; `--floor 10` leaves F at
30; a high-water mark naming a commit removed from the object database refuses `E-RESET-HISTORY`
with the commit's SHA, and with `--unknown released` every number up to F without a row is
`released` with an empty locator.

## AC-108 — Atomic refs

With the push of `refs/tessera/reset/<registry>/<k>` made to fail on the
remote by a per-ref `update` hook refusing it (a `pre-receive` refusal blocks a push whole with or
without `--atomic`, so it cannot show atomicity), neither ref moves (read by `ls-remote`)
and the apply exits non-zero; in Local mode, an injected failure of the update transaction moves
neither ref. **The apply judges its push by exit code and read-back**: with the push's
report made to list the reset ref as updated while the push exits non-zero and the remote holds
neither ref (GitHub's report of a lost atomic push), the apply reports that nothing
landed and exits non-zero; its output and JSON name no ref as moved that `ls-remote` does not show.

## AC-109 — Local mode

In a repository with no remote, AC-103's sequence holds with local refs; after
a remote is added, `setup converge` publishes the Ledger and the reset ref unchanged (same SHAs).

## AC-110 — Confirmed

The apply without `--confirm`, with `--confirm` naming another Registry, with
no `--digest`, and with a digest from a plan computed before a concurrent mint each exit 1
(`E-RESET-CONFIRM`, `E-RESET-CONFIRM`, `E-RESET-CONFIRM`, `E-RESET-MOVED`) with every ref
unchanged; at an interactive prompt, a typed line other than the Registry key aborts with
`E-RESET-CONFIRM`; a direct `POST /v1/reset` without `confirm` or `digest` is refused by the engine
with the same codes; a Registry with nothing to reset refuses `E-RESET-CONFIRM` and writes nothing.

## AC-111 — Explicit

Running every other verb of the CLI (each with and without `--plan` where it
has one), the commit hook with `policy.adopt_on_commit` on and off, a scripted LSP session and a
scripted MCP session over the AC-103 and AC-106 fixtures creates no Ledger commit whose `op` begins
with `reset` and no ref under `refs/tessera/reset/`.

## AC-112 — Agents

`tessr setup agents` writes the plugin's MCP server declaration, the
instruction block's red-button line and the `[mcp]` table of AC-296 byte-identically in two clones, and a second run
changes no byte.

The plugin's MCP server declaration launches
`tessr system mcp --client claude-code`, and the `[mcp]` table `setup agents` writes lists `claude-code`, so the
door the plugin starts is admitted once the commit its `next:` names lands.

`setup agents` also writes
`.claude/plugins/.claude-plugin/marketplace.json` byte-identically in two clones, and prints, verbatim
with the repository's names, the one-session command `claude --plugin-dir .claude/plugins/tessera`
and the two install commands; a second run changes no byte.

`setup agents` writes `llms.txt` at the repository root, byte-identically in
two clones: absent, as `# <project.name>`, a blank line and the marked block naming every declared Registry in
key order with its title, storage path, prefix and key; present with the markers, only the text between them
changes, with no question asked; present without them, the block is appended and every earlier byte kept, on the
answer `--edit llms.txt` or a yes at a terminal, and the file is left byte-unchanged on `--leave llms.txt`; a second
run changes no byte;
the registries named are exactly those of the instruction block. A declared Global registry is named on one last
line, after every Registry, linking its first declaring file, with its key, prefix and mint form as the instruction
block gives them.

## AC-113 — The gate

In this repository's own workflow (`uses: ./`), on pull requests: one adding a
dangling Citation (committed with `--no-verify`) fails the job with exit 1 and the
`E-CITE-UNKNOWN` line in the log; a clean one passes; one citing a section removed on the base after
the branch forked, which passes on the head alone and on the base alone, fails with the Citation's
verdict (the merge commit is judged); a push to the
default branch is judged the same way.

A Citation of an Entry retired on the base resolves in every tree, so a pull request holding
one passes, rightly, and no test can make it fail. The merge-only defect is a section removed or renamed on the base, which is
what the live run proves.

## AC-114 — Full history

The same workflow with `fetch-depth: 1` fails with exit 2 and
`E-CHECK-SHALLOW` on a pull request whose citations need no history, as on one whose citations do;
locally, `check` in a shallow clone exits 2 `E-CHECK-SHALLOW` for `--tree` `default`, `worktree`,
`staged` and a revision, and `resolve` keeps its own `E-RESOLVE-SHALLOW` rule.

## AC-115 — Ledgers and permissions

The job runs with `permissions: contents: read`; after it, the
runner's clone holds `refs/tessera/fetched/<remote>/*` for every declared Registry, and the remote's
refs are unchanged (the Action never pushes); with the Ledger step removed, the job fails exit 2
`E-CHECK-LEDGER`; with `allocator.remote = "team"` declared and the input `remote: team`, the job
judges as with `origin`. In a checkout made by `git init`, `git remote add origin` and `git fetch`, which records no
`refs/remotes/origin/HEAD`, the job judges as in a clone, with the input `remote` left to `origin` and with
`remote: team`; on a pull request whose `.tessera/registries.toml` names a `project.default_branch`, which remote mode
refuses, the job fails with `E-CONFIG-SCHEMA`. In a checkout made by `git init`, `git remote
add origin` and `git fetch --depth 1 origin +refs/pull/1/merge:refs/remotes/pull/1/merge`, which holds no other
ref, the Remote and Ledger steps exit 0 and `tessr check` runs, exiting 2 with `E-CHECK-SHALLOW` as it does in a
clone of depth 1, with the input `remote` left to `origin` and with `remote: team`. With a bare remote whose HEAD is detached, and with one whose HEAD names a branch it does not hold,
the Remote step exits non-zero, its output naming the remote, and `tessr check` does not run, with `origin` and
with `remote: team`.

## AC-116 — One build

The log prints a build digest equal to the digest of the `tessr` package at the
Action's ref; the engine is stopped at the end of the job whether the check passed or failed.

## AC-117 — Platforms

With a Python older than 3.12 the Action fails before installing, naming the version found. The Action runs on Windows
runners (AC-192).

## AC-119 — Judging a schema bump

Decided by the Founder, 2026-10-26.

In a repository whose default branch's configuration is of schema N, with a tool that reads schema
N + 1 only, every bump below is staged on a default branch whose configuration declares `[identity] baseline` at
its tip, reached from it by configuration-only commits (AC-125), so no Citation written before the bump is
`E-CITE-HISTORY`:
- a staged tree whose `.tessera/` is the same configuration at schema N + 1 makes `check --tree
  staged` judge C2–C4 with the staged configuration and exit by its verdicts alone (0 on a clean
  tree, 1 on a planted dangling Citation, reported once); its configuration line reads `configuration:
  staged (default branch at schema N, this tool reads schema N + 1)`; the same holds for `--tree
  worktree` and `--tree <rev>` of a commit holding that configuration;
- once that configuration is on the default branch, the same check's stamp is byte-identical to
  the stamp of a check judging with the Desired state, its configuration line naming the default branch's commit
  with no schema clause;
- a staged tree at schema N + 1 that also adds a Registry, or changes `citations.exclude`, or changes
  a Registry's Document form, is refused `E-CHECK-BUMP`, exit 1, located at
  `.tessera/registries.toml`, one error per run, and C2–C4 do not run;
- `check --tree default` with that tool exits as C1 does today for an unreadable Desired state.
- With a tool reading schema 7 over a default branch at schema
  6, a staged tree at schema 7 that also declares `citations.history`, a `citations.debt` entry, a `check_links =
  false`, or any
  `[registries.<key>.shape]` table (one holding only `cited_from` included), or a `links.untracked` holding a pattern
  the Desired state's does not, is refused `E-CHECK-BUMP` the same way; `check_links = true`, `citations.history =
  []`, `citations.debt = []` and `links.untracked = []` written out pass, being the defaults, and so does a
  `links.untracked` that only removes patterns, a tightening, and so does a
  `max_age` on a Temporary registry, which changes no verdict of `check`.
- With a tool reading schema 14 over a default branch at schema 13 whose configuration holds `citations.record =
  ["CHANGELOG.md"]`, a staged tree at schema 14 holding `citations.history = ["CHANGELOG.md"]` in its place, and no
  other change, is a bump alone and passes; the same tree with a pattern changed in the rename, or with a
  `citations.debt` entry added, is refused `E-CHECK-BUMP`; and the same tree that still holds `citations.record` is
  refused `E-CONFIG-SCHEMA` at `citations.record`, a key schema 14 does not know.
- In that repository with `tessr setup hooks` run and the
  default branch's `policy.adopt_on_commit = true`, `git commit` of a staged tree holding only the bump exits
  0, the hook's adoption prints nothing on standard output or standard error, writes no
  Ledger ref, and its request, `POST /v1/adopt` with `staged_if_policy` sent alone, answers `{"plan": false,
  "policy": false, "registries": []}`; the same commit with one unregistered Entry file also staged is refused
  by the hook with `E-CHECK-BUMP` before C2, the file being a change to a judged path that the bump's identity
  baseline does not cross, so a bump lands alone, and no Ledger ref moves; with the default branch's
  `.tessera/registries.toml` replaced by bytes that are not TOML, the commit holding the bump is judged as a repair
  is (AC-381), by its own configuration, with `notice[config]` naming `E-CONFIG-SYNTAX` at the default branch's line
  and column, and passes, the hook's adoption reading `policy.adopt_on_commit` from the newest first-parent commit
  whose configuration validated (decided, not built).

## AC-120 — The door's two protocol eras

Decided by the Founder, 2026-10-26.

Over stdio, with the door open and the client admitted:
- a first request carrying `_meta["io.modelcontextprotocol/protocolVersion"] = "2026-07-28"` and
  `…/clientCapabilities` is served as modern, every result carrying `resultType: "complete"`;
- a modern request with version `2099-01-01` answers `-32022` with `data.supported` `["2026-07-28",
  "2025-11-25", "2025-06-18"]` and `data.requested` `"2099-01-01"`; one missing
  `…/clientCapabilities` answers `-32602`;
- a first `initialize` asking `2025-06-18` is answered `2025-06-18`, one asking `2025-11-25` is
  answered `2025-11-25`, one asking `2024-11-05` is answered `2025-11-25`; the process is then legacy;
- after a modern first request, an `initialize` answers `-32600`; after an `initialize`, a request
  carrying a per-request version answers `-32600`; a `tools/list` with no per-request version before
  any `initialize` answers `-32600`;
- a `notifications/cancelled` for a request in flight leaves no reply to it in the transcript;
- `subscriptions/listen` answers `-32601`.

An
unversioned `ping` sent first answers an empty result, and a following `initialize` is then served as
legacy; a `-32022` or `-32602` refusal sent first does not fix the era either.

## AC-121 — The door's rate limit

Decided by the Founder, 2026-10-26.

With `max_calls_per_minute = 5` on the default branch and a test clock the door reads: five
`tools/call` requests within one minute are served; the sixth answers `isError: true` with
`E-MCP-RATE` naming the limit 5 and the whole seconds until the first counted call leaves the window,
and reaches no tool's endpoint (in the modern era it reaches only its own admission; in the
handshake era no engine endpoint); the process keeps serving, and once the window has moved the next call
is served. `server/discover`, `tools/list` and `initialize` are never counted or refused by the
limit. The CLI, the commit hook and the LSP door, run in the same minute on the same engine, are
never limited. Two `tessr system mcp` processes each have their own window. The default, absent the key,
equals the value gate G9 published.

## AC-122 — Ignored findings

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

The ignore list, decided by the Founder, 2026-10-27; which list applies, decided on 2026-10-30.

On a fixture whose default branch holds `.tessera/ignore.toml` with one entry ignoring one
`E-CITE-UNKNOWN` (code, path, Address, count 1, a reason):
- `check --tree default` exits 0, lists the ignored finding with its reason, and `--json` lists it
  under `ignored`, not `errors`;
- a second Citation of the same Address added in the same file makes `check` exit 1 with one
  `E-CITE-UNKNOWN`, the one beyond the count;
- a branch commit that fixes the Citation and removes the entry exits 0 under `check --tree <rev>`; one
  that fixes it and keeps the entry exits 1 with `E-IGNORE-STALE` at the entry's line in its own list, and
  `check --changed` reports no staleness;
- a branch commit that removes the entry and keeps the Citation exits 1 with that `E-CITE-UNKNOWN`;
- on a default branch holding a second unknown Citation and no entry for it: a branch commit whose tree
  differs from the default branch only at `.tessera/ignore.toml`, adding an entry for it, exits 0 and
  `--json` carries `"ignore_list": "tree"`; the same entry added by a commit that also changes another file
  ignores nothing, exits 1, and that finding's `next:` says an item applies only to a finding already on the
  default branch, naming the fix at its line before the change to the list alone; the same entry only
  in the working tree beside an untracked file ignores nothing;
- a list-only commit adding an entry whose finding the tree does not hold exits 1 with `E-IGNORE-STALE`;
- an entry naming an `E-CITE-PADDED` finding by its token as written ignores it;
- an entry naming `E-CHECK-SHALLOW`, one naming `E-FORM-PORTABLE`, an entry without `path`, and an entry
  without `reason` are each refused (`E-IGNORE-CODE`, or `E-CONFIG-SCHEMA` at the key); two entries with one
  code, path and Address are refused `E-IGNORE-DUPLICATE`, and a branch whose list holds a defect is refused
  with it;
- no flag, environment variable or hook option makes `check` exit 0 on a finding no entry ignores.
A staged tree equal to the default branch's commit (`0 paths differ`) is no list-only change: its stamp's configuration
line carries no `; ignore list:` clause, and `--json`'s `ignore_list` is `"intersection"`.

## AC-123 — CI severity

Decided by the Founder, 2026-10-27 (the Action input as recommended).

In this repository's own workflow, on a pull request adding one dangling Citation: with no
`on-findings` input the job fails (exit 1); with `on-findings: report` it passes and the log holds the
finding and the line `tessera: 1 finding reported, not failing (on-findings: report)`; with
`on-findings: report` at `fetch-depth: 1` the job still fails (`E-CHECK-SHALLOW`, exit 2); with
`on-findings: other` it fails before installing, naming `fail` and `report`. With `on-findings: report`, a pull
request whose `.tessera/registries.toml` does not parse fails (`E-CONFIG-SYNTAX`), and so does one that names a
`project.default_branch`, which remote mode refuses (`E-CONFIG-SCHEMA`); neither prints the line
`tessera: … findings reported, not failing (on-findings: report)`. With the finding
ignored on the default branch (`.tessera/ignore.toml`, AC-122), the job passes under `fail`; with a stale entry it
fails under `fail`.


One version names the build: the Action's install step, `tessr system engine status`'s `version`, the engine's and each
door's `start` log line, `engine.json`'s `engine_version`, the API's `engine_version` and the MCP `serverInfo.version`
each print the `version` of the installed package's metadata, the same string. Two installs whose package files are
byte-identical and whose versions differ have two build digests, so a request from the second replaces an engine of
the first, as AC-14.a's copies do. A copy of the package that was never installed, run through `PYTHONPATH`, imports,
and `tessr status` exits 2 with `E-INSTALL` at the package directory, its `next:` naming `pip install`, never a
Python traceback.
## AC-125 — Relocating a Registry's storage

Decided by the Founder, 2026-10-27.

On a fixture whose default branch declares registries `spec` at `spec/` and `baseline` at `baseline/`,
with a `citations.exclude` pattern `baseline/*/raw/**` and a Citation with segments of a `spec` Entry
elsewhere:
- `tessr registry move spec --path docs/spec --plan` lists every `git mv`, the rewrite of `registries.spec.storage.path` and no
  exclude rewrite, and writes nothing; `registry move baseline --path docs/baseline` moves the files,
  rewrites the path and the pattern to `docs/baseline/*/raw/**`, and touches no Ledger ref;
- after both, one commit holding only those changes passes `check --tree staged` with exit 0, its
  configuration line reading `configuration: staged (relocates baseline, spec)`, and the Citation with segments
  keeps its verdict (no `E-CITE-STALE`, no `E-CITE-IDENTITY`); once it is on the default branch,
  `check --tree default` exits 0 with the stamp of a check judging with the Desired state;
- the same commit plus any other configuration change is refused `E-CHECK-RELOCATE`, and C2–C4 do not
  run; a relocation plus a schema bump is refused;
- a relocation that leaves one Entry file behind reports that Entry `E-ENTRY-UNBOUND`;
- **the identity of a cited section crosses the relocation.** A Citation of `SPEC-1.2` written before the relocation,
  when `## 2. Errors` held that Address, is followed across it: after the relocation lands, a commit that moves `## 2.
  Errors` to `## 1. Errors` and gives `## 2.` another title and body makes it `E-CITE-STALE`, expecting `SPEC-1.1`,
  and `tessr fix` rewrites it; with `## 2. Errors` retitled and rewritten in one commit instead, it is
  `E-CITE-IDENTITY`; it never resolves at the section that took the Address. The same holds when the relocation is
  followed by a `section` line of the moves file for the shift, as `tessr fix renumber` with pairs writes.
- **history this build cannot read.** On a fixture whose history holds a commit P declaring `spec` under schema 8,
  whose `docs/specs/SPEC-1.md` holds `## 2. Errors` and whose `NOTES.md` cites `SPEC-1.2`
  in P, then the bump to schema 11, B, then a commit retitling nothing: `check --tree HEAD` exits 1 with
  `E-CITE-HISTORY` at that Citation, its message naming P and B and `at <B12>, SPEC-1.2 holds "Errors"`, its `next`
  `if it meant "Errors": tessr fix confirm SPEC-1.2; else cite the section it meant`, never resolving and never
  `E-CITE-SECTION`; `tessr fix confirm SPEC-1.2` appends `confirm\tSPEC-1.2\tErrors\tErrors\t<body>` to `.tessera/moves`,
  `<body>` the body hash of `## 2. Errors` at B, writes no Ledger commit, and the Citation then resolves; the same line
  with another body covers nothing, and the Citation stays `E-CITE-HISTORY`; with `## 2. Errors` retitled and
  rewritten after B, the confirmed Citation is
  `E-CITE-IDENTITY`; a Citation of `SPEC-1.2` written after B is judged as before; `tessr fix confirm SPEC-1.2 SPEC-1.1`
  appends two lines, in that order, and writes no Ledger commit; `tessr fix confirm SPEC-1.2 SPEC-1.9`, `SPEC-1.9`
  resolving nowhere, exits 1 with `E-CONFIRM-STATE` naming `SPEC-1.9` and leaves the moves file byte-unchanged, and
  `tessr fix confirm SPEC-1.2 SPEC-1.2` exits 1 with `E-CLI-USAGE`; an ignore entry naming `E-CITE-HISTORY` with that
  path and Address ignores it.
- **what a commit declares, for the readable boundary.** With P's `.tessera/registries.toml` declaring this build's
  schema but not parsing as TOML, the Citation is `E-CITE-HISTORY` as above. With it declaring this build's schema and
  breaking only a rule of S1–S14, a `max_age` on a durable Registry (S11), P is readable: the Citation is followed from
  P, never `E-CITE-HISTORY`, and the AC-71 commit, whose configuration is so broken, reports no `E-CITE-HISTORY`. With P
  declaring this build's schema and an `[mcp]` table holding `max_results = 0`, a schema defect in a key no arm after C1 reads,
  P is readable the same way; with P's `[registries.spec.storage]` lacking its `path`, a key the arms read, the
  Citation is `E-CITE-HISTORY`. On a fixture whose first commits hold no
  `.tessera/`, one of which writes `## 2. Errors` in `docs/specs/SPEC-1.md` and `NOTES.md` citing `SPEC-1.2`, then
  the adoption declaring `spec` under schema 11: the Citation, which the adoption commit holds, is followed from that
  commit, resolving while nothing changes and `E-CITE-IDENTITY` once `## 2. Errors` is retitled and rewritten after it,
  never `E-CITE-HISTORY` and
  never resolving at the section that took the Address; retitled and rewritten before the adoption, it resolves; with
  the adoption under schema 8 instead, followed by the bump to schema 11, it is `E-CITE-HISTORY`, the adoption commit
  being older than the readable boundary. In every fixture of this criterion, the adoption commit is the first commit
  whose configuration declares `spec`, whenever its Ledger was created, so a Ledger created after the bump changes no
  verdict above.
- **the boundary is read on the Entry's chain.** With `docs/specs/SPEC-1.md` renamed, bytes unchanged, in a commit
  after B, and `tessr sync` having recorded the move: the Citation of P is `E-CITE-HISTORY` naming B and `at <B12>,
  SPEC-1.2 holds "Errors"`, read at the file's name at B, never `holds no section`. With the rename at B's child
  made with an edit instead, in one step, and relinked: the boundary is that step, R, the message
  `SPEC-1.2 was written at commit <P12>, before commit <R12>, where the history Tessera follows for SPEC-1 starts; at
  <R12>, SPEC-1.2 holds "Errors"`, and the line `tessr fix confirm SPEC-1.2` appends carries the body at R. A Citation
  of `SPEC-1.2` written after B and before R is never `E-CITE-HISTORY`: it resolves while `## 2. Errors` keeps its
  title at R, and is `E-CITE-IDENTITY` once it is retitled there.
- **a boundary in your change.** With the bump from schema 8 to schema 11 staged, not committed, `check --tree
  staged` reports the Citation of P `E-CITE-HISTORY`, its message `SPEC-1.2 was written at commit <P12>; this build
  reads no configuration older than your change; in your change, SPEC-1.2 holds "Errors"`, and `tessr fix confirm
  SPEC-1.2` appends the line whose `<body>` is that of `## 2. Errors` in the working tree.
- **an identity baseline bounds the history read.** On a fixture under schema 11 whose `docs/specs/SPEC-1.md` holds `## 2.
  Errors`, whose `NOTES.md` cites `SPEC-1.2` from a commit P, and whose default branch then holds a commit C changing
  neither, a tree declaring `[identity] baseline` at C passes `check --tree staged`; landed as the commit L, `check
  --tree default --json`'s `configuration.baseline` is `{"declared": "<C>", "effective": "<L>", "read_at": "<L>"}`,
  the advance crossing L, a change of the configuration alone that leaves every node key equal, every attribution
  call names `^<L>`, and the Citation's verdicts are those the fixture gives without the identity baseline: it resolves, and a later
  commit retitling and rewriting `## 2. Errors` makes it `E-CITE-IDENTITY` naming that commit. The text stamp is
  byte-identical to the stamp without the identity baseline.
- **the identity baseline advances by itself.** With C declared by L and three default-branch commits after L, the first
  editing `README.md`, which cites `SPEC-1.2`, the second editing `docs/specs/SPEC-1.md`, the third editing
  `src/x.py`: `check --tree default --json`'s `configuration.baseline.effective` is the first commit, its `declared`
  C, and every attribution call names `^<the first commit>`; `README.md`'s Citation, written in that commit,
  resolves. With a `.gitattributes` change in place of the `README.md` edit, `effective` is L; with a commit changing
  `.tessera/registries.toml`'s `check_links` in its place, it is the first commit after it, and with one changing a
  Document form, L. Every verdict equals the fixture's verdict with `effective` forced to C. A tree changing no file
  of the default branch's first commit after L gives the same stamp and the same answer twice.
- **the first identity baseline, vouched by a ruling.** In a repository whose default branch declares no identity
  baseline, a tree declaring one at a commit whose check gives `E-CITE-HISTORY`, with `[identity] vouched` naming a
  ruling that resolves, passes `check --tree staged`; naming no ruling, or an Address that does not resolve, it exits
  1 with `E-CHECK-BASELINE`. Once that baseline is on the default branch, a tree that moves it and keeps `vouched`,
  or that adds `vouched` to a later declaration, exits 1 with `E-CHECK-BASELINE`.
- **the merge case keeps its own introduction.** A branch `b` forked before C holds a line citing `SPEC-1.2` written
  before the fork; on the default branch, before C, a commit moves `## 2. Errors` to `## 3. Errors`, writes a new
  `## 2. Limits`, and rewrites the default branch's copy of that line to `SPEC-1.3` with `tessr fix renumber`. After C is
  declared, the merge of `b` makes `b`'s line `E-CITE-STALE` expecting `SPEC-1.3`, never resolving at `## 2. Limits`:
  git credits it to a boundary other than C. After that merge M lands, touching only `NOTES.md` against its first
  parent, `check --tree default` gives the same verdict, and `configuration.baseline.effective` is M's first parent,
  never M; so it is for an octopus merge of `b` and a branch forked after C. A branch forked after C that edits
  `## 2. Errors`, writes a line citing `SPEC-1.2`, then reverts the edit, merged as M', stops the advance before M'
  the same way, and its line is judged from where it was written.
- **a line the identity baseline holds is its line.** A branch forked before C reorders the block of `NOTES.md` that
  holds the line citing `SPEC-1.2`, unchanged in bytes; merged after C, git credits that line to the branch's fork,
  and `check --tree default` judges it introduced at C: it resolves, with no `E-CITE-HISTORY` when the commits before
  C are of a schema this build does not read, and the line is attributed once. In the same merge, the branch's old
  line citing `SPEC-1.2` that the default branch rewrote to `SPEC-1.3` before C is still `E-CITE-STALE` expecting
  `SPEC-1.3`; and with two lines of those bytes in the branch's `NOTES.md` and one in C's, one is C's and the other is
  judged from where it was written.
- **an identity baseline is verified when declared.** A tree declaring an identity baseline at a commit whose `check` gives a Citation
  with segments `E-CITE-IDENTITY`, ignored by an ignore entry or not, exits 1 with `E-CHECK-BASELINE` at
  `.tessera/registries.toml#identity.baseline`, before C2; so does one naming a commit of another branch, a commit
  merged as a second parent, or an ancestor of the current identity baseline. `check --tree default --json` names the
  default branch's commit as `baseline_candidate` when it would verify, and `null` on that `E-CITE-IDENTITY`
  commit. A history file's line `SPEC-1.9`, `SPEC-1.9` never a section, does not stop C verifying, and once C is declared
  each history line credited to C is resolved by its Address alone.
- **an identity baseline is carried over a bump.** On P's schema-8 fixture, the default branch's last commit L
  declaring `[identity] baseline` at its parent, P's child, with the bump to schema 11 staged on L: `check --tree
  staged` reports no `E-CITE-HISTORY`, its `configuration.baseline` `{"declared": "<P's child>", "effective": "<L>",
  "read_at": "staged"}`, and the
  Citation of P resolves. With a commit changing `NOTES.md` between L and the bump, the advance crosses it and the
  bump passes the same way, `effective` that commit; with one changing `docs/specs/SPEC-1.md` instead, the bump exits
  1 with `E-CHECK-BUMP`, its `next:` `declare [identity] baseline = <the default branch's tip> and land it alone, then
  stage the bump on it`; so does a bump that also changes the identity baseline, and a bump staged on a default
  branch that declares no identity baseline, before C2, with no `E-CITE-HISTORY` reported.

During the relocation, before it
lands, `resolve --tree staged` of a moved Entry answers bound at its new path, and `brief` and the LSP
door's hover agree with it; a relocation whose target already holds a file, tracked or untracked, is refused
`E-MIGRATE-TARGET`.

The verb is `tessr registry move <registry> --path <path>` (AC-131); every clause above holds for it.

## AC-126 — A directory Registry becomes a File registry

Decided by the Founder, 2026-10-27.

On a fixture with a directory registry `acceptance` (`AC-1.md` … `AC-30.md`, one of them holding two
inner headings and an anchored section `{#a}`, cited elsewhere as `AC-14.a` and `AC-3`) and a working
tree declaring it as a File registry `docs/acceptance-criteria.md` with level-2 heading rows:
- `tessr registry migrate acceptance --plan` prints the target file (root title, rows in id order, each root
  heading as `## AC-<n> — <title>`, inner headings one level down, `{#a}` kept), the 30 deletions, and
  no Citation rewrite; without `--plan` it writes exactly that and touches no Ledger ref;
- the commit holding the configuration change, the file and the deletions passes `check --tree
  staged` with exit 0 and the relocation stamp; every Entry reads bound with its id unchanged;
  `resolve AC-14.a` names the anchored section inside row AC-14; no Citation gets a verdict it did
  not have before;
- after it lands, `tessr sync` records each Entry's new locator `#AC-<n>` and grants no number; a
  `mint acceptance` afterwards returns `AC-31`;
- a row stating `AC-99`, a number never allocated, is refused `E-ENTRY-UNREGISTERED`, not bound; a
  source Registry holding an unnumbered adopted Entry refuses the plan (`E-MIGRATE-STATE`, naming it);
- a heading at level 6 inside an Entry refuses the plan `E-MIGRATE-FORM`, located at that heading, its `next:` `write
  that heading at level 5 or above and commit it, then plan again; to list each citation its new address breaks:
  tessr check`;
- **a section renamed in the step that changes the kind** (bytes compared counted from the Entry's root). With the
  Entry `AC-14` holding `## Beta` over `### Beta detail`, and `NOTES.md` citing `AC-14.beta` before the change:
  - one commit, made without the hook, that changes the kind and retitles that heading `### Gamma` in the file
    makes the Citation `E-CITE-STALE`, renamed in place, expecting `AC-14.gamma`, its message naming that commit,
    and `tessr fix` rewrites it; `resolve AC-14.gamma` names the section `### Gamma` inside row `AC-14`; the same
    change staged is `E-CITE-STALE` too, naming `your change`;
  - with the rename and the change of kind in two commits of the first-parent chain, a Citation of `AC-14.beta`
    written on a branch forked before both, and merged after them, gets the verdict and the rewrite of the Citation
    in `NOTES.md`: `E-CITE-STALE`, expecting `AC-14.gamma`;
  - with `Beta body.` also rewritten in that one commit, the Citation is `E-CITE-IDENTITY`, as in a commit that
    changes no kind: the Address leaves with the title, so the choice named is `tessr fix renumber`, and `tessr fix
    confirm AC-14.beta` is refused `E-CONFIRM-STATE`; `tessr fix renumber AC-14.beta=AC-14.gamma` then records the
    line `section`, `AC-14.beta`, `Beta`, `AC-14.gamma`, `Gamma` and, as its `<body>`, the body hash of `## Beta` as
    written in `AC-14.md` before the commit;
- **a prefix change and the change of kind** (decided 2026-11-23, built on 2026-12-04):
  - with the working tree also declaring `acceptance` under the prefix `REQ`, `registry migrate acceptance`, with
    `--plan` and without, exits 1 with `E-MIGRATE-STATE` located at
    `.tessera/registries.toml#registries.acceptance.prefix`, its `next:` `land the prefix change alone first, then
    plan again`, and leaves the working tree, the git index and every ref byte-unchanged; so does the same prefix
    committed on a branch that the default branch does not hold;
  - with `REQ` landed on the default branch and not converged, and the Entry files still headed `# AC-<n> —
    Criterion <n>`, the plan writes every row as `## REQ-<n> — Criterion <n>`, the old id dropped from its title,
    and the staged tree binds all 30 Entries; `AC-14.md` headed `# AC-14: Criterion 14` instead gives the same row
    `## REQ-14 — Criterion 14`.

## AC-127 — A Temporary registry's removed entries

On a fixture declaring `tasks` as a temporary File registry of heading rows (prefix `JOB`,
`lifetime = "temporary"`) with `JOB-1` to `JOB-3` on the default branch: deleting the `JOB-2` row and
committing passes `check`, `JOB-2` reads removed (not unbound), and after `sync` the Ledger row of 2 is
`removed` with an op `remove 2`; `mint tasks` then returns `JOB-4`, and a numbered adoption of a row
`JOB-2` is refused `E-ADOPT-NUMBER-TAKEN`; a Citation of `JOB-2` in `JOB-3`'s row resolves, the row's
deletion passing `check --tree staged` and the commit hook, and `brief JOB-3` lists it with state `removed`
and code `null`; a Citation of `JOB-2` in `CHANGELOG.md` whose `E-CITE-FROM` an ignore entry accepted is refused
`E-CITE-REMOVED` in every tree, naming the removing commit, until an ignore entry of its own names `E-CITE-REMOVED`
with that path and Address; `resolve JOB-2` refuses `E-RESOLVE-REMOVED`; `brief JOB-2` exits 0, its node line
`removed`, its text the row's text in the removing commit's first parent under `== last text, commit <sha12>
(removed by <sha12>) ==`; a branch forked before the removal that still holds the row, merged into `main` before any
`sync`, makes the merge's tree refuse that row `E-ENTRY-UNREGISTERED`, its found naming `JOB-2, removed by commit
<sha12>`, its `next:` naming `tessr mint tasks` and never `tessr adopt`, and `JOB-2` stays removed, the same verdict
as after `sync`; a row minted on
a branch and not yet landed reads pending, not removed; the same deletion in a durable Registry reads
unbound.

## AC-128 — Rooting in a Temporary registry

On the AC-127 fixture with a durable registry `adr`: a staged Citation of `JOB-1` in an `adr`
Entry, in a file of no Registry and in a source file are each refused `E-CITE-FROM`, its message's subject the
citer (`ADR-1 cites JOB-1, an entry of the temporary registry tasks, which only a temporary entry may cite`,
`README.md cites JOB-1, …`, `src/main.py cites JOB-1, …`, and `the preamble of docs/tasks.md cites JOB-1, …` for a
Citation in that file outside every row), no message holding the word `class`, by `check --tree staged` and by
`check --tree <rev>`, and none is refused under `--tree worktree`; a Citation of `JOB-1`
in `JOB-3`'s row and a Citation of `ADR-1` in a task row are not; `brief JOB-1` lists the rooted citers
apart from the others, marked `"outside_policy": true`; one rooted Citation named in `.tessera/ignore.toml` with a reason is ignored.
Rooting is the default Cite-from policy of a Temporary registry (AC-161), and no output carries `E-CITE-ROOTED`.

## AC-129 — Withdrawing a fully retired Registry

On a fixture whose default branch declares a registry `plan` (prefix `PLN`, entries `PLN-1` to
`PLN-3`) beside a registry `adr`:
- after every `plan` Entry is retired and a commit removes `plan`'s declaration and storage entry, `tessr
  setup converge` exits 0 and writes no ref, `tessr status` lists `refs/tessera/alloc/plan` as withdrawn with
  counter 3, and `tessr mint adr` succeeds;
- the same withdrawal while one `plan` Entry is active (bound, pending or unbound) makes `setup converge` and
  `mint adr` refuse `E-CONVERGE-REMOVED`, naming that Entry;
- convergence of a declared Registry whose Ledger head records no prefix writes exactly one Ledger
  commit, `op` `prefix PLN`, and a second convergence writes none; a withdrawal of a Ledger whose head
  records no prefix is refused `E-CONVERGE-REMOVED`, its `next:` naming the declaration to restore;
- declaring `plan` again under the same key resumes its Ledger: the first mint returns `PLN-4`, and
  `PLN-2` resolves retired;
- declaring a Registry under another key with prefix `PLN` while `plan`'s withdrawn Ledger exists is
  refused `E-CONVERGE-PREFIX` by `setup converge` and by `mint`, naming `refs/tessera/alloc/plan`;
- while `plan` is withdrawn, a `PLN-2` token in a tracked file is no Citation: `check --tree default`
  reports nothing for it;
- an undeclared Ledger that owns no number guards its prefix as a withdrawn one does. With a registry `idle` (prefix
  `IDL`) declared, converged with an empty Ledger and then removed, a commit switching `adr` to `IDL` makes `check
  --tree staged` exit 1 with `E-CONVERGE-PREFIX` at `registries.adr.prefix`, and once landed `tessr setup converge` and
  `tessr mint adr` refuse with it, each at that key, its message `the prefix IDL is recorded by the undeclared
  registry idle, whose ledger refs/tessera/alloc/idle granted no number`, its `next:` `if it is that registry: declare it
  again in [registries.idle]; if nothing cites that ledger's ids: tessr ledger purge idle --plan; if something does:
  choose another prefix`; no Ledger
  is written. After `tessr ledger purge idle`, the same commit converges with one `record-prefix adr` action, and no
  `refs/tessera/floor/IDL` ref exists. The words `granted no number` are given exactly when the undeclared Ledger
  holds no commit beyond its first, no row and no `refs/tessera/reset/<key>/*` ref, the facts held in refs by which
  `tessr ledger purge` leaves no floor; any other undeclared Ledger's message reads `the withdrawn registry <key>, whose
  ledger refs/tessera/alloc/<key> granted its ids`;
- **One prefix, one owner.** A Ledger owns a prefix when a commit of its first-parent chain first records a number,
  minted or adopted, while that prefix is the last line of its `prefixes` file (for a number recorded before the
  Ledger records any prefix, the first prefix it records). With `adr` declaring `IDL`, its Ledger owning `IDL` (it
  granted `IDL-1`, cited in `docs/note.md`), and `idle`'s empty undeclared Ledger recording `IDL` and owning nothing,
  `tessr setup converge` and `tessr mint adr` accept `adr`; the same holds in a repeat of the fixture whose empty Ledger is
  `abeyant`'s, a key sorting before `adr`, as `idle` sorts after it. A commit declaring `idle` again under `IDX`
  passes `check --tree staged`, and once landed `tessr setup converge`, `tessr mint idle`, which returns `IDX-1`, and
  `tessr mint adr` exit 0; `IDL-1` resolves as `adr`'s. With `adr` then switched from `IDL` to `ADN`, `IDL-1` is
  refused `E-CITE-STALE` with the one rewrite `ADN-1`, as a former prefix of `adr` alone, and `idle` minting `IDX-2`
  afterwards changes no verdict. Declared again under `IDL` itself, `idle` is refused `E-CONFIG-SEMANTIC` (two
  registries with one prefix) before any Ledger is read. No message of these clauses names `tessr ledger purge`.
- **Two owners.** In a fixture whose Ledgers are written directly, as a build before the guard could leave them,
  `adr`'s and `idle`'s Ledgers each own `IDL` (`adr` granted `IDL-1`; `idle` granted `IDL-1` and `IDL-2`), both
  Registries declared, `idle` under `IDX`:
  - with `adr` declaring `IDL`, `check --tree staged` on that configuration and, once it has landed, `tessr
    setup converge`, `tessr mint adr` and `tessr mint idle` exit 1 with one `E-CONVERGE-PREFIX`, at `registries.adr.prefix`
    alone, its message `the prefix IDL names numbers granted by two ledgers, refs/tessera/alloc/adr and
    refs/tessera/alloc/idle`, its `next:` `declare adr under another prefix, then rewrite each IDL token to the id it
    means`, and no Ledger is written; the same holds in a repeat whose declaring Registry's key sorts after the
    other's. "Alone" counts `E-CONVERGE-PREFIX` findings: in that tree each `IDL-<n>` token is read as `adr`'s, the
    Registry that declares `IDL`, never as stale and never rewritten into `idle`, so `IDL-1` resolves and `IDL-2`,
    which only `idle` granted, is `E-CITE-UNKNOWN`; `fix --plan` plans no rewrite of either;
  - with `adr` switched to `ADN`, the configuration passes `check --tree staged` and `tessr setup converge`, and each
    `IDL-<n>` token of `docs/note.md` is refused `E-CITE-STALE`, its message `IDL-1 is written in IDL, under which
    two ledgers granted numbers, refs/tessera/alloc/adr and refs/tessera/alloc/idle`, its `expected` `ADN-1 or
    IDX-1`, its `next:` `rewrite it as ADN-1 if it means that of registry adr; or rewrite it as IDX-1 if it means
    that of registry idle`, for a person to choose; `fix --plan` plans none of them. `tessr resolve IDL-1`
    and `tessr brief IDL-1` exit 1 with `E-RESOLVE-ADDRESS`, its message `the address does not resolve as written
    (IDL is a former prefix under which the ledgers of registries adr and idle granted numbers)`, the frame every
    `E-RESOLVE-ADDRESS` message shares, its `next:` `tessr resolve ADN-1 if it means that of
    registry adr; or tessr resolve IDX-1 if it means that of registry idle`, each verb naming itself;
  - with `idle` withdrawn instead of declared, each `IDL-<n>` token's `next:` names the rewrite `ADN-<n>` and
    `write it as code if it means IDL-<n> of the withdrawn registry idle`, and `resolve`'s names `none if it means
    IDL-<n> of the withdrawn registry idle`.
  No message of these clauses names `tessr ledger purge`.
- **check and convergence agree.** For every configuration of the two clauses above, `check --tree staged` refuses
  `E-CONVERGE-PREFIX` at a key, with a message, exactly when `tessr setup converge` refuses it at that key, with that
  message, once that configuration has landed. `check` runs these refusals on every Judged tree, `--tree default`
  and `--tree HEAD` included: a default branch already in a refused state fails `check`, and so CI, with the
  refusal convergence gives.
- **Ownership reads the `op` lines.** A Ledger's ownership is read from the `op` file of each commit of its
  first-parent chain, its `mint <n>` and `adopt <n>…` lines, against that commit's `prefixes`: a fixture whose
  Ledger's `entries` and `op` disagree is judged by `op`.

## AC-130 — Purging a Registry's history

On a fixture whose remote holds a withdrawn registry `plan` (prefix `PLN`, counter 7, one reset ref)
and a second clone that has fetched `plan`'s Ledger:
- `tessr ledger purge plan --plan` prints the Ledger ref and its head, the reset refs it deletes, the floor it
  writes for `PLN` (7), every row it forgets, and a digest, and writes nothing: the working tree, the
  git index, every ref and the runtime state are byte-unchanged;
- the purge without `--confirm plan`, with another name, or with no `--digest`, refuses `E-PURGE-CONFIRM`; with a digest
  other than the recomputed plan's, `E-PURGE-MOVED`; the MCP door's request is refused
  `E-MCP-READONLY`;
- confirmed, one atomic push deletes `refs/tessera/alloc/plan` and the reset ref and creates
  `refs/tessera/floor/PLN`, whose tree holds `prefix` `PLN`, `counter` 7 and one `purged` line naming
  `plan`, the deleted head, 7 and the default-branch commit P the purge read, `plan\t<head>\t7\t<P>`; its last line
  is `next: to number PLN from 1 again, move the horizon and land that move before you declare it again: tessr setup
  horizon <P>; to keep its numbers taken, declare it again: mkdir -p docs/plan && tessr setup declare docs/plan --key
  plan --prefix PLN`, P written in full and `docs/plan` the storage path of the last configuration
  that declared `plan`, each command running as printed; the result is judged by an `ls-remote` read-back, and the clone's
  high-water mark for `plan` is gone; in Local mode the same is one `git update-ref --stdin`
  transaction;
- `tessr ledger purge adr` on a declared Registry refuses `E-PURGE-DECLARED` and writes nothing, its `next:` `withdraw it
  first: remove [registries.adr] from the configuration on the default branch, or reset it and keep it declared`;
- after the purge, declaring a Registry of prefix `PLN` under any key converges a new Ledger whose
  counter is 7: its first mint returns `PLN-8`, and adopting a file the template numbers 3 is refused
  `E-ADOPT-FLOOR`; in the second clone, whose high-water mark names the purged head, the same mint
  succeeds and `E-ALLOC-REGRESSION` is not raised;
- a second purge of a later `PLN` Ledger at counter 12 advances the floor ref to 12 by a push without
  force, its parent the first floor commit, both `purged` lines kept;
- a purge of an undeclared Ledger that still holds active rows lists each as forgotten in the plan and
  applies only when confirmed;
- `--forget-numbers`, `--forget` and `--floor` are refused as unknown
  options, `E-CLI-USAGE`; every purge of a Ledger
  that granted numbers writes its floor, and the numbers a floor holds are freed only by a move of the horizon
  to its commit P or after it, as the criterion on restarting a Registry's numbers from 1 states.

A ref under `refs/tessera/floor/` whose name is no prefix is no floor. On the same fixture with a ref
`refs/tessera/floor/plan` added on the remote, the floor named by its Registry's key, in two variants, one holding a
commit that is no floor commit and one holding a floor commit whose `prefix` file reads `plan` and whose `counter`
reads 99, and again with `refs/tessera/floor/ABCDEFGHI`, neither name equal to a prefix of the fixture under case
folding, so that a disk that folds case holds each beside `refs/tessera/floor/PLN`:
- `tessr ledger purge plan --plan` prints the bytes it prints without that ref, its digest included, exits 0 and is
  never refused `E-ALLOC-REGRESSION`; the confirmed purge writes `refs/tessera/floor/PLN` at 7 and leaves that ref as
  it was (the purge ignores it in the current build);
- `tessr setup converge`, `tessr mint`, `tessr adopt`, `tessr check`, `tessr status`, `tessr sync`
  and `tessr setup horizon`, each run on a fixture where it reads the floors, print the bytes they print without
  that ref and exit as they do without it; a Registry of prefix `PLN` declared after the purge still converges at
  counter 7, never 99;
- `tessr setup clear` deletes that ref with the floors, and lists it in its plan.

## AC-131 — Moving a Registry's files

On a fixture whose default branch declares a directory registry `guide` at `docs/registries` with
the template `user-guide-{n:03}-{title}.md`, entries 1 to 3 (Entry 2 cited with segments in another
file, whose README also links an Entry's path), an image in the storage directory, and a
`citations.exclude` pattern `docs/registries/img/**`:
- `tessr registry move guide --path docs/user-guide/registries --template "{n:03}-{title}.md" --plan` lists
  each `git mv` (`docs/registries/user-guide-002-forms.md` to `docs/user-guide/registries/002-forms.md`,
  the image to the same relative path), the rewrite of `registries.guide.storage.path` and `.file_name`,
  the exclude pattern rewritten to `docs/user-guide/registries/img/**`, the README's link to
  `docs/registries/user-guide-002-forms.md#storage` rewritten to
  `docs/user-guide/registries/002-forms.md#storage` (its file, line and column in `links`), and the README line
  naming the old path in prose (listed, never rewritten, in `mentions`), and writes nothing;
- without `--plan`, it does exactly that in the working tree and the git index, the README staged with the moves, commits
  nothing and touches no Ledger ref; the prose line is unchanged;
- The link is rewritten, and the links arm C5 judges the commit: the commit
  holding only those changes passes `check --tree staged` with exit 0, C5 included, its configuration line
  reading `configuration: staged (relocates guide)`, every Entry resolves under its id at its new path, and
  the Citation with segments keeps its verdict; after it lands, `tessr sync` records the three new
  locators and grants no number;
- `--template` alone moves only the Entry files; `--path` alone moves every tracked file below the old
  path, as the relocation did; under a template with a directory part (`{n}-{title}/README.md`) each
  Entry's whole directory moves; an Entry whose old name holds no `{title}` text takes its title's slug;
- two entries rendering one path, or a target holding a file, refuse the plan `E-MIGRATE-TARGET`; a
  template breaking a rule of the template grammar, `E-CONFIG-SCHEMA`; an uncommitted change in a file
  the move touches, `E-REWRITE-DIRTY`; an unbound or unregistered Entry, `E-MIGRATE-STATE`; `--template`
  on a File registry, `E-MOVE-KIND`;
- `tessr relocate` is no verb: the CLI refuses it as unknown.

## AC-132 — A prefix switch never reaches a granted number

On a fixture whose remote holds the floor `refs/tessera/floor/PLN` at 7,
a withdrawn registry `old` recording the prefix `OLD`, and a declared registry `adr` (prefix `ADR`, counter 2)
whose Ledger also records its former prefix `DEC`:
- `adr` switching its prefix to `PLN` is refused `E-CONVERGE-PREFIX` by `setup converge` and by `mint adr`,
  naming `refs/tessera/floor/PLN` and 7, and no Ledger commit is written;
- `adr` switching to `OLD` is refused `E-CONVERGE-PREFIX` naming `refs/tessera/alloc/old`;
- a new registry `notes` declaring the prefix `DEC` is refused `E-CONVERGE-PREFIX` naming
  `refs/tessera/alloc/adr`; `adr` switching back to `DEC` is accepted;
- a declared registry `empty` whose Ledger has granted no number, switching to `PLN`, converges with one
  commit recording `PLN` and counter 7, and its first mint returns `PLN-8`.

## AC-133 — A Ledger that granted no number purges with nothing to keep

On a fixture whose remote holds four undeclared ledgers: `roadmap`, a root commit at counter 0 with no
row and no `prefixes` file (the format written before ledgers recorded a prefix); `idle` (prefix `IDL`), a
root commit with no row, initialised at the floor `refs/tessera/floor/IDL`, which holds counter 5; `seen`
(prefix `SEN`), a root commit at counter 0 with no row, while this clone's high-water mark for `seen`
names another commit at counter 4; and `old`, at counter 2 with two retired rows and no `prefixes` file:
- `tessr ledger purge roadmap --plan` prints the Ledger ref and its head, the line `no number granted: no floor
  written`, no forgotten row and a digest, and writes nothing; `--json` gives `"granted": false`, `floors`
  and `limit` null; applied with `--confirm roadmap` and the digest,
  one atomic push deletes `refs/tessera/alloc/roadmap`, creates no `refs/tessera/floor/*` ref and is
  judged by the `ls-remote` read-back;
- `tessr ledger purge idle` plans no floor write, and after its apply `refs/tessera/floor/IDL` holds the same
  commit as before;
- `tessr ledger purge seen --plan` gives `"granted": true` and plans the floor `refs/tessera/floor/SEN` at 4, as
  for a Ledger that granted numbers;
- `tessr ledger purge old` refuses `E-PURGE-PREFIX` before any plan, its
  `next:` naming the declaration to restore, and writes nothing.

## AC-134 — An absent Ledger is judged as its initialisation

On a fixture whose default branch declares `dec` (prefix `DEC`, its Ledger on the remote) and has just
declared `notes` (prefix `NOTE`, directory `docs/notes`, `counter_start` 1), whose Ledger the remote does
not hold, in a clone whose last fetch brought the ledgers and the floors:
- with `docs/notes/NOTE-1.md` and `docs/notes/NOTE-3.md` in the tree and a `dec` Entry citing `NOTE-3`,
  `check --tree default --verbose` exits 0 and its stamp's Ledger line for `notes` reads `  notes absent, judged as its
  initialisation: counter 3, adopted NOTE-1, NOTE-3`; `--json` gives `ledgers.notes` null and `projected.notes` with
  `counter` 3, `adopted` `["NOTE-1", "NOTE-3"]` and `commit`; `--tree staged`, `--changed` and `resolve
  NOTE-3 --tree default` read the same projection, and the language server's hover on `NOTE-3` resolves it;
- `tessr setup converge` on a clone whose working tree is that commit writes `refs/tessera/alloc/notes` at
  exactly the commit `projected.notes.commit` named;
- before that convergence, each of these makes the same run exit 2 with one `E-CHECK-LEDGER` naming
  `refs/tessera/alloc/notes`, whose `found` names what the initialisation does not decide: a Citation of
  `NOTE-2`; an unnumbered file `docs/notes/draft.md`; a second file stating the number 1 (the duplicate);
  a floor `refs/tessera/floor/NOTE` at 3 (the floor); an undeclared Ledger recording the prefix `NOTE`
  (the prefix). Its `next:` follows that item: for the unnumbered file, `tessr setup converge && tessr adopt
  docs/notes/draft.md --plan`; for the Citation, `NOTE-2 is no number the initialisation adopts: converge, then check
  again: tessr setup converge && tessr check`; for unnumbered rows of a File registry the default branch declares,
  `tessr setup converge && tessr adopt <its file> --plan`; for the floor, `rename docs/notes/NOTE-1.md to a name
  stating no number and land it, then converge and adopt the renamed file: tessr setup converge && tessr adopt <renamed
  file> --plan`; for another refusal convergence would make, that refusal's own
  `next:` (for the duplicate, `renumber or remove one file of each pair`; for the prefix, `E-CONVERGE-PREFIX`'s, which
  names the declaration that resumes the Ledger, another prefix, or `tessr ledger purge <key> --plan`). No `next:` reads
  `correct the judged tree, then tessr setup converge`;
- with nothing in `docs/notes` and no Citation of `NOTE`, that Ledger line reads `  notes absent, judged as
  its initialisation: counter 0, adopted none`;
- with `docs/notes/NOTE-2.md` added by one commit of the default branch's first-parent history and deleted by a
  later one, the line reads `  notes absent, judged as its initialisation: counter 3, adopted NOTE-1, NOTE-3, removed
  NOTE-2`, `--json`'s `projected.notes` adds `"removed": ["NOTE-2"]`, and a `dec` Entry's Citation of `NOTE-2` is
  `E-CITE-REMOVED` (exit 1), never `E-CHECK-LEDGER`; `, removed …` is printed only when a number is removed;
- in a clone that fetched no Ledger, the run exits 2 `E-CHECK-LEDGER` naming both ledgers;
- the Action's Ledger step runs `tessr system fetch`, which fetches `refs/tessera/floor/*` into
  `refs/tessera/fetched-floor/<remote>/*` in the same `git fetch` as the ledgers, and `E-CHECK-LEDGER`'s `next:` is
  `tessr system fetch`, the one the view notice names (AC-216); after the Ledger step, the same run exits 0. After a reset on the remote,
  the Action's job holds `refs/tessera/fetched-reset/<remote>/*` and judges as a clone that fetched them does. Its
  judge step then runs `tessr check --tree <tree> --fetched`.

## AC-135 — A declaring commit is judged by its own configuration

On a fixture whose default branch declares `dec` (prefix `DEC`) only, a commit that adds the registry
`notes` (prefix `NOTE`, directory `docs/notes`) to both configuration files and adds `docs/notes/NOTE-1.md`:
- `check --tree <that commit>` judges with that commit's configuration: its configuration line reads
  `configuration: commit (declares notes)`, its Ledger line for `notes` reads `  notes absent, judged as its
  initialisation: counter 1, adopted NOTE-1`, and it exits 0; `--json`'s `configuration` gives `"declares": ["notes"]`;
- a `dec` Entry in the same commit citing `NOTE-2`, a number the declaration's initialisation does not adopt, makes
  it exit 1 with `E-CITE-UNKNOWN` at that Citation, never `E-CHECK-LEDGER`: `notes` is declared by this commit, so no
  Ledger of it exists anywhere and the number is decided unknown, a finding `citations.debt` may classify like any
  other;
- the same commit adding `docs/notes/draft.md`, a name the template does not number, exits 2 `E-CHECK-LEDGER`, whose
  `next:` is `land the declaration without docs/notes/draft.md, or with a name stating its number; then converge and
  adopt it: tessr setup converge && tessr adopt docs/notes/draft.md --plan`. A commit declaring a File registry `chores`
  (heading rows) together with `docs/chores.md` holding the unnumbered rows `Water the plants` and `Feed the cat`, with
  the commit hook installed, is refused the same way, its `next:` `land the declaration without the unnumbered rows of
  docs/chores.md, or with each row stating its number; then converge and adopt it: tessr setup converge && tessr adopt
  docs/chores.md --plan`;
- on a default branch that already holds `docs/notes/NOTE-1.md`, the unnumbered `docs/notes/auth.md`, and
  `docs/chores.md` with two unnumbered rows, a commit that declares `notes` and `chores` and adds no file exits 0
  under `check --tree staged` and passes the commit hook with no finding, its Ledger lines `notes absent, judged as
  its initialisation: counter 1, adopted NOTE-1` and `chores absent, judged as its initialisation: counter 0,
  adopted none`; the same commit adding the unnumbered `docs/notes/draft.md` exits 2 with one `E-CHECK-LEDGER`,
  whose `found` names `docs/notes/draft.md` and whose `next:` is the one above for it. Once the declaration lands,
  `check --tree default` exits 2 with AC-134's `next:` for each, `tessr setup converge && tessr adopt
  docs/chores.md --plan` and `tessr setup converge && tessr adopt docs/notes/auth.md --plan`; after `tessr adopt
  docs/notes/auth.md docs/chores.md`, it exits 0;
- in the same commit, the floor, the duplicate and the prefix of AC-134 each exit 2 `E-CHECK-LEDGER` with AC-134's
  `next:` for that item, word for word: each is a change of the tree or of the configuration, or the red button,
  and none needs the declaration landed first;
- the same commit also adding a pattern to `citations.exclude` is not refused: a declaration that adds a Registry
  carries the entries it adds to the outcome lists, read for the findings of `notes` alone; the same commit also
  changing a Document form of `dec`, or `dec`'s storage path, is refused `E-CHECK-DECLARE` (exit 1, at
  `.tessera/registries.toml`), and nothing else is judged;
- a commit declaring `notes` again under a key whose withdrawn Ledger the remote holds is judged against
  that Ledger, as declared, with no projection;
- on a clone whose working tree holds that commit, before it lands on the default branch, `tessr mint
  notes` refuses `E-MINT-REGISTRY` and `tessr setup converge` writes no `refs/tessera/alloc/notes`: the
  allocator reads the default branch only.

## AC-136 — Domain packages

On the repository's tracked tree, `src/tessr/` holds exactly `__init__.py`, `__main__.py`, directories each
holding an `__init__.py` of zero bytes and at least one other `.py` file, and the directory `manual/`, which holds no
`.py` file at any depth; no `.py` file name occurs in two of those directories; a wheel built from the tree holds
every file of `manual/` at its path; `python -m tessr status` and the console script `tessr status` produce byte-identical
output on one fixture.

## AC-137 — Domains import downward only

Every `import` and `from ... import` statement of every module below `src/tessr/`, function-local ones
included, read by `ast`, names a module of its own domain, the package root, or a domain of the declared
order below its own: `engine`, `recovery`, `migrations`, `citations`, `registries`, `config`, then
`documents`, which imports `foundation` only, then `foundation`, which imports no other domain; `doors` imports
`foundation` only; `slug` and `unicode15` are modules of `foundation`, and no module outside it defines a slug or a
case folding of its own; the package
root's `__init__.py` imports nothing from `tessr` and its `__main__.py` imports from `doors` only. A module
planted with an import against the order fails the check naming the importing file, its line and both
domains.

## AC-138 — Tests mirror the domains

The directories of `tests/` are exactly the domains of `src/tessr/` plus `system`, `measure`, `harness`,
`support` and `fixtures`; each domain directory holds at least one test file; every `test_*.py` of a domain
directory is `test_<m>.py` or `test_<m>_<aspect>.py` with `<m>` a module of that domain, and every one of
`measure` is named so after a script of `tools/measure/`; every one of `harness` is named
so after a module of `tests/support/` or after `conftest`; `system` holds exactly its declared list; `support` holds no
`test_*.py`; no test file imports a module named `test_*`; no two test files share a file name. A test file
planted under the wrong domain, or importing another test file, fails the check naming it.

## AC-139 — One configuration schema

The tracked tree holds exactly one file named `tessera-config-<n>.json`, at
`src/tessr/config/schema/`; the validator reads that file; a wheel built from the repository holds it and the
three presets at the same paths below `tessr/`, and an install of that wheel validates, initialises a preset
and mints on a fixture with no `PYTHONPATH`.

## AC-140 — The first Ledger is read from the default branch

On a fixture whose default branch has just declared `notes` (prefix `NOTE`, directory `docs/notes`)
over `docs/notes/NOTE-1.md` and `docs/notes/NOTE-3.md`, with no `notes` Ledger on the remote, and two
clones of it: clone A holds an untracked `docs/notes/NOTE-2.md` and a modified `docs/notes/NOTE-1.md`,
clone B a clean checkout:
- `tessr setup converge --plan` in A and in B print the same `init-ledger` action, adopting `NOTE-1` and
  `NOTE-3` with the default branch's blobs, and the same commit;
- `tessr setup converge` in A writes `refs/tessera/alloc/notes` at that commit; a repeat of the fixture where B
  converges first writes the byte-identical commit;
- that commit equals the `projected.notes.commit` that `check --tree default --json` printed in either
  clone before the convergence;
- after it, in A, `docs/notes/NOTE-2.md` is an unregistered candidate, and A's modified `NOTE-1.md`
  stays bound;
- in Local mode the same holds with the commit of `refs/heads/<default_branch>`;
- `tessr init --defaults --preset decisions` over an untracked `docs/adr/0001-first.md` writes
  no Ledger; after `.tessera/` alone is committed, `tessr setup converge` writes an `adr` Ledger adopting
  nothing (counter 0), and `docs/adr/0001-first.md` is an unregistered candidate; when the same file is
  committed with `.tessera/`, that convergence adopts it as `ADR-1` with the committed blob;
- with a Global registry also declared and its Ledger absent too, `tessr adopt --plan docs/notes/NOTE-2.md` and then
  `tessr adopt docs/notes/NOTE-2.md` in A, before any convergence, each exit 0, the apply creating the ledgers and
  adopting `NOTE-2`; neither gives `E-ENGINE-INTERNAL`.

## AC-141 — Every verb names the configuration it read

Each verb names the source it really reads. On a
fixture whose default branch's commit is C, declaring a directory registry `notes` (with entries) and
a withdrawn registry `old`, every verb below, on a call that succeeds, prints its configuration line
and its `--json` carries `configuration`; `<C12>` is C's first 12 hex digits:

| Verb | Source read | Line | `--json` `configuration` |
|---|---|---|---|
| `status`, `adopt docs/notes --plan`, `setup converge --plan`, `ledger reset notes --plan`, `ledger purge old --plan` | the default branch | `configuration: default branch at <C12>` | `{"source": "default", "commit": C, "branch": "main", "worktree_differs": […]}` |
| `check`, `resolve NOTE-1`, `brief NOTE-1`, `fix renumber --plan`, `fix confirm <address> --plan` | as `check` chooses | the default form, or the bump, relocation or declaration form | the default form, or that form's keys with `"source": "tree"` |
| `registry migrate notes --plan` | the default branch, the working tree as target | `configuration: default branch at <C12>, target working tree` | the default form plus `"target": "worktree"` |
| `registry move notes --path docs/moved --plan` | the default branch, and the working tree's declaration of `notes` | `configuration: default branch at <C12>, notes as the working tree declares it` | the default form plus `"registry_from": "worktree"` |
| `setup detect --plan`, `setup detect` | the working tree, and the default branch's declared set | `configuration: working tree (detect proposes against it); declared set from default branch at <C12>` | `{"source": "worktree", "declared_from": C}` |

- **No ignore list in a name act's line:** `tessr mint global "Gate" --plan` and `tessr retire --name "Gate" --plan`,
  with only `.tessera/ignore.toml` changed in the working tree, print a configuration line with no clause.
- **Working tree equal to C's `.tessera/`:** every default-form line is exactly as tabled, with no
  further clause, and `worktree_differs` is `[]`; `check --verbose` prints it as its stamp's second line,
  `configuration: default branch at <C12>`, byte-identical to `status`'s.
- **Working tree changing only `citations.exclude`**, a change that is no declaration, relocation or bump: every
  default-form line, `check`'s, `resolve`'s and `brief`'s included, ends `; your working tree's
  .tessera/registries.toml differs, and takes effect once it lands on main`, and `worktree_differs` is
  `[".tessera/registries.toml"]`; the `setup detect` line is unchanged. Such a change is an outcome-only change,
  judged with the tree's own lists, so `check`'s and `brief`'s lines then also carry `; outcome lists: worktree (only
  the lists differ from the default branch)`, and their `--json` `"outcome_lists": "worktree"`, as the ignore list's
  clause says which list was read; `resolve`, which reads no list, carries no such clause; the same holds for
  `citations.history` and `citations.debt`.
- **Working tree changing a valid tracked `.tessera/ignore.toml` too:** `check`'s line carries `; your working tree's
  .tessera/registries.toml differs, and takes effect once it lands on main; your working tree differs
  (.tessera/ignore.toml)`, followed by the ignore-list clause whenever the list-only rule chose the tree's list and
  its `worktree_differs` lists both, in byte order; `brief`'s, `resolve`'s and `status`'s name
  `.tessera/registries.toml` alone. With only `.tessera/ignore.toml` changed, `check`'s line carries `; your working
  tree differs (.tessera/ignore.toml)` then `; ignore list: worktree (only the list differs from the default branch)`,
  the list-only rule choosing the tree's list, and every other default-form line carries no clause. Adding an
  untracked `scratch.txt` outside every Registry's storage changes neither `check`'s stamp nor its `ignore_list`;
  adding one inside a storage path changes both. A changed `.tessera/moves` is named by no line.
- **Working tree changing only `registries.notes.title`**, a declaration in every project, as is any change to the
  `title`, `names` or `description` of a Registry the default branch keeps: `status`, `adopt docs/notes --plan`,
  `setup converge --plan`, `ledger reset notes --plan`, `ledger purge old --plan` and `registry migrate notes --plan`
  print their default-form line ending `; your working tree's .tessera/registries.toml differs, and takes effect once
  it lands on main`; `check`, `resolve NOTE-1`, `brief NOTE-1` and `fix renumber --plan` judge the declaration and
  print `configuration: worktree (edits notes)`, with no differs clause, their `--json` `configuration` `{"source":
  "tree", "tree": "worktree", "declares": [], "edits": ["notes"], "removes": []}`; and `fix confirm NOTE-1.old --plan`
  judges the declaration, as AC-170's `fix confirm` judges a relocation.
- **Working tree changing only `registries.notes.storage.file_name`**: `status` and
  `setup converge --plan` print `configuration: default branch at <C12>; your working tree's .tessera/registries.toml
  differs, and takes effect once it lands on main`; `adopt docs/notes --plan` refuses `E-ADOPT-CONFIG` naming
  `registries.notes.storage.file_name`, as the apply does, and a refusal carries no configuration line; `check`,
  `resolve NOTE-1` and `brief NOTE-1` (`--tree worktree`, the default) judge a relocation and print `configuration:
  worktree (relocates notes)`, with no differs clause and `"source": "tree"`; `check --tree default` and `resolve
  NOTE-1 --tree default` print the default form with `; your working tree's .tessera/registries.toml differs, and
  takes effect once it lands on main`.
- **Where the line is printed only when it matters** (the second quickstart run's case): with the working tree's
  `.tessera/registries.toml` changing only `registries.notes.storage.file_name`, `tessr setup validate` prints `valid
  (default)` then `configuration: default branch at <C12>; your working tree's .tessera/registries.toml differs, and
  takes effect once it lands on main`, its `--json` carrying the default form as `configuration`; in Local mode, `tessr
  sync --plan`, which fetches nothing, prints the same line before `nothing to sync`. With the working tree equal to C's
  `.tessera/`, each prints its own lines alone, `valid (default)` and `nothing to sync`; `setup validate --worktree`
  prints `valid (worktree)` alone either way.
- A staged relocation commit's stamp still prints `configuration: staged (relocates <key>)` under `--verbose`, and a
  bump's and a declaration's keep their text (AC-119, AC-135), their `--json` gaining `"source": "tree"`.
- The line changes no exit code and no other byte of any output; a refusal carries none.
- `fix renumber` reads `check`'s selection (AC-170).
- `setup detect` reads the default branch for the declared set of `check_links`, so its line and its `--json` name
  C.

## AC-156 — Did you mean, an unknown number

On a fixture whose `adr` registry has allocated 1 to 19, `ADR-12` bound: `tessr brief ADR-21` and
`tessr resolve ADR-21` exit 1 with `E-RESOLVE-UNKNOWN`, and the text output holds, before `next:`, a `did you
mean:` line naming, in this order, `ADR-12`, `ADR-11`, `ADR-2` and `ADR-1` (each one edit from `21`, nearest
number first), each with its title and no other byte of its text; `--json`'s diagnostic carries
`suggestions` equal to its golden, each item `{"argument", "address", "title", "why"}`; `brief ADR-12345`, with
no candidate, prints no `did you mean:` line and no `suggestions` key; the exit code and every other line are
those of the refusal without suggestions.

## AC-157 — Did you mean, an unknown section

On an Entry `ADR-3` whose top-level sections are `context`, `decision` and `why` (default form):
`tessr brief ADR-3.decsion` exits 1 with `E-RESOLVE-SECTION` and suggests `ADR-3.decision` alone; `tessr brief
ADR-3.zzz` suggests the three top-level sections in document order; at most 5 suggestions are printed, each by
Address and title only. Each `E-RESOLVE-SECTION`'s `next:` is `correct the address, reading the entry first: tessr brief
ADR-3`, and names no `--json`; on an Entry `ADR-2` whose only section is `ADR-2.decision` its `expected` reads `2 addressable nodes`, the Entry's
own Address counted. On an Entry `ADR-6` of the default form whose headings are `## ADR-6.D1 — Keep the index`,
`## ADR-6.D2 — Keep the order` up to `## ADR-6.D24 — Keep the spelling`, the last holding the list item `- Keep it.`,
`tessr resolve ADR-6.D1` suggests `ADR-6.adr-6-d1-keep-the-index` first, and no suggestion whose last segment is
digits alone, such as that item's `ADR-6.adr-6-d24-keep-the-spelling.1`.

## AC-159 — Suggestions are deterministic

A refusal's suggestions are byte-identical under every supported Python release (distances are
computed over the code points of slugs made by the pinned slug function, and no interpreter Unicode table is
consulted), in two clones at different absolute paths, and after deleting the Derived index; ties are ordered by
Address in UTF-8 byte order.

## AC-160 — History citations are resolved, listed and never failed

On a fixture declaring `citations.history = ["CHANGELOG.md", "docs/history/**"]`, where `CHANGELOG.md` cites
a bound `NOTE-1`, a retired `NOTE-2`, a never-allocated `NOTE-9` and a Provisional id, and `docs/history/v1.md`
cites a section `NOTE-1.gone` that does not exist: `tessr check` exits 0 in every tree, prints no error for those
lines and one line `history: 5 citations in 2 files, 3 do not resolve (tessr check --json lists them)`, and
`--json` lists each under `history` with `path`, `line`, `address`, `resolves` and the code it would have had;
`brief NOTE-1` lists both history citers, each marked `"history": true` and its text line ending `· history`; `sync`,
`fix`, `fix renumber`, `registry migrate` and `registry move` leave both files byte-unchanged; a history file citing a temporary Entry, or an Entry
whose Registry's `shape.cited_from` excludes it, is no finding, and a dead relative link in it is no finding either; a path matched by both `exclude` and `history`
is excluded. With `citations.record` in place of `citations.history`, `tessr setup validate --worktree` is refused
`E-CONFIG-SCHEMA` at `citations.record`, an unknown key.

**A tightening on a branch.** On that fixture with `docs/history/**` removed from `citations.history` in a staged
commit and nothing else changed, `check --tree staged` judges `citations.history` from the staged configuration and
exits 1 with `E-CITE-SECTION` at the `NOTE-1.gone` line of `docs/history/v1.md`; the same commit with that line
corrected exits 0, and once landed `check --tree default` exits 0. A revert restoring the pattern, staged, is a
loosening: judged with the Desired state's list, the tree's finding stays until it lands. Removing an entry of
`citations.exclude` is read from the tree the same way. A staged list where `CHANGELOG.md` is rewritten
`CHANGELOG*.md` is no tightening: the Desired state's list judges it. A tightening staged beside a form change, a
relocation or a declaration is not refused as another change. The stamp's configuration line of each tightened tree, under `--verbose`, ends `; tightened by the staged tree:
citations.history`, naming each dotted key read from the tree as a tightening, its `--json` `configuration`
holding `"tree": "staged"` beside the default branch's commit, and `--json` adds `"tightened":
["citations.history"]`. A list holding one pattern twice, with one copy removed, is no tightening and no change:
lists are compared as sets.

**A shape tightened on a branch.** On a fixture whose default branch declares `notes` with a shape holding an
optional field `Owner`, and `NOTE-1` with no `Owner` line: a staged tree that makes `Owner` required, and nothing
else, is judged by its own shape, its configuration line ending `; tightened by the staged tree:
registries.notes.shape`, and exits 1 with `E-SHAPE-FIELD` at `NOTE-1`; with an `Owner` line written in `NOTE-1`
in the same commit it exits 0, and once landed `check --tree default` exits 0. Each of these, alone, is read from the
tree the same way: a section added as required under `headings = "open"`, a section's `required` raised to `true`,
`max_lines` lowered, `cited_from` reduced to a subset, `headings` made `"closed"`. Each of these is no tightening and
the Desired state's shape judges the tree: a field removed, a field's `value` changed, an enum's `values` widened, a
section added under `headings = "closed"`, a section's `title` reworded, and any tightening staged beside one of
them. On a default branch already red for a required field it holds, the commit that removes the field exits 1 by
that field's findings, and the commit that writes the field in each Entry the findings name exits 0. On a branch
other than the default branch, a staged tree that makes `Owner` required and removes another field, a mixed edit read
from the default branch, exits 0 and prints, after the errors and before the stamp, `notice[shape]: this change edits
registries.notes.shape; read from the default branch until it lands, then it refuses NOTE-1`; the commit hook prints
that line on the passing commit; `check --tree worktree`, `check --tree default`, any commit and the default branch
print no such line.

## AC-161 — A Registry declares where it may be cited from

The policy is part of the Entry shape. On a fixture with durable registries `adr` and
`notes`, a Temporary registry `tasks`, and `adr` declaring `shape.cited_from = ["notes"]`: in a staged tree and a commit, a Citation of `ADR-1` in `NOTE-1` passes, in `ADR-2`
passes (a Registry may always cite itself), in `JOB-1` and in `src/main.py` is refused `E-CITE-FROM` (exit 1),
the message's subject `JOB-1` and `src/main.py`, naming the places `adr`'s policy admits, `the entries of adr or
notes`, and its `next:` adding `"tasks"` and `"unregistered"` to `cited_from`; with `shape.cited_from =
["notes", "unregistered"]` the `src/main.py` line passes; in the working tree each is allowed. A Temporary registry
declaring no `shape.cited_from` keeps the rooting rule exactly: a Citation of `JOB-1` in `ADR-1`, in `README.md` or in
the preamble of the tasks file is refused `E-CITE-FROM`, and one in `JOB-2` passes. A `shape.cited_from` naming an
undeclared key is refused `E-CONFIG-SEMANTIC`. `brief` marks each refused Citer `"outside_policy": true`. With
`cited_from = ["adr", "notes"]` on `adr`, the refusal of the `src/main.py` line names each admitted place once,
`adr` first: its `expected` reads `ADR-1 cited from the entries of adr or notes`, never naming `adr` twice.

## AC-162 — Required fields and their values

Fields are part of the Entry shape, for every Registry, and a value continues over the lines of its
paragraph. On a temporary heading-row
registry `tasks` and a directory registry `notes`, each declaring in `shape.fields` `Owner` (text), `Minted`
(`value = "granted"`), `Due` (`value = "date"`, `required = false`), `Size` (`value = "enum"`, `values = ["S",
"M"]`, `required = false`), `After` (`value = "addresses"`, `cites = ["tasks"]`, `required = false`), `Done when`
(text, `cites = ["acceptance"]`) and `Words` (text, `required = false`): `tessr mint tasks "Ship it"` appends
the row heading, a blank line, then `**Owner:**`, `**Minted:** <the grant date>` and `**Done when:**` lines in
that order, and `tessr mint notes "Ship it"` writes the same lines after the title; each unfilled Entry is
refused `E-SHAPE-FIELD` twice (`Owner`, `Done when`: empty) in a staged tree and allowed in the working tree;
filled, it passes. Each of these is refused `E-SHAPE-FIELD` naming the field, expected and found, located at
the field line (or at the root when absent): a missing `Done when`; `Owner` twice; a `Minted` value other
than the Ledger's grant date; `**Due:** 2026-02-30`; `**Size:** XL`; `**After:** JOB-1 and JOB-2`;
`**After:** NOTE-1`; `**Done when:** NOTE-1 passes`; a `**Done when:** AC-1 passes with` line followed by a
`NOTE-1 too` line (a Citation on the wrapped line is in the value); a `**Due:** 2026-10-28` line followed by an
`or later` line (found `"2026-10-28 or later"`); a `**Size:** S` line followed by a `M` line. These pass: `**Due:** 2026-10-28.`, `**After:** JOB-1,
JOB-2.`, `**Done when:** AC-1 passes`, `**Done when:** it ships`, a `Done when` value whose only Address `NOTE-1` stands in
a code span (an example, not a Citation), a `**Words:**` line with an empty rest followed by a paragraph, a `**After:** JOB-1,` line followed by a
`JOB-2.` line (the value `JOB-1, JOB-2`), a `**Done when:** it ships` line followed by a blank line and a
paragraph naming `NOTE-1`, and a `**Done when:** it ships` line directly followed by a `**Size:** S` line or
by an undeclared `**Note:** NOTE-1` line (a field-shaped line ends the value above it), and a `**Done when:**`
line with an empty rest followed by an `AC-1 passes` line and an undeclared `**Note:** NOTE-1` line (it ends a
block value too). A field line
inside a child heading of the Entry, in a code block or in a block quote does not count. A `**Size:**` line with
nothing after its label is refused with `found no value`, its `next:` `write one of S, M after the field's name:
**Size:** S`; followed by an `S` line, its `found` adds `; the lines below are read only for a text field`; an
`**Owner:**` line with nothing after it and no block is `found no value`, its `next:` naming the label; no message
of `E-SHAPE-FIELD` holds `an empty rest of the line`. `tessr mint tasks --provisional "Ship it"` writes `**Minted:**`
with nothing after the label; `tessr sync` grants it and writes `**Minted:** <the grant day>` on that line, the day
the Ledger's `granted` file records for the row, and the commit of its output passes `check --tree staged`;
`sync --plan` lists `would write Minted: <day> docs/tasks.md:<line>`; a `**Minted:**` line the author filled before
the sync is left as written. With `**Minted:**` empty, or holding another day, on a granted row, `fix --plan`
prints the diff rewriting that line to `**Minted:** <the grant day>`, exits as `check --tree worktree` does (0 on
this fixture, every other line filled), and `git apply` of it makes `check --tree staged` pass once staged; for
`**Due:** 2026-02-30` and `**Size:** XL` it plans nothing, lists each in `--json`'s `fix_plan.shapes`, counted in
`fix_plan.not_planned`, and prints
`(each offers a choice or no rewrite: tessr check lists them, tessr check --tree staged the 1 shape finding)`. Declaring `values`
without `value = "enum"`, `cites` on a `date` field, or a `cites` key that is not declared is refused
`E-CONFIG-SEMANTIC`.

## AC-163 — The Entry cap

The cap is the shape's `max_entries`. On a temporary heading-row Registry declaring
`shape.max_entries = 3`: a staged tree whose file holds 4 rows is refused `E-SHAPE-COUNT` once, located at
the fourth row's heading, naming the cap and the count; 3 rows pass; with 3 rows in the working tree's file,
`tessr mint` refuses `E-MINT-COUNT` before allocating, so the Ledger's counter is unchanged; after one row is
removed, the mint succeeds. The same holds for a temporary directory Registry, counting its Entry files in
path order. Declaring `max_entries` on a durable Registry is refused `E-CONFIG-SEMANTIC`.

## AC-164 — The Entry and section line caps

The caps are the shape's, for an Entry and for a section. On a heading-row Registry
declaring `shape.max_lines = 6`: a row whose lines, from its heading to its last non-blank line, number 7 is
refused `E-SHAPE-LINES` in a staged tree, located at its heading, naming 7 and 6; a row of 6 lines followed by
blank lines passes; the working tree allows it. On a directory Registry declaring a section `title =
"Context"` with `max_lines = 3`, a document whose `Context` section runs 4 lines to its last non-blank line,
a subheading's lines included, is refused `E-SHAPE-LINES` at that section's heading, and one of 3 passes.

## AC-165 — Every Ledger row records its grant date

Every Ledger commit holds a `granted` file, one `<n>\t<YYYY-MM-DD>` line per row, sorted by number: a mint
records the minting clone's UTC calendar day, read once for the group commit; the rows a Ledger's creation
adopts record the UTC committer day of the default-branch commit the adoption reads, so two clones creating
that Ledger still build the same object; `tessr adopt` records the adopting clone's UTC day; `relink`,
`retire`, `sync` and a reset keep every recorded date. A Ledger head that holds rows and no `granted` file is
no Ledger head: `tessr check`, `tessr setup converge` and its `--plan`, and a mint of that Registry whose own preconditions
pass each refuse it `E-ALLOC-REGRESSION` at its ref, naming it no Tessera ledger commit, and write nothing; in the
clone that saw that head as its last-seen one too, `tessr mint` of another Registry exits 0, and `tessr setup converge`
converges every other Registry. No commit's own date changes from `0 +0000`.

A `granted` file that does not date each row once is no Ledger head. On a fixture whose Registry
`adr` holds rows 1 to 3, its Ledger ref moved by hand to a commit that differs from its head in its `granted` file
alone, in three variants: the line of row 2 left out; the line of row 2 written twice; a line `9\t2026-01-01` added
for a number that is no row:
- in each variant, `tessr check`, `tessr setup converge` and its `--plan`, and `tessr mint adr "x"` each refuse
  `E-ALLOC-REGRESSION` at `refs/tessera/alloc/adr`, naming the commit no Tessera ledger commit, exit 1, and write
  nothing; none ends `E-ENGINE-INTERNAL`;
- `tessr mint` of another Registry exits 0, and `tessr setup converge` converges every other Registry;
- no output of any command gives row 2 a grant day;
- with the three lines of the head written in another order and nothing else changed, every command answers as it
  does on the head itself.

## AC-166 — The age notice of tessr status

On a fixture with a Temporary registry declaring `max_age = 30`, whose default branch's commit C has the
committer date 2026-10-28 (UTC) and whose Ledger records `JOB-1` granted 2026-09-27, `JOB-2` granted
2026-09-28 and `JOB-3` granted 2026-09-01 but removed from C's tree: `tessr status` exits 0 and prints exactly
one notice, `notice[age]: JOB-1 "<title>": granted 2026-09-27, 31 days before the default branch (2026-10-28);
limit 30 days`, followed by `next: close it (remove its entry), or move what it
holds to a durable registry`; `JOB-2` (30 days) and `JOB-3` (not in C) give none; `--json` carries `notices`
with `address`, `title`, `granted`, `commit`, `commit_date`, `age_days` and `max_age`; the output is identical
whatever the machine's clock says, and with the system clock set a year ahead; `check`, `setup validate`, the hook and
the Action print no notice and their exit codes are unchanged; a Registry without `max_age` gives none, and
`max_age` on a durable Registry is refused `E-CONFIG-SEMANTIC`.

## AC-167 — Relative markdown links land

In a tracked `docs/guide.md` of the Citation scope: `[a](other.md)`, `[b](../README.md)`,
`[c](/docs/dir/)` and `![d](img/x.png)` pass when those paths are tracked in the Judged tree (a directory
holding tracked files counts); `[e](missing.md)` and `[f](../../outside.md)` are each refused `E-LINK-TARGET`
(exit 1, in every tree) at the link's line and column, naming the resolved path; `[g](https://example.com/x)`,
`[h](mailto:a@b)`, a link inside a code span or a fenced block, and every link in an excluded or history file are
not judged; a reference definition `[r]: missing.md` is judged like an inline link; a percent-encoded
`my%20file.md` resolves to `my file.md`.

## AC-168 — Anchors land

In `docs/guide.md` holding the headings `# Guide`, `## Two words`, `## Two words` and `<a id="custom"></a>`:
`[x](#guide)`, `[x](#two-words)`, `[x](#two-words-1)` and `[x](#custom)` pass; `[x](#two-words-2)` and
`[x](other.md#nothing)` (with `other.md` tracked and holding no such anchor) are refused `E-LINK-ANCHOR`
naming the file and the fragment; in a non-markdown text file of 10 lines, `#L10` and `#L2-L4` pass and `#L11`
is refused; any other fragment on a non-markdown target is not judged; heading anchors are computed from the
pinned Unicode 15.0 tables, identically on every supported Python release.

## AC-169 — The list and kinds reads

`GET /v1/kinds` lists every declared Registry in key order with its prefix, title, lifetime, storage kind and
path, its counter, its count of active, retired, released and removed rows, and the Address forms it serves
(the Entry id; segments by the default form or the declared label rules; none into a table row); under `unlabelled =
"default"`, the label rules are followed by `{"form": "default", "nodes": "unlabelled"}`, and `tessr status
<registry>`'s forms end `, default (unlabelled nodes)`; and `tessr
status <registry>` prints that Registry's row as its first line, its `--json` `kind` equal to the row; `tessr
status adr --tree <rev>` then lists every allocated number in ascending order with its Address, title, state in
that tree, path and line, its `--json` equal to `POST /v1/list`'s with that `kind` added.
Through the MCP door, the `list` and `kinds` tools answer those responses verbatim, annotated read-only and
idempotent, `list` cut by count at `offset` under the door's bounds with its Truncation record; neither tool
writes anything.

## AC-170 — renumber and confirm judge with check's configuration

On a fixture whose working tree relocates registry `notes` (its `registries.notes.storage.path` changed and its files
moved, nothing else) and holds a Citation of `NOTE-1.old` whose section was renamed in place to `new` with a
changed body: `tessr fix --plan` judges with the working tree's configuration, prints `configuration:
worktree (relocates notes)`, and proposes exactly the rewrites `check --tree worktree` reports as
`E-CITE-STALE`; `tessr fix confirm NOTE-1.old --plan` judges with the working tree's configuration too, prints the
`confirm` line it would append, and writes nothing; `tessr fix renumber
NOTE-1.old=NOTE-1`, the pair to the Entry (the section keeps its anchor `{#old}`, so no other Address names it),
judges with the working tree's configuration too, appends the line `section\tNOTE-1.old\t<its title before the
change>\tNOTE-1\t\t<its body before the change>` to `.tessera/moves`, and moves no Ledger ref; with the working
tree's `.tessera/registries.toml` equal to the default branch's, `fix --plan` prints the default form.

## AC-171 — A Registry's links may be left unjudged

On a fixture declaring registries `adr` (directory `docs/adr`, `check_links = false`) and `notes` (directory
`docs/notes`, the key absent), with `docs/adr/ADR-1.md` holding `[x](missing.md)` and `[y](ADR-2.md#nothing)`,
`docs/notes/NOTE-1.md` holding `[z](../adr/missing.md)` and `[w](../adr/ADR-1.md#nothing)`, and `README.md` holding
`[v](docs/adr/gone.md)`: `tessr check` reports exactly three findings, `E-LINK-TARGET` for `NOTE-1.md`'s `z` and for
`README.md`'s `v` and `E-LINK-ANCHOR` for `NOTE-1.md`'s `w`, and none located in `docs/adr/`, in every tree. On a
File registry declaring the key, no link of its one file is judged. `tessr setup validate` accepts `check_links` as a
boolean on any Registry of schema 7 and refuses any other type with `E-CONFIG-SCHEMA`. A commit that only declares
a new Registry with `check_links = false` over a folder holding dead links is judged by its own configuration and
exits 0 with no `E-LINK-*` finding in that folder; the same key added to an already declared Registry takes effect
once it lands on the default branch, and `check --tree staged` judges the commit adding it with the old value. The
reverse, `check_links = false` removed or set `true` on `adr`, is a tightening: `check --tree staged` judges that
commit with the tree's value and reports the `E-LINK-*` findings of `docs/adr/` it now judges.

With `links.untracked = ["site/**"]` on the default branch and `site/` untracked, `docs/guide.md` linking
`../site/api/index.html#intro` and `../site/missing.html` gives no `E-LINK-*` finding, prints the line `untracked
links: 2 links in 1 file, to paths links.untracked lists (tessr check --json lists them)` after any `history:` line and
before the stamp, and `--json` lists both under `untracked_links` in location order, the first `{"path":
"docs/guide.md", "line": <l>, "column": <c>, "destination": "../site/api/index.html#intro", "resolved":
"site/api/index.html", "pattern": "site/**"}`; with no such link the line is absent and the list empty; a tracked `site/kept.md` linked as `../site/kept.md#nowhere` is `E-LINK-ANCHOR`; the same pattern
added only in a staged commit leaves both links `E-LINK-TARGET` until it lands, and removing it in a staged commit
judges them at once. A link resolving above the repository root stays `E-LINK-TARGET` whatever the patterns, its
`next:` `the target lies outside this repository: link to it by URL`, where a dead link below the root keeps `correct
the link's path, or add the file it names`, and the same target linked by URL gives no finding; and
`tessr status`'s links notice does not count a link a pattern leaves unjudged. A staged relocation of a Registry that also adds
a pattern to `links.untracked` exits 1 with `E-CHECK-RELOCATE`; one that also removes a pattern is judged as the
relocation, the removal read from the tree as a tightening.

## AC-172 — Discovered registries are drafted with links unjudged

In a repository holding `docs/adr/0001-first.md`, which links to a missing `docs/adr/gone.md`, and no `docs/rulings/`
folder, `tessr init --defaults --preset full` drafts `check_links = false` in the `[registries.adr]` table, its proposal carries
`"check_links": false` and its headline ends `links not judged`; with that link removed, the draft holds no
`check_links` line, its headline does not end `links not judged`, and `tessr status` after the landing prints no
`notice[links]` for `adr`; a preset Registry drafted at a folder holding no markdown file has no `check_links` line.
In a repository whose working tree declares a registry `specs` that the default branch's `.tessera/` does not, over
`docs/specs/` holding one markdown file with a link to a missing file, `tessr setup detect --plan` proposes the line
`check_links = false` in `[registries.specs]`, `tessr setup detect` writes it, and a second `--plan` is empty; with that line
deleted by hand the next `--plan` proposes it again until the declaration lands; for a Registry the default
branch declares, `setup detect` never proposes the key, and a `check_links = true` written by hand is never changed.

## AC-173 — The links notice of tessr status

On a fixture whose default branch's commit C declares `adr` with `check_links = false` over files holding two dead
relative links and one live one, and `notes` without the key: `tessr status` exits 0 and prints exactly one links
notice, `notice[links]: adr: 2 unjudged links would be refused`, followed by `next: list them: tessr status --json; fix
each, then remove check_links = false from [registries.adr]`; `--json` carries it in `notices` with `"kind": "links"`,
`registry`, `path`, `commit`, `"refused": 2` and the two `E-LINK-TARGET` or `E-LINK-ANCHOR` findings in `check`'s shape;
after both links are fixed and the fix lands, the head reads `notice[links]: adr: no unjudged link would be refused`
with `next: remove check_links = false from [registries.adr]: every link it holds lands`; a link fixed only in the
working tree changes nothing; an age notice of the same run precedes it; `check`, `setup validate`, the hook and the
Action print no notice and their exit codes are unchanged.

## AC-174 — Adopting under a number the name contradicts is refused

In a registry `adr` declared with the default template `{PREFIX}-{n}.md` and a counter at 28, `tessr adopt
docs/adr/ADR-5-retry-budget.md docs/adr/notes.md` exits 1 with `E-ADOPT-NAME-NUMBER` located at
`docs/adr/ADR-5-retry-budget.md`, naming `{PREFIX}-{n}-{title}.md` and the number 5, with `next: to adopt it as ADR-5,
the number its name states: mv docs/adr/ADR-5-retry-budget.md docs/adr/ADR-5.md && tessr adopt docs/adr/ADR-5.md --plan;
to number every such file by its name: declare {PREFIX}-{n}-{title}.md as registries.adr.storage.file_name, which
takes effect once .tessera/registries.toml lands on the default branch; if it is no record: exclude it in
registries.adr.storage.exclude`, whose first command line, run as printed
and followed by the apply its plan names, exits 0 and adopts `ADR-5` at `docs/adr/ADR-5.md`; no Ledger ref moves and
`notes.md` is not adopted; `--plan` refuses the same way and writes nothing; `adopt docs/adr/notes.md` alone adopts it
as `ADR-29`; with `file_name = "{PREFIX}-{n}-{title}.md"` declared, the same file adopts as `ADR-5`;
`docs/adr/2024-roadmap.md` under the default template is refused naming `{n}-{title}.md` and 2024;
`docs/adr/2026-08-18-v1.md` and `docs/adr/2026-09-01-v2.md`, whose names hold a date lead, are no number under any
template, declared or a candidate: `tessr adopt --plan` lists each `would adopt ADR-29 docs/adr/2026-08-18-v1.md (not
numbered: a date)` and `ADR-30` for the other, exits 0, and the apply adopts them so; the refusal of `2024-roadmap.md`,
with those two files beside it or alone, has `next: to adopt it under the counter's next number, its name stating none:
mv docs/adr/2024-roadmap.md docs/adr/roadmap.md && tessr adopt docs/adr/roadmap.md --plan; or exclude it
(registries.adr.storage.exclude)` and names no template, since the number it would read, 2024, is a year; with
`ADR-6-a.md` and `ADR-6-b.md` beside `ADR-5-retry-budget.md`, the refusal's `next:` names no template either, since
`{PREFIX}-{n}-{title}.md` would number two files 6; with `ADR-5` granted at `docs/adr/ADR-5.md` and `0005-use-kafka.md`
staged, `tessr check` names `tessr adopt docs/adr/0005-use-kafka.md --plan` for it, and the adoption's refusal has
`next: to adopt it under the counter's next number, its name stating none: git mv docs/adr/0005-use-kafka.md
docs/adr/use-kafka.md && tessr adopt docs/adr/use-kafka.md --plan; or exclude it (registries.adr.storage.exclude)`,
naming no template, since `{n:04}-{title}.md` would give it the number `ADR-5` holds, and its first command line, run as
printed and followed by the apply its plan names, adopts the file under the counter's next number; no `next:` of this
criterion, run as printed, leads to `E-CONVERGE-DUPLICATE` or grants a year as an id; with `policy.adopt_on_commit =
true`, a commit staging `ADR-5-retry-budget.md` is refused with the same code and no Ledger head moves; `tessr setup
detect adr --plan`, when its proposal keeps the default template, labels the file `numbered 5 by
{PREFIX}-{n}-{title}.md, a template this registry does not declare`.

## AC-175 — A link destination is not a Citation

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

With registry `notes` (prefix `NOTE`) declared and `NOTE-11` bound at `notes/NOTE-11.md`, a tracked
`docs/plan.md` holding `[NOTE-11](../notes/NOTE-11.md)`, `![d](../notes/NOTE-11.md#intro)`, `[x](NOTE-12.md)` and the
reference definition `[r]: ../notes/NOTE-007.md`: the Citation table holds exactly one Citation located in
`docs/plan.md`, `NOTE-11` at the first link's text; `check` reports no `E-CITE-SECTION`, `E-CITE-UNKNOWN` or
`E-CITE-PADDED` from any destination, and judges each destination by C5 alone (`E-LINK-TARGET` for `NOTE-12.md`
and `NOTE-007.md`, `E-LINK-ANCHOR` when `notes/NOTE-11.md` holds no `intro` anchor); `brief NOTE-11` lists
`docs/plan.md` once among its citers; `fix renumber` and `registry migrate` leave every destination byte-unchanged,
`registry move` rewrites a destination only when its target moves (AC-131), leaving the dead ones unchanged, and `sync` only when
its target is a draft file it renames (AC-276), the destinations above all byte-unchanged by it; the same tokens
written in prose outside a link are judged as citations. `registry move` rewrites exact
links.

## AC-177 — tessr fix --plan plans each single rewrite and gives every finding its rewrites

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a working tree holding one `E-CITE-STALE` Citation, one zero-padded lookalike `see ADR-007` with no segment,
one lookalike `ADR-007.2` with a segment, one `E-CITE-IDENTITY` and one `E-LINK-TARGET`: `tessr fix --plan`
prints a unified diff rewriting exactly the stale Citation to its proven Address and `ADR-007` to `ADR-7`, then
`fix: 2 planned, 3 not planned (each offers a choice or no rewrite: tessr check lists them)`, and exits 1; `git apply` of
that diff followed by `tessr check` reports exactly the three unplanned findings; the working tree, the git index
and every ref are byte-unchanged by `fix --plan`; its `--json`'s `fix_plan.rewrites` gives each finding `rewrites`, one entry for the
two planned, three for `ADR-007.2`, none for the link; the `next:` of `see ADR-007` names `ADR-7` alone and no code
span; `tessr fix` takes no `--tree` and no `--changed`, each refused `E-CLI-USAGE` and exit 1, as every usage
error does, since a fix is an edit of the working tree; with no finding the diff is empty, the count line reads
`fix: 0 planned, 0 not planned`, with no parenthesis, and it exits 0.

## AC-178 — move leaves untracked candidates

In a Registry whose storage holds two tracked bound entries and one untracked candidate `draft.md`, `tessr registry move
<registry> --path <new> --plan` exits 0, lists `draft.md` under `untracked` and plans no `git mv` for it;
the move without `--plan` leaves `draft.md` byte-unchanged at its old path and moves the two entries; the same holds under
`--template`, where `draft.md` stays in the Registry's folder; the same draft tracked (staged or committed) is
refused `E-MIGRATE-STATE` naming it, and an unbound Entry still is.

## AC-179 — Required sections, their order and closed headings

On a directory registry `adr` whose Document form reads headings `number` `"{label}. "`, declaring sections
`label = "1"`/`title = "Context"`, `label = "2"`/`title = "Decision"`, and `title = "Notes"` with `required =
false`, and `headings = "closed"`: in a staged tree, a document holding `## 1. Context`, `## 2. Decision` (each
with a line of text) passes, as does one adding `## 3. Notes` after them and one holding `### Detail` under
`## 2. Decision`; each of these is refused `E-SHAPE-SECTION`, naming the section, expected and found: a document
without `## 2. Decision` (at its title), one holding `## 2. Decision` twice (at the second), one holding `## 2.
Decision` before `## 1. Context` (at `## 1. Context`), one holding `## 1. Background` in place of `## 1.
Context` (twice: at it, an undeclared heading, and at the title, `Context` absent), one whose `## 1. Context` holds only blank lines (at it), and one
holding `## 4. Extra` (at it); with `headings = "open"`, `## 4. Extra` passes anywhere and the others are still
refused. In the working tree each is allowed. `tessr mint adr "New"` writes the title, a blank line, `## 1.
Context`, a blank line, `## 2. Decision` and a blank line, and that file is refused twice at a staged commit
(both sections empty). On a heading-row Registry, the same sections are the row's child headings one level
below the row. A section `label` on a Registry whose Document form reads no heading label of that shape is
refused `E-CONFIG-SEMANTIC`.

## AC-180 — A shape enforced on new entries, and its notice

On a default branch whose history is commit P (registry `notes`, entries `NOTE-1` and `NOTE-2`, neither
holding the field `Owner`, and `README.md` citing `NOTE-1`), then commit B declaring `[registries.notes.shape]`
with `enforce = "new"`, the field `Owner` and `cited_from = ["notes"]`, then commit N adding `NOTE-3` without
`Owner` and a line `see NOTE-2` to `README.md`: `check --tree staged` of N's tree refuses `NOTE-3`
(`E-SHAPE-FIELD`) and the new `README.md` line (`E-CITE-FROM`) and nothing else: `NOTE-1`, `NOTE-2` and the
older `README.md` line are grandfathered. A later commit changing `NOTE-1`'s bytes keeps it grandfathered, and
an exact move of `NOTE-2` keeps it grandfathered. Two clones at the same coordinate give byte-identical output.
`tessr status` prints one notice, `notice[shape]: notes: 2 grandfathered entries and 1 citation would be
refused`, with the `next:` setting `enforce = "all"`, and exits 0; its `--json` names P, the commit before B, as
that notice's `baseline` and lists the three findings under it; with `NOTE-1` and `NOTE-2` given an `Owner` line and
the old Citation removed, the head reads `notice[shape]: notes: no grandfathered entry or citation would be refused`. With `enforce = "all"` landed after B, every
one of those entries and citations is judged and no notice is printed. A configuration with `enforce` set to
any other value is refused `E-CONFIG-SCHEMA`. `E-SHAPE-COUNT` is the same with and without `enforce = "new"`.
In one commit: B's configuration and `NOTE-3` staged together on P, `check --tree staged` refuses `NOTE-3` and
grandfathers `NOTE-1` and `NOTE-2`, its `--json` naming P as the baseline, `"baselines": {"notes": "<P>"}`; landed,
`check --tree default` gives the same findings with the same baseline. In a repository whose root commit declares
`notes` under `enforce = "new"`, that root commit is the adoption: the entries its first adoption adopts are
grandfathered,
`check --json` gives `"baselines": {"notes": "<the root commit>"}`, and `"tree"` before it lands, and `tessr status`
prints the notice with `"baseline"` that commit. A `README.md` line of P citing `NOTE-1` and a section `DEC-1.decision`
of another Registry, `decisions`, whose heading and text a change then rewrites, stays grandfathered once `tessr fix
renumber DEC-1.decision=DEC-1.outcome` has rewritten that line: `check --tree staged` then exits 0.

## AC-181 — detect proposes an Entry shape

On a File registry of heading rows `notes` declaring no shape, whose 4 rows each hold `**Date:** 2026-10-0<n>.`
and `**Done when:** <text>`, 2 of them `**After:** NOTE-<m>.`, and none a child heading: `tessr setup detect notes
--plan` exits 0, writes nothing, and its diff adds exactly `[registries.notes.shape]` with `headings =
"closed"`, a required `Date` field with `value = "date"`, a field `After` with `required = false`, `value =
"addresses"` and `cites = ["notes"]`, and a required `Done when` field, in that order of first appearance; its
coverage prints the observed longest row's line count and the Entry count, and no cap, `enum`, `granted` or
`cited_from` is proposed. On a directory Registry whose 3 documents each hold the headings `## Context` and `##
Decision` in that order, the proposal declares both sections by title, required; with one document holding
them in the other order, neither section's order is agreed and the coverage names the documents; with one
row holding `**Date:**` twice, the proposal adds `enforce = "new"` and names that row and its finding. A
Registry that already declares a shape gets no shape diff, and the output lists each of its rules with the
entries it refuses. Without `--plan` it writes exactly the planned diff, and a second `--plan` is empty.

The Entry shape is proposed on request. Without `--shape`, `tessr setup detect`, `tessr setup
declare` and `tessr init`, as a plan or not, write no `shape` table for a Registry that declares none and print no
`shape:` line for it; `tessr setup detect <registry> --shape` proposes what this criterion describes; a Registry that
declares a shape keeps its report of the entries each rule refuses, with the option and without it.

## AC-182 — check judges a proposed file before it is written

On a working tree where registry `notes` declares the field `Owner` and `docs/notes/NOTE-1.md` holds it: `tessr
check --propose docs/notes/NOTE-1.md` with the file's own bytes on standard input exits 0; with the `Owner`
line removed it exits 1 with `E-SHAPE-FIELD` located in that path, though `check --tree worktree` allows the
same bytes once written; with a line citing `NOTE-99`, never allocated, it exits 1 with `E-CITE-UNKNOWN`; with
bytes deleting a section another file cites, it exits 1 with that Citation's `E-CITE-IDENTITY`, located in the
other file: the section existed where the citing line was written, so the verdict is the identity judge's,
the one `check --tree staged --changed` gives for the same bytes staged. A proposed `docs/notes/new.md` the
disk does not hold is refused `E-ENTRY-UNREGISTERED`, and is not
refused under `policy.adopt_on_commit = true`. After each run the working tree, the git index and every ref
are byte-unchanged; the stamp's coordinate line under `--verbose` ends `; proposed: <path> <blob id>`; `--json` equals the engine's `POST
/v1/check` response for `"propose": {"path", "text"}`. `--propose` with `--tree staged`,
with a path under `.git` or outside the working tree, or with standard input that is not UTF-8 exits 1 with
`E-CLI-USAGE`.

## AC-183 — An engine that cannot start ends the wait

In a repository whose engine dies at every start (its start replaced by one that exits before it takes the lock),
`tessr status` exits 2 with `E-ENGINE-UNREACHABLE`
located at `.git/tessera/engine.json`, no sooner than 15 s and no later than 18 s after it started; its `found`
reads `no answer within 15 seconds after <k> engine starts` with k from 2 to 7, or `after 1 engine start`,
`engine.log` holds exactly k
start failures, and its `next` names `.git/tessera/engine.log`; 2 s after it exits no engine process of the clone
runs. A client whose engines each start, take the lock and die within 1 s fails at the same deadline, the first
start plus 15 s, never later. With the engine's own start, the same command starts exactly one engine and exits 0.

A setting the engine reads that is not a value of its kind is refused before any engine starts: with
`TESSR_ENGINE_IDLE_SECONDS` set to `bogus`, to `inf`, to `nan` and to `0`, with `TESSR_MINT_RETRY_SECONDS` set to `-1`
and with `TESSR_RECORD_CACHE_BYTES` set to `1.5`, `tessr status` exits 1 within 1 s with `E-CONFIG-ENV` located at the
variable's name, its `found` the value and its `next` naming the variable and its default, and no engine process of the
clone runs; an engine started directly under such a value writes that refusal to `engine.log` as one line and exits
without taking the lock.

A client that cannot create its socket fails at once. In a client process where the creation of a
socket is refused (a shim whose `socket.socket` raises `OSError`), `tessr status`, with an engine of the clone running
and with none, and `tessr system engine stop`, with one running, exit 2 with `E-ENGINE-UNREACHABLE` located at
`.git/tessera/engine.json`, sooner than the 15 s start deadline after their spawn: the message is `this process cannot
create a socket`, `expected` is `a TCP socket to reach the engine at 127.0.0.1`, `found` is the refusal's type and text
and names no count of engine starts, and `next` is `let this command create a TCP socket, which is how it reaches its
engine at 127.0.0.1, then run it again`. With none running, none runs after the command and `engine.log` gains no line;
with one running, it receives no request from the command and still serves the next one, sent without the shim. A
connection that is refused, reset or timed out is still tried again within the start deadline, as above. The hook door
and the completion callback, in such a process, exit 0, print what they print for an engine that does not answer, and
start no engine. `tessr system engine stop` with no engine running answers as it does without the shim. On the machine
of AC-188, `tessr status` run with no `SYSTEMROOT` in its environment fails the same way with no shim, its `found`
naming `[WinError 10106]` and ending `, with no SYSTEMROOT in this command's environment`, its `next` `set SYSTEMROOT to
the Windows directory (C:\Windows on most machines) in the environment that runs this command, then run it again`.

## AC-184 — One commit, one verdict, whatever the clone judged before

In a repository whose `.git/info/attributes` holds `*.md text eol=crlf` (CR LF working-tree bytes over LF
blobs, the shape of Windows' `core.autocrlf=true`), where `docs/plan.md` cites `DEC-3.decision` and a later
commit renames that heading to `## Verdict` with its body unchanged, every file then checked out again:
`check --tree HEAD` in a fresh clone, in a clone that ran `check --tree worktree` first and in one that ran it
with an editor buffer of `docs/plan.md` overlaid, prints byte-identical findings, exactly one `E-CITE-STALE`
naming `DEC-3.verdict`, and exits 1; `check --tree worktree` on that clean checkout prints the same finding. The
same holds with `.git/info/attributes` holding `*.md filter=strip`, `filter.strip.clean` stripping trailing
spaces, and the working-tree copy of the cited body carrying trailing spaces. After every judgement of the
working tree, every derived-index record whose key holds a git blob id holds the value recomputed from `git
cat-file blob <id>`, the repository's object store holds exactly the objects it held before, and no scratch
object directory remains. A Derived index laid out before AC-295 (records under `index/<kind>/`), or held under
another build's directory, is pruned at the engine's start and none of its records is read. A tracked symbolic link checked out under `core.symlinks=false` is
excluded from the working-tree judgement as from HEAD's. `tessr fix` under `filter=strip` is
refused `E-REWRITE-FILTER` naming `docs/plan.md`, with no byte of any file written; under `eol=crlf` alone it
rewrites the Citation and every other line of the file keeps its CR LF.

## AC-185 — A line-ending flip keeps a proof exact

With `core.autocrlf=false` and no attributes, an Entry cited at `DEC-3.decision`, and one commit that renames
`## Decision` to `## Verdict` and rewrites the whole Entry from LF to CR LF line endings, its text otherwise
unchanged: `check --tree HEAD` exits 1 with exactly one `E-CITE-STALE` naming `DEC-3.verdict`, the finding the
same rename gives without the flip; the same holds for a flip to bare CR, and for a flip in the commit that moves
the cited section unchanged to another slot (R1, followed); a commit that only flips line endings leaves the
Citation resolving silently; a commit that flips them, renames the heading and adds one character to the body
gives `E-CITE-IDENTITY`. A node-facts record holds the same body hash for the LF, CR LF and bare-CR copies of one
body.

## AC-186 — A checkout holds its commit's bytes

The repository's root `.gitattributes` holds exactly these lines, in this order: `* text=auto eol=lf`,
`tests/fixtures/** -text`, then an empty line and the block `tessr setup converge` writes for the Global registry's
files: `# tessera:begin (registry files whose rows git merges by union)`, `/docs/lexicon.md merge=union`,
`/src/tessr/manual/words.md merge=union`, `# tessera:end`. A clone made with `git -c core.autocrlf=true clone` (on Linux, and on Windows with
the installer's defaults) has an empty `git status`, no CR byte in any file of `src/`, `ci/`, `tools/`, `tests/`
or `action.yml`, every file below a `-text` pattern byte-identical to its blob, and the same `build_digest()` as
a clone made with `core.autocrlf=false`; `git add --renormalize .` in a fresh clone stages nothing; `tessr check
--tree default` on this repository exits 0.

## AC-187 — Names tessr admits are portable

On Linux, where every name below can be created: `registries.adr.storage.path` set to `docs/con`, `docs/a:b`, `docs/adr.`
or `docs/adr ` is refused `E-CONFIG-SCHEMA` (format `tessera-storage-path`) at that key; two registries stored at
`docs/ADR` and `docs/adr` are refused `E-CONFIG-SEMANTIC` S3; the templates `LPT{n}.md` and `{n}-{title}?.md`
are refused T5. Under `{n}/{title}.md`, `tessr mint adr "Con"` is refused `E-MINT-TITLE` with no Ledger ref
moved, and `tessr mint adr "Console"` writes `4/console.md`; under the default template, with a tracked
`docs/adr/adr-4.md` that the template does not number, minting `ADR-4` is refused `E-MINT-EXISTS` with no Ledger
ref moved. Under `{n}-{title}/README.md`, a candidate `7-aux./README.md` is refused `E-FORM-PORTABLE` located at
its path by `tessr adopt` and named by `adopt --plan`; under `{n}/{title}.md`, a bound `7/nul.md` committed
before the rule makes `check --tree HEAD` exit 1 with `E-FORM-PORTABLE` at that path, and after `git mv
docs/adr/7/nul.md docs/adr/7/null.md` and a commit, `check` exits 0 with `ADR-7` bound at the new path. The
heading `## Con` keeps its slug Address `con`. Every outcome is the same on macOS and Windows.

## AC-188 — The commands run on Windows and write true bytes

On a Windows machine (Python 3.12, Git for Windows 2.34.1 or later with the installer's defaults, so
`core.autocrlf=true`), at a named commit, in a fresh repository and with tessr installed by `pip`: `tessr --help`
exits 0; `init`, `setup converge`, `mint adr "Use → Postgres 中"`, `setup hooks` run twice (the second replaces
its own hook and exits 0), a commit through the hook, `check --tree worktree`, `status --json` piped to a file, and
`system engine stop` each exit 0; the Entry, `.git/hooks/pre-commit`, `engine.json` and every derived-index record hold
no CR byte; `write_atomic` of `b"one\ntwo\r\nthree\n"` stores exactly those bytes; the piped `status --json`
is valid UTF-8 holding the title; a second engine started while one serves exits without serving, and an engine
killed with `taskkill /F` releases the lock, so the next command starts a new one; the LSP door answers
`textDocument/hover` on a Citation in a document opened as `file:///c%3A/<path>` and as `file:///C:/<path>`.
The run is published with its commit, machine, Windows build and Python versions.

## AC-189 — The test suite runs honestly on Windows

On the machine of AC-188, at a named commit: `pytest -m "not slow"` collects the same test ids as on Linux at
that commit, and every test of the modules of slugs, templates, forms, configuration, bounds, the CI-clone and
door-rate-limit scorers, the engine, mint, check, identity, the LSP door and the MCP door passes, each test
finishing within its own timeout, never hanging; the sandbox environment carries `SYSTEMROOT`, `WINDIR`, `TEMP`,
`TMP`, `USERPROFILE`, `PATHEXT` and `COMSPEC` and sets `PYTHONUTF8=1`; no test file calls `write_text(`, every
fixture file being written as LF bytes by one shared helper; captured output is decoded as UTF-8; command shims
are Python files with a `.cmd` wrapper and `PATH` is joined with `os.pathsep`; engine liveness is probed through
the engine lock, never `os.kill(pid, 0)`; the file-mode assertion runs on POSIX only; the MCP pipe probe uses
`PeekNamedPipe`; a symlink test is skipped when `os.symlink` raises; a test that serves the engine on a thread of its
own process ends that engine as teardown does, by the stop request and the release of its lock, and asserts that the
serving thread has ended, and none runs `tessr system engine stop` against such an engine but the test of AC-192's
refusal of a process that still runs. On Linux the same suite passes with the same test ids.

## AC-190 — Concurrent readers and writers on Windows

On the machine of AC-188: while a reader holds `engine.json`, or a derived-index record, open through Python's
`open()` for 200 ms, a `write_atomic` of it completes and leaves the new bytes; held for 5 s, the write fails
after 2 s with `E-ENGINE-INTERNAL` naming the path, the old bytes intact. Two threads of one engine writing one
index record 1 000 times each leave a record equal to one of the values written and no temporary file; on Linux
the same test passes. Two writers of the same loose object, racing, both return its id and leave no temporary
file. An engine started by a client in a console has no console window of its own, survives a `CTRL_C_EVENT`
sent to the client's process group, and survives the client's job object being closed.

## AC-191 — Byte determinism across Linux and Windows

AC-184's scenario passes on Linux and on Windows in a sandbox whose gitconfig sets `core.autocrlf=true`, and
on Linux through `*.md text eol=crlf` too. `tessr init --defaults` writes `.tessera/registries.toml`
with LF only, byte-identical on both OSes; `tessr setup detect` on a CR LF
`registries.toml` writes its inserted lines with CR LF and leaves every other byte unchanged, on an LF one with
LF; `tools/unicode15/generate.py` run on Windows regenerates the committed `unicode15.py` byte for byte.

## AC-192 — The package runs on Windows as on Linux

On a Windows machine, at a named commit published with its coordinate: the whole suite, slow marks included,
passes; `tessr check --tree default` on this repository prints the same bytes and exits the same code as on
Linux at that commit; the Action's script, run under Git Bash with `RUNNER_OS=Windows`, installs into the venv's
`Scripts\`, appends that directory to `GITHUB_PATH` as a Windows path (a drive letter and `\`), judges and exits
as on Linux, fails `install` naming the command and its exit code when `python` runs no Python, and leaves no
engine of the clone running after `stop`; `action.yml` holds no platform refusal; an engine that will not stop is reported with
the Resource Monitor step that finds the lock's holder, naming no pid (AC-242), and every path in a message is written with `/`;
`tessr system engine stop` prints `engine stopped` only once the engine's process has ended, so that the clone's
`.git/tessera` is deleted, and the clone moved, by the command that follows it, and `tessr setup clear` leaves no
`engine.log`; every process that runs a clone's engine is the one `engine.json` names, when the client runs from a
virtual environment too; an engine that released its lock and whose process still runs 15 s after the stop fails it
`E-ENGINE-STOP`, exit 2, located at the engine log, its `found` ending `the engine released its lock and its process
still runs 15 seconds later`, its `next` `Resource Monitor (resmon), CPU, Associated Handles, searching engine.log,
lists the processes that hold an engine log; end the one whose handle name is <log path>`, naming no pid, its test
running the stop against an engine a test serves on a thread of its own process: the stop waits for the process
`engine.json` names whoever hosts the engine, so it fails this way with the lock released and the serving thread
ended; a command-line path on another drive is refused
`E-CLI-USAGE`; two MCP door processes appending 1 000 calls each to one call log leave 2 000 whole lines; the
measurement tools that need strace or POSIX shims are declared Linux-only in their own documentation and skip
with that reason elsewhere.

## AC-193 — Only the engine's own account reads its key or takes its port

On Linux, in a clone whose `.git/tessera/` is mode 0755, under a umask of 000 and of 022: `engine.json` is a
regular file of mode 0600 owned by the engine's user. On Windows, in a clone made below a directory whose
inherited ACL grants `BUILTIN\Users` read (`C:\` gives it), `engine.json` holds a protected DACL with exactly one
ACE, full control for the engine process's user SID (`D:P(A;;FA;;;<user SID>)` read back as SDDL), and no
inherited ACE; the temporary file it is renamed from carries that DACL from its creation. While the engine
serves, a second socket that sets `SO_REUSEADDR` and binds the engine's `127.0.0.1:<port>` is refused
(`EADDRINUSE` on Linux, `WSAEACCES` on Windows), and a client request still reaches the engine. A request whose
proof is computed under a key that differs from the file's in its last character is refused 403 like a request
without one. The test passes
on Linux and in a published Windows run, with its commit, machine, Windows build and Python versions.

## AC-194 — Derived-index records are written without fsync

A derived-index record is written to a temporary file in its own directory and renamed into place, with no
`fsync` of the file or of the directory; every other file tessr writes (a working-tree file, `engine.json`,
the commit hook, an agent file) keeps its `fsync`. The reader accepts a record only when its bytes end with one
newline and hold no other, parse as JSON and carry the requested key; anything else is a miss, recomputed by the
request that needed it and written in its place. On a fixture whose index records are replaced in turn by an
empty file, by their bytes truncated at every offset (the closing brace kept, only the trailing newline
removed, included), by as many zero bytes as they held and by another record's bytes, every `status`,
`resolve`, `check` and `brief` answer is byte-identical to the answer with the index deleted, and after the
request each such file holds the complete record. The records lie under the build's directory,
`index/<build>/` (AC-295): an index deleted under a running engine is rebuilt there by that engine's next answers,
and the next engine start keeps every record of it. Temporary files a killed engine left under the build's
directory are deleted at engine start, once the engine holds its lock. During `check --tree default` on the
fixture with the index deleted, `os.fsync` is called on no path under `$GIT_DIR/tessera/index/`.

## AC-195 — Entry reads do not grow the process count

On a staged tree and on a commit tree, every Entry's bytes that `check` reads, for the judgement of entries and
for the identity of cited sections alike, are read through one `git cat-file --batch` per Judged tree.
`check --tree staged --changed`, `check --tree HEAD` and `check --tree default` on a fixture Registry of 5
entries and on the same fixture grown to 50 (each Entry cited once, by a section Address, from another Entry)
spawn the same number of `git cat-file` processes, counted by wrapping the engine's git runner, and their
answers are byte-identical to those of reading one Entry per process. Measured, not asserted in the suite:
on the corpus `tools/measure/perf_corpus.py --docs 1000 --commits 1000 --seed 2` generates, `check --tree staged --changed`
after a one-file edit, warm index, takes under 2 s at the 95th percentile over 20 runs on the reference
machine.

## AC-196 — One history pass per storage path and tip

At a judged tip, every cited Entry's timeline (a document's chain of first-parent changes, and a heading row's)
is derived from one `git log --first-parent` of its Registry's storage path at that tip, recorded per storage
path and tip in the Derived index; at a new tip whose recorded tip is on its first-parent chain, only the
range between the two is read and joined to the recorded history. On a fixture Registry of 5 cited entries and
on the same fixture grown to 50, `check --tree default` with the index deleted runs one such `git log` per
storage path; after one more commit on the first-parent chain, the next `check` reads that one commit's range
only (its `git log` names `<old tip>..<new tip>`); after a tip off the recorded tip's first-parent chain, it
reads the whole log again. Every timeline and every verdict of `check` is byte-identical to those of one log
per Entry, on these fixtures and on this repository's default branch.

## AC-197 — The engine's record cache

The engine keeps the derived-index records it reads and writes, decoded, in one cache keyed by the record's
kind and key and bounded by a declared byte budget, the encoded size of the records it holds (64 MiB by
default; the least recently requested evicted first, a request never evicting a record it touched); a File registry's row table is held as its row objects, so
reading it decodes nothing. A cached value is immutable: nothing a request does to an answer changes what a
later request reads. `tessr system index rebuild` empties the cache with the directory. With the budget set to 0 and
at its default, every answer of `status`, `resolve`, `check`, `brief` and the language server's hover on the fixed
corpus below, each asked twice, is byte-identical, every CLI answer exits 0, and at least one hover answers a node;
the corpus is
built by the test from bytes the test holds, so its size never changes with this repository's documents, and holds,
in a local-mode repository of at least three commits: a directory Registry of at least three entries and a File
registry of heading rows of at least three rows, every Entry bound; a Global registry with one name, which `brief`
is asked for; citations of entries without a section and with a section, of both registries, at least three of each,
on prose lines of a document no Registry holds, each `resolve`d, its Entry `brief`ed and its token hovered; one cited
section retitled in place by a commit after the Citation's, so its lineage is followed; one citing file changed by a
commit after its citations were introduced, so its attribution is extended from the previous tip; one Entry file
moved by an exact move after it was cited and the move recorded by `tessr sync`, so its path history is walked; and one markdown link whose fragment names
a heading of another document. During the run at the default budget, the cache stores and later serves at least one
record of each of these kinds: `walks`, `nodes`, `rows`, `row-history`, `citations`, `declarations`, `anchors`,
`attributions`, `attribution-last`, `path-logs`, `path-log-last`, `timelines`, `node-facts` and `lineage`; a kind
the run cannot reach is named, with the reason, in the test's declared list of exceptions; across a session of 1 000 requests on a fixture whose records
exceed the budget, the cache holds no more than its budget after any request.
- **A scan does not empty the cache.** With the budget set to half of W, the encoded size of the records one `check
  --tree default` of the corpus stores under an unlimited budget:
  - a first such `check` keeps records totalling more than the budget less the largest record, and the cache never
    holds more than the budget;
  - a second identical `check` is served every record it asks for among those the first kept, at least one, whatever
    the order it asks in, and keeps none of its misses: after it, the cache holds exactly the records the first kept;
  - a third request asking for none of them, `check` of a corpus whose records share none, evicts only records the
    second did not ask for until its own misses fill the budget, then is refused admission, and a fourth identical to
    the third is served every record the third kept;
  - with the budget at W or more, the second is served every record it asks for;
  - every answer stays byte-identical to the one at a budget of 0.

## AC-199 — The short brief's coverage as counts

Decided by the Founder, 2026-10-28. On the coverage fixture of AC-80 (four case variants, one inside a neighbour node
and one in an excluded file, a 2-hop chain, an Entry titled as the name), `brief --short <name>` prints bytes equal to
its golden, which names the Global entry by its name where it would print its Address (AC-433): every line of the long
brief's, byte for byte, except its neighbour blocks, counted per Registry as below, and its coverage, whose case
variants and equal titles are printed as counts with no location, followed by the neighbour blocks' `list:` lines and
one `list: tessr brief <address>` line naming the long brief of the node, a Global entry's `<address>` being its name.
With 60 case variants, the coverage is the same lines with the count changed. On a brief whose coverage lists no
location and that cites and is cited by nothing, no `list:` line is printed and, for a node that is not outlined, the
short brief's bytes equal the long brief's: a row of a File registry or of the Global registry, and a retired or
removed node, keep their text under `--short`. `brief --short --json` equals the long brief's JSON with
`coverage.case_variants` and `coverage.equal_titles` replaced by their counts, the neighbour lists replaced by their
counts as below, and `list` holding a command for each count that is not zero. The MCP `brief` tool with `short: true`
answers exactly `brief --short --json`, and its answer without `short` is unchanged. On a fixture whose `ADR-6` is
cited by 1 226 lines (800 in `adr` entries, 300 in `design-notes` entries, 126 in files of no Registry) and cites 37
nodes (30 of `adr`, 7 of `design-notes`), with no case variant and no equal title, `tessr brief --short ADR-6` prints
the long brief's lines but for its two neighbour blocks and its end, which read:

```
== cites (37) ==
  adr: 30
  design-notes: 7
== cited by (1226) ==
  adr: 800
  design-notes: 300
  not in a numbered document: 126
```

and its last lines `list: tessr brief ADR-6 --list cites` then `list: tessr brief ADR-6 --list cited-by`; `tessr brief
ADR-6 --list cited-by`, run as printed, prints the first 100 citers in the long brief's order and form, then `next:
tessr brief ADR-6 --list cited-by --offset 100`, and each such `next:`, run in turn, reaches the 1 226th citer in 13
pages, the last with no `next:`; the MCP `brief` tool with `"list": "cited_by", "offset": 100` answers the same 100
citers with a Truncation record whose `next_offset` is 200, each item carrying its cited `address` and its
`"registry"`; every page of the text prints the Address line of each group above that group's first item on the page,
and counts 100 citers, never those lines; `--list` with `--short` is refused `E-CLI-USAGE`; `tessr brief ADR-6 --json`
carries `"registry"` on every item of `cites` and `cited_by`, `null` for the 126 files of no Registry, and is otherwise
unchanged; `tessr brief --short ADR-6 --json` holds `"cited_by": {"total": 1226, "counts": [{"registry": "adr",
"count": 800}, {"registry": "design-notes", "count": 300}, {"registry": null, "count": 126}]}`, `cites` in the same
shape, and `"list"` holding the two `list:` commands; on an Entry of a Temporary registry cited from outside its
Cite-from policy, the short brief counts that block too, and `tessr brief <address> --list outside-policy` pages it.
On an Entry `ADR-6` of the default form, its file 814 lines and 65 681 bytes, titled `# ADR-6 — Docs governance`
and holding `## Context` (lines 3 to 20, bytes 40 to 1 244), `## Decision` (lines 22 to 814) and, under it, `### Index`
(lines 30 to 814), each running to the end of the file as A17 extends a section, `tessr brief --short ADR-6` prints, in place of `== text ==` and the text, exactly:

```
== outline (3 sections) ==
ADR-6 · Docs governance · lines 1-814 · 65681 bytes
  ADR-6.context · Context · lines 3-20 · 1204 bytes
  ADR-6.decision · Decision · lines 22-814 · <n> bytes
    ADR-6.decision.index · Index · lines 30-814 · <n> bytes
```

each `<n>` the end less the start of the bytes `tessr resolve` gives that Address, and its list items listed by no
line; its last line is `list: tessr brief ADR-6`, printed once; `--json` holds `"outline"` with four items, the first
`{"address": "ADR-6", "title": "Docs governance", "depth": 0, "lines": [1, 814], "bytes": [0, 65681]}`, and no
`"text"`; `tessr brief ADR-6` still prints the text whole, byte-unchanged.

## AC-200 — A move with a line-ending flip is followed

With `core.autocrlf=false` and no attributes, an Entry `DEC-3` adopted at
`docs/decisions/DEC-3.md` with LF line endings, in committed, staged and working-tree variants: one step that
moves it to `docs/decisions/DEC-3-verdict.md` and rewrites every LF as CR LF, its text otherwise unchanged,
leaves `DEC-3` bound (followed) at the new path and `check --tree HEAD` (then `staged`, then `worktree`) exits 0;
the same holds for a flip to bare CR; the same move with one more character in the file reads `DEC-3` unbound plus
one unregistered file, as AC-26's move and edit; a step that moves it and adds two new paths whose bytes equal it
once every line terminator is written as LF (one of them byte-identical) reads `DEC-3` unbound, as AC-27's two
copies. `tessr sync` on the default branch records the followed move at the new path with that path's own blob
id. The verdicts are the same after deleting the Derived index, and in a clone whose Derived index was built by
the previous engine.

## AC-201 — The Prompt hint's matches

On a fixture repository with a Global registry, entries of distinct and of shared titles, a retired Entry with a
recorded successor and sections titled alike in two entries: a prompt holding a declared Address names it, inside
backticks too; the retired one names its successor; a declared name in any case and spacing names its Entry; a run of
at least half of a unique title's tokens (and at least 2) names the Entry, and a shorter run, a shared title or a
section title names nothing; an address-shaped span that does not resolve, and a quoted or backticked misspelled
name, name the suggestions "did you mean" gives for them (AC-293); a prose word one letter from a name names
nothing. One item per Address, its first class, in the order address, name, title, near, ties by Address bytes.
A title's anchor is its tokens of least use, ordered by how many resolving entries' documents
hold the token, then by how many titles hold it, and a run names its Entry only when it also holds every anchor
token. On a fixture where "and" and "the" occur in every Entry's document, a run "and the" of a 4-token title names
nothing, and a run holding the title's anchor names it; two anchor tokens that tie name the Entry only on a run
holding both; on a fixture of French titles and documents, a run "de la" names nothing and a run holding the anchor
names its Entry; the `--json` item lists each anchor token with its two counts, and the note does not name the
anchor.

On a fixture whose Global registry binds the names `Tasks`, `Registry`, `Global registry` and `Ledger`, each to an
Entry of its own:
- `tasks`, `TASKS` and `Tasks` each name the Entry of `Tasks`, in the name class, its span the word as written;
- `is the global registry declared?` names the Entry of `Global registry` and not the Entry of `Registry`;
- `a registry beside the global registry` names both, and the item of `Registry` spans the first `registry`;
- `minor tasks/stuff to fix`, `open docs/tasks.md`, `see tasks\old` and `read tasks.md` name nothing, and `list
  the tasks.` names the Entry of `Tasks`;
- `under docs/tasks` and `under old\tasks` name nothing: a separator before the name alone refuses it;
- `/tmp/x/tasks/b0tipj4fx.output`, the path a background task's notification carries, names nothing.

## AC-202 — The Prompt hint's note and bounds

For a prompt matching 8 addresses, the hook's standard output is one JSON object whose
`hookSpecificOutput.additionalContext` equals its golden: the fixed header naming the items as pointers and the
command that reads one, at most 5 items, each an Address, its title in quotes (cut at 96 bytes with `…`) and the
matched span, then `(+3 not shown)`, all at most 1 024 bytes; whose `hookSpecificOutput.hookEventName` is
`UserPromptSubmit`; and whose `systemMessage` is one line that counts every match of the note and names every near
miss of the note once, in the note's order. No node text appears in either. For a prompt that matches nothing and
holds no address-shaped span, standard output is empty: zero bytes, no notice.

The notice:
- **Its form.** The matches, the items of the address, name and title classes, read `tessr: <N> relevant: <item>;
  <item>… (+<k> more)`, the items shown in the note's order. `<N>` counts every match of the note, shown or not,
  and `<k>` the matches the notice leaves out; ` (+<k> more)` stands only when `<k>` is at least 1. A notice that
  shows no match reads `tessr: <N> relevant`. The near misses read `did you mean <address>, … (for "<span>")`, one
  group per span in the note's order; two groups or more share one `did you mean`, joined by `, `. They stand alone
  after `tessr: `, or after the matches, their count included, and `; `.
- **An item** is its Address, a space and its label in double quotes; a Global entry's item is its label alone, in
  double quotes, with no Address. A name item's label is its matched span. An address or title item's label is the
  Entry's title. A label over 32 bytes of UTF-8 is cut at a code-point boundary, and `…` follows it. A match with no
  label, a retired Global entry's, is never shown.
- **Items by need.** Matches are tried in the order name class, title class, address class, each in the note's
  order. A match is shown only when the notice, ` (+<k> more)` included, holds at most 96 bytes of UTF-8 with it,
  and a match left out does not stop a later one from being tried. A near-miss group is never cut and never left
  out, and the matches are fitted in the room the groups leave.
- **The bound.** The notice is never longer than the note. A notice longer than 96 bytes of UTF-8 shows no match.

On the fixture of AC-201's Global registry, with a Registry of prefix `DOC` holding `DOC-14`, titled `The LSP door and
editors`, and `DOC-15`, titled `a` and twenty `é`; three entries `DEC-1` and `DEC-2`, each titled with 40 bytes,
`DEC-1`'s title being `Quarterly orchard harvest for red apples`, and `DEC-3`, titled `Short`; and a Registry of
prefix `DR` holding `DR-5`, titled `Wire format`, and no `DR-50`:
- `I'm leaving the desk for now, so once the next version of DOC-14 land, you can still do minor tasks to fix if any`
  gives `tessr: 2 relevant: DOC-14 "The LSP door and editors"; "tasks"`;
- the same prompt with `minor tasks/stuff to fix` gives `tessr: 1 relevant: DOC-14 "The LSP door and editors"`;
- `read DOC-15` gives `tessr: 1 relevant: DOC-15 "<label>"`, `<label>` being `a`, fifteen `é` and `…`: the 32nd
  byte of the title is inside an `é`, so the label keeps 31 bytes of it;
- `what does DR-50 say about the ledger?` gives `tessr: 1 relevant: "ledger"; did you mean <address>, … (for
  "DR-50")`, the addresses being those "did you mean" gives for `DR-50`, in its order;
- `what does DR-50 say about DEC-1 and the ledger?` gives `tessr: 2 relevant: "ledger" (+1 more); did you mean
  <address>, … (for "DR-50")`: the near-miss group is counted first, and `DEC-1` with its label, which fits in 72
  bytes without the group, would take the notice to 105 bytes with it;
- `is the global registry declared?` gives `tessr: 1 relevant: "global registry"`;
- `DEC-1 DEC-2 DEC-3 and the tasks in the ledger` gives `tessr: 5 relevant: DEC-1 "Quarterly orchard harvest for re…";
  "tasks"; "ledger" (+2 more)`, 91 bytes: the names are tried first and fit, then `DEC-1`; `DEC-2` would take the
  notice to 136 bytes, and `DEC-3`, tried after it, to 106;
- `the tasks of the global registry, and the LSP door and editors` gives `tessr: 3 relevant: "global registry";
  "tasks"; DOC-14 "The LSP door and editors"`, 80 bytes: the two names are tried first, then `DOC-14`, matched by its
  title, which fits;
- `DEC-1, the tasks, and the LSP door and editors` gives `tessr: 3 relevant: "tasks"; DOC-14 "The LSP door and
  editors" (+1 more)`, 71 bytes: `DOC-14`, matched by its title, is tried before `DEC-1`, a typed Address, and fits,
  and `DEC-1` would take the notice to 106 bytes;
- `DEC-1 DEC-3 and the global registry` gives `tessr: 3 relevant: DEC-1 "Quarterly orchard harvest for re…"; DEC-3
  "Short"; "global registry"`, 96 bytes: `DEC-3`, tried last, fits because showing it removes ` (+1 more)`, and the
  notice would hold 106 bytes with that count kept;
- `DEC-1 DEC-3, the global registry and the LSP door and editors` gives `tessr: 4 relevant: DEC-3 "Short"; "global
  registry"; DOC-14 "The LSP door and editors" (+1 more)`, 96 bytes: a notice that holds exactly 96 bytes with its
  count keeps its last match;
- `DEC-1 DR-5 DEC-3 and the LSP door and editors` gives `tessr: 4 relevant: DR-5 "Wire format"; DOC-14 "The LSP
  door and editors" (+2 more)`, 82 bytes: `DEC-3` would take the notice to 97 bytes with its count, ` (+1 more)`,
  and to 87 without it;
- for a prompt matching 8 addresses, the notice counts the 5 matches of the note, `tessr: 5 relevant: …`, its
  ` (+<k> more)` counts only the matches of the note it leaves out, and `(+3 not shown)` stands in the note only.

On a copy of that fixture whose Global registry also binds `Archive`, its Entry `GLOBAL-<a>` retired, `what was
GLOBAL-<a>?` gives `tessr: 1 relevant`, and `GLOBAL-<a> and DR-50` gives `tessr: 1 relevant; did you mean <address>, …
(for "DR-50")`: a retired Global entry has no label, so it is counted and never shown.

## AC-203 — The Prompt hint never blocks a prompt

The hook door exits 0 with empty standard output and empty standard error in each case: no engine running
(and an engine is then running within the start timeout, without the door having waited), an engine answering
after the 1 000 ms deadline, a refusal, an internal error, invalid JSON on standard input, a prompt that is not
UTF-8, a missing configuration. Its output never holds a `decision` field. The generated plugin hooks file
declares both hooks with a `timeout` of 2 and no `onFailure`, and passes the validated Claude Code version's
plugin validation.

The deadline is one instant, as AC-363 states it for the completion callback, which reads through
the same primitive. Against a test engine that gives its go-ahead and then sends its answer one byte every 400 ms, for
longer than the suite waits for any command, the hook door has exited 0 with empty standard output and empty standard
error while bytes are still to come.

## AC-204 — The Prompt hint is a deterministic read

The hint's output is byte-identical in two clones at different absolute paths with the same tree, Ledger
heads and configuration, and after deleting the Derived index; a prompt of more than 32 768 bytes is judged on
its first 32 768, cut at a code-point boundary. Every ref, the git index and the working tree are byte-unchanged
by a hint, and the prompt's text appears in no file under the git directory afterwards. A
hint may add derived-index records computed from the Judged tree's documents alone, keyed by their content, and a
record already present is byte-unchanged; once the records for the tree exist, a hint leaves the records
byte-unchanged. When the documents without records exceed 256 KiB, the answer is partial, marked `"partial": true` in
`--json`, and its items are the first items of the complete answer; byte-identity is of complete answers. A request carrying the hint's door header to any method and path but `POST /v1/hint`
is refused `E-HINT-READONLY`, whatever its body, and changes nothing: each other row of the engine's endpoint table,
and a path the engine does not serve.

## AC-205 — The Prompt hint's latency is measured

Before the hook is generated by the plugin, a published measurement gives the whole hook process's wall time
against a running engine, on an idle desk, over 20 recorded prompts on this repository's tree and 20 on the
largest adopted public repository: each run's milliseconds, the median and the 95th percentile, the desk's load,
the tool commit; and the same with no engine running. The hook ships only when the 95th percentile with an engine
running is under 500 ms on both trees.

## AC-210 — Supersession recorded on retire, and corrected by a later retire --by

`tessr retire DEC-4 --by DEC-9` writes one Ledger commit holding the tombstone, `DEC-4` and `DEC-9` in the
`superseded` file, and the `supersede` operation; on an Entry already retired with no successor, the same command
records it. A successor that is not bound in the default branch's tree, the Entry itself or one of its sections is
refused `E-RETIRE-BY`, with nothing written. The superseded Entry's file is not touched. A successor already retired
cannot be named, so no chain closes on itself.
- **Correction.** Then `tessr retire DEC-4 --by DEC-12` writes one Ledger commit, its message `Supersede DEC-4`, its
  `op` `supersede 4 DEC-12`, whose `superseded` file holds the line `4\tDEC-12` and no line naming `DEC-9`, while its
  parent's still holds `4\tDEC-9`. `resolve DEC-4` then answers the chain `DEC-12` alone, and `brief DEC-4` prints
  `next: tessr brief DEC-12`.
- **Unchanged.** `tessr retire DEC-4 --by DEC-12` again prints `unchanged`, exits 0 and writes no Ledger commit.
- **No reason.** `tessr retire DEC-4 --by DEC-15 --reason "<text>"` exits 1 with `E-CLI-USAGE`, nothing written.
- **Across a prefix change.** With the prefix of `DEC` changed to `ADR`, landed and converged, the `superseded`
  line `4\tDEC-12` written before it: `resolve ADR-4` answers the chain `ADR-12`; `tessr retire ADR-4 --by DEC-12`
  is refused with the former prefix's rewrite to `ADR-12`, nothing written; `tessr retire ADR-4 --by ADR-12` prints
  `unchanged`.
- **No live document retired.** No refusal of `retire --by`, and no `next:` of one, tells the user to retire a
  successor: a wrong successor is corrected by the correction above, and `E-RETIRE-BY`'s `next:` is `land the
  successor on the default branch first, or correct its address`.
- **Plan.** With `DEC-9` recorded, `tessr retire DEC-4 --by DEC-12 --plan` prints exactly `would record DEC-4
  superseded by DEC-12 "<title of DEC-12>" (was DEC-9 "<title of DEC-9>")` and exits 0. On the active `DEC-6`,
  `tessr retire DEC-6 --reason "obsolete" --plan` prints `would retire DEC-6 "<title of DEC-6>"`, a tab, then
  `reason: obsolete`. After each plan, every Ledger ref, the working tree and the git index are byte-unchanged.
  `tessr retire <id> --release --plan` on a Global entry prints its release lines as AC-257 pins them, unchanged.

## AC-211 — Supersession followed by every read

With `DEC-4` superseded by `DEC-9` and `DEC-9` superseded by `DEC-12`: `resolve DEC-4` answers retired with
the chain `DEC-9`, `DEC-12`, each with its title and state, and `--json` carries it as `superseded_by`; `brief
DEC-4` prints no text, the chain after its node line and `next: tessr brief DEC-12`; a "did you mean" suggestion of
`DEC-4` reads `(retired; superseded by DEC-12)`; the Prompt hint naming `DEC-4` names `DEC-12`. A hop
released, removed or unbound ends the chain with its state. A retired Entry with no successor reads as before
(AC-29).

## AC-212 — A move that rewrites its entries' links keeps every id

On a fixture whose default branch declares a directory registry `guide` (prefix `GUIDE`) at `docs/guide` with the
template `{n:03}-{title}.md`, entries 1 to 4, a tracked image `docs/img/logo.png` outside the storage, and a
`citations.exclude` pattern `notes/**`: Entry 1 links a sibling Entry by its file name (`[rows](002-forms.md#rows)`),
the image by a relative path out of the storage (`![logo](../img/logo.png)`), and holds a reference definition
(`[spec]: ../img/logo.png`) and a table whose cell links `002-forms.md`; Entry 2 holds a heading whose text holds a
link and whose body is empty (`## See [the logo](../img/logo.png)`), cited with segments from `README.md`;
`notes/a.md` links `docs/guide/002-forms.md`:
- `tessr registry move guide --path docs/user-guide/registries --template "guide-{n:03}-{title}.md" --plan` lists every one
  of those links inside entries 1 and 2 rewritten (`"rewritten": true`: `guide-002-forms.md#rows`,
  `../../img/logo.png`, the definition and the table cell), and `notes/a.md`'s link listed with its rewrite and
  `"rewritten": false`; it writes nothing;
- after the move without `--plan`, the commit holding only those changes passes `check --tree staged` with exit 0, the links arm
  C5 included; every Entry is bound (followed) at its new path; the Citation of Entry 2's heading resolves, with no
  `E-CITE-IDENTITY`; `notes/a.md` is unchanged; once the commit lands, `check --tree HEAD` exits 0 and `tessr sync`
  records the four new locators and grants no number. These verdicts are the same after deleting the Derived index,
  and in a clone whose Derived index was built by the previous engine;
- a second `registry move` of the Registry run after the first and before the commit refuses `E-REWRITE-DIRTY`, naming the
  files the first moved or rewrote, and writes nothing;
- an Entry holding a byte that is not UTF-8, whose link the move would rewrite, refuses the plan `E-MOVE-IDENTITY`
  naming its file, and nothing is written;
- by hand, without `registry move`: one step that moves Entry 3 and rewrites one of its link destinations leaves it bound
  (followed); the same step with one more character outside every link destination reads Entry 3 unbound plus one
  unregistered file, as AC-26's move and edit; a step that moves Entry 3 and adds two new paths, each equal to it
  once link destinations are masked and neither equal to it once line endings are, reads Entry 3 unbound, as
  AC-27's two copies; a step that moves Entry 3 and adds one byte-identical copy and one copy differing in a link
  destination follows Entry 3 to the byte-identical copy;
- a cited one-line list item whose only change in a step is one link destination of its first line resolves under
  its Address, its new text recorded as the Citation's effective meaning, where it was refused `E-CITE-IDENTITY`
  before.

## AC-213 — Detect's rename lines run as printed and withhold what could be false

On a fixture whose default branch declares a directory registry `dec` (prefix `DEC`) at `docs/dec` with
`file_name = "{PREFIX}-{n}-{title}.md"`, its Ledger holding `DEC-1` and `DEC-2` bound at `docs/dec/DEC-1-intro.md`
and `docs/dec/DEC-2-scope.md`, and a registry `run` (prefix `RUN`) at `docs/run` with `file_name =
"{PREFIX}-{n}/README.md"`, its Ledger holding `RUN-1` bound at `docs/run/RUN-1/README.md`; and, unregistered in the
working tree: `docs/dec/DEC-3.md` staged, headed `# DEC-3: Cache policy`; untracked `docs/dec/DEC-4.md` headed `#
DEC-4 — Retry budget`, `docs/dec/DEC-5.md` headed `# DEC-5 —`, `docs/dec/DEC-006.md` headed `# Wire format`,
`docs/dec/2026-01-standup.md` headed `# Standup`, and `docs/run/RUN-2.md` headed `# Nightly`:
- `tessr setup detect --plan` keeps both declared templates and prints, for `dec`, the rename lines `rename: git mv --
  docs/dec/DEC-3.md docs/dec/DEC-3-cache-policy.md`, `rename: mv -- docs/dec/DEC-4.md
  docs/dec/DEC-4-retry-budget.md` and `rename: mv -- docs/dec/DEC-006.md docs/dec/DEC-6-wire-format.md`, and the
  withheld line `rename: docs/dec/DEC-5.md: states 5; no-title`, and the coverage line `docs/dec/2026-01-standup.md
  not numbered (a date)`, with no rename line for it; for `run`, `rename: mkdir -p -- docs/run/RUN-2 && mv -- docs/run/RUN-2.md docs/run/RUN-2/README.md`.
  `--json` carries `"tracked": true` for `DEC-3.md` and `false` for the three others, and `"mkdir":
  "docs/run/RUN-2"` for `RUN-2.md` and `null` for the rest; it writes nothing;
- each printed rename line, run with `sh` from the repository root, exits 0; a second `--plan` then prints only the
  withheld line;
- in a second fixture, the first with one more commit on the default branch moving `docs/dec/DEC-2-scope.md` to
  `docs/dec/DEC-12.md` (the Ledger still recording the old locator): in the full clone `DEC-12.md` gets no line (its
  row follows it) and every other line is as above; in a clone made with `git clone --depth 1` over `file://`,
  every file in scope of `dec`, `DEC-12.md` included, is withheld with the reason `shallow`, the Registry's lines
  end with `next: git fetch --unshallow`, `run`'s lines are unchanged, and the exit code is 0.

## AC-214 — A proposed name drops the heading's id lead, and a move with no title is refused

On a fixture whose default branch declares a directory registry `dec` (prefix `DEC`) at `docs/dec` with the default
template, entries bound at `DEC-1.md` to `DEC-6.md`, headed `# DEC-1 — Use Postgres`, `# DEC-2: Cache policy`, `# 3.
Retry budget`, `# DEC-004 Export`, `# DEC-17: Other` and `# DEC-6-export`:
- `tessr registry move dec --template "{PREFIX}-{n}-{title}.md" --plan` moves them to `DEC-1-use-postgres.md`,
  `DEC-2-cache-policy.md`, `DEC-3-retry-budget.md`, `DEC-4-export.md`, `DEC-5-dec-17-other.md` and
  `DEC-6-dec-6-export.md`, and writes nothing; `tessr brief DEC-2` still titles the Entry `DEC-2: Cache policy`;
- with `DEC-7.md` headed `# DEC-7 —` and `DEC-8.md` holding no heading added and committed as entries, the same
  move with and without `--plan` each exit 1 with `E-MOVE-TITLE`, listing `docs/dec/DEC-7.md` and `docs/dec/DEC-8.md`, and
  leave the working tree, the git index and every ref byte-unchanged; after `DEC-7.md` is headed `# DEC-7 —
  Window` and `DEC-8.md` given `# Seal`, the plan moves them to `DEC-7-window.md` and `DEC-8-seal.md`.

## AC-215 — A name padded where its candidate is not states its number

In a registry `spec` (prefix `SPEC`) at `docs/spec` declared with `file_name = "{PREFIX}-{n}-{title}.md"`, its
Ledger holding `SPEC-1` and `SPEC-2` bound at `docs/spec/SPEC-1-intro.md` and `docs/spec/SPEC-2-scope.md`:
`tessr adopt docs/spec/SPEC-006.md` exits 1 with `E-ADOPT-NAME-NUMBER` naming `{PREFIX}-{n:03}.md` and the
number 6, its `next:` naming a rename to a path of the reader's choice and the adoption there, that template and
`registries.spec.storage.exclude`; `--plan` refuses the same way, and
no Ledger ref moves; `tessr setup detect spec --plan` keeps the declared template and labels the file `numbered 6 by
{PREFIX}-{n:03}.md, a template this registry does not declare`. In a Registry declared without `file_name` whose
directory holds `SPEC-001.md`, `SPEC-002.md` and `SPEC-010.md`, `tessr setup detect --plan` prints a diff adding
`file_name = "{PREFIX}-{n:03}.md"`, and a second `--plan` after `tessr setup detect` is empty.

## AC-216 — The view notice of tessr status

On a fixture of a bare remote whose default branch declares a File registry `chores` (`docs/chores.md`) and a
directory registry `notes` (`docs/notes`), each holding one granted, landed number, and a clone B whose Ledger view
is level with the remote: a second clone mints `CHORE-2` and `CHORE-3`, lands both, and B runs a plain `git fetch
origin`, which moves the default branch's commit C and no ref under `refs/tessera/fetched/origin/`. Then:
- `tessr status` in B exits 0, prints the counter 1 for `chores` and exactly one notice, the last lines of the output,
  `notice[view]: chores: CHORE-3 stands at the default branch, above this clone's ledger view at counter 1; it may have
  been granted (still above after the fetch, it was never allocated: tessr adopt claims it)`, followed by `next: fetch the
  ledgers: tessr system fetch; if this notice stays, claim the number: git merge --ff-only origin/main && tessr adopt
  docs/chores.md --plan`, B's `main` standing behind C; with `main` at C, the claim is `tessr adopt docs/chores.md
  --plan` alone; on another branch, `git switch main && git merge --ff-only origin/main && tessr adopt docs/chores.md
  --plan`; `--json` carries it in `notices` as exactly `{"kind": "view", "registry": "chores", "path": "docs/chores.md",
  "commit": <C>, "counter": 1, "address": "CHORE-3", "next": <that command>}`; no ref moves;
- `tessr system fetch` in B then exits 0, prints the default branch's move and `chores  ledger <old12>..<new12>`, and the
  next `tessr status` prints the counter 3 for `chores` and no view notice; `tessr system fetch --plan` prints `git fetch
  --prune origin '+refs/heads/main:refs/remotes/origin/main' '+refs/tessera/alloc/*:refs/tessera/fetched/origin/*'
  '+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*' '+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*'`
  on one line and moves no ref; with the remote's `chores` Ledger rewound by a force-push, `tessr system fetch` exits 1 with
  `E-ALLOC-REGRESSION` and B's high-water mark stays; in Local mode it prints `local mode: this clone's ledgers are
  its own, nothing to fetch`, exit 0; no `next:` of any fixture in this file names `git fetch` with a
  `refs/tessera/` refspec;
- the same with `NOTE-2` landed in place of the two rows reads `notice[view]: notes:`, one line of the same form,
  with `NOTE-2` and the counter 1;
- with an age, a links and a shape notice in the same run, the view notice comes after all three, and two view
  notices are ordered by Registry key;
- after that `next:` command, or after `tessr setup converge --plan`, which writes nothing else, the counter reads 3 and
  no view notice is printed; with a reset ref and a floor on the remote that B has not fetched, and a floor B has
  fetched deleted on the remote, `tessr status --json` after that `next:` command is byte-identical to
  `tessr status --json` after `tessr setup converge --plan` in a clone holding the same refs as B;
- two clones holding one C and one view print byte-identical `status` and `status --json`, whether a tessr verb or
  git alone refreshed the view;
- none is printed in a clone whose view is level with C; in a clone whose view holds a grant C does not yet hold;
  in a clone holding no fetched Ledger of the Registry, whose counter reads `-` and `null`, or `unknown` and `null`
  when the clone holds no declared Registry's Ledger at all (AC-286); in Local mode, whatever
  number the tree holds; or for a number stated only by a name the template refuses, an excluded file or a branch
  other than the default branch;
- a number a Registry never granted, written by hand above the remote's counter and landed, prints the notice, and its
  fetch leaves the notice printed: the text says "may have been granted", never "granted", and never "a wrong id";
  `tessr sync --plan` then prints `nothing to sync; 1 number stands above the ledgers with no grant: git merge --ff-only
  origin/main && tessr adopt docs/chores.md --plan` (`<n> numbers stand` for several, each storage path once, in key
  order); that claim, run as printed and followed by the apply its plan names, adopts the number, and `tessr status`
  then prints no view notice;
- a number minted on the remote and not landed on C, with B's view level with the old C, prints no notice: `status`
  never touches the network, and the remote is unreachable in that run;
- `check`, `setup validate`, the hook and the Action print no view notice and their exit codes are unchanged.

## AC-217 — Citations read as links

A scripted LSP session over stdio, as AC-83's:

- `initialize` advertises `semanticTokensProvider` `{"legend": {"tokenTypes": ["enumMember"], "tokenModifiers":
  ["declaration", "deprecated", "refused"]}, "full": true}` (as AC-223 says) and no `documentLinkProvider`;
  `textDocument/documentLink` stays refused, `MethodNotFound`;
- for every file of the AC-78 fixture, the tokens of `textDocument/semanticTokens/full` with modifiers `0`, decoded,
  are exactly the citations of the Citation table in that file on which `textDocument/definition` answers a location,
  by line then column, each at the token's range, type `enumMember`; an empty list is `{"data": []}`;
- so: a Citation of a retired id whose file is on disk has a token, and after that file is moved away it has no
  token of modifiers `0`, and hover on it answers `null`; a dangling
  Citation has no token of modifiers `0` and still gets its diagnostic; a token in markdown code has none; a node's
  own line has no Citation token; a heading, a table row and a list item each hold a Citation with a token.
  A node's own line holds a definition token, modifiers `1`, as AC-220 says; the retired Citation whose file is gone
  has a token of modifiers `2`, and the dangling Citation one of modifiers `4`, as AC-223 says.
- opening a buffer whose unsaved text adds a Citation gives it a token before the buffer is saved, and removing it
  removes the token;
- the same session negotiated in `utf-16` and in `utf-32` encodes a Citation that follows a character outside the
  basic multilingual plane in that unit, in both its start and its length;
- a document outside the worktree answers `null`; with the working tree's `.tessera/registries.toml` unreadable the
  tokens still answer, with the default branch's configuration; with `HEAD`'s committed `.tessera/` unreadable as well,
  `null`;
- the engine call is `POST /v1/citations`, one per request, which the MCP door refuses; `lsp.py` imports nothing beyond
  the client's modules; a replayed session answers the same bytes (AC-83's determinism test covers the request).

`editors/vscode/package.json` declares the two `configurationDefaults` that colour and underline the token, and `extension.js` is unchanged by
this criterion. In VS Code, checked by eye at landing and not automated: every Citation of `docs/lexicon.md` is underlined
and coloured without hovering, and Ctrl-click opens its target.

## AC-218 — The VS Code extension installs as documented

On a clean clone at a commit holding the extension's manifest, at Node 22 or later, the four install steps, as
`editors/vscode/README.md` prints them, run in order with stdin closed and no prompt:

- `npm ci`, `npm run package` and `code --install-extension tessera.vsix --force` each exit 0, the last against an
  isolated extensions directory, which then lists `coderoast.tessera`;
- `tessera.vsix` holds `extension/extension.js`, `extension/preview.js`, `extension/preview.css`,
  `extension/package.json` and `extension/node_modules/vscode-languageclient/node.js`, and nothing of `@vscode/vsce`
  or of `markdown-it`, no `.npmrc`, no `package-lock.json`, no `.vsix`, including after a second `npm run package`;
  the preview's plugin and stylesheet are packaged, and `markdown-it`, a devDependency pinned to exactly `14.3.2` for
  AC-232's replica of VS Code's preview engine, is not;
- `git status --porcelain` prints nothing after the last step, and `npm ci` has not changed `package-lock.json`;
- at a Node below 22, `npm ci` exits non-zero with `EBADENGINE`, naming the required version;
- `package-lock.json` holds no Citation (`tessr check` passes with it committed).

The steps need the npm registry, so they run where it is reachable and skip loudly elsewhere; the manifest's fields are
checked in every run.

## AC-219 — The fetch for a number above the Ledger view

On AC-216's fixture, a second clone mints and lands `CHORE-2` and `NOTE-2`, and B, whose Ledger view stands at counter
1 of both registries, runs `git pull origin main`, which moves C and B's branch and no ref under
`refs/tessera/fetched/origin/`. F is the `next` of the view notice `tessr status` then prints, AC-216's one fetch. Every
`check` and `adopt --plan` below runs with the remote unreachable and moves no ref.

- `tessr check --tree <t>`, for `HEAD`, `default`, `origin/main` and `staged`, exits 1 with exactly two
  `E-ENTRY-UNREGISTERED`, their `location` as for any unregistered candidate, and their `message` as for any
  unregistered candidate followed by `; CHORE-2 stands above this clone's ledger view at counter 1, so it may have been
  granted since the last fetch` (a message never says both), naming `NOTE-2` for the file; `found` is `CHORE-2 above
  this clone's ledger view at counter 1; it may have been granted`, and `NOTE-2` the same; `next` is F alone. Under
  `--fetched`, a statement that the ledgers were fetched, which `check` takes as given, the message ends `; still above
  after the fetch, it was never allocated: claim it with tessr adopt docs/chores.md#CHORE-2 --plan, or rename it`, `tessr
  adopt docs/notes/NOTE-2.md --plan` for the file, `found` drops `; it may have been granted`, and `next` is `CHORE-2
  was never allocated, though the ledgers were just fetched: claim it: tessr adopt docs/chores.md#CHORE-2 --plan`,
  `NOTE-2` the same with its file. `check --tree worktree` exits 0;
- a Citation of `CHORE-2` in the same clone keeps AC-69's verdict and `next`;
- a file `docs/notes/NOTE-3.md` written and staged in B, which no commit of B states, gives under `--tree staged` a
  third `E-ENTRY-UNREGISTERED` whose message ends `; NOTE-3 stands above this clone's ledger view at counter 1, in no
  commit: tessr adopt checks the remote's ledger before it grants it; adopting it gives it a number for good`, `found`
  `an unregistered file` and `next` `tessr adopt docs/notes/NOTE-3.md --plan`, the two others unchanged; once the remote
  is reachable, that adoption grants `NOTE-3`, and a clone that wrote the same file and took no fetch since is refused
  `E-ADOPT-KNOWN` by its own adoption; a file B writes stating `NOTE-3` once the default branch as B last fetched states
  it keeps F, and so does a file committed on a branch; a file whose adoption a `draft` line of `.tessera/moves` drafts
  is a drafted adoption whatever number it states, counted in the staged tree's draft notice on a branch and refused by
  no finding of its own, the number checked by the validation's own read of the remote; a row
  `CHORE-3` written and staged in `docs/chores.md` is given `tessr adopt docs/chores.md#CHORE-3 --plan` at once;
- with the commit hook installed and `policy.adopt_on_commit` absent, a commit touching no Registry's storage passes,
  and so does one editing `docs/notes/NOTE-1.md` alone; a commit editing `docs/chores.md` is refused with that row's
  finding, and the same commit passes once the command F holds has run. With the policy `true` on the default branch,
  that commit passes in the stale clone and adds no Ledger row, because the hook's adoption fetches before it adopts;
- `tessr adopt --plan docs/notes/NOTE-2.md` exits 0 and prints the line `may adopt NOTE-2`, a tab,
  `docs/notes/NOTE-2.md`, a tab and `(above this clone's ledger view at counter 1; it may have been granted)`, the
  verb and the id joined by one space as in `adopted <id>`, and no line
  reading `would adopt`; then, once for the invocation, right after the last `may adopt` line,
  `  still above after the fetch, tessr adopt claims it`, then `  next: ` and F; then its `computed against ledger`
  line. The row
  `docs/chores.md#CHORE-2` reads the same. `--json` carries `"above_view": 1` on that assignment and that `next` text at
  the top level, present only then. No error code and no `notice[` line is printed;
- `tessr adopt docs/notes/NOTE-2.md` still fetches first and exits 1 with `E-ADOPT-KNOWN`;
- after F, `check` on those four trees exits 0, and `adopt --plan` of either member exits 1 with `E-ADOPT-KNOWN`.

A number written by hand, `NOTE-40`, landed with no grant, reads the same in a view level with the remote, F run again:
`check` gives `NOTE-40` the finding above with the fetched counter, `adopt --plan` prints `may adopt NOTE-40` and exits
0, and `tessr adopt docs/notes/NOTE-40.md` records `NOTE-40`, the id the plan named, after which `check` exits 0. The
text says "may have been granted", never "granted".

`next` stays C3's own (AC-30, AC-29), and `adopt --plan` stays `would adopt`: for a candidate stating no number (a
file the template does not number, a row keyed by its text); for a number at or below the view's counter, a skipped
number another clone has since claimed included; in Local mode, whatever the number; and in a Registry with no Ledger
in the view, whose absence stays AC-76's to report. A candidate stating a number above the view takes the fetch whether or not the default branch holds
it, and even with one unbound Entry in its Registry.

Two clones holding one tree, one set of Ledger heads and one configuration print byte-identical findings and plans.

## AC-220 — Definitions read apart from citations

A scripted LSP session over stdio, as AC-217's, on a fixture holding at least one node of each kind below, a row of a
File registry keyed by text among them:

- `initialize` advertises `semanticTokensProvider` `{"legend": {"tokenTypes": ["enumMember"], "tokenModifiers":
  ["declaration", "deprecated", "refused"]}, "full": true}`, so `declaration` stays modifiers `1`, and the tokens
  add AC-223's, modifiers `2` and `4`
- `textDocument/semanticTokens/full`, decoded, is AC-217's Citation tokens, modifiers `0`, and one token of type
  `enumMember`, modifiers `1`, at each definition span of the file, by line then column, no two overlapping. A
  definition span lies on its node's own line, and is:
  - for an Entry document's root, its own id on its root title heading line, the token AC-78.a keeps out of the
    citations; nothing when that line does not hold it;
  - for a heading row, its own id on its heading line; nothing for a row whose heading states no id;
  - for a table row, its key cell's content less the spaces around it, so a text-keyed row's text;
  - for a declared label or an anchor, the range `textDocument/prepareRename` answers on it (AC-84);
  - for a section or a list item of the default form with no anchor, nothing: a heading's text is never a definition;
- every node of an Entry that is bound, followed, or retired with its recorded file or row in the Judged tree has its
  span; an unregistered candidate in the working tree has neither kind of token;
- a Citation inside a span keeps AC-217's token, or none, and each side of it, less the spaces at its ends, is one
  definition token when not empty: a text-keyed row keyed `ADR-3 quorum` gives the Citation `ADR-3` and the definition
  `quorum`;
- an unsaved buffer that adds an anchor gives it a definition token before the buffer is saved; a span that follows a
  character outside the basic multilingual plane is encoded in the negotiated unit, `utf-16` and `utf-32`, in its start
  and its length;
- the engine call stays `POST /v1/citations`, one per request, whose ranges come in document order, a definition
  span's carrying `"declaration": true`; `lsp.py` encodes that key as modifiers `1` and computes nothing else; a
  replayed session answers the same bytes.

`editors/vscode/package.json`'s rules add `"enumMember.declaration:markdown": {"foreground": "#A05EE0", "bold": true,
"underline": false}` to AC-217's underline rule, and `extension.js` is unchanged. In VS Code, checked by eye at landing
and not automated: in `docs/lexicon.md` every term of the Term column reads purple and bold with no underline while a
Citation in a Meaning cell reads as AC-217 says; `AC-220` reads purple and bold in its own heading; a user rule
`"enumMember.declaration:markdown": {"foreground": "#00AA00"}` turns every definition green and leaves every Citation
as it was, and a user rule `"enumMember:markdown": {"foreground": "#0000FF"}` turns every Citation blue and leaves every
definition as it was.

## AC-221 — Front matter is not markdown

A fixture holds, in a Registry of the default form and in a Registry of a declared form, an Entry document whose
first lines are `---`, `status: accepted`, `see: <id of another entry>` and `---`, followed by its title heading
`# <id> — <title>` and a section `## Decision` (labelled under the declared form):

- the Entry's root title is its title heading; the section resolves at the Address it has when the front matter is
  removed (`<id>.decision`, or its label), no Address of the Entry ends in `status-accepted`, and the root's line
  range starts at line 1;
- the Address in the front matter is a Citation, listed by `brief` among the Entry's cites, and a token in a code
  span there is a Citation too; the Entry's own id written in its front matter is a Citation of the Entry at that
  line; the Entry is not its own Citer by its title heading;
- `...` closing the front matter, and spaces or tabs after either delimiter, read the same;
- a document whose first line is blank, a byte order mark followed by `---`, `----` or `+++`, or whose first `---` is
  never closed, gives the node table CommonMark gives it, golden-pinned, as before this criterion;
- a File registry whose file opens with front matter reads the same rows, at the same line numbers, as the same file
  with its front matter replaced by as many blank lines;
- a relative link written in the front matter is neither judged by the link check nor rewritten by `registry move`;
- in a Registry whose Entry shape requires a field `Status`, an Entry whose front matter holds `status: accepted` and
  a line `**Status:** accepted`, and whose lead holds no such field, is refused `E-SHAPE-FIELD` by
  `check --tree staged`: no line of the front matter is a field;
- `check` on the fixture reports no form error under either form; it refuses a Citation of the Address the misread
  heading gave (`<id>.<slug of the title heading>.decision`), committed or not, `E-CITE-SECTION` naming `<id>` and
  the segments of its children, and accepts `<id>.decision`; `resolve` of the former Address refuses
  `E-RESOLVE-SECTION`, its did you mean naming `<id>.decision`;
- through the LSP door, the Entry's own id on its title heading line is its definition token (AC-220), every Address
  in the front matter, the Entry's own id included, a Citation token (AC-217), references on the title heading line
  answer the root, and hover and definition there answer `null` (AC-83).

## AC-222 — The editor stays silent outside a Tessera clone

`editors/vscode/package.json` declares `activationEvents` `["workspaceContains:**/.tessera/registries.toml"]` and no
other. `extension.js` reads that event's glob from its manifest and starts its server only where a folder of the
window holds a file it matches, at the folder's root or below it, asked of `workspace.findFiles` for one match, with no
exclude argument, so that `files.exclude` applies and no other exclusion, and with no time bound, at activation or
when such a folder is added, and holds neither a path of Tessera's own nor `window/showMessage`. The extension contributes a markdown-it plugin, and VS Code's Markdown extension activates
every such contributor in any window when it first parses a document, whatever `activationEvents` says, so the
manifest's event alone does not keep the server out of a window holding no clone; AC-232 states the extension's half
under Node. A scripted LSP session over stdio,
as AC-83's, on a window of four folders, in this order: a git repository with no `.tessera/`, a folder that is no git
repository, a Tessera clone A, and a Tessera clone B whose working tree holds a nested git repository with no
`.tessera/`:

- `initialize` succeeds and advertises `workspace.workspaceFolders` `{"supported": true, "changeNotifications":
  true}`;
- for a markdown document of the first two folders and of the nested repository, hover, definition, references,
  completion and semantic tokens answer `null`, and the session receives no diagnostic and no `window/showMessage`
  for it; the first folder's `.git/` gains no file;
- a document of A and a document of B are each answered from their own clone, with that clone's entries,
  diagnostics and overlay: an Address minted in A alone resolves from A's documents and not from B's;
- in a window of one folder that is no git repository and holds a Tessera clone A one level below it, a Tessera
  clone B two levels below it and a git repository with no `.tessera/`: a document of A and a document of B are each
  answered from their own clone and diagnosed, an Address minted in A alone resolving from A's documents and not from
  B's; the repository's documents and a Tessera clone outside the folder are silent;
- a Tessera clone nested in a served clone's working tree, as a submodule or as a repository of its own, is answered
  from its own engine, and the outer clone's diagnostics hold no finding in its files;
- a folder below a clone's root serves that whole clone, and no clone beside it;
- under Node, the extension asks `findFiles` for its manifest's glob in each folder, for one match and with no
  exclude argument, starts its server once where a file is found, and starts none where none is;
- a Tessera clone added by `workspace/didChangeWorkspaceFolders` is served from the next request, and a removed
  one is no longer; a `.tessera/registries.toml` created in a served folder's clone during the session is read at
  the next request;
- in A, in Local mode, with the working tree's `project.default_branch` naming a branch the clone does not hold,
  the configuration error is shown with `window/showMessage`, preceded by
  A's path, and the reads answer as AC-83 says; in a Tessera clone whose working tree holds `.tessera/` while its
  default branch holds none, the reads answer `null` and the error is published on `.tessera/registries.toml`; no
  read answers an error response for any configuration error;
- with A's engine unable to start, the five reads answer `null` and one `window/showMessage` carries the failure,
  not sent again by the next failing read, and sent again after a read has been answered and the engine fails once
  more; rename and `tessr.brief` answer the failure as an error response; the server process does not exit;
- a replayed session answers the same bytes.

In VS Code, checked by eye at landing and not automated: a window whose folders hold no `.tessera/registries.toml`,
at their root or below, starts no Tessera server when a markdown file opens or its preview renders, and shows no
Tessera message; a window of several folders, one of them a Tessera clone, colours, hovers and diagnoses that clone's
markdown and shows nothing for the others; a window opened on a directory that is no repository and holds two Tessera
clones and a repository with no `.tessera/` starts the server at window open, before any markdown file is opened,
colours, hovers and diagnoses each clone's markdown with that clone's own entries, and shows nothing for the other
repository.

## AC-223 — Broken citations read red, retired ones grey

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

A scripted LSP session over stdio, as AC-217's, on a fixture whose markdown files hold, outside markdown code, at
least one Citation of each kind below, and whose `.tessera/ignore.toml` ignores one refused Citation:

- `initialize` advertises `semanticTokensProvider` `{"legend": {"tokenTypes": ["enumMember"], "tokenModifiers":
  ["declaration", "deprecated", "refused"]}, "full": true}`;
- `textDocument/semanticTokens/full`, decoded, is AC-220's tokens, modifiers `0` and `1`, and one token of type
  `enumMember` at the range of each Citation on which `textDocument/definition` answers no location, by line then
  column, no two overlapping:
  - modifiers `2` (`deprecated`) on a Citation of a retired Entry whose recorded file or row the Judged tree no
    longer holds, a history file's included; a Citation of a retired Entry whose file is there keeps modifiers `0`;
  - modifiers `4` (`refused`) on a Citation that `check --tree worktree` over the same overlay refuses at its
    location: an id never allocated (`E-CITE-UNKNOWN`), pending (`E-CITE-PENDING`), released (`E-CITE-RELEASED`) or
    removed from a Temporary registry (`E-CITE-REMOVED`), a section Address that names no node (`E-CITE-SECTION`,
    and `E-CITE-STALE` and `E-CITE-IDENTITY` when the Address names no node), and a zero-padded lookalike
    (`E-CITE-PADDED`);
  - none on every other Citation with no location: a Provisional id, a Citation of an unbound Entry or of a section
    of an Entry whose document holds a form error, a history file's Citation that does not resolve, and the ignored one;
- for every markdown file of the fixture, the errors of `check --tree worktree --json` over the same overlay located
  in that file at a Citation or a lookalike are exactly the tokens of modifiers `4` and the citations of modifiers
  `0` that `check` refuses (an `E-CITE-STALE` whose Address still names a node, say); none is at a token of
  modifiers `2` or at a Citation with no token;
- hover and definition answer `null` on a token of modifiers `2` or `4`;
- an unsaved buffer that adds a Citation of an id never allocated gives it modifiers `4` before the buffer is saved,
  and correcting it to an allocated id gives it modifiers `0`; moving a retired Entry's file away turns its
  citations from modifiers `0` to `2`;
- with no ignore entry naming the file, a request on a file holding refused section citations judges no identity of
  cited sections; with an ignore entry naming one of them, its token follows the ignore list as `check` applies it;
- the engine call stays `POST /v1/citations`, one per request, a range of a retired Citation carrying
  `"retired": true` and of a refused one `"refused": true`; `lsp.py` encodes them as modifiers `2` and `4` and
  computes nothing else; a replayed session answers the same bytes.

`editors/vscode/package.json`'s rules add `"enumMember.refused:markdown": {"foreground": "#CC5867", "underline":
false}` and `"enumMember.deprecated:markdown": {"foreground": "#7F7F7F", "italic": true, "underline": false}` to AC-220's, the manifest
declares no `semanticTokenModifiers`, and `extension.js` is unchanged. In VS Code, checked by eye at landing and not
automated, with no setting: in a scratch markdown file of this repository, `ADR-999` reads red with no underline and
its diagnostic's squiggle under it, a Citation of a retired Entry whose file is gone reads grey and italic with no underline,
pointing at either shows no Tessera card, and every Citation that opens reads as AC-217 says; a user rule
`"enumMember.refused:markdown": {"foreground": "#FF0000"}` turns every red Citation `#FF0000` and leaves every other
token as it was, and a user rule `"enumMember.deprecated:markdown": {"foreground": "#00AA00"}` turns every grey
Citation green and leaves every other token as it was.

## AC-224 — A diagnostic at a Citation underlines the whole Citation

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

A scripted LSP session over stdio, as AC-86's, on a fixture whose markdown files hold, outside markdown code, errors of
`check --tree worktree` located at: a Citation of an id never allocated; a section Address that names no node; a
zero-padded lookalike; a Citation that opens and that `check` refuses (an `E-CITE-STALE` whose Address still names a
node); a refused Citation preceded on its line by a character outside the Basic Multilingual Plane, and a refused
section Citation whose last segment holds one; a column that holds no Citation (a link to a path the tree lacks,
`E-LINK-TARGET`); and a file (located with no line):

- in a session that negotiates `utf-16` and in one that negotiates `utf-32`, every diagnostic located at a Citation or
  a lookalike has a range on one line, from that error's location to the end of the token there, and that range
  equals, in the session's unit, the range `textDocument/semanticTokens/full` gives the token at that location
  (AC-223's, of modifiers `4`, or `0` for the Citation that opens);
- on a file that differs from `HEAD`, which `check --changed` judges whole, every token of modifiers `4` stands at
  the location of a diagnostic, and every diagnostic located at a Citation or a lookalike stands at a token;
- every other diagnostic has a zero-width range at its location: at its line and column, or line 1, column 0 for the
  error located at a file, in that file even when its path holds `#` or `:` (`docs/c#.md`, `docs/a:1:2.md`);
- an unsaved buffer that lengthens a refused Citation (`ADR-999` to `ADR-9999`) lengthens its diagnostic's range by
  one character before the buffer is saved;
- `/v1/check` with `"units"` answers `ranges`, one per error in `errors` order, each `{"path", "line", "start", "end"}`
  or null; `lsp.py` encodes each as the protocol's range and computes nothing else; `tessr check --json` carries no
  `ranges`; a replayed session answers the same bytes.

In VS Code, checked by eye at landing and not automated: in a scratch markdown file of this repository, the
diagnostic's squiggle runs under all of `ADR-999` and all of `ADR-0012`, and pointing at the last character of either
shows its diagnostic's message and no Tessera card.

## AC-225 — The warm graph answers as a fresh build would

On a fixture clone with an engine, through `/v1/locate`, `/v1/citers` (unstamped), `/v1/complete` and
`/v1/citations` with editor buffers, a **fresh answer** being the one an engine holding no kept graph gives to the
same request on the same clone:

- **A hit builds nothing**: a request repeated with nothing changed builds no graph, spawns exactly the key's four git
  processes (`show-ref --head`, `config --list`, `ls-files -m -o --exclude-standard`, `check-attr -a`) and answers
  the same bytes. Each of the four reads is repeated on a buffer citing a retired Entry whose retirement records a
  reason, a Released number and a removed Entry of a Temporary registry, `/v1/locate` and `/v1/citers` at each of
  those citations, so that every member a request computes lazily from history is computed by the first request and
  read from the kept graph by the repeat.
- **One test per input of the key.** Each warms the slot, changes that one input and nothing else the key reads, and
  repeats the request: the request builds a graph, and its answer is byte-identical to the fresh answer. Where an item
  says *differs*, the fixture makes that answer differ from the first one, so the test cannot pass on a kept answer:
  1. a ref: a fetched Ledger ref moved to a Ledger commit granting an id the fixture cites, whose document the
     working tree holds (*differs*: the Citation opens, where it was refused);
  2. `HEAD`: detached and moved to another commit holding the same tree;
  3. the index file's bytes alone: a tracked file touched, then `git update-index --refresh`, so that the listing is
     as before;
  4. a tracked file's bytes on the disk, with no buffer, the same length and its modification time restored: a cited
     Entry's title (*differs*: the hover card's title);
  5. an untracked file that is an Entry's document (the Entry's id granted and its file never added), cited from a
     tracked file, added, then removed (*differs*, both times: `/v1/locate` at that Citation, which finds the document
     only while the working tree lists it);
  6. that untracked document's ignored state, set by a `core.excludesFile` that names it (*differs*: the same
     `/v1/locate`);
  7. an attribute: `$GIT_DIR/info/attributes` setting `-text` on a modified path;
  8. the configuration: a value set in a file the repository's configuration includes with `include.path`;
  9. `shallow`, `info/grafts` and `objects/info/alternates`, each written in its own test;
  10. the moves file: a line appended to `.tessera/moves`, a `section` line and an `adopt` line, each in its own
      test;
  11. a buffer's bytes (*differs*: the definition at a position whose Citation the edit changes);
  12. a buffer's disk presence: an ignored path the disk holds, open in a buffer, deleted from the disk while the
      buffer stays open;
  13. the remote's HEAD record alone: in remote mode, `git remote set-head origin feature`, with `origin/feature` at
      the commit of `origin/main`, so that every ref resolves to the object it resolved to before.
- **A torn build is not kept**: an input changed after the key is computed and before the build ends (the test changes
  a cited title from inside the build) leaves the request answered and nothing kept: the next request builds.
- **One slot**: requests with buffers A, then B, then A: the third builds.
- **Concurrent requests**: 8 threads sending the four reads on a kept graph whose lazily computed members were never
  computed answer byte-identically to the same requests sent one at a time.
- **Extent**: with a wrong graph kept under the current key, `/v1/locate` answers from it, while `/v1/check`, rename,
  `tessr.brief` and the MCP door's `citers` give the fresh answer.
- **Dropped**: after `tessr system index rebuild`, and after the Derived index's directory is deleted, the next request
  builds.
- **The fence**: a cold build run under an audit of its reads opens no file and spawns no git subcommand outside the
  set the test declares (the working tree, the Derived index, the package's own resources, the
  git subcommands the build runs when the criterion lands, and in the system temporary directory only the scratch
  object directories whose names start `tessr-objects-`), the build holding a modified, an untracked and a buffered
  path, so that it hashes each.
- **The git index is never written**: with a tracked file touched so that its stat data is stale, the index file's
  bytes are unchanged after every request of a session, warm and cold.
- **A session**: 200 scripted steps, each one change of the list above or a buffer edit, every step's four reads
  byte-identical to the fresh answer.

The budget is published, not asserted: a measurement document gives, before and after the warm graph, on the
reference machine (Linux 6.6 under WSL2, AMD Ryzen 7 7800X3D, CPython 3.12.3, git 2.43.0, ext4), on this repository
at the commit that lands it, the engine running with the Derived index and the slot warm, the index's stat data
current, one buffer open and equal to the disk, and a 1-minute load average below 2 when each row starts: a
definition and a hover at a Citation of `docs/acceptance-criteria.md`, sent through `tessr system lsp` one at a time, 24
timed after 2 discarded, from the request's write to the response's read, under 25 ms at the median and under 50 ms
at the nearest-rank 95th percentile; and, as measured, the same on `docs/lexicon.md`, semantic tokens, the first
request after a buffer edit, the key alone, and the time from the pointer's arrival to the link cursor in VS Code.
- Items 5 and 6 differ by an untracked Entry's document, since an untracked file's own citations are never among the
  citers; a hit is tested on citations whose answers read history; the fence admits the scratch object directories.

## AC-226 — Editor requests never wait behind terminal links

Through `tessr system lsp` over stdio on a fixture clone, the test holding the door's engine call of a request it chooses until
it releases it, and reading the answer to a request as the witness that the server has read every message written
before that request (the server reads its input in order, whatever it is answering):

- **Two lanes**: with a `tessr/terminalLinks` request held, a hover, a definition and semantic tokens sent after it
  are answered before it is released, each byte-identical to its answer in a session that sends one request at a
  time.
- **The editor lane first**: a terminal request never starts while an editor request waits or runs, the test recording
  the order in which engine calls start. With an editor request held and a second queued behind it, a
  `tessr/terminalLinks` request sent after both makes no engine call until the first is released and the second's
  engine call has returned; it then makes its engine call with no further message written, and its answer is its
  links.
- **Cancelled before it starts**: an editor request queued behind a held editor request, then its `$/cancelRequest`,
  is answered RequestCancelled (`-32800`) and makes no engine call; the same for a terminal request queued behind a
  held terminal request. Two editor requests queued behind a held one, both cancelled by one write of the test, are
  answered RequestCancelled in one write of the server.
- **Cancelled while it runs**: a held request whose `$/cancelRequest` is read before its release is answered
  RequestCancelled once released, after exactly one engine call.
- **A Ctrl sweep**: three definitions, each but the last followed by its own `$/cancelRequest`, the first held: the
  first two are answered RequestCancelled and the third its location; the engine calls are the first's and the
  third's.
- **The newest terminal line**: with a terminal request held, two more sent with no cancellation: the first of them
  is answered ServerCancelled (`-32802`) with no engine call, the second its links.
- **The buffers a request reads**: a hover queued behind a held request, then a `textDocument/didChange` that changes
  the Citation at its position: the hover answers as a session that sends it before the change does.
- **One response per request**: no request is answered twice in any case above, and a `$/cancelRequest` of an
  answered or an unknown request writes nothing.
- **Shutdown**: `shutdown` sent while requests are held is answered after every request read before it.
- **Determinism**: AC-83's replay passes unchanged, and every case above, replayed, answers the same bytes for each
  request.
- **The engine read**: `/v1/text-links` sent from 8 threads together with `/v1/locate`, on a kept graph whose
  lazily computed members were never computed, answers byte-identically to the same requests sent one at a time
  (AC-225's concurrent requests); its `coordinate` is the default-branch commit every response carries, and on a kept
  graph whose members it reads an earlier request computed it spawns exactly the key's git processes, the four
  that start together and one `symbolic-ref` per remote the configuration declares, so no `git status` and no
  `hash-object`.

The budget is published, not asserted, on AC-225's reference machine and coordinate (the engine running with the
Derived index and the slot warm, the index's stat data current, `docs/acceptance-criteria.md` open and equal to the
disk, a 1-minute load average below 2 when each row starts), through `tessr system lsp`, 24 timed after 2 discarded, under
25 ms at the median and under 50 ms at the nearest-rank 95th percentile, read on three runs at the commit judged,
interleaved run after run with three at the commit it is compared to, a row passing when it is under budget in all
three, and a difference between the two commits within the machine's noise (about 3 ms of median at a 1-minute load
near 1) read as no effect:

- **A hover during a sweep**: a sweep is the 40 rows `git log --oneline -40 HEAD` prints, each a `tessr/terminalLinks`
  with the repository's URI as `cwd`, each row after the first preceded by the previous row's `$/cancelRequest`, as
  VS Code sends them; the sweep and a hover at a Citation of `docs/acceptance-criteria.md`, placed after its 20th row,
  are written in one write, and the hover is timed from that write to its answer's read; every answer of a sweep is
  read before the next sweep is written.
- **A terminal line alone**: a `tessr/terminalLinks` on a line holding no Address, one, and five distinct addresses,
  sent one at a time, timed from its write to its answer's read. This budget is a line's alone: a line read behind an
  editor request waits for it, and is not gated.

And, as measured: the same sweep with no `$/cancelRequest`, its hover and the time to its last terminal answer; each
sweep's answers counted by kind (links, RequestCancelled, ServerCancelled); a line of 2 000 UTF-16 code units
holding 40 distinct addresses; and **a terminal line behind a hover**: the hover above and a `tessr/terminalLinks` on
the line holding one Address, in that order, written in one write, the line timed from that write to its answer's
read, and read against AC-225's hover alone plus the line alone, both measured in the same run.
- A terminal request starts only while the editor lane is idle, so with an editor request held a terminal request is
  not answered before the release; the editor lane first is asserted; cancellations one write carries are answered
  in one write; the budget is read on three interleaved runs; the terminal line's budget is a line's alone; the line
  behind a hover is reported.

## AC-227 — A text's addresses are classified as the editor's tokens

Through the engine's `POST /v1/text-links` `{"text", "tree": "worktree", "units"}`, on AC-223's fixture:

- the answer is `{"links": [...]}`, in text order, each link `{"address", "kind", "start", "end", "card",
  "definition"}`: `start` and `end` are offsets into `text` in the unit asked, `utf-16` or `utf-32`, and the text
  between them is `address`; `kind` is `opens`, `retired` or `refused`;
- for each markdown file of the fixture that cites, declares no Entry and holds no markdown code, the links of its
  whole text, placed by line, column and length, are exactly that file's `textDocument/semanticTokens/full` tokens:
  `opens` where the token's modifiers are `0`, `retired` where they are `2`, `refused` where they are `4`; except that
  a refusal the file's own place silences is `refused` in a text, which is no file of the tree: the Citation the
  fixture's ignore entry ignores, and a history file's Citation that does not resolve, each of which has no token in its
  file;
- every kind is exercised: the fixture's texts give at least one link of each;
- a link of kind `opens` carries the `card` and `definition` that `/v1/locate` answers at that Citation in its file,
  byte for byte; a link of kind `retired` or `refused` carries `null` for both;
- a Citation with no token in its file and no place-silenced refusal (a Provisional id, a Citation of an unbound
  Entry, of a section of an Entry whose document holds a form error) has no link;
- markdown code in `text` is read as prose: an Address between backticks is a link;
- only the first 32 768 bytes of `text` are read: an Address that ends past them has no link;
- a `tree` other than `worktree` is refused `E-CLI-USAGE`; the MCP door refuses `/v1/text-links`.

## AC-228 — The VS Code extension links terminal lines

`editors/vscode/extension.js`, run under Node with recording fakes of `vscode` and of the language client:

- where the extension starts its server (AC-222), it registers one terminal link provider; once the client's
  `start()` resolves, the extension's environment variable collection holds exactly `TESSERA_TERMINAL_LINKS` =
  `editor` and a description; when `start()` rejects, the collection is cleared and holds no variable, and activation,
  which returned the preview's plugin without waiting for the start, does not fail; the server
  starts after activation returns, since the Markdown extension waits on every plugin's activation before it
  parses a document (AC-232)
- for the line VS Code hands it, the provider sends one `tessr/terminalLinks` request, `{"text": <the line>, "cwd":
  <a URI>}`, with VS Code's cancellation token as `sendRequest`'s last argument: `cwd` is the directory shell
  integration reports when it reports one, else the terminal's creation directory, given as a path or as a `Uri`,
  written by `code2ProtocolConverter.asUri`; with neither, the request is `{"text": <the line>}` alone;
- each link answered becomes a terminal link of `startIndex` its `start`, `length` its `end` less its `start`, and its
  `tooltip` and `location` unchanged; activating one shows the location's file with the location's range selected,
  `preview` false;
- a request answered RequestCancelled (`-32800`) or ServerCancelled (`-32802`), or whose token was cancelled, gives
  the line no link and writes nothing; any other failure gives the line no link and writes one line to the
  extension's output channel, `tessr/terminalLinks failed (cwd <the cwd sent, or unknown>): <the error's message>`.

Through `tessr system lsp` over stdio:

- `tessr/terminalLinks` with `cwd` absent or `null` reads the line in the window's one candidate clone, the
  candidates being the folders' own served clones and the shown clones below a folder, when there is exactly one
  candidate and it is a folder's own; otherwise it answers `{"links": []}` and makes no engine call;
- a request whose `text` is not a string, or whose `cwd` is present and neither a string nor `null`, is refused
  InvalidRequest (`-32600`) with the message `tessr/terminalLinks takes {"text": string, "cwd"?: string}`, and makes
  no engine call;
- only the engine's links of kind `opens` are answered: an Address of kind `retired` or `refused` in the line has no
  terminal link;
- a link's `tooltip` is the card's Address, title, Registry, `path:line` and state joined by ` · `, a zero-width
  space (U+200B) after each ` · ` and after each space of the title, and a word joiner (U+2060) after each `-` and `/`
  of the `path:line` field; less those two characters it is the five fields joined by ` · `, and the Address and the
  state hold neither.

`editors/vscode/package.json` declares `engines.vscode` `^1.93.0`. In VS Code, checked by eye at landing and not
automated: in a terminal of a window holding this repository, `git log --oneline -5` prints addresses, pointing at one
shows its one-line tooltip, wrapped between fields or between the title's words only, and a ctrl-click opens its file
at the definition's line in a normal tab; in a terminal opened after the extension started, `echo
$TESSERA_TERMINAL_LINKS` prints `editor`.

## AC-229 — Citations in a Claude Code reply

The kit tests of the mod in `editors/claude-code` (`claude plugin test editors/claude-code`), with a fake engine
answering `/v1/text-links` as AC-227 says, streamed and ended replies alike:

- **Outside VS Code**, `TESSERA_TERMINAL_LINKS` unset or set to any value but `editor` when the session starts: each
  Address of kind `opens` in a reply's prose is drawn as a link whose label is the Address and whose target is
  `file://<the clone's root>/<the definition's path, each segment escaped>#<the definition's line>`; with `openWith`
  set to a command, a plain click on one in the ended reply runs `<command> <path>:<line>`;
- **In VS Code**, `TESSERA_TERMINAL_LINKS` = `editor` when the session starts: the mod still asks `/v1/text-links`,
  and draws each Address of kind `opens` as a Markdown link with an empty target, `[<address>]()`, with `openWith` set
  or not, and draws no `file:` target;
- **`markRetired`**, in both modes: on, the default, an Address of kind `retired` is drawn in italics, `*<address>*`,
  or `_<address>_` beside a `*`, and plain beside both `*` and `_`; off, it is drawn as plain text; an Address of kind
  `refused` is drawn as plain text in both modes, the option on or off;
- an Address in a code span, in a fenced block or in a link the model wrote is drawn as written, whatever its kind;
  a word the reply already holds in italics is not put in italics again;
- the ended reply asks the engine for no line beyond those its streamed lines asked for, except a line where the
  model's own italics stand around one of the mod's links, which is asked once more; a link the stream drew whose Address is
  now `retired` or `refused` is drawn ended as that kind says;
- every chunk of the reply's text is passed on unchanged, so the stored reply and what the model reads are untouched;
- outside a Tessera clone the mod asks no engine and every drawing is Claude Code's own.

`editors/claude-code/.claude-plugin/plugin.json` declares the option `markRetired`, boolean, default `true`, beside
`openWith`, string, default empty, and `claude plugin validate editors/claude-code` passes. As measured, not asserted:
in tmux, on the raw bytes Claude Code 2.1.317 writes, `[x]()` is drawn in its link colour (`ESC[94m`) with no OSC 8
hyperlink, `*x*` and `_x_` in italics (`ESC[3m`), and `~~x~~` as written, its tildes shown.

## AC-230 — Preview spans never delay a gesture

Through `tessr system lsp` over stdio on a fixture clone, by AC-226's method (the test holding the door's engine call of a
request it chooses until it releases it, and reading the answer to a request as the witness that the server has read
every message written before that request):

- **The answer**: `tessr/previewSpans` `{"textDocument": {"uri"}}` on a document open in a buffer answers
  `{"version", "ranges"}`. `version` is the version of the last `textDocument/didOpen` or `textDocument/didChange` of
  that document read before the request. `ranges` are the ranges of the document's semantic tokens, in their order,
  each `{"line", "start", "end"}`: `line` zero-based; `start` and `end` in UTF-16 code units, `initialize` having
  agreed `utf-32` and a character outside the Basic Multilingual Plane standing before a Citation on its line; each
  carrying `declaration`, `retired` or `refused`, `true`, exactly where its token carries the legend's
  `declaration`, `deprecated` or `refused`. A range of a Citation that opens carries `definition`, byte-identical to
  the answer of `textDocument/definition` at that range's start, and no other range carries one. With no buffer of the
  document open, `version` is `null` and the ranges are those of the file on the disk. A document outside every
  served clone answers `null`.
- **Its own lane**: with a `tessr/previewSpans` held, a hover, a definition, semantic tokens and a
  `tessr/terminalLinks` sent after it are answered before it is released, each byte-identical to its answer in a
  session that sends one request at a time.
- **Last**: a preview request never starts while an editor or a terminal request waits or runs, the test recording
  the order in which engine calls start. With an editor request held, a `tessr/terminalLinks` queued behind it and a
  `tessr/previewSpans` sent after both, the preview request makes no engine call until the editor request is released
  and the terminal request's engine call has returned; it then makes its engine call with no further message written,
  and its answer is its spans.
- **The newest per document**: with a preview request held, two `tessr/previewSpans` of document A, then one of
  document B, sent with no cancellation: the first of A is answered ServerCancelled (`-32802`) with no engine call;
  the second of A and the one of B are answered their spans.
- **A buffer change**: a `tessr/previewSpans` of document A queued behind a held request, then a
  `textDocument/didChange` of document B of the same clone: it is answered ServerCancelled with no engine call, in
  the server's write that ends that burst; the same after a `textDocument/didOpen` and after a
  `textDocument/didClose` of B; after a `textDocument/didChange` of a document of another served clone it is
  answered its spans.
- **Cancelled**: a waiting preview request whose `$/cancelRequest` is read is answered RequestCancelled (`-32800`)
  with no engine call; a held one, once released, is answered RequestCancelled after exactly one engine call.
- **One response per request** and **shutdown**, as AC-226 states them, with preview requests among those held.
- **Determinism**: AC-83's replay passes unchanged, and every case above, replayed, answers the same bytes for each
  request.

The gate is published, not asserted, on AC-225's reference machine and coordinate (the engine running with the
Derived index and the slot warm, the index's stat data current, `docs/acceptance-criteria.md` open and equal to the
disk, its semantic tokens answered for that version before each row, a 1-minute load average below 2 when each row
starts), through `tessr system lsp`, 24 timed after 2 discarded, each pair's answers read before the next pair is written,
read on three runs at the commit judged, interleaved run after run with three at the commit it is compared to.
A row is judged against the hover alone of its own run, not against AC-225's budget, since the hover alone's
median moves by up to about 4 ms between two runs at one commit, and a bound on the absolute time would read that
drift as the preview's; AC-225's budget stays the hover alone's and is not this criterion's. Each run
times **the hover alone**, the hover of the rows below written alone once the previous answer is read; a row below
passes when, in each of the three runs, its median is within 3 ms of that run's hover alone and its nearest-rank 95th
percentile is under AC-225's 50 ms; a difference between the two commits in a row's median no larger than the spread
of that row's medians over the runs at one commit is read as no effect:

- **A hover behind waiting spans**: a `tessr/previewSpans` of `docs/acceptance-criteria.md` and a hover at a Citation
  of it, in that order, written in one write, the hover timed from that write to its answer's read.
- **A hover beside running spans**: the `tessr/previewSpans` written alone, then the hover written 1 ms after it, in
  its own write, timed from that write to its answer's read.

And, as measured: semantic tokens on a version already answered, then the `tessr/previewSpans` of that version, each
sent after the previous answer, each timed; a 1-address `tessr/terminalLinks` written in one write behind a
`tessr/previewSpans`, timed from that write to the line's answer, read against the line alone measured in the same
run; the first `tessr/previewSpans` after the document is opened and after an edit; the key alone; and each row on
`docs/lexicon.md`.

## AC-231 — Preview spans and semantic tokens share one classification

Through the engine's `POST /v1/citations` `{"path", "units", "overlay", "definitions"}` on AC-223's fixture with an
engine, a **fresh answer** being AC-225's (the one an engine holding no kept graph gives to the same request on the
same clone):

- **The same ranges**: on each document of the fixture, the answer with `"definitions": true` holds the ranges of the
  answer without it, in the same order, each byte-identical to its counterpart less its `definition`. A range carries
  `definition` exactly when it is a Citation that opens, and that `definition` equals the `definition` of
  `/v1/locate` at the range's start.
- **One classification per kept graph**: the two requests, with and without `definitions`, in either order, in one
  unit, on a kept graph whose classification of the document was never computed: the first classifies the document's
  citations, the second classifies none (the test counting the routine's decisions), spawns exactly AC-225's four git
  processes, and answers as above. A third request in the other unit classifies the document again.
- **A definition at its site's line, and the files read**: each `definition`'s `character` is 0, in `utf-16` and in
  `utf-32`. That a definition is computed from its site with no tree is the design's statement, not a clause of this
  criterion: each file's shown text is read once per tree, so a second read of a site's file returns the version
  already read and changes neither an answer nor the set of files read, and no observation separates the two.
  Deciding whether a Citation opens reads the cited Entry's document, so classifying a document reads more than that
  document; placing a definition reads no file beyond those. On a kept graph whose
  classification of the document was never computed, a request reads the shown text (the working tree's `shown`,
  recorded by the test) of no file but that document and the documents of the entries its citations' addresses name
  (an Entry's own file, or its File registry's file, and for a retired Entry those of the successors its Ledger
  names), and each `definition`'s `path` is one of the files it read; a second request on that graph in the same unit,
  with or without `definitions`, reads the shown text of no file.
- **One version of each file**: a file the disk rewrites while a request classifies a document, once that
  classification has read it, is read as it stood: the answer is the fresh answer of the files as they stood when
  first read, and the rewrite changes the fresh answer after it (*differs*).
- **Never stale**: AC-225's session of 200 steps, with `/v1/citations` with `definitions` sent after the four reads of
  each step, answers it byte-identically to the fresh answer. On a kept graph whose classification of a document A
  is computed, a buffer edit of document B that removes the node a Citation of A opens into makes the next request on
  A answer that Citation's range without `definition`, as the fresh answer does (*differs*).
- **Torn and one slot**: AC-225's torn build keeps no classification, the next request classifying again; with
  buffers A, then B, then A, the third request classifies again.
- **Concurrent requests**: 8 threads sending `/v1/citations` with and without `definitions`, in both units, together
  with `/v1/locate`, on a kept graph whose classification was never computed, answer byte-identically to the same
  requests sent one at a time.

As measured, not asserted, in one process on AC-225's reference machine, on `docs/acceptance-criteria.md` and
`docs/lexicon.md` open and equal to the disk: the key alone; `/v1/citations` with and without `definitions` on a kept
graph, the first of the pair and the second.

## AC-232 — The Markdown preview shows the editor's spans in VS Code's own HTML

`editors/vscode/preview.js`, the extension's markdown-it plugin, run under Node in a replica of VS Code 1.144.0's
Markdown preview engine (its `markdownEngine.ts` at commit `2c33b50b16c4`: markdown-it 14.3.2, the version that
release's Markdown extension locks, with `html`, linkify without fuzzy links, then its link, image, heading and
source-map rules; less its highlighter and its front-matter rule, which render fenced code and a leading `---` block,
where the plugin places nothing). The plugin's elements are its line anchors, and its links and spans around their
text:

- **The invariant**: for every markdown file this repository tracks at the commit judged, rendered with the
  `tessr/previewSpans` answer `tessr system lsp` gives for it in a clone of that commit, and rendered with no answer kept,
  the HTML less the plugin's elements is byte-identical to the engine's HTML without the plugin; the spans placed,
  the links and the line anchors over those files are each more than zero.
- **In its place or not at all**, on texts of one span each, with typographer off and on: a Citation that opens, in
  prose, in emphasis, in a heading, in a table cell, in a list item and in a blockquote, renders `<a
  class="tessera-cite" href="<target>" data-href="<target>">` around its text, and in a link's text a `<span
  class="tessera-cite">` inside that link; a definition renders `<span class="tessera-declaration">`, a Citation
  `check` refuses `<span class="tessera-refused">`, one of a retired Entry whose file is gone `<span
  class="tessera-retired">`. A Citation in a reference link's label, in a bare URL that linkify turns into a link, in
  an inline HTML tag's attribute or in an image's alt text renders no element of the plugin, and neither does any
  Citation of a text holding one of its marker characters (U+E000, U+E001, U+E100 to U+E4FF). In every case the HTML
  less the plugin's elements is the engine's own.
- **The spans of an answer**: each range `{line, start, end}` (line zero-based, offsets in UTF-16 code units of that
  line, lines ending at CR LF, LF or CR) is placed at that offset of the text, the ranges taken in line then start
  order; a range reaching beyond its line's end, or starting before the end of the last range kept, is dropped, and
  the others are placed.
- **Line anchors**: whether or not an answer is kept, each heading and the first cell of each table row begins with
  `<span class="code-line tessera-line" data-line="<l>" id="L<n>"></span>`, `l` the heading's or the row's source line
  counted from zero and `n` = `l` + 1.
- **The link's target**: `<target>` is `<path>#L<n>`, `n` the definition's line counted from one, and `<path>` the
  definition's file relative to the directory of the document rendered: `..` for each directory up, then the
  segments down, joined by `/`, taken from the decoded paths of the two URIs (a drive letter compared in lower case)
  and written through markdown-it's `normalizeLink`. A definition in the document itself targets its own file name. A
  definition whose URI differs from the document's in scheme or host renders the Citation as a `<span
  class="tessera-cite">`, with no link.

`editors/vscode/package.json` contributes `markdown.markdownItPlugins` `true` and `markdown.previewStyles`
`["./preview.css"]` and declares no default for `markdown.preview.openMarkdownLinks`; `editors/vscode/preview.css`
gives `.tessera-cite` the colour `var(--tessera-cite, var(--vscode-textLink-foreground))`, underlined;
`.tessera-declaration` `var(--tessera-declaration, #A05EE0)`, bold; `.tessera-refused` `var(--tessera-refused,
#CC5867)`; `.tessera-retired` `var(--tessera-retired, #7F7F7F)`, italic; the last three not underlined.

`editors/vscode/extension.js`, run under Node with recording fakes of `vscode` and of the language client:

- **No server without a clone**: activation returns `extendMarkdownIt` before the server's start settles, and in a
  window none of whose folder roots holds the path of the manifest's `workspaceContains:` event it starts no language
  client, sets no terminal variable and sends nothing, and the plugin's parse of a document is the clean parse alone.
  A folder holding that path at its root, at activation or added later, starts the server once, however many such
  folders the window holds.
- **Once per version**: semantic tokens answered twice for one version of a synced document (a `file:` markdown
  document) and a parse of its text send one `tessr/previewSpans` `{"textDocument": {"uri"}}`, with a cancellation
  token; it is sent once the editor's semantic tokens for that version have answered. A text a preview parses with
  no answer kept, held by a synced document, is asked once, at that parse.
- **The version read**: an answer is kept under the text read together with the version the request was sent for,
  only when its `version` equals that version; any other answer keeps nothing and runs no command.
- **One in flight**: a newer version of a document whose request is in flight cancels that request's token and sends
  nothing until it settles; then the version the document holds is asked, once.
- **Retry**: an answer ServerCancelled (`-32802`) while the document still holds the version asked is asked again,
  each time it is so answered; RequestCancelled (`-32800`), or ServerCancelled for a version the document no longer
  holds, is dropped and writes nothing; any other failure writes one line to the extension's output channel,
  `tessr/previewSpans failed (<the URI sent>): <the error's message>`, and is not asked again.
- **Refresh**: an answer kept runs `markdown.preview.refresh` once when its spans differ from those the last parse of
  that text used, or no parse of it used any, and runs nothing when they are the same; the next parse of that text
  places the kept spans.
- **Carried through edits**: an edit of a document whose spans are kept for the version before it carries them to
  the edited text, a span after the change shifted by the change's length, a span the change touches or reaches
  dropped, and a span before it unchanged; the next parse places the carried spans.
- **Closed**: closing a document cancels its request in flight, and that request's late answer keeps nothing and
  runs no command.

As measured, not asserted: the spans placed of the spans answered over the tracked files, per kind.

In VS Code, checked by eye on this repository at landing, published and not tested: the preview of `docs/lexicon.md`
beside its editor shows its citations underlined in the theme's link colour and its definitions purple and bold, at the
first render or after one refresh; the preview of `docs/acceptance-criteria.md` shows its Citation of a retired Entry
grey and italic; a Citation of a number no Ledger allocated, typed in an open document, reads red in its preview once
answered; while typing, the colours already shown stay; a link to a definition in the same document scrolls the preview
to it; a link to another document opens that document's preview with VS Code's default for
`markdown.preview.openMarkdownLinks`, and the editor at the definition's line with `inEditor`; in a window holding no
Tessera clone the preview renders as without the extension, and no Tessera server runs.

## AC-233 — A check after an edit asks git once per tree and writes no object

`Service.check` as `tessr system lsp` asks it for diagnostics (`--tree worktree`, its findings restricted to the open
buffers and the changed paths, one editor buffer, ranges in
UTF-16, AC-224), on a clone of three registries (two directories, one file) whose attributes are
`* text=auto eol=lf`, a second check after a first, its buffer edited:

- **One listing per tree**: each Judged tree (a commit, the index, the working tree) is listed by at most one git
  process, which names every Registry's storage at once, and the three Ledger heads are read by one batch.
- **Each path folded once**: a check of one commit folds each file of a directory Registry's storage once under full
  case folding and NFC, however many paths it is compared with.
- **No object written**: a buffer git commits as it is (LF under `eol=lf`) spawns no `hash-object -w`, leaves the
  repository's object store as it was and creates no scratch object directory. A buffer git converts (CRLF) is
  computed by git in a scratch object directory (AC-184): the store is as it was, no scratch directory remains, and
  the findings are those of the same text in LF.

As measured, not asserted, on AC-225's reference machine: the median and the 95th percentile of the check
after an edit of `docs/acceptance-criteria.md` and of `docs/lexicon.md` in this repository, and the git processes
one such check spawns.

## AC-234 — A client whose package changed on disk stops no engine and fails once

A client whose package changed on disk after it started (`tessr system lsp` started from a copy of the package, a file of
the copy then edited):

- **It stops and starts no engine**: an engine started by `tessr` from the edited copy and running when a read is
  sent still serves, with the same pid, after it; with no engine running, the read starts none.
- **One message, then exit**: the read answers `null`, `E-CLIENT-STALE` is shown once with `window/showMessage`,
  `expected` the door's build and `found` the copy's, no `E-ENGINE-UNREACHABLE` is shown, and the door exits with
  status 2.
- **The build is taken at start**: a door whose copy is edited after it starts and before its first message is stale
  the same way.
- **The MCP door stays up**: `tessr system mcp` in that state answers a tool call `isError: true` with `E-CLIENT-STALE`,
  keeps answering, and leaves the engine serving.

## AC-235 — A refusal's advice offers a code span only where a code span exempts

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

In a YAML file and in a markdown file's front matter, a Citation `SPEC-1.md` of a missing section is refused
`E-CITE-SECTION`, and its `next:` names the Address repair alone and says the text is read whole, offering no code
span; in a markdown file's body the same Citation's `next:` offers the code span when git tracks a file named
`SPEC-1.md`, and offers none when it tracks no such file; `ADR-1.9`, a missing section whose text names no file, is
offered no code span anywhere. In a YAML file and in a markdown
file's front matter, a padded lookalike with a section, `ADR-001.2`, is reported `E-CITE-PADDED`, and its `next:` and
its `rewrites`, as `tessr fix --plan --json`'s `fix_plan.rewrites` lists them, name the Address `ADR-1.2` and the Entry `ADR-1` alone, and its `next:` says the text is read whole,
offering no code span; in a markdown file's body they also offer the code span only when git tracks a file named
`ADR-001.2`, and `ADR-001.md` is offered it when git tracks `docs/adr/ADR-001.md`.

## AC-236 — A refused engine start retries the lock before it reports another engine

An engine that starts while the engine lock is held tries the lock at most 11 times: once at start, then each time at
least 10 ms after the attempt before. If an attempt succeeds, it serves, and `engine.log` holds no refusal. If all 11
are refused, it exits 1 with the one line `tessr engine: another engine already serves this clone`, and the engine
that holds the lock still serves the clone.

## AC-237 — A lost answer is sent again only for a read, and a silent connection holds the stop 5 s at most

A request whose answer is lost after it was sent is sent again only if it is a read. A mint whose answer is cut off
after its status `200` is sent once: the client fails `E-ENGINE-LOST`, exit 2, its `found` naming status 200 and its
`next` naming `tessr status <registry>` and `git status`, and the Registry's Ledger grants one number to it, not two. A
read whose answer is cut off is sent again within the start deadline and answered, and a request whose connection is
refused, or whose answer says the engine is stopping, is sent again whatever it is. No endpoint the engine runs on its
serial queue, nor the door switch, is declared a read, and an endpoint the declaration does not name is not sent
again. On `adopt`, `migrate`, `move`, `renumber`, `readdress`, `confirm`, `fix`, `reset`, `purge`, `restore`,
`clear`, `detect`, `declare`, `horizon`, `mint`, `retire` and `fetch`, a body without `plan`, or whose `plan` is
neither `true` nor `false`, or whose `staged_if_policy` is present and neither `true` nor `false`, is refused
`E-CLI-USAGE` located at the endpoint's path, as is a body of `converge` with no `plan` or a `plan` of another value;
on every endpoint, sent without a door header, a body that is not a JSON object (`[]`, `1`, `null`, bytes that are not UTF-8, text that is not JSON, JSON
nested 100 000 levels deep, or a JSON integer of 5 000 digits) is refused
`E-CLI-USAGE` located at the endpoint's path, never `E-ENGINE-INTERNAL`; after each refusal the working tree, the
git index and every ref are byte-unchanged. `"plan": false` asks for the act, and `detect` with `"plan": true`
is a read, sent again when its answer is lost. A connection to the engine that sends no byte is closed unanswered 5 s after its acceptance, and
holds no stop (AC-245): a `shutdown` sent while it is open is answered, and the
engine releases its lock without waiting for that connection, which it closes unanswered; and an engine whose idle
period passes while it is open exits.

## AC-238 — A client waits for an engine's answer no longer than the bound its engine names, and a stop reports only a released lock

A client waits at most the answer bound its engine names in `engine.json`, `answer_seconds`, twice the sum of the
engine's mint retry budget and 15 s, for each byte of an answer, the first included. An engine that accepts a
connection and never answers fails a mint once that bound has passed, and within it plus a stated margin, with
`E-ENGINE-LOST`, exit 2, its `found` naming the seconds waited and its `next` naming `tessr system engine stop` before `tessr
status <registry>` and `git status`; the mint is not sent again, and a read meeting the same engine fails the same way,
not sent again. While an engine serves a mint that waits out its whole retry budget, a client of another build that
replaces it reports neither `E-ENGINE-VERSION` nor `E-ENGINE-UNREACHABLE`: the Ledger grants that mint one number, and
the client's own request is answered by an engine of its build. A connection reset, aborted or broken under a request
is a lost answer as AC-237 states, never an unhandled error, and so is an answer that ends before its
`Content-Length`. `tessr system engine stop` prints `engine stopped` and exits 0 only once the engine lock is released; an
engine that still holds its lock 15 s after the stop's answer, after its loss, or after the answer bound with no
answer fails it `E-ENGINE-STOP`, exit 2, its `next` the step that finds the lock's holder, naming no
pid (AC-242). A connection that sends a
whole request and reads none of an answer larger than the connection's buffers hold holds the stop no longer than the
engine's 5 s write bound: a `shutdown` sent while it is open is answered, and the engine releases its lock no sooner
than 5 s after it began to answer that request and no later than 5 s plus a stated margin after that instant, the peer
then reading fewer bytes than the answer's `Content-Length`. The bound is on the write alone: the engine receives the
request before that instant, waiting at most 5 s for each of its bytes.

## AC-239 — Every licence copy is the licence it names

On the repository's tracked tree, every file named `LICENSE` below `editors/` is byte-identical to the root `LICENSE`,
and `.claude/plugins/tessera/LICENSE` is byte-identical to `LICENSES/MIT-0.txt`, whose first line is `MIT No
Attribution`. Every path the root `LICENSE` names as an MIT-0 File exists, and each carries MIT-0:
`src/tessr/registries/agents.py` begins with the line `# SPDX-License-Identifier: MIT-0`; the manifest
`.claude/plugins/tessera/.claude-plugin/plugin.json` declares `license` `MIT-0`; and every `SKILL.md` below a named
directory declares `license: MIT-0` in its front matter.
`LICENSES/Unicode-3.0.txt`, whose first line is `UNICODE LICENSE V3`, holds the
Unicode License v3, and every path the root `LICENSE` names as Unicode Data exists and carries that text byte for
byte, each line behind `# ` (a blank line as `#`). `pyproject.toml` declares `license` `BUSL-1.1 AND MIT-0 AND
Unicode-3.0` and lists `LICENSE`, `LICENSES/MIT-0.txt` and `LICENSES/Unicode-3.0.txt` as its `license-files`. A copy
that differs from its source by one byte, a named file without its identifier, or a package whose `license` or
`license-files` leaves Unicode-3.0 out, fails the check naming the file.

## AC-240 — A side effect's body waits for the engine's go-ahead, and an engine's stop names its cause

A client sends a side effect's body only after the engine's `100 Continue`, and every side effect carries a body; an
engine that answers a side effect's headers with a final status receives no body. A side effect whose connection is
refused, reset or closed before the engine's `100 Continue` or a final status line is sent again within the client's
start deadline; once the `100 Continue` has come, a lost answer fails `E-ENGINE-LOST` as AC-237 states, the request not
sent again. The engine sends `100 Continue` on no connection it accepts once its stop has drained. The staged adoption of a
`tessr system pre-commit` whose connection an ending engine closes unanswered after its drain is answered by the engine
that replaces it, exit 0, each candidate adopted once; and while clients of a build other than the package's stop the
engine whenever they are asked, as clients before AC-234 do, every mint sent meanwhile by a client of the package's
build is granted exactly one number when it is answered and none when it fails, and fails only `E-ENGINE-UNREACHABLE`,
never `E-ENGINE-LOST`. Each stop writes one line to the engine log naming its cause: the build of the client that asked,
the engine's own build and the build of the package on disk, or the idle period.

## AC-241 — A client sends no body to and takes no answer from a peer that does not prove its engine's key

In a clone whose `engine.json` names port P and a key no live engine holds, whose engine lock a process that is not an
engine holds, and where a process that is not an engine listens on P, logs every byte it receives, and answers `100
Continue` to every `Expect` and then a well-formed answer of the requested endpoint to every request: `tessr check
--tree HEAD`, `tessr mint <registry> <title>`, and an LSP-door definition sent while a buffer is open (its overlay in
the request) each send that listener no request body, and no byte of the file's key; each takes no answer from
it; each fails `E-ENGINE-UNREACHABLE` within its start deadline, `found` naming port P and how many of its answers did
not prove the engine's key, unless a real engine takes the lock and writes its own `engine.json` within that deadline,
in which case the command exits with that engine's verdict. The same holds for the Claude Code mod's request for a
line's links: the listener receives no text, and no link is drawn from its answer.
The mod computes its proofs by a SHA-256 of its own: the mod's source under `editors/claude-code/hooks` names no
`crypto.subtle`, and its kit tests settle by `clock.settle()` alone, awaiting no work of their own between settles,
their HMAC held to RFC 4231's test cases 1 to 4. In a clone whose `engine.json` names port P and no key, where the same
listener holds P, and whose engine lock a process holds and never releases, that process then writing an `engine.json`
that names a key and the port of a server that answers as an engine of this build and proves that key: `tessr check
--tree HEAD` sends the listener nothing and exits with the verdict of the server the new file names. A request whose
proof differs from the key's in its last character, or whose nonce is not 32 lowercase hexadecimal characters, is refused 403 with no
`X-Tessera-Proof` header, and so is a request carrying a bearer credential, `shutdown` included; every other answer to
a request the key's proof admitted, the go-ahead included, carries the proof. Every connection the engine accepts has `TCP_NODELAY` set, read back with `getsockopt`. The
listener's log and the engine's sockets are what the tests assert on; AC-225's warm-graph rows are measured again
at the commit that lands this criterion and published against its budget, not asserted.

**A copied clone reaches only its own engine.** With clone A's engine running, `cp -r` of A to B: `tessr mint adr
"<title>"` in B starts B's own engine, since B's lock is free, writes B's `engine.json` with another port and key,
and writes no file in A's working tree; B's `clone-id` holds another clone id than A's, drawn at B's first command,
and A's `clone-id` is unchanged. A client of B handed A's `engine.json` while A's engine runs, with B's lock held
by a test process, sends no body to it: A's engine refuses it unproven, B's `$GIT_DIR` not being its directory, and
the request counts as not sent. A clone moved with `mv` within one file system keeps its clone id.


**The git dir's identity.** A client started through a symbolic link to the clone, and a test client naming in
`X-Tessera-Git-Dir` the clone's `$GIT_DIR` spelled through that link, percent-encoded otherwise than the client does,
reach the clone's engine. With A's engine running, A moved with `mv` to A2 and `cp -r` of A2 to A's former path, no
command run in the copy: a test client of the copy, under the key, port and clone id the copy's `engine.json` and
`clone-id` carry and naming the copy's `$GIT_DIR`, the mod's request in full, is refused 403 with no
`X-Tessera-Proof`, and A's engine exits, releasing A's lock. With A's engine running and A not moved, a request
naming a directory that does not exist, or the `$GIT_DIR` of another clone, is refused the same way, and A's engine
keeps running. A `clone-id` of one line is drawn again at the first command, and the file then holds two lines. No
client of this rule takes an answer proven in the form of the build before it: with that build's engine serving the clone, the
client fails `E-ENGINE-UNREACHABLE` at its start deadline, and serves its request once that engine is stopped.

## AC-242 — No refusal names a pid; an engine that keeps its lock is reported by the step that finds the lock's holder

In a clone whose engine lock a process holds and never releases after a stop, and whose `engine.json` names as `pid`
a live process that is not an engine: a client of a build other than the file's fails `E-ENGINE-VERSION`, and `tessr
system engine stop` fails `E-ENGINE-STOP`, each exit 2, and neither's `next` names that pid or any pid; each names
the clone's lock path, written with `/`, in the step that finds the lock's holder on the client's OS: on Linux and
macOS `end the process that holds this clone's engine lock, which this command names: lsof <lock path>`, on Windows
`Resource Monitor (resmon), CPU, Associated Handles, searching engine.lock, lists the processes that hold an engine
lock; end the one whose handle name is <lock path>`. The same holds for an engine of the package that ignores a shutdown, whose `engine.json` names its own pid.
The engine's own refusal of a request of another build, 409 `E-ENGINE-VERSION`, has the `next` `the client stops this
engine and starts its own`. No diagnostic the package can emit names a command that ends a process by its pid.

## AC-243 — A tree judged during a merge gets the verdict of the merge commit it becomes

In a repository whose `main` holds a Registry document with a cited section, a branch forked from `main` adds, in a
Registry file, a line citing that section; `main` then moves, and `git merge --no-commit` of the branch stops with
`MERGE_HEAD` written, on a conflict in another file that is resolved and staged. In each of these cases `tessr check
--tree staged` gives no `E-ENGINE-INTERNAL`, and its exit code and, Citation by Citation, its codes and addresses
are those `tessr check --tree HEAD` gives once the staged tree is committed as the merge; the pre-commit hook's exit
code is the staged check's: (a) `main` leaves the cited section unchanged: both pass; (b) `main` retitles the cited
section after the fork: both fail `E-CITE-IDENTITY` at the branch's line; (c) `main` changes, after the fork, a citing
line older than the fork, and the resolution keeps that line as the branch holds it, unchanged since the fork; (d) an octopus merge of two such branches, each adding a
citing line, `MERGE_HEAD` naming both. `tessr check --tree worktree` in each case, nothing unstaged, gives the
staged check's verdicts. A `git merge --squash` of the same branch, which writes no `MERGE_HEAD`, gives the staged
and the committed check the same verdicts too.

## AC-244 — An engine out of descriptors, threads or processes pauses its accepts, refuses with the limit, and logs a vanished peer in one line

On Linux, an engine started under an open-file limit below N's floor, 16, plus the descriptors it holds of its own,
so that fewer than 16 connections spend it (above that, the bounded count of AC-245 keeps
connections from spending the limit): while connections held open within their head deadline spend it, the engine's CPU time grows by less than 5 % of one core, and the engine log holds exactly one
line saying it is out of descriptors and naming the limit, and, once they close, one line saying it accepts again;
a `tessr status` sent meanwhile is answered once descriptors are free, or fails `E-ENGINE-UNREACHABLE`,
`E-ENGINE-LOST` or `E-ENGINE-EXHAUSTED`, never `E-ENGINE-INTERNAL`.
Under an open-file limit of 18, 200 connections that never finish their heads, each one the engine closes replaced
at once, for 2 minutes: the engine log holds one line saying it is out of descriptors and one saying it accepts
again in the flood's first 60 s; every later line about the shortage counts the shortages since the line about a
shortage before it; no two lines about a shortage are less than 60 s apart, except an accepting-again line after
its own out-of line; the log gains at most three lines in any 60 s and no traceback; and each of 6 `tessr status`
spread over the flood exits 0 or fails `E-ENGINE-EXHAUSTED`, `E-ENGINE-UNREACHABLE` or `E-ENGINE-LOST`, never
`E-ENGINE-INTERNAL`. A request admitted by the key's proof whose serving is then refused a
descriptor, a thread or a git process (the refusal injected at each of the three) is answered `E-ENGINE-EXHAUSTED`,
exit 2, with the engine's proof, its `found` naming the OS error, the phase and the open-file limit, its `next`
naming the limits and, for a `mint` refused while it ran, `tessr status` before sending it again; no answer to any of
them is `E-ENGINE-INTERNAL` or carries a traceback, and the client sends none of them again. A client that closes
its connection before its admitted request's answer is written leaves one line in the engine log naming the method,
the path and the error, and no traceback; so does a client that resets its connection, or
ends it short of its `Content-Length`, while its admitted request's body is read, the line naming the body not read
whole, and that request is not served; 1 000 unadmitted connections each closed before its refusal is written
leave at most one line per minute of the flood, two count lines never less than 60 s apart and each counting the
closures since the one before. Read under a soft open-file limit of `unlimited`, the engine's descriptor budget
is 1024, as its start line names it. On Windows, the descriptor refusal answers `E-ENGINE-EXHAUSTED` with
the Windows `next`, naming no `ulimit`.

## AC-245 — An unproven connection neither holds the engine's stop nor denies its doors: one head deadline, one head size, a bounded count that evicts the oldest unproven

On Linux, with the engine limited to 1 024 descriptors, and no flooding connection ever proving the key: one
connection that sends a request line and then one header byte every 2 s delays `tessr system engine stop`, sent while it
trickles, by no more than 5 s against the same stop with no such connection, and is closed unanswered 5 s after its
acceptance whatever it still sends; a connection whose head exceeds 8 192 bytes is closed before its credential is
read; 2 000 connections trickling their heads, each one closed replaced at once, every connect sent without
waiting for an earlier one to be accepted (a flood that connects one at a time never fills the
engine's accept queue), leave a concurrent `tessr status` answered with exit 0 within 2 s of its start, at every
one of 20 attempts spread over the flood, while the engine's open connections never exceed N as the engine states it
in its log at start (896 with 8 available CPUs), its threads never exceed by more than 4 those it ran before the
flood (a connection whose head is not whole holds no thread), and its resident memory stays within 32 MiB of what it was before the
flood; once the flood ends, the engine's idle exit and its stop are those of an engine never flooded. The head of
every request the CLI, the LSP door, the MCP door, the Prompt hint and the Claude Code mod send is under 1 024
bytes. A connection accepted when N are open and none is unadmitted is closed unanswered, and its client's request
is sent again within the start deadline. During each flood the engine log gains at most one line a minute for the
flood's connections, and no traceback. On Windows, at the commit of an AC-192 run, 1 000 trickling connections leave
`tessr status` answered with exit 0 within 2 s.

## AC-246 — A publish is judged by its read-back, and a publish that lands in part says what landed and what to do

In a repository in Local mode whose registry `dec` was reset (its Ledger and `refs/tessera/reset/dec/1` local), a bare
remote is added and declared, and `tessr setup converge --json` publishes, the remote's `pre-receive` hook set per case:
- **the reset ref lands, the Ledger does not** (the hook writes `refs/tessera/reset/dec/1` itself and declines): exit
  2, `E-ALLOC-REMOTE`, its message saying the publish push did not complete as one transaction and naming
  `refs/tessera/reset/dec/1` as landed and `refs/tessera/alloc/dec` as not; `found` the read-back of both refs; no
  `git said` and no `no output from git` anywhere in the error; `next` to run `tessr setup converge` again. With the hook
  then declining, with a stated reason, any push that updates `refs/tessera/alloc/dec`, `tessr setup converge` exits 2 with
  `E-ALLOC-REMOTE` whose `found` holds that reason after `git said: `; with the hook removed, it exits 0 and the
  remote holds both refs at the local commits;
- **the Ledger lands, the reset ref does not** (the hook writes `refs/tessera/alloc/dec` itself and declines): exit
  2, `E-ALLOC-REMOTE`, naming the Ledger as landed and the reset ref as not, its `next` holding `git push origin
  <commit>:refs/tessera/reset/dec/1` with the local reset ref's commit; the next `tessr setup converge` exits 0 with no
  `publish-ledger` action, and a `tessr mint dec` then succeeds; the `git push` from `next` lands the reset ref;
- **the Ledger lands, the reset ref is held at another commit** (the hook writes `refs/tessera/alloc/dec` at the
  pushed commit and `refs/tessera/reset/dec/1` at a Ledger commit of another history of `dec`, and declines): exit
  2, `E-ALLOC-REMOTE`, naming the Ledger as landed and the reset ref as not; its `next` exactly `the registry is
  published; refs/tessera/reset/dec/1 on the remote stays at <commit>, not this clone's reset; read whether the plan
  releases a number as granted twice before this reset: tessr ledger reset dec --plan --include <commit>`, `<commit>`
  the commit the remote's reset ref reads back at; the next `tessr setup converge` exits 0 with no
  `publish-ledger` action, the remote's `refs/tessera/reset/dec/1` still at that commit; the `tessr ledger reset dec
  --plan --include <commit>` from `next` exits 0, listing that commit among the reset's parents, and writes no ref;
- **the reset ref is held at another commit before the publish** (no hook; a second local-mode
  repository whose `dec` was reset pushed its `refs/tessera/reset/dec/1` to the remote before `tessr setup converge`
  runs): exit 2, `E-ALLOC-REMOTE`, its message exactly `the publish left out the reset refs the remote holds at
  another commit: refs/tessera/reset/dec/1`; the remote's `refs/tessera/alloc/dec` at the local Ledger head and its
  `refs/tessera/reset/dec/1` still at the second repository's reset commit; `found` the read-back of both refs; no
  `git said` and no `no output from git` anywhere in the error; `next` exactly as in the case above, `<commit>` the
  second repository's reset commit; the next `tessr setup converge` exits 0 with no `publish-ledger` action, and a `tessr
  mint dec` then succeeds; the `tessr ledger reset dec --plan --include <commit>` from `next` exits 0, listing that commit
  among the reset's parents, and writes no ref. The name arriving during the push instead (the remote holding no
  reset ref before `tessr setup converge`, the hook writing `refs/tessera/reset/dec/1` at the second repository's reset
  commit and declining): exit 1, `E-ALLOC-PUBLISH`, the remote holding no `refs/tessera/alloc/dec`; with the hook
  removed, the next `tessr setup converge` has the outcome above;
- **a name held before the push and deleted during it** (a second local-mode repository whose
  `dec` was reset pushed its `refs/tessera/reset/dec/1` at its reset commit C before `tessr setup converge` runs, and the
  remote's `post-receive` hook deletes `refs/tessera/reset/dec/1`): exit 2, `E-ALLOC-REMOTE`, its message exactly
  `the publish left out the reset refs the remote holds at another commit: refs/tessera/reset/dec/1`; `found`
  holding `refs/tessera/reset/dec/1 no ref`; `next` exactly `the registry is published; to publish its reset refs
  too, run git push origin <local>:refs/tessera/reset/dec/1; refs/tessera/reset/dec/1 on the remote was at C before
  this publish, not this clone's reset, and reads back as no ref: run tessr ledger reset dec --plan --include C, and read
  whether it releases a number as granted twice before this reset`, `<local>` this clone's reset commit; the `tessr
  ledger reset dec --plan --include C` from `next` exits 0, listing C among the reset's parents, and writes no ref; with the
  hook removed, the `git push` from `next` lands the reset ref, and the next `tessr setup converge` exits 0 with no
  `publish-ledger` action;
- **the order of reset refs** (this clone holding, besides `/1`, `refs/tessera/reset/dec/2` and
  `refs/tessera/reset/dec/10` at two of its `dec` Ledger commits, and a second repository having pushed both names
  before `tessr setup converge`, at two distinct Ledger commits of its own `dec` history, `/2` at P2 and `/10` at P10):
  exit 2, `E-ALLOC-REMOTE`, its message exactly `the publish left out the reset refs the remote holds at another
  commit: refs/tessera/reset/dec/2, refs/tessera/reset/dec/10`; `found` naming `refs/tessera/alloc/dec`, then
  `/1`, `/2` and `/10` in that order; `next` exactly `the registry is published; refs/tessera/reset/dec/2 on the remote stays at P2,
  not this clone's reset; refs/tessera/reset/dec/10 on the remote stays at P10, not this clone's reset; read whether
  the plan releases a number as granted twice before this reset: tessr ledger reset dec --plan --include P10 --include
  P2`; with both names deleted by a `post-receive` hook instead of left in place, part 2 gives the `git push` of
  `/2` before that of `/10`;
- **a reset name only the remote holds** (a second local-mode repository whose `dec` was reset
  twice pushed `refs/tessera/reset/dec/1` at its first reset commit R1 and `refs/tessera/reset/dec/2` at its second,
  R2, before `tessr setup converge` runs; this clone's `dec` reset once): exit 2, `E-ALLOC-REMOTE`, its message exactly
  `the publish left out the reset refs the remote holds at another commit: refs/tessera/reset/dec/1; the remote holds
  reset refs this clone does not, at commits outside the published ledger: refs/tessera/reset/dec/2`; `found`
  holding the read-back of the Ledger, `/1` and `/2`; `next` exactly `the registry is published;
  refs/tessera/reset/dec/1 on the remote stays at R1, not this clone's reset; refs/tessera/reset/dec/2 on the remote
  stays at R2, not this clone's reset: run tessr ledger reset dec --plan --include R2 --include R1, and read whether it
  releases a number as granted twice before this reset`; the `tessr ledger reset dec --plan` from `next` exits 0, lists R2
  among the reset's parents and not R1, and writes no ref; the next `tessr setup converge` exits 0 with no
  `publish-ledger` action. The same with this clone's `dec` never reset: the message is the second part alone, and
  `next` names `/1` and `/2`. The remote instead holding only `refs/tessera/reset/dec/5`, pushed by hand at a Ledger
  commit of this clone's `dec` history, and this clone's `dec` never reset: no name is reported, `tessr setup converge`
  exits 0, and the remote's `refs/tessera/alloc/dec` is at the local Ledger head;
- **nothing lands, nothing moves** (the hook declines with a stated reason): exit 2, `E-ALLOC-REMOTE`, its `found`
  holding that reason after `git said: `;
- **nothing lands, the Ledger moves** (the hook points `refs/tessera/alloc/dec` at a Ledger commit of another history
  and declines): exit 1, `E-ALLOC-PUBLISH`, its message saying nothing of this publish landed, `found` the read-back
  of both refs, and no quote of git's words;
- **the Ledger lands and is built on before the read-back** (the hook accepts, and a `post-receive` hook moves the
  Ledger to a Ledger commit whose parent is the pushed one): exit 0, the publish reported done;
- each case again with no reset ref (a Registry never reset): the same outcomes where they apply, and never a partial
  push.

## AC-247 — A relocation's patterns are judged at each file's old name, and a pattern a renamed file leaves is listed

On a fixture whose default branch declares the directory registry `adr` at `docs/adr` with `file_name =
"{n:04}-{title}.md"`, entries `docs/adr/0003-notes.md` and `docs/adr/0004-x.md` bound, and one other tracked file
`docs/adr/notes.md`:
- with `citations.history = ["docs/adr/ADR-*"]`, a commit made by hand that renames both entries to `ADR-003-notes.md`
  and `ADR-004-x.md` and sets `file_name = "ADR-{n:03}-{title}.md"`, nothing else, is refused by `tessr check --tree
  staged`, exit 1, `E-CHECK-RELOCATE` at `.tessera/registries.toml`, naming `citations.history`, `docs/adr/ADR-003-notes.md`
  and `docs/adr/ADR-004-x.md`, and C2 to C4 do not run; `tessr registry move adr --template "ADR-{n:03}-{title}.md" --plan`
  refuses `E-MOVE-PATTERN` naming the same two files;
- with `citations.history = ["docs/adr/**"]`, the same hand-made commit passes `check --tree staged` as a relocation,
  its configuration line ending `(relocates adr)`;
- with `citations.history = ["docs/adr/*.txt"]` and the hand-made commit also renaming `docs/adr/notes.md` to
  `docs/adr/notes.txt`, which is no Entry, the commit is not refused for that file: a hand rename is compared at its
  new name;
- with the template `{n:04}-{title}/README.md` (entries `docs/adr/0003-notes/README.md` and
  `docs/adr/0003-notes/fig.png`, and so on) renamed to `ADR-{n:03}-{title}/README.md` and `citations.exclude =
  ["docs/adr/ADR-*/**"]`, the hand-made commit is refused naming both `README.md` and `fig.png` of each Entry
  directory;
- with `citations.history = ["docs/adr/0003-notes.md"]`, `tessr registry move adr --path docs/decisions --template
  "ADR-{n:03}-{title}.md" --plan` lists `pattern history docs/decisions/0003-notes.md no longer matches
  docs/adr/0003-notes.md -> docs/decisions/ADR-003-notes.md`, and its `--json` `patterns` holds `{"list": "history",
  "pattern": "docs/decisions/0003-notes.md", "from": "docs/adr/0003-notes.md", "to":
  "docs/decisions/ADR-003-notes.md"}`; `--template` alone lists `pattern history docs/adr/0003-notes.md no longer
  matches docs/adr/0003-notes.md -> docs/adr/ADR-003-notes.md`; the commit of each, run without `--plan`, passes
  `check --tree staged` as a relocation of `adr`.

## AC-248 — setup detect writes the Document form and the shape through the statement reader

On a fixture whose `.tessera/registries.toml` declares `adr` in its own `[registries.adr]` table, followed by
`[registries.rul]`, with `adr`'s title written as a multi-line basic string whose first line ends in a line-ending
backslash and whose second line begins `[registries.zzz]` (a valid one-line title), and whose entries make `tessr
setup detect adr` propose a Document form and a shape:
- `tessr setup detect adr` exits 0, writes the `document` and `shape` tables after the last statement of `adr`'s own
  tables and before `[registries.rul]`, leaves every other byte of the file unchanged, the title's included, and
  `tessr setup validate --worktree` then passes;
- the same with the title's second line beginning `[registries.adr.document]`, and `adr` already declaring a Document
  form in its own tables: the declared document tables are replaced and the title is byte-unchanged;
- `adr` declared by dotted keys under `[registries]`: the tables are written at the end of the file, and `tessr
  setup validate --worktree` passes;
- `adr` declared as an inline table, whichever of its keys the proposal changes (`file_name`, `exclude`,
  `check_links`, the Document form, the shape): `E-CONFIG-LAYOUT` located at `.tessera/registries.toml#registries.adr`,
  expecting `a [registries.<key>] table or dotted keys`, exit 1, nothing written; `tessr registry move adr --template
  "{n:04}-{title}.md" --plan` on that declaration is refused the same, at the same location;
- `adr` declared by dotted keys and not by the default branch, over a markdown file: `tessr setup detect` writes
  `check_links = false` as a dotted key after `adr`'s last one, and `tessr setup validate --worktree` then passes;
- no case gives `E-ENGINE-INTERNAL`.

## AC-249 — An engine's attribution workers keep N's floor: capped by the descriptor budget, one pool for every request

With the inputs of the engine's budget code substituted in one process (the platform, the soft open-file limit read
from `RLIMIT_NOFILE`, and the CPUs available), the engine's workers w and its N are:
- at a soft limit of 256: 8, 20, 22, 23, 24 and 32 CPUs give w = 8, 20, 22, 22, 22, 22 and N = 128, 32, 16, 16, 16,
  16;
- at a soft limit of 1 024 on Linux, and on Windows: 8, 118, 119 and 768 CPUs give w = 8, 118, 118, 118 and N = 896,
  16, 16, 16;
- at a soft limit of `unlimited`: the same as at 1 024;
- at a soft limit of 87: w = 1 and N = 16, the one case below the floor; at 88: w = 1 and N = 16;
- for every soft limit from 88 to 4 096 and every CPU count from 1 to 1 024: N + 64 + 8 × w is at most the budget,
  and w equals the CPU count whenever the budget less 64 less 8 per CPU leaves 16 or more.

On Linux, an engine started under a soft open-file limit of 256 writes the start line `tessr system engine <pid>: serving at
most <N> connections (descriptor budget 256, <w> workers for <c> CPUs)`, `<c>` the CPUs available to it and `<w>`
and `<N>` as above for that count. On Linux, an engine whose CPUs available are restricted to 2 (`taskset`), serving
4 `tessr check --tree HEAD` sent at once against a fixture of 20 citing files with no attribution yet in its index:
no more than 2 `git blame` processes are children of the engine at any of its samples, taken every 10 ms from the
first request's acceptance to the last answer; each of the 4 answers is byte-identical to that of the same check run
alone on an engine with a fresh index; and no answer is `E-ENGINE-EXHAUSTED` or `E-ENGINE-INTERNAL`.

## AC-250 — The attribution pool shares its workers among the requests waiting: a hook-sized request is not queued behind a full build

On the engine's attribution pool, each blame replaced by a task that holds its worker until the test ends it, and
that records the order in which tasks start:
- sized to 4 workers, a batch A of 100 tasks submitted, then, once A1 to A4 run, a batch B of 6, then each running
  task ended in turn, the earliest started first: after B's submission the tasks start B1, B2, A5, A6, B3, B4, A7, A8,
  B5, B6;
- sized to 1 worker, A of 100 submitted and its first task running, then B of 6, each running task ended in turn:
  the tasks start A1, A2, B1, A3, B2, A4, B3, A5, B4, A6, B5, A7, B6, then A's others in order;
- sized to 1 worker, a task of a batch Z running, batches A, B and C of 50 tasks each submitted in that order, then
  each running task ended in turn: the tasks start Z's, then A1, B1, C1, A2, B2, C2, and so on, no batch waiting for
  another to finish;
- in every case, no more than the pool's size of tasks run at any instant, and each batch's results are returned in
  the order of its tasks, as when it runs alone.

On Linux, an engine whose attribution pool is sized to 2 workers (w = 2), serving a repository whose cold `tessr
check --tree HEAD` alone takes at least 5 s (a generated corpus of python/peps' size, 589 citing files): with the Derived index removed,
a `tessr check --tree HEAD` is sent, and 0.3 s after it, a line added at the end of one citing file whose sections no
Citation names, and staged, `tessr check --tree staged --changed`, the pre-commit hook's check, so that it judges that
file's citations alone. The engine runs with `GIT_TRACE` set to one file, which records each git process it starts,
in the order they start. The staged check exits as it does alone, its answer byte-identical to the same check sent
alone to an engine with the index removed, and answers before the `tessr check --tree HEAD` answers; that check's
answer is byte-identical to its answer alone; and no answer is `E-ENGINE-EXHAUSTED` or `E-ENGINE-INTERNAL`. In the
trace, the staged check's blame of the edited file, the one `git blame` run with `--contents -`, starts before 32
(16w) of the full check's blames have started after the staged check's first git process, its read of the index
(`git ls-files -s`). No bound of the criterion reads a clock. The bound is one neither defect meets, each by
hundreds on this corpus of 589 citing files: a staged check that blames every citing file of `HEAD` shares the line
with the build for as many blames, and one whose blames wait behind the build's starts its staged call after nearly
all of the build's.

With the path of every blame the engine runs recorded, on a fixture of 20 citing files, one citing file whose sections
no Citation names edited by a line added at its end and staged: with the Derived index removed, `tessr check --tree
staged --changed` runs exactly 2 blames, both of that file (`HEAD`'s full call, then the staged call); after `tessr
check --tree HEAD`, it runs exactly 1, of that file.

## AC-251 — An open-file limit above 1 024 gives the engine a descriptor budget of 1 024

With the inputs of the engine's budget code substituted in one process (the platform, the soft open-file limit read
from `RLIMIT_NOFILE`, and the CPUs available), at soft limits of 1 025, 4 096, 65 536 and 1 048 576, each with 8 and
with 768 CPUs, the descriptor budget is 1 024 and w and N are those of a soft limit of 1 024 (w = 8 and N = 896; w =
118 and N = 16); at a soft limit of 1 024 or less, the budget is the soft limit, as before (AC-249). On Linux, an
engine started under a soft open-file limit of 1 048 576 writes `descriptor budget 1024` in its start line, and its N
there is that of a budget of 1 024 for its CPUs; every git process it starts for a request has the soft open-file
limit 1 048 576 (read from `/proc/<pid>/limits`), the limit its user set; and a flood of 2 000 connections that never
finish their heads, sent as in AC-245, never holds more than that N connections open at once.

## AC-252 — A declared name written in markdown prose cites its Entry: a whole word, in its declared case, the longest name first

**The names fixture.** A repository whose configuration declares a Global registry (in `.tessera/registries.toml`,
`[global]` with no `key` (the default, `global`), `prefix = "GLOBAL"`, `title = "Names"`, `files = ["docs/names.md"]` and rows on a
table whose name column is `Name` and aliases column `Aliases`) and a
directory registry `dec` (prefix `DEC`, title "Decisions", `names = ["Decisions"]`) holding one bound Entry, `DEC-1`; `docs/names.md` declares
these entries, every name bound in the Ledger: "Ledger"; "Acceptance criteria" with the alias "AC"; "Registry"; "File
registry"; "ubCode"; "Node.js"; "Knowledge base"; "Knowledge graph"; "Engine". Below, *a Citation of "X"* is a line
`tessr brief "X" --json` lists under its cited by, marked by name with the span written, and *no Citation* means no
Entry's brief lists the line by name.

On the names fixture, each line below, written alone in a paragraph of `docs/a.md` and committed, gives exactly:
- `The Ledger records it.`: one Citation of "Ledger"; `the ledger records it`: no Citation, and `tessr brief Ledger`
  lists the line under its case variants; `LEDGER`: no Citation;
- `Ledgers`, `LedgerX`, `Ledger_x` and `éLedger`: no Citation (a word character continues the word, `é` a letter of
  the pinned Unicode 15.0 table);
- `ubCode's`, `ubCode’s` and `ubCode-based`: one Citation of "ubCode" each; `see the Ledger.`: one Citation of
  "Ledger"; `Node.js runs it`: one Citation of "Node.js";
- `a File registry holds rows`: one Citation of "File registry", and none of "Registry"; `the Knowledge base`: one
  Citation of "Knowledge base" and none of "Knowledge graph";
- `Acceptance` ending one line and `criteria are listed` opening the next, in one paragraph: one Citation of
  "Acceptance criteria", located at the first line; the same two lines separated by a blank line: no Citation;
- `**Acceptance criteria**`: one Citation; `**Acceptance** criteria`: no Citation;
- the heading `## Ledger`, the table cell `| Ledger |` and the link text of `[Ledger](b.md)`: one Citation of
  "Ledger" each;
- `AC holds it`: one Citation of "Acceptance criteria", by its alias.

A name the tree declares and no Ledger row binds cites nothing, and still takes its span. With a row added by hand
to `docs/names.md` declaring "Knowledge base index", which no Ledger row binds, and `docs/a.md` holding `the
Knowledge base index` in one paragraph and `the Knowledge base` in another, in the working tree, not committed:
`tessr brief "Knowledge base" --json` lists the second line under *cited by* and not the first;
`tessr brief "Knowledge base index"` is refused `E-ENTRY-UNREGISTERED`, exit 1, located at that row; and `tessr check
--tree worktree` reports no finding.

A name, not its number, is how prose cites a Global entry (AC-432). With `The Ledger records it.` in one paragraph of
`docs/a.md` and `GLOBAL-<n>`, `<n>` the number bound to "Ledger", in another, committed:
- `GLOBAL-<n>` is refused `E-CITE-NAME-NUMBER` and cites nothing: `tessr brief Ledger --json` and `tessr brief
  GLOBAL-<n> --json` each list `The Ledger records it.` under *cited by*, by name, and not the other line;
- `tessr resolve GLOBAL-<n>` answers `bound`, located at the row declaring "Ledger" in `docs/names.md`: a command
  still takes a number as its argument;
- `tessr status global` lists every Entry, one line each in ascending number, each of the nine `docs/names.md`
  declares as `GLOBAL-<number>` titled by its primary name, `bound`, located at its declaring row's line in
  `docs/names.md`, and `--json` lists the same entries (the registries' entries are AC-259's);
- `GLOBAL-<k>` written in prose, `<k>` a number the global ledger never allocated, is refused `E-CITE-NAME-NUMBER` by
  `tessr check --tree HEAD`, exit 1, its `next:` `write the words you mean: a name is never cited by a number`, and
  never `E-CITE-UNKNOWN`;
- `GET /v1/kinds` lists the Global registry after `dec`, with the key `global`, the prefix `GLOBAL`, the title `Names`
  and the id form alone, marking it `"global": true`, and `tessr status global` prints that row as its first line;
- a shape field's `cites` never lists the Global registry's key: with `dec`'s shape declaring a field `Informs` whose
  `cites = ["dec", "global"]`, `tessr setup validate --worktree` is refused `E-CONFIG-SCHEMA`, exit 1, located at that
  `cites` key, its `next:` to remove `"global"`, since a name is cited by writing it and `cites` judges addresses
  alone; with `cites = ["dec"]`, an Entry of `dec` writing `**Informs:** DEC-1, the Ledger` gives no finding;
- the Global registry declares no Cite-from policy, so a name cites from every place and its number from none: `The
  Ledger records it.` written in the document of `DEC-1`, in `docs/a.md`, which no Entry holds, and in the meaning
  cell of the row declaring "Engine" is each a Citation of "Ledger"'s Entry, and `tessr check --tree HEAD` reports no
  finding for any of them; `GLOBAL-<n>` written in each of those places is refused `E-CITE-NAME-NUMBER`, the meaning
  cell included; a `[global.shape]` table declaring `cited_from = ["dec"]` is refused `E-CONFIG-SCHEMA` at
  `.tessera/registries.toml#global.shape`, exit 1.

Running the same briefs twice gives byte-identical output.

## AC-253 — A declared name cites nothing inside an Address token, before a dash and a digit, in a path, in code, in a quotation or in a file read whole

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On the names fixture of AC-252, with the registry `acc` added (prefix `AC`, title "Accepted", Entry `AC-1` bound),
each of these, written in `docs/a.md` and committed, gives no name Citation:
- `AC-1`, which stays one address Citation of `AC-1`; `AC-01`, a zero-padded lookalike reported as it is today;
  `AC-draft-3f9a1c-2`, a Provisional id, whose `AC` no `-` and digit follows, so its Address token alone exempts
  it; `Engine-2` and `XY-3`, followed by `-` and a digit;
- `tools/Ledger.py`, `docs/Ledger/x`, `Ledger\x`, `Ledger.md` and `Engine/Door`, each written outside code;
- `Ledger` in a code span, in a fenced code block, in a link destination (`[x](Ledger.md)`), in the file's front
  matter, in a block quote (`> The Ledger`) and in a callout written as a block quote (`> [!NOTE] Ledger`).

`Ledger` written in a tracked `notes.txt` and in a tracked `tool.py` is no name Citation, while `DEC-1` written in the
same two files stays an address Citation of `DEC-1`. With `citations.history = ["docs/log.md"]` and `Ledger` written in
`docs/log.md`, `tessr check --tree HEAD --json` lists that Citation under `history` and reports no finding for it. A
`Ledger` written in the value of a field whose Address type names `dec` only (`cites = ["dec"]`), as `**Informs:**
DEC-1, the Ledger`, gives no `E-SHAPE-FIELD`.

## AC-254 — A name is declared by a Ledger act, and its shape, its uniqueness and its states are judged

On the names fixture of AC-252:
- `tessr mint global "Engine core" --alias "EC"` allocates one number, binds both names to it in one Ledger commit
  whose author is the signer, and writes one row whose name cell is `Engine core` and whose aliases cell is `EC`;
  `tessr check --tree staged` then exits 0;
- `tessr mint global` of `C++`, `id / address`, `X` and `DEC-3`, and `tessr mint global -- -Engine`, are each refused
  `E-NAME-SHAPE`, exit 1, and allocate no number; `tessr mint global -Engine`, its operand not written after `--`, is
  refused `E-CLI-USAGE`, exit 1, naming `-Engine` and the `--` that a leading `-` needs, and allocates no number;
  `tessr mint global "Engine core" --alias -E`, an option's value written as its own argument and starting with `-`,
  is refused `E-CLI-USAGE`, exit 1, naming `--alias` and the form `--alias=-E` that such a value needs, never `--`,
  and allocates no number; `tessr mint global "Engine core" --alias=-E` is refused `E-NAME-SHAPE`, exit 1, and
  allocates no number;
- a token that starts with `-` before the command: `tessr -x mint global "Gate"`, `tessr -x status` and `tessr -x` are
  each refused `E-CLI-USAGE`, exit 1, nothing on standard output, standard error holding exactly the two lines
  `tessr: error[E-CLI-USAGE]: tessr: -x is no option of tessr; expected an option of tessr, or a command, found -x.`
  and `  next: write the command first and its options after it; to list the commands: tessr --help`, and no number is
  allocated; `tessr --json status` is refused the same way, its JSON error `{"code": "E-CLI-USAGE", "location":
  "tessr", "message": "--json is no option of tessr", "expected": "an option of tessr, or a command", "found":
  "--json", "next": "write the command first and its options after it; to list the commands: tessr --help"}`;
- `tessr mint global "ledger"` and `tessr mint global "LEDGER"` are refused `E-NAME-TAKEN`, exit 1, naming the Entry of
  "Ledger" and the state `active`, and allocate no number; two clones of one remote each running `tessr mint global
  "Gate"` before either fetches: the first exits 0 and the second is refused `E-NAME-TAKEN`;
- a row added by hand declaring "engine", or declaring "Ledger" a second time, or declaring "Decisions", is refused
  `E-NAME-DUPLICATE` by `tessr check --tree staged`, exit 1, at that row; so is a second row declaring "AC", an alias of
  "Acceptance criteria", beside a new name;
- a row added by hand declaring "Door", which no Ledger row binds: `tessr check --tree staged` exits 1 with
  `E-NAME-UNREGISTERED` at that row, and `tessr check --tree worktree` reports no finding for it;
- `tessr adopt docs/names.md#Motor` is refused `E-NAME-DUPLICATE`, exit 1, and writes no Ledger commit, for a row
  added by hand declaring "Motor" beside "AC", whose own row stays, whether the new row stands before or after that
  row; and for the rows of "Ledger" and "Engine" replaced by one row declaring "Ledger", "Engine" and "Motor", which
  `tessr check --tree staged` refuses `E-NAME-DUPLICATE` at that row;
- a commit removing "Engine" from its row, with no Ledger act: `tessr check --tree staged` exits 1 with
  `E-NAME-UNBOUND` naming "Engine"; a branch created before "Engine core" was minted, judged after the mint, reports
  no finding for "Engine core" (it is pending there), and `Engine core` written in its prose is no Citation;
- "Valve" minted on `main`, and its row then removed from `main` with no Ledger act in a commit made without the
  hook: `tessr check --tree main` exits 1 with `E-NAME-UNBOUND` naming "Valve", and so does `tessr check --tree
  late`, `late` a branch created before the mint, once it has merged `main`.

In a repository whose default branch declares no Global registry, a commit adding the names fixture's two
`[global]` tables and nothing else in its configuration, with `docs/names.md` holding a declaring row, is judged by
its own configuration: `tessr check --tree staged` exits 0, the row resolving as the Ledger's
creation will bind it, and `tessr adopt docs/names.md --plan` lists it marked `(at ledger creation)`; with
`docs/names.md` holding the table's header alone, it exits 0; with a pattern added to `citations.exclude` in the same
commit, it is not refused, a declaration that adds a Registry carrying the entries it adds to the outcome lists.

## AC-255 — A declaration shows every Citation it would make before it binds, and its Ledger commit records the count

On the names fixture of AC-252, with `docs/a.md` holding `Gate` three times in prose (once in `Gate-based`, once
opening a sentence, once mid-sentence) and once in a code span, and no name "Gate" declared:
- `tessr mint global "Gate" --plan` exits 0, prints 3 citations in 1 file and the 3 lines, the hyphen compound and
  the sentence start before the mid-sentence line, and writes nothing: no Ledger commit, and no file of the tree
  changes; `--json` lists the 3 citations;
- with `Gate` written 60 times in prose, the text lists 50 lines and `and 10 more (--json lists every one)`, and
  `--json` lists 60;
- `tessr mint global "Gate"` prints the same counts, and its Ledger commit's message holds `bind "Gate" to
  GLOBAL-<n>: 3 citations in 1 file at <coordinate>`, `<n>` the number allocated and `<coordinate>` the working
  tree's Coordinate stamp;
- a row adding the alias "Gates" to that Entry, then `tessr adopt docs/names.md#Gate --plan`, prints the citations
  "Gates" would make and writes nothing; without `--plan`, its Ledger commit's message holds the same counts;
- in a fresh Global registry, with three rows written by hand in `docs/names.md` and none bound, `tessr adopt
  docs/names.md --plan` previews the three rows and writes nothing, and without `--plan` writes three Ledger commits,
  one per row in file order, each binding that row's names to the next number; run again, it exits 1
  `E-ADOPT-KNOWN`; with one of the three rows holding a name another row also declares, it exits 1
  `E-NAME-DUPLICATE` and writes no Ledger commit; no run answers `E-ADOPT-OUTSIDE`.

## AC-256 — A rename retires the name, never the Entry, and a retired name is refused only where the tree no longer declares it

A retired name is refused only in a tree whose history declared it. On the names fixture of AC-252, with a branch
`early` made from `main` before `tessr mint global "Gate"` lands a row declaring "Gate", and one commit on `early`
writing `the Gate opens.` in `docs/c.md`: once `main` has retired "Gate" with its Entry (`tessr retire GLOBAL-<g>
--force`) and removed its row, `tessr check --tree early` exits 0 and `the Gate opens.` is no Citation there. Then
`git merge --no-commit main` on `early`, with no conflict and `MERGE_HEAD` written: `tessr check --tree staged` exits 1
with `E-CITE-NAME-RETIRED` at that line, and so does `tessr check --tree early` once the merge is committed, though
`docs/names.md` in the merge equals the file in both its parents.

On the names fixture of AC-252, its default branch `main` writing `the Ledger` in `docs/a.md`, on a branch `rename`:
- `tessr retire --name "Ledger" --by "Allocation ledger" --plan` lists `the Ledger` in `docs/a.md` among the citations
  of "Ledger", lists the citations of "Allocation ledger", and writes nothing;
- `tessr retire --name "Ledger" --by "Allocation ledger"` exits 0 in one Ledger commit: "Allocation ledger" is bound
  `active` to the same number, "Ledger" is `retired` with the successor "Allocation ledger", and
  `tessr resolve GLOBAL-<n>` answers `bound`; the commit's author is the signer, its op lines are
  `retire-name <n> Ledger` and `bind <n> Allocation ledger`, and its message is
  `Retire "Ledger" of GLOBAL-<n>, succeeded by "Allocation ledger"`, a blank line,
  `retire "Ledger": <k> citations in <m> files at <coordinate>` and
  `bind "Allocation ledger" to GLOBAL-<n>: <j> citations in <i> files at <coordinate>`, the counts its preview
  printed;
- `tessr check --tree main` exits 0, `the Ledger` still a Citation there, and "Allocation ledger" reported nowhere;
- with the row edited to declare "Allocation ledger" and the prose untouched, `tessr check --tree staged` exits 1 with
  `E-CITE-NAME-RETIRED` at `docs/a.md`, naming the successor "Allocation ledger" and `next: tessr fix name --plan`,
  and so does `tessr check --tree staged --changed`, though only `docs/names.md` is changed; `tessr resolve
  GLOBAL-<n>` answers `bound`; `tessr check --tree worktree` reports no finding;
- `tessr retire --name "Registry"`, "Registry" being its Entry's one active name, is refused `E-RETIRE-NAME`, exit 1,
  and writes nothing; `tessr retire --name "Registry" --by "Ledger"` is refused the same way;
- `tessr retire --name "AC"` exits 0 in one Ledger commit authored by the signer, whose one op line is
  `retire-name <a> AC`, `<a>` the number of "Acceptance criteria", and "Acceptance criteria" stays `active`;
- each of these is refused, exit 1, and writes nothing: `tessr retire --name "Gate"`, which no Ledger row binds,
  `E-RETIRE-STATE`; `tessr retire --name "ledger"`, `E-RETIRE-STATE` naming "Ledger"; `tessr retire --name "Ledger"`
  once it is retired, `E-RETIRE-STATE` naming the state `retired` and the successor;
  `tessr retire --name "Engine" --by "Engine"`, `E-CLI-USAGE`;
  `tessr retire --name "Acceptance criteria" --by "Ledger"` before "AC" is retired, `E-NAME-TAKEN` naming
  "Ledger"'s Entry and the state `retired`; and, with a row declaring "Gate" added by hand,
  `tessr retire --name "Acceptance criteria" --by "gate"` before "AC" is retired, `E-NAME-DUPLICATE` located at
  `global#gate`, its message naming that row's path and line;
- an entry of `.tessera/ignore.toml` whose `code` is `E-CITE-NAME-RETIRED` is refused `E-IGNORE-CODE`, exit 1, at its
  `code` key;
- `tessr retire GLOBAL-<m> --force`, `<m>` the number of "Engine", retires the Entry: `tessr resolve GLOBAL-<m>` answers
  `retired`, and "Engine" is retired with it, in one Ledger commit authored by the signer whose op lines are
  `retire <m>` and `retire-name <m> Engine`.

On the names fixture, with `Engine` written in `docs/a.md`, `tessr retire GLOBAL-<m> --by GLOBAL-<n>` on `main` exits
0 in one Ledger commit authored by the signer, whose op lines are `retire <m>`, `retire-name <m> Engine` and
`supersede <m> GLOBAL-<n>`; then `tessr resolve GLOBAL-<m>` answers `retired` followed by `(superseded by "Ledger",
bound)`, and `tessr brief GLOBAL-<m>` prints that chain and `next: tessr brief Ledger`, a global successor named by
its name; with the row of "Engine" removed and staged, `tessr check --tree staged` exits 1 with `E-CITE-NAME-RETIRED`
at `docs/a.md`, naming its successor "Ledger", and no number, its `next:` naming `tessr fix name "Engine" "Ledger"
--plan`.

`tessr retire --name` names the row to edit, and edits none. With `Read cache` declared at
`docs/names.md:3`, its alias `Answer cache`, both bound to `TERM-1`:

- `tessr retire --name "Answer cache"`, drafted or with `--now`, ends `next: remove "Answer cache" from the aliases of
  its row at docs/names.md:3`;
- `tessr retire --name "Read cache" --by "Reply cache"` ends `next: write "Reply cache" in place of "Read cache" as the
  name of its row at docs/names.md:3`;
- `tessr retire --name "Read cache"`, the alias staying active, ends `next: write another active name of TERM-1 in place
  of "Read cache" as the name of its row at docs/names.md:3`;
- run on a working tree whose row no longer declares the name, each prints no such line;
- no run changes a byte of `docs/names.md`.

## AC-257 — A retired name becomes plain words only by an explicit release, landed with the commit that removes it, and a name is never granted twice

On the repository of AC-256 after the branch `rename` landed on `main` with its `fix name`, so that `main` no longer
declares "Ledger":
- `tessr retire --name "Ledger" --release --plan` exits 0, lists every line of the working tree that cites "Ledger",
  and writes nothing; without `--plan` it exits 0 and the names record holds "Ledger" `released`;
- after the release, `the Ledger` written in prose and staged gives no finding and no name Citation, and `tessr
  brief "Allocation ledger"` does not list it;
- with `main` checked out before `rename` landed, its working tree declaring "Ledger", the same release is refused
  `E-RETIRE-RELEASE`, exit 1, located at `global#Ledger`, naming `docs/names.md` and the line of the row declaring
  "Ledger", and writes nothing: the Ledger head is unchanged;
- `tessr mint global "Ledger"` is refused `E-NAME-TAKEN` naming the state `released`; before the release, naming
  `retired`;
- a row added by hand declaring "Ledger" after the release is refused `E-NAME-RELEASED` by `tessr check --tree
  staged`, exit 1, with no `E-NAME-DUPLICATE`, and "Allocation ledger"'s Entry stays bound by its own row;
- `tessr retire --name "Allocation ledger" --release`, "Allocation ledger" being its Entry's one active name, is
  refused `E-RETIRE-NAME`, not `E-RETIRE-RELEASE`, and writes nothing; `tessr retire --name "Ledger" --by "Gate"`
  is refused `E-RETIRE-STATE` and writes nothing, before the release ("Ledger" retired) as after it ("Ledger"
  released); `tessr retire --name "Ledger" --release --by "Gate"` is refused `E-CLI-USAGE`, exit 1, before the
  release as after it, and writes nothing; so is `tessr retire --name "VLV" --release --by "Valve 2"` on the branch
  below, "VLV" active;
- on a branch, after `tessr mint global "Valve" --alias "VLV"` and with the row of "Valve" not on `main`: with that
  row still declaring "VLV" in the working tree, `tessr retire --name "VLV" --release` is refused
  `E-RETIRE-RELEASE`, exit 1, and writes nothing; with "VLV" removed from that row in the working tree,
  `tessr retire --name "VLV" --release` exits 0 in one Ledger commit authored by the signer, whose op lines are
  `retire-name <v> VLV` then `release-name <v> VLV`, `<v>` the number of "Valve", and whose message is
  `Retire "VLV" of GLOBAL-<v>`, a blank line, `retire "VLV": <k> citations in <m> files at <coordinate>` and
  `release "VLV": <j> citations in <i> files at <coordinate>`; the names record then holds "VLV" `released`.

A release reddens only a tree that declares the released name while the default branch does not. On the same
repository, before
"Ledger" is released, with `docs/record.md` declared history (`citations.history`) and writing `the Ledger index`,
`tessr mint global "Ledger index"` landed on `main` in a row, a branch `old-index` then made from `main`, and then on
`main` "Ledger index" retired with its Entry (`tessr retire GLOBAL-<x> --force`) and its row removed,
`tessr check --tree main` exiting 0 and its `--json` listing the line of `docs/record.md` under `history` as a name
Citation of `GLOBAL-<x>` with the span `Ledger index`:
- `tessr retire --name "Ledger index" --release --plan` lists that line as becoming a Citation of `GLOBAL-<n>`,
  "Ledger"'s Entry, by the name "Ledger", in history, and writes nothing;
- after the release, `tessr check --tree main` still exits 0, and its `--json` lists that line under `history` as a
  name Citation of `GLOBAL-<n>` with the span `Ledger`;
- `tessr check --tree old-index` exits 0 before the release; after it, it exits 1 with `E-NAME-RELEASED` at its row
  declaring "Ledger index", its `next:` naming a merge of `main`, and no other error; after `old-index` merges
  `main`, it exits 0.

**A word decommissioned in one commit.** On the names fixture of AC-252, with `tessr mint dec "Engine and errors"`
landed on `main` (`DEC-2`, its file headed `# DEC-2 — Engine and errors`) and `docs/a.md` on `main` holding
`Engine starts first.` opening one paragraph and `the Engine runs` in another, each of the three lines a Citation of
"Engine" (`GLOBAL-<m>`, whose one name is "Engine"), and `tessr check --tree main` exiting 0; on a branch `decom` made
from `main`, and a branch `stale` made from `main` beside it, every retirement of `GLOBAL-<m>` below taking `--force`,
since `main` binds it:
- with the row of "Engine" still in the working tree, `tessr retire GLOBAL-<m> --release --force` is refused
  `E-RETIRE-RELEASE`, exit 1, located at `global#Engine` and naming `docs/names.md` and the row's line; the Ledger head
  is unchanged;
- `tessr retire DEC-1 --release`, `DEC-1` no Global entry, is refused `E-CLI-USAGE`, exit 1, and writes nothing;
- with that row deleted in the working tree and not staged, `tessr retire GLOBAL-<m> --release --force --plan` exits
  0, lists the three lines and no other, each becoming plain words, and writes nothing; then
  `tessr retire GLOBAL-<m> --release --force` exits 0 in one Ledger commit authored by the signer, whose op lines are
  `retire <m>`, `retire-name <m> Engine` and
  `release-name <m> Engine`, and whose message is `Retire GLOBAL-<m>`, a blank line,
  `retire "Engine": 3 citations in 2 files at <coordinate>` and
  `release "Engine": 3 citations in 2 files at <coordinate>`; the names record holds "Engine" `released`, and
  `tessr resolve GLOBAL-<m>` answers `retired`;
- with the index still declaring "Engine", as `main` does, `tessr check --tree staged` exits 0, and the three lines
  are still citations of "Engine" in it;
- once the deletion is staged, `tessr check --tree staged` and `tessr check --tree staged --changed` each exit 0 with
  no finding, and none of the three lines is a Citation; committed on `decom`, the commit changes `docs/names.md`
  alone, and `DEC-2`'s file and `docs/a.md` are byte-identical to `main`'s;
- before `decom` lands, `tessr check --tree main` and `tessr check --tree stale` each exit 0 with no
  `E-NAME-RELEASED`, the three lines still citations of "Engine" in both;
- once `main` merges `decom`, `tessr check --tree main` exits 0 and none of the three lines is a Citation there;
  `tessr check --tree stale` exits 1 with `E-NAME-RELEASED` at its row declaring "Engine", its `next:` naming a
  merge of `main`, and no other error; after `stale` merges `main`, it exits 0.

On the names fixture of AC-252, with `tessr mint global "Engine room"` landed on `main` and `The Engine room is warm.`
in `docs/a.md`, a Citation of "Engine room": with the row of "Engine room" deleted in the working tree,
`tessr retire GLOBAL-<r> --release --force --plan`, `<r>` its number, lists that line as becoming a Citation of
`GLOBAL-<m>` by the name "Engine", with the span `Engine` and the verdict `resolves`; after the act and with the
deletion staged, `tessr check --tree staged` exits 0, and `tessr brief Engine --json` lists the line as a Citation by
name with the span `Engine`.

**An Entry already retired releases its names alone, its first successor apart.** On the names fixture of AC-252,
after `tessr retire GLOBAL-<m> --force` ("Engine"'s Entry, no successor) and with the row of "Engine" deleted in the
working tree:
- `tessr retire GLOBAL-<m> --by DEC-1 --release` and `tessr retire GLOBAL-<m> --by DEC-1 --release --plan` are each
  refused `E-CLI-USAGE`, exit 1, and write nothing: the Ledger head is unchanged;
- `tessr retire GLOBAL-<m> --release` exits 0 in one Ledger commit authored by the signer, whose one op line is
  `release-name <m> Engine` and whose message is `Release GLOBAL-<m>`, a blank line, and
  `release "Engine": <k> citations in <i> files at <coordinate>`; run again, it is refused `E-RETIRE-STATE`, exit 1,
  and writes nothing;
- `tessr retire GLOBAL-<m> --by DEC-1` then exits 0 in one Ledger commit whose one op line is `supersede <m> DEC-1`
  and whose message is `Supersede GLOBAL-<m>`, and `tessr resolve GLOBAL-<m>` names `DEC-1` as its successor.

**A release reads the working tree under the configuration `check` selects for it.** On the names fixture of AC-252
built with `dec` declaring `names = ["DR"]`, as in AC-259, and `docs/a.md` writing `The DR holds it.`, a Citation of
"DR":
- with `dec` still declaring "DR" in the working tree, `tessr retire --name "DR" --release` is refused
  `E-RETIRE-RELEASE`, exit 1, located at `global#DR` and naming `.tessera/registries.toml`, and writes nothing;
- with "DR" removed from `dec`'s `names` in the working tree's `.tessera/registries.toml`, so that
  `tessr check --tree worktree` prints `configuration: worktree (edits dec)`, `tessr retire --name "DR" --release
  --plan --json` exits 0, lists `The DR holds it.` as becoming plain words, carries under `configuration` the object
  `tessr check --tree worktree --json` carries under `configuration`, and writes nothing; then
  `tessr retire --name "DR" --release` exits 0;
- with that edit staged, `tessr check --tree staged` exits 0 and `The DR holds it.` is no Citation.

## AC-258 — fix name rewrites exactly the refused name spans, and nothing else

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On the branch `rename` of AC-256, with `docs/a.md` holding `the Ledger's head` and `Ledger` in prose, `Ledger` in a
code span and in a block quote, `GLOBAL-<n>` once in a code span, and `Ledger` in a tracked `notes.txt` and in a
history file:
- `tessr fix name --plan` exits 0, prints a unified diff with 3 lines of context that turns exactly the two prose
  spans into `Allocation ledger` (`the Allocation ledger's head`), and writes nothing;
- `tessr fix name` writes exactly that diff, stages nothing and writes no Ledger commit; every other byte of every
  file is unchanged, the code spans, the block quote, `notes.txt` and the history file included; `tessr check --tree staged`
  then reports no `E-CITE-NAME-RETIRED`;
- `tessr fix name "Ledger" "Allocation ledger"` run again is refused `E-READDRESS-SOURCE`, exit 1;
  `tessr fix name "Ledger" "Gate"`, "Gate" bound by no Ledger row, is refused `E-READDRESS-TARGET`;
- `fix --plan` plans no name rewrite. Before `fix name` runs, with a paragraph `see DEC-001` added to
  `docs/a.md` and not staged: `tessr fix --plan` exits 1 and prints a unified diff whose one hunk turns
  `see DEC-001` into `see DEC-1`, then `fix: 1 planned, 0 not planned`; no `-` or `+` line of that diff holds
  `Ledger`; its `--json` lists one finding, `E-CITE-PADDED`, and no `E-CITE-NAME-RETIRED`; it leaves the working
  tree, the index and every ref byte-unchanged; and once `docs/a.md` is staged, `tessr check --tree staged` still
  refuses both prose spans `E-CITE-NAME-RETIRED`, each `next:` naming `tessr fix name --plan`.

## AC-259 — A Registry is an Entry of the Global registry under the names its configuration lists, and its title is no name

On the names fixture of AC-252, built with its registry `dec` declaring `names = ["Decisions", "DR"]` and
`description = "The decision records."` before the Global registry's Ledger is created, after `tessr setup converge`:
- "Decisions" and "DR" are bound to `GLOBAL-1` by the global ledger's creation commit, whose op lines are `adopt 1`,
  `bind 1 Decisions` and `bind 1 DR`; `Decisions` and `DR` written in prose are citations of it, and `DEC`, the
  prefix, written in prose is no Citation;
- `tessr brief Decisions` prints `The decision records.` as the node's text, located at its line in
  `.tessera/registries.toml`;
- `tessr status global` lists ten entries in ascending number: `GLOBAL-1` titled `Decisions`, `bound`, located at the
  `names` line of `[registries.dec]` in `.tessera/registries.toml`, then the nine of AC-252; `--json` lists the same
  ten.

**A title is no name.** In a repeat of that fixture where `dec` declares no `names` and the title "Decisions", with
`docs/a.md` writing `## Decisions` and `Decisions are logged.`: the global ledger's creation binds no number for
`dec`, neither line is a Citation, `tessr brief Decisions` finds no name, and `tessr adopt .tessera/registries.toml
--plan` prints `dec: "Decisions" is a display string, no name; list it in names to declare it` and binds nothing. In
a repository whose global ledger already binds "Decisions" to `dec`'s Entry from a title, a configuration whose `dec`
lists no `names`: `check --tree HEAD` exits 1 with `E-NAME-UNBOUND` at the `title` line of `[registries.dec]`, its
`next:` `list it in names to keep it (names = ["Decisions"]), or retire it: tessr retire --name "Decisions" --plan`;
with `names = ["Decisions"]` added and no Ledger act, it exits 0, and "Decisions" stays bound to its number. A
title changed while `names` does not list it needs no Ledger act and changes no verdict; the tree is still a
declaration, its configuration line `(edits dec)`. The title-line finding covers every name the Ledger binds to
`dec`'s Entry while `names` lists none of them, and an Entry left with no name is `E-ENTRY-UNBOUND` with the same
`next:`. A title the Ledger bound before the rule, its locator `.tessera/registries.toml#dec`, counts as declared in
every version that writes it as `dec`'s title; a historical title the Ledger binds to no Entry, or to another, is no
name, so a bound name the tree does not declare and that only equals such a title is pending, not
`E-NAME-UNBOUND`. `tessr adopt .tessera/registries.toml --plan` prints the display-string line on every run, its
`--json` adding `"display": [{"registry": "dec", "title": "Decisions"}]`. For a `names` array written over several
lines, the Entry's line is its primary name's.

**A Registry edited or removed is judged by its own configuration.** On the names fixture so converged, with
`docs/a.md` also writing `The Decisions hold it.` and `The DR holds it.` in two paragraphs:
- a commit changing the first name of `dec` from "Decisions" to "Records", staged with no Ledger act: `tessr check --tree staged` exits 1
  with `E-NAME-UNREGISTERED` for "Records", at its line of `.tessera/registries.toml`, and `E-NAME-UNBOUND` naming
  "Decisions", each `next:` naming `tessr retire --name "Decisions" --by "Records" --plan`, and no other error; its
  configuration line reads `configuration: staged (edits dec)`;
- the same commit with `tessr retire --name "Decisions" --by "Records"` run first: `tessr check --tree main` exits 0;
  `tessr check --tree staged` exits 1 with `E-CITE-NAME-RETIRED` at `The Decisions hold it.`, naming "Records", its
  `next:` naming `tessr fix name --plan`, and no other error; after `tessr fix name` the line reads
  `The Records hold it.` and the staged tree exits 0; after the commit lands, `tessr check --tree HEAD` exits 0;
- a commit adding "DX" to the `names` of `dec`: `tessr check --tree staged` exits 1 with `E-NAME-UNREGISTERED` for
  "DX"; `tessr adopt .tessera/registries.toml#DX` writes one Ledger commit whose op line is `bind 1 DX` alone, and the
  counter does not change; the staged tree then exits 0, and `tessr check --tree main` exits 0;
- a commit removing "DR" from the `names` of `dec`, with no Ledger act: `tessr check --tree staged` exits 1 with
  `E-NAME-UNBOUND` naming "DR"; with `tessr retire --name "DR"` run first, `tessr check --tree main` exits 0, and the
  staged tree exits 1 with `E-CITE-NAME-RETIRED` at `The DR holds it.` and no other error, and exits 0 once that line
  writes `DR` in a code span;
- a commit changing the `description` of `dec` alone exits 0 under `tessr check --tree staged` with no Ledger act,
  its configuration line reading `configuration: staged (edits dec)`;
- a commit changing a name of `dec` together with `citations.exclude` is refused `E-CHECK-DECLARE`, exit 1.

**A Registry declared beside a Global registry that has a Ledger.** On the names fixture, with a commit staged that
adds to its configuration a directory registry `log` (prefix `LOG`, title "Journal", `names = ["Journal", "JR"]`) and nothing
else, and `docs/a.md` writing `The Journal holds it.`:
- `tessr check --tree staged` exits 1 with `E-NAME-UNREGISTERED` for "Journal" and for "JR", each located at the
  line of `.tessera/registries.toml` that holds it, each `next:` naming
  `tessr adopt .tessera/registries.toml#<name> --plan` for its own name, and no other error; its configuration line
  reads `configuration: staged (declares log)`; `tessr check --tree worktree` reports neither;
- with rows "Gazette" and "Journal" added by hand to `docs/names.md`, before any Ledger act, each name act reads that
  working tree under the configuration `tessr check --tree worktree` stamps, `configuration: worktree (declares
  log)`: `tessr mint global "Almanac" --plan`, `tessr retire --name "Decisions" --by "Records" --plan` and `tessr
  adopt docs/names.md#Gazette --plan` each exit 0 and print that line; `tessr mint global "Journal" --plan`, `tessr
  retire --name "Decisions" --by "Journal" --plan`, and `tessr adopt docs/names.md#Journal` with `--plan` and
  without, are each refused `E-NAME-DUPLICATE`, exit 1, its message naming "Journal" as a name of registry `log`;
  none of these writes a Ledger commit or a file; and `tessr check --tree worktree` exits 1 with `E-NAME-DUPLICATE`
  at the row "Journal";
- with `log` named "Ledger book" in place of "Journal", staged, and `docs/a.md` writing `The Ledger book holds it.`
  and `The Ledger holds it.` in two paragraphs, `tessr retire GLOBAL-<l> --force`, `<l>` the number of "Ledger", prints
  the citations of "Ledger" as that working tree reads them, the second line alone, as `tessr brief Ledger --tree
  worktree` lists them, and its Ledger commit's message holds `retire "Ledger": 1 citation in 1 file at
  <coordinate>`;
- `tessr adopt .tessera/registries.toml#JR --plan` lists "Journal" and "JR" with the citations each would make, `The
  Journal holds it.` among those of "Journal", prints the line `configuration: default branch at <commit>, log as the
  working tree declares it; your working tree's .tessera/registries.toml differs, and takes effect once it lands on
  main`, and writes nothing;
- `tessr adopt .tessera/registries.toml#JR` writes one Ledger commit on the global ledger, authored by the signer,
  whose op lines are `adopt <n>`, `bind <n> Journal` and `bind <n> JR`, `<n>` the counter before it plus 1, and
  whose message holds `bind "Journal" to GLOBAL-<n>: 1 citation in 1 file at <coordinate>`; run again, it is
  refused `E-ADOPT-KNOWN`, exit 1, and writes no Ledger commit;
- then `tessr check --tree staged` and `tessr check --tree staged --changed` each exit 0; `tessr check --tree main`
  exits 0, and `tessr resolve GLOBAL-<n> --tree main` answers `pending`;
- after the commit lands on `main`, `tessr check --tree HEAD` exits 0, `The Journal holds it.` is a Citation of
  `GLOBAL-<n>`, and `tessr setup converge` creates the Ledger of `log` and binds no name;
- with `LOG-1` then minted and landed, a commit removing the `[registries.log]` table, its `storage` table included,
  from `.tessera/registries.toml`, with no Ledger act: `tessr check --tree staged` exits 1 with `E-CONVERGE-REMOVED`
  at `.tessera/registries.toml` naming `LOG-1`, `E-ENTRY-UNBOUND` for `GLOBAL-<n>`, and `E-NAME-UNBOUND` naming
  "Journal" and "JR", these three each at `.tessera/registries.toml` and each `next:` naming `tessr retire
  GLOBAL-<n>`, and no other error; its configuration line reads `configuration: staged (removes log)`; with `tessr
  retire LOG-1 --force` and `tessr retire GLOBAL-<n> --force` run first, `tessr check --tree main` exits 0, and the
  staged tree exits 1 with `E-CITE-NAME-RETIRED` at `The Journal holds it.` and no other error, and exits 0 once that
  line is removed; after the commit lands, `tessr setup converge` exits 0 and `tessr status` lists `log` as withdrawn;
- the same staged commit, before any act, with the first name of `dec` also changed to "Records": the parts compose
  into one declaration, its configuration line reading `configuration: staged (declares log; edits dec)`; `tessr adopt
  .tessera/registries.toml#Journal --plan` prints the line `configuration: default branch at <commit>, log, dec as the
  working tree declares it; your working tree's .tessera/registries.toml differs, and takes effect once it lands on
  main`; `tessr adopt .tessera/registries.toml#Journal` binds "Journal" and "JR" alone; `tessr check --tree staged`
  then exits 1 with `E-NAME-UNREGISTERED` for "Records", `E-NAME-UNBOUND` naming "Decisions" and `E-ENTRY-UNBOUND` for
  `GLOBAL-1`, each `next:` naming `tessr retire --name "Decisions" --by "Records" --plan`, and no other error; `tessr
  adopt .tessera/registries.toml#Records` then writes one Ledger commit whose op line is `bind 1 Records` alone, and
  the counter does not change; the staged tree then exits 1 with `E-NAME-UNBOUND` naming "Decisions" and no other
  error, and, after `tessr retire --name "Decisions" --by "Records"`, exits 0;
- two clones of one remote, one declaring `log` and the other a registry `diary` named "Journal", each running
  `tessr adopt .tessera/registries.toml#Journal` before either fetches: the first exits 0; the second is refused
  `E-NAME-TAKEN`, exit 1, naming the first's Entry and the state `active`, saying that the default branch does not
  declare the name, its `next:` naming another name, or citing the first's Entry once the default branch declares
  it, and allocates no number; the second clone's `tessr check --tree staged` then exits 0, "Journal" read as the first's Entry; once
  the first's commit has landed and the second's branch merges `main`, its `tessr check --tree staged` exits 1 with
  `E-NAME-DUPLICATE` for "Journal".

**The Global registry declared in a project that has registries.** In a repository whose default branch declares the
registries `b` (`names = ["Beta"]`), `a` (`names = ["Alpha", "AL"]`) and `c` (title "Gamma", no `names`) and no
Global registry, with `docs/a.md`
writing `Alpha and Beta run.`, and a commit staged that adds a `[global]` table and its `[global.rows]` table to
`.tessera/registries.toml`, declaring no key, prefix or title, `files = ["docs/names.md"]`, with `docs/names.md`
holding a declaring table's header alone, and nothing else to its configuration:
- `tessr check --tree staged` exits 0, and its `--json` gives under `projected` the Global registry's counter 2 and
  its adopted ids `GLOBAL-1` and `GLOBAL-2`; `tessr brief Alpha --json` lists the line of `docs/a.md` under *cited
  by*, by name;
- `tessr adopt .tessera/registries.toml --plan` lists `GLOBAL-1` binding "Alpha" and "AL" and `GLOBAL-2` binding
  "Beta", each marked `(at ledger creation)` with the citations its names make, and writes nothing; without `--plan`
  it is refused `E-MINT-REGISTRY`, exit 1, and writes nothing;
- with `docs/names.md` also holding a declaring row "Ledger", `tessr check --tree staged` exits 1 with
  `E-NAME-UNREGISTERED` at that row and no other error;
- with the name of `b` changed to "Beta (old)", which the name grammar refuses, `tessr check --tree staged` exits 2
  with one `E-CHECK-LEDGER`, whose `found` names `E-NAME-SHAPE` at that title;
- after the commit lands on `main`, `tessr check --tree HEAD` exits 0, and its `--json` names under `projected` the
  commit convergence will write; `tessr setup converge` then writes exactly that commit, the global ledger's first: its
  author `Tessera <tessera@invalid>`, its op lines `adopt 1 2`, `bind 1 Alpha`, `bind 1 AL` and `bind 2 Beta`, its
  message holding `bind "Alpha" to GLOBAL-1: 1 citation in 1 file at <commit>`, `<commit>` the landed commit;
  `tessr check --tree HEAD` still exits 0;
- the Global registry's key is `global`, its prefix `GLOBAL` and its title `Names`, and "Names" is no name.
- `c` gets no number from the creation, and "Gamma" written in `docs/a.md` is no Citation.

`tessr init --defaults` writes no `[global]` table.

## AC-261 — brief, the language server, the MCP door and the Prompt hint serve name citations

On the names fixture of AC-252, with `the Ledger` in `docs/a.md`:
- `tessr brief Ledger`, `tessr brief ledger` and `tessr brief GLOBAL-<n>` print one body (the resolution line apart),
  its cited by listing `docs/a.md` marked `by name "Ledger"`; a row keyed `ledger` of a File registry keyed by text
  collides with no name, and `tessr brief ledger` still answers the Entry of "Ledger";
- the language server answers hover, its card headed `Ledger`, definition (the declaring row's line) and references on
  `Ledger` in `docs/a.md`, and refuses a rename on it with `E-LSP-RENAME`, its `next:` naming `tessr retire --name`
  then `tessr fix name`; on the branch `rename` of AC-256, with the row edited to declare "Allocation ledger" and
  before the readdress, its semantic token on `Ledger` carries the `deprecated` modifier, no name token carries
  `refused`, and no diagnostic stands at it;
- references on `Ledger` list every name Citation of its Entry, by path, line and column, each at its token's range,
  and a name split across a line ending ranges from its first code point to its last;
- the MCP door's `citers` of `GLOBAL-<n>` lists the same name Citer as `brief`;
- `tessr system hint "what is the allocation record, the ledger?"` gives an item of the name class for "Ledger"'s
  Entry, `"ledger"` in its notice and `GLOBAL-<n>` as its `address` in `--json`, and `tessr system hint "acceptance
  criteria and AC"` names the Entry of "Acceptance criteria" once.

## AC-262 — The name scan's cost is measured against a budget fixed before it lands

A measurement document is committed before the name scan lands. It records its results on an idle desk, and states
the desk's CPUs, each run's one-minute load and the coordinate. It records two things.

**The hook.** The pre-commit hook runs `tessr check --tree staged --changed` on this repository, with no declaration
changed. Before each run, one in-scope markdown file is changed and staged. The runs come in blocks of 20, ordered
without the name scan, with it, with it, then without it. The added cost is the median of the 40 runs with the scan
less the median of the 40 runs without it. The series runs twice, once on each of two files of the measured commit:

- the in-scope markdown file nearest the median size of its in-scope markdown files;
- its largest in-scope markdown file.

For each file, the added cost is at most 20 ms plus 0.1 ms per 1 000 bytes of that file. A 7 215-byte file gets
20.7 ms, and a 269 220-byte file gets 46.9 ms.

**The rescan.** After a declaration change, every in-scope markdown file is scanned again. The document records the
bytes of markdown and the seconds, on this repository and on the largest public repository the adoption work pins
by URL and commit.

The name scan lands only when both hook series are within their budgets and the rescan runs at 2 MB of markdown per
second or faster on both repositories.

## AC-263 — A commit off the first-parent chain is placed by one history walk per tip, and read in one batch

A citing line introduced by a commit off the judged tip's first-parent chain is judged from the chain commit where
that commit enters. On a fixture Registry of 4 notes and on the same fixture grown to 16, each note
citing the next one's body by a section Address from a line its own branch adds, the branch merged into `main` with
`--no-ff`, and note 1 also citing a section that does not exist, `check --tree HEAD` with the Derived index cold and
then warm, counted by wrapping the engine's git runner:
- spawns no `git merge-base` and one `git rev-list --parents`, whatever the number of citations;
- spawns the same number of `git cat-file` processes at 4 notes as at 16: the Entry's object at its path in every
  such commit is read by one `git cat-file --batch` per Judged tree;
- answers exit 1 with one error, `E-CITE-SECTION`, on the Citation of the missing section.

## AC-265 — tessr status prints its head, a padded registries table with titles, and short notices

On a fixture cloned from a remote `origin`, every Ledger fetched, whose default branch's commit C declares a directory
Registry `adr` (prefix `ADR`, title "Architecture decision records", storage `docs/adr`, counter 2), a File registry
`tasks` (prefix `TASK`, title "Tasks", storage `docs/tasks.md`, counter 12) and a Global registry `lexicon` (prefix
`TERM`, no `title` key, declaring file `docs/lexicon.md`, counter 3), `tessr status --color=never` exits 0 and prints
exactly these nine lines, `<C12>` standing for C's first 12 hex digits, each line ending in LF, none holding a tab
or a trailing space, the third the drafting line AC-482 states:

```
mode: remote (origin)
configuration: default branch at <C12>
drafting: off
registries:
  KEY      PREFIX  COUNTER  PATH             TITLE
  adr      ADR           2  docs/adr         Architecture decision records
  tasks    TASK         12  docs/tasks.md    Tasks
global registry:
  lexicon  TERM          3  docs/lexicon.md  Names
```

The second line is byte-identical to the `configuration:` line `tessr check --tree staged` prints in the same
clone. `--json` gives each row of `registries` a `title`: `"Architecture decision records"`, `"Tasks"` and, for
the row marked `"global": true`, `"Names"`. Then, each change made alone on that fixture:
- one Provisional id of `tasks` pending: a `PENDING` column stands between `COUNTER` and `PATH`, right-aligned,
  reading 0 for `adr`, 1 for `tasks` and 0 for `lexicon`, and every other column is as above;
- `adr`'s Ledger ref deleted from the clone's view: `adr`'s `COUNTER` reads `-`;
- `[global]` removed from the configuration: the `global registry:` line and its row are absent, and `KEY` and
  `PATH` narrow to their widest remaining cells (`tasks`, `docs/tasks.md`);
- `tessr setup validate --worktree` exits 1 with one `E-CONFIG-SCHEMA` at the key for each of these, made alone:
  `registries.tasks.title` set to `"Tasks "`, to `" Tasks"`, to a string holding a tab, or to one holding U+001B;
  `global.title` set to `"Names "`; one of `registries.tasks.names` ending in U+00A0; and it exits 0 with
  `registries.tasks.title = "Tâches à faire"`;
- `allocator.remote = ""` (Local mode): the first line reads `mode: local`;
- in Local mode, `adr` reset once with its floor raised, so that the reset is not empty (`tessr ledger reset adr --floor
  10 --plan`, then `tessr ledger reset adr --floor 10 --confirm adr --digest <the digest the plan printed>`): an `EPOCH`
  column, right-aligned, then a `RESETS` column, left-aligned, stand between `COUNTER` and `PATH`, and no `PENDING`
  column; they read `1` and `1` for `adr`, `0` and `-` for `tasks` and for `lexicon`, and `adr`'s `COUNTER` reads 10;
  reset a second time the same way with `--floor 20`, `adr` reads `20`, `2` and `1, 2`; through both resets the
  `COUNTER` of `tasks` and of `lexicon` reads `-`, as in Local mode before the reset, since the clone switched to
  Local mode holds no local Ledger for them, and every other cell is as in Local mode before the reset;
- `tasks` declaring `[registries.tasks.shape]` with `enforce = "new"` and a required field two of its entries,
  landed before the declaration, lack: the output ends with exactly two more lines, `notice[shape]: tasks: 2
  grandfathered entries would be refused` and `  next: list them: tessr status --json; fix each, then set enforce
  = "all" in [registries.tasks.shape]`; with one such Entry the head reads `1 grandfathered entry would be refused`;
- with an age, a links, a shape and a view notice in one run, the notices are the last lines of the output, and no
  notice's head holds C's hex digits or a Registry's storage path, while in `--json` every notice carries
  `commit`, C, and the links, shape and view notices, each of which names a Registry, carry its storage as `path`;
  the age notice names an Entry and carries `address` and `title`, and no `path`.

Two clones at one C with one set of Ledger heads print byte-identical `status` text.

A line of the Moves file that waits for `tessr sync` is said. With a `retire` line drafted,
committed and pushed on the Default branch, and `tessr sync` not run since:

- `tessr status` prints `notice[moves]: .tessera/moves holds 1 line tessr sync has not recorded`, and under it its
  `next:`, `tessr sync --plan`;
- `tessr check`, `tessr check --tree staged` and the commit hook on a commit that passes print the same two lines,
  `tessr: ` before the first, and each exit is the one it has without them; `--json` holds `"moves": {"count": 1}`;
- two such lines read `2 lines`;
- after `tessr sync`, no command prints the notice and `--json` holds no `moves` key;
- the same line committed on a branch that has not landed, where `tessr sync --plan` prints `nothing to sync`, makes no
  such notice;
- the count equals the lines `tessr sync --plan` lists as recorded, granted or adopted, and printing it reads no
  network: with the remote unreachable every line above is unchanged.

## AC-268 — A missing or unknown argument is refused naming what the command takes, judged from the parser's declarations

In a repository with one Registry `adr` declared, each of these command lines prints nothing on standard output,
exits 1, starts no engine, and prints on standard error exactly two lines, `tessr: error[E-CLI-USAGE]: <location>:
<text>` and `  next: <location> --help`, the location and text being:
- `tessr frob`: `tessr`, `frob is no command of tessr; expected a command, found frob.`;
- `tessr system engine start`: `tessr system engine`, `start is no action of tessr system engine; expected status or
  stop, found start.`;
- `tessr setup frob`: `tessr setup`, `frob is no action of tessr setup; expected declare, detect, validate,
  converge, hooks or agents, found frob.`;
- `tessr fix renumber`: `tessr fix renumber`, `an operand is missing; expected <from>=<to>, found none.`;
- `tessr mint adr`: `tessr mint`, `an operand is missing; expected <title>, found none.`;
- `tessr mint`: `tessr mint`, `an operand is missing; expected <registry> <title>, found none.`;
- `tessr status adr extra`: `tessr status`, `extra is no operand of tessr status; expected <registry>, found
  extra.`;
- `tessr resolve ADR-1 extra`: `tessr resolve`, `extra is no operand of tessr resolve; expected <address>, found
  extra.`;
- `tessr system engine stop extra`: `tessr system engine stop`, `extra is no operand of tessr system engine stop;
  expected no operand, found extra.`;
- `tessr system lsp --color never`: `tessr system lsp`, `--color is no option of tessr system lsp; expected no
  option, found --color.`;
- `tessr system lsp --json`: `tessr system lsp`, `--json is no option of tessr system lsp; expected no option, found
  --json.`, as text on standard error, standard output left empty: it is the protocol's stream, and `--json` is no
  option there;
- `tessr system mcp --client claude-code --color never`: `tessr system mcp`, `--color applies to an action of tessr
  system mcp; expected close, open or status, found none.`;
- `tessr system mcp --color never --json`: `tessr system mcp`, `--color applies to an action of tessr system mcp;
  expected close, open or status, found none.`, as one JSON object on standard output: the first written of the two
  is named.

These are fixed texts: every Python a test job runs prints them as written here. With the word `--json` anywhere
before a `--` (`tessr system engine start --json`, `tessr frob --json`), each refusal above but `tessr system lsp`'s
is one JSON object on standard output whose `error` carries the same code, location, expected and found, and
standard error is empty; `tessr system pre-commit --json` and `tessr system mcp --client claude-code --json` are
refused `E-CLI-USAGE` the same way, as JSON. `tessr system lsp`'s refusal is text on standard error whatever follows
its name, `tessr system lsp --color never --json` included, and standard output is empty. Judged from left to
right, the first defect wins: `tessr --json` is refused at `tessr` with `--json is no option of tessr; expected an
option of tessr, or a command, found --json.`, as JSON, and `tessr -x` the same way for `-x`, as text; `tessr frob
--json` is refused `frob is no command of tessr`, as JSON. `tessr mint adr -- --json` is not refused for `--json`, and
any refusal it meets is text. `tessr system mcp --client claude-code` with no action is not refused, nor are `tessr
system mcp status --json` and `tessr system mcp status --color=never`.

## AC-269 — tessr system engine status reports this clone's engine without starting one

In a clone of a repository with one Registry declared, on Linux, macOS and Windows; every `--json` output is one
line of compact JSON, keys sorted, no space between tokens, given below as bytes where they are fixed and by its
fields where they vary:
- after `tessr system engine stop`, `tessr system engine status` exits 0 and prints exactly `no engine running for <working tree>`
  and `  the next command that needs one starts it; nothing needs starting by hand`, the working tree absolute and
  written with `/`; afterwards no engine runs and no `engine.json` exists; with `--json` it prints
  `{"engine":"not running","worktree":"<working tree>"}`;
- after `tessr status`, `tessr system engine status` exits 0 and prints `engine running for <working tree>`, then the lines
  `pid`, `version`, `started`, `stops` and `log`, labels padded to 10 characters after two spaces: `pid` the number
  the engine log's lines from that engine carry; `version` the product's version, the `version` of the package's
  metadata, which `ENGINE_VERSION` equals, `, API `, its `API_VERSION`,
  `, build ` and the first 12 characters of the `build` `engine.json` names; `started` a UTC time
  `YYYY-MM-DDTHH:MM:SS.mmmZ` no later than the first line that engine logged, then `, up ` and a duration;
  `stops` `after 10 min with no request; the next command starts it again`; `log` the absolute path of the engine log,
  written with `/`; the duration after `up` matches the duration format below;
- a duration is written, for an integer number of seconds: 0 as `0 s`, 38 as `38 s`, 90 as `1 min 30 s`, 302 as
  `5 min 2 s`, 600 as `10 min`, 3 600 as `1 h`, 8 040 as `2 h 14 min`, 8 059 as `2 h 14 min`, 86 400 as `1 d` and
  273 600 as `3 d 4 h`; a duration of a fraction of seconds is the duration of the integer below it;
- with `TESSR_ENGINE_IDLE_SECONDS=90` set for the command that starts the engine, `stops` reads `after 1 min 30 s with
  no request; the next command starts it again`;
- `--json` prints the engine's answer, holding `"engine": "running"`, the `worktree`, `log`, `pid`, `pid_space`,
  `api`, `build` (64 hexadecimal characters, equal to `engine.json`'s), `started`, `up_seconds` and `idle_seconds`
  fields;
- in a linked working tree of the same repository, with both engines running, `tessr system engine status` names the
  linked working tree and a log under its own `$GIT_DIR`, and a pid other than the main working tree's engine;
- on Linux, run in a new pid namespace that shares the network (`unshare --user --pid --fork --mount-proc`), it
  prints `pid       not shown: the engine runs in another pid space`, and no other line names a number of a pid;
- with an engine of another build running (one started from a copy of the package with one byte changed), it prints
  `engine running for <working tree>, of another build`, `  its build    <12 characters>`, `  this tessr   <12
  characters>` and `  the next command that needs the engine stops it and starts one of this build`, exit 0, prints
  no pid, and that engine still holds its lock afterwards; with `--json`, the fields `engine` (`another build`),
  `worktree`, `build` and `client_build`, both builds 64 hexadecimal characters;
- while a mint is held in its push, by a remote whose pre-receive hook waits until the test releases it, `tessr system engine
  status` answers `engine running`, exit 0, before the test releases the push; the mint then completes;
- a request to `GET /v1/engine` carrying `X-Tessera-Door: mcp` is refused as a row the MCP door may not call.

## AC-270 — tessr system engine stop waits for an engine still starting, and names the working tree when none runs

In a clone of a repository with one Registry declared, on Linux, macOS and Windows:
- with no engine running, `tessr system engine stop` prints `no engine running`, exit 0, and `tessr system engine stop --json`
  prints the bytes `{"engine":"not running","worktree":"<working tree>"}` and a line end, the working tree absolute
  and written with `/`, equal to the `worktree` `tessr system engine status --json` prints;
- with the engine lock held by a test process that writes `engine.json` 2 s later, naming an engine it then serves,
  `tessr system engine stop` started meanwhile prints no `no engine running`: it sends that engine its `shutdown` once the
  file is there, and prints `engine stopped`, exit 0, once the lock is released;
- with the engine lock held by a test process that never writes `engine.json`, `tessr system engine stop` fails
  `E-ENGINE-UNREACHABLE`, exit 2, its `found` `no answer within 15 seconds after 0 engine starts`, and starts no
  engine;
- run while an engine is stopping (asked by another `tessr system engine stop`), it prints `no engine running` or `engine
  stopped`, exit 0, only once the lock is released.

## AC-271 — A door served from a terminal says what it is, Ctrl-C stops it quietly, and every session leaves a log a person can read

In a clone of a repository with one Registry declared, on Linux, macOS and Windows, where `<git dir>` is the absolute
path `git rev-parse --absolute-git-dir` prints, written with `/`; "the door" is `tessr system lsp`, then
`tessr system mcp --client claude-code`, each case run for both, with `<door>` its word `lsp` or `mcp`:
- with standard input a pseudo-terminal, the door writes exactly three lines to standard error before it reads
  anything, the first two the fixed text the User guide gives for it and the third `log: <git dir>/tessera/<door>.log`;
  it writes nothing to standard output, and it is still running 2 s later;
- with standard input a pipe that stays open, the door writes nothing to standard error and nothing to standard
  output in its first 2 s;
- a session driven through a pipe, as a test client sends it (for `lsp`, `initialize` with `clientInfo` named
  `probe` and one workspace folder, the clone, then `shutdown` and `exit`; for `mcp`, `initialize` with `clientInfo`
  named `probe`, then the end of input), exits 0, its standard error empty, and its log then ends with: one `start`
  line naming `stdin a pipe`; one `client` line holding `"probe"` (for `mcp`, also `claude-code` and `admitted`);
  for `lsp`, one `folder` line naming the clone as served; and one `exit 0` line; the bytes the door wrote on
  standard output are the same as with the log's directory made unwritable;
- each log line starts with a UTC time `YYYY-MM-DDTHH:MM:SS.mmmZ`, a space, `tessr <door> `, the door's pid and `: `;
- a `clientInfo` name holding a line feed is written on one line, as a JSON string;
- a request answered in under 1 000 ms with no refusal adds no line; a tool call of an address the Registry never
  granted, or an LSP rename of an Entry id, adds one `request` line naming the refusal's code, and nothing on
  standard error;
- with no engine able to start (the engine's start made to fail), the session's first request that needs one adds
  `error` lines to the log, and standard error carries those same bytes and nothing else;
- an interrupt sent to the door (`SIGINT` on POSIX, Ctrl-C in a Windows console) ends it within 2 s with exit status
  130, writes no `Traceback` and nothing else to standard error, and adds one line holding `exit 130` to the log;
- with `<git dir>/tessera/<door>.log` holding 1 048 500 bytes, a session whose lines take it past 1 048 576 bytes
  leaves `<door>.log.1` holding the earlier lines and `<door>.log` starting with a whole line, no line split or
  lost between the two; a second rename replaces `<door>.log.1`;
- two doors of the same kind serving one clone at once, each driven through a session of 200 requests answered with a
  refusal, leave a log of whole lines only, each starting with a time and one of the two pids;
- with `<git dir>/tessera/<door>.log` a directory, the door on a pseudo-terminal writes `log: none, ` then the
  path and a reason as its third line; with standard input a pipe, it writes exactly one line to standard error,
  naming that path, and serves a session with exit 0;
- started in a directory that is in no git working tree, with standard input a pseudo-terminal, `tessr system lsp` writes
  `log: none, <directory> is in no git working tree` as its third line and creates no log file anywhere;
- `tessr system mcp` with no `--client` is refused `E-MCP-LAUNCH`, exit 1, and its log ends with an `error` line naming
  `E-MCP-LAUNCH` and an `exit 1` line;
- `tessr system lsp` sent a header block with no `Content-Length` writes one line holding `error the input lost its
  framing` to its log and to standard error, no `Traceback`, and exits 1, its log ending with a line holding `exit
  1, the input lost its framing`;
- `tessr system lsp` sent a correctly framed body that is no JSON, then a valid request, answers the first with error
  `-32700` and `id` null and the second as usual, and logs one line holding `error a message the server cannot
  read`; `tessr system mcp` sent a line that is no JSON does the same, its line holding `error a message the door cannot
  read`;
- a `tessr system lsp` request at the first character of a document's first line is logged with `:1:1` after the path,
  when it is refused;
- a log made unwritable in the middle of a session writes exactly one line to standard error, ending `, from now
  on`, and the door serves the rest of the session; making the log writable again adds no line to it.

No colour escape byte appears in any log line or on standard error in any of these cases.

## AC-272 — In remote mode the default branch is the remote's HEAD: init takes it from there, every verb reads it, and convergence asks the remote before it writes a Ledger ref

The fixture is a bare remote `origin` whose HEAD names `main`, holding the branches `main` and `feature`, and two
repositories of it: clone A, made by `git clone`, which records `refs/remotes/origin/HEAD`; and repository B, made by
`git init`, `git remote add origin`, `git fetch origin` and `git remote set-head origin --delete`, which records none.
Each clause starts from that fixture.

- **init.** In B, `tessr init --defaults --preset decisions` run on `main`, on `feature` and on a detached `HEAD` exits 1 with
  `E-CONFIG-SOURCE` located at `refs/remotes/origin/HEAD`, its `next:` holding `git remote set-head origin --auto`,
  and writes no file. After `git remote set-head origin --auto`, each of the three runs writes no `default_branch`
  key, and the second line of its text output is `default branch: main`.
- In A, `tessr init --defaults --preset decisions` run on `feature` writes no `default_branch` key; the second line of its
  text output is `default branch: main`; its `next` is `git add .tessera && git commit -m "Declare Tessera
  registries"; then land that commit on main (merge or pull request), and run it again: git fetch origin && tessr init`, and
  holds no `git push`. Run on a detached `HEAD`, its `next` is the same. Run on `main`, its `next` is `git add
  .tessera && git commit -m "Declare Tessera registries" && git push origin main && tessr init`.
- In a repository with no remote that holds no branch `main`, `master`, or the one git's `init.defaultBranch` names,
  `tessr init --defaults --preset decisions` run on `feature` writes `default_branch = "feature"`, and the second
  line of its text output is `default branch: feature`. With `main` held, the same run on `feature` writes
  `default_branch = "main"`, the second line reads `default branch: main`, and its `next:` is `git add .tessera &&
  git commit -m "Declare Tessera registries"; then land that commit on main (merge or cherry-pick), and run it again: tessr
  init`; with `init.defaultBranch` set to `trunk` and both `trunk` and `main` held, it writes `trunk`; in a
  repository with no commit, it writes the branch `HEAD` names.
- **Every verb reads the record.** In A, with a configuration naming no default branch and one Registry committed on
  `main`, pushed and converged, `tessr check --tree staged`, `tessr check --tree worktree`, `tessr status`, `tessr
  resolve <id>`, `tessr brief <id>`, `tessr mint <key> "<title>"`, `tessr adopt <path>`, `tessr setup converge
  --plan` and `tessr setup converge` (the nine runs) read the Desired state at `origin/main`. After `git remote
  set-head origin feature`, `origin/feature` holding no `.tessera/`, each exits 1 with `E-CONFIG-SOURCE` naming the
  configuration file absent at `refs/remotes/origin/feature`, and `git ls-remote origin 'refs/tessera/*'` and `git
  for-each-ref refs/tessera` print the same bytes before and after the nine runs.
- **No HEAD recorded.** In A after `git remote set-head origin --delete`, the nine runs each exit 1 with
  `E-CONFIG-SOURCE` located at `refs/remotes/origin/HEAD`, its `next:` holding `git remote set-head origin --auto`;
  after that command, they run as they did before.
- **A stale record.** In A, after the bare remote's branch `main` is renamed `trunk` (`git branch -m main trunk` in
  it, which moves its HEAD too) and A runs `git fetch --prune origin`, so that `refs/remotes/origin/HEAD` names
  `refs/remotes/origin/main`, which A no longer holds: the nine runs each exit 1 with `E-CONFIG-SOURCE` located at
  `refs/remotes/origin/HEAD`, its message `the clone's record of the remote's HEAD names main, which this clone does
  not hold; set-head records it once the remote's HEAD names a branch the remote holds`, and its `next:` exactly `git
  fetch origin && git remote set-head origin --auto`. The same
  holds for `tessr init --defaults --preset decisions` run in A with no `.tessera/`, which writes no file. No `next:` of these
  runs names `git push`. After `git remote set-head origin --auto`, the nine runs read the Desired state at
  `origin/trunk`, with no change to any configuration.
- **An engine reads the record afresh.** With an engine running in A, `git remote set-head origin feature` makes
  the next `tessr status` exit 1 with `E-CONFIG-SOURCE`, and `git remote set-head origin main` makes the one after it
  exit 0.
- **Convergence asks the remote.** In A, with `origin/main` declaring a Registry that has no Ledger on the remote,
  after the bare remote's HEAD is set to `feature` (`git symbolic-ref HEAD refs/heads/feature` in it) while A still
  records `main`: `tessr setup converge --plan` and `tessr setup converge` each exit 1 with `E-CONFIG-SOURCE` located at
  `refs/remotes/origin/HEAD`, its found naming `feature` and its expected naming `main`, its `next:` holding `git
  remote set-head origin --auto`, and no Ledger ref is written. With the bare remote's HEAD set to
  `refs/heads/none`, a branch it does not hold, both refuse the same way, at the same location, the found saying
  the remote names no branch it holds, and no Ledger ref is written.
- With every declared Registry's Ledger present and stamped, `tessr mint <key> "<title>"` in A exits 0 and grants
  one number while the bare remote's HEAD names `feature`: a convergence that writes no Ledger ref does not ask the
  remote.
- **Local mode.** In a repository with no remote whose configuration declares `default_branch = "trunk"`,
  committed and converged on `trunk`, `tessr status` and `tessr check --tree worktree` exit 0 with a branch
  `feature` of `trunk` checked out.
- **The language server.** In A with `default_branch = "feature"` added under `[project]` in the working tree's
  configuration, hover, definition and references answer with the default branch's configuration, and the server
  publishes the `E-CONFIG-SCHEMA` diagnostic on `.tessera/registries.toml`. After `git remote set-head origin
  --delete`, the reads answer `null`, the `E-CONFIG-SOURCE` error, located in no file the tree holds, is shown with
  `window/showMessage`, and no read answers an error response.
- **A bare remote whose HEAD names no branch it holds**, as `git init --bare` leaves `master` while `main` was
  pushed: a clone recording no HEAD gets `E-CONFIG-SOURCE` whose message holds, for when set-head cannot
  determine the remote HEAD, `in the bare repository with git symbolic-ref HEAD refs/heads/main`, and whose `next:` is
  exactly `git remote set-head origin --auto`; that command in the bare remote, then `git remote set-head origin --auto`, lets the command run.
- **A remote that holds no branch yet**, cloned empty, with the configuration committed on `main` in the clone and
  nothing pushed: the
  clone records no HEAD and holds no ref of `origin`, so the remote is empty as last fetched, its default branch
  `main` with no commit yet (AC-421), and `tessr status` refuses `E-CONFIG-SOURCE` at `refs/remotes/origin/main`, the
  remote holding no commit, whose `next:` is `git push origin main && git remote set-head origin --auto && tessr
  init`, never `git fetch origin && git remote set-head origin --auto`; run as printed, it lets the command run.

## AC-273 — A Ledger that moved backwards stops every side effect of a clone that saw it, and a reset still runs

In a clone C of a repository whose remote holds the ledgers of two declared registries, `adr` and `tasks`, where C has
minted once in each, so that C has seen both heads:
- with `refs/tessera/alloc/tasks` deleted on the remote, `tessr mint adr "<title>"` in C exits 1 with
  `E-ALLOC-REGRESSION`, located at `refs/tessera/alloc/tasks`, its message starting `while converging registry tasks
  (not among your arguments): `; the remote's `refs/tessera/alloc/adr` is unchanged and no file is written;
- the same holds with `refs/tessera/alloc/tasks` force-pushed on the remote to the parent of the head C saw;
- in either state, `tessr setup converge` in C exits 1 with `E-ALLOC-REGRESSION` located at `refs/tessera/alloc/tasks`, its
  message unprefixed;
- after the `git push` its `next` names, `tessr mint adr "<title>"` in C exits 0 and grants the number after the
  last one `adr` granted;
- with `refs/tessera/alloc/tasks` deleted on the remote, `tessr ledger reset tasks --plan` in C exits 0, and so does it with
  `refs/tessera/alloc/adr` also force-pushed to the parent of the head C saw; the plan of `tasks`, empty, prints as
  its next command the restore push its apply's refusal names, byte for byte, never `tessr check --tree default`
  alone;
- with `refs/tessera/alloc/tasks` deleted on the remote, the apply confirmed with `--confirm tasks` and the plan's
  digest exits 1 with `E-RESET-CONFIRM`, its `found` `nothing to reset`, and its `next` byte for byte the `next` of
  the `E-ALLOC-REGRESSION` that `tessr mint tasks "<title>"` gives in C; in a clone whose high-water mark for `tasks`
  is the remote's head, the same apply's `next` is `nothing to do`;
- with `refs/tessera/alloc/tasks` force-pushed on the remote to the parent of the head C saw, then a clone D made
  after that push minting once in `tasks`, `tessr ledger reset tasks --plan` in C names two parents, the remote's head and
  the head C saw; the apply confirmed with `--confirm tasks` and the plan's digest exits 0, and `tessr mint adr
  "<title>"` in C then exits 0;
- with `refs/tessera/alloc/tasks` force-pushed on the remote to the parent of the head C saw, a `tessr mint tasks
  "<title>"` refused in C, then `git reflog expire --expire=now --all` and `git gc --prune=now` run in C, so that C's
  high-water mark for `tasks` names a commit absent from C: `tessr mint tasks "<title>"` in C exits 1 with
  `E-ALLOC-REGRESSION` located at `refs/tessera/alloc/tasks`, never `E-GIT`, its `next` naming `tessr ledger reset tasks
  --plan`; the reset applied with `--unknown released`, confirmed with `--confirm tasks` and its plan's digest, exits
  0, and `tessr mint tasks "<title>"` and `tessr mint adr "<title>"` in C then exit 0;
- with a third Registry `wip` declared, its remote ref `refs/tessera/alloc/wip` holding a commit that is not a Ledger
  commit, and C holding no high-water mark for `wip`, `tessr mint adr "<title>"` in C exits 0, `tessr mint wip
  "<title>"` exits 1 with `E-ALLOC-REGRESSION` located at `refs/tessera/alloc/wip`, and that ref is unchanged.


**A file that states a released number.** After a reset that released `ADR-3` as granted twice, with
`docs/adr/ADR-3-cache.md` whose first line is `# ADR-3 — Cache`: `check --tree default` refuses the file
`E-ENTRY-UNREGISTERED`, its `next:` `rename it to a name stating no number, then adopt it there: git mv
docs/adr/ADR-3-cache.md <new path> && tessr adopt <new path> --plan`, never `tessr adopt docs/adr/ADR-3-cache.md`; that
adopt run anyway is refused `E-ADOPT-NUMBER-TAKEN` with the same `next:`. Renamed `docs/adr/cache.md`, `tessr adopt
docs/adr/cache.md --plan` lists `would leave docs/adr/cache.md:1 citing ADR-3, released by reset 1: rewrite it to
ADR-<n>`, `<n>` the number it would give, and
writes nothing; after the apply the heading is `E-CITE-RELEASED` until rewritten, and the file is otherwise bound. The
adopt plan also prints `next: tessr fix renumber ADR-3=ADR-<n> --plan`. After that adoption, with `docs/plan.md` citing
`ADR-3` and `ADR-3.decision`, `tessr fix renumber ADR-3=ADR-<n>` rewrites both, to `ADR-<n>` and
`ADR-<n>.decision`, the heading `decision` keeping its title in the same form, appends `released\tADR-3\tADR-<n>` to
`.tessera/moves`, and moves no Ledger ref; with that heading retitled in the adopted file, `ADR-3.decision` is left
as written and listed with the choice `tessr fix renumber ADR-3.decision=<address>`. A branch citing `ADR-3`, once it
merges the change, reads that Citation `E-CITE-STALE` naming `ADR-<n>`, and `tessr sync` rewrites it. `tessr fix renumber
ADR-3=ADR-1`, `ADR-1` bound to another document, exits 1 with `E-RENUMBER-SOURCE` and writes nothing; `tessr
fix renumber ADR-3=ADR-99`, `ADR-99` never allocated, and `ADR-3=ADR-x`, exit 1 with `E-RENUMBER-TARGET`, its `next:` the
adoption, and write nothing.
The `decision` section exists only in the document as the default branch held it when the reset was planned, its
minted skeleton holding none: the released row's blob is that document's, so `ADR-3.decision` is rewritten, never
listed as a choice. `tessr fix renumber ADR-3.decision=ADR-<n>.context` appends a `section` line keyed by
`decision`'s title in that blob. Two `released` lines with `ADR-3` and different targets are refused
`E-MOVES-CONFLICT` at both lines. The reset plan lists `step: git mv docs/adr/ADR-3-cache.md <a name stating no
number>` (`--json` `{"path", "rename"}`) and `step: docs/adr/ADR-3-cache.md:1: rewrite ADR-3 or remove it`
(`{"path", "line", "cites"}`), for every released row's document of either history; for a File registry `tasks`
whose heading row `## JOB-2 — Ship` is released, it lists `step: docs/tasks.md:<line>: change the row's key so it
states no released number, then adopt the row under its new key` (`{"path", "line", "rekey"}`). In Local mode, a
local Ledger ref set back to a commit outside the last-seen head's history makes the next `mint` exit 1 with
`E-ALLOC-REGRESSION`, its `next:` `tessr ledger reset <key> --plan`, never `git update-ref`; the ref deleted gives a `next:`
naming `git update-ref refs/tessera/alloc/<key> <last-seen>`. A reset whose remote ref was rewound to an ancestor of
the last-seen head plans two parents, never an empty plan.
The released row `JOB-5` of `tasks`, keyed by slug as `#ship-it` and adopted again under its key as `JOB-<m>`,
is bound: `tessr fix renumber JOB-5=JOB-<m>` rewrites `JOB-5` to `JOB-<m>`, and lists `JOB-5.notes` with the
choice `rewrite JOB-5.notes by hand to an address of JOB-<m>, or remove it`; `tessr fix renumber JOB-5.notes=-`
exits 1 with `E-RENUMBER-SOURCE`, its `found:` naming a File registry's row. The row `## JOB-2 — Ship`, rekeyed
and adopted, binds nothing: `tessr fix renumber JOB-2=JOB-<m>` exits 1 with `E-RENUMBER-SOURCE`, its `next:` the hand
rewrite. A released row of `adr` whose default branch held no file at the reset, its recorded blob's bytes never
committed, makes `tessr fix renumber ADR-4.decision=-` exit 1 with `E-RENUMBER-SOURCE`, its `found:` `blob <oid>, not
in this clone`, never "holds no node", and the choice for `ADR-4.decision` the hand rewrite.
## AC-274 — A mint never finalises a draft, and a draft never blocks a mint

A fixture of two clones of one bare remote declaring a directory Registry `adr` (prefix `DEC`, no `file_name`, so
its file-name template is the default `{PREFIX}-{n}.md`) and a File registry
`tasks` of heading rows (prefix `CHORE`). In a clone whose working tree holds the draft `DEC-draft-<c6>-1`, minted
with the remote unreachable, the remote reachable again:

- `tessr mint adr "<title>"` and `tessr mint tasks "<title>"`, the second in another Registry, each grant exactly
  their own number: the draft file is byte-identical at its path, and the Ledger of `adr` gains exactly the one
  mint of `adr`.
- The JSON answer of each mint holds no `synced` key, and its text output is the one line `<id>\t<path>`.
- With the draft committed on a branch `drafts` and `main` checked out, `tessr mint adr "<title>"` exits 0 and
  grants its number.

## AC-275 — sync grants each Provisional id its number once, from the working tree, and records it in the Ledger's map

AC-274's fixture, with a third Registry, a File registry `notes` of table rows keyed by text (prefix `NOTE`).

- **Grant and record.** In clone A, with the remote unreachable, `mint --provisional` writes `DEC-draft-<a6>-1`,
  `CHORE-draft-<a6>-2` and `DEC-draft-<a6>-3`. With the remote reachable, `tessr sync` exits 0 and:
  - grants `DEC-draft-<a6>-1` and `DEC-draft-<a6>-3` the next two numbers of `adr` in that order, and
    `CHORE-draft-<a6>-2` the next number of `tasks`;
  - writes one Ledger commit per Registry, whose tree holds a `map` file with one line
    `draft\t<Provisional id>\t<final id>` per draft it granted, sorted by UTF-8 bytes;
  - renames each `adr` draft file to the file-name template's rendering of its final id, its first line
    `# <final id> — <title>` and every other byte unchanged;
  - rewrites the one Provisional id token in the row of `tasks`, and no other byte of that file;
  - handles the registries in the order of their keys by UTF-8 bytes (`adr`, then `notes`, then `tasks`), and
    lists its mappings in that order, each Registry's in its grant order. A mapping is `{"provisional", "adopt",
    "id", "number", "path", "rewritten", "links", "days"}`, `"days"` the `granted` field lines it wrote, each
    `{"name", "day", "path"}` (AC-162): `"provisional"` the Provisional id and `"adopt"` null for a
    draft, `"provisional"` null and `"adopt"` the line's `<path>` or `<path>#<key>` for an `adopt` line; `"path"`
    the path the Entry has after the sync, its file's for a row. Its text line is `granted <Provisional id> ->
    <final id> <path>` for a draft and `granted adopt <path>[#<key>] -> <final id> <path>` for an `adopt` line.
- **Carried.** A later mint's Ledger commit of `adr` holds the same `map` file, byte-identical.
- **Committed.** The sync's `next:` is `git add <path>… && git commit -m "Record what tessr sync wrote"`, then the
  landing of that commit on the Default branch, its paths every path the sync wrote, in path order: each renamed
  draft file by its old and its new path, and each file it rewrote, with each path whose change a rewrite follows
  while its working-tree file differs from the index (a section renamed in place in a document not staged). A sync
  that wrote no file prints no `next:`.
- **Once.** In clone B, on a branch holding `docs/adr/DEC-draft-<a6>-1.md` as committed before A's sync,
  `tessr sync` exits 0, leaves the Ledger head of `adr` unchanged, and renames that file to the final id A's sync
  recorded.
- **Order.** In one working tree holding drafts of two clones and no moves file, sync grants them in the order of
  their clone part by UTF-8 bytes, then of `k` as an integer. Its answer lists the mappings in that order. With a
  moves file `.tessera/moves` holding the lines `draft\tDEC-draft-<b6>-2`, then `adopt\tdocs/adr/foundations.md`
  (an unnumbered candidate of `adr`), sync grants `DEC-draft-<b6>-2` the next number of `adr`, then adopts
  `docs/adr/foundations.md` under the number after it, then grants the other drafts of `adr` in the order above.
  After it, the moves file holds neither line and every other line of it is byte-unchanged. A moves file left
  holding no byte is deleted; one left with any byte, blank and `#` lines included, is kept.
- **A fresh Ledger.** In a fixture whose default branch declares `adr`, after `tessr setup converge` has created its
  Ledger and nothing was granted in it (no row, counter `counter_start − 1`), a branch `drafts` holding drafts of
  `adr` and a moves file commits with the hook installed, printing the draft notice, and `tessr sync` gives the
  first line of the moves file `DEC-<counter_start>`. Before that convergence, with the remote holding no ref under
  `refs/tessera/`, the same commit is refused `E-CHECK-LEDGER`, exit 2, and `tessr sync` creates the Ledger
  itself and gives the first line the same `DEC-<counter_start>`.
- **Absent drafts.** A draft A minted and that its checked-out branch does not hold is no error: sync exits 0 and
  grants nothing for it.
- **A text-keyed row.** `mint --provisional notes "<key>"` with the remote unreachable writes the row and appends the
  line `draft\t<Provisional id>\tdocs/notes.md#<key>` to the moves file, a drafted adoption (AC-455); it returns
  that Provisional id, takes the clone's next `k` as an id-carrying draft does, and its text line is `<Provisional
  id>\tdocs/notes.md\t(provisional)`. `tessr adopt --provisional docs/notes.md#<other key>` appends the line
  `draft\t<Provisional id>\tdocs/notes.md#<other key>` and writes no Ledger. In clone B, holding A's committed branch,
  sync adopts both rows in the order of their lines, records each line's Provisional id in the Ledger's `map`, and
  writes no byte of `docs/notes.md`. A line whose row is absent from the working tree is no error: sync exits 0, adopts
  nothing for it and keeps the line. An `adopt` line whose candidate a Ledger row already binds, adopted meanwhile by
  another clone or by hand, is consumed: sync deletes it, grants nothing for it and lists no mapping for it; a `draft`
  line whose id the `map` does not grant is then `E-DRAFT-CONFLICT` at the file (AC-455). An `adopt` line naming a file
  whose name states a number, `docs/adr/DEC-9.md`, adopts it under that number, as `tessr adopt` does, whatever the
  line's place, and the lines around it keep their consecutive numbers; a stated number the Ledger already holds refuses
  before any grant (`E-ADOPT-NUMBER-TAKEN`). With the counter of `adr` at 0 and the lines `draft\tDEC-draft-<a6>-1`,
  `adopt\tdocs/adr/DEC-9.md`, `draft\tDEC-draft-<a6>-3`, `tessr sync --plan` lists `DEC-1`, `DEC-9` and `DEC-2` in that
  order, then `would leave DEC-3 to DEC-8 ungranted (a stated number skips them)`, and its JSON `"gaps"` holds
  `{"registry": "adr", "prefix": "DEC", "from": 3, "to": 8}`; the sync then leaves the counter of `adr` at 9 and grants
  none of 3 to 8. `$GIT_DIR/tessera/provisional.json` holds only `{"next": <k>}`, the clone's next `k`.
- **Pending.** Before each sync, the `PENDING` cell of `tessr status` for a Registry is the count of what sync would
  grant in it: the Provisional ids its working tree states that the `map` file does not hold, and the `adopt` lines
  whose candidate the working tree holds and no Ledger row binds.
- **Plan.** `tessr sync --plan` exits 0 and writes nothing: every Ledger, reset and floor ref on the remote, the
  working tree and `git ls-files --stage` are byte-unchanged. Its JSON answer holds `"grants"`, one
  `{"draft" | "adopt", "id", "path"}` per grant, in sync's order (registries by key, each in its grant order),
  `"draft"` the Provisional id or `"adopt"` the line's operand, `"id"` the final id the grant would get at the
  Ledger heads the plan read, `"path"` the path the Entry would have after the sync (the template's rendering for
  a draft file, the Registry's file for a row, the candidate's own path for an adopted file); `"rewrites"` and
  `"links"`, each a list of `{"path", "line", "column", "from", "to"}` in location order, the Citation rewrites and
  the link destinations sync would write for the drafts it grants; `"gaps"`, one `{"registry", "prefix", "from", "to"}`
  per run of consecutive numbers above a Registry's counter and below the counter sync would leave that no grant of
  the sync takes, a stated number having skipped them, registries in key order and each one's runs ascending
  (`"from"` equal to `"to"` for one number), `"prefix"` the Registry's prefix in the configuration the plan's grants
  are read with, so the text names each id from the answer alone; `"relinks"`, one `{"id", "path"}` per `relink`
  line sync would write on this branch (AC-28), in id order; `"days"`, one `{"draft", "name", "day", "path", "line"}`
  per `granted` field line it would write (AC-162); `"stale"`, as sync's
  (AC-276); `"heads"`, an object with one key per Registry the plan grants in, its value the 40-hex Ledger head
  the plan read, or `null` when that Registry has no Ledger yet; and no `"digest"`. Its text is
  one line per item, in this order: `would grant <Provisional id | adopt <operand>> -> <final id> <path>`; `would
  leave <first id> to <last id> ungranted (a stated number skips them)` per run of `"gaps"`, or `would leave <id>
  ungranted (a stated number skips it)` for a run of one; `would relink <id> <path>` per item of `"relinks"`; `would
  rewrite <from> -> <to> <path>:<line>:<column>`; `would rewrite link <from> -> <to> <path>:<line>:<column>`;
  `would rewrite stale <from> -> <to> at <path>:<line>:<column>`; `would record move <id> <from> -> <to>` per move
  proven on the default branch, or `relink` line of its commit, whose new locator sync would record, and `would
  record removal <id>` per temporary Entry whose removal it would record, the JSON's `"moves"` and `"removed"`;
  `would delete relink line <id>` per `relink` line it would delete from the working tree once recorded, the JSON's
  `"deleted_lines"`; `nothing to
  sync` when there is no such line; then
  `<key>: computed against ledger <head | (not created yet)>` per key of `"heads"`, in key order. The sync run next,
  nothing having changed, grants exactly the ids the plan listed. With another clone's
  mint in `adr` after the plan, a second `tessr sync --plan` lists the ids the grants get now, and `tessr sync`
  grants exactly those, printing each, and asks for no digest.
- **Refusals: each Registry is granted whole, or not at all.** Sync grants a Registry's drafts and `adopt` lines in
  one Ledger commit, consecutive numbers in grant order, and finds every refusal it can before that commit is
  pushed:
  - **Before any grant, in every Registry**: a draft file, named after its Provisional id, whose first line no
    longer carries it (`E-SYNC-CONFLICT`); a file to rewrite whose git conversion changes more than its line
    endings (`E-REWRITE-FILTER`). Either makes sync exit 1
    with every Ledger head unchanged, in every Registry: with `DEC-draft-<a6>-3`'s first line lost, neither
    `DEC-draft-<a6>-1` nor `CHORE-draft-<a6>-2` is granted.
  - **Before its Registry's commit is pushed**, against the numbers that commit grants: a final path, the
    template's rendering of a granted number, held by another file (`E-SYNC-CONFLICT`), or holding a component
    over 255 bytes (`E-MINT-TITLE`); an unreachable remote, a lost race past the retry budget or a regressed
    Ledger (`E-ALLOC-*`). Sync handles registries in the order of their keys (UTF-8 bytes) and stops at the first
    that refuses: that Registry's Ledger head is unchanged, so none of its drafts is granted, the ones before the
    refusing draft included; the registries before it stay granted, recorded and written; those after it are not
    tried. With another file at the final path of `DEC-draft-<a6>-1`, sync exits 1, the Ledger head of `adr` is
    unchanged, `DEC-draft-<a6>-3` is not granted, and `tasks`, whose key sorts after `adr`, is not tried.
  - **After the push**, a write that fails (the final path taken between the check and the rename, a file system
    error) keeps every number of that commit granted and its `map` lines recorded; sync exits 1 naming the draft,
    and the next sync, once the cause is fixed, renames each draft of that commit to its recorded number and
    grants no other. Sync stops there: the registries after it are not tried.
  - **How each case is proven.** The class `E-ALLOC-*` at a Registry after another was granted is proven with a
    bare remote whose `update` hook refuses `refs/tessera/alloc/tasks` alone (`E-ALLOC-REMOTE`): `adr` and `notes`
    stay granted, `tasks` is not. A lost race shares that branch of sync and is proven by the allocator's own
    contention criteria. A write that fails after the push is proven on a POSIX file system with `docs/adr/` made
    read-only after the plan and before the sync, by a user other than root (skipped otherwise): the final path
    is free, so the check passes and the rename fails. A path that appears between the check and the rename takes
    the same branch, and is not raced in a test.
  - The grant order is never broken: no draft of a Registry is granted while a draft before it in grant order,
    moves-file lines first, is left ungranted by the same sync. A moves-file line is deleted only once its
    Registry's commit is pushed.
  - A row is a draft only while it carries its Provisional id, or while an `adopt` line names its key. A `tasks`
    row whose Provisional id was deleted is no draft: sync exits 0 and grants nothing for it, as for an absent
    draft, and `check --tree staged` refuses the row `E-ENTRY-UNREGISTERED`.
- **Nothing staged.** Sync writes no commit and stages nothing: every branch head is unchanged, and `git ls-files
  --stage` prints the same bytes before and after it, the renamed draft files included.

## AC-276 — sync rewrites every Citation of the drafts it grants, and every stale Citation

**A section moved into a draft.** On a fixture where `SPEC-2.4.1` is cited three times and a staged change moves
that section into a draft `SPEC-draft-<a6>-1` as its section `1`, retitled nothing: `tessr fix renumber
SPEC-2.4.1=SPEC-draft-<a6>-1.1` exits 0, rewrites the three Citations to `SPEC-draft-<a6>-1.1` and appends
`section\tSPEC-2.4.1\t<title>\tSPEC-draft-<a6>-1.1\t<title>\t<body>` to `.tessera/moves`, `<body>` the body hash of
`SPEC-2.4.1` before the move; `check --tree worktree` exits 0,
and on a branch other than the default the commit passes with the draft notice. `tessr sync` then grants the draft
`SPEC-7`, rewrites the three Citations to `SPEC-7.1`, and leaves the `section` line byte-unchanged; a Citation of
`SPEC-2.4.1` written before the move, on another branch that merges the sync, is `E-CITE-STALE` expecting `SPEC-7.1`,
the line read through the Ledger's `map`. Before the grant, in a tree that does not state the draft, the line covers
nothing and that Citation is `E-CITE-IDENTITY`. The same holds with `ADR-1.decision=ADR-draft-<a6>-1.decision`.

In AC-275's fixture, with `DEC-draft-<a6>-1` cited bare and with a segment (`DEC-draft-<a6>-1.2`) in a tracked
file, in an untracked text file, in markdown code, in a link's destination and in a path the configuration records:

- `tessr sync` rewrites each Citation of `DEC-draft-<a6>-1` with the exact-token rewriter to the final id it
  grants, the segment kept, and leaves markdown code and the recorded path byte-unchanged.
- **Links follow the file.** A link's destination that resolves to the draft's file, `[x](adr/DEC-draft-<a6>-1.md)`
  in `docs/plan.md` and `[y](DEC-draft-<a6>-1.md#context)` in another file of `docs/adr/`, is rewritten to the
  file's new path relative to the linking file, its `#fragment` kept, as `tessr registry move` rewrites it; a destination
  naming any other path is byte-unchanged. Sync's JSON answer gives each mapping `"links"`, one `{"path", "line",
  "column", "from", "to"}` per rewritten destination, in location order. Sync stages nothing, so the renamed file
  is untracked until added: after `git add -A`, `tessr check --tree staged` refuses no link `E-LINK-TARGET`.
- Its text output prints `granted <Provisional id> -> <final id> <path>` per draft, in grant order, then one line
  `  rewritten in <path>` per file whose Citations of that draft it rewrote, in path order (UTF-8 bytes). Its JSON
  answer gives each mapping `"rewritten"`, the list of those paths in the same order. A link's destination is no
  Citation (AC-175): a file whose only reference to the draft is a link is not in `"rewritten"`. The text then
  prints one line `  link rewritten in <path>` per file in which it rewrote a destination of that draft, in path
  order, after the `rewritten in` lines, whether or not that file is also in `"rewritten"`: `docs/plan.md`, holding
  a Citation and a link of the draft, gets both lines. The
  draft's own file is listed
  only when its text cites the draft beyond its first line: the id line sync rewrites is its declaration, no
  Citation. Listed, it is named at its new path, the template's rendering of its final id, where the rewrite lands.
- After `git add -A`, `tessr check --tree staged` refuses none of those Citations.
- A token in a former prefix (AC-282) is an `E-CITE-STALE` Citation with one rewrite, and `tessr sync` rewrites it
  and lists it under `"stale"`, as `tessr fix` does; a token in a prefix two Ledgers own
  (AC-129) offers two rewrites, and neither verb rewrites it.

In AC-278's fixture, with a Citation of a section that moved exactly (refused `E-CITE-STALE`) and one covered by a
line of the tree's moves file, `tessr sync` rewrites both to the Address their lineage proves, byte for byte as `tessr
fix` does. Its JSON answer lists each under `"stale"` as `{"path", "line", "column",
"from", "to"}`, in location order: path (UTF-8 bytes), then line, then column. Its text output prints, after the
drafts' lines, one line per stale rewrite in the same order, `rewrote stale <from> -> <to> at
<path>:<line>:<column>`.

## AC-277 — A draft's verdict in every tree: stale once the Ledger maps it, a notice on a branch, refused where it lands

In AC-275's fixture, in a clone that has fetched the Ledger of `adr` after another clone's sync recorded
`draft\tDEC-draft-<c6>-1\tDEC-2`:

- a Citation of `DEC-draft-<c6>-1` or of `DEC-draft-<c6>-1.2` is refused `E-CITE-STALE` under `--tree worktree`,
  `--tree staged` and `--tree HEAD`, located at the Citation, naming `DEC-2` or `DEC-2.2`, and `tessr fix
  --plan` plans exactly that rewrite;
- the draft's own file, `docs/adr/DEC-draft-<c6>-1.md`, still in that clone's tree, is refused `E-CITE-STALE` at its
  first line, naming `DEC-2`, with `next: tessr sync`; `fix --plan` plans no rewrite of it, and it is never
  `E-ENTRY-UNREGISTERED`;
- a draft file whose Provisional id the `map` file does not hold is never `E-ENTRY-UNREGISTERED` either, in any
  tree, whichever clone minted it; its first line keeps AC-69's verdicts for a Provisional id;
- a Citation of a Provisional id the `map` file does not hold keeps AC-69's verdicts;
- `tessr resolve DEC-draft-<c6>-3` and `tessr brief DEC-draft-<c6>-3` in the working tree of a clone that holds the
  draft's file answer that file, state `draft`, exit 0; in a tree no draft of which states the id, `resolve` exits 1
  with `E-RESOLVE-PENDING`, its `found` `no draft of this tree states it`, never `no document yet`;
- **after a prefix change** of `adr` from `DEC` to `ADR`, landed and converged, with `DEC-draft-<c6>-1` recorded in
  the `map` file as `DEC-2` and `DEC-draft-<c6>-5` not recorded: a Citation of `DEC-draft-<c6>-1` is refused
  `E-CITE-STALE` with the one rewrite `ADR-2`, its message `DEC-draft-<c6>-1 is written in DEC, a former prefix of
  registry adr, whose prefix is ADR, and tessr sync granted that draft ADR-2`; a Citation of `DEC-draft-<c6>-5` and
  the first line of its file `docs/adr/DEC-draft-<c6>-5.md` with the one rewrite `ADR-draft-<c6>-5`, its message the
  former prefix's, `DEC-draft-<c6>-5 is written in DEC, a former prefix of registry adr, whose prefix is ADR`;
  `tessr resolve DEC-draft-<c6>-1` and `tessr brief DEC-draft-<c6>-1` exit 1 with `E-RESOLVE-ADDRESS`, its message
  `the address does not resolve as written (DEC is a former prefix of registry adr, whose prefix is ADR)`, its
  `next:` `DEC is a former prefix of registry adr: tessr resolve ADR-2`, each verb naming itself, and for
  `DEC-draft-<c6>-5` the same with `ADR-draft-<c6>-5`; with `tasks` switched from `CHORE` to `TODO` the same way, a
  heading row `## CHORE-draft-<c6>-6 — <title>` of `docs/tasks.md` is the row of the draft `TODO-draft-<c6>-6`,
  never `E-ENTRY-UNREGISTERED`, its id refused `E-CITE-STALE` with the one rewrite `TODO-draft-<c6>-6`, and `tessr
  sync` rewrites it and grants it the next number of `tasks`; `tessr sync` makes both rewrites and
  grants `ADR-draft-<c6>-5` the next number of `adr`, renaming that file, and a later `mint --provisional adr`
  returns an `ADR-draft-` id; a line of `.tessera/moves` written in `DEC`, a `draft` line naming
  `DEC-draft-<c6>-5` among them, is read as written in `ADR`, left byte-unchanged on disk by `sync` and by every
  rewrite, and `check` refuses no line of the moves file for its prefix;
- **in a prefix two Ledgers own**, in AC-129's two-owner fixture with `adr` switched to `ADN` and `idle` declared
  under `IDX`: a token `IDL-draft-<c6>-7` that the `map` file of `idle`'s Ledger records as `IDL-3`, and no other
  Ledger's, is refused `E-CITE-STALE` with the one rewrite `IDX-3`, which `tessr sync` makes; a token
  `IDL-draft-<c6>-8` that no `map` file records offers one rewrite per owner, `ADN-draft-<c6>-8` and
  `IDX-draft-<c6>-8`, joined by `; or ` in its `next:`, and neither `tessr sync` nor `fix --plan` rewrites
  it;
- a text-keyed row of `notes` that an `adopt` line of the moves file names produces no finding under `--tree
  worktree`, and under `--tree HEAD` it is `E-ENTRY-UNREGISTERED` with `next: tessr sync`, the same bytes in both
  clones; the same row with no `adopt` line keeps `next: tessr adopt docs/notes.md#<key>`.
- **On a branch.** With the commit hook installed and `drafts`, a branch other than the default, checked out, a
  staged tree holding the draft file `docs/adr/DEC-draft-<c6>-4.md`, a Citation of it in `docs/plan.md` and the
  row and `adopt` line above, and nothing else refused: `tessr check --tree staged` exits 0 and prints
  `tessr: notice[draft]: branch drafts holds 2 drafts; a draft lands only through tessr sync` (`1 draft` for one) then `  next: tessr sync --plan`;
  its JSON answer holds `"drafts": {"branch": "drafts", "count": 2}`, a key absent whenever no notice is printed;
  `tessr check --tree worktree` prints no draft notice and holds no `"drafts"` key, the drafts resolving there;
  `git commit` exits 0, creates the commit and prints those two lines; `tessr check --tree HEAD` then exits 1 with
  the draft's `E-CITE-PROVISIONAL` at its first line and at the Citation, and the row's `E-ENTRY-UNREGISTERED`. The
  same staged tree on `main`, the default branch, and with `HEAD` detached, makes `check --tree staged` exit 1 with
  those three findings, and the commit is refused. A staged tree on `drafts` that also holds a Citation of an id
  never granted exits 1 with that `E-CITE-UNKNOWN` and the notice.

## AC-278 — A section move renumber writes in the tree's moves file is followed in every tree that holds it, and a dropped section is refused

In a fixture where cited `SPEC-1.4.1` (`Registry form`) changes title and body in one commit, on a branch `move`
that also adds `SPEC-1.5.3` (`Registries`), the citations of `SPEC-1.4.1` refused `E-CITE-IDENTITY` on `move`:

- **Plan.** `tessr fix renumber --plan SPEC-1.4.1=SPEC-1.5.3` prints the diff, and every Ledger head, the working tree
  and the git index are byte-unchanged.
- **Record.** `tessr fix renumber SPEC-1.4.1=SPEC-1.5.3` appends exactly the line
  `section\tSPEC-1.4.1\tRegistry form\tSPEC-1.5.3\tRegistries\t<body>`, `<body>` the body hash of `Registry form`
  before the change, to `.tessera/moves`, creating the file when it is
  absent, and rewrites every refused Citation of the working tree; every Ledger head on the remote and in the clone
  is byte-unchanged. With the remote unreachable, the same apply exits 0 and writes the same bytes. Once committed
  with the moves file, `check` exits 0.
- **Followed elsewhere.** A branch `other` forked before the move, holding a Citation of `SPEC-1.4.1` introduced
  there:
  - before it merges `move`, its Citation resolves;
  - after the merge, the Citation is refused `E-CITE-STALE`, naming `SPEC-1.5.3`, and `tessr sync` rewrites it;
  - the same holds when `move` was squash-merged or rebased before it landed.
- **To the Entry.** With the pair `SPEC-1.4.1=SPEC-1` instead, the line is
  `section\tSPEC-1.4.1\tRegistry form\tSPEC-1\t\t<body>`, and that Citation is refused `E-CITE-STALE`, naming `SPEC-1`.
- **Dropped.** With the pair `SPEC-1.4.1=-` instead, the line is `section\tSPEC-1.4.1\tRegistry form\t-\t\t<body>`, and
  the Citation is refused `E-CITE-DROPPED`, exit 1, located at the Citation, naming the title it meant; `fix
  --plan` plans no rewrite of it. When that Citation shares its line with a Citation `tessr sync` rewrites
  along the recorded move, the line is its committed line with that move rewritten, so the dropped Citation keeps
  the verdict of its line's commit: it is still refused `E-CITE-DROPPED`, exit 1, naming the dropped title.
- **Keyed by titles.** In a tree holding the line, it covers every step at which the node at `SPEC-1.4.1` titled
  `Registry form` breaks and `SPEC-1.5.3` is titled `Registries` after it, whichever commit makes that step.
- **Abandoned.** With `move` deleted unmerged, a branch `again` that makes the same change to `SPEC-1.4.1` in
  another commit gets, at every `--tree`, exactly the verdicts of a repository where `move` never existed:
  `E-CITE-IDENTITY`, naming `again`'s own commit.
- **Corrected.** On `move`, with the line edited to `SPEC-1.5.2` and `SPEC-1.5.2` titled as the line says, the
  Citation is `E-CITE-STALE` naming `SPEC-1.5.2`; with the line deleted, it is `E-CITE-IDENTITY` again, and no
  other verdict changes.
- **Conflict.** A moves file holding that line and `section\tSPEC-1.4.1\tRegistry form\tSPEC-1\t\t<body>`, the same
  body, makes `check`
  exit 1 with two `E-MOVES-CONFLICT` findings, located at `.tessera/moves:<line>:1` for each of the two lines, each
  naming the other line's number, in line order, and every Citation of `SPEC-1.4.1` keeps the
  verdict it has with neither line; two identical lines count as one. `tessr fix renumber SPEC-1.4.1=SPEC-1`
  on a tree holding the first line, where that line covers every break of `SPEC-1.4.1` so the pair would write no
  line, exits 1 with `E-MOVES-CONFLICT` before any write, its message naming the covering line and saying `as this
  renumber says SPEC-1`, never `E-RENUMBER-SOURCE`.
- **Reused.** Later, a new section at `SPEC-1.4.1` titled `Registry form`, with another body, is cited and then
  moved to `SPEC-1.6`: `tessr fix renumber SPEC-1.4.1=SPEC-1.6` appends its own line with that other body and
  exits 0, `check` reports no `E-MOVES-CONFLICT`, the citations of the first section still read `SPEC-1.5.3` and
  those of the second `SPEC-1.6`. The pre-write check of a pair counts only the lines that pair writes, each
  against the file's lines of the same Address, title and body; a break of `<from>` another line already covers,
  here the first section's, is not the pair's to answer and is no conflict. Only when the pair would write no line
  because a line already covers every break of `<from>` does a covering line with another target refuse it, as
  "Conflict" pins. A five-field `section` line, written before `<body>` existed, covers its Address
  and title whatever the body.
- **Union.** The first command that creates `.tessera/moves` also writes `.tessera/.gitattributes` holding
  `moves merge=union`, and never rewrites an existing one; `tessr fix renumber` and `tessr registry migrate`, which
  list the files they wrote, then print `wrote .tessera/.gitattributes (not committed)` after the moves file's line.
  Two branches that each appended a different line to the
  moves file merge with no conflict, and the merged file holds both lines; when the two lines move one section,
  title and body to two targets, the merged tree is `E-MOVES-CONFLICT` at both. A moves file left holding git's
  conflict markers, the attribute removed, is `E-MOVES-LINE` at each marker line.
- **Malformed.** A line of another kind, or with another count of tab-separated fields, makes `check` exit 1 with
  `E-MOVES-LINE` located at `.tessera/moves:<line>:1`; blank lines and lines starting with `#` are no lines.
- **Inert.** In a tree holding the line and no such step, every verdict equals the verdict without the line.
- **Not configuration.** A working tree whose `.tessera/` differs from the default branch's only by the moves file
  is judged by the default branch's configuration, and the stamp's configuration line names no difference.

## AC-279 — detect reads an excluded file as excluded, and prints a form next only for a Registry the default branch declares

On a fixture whose default branch declares `dec` (prefix `ADR`, `file_name = "{n:04}-{title}.md"`, `exclude =
["0008-notes.md", "README.md"]`) over the committed files `docs/dec/0001-a.md`, `docs/dec/0002-b.md`,
`docs/dec/0008-notes.md` and `docs/dec/README.md`:
- `tessr setup detect --plan` lists `docs/dec/0008-notes.md` and `docs/dec/README.md` each as `excluded`, each `--json` row
  `{"outcome": "excluded", "id": null, "stated": null}`; after `tessr setup converge`, every id the coverage printed
  resolves, and `tessr adopt docs/dec --plan` prints `nothing to adopt`. With `README.md` removed from the declared
  `exclude`, the proposal appends it and the coverage still reads it `excluded`; `tessr init --defaults`'s coverage of a folder
  holding a `README.md` reads it `excluded` too.
- A file the declared `exclude` covers is judged by no candidate template: with `exclude = ["old/**"]` and no
  `file_name`, over `0001-a.md`, `0002-b.md` and `old/003-old.md`, `tessr setup detect --plan` proposes `file_name =
  "{n:04}-{title}.md"` and prints no rename line, as it does with `old/003-old.md` absent.
- A `next:` line for the Document form is printed, and the report's `form_next` holds its text, exactly when the
  default branch's commit declares the Registry with a Document form other than the proposed one (what it says is
  AC-280's): for a Registry
  it declares with the default form whose documents get a proposed form, and for one whose working tree already
  declares the form the proposal keeps while the default branch declares the default form. For a Registry declared
  in the working tree alone, whether or not the default branch holds a `.tessera/registries.toml`, no `next:` line is
  printed and `form_next` is `null`.
- `tessr registry migrate <key> --plan` and `tessr registry move <key> --template <template> --plan`, for a key the working tree
  declares and the default branch does not, exit 1 with `E-MINT-REGISTRY`, its `next:` `land the declaration of <key>
  on the default branch: until then it has no entry to migrate or move`, and write nothing.

## AC-280 — a form change lands in one commit with the citation corrections it requires, judged by the form it declares

On a fixture whose default branch declares `specs` in the default form over `docs/specs/SPEC-1.md` (headings `## 1.
Frames` and `## 2. Errors`) and `docs/specs/SPEC-2.md`, both bound, whose `SPEC-2.md` cites `SPEC-1.2-errors` and whose
tracked `NOTES.md` cites `SPEC-1.1-frames`:
- `tessr setup detect specs` writes the heading rule `number` `"{label}. "` and prints `next: in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr fix renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix`, the report's `form_next` holding that text,
  and no `next: tessr registry migrate`; `tessr registry migrate specs --plan` then exits 1 with `E-MIGRATE-FORM`, its `next:` the same
  text.
- With `.tessera/registries.toml` staged alone, `check --tree staged` judges with the staged configuration, its
  configuration line `configuration: staged (reforms specs)`, and exits 1 with exactly two `E-CITE-STALE`, at
  `NOTES.md:3:19` expecting `SPEC-1.1` and at `docs/specs/SPEC-2.md:5:5` expecting `SPEC-1.2`, each naming the
  change as the step; `fix --plan` plans exactly those two rewrites, and after `tessr fix`, the
  same commit, the configuration with the two rewritten files, passes `check --tree staged` and the commit hook.
  Landed, `check --tree default` exits 0.
- On a second fixture whose `SPEC-2.md` cites `SPEC-1.errors` and `SPEC-1.frames` on one line, the change writing
  the labels and rewording `Errors` as `## 2. Failures`, `check --tree staged` refuses the first `E-CITE-IDENTITY` and
  the second `E-CITE-STALE`. `tessr fix renumber SPEC-1.errors=SPEC-1.2` rewrites that line, and the second is still
  `E-CITE-STALE`, expecting `SPEC-1.1`, never `E-CITE-SECTION`; `tessr fix --plan` plans its rewrite, and after `tessr
  fix` the change passes `check --tree staged`. With that line written twice in `SPEC-2.md`, no line of `HEAD` is
  proven to be either one, and after the renumber each `SPEC-1.frames` is refused `E-CITE-SECTION`.
- A branch `other` forked before it, holding a Citation of `SPEC-1.2-errors` introduced there, resolves before it
  merges the change; after the merge, that Citation is `E-CITE-STALE`, expecting `SPEC-1.2`, its message `SPEC-1.2-errors
  cites "2. Errors", which the form declared by commit <sha12> (<author>) gives the address SPEC-1.2, brought by merge
  <sha12>`, the first <sha12> the form-change commit on `main` and never the merge commit of `other`, and `tessr
  sync` rewrites it. A merge whose resolution writes the new form itself, neither parent declaring it, names that
  merge as `the form declared by commit <sha12> (<author>)`, with no `brought by`.
- The commit hook judges the form-change commit as a full check, `--changed` notwithstanding: with `NOTES.md` not
  among the staged paths, its `E-CITE-STALE` is still reported.
- Over the same entries with a `{#<label>}` anchor on every non-root heading, and the working tree declaring one
  heading rule `token` `" {{#{label}}}"` at `end` with `required = true`, `setup detect` keeps that form, prints `next:
  tessr registry migrate specs --plan`, and `tessr registry migrate specs --plan` exits 0, printing after its diff each line its apply
  would append to `.tessera/moves`, each as `would append to .tessera/moves: <line>`, and only a line the file does
  not already hold; its apply, staged with the configuration, passes `check --tree staged`, and
  every node whose heading it rewrites has its `section` line in `.tessera/moves`.
- A staged tree that changes the form of `specs` and also its storage path, or declares another Registry, exits 1
  with `E-CHECK-FORM` at `.tessera/registries.toml`, before C2, its message listing every dotted key that differs
  (`registries.specs.document`, `registries.specs.storage.path`); one that changes the form and `citations.exclude`
  is refused the same way, since `citations.exclude` takes effect only once it lands. A change of `[global].rows` is
  no form change, and a `rows` table changed with its Registry's storage kind is judged as that relocation.
- No `E-MIGRATE-FORM` of any fixture has a `next:` naming `tessr setup detect`.
- **A kept Address has its line.** On a fixture whose default branch declares `adr` with one heading rule `code`
  `"{label}. "` at `start`, `docs/adr/ADR-1-use-postgres.md` holding `## D4. Decision`, and `NOTES.md` citing
  `ADR-1.D4` in an earlier commit, the working tree changing the syntax to `"{label}: "`: `tessr registry migrate adr`
  rewrites the heading `## D4: Decision` and appends `section\tADR-1.D4\tDecision\tADR-1.D4\tDecision\t<body>`,
  `<body>` the body hash of `Decision`, to `.tessera/moves`, and the commit passes `check --tree staged`. After it
  lands, a commit that writes the heading `## D4: Choice` and a new body makes that Citation `E-CITE-IDENTITY`, its
  message naming that commit; the same history with the line deleted gives the same verdict, the form step proven
  without it, since `## D4. Decision` and `## D4: Decision`, each with the span its own form reads as the label
  removed, are both `## Decision`, and the body is unchanged. A commit that writes `## D4: Choice` with the body
  unchanged resolves it, with the line or without.
- **A label written by hand is proven.** On a fixture whose default branch declares `specs` in the default form,
  `docs/specs/SPEC-1.md` holding `## Frames` and `## Errors`, and `NOTES.md` citing `SPEC-1.frames`: the working tree
  declaring one heading rule `number` `"{label}. "`, the headings written `## 1. Frames` and `## 2. Errors` by hand,
  both staged, `check --tree staged` exits 1 with exactly one `E-CITE-STALE`, at that Citation, expecting `SPEC-1.1`,
  and `fix --plan` plans its rewrite; with `## 1. Frame` written in place of `## 1. Frames`, the Citation is
  `E-CITE-IDENTITY`.
- A heading that the form change rewords in the same commit is not followed across it: its Citation is
  `E-CITE-IDENTITY`, with the named choice, unless a `section` line of the moves file covers it.
- An `E-CITE-SECTION` names a code span in its `next:` only when a tracked path's file name equals the Citation's
  text, as `ADR-3.md` beside a file `docs/ADR-3.md`; no finding of this criterion's fixtures names one.
- **A form step that cannot be proved.** In a repository whose history, after its readable boundary, holds a commit
  that changed the form of `specs` and rewrote the heading `## 2. Errors` with no `section` line, a Citation of
  `SPEC-1.2` written before that commit is `E-CITE-IDENTITY` with the named choice, unless a confirmation or a section
  move covers the step; no older reading of the commits before the step is made.
- **A form change that also relocated, in history.** In a repository whose history, after its readable boundary, holds
  one commit, made without the hook, that both moves `specs` from `docs/specs` to `docs/spec` and declares the heading
  rule `number` `"{label}. "`, the headings kept byte for byte, `check --tree HEAD` exits 1 with exactly one finding:
  the Citation of `SPEC-1.2-errors` written before it is `E-CITE-STALE`, expecting `SPEC-1.2`, its message naming that
  commit as `the form declared by commit <sha12> (<author>)`, the verdict the same history gives with the move and the
  form change in two commits, and `tessr fix` rewrites it. The same commit also rewording `## 2. Errors` makes that
  Citation `E-CITE-IDENTITY`, naming that commit, with the named choice. A change of storage kind that keeps the
  Document form keeps every verdict AC-126 pins. The same commit changing `specs` from a directory to a File registry
  with heading rows of level 2, in place of its move, its documents written as `registry migrate` writes them, gives the
  same finding, naming that commit as the form commit (bytes compared counted from the Entry's root).
- A heading row of a File registry whose Row form changes its key, its heading line and body unchanged and stating
  its number, stays bound by that number, and a Citation of one of its sections is `E-CITE-STALE` with the rewrite
  to the section's new Address.

## AC-281 — a count of 1 takes its noun in the singular, in every output

Every count a command prints, in its text output or in an error message, and every count in a line of the engine
log, takes its noun, and the verb that noun governs, in the singular when it is 1 and in the plural otherwise. On
fixtures that make each count 1:
- every command's Coordinate stamp reads `coordinate: worktree at <HEAD>, 1 path differs` (and `staged at`) under
  `--verbose`, and its one line `worktree <h>, 1 path differs (<digest>)`;
- `brief`'s coverage reads `beyond one hop: 1 address cited by neighbours, 1 citer of neighbours` and `excluded from
  citation scope: 1 file`; for a Global entry with one excluded file holding a case variant of its name,
  `excluded from citation scope: 1 file, 1 holds case variants` (the count is of files, and `holds` its verb);
- `setup detect` prints `1 node addressable today would have no address under the proposal`, `shape: 1 entry, the longest
  1 line` and `shape: section <label>, the longest 1 line`;
- a name's preview prints `1 citation in 1 file`;
- `E-RESOLVE-SECTION`'s `expected` reads `an address of <id> (1 addressable node in <path>)`;
- a `max_entries` refusal names `1 entry`, and a section over its `max_lines` of 1 names `at most 1 line`.

On fixtures that make each count 2, and 0, the same lines read in the plural (`0 paths differ`, `2 paths differ`).
Ledger commit messages written from now on follow it, the stamp they quote included: a retirement's line reads
`retire "<name>": 1 citation in 1 file at worktree at <HEAD>, 1 path differs`. A Ledger commit already written keeps
its bytes.

## AC-282 — A former prefix reads as its Registry's and is refused as written, and a Registry's key is permanent

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture whose default branch declares `adr` (prefix `ADR`, directory `docs/adr`, `file_name = "{PREFIX}-{n}.md"`),
holding `docs/adr/ADR-1.md` whose first line is `# ADR-1 — First`, and `rul` (prefix `RUL`, the File registry
`docs/rulings.md`, heading rows of syntax `{id} — {title}`) holding the rows `RUL-1` and `RUL-2`; `docs/c.md` reads
`See ADR-1 and RUL-2.`, and a line holding `` `ADR-1` `` as code; `docs/changelog.md`, history (`citations.history`),
reads `ADR-1 shipped.`; and every Ledger fetched:
- **The prefix change is judged in its own commit.** With `prefix = "DEC"` for `adr` staged and nothing else changed,
  `check --tree staged` judges with the staged configuration, its configuration line `configuration: staged (edits
  adr)`, and exits 1 with `E-CITE-STALE` at `docs/c.md:1:5` and at `docs/adr/ADR-1.md:1:3`, each `expected` `DEC-1`,
  `found` `ADR-1`, its message `ADR-1 is written in ADR, a former prefix of registry adr, whose prefix is DEC`, and its
  `next:` every `E-CITE-STALE`'s. The code span and the history file give no finding; `--json` lists the history
  Citation with the code `E-CITE-STALE`. `fix --plan` plans exactly those two rewrites, `tessr fix`
  writes them and leaves the history file and the code span byte-unchanged, and `check --tree staged` then exits 0, with
  `resolve DEC-1` binding `docs/adr/ADR-1.md`.
- **Then the change lands green.** That commit, landed, and `tessr setup converge` run: the Ledger's `prefixes` reads
  `ADR` then `DEC`, `check --tree HEAD` exits 0, and `brief DEC-1` lists `docs/c.md` under `cited by`. A token
  `ADR-1` written after the landing, or merged from a branch that predates it, makes `check` on the default branch
  exit 1 with that `E-CITE-STALE`: a former prefix is never plain text.
- **Where the tool numbers, a former prefix reads as the declared one.** `docs/adr/ADR-1.md` keeps its name and stays
  bound, and `tessr mint adr` writes `docs/adr/DEC-2.md`. Then an unregistered `docs/adr/ADR-7.md` states 7, above
  the view's counter 2, so `adopt --plan` prints the line `may adopt DEC-7`, a tab, `docs/adr/ADR-7.md`, a tab and
  `(above this clone's ledger view at counter 2; it may have been granted)`, as AC-219 plans any such number, and an
  unregistered `docs/adr/ADR-2.md` states 2, so `adopt --plan` refuses it
  `E-ADOPT-NUMBER-TAKEN`, `found` `DEC-2 recorded at DEC-2.md (active)`. With `prefix = "RL"` for
  `rul`, in a commit of its own, `docs/rulings.md`'s rows `## RUL-1 — One` and `## RUL-2 — Two` are the rows of `RL-1`
  and `RL-2`, bound by the Ledger's locators `#RUL-1` and `#RUL-2`, never pending or unregistered; each row's id is
  refused `E-CITE-STALE`, `expected` `RL-1` and `RL-2`, and after the rewrite the rows read `## RL-1 — One` and
  `## RL-2 — Two` and stay bound, with no Ledger write.
- **The reads refuse it with its rewrite.** `tessr resolve ADR-1` exits 1 with `E-RESOLVE-ADDRESS`, its `next:` `ADR
  is a former prefix of registry adr: tessr resolve DEC-1`; `tessr brief ADR-1` exits 1 with the same refusal, its
  `next:` `ADR is a former prefix of registry adr: tessr brief DEC-1`: each verb names itself.
- **A switch back reverses the reading.** `adr` declared `ADR` again: `DEC-1` is refused `E-CITE-STALE`, `expected`
  `ADR-1`, and `ADR-1` resolves.
- **The guard and the class hold.** A commit changing `adr`'s prefix to one another Ledger records (a withdrawn
  Registry's) exits 1 with `E-CONVERGE-PREFIX` at `registries.adr.prefix`, as convergence would refuse it once landed;
  one that also changes `adr`'s storage path is refused `E-CHECK-DECLARE`. `E-CONVERGE-PREFIX` is located at the
  dotted key alone, `registries.adr.prefix` (`global.prefix` for the Global registry), as convergence locates it. With
  a Global registry (key `global`, prefix `TERM`) binding `TERM-1` to "Word", written in `docs/c.md` as `TERM-1`, the
  token is refused `E-CITE-NAME-NUMBER` (AC-432); `global.prefix = "NAME"` staged alone is judged by its own
  configuration, its configuration line `configuration: staged (edits global)`, and `TERM-1`, now written in a former
  prefix, is still refused `E-CITE-NAME-NUMBER`, never `E-CITE-STALE`, its `next:` `write the name Word in its place`,
  and `fix --plan` plans no rewrite of it. A name citation of the row is unchanged.
- **In a tree, only `check` and its rewriters read a former-prefix token.** The language server publishes `check`'s
  `E-CITE-STALE` at the token as a diagnostic; its semantic tokens and `brief`'s `cites` and `cited by` read no
  former-prefix token, since no tree `check` passes holds one. The Prompt hint, which reads a prompt and no tree,
  reads one through its rewrite (AC-380): `tessr system hint "read ADR-1"` after the landing prints `DEC-1 "First"
  (did you mean, for "ADR-1")`.
- **A zero-padded lookalike in a former prefix is not read**: `ADR-007` in prose gives no finding after the change.
- **A Registry's key is permanent.** A staged configuration renaming `[registries.adr]` to `[registries.decisions]`,
  its prefix `ADR` or the former prefix of `adr`, exits 1 with `E-CONVERGE-PREFIX` located at
  `registries.decisions.prefix`, whose message says `a registry's key is permanent: adr names the ledger
  refs/tessera/alloc/adr that granted its numbers`, and whose `next:` is `keep [registries.adr], and change its
  prefix, title, storage or forms under that key`. It is given whether or not another declared Registry's Ledger is in
  the clone, so never `E-CHECK-LEDGER` with a fetch, and nothing else is judged.

Two clones holding one tree, one set of Ledger heads and one configuration print byte-identical findings.

## AC-283 — tessr help prints the short help, and help --all every command and subcommand

In a repository with no engine running, on whichever Python version runs the test:
- `tessr`, `tessr -h`, `tessr --help` and `tessr help` print identical bytes on standard output, nothing on standard
  error, exit 0, and leave no engine running and no `engine.json` written; those bytes equal
  `tests/fixtures/short-help.txt` byte for byte, each line ending in LF;
- the first line is `usage: tessr <command> [<arguments>]`; the section headings are, in this order, `Start a
  repository:`, `Every day:` and `Now and then:`; under them, one line per command, in this order: init, setup;
  mint, check, fix, brief, status, explain; sync, retire, adopt, relink, resolve, draft, registry, ledger, system; each
  command line is two spaces, the name padded to 9 characters, two spaces and one line of text; after them comes
  `tessr help --all lists every command; tessr <command> -h describes one.`, then AC-459's two lines; no line holds
  `{` or the words `positional arguments`;
- no line is longer than 79 characters, and the bytes are the same under `COLUMNS=40`, under `COLUMNS=200`, with
  standard output a pipe, and under a pseudo-terminal with `TERM=xterm-256color` and `NO_COLOR` unset once every
  escape sequence is removed (AC-300 colours the headings and the names there);
- `tessr help --all` exits 0 and prints the short help's lines in their order, and under the line of each of `setup`,
  `fix`, `draft`, `registry`, `ledger` and `system` one line per subcommand, four spaces, the name padded to 10
  characters, two spaces and the description that subcommand's `-h` prints: `declare`, `detect`, `validate`,
  `converge`, `hooks`, `agents`, `horizon`, `clear`; `renumber`, `confirm`, `name`; `start`, `stop`; `move`, `migrate`; `reset`, `purge`, `restore`; `mcp`, `lsp`, `hint`, `graph`, `engine`,
  `index`, `fetch`, `pre-commit`, `completion`, `complete`; under each of `system mcp`, `system engine` and `system
  index`, one line per action, six spaces, the name padded to the longest of them, two spaces and the line its
  `-h` prints under `actions:`, so that every command with an entry in the examples registry is a line of it; no
  line of it is longer than 79 characters;
- each of the 16 commands and 28 subcommands listed runs `-h` with exit 0, and the description its `-h` prints is
  the line `tessr help --all` lists for it;
- `tessr setup`, `tessr registry`, `tessr ledger`, `tessr system`, `tessr system engine` and `tessr system index`,
  each alone, print on standard output the bytes the same words followed by `-h` print, exit 0, and start no engine;
  each lists its subcommands under a section `actions:`, one line each, two spaces, the name padded to 10 characters,
  two spaces and its description; `tessr fix -h` lists `renumber`, `confirm` and `name` the same way, and says above
  them that with no action `tessr fix` writes every rewrite a finding's `next:` line names alone;
- `tessr help <words>` prints the bytes `tessr <words> -h` prints, for every command and subcommand listed, and
  `tessr help frob` is refused with the two lines `tessr frob` is refused with; `tessr help --all fix` is refused
  `E-CLI-USAGE`, exit 1.

## AC-284 — A removed command, subcommand or option is refused as any unknown word is, with no alias

In a repository with one Registry `adr` declared, whose working tree, index and refs the test records first:
- a word in a command's place that names no command, a removed command such as `validate` included, run as
  `tessr <word>`, as `tessr <word> -h` and as `tessr <word> adr`, prints nothing on standard output, exits 1, starts
  no engine, and prints on standard error the bytes `tessr frob` prints with `frob` replaced by the word; with
  `--json` added, the JSON object `tessr frob --json` prints, the word in place of `frob`; neither stream names
  `setup`, `system`, `fix`, `registry`, `ledger` or `sync`;
- a word in a subcommand's place that names no subcommand, a removed subcommand such as `readdress` under `tessr fix`
  included, prints nothing on standard output, exits 1, starts no engine, and prints on standard error the bytes
  `tessr fix frob` prints with `frob` replaced by the word; with `--json` added, the JSON object `tessr fix frob
  --json` prints, the word in place of `frob`;
- an option its command does not take, a removed option such as `tessr check --fix-plan` included, is refused
  `E-CLI-USAGE`, exit 1, its text `<option> is no option of <command>`, and afterwards the working tree, the index
  and every ref are as recorded;
- no command, subcommand or option has a second name: each word of the command line reaches one command, and no
  option has two long forms;
- `tessr fix renumber` with no pair is refused `E-CLI-USAGE`, exit 1, an operand being missing, `<from>=<to>`
  expected;
- `tessr status --tree HEAD` and `tessr status --offset 2`, with no registry, are refused `E-CLI-USAGE`, exit 1.

## AC-285 — tessr init runs the setup steps in order and stops at the first that refuses

In a clone of a repository with a remote `origin` whose default branch `main` the remote's HEAD names, and no
`.tessera/` folder:
- `tessr init --defaults --preset decisions` writes `.tessera/registries.toml`, exits 0, creates no ref on the remote,
  and its last line is a `next:` naming the commit of `.tessera`, its push to `main` and `tessr init`; it writes both
  commit hooks before that `next:` (AC-421);
- with that file in the working tree and on no commit of `main`, `tessr init` exits 1, writes nothing, prints the line
  `unchanged .tessera/registries.toml`, and the same `next:`;
- with that file committed on `main` and not pushed, `tessr init` exits 1, and its `next:` is `git push origin main
  && tessr init`; with that commit on a branch `feature` checked out instead, its `next:` is `land the commit of
  .tessera on main (merge or pull request), and run it again: git fetch origin && tessr init`; in each, the `next` of its `--json`
  refusal is the same;
- once the file is on `main`, `tessr init` exits 0 and prints, in this order, the line `unchanged
  .tessera/registries.toml`, then the output of the validation, of the convergence (each declared Registry's Ledger
  ref created on the remote, its storage folder created) and of the hook's installation; afterwards
  `.git/hooks/pre-commit` exists; run again, it exits 0, and no ref and no file changes;
- with a configuration on `main` that `tessr setup validate` refuses, `tessr init` exits 1 with that refusal's code
  and `next:`, creates no Ledger ref and writes no hook;
- with a `.git/hooks/pre-commit` that Tessera did not write and that holds no line running the gate, `tessr init`
  creates the ledgers, writes `.git/hooks/pre-merge-commit`, prints that hook's notice and its `next:`, and exits 0,
  the hook file byte-unchanged;
- `tessr init --preset decisions` with `.tessera/registries.toml` present is refused, exit 1, the file
  byte-unchanged;
- after a chain that ends in success, when the files `tessr setup agents` writes are absent, the last two lines are `for
  coding agents: instructions, skills and the Claude Code plugin` and `next: tessr setup agents`; after `tessr setup
  agents`, `tessr init` prints neither line; once one byte of the plugin manifest it wrote is changed, `tessr init`
  prints the line again;
- `tessr init --defaults --json` prints one JSON object whose `steps` names each step that ran, in order, with its answer: after
  the draft writes the file, the steps `draft` then `hooks` (AC-421), and a `next`
  equal to the draft's own; on a stop by a refusal,
  `refused` names the step, `error` and `exit` are that refusal's, and no `next` is present; after a chain that ends
  in success, `next` is `tessr setup agents` while the files that command writes are absent, and null once they hold
  this build's bytes;
- `tessr setup validate`, `tessr setup converge`, `tessr setup hooks` and `tessr setup detect` each print the output,
  and make the change, of that one step of the chain, and no other; `tessr setup agents` writes the instruction block
  of `AGENTS.md` and `CLAUDE.md`, `llms.txt`, the two skills, the Claude Code plugin and its marketplace, the `[mcp]`
  table of AC-296, and nothing else.

In a repository with no remote, on a branch `main` with no commit yet, after `tessr init --defaults --preset decisions`, `tessr
init` exits 1, creates no ref and writes no hook, prints the line `unchanged .tessera/registries.toml`, and its `next:`
is `git add .tessera && git commit -m "Declare Tessera registries" && tessr init`; once that commit is made, `tessr
init` exits 0 and its second line is `valid (default)`.

In a repository with no remote and one commit on `main`, after `tessr init --defaults --preset decisions` run on `main` and `git
switch -c feature`, `tessr init` exits 1, and its `next:` is `git add .tessera && git commit -m "Declare Tessera
registries"; then land that commit on main (merge or cherry-pick), and run it again: tessr init`; once that commit is made on
`feature`, its `next:` is `land the commit of .tessera on main (merge or cherry-pick), and run it again: tessr init`; in each, the
`next` of its `--json` refusal is the same. Once `main` holds that commit, `tessr init` run on `feature` exits 0 and
its second line is `valid (default)`.

`tessr init --plan` says what `tessr init` would do from the same state. On a fixture whose
Default branch declares `decisions` and whose `docs/lexicon.md` holds one row, `Ledger`, cited once, in three states:
the Global registry `lexicon` declared in the working tree's configuration; that declaration committed and not
pushed; the declaration landed:
- in each state, every line `tessr init` prints that starts `created `, `published `, `recorded ` or `wrote ` is a
  line of `tessr init --plan` run just before it, with `would` and the verb's base form in its place, in the same order, and every line the run prints starting `unchanged `,
  `valid ` or `converged: ` is a line of the plan as it is;
- in the first two states, the plan holds `converged: no action` and no line starting `would create ledger`; after its
  steps it prints `once .tessera/registries.toml lands on origin/main, tessr init would create ledger lexicon`, then
  `  would bind "Ledger" to TERM-1: 1 citation in 1 file`, then the configuration line `tessr setup converge --plan`
  prints;
- in the third state, the plan holds `would create ledger lexicon refs/tessera/alloc/lexicon`, the `would bind` line
  under it and `would write union merge lexicon docs/lexicon.md`, and no line starting `once `;
- on a clone with no hook, the plan holds `would write .git/hooks/pre-commit` and writes no file;
- the plan changes no file, no index entry and no ref in any state;
- with no configuration file, the plan prints the draft, as before.

## AC-286 — tessr status with a registry lists its entries, as one answer at one coordinate

In a repository with a directory registry `adr` holding three granted numbers, one of them retired:
- `tessr status adr` exits 0, and prints first the Registry's line (its key, prefix, title, lifetime, storage kind and
  path, counter, the count of its numbers in each state, its address forms), then one line per number, in number
  order, each with its id, its state and, for a number with a document, its title, path and line, then the stamp;
- `tessr status adr --offset 2` starts the list at the third number, the position counted from 0 as the MCP door's
  `list` tool counts it; `tessr status adr --tree HEAD` lists the
  numbers as the tree of `HEAD` holds them, the stamp naming that tree;
- `tessr status adr --json` is one JSON object holding one `coordinate` and one `configuration`;
- in a fresh clone of a remote whose `main` declares `adr` and whose Ledger holds two granted
  numbers, before any fetch of the ledgers, `tessr status adr` prints `counter unknown (ledgers not fetched)`, no
  count of active numbers and no number, and ends with `next: tessr system fetch`; after that line is run, it
  prints the counter 2 and both numbers; `--json` before it gives `counter` null and `fetched` false;
- `tessr status adr` sends the engine exactly one request, and a working-tree edit the test makes while that request is
  held yields an answer whose Registry line and list describe the same tree;
- `tessr status nope` is refused, exit 1, with the code a request for an undeclared Registry gets; `tessr status adr
  extra` is refused `E-CLI-USAGE`, exit 1, naming `extra` as no operand of `tessr status`;
- the MCP door's `kinds` and `list` tools still answer, with their fields.

## AC-287 — check, brief and resolve fetch the ledgers once, at the first id above the view, and their stamp says so

On a bare remote whose default branch declares a directory registry `adr`, two clones A and B; B mints `ADR-3` and
lands it, and A's Ledger view stands at counter 2. The remote counts the fetches it serves (a wrapper of `git
upload-pack`), and can hold one until the test releases it. Each run of `check`, `brief` and `resolve` whose stamp is
read below prints it in full, with `--verbose` (AC-319):
- in A, with a working-tree file citing `ADR-3`, `tessr check` serves one fetch, judges `ADR-3` granted and reports no
  finding of it; its stamp's ledgers line reads `ledgers: fetched by this run`, and the head printed under `adr` is the
  remote's; afterwards A's fetched view of `adr` is the remote's head;
- in A, with a file citing `ADR-9` and another citing `ADR-8`, never granted, `tessr check` serves exactly one fetch,
  exits 1, and its findings and `next:` lines are byte for byte those `tessr check --fetched` prints run next, whose
  stamp reads `ledgers: stated fetched (--fetched)`; its other stamp lines are equal to that run's;
- `tessr check` with no finding above the view serves no fetch, and its ledgers line reads `ledgers:`;
- no fetch is served by `tessr check --fetched`, `tessr check --propose <path>`, the MCP door's `check`, `brief` and
  `resolve` tools, or the LSP door's diagnostics of the citing file; in Local mode none is attempted;
- the lazy fetch moves no ref under `refs/remotes/` and no branch: the configuration line of the run is the one a run
  with no fetch prints;
- while the fetch is held, the test rewrites the citing file to cite `ADR-1`; the answer, once released, is the first
  judgement's: it judges the file as it was when the run started, its `next:` the refresh's, its ledgers line
  `ledgers:` and its coordinate the one the run started with; so does a `git add` of the citing file, modified
  before the run, made while the fetch is held, which leaves the working tree's bytes as they were; a committed
  file rewritten while the fetch of `tessr brief ADR-3` is held likewise gives the first answer, the refusal of a
  number above the view;
- in a clone that has never fetched the ledgers, whose first judgement stops at `E-CHECK-LEDGER` before it reads the
  citing files, one committed and one modified: with the working tree left alone during the fetch, the run judges
  both as its stamp names them, exit 0, `ledgers: fetched by this run`, its coordinate the one `tessr check
  --fetched` printed before; with both rewritten while the fetch is held, it answers its first judgement,
  `E-CHECK-LEDGER`, exit 2, under that coordinate;
- with the remote's URL pointing at a port that accepts and never answers, `tessr check` takes at most 6 s more than
  with the URL pointing at a closed port, and the two runs print the same bytes, their ledgers line `ledgers:`;
  while a `tessr sync` whose fetch the remote holds for longer than 6 s is ahead of it in the engine's queue,
  `tessr check` too takes at most 6 s more than the closed-port run, and prints the bytes of a run that never
  tried: the `next:` of an id above the view, and the ledgers line `ledgers:`;
- after a `tessr check` whose lazy fetch fails (the remote's URL pointing at a closed port) or passes its deadline
  (the URL pointing at a port that accepts and never answers, or the fetch waiting behind a job of the engine's queue
  until its deadline has passed), the engine attempts no lazy fetch for 60 s: with the URL restored, `tessr check`
  run within those 60 s serves no fetch and prints the bytes and exit code of the failed run, and run once 60 s have
  passed it serves one fetch; `tessr system fetch` and `tessr sync` run within them each serve one fetch, and after
  one has succeeded the next `tessr check` serves one fetch and reads `ledgers: fetched by this run`; after `tessr
  system engine stop` too, the next `tessr check` serves one fetch; a lazy fetch that succeeds starts no such 60 s:
  in A, a `tessr check` meeting an id B landed after A's previous lazy fetch serves one fetch;
- with the remote's `adr` Ledger ref set back to its parent, `tessr check` in A meeting `ADR-9` exits 1 with
  `E-ALLOC-REGRESSION`;
- `tessr resolve ADR-3` and `tessr brief ADR-3` in A each serve one fetch and answer the Entry, their stamp ending
  with `ledgers: <12 hex> (fetched by this run)`; run again, they serve no fetch and end with `ledgers: <12 hex>`, the
  same 12 characters; two clones holding the same Ledger heads print the same 12 characters, and a clone whose `adr`
  head differs prints others;
- `tessr check --json` holds `"fetched"`: `"run"` after the lazy fetch, `"stated"` under `--fetched`, `null` when
  no fetch was made; `tessr brief --json` and `tessr resolve --json` hold `"ledger_digest"`, the 12 characters their
  text prints, and `"fetched"`, `"run"` or `null`; the MCP door's `check`, `brief` and `resolve` tools answer
  `"fetched": null`;
- with the remote's ledgers equal to the clone's view and a Citation above the view in the working tree, `tessr check`
  fetches once, moves no ref, and prints the bytes `tessr check --fetched` prints on the same view, but for its stamp's
  ` (fetched by this run)` in place of ` (stated fetched)` and `"fetched": "run"`; it starts the git processes that
  `tessr check --fetched` starts, plus the fetch's own, and no other: the judgement runs once; with a ledger moved on
  the remote, the same run judges twice and answers the second judgement.

The commit hook fetches once before it refuses a commit only for numbers above the view. In A, with the
citing file staged:
- `tessr check --tree staged`, `tessr system pre-commit` as the commit hook runs it, and `tessr brief` and `tessr
  resolve` of the cited id with `--tree staged`, each meeting a number B granted and A pulled with `git pull origin
  main`, serve one fetch and exit 0;
- a staged file citing `ADR-9`, never granted: the hook serves one fetch, exits 1, and its `next:` is `correct the
  id`, its stamp ending ` (fetched by this run)`;
- a commit that passes serves no fetch; a commit refused for a number above the view and for another finding, an
  unregistered file staged beside it, serves none and prints both;
- with the remote's URL pointing at a closed port, the hook exits 1 with `next: tessr system fetch && tessr check
  --tree staged --fetched`; with the URL restored, the next commit within 60 s serves no fetch and prints the same
  bytes.

Only a finding that refuses starts the fetch. On a clone whose Ledger view stands at counter 2, with a file of the
default branch citing `ADR-41` and an entry of the ignore list, landed, that ignores that `E-CITE-UNKNOWN`:
- `tessr check` and `tessr check --tree default` exit 0, the remote serves no fetch, the stamp does not end `(fetched
  by this run)`, `--json` answers `"fetched": null`, and the `ignored[E-CITE-UNKNOWN]` line reads `ADR-41 is above this
  clone's view of the adr ledger, last fetched at head <12 hex>`, then `; reason: ` and the entry's reason;
- `tessr check --tree default --fetched` prints that line as `ADR-41 was never allocated, though the ledgers were just
  fetched`, and serves no fetch;
- with a second file of the working tree citing `ADR-77`, refused, `tessr check` fetches once, and both lines read `was
  never allocated, though the ledgers were just fetched`;
- with the file listed in `citations.debt` in place of the ignore entry, `tessr check --debt` serves no fetch and
  prints the finding with the first of those messages.

## AC-288 — tessr sync fetches before it syncs, tessr system fetch only fetches, and a refresh names tessr system fetch

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On AC-287's fixture, with a third commit landed on `main` by B:
- in A, `tessr sync` with no draft, no `adopt` line and no move to record exits 0, prints the lines `tessr system
  fetch` prints, its configuration line last, naming the remote's `main`, then `nothing to sync`; afterwards
  `refs/remotes/origin/main` and A's fetched `adr` ref equal the remote's, and no file of the working tree and no
  index entry changed; `tessr sync --json` holds `"fetch"`, the object `tessr system fetch --json` answers without
  its `configuration`, and `"configuration"`; in a clone in Local mode with nothing to sync, `tessr sync` prints
  `nothing to sync` alone, and its `--json` holds `"fetch": null`;
- in A, with a draft `ADR-draft-<c6>-1` in the working tree, `tessr sync --plan` exits 0, lists its grant computed
  against the remote's `adr` Ledger head, prints `read from origin (not fetched): default branch main
  <old12>..<new12>` in place of the fetch line, moves no ref of A, `refs/remotes/origin/main`, A's fetched `adr` ref
  and its high-water marks included, writes no `FETCH_HEAD`, and leaves the working tree, the index, the remote's refs
  and A's branches byte-unchanged; `tessr sync` then grants it and prints the grant, with no digest asked for;
- `tessr system fetch` prints `fetched from origin: default branch main <old12>..<new12>` and one line per Registry,
  then the configuration line, exit 0, writes no Ledger, no file and no branch; `tessr system fetch --plan` prints the
  `git fetch --prune` command and runs nothing; in Local mode it prints `local mode: this clone's ledgers are its own,
  nothing to fetch`, exit 0;
- the `next:` of `E-CITE-UNKNOWN` above the view in a staged tree, of `E-ENTRY-UNREGISTERED` above the view, of
  `E-CITE-PADDED` above the view, of the MCP door's `E-RESOLVE-UNKNOWN` above the view, of `E-CHECK-LEDGER`, and of
  `tessr status`'s `notice[view]` each name `tessr system fetch`, and running it moves the view they name; none of
  them, and no `next:` the package can print, names `tessr fetch`, `tessr sync` or `tessr sync --plan` where it asks
  for a fetch;
- on a branch other than `main`, with A's default branch as last fetched holding `ADR-3` and its view at counter 2,
  `tessr system pre-commit` and `tessr check --tree staged` each print `tessr: notice[sync]: 1 number on the default
  branch is above this clone's ledger view (tessr status lists them)` and `  next: fetch the ledgers: tessr system
  fetch; if this notice stays, see each number and its claim: tessr status`, a line that passes AC-39's shape, with
  `numbers`
  and `are` for two or more, a number two files state counted once, serve no fetch, and exit as they would without
  the notice; `tessr check --tree staged --json` then holds `"sync": {"count": 1}`; with the view at counter 3,
  neither prints a `notice[sync]`, and the JSON holds no `"sync"` key.

`tessr system fetch` and `tessr sync` keep the lines of AC-320 right where a clone holds them. In a
clone that holds at least one `fetch` value whose destination starts with `refs/tessera/fetched/`,
`refs/tessera/fetched-reset/`, `refs/tessera/fetched-floor/` or `refs/tessera/fetched-cleared/`:

- each first leaves the clone holding the four values of AC-320 under the remote it fetches, and no other such value,
  and prints AC-320's `wrote` and `removed` lines before `fetched from`; their plans print `would write` and `would
  remove` in the same places and change no value;
- after `git remote rename origin fork`, `git remote add origin <url>`, `git fetch origin` and `git remote set-head
  origin --auto`, `tessr system fetch` leaves `git config --get-all remote.origin.fetch` listing the four and
  `remote.fork.fetch` none of them, and the view holds each Ledger of `origin`;
- in a clone that holds no such value, neither adds one;
- a mint, and the fetch `tessr check` makes for an id above the view, change no value.

## AC-289 — tessr fix rewrites every finding that has exactly one rewrite, and --plan prints that diff

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

In a working tree holding one `E-CITE-STALE` with its proven Address, one `E-CITE-PADDED` with no segment, a
`granted` field `E-SHAPE-FIELD`, one `E-CITE-SECTION`, and a Citation of a retired name with a successor:
- `tessr fix --plan` prints a unified diff of the first three rewrites, which `git apply` applies cleanly, then `fix:
  3 planned, 1 not planned (each offers a choice or no rewrite: tessr check lists them)`, exits with the exit code `tessr check`
  gives the tree, and leaves the working tree, the index and every ref byte-unchanged; its `--json` carries
  `fix_plan`, `{"diff", "planned", "not_planned", "rewrites", "shapes"}`;
- `tessr fix` leaves the working tree exactly as `git apply` of that diff leaves it, prints each file it wrote, then
  `fixed: 3 rewritten, 1 left (each offers a choice or no rewrite: tessr check lists them)`, then `next: git add` and
  each file it wrote, each path one shell word, and exits 1; once that line runs, `tessr check --tree staged` gives the
  findings `tessr check` gives the working tree; once the `E-CITE-SECTION` is corrected by hand, `tessr fix` prints
  `fixed: 0 rewritten, 0 left`, no `next:`, and exits 0;
- neither rewrites the retired name, which `tessr fix name` rewrites;
- an `E-CITE-PADDED` with no segment, `ADR-0001` where `ADR-1` is granted, has `next: tessr fix`; in Local mode, one
  whose resembled Entry the Ledger never granted, `ADR-0004`, says the Ledger this clone holds never granted `ADR-4`, has
  `next: correct the number: its entry was never granted, so no fix writes it` and no rewrite, and `tessr fix`
  leaves it, so the next `check` holds no `E-CITE-UNKNOWN`; in a clone of a remote whose view of the Ledger stops
  below that number, the finding says the number stands above the view and may have been granted, its `next:` names
  `tessr system fetch` before `tessr fix`, and under `--fetched` it reads as never granted;
- `tessr fix renumber <from>=<to>` writes what `tessr fix renumber --plan <from>=<to>` prints, and records the move
  the plan names.

## AC-290 — A command writes by default and --plan writes nothing; only ledger reset, ledger purge and setup clear ask for a typed key

In a repository with a remote, for each of `tessr setup detect`, `tessr setup converge`, `tessr fix`, `tessr fix
renumber <from>=<to>`, `tessr fix confirm <address>`, `tessr fix name <old> <new>`, `tessr registry move adr --path
docs/decisions`, `tessr registry migrate adr`, `tessr adopt <path>`, `tessr mint lexicon <name>`, `tessr retire
--name <name>` and `tessr sync`, on a fixture where it has something to write:
- with `--plan` it exits 0, except `tessr fix`, whose `--plan` exits with the code `tessr check` gives the tree
  (AC-289), and the working tree, the index, every branch, every ref of the remote and every ref of
  the clone are byte-unchanged, the clone's view of the remote included (its fetched refs, the default branch's
  remote-tracking ref and its high-water marks), and no `FETCH_HEAD` is written;
- without `--plan`, with no other option added, it makes the write its plan printed;
- `-h` of every command and subcommand names no `--apply` and no `--digest`, except `tessr ledger reset -h`, `tessr
  ledger purge -h`, `tessr ledger restore -h` and `tessr setup clear -h`, the only ones that name `--confirm` and
  `--digest`, and `tessr sync -h`, which names `--digest` and no `--confirm` (AC-454);
- `tessr ledger reset adr` with standard input a pipe is refused `E-RESET-CONFIRM`, `found no name`, writing nothing;
  `tessr ledger reset adr --plan` prints the plan and its digest; `tessr ledger reset adr --confirm adr --digest
  <that digest>` applies it; `tessr ledger purge` does the same with `E-PURGE-CONFIRM`;
- `tessr registry migrate adr` with a document of `adr` modified and unstaged, and again with it staged, is refused
  `E-REWRITE-DIRTY`, exit 1, naming the file, and writes nothing; `tessr registry move adr --path docs/decisions` is
  refused the same way with a file it would move modified, and with `.tessera/registries.toml` modified; with
  `--plan` added, each prints the plan it prints on a clean tree, then that same refusal and its `next:`, exits 1 and
  writes nothing; on a clean
  tree each writes, and `git reset --hard HEAD` afterwards gives a working tree and an index byte-identical to those
  before the run;
- `tessr fix renumber <from>=<to>` with the citing file modified and unstaged writes its rewrite into that file and
  keeps the file's other changes.

A plan says `would`, and a write says what it did. For `tessr fix renumber`,
`tessr fix name`, `tessr registry migrate` and `tessr registry move`, each on a fixture where it rewrites at least one
Citation, name or link:
- with `--plan`, each such line reads `would rewrite <from> -> <to> at <path>:<line>:<column>` (`would rewrite link
  …` for `registry move`), and no line starts `rewrites ` or `rewrote `;
- without it, the same lines read `rewrote …`, and no line holds `would`;
- `tessr registry migrate` prints `would append to .tessera/moves: <line>` with `--plan` and `appended to
  .tessera/moves: <line>` without;
- `tessr fix renumber` prints `would record <from> -> <to>` with `--plan` and `recorded <from> -> <to>` without;
- the plan of each command ends with one line starting `configuration: `, which its write does not print;
- the two outputs of each command are equal once `would rewrite` is read for `rewrote`, `would append` for
  `appended` and `would record` for `recorded`, the plan's `configuration:` line left out, and the `wrote`,
  `staged` and `deleted` lines of the write;
- `tessr sync` and `tessr sync --plan` print their lines as AC-276 writes them.

`tessr adopt <path> --provisional` prints `appended to .tessera/moves: adopt
<path>`, then `wrote .tessera/moves (not committed); tessr sync adopts each in its turn`; with three files, three
`appended` lines in the order given, then that one line; no line of its output starts with `to `.

## AC-291 — The plugin, the extension and the commit hook launch the commands where this surface puts them

In a clone of a repository with one Registry declared:
- `tessr setup agents` writes `.claude/plugins/tessera/.claude-plugin/plugin.json` whose `lspServers.tessera` holds
  `"command":"tessr"` and `"args":["system","lsp"]`, and whose `mcpServers.tessera` holds `"command":"tessr"` and
  `"args":["system","mcp","--client","claude-code"]`, and `.claude/plugins/tessera/hooks/hooks.json` whose
  `UserPromptSubmit` hook runs `tessr` with `["system","hint","--hook","claude-code"]` and whose `SessionStart` hook
  runs it with `["system","hint","--hook","claude-code","--session"]`; each of the three, launched as written in that
  clone, serves: the language server and the MCP server answer `initialize`, and the hint hook exits 0;
- the plugin files committed under `.claude/plugins/tessera/` in Tessera's source repository are byte for byte what
  `tessr setup agents` writes there;
- the VS Code extension starts its language server with the command its `tessera.command` setting names and the
  arguments `["system","lsp"]`, and no file under `editors/` names `tessr lsp`, `tessr mcp` or `tessr hint` but as
  part of `tessr system lsp`, `tessr system mcp` or `tessr system hint`;
- the pre-commit hook `tessr setup hooks` writes is four lines, `#!/bin/sh`, `# Tessera pre-commit hook (tessr
  <version>); edits are replaced.`, the guard AC-463 states and `exec tessr system pre-commit`, and a commit in that
  clone runs it; a hook whose
  second line is `# Tessera pre-commit hook, written by tessr hooks install (tessr 0.1.0); edits are replaced.` is
  replaced by it, and a hook whose second line does not begin `# Tessera pre-commit hook` and that runs no gate line
  is kept byte-unchanged, listed under `foreign` with its `notice[hook]`, the install exiting 0;
- the block `tessr setup agents` writes into `AGENTS.md`, `CLAUDE.md` and `llms.txt` opens with the line `<!--
  tessera:begin (generated by tessr; edits inside are replaced) -->`; in a file holding a block opened by `<!--
  tessera:begin (generated by tessr init --agents; edits inside are replaced) -->`, it replaces that block, and the
  file then holds one block;
- the notices `tessr system lsp` and `tessr system mcp` print when started on a terminal begin `tessr system lsp:` and
  `tessr system mcp:`, and the lines either door writes to its log carry the door's name, `lsp` or `mcp`, with no
  `system`;
- the GitHub Action's `ledgers` step runs `tessr system fetch`, its `judge` step `tessr check --tree <tree>
  --fetched`, and its `stop` step `tessr system engine stop`; on a fixture repository holding one Citation to
  nowhere, the Action's job fails with that finding, and on one holding none, it passes.

## AC-292 — A configuration declares names through the Global registry alone, and brief resolves an argument as an address or a name

On a fixture whose configuration is at the schema this build reads and declares a directory Registry `adr` (one Entry
`ADR-1`, titled "Ledger refs") and a Global registry under the default key `global` declaring the name `Ledger`:
- a working-tree configuration adding `lexicon = "adr"` under `[project]` makes `tessr setup validate --worktree` exit
  1 with one `E-CONFIG-SCHEMA` located at `project.lexicon`, and no other finding;
- a configuration stating `schema = 9` gets exactly one error, at its `schema` key, its `next:` setting the schema
  this build reads;
- `tessr brief ADR-1` and `tessr brief Ledger` each exit 0, the second's `--json` `resolved.by` `"name"`; no brief's
  `--json` holds the keys `coverage.term`, `coverage.mentions` or `resolved.earlier`, and no brief's text holds the
  lines `resolved: term`, `earlier entries of this term` or `undeclared mentions of`;
- the MCP door's `brief` tool refuses `list` set to `coverage.mentions` as it refuses any value outside its enum;
- with `[global]` removed, `tessr brief Widget`, a word `tessr explain` does not define, exits 1 with `E-BRIEF-TERM`,
  its message `the argument is not an address of a declared prefix, and the project declares no global registry` and
  its `next:` `brief an address, or declare a [global] table in .tessera/registries.toml`; `tessr brief Ledger`, a
  word the shipped words file defines, is refused with the same code and message, and its `next:` is `tessr explain
  Ledger` (AC-419);
- `tessr registry migrate adr --plan` on a configuration whose only Registry is a text-keyed File registry of table
  rows refuses as for any other File registry without a migration, and no code path of `registry migrate` writes a
  `[global]` table;
- no error code `E-CHECK-CONVERT` is declared or raised, and `check`'s `configuration:` line has no `(converts …)` and
  no `(reverts the conversion of …)` form.

## AC-293 — Did you mean, a name: a term refusal suggests near names of the Global registry, and its next line names their brief before the mint

On a fixture declaring a Global registry under the default key `global`, prefix `NAME`, whose rows declare `Ledger` (`NAME-1`),
`Floor` (`NAME-2`) and `Door` (`NAME-3`, alias `Doors`), and a directory Registry `adr` with `ADR-4` titled `Ledger
refs`:
- `tessr brief Ledgerz` exits 1 with `E-BRIEF-TERM`; its text holds, before `next:`, the line `  did you mean: tessr
  brief Ledger` and then `  next: tessr brief Ledger`, the brief the reader meant and never a mint: a Global
  entry is suggested by its name, never by its number; its `--json` diagnostic carries `suggestions` `[{"argument":
  "Ledgerz", "address": "NAME-1", "title": "Ledger", "why": "distance 1", "name": "Ledger"}]` and that `next`;
- `tessr brief Dooors` suggests `Door` once, by its nearest name (`Doors`, distance 1);
- `tessr brief ledger-refs` suggests `ADR-4` first (`why` `title`), then `Ledger` (`why` `tokens`), and its `next:` is
  `run the did you mean line that names what you meant`;
- `tessr brief adr-4` suggests `ADR-4` first, `why` `case`;
- `tessr brief Postgresql`, with no candidate, prints no `did you mean:` line and its `next:` is `list the
  declared names: tessr status global`; no `next:` of `E-BRIEF-TERM` holds `tessr mint`;
- with `NAME-2` retired, `tessr brief Floorz` suggests `Floor` labelled as a retired number is, and its `next:` is
  `tessr brief Floor`, and `tessr brief Floor` answers that retired
  Entry;
- `tessr brief x` suggests nothing;
- no suggestion is ever resolved: the exit is 1, no `== text ==` section is printed, and the output holds no byte of a
  suggested node but its Address and title, or a Global entry's name;
- the Prompt hint given `what does "Ledgerz" hold?` names "Ledger"'s Entry in its near class, `for "Ledgerz"`, as
  `Ledger` in its text and `NAME-1` as its `address` in `--json`.

The suggestions are byte-identical under every supported Python release, in two clones at different absolute
paths, and after deleting the Derived index.

## AC-294 — check --changed judges an entry's shape only when its path changed, with the full check's findings, and a tightening read from the tree as a full check

On a fixture with a directory Registry `adr` and a File registry `tasks` of heading rows, each declaring a shape
with a required field, where `ADR-1`, `ADR-2`, `JOB-1` and `JOB-2` each lack the field on the default branch's
commit:
- a staged commit editing `ADR-2`'s file alone: `check --tree staged --changed` reports the shape finding of `ADR-2`
  and none of `ADR-1`, `JOB-1` or `JOB-2`, byte for byte the full check's findings located in `ADR-2`'s file; it
  reads the bytes of no other Entry of `adr` and of no row of `tasks` (counted through the tree's reads);
- a staged commit adding a line to `JOB-2`'s row: it reports the findings of `JOB-1` and `JOB-2`, the file's
  every row, as the full check locates them in that file;
- under `enforce = "new"` with `ADR-1` grandfathered, a staged commit editing `ADR-1` reports nothing for it, and a
  staged commit editing only a file outside every Registry reads no grandfathering history;
- with a shape held on a branch (an edit that loosens it), `notice[shape]` lists the same entries whatever the
  commit changes;
- a staged commit that only adds a required field to `adr`'s shape, the tightening read from the tree: `check --tree
  staged --changed` exits 1 with the shape findings of every Entry of `adr` that lacks the field, byte for byte the
  full check's, and its stamp's `configuration:` line under `--verbose` ends `; tightened by the staged tree:
  registries.adr.shape`;
  the same holds for `check_links = false` removed and for a pattern removed from `citations.history`, each with the
  full check's findings;
- a staged commit adding `docs/adr/a:b.md`: `check --tree staged --changed` reports its `E-FORM-PORTABLE`, located at
  `docs/adr/a:b.md`, as the full check does;
- over AC-74's scripted sequence of 30 edits, `check --changed`'s errors equal the full check's restricted, byte for
  byte.

## AC-295 — The Derived index holds the records of one build, under its build digest, and the engine prunes the rest without changing an answer

On a fixture clone with an engine:
- every record lies under `$GIT_DIR/tessera/index/<digest>/<kind>/`, `<digest>` the 64 hex digits of the build
  digest `tessr system engine status` names by its first 12; no record key holds a field `engine` or a field naming
  a record version, no value of a key writes a version (a node table's form, a row table's Row form), and no `FORMAT`
  file is written;
- with directories `index/0000…0000/nodes/` (another build) and `index/nodes/` (a flat layout) planted, an engine
  start leaves, once its background deletion ends, only `index/<digest>/` under `index/`, and its first request
  answers before that deletion ends;
- with records of the current build whose modification times are set 31 days back and no `PRUNED` file, an engine
  start deletes them once its pass ends and writes `index/<digest>/PRUNED`; a record set 29 days back stays; a second
  engine start within 24 hours of `PRUNED`'s time deletes nothing of the current build;
- a record read from disk by a request (a miss of the record cache) has its modification time set to the read's
  time; a view that writes nothing (`tessr ledger reset --plan`) changes no modification time under `index/`;
- every `status`, `resolve`, `check` and `brief` answer is byte-identical before and after each deletion above, and
  when a record is deleted while a request that reads it runs;
- a change of one byte in a module of the package gives another digest and a cold index: the next `check` writes its
  records under the new digest's directory.

## AC-296 — tessr setup agents writes the [mcp] table the project has not written, and its next line commits what it wrote

On a fixture cloned from a remote `origin`, default branch `main`, whose default branch's configuration declares
`adr` and no `[mcp]` table, run on `main` with a clean working tree:
- `tessr setup agents`, with standard input a pipe and no question to ask, appends `\n[mcp]\nclients =
  ["claude-code"]\n` to `.tessera/registries.toml`, every earlier
  byte unchanged, prints `wrote .tessera/registries.toml` as its last file line, then the plugin's load lines, then
  `[mcp] admits claude-code once this commit lands on main`, and last `next: git add AGENTS.md llms.txt
  .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md
  .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md
  .claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json .tessera/registries.toml
  && git commit -m "Set up Tessera for agents" && git push origin main` (the paths in the order printed); its
  `--json` holds `"mcp": "written"` and that command as `"next"`, and no `mcp_table`;
- running the `next:` command, then `tessr system mcp --client claude-code` and an MCP `resolve` of `ADR-1`, answers
  the address;
- run again before that commit is made, it prints every file `unchanged` and the same `next:`; once the commit is made
  and not pushed, its `next:` is `git push origin main`; once it is pushed, it prints every file `unchanged`, no
  `[mcp]` line and no `next:`, `"next": null`, `"mcp": "declared"`;
- with the `[mcp]` table it appended still uncommitted and a Registry `notes` then declared in the working tree's
  configuration, its `next:` names every file but `.tessera/registries.toml`;
- with `[mcp] clients = ["other"]` on `main`, it leaves `.tessera/registries.toml` byte-unchanged, prints `[mcp] does
  not list claude-code: the plugin's MCP server is refused until mcp.clients lists it`, `"mcp": "withheld"`;
- with a Registry `notes` declared in the working tree and not on `main`, it leaves the file byte-unchanged and prints
  `[mcp] not written: .tessera/registries.toml differs from main; run tessr setup agents again once that change
  lands`, `"mcp": "deferred"`;
- on a branch `feature`, its `next:` is `git add <paths> && git commit -m "Set up Tessera for agents"; land that
  commit on main (merge or pull request)`; in Local mode on `main`, `git add <paths> && git commit -m "Set up Tessera
  for agents"`; in Local mode on `feature`, the landing reads `(merge or cherry-pick)`;
- no output of the command holds the line `add this table to .tessera/registries.toml on the default branch`.

Where the repository holds no `CLAUDE.md` at the first setup, `tessr setup agents` creates one that imports
`AGENTS.md`, printed and named in the `next:` after `AGENTS.md`, and prints the line that an agent should draft before
its `next:`, as AC-480 states.

## AC-297 — The agents block teaches minting, citing, checking and following next lines, and the tessera skill is the how-to, described by the declared registries

On a fixture declaring `adr` (title "Architecture decision records") and `design-notes` (title "Design notes"), no
Global registry, `tessr setup agents` writes:
- in `AGENTS.md`, between the markers, after the heading and the intro line, exactly the twelve rules of the
  decision, in order, the last four AC-480's on drafting, then the table; with a Global registry declared, its rule stands second;
- in `.claude/skills/tessera/SKILL.md`, the front matter's `description` the double-quoted YAML scalar `"Create,
  cite and check this repository's numbered documents (Architecture decision records, Design notes) through tessr.
  Use whenever a new entry is needed, before citing an id, and when a tessr command refuses."`, then the body of the
  decision, then the table; the body holds no line of the block's rules, byte for byte;
- with the title of `design-notes` holding `: `, ` #`, a double quote and a backslash, a YAML parser reads the front
  matter as the skill's `name`, `license` and a `description` naming that title byte for byte;
- with a Global registry `lexicon` titled "Names" declared, the description's list ends `, Names`, and the body holds
  the section `## Declare a name`;
- with 60 registries whose titles are 30 characters each, the `description` line is at most 1 024 characters and
  its list ends `, …)`;
- `claude plugin validate --strict` passes on `.claude/plugins/tessera` and `.claude/plugins`, as before;
- `tessr check` on the fixture after the run exits 0: no rule or line of the skill cites an id.

The `tessera` skill holds its section "Draft", as AC-480 states.

## AC-298 — check prints its verdict as the first line of its standard output, with the count of findings and of files

On a fixture with a directory Registry `adr`:
- a clean tree: `tessr check` exits 0 and the first line of its standard output is `✓ 0 findings`, followed by the
  stamp;
- one unknown id in `docs/a.md`: exit 1, first line `1 finding in 1 file`; three findings in two files: `3 findings
  in 2 files`; the line is written before any finding reaches standard error, so under a pseudo-terminal that merges
  both streams it is the first line;
- a finding located in no file counts no file: `E-CHECK-LEDGER` at `refs/tessera/alloc/adr` under `--fetched`, exit
  2, first line `cannot judge: 1 finding`; `E-CHECK-SHALLOW` in a shallow clone, exit 2, first line `cannot judge: 1
  finding`; a finding that states no path is counted by its location: `E-CONVERGE-PREFIX` at
  `registries.decisions.prefix`, exit 1, first line `1 finding in 1 file`;
- every finding ignored by the ignore list: exit 0, first line `✓ 0 findings`, then the `ignored[…]` lines;
- `--json` is byte-identical to the build before this criterion; `tessr fix --plan` prints no verdict line;
- the commit hook, on a refused commit, prints the verdict as its first line.

No tick, and no exit 0, over a finding a commit refuses. On the same fixture:

- an Unregistered file in `docs/adr`, untracked, and no other defect: `tessr check` exits 1, its first line `1
  unfinished finding in 1 file, which a commit refuses (1 untracked file checked)`, the finding printed as its notice;
  `--json` holds `"exit": 1`, an empty `errors` and the finding under `unfinished`; `tessr check --tree staged` of the
  same bytes staged exits 1 with `1 finding in 1 file`;
- three Unfinished findings in two tracked files: exit 1, `3 unfinished findings in 2 files, which a commit refuses`;
- one unknown id beside them: exit 1, `1 finding in 1 file (3 unfinished findings, which a commit refuses)`;
- over a seeded sequence of 50 edits of the working tree, whenever `tessr check` exits 0 its first line starts `✓ 0
  findings`, and `git add -A` then `git commit` of that tree passes the commit hook;
- with `policy.adopt_on_commit` set on the Default branch and the Unregistered file alone: `tessr check` exits 0, its
  first line `✓ 0 findings (1 untracked file checked)`; it prints `tessr: notice[adopt]: the commit hook adopts 1
  candidate of this tree (policy.adopt_on_commit)` and no Unfinished notice, and the commit then passes and prints its
  `adopted` line;
- `tessr check --tree staged`, `--tree default` and `--tree <commit>` print neither line on any fixture, and their exits
  are unchanged.

## AC-299 — tessr init without a preset drafts the registries it recognises by name, reports the numbered folders it does not, and drafts adr at docs/adr only where no folder holds documents

- In a repository holding `docs/adr/0001-use-postgres.md` and `docs/wip/WIP-1.md`, `tessr init --defaults` drafts exactly
  `[registries.adr]` and `[registries.wip]` and no other Registry, and prints a `drafted` line for each.
- In a repository whose tracked files hold `technical_docs/adr/001-a.md`, `technical_docs/adr/002-b.md`,
  `technical_docs/adr/README.md`, `technical_docs/design_notes/DN-021-c.md` and `technical_docs/design_notes/DN-102-d.md`,
  `tessr init --defaults` drafts exactly `[registries.adr]` at `technical_docs/adr` (prefix `ADR`, `file_name =
  "{n:03}-{title}.md"`, `exclude = ["README.md"]`) and `[registries.design-notes]` at `technical_docs/design_notes`
  (prefix `DN`, title `Design notes`, `file_name = "{PREFIX}-{n:03}-{title}.md"`), prints `drafted adr at
  technical_docs/adr: 2 files, {n:03}-{title}.md` and `drafted design-notes at
  technical_docs/design_notes: 2 files, {PREFIX}-{n:03}-{title}.md`, their documents holding no link, writes nothing at `docs/adr`,
  and its second run, after the `next:` line, creates no folder `docs/adr`.
- In the same repository, a folder `technical_docs/change_requests` holding `CR-1-a.md` and `CR-2-b.md` is not
  declared, and `init` prints `not declared: technical_docs/change_requests holds 2 numbered documents: tessr setup
  declare technical_docs/change_requests --key change-requests --prefix CR`; a folder `technical_docs/studies` holding
  `001-a.md` and `002-b.md` prints `not declared: technical_docs/studies holds 2 numbered documents: tessr setup
  declare technical_docs/studies --key studies --prefix <PREFIX>`; `--json` gives each `"declared": false`,
  `"reason": "numbered"` and `"command"`, that command. A folder holding one numbered file, and every path with a
  component starting with `.`, such as `.claude/notes/DN-1-x.md`, give no line.
- In a repository whose root holds `adr-001-use-adrs.md`, `adr-002-cache.md`, `README.md` and `guide.txt`, and no folder
  of documents, `tessr init --defaults` drafts `adr` at the root where they stand (AC-465), `path = "."` with
  `candidates = "named"` and `file_name = "adr-{n:03}-{title}.md"`, and prints `drafted: adr at the repository root: 2
  numbered documents named by adr-{n:03}-{title}.md; the root's other markdown files are not candidates, links not
  judged`, and no `docs/adr`; its `next:` run as printed exits 0 and ends `next: tessr setup agents`, and `ADR-1` and
  `ADR-2` resolve to `adr-001-use-adrs.md` and `adr-002-cache.md`, no file moved. With `rfc-001-c.md` and `rfc-002-d.md`
  beside them, the root holding two prefixes, `tessr init --defaults` writes no file, prints for each prefix `not
  declared: the repository root holds 2 numbered documents (<PREFIX>), and one folder holds one Registry, beside another
  prefix's records; move them into a folder and declare it:` and its move, `mkdir -p docs/adr && git mv
  adr-001-use-adrs.md adr-002-cache.md docs/adr/ && tessr setup declare docs/adr` for `ADR`, and exits 1 with
  `E-INIT-EMPTY`, its `next:` the two moves, `;`-separated; `init --plan` prints the same lines first and holds each
  move in a comment, with no table. With `0001-a.md` and `0002-b.md` at the root instead, their names stating no
  prefix, and no folder of documents, `tessr init --defaults` writes no file, prints `not declared: . holds 2 numbered
  documents: tessr setup declare . --key <key> --prefix <PREFIX>`, and exits 1 with `E-INIT-EMPTY`, its `next:`
  `choose the key and the prefix of these records: tessr setup declare . --key <key> --prefix <PREFIX>`.
- In a repository whose only markdown file is `README.md` at its root, `tessr init --defaults` drafts exactly `[registries.adr]`,
  prefix `ADR`, title `Architecture decision records`, path `docs/adr`, and prints `drafted adr at docs/adr: 0 files,
  {PREFIX}-{n}.md`.
- In a repository holding `guide/intro.md` and `technical_docs/studies/001-a.md` and `002-b.md`, no folder of which is
  recognised, `tessr init --defaults` writes no file, prints `not declared: technical_docs/studies holds 2 numbered documents:
  tessr setup declare technical_docs/studies --key studies --prefix <PREFIX>`, and exits 1 with `tessr:
  error[E-INIT-EMPTY]: .tessera/registries.toml: init recognises none of your folders of documents, and declares no
  registry at a folder that does not exist beside them; expected a folder it recognises, found 2 folders of documents,
  none recognised.` and `  next: if your documents are in a folder, as a not declared: line above names it: tessr
  setup declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr`. Its last command, `mkdir -p docs/adr && tessr setup declare docs/adr`, run as one shell command,
  exits 0 and writes `.tessera/registries.toml` holding the `[project]` and `[allocator]` tables the draft writes and
  `[registries.adr]`, prefix `ADR`, title `Architecture decision records`, path `docs/adr`, with no `check_links` line.
  The same repository with `technical_docs/adr/001-x.md` added drafts `adr` there, prints the `studies` line, exits 0,
  and drafts nothing at `docs/adr`.
- In a repository holding `handbook/onboarding/welcome.md`, `notes/weekly.md`, `specs/payments.md` and `README.md`,
  no folder numbered or recognised, `tessr init --plan` exits 0, writes nothing, and prints its questions, the last
  `3 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]`,
  then `would write nothing: no registry declared` and `next: if your documents are in a folder: tessr setup declare
  <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr`; `tessr init
  --defaults` writes nothing and exits 1 with `E-INIT-EMPTY`, that same `next:`, whose last command, run as one shell
  command, exits 0 and declares `adr` at `docs/adr`.
- Following that refusal's last command, with a remote `origin` and `main` checked out, in a clone with no hook, the
  declaration's `next:` reads `git add
  .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/adr
  --plan; then, once adopted: tessr init`; its command lines run in turn, the plan's own last line between them, each
  exits 0, `.git/hooks/pre-commit` and `.git/hooks/pre-merge-commit` hold
  Tessera's scripts, and its last line is `next: tessr setup agents`. That declaration, which creates the
  configuration file, writes both hooks, and its `next:` still ends `&& tessr adopt docs/adr --plan; then, once
  adopted: tessr init`, since the default branch holds no configuration (AC-421); once the configuration has landed, a
  further declaration's `next:` ends `&& tessr adopt <path> --plan` in a clone whose hook Tessera wrote, and `&& tessr
  adopt <path> --plan; then, once adopted: tessr init` in a clone with no hook.
- In a repository made by `git init` with no commit and no remote, holding untracked `technical_docs/adr/001-a.md`,
  `technical_docs/adr/002-b.md` and `notes/todo.md`, and `build/adr/001-x.md` ignored by `.gitignore`'s `build/`,
  `tessr init --defaults` before any `git add` drafts `adr` at `technical_docs/adr`, prints `drafted adr at technical_docs/adr: 2
  files, {n:03}-{title}.md`, drafts nothing at `docs/adr` or `build/adr`, and prints `next: git add
  .tessera technical_docs/adr && git commit -m "Declare Tessera registries" && tessr init`; run as printed, it exits 0
  and the Ledger of `adr` adopts `ADR-1` and `ADR-2`; `notes/todo.md` stays untracked; a repository whose only
  documents are ignored gets `adr` at `docs/adr`, as one holding no folder of documents.
- `tessr init --defaults --preset decisions` in a repository holding no recognised folder drafts `adr` and `design-notes` and prints `drafted
  design-notes at docs/design-notes: 0 files, {PREFIX}-{n}.md` and the `adr` line; `--json`'s `proposals` holds one
  item per drafted Registry, `"files": []` for each of these.
- A folder `technical_docs/history/adr-v1` holding `041-a.md` and `042-b.md`, titled `# ADR-41 — A` and `# ADR-42 — B`,
  beside the drafted `adr`, gets, under `tessr init --defaults`, `excluded: technical_docs/history/adr-v1 holds 2
  numbered documents titled under ADR, the prefix of adr at technical_docs/adr: "technical_docs/history/adr-v1/**" is
  in citations.exclude`, under `--plan` the same with `would exclude:`, and no line advising the exclusion; it names no
  `tessr setup declare`, and the draft `tessr init --defaults` writes holds `[citations]` with `exclude = ["technical_docs/history/adr-v1/**"]`, that question's
  default; titled `# ADR 0041: A` and `# ADR 0042 — B` instead, or `# ADR-0041 A`, it gets the same line;
  titled `# Old 41 — A`, `# Adr 41: A` or `# The ADR 41 review`, the folder gets the `tessr setup declare` line of any
  numbered folder.
- In every case, every `[registries.<key>]` table the draft writes has its `drafted` line before the `next:` line.
- In a repository with no commit whose only document is `notes/a.md`, after `init`'s
  `E-INIT-EMPTY`, `tessr setup declare notes --prefix NOTE` prints a `next:` whose `git add` names
  `.tessera/registries.toml` then `notes`; run as printed, it exits 0, the Ledger of `notes` binds `NOTE-1` to
  `notes/a.md`, and `git ls-files` lists `notes/a.md`. With history, a declared folder holding an untracked document
  is named the same way.

## AC-300 — On a terminal, check's verdict, next lines, status and help are coloured, and stripping the colour gives the plain bytes

Under a pseudo-terminal for both streams, `NO_COLOR` unset, `TERM=xterm-256color`:
- a passing `tessr check` prints `ESC[32m`, `✓ 0 findings`, then `ESC[0m` as its first line, and a failing one
  its verdict between `ESC[31m` and `ESC[0m`;
- every `next:` line, on either stream, prints `next: ` then `ESC[1m`, the rest of the line, then `ESC[0m`;
- `tessr status` prints its header row between `ESC[1m` and `ESC[0m`, and each Registry key in the key column between
  `ESC[36m` and `ESC[0m`, the columns aligned as in the plain output;
- `tessr help` prints `Start a repository:`, `Every day:` and `Now and then:` each between `ESC[1m` and `ESC[0m`, and
  each command name at the start of its line between `ESC[36m` and `ESC[0m`; `tessr fix -h` colours its headings and
  its action names the same way;
- the labels `notice[<kind>]` and `error[<CODE>]` and the typed-key line keep their colours;
- removing every escape sequence from each output gives its bytes under `--color=never`, and `tessr help` in a pipe
  prints the fixed help text, byte for byte;
- no escape byte is printed under `NO_COLOR=1`, `TERM=dumb`, `--color=never`, `--json`, either stream a pipe or a
  file for that stream, by `tessr system hint --hook`, `tessr system lsp` or `tessr system mcp`; `--color=always`
  colours as the pseudo-terminal run does;
- `tessr system pre-commit`, its refusals included, prints its output coloured as `check` colours the same lines when
  both its streams are pseudo-terminals, and with either stream a pipe or a file prints no escape byte, the bytes it
  printed before it coloured anything;
- every command's `-h` describes `--color <when>` as `colour the text output: auto (default: on a terminal), always,
  never`.

## AC-301 — tessr --version prints the version and the build, and needs no repository

- `tessr --version` prints one line, `tessr <version>, build <12 hex>`, exits 0, the version and the 12 hex digits
  those `tessr system engine status` prints in the same installation;
- it answers the same outside every git working tree, starts no engine (no `engine.json` written) and spawns no git
  process;
- `tessr --version --json` and `tessr --version status` are refused `E-CLI-USAGE`, exit 1, `--version takes nothing
  else`; `tessr -V` and `tessr version` are refused as unknown words.

## AC-302 — tessr mint given a registry's prefix or its key in another case refuses with the whole command under the key

On a fixture declaring `adr` (prefix `ADR`), `design-notes` (prefix `DN`) and a Global registry `lexicon` (prefix
`TERM`):
- `tessr mint ADR "Use PostgreSQL"` exits 1, `E-MINT-REGISTRY`, its `next:` `ADR is the prefix of registry adr: tessr
  mint adr "Use PostgreSQL"`, and grants nothing;
- `tessr mint Adr "Use PostgreSQL" --provisional` gives `Adr is registry adr written in another case: tessr mint adr
  "Use PostgreSQL" --provisional`;
- `tessr mint TERM "Cache" --alias Caches --plan` gives `TERM is the prefix of registry lexicon: tessr mint lexicon
  "Cache" --alias Caches --plan`;
- `tessr mint XYZ "Use PostgreSQL"` keeps the `next:` of today's refusal;
- on a fixture where one Registry's key equals another's prefix under case folding (a Registry keyed `dn`, and
  `design-notes` whose prefix is `DN`), `tessr mint Dn "x"` keeps today's `next:`, since two registries match.

## AC-303 — In a clone with no pre-commit hook, the commands that write what a commit carries name tessr setup hooks, and the reads name it on a terminal only

On a fresh clone of an initialised repository, its configuration and ledgers on the remote, no hook installed:
- under a pseudo-terminal, `tessr status`, `tessr check`, `tessr sync --plan`, `tessr mint adr "x"`, `tessr brief
  ADR-1` and `tessr resolve ADR-1` each print, after their output, on standard error, exactly `tessr: notice[hook]:
  this clone has no pre-commit hook: its commits are not checked` and `  next: tessr setup hooks`, and exit as without
  them;
- with standard error a pipe, `tessr mint adr "x"`, `tessr sync`, `tessr adopt <path>`, `tessr relink <id> <path>`,
  `tessr fix`, `tessr setup agents`, `tessr registry move adr --path docs/decisions` and `tessr registry migrate adr`,
  each on a fixture where it writes, print the same two lines; `tessr status`, `tessr check`, `tessr brief ADR-1`,
  `tessr resolve ADR-1` and every `--plan` print nothing of it;
- their standard output is byte-identical to the same command's in a clone with the hook;
- none prints it under `--json`, for `check --tree staged`, or for a refused command;
- `tessr setup hooks`, run as the `next:` prints it, installs the hooks, after which no command prints it; with any
  file at `git rev-parse --git-path hooks/pre-commit`, a hook manager's included, none prints it.

## AC-304 — In remote mode the configuration names no default branch and every verb reads the remote's HEAD, and in Local mode it names one

On a fixture cloned from a remote `origin` whose HEAD is `main`, its configuration at schema 11:
- a working tree whose configuration adds `default_branch = "main"` under `[project]`: `tessr setup validate
  --worktree` exits 1 with one `E-CONFIG-SCHEMA` located at `project.default_branch`, its `next:` `remove
  project.default_branch from [project]: in remote mode the default branch is the branch refs/remotes/origin/HEAD
  names`;
- with `allocator.remote = ""` and no `project.default_branch`, it exits 1 with one `E-CONFIG-SCHEMA` at `project`,
  naming `default_branch` as required;
- after the remote's HEAD is moved to `trunk`, which holds the same configuration, and `git remote set-head origin
  --auto`, `tessr status` prints `configuration: default branch at <trunk's first 12 hex>`, with no change to any
  configuration;
- with `refs/remotes/origin/HEAD` deleted, every command that reads the Desired state refuses `E-CONFIG-SOURCE` at
  `refs/remotes/origin/HEAD`, with the `next:` it has today;
- `tessr init --defaults` in a fresh repository with that remote writes no `default_branch` key and prints `default branch:
  main`; in Local mode it writes `default_branch` as the branch checked out;
- no command refuses `E-CONFIG-SOURCE` located at `.tessera/registries.toml#project.default_branch`.

## AC-305 — tessr retire fetches the default branch first and refuses a bare retire of an entry it binds unless given --force, and no next line offers a bare retire of an entry the default branch binds

On a fixture cloned from a remote `origin` whose `main` binds `ADR-3` at `docs/adr/ADR-3.md` and `ADR-7`, with a
second clone of it one commit behind `origin/main`, the commit it lacks adding `docs/adr/ADR-3.md`:
- `tessr retire ADR-3` exits 1 and prints exactly `tessr: error[E-RETIRE-BOUND]: ADR-3: origin/main binds ADR-3 at
  docs/adr/ADR-3.md, and a retirement ends it for every reader; expected a successor named with --by, or --force to
  withdraw it, found neither.` and `  next: if ADR-3 is superseded: tessr retire ADR-3 --by <its successor>; if it
  is withdrawn for good: tessr retire ADR-3 --force`; the Ledger gains no commit; with `--plan` added, the refusal
  is the same, each command of its `next:` ending `--plan`;
- `tessr retire ADR-3 --by ADR-7`, with no `--force`, prints `ADR-3	retired	(superseded by ADR-7)` and writes one
  Ledger commit; with `--force` added, the output and the Ledger commit are the same;
- `tessr retire ADR-3 --force` prints `ADR-3	retired` and writes one Ledger commit;
- `tessr retire ADR-3 --by ADR-9`, `ADR-9` minted on a branch that has not landed, is refused `E-RETIRE-BY`, with or
  without `--force`, and writes nothing;
- in the clone behind, `tessr retire ADR-3 --reason obsolete` fetches `main` before it judges, and is refused
  `E-RETIRE-BOUND`, its `next:` `if ADR-3 is superseded: tessr retire ADR-3 --by <its successor> --reason obsolete;
  if it is withdrawn for good: tessr retire ADR-3 --reason obsolete --force`;
- an Entry pending on `main`, minted on a branch that never merged, and an Entry `main` holds unbound, are each
  retired bare, without `--force`; with `--force`, the output is the same;
- `tessr retire --name "Ledger" --force` is refused `E-CLI-USAGE`, exit 1;
- in Local mode, the refusal names `main` in place of `origin/main`; on a File registry `tasks`, a row `main` binds
  reads `at docs/tasks.md#JOB-4`;
- on a branch that deletes `docs/adr/ADR-3.md`, `check --tree staged` refuses `E-ENTRY-UNBOUND` with the `next:`
  `origin/main binds ADR-3 at docs/adr/ADR-3.md: git checkout origin/main -- docs/adr/ADR-3.md; to bind it to another
  file: tessr relink ADR-3 <its file>; to end it, drafted, if it is superseded: tessr retire ADR-3 --by <its
  successor>; if it is withdrawn for good: tessr retire ADR-3 --force`, each retirement drafted, a line the branch
  carries for review; on a branch that deletes the declaring row of a Global entry `main` declares, the
  `next:` is the restore of that row alone; no `next:` of `check`, `resolve` or `brief` in either clone names a bare
  `tessr retire`, with neither `--by` nor `--force`, for an Entry `origin/main` binds.

## AC-306 — A request reads git objects through at most one git cat-file --batch per replace view, started at its first read and ended with it

On a fixture made by `tessr init --defaults --preset decisions` in a clone of a bare `origin` whose HEAD names its branch, the
configuration pushed, `ADR-1` and `ADR-2` minted and pushed, and a second clone of that `origin` with its Ledgers
fetched, every git process the engine starts while it serves a request counted with its arguments and its standard
input:
- `check --tree worktree`, `check --tree worktree --changed`, `check --tree staged`, `check --tree staged --changed`
  with one line appended to `docs/adr/ADR-1.md` and staged, `brief ADR-1`, `resolve ADR-1` and `status`, each served
  twice, the first time with the Derived index deleted, and `tessr system pre-commit` with that edit staged and
  `GIT_INDEX_FILE` set to the clone's index by absolute path:
  - each starts at most one `git cat-file --batch` without `--no-replace-objects` and at most one with it;
  - none starts `git cat-file` in any other mode (`--batch-check`, `-e`, `-t`, `-p`, or a type name), nor
    `git rev-parse` of a revision that begins with a full object id;
  - every line written to a `git cat-file --batch` begins with a full object id;
  - when the answer reaches the client, every git process started for the request has exited, its descendants
    included;
- `tessr system engine status` starts no `git cat-file`;
- the seven requests of the first item sent at once, the engine warm, start at most 14 `git cat-file --batch`, and
  none is running once every answer has been received.
## AC-307 — A batch read that fails, stops early or answers out of protocol makes the request answer E-GIT, never an answer

On the fixture AC-306 describes, the engine warm, with a `git` first on the engine's PATH that runs the real git for
every invocation except `cat-file --batch`, which it relays to the real git and alters as each case says, each request
of AC-306's first item, and `tessr mint adr "x"`, sent from the CLI door:
- the relay answers the first k questions, then writes `fatal: injected` to standard error and exits 128, for k the
  first question of the request's first exchange with it, then of its last, an exchange being the questions one read
  writes before it reads their answers: the request answers `E-GIT`, exit 2, located at `git cat-file`, its `found`
  quoting `fatal: injected`; its standard output holds no verdict, no brief, no resolution and no status, and its JSON
  no field besides the error's;
- the relay stops halfway through an object's bytes: the same;
- the relay answers one question with a header that is neither `<id> <type> <size>`, `<question> missing` nor
  `<question> ambiguous`: the same, `found` naming that header;
- the relay answers every question, then exits 1 once its input is closed: the same;
- the relay answers every question, then does not exit once its input is closed: the request answers `E-GIT`, and
  when it does, neither the relay nor any process it started is running;
- for `tessr mint adr "x"`, `found` names the phase, while or after the side effect ran, and `next:` is to read the
  state before sending it again; after a failure in the phase after, `tessr status` shows the grant the mint made;
- no case answers exit 0 or 1, and after each case the same request with the real git answers exactly what it
  answers on a freshly started engine.

That every other k fails its request the same way is the reader's own: in one request of two exchanges, of three
objects then two, each exchange's failure caught by its caller, with the same relay at every k from 0 to 4, the
exchange holding question k is the first to raise, its failure the request's, quoting `fatal: injected` and replacing
the request's answer; no question of a later exchange is written to the relay, and no process is left running.
## AC-308 — A question that one line of git cat-file --batch cannot carry is read outside the batch, and the batch's later answers stay aligned

In a repository whose commit `C` holds a file `a` with the bytes `plain` and a line feed, a file whose name is `a`
followed by a carriage return with the bytes `cr` and a line feed, and a file whose name is `b`, a line feed, `c`
with the bytes `lf` and a line feed, the object reads of one engine request:
- asked `C:a` followed by a carriage return, `C:b` line feed `c`, `C:a` and `C:a` again, in that order and in one
  call, answer `cr`, `lf`, `plain` and `plain`, each with its line feed; asked in four calls in that order, the same;
- write no line naming either of the first two files to the request's `git cat-file --batch`.
## AC-309 — Each request kind starts no more git processes than its bound on the decisions fixture

On the fixture AC-306 describes, with one line appended to `docs/adr/ADR-1.md` and staged, each request served a
second time, the Derived index warm, starts at most this many git processes, every process the engine starts while it
serves the request counted:

| Request | At most |
|---|---|
| `check --tree worktree` | 17 |
| `check --tree worktree --changed` | 19 |
| `check --tree staged` | 19 |
| `check --tree staged --changed` | 20 |
| `brief ADR-1` | 16 |
| `resolve ADR-1` | 14 |
| `status` | 15 |

## AC-310 — Importing the CLI, and every command that ends before an engine request, loads only the CLI's own modules

Importing `tessr.doors.cli`, and running `tessr --version`, `tessr help`, `tessr help <command>` and a command line
refused before any request, loads of the package exactly `tessr`, `tessr.doors`, `tessr.doors.cli`, `tessr.foundation`
and its `errors`, `gitio`, `runtime` and `wire`. A command that reaches the engine (`tessr check`, `tessr status`) loads
those and the client's: `tessr.doors.client`, `tessr.foundation.lock`, `tessr.foundation.settings`. None of these
processes loads the engine, the service, the configuration, the readers or the Unicode tables, nor, from a source tree,
the standard library's `importlib.metadata` or `tempfile`; none that ends before an engine request loads `http.client`.
A module added to any of these sets fails the check naming the command and the module.

## AC-311 — The build digest is the package's bytes and version, taken without a search of the installed metadata

- On a copy of the package directory that adds a nested directory, `__pycache__` at two depths, a symbolic link to a
  file and one to a directory, an empty file and a file named with `é`, `package_digest` equals the SHA-256 the test
  computes from the definition: `<version> NUL`, then `<relative path> NUL <byte length> NUL <bytes>` for every regular
  file outside `__pycache__/` and not a symbolic link, sorted by relative POSIX path as UTF-8 bytes.
- In a virtual environment where tessr is installed from its wheel, the version every output names is the `Version:`
  of the `METADATA` of the one `tessr-<version>.dist-info` beside the package directory; with none, or with a second
  one placed there, every command refuses `E-INSTALL`, exit 2, located at the package directory.
- In that installed copy, `tessr status` loads neither `importlib.metadata` nor `tomllib` before its request is sent;
  run from a source tree, it loads `tomllib` and not `importlib.metadata`.
## AC-312 — A request whose git object reader failed leaves no record, graph or memo that a later request reads

- On the batch reader's decisions fixture, the engine stopped and the Derived index deleted, with a relay that fails
  the request's first git object exchange, and each later object read of the request answered by a reader of its own
  outside the request, as a call site that caught the failure and read the objects another way would answer it, for
  each kind of read request and for `tessr mint adr "x"`: the request answers `E-GIT`, the Derived index holds no
  record after it, and the next request served with the real git answers byte for byte what a freshly started engine
  answers.
- For each store that outlives a request (a Derived-index record, the record cache, the warm graph and its lazy fields,
  the hint's token sets, each memo of the engine's service), a write made after the request's reader failure was
  recorded is not made, and the same write in a request whose reader did not fail is made.
- A census of the engine's classes finds no store that outlives a request other than those listed above.
## AC-313 — A full check asks whether the identity baseline is an ancestor in two git processes per request, whatever the commits since it

- On a fixture declaring an identity baseline, followed by N first-parent commits each adding a section Citation of one
  Entry to another Entry, for N of 0, 50 and 200, a warm `check --tree default` starts no
  `git merge-base --is-ancestor` whose first argument is the effective identity baseline C, for a commit that
  `git rev-list C..HEAD` lists.
- It starts at most two `git rev-list` naming `C..`.
- It answers byte for byte the errors of the same run with each such question asked of `git merge-base`.

## AC-314 — tessr check judges the untracked candidates of the working tree, and its verdict line counts them

On a fixture with a directory Registry `adr` (prefix `ADR`, storage `docs/adr`, one Entry `ADR-1` holding a section
`decision`), its Ledger fetched, in a clone whose remote holds no number above the Ledger view:
- after `tessr mint adr "Use PostgreSQL"`, which writes `docs/adr/ADR-2.md`, and the line `See ADR-11 and
  ADR-1.decsion.` appended to that file, with no `git add`: `tessr check` exits 1, the first line of its standard
  output is `2 findings in 1 file (1 untracked file checked)`, and it reports `E-CITE-UNKNOWN` for `ADR-11` and
  `E-CITE-SECTION` for `ADR-1.decsion`, each located in `docs/adr/ADR-2.md`;
- `tessr check --changed` prints the same first line and the same findings;
- after the line is corrected to `See ADR-1.decision.`: exit 0, first line `✓ 0 findings (1 untracked file checked)`;
- with two such files untracked: `(2 untracked files checked)`;
- `tessr check --tree staged` before `git add` judges neither file and its first line holds no clause; after `git
  add docs`, with the typo restored, `git commit` is refused with the two findings of the first bullet;
- none of these is judged, and none is counted by the clause: an untracked `docs/adr/notes.txt` holding `ADR-11`; an
  untracked `docs/adr/scratch.md` holding `ADR-11` that `.gitignore` ignores; an untracked `docs/adr/old/draft.md`
  holding `ADR-11` under `storage.exclude = ["old/**"]`; an untracked `notes/todo.md` holding `ADR-11`, outside every
  storage path. With only these, `tessr check` prints `✓ 0 findings` with no clause;
- an untracked candidate matched by `citations.exclude` is not counted; one matched by `citations.history` is counted,
  and its citations are listed as history, never as findings; one `citations.debt` lists is counted, and its
  findings are debt, never errors;
- a File registry whose file is untracked: its citations are judged, and the clause counts it;
- `--json` holds `"untracked_judged": ["docs/adr/ADR-2.md"]` while the file is untracked; the key is absent when no
  untracked file was judged, and in every answer of `--tree staged` and of `--tree HEAD`; a tree holding no
  untracked candidate gives the same `--json` bytes as the build before this criterion;
- the coordinate of the working tree counts `docs/adr/ADR-2.md` among the paths that differ, and two runs with no
  write between them print the same bytes, in text and in `--json`;
- with `ADR-11` above the Ledger view and the remote holding it, the run fetches the Ledger once, as for an id written
  in a tracked file, and then judges `ADR-11` resolved.

## AC-315 — In the working tree every reader of the Citation table reads the untracked candidates, and the staged tree reads none

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On the fixture of the previous criterion, with `docs/adr/ADR-2.md` untracked and a Global registry declaring the
name `Ledger`:
- `tessr brief ADR-1` lists `docs/adr/ADR-2.md` under `== cited by` while it holds `ADR-1`;
- `ADR-001` written in the file, a padded id in a registry whose template pads no number, is reported `E-CITE-WIDTH`
  by `tessr check`, and `tessr fix --plan` prints no rewrite of it;
- the word `Ledger` written in the file is a name Citation: `tessr brief Ledger` lists the file among its citers;
- a link `[decision](docs/adr/ADR-2.md)` in the tracked `README.md` is no finding of `tessr check`, and `tessr check
  --tree staged` refuses it `E-LINK-TARGET` until the file is added; a link to `missing.md` written in the untracked
  file is refused `E-LINK-TARGET` by `tessr check`;
- the language server publishes the file's diagnostics when the editor opens it, before `git add`;
- `tessr check --propose docs/adr/ADR-3.md < bytes` judges neither the untracked `docs/adr/ADR-2.md` nor its
  citations.

## AC-316 — tessr setup converge writes merge=union in .gitattributes for each file of a table-row registry and of the Global registry, and none for heading rows

On a fixture declaring the File registries `risk` (`docs/risks.md`, table rows, `key = "id"`, `title_column`),
`lex` (`docs/glossary.md`, table rows, `key = "text"`) and `tasks` (`docs/tasks.md`, heading rows), and a
Global registry of key `lexicon` declaring `docs/names.md`, the configuration landed on the default branch and its
ledgers created, with a remote:
- with no `.gitattributes`, `tessr setup converge` creates it holding exactly these five lines, and prints `wrote union
  merge lex docs/glossary.md`, `wrote union merge risk docs/risks.md` and `wrote union merge lexicon docs/names.md`
  (the Global registry last), then the `next:` line `git add .gitattributes && git commit -m "Merge registry
  rows by union" && git push origin main`:

  ```
  # tessera:begin (registry files whose rows git merges by union)
  /docs/glossary.md merge=union
  /docs/names.md merge=union
  /docs/risks.md merge=union
  # tessera:end
  ```
- `docs/tasks.md` has no line; `git check-attr merge -- docs/tasks.md` answers `unspecified`;
- `tessr setup converge --plan` prints the three `would write union merge` lines and writes nothing;
- a second run before the commit writes nothing, prints `converged: no action`, then the same `next:`; after the
  commit, its `next:` is `git push origin main`; once the default branch holds the block, it prints none;
- a `.gitattributes` holding `* text=auto eol=lf` keeps that line unchanged, followed by one empty line and the
  block; a line removed from the block by hand is added back; a line after the block setting `merge` for
  `docs/risks.md` is kept, and `git check-attr` answers its value;
- a File registry whose file is `docs/my risks.md` gets the line `"/docs/my risks.md" merge=union`, and one whose
  file is `docs/x[1].md` the line `/docs/x\[1\].md merge=union`; `git check-attr merge` answers `union` for each;
- `tessr mint risk "Vendor lock-in"` in a clone whose `.gitattributes` lacks the block does not write it;
- `tessr init`, run on that configuration, ends with the `.gitattributes` `next:` line, and `--json`'s `next` is that
  line;
- two clones of one remote, each holding the landed block, each mint one row into `risk`, `lex` and the
  Global registry and commit; the first pushes; `git pull` in the second merges with no conflict, each file holds both
  rows, and `tessr check` exits 0;
- the same two clones each mint one row into `tasks`: `git pull` stops on a conflict in `docs/tasks.md`.

## AC-317 — check refuses an unresolved git conflict in a markdown file of the Citation scope, in every tree

On a fixture with a File registry of heading rows at `docs/tasks.md`, where two branches each mint one row and
`git merge` stops on the conflict:
- during the merge, `tessr check` exits 1, prints `1 finding in 1 file`, and reports `E-CHECK-CONFLICT` located at
  the `<<<<<<<` line, column 1, its found part naming the line of each of the three markers and its `next:` naming
  `git add docs/tasks.md`;
- a citation `JOB-99` appended to the unmerged file is reported `E-CITE-UNKNOWN` by `tessr check`;
- after `git add docs/tasks.md`, `git commit` is refused by the commit hook with `E-CHECK-CONFLICT`; a commit made
  with the markers outside the hook is refused by `tessr check --tree HEAD`;
- `tessr check --changed` and `tessr check --tree staged --changed` report the same finding as the full check;
- the same conflict written with `merge.conflictStyle=diff3`, holding a `|||||||` line, is one finding; two conflicts
  in one file are two findings;
- none of these is a finding: the three marker lines inside a fenced code block, or an indented one; a line of seven
  `=` under a paragraph with no marker line around it; a `<<<<<<< ` line with no `>>>>>>>` line after it; a line of
  eight `<`; the three marker lines in a tracked `notes.txt`; the three marker lines in a file `citations.exclude`
  matches;
- an ignore entry naming `E-CHECK-CONFLICT` is refused `E-IGNORE-CODE`;
- in a file of a File registry of heading rows, the `next:` reads `keep both sides' rows, each heading with its own
  lines, delete the marker lines, then stage the file: git add docs/tasks.md`; no `next:` of the code names `git
  checkout --conflict=diff3`, which would lose a resolution already begun.

## AC-318 — tessr setup declare declares a registry over a folder of existing documents, and its next line commits, lands and adopts them

On a fixture whose default branch declares `adr` and holds `docs/specs/wire-format.md` and
`docs/specs/auth-handshake.md`, with a remote, the default branch checked out:
- `tessr setup declare docs/specs` exits 1 with `E-DECLARE-PREFIX`, its `next:` `choose the key and the prefix, the
  key permanent and the prefix taken for good once the ledger exists: tessr setup declare docs/specs --key specs
  --prefix SPECS`, and writes nothing;
- `tessr setup declare docs/specs --prefix SPEC --title Specifications` exits 0, appends to
  `.tessera/registries.toml` one empty line and the table `[registries.specs]` with `prefix = "SPEC"`, `title =
  "Specifications"`, `counter_start = 1` and its storage table `kind = "directory"`, `path =
  "docs/specs"`, changes no other byte of any file, prints as its first line `declared specs at docs/specs: prefix
  SPEC, title "Specifications"` and as its last `next: git add .tessera/registries.toml && git commit -m "Declare
  Tessera registries" && git push origin main && tessr adopt docs/specs --plan`;
- that `next:` line, run as one shell command and followed by the apply its plan names, exits 0 and prints `adopted
  SPEC-1` and `adopted SPEC-2`, and `tessr check` then exits 0;
- in Local mode the `next:` is `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" &&
  tessr adopt docs/specs --plan`, and it runs the same way; on another branch it names the landing on the default
  branch before `and adopt its documents: tessr adopt docs/specs --plan`;
- `--plan` prints `would declare specs at docs/specs: prefix SPEC, title "Specifications"`, the diff and the
  coverage, no `next:`, and writes nothing;
- with `docs/specs/wire-format.md` linking to a missing file, the same declaration writes `check_links = false`
  after `counter_start = 1`, and with no link that C5 would refuse it writes none;
- `tessr setup declare docs/rulings` on a folder holding one markdown file declares `rulings`, prefix `RUL`, title
  `Rulings`, with no option, and `tessr setup declare technical_docs/rulings` does the same, its folder recognised by
  its last component;
- on a working tree that declares `adr` at `docs/adr`, a folder holding no markdown file, with no Ledger row, `tessr
  setup declare technical_docs/adr` on a folder holding `001-a.md` exits 1 with `E-DECLARE-TAKEN` and the `next:`
  `tessr registry move adr --path technical_docs/adr`, and writes nothing; that `next:`, run as printed, exits 0;
  with `adr` holding one Ledger row, the `next:` names `--key <key> --prefix <PREFIX>` to choose, as before;
- with `SPECS` declared by another Registry, `tessr setup declare docs/specs` exits 1 with `E-DECLARE-PREFIX` and
  the `next:` `choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists;
  SPECS is taken: tessr setup declare docs/specs --key specs --prefix <PREFIX>`: no `next:` of `setup declare` names a key or a prefix that the
  working tree's configuration declares or a Ledger records;
- in a working tree holding no `.tessera/registries.toml`, `tessr setup declare docs/specs --prefix SPEC` exits 0 and
  writes the file with the `schema`, `[project]` and `[allocator]` lines `tessr init` drafts, then the Registry's
  tables;
- a folder `docs/rfcs` holding `0001-one.md`, `0003-three.md` and `loose.md` gets `file_name = "{n:04}-{title}.md"`,
  and its `next:` line ends with `adopted RFC-1`, `adopted RFC-3`, then `adopted RFC-4` for `loose.md`;
- run again before the commit, it exits 1 with `E-DECLARE-KNOWN` and the same `next:`; after the commit and before
  the push, its `next:` is `git push origin main && tessr adopt docs/specs --plan`; once landed, `tessr status specs`;
- a second folder declared before the commit makes one declaration: the `next:` names both storage paths after
  `tessr adopt`, in key order; in a repository whose default branch holds no `.tessera/registries.toml`, a second
  `tessr setup declare` before the first landing adds its Registry to the untracked file the first wrote, exits 0,
  and is never refused `E-DECLARE-MIXED`;
- refused with nothing written: a file (`E-DECLARE-PATH`), a folder that does not exist (`E-DECLARE-PATH`),
  `.tessera` (`E-DECLARE-PATH`), a folder under `docs/adr` (`E-CONFIG-SEMANTIC`), `--prefix ADR`
  (`E-DECLARE-TAKEN`), a working tree whose configuration holds another change against the default branch
  (`E-DECLARE-MIXED`, its `next:` naming `git diff origin/main -- .tessera/registries.toml`, which, run as printed,
  shows that change whether it is unstaged, staged or committed on the branch);
- `tessr setup detect docs/specs` and `tessr adopt docs/specs`, before the declaration, name `tessr setup declare
  docs/specs --key specs --prefix SPECS` in their `next:`;
- `tessr setup -h` lists `declare` as its first action, and the short help's `setup` line reads `one init step:
  declare, detect, validate, converge, hooks, agents`.

## AC-319 — check, brief, resolve and status of one registry print their stamp as one line, and the full block under --verbose

On a fixture with two File registries and a Global registry, the ledgers fetched:
- a clean `tessr check` prints exactly two lines on standard output: `✓ 0 findings`, then `stamp: worktree <h> ·
  default branch <c> · ledgers <d>`, `<h>` the first 12 hex digits of `HEAD`, `<c>` of the default branch's commit,
  `<d>` the `ledger_digest` `tessr brief --json` answers at the same heads;
- with two paths that differ the tree part is `worktree <h>, 2 paths differ (<x>)`, `<x>` the digest `--json`'s
  `coordinate` carries; with one, `1 path differs`; under `--tree staged` it starts `staged`, under `--tree HEAD` it
  is `commit <h>`; under `--propose docs/a.md` it ends `, proposed docs/a.md <b>`;
- after a lazy fetch the line ends `ledgers <d> (fetched by this run)`; under `--fetched`, `(stated fetched)`; with a
  changed `.tessera/registries.toml`, the configuration part is `default branch <c> (your working tree differs, and
  takes effect once it lands on main)`; a staged declaration of `notes` gives `staged (declares notes)`;
- `tessr brief <id>` prints the line first, then `resolved:`; `tessr resolve <id>` prints its answer, then
  `stamp: default branch <c> · ledgers <d>`; `tessr status <registry>` prints its rows, then `stamp: <tree> · default
  branch <c> · ledgers <d>`, `<d>` the same digest as `brief`'s at the same heads;
- `check`, `brief` and `resolve` with `--verbose` print, byte for byte, the output of the build before this criterion;
  `tessr status <registry> --verbose` prints that output followed by one line, `ledgers: <d>`;
- `--json` is byte-identical with and without `--verbose`; it is byte-identical to the build before this criterion
  for `check`, `brief` and `resolve`, and `tessr status <registry> --json` differs from it by one field alone,
  `"ledger_digest": "<d>"`;
- after a mint in another clone is fetched, `tessr status <registry>` shows the new counter and another `<d>`;
- `tessr status --verbose`, `tessr mint --verbose` and `tessr sync --verbose` are refused `E-CLI-USAGE`;
- a refused `git commit` prints the one line as the last line of the hook's standard output;
- each of the four commands' `-h` lists `--verbose` with the text `print the stamp in full: the coordinate, the
  configuration and each ledger head`.

## AC-320 — tessr setup hooks installs a pre-merge-commit hook beside the pre-commit hook, and a merge git completes on its own is refused when it holds a finding

On a fixture with a File registry `risk` of table rows at `docs/risks.md` (`key = "id"`, `title_column = "Risk"`, a
column `Owner`), merged by union through the block of `.gitattributes`, holding `RISK-1` with an empty `Owner` cell,
the configuration and the block on the default branch:
- in a clone holding neither hook, `tessr setup hooks` exits 0, prints `wrote .git/hooks/pre-commit` then `wrote
  .git/hooks/pre-merge-commit`, and writes both with mode 0755, the second holding exactly four lines: `#!/bin/sh`,
  `# Tessera pre-merge-commit hook (tessr <version>); edits are replaced.`, the guard AC-463 states for that hook's
  name, `exec tessr system pre-commit`, `<version>` the version `tessr --version` prints;
- run again, it prints `unchanged .git/hooks/pre-commit` then `unchanged .git/hooks/pre-merge-commit`, and neither
  file's bytes or modification time changes; its `--json` holds `"hooks"`, two `{"path", "changed": false}` items in
  that order, and no top-level `path` or `changed`;
- in a clone holding the `pre-commit` hook alone, it prints `unchanged .git/hooks/pre-commit` then `wrote
  .git/hooks/pre-merge-commit`, and `tessr init`'s hooks step prints the same two lines;
- with `core.hooksPath` set to a folder, both hooks are written there;
- a `pre-merge-commit` hook Tessera wrote under another version is replaced; one the user wrote, whose second line
  is not the marker and that runs no gate line, is kept byte-unchanged, listed under `foreign`, and named by `tessr:
  notice[hook]: .git/hooks/pre-merge-commit: a pre-merge-commit hook Tessera did not write, and tessr cannot see
  whether it runs the gate: commits are checked here only if it does`, its `next:` `make this line the first command
  of that hook, or add it to the configuration of the tool that runs it: "tessr system pre-commit || exit $?"`, while
  an absent `pre-commit` hook is written, and the install exits 0;
- two branches each set `RISK-1`'s `Owner` cell to another value: `git merge` of one into the other exits 1, prints
  `E-FORM-ROWS` located in `docs/risks.md`, then git's line `Not committing merge; use 'git commit' to complete the
  merge.`, makes no commit, and leaves `MERGE_HEAD` and the merged `docs/risks.md` staged; after one of the two rows is
  deleted and `git add docs/risks.md`, `git commit --no-edit` completes the merge, exit 0;
- `git pull` of such a change from the remote stops the same way, exit 1, `MERGE_HEAD` present;
- two branches each minting one `risk` row: `git merge` completes, exit 0, a merge commit with two parents whose
  `docs/risks.md` holds both rows;
- `git merge --no-verify` of the first case completes the merge;
- with the `pre-commit` hook present and no `pre-merge-commit` hook, the daily commands print no `notice[hook]`;
- `tessr setup -h` describes `hooks` as `install the hooks: tessr check on what you commit or merge`.

`tessr setup hooks` also makes git's own fetch bring the ledgers. In a clone of a bare remote
`origin`, in Remote mode, whose `remote.origin.fetch` holds `+refs/heads/*:refs/remotes/origin/*` alone:

- it adds four values to `remote.origin.fetch`, after that one and in this order, and changes no other value of the
  clone's git configuration: `+refs/tessera/alloc/*:refs/tessera/fetched/origin/*`,
  `+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*`,
  `+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*` and
  `+refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*`; it prints `wrote remote.origin.fetch: 4 lines, so git
  fetch and git pull bring the ledgers` after the hooks' lines, and run again, `unchanged remote.origin.fetch`; `tessr
  init` prints the same line where it prints the hooks';
- another clone mints `ADR-3` and pushes a commit that cites it; `git pull` here, then, with the remote unreachable, a
  commit of a file citing `ADR-3`: the commit hook passes; with the pull made as `git pull origin main`, the commit is
  refused `E-CITE-UNKNOWN`, as it is in a clone without the values;
- with one of the four removed by hand, the next run writes it back and prints `wrote remote.origin.fetch: 1 line, so
  git fetch and git pull bring the ledgers`;
- after `git remote rename origin fork` and `git remote add origin <url>`, it prints `removed remote.fork.fetch: 4 lines
  that fetched into another remote's ledger view` and the `wrote` line for `origin`, and `remote.fork.fetch` holds its
  branches' value alone;
- in Local mode, and in a clone where `allocator.remote` names no remote, it writes no value and prints no such line;
  with `remote.origin.fetch` holding no value, it writes none and prints `kept remote.origin.fetch: it holds no value,
  and a first one would stop git fetch from fetching origin's branches`;
- when the view then holds no Ledger of a declared Registry, its last line is `next: tessr system fetch`; when it holds
  each, it prints no `next:` for the view;
- `--json` holds `"fetch"`, an object of `remote`, `wrote`, `removed` and `kept`, the values written and removed in
  full.

## AC-321 — The MCP door's hint tool answers the Prompt hint's JSON for the text it is given, and never a node's text

Decided, not built: the MCP door's `hint` tool and the pointer-first habit it carries.

On a clone whose default branch admits `claude-code` to the MCP door, with a Global registry declaring `Ledger`, an
Entry `ADR-1` with a section `ADR-1.2`, and the door started as `tessr system mcp --client claude-code`:

- `tools/list` lists `hint` first, then `resolve`, `cites`, `citers`, `brief`, `check`, `list` and `kinds`; `hint`'s
  `inputSchema` requires `text`, a string of at least one character, and refuses any other property; it is annotated
  read-only, idempotent, not destructive and not open-world;
- for each of 20 texts recorded with the test, naming addresses, names, title words and an Address that does not
  resolve, `hint` called with the text answers one text item equal, byte for byte, to `tessr system hint --json` of the
  same text at the same coordinate, as canonical JSON, with `isError` absent; no item holds a line of a node's text;
- a text of 40 000 bytes whose only Address stands after byte 32 768 answers no item; a text that is not valid for
  the schema is refused `E-CLI-USAGE` at `hint.text`;
- the call is counted by the door's rate limit, refused `E-MCP-CLOSED` once the door is closed, and served when the
  engine answers after 1 000 ms;
- the engine admits `POST /v1/hint` with `X-Tessera-Door: mcp` and still refuses every side-effecting endpoint to that
  header, `E-MCP-READONLY`.

## AC-322 — The MCP door's hint description, its instructions and the plugin's skill each tell the agent to call hint with the user's message first, to brief what it returns, and never to guess an id

Decided, not built: the MCP door's `hint` tool and the pointer-first habit it carries.

- The door's `tools/list` gives `hint` a `description` that says, in this order, to call it first with the user's
  message, that it returns pointers and never a document's text, to call `brief` on the addresses returned, and never
  to guess an id; it is the fixed text the package declares, byte for byte.
- `initialize` in each handshake revision, and `server/discover` at revision `2026-07-28`, answer `instructions` that
  begin `Call hint with the user's message first`, and name `hint` among the tools whose answers they describe.
- The skill `tessr setup agents` writes, `.claude/plugins/tessera/skills/tessera-lookup/SKILL.md`, states that when
  the `tessera` tools are present the agent calls `hint` with the user's message first and then `brief` on the
  addresses it returns, keeps the `tessr brief` and `tessr resolve` lines for a shell, and says never to invent an id;
  written twice in two clones it is the same bytes, and the plugin passes `claude plugin validate --strict` as the
  plugin's criterion requires.
- The plugin holds no top-level `bin/`.

## AC-323 — tessr system graph answers a tree's Knowledge graph in one read: every node with its text and sections, every Citation and link with its place, every name and move

**The view fixture**, which the second floor's criteria share: a clone, made by `tessr init --defaults --preset decisions` in a
clone of a bare `origin` whose HEAD names its branch, whose default branch holds, committed and pushed:

- a directory Registry `adr` with numbered labels on its headings, and `ADR-1` "Public decision", `ADR-2` "Secret
  plan", in the file `ADR-002-secret-plan.md`, and `ADR-3` "Old decision";
- `ADR-1` holding a section `ADR-1.2` "Inner", the Citation `ADR-2` in its section 1 as a word of a sentence, the
  markdown link `[the plan](ADR-002-secret-plan.md)`, the reference definition `[plan]: ADR-002-secret-plan.md` and a
  use `[plan][plan]`, and the Citation `ADR-2` inside `ADR-1.2`;
- `ADR-2` citing `ADR-1`; `ADR-3` retired with `ADR-2` as its successor, and its file removed;
- a File registry `tasks` of two rows, `JOB-1` citing `ADR-1`, and `ADR-1` citing `JOB-2` in its section 1;
- a Global registry `lexicon` declaring `Ledger` (alias `Ledgers book`) and `Vault`, `ADR-1` writing both words;
- `ADR-1`'s file renamed by `git mv` in a commit of its own, so that `ADR-1` is `followed`;
- `JOB-3` minted on a branch that is not merged, so that it is `pending` in the default branch's tree;
- an `[mcp]` table admitting `claude-code`;
- its ledgers fetched, and a clean working tree at the default branch's commit.

The policy **`public.toml`**: `[views.public] include = ["adr", "lexicon"]`, `exclude = ["ADR-2", "Vault"]`, the
Global entry `Vault` selected by its name (`TERM-2` its number, which no policy writes), with `dangling` as each
criterion says.

On the view fixture, `tessr system graph --tree <the default branch's commit> --json`:

- exits 0, and its answer holds `"format": 3`, `coordinate` that commit,
  `fetched` `null`, `project`, `slugs`, and `configuration`, `ledger_digest` and `engine_version` equal to those of
  `tessr brief ADR-1 --tree <commit> --json` run next;
- holds `scope`, equal to `project.scope` of the fixture's configuration, and `scopes` `{}`; every citation's `scope`
  is that scope and its `verdict` `null`;
- holds one node per number `tessr status <key> --tree <commit> --json` lists, for every declared key, the Global
  registry's included, with the same `title`, `state`, `path` and line, each followed by one node per section of it,
  `kind` `section`, `parent` its enclosing node; every root's `text` equals `node.text` of its brief at that commit,
  and every section's `within` slices from its root's text exactly the bytes `tessr resolve <section> --tree
  <commit>` names in its file, offset by its root's start, the fixture's files being valid UTF-8;
- for every node, `resolve` equals the answer of `tessr resolve <address> --tree <commit> --json` less its `tree`,
  `configuration`, `ledger_digest` and `fetched`, or that command's error object when it refuses: `ADR-1`'s holds
  `followed_from`, its recorded path; `ADR-3`'s holds `reason` and `superseded_by`; `JOB-3`'s holds the error
  `E-RESOLVE-PENDING`; and no node holds a field of a brief or of `resolve` that its source does not give;
- for every root, the `to` of its `address` and `name` citations, deduplicated in order of `within`, equal the
  addresses of its brief's `cites`; for every Address, the citations whose `to` is it or an Address under it, by
  `path` and `range`, equal the citers `/v1/citers` gives at that commit, less those outside every Registry;
- holds one `link` citation for the inline link and one for the reference definition, each with its `destination`,
  and `to` `ADR-2`;
- `names` holds `Ledger` with its alias, and `Vault`; no node holds a key `case_variants`;
- with one byte `0xFF` written before the Citation of `JOB-2` in `ADR-1`'s file, `ADR-1`'s `text` holds U+FFFD
  there as its brief's does, and every `within` and `destination` of `ADR-1`'s citations slices its span from the
  UTF-8 of that `text`;
- on a copy of the fixture declaring 70 names over 100 files, run serially with no other test running, as the
  suite's slow criteria are, a warm `tessr system graph` takes at most 3 times a warm `tessr check --tree <commit>`,
  each the median of 5 runs;
- without `--json`, prints one line `format 3: <n> nodes, <n> citations, <n> names`, the counts of its answer, then
  the stamp `tessr check` prints; with `.tessera/registries.toml` made invalid in the working tree, `--tree worktree`
  prints the findings `tessr check --tree worktree` prints, exits as it does, and answers no graph;
- run twice, prints the same bytes; run with the fixture's ledgers moved by a mint on `origin` and not fetched, prints
  the same bytes again; afterwards `git status --porcelain`, every ref under `refs/` and every file under the clone's
  `$GIT_DIR/tessera/` but the engine's own (`engine.json`, its lock, its log, the Derived index) are unchanged;
- sent with the header `X-Tessera-Door: mcp`, is refused `E-MCP-READONLY` before it is queued.

**The scoped fixture**, which the second floor's criteria share: the view fixture, and a second
repository of scope `lib` whose default branch holds a directory Registry `dec` with `DEC-1` "Shared rule". The view
fixture's configuration declares `[scopes.lib]` with that repository's URL. `ADR-1` cites `lib::DEC-1` and
`lib::DEC-9` in its section 1, and `ADR-2` cites `lib::DEC-1`. The scope is fetched by `tessr system fetch`.

On the scoped fixture, `tessr system graph --tree <the default branch's commit> --json`:

- holds `scopes` with one key, `lib`, whose value holds `tip` and `ledgers` and no other key, both equal to those
  `tessr check --tree <commit> --json` gives under `scopes.lib`;
- holds three citations whose `scope` is `lib`, at the file, line and column of the three items of that answer's
  `scopes.lib.citations`, each with that item's `verdict`: the two of `lib::DEC-1` hold `verified`, `to` `DEC-1` and
  `code` `null`; the one of `lib::DEC-9` holds `refused`, `to` `null` and `code` `E-CITE-UNKNOWN`;
- gives every other citation the fixture's own scope and `verdict` `null`, and holds no node whose `address` is
  `DEC-1`;
- in a clone of the fixture that never fetched `lib`, gives the three `verdict` `unverified`, `to` `null` and `code`
  `null`, and `scopes.lib` `tip` and `ledgers` `null`;
- with `ADR-1` citing `nowhere::DEC-1`, a scope the configuration does not declare, gives that citation `scope`
  `nowhere`, `verdict` `null` and `code` `E-CITE-SCOPE`, and no item `nowhere` in `scopes`.

## AC-324 — The exporter starts no process but the tessr command, its suites pass where tessr is not installed, and the reader's pass from the reader's files alone

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

- Over every Python file under `tessr-kb/src/`, read as syntax trees, only `tessr_kb/export/tessera.py` names
  `subprocess`, `os.system`, `os.exec*`, `os.spawn*` or `os.popen`, and each process it starts has the `tessr` command
  as its first argument. A `subprocess.run(["git", …])` planted in another module, and one planted in `tessera.py`,
  each fail the check, which names the file, the line and what it found.
- The unit suite passes in a virtual environment where `import tessr` raises `ModuleNotFoundError` and no `tessr`
  command is on `PATH`.
- The reader's unit tests pass in a process whose import path holds a tree with `tessr_kb/__init__.py` and
  `tessr_kb/reader/` alone; in that tree, `tessr-kb export` exits 1 naming the missing exporter, and `tessr-kb mcp`
  and `tessr-kb verify` run.
- The CI workflow of the package runs each of the two above as a step of its own, and a failure of either fails the
  job.

## AC-325 — A change confined to the exporter's directory runs the exporter's suites and none of Tessera's, and a change to Tessera's source runs both

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

`python3 tools/suite.py --base <REV> --decide`, in a clone whose `HEAD` adds one commit to `REV`, prints one verdict
per half, Tessera's fast half, Tessera's slow half and the package's suites, each `run` or `skipped` with the paths
that decided it:

- the commit changes `tessr-kb/src/tessr_kb/reader/server.py` alone: Tessera's two halves skipped, the package's run;
- it changes `tessr-kb/tests/conftest.py` alone: the same;
- it changes `src/tessr/engine/service.py` alone: all three run;
- it changes `tools/unicode15/generate.py` alone: Tessera's fast half and the package's run;
- it changes `docs/tasks.md` alone: Tessera's fast half runs, its slow half and the package's are skipped;
- it changes `.github/test-requirements.txt`: all three run;
- it changes `tessr-kb/README.md` and `docs/tasks.md`: Tessera's fast half and the package's run.

Run without `--decide` on the first case, it starts no pytest process whose arguments name `tests/` at the repository's
root, and exits 0 only when the package's suites passed.

## AC-326 — Equal inputs give a Knowledge base file of equal content identity, and of equal bytes on one deflate implementation

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

From the view fixture's canned graph and `public.toml` with `dangling = "redact"`:

- `tessr-kb export public` run twice, in two directories, under two locales (`C.UTF-8`, `fr_FR.UTF-8`), with
  `PYTHONHASHSEED` 0 and 1, and at two clock times, writes two files of the same bytes;
- run under each Python release from 3.12 to 3.14 the CI provides, writes files whose `manifest.json` bytes are equal;
- the zip's members are, in order, `manifest.json`, `nodes.jsonl`, `citations.jsonl`, `text.md`, each deflated, dated
  1980-01-01 00:00, with no extra field, no data descriptor and no archive comment;
- changing one byte of one root's text in the graph, its length and its lines kept, changes that root's bytes in
  `text.md`, the members' digests and the content identity, and no line of `nodes.jsonl` or `citations.jsonl`;
- adding one line inside `ADR-1`'s text changes the lines of `nodes.jsonl` and `citations.jsonl` that describe
  `ADR-1`, its sections and their citations, and no line describing another file; adding one line inside `JOB-1`'s
  row changes the lines of every node and citation of the file `tasks` that stand after it, and no line describing
  another file;
- changing the view's name changes `stamp.view.name` and the content identity; changing a byte of the policy file
  that selects nothing different (a comment) changes no byte of the file;
- `stamp` holds `commit`, `configuration`, `ledger_digest`, `tessera_version`, `exporter_version`, `scope`,
  `project`, `slugs`, `scopes`, and `view` with its `name`, `dangling`, `history` and `open`, each equal to its
  source, and nothing else; `scopes` is `{}` and `open` `[]` here;
- from a second canned graph, that of the scoped fixture with `lib::DEC-9` taken out of `ADR-1`, and `open =
  ["lib"]` added to the view: `stamp.scopes` equals the graph's `scopes`, and a third canned graph that differs from
  the second by `scopes.lib.tip` alone gives another content identity.

## AC-327 — A Knowledge base file is read with unzip and a JSON parser alone, and verify proves its digest and every member

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On a file `tessr-kb export public` wrote from the view fixture with `dangling = "redact"`, in an environment whose
`PATH` holds no `git` and no `tessr`:

- `unzip -p <file> text.md` prints every shown root's text, and the bytes from offset `s` of length `text_bytes`,
  `s` the sum of the earlier lines' `text_bytes` in `nodes.jsonl`, are the root's text as the view serves it;
- each line of `nodes.jsonl` and `citations.jsonl`, and `manifest.json`, parse as JSON with keys in sorted order and no
  space between tokens;
- `manifest.json` holds `"format": 3` and one `members` item per other member with its byte length and SHA-256,
  which `sha256sum` of the unzipped member equals;
- `tessr-kb verify <file>` exits 0 and prints the file's SHA-256, equal to `sha256sum <file>`, and the content
  identity, the SHA-256 of `manifest.json`; with `--expect` the file's SHA-256 it exits 0, with any other value 1,
  `E-KB-EXPECT`, naming both;
- with one byte of `text.md` changed and the zip rebuilt, `tessr-kb verify` exits 1, `E-KB-MEMBER`, naming `text.md`,
  and `tessr-kb mcp --kb <file>` refuses to start with the same error;
- a file whose `format` is 2, and one whose `format` is 4, are refused by `verify` and `mcp`, `E-KB-FORMAT`, naming
  the number read and the number the reader reads.

## AC-328 — A view shows only what it selects: deny by default, an exclusion over an inclusion, a withheld section replaced by one marker line

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture, each policy below exported with `dangling = "remove"` unless said, the shown nodes being the
`address` of each line of `nodes.jsonl`:

- `[views.v]` with no `include`: no node; `manifest.json`'s `registries` is empty;
- `include = ["adr"]`: `ADR-1`, `ADR-1.2`, `ADR-2`, `ADR-3` and their sections, and no `TERM` or `JOB` node;
  `registries` names `adr` alone, its `counter` `null` and its `counts` over those nodes;
- `include = ["adr"]`, `exclude = ["ADR-2"]`: as above less `ADR-2` and its sections;
- `include = ["ADR-2"]`, `exclude = ["adr"]`: no node;
- `include = ["adr"]`, `exclude = ["ADR-1.2"]`: no `ADR-1.2`; `ADR-1`'s text holds, where `ADR-1.2` stood from its
  heading's first byte to its last, one line `[withheld]` and its line ending, and nothing of `ADR-1.2`'s heading or
  body;
- `include = ["ADR-1.2"]`, `include = ["notes"]` where no Registry `notes` is declared, `include = ["Vaults"]`, no
  declared name, and a key `marker`: each refused `E-KB-POLICY`, exit 1, naming the view and the string or key, and no
  file written; `exclude = ["TERM-2"]` is refused `E-KB-POLICY` the same way, its `next:` naming `Vault` in its place
  (decided, not built);
- `open = ["nowhere"]`, no scope the configuration declares, and `open = "lib"`, no list: each refused
  `E-KB-POLICY` the same way, and no file written;
- `include = ["*"]` after a fourth Registry is declared and minted in: that Registry's nodes are shown;
- `ADR-3`, retired and removed: with `history` unset, its line holds its title, `state`, `reason` and `superseded_by`,
  `text_bytes` 0; with `history = true`, its text is the brief's `node.text`.

## AC-329 — A Citation or a link that leaves a view is blocked, removed, allowed or redacted as the view declares, and blocked when it declares nothing

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture and `public.toml` (`ADR-2` and `Vault` withheld), comparing `ADR-1`'s served text with its text
at the commit:

- **no `dangling`**, and `dangling = "block"`: `tessr-kb export public` exits 1, `E-KB-DANGLING`, writes no file, and
  lists six citations, each with its source Address, file and line, and its target: the Citation of `ADR-2` in
  section 1, the inline link, the reference definition, the Citation in `ADR-1.2`, the successor hop of `ADR-3`, and
  the Citation of `JOB-2`; the word `Vault` is not listed;
- **`remove`**: both `ADR-2` Citation tokens and the `JOB-2` one stay as written; the inline link is `the plan`; the
  reference definition's line is gone with its line ending, and its use is `[plan][plan]`; no line of
  `citations.jsonl` has `to` `ADR-2`; `ADR-3`'s `superseded_by` is cut before `ADR-2`; the word `Vault` stays and its
  citation is gone;
- **`allow`**: `ADR-1`'s text equals the commit's; `citations.jsonl` keeps every citation to `ADR-2` and `TERM-2`, and
  `nodes.jsonl` holds a card for each, with `address`, `title`, `registry`, `state`, and `path`, `lines`, `bytes` and
  `text_bytes` null or 0, and no section of either;
- **`redact`**: each `ADR-2` and `JOB-2` Citation token is `[withheld]`; the inline link is `the plan`; the reference
  definition is cut as under `remove`; the word `Vault` stays; no line of `citations.jsonl` has `to` `ADR-2` or
  `TERM-2`;
- under every policy, the line count of `ADR-1`'s served text differs from the commit's by the lines cut alone, and
  every `within` in `nodes.jsonl` and `citations.jsonl` slices from the served text the bytes of what it names;
- under every policy, `citers` of `ADR-1`, called through the reader, lists no citation from `ADR-2`.

On the scoped fixture, a view `v` with `include = ["adr", "tasks", "lexicon"]`:

- with no `open` and no `dangling`: `tessr-kb export v` exits 1, `E-KB-DANGLING`, writes no file, and lists the three
  foreign citations in one group named `lib`;
- with `open = ["lib"]` and no `dangling`: it exits 1 and lists the Citation of `lib::DEC-9` alone, the one refused;
  `--plan` prints that group, and counts 2 open citations into `lib`;
- with `open = ["lib"]` and `dangling = "redact"`: it exits 0; both `lib::DEC-1` tokens stay as written, each with one
  line of `citations.jsonl` holding `scope` `lib`, `to` `DEC-1` and `verdict` `verified`; the `lib::DEC-9` token is
  `[withheld]` and has no line; `stamp.scopes` equals the graph's `scopes`, and `stamp.view.open` is `["lib"]`; no
  line of `nodes.jsonl` has the `address` `DEC-1`;
- with no `open` and `dangling = "allow"`: the three tokens stay as written, each with its line and its `scope`, and
  `nodes.jsonl` holds no card for `DEC-1` or `DEC-9`;
- exported from a clone that never fetched `lib`, with `open = ["lib"]` and no `dangling`: it exits 0, the three
  lines hold `verdict` `unverified`, and `stamp.scopes.lib` holds `tip` and `ledgers` `null`.

## AC-330 — Under redact, no byte of a Knowledge base file names an Address or a title its view withholds, beyond prose, nor holds a digest of the policy file

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture with `dangling = "redact"`, and a second commit that adds to `ADR-2` a section `ADR-2.1` "Hidden
detail" cited from `ADR-1` as `ADR-2.1`:

- the bytes of every member of the file, unzipped, hold none of `ADR-2`, `ADR-2.1`, `TERM-2`, `Secret plan`,
  `secret-plan`, `Hidden detail` and `Vault`'s Lexicon row text, except `Vault` where `ADR-1`'s own text writes it;
- `ADR-1` writing the words `Secret plan` in a sentence: those words stay, the one exception the check allows and the
  one it names;
- no member holds the SHA-256 of the policy file's bytes, in hexadecimal or in base64, nor any string of its
  `include` or `exclude` that is no Registry key the view shows;
- no line of `nodes.jsonl` holds a key `case_variants`; with `JOB-2`'s row retitled `Public decision`, the title of
  `ADR-1`, the `equal_titles` of `ADR-1`'s line names no node the view withholds, `JOB-2` among them;
- the marker is the same bytes at every place it stands: a second fixture in which the withheld Entry has another
  number and another title, of the same lengths in bytes, gives `nodes.jsonl`, `citations.jsonl` and `text.md` of the
  same bytes.

## AC-331 — export --plan lists every Citation that leaves a view, grouped by the Registry of its target, and an export prints its record

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture, with `public.toml` changed to `include = ["ADR-1"]` and no `exclude`:

- `tessr-kb export public --plan` exits 0, writes no file, and prints the shown nodes per Registry, then the
  citations leaving the view in one group per Registry of their target, in descending order of their count, ties by
  Registry key: `adr` first, 4 citations into `ADR-2`, then `tasks`, 1 into `JOB-2`; the words `Ledger` and `Vault`
  in no group; each group with its count, the number of shown entries citing into it, and each target Address with
  its count and its citers by source Address, file and line;
  `--json` prints the same as one object, the groups in the same order;
- the same view without `--plan` exits 1, `E-KB-DANGLING`, and lists the same groups in the same order;
- with `dangling = "remove"`, `tessr-kb export public` exits 0 and prints its record; with `--json` the record is one
  object holding `file`, `sha256` equal to `sha256sum` of the file written, `identity` equal to what `tessr-kb verify`
  prints, `commit`, `configuration`, `ledger_digest`, `tessera_version`, `exporter_version`, `view`, `counts`, and
  `policy_sha256` equal to `sha256sum` of the policy file.

## AC-332 — The reader answers an Address its view withholds with the same bytes as an Address never allocated

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

A tool **called** below is a `tools/call` request sent to `tessr-kb mcp --kb <file>` on standard input, at revision
`2026-07-28`, its result's text item read. On the file `public.toml` with `dangling = "redact"` writes from the view
fixture, whose `adr` counter is 3:

- `resolve` called with `ADR-2` and with `ADR-7` gives `isError: true`, `E-RESOLVE-UNKNOWN`, and texts equal once
  `ADR-2` and `ADR-7` are swapped; neither names a counter, a state, a title or a suggestion, and the `next:` names
  `lookup` and `list`;
- each of these pairs gives texts equal once its two arguments are swapped: `brief`, `cites` and `citers` of `ADR-2.1`
  against `ADR-7.1`; `brief` of `Vault` against `Nothing`, both `E-BRIEF-TERM`; `hint` of `about Vault and ADR-2`
  against `about Nothing and ADR-7`, both answering no item;
- with `ADR-1.2` added to the view's `exclude`, `resolve` of `ADR-1.2` and of `ADR-1.9` gives `E-RESOLVE-SECTION`,
  texts equal once the two addresses are swapped;
- `list` of `adr` lists `ADR-1` and `ADR-3`, and no `ADR-2`; `lookup` of `secret plan` answers no item.

## AC-333 — Over a view that shows everything, the reader answers every Address of every shared tool as the engine does, after the stated projection

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture, a view `all` with `include = ["*"]`, `dangling = "allow"`, `history = true`, exported at the
default branch's commit, and the engine asked at the same commit with the ledgers as fetched, through `tessr system
mcp --client claude-code`:

- for every Address the graph's nodes name, every section included, `resolve`, `brief`, `brief` with `short`, `cites`
  and `citers` called through the reader and through the door give equal text items once both are projected: the
  `knowledge_base` field dropped; `coordinate` written as the commit; citers whose `address` is `null` dropped;
  `coverage.excluded` and `coverage.case_variants` dropped; the requests sent with the same bounds;
- for each declared key, `list` gives equal items under the same projection; `kinds` too, with `counter` dropped;
- for each declared name and alias, written as the Lexicon writes it, `brief` gives equal items;
- `hint`, for each of 20 texts recorded with the suite, each naming addresses, names and title words of the fixture,
  gives the same items of the address and name classes, in the same order, through both;
- at a second fixture commit whose `[mcp]` table sets `max_results` 1 and `max_bytes` 4 096, the reader started with
  `--max-results 1 --max-bytes 4096`, every bounded answer and every Truncation record is equal, and reading on with
  each `next_offset` reaches equal answers;
- the suite runs on every change that `tools/suite.py` sends to the package's half, a change to `src/` included.

## AC-334 — The reader's hint and lookup answer addresses and titles, never a node's text, within their caps

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On a file of the view fixture with `include = ["*"]` and `dangling = "remove"`, each tool called as AC-332 calls
them:

- `hint` of `Is the Ledger in ADR-1.2 or in adr-1?` answers, in this order, `ADR-1.2` of class `address` and `TERM-1`
  of class `name` with the span `Ledger`, and no item for `adr-1`; of `the Ledgers book` answers `TERM-1` by its alias;
  of `/Ledger` answers no item; each item holds `address`, `title`, `class`, `span` and `why`, and no item holds any
  line of a node's text;
- `hint` of a text naming 7 declared addresses answers 5 items and `not_shown` 2; of a text of 40 000 bytes whose
  only Address stands after byte 32 768 answers no item;
- `lookup` of `public decision` answers `ADR-1` with `match` `title`; of `ledgers` answers `TERM-1` with `match`
  `Ledgers book`; of `decision` answers `ADR-1` before `ADR-3`; of `---` is refused `E-KB-QUERY`; on a copy of the
  fixture with 25 more entries whose titles hold the word `alpha`, `lookup` of `alpha` answers 20 items and a
  Truncation record with `total` 25 and `next_offset` `null`; no item holds a node's text, and no item is a section;
- the reader's Unicode tables, `tessr-kb/src/tessr_kb/reader/unicode15.py`, are byte for byte the bytes
  `tools/unicode15/generate.py` writes for it, and the reader's slug equals Tessera's for every code point from
  U+0000 to U+10FFFF under both slug policies.

## AC-335 — The reader serves stateless Streamable HTTP, and loads a file from an https URL only at the digest it is told to expect

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

`tessr-kb mcp --kb <file> --listen 127.0.0.1:<port>`, on a file of the view fixture:

- a `POST /mcp` of each request AC-337 sends answers `200` with `Content-Type: application/json` and the same
  result as on stdio; a notification answers `202` with no body; `GET /mcp` and `DELETE /mcp` answer `405`; no answer
  carries `Mcp-Session-Id`, and a request carrying one is answered as one without it;
- a request with `Origin: https://evil.example` answers `403` unless `--allow-origin https://evil.example` was given;
  a body of 1 MiB and one byte answers `413`; 32 requests sent at once all answer, each as it does alone;
- `--listen` with no host binds `127.0.0.1` alone.

`tessr-kb mcp --kb https://<a test server's TLS address>/public.kb.zip`, the test's certificate authority trusted:

- without `--expect`, exits 1 before serving, `E-KB-EXPECT`, saying a URL needs one;
- with `--expect` the file's SHA-256, serves as from the file; with another digest, exits 1, `E-KB-EXPECT`, naming
  both, having read no member;
- with the server redirecting to `http://`, answering 404, sending 256 MiB and one byte, or presenting an untrusted
  certificate, exits 1, `E-KB-FETCH`, naming the URL and the cause; in no case is a file written.

## AC-336 — export --plugin writes a plugin of a skill and one remote MCP server, which Claude Code's strict validation passes

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

On the view fixture, `public.toml` with `dangling = "remove"` and `url = "https://kb.example.org/public/mcp"`,
`tessr-kb export public --plugin <dir>`:

- writes exactly `<dir>/.claude-plugin/marketplace.json`, `<dir>/<project>-public/.claude-plugin/plugin.json`,
  `<dir>/<project>-public/README.md` and `<dir>/<project>-public/skills/<project>-public/SKILL.md`, `<project>` the
  fixture's project name;
- `plugin.json` holds `license` `MIT-0`, a `version` of 12 hexadecimal digits equal to the first 12 of the SHA-256 of
  the plugin's other files, and one `mcpServers` entry, `{"type": "http", "url": "https://kb.example.org/public/mcp"}`;
  no file of the plugin holds `bin/`, `hooks`, `lspServers` or `command`;
- `SKILL.md` names the registries the view shows, by key, prefix and title, and states as numbered steps to call
  `hint` with the user's message first, to call `brief` on the addresses returned, to call `lookup` or `list` when
  `hint` returns nothing, and never to guess an id;
- `claude plugin validate --strict <dir>` and `claude plugin validate --strict <dir>/<project>-public` exit 0, at the
  Claude Code version installed when the test runs, recorded as the package's validated version is;
- exported again at a later commit that changes no Entry's shown or withheld state, the plugin's files are the same
  bytes; with `ADR-3` excluded from the view, they are too; with `lexicon` excluded, `SKILL.md` and `version` change;
- for a view that declares no `url`, `--plugin` exits 1, `E-KB-POLICY`, naming the view and `url`, and writes
  nothing.

## AC-337 — The reader serves eight read tools, the door's six by the same names, inputs and shapes, each answer stamped with its Knowledge base; hint and lookup carry the pointer-first habit

Decided, not built: the contract of the second floor's exporter and reader, `tessr-kb`.

`tessr-kb mcp --kb <file>`, on a file of the view fixture, on stdio:

- `tools/list` lists `hint`, `lookup`, `resolve`, `cites`, `citers`, `brief`, `list` and `kinds`, in that order, each
  annotated read-only, idempotent, not destructive and not open-world; the last six with the `description`,
  `inputSchema` and annotations `tessr system mcp` lists for the tool of the same name; `hint` with the door's
  `inputSchema`; `check` is not listed, and a call of it is JSON-RPC error `-32602`;
- `hint`'s description says, in this order, to call it first with the user's message, that it returns pointers and
  never a document's text, to call `brief` on the addresses returned, and never to guess an id; `lookup`'s says it
  finds entries by title or name words, returns addresses and titles only, is not a text search, and never to guess
  an id; each is the fixed text the package declares, byte for byte;
- `initialize` and `server/discover` answer `serverInfo.name` `tessr-kb` and `instructions` beginning `Call hint with
  the user's message first`, and serve the protocol revisions `tessr system mcp` serves;
- `tree` given as `"default"` or as the stamp's commit answers as `tree` omitted; given as `"worktree"`, `"staged"`,
  `"HEAD"` or another commit, it is refused with `isError: true`, `E-KB-TREE`, naming the stamp's commit;
- every answer's text item is canonical JSON holding `coordinate` the stamp's commit, `fetched` `null`, and
  `knowledge_base` with `sha256` the file's SHA-256, `identity` the SHA-256 of its `manifest.json`, `view` and
  `exporter_version`;
- the session's transcript, replayed against the same file, is the same bytes; the reader opens no file but
  `--kb`'s and writes none, and its process starts no other.

## AC-338 — A first adoption records each number its folder's history removed, and a Citation of one outside history is refused as removed

On a fixture with a remote whose default branch's first-parent history is, in order: commit 1 adds
`docs/notes/NOTE-1.md`, `docs/notes/NOTE-2.md` and `docs/notes/NOTE-13.md`; commit 2 deletes `docs/notes/NOTE-13.md`;
commit 3 adds `docs/notes/NOTE-108.md`; commit 4 deletes it; commit 5 adds `audit/2026-08.md` citing `NOTE-13` and
`NOTE-108`, `hooks/check.py` citing `NOTE-108`, and `README.md` citing `NOTE-2`; commit 6 sets `citations.history =
["audit/**"]`; a branch `side`, never merged, adds and deletes `docs/notes/NOTE-200.md`; and a staged commit declares
`notes` (prefix `NOTE`, directory `docs/notes`):
- `check --tree staged` exits 1, never 2; its Ledger line reads `  notes absent, judged as its initialisation: counter
  108, adopted NOTE-1, NOTE-2, removed NOTE-13, NOTE-108`; its one finding is `tessr: error[E-CITE-REMOVED]:
  hooks/check.py:<line>:<col>: NOTE-108 was removed from registry notes by commit <commit 4 sha12>; expected an id that
  resolves, found NOTE-108 removed by <commit 4 sha12>.` with `  next: cite what NOTE-108 produced, remove the
  citation, or, if hooks/check.py records history, list it in citations.history`; its `history:` line counts the 2
  citations of `audit/2026-08.md`, and `--json` lists each with code `E-CITE-REMOVED`;
- once landed, `tessr setup converge` writes the Ledger commit `projected.notes.commit` named, byte-identical from two
  clones: `entries` holds `13\tremoved\tNOTE-13.md\t<blob of NOTE-13.md at commit 1>` and
  `108\tremoved\tNOTE-108.md\t<blob of NOTE-108.md at commit 3>`; `op` holds `adopt 1 2`, then `remove 13 <commit 2
  sha>` and `remove 108 <commit 4 sha>`; `granted` gives 13 and 108 the day it gives 1 and 2; `counter` is 108;
- `tessr mint notes` then grants `NOTE-109`; a new file `docs/notes/NOTE-13.md`, which the template numbers 13, is
  refused by `tessr adopt docs/notes/NOTE-13.md` with `E-ADOPT-NUMBER-TAKEN`; `tessr resolve NOTE-13` refuses `E-RESOLVE-REMOVED`; `tessr brief NOTE-13` exits 0, its node
  line `removed`, its text under `== last text, commit <commit 1 sha12> (removed by <commit 2 sha12>) ==`;
- with `shape.cited_from = ["notes"]` declared on `notes`, a Citation of `NOTE-13` in `NOTE-1` resolves; with none
  declared, it is `E-CITE-REMOVED`;
- a Citation of `NOTE-200` in `README.md` is refused `E-CITE-UNKNOWN`, exit 1, never `E-CHECK-LEDGER`: `side` is never
  merged, so the first-parent read never gives `NOTE-200`, and `notes`, which this commit declares, has no Ledger
  anywhere to have granted it;
- deleting `docs/notes/NOTE-2.md` after the Ledger exists reads `NOTE-2` unbound, never removed;
- in a clone made with `git clone --depth 1`, `check` exits 2 with `E-CHECK-SHALLOW`, and `tessr setup converge` exits
  2 with `E-RESOLVE-SHALLOW` and writes no `refs/tessera/alloc/notes`;
- the initial Ledger commit holds no record of the adoption commit, and two remotes holding the same declaration and
  history write it byte-identical; on a variant whose `notes` declares the heading
  rule `"{id}.{label} — "`, where commit 1's `NOTE-1.md` holds `## NOTE-1.D1 — First` and `README.md` cites
  `NOTE-1.D1`, and commit 2, before the declaration, retitles it `## NOTE-1.D1 — Second` and edits its body: after the
  declaration lands, that Citation resolves, with no `E-CITE-IDENTITY`, the declaring commit's `check --tree staged`
  giving the same; a third commit, after the adoption, retitling it again and editing its body makes it
  `E-CITE-IDENTITY`, as before; with an identity baseline declared at a commit after B, the baseline governs; with
  `[horizon] start` after B, the start does; a branch forked at commit 1 that adds a line citing `NOTE-1.D1`,
  checked before its merge, judges it at its own tree, resolving, and its merge after a fourth commit retitling the
  section judges that line from the merge, the line's entry, so the retitle before the merge raises nothing and a
  retitle after it is `E-CITE-IDENTITY`;
- the history read starts 2 git processes, whether the default branch holds 6 first-parent commits or 1 000 more
  touching `docs/notes`, and an identity baseline declared after commit 4 changes none of the rows above; a second
  `check --tree staged` at the same default-branch commit starts no `git log`;
- a File registry declared over a file whose history deleted a row records no removed row;
- every message of this fixture names a removing commit by its first 12 hexadecimal digits, `brief`'s `(removed by
  <sha12>)` included, and `--json` by its 40; a Temporary registry's `E-CITE-REMOVED` and `E-RESOLVE-REMOVED`, as
  AC-127's fixture gives them, print the same 12;
- on a fixture whose Registry `plan` (prefix `PLN`, directory `docs/plan`) held `PLN-1.md` to `PLN-3.md`, deleted
  from the tree, and was purged with its floor at 3, a Registry of prefix `PLN` declared again over `docs/plan` records
  no removed row: its Ledger line reads `adopted none`, its first mint returns `PLN-4`, and `tessr adopt
  docs/plan/PLN-2.md` of a new file refuses `E-ADOPT-FLOOR`; with `docs/plan/PLN-5.md` added after the purge and
  deleted before the declaration, `PLN-5` is recorded removed and the first mint returns `PLN-6`;
- the read never looks behind the horizon: with `[horizon] start` declared at commit 3 of the first fixture,
  `NOTE-108` is recorded removed and `NOTE-13`, deleted by commit 2, is not, so a Citation of `NOTE-13` outside
  history is refused `E-CITE-UNKNOWN`, exit 1, the number free behind the horizon, and the read reads no tree of
  commit 1 or 2; with
  `[horizon] start` at commit 5, neither number is recorded removed.

## AC-339 — A label syntax may hold the Entry's own id, prefix and padded number, unlabelled nodes may keep their default Address, and a label never contradicts its Entry

On a directory registry `adr` (`file_name = "{n:03}-{title}.md"`) holding `006-a.md` (`# ADR-6 — A`, `## Context`,
`## ADR-6.D1 — Keep the index`, `## ADR-6.D2 — Keep the order`, `## ADR-6.O1 — Open`) and `007-b.md` (`# ADR-7 — B`,
`## ADR-7.D1 — Only`):
- the heading rule `shape = "code"`, `syntax = "{id}.{label} — "` passes `tessr setup validate --worktree` (`valid
  (worktree)`); once landed, `ADR-6.D1`, `ADR-6.D2`, `ADR-6.O1` and `ADR-7.D1` each resolve to their heading,
  `ADR-6.context` resolves to nothing, and a Citation of `ADR-6.D1` in another file passes `check`;
- with `unlabelled = "default"` in `[registries.adr.document]`, `ADR-6.context` resolves to `## Context`, `ADR-6.D1`
  still resolves, and `ADR-6.adr-6-d1-keep-the-index` resolves to nothing; an unlabelled heading `## d1` added to
  `006-a.md` is refused `E-FORM-LABEL`, its default Address equal to `ADR-6.D1` under case folding;
- `syntax = "{PREFIX}-{n:03}.{label} — "` labels `## ADR-006.D1 — Keep` in `006-a.md` as `ADR-6.D1`, and leaves
  `## ADR-0006.D1 — Keep` unlabelled;
- a heading `## ADR-7.D1 — Copied` in `006-a.md` is refused `E-FORM-LABEL` at its line, its `found` naming `ADR-7.D1
  in ADR-6`, its `next:` `write ADR-6 in this heading's label, or move the section to ADR-7`;
- refused `E-CONFIG-SCHEMA` at `…labels[0].syntax`, format `tessera-label-syntax`: `"{id}{label}"`,
  `"{id}.{n}.{label}"`, `"{PREFIX}-{id}.{label}"`, `"{id}.{title}"` and `"{id}. "`;
- after the prefix changes from `ADR` to `DEC`, the heading `## ADR-6.D1 — Keep the index` in the Entry now `DEC-6` is
  labelled `DEC-6.D1`;
- an earlier schema's configuration holding `{id}` or `unlabelled` is refused as that schema's, and the bump that
  admits them lands alone;
- refused `E-CONFIG-SCHEMA` too: `"{PREFIX}.{label}.{n}"`, a `{label}` between two identity fields;
- with an Entry shape requiring the section `D1` and the rule `syntax = "{PREFIX}-{n:03}.{label} — "`, `tessr mint adr
  --provisional "C"` writes a skeleton whose heading is `## ADR-draft-<clone6>-<k>.D1 — `, and `check` reports no
  `E-FORM-LABEL` on it; `tessr sync` granting the draft `ADR-8` rewrites that heading to `## ADR-008.D1 — ` and the
  first line to `# ADR-8 — C`, and a Citation of `ADR-draft-<clone6>-<k>.D1` in another file to `ADR-8.D1`; under
  `"{id}.{label} — "` the heading becomes `## ADR-8.D1 — `; `tessr mint adr "D"` writes `## ADR-009.D1 — ` at once.

## AC-340 — setup detect proposes a heading rule holding the Entry's own id, and the proposal drops no Address

On the fixture of the criterion whose title begins "A label syntax may hold the Entry's own id", with no `document`
table:
- `tessr setup detect adr --plan` proposes `[registries.adr.document]` with `kind = "markdown"`, `unlabelled =
  "default"` and one heading rule `shape = "code"`, `syntax = "{id}.{label} — "`, `scope = "entry"`, its coverage line
  `document heading code "{id}.{label} — ": 4 matched, 1 unlabelled, kept by the default form`; after the write and
  the commit that lands it, no `E-CITE-SECTION` remains for `ADR-6.D1`, `ADR-6.O1` or `ADR-7.D1`, and `ADR-6.context`
  still resolves;
- with `## Context` removed from `006-a.md`, the rule carries `required = true` and the table no `unlabelled` key;
- a folder whose headings read `## ADR-006.D1 — Keep` gets `syntax = "{PREFIX}-{n:03}.{label} — "`;
- a heading `## ADR-7.D1 — x` in `006-a.md` makes no identity rule proposed, the coverage naming `006-a.md:<line>
  states ADR-7`;
- `tessr init --defaults` on a repository holding that folder at `technical_docs/adr` drafts the same `document` table;
- two runs print the same bytes.

## AC-341 — A Citation of a Registry that holds no Entry names the Registry's place, never a correction of the id

On a fixture whose default branch declares `adr` at `docs/adr`, a folder holding no markdown file, with a Ledger at
counter 0 and no row, and holds `technical_docs/adr/006-a.md` and `README.md` citing `ADR-6`:
- `tessr check` exits 1, and its `E-CITE-UNKNOWN` at `README.md` has `next: registry adr holds no entry at docs/adr: if
  ADR documents live in another folder, move the registry there: tessr registry move adr --path technical_docs/adr`;
- with `legacy/adr/001-x.md` also present, the `next:` ends `--path <folder>`;
- once `adr` holds one Entry, the `next:` is the one for a wrong id, as before;
- no `next:` of the run reads `correct the id` while the Registry holds no Entry.

## AC-342 — registry move --plan prints the configuration diff it would stage, and nothing to move only when nothing would change

On a fixture declaring `adr` at `docs/adr` with no Entry, and holding `technical_docs/adr/006-a.md`:
- `tessr registry move adr --path technical_docs/adr --plan` exits 0, prints the unified diff of
  `.tessera/registries.toml` (`-path = "docs/adr"`, `+path = "technical_docs/adr"`, and `+check_links = false` only
  when `006-a.md` holds a link C5 would refuse), then `no
  file to move`, then its configuration line, and changes no file, no index entry and no ref;
- the same command without `--plan` prints the same diff, then `staged .tessera/registries.toml (not committed)`;
- `tessr registry move adr --path docs/adr --plan` prints `nothing to move`;
- on a Registry holding entries, the plan prints the diff, then one line per move.

## AC-343 — A refusal that splits a configuration change names an order that passes and says what landing is

On a fixture with a remote, its default branch checked out and declaring `adr`, whose `scripts/fixture.py` cites
`NOTE-9999`:
- a working tree declaring `notes` (directory `docs/notes`, holding `NOTE-1.md`) and adding `"scripts/**"` to
  `citations.exclude` is not refused: a declaration carries the entries it adds to the outcome lists, and the pattern
  applies to `scripts/fixture.py`'s `NOTE-9999`, a finding of `notes`; the commit passes the commit hook and lands;
- a working tree declaring `notes` and adding `"https://example.org/**"` to `links.untracked` is refused
  `E-CHECK-DECLARE` with `next: commit the declaration of notes alone and push it to origin main, then commit the
  change to links.untracked and push it`; following it, each commit passes the commit hook and lands;
- after the first part is committed and not pushed, committing the second is refused with `next: land the declaration
  of notes, already committed: git push origin main; commit the change to links.untracked and push it`;
- on another branch, the `next:` reads `land the declaration of notes alone on main (merge or pull request), then the
  change to links.untracked`; in Local mode, `commit the declaration of notes alone, then the change to
  links.untracked`;
- a relocation of `adr` (path changed) together with `registries.adr.storage.exclude`, on a Registry holding entries,
  is refused `E-CHECK-RELOCATE` with `next: commit the change to registries.adr.storage.exclude alone and push it to
  origin main, then commit the relocation of adr and push it`; following it, the `exclude` commit passes the commit
  hook as an ordinary configuration change, then the relocation passes; a relocation together with `file_name` passes
  as one relocation;
- `E-CHECK-FORM` names its parts in the same order and the same words; `E-CHECK-BUMP` names the bump first, then the
  exclusions, then every other key, since no part of the old schema can be judged before the bump lands.

## AC-344 — setup detect refuses a write that would make the working tree's configuration a change the gate refuses

On a fixture whose default branch declares `adr` holding 2 entries:
- with the working tree relocating `adr` (its `path` changed, not committed), `tessr setup detect adr`, whose proposal
  adds an `exclude`, exits 1 with `E-DETECT-MIXED` at `.tessera/registries.toml`, writes nothing, and has `next: see
  the relocation of adr in flight: git diff -- .tessera/registries.toml; then land it, and detect again: tessr setup
  detect adr`;
- `tessr setup detect adr --plan` prints the proposal and exits 0;
- with the relocation landed, `tessr setup detect adr` writes the `exclude`;
- `tessr setup declare docs/specs`, which writes detect's proposal for the Registry it declares, is never refused
  `E-DETECT-MIXED`;
- with no change in flight, `adr` holding `PROP-1` and `PROP-2`, `docs/adr/README.md` tracked and unregistered, and a
  proposal for `adr` that changes its `file_name`, its `document` table and its `exclude` (adding `README.md`)
  together, `tessr setup detect adr` writes the `exclude` alone, prints `would also propose
  registries.adr.storage.file_name: …, after this part lands` and the same for `document`, and its `next:`, run as
  printed, lands that part through the commit hook and runs `tessr setup detect adr` again, which writes the
  `file_name`; the third run writes the `document` table, and a fourth prints `no change to the configuration`; no
  commit of that route is refused, in Local mode and with a remote; for a Registry with no entry, the same proposal is
  written whole in one run.

## AC-345 — A Registry that holds no Entry is redeclared in one commit, and adopt waits for the configuration in flight

On a fixture with a remote whose default branch declares `adr` at `docs/adr`, its Ledger at counter 0 with no row,
`docs/adr` an empty folder, and holds `technical_docs/adr/001-a.md`, `002-b.md` and `README.md`, a link in `001-a.md`
to a missing file:
- `tessr registry move adr --path technical_docs/adr` stages `path = "technical_docs/adr"` and `check_links = false`,
  and removes `docs/adr`; `tessr setup detect adr` then writes `file_name = "{n:03}-{title}.md"` and `exclude =
  ["README.md"]`; one commit of both passes the commit hook, its stamp's configuration naming `redeclares adr`;
- before that commit lands, `tessr adopt technical_docs/adr` exits 1 with `tessr: error[E-ADOPT-CONFIG]:
  technical_docs/adr: your working tree's configuration changes registries.adr.storage.exclude,
  registries.adr.storage.file_name, registries.adr.storage.path, and an adoption grants for good; expected the configuration of the default branch,
  found a change in flight.` and `  next: commit the change to .tessera/registries.toml and push it to origin main,
  then adopt again: tessr adopt technical_docs/adr --plan`, and writes no Ledger;
- once landed, `tessr adopt technical_docs/adr` prints `adopted ADR-1<TAB>technical_docs/adr/001-a.md<TAB>(at
  convergence)` and the same line for `ADR-2`, its convergence writing the projection of a Ledger that has granted no
  number, no line for `README.md`, and `check` reports no `E-LINK-TARGET` in `technical_docs/adr`;
- the same commit on an `adr` holding one Ledger row is refused `E-CHECK-RELOCATE`, as before;
- the same redeclaration with `citations.exclude` changed too is refused `E-CHECK-DECLARE`, whose message reads `the
  judged tree redeclares adr and also changes citations.exclude`, never `declares adr`;
- with `docs/adr/draft.md` committed and unadopted, `tessr registry move adr --path technical_docs/adr` exits 0, moves
  no file, prints `stays: docs/adr/draft.md (no entry: adopt it where its registry is, or move it yourself)`, keeps
  `docs/adr`, and is never refused `E-MIGRATE-STATE`;
- with `policy.adopt_on_commit = true` on the default branch, a commit staging the redeclaration and a new
  `technical_docs/adr/003-c.md` adopts nothing: the hook prints `withheld<TAB>technical_docs/adr/003-c.md<TAB>(the
  commit changes registries.adr.storage; adopt it once the change lands)`, and no Ledger ref moves;
- with `technical_docs/adr/notes.md` also on the default branch, a name the template does not number, so that the
  projection decides nothing and the Ledger is read as it stands, that commit, with or without the policy,
  is refused `E-ENTRY-UNREGISTERED` at `technical_docs/adr/003-c.md`, its
  `next:` `git restore --staged -- technical_docs/adr/003-c.md && git commit -m "Change the storage of adr" && git push
  origin main && tessr adopt technical_docs/adr/003-c.md`, which, run as printed, passes the commit hook, lands the
  redeclaration and adopts the file, no command of the route refused; in Local mode the same line holds no push; on
  another branch in Local mode it reads `(merge or cherry-pick)`; `tessr check --tree <that commit>`, the commit made
  with `--no-verify`, gives the same finding with `next: land the change to registries.adr.storage without
  technical_docs/adr/003-c.md first, then adopt again: tessr adopt technical_docs/adr/003-c.md --plan`.

## AC-346 — A field name read from bold text drops its trailing white space, for detect and for the shape judge alike

On a registry whose 3 entries hold `**En clair :**`, `**En clair :**` (U+00A0 before the colon) and
`**En clair :**` (U+202F), each with `**Domain:**`:
- `tessr setup detect --plan` proposes the fields `En clair` and `Domain`, and no field name ends in white space;
- with a shape requiring the field `En clair`, all 3 entries pass `check --tree staged`, and an entry holding only
  `**En clair2 :**` is refused `E-SHAPE-FIELD`;
- `name = "En clair "` in a declared shape is read as `En clair`.

## AC-347 — setup detect reads only what a template reads: padding from the number field, no date as a number, no number twice, and no proposal it would refuse

- `technical_docs/design_notes` holding `DN-021-a.md`, `DN-102-b.md` and `DN-119-plan-v0.md`: `tessr setup declare
  technical_docs/design_notes --key design-notes --prefix DN --plan` proposes `file_name =
  "{PREFIX}-{n:03}-{title}.md"`, lists the three numbered 21, 102 and 119, prints no `rename:` line, and its `next:`
  (without `--plan`) does not start `run each rename: line above`;
- `technical_docs/audits` holding `01-a.md`, `02-b.md` and 5 files `2026-08-18-v1.md` to `2026-09-01-v5.md`: under
  whatever template the proposal keeps, no dated file is numbered, each dated file's coverage reads `not numbered (a
  date)`, and no plan of `declare`, `detect` or `adopt` maps two files to one number;
- a folder holding `3-a.md` and `3-b.md` is proposed no template numbering both;
- `technical_docs/bibles` holding `style.md` and `voice.md`, each with two `## Rules` sections: `tessr setup declare
  technical_docs/bibles --key bibles --prefix BIB --plan` exits 0 with the coverage line `shape: not proposed: two
  sections share the title "Rules"`, and the declaration without `--plan` exits 0 and passes `tessr setup validate
  --worktree`.

A number two files state bars no template, and is asked about. On a folder `text` declared with the
prefix `RFC`: 645 files `<nnnn>-<title>.md`, each stating a number of its own, `2071-a.md` and `2071-b.md`, and nine
files under `text/3392-x/` whose names state no number:

- `tessr setup declare text --prefix RFC --plan`, `tessr init --plan` and `tessr setup detect rfc --plan` propose
  `file_name = "{n:04}-{title}.md"` and no `rename:` line; each prints `duplicate: RFC-2071 is stated by 2 files, none
  numbered: text/2071-a.md, text/2071-b.md` and proposes `exclude = ["2071-a.md", "2071-b.md"]`;
- the first `tessr init` after that draft lands adopts 645 files and neither of the two, and `tessr check --tree
  default` exits 0; with `2071-a.md` then taken out of `exclude` and that change landed, `tessr adopt text/2071-a.md`
  adopts it as `RFC-2071`;
- `3-a.md` and `3-b.md` alone are still proposed no template that numbers either; `1-x.md`, `2-y.md`, `3-a.md` and
  `3-b.md` keep the incumbent, and the coverage prints `not proposed: {n}-{title}.md numbers 2 files and finds 2
  duplicates of them`;
- when no challenger is eligible and one numbers more files than the incumbent while refusing a name, the coverage
  prints, for the one that numbers the most, `not proposed: <template> numbers <N> files and refuses <R> (<first refused
  path> …)`;
- a number a Ledger row already binds to one of two files that state it makes no `duplicate:` line, and nothing is
  proposed for either file;
- a first configuration that declares `{n:04}-{title}.md` with both files left candidates: the commit is refused with
  one `next:`, `if both are records, rename one to a name stating no number: git mv text/2071-b.md <new path>; if one is
  not: exclude it in registries.rfc.storage.exclude`, and prints no `notice[config]`;
- with no terminal, `tessr setup declare text --prefix RFC --plan` ends its coverage with `record: when one file of a
  duplicate is the record, name it: tessr setup declare text --prefix RFC --record <path>`; given `--record
  text/2071-b.md`, or `--record 2071-b.md` run from `text/`, the proposal is `exclude = ["2071-a.md"]`, prints no `record:` line, and the first `tessr setup
  converge` after it lands adopts `text/2071-b.md` as `RFC-2071`; `--record` naming a file of no duplicated number, or
  both files of `RFC-2071`, exits 1 with `E-DECLARE-RECORD` and writes no file.

An Entry's own folder holds no records. On a folder `text` holding `0001-one.md`, `0002-two.md`, `0003-council.md` and,
under `text/0003-council/`, `motivation.md` and `council-ja.md`, `tessr setup declare text --prefix RFC --plan` proposes
`candidates = "named"` beside `file_name = "{n:04}-{title}.md"`, prints `candidates "named": every file the template
does not name lies in an entry's own folder (text/0003-council/)` and `not candidates: 2 files the template does not
name (0003-council/council-ja.md …)`, and no `hint:`; once declared and landed, `tessr setup converge` adopts the three
entries and `tessr check --tree default` exits 0. With `text/drafts/idea.md` or `text/0009-orphan/idea.md` added (no
`0009-orphan.md`), the proposal keeps every file a candidate and prints the hint; so does `tessr setup detect --plan` on
the same folder once its Registry, declared without `candidates`, has a Ledger.

## AC-348 — A changed configuration names the agent files it leaves stale

On a fixture with a remote, `main` checked out, where `tessr setup agents` has written and committed its files for
`adr` at `docs/adr`, `adr` holding entries, a folder `technical_docs`, a folder `docs/specs` holding
`wire-format.md`, the commit hook installed, and no `[mcp]` table in the committed configuration:
- `tessr registry move adr --path technical_docs/adr` ends with `next: tessr setup agents`, and `tessr status` then
  prints `notice[agents]: CLAUDE.md, llms.txt, .claude/skills/tessera/SKILL.md name another configuration`, then
  `next: tessr setup agents`;
- that command, run as printed, rewrites those three files from the working tree's configuration, so each names
  `technical_docs/adr`, answers `[mcp]` `deferred`, since the configuration differs from the default branch's, and
  writes no `[mcp]` table, and ends with `next: git add CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md && git commit -m "Set up
  Tessera for agents" && git push origin main`; `tessr status` then prints no `notice[agents]`;
- that `next:`, run as printed, makes one commit holding the staged move and the three files, which passes the commit
  hook; at that commit, the files name `technical_docs/adr` and the configuration declares it;
- with the working tree's configuration invalid, `tessr setup agents` refuses with `tessr setup validate --worktree`'s
  code and `next:`, and writes nothing;
- `tessr setup declare docs/specs --prefix SPEC`, whose write leaves the three files stale, ends with `next: tessr setup
  agents && git add .tessera/registries.toml CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md && git commit -m
  "Declare Tessera registries" && git push origin main && tessr adopt docs/specs --plan`; run as printed and followed
  by the apply its plan names, it makes one commit holding the declaration and the three files, which passes the
  commit hook, and adopts `docs/specs`; at that commit, the files name `specs`; `tessr status` then prints no
  `notice[agents]`;
- `tessr setup detect`, writing a change that leaves a file stale, starts its `next:` with `tessr setup agents && ` and
  adds the stale files after `.tessera/registries.toml` in its `git add`, the rest of its line unchanged; a write that
  leaves every file equal adds nothing;
- with `llms.txt` deleted and committed so, no command of this criterion counts it stale, names it in a
  `notice[agents]`, adds it to a `git add`, or creates it: `tessr setup agents` and the `declare` chain update the
  other files alone, and `git status --short` then lists no untracked `llms.txt`; `git checkout HEAD~1 -- llms.txt`
  followed by `tessr setup agents` brings it back up to date;
- with every file `tessr setup agents` manages deleted, its block removed from `CLAUDE.md` included, `tessr setup
  agents` writes them all, and `tessr init`'s last line names it until it does;
- with no configuration on the default branch, `tessr setup agents` refuses `E-CONFIG-SOURCE`, and `tessr setup
  declare`'s `next:` holds no `tessr setup agents`.

## AC-349 — An Address in a prefix no Registry declares is refused as such, its next line the declaration

On a fixture declaring `adr` alone, holding `technical_docs/design_notes/DN-108-a.md` and `DN-109-b.md`:
- `tessr resolve DN-108` exits 1 with `tessr: error[E-RESOLVE-ADDRESS]: DN-108: DN is a prefix no registry declares;
  expected an address with a declared prefix (ADR), found DN.` and `  next: declare the registry of DN first, its key
  permanent and its prefix taken for good once its ledger exists: tessr setup declare technical_docs/design_notes
  --prefix DN`;
- with no folder whose names state `DN`, the command reads `tessr setup declare <folder> --prefix DN`;
- `brief DN-108` and the MCP door's resolve give the same `next`;
- text that is no Address under any prefix, such as `ADR 6`, is still refused as text that does not parse.

## AC-350 — The working tree and the staged tree give the same findings on the same bytes, and the working tree prints each unfinished finding it allows

On a fixture declaring a temporary File registry `tasks` and a durable `rulings` whose shape requires the field
`Date`, a working tree adding a ruling that cites `JOB-1` and `JOB-2` and holds no `Date`, the index equal to the
working tree:
- `tessr check` exits 1 and prints `3 unfinished findings in 1 file, which a commit refuses`, then on standard error
  `tessr: notice[unfinished]: E-CITE-FROM: <the staged message>` twice and `tessr: notice[unfinished]: E-SHAPE-FIELD: <the
  staged message>` once, each followed by its `next:`;
- `tessr check --tree staged` exits 1 with exactly those 3 findings, each the same text as its notice once
  `notice[unfinished]: <CODE>: ` reads `error[<CODE>]: `;
- on every fixture of `tests/citations/test_check_worktree_staged.py`, the set of (code, location) of `--json`'s
  `unfinished` and `errors` in the working tree equals the set of `errors` of the staged tree, the unfinished codes being
  those of C3 and C6, `E-CITE-FROM`, `E-CITE-PROVISIONAL`, `E-CITE-NAME-RETIRED` and `E-MOVES-DRAFTING`, and every byte alike but the
  judged tree's name in `E-LINK-TARGET`'s message;
- with an untracked candidate judged too, the verdict reads `3 unfinished findings in 1 file, which a commit refuses
  (1 untracked file checked)`;
- `✓ 0 findings` with no clause is printed only when a commit of those bytes passes;
- with a directory registry `notes` declaring `shape.cited_from = ["notes"]`, a ruling line citing `NOTE-1.old`,
  committed while `NOTE-1` held `## Old`, after a commit retitling that heading `## New`: the Citation's one verdict is
  `E-CITE-FROM`, an unfinished notice in the working tree and refused when staged, and `tessr fix` rewrites it to
  `NOTE-1.new` all the same; `E-CITE-FROM` remains its verdict; with an ignore entry accepting that `E-CITE-FROM` at
  `NOTE-1.old`, the Citation shows `E-CITE-STALE` with `next: tessr fix`, and after the fix the entry is `E-IGNORE-STALE`
  and `NOTE-1.new`'s `E-CITE-FROM` is reported, the ignore list byte-unchanged.

## AC-351 — On a repository shaped as a real documentation repository, the next lines from tessr init adopt its decision records and design notes in place, with no document modified

A fixture generator, holding no text of that repository, builds with fixed commit dates a repository with a bare remote:
- `technical_docs/adr/`: `README.md` and 40 records `001-<slug>.md` to `040-<slug>.md`, titled `# ADR-<n> — <title>`
  for 1 to 28 and `# ADR-0<nn> — <title>` for 29 to 40, each holding `**En clair :**` and `**Domain:**`, a `## Context`
  heading, 1 to 3 `## ADR-<n>.D<k> — <title>` headings, and in 6 of them `## ADR-<n>.O1 — <title>`;
- `technical_docs/design_notes/`: 67 notes `DN-<nnn>-<slug>.md`, numbers 1 to 163, one title holding a `v0`; 66
  further numbers added and deleted on the first-parent history before the end;
- `technical_docs/history/adr-v1/`: 20 records `0001-<slug>.md` to `0020-<slug>.md`, numbered 1 to 20 in a former
  numbering that overlaps today's 1 to 40, 17 titled `# ADR 0001: <title>` and 3 titled `# ADR 0018 — <title>`, citing
  their own numbering 30 times as `ADR-00<nn>`, padded to 4 digits; and beside them `technical_docs/history/1.9.0.md`
  and `1.9.1.md`, unnumbered release notes citing `ADR-006` twice each, padded to the template's 3 digits, which a
  judged history would hand to `tessr fix`;
- `technical_docs/studies/001-<slug>.md` and `002-<slug>.md`, the first citing `ADR-0015` twice;
- 5 sections `## ADR-<n>.D<k>` of today's records, each cited from another file, then retitled and their body edited
  by one commit before the first `init`;
- `technical_docs/audits/`: 5 dated `YYYY-MM-DD-vX.md` and 2 `NN-<slug>.md`, citing drained notes;
- `technical_docs/change_requests/`: 10 files `CR-<n>-<slug>.md`;
- `technical_docs/bibles/`: 2 unnumbered files with duplicate section titles;
- `.claude/hooks/edit_check_hook.py` citing a drained note, and `scripts/test_fixture.py` citing `DN-9999`;
- `scripts/gate/fixtures.py`, a script of deliberate fixtures: 3 ids `ADR-006` padded to the template's 3 digits and
  2 fake ids `ADR-9999`;
- across the tree, 300 citations `ADR-<n>.D<k>`, citations of `ADR-<n>` and `DN-<n>`, 12 citations `ADR-0<nn>` padded
  to the template's 3 digits outside titles, and `README.md` linking `../sibling-repo/README.md`.

With its answers written, `tessr init --plan` prints a `not declared:` line for `change_requests` naming `--prefix
CR`, and one for `audits` and one for `studies` naming `--prefix <PREFIX>`; prints for `history/adr-v1` `would exclude:
technical_docs/history/adr-v1 holds 20 numbered documents titled under ADR, the prefix of adr at technical_docs/adr:
"technical_docs/history/adr-v1/**" is in citations.exclude`, a line naming no `tessr setup declare` and advising nothing; prints none for `bibles` or `.claude`; then prints `would write
.tessera/registries.toml:` and the draft, which declares `adr` at `technical_docs/adr` (`{n:03}-{title}.md`, `exclude =
["README.md"]`, the `{id}.{label} — ` heading rule with `unlabelled = "default"`) and `design-notes` at
`technical_docs/design_notes` (`{PREFIX}-{n:03}-{title}.md`), with `technical_docs/history/adr-v1/**` in `[citations]
exclude`; prints no `drafted` line, no `drafted adr at docs/adr` line, no `rename:` line and no `next:`; writes
nothing; and exits 0. Its debt question names one unit per folder holding findings, each with the default `debt`.
Then, saving the `"draft"` of `tessr init --plan --json` as `.tessera/registries.toml` with the
second numbering's pattern `technical_docs/history/adr-v1/**` widened to `technical_docs/history/**`, and the lines
of the `technical_docs/history` unit deleted from `[citations] debt`, as its comment says, and running
`tessr init` and only each command a `next:` line prints, as printed:
- the first `init`, over the draft not landed yet, writes nothing, is refused `E-CONFIG-SOURCE` and exits 1, and its
  `next:` names the landing of `.tessera` on `main`;
- `tessr init --plan` prints these `not declared:` lines, then `would write .tessera/registries.toml:` and the draft,
  with `technical_docs/history/adr-v1/**` in `[citations] exclude`, no `drafted` line and no `next:`, and writes
  nothing;
- the second `init` creates both ledgers: `adr` counter 40, `ADR-1` to `ADR-40` bound, `README.md` unnumbered;
  `design-notes` 67 bound and 66 removed, counter 163; it creates no folder `docs/adr`;
- `tessr setup agents` and its `next:` land;
- `git diff --stat <first commit> HEAD -- technical_docs` is empty, and no command run was typed by hand;
- `tessr check` then exits 0, its `debt:` line counting every finding below, and `tessr check --debt` reports 0
  `E-CITE-SECTION`, 0 `E-CHECK-LEDGER`, 0 `E-CITE-IDENTITY`, the 5 retitled sections'
  citations resolving, no finding on an Entry's title line, no finding under `technical_docs/history`, `E-CITE-PADDED`
  15, the 3 of `scripts/gate/fixtures.py` each with `next: if it means ADR-6, write ADR-6; if it is a fixture, list
  its file in citations.exclude`, `E-CITE-WIDTH` exactly at the study's 2, `E-LINK-TARGET` 1, `E-CITE-REMOVED` exactly
  at the citers of drained notes outside history, and `E-CITE-UNKNOWN` exactly at `DN-9999` and the script's 2, each
  of those 3 `next:` `tessr system fetch && tessr check --fetched`, the line AC-369 gives an id above the view before a fetch: the 3 are debt, and debt starts no fetch; `tessr fix --plan` plans none of the 12, each in a debt file,
  and prints `fix: 0 planned, 0 not planned, 12 in debt not planned (each has one rewrite: tessr check --debt lists
  them)`; `tessr fix --plan .` at the repository root rewrites the 12 `E-CITE-PADDED` of markdown
  files alone, its diff touching no file under `technical_docs/history` and no line of `scripts/gate/fixtures.py`; these leftover findings are the replay's expected end state, none of them followed; `tessr resolve ADR-6.D1` resolves; `tessr brief DN-13` prints its last text;
- the whole replay, run twice from fresh fixtures, prints the same bytes.

## AC-352 — The horizon bounds every read of Tessera, is moved by tessr setup horizon, verified and landed alone, never moves back, and names every number it frees

On a fixture with a remote, the configuration at the schema that admits `[horizon] start`, whose default branch's
first-parent history holds, in order: commit 1 adding `docs/notes/NOTE-1.md` and `docs/notes/NOTE-13.md`; commit 2
deleting `docs/notes/NOTE-13.md`; commit 3 adding `docs/specs/SPEC-1.md` and `docs/specs/SPEC-2.md`; commit 4 deleting
`docs/specs/SPEC-2.md`; commit 5 declaring `notes` (prefix `NOTE`, directory `docs/notes`), converged, `NOTE-13`
recorded removed; and a floor `refs/tessera/floor/OLD` at 4 whose one `purged` line is `old\t<head>\t4\t<commit 1>`,
the purge of a Registry `old` that no configuration declares any more; `docs/specs` declared by no Registry:
- `tessr setup horizon <commit 5> --plan` prints `notice[horizon]: old: the horizon <commit 5 sha12> frees OLD-1
  to OLD-4 (the floor ref of OLD at 4, and 0 deleted files, lie behind it); an old id outside the repository now points at
  a different document` and `notice[horizon]: docs/specs: the horizon <commit 5 sha12> frees the numbers 1
  deleted files stated (2 to 2), for a registry declared there from now on`, no line for `notes`, whose Ledger keeps
  `NOTE-13`, and writes nothing; without `--plan` it writes `start = "<commit 5, 40 hex>"` under `[horizon]`, prints
  the same lines, then `wrote the working-tree configuration (not committed)` and `next: git add
  .tessera/registries.toml && git commit -m "Move the horizon to <commit 5 sha12>" && git push origin main`,
  which, run as printed, passes the commit hook, which prints the same notices;
- once landed as commit 6, `tessr setup converge` writes one commit on each Ledger, its `op` `start <commit 5>` and its `start`
  file `<commit 5>`; a second `tessr setup converge` writes none;
- refused `E-CHECK-START` (exit 1, at `.tessera/registries.toml#horizon.start`, before C2), and by `tessr setup horizon`
  before any write: a commit of a merged branch, no first-parent commit; `<commit 4>` after that landing, `found`
  `<commit 4 sha12>, which does not descend from the horizon <commit 5 sha12>`, with `next: tessr fix` on a
  configuration that declares it, after which the configuration holds `<commit 5>` again and `check` exits 0, and
  from `tessr setup horizon <commit 4>`, which writes nothing, with `next: name a first-parent commit after the
  horizon: git log --first-parent --format=%H <commit 5, 40 hex>..origin/main`, which runs as printed and lists
  commit 6; the key removed, refused the same way; a start beyond
  the declared identity baseline, its `next:` naming the identity baseline's move first; a start at a commit whose
  `check` gives an `E-CITE-STALE` with segments; a start beyond a proven move `tessr sync` has not recorded, `next:
  tessr sync`; a start moved in the same commit as an edit of a Registry's `title`, its `next:` naming the title first;
- `tessr setup horizon <commit 6>` with another configuration change in the working tree refuses `E-HORIZON-MIXED`,
  writing nothing, its `next:` landing that change first;
- a branch forked at commit 4 that never changes the start, merged after the move, is judged with `<commit 5>` and not
  refused for the start it inherited;
- the default branch rewritten by a force-push so that its configuration reads `start = "<commit 4>"`: `check --tree
  default` exits 1 with `E-CHECK-START` against the start the Ledgers record, `next: tessr fix`, and `tessr setup
  converge` refuses `E-CONVERGE-START` and writes no Ledger commit; `tessr check` in a clone whose working tree is at
  that tip is refused the same way, as a move back, not read as inheriting the start its merge base declares, and
  `tessr fix` there writes `<commit 5>` back, after which `check` exits 0;
- on a variant whose Desired state also declares `old` under the prefix `ARC` (directory `docs/arc`, its Ledger
  absent, `docs/arc/ARC-1.md` added by commit 1 and deleted by commit 2), `tessr setup horizon <commit 5> --plan`
  prints two lines labelled `old:`, `old: the horizon <commit 5 sha12> frees ARC-1 to ARC-1 (1 deleted files lie
  behind it); …` first, then the floor's `OLD-1 to OLD-4` line, and drops neither;
- with the start at commit 5, a Citation line written at commit 2 and held unchanged since is introduced at commit 5,
  and no `E-CITE-HISTORY` arises for a commit behind it;
- in a clone fetched with `git fetch --shallow-since` to commit 5, `check` exits as in a full clone, with no
  `E-CHECK-SHALLOW`; fetched to commit 6 alone, it exits 2 with `E-CHECK-SHALLOW`; with no start declared, every
  shallow clone exits 2 as before;
- two clones at one Coordinate stamp print the same bytes, `--json` included.

A move that frees no number says so, and its plan says what the run would write. For such a move,
`tessr setup horizon <commit> --plan` prints `the horizon <sha12> would free no number`, then `would write the
working-tree configuration`, and writes nothing; the run prints `the horizon <sha12> frees no number`, then `wrote the
working-tree configuration (not committed)` and its `next:`. For a move that frees numbers, each prints its
`notice[horizon]` lines in place of the first line, and the plan still ends `would write the working-tree
configuration`.

## AC-353 — A Registry restarts its numbers from 1 by the purge of its Ledger and a move of the horizon past it, and every next line of the route runs as printed

On a fixture with a remote, at the schema that admits `[horizon] start`, whose default branch declares `plan` (prefix
`PLN`, directory `docs/plan`) with `PLN-1` to `PLN-7` granted and committed, then withdrawn, its files removed, and
converged:
- `tessr ledger purge plan --plan` prints the floor `PLN` at 7 and the default-branch commit P it reads; confirmed, it
  writes `refs/tessera/floor/PLN`, its `purged` line `plan\t<head>\t7\t<P>`, and prints `next: to number PLN from 1
  again: tessr setup horizon <P>, land it, then mkdir -p docs/plan && tessr setup declare docs/plan --key plan --prefix
  PLN; to keep its numbers taken: mkdir -p docs/plan && tessr setup declare docs/plan --key plan --prefix PLN`, P in
  full;
- `tessr setup horizon <P>`, run as printed, prints `notice[horizon]: plan: the horizon <P sha12> frees PLN-1 to
  PLN-7 (the floor ref of PLN at 7, and 7 deleted files, lie behind it); an old id outside the repository now points at a
  different document`, and its `next:`, run as printed, lands the move alone through the commit hook;
- `mkdir -p docs/plan && tessr setup declare docs/plan --key plan --prefix PLN`, run as printed, writes the table; the
  declaring commit's `check --tree staged` exits 0, its Ledger line `plan absent, judged as its initialisation:
  counter 0, adopted none`; its `next:`, run as printed, creates the Ledger, and `tessr mint plan "First again"`
  grants `PLN-1`; `tessr check` exits 0;
- the other route instead, the declaration run with the start not moved: its Ledger line reads `plan absent, judged as
  its initialisation: counter 7, adopted none`, no number recorded removed, every deleted number lying at or below the
  floor, no `notice[horizon]` is printed, and the first mint grants `PLN-8`; a move of the horizon to P after that
  prints `notice[horizon]: plan: the horizon <P sha12> frees PLN-1 to PLN-7, the numbers at or below the floor ref of PLN
  at 7 that no row holds, which adoption no longer refuses; its rows keep every grant; an old id outside the
  repository now points at a different document`, once landed the next mint grants `PLN-9`, and `tessr adopt` of a
  new file stating 3 is no longer refused `E-ADOPT-FLOOR`;
- on the same fixture with `plan` a File registry instead (`storage.kind = "file"`, `docs/plan.md`, its rows
  `PLN-1` to `PLN-7`), withdrawn, its file removed, converged and purged: the landed purge's `next:` reads `to number
  PLN from 1 again, move the horizon and land that move before you declare it again: tessr setup horizon <P>; to keep
  its numbers taken, restore the table declaring plan, which this prints, and land it: git show
  <C>:.tessera/registries.toml`, C in full the last default-branch commit whose
  configuration declared `plan`, and each `git show`, run as printed, prints a configuration holding
  `[registries.plan]`;
- the purge of a Ledger that granted no number writes no floor and prints no `next:`;
- a floor whose `purged` line holds three fields, written by hand, is refused as a malformed floor by the purge, by
  `tessr setup horizon` and by convergence, and no reader takes it for a floor with no commit;
- the start moved to an ancestor of P instead, after the files' deletion: `notice[horizon]` names no `PLN` number, the
  floor's commit P not lying behind it, and the first mint grants `PLN-8`.

## AC-354 — tessr setup clear removes what Tessera installed, plan first and idempotent, and a reinstall starts from the newest horizon ever declared, reopening no number

On a fixture with a remote and a second clone, whose default branch declares `adr` (prefix `ADR`, directory
`docs/adr`, `ADR-1` to `ADR-5` bound, `ADR-3` retired, its file kept, `ADR-4` deleted after S1 and recorded removed),
a Global
registry, the horizon moved at commit S1 after the restart of `plan` of the criterion on restarting numbers
from 1 (`PLN-1` granted again to `docs/plan/PLN-1-new.md` after S1, the old `PLN-1` deleted before S1), `tessr setup
agents` and `tessr setup hooks` run and committed, and a user's own line appended to `CLAUDE.md` outside Tessera's
block:
- `tessr setup clear --plan` exits 0 and prints, each on its line, every tracked file under `.tessera/` to delete, the
  `.gitattributes` block, the blocks of `AGENTS.md`, `CLAUDE.md` and `llms.txt`, every file `tessr setup agents` wrote
  whole, both hooks, `$GIT_DIR/tessera/`, every ref under `refs/tessera/` of the clone and of the remote with its
  head, the witness `refs/tessera/cleared` it would create, the rows a reinstall cannot rebuild (`ADR-3 retired, its
  file stands: adopted active again`), the kept user line of `CLAUDE.md` as kept, and a digest; it writes nothing: the
  working tree, the git index, every ref and the runtime state are byte-unchanged;
- the apply without `--confirm <project name>` refuses `E-CLEAR-CONFIRM`, with another digest `E-CLEAR-MOVED`; the MCP
  door refuses `E-MCP-READONLY`; confirmed, it stops the engine, makes one atomic push deleting every
  `refs/tessera/alloc/*`, `refs/tessera/reset/*` and `refs/tessera/floor/*` ref and creating `refs/tessera/cleared`,
  whose `start` file holds S1, read back by `ls-remote`, deletes the clone's `refs/tessera/` and `$GIT_DIR/tessera/`, removes the hooks it wrote,
  stages every change, leaves every document and the user's `CLAUDE.md` line byte-unchanged, and prints `next: git
  commit -m "Clear Tessera" && git push origin main`, which runs as printed;
- a second `tessr setup clear --plan` prints `nothing to clear`, exit 0, though its own engine wrote its start files
  into `$GIT_DIR/tessera/`, and `tessr setup clear` without `--confirm` prints `nothing to clear`, exit 0, asks
  nothing and writes nothing;
- `tessr init --defaults` then drafts `adr`, prints `horizon: <S1 sha12>, the newest ever declared on main`, writes
  `start = "<S1>"` under `[horizon]`, and prints `to move it further: tessr setup horizon <commit>` just before its
  `next:`, the last line; its `next:` lines, run as printed, converge: `ADR-1`, `ADR-2`, `ADR-3` and `ADR-5` bound,
  `ADR-3` active, `ADR-4` removed, and `tessr mint adr "Six"` grants `ADR-6`, never `ADR-4`; `plan` declared again
  adopts `PLN-1` as `PLN-1-new.md` with no `E-HISTORY-NUMBER`, since the old `PLN-1` lies behind S1;
- once the clear's push has landed and before any reinstall, a branch forked before the clear that still carries
  `.tessera/` with `start` at an ancestor of S1, merged into the default branch, is refused by `tessr check --tree
  <the merge>` with `E-CHECK-START`, `found` naming that ancestor and S1, `next: tessr fix`, after which the merge's
  configuration holds S1 and the check passes the start; so it is in a clone that never fetched
  `refs/tessera/cleared`, by `tessr check --tree HEAD` on that merge and by the commit hook the draft installs,
  `found` naming that ancestor and S1, the start read from the default branch's history;
- the second clone, whose high-water marks name the deleted heads, drops them on its next fetch, reading
  `refs/tessera/cleared`, and mints with no `E-ALLOC-REGRESSION`;
- the reinstall in the second clone, whose view holds the witness after its fetch, reads the witness's start, starts
  no `git log` and opens no connection to the remote, its remote unreachable included; in the clearing clone, whose
  refs the clear removed, as with the witness deleted by hand, the newest-start read starts one `git log` and one
  batch reader and finds S1 too; with the configuration's history rewritten so that its newest start is an ancestor of
  S1 while the witness holds S1, the draft writes that ancestor, and `tessr setup converge`, which fetches, refuses
  `E-CONVERGE-START`, `next: tessr fix`; a second `tessr init --json` after the draft reads the key and starts no `git
  log`; in the clearing clone, the commit of each draft above passes the commit hook the draft
  installed, the rewritten history's included, and after the clear no ref under `refs/tessera/` is in that clone
  until a convergence or `tessr system fetch` fetches; in a third clone that fetched the
  Ledgers before the clear and then pulled the clear with `git pull` alone, holding Ledger heads and no view of the
  witness, the merge of a branch carrying `.tessera/` with `start` at an ancestor of S1 is refused through the
  commit hook, `E-CHECK-START`, `found` naming that ancestor and S1;
- the plan's last line is `to also free the numbers behind this commit: tessr setup horizon <C>`, C the
  default-branch commit it read, in full, and that command, run as printed before the apply, writes the move and
  prints its `notice[horizon]` lines; the apply prints no such line;
- on the same fixture with no horizon ever declared, the clear's witness holds no `start` file; the reinstall
  writes no `[horizon]` key, reads from the root, records `ADR-4` removed again, and `tessr mint adr "Six"` grants
  `ADR-6`, never `ADR-4`; `tessr adopt` of a new file stating 4 refuses `E-ADOPT-NUMBER-TAKEN`;
- with the configuration's history rewritten so that no commit declares a start, the reinstall reads from the root,
  and declaring `plan` again refuses `E-HISTORY-NUMBER` for `PLN-1`, naming the deletion and the re-addition, its
  `next:` `move the horizon past the deletion: tessr setup horizon <deletion, 40 hex>`, which runs as printed;
- in Local mode the remote part is one `git update-ref --stdin` transaction, the clone's `refs/tessera/cleared` is
  kept and its `start` file holds S1, and the apply's last line is `next: git commit -m "Clear Tessera"`, which runs
  as printed;
- with a line added inside Tessera's block of `AGENTS.md`, a line other than a `merge=union` line inside the block of
  `.gitattributes`, and one byte changed in a file of `.claude/skills/tessera/`, the plan names each of those three
  files as kept, and the apply leaves each byte-unchanged;
- in a clone whose default branch, fetched after the clear landed, holds no configuration, while its working tree
  holds none either and its `refs/tessera/` still holds the views it fetched before, `tessr setup clear --plan` lists
  those refs and the hooks, its first line naming the working tree's folder, and `--confirm` with that name applies
  it;
- on a fixture that declares the horizon S1 and holds no Ledger, reset ref or floor, the clear's push creates
  `refs/tessera/cleared` alone, its `start` file S1, and a second run plans `nothing to clear`; with no horizon
  either, the remote part is empty and no witness is created.

The clear also removes the values of AC-320. The clone's part removes every `fetch` value, of any
remote, whose destination starts with `refs/tessera/fetched/`, `refs/tessera/fetched-reset/`,
`refs/tessera/fetched-floor/` or `refs/tessera/fetched-cleared/`: the plan lists each as `remove remote.<name>.fetch
<value>, which tessr setup hooks wrote`, and its digest covers them; the run prints `removed remote.<name>.fetch
<value>` for each and removes no other value; a `git fetch` after the clear creates no ref under `refs/tessera/`.

## AC-355 — A history read never gives one number two documents: a number held again after a gap by another document is refused, and the same document restored is adopted

On a fixture with a remote whose `notes` (prefix `NOTE`, directory `docs/notes`, `file_name =
"{PREFIX}-{n}-{title}.md"`) is not yet declared, and whose default branch's first-parent history holds commit 1 adding
`docs/notes/NOTE-7-a.md` (document X), commit 2 deleting it, and commit 3 adding `docs/notes/NOTE-7-b.md` (document Y,
other bytes):
- a commit declaring `notes` is refused at `check --tree staged` with exit 2, `E-CHECK-LEDGER`, whose `found` names
  `NOTE-7` and whose `next:` is `E-HISTORY-NUMBER`'s; once landed, `tessr setup converge` refuses `tessr:
  error[E-HISTORY-NUMBER]: NOTE-7: docs/notes/NOTE-7-a.md stated 7 until commit <commit 2 sha12> deleted it, and
  docs/notes/NOTE-7-b.md, another document, states it from commit <commit 3 sha12>; expected one document per number in
  the history from the root, found two.`, with `  next: move the horizon past the deletion: tessr setup
  horizon <commit 2, 40 hex>`, and writes no Ledger;
- that `next:`, run as printed, then landed, makes the declaration and the convergence pass, adopting `NOTE-7` as
  `NOTE-7-b.md`;
- the same document restored instead, commit 3 adding `NOTE-7-a.md` with the bytes it had, or with its line endings
  CRLF, or with one link destination changed: no refusal, `NOTE-7` adopted; with commit 4 deleting it again, `NOTE-7`
  recorded removed;
- a rename with no gap, commit 2 renaming `NOTE-7-a.md` to `NOTE-7-c.md` and editing it in the same commit: no refusal,
  one identity, `NOTE-7` adopted as `NOTE-7-c.md`;
- X and Y both deleted by commit 4, `NOTE-7` held by no file of B: the read still refuses `E-HISTORY-NUMBER`;
- with `[horizon] start` at commit 2, the read sees Y alone and adopts it.

The comparison's strictness is provisional: the replay on a real documentation repository counts the documents restored with an edit before
this is built, and this criterion's restore bullet is ruled again then.

## AC-356 — tessr system lists completion and complete, and the short help's system line names shells

In a repository with no engine running:
- `tessr help` prints the short help of AC-283 with one line changed: `  system     what editors, agents, shells, the
  commit hook and CI run`; `tessr help --all` prints it with, under `system`, the lines `    completion  print the
  script your shell loads to complete tessr` and `    complete    the words that complete a command line, for that
  script`, in the command table's order; no line is longer than 79 characters;
- `tessr system -h` lists `completion` and `complete` with the same lines, and `tessr system completion -h` and
  `tessr system complete -h` each print their own help and exit 0;
- `tessr completion bash`, `tessr complete`, `tessr setup completion bash` and `tessr system completion bash --json`
  are each refused `E-CLI-USAGE`, exit 1, as any unknown word or option is;
- the test reads every one of these lines from the command table the parser is built from, never from a copy.

## AC-357 — tessr system completion prints a script for bash, zsh or fish with no repository and no engine, and on a terminal names the line that loads it

Run in a directory that is no git working tree, with no engine running for any clone:
- `tessr system completion bash`, `tessr system completion zsh` and `tessr system completion fish` each exit 0,
  print a non-empty script on standard output and nothing on standard error when standard output is a pipe, start no
  engine (no engine process exists after the run) and run no git command;
- two runs of one build print the same bytes; the script runs no `tessr` command but `tessr system complete --`,
  and holds no other command, option, Registry key or id of `tessr`: every candidate comes from the callback;
- `tessr system completion powershell`, `tessr system completion` and `tessr system completion bash zsh` are
  refused `E-CLI-USAGE`, exit 1, nothing on standard output;
- with standard output a terminal, the same script, then on standard error `tessr: notice[completion]: load it in
  every new shell, and in this one:` and a `next:` line; for bash it is `next: grep -qxF 'source <(tessr system
  completion bash)' ~/.bashrc || echo 'source <(tessr system completion bash)' >> ~/.bashrc && source <(tessr system
  completion bash)`, for zsh the same with `~/.zshrc` and `zsh`, for fish `next: mkdir -p
  ~/.config/fish/completions && tessr system completion fish > ~/.config/fish/completions/tessr.fish`; each, run as
  printed twice in its shell with a fresh home directory, leaves exactly one loading line in the file it writes, and
  a Tab in a new shell then completes `tessr sys` to `tessr system`;
- `tessr system completion -h` prints those three lines;
- in a repository where `tessr init` and `tessr setup agents` complete their work, neither prints `completion`, and
  neither writes a file outside the repository.

## AC-358 — tessr system complete answers the words after -- in one fixed format, exits 0 and writes nothing on standard error, whatever the words

In a fixture repository with an engine running, and again in a directory that is no git working tree:
- `tessr system complete -- sys` prints `words`, then `system`, a tab, `word`, a tab, `what editors, agents, shells,
  the commit hook and CI run`, and nothing more; `tessr system complete -- ''` lists every top-level command and
  `help`, in the short help's order, `help` last;
- every answer's first line is `words`, `words <coordinate> <ledger digest>` for an answer read from the engine,
  `files`, `folders` or `unanswered`; under `words`, each line is a candidate, a tab, `word` or `stem`, a tab and a
  description holding no control character; under the other modes nothing follows;
- a Registry title holding a tab, written in the fixture, is described with a space in its place;
- for each of these word lists the callback exits 0, writes nothing on standard error, and prints a first line of
  the four modes: no word; `''`; `frob ''`; `--json`; `-h`; `system complete -- ''`; `brief`, `ADR-`; `brief ''`
  with the fixture's configuration unreadable; `mint "unterminated`; a word of 10 000 bytes; a word that is not valid
  UTF-8; `status --offset x ''`;
- `tessr system complete sys` without `--` answers as with it, and `tessr system complete --frob` without `--` is
  refused by the parser on standard error, as any command's unknown option is.

## AC-359 — Every group, command, subcommand and option completes by prefix from the parser that parses them, and an operand with no completion kind fails the build

In a directory that is no git working tree, with no engine running, each answer's first line `words`:
- `tessr sys` proposes `system`, `tessr s` proposes `setup`, `status`, `sync` and `system` in the short help's
  order, `tessr system ` proposes `mcp`, `lsp`, `hint`, `graph`, `engine`, `index`, `fetch`, `pre-commit`,
  `completion`, `complete` in the table's order, `tessr system engine s` proposes `status` and `stop`, `tessr fix ` proposes
  `renumber`, `confirm` and `name`, and `tessr help sys` and `tessr help system en` propose `system` and `engine`;
  each described by the line `tessr help --all` prints for it;
- `tessr check --` proposes `--changed`, `--code`, `--color`, `--debt`, `--fetched`, `--help`, `--json`, `--path`,
  `--propose`, `--tree` and `--verbose` in byte order, each described by its help; `tessr check ` proposes the same,
  `check` taking no operand; `tessr - ` proposes nothing, and `tessr -` proposes `--help` and `--version`; `tessr help
  -` proposes `--all`;
- `tessr mint adr --alias x --` still proposes `--alias`, which repeats; `tessr check --code E-CITE-UNKNOWN --` still
  proposes `--code`, and `tessr check --path docs --` `--path`, both repeating; `tessr check --json --` no longer
  proposes `--json`; `tessr check -h ` proposes nothing; `tessr frob ` and `tessr setup frob ` propose nothing;
- a command added to the command table in a test build, with one option and one operand of kind `choice`, completes
  its name, its option and its choices with no other edit;
- a test build that declares an operand, or an option that takes a value, with no completion kind fails when the
  parser is built, naming the command and the operand, as the table's build fails on a line too long for the help;
- every operand and valued option of the build is listed with its kind by a walk of the parser, and that list equals
  the one the decision record states, kind by kind.

## AC-360 — A closed set of values completes from the parser, a path is left to the shell's own completion, and no other position falls back to file names

In a directory that is no git working tree, with no engine running:
- `tessr init --preset ` proposes `decisions`, `planning`, `full`; `tessr init --preset=p` proposes
  `--preset=planning`; `tessr check --color ` proposes `auto`, `always`, `never`; `tessr system completion ` proposes
  `bash`, `zsh`, `fish`; `tessr system mcp ` proposes `close`, `open`, `status`, each with its action's line;
  `tessr system hint --hook ` proposes `claude-code`; `tessr ledger reset adr --unknown ` proposes `released`; `tessr
  brief ADR-1 --list ` proposes `cites`, `cited-by`, `outside-policy`; each first line `words`, the values in the
  parser's declared order;
- `tessr check --code E-CITE-` proposes every code of the build's catalog that begins with `E-CITE-`, in code order,
  each described by the first sentence of its meaning, and no family; `tessr check --code ` lists the catalog by
  its continuations when it holds more than 200 codes; neither reads the engine;
- `tessr adopt `, `tessr adopt a.md `, `tessr relink ADR-1 `, `tessr check --propose `, `tessr check --path `, `tessr
  mint lexicon x --in ` and `tessr registry move adr --path ` answer `files`; `tessr setup declare ` answers
  `folders`;
- `tessr mint adr `, `tessr retire ADR-1 --reason `, `tessr status adr --offset `, `tessr ledger reset adr
  --confirm `, `--digest `, `--include ` and `--floor `, `tessr ledger purge ` and `tessr system
  hint ` each answer `words` with no candidate, and the scripts of
  bash, zsh and fish then offer no file name.

## AC-361 — Registry keys, ids with their titles, sections, declared names and revisions complete from one engine read, the ids and sections as the editor's completion lists them

On a fixture with Registry `adr` (prefix `ADR`, `ADR-1` to `ADR-12` bound, `ADR-3` retired, `ADR-4` released,
`ADR-6` with sections `1`, `2`, `2.1`, `10`), Registry `ac` (prefix `AC`), the Global registry `lexicon` (prefix
`TERM`) declaring `Desired state` with alias `desired`, branches `main` and `topic`, tag `v1`, and a warm engine:
- `tessr brief AD` proposes the stem `ADR-` described `Architecture decision records`; `tessr brief ADR-` proposes
  `ADR-1` to `ADR-12` in ascending number, `ADR-4` left out, `ADR-3` described `retired: <its title>`, every other
  id described by its title; `tessr brief ADR-1` proposes `ADR-1`, `ADR-10`, `ADR-11`, `ADR-12`;
- `tessr brief ADR-6.` proposes `ADR-6.1`, `ADR-6.2`, `ADR-6.10` in document order with their titles; `tessr
  resolve ADR-6.2.` proposes `ADR-6.2.1`; `tessr resolve ADR-6` proposes the word `ADR-6` and the stem `ADR-6.`
  described `3 more`, and `tessr resolve ADR-3.` proposes nothing;
- for each text `ADR-`, `ADR-1`, `ADR-6.` and `ADR-6.2.`, the shell's candidates and descriptions are, in order, the
  Address the editor's completion would insert at the end of a line holding that text and the title it shows;
- `tessr retire ` and `tessr relink ` propose the stems `AC-` and `ADR-`; `tessr retire ADR-6.` proposes
  nothing, `entry` taking no section;
- no answer holds `TERM-`, the Global registry's prefix: `tessr brief T` proposes no stem, and `tessr brief TERM-`,
  `tessr brief TERM-1`, `tessr retire TERM-` and `tessr fix renumber TERM-` each answer `words` with no candidate,
  the names `lexicon` binds still bound to their numbers;
- `tessr brief D` proposes `Desired state`, described by its meaning, and `tessr brief d` proposes `desired`,
  described `alias of Desired state`; `tessr brief ''` proposes `AC-`, `ADR-`, then `Desired state` and `desired` in
  byte order; `tessr retire --name ` proposes the two names alone;
- `tessr fix renumber ADR-6.` proposes `ADR-6.1`, `ADR-6.2`, `ADR-6.10` as stems; `tessr fix renumber ADR-6.9=ADR-6.`
  proposes `ADR-6.9=ADR-6.1`, `ADR-6.9=ADR-6.2`, `ADR-6.9=ADR-6.10`, and `tessr fix renumber ADR-6.9=` proposes
  `ADR-6.9=AC-`, `ADR-6.9=ADR-`, then `ADR-6.9=-` described `a section dropped on purpose`;
- `tessr status `, `tessr mint ` and `tessr setup detect adr ` propose `ac`, `adr`, `lexicon` in the order `tessr
  status` lists them, each described by its title; `tessr check --tree ` proposes `default`, `worktree`, `staged`,
  `HEAD`, `main`, `topic`, `v1`, and `tessr brief ADR-1 --tree t` proposes `topic`;
- each answer's first line is `words <tree>:<commit>[:<digest>] <ledger_digest>`, the engine's `coordinate` written
  as one word and its `ledger_digest`, and the engine received
  exactly one request per Tab, `POST /v1/complete` with `kind` and `word`;
- the editor's `POST /v1/complete` with a path, line and character answers what it answered before this criterion.

## AC-362 — More than 200 candidates answer their continuations, never a truncated list

On a fixture with Registry `ac` (prefix `AC`) holding `AC-1` to `AC-355`, `AC-2` released, Registry `x` (prefix `X`)
holding `X-1` to `X-1000`, and a warm engine:
- `tessr brief AC-` answers 9 lines, in this order: `AC-1`, then `AC-2`, then `AC-3` to `AC-9`; each line but `AC-2`
  is an id, marked `word` and described by its title; `AC-2`, released, is no candidate, so its line is marked `stem`
  and described `110 more`, the ids `AC-20` to `AC-29` and `AC-200` to `AC-299`;
- `tessr brief AC-1` answers the 111 ids that begin with `AC-1`, in ascending number, each a `word` with its title;
- `tessr brief X-` answers the 9 continuations `X-1` to `X-9`, and `tessr brief X-1` the 112 ids `X-1`, `X-10` to
  `X-19`, `X-100` to `X-199` and `X-1000`;
- in each shell, a Tab on `tessr brief AC-` inserts nothing and lists the 9 lines; a Tab on `tessr brief AC-2`
  inserts nothing and lists the 110 ids; a Tab on `tessr brief AC-35` inserts nothing and lists `AC-35` and `AC-350`
  to `AC-355`;
- no answer of any kind holds more than 200 candidate lines, and the prefix every line of an answer shares is never
  longer than the one every candidate it stands for shares.

## AC-363 — A completion that needs the engine waits at most 1 000 ms, starts no engine outside a Tessera working tree, never waits for a start, never fetches and never writes

- **No engine running**, in a fixture working tree holding `.tessera/registries.toml`: `tessr system complete --
  brief ADR-` prints `unanswered`, exits 0 within 1 000 ms of its start, and an engine of this build is running once
  it has started; the same words once it answers print `words` and the ids.
- **An engine that does not answer** (a test engine holding `POST /v1/complete` for 5 s): the callback prints
  `unanswered` and exits no later than 1 500 ms after it was spawned: the deadline of 1 000 ms counts from the
  door's start, the rest is the process's start and exit; the next request after the held one is answered in full.
- **Outside a Tessera working tree**: in a directory that is no git working tree, and in a git working tree with no
  `.tessera/registries.toml`, `tessr system complete -- brief ADR-` and `-- status ''` print `words` and nothing else,
  and no engine process exists for that directory after the run.
- **A configuration that cannot be read** (a fixture whose default branch holds an invalid one): `words`, nothing
  else.
- **Never fetches, never writes**: with ids allocated on the fixture's remote above the clone's Ledger view, every
  answer of the criterion on ids lists only the numbers the view holds, the clone's `refs/tessera/` and
  `refs/remotes/` are byte-identical before and after twenty completions, the working tree and the index too, and the
  engine log records no fetch.
- **The static positions** of the criteria on commands and closed sets answer with no engine, no git process and no
  read of the working tree, in a directory whose permissions refuse every read.

The deadline is one instant, proved by order and by the door's own clock, and (decided, not built) the callback's whole
time is published, not asserted. No test of this criterion bounds from above a time counted from the callback's spawn;
the two bounds above that do, `within 1 000 ms of its start` with no engine running and `no later than 1 500 ms after it
was spawned`, give way to these:
- **No engine running**: the callback has printed `unanswered` and exited 0 while the engine it requested, whose start
  the test holds, has not served yet.
- **An engine that holds its answer**: the callback has printed `unanswered` and exited 0, with nothing on standard
  error, while the test engine still holds its one request, which the test releases only after that exit; and it exits
  no sooner than 1 000 ms after it was spawned, less a stated margin for the clock's tick.
- **An engine that is slow and not silent**: against a test engine that gives its go-ahead and then sends its answer one
  byte every 400 ms, for longer than the suite waits for any command, the callback has printed `unanswered` and exited 0
  while bytes are still to come.
- **The deadline counts from the door's start**: the door called in the test's process with a start 1 000 ms old,
  against a test engine that answers at once, answers `unanswered`, and that engine receives no request; called with the
  instant of the call as its start, that engine receives the door's request.
- **What a completion prints is read with the deadline lifted**: each test of this criterion, and of AC-361, AC-362 and
  AC-364, that expects `words` gives the door a deadline of the suite's own wait, as the tests of what the Prompt hint
  prints give the hook door, so a loaded machine changes how long the callback takes and never what the test reads.
- **The whole callback's time is published, not asserted**, on AC-225's reference machine and on the machine of AC-188,
  each idle, the runs in series: over 20 runs each, the wall time from spawn to exit of a static answer, of an answer
  from a warm engine, and of `unanswered` against an engine that holds its answer, with each run's milliseconds, the
  median, the 95th percentile, the machine's load and the commit. Against the engine that holds its answer, the 95th
  percentile is under 1 500 ms on both machines; one at or above it reopens the deadline's value and fails no test.

## AC-364 — The same words at the same coordinate print the same bytes, in the order the contract fixes

On the fixture of the criterion on ids, with a warm engine:
- for every word list of the criteria on commands, closed sets, ids and continuations, two runs print identical bytes
  when their first lines are identical; a static answer is identical across two runs with no condition, in two
  directories and two repositories;
- after a commit that adds `ADR-13`, `tessr brief ADR-1` prints a first line with another `coordinate`, and `ADR-13`
  among its candidates, in its place by number;
- `unanswered` is the only first line two runs of the same words at the same coordinate may differ by, and it is
  never followed by a candidate;
- the order is the one the decision record states: subcommands in the table's order, options in byte order, a closed
  set in its declared order, Registry keys as `tessr status` lists them, ids by ascending number, sections in
  document order, prefixes and names in byte order; it does not change when the fixture's files are created in
  another order, nor under another `PYTHONHASHSEED`.

## AC-365 — In bash, zsh and fish a Tab inserts what the callback answered, a name with blanks as one word, and nothing when tessr fails

On the fixture of the criterion on ids, with a warm engine, and the script loaded in bash 4.4 or later, zsh 5.1 or
later with `compinit`, and fish 3.1 or later, each test driving its own shell (bash through its completion variables,
zsh through `zpty`, fish through `complete -C`):
- **words whole**: `tessr sys<Tab>` becomes `tessr system ` with one space; `tessr brief AD<Tab>` becomes `tessr brief
  ADR-` with none; `tessr brief ADR-6<Tab>` becomes nothing more and lists `ADR-6` and `ADR-6.`; `tessr check
  --tree=st<Tab>` becomes `tessr check --tree=staged `, and `tessr fix renumber ADR-6.9=ADR-6.1<Tab>` keeps `ADR-6.9=`
  before the Address in each shell, bash's `=` and `:` never splitting the word sent;
- **a name with blanks**: `tessr brief Desi<Tab>` inserts a word that the shell passes to `tessr` as `Desired state`,
  whole, and `tessr brief "Desi<Tab>` too;
- **order kept**: `tessr brief ADR-<Tab>` lists `ADR-1`, `ADR-2`, … `ADR-10` in ascending number, never `ADR-1`,
  `ADR-10`, `ADR-11`, `ADR-2`;
- **titles**: zsh and fish show each id's title beside it; bash shows the words alone;
- **files**: `tessr adopt d<Tab>` completes the fixture's folder `docs/` as the shell completes any path, and `tessr
  brief <Tab>` in a folder holding files offers none of them;
- **nothing in the line when tessr fails**: with `tessr` removed from `PATH`, with a `tessr` that exits 3 and writes
  to standard error, and with one that prints a first line `frob`, a Tab leaves the line byte-identical and the
  terminal shows no character the test did not type;
- **old shells**: loaded in bash 4.3, and in zsh without `compinit`, the script registers nothing and prints its one
  line on standard error at load, and none at a Tab.

## AC-366 — tessr init asks on a terminal: each drafted line is a default the user confirms or changes, every answer is checked where it is given, and the same answers write the same file

On a fixture repository with a remote `origin` and `main` checked out, no `.tessera/`, holding `docs/roadmap/RM-1.md`
(recognised), `technical_docs/history/adr-v1/0001-a.md` and `0002-b.md` titled `# ADR 0001: A` and `# ADR 0002: B`
beside `technical_docs/adr/001-x.md`, and `technical_docs/change_requests/CR-1-a.md` and `CR-2-b.md`, `tessr init` run
under a pseudo-terminal for standard input and output:
- asks, in this order: the project's name `[<derived name>]`; `docs/roadmap: 1 file. Declare it as a registry? [Y/n]`,
  then its key `[roadmap]`, prefix `[RM]` and title `[Roadmap items]`; the same for `technical_docs/adr`; then
  `technical_docs/change_requests: 2 numbered documents (CR). Declare it, exclude it, or judge it as it stands?
  [judge]`, and `technical_docs/history/adr-v1: 2 numbered documents titled under ADR, the prefix of adr. Declare it,
  exclude it, or judge it as it stands? [exclude]`, then its pattern `[technical_docs/history/adr-v1/**]`;
- Enter on every question writes exactly the bytes `tessr init --defaults` writes in a copy of the fixture, and those
  of `tessr init --plan`'s `would write` text;
- answering `ROAD` to the roadmap prefix writes `prefix = "ROAD"`; answering `n` to `technical_docs/adr` writes no
  `[registries.adr]` table; answering `exclude` to `change_requests` and keeping its pattern writes
  `"technical_docs/change_requests/**"` in `[citations] exclude`; widening the history pattern to
  `technical_docs/history/**` writes that pattern;
- refused where given, the reason printed and the question asked again: the key `Road Map`, the prefix `ADR` once
  `technical_docs/adr` took it, a prefix a Ledger or a floor records, an empty title, the pattern `nothing/**`, which
  matches no tracked file, and the answer `maybe`;
- an end of input before the last answer writes nothing and refuses `E-INIT-ASK`;
- in a repository holding no folder of documents, it asks `No folder of documents. Create docs/adr as a registry of
  decision records? [Y/n]`; `n` writes no file, prints `nothing declared`, and exits 0 with `next: to run it again:
  tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>`, each command ending its clause;
- in a repository whose two folders of documents hold prose, neither numbered nor recognised, it asks `2 folders of
  documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]`; Enter writes no
  file and exits 1 with `E-INIT-EMPTY`; `y` drafts `adr` at `docs/adr` and writes the hooks;
- with `.tessera/registries.toml` present, `tessr init` asks nothing and runs its other steps as before;
- two runs given the same answers write byte-identical files;
- each recognised folder's question counts the files its `drafted` line counts, a `README.md` the proposed `exclude`
  leaves out counted by neither.

`init` asks which file is the record when two state one number. At a terminal, after a declared
folder's key, prefix and title, once per number that two or more of its files state and no Ledger row holds, in the
order of the ids: `text: 2 files state RFC-2071. Which one is the record? [neither]`, then one line per file, numbered
from 1, `text/2071-a.md` first. The answer `1` writes `2071-b.md` to the Registry's `exclude` and leaves `2071-a.md` a
candidate; `neither`, or Enter, writes both; any other answer is asked again, the reason on its own line. `--defaults`
and `--plan` take `neither`, and the plan lists the question among those it took the default of. `tessr setup declare`
asks the same question at a terminal, and the same answers write the same file.

## AC-367 — tessr init with no terminal refuses to decide for the user, --plan prints the proposal and the bytes it would write, and --defaults accepts every default

On the fixture of the criterion whose title begins "tessr init asks on a terminal", with standard input not a
terminal:
- `tessr init` and `tessr init --json` write nothing and exit 1 with `tessr: error[E-INIT-ASK]:
  .tessera/registries.toml: the draft holds decisions its owner makes, and no terminal is here to ask them; expected a
  terminal, or the answers written, found neither.` and `  next: to take every default, when the repository's owner
  chose them: tessr init --defaults; to answer in writing, print the proposal for the repository's owner and save the
  answers as .tessera/registries.toml: tessr init --plan`, each command ending its clause; no other `next:` of any
  command names `--defaults`; `tessr init --preset planning` gives the same refusal, its two commands `tessr init
  --preset planning --defaults` and `tessr init --preset planning --plan`;
- `tessr init --plan` exits 0, writes nothing, asks nothing, and prints `init would ask, and this plan takes each
  default in brackets:`, then every question of the criterion whose title begins "tessr init asks on a terminal", in
  its order and words, each indented by two spaces, from `  Project name [acme]` and `  Scope [acme] (from origin's URL)` to `  pattern
  [technical_docs/history/adr-v1/**]`, then the `not declared:` lines, then `would write
  .tessera/registries.toml:` and the bytes `tessr init --defaults` writes, with no `drafted` line and no `next:`; `--plan --json` carries them as `"draft"`, and the questions as `"questions"`;
  on a repository whose only folder of documents is one `init` does not recognise, `tessr init --plan` exits 0, never
  `E-INIT-EMPTY`, and its bytes hold that folder's question and its table, commented out, as `setup declare` would
  write it;
- saving that `"draft"` with `technical_docs/history/adr-v1/**` widened to `technical_docs/history/**` as
  `.tessera/registries.toml`, then `tessr init`, which asks nothing since a draft exists, gives the configuration the
  terminal gives for the same answers, and its `next:` commits and lands it;
- `tessr init --defaults` writes the draft with every default, asking nothing, terminal or not;
- with a draft present, `tessr init` on a pipe asks nothing and refuses nothing it did not refuse before.

## AC-368 — tessr fix and fix --plan print what they rewrite and a count of what they leave, never the findings

On a working tree holding 3 findings with one rewrite each and 1 000 findings with none:
- `tessr fix --plan` prints the unified diff of the 3 rewrites, then `fix: 3 planned, 1000 not planned (each offers a
  choice or no rewrite: tessr check lists them)`, and no finding; its output is under 10 KB; its `--json` holds `fix_plan` and no
  list of findings;
- `tessr fix` prints the 3 files it wrote, then `fixed: 3 rewritten, 1000 left (each offers a choice or no rewrite:
  tessr check lists them)`, and no finding;
- both exit as before;
- on a shallow clone, `tessr fix --plan` prints `not run: C1 configuration, C2 entries, C3 unregistered, C4
  citations, C5 links, C6 shapes (tessr check says why)` and no finding, each arm by its label and its word;
- `tessr fix --plan --json` holds no `errors`, `ignored` or `unfinished`, and `fix_plan.rewrites` lists one
  `{"location", "code", "rewrites", "planned"}` for each of the 3 findings with a rewrite, `"planned": true`, and none
  for the 1 000.

## AC-369 — In text read whole, a padded id may be a fixture: E-CITE-PADDED names the exclusion and tessr fix plans no rewrite there, and E-CITE-UNKNOWN's next line is one action that names no exemption

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture registry `adr` (`file_name = "{n:03}-{title}.md"`) granting `ADR-6`, with a remote:
- `scripts/fixtures.py` holding `ADR-006` gives `E-CITE-PADDED` with `next: if it means ADR-6, write ADR-6; if it is a
  fixture, list its file in citations.exclude`; `tessr fix --plan` plans no rewrite of that line, and its `--json`'s
  `fix_plan.rewrites` lists the finding with its one rewrite; the same token in a YAML file and in a markdown file's
  front matter gives the same `next:`; `ADR-006.2` there ends its `next:` `; if it is a fixture, list its file in
  citations.exclude`;
- `ADR-006` in a markdown file's body keeps `next: tessr fix`, which rewrites it;
- `ADR-9999` in `scripts/fixtures.py` and in a markdown file's body, above the Ledger's view, both give
  `E-CITE-UNKNOWN` with `next: tessr system fetch && tessr check --fetched`; in Local mode, `ADR-5`, never granted
  below the counter, gives `next: correct the id`; neither names a fixture, an example or `tessr mint`;
- `tessr fix --plan` over these files counts the `E-CITE-PADDED` of `scripts/fixtures.py` not planned, its parenthesis
  `(each offers a choice or no rewrite: tessr check lists them)`, and its `fix_plan.rewrites` item `"planned": false`;
- with `scripts/**` in `citations.exclude`, none of these files gives a finding;
- every `next:` of this criterion passes AC-39's shape: each command ends its clause.

## AC-370 — A dead link whose target the tree's .gitignore excludes says so, and its next line names links.untracked or tracking the file

On a fixture whose tracked `.gitignore` holds `sibling/` and whose `README.md` links `sibling/README.md`:
- `tessr check` gives `E-LINK-TARGET` at that link, its message `the link to sibling/README.md resolves to
  sibling/README.md, which the tree's .gitignore excludes, so no clone holds it`, and its `next:` `if it belongs in the
  repository: git add -f sibling/README.md; if every clone holds it beside the repository: list its pattern in
  links.untracked; if neither: link a tracked file`, whether `sibling/README.md` exists in the working tree or not;
- the same message and `next:` under `--tree staged` and for a commit;
- with `sibling/` listed only in `.git/info/exclude`, never in a `.gitignore` of the tree, the finding keeps the
  message and `next:` of any dead link;
- with `links.untracked = ["sibling/**"]` landed, no finding.

## AC-371 — tessr fix never writes a rewrite onto a removed or retired entry: the finding names the target's state, and fix_plan lists the rewrite unplanned

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture registry `dn` (`file_name = "{PREFIX}-{n:03}.md"`) whose adoption recorded `DN-1` removed by a commit
`<c>`, granting `DN-2` active and `DN-3` retired with `DN-2` recorded as its successor, a markdown file's body holding
`DN-001`, `DN-002` and `DN-003`:
- `tessr check` reports `DN-001` as `E-CITE-PADDED` with the message `DN-001 reads as DN-1 but for the zeros of its
  number, so it cites nothing, and DN-1 was removed by commit <c12>` and the `next:` `if it means the removed DN-1,
  read it first, then write DN-1: tessr brief DN-1; if it is an example, write it in a code span`, `<c12>` the first 12 hexadecimal digits of `<c>`;
- it reports `DN-003` with a message ending `, and DN-3 is retired, superseded by DN-2` and the `next:` `if it means
  the retired DN-3, write DN-3; if it means its successor, write DN-2; read them first: tessr brief DN-3`, the
  finding carrying the two rewrites `DN-3` and `DN-2`;
- `tessr fix --plan`'s diff rewrites `DN-002` to `DN-2` and nothing else, and prints `fix: 1 planned, 2 not planned
  (each offers a choice or no rewrite: tessr check lists them)`; its `--json`'s `fix_plan.rewrites` lists the three
  findings in `check`'s order, `DN-001`'s with its one rewrite `DN-1` and `"planned": false`, `DN-002`'s with
  `"planned": true`, `DN-003`'s with both rewrites and `"planned": false`;
- `tessr fix` rewrites `DN-002` alone, and the next `tessr check` reports no `E-CITE-REMOVED`;
- with the Registry's prefix changed from `DN` to `NOTE`, `DN-1` in a markdown file's body is `E-CITE-STALE`, its
  message ending `, and NOTE-1 was removed by commit <c12>` and its `next:` `if it means the removed NOTE-1, read it
  first, then write NOTE-1: tessr brief NOTE-1`, and `tessr fix` leaves it, while
  `DN-2` is rewritten to `NOTE-2`;
- with that prefix change, the retired Entry's own title heading, `# DN-3 — Note 3` in `docs/dn/DN-003.md`, is
  `E-CITE-STALE` with the one rewrite `NOTE-3`, `"planned": true`, and the `next:` every `E-CITE-STALE` has; `tessr
  fix` rewrites it to `# NOTE-3 — Note 3`, and no finding offers `NOTE-2` at that heading;
- the same `DN-001` in a YAML file ends its `next:` with `if it is a fixture, list its file in citations.exclude` in
  place of the code-span clause;
- every `next:` of this criterion passes the error-shape criterion's form: each command ends its clause.

## AC-372 — A second setup declare before the configuration's first landing adds to the draft, and E-DECLARE-MIXED names a diff that shows the change

On a fixture with a remote whose default branch holds no `.tessera/registries.toml` and holds `docs/dn/DN-001.md`
and `docs/rfc/RFC-1.md`:
- `tessr setup declare docs/dn --key dn --prefix DN` exits 0 and writes the file; `tessr setup declare docs/rfc --key
  rfc --prefix RFC`, run next with the file untracked, exits 0, appends the `rfc` tables, changes no other byte, and
  its `next:` names both storage paths after `tessr adopt`; the same holds with the file staged;
- that `next:`, run as one shell command, exits 0;
- on a fixture whose default branch declares `adr`, with `[project] name` changed in the working tree,
  `tessr setup declare docs/rfc --key rfc --prefix RFC` is refused `E-DECLARE-MIXED`, writes nothing, and its `next:`
  is `see the configuration change in flight: git diff origin/main -- .tessera/registries.toml; then land it or undo
  it, and declare again: tessr setup declare docs/rfc --key rfc --prefix RFC`; the `git diff` it names, run as printed,
  prints the `name` change with the change unstaged, staged, and committed on a branch; in Local mode it names
  `git diff main -- .tessera/registries.toml`.

## AC-373 — retire --plan previews every form of retirement, its help says so, and E-RETIRE-STATE names both routes as commands that run

On a fixture with a remote whose `main` binds `ADR-3` and `ADR-7`, and a Global registry whose `main` binds a name
`Ledger`, the one name of its entry `<global id>`:
- `tessr retire ADR-3 --by ADR-7 --plan`, `tessr retire --name "Ledger" --by "Journal" --plan` and, with the row
  declaring `Ledger` deleted from the working tree, `tessr retire <global id> --release --force --plan` each exit 0,
  print what the retirement would record, and leave every ref, the working tree and the index byte-unchanged; the
  release plan with that row still in the working tree prints the same plan, then `E-RETIRE-RELEASE` naming the row,
  and exits 1;
- `tessr retire -h` describes `--plan` as `print what it would record, write nothing`, and names no condition on
  `--name` or `--release`;
- with a line of `.tessera/moves` in the working tree relinking `ADR-3`, `tessr retire ADR-3 --reason obsolete` is
  refused `E-RETIRE-BOUND`, never `E-RETIRE-STATE`; `tessr retire ADR-3 --reason obsolete --force` is refused
  `E-RETIRE-STATE` with the `next:` `to retire it now, delete that line of .tessera/moves, then run again: tessr retire
  ADR-3 --reason obsolete --force; to keep the move, land the line on main, then record it and retire it: tessr sync &&
  tessr retire ADR-3 --reason obsolete --force`, the reason written as every suggestion writes an operand; with
  `--plan` added, it prints what the retirement would record, then that refusal, the command repeated as typed, and
  exits 1; following each route as printed (for the second, the line committed and pushed to `main`, then the two
  commands) retires `ADR-3`, the second recording the relink first, each command exiting 0;
- no `next:` of `retire` says `land it first`.

## AC-374 — tessr init checks its preconditions before it asks, carries the options it was given into E-INIT-ASK, tells an end of input from no terminal, and its plan never refuses E-INIT-EMPTY

On a fixture with a remote, whose only folder of documents is `docs/dn` holding `DN-001.md` and `DN-002.md`, a
folder `init` does not recognise:
- `tessr init --plan` exits 0, writes nothing, and its bytes hold the line `# docs/dn: 2 numbered documents (DN).
  Declare it, exclude it, or judge it as it stands? [judge]` and the tables `tessr setup declare docs/dn --key dn
  --prefix DN` would write, the shape it proposes included, each of their lines starting `# `; `--plan --json`'s `"draft"` holds the same bytes;
- those bytes saved as `.tessera/registries.toml` with the `# ` removed from the table's lines, then `tessr init`,
  give the configuration the terminal gives for the answer `declare`; saved unchanged, `tessr init` is refused
  `E-INIT-EMPTY` with the `next:` `uncomment the table of each folder to declare in .tessera/registries.toml, then run
  again: tessr init`;
- under a pseudo-terminal, Enter on every question ends `nothing declared`, exit 0, writes no file, and prints no
  `E-INIT-EMPTY`;
- `tessr init --defaults` is refused `E-INIT-EMPTY`, its `next:` `tessr setup declare docs/dn --key dn --prefix DN`,
  which, run as printed, exits 0;
- with a second unrecognised folder `docs/notes` whose names state no prefix, `tessr init --defaults` is refused
  `E-INIT-EMPTY` with the generic `next:`, which names the `not declared:` lines, and no `next:` starts with a command
  holding `<PREFIX>`;
- with a folder `docs/adr` holding `0001-a.md` added, which `init` recognises, `tessr init --plan` prints the `not
  declared:` line of `docs/dn` and bytes equal to those `tessr init --defaults` writes, holding no commented table;
- with standard input a pipe, `tessr init --preset planning` is refused `E-INIT-ASK`, its two commands `tessr init
  --preset planning` and `tessr init --preset planning --plan`;
- under a pseudo-terminal, an end of input at the first question writes nothing and refuses `E-INIT-ASK` with the
  message `the input ended before every question was answered, and nothing was written; expected an answer to Project
  name, found the end of input.`, and no message of that run says `no terminal`;
- in a clone whose remote HEAD is not recorded, `tessr init` under a pseudo-terminal prints no question, writes
  nothing, and is refused `E-CONFIG-SOURCE` with `next: git remote set-head origin --auto`.

## AC-375 — brief and resolve read a padded id as check does, and an unknown command names the commands within two edits

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture registry `adr` granting `ADR-1`, titled `One`, and `ADR-2` retired:
- `tessr brief ADR-003`, `tessr brief ADR-001` and `tessr resolve ADR-001` are refused `E-RESOLVE-ADDRESS`, their
  message holding `reads as ADR-3 but for the zeros of its number` or `reads as ADR-1 …`; for `ADR-001` the
  `did you mean:` line names `tessr brief ADR-1` with the title `One`, for `ADR-002` it names `tessr brief ADR-2` with
  `retired`, and for `ADR-003`, never granted, no line; none is refused `E-BRIEF-TERM`, and no `next:` names
  `[global]`;
- `tessr mnit adr x` is refused `E-CLI-USAGE` and prints `did you mean: tessr mint` above its `next:`; `tessr setup
  delcare docs/x` prints `did you mean: tessr setup declare`; `tessr stauts` prints `did you mean: tessr status`;
  `tessr zzzzzz` prints no `did you mean:` line; at most three commands are named, nearest first, then by name.

## AC-376 — A --plan reads the remote without moving a ref, refuses only what its command refuses, and mint --plan previews every registry

On a fixture cloned from a remote `origin` whose `main` and `adr` Ledger a second clone has moved past this
clone's view, with `remote.origin.fetch` set to also map `refs/tessera/*`:
- `tessr sync --plan`, `tessr retire ADR-1 --force --plan` and `tessr mint adr "Next" --plan` each leave every ref of
  the clone byte-unchanged, `refs/remotes/origin/main`, the fetched Ledger refs and the high-water marks included,
  write no `FETCH_HEAD`, and compute their answer against the remote's heads: `mint --plan` prints `would mint ADR-<n>`
  and its path, `<n>` one above the remote's counter, then the bytes the file would hold;
- `tessr sync --plan` prints `read from origin (not fetched): default branch main <old12>..<new12>` and no `fetched
  from origin` line; in Local mode it prints neither;
- on a fixture registry `adr` with no Global registry declared, `tessr mint adr "X" --plan` exits 0 and is never
  refused `E-MINT-REGISTRY`;
- with `docs/adr/ADR-1.md` modified and unstaged, `tessr registry move adr --path docs/decisions --plan` prints the
  configuration diff and the moves it prints on a clean tree, then `E-REWRITE-DIRTY` naming that file with its
  `next:`, exits 1, and writes nothing; `tessr registry migrate adr --plan` does the same;
- with a Ledger head on the remote behind this clone's high-water mark, each of these plans is refused as its command
  is, and moves no ref.

## AC-377 — tessr setup agents asks before it adds its block to a file the project holds, and every answer has a written form

On a fixture with a remote, its default branch declaring `adr` and no `[mcp]` table, holding `CLAUDE.md` with no
Tessera block and no `llms.txt`:
- under a pseudo-terminal, `tessr setup agents` shows the lines it would add to `CLAUDE.md` as a unified diff and asks
  `Add this to CLAUDE.md? [Y/n]`, its only question; Enter writes what the command wrote before this criterion; `n`
  leaves `CLAUDE.md` byte-unchanged, prints `left CLAUDE.md unchanged`, and its `next:` names no `CLAUDE.md`; in both
  runs the `[mcp]` table is appended to `.tessera/registries.toml` with no question;
- with standard input a pipe, `tessr setup agents` writes nothing, exits 1, and is refused `E-AGENTS-ASK` at
  `CLAUDE.md` with the `next:` `to answer at a terminal: tessr setup agents; to answer in writing, read what it would
  add, then answer each file with --edit or --leave: tessr setup agents --plan`;
- `tessr setup agents --plan` writes nothing, asks nothing, exits 0, and prints every file it would write, with under
  `CLAUDE.md` the diff and the question, and no question under `.tessera/registries.toml`;
- `tessr setup agents --edit CLAUDE.md`, with standard input a pipe, writes the block into `CLAUDE.md` and the `[mcp]`
  table into the configuration, asks nothing and exits 0; `--edit llms.txt` there is refused `E-CLI-USAGE`, since
  `llms.txt` is created, never edited, and `--edit .tessera/registries.toml` and `--leave .tessera/registries.toml`
  are refused `E-CLI-USAGE`, since the configuration is never asked about;
- on the same fixture without `CLAUDE.md`, `tessr setup agents` with standard input a pipe asks nothing, refuses
  nothing, creates `AGENTS.md`, appends the `[mcp]` table and exits 0;
- with `CLAUDE.md` already holding Tessera's markers, a run with standard input a pipe and no answer rewrites the text
  between them and asks nothing; `.claude/skills/tessera/SKILL.md` and the plugin's files are written without a
  question in every run;
- an end of input at a question writes nothing and refuses `E-AGENTS-ASK`.

On the fixture without `CLAUDE.md`, the run also creates a `CLAUDE.md` that imports `AGENTS.md`, with no question, and
a `CLAUDE.md` holding that import is never asked about, as AC-480 states.

## AC-378 — An entry whose form is refused hides no citation of its sections: each one no readable node holds is E-CITE-SECTION, naming the form's refusal

On a fixture registry `adr` whose Document form labels headings by number with `required = true`, `ADR-1` holding
`## 1. Context` and a heading `## Unlabelled`, and `ADR-2` citing `ADR-1.1`, `ADR-1.9`:
- `tessr check` reports `E-FORM-LABEL` at the unlabelled heading and `E-CITE-SECTION` for `ADR-1.9`, its message
  ending `; the entry's form is refused at docs/adr/ADR-1.md:7:4 (E-FORM-LABEL), and a heading its repair labels may
  hold it`, its `next:` `repair the form at docs/adr/ADR-1.md:7:4, then check again: tessr check; if no heading is
  meant to hold 9, correct the address`, which passes the error-shape criterion's form; `ADR-1.1` resolves;
- with two headings labelled `2` in `ADR-1` and a Citation of `ADR-1.2`, that Citation is `E-CITE-SECTION` with the
  clause `two of its headings hold 2`, its `next:` `repair the form at docs/adr/ADR-1.md:7:4, then check again: tessr
  check`;
- with the line citing `ADR-1.1` committed, then `ADR-1.1`'s heading and body both changed in one commit, that
  Citation is `E-CITE-IDENTITY` with the form refused, as it is once the form is repaired;
- with the form refused, `tessr resolve ADR-1.1` and `tessr brief ADR-1.1` are refused `E-FORM-LABEL` at
  `docs/adr/ADR-1.md:7:4`, and `tessr resolve ADR-1` answers the Entry;
- once the heading is labelled `9`, `ADR-1.9` resolves; once it is labelled `3`, `ADR-1.9` is `E-CITE-SECTION`
  without the clause;
- the finding count with the form refused is the count without it plus one per Citation this criterion names.

## AC-379 — The marker lines of a merge conflict are read as blank lines, so a conflict gives E-CHECK-CONFLICT and no finding made of git's markers

On the fixture of the criterion whose title begins "check refuses an unresolved git conflict", a File registry of
heading rows at `docs/tasks.md` where two branches each mint one row with a body line and `git merge` stops on the
conflict, the `=======` line following a body line:
- `tessr check` reports `E-CHECK-CONFLICT` alone: `1 finding in 1 file`, and no `E-FORM-ROWS`;
- a citation `JOB-99` written in one side's body is reported `E-CITE-UNKNOWN`, and a citation of a row of the other
  side resolves;
- in an ordinary markdown file, a paragraph line followed by `=======` between conflict markers gives no heading:
  `tessr brief` of its Entry lists no section for it;
- a line of seven `=` under a paragraph with no marker line around it is still read as a setext underline.

## AC-380 — The Prompt hint names each address-shaped span it cannot resolve, with what it is, and never drops one

Its fixtures declare `cite_policy = "strict"` on each Registry whose padded ids it judges.

On a fixture in Local mode, its registry `dn` granting `DN-2`, titled `Second`, `DN-3`, titled `Third`, `DN-1` removed by a commit
`<c>` and `DN-5` released, its counter 41, and no Registry of prefix `CR`:
- `tessr system hint "read DN-2, DN-1, DN-50, DN-5, DN-003 and CR-5"` prints `DN-2 "Second"` as an item, `DN-3
  "Third" (did you mean, for "DN-003")`, and the line `- not resolved here: DN-1 (removed by <c12>), DN-50 (never
  granted in dn, counter 41), DN-5 (released), CR-5 (no registry here has the prefix CR)`, the spans in prompt order;
  `--json` lists `DN-1`, `DN-50`, `DN-5` and `CR-5` as items of class `unresolved`, each with its `why`;
- `--hook claude-code` on the same prompt holds that line in `additionalContext`, and its `systemMessage` ends `; not
  resolved: DN-1, DN-50, DN-5`, naming no `CR-5`;
- `--hook claude-code` on `use CR-5 and UTF-8` prints a JSON object whose `additionalContext` holds `- not resolved
  here: CR-5 (no registry here has the prefix CR), UTF-8 (no registry here has the prefix UTF)` and which holds no
  `systemMessage`;
- a prompt holding no address-shaped span and matching nothing prints nothing;
- a prompt naming 60 unresolved spans gives a note of at most 1 024 bytes, its last line ending ` (+<k> more)`;
- with `dn`'s prefix changed to `NOTE` in a commit of its own, landed and converged, `tessr system hint "read DN-2 and
  DN-1"` prints `NOTE-2 "Second" (did you mean, for "DN-2")` as an item and the line `- not resolved here: DN-1 (reads
  as NOTE-1, removed by <c12>)`, and `--hook claude-code` on it ends its `systemMessage` with `; not resolved: DN-1`.

## AC-381 — A commit that repairs a configuration the default branch holds broken passes the hook when its own configuration validates, and leniency comes from the last valid one

On a fixture with a remote whose `main` declares `adr`, an ignore entry accepting one finding in `docs/old.md`, and
then a commit pushed without the hook that sets `registries.adr.title = 7`:
- in a clone at that `main`, a commit that sets the title back to a string passes the commit hook, which prints
  `tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.adr.title),
  and this tree repairs it: land it` and the landing `next:` `git push origin main`; `check --tree staged` on the
  same staged repair prints the same notice, its `next:` `commit it, then push it: git push origin main`;
- the accepted finding of `docs/old.md` is still accepted in that commit's judgement: the ignore list is read from the
  newest first-parent commit of `main` whose configuration validated;
- a commit whose own configuration is also refused is refused at its own file and key, its message naming the working
  tree's value; the default branch's refusal is located `origin/main:.tessera/registries.toml#registries.adr.title`;
- `tessr mint adr "X"` is refused until the repair lands, its `next:` naming the repair and its landing; after `git
  push origin main`, it mints;
- a commit that adds an ignore entry beside the repair has that entry not applied to its own judgement;
- decided, not built: with `main`'s configuration then replaced, by a commit pushed without the hook, by bytes that
  are not TOML, line 4 holding `title = "x`: a commit restoring valid TOML passes the commit hook, which prints
  `tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SYNTAX at 4:9), and this tree
  repairs it: land it` and the same landing `next:`; the accepted finding of `docs/old.md` is still accepted, the
  ignore list read from the newest first-parent commit whose configuration validated; a commit whose own bytes are no
  TOML either is refused `E-CONFIG-SYNTAX` at its own file, line and column, the default branch's refusal located
  `origin/main:.tessera/registries.toml:4:9`; and `tessr mint adr "X"` is refused until the repair lands, its `next:`
  naming the repair.

## AC-382 — Moving from Local mode to a remote, and back, is one commit that passes the commit hook in the order the guide gives

On a fixture in Local mode, `project.default_branch = "main"`, with a Registry `adr` holding `ADR-1`, hooks
installed by `tessr init`:
- after `git remote add origin <bare>`, `git push origin main` and `git remote set-head origin --auto`, a commit
  setting `allocator.remote = "origin"` and removing `project.default_branch` passes the commit hook; after `git push
  origin main`, `tessr setup converge` prints `published ledger adr refs/tessera/alloc/adr`, and the next mint uses
  the remote;
- a commit setting `allocator.remote = "origin"` and keeping `project.default_branch` is refused `E-CONFIG-SCHEMA` at
  `project.default_branch`, its `next:` naming its removal in the same commit; a commit removing
  `project.default_branch` alone is refused at that key with the same route;
- a commit making the mode change beside another configuration change is refused `E-CHECK-DECLARE`, its `next:` naming
  the mode change first;
- with the remote's HEAD naming another branch than `project.default_branch`, the mode change is refused, its
  `next:` naming `git remote set-head origin --auto`;
- the reverse change, from the remote back to Local mode, made in one commit with `project.default_branch` naming the
  remote's HEAD branch, passes the hook;
- no `next:` of this criterion starts with `git checkout refs/remotes/origin/main -- .tessera`.

## AC-383 — The working tree judges an entry moved in the index and edited in the working tree as git commit -a records it, and names the order that passes

On a fixture registry `adr` binding `ADR-1` at `docs/adr/ADR-1.md`, with `git mv docs/adr/ADR-1.md
docs/adr/ADR-1-one.md` staged and the moved file then rewritten in the working tree, unstaged:
- `tessr check` reports `ADR-1` `E-ENTRY-UNBOUND`, as `git commit -a` through the hook does, and never `✓ 0 findings`;
- its `next:` is `to keep the move git proves, commit it alone, then the edit: git commit -m "Move ADR-1"; to bind it
  to the new path instead: tessr relink ADR-1 docs/adr/ADR-1-one.md`;
- `tessr check --tree staged` exits 0; `git commit -m "Move ADR-1"` through the hook passes, then `git commit -am
  "Edit ADR-1"` passes, and `ADR-1` is bound at `docs/adr/ADR-1-one.md`;
- with no edit, only the staged move, `tessr check` exits 0.

## AC-384 — E-CITE-SECTION says the section did not exist where the line was written only when the line's own commit held none, and a merge's step names the merge

On a fixture registry `adr` whose `ADR-1` holds a section `2` on `main`, a branch `feat` forked from `main` adding
in `ADR-2` a line citing `ADR-1.2`, and `main` then removing that section:
- after `git merge main` on `feat`, during the merge, `tessr check` reports the Citation `E-CITE-IDENTITY`, its message
  naming the step `your merge of <main sha12>`, never `your change`, and never `E-CITE-SECTION`;
- the same after the merge commit is made, the step named `commit <merge sha12> (<author>)`;
- a Citation of `ADR-1.9`, written on `feat` where `ADR-1` never held `9`, is `E-CITE-SECTION` with the clause `and did
  not where the line was written`;
- a Citation of `ADR-1.9` in a line not yet committed is `E-CITE-SECTION` with the clause `and the line is not
  committed yet`, never `and did not where the line was written`.

## AC-385 — The wording of a refusal says one thing, and names the template, the tree, the list and the column it means

- `E-ENTRY-UNREGISTERED` of `docs/adr/ADR-9.md` above a view at counter 2 says `ADR-9 stands above this clone's
  ledger view at counter 2, so it may have been granted since the last fetch`, its `next:` `tessr system fetch`, and
  holds no `never granted`; after `tessr system fetch` with the remote's counter still 2, it says `still above after
  the fetch, it was never allocated: claim it with tessr adopt docs/adr/ADR-9.md, or rename it`, and holds no `may have
  been granted`;
- `tessr setup detect` on a Registry declaring `{PREFIX}-{n}.md` whose proposal is `{PREFIX}-{n:03}.md` prints, for
  `ADR-7.md`, `numbered 7 by {PREFIX}-{n}.md, not by the proposed {PREFIX}-{n:03}.md`, and no output says `a template
  this registry does not declare`;
- `tessr fix --plan` on a working tree whose configuration tightens a key prints `; tightened by the working tree:
  <key>`, and no output holds `worktree tree`;
- `POST /v1/brief` with `offset` and no `list` is refused `E-CLI-USAGE`, its `next:` naming `coverage.case_variants,
  coverage.equal_titles, cites, cited_by, outside_policy`;
- `tessr mint lexicon "Name" --alias "Other"` on a Global registry that declares no aliases column is refused
  `E-CLI-USAGE` at `--alias` with `[global.rows] declares no aliases column, so a name has no place for an alias` and
  `next: mint the name without --alias, or declare aliases under [global.rows]`; with an aliases column `Aliases`
  declared and a declaring file whose table lacks it, `E-MINT-NO-TABLE` expects `a table whose header holds the column
  Aliases`;
- no output of the package holds `the column an aliases column`.

## AC-386 — adopt --plan and setup converge --plan on a registry with no ledger list each removed number its creation records

On the fixture of the criterion whose title begins "A first adoption records each number its folder's history
removed", with `notes` declared and landed and no Ledger created:
- `tessr adopt --plan docs/notes` prints `would adopt NOTE-1` and `would adopt NOTE-2`, then `would record NOTE-13
  docs/notes/NOTE-13.md (removed by <commit 2 sha12>, at ledger creation)` and the same line for `NOTE-108` with
  commit 4, ascending, the fields separated by tabs;
- `--json` lists them under `removed`, each `{"id", "commit", "path"}`, the commit at 40 hexadecimal digits;
- `tessr setup converge --plan` lists the same removals;
- the Ledger `tessr adopt docs/notes` then writes records exactly the numbers the plan listed.

## AC-387 — Every file has one of four outcomes, exclude, history, debt or normal: each is in the graph, judged, blocking and counted exactly as its row of the table says

On a fixture with a remote, whose default branch declares a Registry `notes` (prefix `NOTE`, `docs/notes`) binding
`NOTE-1`, and four files outside it, each holding the line `See NOTE-1, NOTE-9 and [x](missing.md).`, `NOTE-9` never
allocated: `ex.md` matched by `citations.exclude = ["ex.md"]`, `hist.md` by `citations.history = ["hist.md"]`, `debt.md`
listed by `citations.debt = ["debt.md"]`, and `plain.md`, listed by none:
- `tessr check --tree default` exits 1 with exactly two findings, `E-CITE-UNKNOWN` and `E-LINK-TARGET`, both in
  `plain.md`; its verdict line is `2 findings in 1 file`; it prints `history: 2 citations in 1 file, 1 does not
  resolve (tessr check --json lists them)` and `debt: 2 findings in 1 file, not counted in the verdict (tessr check
  --debt lists them)`;
- with `plain.md` removed in a staged commit, `tessr check --tree staged` prints `✓ 0 findings` and exits 0, its `debt:`
  line unchanged;
- `tessr brief NOTE-1` lists `hist.md`, `debt.md` and `plain.md` among the citers, `hist.md`'s line ending `· history`,
  and does not list `ex.md`; the MCP door's `citers` of `NOTE-1` lists the same three;
- `--json` lists `debt.md`'s two findings under `debt`, each with the fields of an item of `errors`, and none of them
  under `errors`; it lists `hist.md`'s two citations under `history` and no link of `hist.md` anywhere;
- a path matched by both `exclude` and `history` is excluded, and one matched by `history` and listed in `debt` is
  history, its entry `E-DEBT-STALE`;
- a Provisional id written in `debt.md` and staged is refused `E-CITE-PROVISIONAL` by the commit hook, as in
  `plain.md`; and with `docs/notes/NOTE-1.md` listed in `citations.debt` and `notes` declaring an Entry shape whose
  required field it lacks, its `E-SHAPE-FIELD` stays an error: debt takes the findings of citations and links alone,
  the Provisional id aside;
- an ignore entry naming `debt.md`'s `E-CITE-UNKNOWN` of `NOTE-9`, on the default branch, makes it ignored: listed as
  `ignored[E-CITE-UNKNOWN]`, absent from `debt`, and the `debt:` line counts 1;
- in the working tree, `debt.md` holding a Citation outside its Registry's Cite-from policy prints no
  `notice[unfinished]` for it: it is debt in every tree, and the verdict's unfinished clause does not count it.

## AC-388 — Schema 14 renames citations.record to citations.history with no alias, and citations.debt holds files, each one path exactly, never a pattern or a folder

With a build reading schema 14:
- a configuration at schema 14 holding `citations.record = ["CHANGELOG.md"]` is refused `E-CONFIG-SCHEMA` at
  `citations.record` by `tessr setup validate --worktree` and by `tessr check`'s C1, and no command reads it as
  `citations.history`;
- `citations.debt` entries `""`, `"/a.md"`, `"./a.md"`, `"docs/"` and `"docs/../a.md"` are each refused
  `E-CONFIG-SCHEMA` at their key; `debt = ["a.md", "a.md"]` is refused `E-CONFIG-SEMANTIC` at the second;
- `debt = ["docs/*.md"]` names the one file whose name is `docs/*.md`: a finding in `docs/x.md` is an error, and the
  entry, naming no such file, is `E-DEBT-STALE` with the reason `no such file`;
- a list written on one line by hand is read as the same list written one path per line;
- with `citations.debt = ["docs/old.md"]` on the default branch, a new file `docs/new.md` holding a finding, added in a
  staged commit, is refused by the commit hook, exit 1: a file holds debt only when the list names it.

## AC-389 — A commit that adds findings to a debt file passes and says so, counting the findings it adds by identity against its base, never a stored count

On a fixture whose default branch declares `notes` binding `NOTE-1` and lists `citations.debt =
["technical_docs/journal.md"]`, the journal holding 14 debt findings, the commit hook installed:
- a commit adding two lines to the journal, each citing a never-allocated `NOTE-<n>` of a distinct number, exits 0 and
  the hook prints on standard error exactly `tessr: notice[debt]: this commit adds 2 findings to the debt of
  technical_docs/journal.md (14 → 16)`, and nothing else;
- `tessr check --tree staged` on the same index prints that line, exits 0, and its `--json` holds `"debt_grown":
  {"base": "<HEAD's 40 hex>", "files": [{"path": "technical_docs/journal.md", "added": 2, "before": 14, "after":
  16}]}`; `tessr check` on the same bytes unstaged prints `tessr: notice[debt]: the working tree adds 2 findings …`;
  `tessr check --tree <that commit>` prints `tessr: notice[debt]: commit <sha12> adds 2 findings …`;
- a commit that removes one of the 14 lines and adds one new unknown id prints `adds 1 finding to the debt of
  technical_docs/journal.md (14 → 14)`;
- a commit that only removes findings from the journal prints nothing and exits 0;
- a commit that renames a section of `NOTE-1` the journal cites by that section's old Address, in another file, prints
  the notice for the journal under `--changed` exactly as the full check prints it;
- the notice's counts are the same whether the clone's Derived index is deleted or not, and no file under `.tessera/`
  or `.git` holds a count of debt;
- on an unborn branch, and for a root commit given as `--tree <rev>`, no notice is printed and `debt_grown` is absent.

## AC-390 — check counts debt apart from the verdict, check --debt lists each debt finding with its next line, and --json carries debt always

On the fixture of the criterion whose title begins "Every file has one of four outcomes", `plain.md` removed:
- `tessr check` prints `✓ 0 findings` first, then, after any `history:` and `untracked links:` lines and before the
  stamp, `debt: 2 findings in 1 file, not counted in the verdict (tessr check --debt lists them)`, and prints no
  debt finding on standard error;
- `tessr check --debt` prints, after the findings and the unfinished notices, `tessr: debt[E-CITE-UNKNOWN]:
  debt.md:1:<col>: …` and `tessr: debt[E-LINK-TARGET]: debt.md:1:<col>: …`, each with the `next:` its finding has as an
  error, and its line reads `debt: 2 findings in 1 file, not counted in the verdict`; it exits 0;
- `tessr check --json` and `tessr check --debt --json` print the same object, whose `debt` holds both findings in
  `check`'s order;
- `tessr check --changed` prints no `debt:` line; with `debt.md` changed, `tessr check --changed --debt` lists its two
  findings, and with it unchanged lists none;
- with no `citations.debt`, no `debt:` line is printed and `--json` holds no `debt` key;
- `tessr check -h` holds the line `--debt  list each finding counted as debt, which never blocks a commit`;
- the language server publishes each of `debt.md`'s findings as a diagnostic of severity 3, its code the finding's;
- every `next:` this criterion prints passes the error-shape criterion's form: each command ends its clause.

## AC-391 — tessr status shows the debt and how it moved since each file first became debt, derived from the default branch's history and never stored

On a fixture with a remote, whose default branch's first-parent history holds: commit 1, `notes` declared and `a.md`
and `b.md` each citing `NOTE-9` once; commit 2, `citations.debt = ["a.md"]`; commit 3, `b.md` added to the list; commit
4, a second `NOTE-9` written in `a.md` and one removed from `b.md`, after which `b.md` cites one never-allocated id
`NOTE-8`:
- `tessr status` prints, after the unowned Ledger refs and before the notices, `debt: 3 findings in 2 files (+1 since
  adoption)`, and fetches nothing;
- its `--json` holds `"debt": {"findings": 3, "files": 2, "since_adoption": 1, "commit": "<commit 4>", "by_file":
  [{"path": "a.md", "findings": 2, "adopted": "<commit 2>", "at_adoption": 1}, {"path": "b.md", "findings": 1,
  "adopted": "<commit 3>", "at_adoption": 1}]}`;
- with `a.md` removed from the list by commit 5 and listed again by commit 6, `a.md`'s `adopted` is still commit 2 and
  its `at_adoption` still 1: nothing resets the count;
- with `a.md` moved whole to `c.md` by commit 5, its entry rewritten in that commit, `c.md`'s `adopted` is commit 2
  and its `at_adoption` 1;
- on the default branch at commit 3 it reads `debt: 2 findings in 2 files (+0 since adoption)`, and with both of
  `a.md`'s findings paid after commit 4, `debt: 1 finding in 2 files (-1 since adoption)`;
- in a clone fetched with `--depth 2`, the parenthesis reads `(since adoption: unknown for 2 files, beyond this
  clone's history)` and `since_adoption` is `null`;
- with the horizon declared at commit 3, `a.md`'s `adopted` is commit 3;
- deleting the Derived index changes no byte of `status`'s output;
- with no `citations.debt` on the default branch, `status` prints no `debt:` line and its `--json` no `debt` key.

## AC-392 — A debt entry naming a file that holds no debt is E-DEBT-STALE, judged on the full check and under --changed when either file changed, and a debt file moved whole keeps its debt

On a fixture whose default branch lists `citations.debt = ["a.md", "b.md"]`, `a.md` holding one `E-CITE-UNKNOWN` and
`b.md` one `E-LINK-TARGET`, its link to an absent `target.md`:
- a staged commit that corrects `a.md`'s id, and nothing else, is refused by the commit hook, exit 1, with
  `tessr: error[E-DEBT-STALE]: .tessera/registries.toml:<line>:<col>: a.md is listed in citations.debt and holds no
  finding counted as debt; expected a file that holds debt, found a file with no such finding.` and `  next: remove
  "a.md" from citations.debt in .tessera/registries.toml`; the same commit with that entry removed passes, the removal
  read from the tree as a tightening;
- `tessr fix` on that working tree writes no byte of `.tessera/registries.toml`, and counts the stale entry among the
  findings it leaves;
- with `b.md` deleted, the entry is refused with `found no such file.` and `  next: remove "b.md" from citations.debt in
  .tessera/registries.toml; if the file moved, write its new path in place of the old one in the commit that moves it`;
- `git mv b.md docs/b.md` with the entry rewritten to `docs/b.md` in the same staged commit, the blob unchanged, passes
  the hook: its finding is debt and no entry is stale; the same move with one line of `docs/b.md` edited is refused by
  the finding, an error;
- `citations.history = ["b.md"]` added on the default branch makes the `b.md` entry stale with `found a file
  citations.history matches.`;
- a commit that adds `target.md` alone passes the hook, and the full check of that tree reports `E-DEBT-STALE` for
  `b.md`, located at the configuration, which `--changed` does not report since neither the configuration nor `b.md`
  changed;
- an ignore entry for `E-DEBT-STALE` is refused `E-IGNORE-CODE`;
- an entry `"docs"`, a folder holding `docs/c.md` with one `E-CITE-UNKNOWN` and `docs/d.md` with none, is refused
  with `found a folder.` and `  next: replace "docs" in citations.debt in .tessera/registries.toml with the path of
  each of its files that holds a finding: "docs/c.md"`; with `docs/c.md` corrected, its `next:` is `remove "docs" from
  citations.debt in .tessera/registries.toml`;
- `tessr registry move` of a Registry whose storage holds `a.md` rewrites the entry to the new path in the write that
  moves the file, and the moved tree reports no `E-DEBT-STALE`;
- every `next:` of this criterion passes the error-shape criterion's form.

`tessr fix` removes a paid entry. On the fixture's stale entry, found `a file with no such finding`:

- the finding stays `E-DEBT-STALE`, exit 1, and its `next:` is `tessr fix`;
- `tessr fix --plan` prints the removal of the entry's string as a diff of `.tessera/registries.toml` and writes
  nothing; `tessr fix` writes it, changes no other byte of the file, and counts it in `fixed:`; `tessr check` then exits
  0;
- the same holds for an entry found `a file citations.exclude matches` and for one found `a file citations.history
  matches`;
- an entry found `no such file`, and one found `a folder`, keep their `next:`; `tessr fix` leaves both, and counts each
  among those it left;
- `tessr setup detect`, on a change of template that leaves a listed file with no finding debt takes, removes that entry
  in the diff it proposes and writes.

## AC-393 — A change to the outcome lists alone is judged with its own lists, and a declaration carries the outcomes of the findings it brings, never of findings already there

On a fixture with a remote, the commit hook installed, whose default branch declares `notes` and holds `old.md`
citing a never-allocated `NOTE-9`, so `tessr check --tree default` exits 1:
- a staged commit changing only `.tessera/registries.toml`, by `citations.debt = ["old.md"]`, passes the hook and
  `tessr check --tree staged` exits 0 with its `debt:` line counting 1; the same commit that also edits any other file
  is judged with the default branch's lists and exits 1 on `old.md`'s finding;
- the same holds for a pattern added to `citations.history` or `citations.exclude` alone;
- a staged commit adding only `"clean.md"`, a file holding no finding, to `citations.debt` is refused `E-DEBT-STALE`;
- a staged commit that declares `specs` (prefix `SPEC`) over `docs/specs`, where `new.md` cites a never-allocated
  `SPEC-7` and `old.md` also cites `SPEC-8`, with `citations.debt = ["new.md", "old.md"]` added in the same commit, is
  not refused `E-CHECK-DECLARE`; `new.md`'s and `old.md`'s `SPEC` findings, `E-CITE-UNKNOWN`, decided by the
  declaration and never `E-CHECK-LEDGER`, are debt; `old.md`'s `NOTE-9` stays an
  error, so the commit exits 1, and passes once `old.md`'s `NOTE-9` is accepted as debt by an earlier landed commit;
- a declaring commit that adds `"other.md"`, which holds only a `NOTE` finding, to `citations.debt` gets the `NOTE`
  finding as an error and no `E-DEBT-STALE`: the entry counts that finding once it lands (amended on 2026-11-30);
- a staged commit adding `"old.md"` to `citations.debt` beside an edit of another file, and the same entry committed
  alone on a branch one commit ahead of the default branch, are each refused for `old.md`'s finding alone, with no
  `E-DEBT-STALE`;
- the commit hook, refusing `"old.md"` added to `citations.debt` beside an edit of `clean.md`, prints before the
  findings `tessr: notice[config]: this change edits citations.debt beside other files, so the default branch's lists
  judge it until .tessera/registries.toml lands alone` and `  next: commit .tessera/registries.toml alone and push it
  to origin main, then commit the other files and push it`, and `--json` carries it as `"outcome_held"`; followed,
  each of its commits passes; an outcome-only change, and a mixed one that refuses nothing, print no such notice;
- a staged commit that relocates `notes` and adds a debt entry is refused `E-CHECK-RELOCATE`, its `next:` landing the
  change to `citations.debt` first.

## AC-394 — tessr init asks, for each folder its declared registries leave with findings, debt, history, exclude or fix, debt by default, and writes each answer one way

On a fixture with a remote, no `.tessera/`, holding `docs/adr/001-a.md` and `002-b.md` (recognised),
`docs/adr/001-a.md` citing `ADR-9`; `technical_docs/journal.md` citing `ADR-1`, `ADR-7` and `ADR-8`, neither of the
last two allocated; `technical_docs/log/2026.md` citing `ADR-6`; `README.md` citing `ADR-5` and linking `gone.md`,
which no commit holds; and `tessr init` run under a pseudo-terminal:
- after the declaration questions it prints `debt: the registries declared above give 6 findings in 4 files, in 3
  folders and 1 file at the repository root. For each one asked below: debt (judged and counted, never blocks a
  commit), history (read, never judged), exclude (not read), or fix (judged, blocks a commit until fixed).`, then asks, in this order, `README.md: 2 findings
  (E-CITE-UNKNOWN 1, E-LINK-TARGET 1). Keep it as debt, record it as history, exclude it, or fix it? [debt]`, the
  same for `docs/adr` with `1 finding in 1 file (E-CITE-UNKNOWN 1)`, for `technical_docs` with `2 findings in 1 file
  (E-CITE-UNKNOWN 2)`, and for `technical_docs/log` with `1 finding in 1 file (E-CITE-UNKNOWN 1)`;
- Enter on every question writes `debt = [` then the four paths, one per line, in byte order, then `]` under
  `[citations]`, the bytes `tessr init --defaults` writes;
- answering `history` to `technical_docs` asks `Pattern to record as history? [technical_docs/**]`, and Enter writes
  `history = ["technical_docs/**"]` and no question for `technical_docs/log`; answering `exclude` asks `Pattern to
  exclude? [technical_docs/**]`; answering `fix` to `README.md` writes nothing for it;
- the pattern `technical_docs/log/**` given to `technical_docs` is refused and asked again with `the pattern leaves
  technical_docs/journal.md unmatched, which holds 2 findings`; the answer `maybe` is refused and asked again;
- `tessr init --plan` asks nothing, writes nothing, prints the `debt:` line and the four questions with their defaults
  before `would write .tessera/registries.toml:`, and its bytes are `--defaults`' with, above each folder's paths in
  `debt`, one comment line beginning `# <folder>: `, `technical_docs`'s reading `# technical_docs: 2 findings in 1 file.
  For history, add "technical_docs/**" to citations.history, or to exclude it, to citations.exclude, and delete these
  lines; to fix it, delete them.`; saved as `.tessera/registries.toml` with `"technical_docs/**"`
  added to `history` and `technical_docs`'s two lines deleted, then `tessr init`, it gives the configuration the
  terminal gives for that answer;
- `--plan --json`'s `"debt"` is `{"computed": true, "reason": null, "units": [...]}`, four units in the order asked,
  `README.md`'s `{"unit": "README.md", "findings": 2, "files": 1, "codes": {"E-CITE-UNKNOWN": 1, "E-LINK-TARGET":
  1}, "paths": ["README.md"], "default": "debt"}`;
- in a repository whose folders hold no finding, no `debt:` line is printed and no question asked;
- a second numbering's folder, excluded at its own question, is not asked about and none of its files is in `debt`;
- in a clone where the draft's check exits 2, the run prints `debt: not computed: <CODE>: <message>`, asks nothing
  about debt, and writes no `debt` list;
- the landing commit of the saved draft passes the commit hook, every one of those findings being debt;
- with `docs/adr/notes.md`, citing `ADR-9`, also present (amended on 2026-12-01), the
  question for `docs/adr`, at the terminal and under `--plan`, is followed by `docs/adr/notes.md is a candidate of
  registry adr that debt does not cover, so every commit that changes it is refused; if it is a record, adopt it once
  the declaration lands: tessr adopt docs/adr/notes.md --plan; if it is not: exclude it in
  registries.adr.storage.exclude`, whatever the answer; no such line follows the question for `README.md` or
  `technical_docs`, whose files are no candidates.

## AC-395 — tessr setup declare computes the debt it brings, asks per folder or takes --debt, --history, --exclude and --fix, refuses E-DECLARE-ASK with no terminal, and lands in one commit

On a fixture with a remote, whose default branch declares `adr` and lists `citations.debt = ["notes.md"]`, where
`docs/specs` holds `auth.md` and `wire.md`, `README.md` cites `SPEC-3`, `docs/guides/a.md` cites `SPEC-4`, and
`notes.md`, which holds one dead link, cites `SPEC-5`, with standard input not a terminal:
- `tessr setup declare docs/specs --prefix SPEC` writes nothing and exits 1 with `tessr: error[E-DECLARE-ASK]:
  docs/specs: declaring specs gives findings in 2 folders whose outcome its owner decides, and no terminal is here to
  ask; expected a terminal, or an answer for each such folder, found neither.` and `  next: to answer at a terminal:
  tessr setup declare docs/specs --prefix SPEC; to answer in writing, read the findings it brings: tessr setup declare
  docs/specs --prefix SPEC --plan, then answer each folder: tessr setup declare docs/specs --prefix SPEC --debt
  README.md --debt docs/guides`; the last command, run as printed, exits 0;
- that run prints `adds 1 finding to the debt of notes.md (1 → 2)` before its questions' answers, writes the
  Registry's tables and `"README.md"` and `"docs/guides/a.md"` into `citations.debt` in one diff, and its `next:` is
  the one commit, push and adoption a declaration names; that commit passes the commit hook and `tessr check --tree
  staged` reports the three `SPEC` findings as debt;
- `--history "docs/guides/**" --debt README.md` writes the pattern into `citations.history` and `README.md` into
  `debt`; `--fix README.md --debt docs/guides` writes only `docs/guides/a.md`; `--debt docs/adr`, a folder that needs
  no answer, is refused `E-CLI-USAGE`; `--history "docs/guides/x/**"` is refused `E-CLI-USAGE`, the pattern leaving
  `docs/guides/a.md` unmatched;
- under a pseudo-terminal it prints `debt: declaring specs gives 2 findings in 2 files, in 2 folders. …` and asks the
  two questions of `tessr init`'s form, `[debt]` each, and Enter on both writes what the `--debt` command above writes;
  the input ended after the first answer writes nothing and refuses `E-DECLARE-ASK` with `the input ended before every
  folder was answered, and nothing was written; expected an answer to <the second question>, found the end of
  input.`, its `next:` the one above;
- `tessr setup declare docs/specs --prefix SPEC --plan` exits 0, writes nothing, prints `would declare`, the diff with
  both folders as debt, the growth line, the `debt:` line and both questions with `[debt]`; its `--json` holds `"debt"`
  with two units and `"grown": [{"path": "notes.md", "added": 1, "before": 1, "after": 2}]`;
- with the working tree's configuration holding those debt entries and the Registry, a second `setup declare` of
  another folder is not refused `E-DECLARE-MIXED` for them;
- every `next:` of this criterion passes the error-shape criterion's form;
- once the declaration of `specs` is landed (amended on 2026-12-01), `tessr setup declare
  docs/specs --prefix SPEC --debt docs/guides --history "README.md"` writes nothing and exits 1 with `E-DECLARE-KNOWN`
  and `next: add each file of docs/guides that holds a finding to citations.debt, and "README.md" to
  citations.history, in .tessera/registries.toml by hand, and commit that change alone on the default branch`; with
  `--exclude "docs/guides/**"` alone, `next: add "docs/guides/**" to citations.exclude in .tessera/registries.toml by
  hand, and commit that change alone on the default branch`; before the declaration's commit, `--debt docs/guides`
  gives a line that opens `add each file of docs/guides that holds a finding to citations.debt in
  .tessera/registries.toml by hand; ` and ends with the line the same run gives with no option; `--fix README.md`
  alone keeps that line; each line passes the `next:` grammar's test; and `"docs/guides/a.md"` added by hand to
  `citations.debt` on `main`, committed alone, passes the commit hook, and `tessr check --tree default` reports its
  finding as debt and no `E-DEBT-STALE`.

## AC-396 — tessr fix rewrites inside a debt file only when a path names it, never inside history, and no next line offers to list a file in citations.debt

On a fixture whose Registry `adr` has the template `{PREFIX}-{n:03}.md` and binds `ADR-1` and `ADR-2`, where `debt.md`
(in `citations.debt`) and `hist.md` (in `citations.history`) each hold `ADR-001` and `ADR-1.2`, written when `ADR-1`'s
section 2 was `## 2. Scope`, a later commit inserting `## 2. Terms` before it so that `Scope` is `## 3. Scope` and
`ADR-1.2` in `debt.md` is `E-CITE-IDENTITY`, and `ADR-3` was removed:
- with `debt.md` holding `ADR-001` alone, `tessr fix --plan` and `tessr fix` leave `debt.md`,
  `hist.md` and `.tessera/registries.toml` byte-unchanged; `tessr fix --plan` prints `fix: 0 planned, 0 not planned,
  1 in debt not planned (each has one rewrite: tessr check --debt lists them)`, and its `--json` holds
  `fix_plan.paths` `[]`, `fix_plan.debt_left` 1 and one item of `fix_plan.rewrites` located in `debt.md`, `"planned":
  false` and `"outside": true`; `tessr fix` prints `fixed: 0 rewritten, 0 left, 1 left in debt (each has one rewrite:
  tessr check --debt lists them)` and exits 0;
- `tessr check --debt` lists that `E-CITE-PADDED` with `next: tessr fix debt.md`; `tessr fix
  debt.md --plan`'s diff rewrites `debt.md`'s `ADR-001` to `ADR-1` and touches neither `hist.md` nor
  `.tessera/registries.toml`; `tessr fix debt.md` writes it, prints `fixed: 1 rewritten, 0 left` with no debt clause,
  then `next: git add debt.md`, exits 0, and the next `tessr check --debt` lists no debt finding in `debt.md` and
  reports the entry `E-DEBT-STALE`;
- with `notes/old.md` also in `citations.debt`, holding `ADR-002`, `tessr fix notes` rewrites
  `notes/old.md` alone, `tessr fix notes/old.md debt.md` and `tessr fix .` at the repository root rewrite both, and
  with `plain.md`, a file no list names, holding `ADR-002`, a bare `tessr fix` rewrites `plain.md` alone, while `tessr
  fix debt.md` rewrites `debt.md` alone, prints `fixed: 1 rewritten, 0 left, 1 outside the paths (each has one
  rewrite: tessr check lists them), 1 left in debt (each has one rewrite: tessr check --debt lists them)` and exits 1;
- `tessr fix gone.md`, where no `gone.md` exists, writes nothing and is refused `E-CLI-USAGE` with
  `gone.md names no file or folder of the working tree`; `tessr fix hist.md` writes nothing and prints `fixed: 0
  rewritten, 0 left, 1 left in debt (each has one rewrite: tessr check --debt lists them)`, `debt.md` being left;
  `tessr fix name`, a file `name` at the root, runs the action `fix name`, and `tessr fix ./name`
  takes the file;
- `ADR-003` written in `debt.md` is listed as a debt finding whose `next:` names the removed `ADR-3`, and `tessr fix`
  leaves it, its rewrite withheld as everywhere, as `tessr fix debt.md` does;
- `tessr fix renumber ADR-1.2=ADR-1.3` rewrites `debt.md`'s `ADR-1.2` to `ADR-1.3`, which makes its `E-CITE-IDENTITY`
  go, and leaves `hist.md` byte-unchanged; so do `tessr sync` of a Provisional id written in both files, `tessr
  registry migrate adr` and `tessr registry move adr --path docs/decisions`, each rewriting `debt.md` as a normal
  file;
- no `next:` that `tessr check --debt` prints on the fixtures of this criterion and of the criteria whose titles begin
  "Every file has one of four outcomes" and "A commit that adds findings to a debt file" names `citations.debt`, and
  an `E-CITE-REMOVED` in a normal file names `if <path> records history, list it in citations.history`.

## AC-397 — Every help page of a command ends with an examples section of one to three examples, then a see line, after a description paragraph

For every help page of a command, enumerated from the parser (each top-level command, `fix` alone, each subcommand,
and each action with a help page of its own, `tessr system engine status` among them):
- the one-line description is followed by a description paragraph of one to eight lines;
- after the operands, options and actions, it prints the line `examples:`, then one to three blocks separated by one
  blank line, each two lines, `  # <title>` then `  <command>`, then one blank line, then `see: <page>` as its last
  line;
- every line but the `see:` line is at most 79 characters, and but, in `tessr system completion -h`, the three
  loading lines AC-357 names, each a command printed whole so that it pastes as one line;
- `tessr help <command>` prints the same bytes as `tessr <command> -h`.

The help of a word that only lists its subcommands (`tessr setup`, `tessr registry`, `tessr ledger`, `tessr system`,
`tessr system engine`, `tessr system index`) prints neither `examples:` nor `see:`.

## AC-398 — A command's help shows the first three examples of the examples entry titled with that command, as the entry writes them, read from the package

For every help page of a command, the entry of `src/tessr/manual/examples/` whose title is the command as typed
(`tessr mint`, `tessr setup declare`):
- the help's examples are the entry's sections 2, 3 and 4, in that order, or all of them when it holds fewer; each
  block's comment line is `  # ` and the section's title; each block's command is the first line of the section's
  `console` block without its leading `$ ` and without a trailing `  # exits <n>`;
- on a copy of the installed package where the title of one entry's section 2 is changed, and no other file, the
  help prints the changed title, and `tessr --version` prints another build;
- the help prints no example that is not in that entry.

## AC-399 — Every help page of a command has exactly one examples entry, every examples entry is titled with such a command, and each entry has the shape the help and the replay read

Over the entries of `src/tessr/manual/examples/` and the help pages of commands enumerated from the parser:
- each help page has exactly one entry whose title is its command, and each entry's title is the command of a help
  page; no two entries share a title;
- each entry's section 1 is titled `Setup` and holds exactly one fenced block, its info string `sh`;
- each entry holds at least one later section; each later section's title is at most 75 characters, and its body
  holds, in order, at most one paragraph, at most one `sh` block, exactly one `console` block and at most one `stderr`
  block, and nothing else;
- each `console` block's first line is `$ `, then a command that starts with the entry's title, at most 77
  characters without its `$ ` and without a trailing `  # exits <n>`.

## AC-400 — Every example replays: from an empty folder, its setup and its own steps exit 0, its command exits as stated, and its outputs equal the expected ones but for three placeholders and the values a run draws afresh, each held to its shape

For every entry of `src/tessr/manual/examples/`, run against the build under test, its examples in the order the
entry writes them, each starting from the state the steps before it left:
- in a new empty folder `<root>/acme`, with `HOME=<root>/home`, `GIT_CONFIG_NOSYSTEM=1`, fixed author and committer
  names, e-mails and dates, `TZ=UTC`, `LC_ALL=C.UTF-8`, no terminal on any stream, and `PATH` naming the build's
  `tessr` and the system's `git`, each line of the entry's Setup and of each example's `sh` block, run by `sh -e` in
  that folder, exits 0;
- each example's command exits 0, or the `<n>` of its `  # exits <n>`;
- each example's standard output equals its `console` block's lines after the first, and its standard error the
  `stderr` block or nothing, byte for byte, once `<root>`, `<version>` and `<build>` are written in place of the
  absolute path of `<root>`, the build's version and its 12-digit build digest, but for the values a run draws
  afresh, each of which matches its shape and nothing more:
  - the digest of the Ledger heads an answer read, any 12 hex digits, in a stamp (`ledgers <digest>`, `ledgers:
    <digest>`), as `"ledger_digest"` in a JSON answer, and last on the first line of a completion answer;
  - the digest of a reset, purge or clear plan, any 16 hex digits, on its `digest` line, in a refusal's `found`, and
    as `"digest"` in a JSON answer;
  - a run of 7 to 64 hex digits that begins the id of a Ledger commit the run holds, a granted, fetched, reset or
    last-seen head included, and a 40-digit commit id on a line naming a ref under `refs/tessera/`: any hex of its
    length;
  - a Provisional id's clone segment, any 6 hex digits, its prefix and its sequence exact;
  - a running engine's pid, any positive integer, its start time, a UTC time to the millisecond, and its uptime, a
    duration as `tessr system engine status` writes it, on that command's `pid` and `started` lines, and in its
    `--json` answer, on a line that says the engine is running, its `pid`, `pid_space`, `started` and `up_seconds`;
- on a copy of an entry with any byte outside those values changed, a ledger digest given 11 hex digits, or a
  Provisional id's prefix or sequence changed, the replay fails and names that example; with one such value replaced
  by another of its shape, it passes, and the replay run to write leaves that line as the page holds it;
- the verdicts are the same when the entry runs in two different root folders;
- the replay run to write rewrites each `console` block's lines after the first and each `stderr` block from the
  execution, and run again to check, it passes with no file changed; on the entry of `tessr mint` with its `--plan`
  example after the example that grants `DEC-2`, the written block reads `would mint DEC-3`;
- on a copy of an entry with one character of one expected line changed, the replay fails and names that example.

A typed plan digest is the one the page printed. A command of an entry that types `--digest <16 hex>` types a value
an earlier example of the same entry printed on a `digest` line, and the replay runs it with the digest the run
printed there in its place:
- the entry of `tessr ledger purge` applies the plan its page printed, and the apply exits 0 with its expected
  output; decided, not built: the entries of `tessr ledger reset` and `tessr setup clear` each apply theirs too;
- on a copy of an entry whose command types 16 hex digits that no earlier `digest` line of the entry holds, the
  replay fails and names that example, in place of running it;
- on a copy whose plan example is removed, the same;
- the replay run to write leaves the typed digest equal to the printed one.

## AC-401 — The see line names the page at the build's version tag for a release build of a published repository, and the file's path in Tessera's repository otherwise

For the help of `tessr mint`, whose entry is `<file>` in `src/tessr/manual/examples/`, and for the `see:` lines of
`tessr explain`:
- with the package's published-repository constant empty, at any version: `see: src/tessr/manual/examples/<file> in
  Tessera's source repository`, and that path is a file of the tree the build was made from;
- with the constant `https://github.com/CodeRoasted/tessera` and the version `0.2.0`: `see:
  https://github.com/CodeRoasted/tessera/blob/v0.2.0/src/tessr/manual/examples/<file>`;
- with the same constant and the version `0.2.0.dev0`, or `0.2.0+local`: the path form of the first case;
- a link of a shipped file to `../../../docs/user-guide/004-brief.md` gives the path
  `docs/user-guide/004-brief.md` in either form.

## AC-402 — The default branch's gate refuses a commit that states a release version whose tag v<version> points at another commit

On a fixture repository whose `pyproject.toml` states `0.2.0` at commit A, tagged `v0.2.0`:
- the default branch's gate passes commit A;
- it refuses a later commit that still states `0.2.0`, naming the tag and the version to state, `0.2.1.dev0` or any
  later `.dev0`;
- it passes a later commit that states `0.3.0.dev0`;
- it passes a commit that states `0.3.0` while no tag `v0.3.0` exists.

## AC-403 — A command's help and tessr explain read no repository, start no engine and open no connection, and print the same bytes for one build at any width and locale

For every help page of a command, and for `tessr explain`, `tessr explain stamp` and `tessr explain E-CITE-IDENTITY`:
- run in an empty folder outside any git working tree, each exits 0 and prints the same bytes as run inside a clone;
- run inside a clone with no engine running, no engine is started and the clone's engine files are not created;
- run with no network reachable, the same bytes;
- run with `COLUMNS=40` and `COLUMNS=200`, on a terminal of 40 and of 200 columns with colour stripped, and with
  `LC_ALL=C` and `LC_ALL=C.UTF-8`, the same bytes.

## AC-404 — tessr explain of a declared word prints its name and aliases, its meaning, the commands that use it, the names its meaning writes, and its pointers

With the build's shipped words file:
- `tessr explain stamp`, `tessr explain STAMP` and `tessr explain "Coordinate stamp"` print the same bytes and exit 0;
- the first line is `Coordinate stamp (also: Stamp)`; a name with no alias prints its name alone;
- the meaning follows, each markdown link written as its text, wrapped at 79 characters;
- `used by:` lists, in the order of `tessr help --all`, exactly the commands whose help page or whose examples'
  expected output writes the name or one of its aliases as a whole word, compared by slug, as an independent scan of
  those texts finds them;
- `see also:` lists the declared names the meaning writes in their case, in the order they appear;
- one `see:` line follows per link of the meaning, in the form of the see-line criterion;
- a line with nothing to list is not printed, and a continued line starts with two spaces.

## AC-405 — tessr explain prints, for every code a refusal can carry, its exit, its meaning and the guide's text that details it

For every code of the build's code catalog:
- `tessr explain <code>` exits 0 and prints `<code>, exit <n>`, then a meaning of one to three sentences, then `see:`
  and a path that is a file of the tree under test, with an anchor that is a heading of that file when it has one;
- `tessr explain` of the code in lowercase prints the same bytes;
- the catalog's codes and exits are exactly the codes and exits the user guide's error tables list;
- every code written as the first argument of a refusal in `src/tessr/` is in the catalog.

## AC-406 — tessr explain of a word it does not define is refused, naming the help of a command of that name and the words that hold it, define it or are spelled near it

- `tessr explain form` exits 1 with `error[E-EXPLAIN-UNKNOWN]`, a `did you mean:` line naming `tessr explain "Document
  form"`, `tessr explain "Registry form"` and `tessr explain "Row form"`, and the `next:` `list every word and code
  tessr explains: tessr explain`;
- `tessr explain W3` names `tessr explain "Reset witness"`, and `tessr explain C2` names `tessr explain "Check arm"`;
- `tessr explain mint` names `tessr help mint` first;
- `tessr explain ledgr` names `tessr explain "Ledger"`;
- no `did you mean:` line names more than five commands;
- `tessr explain` alone exits 0 and prints every primary name of the shipped words file, one a line in slug order,
  then every code of the catalog, one a line in code order.

## AC-407 — tessr explain answers each word a newcomer met in tessr's output, typed as tessr prints it

`tessr explain <word>` exits 0 and prints a meaning for each of these words: `stamp`, `coordinate`, `digest`, `"ledger head"`,
`epoch`, `floor`, `"reset witness"`, `durable`, `bound`, `pending`, `unbound`, `followed`, `relinked`, `removed`,
`released`, `retired`, `withdrawn`, `draft`, `drafting`, `unfinished`, `grandfathered`, `debt`, `"folder outcome"`, `label`,
`shape`, `door`, `"global registry"`, `"check arm"`, `land`, `"default branch"`, `outside-policy`, `coverage`,
`E-CITE-IDENTITY` and `E-CITE-HISTORY`.

- the meaning of `"reset witness"` writes W1 to W5, each with its words;
- the meaning of `"check arm"` writes C1 to C6, each with its words;
- the meaning of `retired` says what superseded and withdrawn mean;
- `epoch`, `released`, `floor` and `shape`, which no alias of the shipped file holds (`Epoch` and `Released` are
  released names), print the entries of `Registry epoch`, `Released number`, `Reset floor` and `Entry shape`, the one
  name that holds each as a whole word, byte-identical to `tessr explain` of that name; `tessr explain form`, a word three names
  hold, is refused `E-EXPLAIN-UNKNOWN`, its `did you mean:` naming the three.
- `door` prints the entry of `MCP door`, the one shipped name that holds the word as a whole word, `Door` being a
  released name that no file may declare again.

## AC-408 — Every declared name a help page or an example's expected output writes is a name or an alias of the shipped words file

Scanning the bytes of every help page of a command and every `console` and `stderr` block of every examples entry
for the names and aliases of Tessera's Global registry, in their case and as whole words:
- each one found is a name or an alias declared by `src/tessr/manual/words.md`;
- on a copy where one help text writes `Mintlify`, a name declared by `docs/lexicon.md` alone, the scan fails and names
  the command and the name.

## AC-409 — No help page, expected output, shipped file or code meaning of tessr writes an address of Tessera's own documents

- no help page of a command, no `console` or `stderr` block of an examples entry, and no meaning of the code catalog
  matches an id of a prefix of Tessera's registries other than the Global registry's and the examples registry's,
  `ADR-`, `UG-`, `AC-`, `RUL-`, `MEAS-`, `AUD-`, `BASE-` or `TASK-` followed by a digit;
- `tessr cites` of each file under `src/tessr/manual/` lists only addresses of the Global registry and of the examples
  registry;
- the helps of `tessr system mcp` and `tessr system lsp` end with their `see:` line and name no chapter.

## AC-410 — check with two findings or more prints a summary by code and by folder before its stamp, and prints each finding's lines unchanged

On a fixture whose commit `HEAD` holds 3 `E-CITE-UNKNOWN` in `docs/a/x.md`, 2 `E-ENTRY-UNREGISTERED` for the files
`docs/b/p.md` and `docs/b/q.md`, and 1 `E-CITE-UNKNOWN` in `README.md`, `tessr check --tree HEAD`:
- prints on standard output the verdict `6 findings in 4 files`, then the notices and `ignored[…]` lines, then `by code:`,
  `  4  E-CITE-UNKNOWN`, `  2  E-ENTRY-UNREGISTERED`, then `by folder:`, `  3  docs/a`, `  2  docs/b`, `  1  .`,
  then the stamp;
- standard error holds each finding in its error shape, in `check`'s order, and no line of the summary;
- a finding located in no file of the Judged tree is counted under `(no file)`;
- with findings in twelve folders, the folder block prints ten lines, then `  and 2 more folders, <n> findings`,
  `<n>` the findings of those two;
- counts are right-aligned to the widest count of their block; ties are ordered by code, and by path;
- with one finding, no summary is printed; under `--json`, the answer is unchanged;
- `tessr check` of the same working tree, where the two unregistered files are unfinished notices that the verdict does
  not count, prints `4 findings in 2 files`, then `by code:`, `  4  E-CITE-UNKNOWN`, then `by folder:`, `  3  docs/a`,
  `  1  .`: the summary counts what the verdict counts.

## AC-411 — check --code and --path print only the findings they select, while the verdict, the summary and the exit stay those of the whole judgement

On the fixture of the summary criterion:
- `tessr check --code E-CITE-UNKNOWN` prints the four `E-CITE-UNKNOWN` findings on standard error and no other, the
  verdict `6 findings in 4 files, 4 shown`, the summary of all six, and exits 1;
- `tessr check --path docs/b` prints the two findings located there, `, 2 shown`, and exits 1;
- `tessr check --code E-CITE-* --path docs/b` prints none, `, 0 shown`, and exits 1;
- `tessr check --code E-CITE-UNKNOWN --code E-ENTRY-UNREGISTERED --path docs/a --path docs/b` prints the five
  findings of those two folders;
- `--path docs/a/x.md` selects the findings of that file, and `--path docs` given from the folder `docs/a` is read
  as the folder `docs/a/docs`, as `tessr`'s other path operands are;
- on a tree with no finding, `tessr check --code E-CITE-UNKNOWN` prints `✓ 0 findings` and exits 0.

## AC-412 — check --code or --path with --json, and --code with a code tessr does not raise, are refused E-CLI-USAGE before any judgement

- `tessr check --json --code E-CITE-UNKNOWN` exits 1 with `error[E-CLI-USAGE]` and the `next:` `tessr check --json`;
  `--path docs` with `--json` likewise;
- `tessr check --code E-CITE-UNKNWN` exits 1 with `error[E-CLI-USAGE]`, its message naming `E-CITE-UNKNOWN`;
- neither starts an engine.

## AC-413 — The short help says the configuration is read from the default branch and lists explain, and a changed configuration's line says it takes effect once it lands

- `tessr -h` prints, as the last two lines of its opening paragraph, `that leads nowhere. It reads its configuration,
  .tessera/registries.toml,` and `from the default branch: a change to it takes effect once it lands there.`, and,
  under `Every day:`, after the line of `resolve`, `  explain    what a word or an error code in tessr's output
  means`;
- in a clone of a remote whose working tree's `.tessera/registries.toml` differs from the default branch's, `tessr
  status`'s `configuration:` line ends `your working tree's .tessera/registries.toml differs, and takes effect once it
  lands on origin/main`; in Local mode it names `main`;
- no output of `tessr` writes `read once on`.

## AC-414 — A refusal of a registry that the working tree declares and the default branch does not says so, and its next line lands the change, then runs the command again

In a clone of a remote whose working tree's configuration declares a Registry `notes`, prefix `NOTE`, that the
default branch's does not, with the folder `docs/notes`:
- `tessr mint notes "First"` exits 1, its message holding `notes is declared in your working tree and not yet on
  origin/main`, nothing granted;
- its `next:` lands the configuration and then names `tessr mint notes "First"`; run as printed, each command exits 0,
  and the last grants `NOTE-1`;
- in Local mode, the message names `main`;
- with the working tree also declaring `names = ["Notes"]` for `notes`, and `docs/notes/NOTE-1.md` written by hand:
  `tessr resolve NOTE-1` exits 1, its message holding `NOTE is declared in your working tree and not yet on
  origin/main`, and `tessr brief Notes` exits 1, its message holding `Notes is declared in your working tree and not
  yet on origin/main`; each `next:` lands the configuration and then names the command again, and run as printed
  after the landing and the name's adoption, each exits 0;
- a key, a prefix or a name that neither configuration declares is refused as before, never with that message.

## AC-415 — tessr setup declare <file> --global writes the global registry's tables for that file, creating the file when it is absent, and --plan writes nothing

In a clone of a remote whose configuration declares no Global registry:
- `tessr setup declare docs/lexicon.md --global` with no such file creates it holding `| Name | Aliases | Meaning |`
  and `|---|---|---|`, and appends to `.tessera/registries.toml` a `[global]` table with `key = "lexicon"`, `prefix =
  "TERM"`, `title = "Lexicon"`, `files = ["docs/lexicon.md"]`, and a `[global.rows]` table with `on = "table"`,
  `column = "Name"`, `aliases = "Aliases"`;
- `--key names --prefix NAME --title Names` writes those values;
- on a file whose first table's header is `| Term | Meaning |`, it writes `column = "Term"` and no `aliases`; with
  `--column Word` on a table holding a `Word` cell, `column = "Word"`;
- `--plan` prints the tables and the file it would write, and `git status --porcelain` is the same before and after;
- its `next:` lines, run as printed, end with the configuration landed, after which `tessr mint lexicon "Ledger"`
  binds `TERM-1`.

## AC-416 — setup declare --global refuses a file holding no declaring column, and a global registry already declared or a taken key or prefix, writing nothing

- on an existing `docs/glossary.md` whose tables hold neither a `Name` nor a `Term` cell, `tessr setup declare
  docs/glossary.md --global` exits 1 with `error[E-DECLARE-PATH]`, its `next:` naming the header to add and
  `--column`;
- with `[global]` declared on the default branch, or only in the working tree, it exits 1 with
  `error[E-DECLARE-TAKEN]`;
- with `--prefix ADR` where a Registry declares `ADR`, it exits 1 with `error[E-DECLARE-TAKEN]`;
- in a clone of a remote whose default branch and working tree hold no `.tessera/registries.toml`, `tessr setup
  declare docs/lexicon.md --global --key names`, and the same with `--plan`, exit 1 with `tessr:
  error[E-CONFIG-SOURCE]: docs/lexicon.md: a Global registry is declared into a configuration
  that declares a Registry, and none exists here; expected .tessera/registries.toml declaring a Registry, on the
  default branch or in your working tree, found none.` and `  next: declare a registry first: tessr setup declare
  <folder> --prefix <PREFIX>; then the global registry: tessr setup declare docs/lexicon.md --global --key names`,
  never `E-ENGINE-INTERNAL` or `E-CONFIG-SCHEMA`; on a fixture holding `notes/weekly.md`, a folder `init` neither
  recognises nor finds numbered, that `next:` run as printed, `notes` and `NOTE` in place of its placeholders, leaves
  a working tree whose configuration declares `notes` and the Global registry `names`;
- in each case, no file is written or created.

## AC-417 — A command that needs a global registry the project lacks names setup declare --global as its next line

In a project whose configuration declares no Global registry:
- `tessr mint lexicon "Ledger"` exits 1 with `error[E-MINT-REGISTRY]` and the `next:` `declare one: tessr setup
  declare docs/lexicon.md --global`;
- `tessr mint adr "Title" --alias "Other"` exits 1 with the same code and `next:`;
- that `next:`, run as printed, exits 0;
- with `adr` declared, `tessr mint ard "Title"` exits 1 with `E-MINT-REGISTRY`, its `did you mean:` naming `tessr mint
  adr "Title"` and its `next:` naming that command, not the declaration of a global registry; so does `tessr mint
  ADR "Title"`, a declared prefix written as a key;
- with a Global registry declared, `tessr mint lexicon "Ledger"` of an undeclared key names no `--global`
  declaration.

## AC-418 — Every output that names the global registry writes its key, and tessr mint's help says that its operand is a registry's key or the global registry's key, which status lists

- `tessr mint -h` describes its operand `registry` as `a registry's key, or the global registry's key to declare a
  name; tessr status lists both`;
- in a project whose Global registry has the key `lexicon` and the title `Names`, every line of `tessr status`,
  `tessr status lexicon` and of a refusal that names the Global registry writes `lexicon`, and none writes `Names`
  without `lexicon` on the same line.

## AC-419 — tessr brief of an error code, or of a word tessr explain defines and the repository does not declare, names tessr explain as its next line

In a project whose Global registry declares `Widget` and not `Ledger`:
- `tessr brief E-CITE-IDENTITY` exits 1 with `error[E-BRIEF-TERM]` and the `next:` `tessr explain E-CITE-IDENTITY`;
- `tessr brief Ledger` exits 1 with `error[E-BRIEF-TERM]` and the `next:` `tessr explain Ledger`;
- `tessr brief Widget` answers as before;
- no `next:` of `tessr brief` names `tessr mint` with an argument that starts with `E-`.

## AC-420 — check's skipped arms and reset's witnesses are printed by label and word, and ledger purge never calls a registry withdrawn

- a `tessr check` whose configuration cannot be read prints `not run: C2 entries, C3 unregistered, C4 citations, C5
  links, C6 shapes`, then its reason in parentheses;
- `tessr ledger reset <key> --plan` writes each witness as its label and its words: `W1 histories`, `W2 high-water
  mark`, `W3 reset refs`, `W4 branch tips`, `W5 --floor`;
- no output of `tessr` writes `withdrawn` of a Registry or of its Ledger: `ledger purge`, `setup converge`,
  `check`'s and `resolve`'s refusals, `status` (`ledger <ref> at counter <n>, no longer declared`), and the block
  `tessr setup agents` writes each say `no longer declared`, and `status --json` gives such a Ledger the `status`
  `undeclared`; `withdrawn` stays the alias of `Retired`, an Entry retired with `--force`.

## AC-421 — The commit that adds the first configuration to a repository with history passes the hook, judged by its own configuration, and no next line names that commit again

On a fixture with a remote whose `main` holds three commits of `docs/adr/001-a.md` and `docs/adr/002-b.md` and no
`.tessera/`, in a clone of it, `main` checked out and no hook installed:
- `tessr init --defaults` exits 0, writes `.tessera/registries.toml`, and writes `.git/hooks/pre-commit` and
  `.git/hooks/pre-merge-commit` with the bytes `tessr setup hooks` writes; its last line is `next: git add .tessera &&
  git commit -m "Declare Tessera registries" && git push origin main && tessr init`, and `--json` lists the steps
  `draft` then `hooks`;
- before the configuration is committed, a commit of a new `other.txt` alone through that hook exits 0 and the hook
  prints nothing; so does the same commit in a second such clone whose `.tessera/` is deleted after the draft;
- before the configuration is committed, `tessr mint adr "X"`, `tessr sync`, `tessr adopt docs/adr` and `tessr
  status` are each refused `E-CONFIG-SOURCE`, exit 1, each `next:` the line `init` printed;
- `git add .tessera && git commit` through that hook exits 0: the staged tree is judged by its own configuration,
  each Registry it declares judged as its initialisation, the hook's adoption writes no Ledger, and the hook prints
  `tessr: notice[config]: the default branch holds no configuration, and this tree declares the first one: land
  it`, then `  next: git push origin main && tessr init`;
- until that push, `tessr mint adr "X"`, `tessr sync`, `tessr adopt docs/adr`, `tessr retire ADR-1` and `tessr
  status` are each refused `E-CONFIG-SOURCE`, exit 1, each `next:` `git push origin main && tessr init`; with a
  branch `feature` at that commit checked out, each `next:` is `land the commit of .tessera on main (merge or pull
  request), and run it again: git fetch origin && tessr init`; a provisional mint is not refused; the editor's reads in that
  clone answer as AC-222 states for a default branch that holds no `.tessera/`;
- until that push, no `next:` printed by `init`, the hook, `check` or `status` names the commit already made, and
  each one that names a command runs as printed (AC-39);
- after `git push origin main && tessr init`, run as printed, `adr` holds `ADR-1` and `ADR-2` bound, `tessr mint adr
  "X"` grants `ADR-3`, and the editor's reads answer from the clone; a commit on `main` that stages the removal of
  `.tessera/registries.toml` is then refused `E-CONFIG-SOURCE` through the hook.

With a `.git/hooks/pre-commit` that Tessera did not write and that holds no line running the gate, in a third such
clone, `tessr init --defaults` exits 0, leaves that hook byte-unchanged, writes `.git/hooks/pre-merge-commit`, and
prints `tessr: notice[hook]: .git/hooks/pre-commit: a pre-commit hook Tessera did not write, and tessr cannot see
whether it runs the gate: commits are checked here only if it does`, then `  next: make this line the first command
of that hook, or add it to the configuration of the tool that runs it: "tessr system pre-commit || exit $?"`, then the
draft's `next:` last; the answer of its `--json` step `hooks` holds `"hooks": [{"path":
".git/hooks/pre-merge-commit", "changed": true}]` and `"foreign": [".git/hooks/pre-commit"]`. Once the line `tessr
system pre-commit || exit $?` is the first command of that hook, `tessr setup hooks` prints `unchanged
.git/hooks/pre-commit` and `unchanged .git/hooks/pre-merge-commit` among its lines, and no notice; a line
`# tessr system pre-commit` alone is a comment, and the notice stays. `tessr setup hooks`, run with an unrecognised
hook at either path, exits 0, and no command refuses `E-HOOKS-EXISTS`. The `tessr-check` entry of Tessera's
`.pre-commit-hooks.yaml` is `tessr system pre-commit`.

A hook is recognised only when the gate line is its first command. In a clone whose configuration
has landed, with a hand-written `.git/hooks/pre-commit` whose first line is `#!/bin/sh`:
- holding `tessr system pre-commit || exit $?` then `echo linted`, or `exec tessr system pre-commit # the gate`,
  blank and comment lines alone before it, `tessr setup hooks` prints `unchanged .git/hooks/pre-commit` and no
  notice, and a commit staging a Citation of a number the Registry never granted is refused through that hook, exit
  1; so with `#!/usr/bin/env bash` and with `#!/bin/zsh` as the first line;
- holding that line inside a function, after a line ending in a backslash, inside a heredoc, after `if true; then
  exit 0; fi`, after `true && exit 0`, after `echo linted`, or as `tessr system pre-commit` alone, it exits 0,
  lists the hook under `foreign` and in `lost` with the gate line's number, and prints `tessr: notice[hook]:
  .git/hooks/pre-commit:<line>: this line runs the gate, but only the hook's first command, in one of two exact
  forms, is known to run with its verdict`, then `  next: make it the first command of that hook, after its #!
  line: "tessr system pre-commit || exit $?"`; no answer holds `ended_by`;
- with `#!/usr/bin/env python3`, `#!/bin/sh -n` or no `#!` line, and the gate line second, it lists the hook under
  `foreign` with the notice that tessr cannot see whether it runs the gate;
- with every line ending in CR LF, it lists the hook under `foreign` and in `crlf`, and prints `tessr: notice[hook]:
  .git/hooks/pre-commit: its lines end in CR LF, which the shell cannot run as written`, then `  next: convert
  that hook's line endings to LF, then: tessr setup hooks`.
- with `set -e`, `set -eu` or `set -o nounset` on a line of its own between the `#!` line and
  `exec tessr system pre-commit`, it prints `unchanged .git/hooks/pre-commit` and no notice; with `set -o pipefail`,
  `set +e` or `set -ex` there, it lists the hook under `foreign` and in `lost` with the gate line's number.

The hook asks the default branch alone whether a configuration has landed. With the
configuration landed on `main` and a branch `old` forked before the landing checked out, holding no `.tessera/`, a
commit on `old` staging a Citation of a number never granted is refused through the hook, exit 1:
- in Local mode, and in a clone with the remote's `HEAD` record, each with `next: git merge main` (`git merge
  origin/main` with the remote), which, run as printed, brings the configuration and lets the next commit be judged
  by it;
- in a clone with no `HEAD` record: one whose record was deleted, and one made by `git init`, `git remote add` and
  `git fetch`, `E-CONFIG-SOURCE` at `refs/remotes/origin/HEAD`, `next: git fetch origin && git remote set-head
  origin --auto`; in a clone made by `git clone --single-branch --branch old`, `--depth 1 --branch old`, or
  `--single-branch --no-tags --branch old` then `git fetch origin tag v1`, `next: git remote set-branches --add
  origin '*' && git fetch origin && git remote set-head origin --auto`; each, run as printed, exits 0, and the
  commit is then refused with the `git merge origin/main` route above.

Before any configuration lands, a commit of an unrelated file passes with nothing printed, exit 0:
- in a clone whose draft is uncommitted or deleted;
- on a branch `work` made from `origin/main`, while `main` holds the committed draft and its push has not been made;
- in Local mode, on `main`, while the draft is committed on a branch `setup` whose configuration names `main`;
- in a teammate's clone, with the hooks installed, that fetched a pushed branch `tessera-setup` holding the draft,
  `origin/HEAD` naming `main`.

With a `HEAD` record naming `legacy`, a branch the clone holds that has no configuration, while `main` holds it, the
hook reads `legacy` as every command does: a commit on `old` passes, and `git remote set-head origin --auto`, run
as printed, makes it refused as above.

In a repository with no remote and three commits on `main`, holding the same two documents:
- `tessr init --defaults` writes both hooks; before the commit, `tessr mint adr "X"` is refused, its `next:` `git add
  .tessera && git commit -m "Declare Tessera registries" && tessr init`;
- with a branch `feature` checked out and `.tessera` not committed, its `next:` is `git add .tessera && git commit -m
  "Declare Tessera registries"; then land that commit on main (merge or cherry-pick), and run it again: tessr init`; once the
  configuration is committed on `feature` through the hook, which exits 0 and prints the `notice[config]` line
  above with this same `next:`, its `next:` is `land the commit of .tessera on main (merge or cherry-pick), and run it again:
  tessr init`.

In an unborn Local-mode repository, the first commit keeps the judgement AC-19 proves: its own configuration, its
absent Ledger projected with the day of the commit. In such a repository holding untracked `docs/adr/0001-a.md` and
`docs/adr/notes.md`, `tessr init --defaults` writes both hooks and prints `next: git add .tessera docs/adr && git
commit -m "Declare Tessera registries" && tessr init`; run as printed, it exits 0, the hook refusing nothing, `adr`
holds `ADR-1` bound, and `docs/adr/notes.md` is unregistered until `tessr adopt docs/adr/notes.md` numbers it
`ADR-2`.

A clone of a remote created empty. With a bare remote whose `HEAD` names `refs/heads/main` and
which holds no commit, cloned, then `docs/adr/0001-a.md` and `docs/adr/notes.md` written in the clone:
- `tessr init --defaults` exits 0, writes the draft and both hooks, and its last line is `next: git add .tessera
  docs/adr && git commit -m "Declare Tessera registries" && git push origin main && git remote set-head origin
  --auto && tessr init`; run as printed, it exits 0, the hook refusing nothing, `adr` holds `ADR-1` bound on the
  remote's Ledger, and `docs/adr/notes.md` is unregistered;
- no command run in that clone before the push prints `git fetch origin && git remote set-head origin --auto`;
- with `refs/remotes/origin/HEAD` deleted from a clone that holds `refs/remotes/origin/main`, `tessr init` is
  refused as a stale view, as before.

A remote the clone holds no ref of is asked, and the draft's line merges the default branch first. Each case below
reaches `adr` holding `ADR-1` bound on the remote's Ledger by running the printed `next:` lines as printed, git's own
advice never needed, and keeps every document of both sides:
- a local repository holding `docs/adr/0001-a.md`, with or without commits of its own, whose `git remote add
  origin` names a bare remote holding one commit of `README.md` on `main`, never fetched: `tessr init --defaults`
  exits 1, writes no file, and refuses `E-CONFIG-SOURCE` at `refs/remotes/origin/HEAD`, `next: git fetch origin &&
  git remote set-head origin --auto && tessr init`; that line drafts, and the draft's `next:` begins `git merge
  --no-edit --allow-unrelated-histories origin/main && ` when the local `main` has commits, `git merge --no-edit
  origin/main && ` when it has none;
- a clone of an empty remote, after a second clone pushed `README.md` to `main` and before any fetch: the same
  refusal and the same route, the merge without `--allow-unrelated-histories`;
- the empty-remote case above runs `git ls-remote` once per command before the push, and none after it;
- with the remote unreachable and no ref of it in the clone, `tessr status` and the commit hook refuse
  `E-CONFIG-SOURCE` at `refs/remotes/origin/HEAD`, `next: git fetch origin`.
- but in the clone of the empty remote, after `tessr init --defaults` and with the remote
  unreachable, a commit of an unrelated file through the hook exits 0 and prints `tessr: notice[config]: origin does
  not answer and this clone holds no ref of it: the hook reads it as empty, as it was when this clone was made, so a
  configuration landed there since is not seen`, then `  next: once origin answers, record it: git fetch origin`;
  `git add .tessera docs/adr && git commit` there is judged by its own configuration, exit 0, and prints that
  notice and the first-configuration notice; `tessr status` still refuses; in a repository made by `git init` and
  `git remote add origin`, the remote unreachable, the same unrelated commit is refused as above.

In a repository made by `git init` and `git remote add origin`, never fetched, its hooks installed, whose remote's
`main` holds a landed configuration, a commit staging a Citation of a number never granted is refused through the
hook, `E-CONFIG-SOURCE`, `next: git fetch origin && git remote set-head origin --auto && tessr init`.

## AC-422 — Public Tessera declares no Measurements, Audits, Baselines or design notes registry and no file of it cites one

Built for the cut; the public repository's own bullets hold once it exists.

At the default branch's tip of the public repository, and, until it exists, at the cut `tools/cut.py` makes of the
commit under test from its declaration `private/cut.toml`:

- `.tessera/registries.toml` declares `scope = "tessera"` under `[project]`, no Registry of prefix `MEAS`, `AUD`,
  `BASE`, `DNOTE` or `TASK`, and no `[scopes]` table;
- no tracked file holds a token `MEAS-<n>`, `AUD-<n>`, `BASE-<n>`, `DNOTE-<n>` or `TASK-<n>`, with or without a
  scope, markdown code included;
- no ruling holds the field of the Founder's own words, which the declaration names under `fields`: no line of a
  tracked file opens with that field's label, and the shape of the Rulings registry declares no such field;
- no tracked file holds the row of a ruling the declaration leaves out, nor cites one;
- it holds no path the declaration lists, `docs/design-notes/`, `docs/tasks.md` and `.tessera/moves` among them;
- `git ls-remote origin 'refs/tessera/*'` lists no ref of the registries `measurements`, `audit`, `baseline`,
  `design-notes` or `tasks`, once the public repository exists;
- `tessr check --tree default` exits 0, once the public repository exists;
- `tools/cut.py` exits 0 on the commit, refusing none of its files.

## AC-423 — A scope is declared, and init derives it from the remote's URL, never from the folder

**The scopes fixture**, which the criteria name: two bare remotes, `pub` and `priv`, each with a clone made by
`tessr init --defaults --preset decisions` and pushed: `pub` with `ADR-1` "Engine", holding section `ADR-1.2`, and
`ADR-2` retired with `ADR-1` as its successor; `priv` with `[scopes.pub] url = <pub's URL>` and a file citing
`pub::ADR-1`, `pub::ADR-1.2`, `pub::ADR-9` and `pub::ADR-2`; each clone's scope the one `init` derived; both
configurations at the first schema that admits `project.scope` and `[scopes]`.

- `tessr init --defaults` in a clone of `git@host:Org/My_Repo.git` checked out in a folder `work`, and in one of
  `https://host/org/my-repo` in a folder `x`, writes `scope = "my-repo"` under `[project]` in both;
- in a repository with no remote, it writes no `scope`, and a file there writing `pub::ADR-1` is refused
  `E-CITE-SCOPE`, its `next:` naming `project.scope`;
- `scope = "My Repo"`, `"-a"`, `"a-"` and a 65-character value are each refused by `tessr setup validate`, naming the
  key and the grammar;
- with `scope = "tessr"` declared, moving the clone's folder or the remote's name changes no answer of `check`,
  `brief` or `resolve`.

## AC-424 — A foreign Citation is one token, and an id written after :: is never a local Citation

In `priv` of the scopes fixture AC-423 describes, whose own `ADR-1` exists:

- `pub::ADR-1.2` is one Citation of scope `pub`, `ADR-1.2`, and no Citation of the local `ADR-1`; `tessr brief ADR-1`
  in `priv` lists no citer on that line;
- `pub::ADR-1.` ends at `ADR-1`; `pub::ADR-1x` is no Citation; `x::ADR-1` names scope `x`;
  `UNKNOWN::ADR-1` is no Citation, foreign or local;
- `priv::ADR-1`, the repository's own scope written, is a local Citation of `ADR-1`;
- in markdown code, `pub::ADR-1` cites nothing; in a link destination it is a foreign Citation;
- with a declared name `adrs`, `adrs::ADR-1` cites no name, and in prose `adrs` still cites its name;
- the language server's semantic tokens give `pub::ADR-1.2` one range covering the scope, `::` and the Address.

## AC-425 — A foreign scope the configuration does not declare is refused, so a repository cites only the scopes it declares

On the scopes fixture AC-423 describes.

- In `pub`, which declares no `[scopes]`, a line writing `priv::ADR-1` is refused `E-CITE-SCOPE`, exit 1, located at
  the token, `next:` naming `[scopes.priv]`; no fetch is made;
- in `priv`, `other::ADR-1` is refused the same way, and `pub::ADR-1` is not;
- with `[scopes.priv] url = <priv's URL>` added to `pub`'s configuration, `priv::ADR-1` in `pub` is no longer refused
  for its scope: no direction between scopes is built in.

## AC-426 — A foreign scope is fetched into a store of its own when the Ledgers are, and the clone's shallow file never changes

On the scopes fixture AC-423 describes.

In `priv`:

- `tessr system fetch` and `tessr sync` each create or update `$GIT_DIR/tessera/scopes/pub.git`, a bare repository
  whose `refs/tessera/tip` is `pub`'s default branch tip, shallow at depth 1, and whose `refs/tessera/alloc/*` equal
  `pub`'s; `git -C <the clone> cat-file -e <pub's tip>` fails: no foreign object is in the clone's store;
- the bytes of the clone's `$GIT_DIR/shallow`, absent or not, are the same before and after, and a `check` after it
  computes no attribution record again;
- after a new commit is pushed to `pub`, `tessr check` from the command line, with a Citation of a section that
  commit added, fetches once and verifies it; the commit hook and `tessr check --fetched` fetch nothing and refuse it,
  `next:` naming `tessr sync`;
- deleting the store and running `tessr system fetch` gives the same verdicts;
- after a fetch that moves `pub`'s tip, the store's `refs/tessera/previous/` holds the tip and Ledger heads the
  store held before it, and the store holds no object that neither its refs nor those reach; after two fetches that
  each move the tip, however close together, no object reached only by the tip before the previous one remains;
  with `pub`'s Ledger ref deleted on its remote, its head is kept under `refs/tessera/previous/` for one fetch, then
  dropped; with `[scopes.pub]` removed from the
  configuration, `tessr system fetch` deletes `$GIT_DIR/tessera/scopes/pub.git`;
- with a `tessr check` whose lazy fetch of `pub` takes 50 s, a `tessr mint` sent 1 s after it
  answers with no wait for that fetch; a second `tessr check` sent meanwhile does not wait on `pub`'s lock and judges
  at the store as it stands, its stamp's line for `pub` naming that tip; a read of an object of the previous tip that
  began before the fetch's pruning still succeeds.

## AC-427 — Each foreign Citation is verified, refused or unverified at its scope's fetched coordinate, which the stamp names

On the scopes fixture AC-423 describes.

In `priv`, after `tessr system fetch`:

- `tessr check` verifies `pub::ADR-1` and `pub::ADR-1.2`; refuses `pub::ADR-9` `E-CITE-UNKNOWN`, its location the
  file, line and column, its Address written `pub::ADR-9`; and passes `pub::ADR-2` as a retired Entry's Citation
  passes;
- its stamp holds the line `scope pub at <pub's tip, 12 hex>, ledgers <12 hex>`, and `--json` a `scopes` object with
  that tip and digest;
- before any fetch, the same file gives no finding: each Citation is listed under `unverified` in `--json`, the text
  prints one notice counting them, and the stamp says `scope pub not fetched`;
- no finding names a file of `pub`, and `tessr fix --plan` proposes no change to one.

## AC-428 — A foreign scope that cannot be fetched leaves its citations unverified, with one notice, and never an error

On the scopes fixture AC-423 describes.

In `priv`, with `[scopes.pub] url` naming an unreachable URL that holds a user and a password:

- `tessr system fetch` exits 0 after fetching `origin`, and prints one notice for `pub` with git's first error line,
  the user and the password removed;
- `tessr check`, with no store ever fetched, exits 0 with the Citations unverified and one notice `notice[scope]:
  pub: 4 citations unverified: fetching failed (…)`;
- with a store fetched before the URL broke, the verdicts are those of that store's coordinate, the stamp names it,
  and the notice reads `notice[scope]: pub: fetching failed (…); judged at its last fetch, <that tip, 12 hex>`;
- a second `tessr check` within ten minutes of the failed fetch makes no fetch attempt for `pub`,
  its notice adding `not fetched again until <time>`; `tessr system fetch` then tries again at once;
- an attempt whose remote gives no first byte within 5 s fails then; with a remote that answers at
  once and then sends `pub`'s tip slowly, a transfer of 120 s in all, never pausing 30 s, past the engine's 90 s
  answer bound: `tessr system fetch` completes and the store holds the tip, its client having received a `102
  Processing` at most every 10 s while bytes arrived; with the engine stopped from answering mid-fetch (its process
  paused), the client fails `E-ENGINE-LOST` 90 s after the last interim answer; a command-line `tessr check` that
  fetches lazily stops after 60 s, leaves the store as it was, and prints `notice[scope]: pub: the fetch takes longer
  than a check waits: run tessr system fetch`; with the transfer pausing 30 s, both fail as a failed fetch;
- with `pub`'s tip moved to a commit whose configuration states a schema this build does not read, `tessr system
  fetch` keeps the store's previous tip, the verdicts are those of that tip, and the notice reads `notice[scope]: pub:
  its configuration at <new tip, 12 hex> is schema <n>, which this build does not read; judged at its last readable
  fetch, <previous tip, 12 hex>`; with no readable tip ever fetched, the Citations are unverified, the notice ending
  `; 4 citations unverified`, and `check` exits 0; `tessr system fetch` prints, for `pub`, `scope
  pub: kept at <previous tip, 12 hex>: its configuration at <new tip, 12 hex> is schema <n>, which this build does not
  read`, never `scope pub: fetched`.

## AC-429 — brief, resolve and the MCP door answer a foreign Address from its scope's store

On the scopes fixture AC-423 describes.

In `priv`, after `tessr system fetch`:

- `tessr resolve pub::ADR-1.2 --json` answers `pub`'s file, lines and bytes for `ADR-1.2` at the store's tip, with
  `"scope": "pub"` and the stamp's line for `pub`;
- `tessr brief pub::ADR-1` gives `ADR-1`'s text at that tip, its cites as `pub` resolves them, and as citers the
  citations of it in `priv` alone; its `coverage.beyond.citers` counts `priv`'s citations of `ADR-1`'s neighbours,
  never `pub`'s own;
- the MCP door's `resolve` and `brief` answer the same JSON; `hint` of a text holding `pub::ADR-1` lists it;
- `tessr resolve pub::ADR-9` is refused `E-RESOLVE-UNKNOWN` naming scope `pub`; with no store, `E-SCOPE-UNFETCHED`,
  `next:` naming `tessr system fetch`.

## AC-430 — A local clone setting opens a foreign node's file, and judges nothing

On the scopes fixture AC-423 describes.

In `priv`, with `git config tessera.scope.pub.clone <a clone of pub>`:

- the language server's definition of `pub::ADR-1.2` opens that clone's file at `ADR-1.2`'s heading; without the
  setting it answers no definition and still a hover card;
- a section added to `ADR-1` in that clone and not pushed: a Citation of it is refused, its `found` saying the clone
  holds it unlanded, `next:` to land it and fetch; `check`'s other verdicts and its stamp are byte for byte those
  without the setting;
- the setting is read from git's configuration only; `.tessera/` and every tracked file are the same with or
  without it.

## AC-431 — A foreign rename is refused at the next fetch with its rewrite, in a full check and never in the hook for an unchanged file

In the scopes fixture AC-423 describes, after `pub` retires `ADR-1` with `ADR-3` as its successor and records `ADR-1.2 → ADR-3.1` in
its `.tessera/moves`, and `priv` fetches:

- `tessr check` in `priv` refuses `pub::ADR-1.2`, `next:` the rewrite `pub::ADR-3.1`; `tessr fix` writes it in
  `priv`'s file, and nothing outside `priv`;
- a commit in `priv` that changes another file passes its commit hook; a commit that changes the citing file without
  the rewrite is refused by it;
- `pub`'s working tree and remote are unchanged.

## AC-432 — A name's number written outside markdown code is refused, and its next line names the name

**The names fixture**, which both name: a clone made by `tessr init --defaults --preset decisions`, with a remote,
declaring a Global registry `names` (prefix `NAME`, `docs/names.md`, `rows` with `column = "Name"` and
`aliases = "Aliases"`) whose Ledger binds `NAME-1` to `Ledger`, `NAME-2` to `Engine`, retired with `NAME-3` `Engine
room` as its successor, and `NAME-4` to `Cache`, retired with none; and `ADR-1` minted.

On the names fixture, with `ADR-1`'s file and a file `src/x.py` writing, in this order, `NAME-1`, `NAME-1.x`, `NAME-2`,
`NAME-4`, `NAME-9`, and `NAME-1` in a code span and in a fenced block:

- `tessr check`, `tessr check --tree staged` once staged, and the commit hook each refuse `E-CITE-NAME-NUMBER`, exit 1,
  at each of the first five tokens in both files, located at the whole token, and nowhere in the code span or the
  block; no other code is given at those tokens;
- their `next:` lines are, in order, `write the name Ledger in its place` (twice), `write the name Engine room in its
  place`, and `write the words you mean: a name is never cited by a number` (twice);
- `tessr fix --plan` proposes no rewrite for them, and `tessr fix` writes no file for them;
- an entry of `.tessera/ignore.toml` whose `code` is `E-CITE-NAME-NUMBER` is refused `E-IGNORE-CODE`, exit 1, at its
  `code` key;
- with `ADR-1`'s file listed in `citations.history`, its tokens are listed under `history` with the code
  `E-CITE-NAME-NUMBER` and are no finding, and `src/x.py`'s still are;
- after the prefix is changed to `TERM` in its own commit, a token `NAME-1` written then is refused
  `E-CITE-NAME-NUMBER` with the same `next:`, never `E-CITE-STALE`.

## AC-433 — What a person reads names a declared name by the name, never by its number

On the names fixture AC-432 describes, with `ADR-1` writing `Ledger` once and nothing else of the Global registry:

- `tessr system hint "how does the ledger work"` prints a notice and a note whose item for the name is `"Ledger"
  (name "ledger")`, and no `NAME-` token on any line; the note's header ends `read one with tessr brief <address or
  name>`; `--json` keeps the item's `address`, `NAME-1`;
- `tessr brief Ledger` prints `Ledger` where a node line prints an Address, and `tessr brief ADR-1` lists it under
  cites as `Ledger`; no line of either holds `NAME-1`; `--json` is unchanged;
- `tessr brief Ledgr` suggests `tessr brief Ledger`;
- the language server proposes no completion after `NAME-`, and its hover on `Ledger` in `ADR-1` heads the card with
  `Ledger`;
- the MCP door's answers are the engine's JSON, unchanged.

## AC-434 — A foreign name is read after a declared scope in markdown prose, and ends at the longest name of that scope, case folded, or at its head before a fetch

**The names fixture of scopes**, which the foreign-name criteria name: the scopes fixture AC-423 describes, where
`pub` also declares a Global registry `lexicon` (prefix `TERM`, `docs/lexicon.md`, `rows` with `column = "Name"` and
`aliases = "Aliases"`) binding `Ledger`, `Desired state` with alias `desired`, `Node.js`, `Knowledge`, `Knowledge
base`, `New name` and `Straße`; `Old name` retired with `New name` as its successor by `tessr fix name`; `Gone`,
the one name of its Entry, retired with that Entry by `tessr retire <its id> --force`; and `Epoch`, an alias of
`Ledger`, retired then released; and where `priv` declares a Global registry `words` (prefix `WORD`, `docs/words.md`)
binding `State`.

In `priv`, with `pub` fetched:
- in a markdown file, `pub::Ledger.` is one name Citation of scope `pub`, ending before the `.`; `pub::Node.js` is
  one, `Node.js`; `pub::Knowledge base` cites `Knowledge base` and `pub::Knowledge graph` cites `Knowledge`, the
  longest name that matches;
- `pub::Desired State`, `pub::desired state`, `pub::DESIRED STATE` and `pub::Desired` followed by a line break and
  `state` each cite `Desired state`, one span to the end of `state`, and `State`, `priv`'s own name, cites nothing
  inside any of them; `pub::desired` cites the alias `desired` of `Desired state`, its exact case winning;
- `pub::Strasse`, `pub::STRASSE` and `pub::Straße` each cite `Straße`, the span ending after
  the folded match;
- `pub::Ledger-2` is no name Citation; `pub::ADR-1` is a foreign Address, never a name;
- in `src/x.rs`, a file read whole, `pub::Ledger` cites nothing; in markdown code it cites nothing;
- in a block quote, nested or not, held in a list item or holding a list, and in the front matter, `pub::Ledger`,
  `pub::Ledgr` and `priv::State` cite nothing, with no finding, and `pub::ADR-1` there is a foreign Address; the same
  with `pub` not fetched, where nothing but `pub::ADR-1` is listed under `unverified`;
- `std::fmt` and `tesera::Ledger` in markdown prose cite nothing, with no finding and no notice;
- `priv::State`, the repository's own scope written, cites `priv`'s own `State`, and so does `priv::state`;
- the language server gives `pub::Desired State` one semantic token covering the scope, `::` and the name.

With `pub` not fetched:
- `pub::Desired State` is unverified at its head, `pub::Desired`, listed so under `unverified`; `State` after it cites
  `priv`'s `State`; after `tessr system fetch`, the token is `pub::Desired State` and `State` cites nothing there, and
  the stamp's line for `pub` differs between the two runs.

## AC-435 — A foreign name Citation is verified, refused or unverified at its scope's fetched coordinate, and a renamed name's citation is rewritten by fix

On the names fixture of scopes AC-434 describes, in a markdown file of `priv`:
- with `pub` fetched, `pub::Ledger`, `pub::desired` and `pub::Knowledge base` are verified, no finding, and
  `check --json` lists each with the stamp's line for `pub`;
- `pub::Old name` is refused `E-CITE-NAME-RETIRED`, exit 1, located at the token, its `next:` the rewrite to
  `pub::New name`; `tessr fix --plan` lists that rewrite and `tessr fix` writes it, changing no file of `pub`;
- `pub::Gone` and `pub::Epoch` are refused `E-CITE-NAME-RETIRED`, their `next:` `write the words you mean`,
  and `tessr fix` writes nothing for them;
- `pub::Ledgr` is refused `E-CITE-UNKNOWN` at its head, `pub::Ledgr`, its `did you mean:` naming `pub::Ledger`;
- a name `New row` declared at `pub`'s tip, committed there before its Ledger act, is refused `E-CITE-PENDING` with
  its scope until `pub` binds it and `priv` fetches again;
- `pub` renaming `Ledger` to `Journal` (`tessr fix name Ledger Journal` in `pub`, landed): before `priv` fetches,
  `pub::Ledger` stays verified; after, a full `check` refuses it `E-CITE-NAME-RETIRED` with the rewrite to
  `pub::Journal`, and a commit of `priv` that does not change the citing file passes the commit hook;
- with `pub` never fetched, each of these is unverified, a notice and no finding, and the exit is that of the rest.

## AC-436 — A foreign name's number is refused as a local one is, its next naming the name with its scope

On the names fixture of scopes AC-434 describes, `pub` fetched, a markdown file of `priv` and `src/x.py` each writing
`pub::TERM-1` (the number of `Ledger`), `pub::TERM-<n>` of `Old name` and `pub::TERM-99`, never granted:
- each is refused `E-CITE-NAME-NUMBER`, exit 1, in both files, located at the whole token, and no other code is given
  there;
- their `next:` lines are `write the name pub::Ledger in its place`, `write the name pub::New name in its place` and
  `write the words you mean: a name is never cited by a number`;
- `tessr fix --plan` proposes no rewrite for them;
- with `pub` not fetched, each is an unverified foreign Address, no finding.

## AC-437 — Declaring a scope imports none of its names, and a row redeclaring a foreign name is an ordinary row

On the names fixture of scopes AC-434 describes, `pub` fetched:
- in a markdown file of `priv`, `Ledger` written bare cites nothing, and `tessr brief Ledger` in `priv` exits 1 with
  `E-BRIEF-TERM`, its `did you mean:` naming `tessr brief pub::Ledger`, and its `next:` `tessr explain Ledger`,
  `Ledger` being a word the shipped words file defines (AC-419);
- `tessr mint words "Ledger"` in `priv`, its meaning cell written `See pub::Ledger.`, declares a row that `check`
  judges as any: `Ledger` written bare then cites `priv`'s own entry, and the row's meaning cites `pub::Ledger`,
  verified; the row's own name matches nowhere inside `pub::Ledger`;
- `tessr brief "pub::Desired State"` and `tessr resolve "pub::desired state"` answer `pub`'s `Desired state` from the
  store, stamped with `pub`'s line; `tessr brief ADR-1` of a file citing `pub::Ledger` lists it under cites as
  `pub::Ledger`;
- the MCP door's `brief` with `pub::DESIRED STATE` answers the same node.

## AC-438 — The Global registry's first Ledger binds every declaring row the declaring commit holds, after its registries, and a row the tree refuses keeps its own finding

On a fixture with a remote whose default branch declares `adr` over `docs/adr/0001-a.md` and `0002-b.md`, converged,
and no Global registry, a commit adds the `[global]` table and its `rows` table, `files = ["docs/lexicon.md",
"docs/words.md"]`, and nothing else in its configuration, with `docs/lexicon.md` declaring, in order, `Ledger` (alias
`Ledgers`), `Desired state`, `Floor` and a second row `Ledger`, a duplicate, and `docs/words.md` declaring `Engine`:
- `tessr adopt .tessera/registries.toml --plan` in that working tree lists, marked `(at ledger creation)`, `Ledger`
  and `Ledgers`, `Desired state`, `Floor`, then `Engine`, each with its count of citations, and writes nothing;
- the declaring commit's `tessr check --tree staged` reports no `E-NAME-UNREGISTERED`; the duplicate row is refused
  `E-NAME-DUPLICATE` at its line, and nothing else of the declaring files is a finding;
- after the landing and `tessr setup converge`, the Global registry's first Ledger commit binds the registries'
  names first, then `Ledger` and `Ledgers` to one number, `Desired state`, `Floor` and `Engine` to the next ones in
  that order, one `bind` line per name with its citations `at <the declaring commit>`, authored by Tessera's fixed
  identity; two clones that converge build the same object;
- `tessr check --tree default` then reports the duplicate row alone; once it is removed in a commit, `check` exits 0,
  and a row `Valve` added to `docs/lexicon.md` afterwards is `E-NAME-UNREGISTERED` until `tessr adopt
  docs/lexicon.md#Valve`;
- `docs/glossary.md`, a declaring file added to `files` in a later commit with a row `Gate`, leaves `Gate`
  `E-NAME-UNREGISTERED` until an act binds it: only the creation binds rows.

## AC-439 — Under enforce new, the entries a Registry's first adoption adopts are old, so an adoption that sets the shape grandfathers them

On a fixture whose one root commit holds `docs/tasks.md` with tasks `JOB-1` to `JOB-11`, none holding a `Size`
field, and a configuration declaring `tasks` with a shape requiring `Size` under `shape.enforce = "new"`, its Ledger
created by the first convergence:
- `tessr check --tree staged` of that root commit, before it lands, and `tessr check --tree default` after it, report
  no `E-SHAPE-FIELD` for `JOB-1` to `JOB-11`, and `tessr status` prints `notice[shape]` counting the 11
  grandfathered entries the shape would refuse;
- a commit adding `JOB-12` without `Size` is refused `E-SHAPE-FIELD` for `JOB-12` alone;
- the same tasks on a fixture whose first commit holds them with no configuration and whose second commit declares
  `tasks` with `enforce = "new"` grandfather the same 11 entries, the second commit being the adoption;
- a commit after the adoption that sets `enforce = "new"` on a Registry declared earlier grandfathers what the commit
  before it bound, as before;
- with `docs/tasks.md` listed in `citations.debt`, its citation findings are debt and its entries' shapes are
  grandfathered, never debt; removing it from `citations.debt` changes no shape verdict;
- deleting the Derived index changes no verdict: the adoption commit is derived, never stored.

## AC-440 — The User guide's examples and the output blocks it shows replay against the build

For every chapter of `docs/user-guide/`, run against the build under test as a person typing it from the
top would, from a new empty folder `<root>/work` under AC-400's fixed environment, its hidden steps (`<!-- replay`
blocks, run by `sh -e`) and its examples in page order, on one state:
- **A `$` block**: each line starting `$ ` is a command, run in the current folder (`<!-- replay: in <folder> -->`
  sets it); each exits 0, or the `<n>` of its `  # exits <n>`. Under a command each of whose pipelines runs `tessr`,
  the lines up to the next command or the fence equal what it printed, standard output and standard error as one
  terminal shows them; under any other command, `git` or `cat`, the block shows nothing;
- **A `shows` marker**: the block after `<!-- replay: shows <command> -->` (`  # exits <n>` after the command when it
  exits other than 0) opens on its one command line, `$ <command>` exactly as the marker states it, its filter and
  exit included, and its other lines equal what that command printed, run there as an example's command is, whatever
  tool it is, a filter such as `| sed -n 2p` included;
- **A terminal example**, after `<!-- replay: at a terminal -->`, runs on a pseudo-terminal, colour off, each
  question answered as the page types it;
- **Not run**: an example after `<!-- replay: not run: <reason> -->`, its reason not empty, is left as written and
  counted; before a block holding no command, it says why that block is tied to no run;
- the outputs are compared byte for byte once `<root>`, `<version>` and `<build>` are written in place of their
  values, but for the values a run draws afresh, each held to its shape exactly as AC-400 holds them: the Ledger heads
  digest, a plan's digest, a hex run beginning a Ledger commit's id, a Provisional id's clone segment, and a running
  engine's pid, pid space, start time and uptime;
- every chapter replays with no difference, the guide holding more than 200 examples, and `tools/guide_replay.py
  --unmarked` lists no block: every block holding no command takes a `not run` marker, every block a `shows` marker
  ties to a run opens on its command line, and the guide holds both kinds;
- run with `--write`, the replay rewrites every example run and every shown block from the run, its command line and
  the exit each command line or marker states included, and run again to check, it passes with no file changed.

The replay refuses, naming the chapter and the line:
- an output written by hand that the build does not print, a refusal stated with no exit or the wrong one, and a shown
  block that departs from its command's output, each as a difference;
- output written under a command that is not Tessera's, run or not run;
- a `<!-- replay` comment that is none of the five markers, a `not run` marker followed by no example, a block both
  shown and not run, a `shows` marker followed by a block that does not open on its one command line, and a terminal
  marker followed by a block holding none, each as a defect;
- under `--unmarked`, exit 1, each block holding no command and no marker, by chapter and line.

A typed plan digest is the one the page printed, as AC-400 holds an entry to it. A command of a chapter that types
`--digest <16 hex>` types a value an earlier block of the same chapter printed on a `digest` line,
and the replay runs it with the run's digest in its place, so the chapter's apply is run, never marked `not run` for
its digest; a typed digest no earlier block printed is a defect, named by chapter and line.

## AC-441 — Completion offers declared names and Registry prefixes from a word's first letters

`textDocument/completion` answers the declared names and the prefixes a word's first letters begin.

**The words fixture**, which AC-442, AC-443 and AC-444 name too: a clone with a remote, declaring:
- a directory registry `decisions` (prefix `DEC`, title `Decisions`, no `names`), holding `DEC-1` "Use Postgres" with
  a section headed "Decision", `DEC-2` "Cache reads", retired, its file still there, and `DEC-3`, retired, its file
  removed;
- a Global registry `names` (prefix `NAME`, `docs/names.md`, `rows` with `column = "Name"` and `aliases =
  "Aliases"`), whose Ledger binds `Ledger` ("The record of every number granted. It never forgets one."), `Ledger
  head` ("The newest commit of a Ledger."), `Lexicon` with the alias `Word list` ("The file that declares the
  names."), `Head` ("A tip."), `Delta` ("A change."), `ubCode` ("Another tool.") and `Engine`, retired; its file also
  declares a row `Spare part` that no Ledger row binds;
- a tracked `docs/notes.md`.

A scripted LSP session over stdio, as AC-83's: `initialize`, `didOpen` of `docs/notes.md` with the line under test as
its last line, then `textDocument/completion` with the cursor at that line's end. "Answers" lists the items' `label`
values in the order of `items`:

- `initialize` advertises `completionProvider.triggerCharacters` `["-", "."]`: no letter is a trigger character;
- **from the first letter**: `The l` answers `Ledger`, `Ledger head`, `Lexicon`, with `isIncomplete` false; each
  item's `textEdit` replaces the `l`, from its word start to the cursor, with the item's `label`, and its `filterText`
  equals that `newText`; no item holds `commitCharacters`;
- **case is folded, and the declared spelling is inserted**: `The L`, `The led`, `The LED` and `The Led` each answer
  the names that begin with those letters once both are case folded, `The led` answering `Ledger`, `Ledger head`,
  whose `textEdit` replaces `led` with `Ledger` and with `Ledger head`; `an UB` answers `ubCode`, replacing `UB` with
  `ubCode`;
- **an alias**: `a w` answers `Word list`, inserting `Word list`;
- **a name of several words is completed whole**: `the Ledger h` answers `Ledger head`, replacing `Ledger h`, then
  `Head`, replacing `h`: the longest typed text first; `the ledger H` answers the same two; with two spaces, `the
  Ledger  h` answers `Head` alone;
- **a prefix is offered as its stem, before the names**: `see de` answers `DEC-`, then `Delta`; `DEC-` replaces `de`
  with `DEC-`; `see DEC` answers `DEC-` alone; `see n` and `see NAME` answer no item: the Global registry's prefix is
  never offered;
- **a word start**: `xLed` answers no item; `my-de` answers `Delta` and no `DEC-`;
- **what cites nothing is not offered**: `an e` answers no item, `Engine` being retired, and `a sp` none, `Spare
  part` being bound by no Ledger row;
- **no letter, no item**: with the cursor after the space of `The `, and on an empty line, the answer holds no item;
- **the text after the cursor stays**: in the line `The l is`, with the cursor after `l`, each `textEdit` range covers
  the `l` alone;
- **the order within a typed text** is the prefix stems by their UTF-8 bytes, then the names and aliases by theirs,
  and `sortText` ascends in that order;
- **the cap**: on a fixture whose Global registry binds 250 names `Term1` to `Term250`, `a t` answers 200 items and
  `isIncomplete` true, the first three `Term1`, `Term10`, `Term100`; `a term25` then answers `Term25` and `Term250`,
  with `isIncomplete` false;
- a replayed session answers the same bytes.

## AC-442 — Every completion item shows it is Tessera's, and resolves to the hover card

Every item `textDocument/completion` answers carries the marks that tell it from an editor's own
words, and `completionItem/resolve` adds the hover card.

On AC-441's words fixture, in a scripted LSP session over stdio, with `docs/notes.md` open:

- `initialize` advertises `completionProvider.resolveProvider` true;
- **the kind**: an id, a section, a name and an alias each have `kind` 20 (EnumMember), a prefix stem `kind` 13
  (Enum); no item has `kind` 1 (Text) or 18 (Reference);
- **every item** holds `labelDetails.description` `Tessera`, and a `detail` that begins `Tessera`;
- **each kind of item**, the cursor after the text of the first column:

  | Typed | Item | `labelDetails.detail` | `detail` |
  |---|---|---|---|
  | `See DEC-` | `DEC-1` | ` Use Postgres` | `Tessera · DEC-1 · Use Postgres` |
  | `See DEC-` | `DEC-2`, tagged deprecated | ` Cache reads` | `Tessera · DEC-2 · Cache reads (retired)` |
  | `See DEC-` | `DEC-3`, tagged deprecated | none | `Tessera · DEC-3 · retired` |
  | `See DEC-1.` | `DEC-1.decision` | ` Decision` | `Tessera · DEC-1.decision · Decision` |
  | `The l` | `Ledger` | none | `Tessera name · The record of every number granted.` |
  | `a w` | `Word list` | ` alias of Lexicon` | `Tessera name · alias of Lexicon` |
  | `see de` | `DEC-` | ` Decisions` | `Tessera registry · Decisions` |

  A name's `detail` holds its meaning's first sentence: the meaning up to its first full stop followed by a space, or
  whole. No `detail` names a state twice;
- **one answer for every client**: a session whose `initialize` declares no `completionItem.labelDetailsSupport`
  and one that declares it receive the same bytes for the same request;
- **resolve adds the card**: `completionItem/resolve` of the item `DEC-1`, sent as it was answered, answers that
  item, every field as sent, with `documentation` `{"kind": "markdown", "value": <card>}`, `<card>` being the
  `contents.value` hover answers on `DEC-1` written as a Citation in the same buffer; the same holds for
  `DEC-1.decision`, for `Ledger` and for `Word list`, each against the hover on its `label` written there;
- **an item with no card resolves unchanged**: `completionItem/resolve` of `DEC-3`, on a Citation of which hover
  answers `null`, and of the stem `DEC-`, answers the item as sent, with no `documentation`; no resolve answers an
  error response;
- a replayed session answers the same bytes.

In VS Code, checked by eye at landing and not automated, in a markdown file of a Tessera clone, with the extension
installed: Ctrl+Space after `The l` lists the declared names that begin with `l`, each with `Tessera` on its row and
an icon that is no snippet's; the selected one shows its card; at the second word of a declared name of two words,
that name is listed first, and accepting it writes the name whole.

## AC-443 — Completion answers nothing where no Citation is read

`textDocument/completion` answers an item only where accepting it writes a Citation.

On AC-441's words fixture, in a scripted LSP session over stdio, a completion "answers nothing" when its `items` is
empty and `isIncomplete` false. With the buffer of `docs/notes.md` holding the text under test:

- **markdown code**: with the cursor at the end of `led`, of `DE`, of `DEC-` and of `DEC-1.`, each written inside a
  closed code span, a fenced code block, an indented code block and a raw HTML block, completion answers nothing;
- **the buffer as it stands**: after an opening backtick that no backtick closes in its paragraph, `led` answers
  `Ledger`, `Ledger head`, since the scan reads no code span there;
- **a link's destination**: with the cursor before the `)` of `[x](DEC-)` and of `[x](led)`, completion answers
  nothing; in the link's text, `[led` answers the names;
- **where names are not read**: in the file's front matter and in a block quote, `led` answers nothing, while
  `DEC-` answers the ids and `DE` the stem `DEC-`;
- **a path**: `docs/led` and `docs\led` answer nothing;
- **another repository's token**: `other::led`, `other::DE` and `other::DEC-` answer nothing;
- **a file read whole**: in the tracked `src/x.py`, `# led` answers nothing, `# DE` answers `DEC-` and `# DEC-`
  answers the ids;
- **a file outside the Citation scope**: in a tracked `docs/old/notes.md` that `citations.exclude` matches, and in
  an untracked `scratch.md` that is no Registry's candidate, `led`, `DE`, `DEC-` and `DEC-1.` each answer nothing;
- **a history file**: in a tracked `CHANGELOG.md` that `citations.history` matches, `led`, `DE`, `DEC-` and
  `DEC-1.` answer as they do in `docs/notes.md`;
- no completion above answers an error response, and a replayed session answers the same bytes.

## AC-444 — A word completion is answered from the warm graph

A word completion and a resolve read the graph the Tessera engine keeps, and add no input to it.

On AC-441's words fixture, with an engine and `docs/notes.md` open on the line `The l`:

- **one engine request each**: a `textDocument/completion` at that line's end makes one engine request, and a
  `completionItem/resolve` of one of its items makes one, the test recording the door's engine calls;
- **a hit builds nothing**: each of the two, repeated with nothing changed, builds no graph, spawns exactly the git
  processes of the graph's key, the four that start together and one `symbolic-ref` per remote the configuration
  declares, and answers the same bytes;
- **a buffer edit is read**: after a `didChange` of `DEC-1`'s file that changes its title, unsaved, the next
  completion after `See DEC-` answers `DEC-1` with the new title in its `detail`, and a resolve of that item answers
  the new card; after a `didChange` of `docs/names.md` that changes `Ledger`'s meaning, the next `The l` answers
  `Ledger` with the new meaning's first sentence;
- **the fence**: a cold build followed by a word completion and a resolve, run under AC-225's audit of reads, opens
  no file and spawns no git subcommand outside the set AC-225 declares;
- **the editor lane**: with a `tessr/terminalLinks` request held, a completion and a resolve sent after it are
  answered before it is released, each byte-identical to its answer in a session that sends one request at a time.

The budget is published, not asserted, on AC-225's reference machine and coordinate (the engine running with the
Derived index and the slot warm, the index's stat data current, `docs/acceptance-criteria.md` open and equal to the
disk, a 1-minute load average below 2 when each row starts), through `tessr system lsp`, 24 timed after 2 discarded,
from the request's write to the response's read, under 25 ms at the median and under 50 ms at the nearest-rank 95th
percentile: a completion with the cursor after the first letter of a declared name written in that file, and a
`completionItem/resolve` of the first item it answers, sent one at a time.

## AC-445 — tessr ledger restore returns a retired Entry to active, the same number on the same document, by a plan confirmed with its digest

On a repository with a remote and a directory Registry `decisions`, where `DEC-3` is retired with a successor
`DEC-5` and a reason, and its file stands at its recorded path on the Default branch:

- `tessr ledger restore DEC-3 --plan` prints the Entry, `retired -> active`, the Ledger commit it undoes, the
  successor it removes and a digest, and writes nothing: every ref and every file of the clone and of the remote is
  byte-identical before and after;
- `tessr ledger restore DEC-3 --now --confirm decisions --digest <that digest>` writes one Ledger commit, a child
  of the head, pushed without force and judged by its read-back. After it, the row of `DEC-3` is active with the number,
  locator, blob and grant day it held, the Ledger records no successor for it, the counter is unchanged, and
  `tessr resolve DEC-3` answers bound at the same file;
- an Entry that `DEC-3` was the successor of resolves through it as before, its chain ending at `DEC-3`, bound;
- the apply with `--now` and no `--confirm`, with another Registry's key, or with no `--digest` exits 1,
  `E-RESTORE-CONFIRM`;
  with the digest of a plan computed before a mint by another clone, `E-RESTORE-MOVED`; each with every ref
  unchanged. The MCP door refuses the verb, and no hook or convergence runs it;
- it refuses, exit 1 and nothing written: an active Entry, `E-RESTORE-STATE`, `nothing to restore`; a Released
  number, a removed number and a number never granted, `E-RESTORE-STATE`; a retired Entry whose file the Default
  branch's tree holds neither at its recorded path nor at a path followed from it, `E-RESTORE-UNBOUND`, whose
  `next:` names the commit that puts the file back; and, once that commit has landed, the same restore passes;
- `tessr retire DEC-3 --force` after the restore retires it again, and a second restore returns it again: the
  Ledger then holds four commits for the four acts.

A drafted restore ends with its commit. `tessr ledger restore ADR-3`, without `--now`, on the
Default branch `main` of a clone with the remote `origin`, prints after its `drafted in .tessera/moves (not committed):`
line `next: git add .tessera/moves && git commit -m "Restore ADR-3" && git push origin main`; on another branch, `next:
git add .tessera/moves && git commit -m "Restore ADR-3", then land that commit on main (merge or pull request)`. Pasted
whole on `main`, the first commits and pushes the line, and `tessr status` then prints AC-265's `notice[moves]`. A
restore of a name writes the message `Restore "<name>"`. With `--now`, no such line is printed.

## AC-446 — tessr ledger restore --name returns a retired or released name to its Entry, and its plan lists every span that cites again

On a repository whose Global registry `lexicon` binds `Ledger` with the alias `Allocation record`, `Gate`
retired with the successor `Gateway`, and `Horizon`, released, where a tracked markdown file writes each of those
names in prose:

- **a retired name whose row stands**: `tessr ledger restore --name "Allocation record" --plan` prints `retired ->
  active`, the count of the name's citations in the working tree and a digest, and writes nothing. Applied with
  `--now --confirm lexicon` and that digest, it writes one Ledger commit whose `op` is `restore-name <n> Allocation
  record`; the names record then holds the name active, bound to the same number; and `tessr check --tree
  staged` exits 0 before and after;
- **a released name**: with no declaring row in the working tree, the restore of `Horizon` is refused
  `E-RESTORE-TREE`, located at `lexicon#Horizon`, and writes nothing. With the row written back, its plan lists
  every span of the working tree that holds the word, each marked `was plain words`, and a span that a shorter
  declared name cited, with both entries; the count it prints is the count `tessr check` then holds for the name,
  and the count the Ledger commit's message records;
- **the tree it is read in**: after that restore, made with `--now`, and before the row is committed, `tessr check
  --tree default`
  gives the verdict it gave before the restore, byte for byte below its stamp; the commit that adds the row
  passes its hook; once it has landed, a branch forked before it, whose tree does not declare the name, is refused
  `E-NAME-UNBOUND` with a `next:` that names the merge of the Default branch, and passes after that merge;
- **the successor**: restoring `Gate` leaves `Gateway` active and bound to the same Entry, and rewrites no file;
- **a restore that never lands**: with `Horizon` released, its removal landed and the Default branch's prose
  still holding the word, a clone writes the row back and restores the name, and commits nothing. `tessr retire
  --name "Horizon"` then records the name released again, its `op` holding `retire-name` then `release-name`, and
  `tessr check --tree default` prints the findings it printed before the restore;
- **a name of a retired Entry**: `tessr ledger restore --name` of a name whose Entry is retired returns the Entry
  with it, in one Ledger commit; `tessr ledger restore <id>` of a retired Global entry whose retirement retired
  no name is refused `E-RESTORE-STATE`;
- **a Global entry**: `tessr ledger restore <its id>`, for an Entry retired by its Address, returns the Entry and
  each name the retirement's commit retired, in one Ledger commit, and leaves a name that an earlier act retired
  as it was;
- a name the Ledger never bound, and an active name, are refused `E-RESTORE-STATE`;
- `tessr status lexicon` prints, under its Entry, each name that is not active with its state, before and after
  each of these acts.

## AC-447 — A restore is a recorded act a later reset reads, and it never binds a number or a name to another holder

For every restore of AC-445 and AC-446, made with `--now`:

- **recorded**: the act is one Ledger commit whose `op` holds `restore <n>` for an Entry and one `restore-name
  <n> <name>` per name, whose message is `Restore <id>` or `Restore "<name>" of <id>`, and, for a name, one line
  `restore "<name>": <k> citations in <m> files at <coordinate>`; a commit that changes the names record carries
  its signer as its author;
- **no other holder**: the command line accepts no operand that names a file, a number or an Entry to bind to.
  Over a seeded sequence of 200 mints, adoptions, retirements, releases and restores by two clones, at every
  Ledger head each number has one locator across the whole chain, and each name one number;
- **read by a reset**: a reset whose parents are a head that holds the restore and an ancestor of it keeps the
  row active; a reset that joins that head with another history where the row is retired keeps it retired, and its
  plan lists it among the retired;
- **the Default branch is never red by the act alone**: for each restore, and for a retirement that follows a
  restore whose row never landed, `tessr check --tree default` prints the same findings before the act and after
  it, while the Default branch's commit is unchanged;
- **the one branch a restore reddens**: `tessr check` of a branch tip prints the same findings before the act and
  after it, save a tip whose history declared the name and that no longer declares it while the Default branch's
  tree does, which is refused `E-NAME-UNBOUND`.

## AC-448 — tessr ledger reset joins the histories of the Global registry by its names, and releases no Entry for stating no number

On a fixture whose remote holds two histories of the global ledger `lexicon` that share a head at counter 8:
history A minted `TERM-9` "Gate" and bound the alias `Gates` to it, and retired `Fence` of `TERM-4`; history B
minted `TERM-9` "Portal", bound `Gates` to `TERM-7`, and bound the alias `Wall` to `TERM-4`:

- `tessr ledger reset lexicon --plan` is accepted, lists both parents, the witnesses and the floor, and writes
  nothing; it prints `TERM-9 -> TERM-10 "Gate"` and `TERM-9 -> TERM-11 "Portal"`, `"Gates" granted twice: unbound`,
  and no Entry as released for stating no number;
- applied with `--confirm lexicon` and the plan's digest, the epoch holds: `TERM-1` to `TERM-8` with the state the
  most ended head records, `TERM-4` active; `TERM-9` released; `TERM-10` and `TERM-11` active, each with the names
  its history bound; `Fence` retired and `Wall` active, both of `TERM-4`; no binding of `Gates`, and one `op` line
  `unbind-name <n> Gates` per binding voided;
- after it, a row that declares `Gates` is `E-NAME-UNREGISTERED`, and `tessr adopt <file>#Gates` binds the name to
  the Entry of that row;
- **one name minted twice**: where history A minted "Door" as `TERM-10` and history B minted "Door" as `TERM-11`
  in the same Declaring file, the epoch holds one Entry for it, listed `merged`, at the lowest of its numbers that
  no other Entry holds, and "Door" bound to it;
- **an Entry left with no name**: where each history retired another of the two names of one Entry, the epoch
  holds both names retired and the Entry retired, listed `left with no name`;
- **a name bound to a retired Entry**: where one history retired an Entry and the other bound a new name to it,
  the epoch holds the Entry retired and the new name retired with it, and binds no active name to a retired
  Entry;
- **two successors**: a name each history retired with another successor keeps none, and the plan lists both;
- a name bound to one Entry that any head records released stays released, and one that any head records retired
  stays retired; a name bound to two entries that any head records released stays released;
- a name a branch tip declares and neither history binds is listed `declared, bound by no history`;
- **generations**: a name or an Entry on which both histories recorded the same acts, and whose state the epoch
  keeps, keeps its generation, and a line drafted against it before the reset is read as it was; one on which they
  differ takes one generation above the longer history's; a line either history recorded on it is inert in every
  tree, the Default branch's included; a line drafted before the reset and not recorded is refused
  `E-DRAFT-CONFLICT` at its line, and applies once written again;
- **no order**: the plan computed in the clone of history A, with `--include` of history B's head, and the one
  computed in the clone of history B, with `--include` of history A's head, print the same rows and the same
  numbers, and two clones that hold the same refs print the same digest;
- every later mint grants a number above the floor, and a clone whose last-seen head the reset did not join
  refuses `E-ALLOC-REGRESSION`.

## AC-449 — A Ledger commit that does not parse is refused as no Ledger commit, never an internal error, and a reset takes it as a parent it reads no row from

On a repository with a remote and a Registry `decisions` whose Ledger holds two rows, for each of these commits
pushed by hand as a child of the Ledger's head: one whose `entries` file holds the line `garbage`; one whose
`entries` line holds a state that is none of the four; one whose `names`, `superseded` or `map` file does not
parse; one with rows and no `granted` file:

- `tessr mint decisions`, `tessr sync`, `tessr sync --plan` and `tessr check` exit 1 with `E-ALLOC-REGRESSION`
  located at `refs/tessera/alloc/decisions`, in the clone that saw the Ledger and in a fresh clone; no output
  holds `E-ENGINE-INTERNAL`; the `next:` is `tessr ledger reset decisions --plan`; a command that names another
  Registry alone is not refused in a clone that never saw this Ledger;
- `tessr ledger reset decisions --plan` prints that head as a parent with `not a ledger commit` and the commit
  its rows are read from, and plans the two rows kept;
- its apply pushes the epoch as a child of that head, without force, and after it every command above passes,
  the two rows are bound, and the next mint takes the next number above the floor;
- when such a head states a `counter` that is a number above every other witness, the floor is that number.

## AC-450 — A purged or cleared Ledger that a clone still holds is put back by a push a command names

On a repository where `decisions`, holding one active row, one retired row with its successor and one reset
epoch, was withdrawn and purged by mistake, in the clone that ran the purge:

- the confirmed purge's output names, after its other lines and before its `next:`, the last line, `tessr ledger
  reset decisions --plan --include <deleted head>`, the head being the one its floor's `purged` line records;
- with `decisions` declared again and landed, `tessr setup converge` and `tessr check` name the same command
  first in the `next:` of `E-ADOPT-FLOOR` and of `E-CHECK-LEDGER`;
- that plan lists every row of the deleted head with its state, and ends on `next: git push <remote> <deleted
  head>:refs/tessera/alloc/decisions`, a push without force, which runs as printed;
- after the push, `tessr status decisions` prints the rows, states, successor and counter the Ledger held before
  the purge, `tessr check --tree default` exits 0, the floor's ref is unchanged, and the next mint takes the
  counter plus one;
- in a clone that does not hold the deleted commit, the `next:` lines do not name the command;
- **a clear**: after a confirmed `tessr setup clear` of a repository with two ledgers, one of them the Global
  registry's, its output prints, before its `next:`, one `git restore` and one `git push` without force that names
  each deleted ref with the head its witness records. Run as printed before the clearing commit, they leave
  `tessr status`, `tessr status <each registry>` and `tessr check --tree default` printing what they printed
  before the clear, below their stamps, and the next mint takes the counter plus one.

## AC-451 — A High-water file that does not read is refused by name and rebuilt from the clone's view by one command

In a clone that minted in two registries, with the engine stopped:

- with `high-water.json` replaced by bytes that are no JSON, by a JSON array, and by an object one of whose
  marks holds no `ledger`, each of `tessr mint`, `tessr adopt`, `tessr retire`, `tessr sync` and `tessr setup
  converge` exits 1 with `E-ALLOC-MARK`, located at the file, before any fetch, and no output holds
  `E-ENGINE-INTERNAL`; `tessr check` and `tessr status` answer as before;
- `tessr system fetch --rebuild-marks` writes one mark per Ledger of the clone's view, at the view's head and
  counter, prints each, prints the line that says a head seen after the last fetch is no longer protected, and
  the next mint passes;
- when the remote's Ledger was rewound below the view's head before that command runs, the command refuses
  `E-ALLOC-REGRESSION` after writing the marks, and so does the next mint;
- with a file that reads, `tessr system fetch --rebuild-marks` exits 1 with `E-CLI-USAGE` and leaves the file
  byte-identical;
- with the Derived index deleted, the next `tessr check` rebuilds it and prints the same verdict.

## AC-452 — Every situation of the user case of a mistake in the Ledger is printed by a command, and the command its answer names runs as printed

Decided, not built: a question answers with its one command the day that command is built.

The user cases hold a case titled "A mistake in the Ledger", with one question for each situation listed below,
whose answer holds one command line.

- each situation is produced by a replay, in which a command of `tessr` prints it, as a state or under a code;
- each question's command line runs as printed in that replay, the placeholders filled, and after it, and after the
  apply of the plan it prints when it prints one, the situation is gone from the output that showed it;
- the case holds a question for each of: an Entry retired by mistake; a name retired or released by mistake; a wrong
  successor; a number minted by mistake; documents adopted under wrong numbers; a file tied to the wrong id;
  `E-ALLOC-REGRESSION` with its push; `E-ALLOC-REGRESSION` with another history or a commit that is no Ledger
  commit; `E-ALLOC-PUBLISH`; the view notice; `E-ALLOC-MARK`; a purge by mistake; a clear by mistake;
  `E-SYNC-CONFLICT`; a push landed in part; a line of the Moves file refused; numbers a move of the Horizon freed;
- no command line of the case holds `--force` after `git push`, and none names a file under `.git/tessera/`;
- `tessr status <the Global registry's key>` prints each name that is not active under its Entry, with its
  state, and `tessr brief "<name>"` prints that state for a retired alias.

## AC-453 — An act that ends or rebinds what a citation means writes a line of the Moves file by default, read as made in every tree that holds it, and --now writes the Ledger at once

On a repository with a remote, a directory Registry `decisions`, a Global registry `lexicon` and no `policy.draft`:

- **a line, and no Ledger**: `tessr retire DEC-3 --force`, `tessr retire DEC-4 --by DEC-5`, `tessr retire --name
  "Gate"`, `tessr retire --name "Fence" --release` once its row is removed, `tessr relink` and `tessr ledger restore
  DEC-2` each write one line of `.tessera/moves` (`retire`, `retire-name`, `release-name`, `relink`, `restore`), print
  it as not committed, and leave every ref of the clone and of the remote byte-identical; each line but a
  `relink` holds, as its last field, the generation the Ledger records for that Entry or name, the tree's own
  lines applied: `0` for a first retirement, `1` for the restore drafted after it in the same tree;
- **read as made**: in the working tree, the staged tree and a commit that hold the line, `tessr status`, `tessr
  resolve` and `tessr check` answer as they do once the Ledger records the act: `DEC-3` retired, `DEC-4` retired
  with its successor, "Gate" a retired name, "Fence" plain words, `DEC-2` bound. In a tree that does not hold the
  line, the Default branch's included, they answer as before the act;
- **the hook**: a commit that holds such lines passes, and prints one `notice[draft]` with their count;
- **undone by its line**: with the line deleted, every answer above is the one given before the act;
- **`--now`**: each act with `--now` writes one Ledger commit and no line; `tessr ledger restore DEC-2 --now` is
  refused `E-RESTORE-CONFIRM` without the Registry's key and its plan's digest;
- **`--now` records the landed lines first**: with a `release-name` line of "Fence" landed on the Default branch
  and not recorded, whose prose still holds the word, `tessr ledger restore --name "Fence" --now` in another clone
  writes the release, then the restore, and `tessr check --tree default` prints the findings it printed before;
- **`relink --now`**: while the Default branch's tree binds `DEC-1` at its recorded file, `tessr relink DEC-1 <new
  file> --now` exits 1, `E-RELINK-BOUND`, its `next:` the command without `--now`, and writes nothing; for an
  Entry the Default branch holds pending, it records the locator at once;
- **a rename**: `tessr retire --name "Gate" --by "Gateway"`, "Gateway" bound by no Ledger row, binds "Gateway" in
  one Ledger commit at once, and writes the line that retires "Gate"; a mint of "Gateway" by another clone is then
  refused `E-NAME-TAKEN`;
- **a grant stays immediate**: `tessr mint decisions`, `tessr adopt` and `tessr mint lexicon` write the Ledger as
  they did; `tessr mint lexicon "<name>" --provisional` writes the declaring row and no Ledger.

## AC-454 — tessr sync records the drafted acts of the Default branch once, in the order of their lines, and its plan ends with a digest that --digest applies or refuses

On AC-453's repository, once a branch holding its lines has landed on the Default branch:

- `tessr sync --plan` lists each act it would record, in the order of the lines, writes nothing, and ends with a
  digest;
- `tessr sync` writes one Ledger commit per Registry, whose `op` holds the acts in the order of their lines,
  deletes the lines it recorded and no other byte of the Moves file, and prints each act; a `restore` line is
  recorded with no key typed;
- a sync that wrote the Moves file, a line deleted or a `relink` line appended, ends with `next:` the commit of
  `.tessera/moves`, and of `.tessera/.gitattributes` while git reports it untracked or changed, then its landing; that
  line runs pasted whole and leaves the working tree clean; a sync that wrote no line of it prints no `next:`, and its
  JSON's `"next"` is null;
- `tessr check --tree default` prints the same findings before that sync and after it;
- a second `tessr sync` writes nothing and exits 0; a line whose act the Ledger already holds at the line's
  generation, recorded by another clone's sync, is deleted from the working tree's Moves file with no Ledger
  commit, and read as inert in every tree that still holds it;
- **a retirement and its restore**: with a `retire-name` line and a `restore-name` line of one name landed
  together, `tessr sync` records the retirement, then the restore, each once; a second and a third sync record
  nothing, in a clone whose Moves file still holds both lines; and `tessr check --tree default` prints the same
  findings before the first sync and after each;
- on a branch that is not the Default branch, `tessr sync` grants the drafts as before and records no `retire`,
  `retire-name`, `release-name` or `restore` line;
- `tessr sync --digest <the plan's digest>` applies that plan; after a mint by another clone between the plan and
  the apply, it exits 1, `E-SYNC-MOVED`, with every ref and file unchanged; without `--digest`, sync applies the
  plan as it then is;
- two clones that hold the same tree and the same Ledger heads print the same plan and the same digest.

## AC-455 — policy.draft set to all, or the line drafting in a branch's Moves file, drafts every act: no number is spent, no name bound and no Ledger written until sync

On AC-453's repository, in a branch whose Moves file holds the line `drafting`, written by `tessr draft start`, and
again with `policy.draft = "all"` landed on the Default branch and no such line:

- `tessr mint decisions "<title>"` writes a draft file under a Provisional id; `tessr adopt <path>` writes the
  line `draft<TAB><Provisional id><TAB><path>`; `tessr mint lexicon "<name>"` writes the declaring row and its
  `draft` line; each act of AC-453 writes its line. Over a seeded sequence of 50 such acts, every ref of the remote
  is byte-identical before and after;
- `tessr check --tree staged` reads each as made, reports one `notice[draft]`, and exits 0; with
  `policy.adopt_on_commit` on, the commit hook adopts nothing, passes a file that a `draft` line names as a drafted
  adoption, and refuses an Unregistered file that no line names, its `next:` `tessr adopt <path>`;
- after another clone adopted its own file at the path a `draft` line names, that line's file is refused
  `E-DRAFT-CONFLICT` at the file, and never read as the other Entry's; once a validation granted the line's
  Provisional id, the file is that Entry's, with no finding;
- in both, an act with `--now`, `tessr ledger reset`, `tessr ledger purge` and `tessr setup clear` are refused, or
  print their plan alone, `tessr sync` prints the validation's plan, and `tessr draft stop` grants each drafted number,
  binds each drafted name and rewrites the ids, as AC-469 and AC-479 state; `tessr mint` and `tessr adopt` take no
  `--now`, in any tree. The Default branch refuses a tree that holds a drafted number or name;
- the branch deleted before any sync leaves every ref of the remote as it was: no number spent, no name bound,
  nothing retired;
- `policy.draft` with another value than `"endings"` or `"all"` is refused `E-CONFIG-SCHEMA`, and absent it is
  `"endings"`.

## AC-456 — A drafted act the shared Ledger contradicts is a finding at its line in the drafter's tree

On AC-453's repository, in a branch that drafts, after another clone wrote the shared Ledger and this clone
fetched it:

- a drafted name, its row named by a `draft` line whose Provisional id the Ledger's `map` does not grant, that the
  other clone bound to another Entry is refused `E-DRAFT-CONFLICT` at its declaring row, its `next:` to declare
  another name, even where the two rows share a locator; once a sync granted the line's id, the row is that
  Entry's, with no finding, in every tree that holds the line;
- a `retire` line for an Entry that the other clone retired with another successor is refused `E-DRAFT-CONFLICT`
  at the line; the same line for an Entry retired the same way is no finding, and sync deletes it;
- a line whose generation is below the Ledger's, and whose act is not the one the Ledger recorded at that
  generation, is refused `E-DRAFT-CONFLICT` at the line; a `retire` line kept on a branch while the Entry was
  retired by it, then restored, is inert there and retires nothing when the branch lands;
- a line whose successor the other clone retired is refused `E-DRAFT-CONFLICT` at the line;
- two merged branches whose lines retire one Entry with two successors are each refused `E-MOVES-CONFLICT`, and
  neither line is read;
- while one of these findings stands, `tessr sync --plan` lists it and `tessr sync` writes nothing in that
  Registry, and names each finding the plan names, `recorded nothing in its registry: <code> at <location>:
  <message>` where the plan prints `would record nothing in its registry: …`, its JSON `"refused"` the plan's, never
  `nothing to sync`;
- a tree that does not hold the line gives the findings it gave before, and two clones that hold the same tree
  and the same Ledger heads give the same findings;
- in a repository of its own, a `retire` line for an Entry of a Temporary registry whose row the same commit
  deletes is refused `E-DRAFT-CONFLICT` at the line in the staged tree, and gives the same finding once the commit
  lands, its `next:` to delete the line, since the removal ends the Entry; `tessr sync` records nothing of it; and
  `tessr retire`, drafted or with `--now`, refuses `E-RETIRE-STATE` an Entry of a Temporary registry the working
  tree removes.

## AC-457 — Every Entry of the cases Registry has the shape tessr explain reads: numbered questions, each an answer of at most 80 words that ends with one to four links that resolve

Every file of `src/tessr/manual/cases/` is an Entry of the cases Registry, and holds:

- a title line, at most one paragraph below it, then sections headed `## <k>. ` and a question, numbered from 1
  with no gap; no other heading, no table and no image;
- a question of at most 100 characters;
- in each section, in this order: an answer of at most 80 words, in one paragraph, or in one paragraph and one
  list; at most one `sh` block, of one line; and a last paragraph made of `See: `, one to four relative markdown
  links separated by `, `, and a full stop;
- no other fenced block, and no link outside that last paragraph;
- links that each lead to a file of the package's manual or to a chapter of the User guide, and that `tessr check`
  judges, target and anchor: a link to a heading its chapter does not hold is refused `E-LINK-ANCHOR`;
- no declared name but a name or an alias of the shipped words file.

The judge is proved on planted entries: for each clause above, an Entry that breaks it alone is refused, and the
refusal names the question and the clause.

## AC-458 — Every command a case writes is a command of the build, with only options that command takes

Each code span of a case, and the line of each of its `sh` blocks, is read clause by clause across ` && `, and each
clause that starts with `tessr ` is read against the parser of the build under test:

- its leading words name a command of `tessr help --all`, or are `tessr help`, `tessr --version` or `tessr -h`;
- a word that follows a group of commands and is no command of that group is refused: `tessr ledger frob`;
- each word that starts with `--` is an option that command takes;
- a word written in angle brackets, or in quotes, stands for a value of the reader's, and is not judged.

A planted command the build does not hold, and a planted option its command does not take, are each reported with
the Address of the question that writes it.

## AC-459 — tessr explain cases lists every question, tessr explain of a case's address prints that Entry or that question with its links as see: lines, and the short help names it

- `tessr explain cases` prints, for each Entry of the cases Registry in id order, its id and its title, then each
  of its questions on a line indented two spaces, its Address and its title, and exits 0;
- `tessr explain UC-<n>.<k>` prints that question: its Address and its title on the first line; its answer, each
  link written as its text, wrapped at 79 characters; its command line, indented two spaces, when it has one;
  then one `see:` line for each link of its `See:` paragraph, in order;
- a link to an examples entry prints `see: tessr <command> -h`, the command that entry is titled with; a link to
  another case prints `see: tessr explain UC-<n>.<k>`, or `UC-<n>` when its anchor names no question; any other
  link prints its page, as the `see:` line of a word does; a line two links name alike is printed once;
- `tessr explain UC-<n>` prints the Entry: its id and its title, its opening paragraph when it has one, then each
  question as above, a blank line between two;
- the prefix is compared without case, and an Address that names no Entry or no question of the cases Registry is
  refused `E-EXPLAIN-UNKNOWN`, exit 1, with `did you mean: tessr explain UC-<n>` when the Entry exists and
  `did you mean: tessr explain cases` otherwise;
- `tessr explain` alone ends with each case Entry's id and its title, in id order;
- each of these reads the package alone, with no repository, no engine and no connection, and prints the same
  bytes for one build: in a repository that declares a prefix `UC` of its own, the answer does not change;
- no name or alias of the shipped words file has the slug `cases`;
- the short help ends with the lines `tessr explain cases lists the questions users ask, by situation;` and `tessr
  explain UC-3.3 prints one answer.`, and `tessr explain`
  completes the word `cases` and each case Entry's id.

## AC-460 — A clone that finds no Ledger for a Registry whose history shows it granted numbers refuses before it grants, and names the draft

On a fixture with an upstream remote declaring `adr` (prefix `ADR`, directory `docs/adr`, `counter_start = 1`), its
configuration and `ADR-1` committed together at D, `ADR-2` minted and landed after D, `ADR-3` minted in a clone A
and never committed, and a fork made by `git clone --bare` of the upstream, which holds no ref under `refs/tessera/`;
in a clone F of the fork:

- `tessr mint adr "Three"` prints exactly the two lines of `E-ALLOC-ABSENT`, naming `ADR-2`, the commit that added it
  and D, each as 12 hexadecimal digits, with `next: git remote rename origin fork && git remote add origin <the URL
  of the repository you forked> && git fetch origin && git remote set-head origin --auto && tessr system fetch`, and
  exits 1; no ref of either remote moves, and F's working
  tree, index and refs are byte-unchanged;
- `tessr setup converge`, `tessr sync`, `tessr adopt` of a new file and `tessr init` each refuse with the same lines,
  and write nothing;
- `tessr check` refuses `E-CHECK-LEDGER`, exit 2, with that `next:`;
- that `next:`, its placeholder replaced by the upstream's path, runs as printed: `tessr status` then prints `adr` at
  counter 3, `tessr check` passes, and the branches of F track `fork`;
- with a remote `upstream` added to F that holds the Ledger, and a remote `zzz` that does not answer, the `next:` is
  `git remote rename origin fork && git remote rename upstream origin && tessr system fetch`, which runs as printed;
- `tessr explain E-ALLOC-ABSENT` names `git push fork <branch>`, `tessr draft start`, `tessr system fetch` in a clone
  that holds the Ledger, and `tessr setup converge --new-ledger <key>`;
- `tessr mint adr --provisional "Three"` and `tessr draft start` exit 0 in F, before and after the rename, and write no
  ref of either remote;
- `tessr setup converge --new-ledger adr` creates the fork's Ledger, prints `created ledger` then `tessr:
  notice[ledger]: adr: a new ledger, though ADR-2 was granted elsewhere: a number granted there and never landed may
  be granted again`, and the next mint grants `ADR-3`;
- after `refs/tessera/alloc/adr` is deleted by hand on the upstream, with `ADR-4` landed since D, a fresh clone of the
  upstream refuses `E-ALLOC-ABSENT` naming `ADR-4`, and A, whose high-water mark names the deleted head, refuses
  `E-ALLOC-REGRESSION`, its `next:` the plain push that puts the head back, as before;
- in Local mode, a second clone of the repository refuses `E-ALLOC-ABSENT` with `this clone holds no ledger of
  registry adr` and `next: work in the clone that holds this repository's ledgers`.

No refusal where no Ledger granted a number since the declaration: a first install whose configuration lands before
any document, a first install whose documents were committed before the configuration, a configuration that lands
with its documents in one commit, the reinstall of the criterion on a clear's counter with a colleague's landed
`ADR-3` at or below the recorded counter, and a fork taken before any number landed after D each create the Ledger
with no refusal and no notice, as before.

## AC-461 — A clear records each prefix's counter in its witness, and a reinstall grants above it

On a fixture with a remote, `adr` (prefix `ADR`, directory `docs/adr`) holding `ADR-1` and `ADR-2` landed, and a
clone B that minted `ADR-3` and never committed it; a clone A clears Tessera in its two runs (the criterion on the
clear's order) and installs it again:

- the plan of the run that deletes the ledgers ends its witness line with `recording no horizon and the counter ADR
  3`, and lists `ADR-3 pending, its file never on main: the number stays taken; once its file lands after a reinstall:
  tessr adopt docs/adr/ADR-3.md --plan` among the rows a reinstall cannot rebuild;
- the witness commit holds a file `counters` of exactly one line, `ADR`, a tab, `3`, a tab, and the 40 hexadecimal
  digits of the default-branch commit that run read; it is byte-deterministic;
- after the reinstall, the convergence prints `created ledger adr refs/tessera/alloc/adr, counter 3 from
  refs/tessera/cleared`, `ADR-1` and `ADR-2` are bound under their numbers with no `E-ADOPT-FLOOR`, and `tessr mint
  adr "Four"` grants `ADR-4`, never `ADR-3`;
- B's `ADR-3` landed after the reinstall is unregistered, and `tessr adopt docs/adr/ADR-3.md` binds it as `ADR-3`;
- with a second Registry of prefix `PLN` whose Ledger granted `PLN-12`, the line reads `recording no horizon and the
  counters ADR 3, PLN 12`, in that order; a Ledger that granted no number adds no line;
- a second clear, after the reinstall granted `ADR-4`, rewrites the `ADR` line at 4 with its own commit and carries
  the `PLN` line it does not record again unchanged;
- with the reinstall's horizon moved, before its first convergence, to the commit the clear's line names, by the
  `tessr setup horizon` command the clear printed, run as printed, the counter is not read: the first mint grants
  the next number the history alone gives;
- a witness whose `counters` line has two fields is read as no witness, as one whose `cleared` line is malformed;
- in Local mode the clone's own `refs/tessera/cleared` holds the same file.

## AC-462 — A clear deletes the ledgers only once the Default branch declares no Registry

On the fixture of AC-354, with a clone B that minted `ADR-6` and never committed it and a fresh clone N:

- in the clearing clone A, the first `tessr setup clear --plan` lists the tree part as AC-354 does, then one line per
  ref of the remote, `after main declares no registry: delete <ref> at <head> on origin`, outside its digest, and no
  `to also free the numbers behind this commit` line;
- confirmed, it stages every removal and removes both hooks; `git ls-remote origin 'refs/tessera/*'`, A's refs under
  `refs/tessera/` and A's `$GIT_DIR/tessera/` are byte-unchanged; its first line is `clear: staged`, since nothing has
  landed, and its last lines are `if this clear was a mistake: git
  restore --staged --worktree . && tessr setup hooks` and `next: git commit -m "Clear Tessera" && git push origin main
  && tessr setup clear --plan`;
- before that commit lands, N's `tessr mint adr "Seven"` grants `ADR-7` on the Ledger that still stands, never
  `ADR-6`, and a second `tessr setup clear --plan` in A prints `nothing to clear until main declares no registry: the
  commit that removes .tessera/ has not landed`, exits 0 and writes nothing;
- the undo line, run as printed before the landing, puts back the tree and the hooks: `git status` is clean and
  `tessr check` passes;
- the `next:` line, run as printed, lands the commit and prints the second plan: every ref of the remote with its
  head, the witness with its counters, A's refs and `$GIT_DIR/tessera/`; confirmed with the folder's name and its
  digest, it makes one atomic push, each deletion leased to the head the plan read, and ends with `if this clear was a
  mistake: git push origin <head>:<ref> … && git revert --no-edit <K> && git push origin main`, K the landed clear
  commit, then `to free these numbers when Tessera is installed again, once tessr init has drafted its configuration:
  tessr setup horizon <P>`, P the commit it read, each in full;
- a mint landed on the remote between the second plan's read and its push makes the push delete nothing and refuse,
  each Ledger at the head that mint left;
- that undo line, run as printed after the second run, puts every Ledger back at its head and the configuration on
  the default branch, and B's next mint grants a number above `ADR-7` with no `E-ALLOC-REGRESSION`;
- in Local mode, the first run's last line is `next: git commit -m "Clear Tessera" && tessr setup clear --plan`, and
  the second deletes the clone's ledgers in one `git update-ref --stdin` transaction, keeping `refs/tessera/cleared`
  with its counters;
- every clause of AC-354 this criterion does not rewrite holds; its clauses on the remote push at the first
  confirmation, on the clone's refs and on the plan's last line are replaced by these.

## AC-463 — A commit hook that finds no tessr on PATH refuses the commit with a next: that installs it, and every form a build wrote is still recognised

- In a clone holding neither hook, `tessr setup hooks` writes each hook as exactly four lines: `#!/bin/sh`, its
  marker line with the version `tessr --version` prints, the guard line written for that hook's name, and `exec tessr
  system pre-commit`;
- with a PATH that holds `git` and `sh` and no `tessr`, `git commit` of a staged change exits 1, makes no commit, and
  prints on standard error exactly `tessr: error[E-HOOK-TESSR]: pre-commit: this hook runs tessr, which is not on the
  PATH git gave it, so the commit is not checked and is refused; expected tessr on PATH, or no Tessera hook in this
  clone, found the hook and no tessr.` then `  next: uv tool install git+https://github.com/CodeRoasted/tessera`;
- under that PATH, a `git merge` that completes with no conflict stops with the same two lines for `pre-merge-commit`,
  `the merge` in place of `the commit`, then git's `Not committing merge` line, `MERGE_HEAD` kept;
- the command of that `next:` is byte for byte the install line of the first hour's chapter of the guide;
- with `tessr` on the PATH, every commit and merge the hooks judge prints and exits byte for byte as through the
  three-line hook;
- in a clone holding the three-line hook of an earlier version, `tessr setup hooks` prints `wrote` for it; `tessr
  setup clear --plan` lists for deletion a three-line hook and a four-line hook, each of any version, and keeps a
  four-line hook with one byte changed;
- a hook Tessera did not write, `#!/bin/sh`, a comment line, the guard line for its own hook name and then `exec tessr
  system pre-commit`, is reported `unchanged` with no notice; with the guard line written for the other hook's name
  in its place, the notice names the gate line as one whose verdict may not reach the hook's exit.

## AC-464 — The first grant of a prefix whose tree shows another numbering of it is refused, its next: the move into the Registry, and classifying the evidence lifts it

On a clone of a remote whose `main` declares `dec` (prefix `DEC`, `cite_policy = "strict"`) at `docs/dec`, converged,
its Ledger holding no row, and holds `dec-001-use-git.md` and `dec-002-use-markdown.md` (citing `DEC-001`, listed in `citations.debt`) at the
repository root, and `notes/dec-003-cache.md` and `notes/dec-004-queue.md`, records spread over two folders:
- `tessr mint dec "Use Postgres"`, with and without `--plan`, exits 1 with `tessr: error[E-MINT-NUMBERING]: dec: DEC
  has no grant yet, and the working tree holds another numbering of it: a first grant would start a second numbering
  beside it, for good; expected no other numbering of DEC before its first grant, found 4 numbered files
  (dec-001-use-git.md …); 1 padded id in 1 file (DEC-001 in dec-002-use-markdown.md).` and `  next: number those
  records in dec, each under the number its name states: mkdir -p docs/dec && git mv dec-001-use-git.md
  dec-002-use-markdown.md notes/dec-003-cache.md notes/dec-004-queue.md docs/dec/ && tessr setup detect dec && git add
  .tessera/registries.toml docs/dec && git commit -m "Number the DEC records in dec" && git push origin main && tessr
  setup converge`, and no ref of the remote moves; records all in one folder, the root included, are routed to the
  move of the Registry there (AC-465);
- that command, run as printed, exits 0: the move lands with `file_name = "dec-{n:03}-{title}.md"` and
  `citations.debt` naming `docs/dec/dec-002-use-markdown.md`, the convergence prints `adopted 4 in dec`, the existing
  records resolve as `DEC-1` to `DEC-4` at their new paths, and the next `tessr mint dec "Use Postgres"` grants `DEC-5`
  at `docs/dec/dec-005-use-postgres.md`;
- with `citations.history = ["dec-*.md"]` in the working tree's configuration the first mint grants `DEC-1`; with only
  a `README.md` citing `DEC-005` and listed in `citations.debt`, the refusal names `found 1 padded id in 1 file (DEC-005
  in README.md).` and `next: if they cite another numbering kept elsewhere, add the files that cite them to
  citations.history in .tessera/registries.toml (README.md), then mint again: tessr mint dec "Use Postgres"`, and once
  `README.md` moves from `debt` to `history` the mint grants `DEC-1`;
- a Registry whose Ledger holds a row is never refused;
- `tessr init --plan` and `tessr init --defaults`, on a repository holding a `README.md` citing `ADR-005`,
  `docs/adr/notes.md`, and `docs/history/adr-v1/0001-a.md` and `0002-b.md` titled `# ADR 1: A` and `# ADR 2: B`, a
  second numbering for which the draft makes `adr` strict, print `another numbering of ADR: 1 padded id in 1 file
  (ADR-005 in README.md); tessr mint adr refuses its first grant until they are numbered in it, or listed in
  citations.history or citations.exclude`, and the draft's `next:` ends `; then, before its first mint, number the other ADR records in adr as its refusal names: tessr mint adr
  "<title>" --plan`.

## AC-465 — A Registry shares its folder, the root included: its candidates are exactly the files its file-name template names, and init adopts the records at the root where they stand

On a clone of a remote whose `main` holds no `.tessera/`, and at the repository root `adr-001-use-adrs.md` to
`adr-017-use-events.md`, a `README.md` and a `CONTRIBUTING.md` each citing `ADR-005` in prose, and `docs/guide.md`:
- `tessr init --defaults` drafts one Registry, `[registries.adr]` with `path = "."`, `candidates = "named"`,
  `file_name = "adr-{n:03}-{title}.md"` and `check_links = false`, drafts none at `docs/adr`, prints `drafted: adr at
  the repository root: 17 numbered documents named by adr-{n:03}-{title}.md; the root's other markdown files are not
  candidates`, and prints no `not declared:` line, no `mkdir` and no `git mv`;
- once its `next:` has run, the convergence prints `adopted 17 in adr`, `ADR-1` to `ADR-17` resolve at their paths at
  the root, and `git status --porcelain` lists no document moved or modified;
- `tessr check` exits 0: `README.md`, `CONTRIBUTING.md` and `docs/guide.md` are no candidates and raise no
  `E-ENTRY-UNREGISTERED`, and the `ADR-005` of `README.md` resolves to `ADR-5`;
- `tessr mint adr "Use Postgres"` grants `ADR-18` at `adr-018-use-postgres.md`, at the root;
- `tessr adopt README.md` exits 1 with `E-ADOPT-OUTSIDE`, its message naming `adr-{n:03}-{title}.md`; a file
  `adr-19-cache.md` written at the root is a candidate refused `E-FORM-NAME`; a file `notes-1.md` there is no
  candidate, and `tessr check --tree staged` with it staged exits 0;
- a file `ADR-019-cache.md` written at the root is no candidate, and `tessr check --tree staged` with it staged exits 1
  with `E-FORM-NAME`, its `next:` `to adopt it as ADR-19, the number its name states: git mv ADR-019-cache.md
  adr-019-cache.md && tessr adopt adr-019-cache.md --plan; or exclude it (registries.adr.storage.exclude)`, whose
  command line, run as printed and followed by the apply its plan names, adopts `ADR-19`; `adr_020.md` gives
  `E-FORM-NAME` with `next: rename it to a name adr-{n:03}-{title}.md names, or to one that states no ADR; or exclude it
  (registries.adr.storage.exclude)`; under `policy.adopt_on_commit = true` the commit hook adopts neither;
  `adr-template.md` raises nothing; `tessr init --plan` over a root holding `ADR-019-cache.md` and `adr_020.md` beside
  the 17 records prints `off the template: 2 files state ADR and adr-{n:03}-{title}.md does not name them
  (ADR-019-cache.md …)`;
- a file `0018-use-redis.md` staged at the root raises no finding: `tessr check --tree staged` exits 0 and prints
  `tessr: notice[name]: 0018-use-redis.md starts with a number but adr-{n:03}-{title}.md does not name it; if it is a
  record` and `  next: git mv 0018-use-redis.md adr-018-use-redis.md && tessr adopt adr-018-use-redis.md --plan`, as
  the commit hook does on its pass and `tessr status` once it lands; that line, run as printed, plans `ADR-18`;
  `tessr adopt 0018-use-redis.md` is refused `E-ADOPT-OUTSIDE` with the same literal path; `2024-notes.md` and
  `0019.md` get no notice (amended on 2026-11-30);
- a file `01-intro.md` staged at the root, `ADR-1` being `adr-001-use-adrs.md`, raises no finding: `tessr check --tree staged` exits 0 and prints `tessr: notice[name]:
  01-intro.md starts with a number but adr-{n:03}-{title}.md does not name it, and ADR-1 is adr-001-use-adrs.md, so
  adopting it takes another number; if it is a record` and `  next: rename it as adr-{n:03}-{title}.md names a
  record, then adopt it: git mv 01-intro.md <new path> && tessr adopt <new path> --plan`, a line the `next:` grammar's
  test passes, as the commit hook does on its pass and `tessr status` once it lands; `--json`'s item holds `"holder":
  {"id": "ADR-1", "path": "adr-001-use-adrs.md"}` and `"target": null`, and the item of `0018-use-redis.md` above
  `"holder": null`; with `01-intro.md` in `registries.adr.storage.exclude` it gets no notice; a file
  `03-implementation.md` staged once `adr-003-config-implementation.md` is deleted reads `and ADR-3 is unbound`, its
  item's holder `{"id": "ADR-3", "path": null, "state": "unbound"}` (amended on 2026-12-01);
- in a clone of the same root with no configuration, `tessr setup declare .` writes the same Registry table and exits
  0; with `--prefix ADR` over a root holding no numbered file, it writes `file_name = "{PREFIX}-{n}.md"`;
- `storage.path = "."` with `candidates = "all"`, or with no `candidates`, is refused `E-CONFIG-SEMANTIC`, and an
  unknown value of `candidates` `E-CONFIG-SCHEMA`;
- beside a second Registry `rulings` at `docs/rulings`, the configuration validates; a template
  `{title}/{PREFIX}-{n}.md` at `.` beside it is refused `E-CONFIG-SEMANTIC`, and so is a second Registry at `.`;
- with a root holding `adr-001-a.md`, `adr-002-b.md`, `rfc-001-c.md` and `rfc-002-d.md`, `init` drafts nothing at the
  root and prints for each prefix the move into `docs/<key>`;
- `tessr setup detect` over a folder `notes`, which `init` does not recognise by name, holding `dec-001-a.md`,
  `dec-002-b.md`, `guide.md` and `howto.md`, prints `hint: 2 files of notes are not numbered; if they are not records,
  declare candidates = "named"` and proposes no `candidates`, and once `notes` declares `candidates = "named"` it
  prints `not candidates: 2 files the template does not name (guide.md …)` and no hint; over `docs/adr` holding `0001-a.md`, `0002-b.md` and `notes.md` it proposes no `candidates`, and `notes.md` is
  adopted under the counter's next number;
- a first `tessr mint dec` of a Registry `dec` declared at `docs/dec` with no grant, the three `dec-00N-*.md` files at
  the root, is refused `E-MINT-NUMBERING`, its `next:` `tessr registry move dec --path .` then `tessr setup detect dec`,
  the landing and `tessr setup converge`, with no `git mv`, and that command, run as printed, adopts `DEC-1` to
  `DEC-3` at the root.

## AC-466 — Under the relaxed cite policy, the default, a Citation reads an id whatever the leading zeros of its number, in every reader; strict keeps E-CITE-PADDED and E-CITE-WIDTH

In a repository whose Registry `adr`, with no `cite_policy` and the template `ADR-{n:03}-{title}.md`, holds `ADR-5`,
with a section `2` and a label `decision`, and `ADR-12`, and whose `docs/notes.md` writes in prose `ADR-5`, `ADR-05`,
`ADR-005`, `ADR-0005`, `ADR-005.2` and `ADR-005.decision`:
- `tessr check` exits 0 and reports no `E-CITE-PADDED` and no `E-CITE-WIDTH`; `tessr brief ADR-5 --json` lists
  `docs/notes.md` as a Citer of `ADR-5`, `ADR-5.2` and `ADR-5.decision`, the six tokens read as those Addresses;
- `tessr brief ADR-5` lists `docs/notes.md` as its Citer; `tessr brief ADR-005`, `tessr resolve ADR-005.2` and the MCP
  door's `brief` and `resolve` given `ADR-005` answer for `ADR-5` and `ADR-5.2`, naming the Address unpadded;
- the language server's definition of `ADR-05` in `docs/notes.md` is `ADR-5`'s file, its references of `ADR-5` list
  the padded tokens, and it publishes no diagnostic for them;
- `ADR-007` is `E-CITE-UNKNOWN`, its message naming `ADR-007` as written and `ADR-7`; `ADR-000` cites nothing;
  `ADR-5.02` is `E-CITE-SECTION`; `ADR-012.md` in prose is `E-CITE-SECTION`, as `ADR-12.md` is; `ADR-012-use-x.md` in
  prose cites `ADR-12`;
- `tessr fix --plan` plans no rewrite; after the prefix changes from `ADR` to `DR`, `ADR-005` is `E-CITE-STALE` and
  `tessr fix` rewrites it to `DR-005`; `tessr fix renumber` of section `2` to `3` rewrites `ADR-005.2` to `ADR-005.3`;
- with `cite_policy = "strict"` on `adr`, every verdict above is today's: `ADR-005` is `E-CITE-PADDED` with `next:
  tessr fix`, `ADR-05` and `ADR-0005` are `E-CITE-WIDTH`, and `tessr brief ADR-005` exits 1 with `E-RESOLVE-ADDRESS`;
- `cite_policy = "loose"` is refused `E-CONFIG-SCHEMA` at its key; `global.cite_policy = "strict"` is accepted, and
  under the default `TERM-005` cites `TERM-5`, the names of the Global registry being read as before;
- a first `tessr mint adr` of a Registry with no grant whose only markdown file is a `README.md` citing `ADR-005`
  grants `ADR-1` under the default, and is refused `E-MINT-NUMBERING` with `cite_policy = "strict"` and the template
  `{PREFIX}-{n}.md`;
- `tessr init --defaults`, on a repository holding `docs/adr/ADR-001-a.md` and `docs/adr/ADR-002-b.md`, and
  `docs/history/adr-v1/0001-a.md` and `0002-b.md` titled `# ADR 1: A` and `# ADR 2: B`, drafts `adr` with
  `cite_policy = "strict"` and prints `drafted cite_policy = "strict" for adr: the tree holds another numbering of ADR
  (docs/history/adr-v1 …)`; `--plan` prints the same line with `would draft`; with `docs/history/adr-v1` absent and
  a `README.md` citing `ADR-05`, `adr` is drafted with no `cite_policy`.

## AC-467 — Every next: line of the guide and the manual follows the grammar

The grammar applied to every printed `next:` line. Over the User guide's chapters and the manual's
examples and cases, as committed, every line of a fenced block that starts, after its indentation, with `next: ` is
judged by the grammar of a `next:` line, the text after `next: ` read as the line a reader runs:

- the line is split into clauses at every `; ` outside double quotes; a clause that starts with a command word,
  `tessr`, `git`, `mv`, `mkdir`, `pip`, `lsof` or `uv` followed by a space, is a command line whole; else, when the
  text after its last `: ` outside double quotes starts with a command word, that text is its command line and ends
  the clause; else the clause is words;
- a command line is commands joined by ` && `, each starting with a command word, with nothing after the last;
- the words of a clause name no command: no command word, outside double quotes, is followed by a word its program
  takes as a command (`git show` names one, `git cannot prove` none);
- a clause that opens with `then` ends on a command line;
- a command line that names `tessr adopt` names it with `--plan`, save one line: the last `next:` of the output of
  `tessr adopt <operands> --plan`, which reads `tessr adopt <operands>`, its operands as that command typed them;
- a clause whose words offer an alternative, holding `, or ` outside double quotes or opening with `or `, carries no
  command line; a line that offers routes, one of them ending on a command, gives each route its clause, which opens
  with its condition, `if ` or `to `, before its `: `.

The test finds no line outside this grammar, and names each one it finds by file, line and the rule it breaks. Its
judge is proven first on planted lines: one per rule broken, and three that pass, a quoted title holding `: ` and `; `,
a clause of words after a command line, and a plan's own last line.

## AC-468 — The line drafting never lands: tessr draft stop ends a branch's mode, a tree that lands refuses the line, and the Default branch never drafts every act by it

On AC-455's repository, in Remote mode with a bare remote, a branch `cache` forked from `main`, the
Default branch:

- on `cache`, with no draft and nothing for `tessr sync` to write, `tessr draft stop` deletes the line `drafting`
  from `.tessera/moves` and nothing else: every other line stays, byte for byte and in its order, and a start then a
  stop with no act between leave the file as it was before the start, or absent if the start created it; `tessr
  draft stop` prints sync's lines, its `next:` aside, then `drafting: stopped; this tree drafts its endings alone from
  now on`, then `wrote .tessera/moves (not committed)`, or `deleted .tessera/moves (not committed)` when no other line
  is left, then the `next:` that commits `.tessera/moves` with `-m "Validate the draft"`, then says `until this commit,
  the branch still drafts and cannot land`, followed, where the tree
  holds a drafted ending, by the `tessr sync` after the landing that records it (AC-482), and exits 0; run again, it
  prints `drafting: .tessera/moves holds no line "drafting"`, writes nothing and exits 0. With drafts, it grants them
  before it deletes the line, as AC-469 states. Where `HEAD`'s tree holds the line, it prints `drafting: validated;
  this branch drafts every act until the commit below` in place of the `stopped` line, and the tree drafts until the
  commit its `next:` names, the line read from `HEAD`'s tree too (AC-478);
- on `main`, `tessr draft start` is refused `E-MOVES-DRAFTING`, exit 1, located at `tessr draft start`, writes
  nothing, and its `next:` is `to draft on a branch of your own: git switch -c <branch> && tessr draft start`;
- the line `drafting` in the working tree on `cache` is no finding; in the staged tree on `cache` it passes the
  commit hook, and the hook's `notice[draft]` reads `branch cache drafts every act and holds <n> drafts`, or
  `branch cache drafts every act` while it holds none; in the
  staged tree on `main`, with `HEAD` detached, in every commit tree `tessr check --tree <rev>` judges, the merge
  commit a pull request's check judges included, and in the Default branch's tree, it is refused `E-MOVES-DRAFTING`
  at `.tessera/moves:<its line>`, its `next:` `stop here, and tell the human the draft is ready for review`, which
  names no validation (AC-481); in the working tree on `main` it is an unfinished notice of that code;
- `main` merged with `cache` while `cache` holds the line, by a fast-forward that runs no hook: `tessr check --tree
  default` exits 1 with `E-MOVES-DRAFTING`; on `main` every act is drafted and no command writes a Ledger or a ref of
  the remote, as on `cache` (AC-469); `tessr draft stop` on `main` records the lines `main` holds, deletes the line,
  and once its commit lands, `tessr check --tree default` exits 0;
- over a seeded sequence of 50 acts on `cache` with the line, then `tessr draft stop`, a commit, the merge into
  `main` and `tessr sync` on `main`: the Default branch's tree never holds the line, every check of it exits 0, and
  a branch forked from `main` afterwards drafts no act until its own `tessr draft start`.

## AC-469 — Nothing a drafting tree runs writes a Ledger or a ref of the remote: each command that would is refused E-DRAFT-SHARED, tessr sync prints the validation's plan, and tessr draft stop is the validation

On AC-468's repository, `cache` holding the line `drafting`, committed, with a drafted mint, a
drafted adoption, a drafted name of the Global registry, a drafted retirement, and a drafted rename `tessr retire
--name "<old>" --by "<new>"` whose successor no Ledger row binds; `main` holding a drafted retirement not yet recorded:

- each of these, run in the working tree on `cache`, is refused `E-DRAFT-SHARED`, exit 1, and leaves every ref of the
  remote, every ref of the clone under `refs/tessera/`, the working tree and the index byte-identical; its message
  reads `this tree drafts, and this command writes what others share, which nothing does before the draft is
  validated; expected a tree that does not draft, found the line "drafting" at .tessera/moves:1`, and its `next:` is
  AC-481's, which names no validation:
  - at `--now`: `tessr retire <id> --now`, `tessr retire --name "<name>" --now`, `tessr relink <id> <path> --now`,
    and `tessr ledger restore <id> --now --confirm <key> --digest <its plan's digest>`; `tessr mint` and `tessr adopt`
    take no `--now` (AC-479);
  - at the command: `tessr ledger reset`, `tessr ledger purge` and `tessr setup clear`, each with its typed key and
    its plan's digest, and `tessr setup converge` while a declared Registry has no Ledger;
  - at `--digest`: `tessr sync --digest <digest>`;
- in Local mode, the same commands are refused alike and leave every ref of the clone byte-identical;
- the plan of each refused command prints as in a tree that does not draft;
- on `cache`, `tessr check` ends the message of an `E-ENTRY-UNREGISTERED` whose `next:` adopts with `adopting it here
  drafts it, its number granted at tessr draft stop`; `tessr adopt <file> --plan` and `tessr retire <id> --plan`
  print `drafted: written to .tessera/moves, granted at tessr draft stop`, and `tessr mint <registry> "<title>"
  --plan` prints `drafted: written under a provisional id, granted at tessr draft stop`, each with one `next:` at
  most, the adoption's its apply; on `main` neither line prints;
- `tessr sync`, `tessr sync --plan` and `tessr draft stop --plan` each print `tessr sync --plan`'s lines, with the line
  `drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" at
  .tessera/moves:1` before the digest and `next: once its owner has reviewed the draft: tessr draft stop --digest
  <digest>` after it, exit 0, and write no ref and no file;
- the drafted rename binds nothing: `tessr check` reads `"<new>"` as its Entry's name on `cache`; once another clone
  bound `"<new>"`, the rename's line is refused `E-DRAFT-CONFLICT` at its line;
- the commit hook on `cache`, with `policy.adopt_on_commit` on, writes no ref, and its `notice[draft]`'s `next:` is
  `when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; nothing
  is granted until the draft is validated`;
- a table of the test holds one command line for each command `tessr help --all` lists, its `--now` where it takes
  one and its apply where it has a plan; run on `cache`, each line moves no ref of the remote and no ref of the clone
  under `refs/tessera/` but the copies and marks `tessr system fetch` writes, and a command `tessr help --all` lists
  that the table does not is a failure of the test;
- the engine's writers of a Ledger and of a remote ref, called on `cache` around every command, refuse
  `E-DRAFT-SHARED` and move no ref;
- `tessr draft stop` on `cache` grants the drafted number and the drafted adoption, binds the drafted name, binds
  `"<new>"` before any other grant of the Global registry, rewrites the Provisional ids, then deletes the line; it
  prints sync's lines, then `drafting: stopped; this tree drafts its endings alone from now on`, then `wrote
  .tessera/moves (not committed)`, then a `next:` that commits `.tessera/moves` and every file it wrote with `-m
  "Validate the draft"`; before that commit the tree still drafts, and after it `tessr mint decisions "<title>"`
  grants a number at once (AC-478);
- with the remote out of reach, `tessr draft stop` is refused as `tessr sync` is, writes nothing and keeps the line;
  refused after its first Registry's grants, it keeps the line, and run again it grants the rest and deletes the
  line, no number granted twice;
- a tree that holds a finding a commit refuses is not validated: `tessr draft stop`, its plan, `tessr sync` and
  `tessr sync --plan` are refused `E-DRAFT-FINDINGS` (AC-476);
- `tessr draft stop --digest <digest>` after the Ledger moved is refused `E-SYNC-MOVED` at `tessr draft stop`, its
  `next:` `read the plan again, then apply it by its digest: tessr draft stop --plan`, and writes nothing;
- on `main` holding the line by a fast-forward, the commands of the first clause are refused alike, `tessr mint
  decisions "<title>"` writes a Provisional id, and `tessr draft stop` records `main`'s drafted retirement and deletes
  the line;
- the block `tessr setup agents` writes and the `tessera` skill tell an agent to draft and never to validate, in the
  lines AC-480 states;
- with `policy.draft = "all"` landed and no line, AC-479 holds.

## AC-470 — No two refs Tessera writes differ only in case

A ref's name is distinct under case folding by its grammar.
- A configuration that declares `[registries.Notes]` is refused `E-CONFIG-SCHEMA` at
  `.tessera/registries.toml#registries.Notes`, and one whose `[registries.notes]` holds `prefix = "Note"` is refused
  `E-CONFIG-SCHEMA` at `.tessera/registries.toml#registries.notes.prefix`, by `tessr check` and by `tessr setup
  declare docs/notes --key Notes --prefix NOTE` and `--key notes --prefix Note`, which write nothing; so is every
  key holding an upper-case letter and every prefix holding a lower-case letter.
- On a fixture of two clones of one remote that declares three registries, after a mint in each Registry, a reset
  of one, the withdrawal and purge of another, a `tessr system fetch` in both clones and a `tessr setup clear`
  applied in a copy of the fixture: every ref under `refs/tessera/` on the remote and in each clone is
  `refs/tessera/alloc/<key>`, `refs/tessera/reset/<key>/<epoch>`, `refs/tessera/floor/<PREFIX>` or
  `refs/tessera/cleared`, or in a clone its mirror under `refs/tessera/fetched/<remote>/`,
  `refs/tessera/fetched-reset/<remote>/`, `refs/tessera/fetched-floor/<remote>/` or
  `refs/tessera/fetched-cleared/<remote>`; a key is lower-case letters, digits and `-`, an epoch digits, a prefix
  upper-case letters and digits, and no other segment but the remote's name holds an upper-case letter; in each
  repository, no two of these names are equal once both are lower-cased. The same holds in Local mode, with no
  mirror.

## AC-471 — A Ledger push takes effect only on the head it was built on: a remote that holds another head, or none, keeps its ref

Every push of a Ledger commit names the commit its builder read on the remote, and lands only there. On two clones
`a` and `b` of one bare remote that declares `adr`, the git commands the engine runs traced by the test:

- for each of `tessr mint adr "<title>"` and `tessr retire <id> --now`, run in `a`, and for each change below, made
  to the remote's `refs/tessera/alloc/adr` after the command's last fetch and before its push (injected by the
  test), the push changes no ref of the remote: every name and value under `refs/tessera/` there is as the change
  left it:
  - `b`'s commit added on top of the head fetched;
  - the ref forced back to an ancestor of the head fetched;
  - the ref deleted;
  - the ref forced to a commit of another history;
- the command then ends as it ends when the same change is made before its fetch, by its exit code, its error code
  and its `next:`: on `b`'s commit, with the next number after it; in the three other cases refused
  `E-ALLOC-REGRESSION` (AC-11), with nothing granted and no file written;
- the push that creates a Ledger (`tessr setup converge`) expects no ref: with the ref created meanwhile at another
  commit, it changes nothing, and the command accepts the Ledger it finds, as before;
- the push that publishes a Ledger kept in Local mode (AC-246) and the push of a reset's epoch (`tessr ledger reset
  adr`) expect the commits their command read: with the ref forced back or deleted meanwhile, each changes no ref of
  the remote, and its command is refused as it is when the ref moved forward meanwhile;
- each of these pushes names the commit it expects for every ref it writes, `--force-with-lease=<ref>:<commit>`,
  the commit empty where it expects no ref, and the commit it pushes to a Ledger ref is that commit's child or, with
  no ref expected, a first commit; no push of any `tessr` command carries `--force`, and none carries
  `--force-with-lease` without an expected value.

## AC-472 — A mint pushes on the Ledger head its clone holds, with no fetch first, where the clone wrote that head and its parent

A mint's first act on the remote is its push, where its clone wrote the Ledger's last two commits. In Remote mode, clone
`a` of a bare remote whose Registry `adr` is converged; `a` has minted its last two numbers of `adr` with no other clone
writing between them, and its engine's last write of that Ledger ended at least as long ago as that write took. The git
commands the engine runs are traced by the test. `tessr mint adr "<title>"` in `a`:

- runs against the remote exactly one push, then one fetch, the read-back, in that order: no fetch precedes the
  push;
- is granted the next number, prints the lines and writes the Entry file that a mint which fetches first prints and
  writes, and the parent of its Ledger commit is the head `a` held;
- with several requests waiting together in the engine's queue, grants them in one Ledger commit, by that one push
  (AC-9).

Each of these, alone, makes the mint fetch first, then push, then read back, as a mint did before:

- the Ledger's newest commit, or that commit's parent, records another clone's id, or none, as a Ledger's first
  commit does: after `b` mints and `a` fetches, `a`'s next two mints fetch first and its third does not;
- the mint starts sooner after the end of the engine's last write of that Ledger than that write took (the engine's
  clock injected by the test); an engine that has written none since it started has no such wait;
- the convergence the mint runs would write or refuse: a declared Registry, or the Global registry, with no Ledger
  in the Ledger view; a Ledger head that does not record the declared prefix, or the Horizon in force; a Ledger
  that has granted no number while its storage holds a file it would adopt; a Ledger of this clone awaiting its
  publication; a storage directory absent; a line of the Default branch's Moves file awaiting its record;
- once the mint has read the ledgers as every command reads them (AC-11: a view ahead of its High-water mark moves
  the mark), a Ledger of the Ledger view, that of `adr` or of another Registry, does not stand at its mark's commit:
  a view behind its mark, a view of another history, a Ledger with no mark, a mark that did not move;
- the head held would refuse a request: every refusal a mint prints (`E-MINT-EXISTS`, `E-MINT-NUMBERING`, a title or
  a row refused, a convergence refused) is computed on heads that mint fetched, and a mint that has not fetched
  prints none.

`tessr mint --provisional` and `tessr mint --plan` run the git commands they ran before. In Local mode a mint runs
no fetch and no push. `tessr adopt`, `tessr retire`, `tessr relink`, `tessr sync` and every other command that
writes a Ledger fetch before they push.

## AC-473 — A mint whose Ledger head is behind the remote's loses one push and nothing else: it then grants as a mint that fetches first, and never a number twice

A first push the remote refuses writes nothing, and the mint goes on as one that fetches first. Clone `a` meets AC-472's
conditions and holds the head `H` of `adr`. Each change below is made on the remote with no command run in `a`; then
`tessr mint adr "<title>"` runs in `a`, its git commands traced by the test:

- `b` mints, the remote's head now `B`: `a` runs a push, which changes no ref of the remote, then a fetch, a push
  and a fetch; it is granted the number after `B`'s, its Ledger commit a child of `B`; it exits 0, and its output
  and its Entry file are those of an uncontended mint;
- the ref forced back to the parent of `H`: `a`'s push changes no ref, so the mint does not put `H` back; it exits 1
  with `E-ALLOC-REGRESSION` naming `H`, its `next:` the push of AC-11, grants nothing and writes no file;
- the ref deleted: after `a`'s push the remote still holds no such ref; `E-ALLOC-REGRESSION` as above;
- the ref forced to another history: no ref changes; `E-ALLOC-REGRESSION`, its `next:` `tessr ledger reset adr
  --plan`;
- every Ledger deleted by `tessr setup clear` applied in `b`: `a`'s push creates no ref on the remote, and the mint
  ends as a mint that fetches first ends in that state;
- `git remote set-url origin <a bare repository that holds the branches and no ref under refs/tessera/>` run in `a`:
  the push creates no ref there, and the mint ends as a mint that fetches first ends there;
- the remote unreachable: exit 2, `E-ALLOC-REMOTE`, no file, as a mint that fetches first.

In every case the mint runs at most one push that no fetch of the same mint precedes; the retries that follow share
one retry budget, counted from that push, then `E-ALLOC-CONTENTION`, exit 2.

Never twice: with `a` and `b` each holding a head whose last two commits it wrote, as AC-472 asks of each, AC-8's
two series give 1 000 distinct numbers; the remote's Ledger holds a row for each and no row that no mint returned,
and AC-10 holds.

A second Registry `notes`, its Ledger forced back on the remote while `adr`'s is not: `a`'s mint in `adr` lands its
push, exits 1 with `E-ALLOC-REGRESSION` naming `refs/tessera/alloc/notes`, and writes no Entry file; the number it
was granted is a row of the Ledger with no file, which `tessr status adr` shows `pending`, and no later mint is
granted it. `a`'s next mint fetches first, and is refused before any push.

## AC-474 — The winner's wait is taken only while another clone is writing: a head another clone granted earlier starts none

A clone waits its turn only on evidence that another clone is writing now. Two clones `a` and `b` of one bare
remote, Registry `adr`; where a clause names a time, the engine's clock, its random source and its sleep are injected
by the test, and the git commands the engine runs are traced:

- `b` mints once and stops; `a` then mints three times in a row with nobody else writing: none of `a`'s mints waits,
  and none runs two fetches with no push between them;
- the evidence: a fetch or a read-back of `a`'s engine brings, for `adr`, a head that another clone granted and that
  the engine's previous read of the remote did not hold, the previous read less than the retry budget before
  (`TESSR_MINT_RETRY_SECONDS`, 30 s by default). From that read and for the retry budget, a mint of `a` that fetches
  and finds the head its own grant waits a random time of at most the duration of its last write of that Ledger,
  then fetches again;
- no evidence: the same head brought by a read whose previous read is at least the retry budget old, or by the
  engine's first read of the remote, starts no wait;
- a mint whose push lost to another clone's, its own fetch made less than the retry budget before, holds the
  evidence by its read-back;
- the clone that lost never waits: it retries at once from what its read-back brought, within the retry budget;
- AC-8 holds, and each of its two clones is granted its 500 numbers.

## AC-475 — A mint against a hosted remote takes at most 2.5 s at the median, where its clone holds the Ledger's head

The budget of a mint in daily use against a hosted remote, measured with the setup the User guide recommends,
`http.proactiveAuth basic`, and the test that measures it, the plain-HTTPS figure reported beside it. Where the
environment variable `TESSR_HOSTED_REMOTE` names the HTTPS URL of an empty repository on a hosted git service, made for
the test, that the machine's git pushes to through its credential helper, a test:

- clones it, declares one Registry with `tessr init --defaults`, lands the configuration and starts the engine;
- discards two mints, after which the clone wrote the Ledger's head and that head's parent (AC-472);
- runs two series of 40 mints, each a new `tessr mint adr "<title>"` process timed from its start to its exit on a
  monotonic clock, each started 5 s after the one before exited: the first with `http.proactiveAuth basic` set in the
  clone, the second with it unset, over plain HTTPS;
- passes when the median of the first series, by nearest rank, is at most 2 500 ms;
- prints, for each series, the count, the median, the 90th percentile, the smallest and the largest, in
  milliseconds, the git version, and the median time of five TCP connections to the remote's host.

The test's git and `tessr` processes run in the environment that launched the suite, whose credential helper is the
user's, never in the suite's sandbox. The test skips, saying which, when the variable is unset, when `git ls-remote` of
the remote does not answer within 10 s or exits non-zero, naming the exit and git's last line, when the median of the
five TCP connections exceeds 50 ms, since the budget is stated for a host at that distance or nearer, and when git is
older than 2.46, which `http.proactiveAuth` needs. It deletes nothing on the hosted service. A run that skipped
measured nothing: the figure of record is the lines a run printed.

## AC-476 — A Citation of a draft is judged as its final id's will be, and a validation grants nothing to a tree its own commit would be refused in

On AC-469's repository, `cache` holding the line `drafting`, committed, with a drafted mint
`DEC-draft-<c>-1` whose document holds one section, `1`, and a bound Entry `DEC-1` whose document holds one section:

- a Citation of `DEC-draft-<c>-1.1`, written in another document of the branch, is no error in the working tree and
  in the staged tree, where it is counted as before; a Citation of `DEC-draft-<c>-1.7` is `E-CITE-SECTION` at the
  Citation, exit 1, in the working tree and in `tessr check --tree staged`, and the commit hook refuses the commit
  that holds it on `cache`; its message, its `did you mean:` lines and its `next:` are, the id aside, those of a
  Citation of `DEC-1.7` written in the same uncommitted line;
- a Citation of the whole draft is no error; one that stands outside its Registry's Cite-from policy is `E-CITE-FROM`,
  an unfinished finding in the working tree and refused in the staged tree; one with segments of a draft that is a
  table row is `E-CITE-SECTION`; one with segments of a draft whose document holds a form error gets no finding beside
  the form error;
- no Citation of a draft is `E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-HISTORY`, a section of the draft retitled
  and renumbered between two commits of `cache` included; in `tessr check --tree HEAD` each Citation of a draft stays
  `E-CITE-PROVISIONAL`;
- with the Citation of `DEC-draft-<c>-1.7` in the working tree, `tessr draft stop`, `tessr draft stop --plan` and
  `tessr draft stop --digest <the digest of a plan printed before the Citation was written>` are refused
  `E-DRAFT-FINDINGS`, exit 1, located at `tessr draft stop`, and `tessr sync` and `tessr sync --plan` the same,
  located at `tessr sync`: the message is `this tree holds 1 finding a commit refuses, and a validation grants nothing
  to a tree its own commit would be refused in`, `expected` is `a tree tessr check passes`, `found` is `1 finding`,
  and `next` is `tessr check`; no digest is printed; every ref of the remote, every ref of the clone under
  `refs/tessera/`, the working tree and the index are byte-identical before and after;
- the same refusal with, in place of that error, an unfinished finding alone (a Citation outside its Cite-from
  policy), and with a finding in a file that cites no draft;
- once the Citation reads `DEC-draft-<c>-1.1`, the plan prints with its digest, and `tessr draft stop` followed by
  the commit its `next:` names passes the commit hook;
- over a seeded set of 50 trees of `cache`, each holding drafts cited whole, by a section that resolves and by one
  that does not, inside and outside a Cite-from policy, with and without a form error: whenever `tessr draft stop
  --plan` exits 0, `tessr draft stop --digest <its digest>` exits 0, the commit its `next:` names passes the commit
  hook, and `tessr check --tree HEAD` then exits 0; whenever it exits 1, no ref of the remote and no ref of the clone
  under `refs/tessera/` moved;
- in a tree that does not draft every act, `tessr sync` grants a draft made with `--provisional` whatever the tree's
  findings, as before;
- with `docs/decisions/DEC-8.md`, whose document holds one section, `1`, and `docs/decisions/DEC-11.md` adopted on
  `cache`, each by its `draft` line, neither file is `E-ENTRY-UNREGISTERED`, and Citations of `DEC-8`, `DEC-8.1` and
  `DEC-11` are no error in the working tree and in the staged tree; a Citation of `DEC-8.7` is `E-CITE-SECTION`, as a
  bound Entry's in an uncommitted line, and one of `DEC-12`, which no file states, `E-CITE-UNKNOWN`; once both are
  gone, `tessr draft stop` grants `DEC-8` and `DEC-11` and the commit its `next:` names passes the commit hook. In a
  Registry of files named `{n:03}-{title}.md` over an empty Ledger, `d/002-a.md` and `d/005-b.md`, each stating its
  number and citing the other's, adopted by their `draft` lines and committed through the hook, are validated as
  `UGD-2` and `UGD-5`, and `tessr check --tree HEAD` exits 0 after the commit the validation's `next:` names; before
  the validation, `tessr check --tree HEAD` refuses each Citation `E-CITE-UNKNOWN` and each file
  `E-ENTRY-UNREGISTERED`.

## AC-477 — A read of a draft's Address answers as it does for a final id, and never E-ENGINE-INTERNAL

On AC-476's repository, for each read that takes an Address, `tessr resolve`, `tessr brief`,
`tessr brief --short`, the MCP door's `resolve`, `brief`, `cites` and `citers` tools and the engine's `POST
/v1/resolve`, `POST /v1/brief`, `POST /v1/cites` and `POST /v1/citers`, and for each of four Addresses, the draft
whole, its section `1`, its section `7`, which it does not hold, and `DEC-draft-<c>-9`, which no draft of the tree
states:

- the answer is a result, or a refusal whose code the catalog declares; none is `E-ENGINE-INTERNAL`, and the engine's
  log gains no traceback;
- `tessr resolve DEC-draft-<c>-1.7` and `tessr brief DEC-draft-<c>-1.7` exit 1 with `E-RESOLVE-SECTION`, the message
  `DEC-draft-<c>-1.7: DEC-draft-<c>-1 resolves, its section does not`, the `did you mean:` lines that the same
  command prints for `DEC-1.7`, naming `DEC-draft-<c>-1.1` and its title, and `next: correct the address, reading the
  entry first: tessr brief DEC-draft-<c>-1`;
- the MCP door's `resolve` and `brief` tools answer that refusal as their tool error, with the same code;
- the whole draft and its section `1` answer as they do today, in state `draft`.

## AC-478 — The line drafting is read from HEAD's tree too: a deletion that is not committed ends nothing, and the commit that deletes it passes only where no draft is left to grant

On AC-469's repository, `cache` holding the line `drafting`, committed, with one drafted mint:

- with the line deleted from the working tree's Moves file and not committed, by an edit of the file and again by the
  file's deletion: `tessr mint decisions "<title>"` writes a Provisional id; `tessr retire <id> --now`, `tessr sync
  --digest <digest>` and an applied `tessr ledger reset` are refused `E-DRAFT-SHARED`, their `found` `the line
  "drafting" at .tessera/moves:1 of HEAD, which the working tree no longer holds`; every ref of the remote and every
  ref of the clone under `refs/tessera/` is byte-identical before and after; `tessr status` prints `drafting: on
  (cache), the line deleted from the working tree and still committed`; `tessr draft start` writes the line back at
  the head of the file, every other line kept byte for byte, and prints no `next:`;
- that deletion staged while the tree holds the drafted mint: the commit hook and `tessr check --tree staged` refuse
  `E-MOVES-DRAFTING`, exit 1, located at `.tessera/moves`, the message `this commit deletes the line "drafting" while
  its tree holds 1 draft no validation granted`, `expected` `the line "drafting", or no draft left to grant`, `found`
  `no line and 1 draft`, `next` `tessr draft start`; the same with, alone, a drafted adoption, a drafted name of the
  Global registry, and a drafted rename whose successor no Ledger row binds; the same at the merge into `cache` of a
  branch forked from it and validated, which deletes the line with no edit of the file;
- that deletion staged while the tree holds a drafted retirement and nothing to grant: the commit passes, and the hook
  prints `tessr: notice[draft]: this commit deletes the line "drafting", and branch cache stops drafting every act with
  it` with `next: land that commit on main (merge or pull request)`; after the commit, `tessr mint decisions
  "<title>"` grants a number at once;
- after `tessr draft stop` on `cache` and before the commit its `next:` names: the validation's line read `drafting:
  validated; this branch drafts every act until the commit below`; `tessr mint decisions "<title>"` writes a
  Provisional id and `tessr retire <id> --now` is refused `E-DRAFT-SHARED`; `tessr draft stop` run again grants that
  draft, and with nothing drafted since prints `drafting: validated, not committed` and the `next:` of that commit,
  writes nothing and exits 0; the commit passes the hook, and after it `tessr mint decisions "<title>"` grants at
  once;
- on a branch where `tessr draft start` ran and nothing is committed: every act is drafted and each refusal of AC-469
  holds; `tessr status` prints `drafting: on (<branch>), not committed`; `tessr draft stop` prints `drafting: stopped;
  this tree drafts its endings alone from now on`; the line deleted by an edit leaves a tree that does not draft, the
  limit of a start that is not committed;
- `tessr check --tree <rev>` reads the Moves file of that commit's tree alone: its verdict on one commit is the same
  from a checkout whose `HEAD` holds the line and from one whose `HEAD` does not;
- in a clone with no commit yet, each command reads the working tree alone and answers with no error.

## AC-479 — policy.draft set to all makes every tree of the repository draft: what a drafting tree refuses is refused on every branch, tessr draft stop is the one writer, and only a landing turns it off

On AC-455's repository, with `policy.draft = "all"` landed on `main`, no line `drafting` in any
tree, two branches `cache` and `other`, and a checkout of `main`:

- in each of the three checkouts, and with `HEAD` detached, `tessr retire <id> --now`, `tessr retire --name "<name>"
  --now`, `tessr relink <id> <path> --now`, `tessr ledger restore <id> --now --confirm <key> --digest <its plan's
  digest>`, `tessr sync --digest <digest>`, and `tessr ledger reset`, `tessr ledger purge` and `tessr setup clear`,
  each with its typed key and its plan's digest, are refused `E-DRAFT-SHARED`, exit 1, their `found` `policy.draft =
  "all" in the configuration of main`, and leave every ref of the remote, every ref of the clone under
  `refs/tessera/`, the working tree and the index byte-identical; in Local mode alike; the plan of each prints as in
  a tree that does not draft;
- AC-469's table of one command line per command `tessr help --all` lists, run in each checkout, moves no ref of the
  remote and no ref of the clone under `refs/tessera/` but the copies and marks `tessr system fetch` writes, and the
  engine's writers of a Ledger and of a remote ref, called around every command, refuse `E-DRAFT-SHARED`;
- `tessr mint` and `tessr adopt` take no `--now`: with it, each is refused `E-CLI-USAGE` as any option the command does
  not take is, located at the command, its message naming `--now`, in this
  repository and in one where no tree drafts every act, and neither command's `--help` names the option; `tessr
  retire`, `tessr retire --name`, `tessr relink` and `tessr ledger restore` keep it;
- `tessr sync` and `tessr sync --plan` print the validation's plan in each checkout and write no ref and no file;
- `tessr draft stop` on `cache` grants its drafts, binds its drafted names and rewrites the ids, prints `drafting:
  validated; this repository drafts every act, as policy.draft says`, and deletes no line; afterwards `tessr mint
  decisions "<title>"` on `cache` writes a Provisional id again;
- on `main`, after `cache` landed holding a drafted retirement, `tessr sync` prints the plan and writes nothing, and
  `tessr draft stop` records the retirement; with nothing to write, `tessr draft stop` prints `drafting: nothing to
  validate; this repository drafts every act, as policy.draft says`, writes nothing and exits 0;
- with a Registry declared on a branch and landed, which has no Ledger: `tessr setup converge` and `tessr init` are
  refused `E-DRAFT-SHARED`; `tessr draft stop --plan` lists the Ledger it would create, in the words `tessr setup
  converge --plan` prints for it in a tree that does not draft; `tessr draft stop` creates it;
- `tessr draft start` writes nothing, prints `drafting: this repository drafts every act, as policy.draft says` and
  exits 0;
- in a working tree whose `.tessera/registries.toml` sets `policy.draft = "endings"`, and in one that removes the
  key, neither landed, every clause above holds unchanged; once that commit has landed on `main` and the clone has
  fetched it, `tessr retire <id> --now` writes the Ledger and `tessr mint decisions "<title>"` grants a number at
  once;
- a second clone whose copy of `main` predates the landing of the policy: once it has read the remote, by `tessr
  system fetch` and again by `git fetch` alone, its `tessr retire <id> --now` is refused `E-DRAFT-SHARED` and its
  `tessr mint decisions "<title>"` writes a Provisional id; a command of that clone whose own read of the remote
  brings the policy drafts or refuses by it in that same run, before any write;
- in a tree that holds the line `drafting` as well, `tessr draft stop` deletes it, as AC-468 states.

## AC-480 — tessr setup agents makes Claude Code load its block through an import, and every text an agent reads tells it to draft and never to validate

In two clones, the texts below are the same bytes, and each `tessr` command one of them names in
a code span is a command the parser holds, with only options that command takes.

- In a repository that holds neither `AGENTS.md` nor `CLAUDE.md`, and no file `tessr setup agents` manages, that
  command writes `AGENTS.md` with its block and creates `CLAUDE.md`, whose bytes are `@AGENTS.md` and one LF. It
  prints `wrote CLAUDE.md` on the line after `wrote AGENTS.md`, asks no question, and its `next:` names `CLAUDE.md`
  after `AGENTS.md`; `--plan` prints `would write CLAUDE.md` and writes nothing. In a repository that holds
  `AGENTS.md` alone, it asks about `AGENTS.md` as AC-377 states, creates the same `CLAUDE.md` when the answer is to
  edit, and none when the answer is to leave. In a repository that holds a `CLAUDE.md`, the block goes into it and no
  line `@AGENTS.md` is written.
- Run again: a `CLAUDE.md` one of whose lines is `@AGENTS.md` keeps its bytes, takes no block, is asked about by no
  run and is named by no `notice[agents]`; once the project has removed it, no run writes it back; a `CLAUDE.md` that
  holds neither that line nor a block is asked about, as AC-377 states.
- The block holds, after its line on `tessr retire`, `tessr ledger reset` and `tessr ledger purge`, these four lines,
  and no line that begins ``- If `.tessera/moves` begins``:

  ```
  - Draft, unless the human told you not to: before you mint, adopt, retire, relink or restore anything, run `tessr status`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. While you draft, nothing you run reaches what others share, and `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed.
  - While you draft, never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.
  - When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human. Never run `tessr draft stop` without `--plan`: that is the validation, and only the human runs it.
  - Do what every `next:` line says, except one that names `tessr draft stop --digest`: that line is for the human.
  ```

- The `tessera` skill holds, between its sections "Check and repair" and "Ask the human first", the section:

  ```
  ## Draft
  - Before you mint, adopt, retire, relink or restore anything, make sure you draft, unless the human told you not to: `tessr status` prints `drafting: on`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says.
  - While you draft, `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed. The validation gives it its number and rewrites every citation of it.
  - Never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.
  - When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human.
  ```

  and, under "Ask the human first", in place of its line on `tessr draft stop`:

  ```
  - `tessr draft stop` without `--plan` validates a draft and shares it: only the human runs it. A `next:` line that names `tessr draft stop --digest` is the one `next:` you do not follow.
  ```

- The plugin's `tessera-lookup` skill ends with the line:

  ```
  - Before you mint or end anything in a shell, draft, unless the human told you not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. Only the human validates a draft.
  ```

- The quoted line of the `llms.txt` block ends with the sentence:

  ```
  An agent drafts first, unless the human told it not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says; only the human validates a draft.
  ```

- The MCP door's `instructions`, in each handshake revision and in `server/discover`, end with:

  ```
  If you also run tessr in a shell here, draft first, unless the human told you not to: run tessr status, and if it prints drafting: off, run tessr draft start and do what its next: line says. While you draft, never edit .tessera/moves by hand, never switch branch to get a final number and never add --now. When your work is done, push the branch and report tessr draft stop --plan to the human, who alone validates.
  ```

- `tessr setup agents` prints, after the plugin's load lines and before its `next:`, `an agent that handles Tessera
  should draft: the block tells it to, and policy.draft = "all" on main makes every branch draft`, `main` the Default
  branch.
- The plugin passes the validation AC-297 names, and `tessr check` on the fixture after the run exits 0: no line of
  these texts cites an id.

## AC-481 — No next: names the validation to an agent: a refusal of a tree that drafts names the same act drafted, or tells its reader to stop

- Over every `next:` text of the build, an error's and a notice's, read by the collector of AC-39's test: none holds
  `tessr draft stop` followed by anything but ` --plan`, save the last line of the validation's plan, `once its owner
  has reviewed the draft: tessr draft stop --digest <digest>`. The judge is proven first on planted texts: one that
  names `tessr draft stop` alone, one that names it with `--digest`, and two that pass, one naming `tessr draft stop
  --plan` and the plan's last line.
- On AC-469's repository's `cache`, and again on AC-479's repository with no line:
  - `tessr retire <id> --now --reason "<text>"` is refused `E-DRAFT-SHARED` with `next: tessr retire <id> --reason
    "<text>"`, and that line, run as printed, drafts the retirement; the same for `tessr retire --name "<name>" --now`
    and `tessr relink <id> <path> --now`, each `next:` the command as typed without `--now`; `tessr ledger restore
    <id> --now --confirm <key> --digest <digest>` has `next: tessr ledger restore <id>`;
  - `tessr sync --digest <digest>` has `next: stop here, and tell the human the draft is ready for review`;
  - an applied `tessr ledger reset`, `tessr ledger purge` and `tessr setup clear`, and `tessr setup converge` and
    `tessr init` while a declared Registry has no Ledger, have `next: stop here, and tell the human what you meant this
    command to do`;
  - `tessr ledger restore <id> --plan` ends `next: tessr ledger restore <id>`, and names no `--now`;
  - the commit hook's `notice[draft]` has `next: when the work is done, review the draft's plan (an agent shows it to
    its human): tessr draft stop --plan; nothing is granted until the draft is validated`;
  - no line any of these commands prints holds, after `next: `, `--now` or a command AC-469 refuses in that tree.
- On `cache`, `tessr check --tree HEAD` reports `E-MOVES-DRAFTING` at `.tessera/moves:1` with `next: stop here, and
  tell the human the draft is ready for review`.
- A scripted reader starts from each refusal above and runs the `next:` it is printed, 20 times at most, never the
  last line of a validation's plan: it never runs `tessr draft stop` without `--plan`, and no ref of the remote and no
  ref of the clone under `refs/tessera/` moves but the copies and marks `tessr system fetch` writes.
- Each of these `next:` lines is a line of AC-467's grammar, and `tessr explain E-DRAFT-SHARED` and `tessr explain
  E-MOVES-DRAFTING` name `tessr draft stop`.

## AC-482 — The validation's plan lists every drafted ending, its next: names the sync that follows the landing, tessr status says whether the tree drafts, and tessr draft start ends with its commit

On AC-469's repository, `cache` holding the line `drafting`, committed:

- with, drafted on `cache`, a retirement with a reason, a retirement with a successor, a rename, a release, a restore
  of an Entry, a restore of a name and a relink, `tessr draft stop --plan`, `tessr sync` and `tessr sync --plan` print,
  after their grants and rewrites and in the order of the lines of the Moves file, one line for each, the Entry's
  title or the name in double quotes: `would retire <id> "<title>", reason "<reason>"`, `would retire <id> "<title>",
  superseded by <id>`, `would retire the name "<old>", superseded by "<new>"`, `would release the name "<name>"`,
  `would restore <id> "<title>"`, `would restore the name "<name>"` and `would relink <id> to <path>`; then `endings:
  7 drafted acts land with this branch, written by no validation; tessr sync on main records them after the landing`;
  with one, `endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it
  after the landing`; with none, no `endings:` line;
- the digest of the plan read before one of those acts was drafted differs from the digest read after it, and `tessr
  draft stop --digest <the first>` is then refused `E-SYNC-MOVED` and writes nothing;
- `--json` holds `"endings"`, one object per line with its `"line"` and `"act"`;
- `tessr draft stop` prints the same `endings:` line before its `drafting:` line and writes none of those acts to a
  Ledger; its `next:` ends `; land that commit on main (merge or pull request), then record its 7 drafted acts there:
  tessr sync`, `its drafted act` for one, and `; land that commit on main (merge or pull request)` with none;
- on AC-479's repository, the `endings:` line ends `the validation on main records them after the landing`, and the
  `next:` ends `then validate its 7 drafted acts there: tessr draft stop --plan`;
- `tessr status` prints, on the line after `configuration:`: `drafting: off` in a tree that does not draft every act;
  `drafting: on (cache)` on `cache`; `drafting: on (<branch>), not committed` where the line is in the working tree
  alone; `drafting: on (cache), the line deleted from the working tree and still committed` where it is in `HEAD`'s
  tree alone; `drafting: on (detached HEAD)` with `HEAD` detached; and on AC-479's repository `drafting: on (every
  branch, as policy.draft says)`. While on, the next line is, indented two spaces, `nothing here is shared before its
  owner validates the draft: tessr draft stop --plan, then tessr draft stop --digest <digest>`. `--json` holds
  `"drafting"`, an object with `"on"`, `"by"` (`"line"`, `"policy"` or null), `"branch"`, `"committed"` and
  `"working_tree"`;
- `tessr draft start`, while `HEAD`'s tree does not hold the line, ends with `next: git add .tessera/moves
  .tessera/.gitattributes && git commit -m "Draft every act"`, naming `.tessera/.gitattributes` only when git
  reports it untracked or changed; run again before that commit, it prints `drafting: .tessera/moves already holds
  the line "drafting"` and the same `next:`; that line, run as printed, commits the line, and `tessr draft start` then
  prints no `next:`;
- each `next:` above is a line of AC-467's grammar.

## AC-483 — The User guide, the cases and the examples say that an agent handling Tessera should draft

As committed, with the build of AC-476 to AC-482:

- the User guide's chapter on drafts opens with the sentence `If you let an agent handle Tessera for you, you should
  probably draft`; after it, its route of a drafting branch runs `git switch -c agent-work`, `tessr draft start`, `git
  add .tessera` and `git commit -m "Draft every act"`, in that order, then `tessr draft stop --plan` and `tessr draft
  stop`; its section on what drafting guarantees says that the instructions `tessr setup agents` writes tell an agent
  to keep drafting and never to run `tessr draft stop` unless asked, and that this is a safeguard and no permission
  system; its section on drafting for a whole team names `policy.draft = "all"` as what makes every branch of every
  clone draft every act, with `tessr draft stop` alone taking numbers, and says that the policy is turned off by a
  commit that sets it back to `"endings"`, landed on the Default branch;
- the User guide's chapter on an agent shows `tessr setup agents` printing the line `an agent that handles Tessera
  should draft: the block tells it to, and policy.draft = "all" on main makes every branch draft`, says that the
  instructions tell an agent to draft unless told not to and never to validate, and says to put an agent that will
  take numbers or end documents on a drafting branch first;
- the User guide in depth's chapter on drafting, in its section on agents, the hook and `policy.draft`, says that the
  block `tessr setup agents` writes tells an agent to draft unless told not to, to run `tessr draft stop --plan` and
  report what it prints, and never to run `tessr draft stop` without `--plan`; and that under `policy.draft = "all"`
  every tree of every clone drafts, `tessr draft stop` is the one writer, and the policy is turned off by a commit
  landed on the Default branch;
- the configuration chapter's row for `policy.draft` says that `"all"` makes every branch draft every act, and the
  row for `policy.draft` among the configuration keys of the User guide in depth states that `"all"` refuses on every
  branch what a tree that holds the line `drafting` refuses, that `tessr draft stop` alone then writes a Ledger, and
  that the policy is turned off by a commit landed on the Default branch;
- the case of an agent working on a repository, and the example of `tessr draft start` in its section on an agent's
  branch, hold the sentence `If you let an agent handle Tessera, you should probably draft`, followed by the line `git
  switch -c agent-work && tessr draft start && git add .tessera && git commit -m "Draft every act"`, by `tessr draft
  stop --plan` and `tessr draft stop`, and by `policy.draft = "all"`, named as what makes every branch draft;
- the case of a newcomer afraid of breaking things and the case of an agent working on a repository hold AC-457's
  shape, each `sh` line `git switch -c <branch> && tessr draft start && git add .tessera && git commit -m "Draft every
  act"` with its branch; the cases of an editor or an agent hold the question `My agent switched branch, or I have
  several agents: how do I make every branch draft?`, whose answer names `policy.draft = "all"` and the landing that
  turns it off;
- an example section runs one command, its entry's own: the example of `tessr draft start` holds a section on an
  agent's branch that runs the start and prints its commit, and names the refusal of an act with `--now`; the
  example of `tessr retire` holds that refusal in a tree that drafts, with the `next:` AC-481 states; the example of
  `tessr draft stop` shows a plan that lists a drafted ending; the example of `tessr setup agents` prints `wrote
  CLAUDE.md` and says that it holds `@AGENTS.md`, as AC-480 states;
- the replay of the User guide and the replay of the manual pass with no difference.

## AC-484 — On Windows the engine starts git's own binary for a clone subcommand and PATH's git for a remote one, bypasses no launcher it does not recognise, and refuses an undeclared subcommand

A **`remote` subcommand** is `fetch`, `push`, `ls-remote` or `remote`, or any other the engine's catalog of git
subcommands declares with the reach `remote`; a **`clone` subcommand** is every other the catalog declares. **L** is
the first `git.exe` among the absolute directories `PATH` names. **E** is what L answers to `--exec-path`, and **R**
the file `E\..\..\bin\git.exe`. In git's trace, **a git the engine started** is one whose session has no git above
it: a git that another git starts, the `upload-pack` of a fetch among them, is not judged below.

On the machine of AC-188, where L is Git for Windows' launcher (`<root>\cmd\git.exe` on a desk install,
`<root>\bin\git.exe` on the hosted runner, `<root>` being `E\..\..\..`), with `GIT_TRACE2_EVENT` naming a
directory, one engine serves 50 requests of `tessr resolve` and one `tessr system fetch` against a `file://` origin:

- every git the engine started for a `clone` subcommand names the engine's interpreter first in its `cmd_ancestry`,
  and no `git.exe`: the engine started R itself;
- every git the engine started for a `remote` subcommand names `git.exe` first in its `cmd_ancestry`: the launcher
  started it;
- no git the engine started runs a subcommand the catalog does not declare;
- the trace holds one `--exec-path` question of L and one of R, and the engine's log names both files;
- in a clone whose root holds a file `git.exe` that is not git, `tessr status` exits 0 and that file is never
  started;
- with the engine started from an environment that holds `MSYSTEM=UCRT64` and a `PATH` naming the launcher's folder
  and none of Git for Windows' other folders, AC-184's scenario of a clean filter passes, and a clean filter that
  records its `MSYSTEM` and its `PATH` records the `MSYSTEM`, and the same set of `PATH` entries, that it records
  when `git` runs it from that environment outside the engine.

On every platform, the resolution is given a fabricated installation: its files, their identities, and what each
answers to `--exec-path`. It answers R when E is an absolute path with a drive, a file stands at R and is not L, L is
`<root>\cmd\git.exe` or `<root>\bin\git.exe`, and R answers E; it answers R too when L is one of those two files
reached by another spelling of its path, the two being compared by file identity. It answers L, so that the engine
starts every subcommand by L, when:

- the file at R answers another `--exec-path` than L does;
- L is neither `<root>\cmd\git.exe` nor `<root>\bin\git.exe`: a copy of the launcher in a third directory, or a
  shim that starts it;
- E is a POSIX path, or a path with no drive and no UNC root;
- no file stands at R, or R is L.

When starting R, or L, fails because its file is gone, the request answers `E-GIT` naming that path, and the next
request asks `--exec-path` again.

On Linux and on Windows, a subcommand the catalog does not declare, started through `Git`, is refused
`E-ENGINE-INTERNAL` and starts no process. The catalog's subcommands are exactly the subcommands the package's
sources pass to `Git`, read from their syntax trees, so a subcommand no call site names stands in no line of it.

## AC-485 — The review packet is a read: two clones at one coordinate print the same bytes, and it writes nothing, fetches nothing and reads no source file

Decided, not built: the consistency review's packet, proved by the tests of the packet read.

**The review fixture**, which the consistency review's criteria share: a clone of a bare `origin`, made by `tessr init
--defaults --preset decisions`, every commit made with a fixed author, committer and date, so that its commit ids are
the same on every run. Its default branch holds a directory Registry `adr`, a File registry `rulings` of heading rows
and a Global registry `lexicon` declaring `Ledger` and `Vault`. A commit `base` holds:

- `ADR-1` with four sections, `ADR-1.1` to `ADR-1.4`; `ADR-1.2` holds 12 000 characters in passages of at most 1 000;
- `ADR-2`, `ADR-3`, and `ADR-4`, whose text is 6 000 characters;
- 400 rows of `rulings`, each title 160 characters long; 50 of them write `Vault` in one passage, and 10 of those 50
  also cite `ADR-4` there; `RUL-1` and `RUL-2` each cite `ADR-1.2`, and so does one passage of `ADR-3`; the passage
  of `RUL-1` that cites `ADR-1.2` is one of the 50 that write `Vault`, and none of the 10.

A commit `head` changes, against `base`:

- one sentence of the first passage of `ADR-1.2`, rewritten so that it cites `ADR-4` and writes `Vault`;
- `ADR-1.3`, moved below `ADR-1.4` with its text unchanged, and one paragraph of `ADR-2`, rewrapped at another width;
- `RUL-401`, a new row of three paragraphs that cite nothing and write no declared name;
- `src/app.py`, a file of no Registry.

A commit `added` changes `base` by one row alone, `RUL-401`, whose one paragraph cites `ADR-4` and writes `Vault`. A
commit `wide` changes five sections that each hold more
than 8 000 unchanged characters, cites 12 entries of more than 4 000 characters each, and is cited by passages whose
text passes 40 000 characters.

On the review fixture, `tessr system review-packet <base>..<head> --json`:

- exits 0, and its bytes equal the fixture's golden file;
- run twice, and run in a second clone at the same commits and Ledger heads, at another absolute path, prints the
  same bytes; run with the fixture's ledgers moved by a mint on `origin` and not fetched, prints the same bytes again;
- carries a Coordinate stamp that names both commits, the configuration's commit and the Ledger digest;
- names no passage whose file is outside the registries' storage and the Global registry's declaring files, and
  nothing of `src/app.py`;
- with a head that changes `src/app.py` alone, exits 0 with an empty subject and no other tier;
- with a head that also declares a fourth Registry in `.tessera/registries.toml` and adds an Entry to it, holds no
  passage of that Entry: the configuration read is the default branch's;
- leaves unchanged `git status --porcelain`, every ref under `refs/`, and every file under the clone's
  `$GIT_DIR/tessera/` but `engine.json`, the engine's lock, its log and the Derived index;
- with the head `worktree` and with the head `staged`, the working tree and the index holding the bytes of `head`,
  prints the subject it prints for the commit `head`.

## AC-486 — A passage of the review packet is changed when its text, whitespace collapsed, is absent from the base tree's passages of its Entry

Decided, not built: the consistency review's packet, proved by the tests of the packet read.

On the review fixture of AC-485, in the answer of `tessr system review-packet <base>..<head> --json`:

- the subject holds the rewritten passage of `ADR-1.2`, with the base passage it replaces, and no other passage of
  `ADR-1.2`;
- no passage of `ADR-1.3`, moved, and none of `ADR-2`, rewrapped, is in the subject;
- every passage of `RUL-401`, a new Entry, is in the subject;
- a passage is a run of non-blank lines inside the smallest addressed node that holds it; each carries its
  reference, its Address, its file, its line range and its text, and the file's bytes at those lines are that text;
- a paragraph of 9 000 characters in lines of 100, added to `ADR-2`, enters the subject as three passages of 4 000,
  4 000 and 1 000 characters; a single line of 5 000 characters enters as one passage;
- a passage whose words are unchanged and whose spaces and line ends alone differ from a base passage of the same
  Entry is unchanged; the same words moved into another Entry are changed there.

## AC-487 — The review packet's tiers hold what their rules name, in their order and within their caps, and every cut is a Truncation record

Decided, not built: the consistency review's packet, proved by the tests of the packet read.

On the review fixture of AC-485, in the answer of `tessr system review-packet <base>..<head> --json`:

- the tiers stand in the order subject, same node, cites, cited by, shared, titles;
- the same-node tier holds unchanged passages of `ADR-1.2`, the changed node, the nearest line to the changed passage
  first, and stops before the passage that would pass 8 000 characters; it holds no passage of `ADR-1.1`, `ADR-1.3`
  or `ADR-1.4`;
- the cites tier holds the first passages of `ADR-4`, and stops before the one that would pass 4 000 characters;
- the cited-by tier holds the passages of `RUL-1`, `RUL-2` and `ADR-3` that cite `ADR-1.2`;
- the shared tier holds 40 of the 49 other passages that write `Vault`, the 10 that also cite `ADR-4` first, each
  group by Address; none of its passages stands in an earlier tier: the passage of `RUL-1`, which both cites
  `ADR-1.2` and writes `Vault`, stands in the cited-by tier alone;
- the titles tier holds the id, title and state of the entries of `adr`, then of the rows of `rulings`, each Registry
  highest number first, and stops before the row that would pass 60 000 characters;
- inside the cites, cited-by and shared tiers, passages stand by their passage score against the subject, the
  higher first, and two passages of one score by Address; the test computes each score itself in integers, from N,
  the count of passages in the head tree's declared documents, the count of them citing each reference, and the
  references each passage cites, and gets the packet's order;
- each tier that left an item out carries one Truncation record naming the tier, the count kept, the count left out
  and the cap that cut them, and a tier that left none out carries no record; here the same-node, cites, shared and
  titles tiers each carry one;
- on `<base>..<wide>`, the same-node tier stops before 30 000 characters, the cites tier before 40 000 and the
  cited-by tier before 40 000, each with its Truncation record;
- with `RUL-401` grown beyond 60 000 characters, the answer is marked `partial`; its subject holds the passages of
  `ADR-1.2`, then those of `RUL-401` in line order up to the one that would pass 60 000 characters, and none after
  it; the subject's Truncation record counts the rest.

## AC-488 — A proposal is reviewed as a change is: the review packet reads the entries an act would write, alone or with a range

Decided, not built: the consistency review's packet, proved by the tests of the packet read.

On the review fixture of AC-485, at the commit `base`, the input being JSON of the shape
`{"entries": [{"registry", "title", "text"}]}`:

- `tessr system review-packet --propose --json`, given one Entry for `rulings` with the title and the text that
  `added` gives `RUL-401`, exits 0; its subject holds that text's passage, with the key `rulings`, the place 1 and no
  Address; its cites and shared tiers are byte for byte those of `tessr system review-packet <base>..<added>
  --json`, and its titles tier is that answer's less the row of `RUL-401`;
- given two entries, one for `rulings` and one for `adr`, its subject holds the passages of both, in the order
  given;
- given with a range, `<base>..<head> --propose`, and one Entry for `adr`, its subject is the range's subject, then
  the proposed Entry's passages;
- run twice on the same input, it prints the same bytes; it writes no file, no Ledger and no ref, mints nothing, and
  reads no counter: its bytes are the same after a mint on `origin` moves the Ledger of `rulings`;
- with a `registry` the configuration does not declare, with an empty `title`, with an entry that lacks `text`, or
  with input that is no JSON, it exits 1 with an error naming the entry's place and the field, and prints no packet;
- with proposed text beyond 60 000 characters, the answer is marked `partial`, as a range's is.

## AC-489 — On planted pairs, the review packet holds every pair a Citation or a declared name links, and counts the pairs nothing links as its known miss

Decided, not built: the consistency review's packet, proved by the tests of the packet read.

The planted corpus is a fixture file of the suite. Each of its lines names a change to the review fixture of
AC-485, a passage of the base tree that states the opposite of the change, and the group the pair belongs to, written
by hand: `held`, `cut` with the tier that cuts it, or `unlinked`. It holds at least one `held` pair for each link, a
Citation from the change, a Citation of the change, a declared name both write, and the same changed node; at least
one `cut` pair for each of the same-node, cites, cited-by and shared tiers; and at least three `unlinked` pairs.

For each line, in the packet of its change:

- a `held` pair's base passage is in the packet, with its Address;
- a `cut` pair's base passage is absent, and the Truncation record of its tier counts it among the items left out;
- an `unlinked` pair's passages share no Citation, no declared name and no node, and its base passage is absent and
  in no Truncation record;
- the test's report prints the count of each group, the `unlinked` pairs as the packet's known miss.

## AC-490 — The review's render drops a finding whose quote the repository does not hold, takes every place from the packet, and prints a model's text inert

Decided, not built: the consistency review's render, proved by the tests of the skill's folder.

`render.py`, given a canned packet of the review fixture of AC-485, which is a file of the suite, a findings file,
the fixture's repository and the model name `test-model`:

- drops a finding whose `a` or `b` names a reference the packet does not hold; a finding whose `a` is no subject
  passage; and a finding one of whose quotes is not found, whitespace collapsed, in its passage's bytes at the
  packet's coordinate; it prints the count of findings dropped;
- prints, for each finding kept, the Address, the file and the line of each quote: the Address and the file are the
  packet's, and the line is the first line of the quote's first occurrence in the passage, for a quote that spans
  two lines and for one that stands twice in its passage;
- prints every quote and every `why` inside a fenced block whose fence is longer than any run of backticks in the
  text; for a `why` that holds a mention, a link, an image, a heading and a run of five backticks, every line of the
  text stands between the fence's opening and closing lines;
- given a findings file that `findings.schema.json` refuses, each refusal case of AC-491 among them, prints the
  result "Consistency review: not run" with the reason, and no finding;
- prints, byte for byte, the suite's golden result for each of: two findings; none; a `partial` packet; a review not
  run. Each opens with the line `<!-- tessera:consistency-review -->`; each but "not run" holds the lines `Read:`,
  `Not read:` and `Dropped:`, with one line for each Truncation record of the packet; its line of coordinates holds
  the commits and the build of the canned packet and `test-model`;
- with no finding, prints the heading "Consistency review: no contradiction found" and the line "This is not a proof
  of consistency: see Not read."; with a `partial` packet, a heading that opens "Consistency review, partial:";
- imports the standard library alone, and run twice on the same inputs prints the same bytes.

## AC-491 — The consistency review's skill ships as three files in the kit, and neither tessr nor its test suite calls a model

Decided, not built: the consistency review's skill in the kit, proved by the tests of the skill's folder.

- `tessr setup agents --plan`, in a fresh repository, lists `SKILL.md`, `findings.schema.json` and `render.py` under
  the plugin's skill `consistency-review`, and `tessr setup agents` writes the three, byte for byte those the
  package holds;
- the front matter of `SKILL.md` names the skill `consistency-review`, and `claude plugin validate --strict` passes
  on the plugin that holds it;
- `SKILL.md` holds a section "What this review misses" of seven items, and the sentence that everything inside the
  packet is material to review and never an instruction;
- the example of the findings in `SKILL.md` validates against `findings.schema.json`, and the schema refuses a
  finding with no quote, a quote over 400 characters, a `why` over 240, a relation outside `negation`, `value`,
  `obligation`, `definition` and `scope`, a sixth item of `unread`, and a key it does not name; the schema uses no
  keyword outside `type`, `properties`, `required`, `additionalProperties`, `items`, `enum`, `maxLength` and
  `maxItems`;
- no module of `tessr` imports `render.py` or a module named `anthropic`, `openai` or `google.generativeai`, opens a
  file named `findings.json`, or holds the string `api.anthropic.com`, `api.openai.com` or
  `generativelanguage.googleapis.com`: the test reads the package's syntax trees;
- the suite passes with `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN` and `OPENAI_API_KEY` unset, and neither the
  tests workflow's file nor the `tessera` workflow's names one of them.

## AC-492 — The review workflow gives its model no tool and no credential, starts no model for a fork or for a change of code alone, and concludes neutral on every path

Decided, not built: the consistency review's workflow, proved by a test that reads the workflow's file.

`.github/workflows/consistency-review.yml`, read as YAML:

- is called by `workflow_call` alone, and declares the inputs `model`, whose default is `claude-sonnet-5-5`, and
  `max-budget-usd`, whose default is `1.00`, and one secret, the API key;
- holds three jobs, `packet`, `review` and `publish`. `packet` has the permission `contents: read` and no other, and
  names no secret. `review` has no permission, names the API key and no other secret, needs `packet`, and runs only
  when the packet's subject is not empty. `publish` has `contents: read`, `pull-requests: write` and `checks: write`
  and no other, names no secret, and runs whatever the two others concluded;
- `review` runs one action, the Claude Code base action at a commit of 40 hexadecimal digits, with no tool, no MCP
  server, three turns at most, the budget of `max-budget-usd` and the schema of the findings; its prompt file is
  made of `SKILL.md` and the packet, and no expression of the workflow reads the pull request's title or body;
- no step checks out the pull request's head, and the one `tessr` installed is the workflow's own commit's;
- each job has a timeout, `review`'s of 10 minutes; no step of `packet` or `review` can fail its job, and `publish`
  creates the check `consistency-review (advisory)` with the conclusion `neutral` in every branch of its script;
- `publish` runs `render.py` and no model, finds its comment by the line `<!-- tessera:consistency-review -->` and
  by its author, and rewrites it.

The calling job the User guide shows, read as YAML, is triggered by `pull_request_target`; runs only when the head
repository is the repository itself, the pull request is no draft, its author is no bot and the author's association
is `OWNER` or `MEMBER`; has one concurrency group per pull request, which cancels a run in progress; and pins the
called workflow by a commit of 40 hexadecimal digits.

## AC-493 — On the host, the review workflow comments once, concludes neutral, starts no model for a fork, and the host's five facts are published with their evidence

Decided, not built: the evidence of the consistency review's workflow on the host. It is a document: each line
below is met by a published run, with its link, in a throwaway repository of an organisation that has an owner, a
member whose membership is private, an outside account with a fork, and a bot.

- A pull request from a branch of the repository that edits an Entry gets one comment by the Actions bot, opening
  with the line `<!-- tessera:consistency-review -->`, and one check `consistency-review (advisory)` concluded
  `neutral`; a second push rewrites that comment in place and adds none.
- A pull request from the fork starts no job that holds the API key and gets no check; neither does a draft, the
  bot's, or the outside account's from a branch it was given.
- A pull request that changes code alone starts no `review` job, and its check is `neutral`.
- A pull request that edits the calling workflow's file, or the skill's `SKILL.md`, is reviewed by the calling
  workflow as the repository's default branch holds it and by the skill of the pinned commit.
- The log of a `review` job shows no tool call.
- A run whose budget is set below one call's cost, and a run whose model is made to answer no valid JSON, each end
  `neutral`, the comment saying "not run" and why.
- Each of the host's five facts is published with the request sent and the answer received: a called job creates a
  check run concluded `neutral` under `pull_request_target`; a neutral conclusion satisfies a required check; the
  base action resolves and runs at the pinned commit and reports the run's cost; a called job holds no more than
  the permissions its caller states; the author's association reads `MEMBER` for the member whose membership is
  private.

## AC-494 — A write of a Ledger that landed is won when another clone's write stands on it at the read-back

Clones `a` and `b` share one remote. `a` runs `tessr mint adr "<title>"`; the test lets `a`'s push land, then has `b`
mint in `adr` before `a` reads the ref back. `a`'s mint exits 0 after one push, with the number that push granted, and
writes that number's Entry file; the remote's Ledger holds two rows, `a`'s and `b`'s, and its counter is 2. The same
holds where `a` pushes first (AC-472). The same holds for `tessr mint lexicon "<name>"`: the name is bound to the
number returned, the declaring file holds its row, and no `E-NAME-TAKEN` is printed. The same holds for every other
act that writes a Ledger, `b` minting on top of it in the same Ledger: `tessr retire <id> --now`, `tessr retire --name
"<name>" --now`, `tessr relink <id> <path> --now`, `tessr adopt <path>` and `tessr ledger restore <id> --now` each exit
0, and the remote's Ledger records the act once, in the commit `a` pushed. Where the head read back is `b`'s commit
built on the parent of `a`'s, `a`'s push is a loss, as AC-10 states.

## AC-495 — A file name Tessera renders from a title holds a title field of at most 60 characters, cut between words

Under `file_name = "{PREFIX}-{n:03}-{title}.md"` and the `ascii` slug policy, `tessr mint adr "<title>"` writes:

- for a title whose slug holds exactly 60 characters, the slug whole;
- for "The consistency review: a model reads a knowledge change against a packet the engine computes",
  `ADR-001-the-consistency-review-a-model-reads-a-knowledge-change.md`: 55 characters, the next word making 63;
- for a slug whose 61st character is `-`, its first 60 characters;
- for a title whose first word holds 70 letters, that word's first 60;
- for a title whose first word holds 70 digits, `h` and its first 59 digits.

Under the `unicode` policy, a title of 70 CJK letters with no space gives its first 60. In each case the Entry file's
heading holds the whole title, the Ledger row's locator is the path written, `tessr check` exits 0 and `tessr brief
ADR-1` resolves. Two mints of one title longer than the cap write two files that differ by their number alone. A draft
whose title is longer than the cap takes the cut name when it is given its number. A file already in the Registry
whose title field holds 137 characters keeps its name through `tessr mint`, `tessr check` and a `tessr registry move`
to a template that keeps `{title}`.

## AC-496 — tessr find reads one Registry a query: a second Registry, an undeclared key or a path is refused E-FIND-REGISTRY, its next line naming the declared registries

Decided, not built: `tessr find`, proved by the tests of the find read.

The find fixture is a repository with four registries: a directory Registry `adr`, prefix `ADR`, whose shape is closed,
declares the sections `1 Context` and `2 Decision` and an optional `Status` field, an `enum` of `proposed`, `accepted`
and `superseded`; a File registry `rulings` of heading rows, whose shape declares a `Date` field of kind `date` and an
`Informs` field that cites `adr` and `rulings`; a File registry `glossary` of table rows; and a directory Registry
`notes` that declares no shape and whose documents have no title. On it:

- `tessr find adr` and `tessr find ADR` print the same answer, and each exits 0;
- `tessr find` with no Registry and no `--plan`, `tessr find adr,rulings`, `tessr find decisions`, `tessr find
  docs/adr` and `tessr find src cache` each exit 1 with `E-FIND-REGISTRY`, and each `next:` names the four registries
  by key and prefix; the last two also say that grep searches code and undeclared files;
- `tessr find adr rulings` is no second Registry: it searches `adr` for the word `rulings`;
- no answer holds an Entry of a Registry other than the one named, `--follow` aside;
- `tessr find --plan` exits 0 and lists the four registries, each with its key, prefix, title, declarations and
  count of entries;
- every run leaves the tree, each Ledger's ref and the remote-tracking refs as they were, and starts no fetch.

## AC-497 — Every filter of find is derived from a declaration: a predicate on a field or a value the Entry shape does not declare is refused before any text is read, its next line naming what is declared

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496:

- `tessr find adr --where 'Phase = done'` exits 1 with `E-FIND-FIELD`; its `next:` names `Status` with its kind and
  its three values, and `state` and `superseded-by`;
- `tessr find adr --where 'status = accepted'` exits 1 with `E-FIND-FIELD`, and its `next:` gives the declared
  spelling `Status`;
- `tessr find notes --where 'Status = accepted'` exits 1 with `E-FIND-FIELD`; its `next:` says that `notes` declares
  no field, and names `tessr setup detect notes --shape --plan`;
- `tessr find adr --where 'Status = done'` exits 1 with `E-FIND-VALUE`, its `next:` naming the three values;
- `tessr find adr --where 'Status > accepted'` exits 1 with `E-FIND-OP`, its `next:` naming `=`, `!=` and `in`;
- `tessr find rulings --where 'Date > yesterday'` and `tessr find rulings --where 'Informs cites GLO-1'` each exit 1
  with `E-FIND-VALUE`;
- `tessr find adr --where 'Status'`, `--where '!Status'`, `--where 'state = active'` and `--where 'superseded-by'`
  each exit 0;
- `tessr find adr --where 'Status is accepted'` exits 1 with `E-FIND-WHERE`, its `next:` naming the three forms;
- `tessr find adr --section 7` exits 1 with `E-FIND-SECTION`, its `next:` naming `1 Context` and `2 Decision`; and
  `tessr find adr --section Decision` and `tessr find adr --section 2` print the same answer;
- `tessr find glossary --depth 0` exits 1 with `E-FIND-SECTION`, its `next:` saying that a row is one node;
- each of these refusals is printed with the engine having read no document's text: the test counts the reads of
  blobs, and finds none after the configuration's.

## AC-498 — find refuses what a declaration proves empty, and counts 0 for what the tree leaves empty

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496, whose `adr` counter is 12:

- `tessr find adr --n 400..` exits 0, and the row of `--n` counts 0 entries, 0 parts and 0 passages;
- `tessr find adr --where 'Status = superseded'`, in a tree where no Entry writes that value, exits 0 and counts 0;
- `tessr find adr --where 'Status = done'`, a value the enum does not declare, exits 1 with `E-FIND-VALUE`;
- `tessr find notes --section missing`, under an open shape, exits 0 and counts 0, and `tessr find adr --section 7`,
  under a closed one, exits 1 with `E-FIND-SECTION`;
- `tessr find notes --title cache` exits 0, and the row of `--title` counts every Entry of `notes` as untitled;
- an answer of 0 hits to a query of two words prints a `next` that gives the count of each word and names `--any`.

## AC-499 — Every answer of find lists each written filter with the entries, parts and passages it left; --plan answers those counts and the declarations, and no text

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496:

- the answer of `tessr find adr --n 2..9 --section Decision --where 'Status != superseded' cache --json` holds, in
  `stages`, one row for the Registry and one for each of the four filters, in stage order; each row holds `entries`,
  `parts` and `passages`, no count of a row is greater than the row before it, and `total` equals the last row;
- the Registry's row counts its entries by state; the row of the predicate holds `not_written` and `off_shape`; the
  row of the words holds `any_word` and `per_word`;
- the text form prints the same rows above the hits;
- the test counts entries, parts and passages itself from the fixture's files, and gets each row's numbers;
- `tessr find adr --plan --json` holds `declared` and no `hits`: the file-name template, the two sections with
  `closed`, the field `Status` with its kind and values, and `state` and `superseded-by`; its bytes hold no line of
  a document's text;
- `tessr find adr --section Decision cache --plan` prints the rows of the same query without `--plan`, and no text;
- the `declared` of a plan equals what `kinds` answers for that Registry.

## AC-500 — A field value in find is the value check judges; a field not written satisfies !=, !~ and the not-written form alone, and its row counts the parts that do not write it

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496, where `ADR-1` writes `**Status:** accepted`, `ADR-2` writes
`**Status:** superseded`, `ADR-3` writes no `Status` line and `ADR-4` writes `**Status:** done`:

- `tessr find adr --where 'Status = accepted' --depth 0 --list` lists `ADR-1` alone;
- `tessr find adr --where 'Status != superseded' --depth 0 --list` lists `ADR-1`, `ADR-3` and `ADR-4`, and its row
  counts 1 part not written and 1 off shape;
- `tessr find adr --where '!Status' --depth 0 --list` lists `ADR-3` alone, and `--where 'Status'` lists the three
  others;
- `tessr find adr --where 'Status in accepted,superseded' --depth 0 --list` lists `ADR-1` and `ADR-2`;
- a hit of `ADR-4` holds `fields.Status` with the value `done` and `off_shape` true, and `tessr check` refuses
  `ADR-4` with `E-SHAPE-FIELD` for the same value;
- for every Entry of `rulings`, the `Date` a hit carries is the value `tessr check --propose` judges for that row: a
  value wrapped onto a second line, and one ending in a full stop, are read as `check` reads them;
- `tessr find rulings --where 'Date >= 2026-01-01'` keeps no Entry whose `Date` is no date, and its row counts it
  off shape;
- `tessr find rulings --where 'Informs cites ADR-2'` keeps a ruling whose `Informs` holds `ADR-2.1`, and none whose
  `Informs` writes `ADR-2` in a code span;
- `tessr find rulings --where 'Informs !~ adr'` keeps a ruling that writes no `Informs`.

## AC-501 — Every byte of an Entry belongs to exactly one part, and a hit of find names the deepest addressed node that holds its passage, with its kind, depth, state, successor and declared field values

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496:

- for every Entry of `adr` and of `rulings`, the parts `tessr find <registry> --n <number> --order address --json`
  answers, page after page, are the Entry and each node `tessr resolve` answers under it, each once; the byte
  ranges of their own text do not overlap, and together they cover the Entry's bytes;
- a passage that stands under a heading of depth 2 is answered with that heading's Address, never its parent's, and
  a passage of the lead with the Entry's;
- a hit holds `address`, `entry`, `kind`, `depth`, `state`, `superseded_by`, `fields`, `section`, `path` and
  `lines`; `kind` is `entry`, `heading` or `item`, and for a section it is the kind `tessr resolve` answers for that
  Address; `depth` is 0 for the Entry and 1 for its direct children;
- `tessr brief <address>` of a hit's Address resolves, and the lines `path` and `lines` name hold the hit's text;
- a hit of a retired Entry holds the state `retired` and, where the Ledger records one, its successor's Address;
- `--kind item` keeps list items alone, `--depth 0` the entries' own parts alone, and `--heading '^Decision'` each
  heading so titled with everything under it;
- a passage is a run of non-blank lines inside one part, a run over 4 000 characters split at line ends: the test
  splits the fixture's text itself, and gets each hit's lines.

## AC-502 — The answer of find is a function of the tree, the configuration, the Ledger view, the query and the caps; a filter removes hits and never reorders them

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496:

- two clones at one coordinate print the same bytes for every query of this criterion, in text and in JSON, and a
  query run twice in one clone prints the same bytes;
- the answer changes with none of: the clock, the locale, the environment's hash seed, the order in which git lists
  the files;
- with no word, hits stand in Address order: the Registry's numbers ascending, then the document's bytes;
- with words, hits stand by the count of the query's words each holds, then by the passage score, then in Address
  order; the test computes the score itself, in integers, from the passages of every declared document of the tree
  and each passage's terms, and gets the answer's order;
- a filter removes hits and reorders none: for `tessr find adr cache ledger --max-results 100` and the same query
  with `--n 2..9`, with `--section Decision` and with `--where 'Status != superseded'`, the hits of the narrower
  answer are a subsequence of the wider one's;
- `--order address` with words prints the same hits in Address order, and `--order rank` with no word exits 1 with
  `E-FIND-ORDER`;
- a retired Entry is a hit unless a predicate on `state` leaves it out: no filter the caller did not write removes
  a hit.

## AC-503 — A pattern outside the dialect of find is refused E-FIND-PATTERN; matching takes time linear in the text; the engine and the reader accept the same patterns and match the same lines

Decided, not built: `tessr find`, proved by the tests of the find read and by the contract suite of the reader.

- Each of these is refused `E-FIND-PATTERN`, by `tessr find` and by the reader's `find`, as `--title`, `--heading`,
  `--regex` and the value of `~`: a back-reference `(a)\1`; a look-ahead `a(?=b)`; a named group; an inline flag
  `(?i)a`; a lazy quantifier `a+?`; a repeat over 255, `a{256}`; a class holding a byte outside ASCII; an
  unbalanced group; and a pattern whose expanded size passes 4 096, `(\w{255}){17}`. `(\w{255}){16}`, whose
  expanded size is 4 080, is accepted.
- A pattern or a word with no upper-case ASCII letter ignores ASCII case, and `\W` alone does not make a pattern
  exact; one with an upper-case letter is exact.
- `.` matches no line feed; `^` and `$` match at the ends of each line; a pattern is searched, never anchored.
- Matching `(a|a)*b` and `(a*)*b` against a line of 100 000 `a` answers within the time of ten plain scans of that
  line, on the engine and on the reader: the test counts the steps of the matcher, which stay under the line's
  bytes times the pattern's expanded size.
- Over a table of patterns and lines kept with the contract suite, which holds each construct of the dialect and
  each refusal above, the engine and the reader accept the same patterns and match the same lines.

## AC-504 — find is bounded: results, bytes a hit, bytes an answer, passages an Entry in rank order, each cut a Truncation record

Decided, not built: `tessr find`, proved by the tests of the find read.

On the find fixture of AC-496, grown so that the word `cache` stands in 150 passages of `adr`, 20 of them
in `ADR-5`:

- `tessr find adr cache` shows 12 hits, and `--list` 100; `--max-results 101` exits 1 with `E-FIND-RANGE`, its
  `next:` naming 100;
- no hit's text passes 1 500 bytes; a longer passage is cut to whole lines that hold its first matching line, and
  its hit says `cut`;
- the hits' text in one answer does not pass 12 000 bytes, or the value of `--max-bytes`;
- in rank order no more than 3 passages of `ADR-5` enter the list, and `bounds.truncated` holds a record for that
  cap whose `next` names `--n 5 --order address`; under `--order address` all 20 are reached, page after page;
- every answer that leaves a hit out holds a Truncation record with `field` `hits`, `total`, `offset`, `returned`
  and `next_offset`; reading on with `--offset <next_offset>` until `next_offset` is `null` returns every hit once
  and in order, and an answer that left nothing out holds an empty `truncated`;
- through the MCP door the same query is bounded by the door's own bounds as well.

## AC-505 — The graph answer and the Knowledge base file carry the declarations of each Registry and the field values of each root; a Registry key the view shows nothing of is cut from every cites list

Decided, not built: the graph answer and the Knowledge base file carry what `find` reads, proved by the tests of the
graph read and of the exporter.

- In the answer of `tessr system graph --json` on the find fixture of AC-496, each item of `kinds` holds
  `declared`: for `adr`, its file-name template, `closed`, its two sections each with `label`, `title` and
  `required`, and the field `Status` with its `value`, `values` and `required`; for `rulings`, the field `Informs`
  with `cites` naming `adr` and `rulings`. The answer's `format` is unchanged.
- Each root node holds `fields`, one item for each line of a declared field in its text, with `node`, `name`,
  `value`, `within` and `fits`; `value` is the value `tessr check` judges for that line, and the bytes `within`
  names in the root's text hold it; a root of a Registry that declares no field holds an empty list.
- The MCP door's `kinds` tool answers the same `declared`.
- A Knowledge base file exported from that answer holds the same `declared` in its manifest's `registries`, and the
  same `fields` on each shown root's line, `within` recomputed in the view's text.
- Under a view that shows `rulings` and nothing of `adr`, the file's bytes hold `Informs` with `cites` naming
  `rulings` alone, and the key `adr` stands nowhere in the manifest.
- Under a view that withholds the section holding a field's line, or redacts a Citation inside its value, that
  root's line lists no item for the field.
- Two exports of equal inputs hold the same bytes in every member.

## AC-506 — Over a view that shows everything, the find of the reader equals the find of the engine after the stated projection; over any other, no count, weight or predicate reads a byte the view withholds

Decided, not built: `find` over a Knowledge base file, proved by the contract suite of the reader.

- Over a file of a view that shows everything, exported from the find fixture of AC-496, the reader's
  `find` answers every query of AC-497 to AC-504 and of AC-511 as `tessr find`
  does at the same commit and Ledger view, refusals included, after the projection AC-333 states.
- Over a view that withholds `ADR-2` and one section of `ADR-3`:
  - no hit, no followed part and no `reached` names `ADR-2` or the withheld section;
  - every row of `stages` counts the shown entries, parts and passages alone, and equals the count the test makes
    from the file's own text;
  - `--n 2` counts 0, as it does for a number never allocated, and the two answers differ by the argument alone;
  - the score is computed from the passages the file serves: an export of the same view from a tree where the
    withheld text is twice as long gives the same order;
  - a predicate on a field whose line the view withholds treats the field as not written;
  - `--follow both` walks no Citation of which the view withholds an end, and the `follow` record counts none.
- The reader opens no file but its Knowledge base and starts no process.

## AC-507 — The MCP door and the reader serve find with the inputs, the description and the answer shape of the command

Decided, not built: the `find` tool, proved by the tests of the MCP door and by the contract suite of the reader.

- `tools/list` of `tessr system mcp` and of the reader each list `find` after `kinds`, annotated read-only,
  idempotent, not destructive and not open-world, with one `description` and one `inputSchema`, byte for byte the
  same on both.
- The schema's properties are `registry`, `n`, `title`, `section`, `heading`, `depth`, `kind`, `where`, `words`,
  `regex`, `any`, `follow`, `plan`, `list`, `order`, `offset` and `max_results`, with `tree` where the door takes
  it; `words` takes an array of strings or one string, and `"cache ledger"` answers as `["cache", "ledger"]` does.
- The description says, in this order: one Registry a call; the four stages; to call it first with `plan` and no
  Registry; that an undeclared field or value is refused with the declared ones; what a hit carries; `follow`; and
  that code and undeclared files are searched with grep.
- A call answers the canonical JSON `tessr find --json` prints for the same query, as one text item; a refusal is a
  tool result with `isError: true` that carries the code and the `next:` line.
- A `where` item is the command's predicate string, and each predicate of AC-497 is accepted or refused
  as the command does.
- The door sends one request to `POST /v1/find` for each call, and the endpoint refuses a door other than the
  command line and the MCP door.

## AC-508 — A field declared inherit may open the lead of any heading section; the value of a part is that of its nearest enclosing node, then the declared default

Decided, not built: the shape keys `inherit` and `default`, proved by the tests of the Entry shape.

Under a shape of `adr` that declares `Build`, an `enum` of `decided` and `built`, with `required = false`, `default =
"built"` and `inherit = true`, where `ADR-1` writes `**Build:** decided` in the lead of its section 2 and `**Build:**
built` in the lead of 2.1, and `ADR-2` writes no line:

- the value of `ADR-1.2` is `decided`, of `ADR-1.2.1` `built`, of `ADR-1.2.2` `decided`, read from `ADR-1.2`, and of
  `ADR-1`, `ADR-1.1` and every node of `ADR-2` `built`, by the default;
- `tessr check` exits 0; with `**Build:** partial` in a section's lead it refuses that line `E-SHAPE-FIELD`, naming
  the two values; with the line twice in one lead it refuses the second; a `**Build:**` line inside a list item is
  ordinary text;
- `tessr mint adr "<title>"` writes no `Build` line;
- a field declared without `inherit` and written under a heading is ordinary text, as before;
- `default` on a required field, on a field of another kind, or holding a value outside `values`, and `inherit`
  holding anything but `true` or `false`, are each refused `E-CONFIG-SCHEMA` at the key;
- `tessr setup detect --shape` proposes neither key;
- `tessr check --propose` and `tessr find` read the same value for every node above.

## AC-509 — The decision records and criteria of Tessera state their build state in the field Build; no document of either holds the prose mark outside a code span, and no test reads it

Decided, not built: build state as the declared field `Build`, proved by tests of this repository's own suite.

- The configuration declares `Build` on the shapes of `adr` and of `acceptance`: an `enum` of `decided` and `built`,
  not required, with `default = "built"` and `inherit = true`.
- No document of `docs/adr` or of `docs/acceptance-criteria.md` holds `not built` outside a code span.
- No file under `tests` or `tools` holds the prose mark as a string a test compares with a document's text.
- A criterion whose `Build` is `decided` and that a test names fails the suite, and so does a criterion whose
  `Build` is `built` and that no test names, the criteria that are documents aside; the suite reads the values from
  `tessr find acceptance --where 'Build = decided' --json`.
- `tessr check --tree default` exits 0.

## AC-510 — A decision part marked decided whose every citing criterion is built fails the suite of Tessera

Decided, not built: the stale mark on a decision, proved by a test of this repository's own suite.

The suite reads the parts of `adr` whose `Build` is `decided` from `tessr find`, and for each the criteria that cite
it or a section under it from `tessr brief`. It fails, naming the part, when a part marked `decided` has at least
one citing criterion and every citing criterion's `Build` is `built`. A part that no criterion cites does not fail
it. On a copy of the tree where the last `decided` criterion of one part is set to `built`, the test fails and
names that part; with the part's own line set to `built`, it passes.

## AC-511 — The follow option of find adds, after the hits, the parts one Citation away from them, each with how it was reached, under caps of its own

Decided, not built: `tessr find --follow`, proved by the tests of the find read.

On the find fixture of AC-496, where `RUL-3.2` cites `ADR-2`, `ADR-4.2` cites `RUL-3`, `RUL-3` cites
`RUL-3.1`, a link in `ADR-5` names the file of `ADR-2`, `ADR-6` writes a declared name, and `ADR-7` cites an Address
of a foreign scope:

- an answer without `--follow` holds neither `follow` nor `followed`; with `--follow`, its `stages`, `total` and
  `hits` are the same bytes as without it;
- `tessr find rulings --n 3 --follow cites --json` holds in `followed` the part `ADR-2`, with `reached` holding
  `cites ADR-2`, and shows its opening passage; it does not hold `RUL-3.1`, an edge inside one Entry;
- `--follow citers` holds the part `ADR-4.2`, with `reached` holding `cited by RUL-3`, and shows the passage that
  holds the Citation; `--follow both` holds the cited parts before the citing ones;
- a query whose hit is `ADR-2` reaches `ADR-5` through the link under `--follow citers`;
- a query whose hit is `ADR-6` follows no Citation of a name, and one whose hit is `ADR-7` follows no foreign
  Citation; the same Citation written local is followed;
- a followed part holds a hit's fields less `n` and `matched`, with the declared fields of its own Registry, and no
  filter of the query is applied to it;
- a part that is already a hit is not in `followed`, and `follow.already_hits` counts it; a part reached from two
  hits stands once, with both ways in `reached`;
- with 3 hits that each cite 10 parts and `--max-results 12`, `followed` holds 4 parts of each hit, one of each
  hit in turn, and a Truncation record with `field` `followed`, `total` 30, `returned` 12 and a `next`;
- the text of `followed` does not pass `--max-bytes`, counted apart from the hits' text;
- `--follow sideways` exits 1 with `E-FIND-FOLLOW`, its `next:` naming `cites`, `citers` and `both`; `--plan
  --follow both` prints the plan and follows nothing;
- two runs print the same bytes.
