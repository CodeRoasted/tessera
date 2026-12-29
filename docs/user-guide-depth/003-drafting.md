# UGD-3 — Drafting: provisional ids and the Moves file

In depth for UG-3: the form of a Provisional id, what `tessr sync` grants, rewrites and refuses, the lines of
`.tessera/moves` and their order, the generation of a drafted act, and every case of `E-DRAFT-CONFLICT`.

## 1. When you draft

A draft is an Entry written under a Provisional id, before its number is granted. You draft in three cases.

Offline, you must draft. When the declared remote is unreachable, `tessr mint` refuses:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p .tessera docs/decisions docs/tasks
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n:03}-{title}.md"' '' '[registries.tasks]' 'prefix = "TK"' 'title = "Tasks"' 'counter_start = 1' '' '[registries.tasks.storage]' 'kind = "directory"' 'path = "docs/tasks"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-001-use-postgres.md
git add . && git commit -q -m "Use Postgres" && git push -q origin main
git switch -q -c cache
git remote set-url origin /srv/git/acme.git
-->
<!-- replay: in acme -->

```
$ tessr mint decisions "Cache with Redis"  # exits 2
tessr: error[E-ALLOC-REMOTE]: origin: fetching the counter refs failed; expected a reachable remote that accepts refs/tessera/*, found fatal: '/srv/git/acme.git' does not appear to be a git repository | fatal: Could not read from remote repository. | Please make sure you have the correct access rights | and the repository exists.
  next: if this clone should reach the remote: git ls-remote origin; if you work offline: run the command again with --provisional
```

To refactor, you draft by choice. With the remote reachable, `--provisional` writes entries you can cite and rework
without spending a number. A draft you delete leaves no gap.

To have a whole branch reviewed before it touches anything shared, `tessr draft start` drafts every act of it: a
mint, an adoption, a name, an ending (section 9, and UG-3.1 for the route).

In Local mode you never need a draft, since your clone's Ledger always grants a number (UG-17.4). `--provisional`
works there the same way.

### 1.1. Drafting a new repository

Land your configuration on the Default branch, then draft on a branch: drafts, `tessr check` and the commit hook need no
Ledger. To sync, start the ledgers with `tessr init` and a `y` (UG-1.2). That grants no number, but records each
Registry's prefix for good, so declare only the registries you keep. Choose the order in the Moves file, and sync: the
first number of each Registry is its `counter_start`.

## 2. A Provisional id

<!-- replay
git remote set-url origin ../acme.git
-->

```
$ tessr mint decisions "Cache with Redis" --provisional
DEC-draft-2b3cca-1	docs/decisions/DEC-draft-2b3cca-1.md	(provisional)
```

- A Provisional id is `<PREFIX>-draft-<clone6>-<k>`: the first 6 hex digits of the clone id, then a sequence that
  counts this clone's provisional mints across all its registries. Two clones never write the same one, and none can
  be mistaken for a final id.
- Its file is named after it, whatever the template. A File registry's row carries it where the id is written.
- A draft takes no number until `tessr sync` or `tessr draft stop` grants it one. `tessr mint` grants only its own
  number, whatever drafts are waiting.
- A draft mint writes nothing on the remote. It reads the ledgers, so a Ledger that moved backwards still refuses it.
  It creates no Ledger: drafting leaves the remote as it was until you sync.

You can cite a Provisional id while you draft, and commit your drafts on any branch but the default one.

`tessr check --tree worktree` resolves a Provisional id while a draft of your working tree states it.

On a branch other than the default, `tessr check --tree staged` and the commit hook count your drafts in one notice
and let the commit through. The stamp is left out, because the draft's file name differs from clone to clone:

<!-- replay
draft=$(basename docs/decisions/DEC-draft-*.md .md)
printf '# DEC-1 — Use Postgres\n\nSee %s for the read cache.\n' "$draft" > docs/decisions/DEC-001-use-postgres.md
git add .
-->

```
$ tessr check --tree staged 2>&1 | grep -v '^stamp:'
✓ 0 findings
tessr: notice[draft]: branch cache holds 1 draft; a draft lands only through tessr sync
  next: tessr sync --plan
$ git commit -m "Draft the cache decision"
```

On the Default branch, with `HEAD` detached, and in a check of a commit, as CI runs on a pull request, a Provisional
id is refused until you sync:

```
$ tessr check --tree HEAD 2>&1 | grep -m 1 -A 1 E-CITE-PROVISIONAL
tessr: error[E-CITE-PROVISIONAL]: docs/decisions/DEC-001-use-postgres.md:3:5: DEC-draft-2b3cca-1 is a provisional id, final once synced: cite the final id tessr sync prints; expected a final id, found DEC-draft-2b3cca-1.
  next: tessr sync
```

## 3. What `tessr sync` does to your drafts

`tessr sync` gives your drafts their final numbers:

1. It fetches what `tessr system fetch` fetches, and prints the same lines (`tessr help system fetch`).
2. It reads the configuration from the Default branch as just fetched.
3. It grants each draft your working tree states the next number of its Registry.
4. It renames the draft's file to the template's rendering, and rewrites its id line, every Citation of it (an id
   written in your text, UG-8.1) and every markdown link to its file.

Here another clone landed `TK-1` meanwhile:

<!-- replay
git clone -q ../acme.git ../other
cd ../other
tessr mint tasks "Load test" > /dev/null
git add . && git commit -q -m "Load test" && git push -q origin main
-->

```
$ tessr sync
fetched from origin: default branch main b0e0fbd35400..8b39aa85ac22
  decisions  ledger unchanged
  tasks      ledger b8f7dbadadb1..25a05b83aed3
configuration: default branch at 8b39aa85ac22
granted DEC-draft-2b3cca-1 -> DEC-2 docs/decisions/DEC-002-cache-with-redis.md
  rewritten in docs/decisions/DEC-001-use-postgres.md
next: git add docs/decisions/DEC-001-use-postgres.md docs/decisions/DEC-002-cache-with-redis.md docs/decisions/DEC-draft-2b3cca-1.md && git commit -m "Record what tessr sync wrote" -- docs/decisions/DEC-001-use-postgres.md docs/decisions/DEC-002-cache-with-redis.md docs/decisions/DEC-draft-2b3cca-1.md; land that commit on main (merge or pull request)
```

The fetch line shows each Ledger as the fetch found it, before the grant: `decisions` reads `unchanged`, and the
grant then moves it. In Local mode there is nothing to fetch, and `tessr sync` prints its own lines alone. A fetch
that fails stops the sync before it grants anything, with the refusal `tessr system fetch` gives, exit 2.

Sync prints `rewritten in <file>` for each file it rewrote. When the Registry's shape declares a `granted` field,
sync also writes the grant day on the draft's empty field line, `**<Name>:** YYYY-MM-DD`, and prints
`wrote <Name>: <day> in <path>` (UGD-14).

Review the rewrites, then commit. `tessr sync` stages nothing.

Sync also records the drafted acts your Default branch's Moves file holds, a retirement, a release or a restore, in
the order of their lines. It prints `recorded <line> in <registry>` for each. It deletes each line it recorded from
your working tree's Moves file, and prints `deleted drafted line <line> (recorded)`. Commit that deletion (section 8).

Whenever sync wrote a file, its last line is a `next:` that commits every path it wrote, with
`-m "Record what tessr sync wrote"`, and lands the commit, as the `next:` of `tessr fix` names every file it wrote. A
written file
is a draft renamed, a Citation or a link rewritten, or `.tessera/moves` with a line deleted or a relink line appended
(UGD-9). Where a rewrite follows a change of yours that no commit holds, such as a section you renamed in place, the
`next:` stages the files and names your change: `git add README.md; commit that with your change to
docs/adr/ADR-1-one.md`. Commit the two together. Alone, either one leaves a Citation that resolves to nothing.

When sync has nothing to grant, rewrite or record, it prints `nothing to sync` after its fetch lines.

## 4. The plan, the digest and the JSON

### 4.1. `tessr sync --plan`

`tessr sync --plan` reads the remote's Default branch and ledgers and moves no ref: no fetched ref, no
remote-tracking ref, no High-water mark and no `FETCH_HEAD`. It writes no file, no index, no Ledger and no branch.

Its first line, `read from origin (not fetched)`, stands where `tessr sync` prints its fetch line. It then lists, in
this order:

1. each grant in the order sync would make it, with the final id it would get against the heads it read, then each
   drafted adoption that a clone validated before, `already granted: <id> <path>`;
2. every Citation and link it would rewrite;
3. each drafted name it would bind, `would bind "<name>" to <id>`, and in a tree that drafts, before them, the
   successor of each drafted rename;
4. each drafted act it would record;
5. the ledger heads it read;
6. a digest of the plan and of those heads.

The plan also adds the numbers the Default branch states above the ledgers with no grant, and the adoption that
claims them (`tessr explain UC-4.7`). A Ledger head on the remote behind your clone's High-water mark is refused as
`tessr sync` refuses it.

<!-- replay
cd ..
git init -q --bare -b main fresh.git
mkdir fresh && cd fresh && git init -q -b main
mkdir -p .tessera docs/decisions docs/tasks
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "fresh"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n:03}-{title}.md"' '' '[registries.tasks]' 'prefix = "TK"' 'title = "Tasks"' 'counter_start = 1' '' '[registries.tasks.storage]' 'kind = "directory"' 'path = "docs/tasks"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../fresh.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git switch -q -c foundations
tessr mint decisions "Scratch" --provisional > /dev/null
rm docs/decisions/DEC-draft-*.md
tessr mint decisions "Foundations" --provisional > /dev/null
draft=$(basename docs/decisions/DEC-draft-*.md .md)
printf '# Use Postgres\n\nStore jobs in Postgres.\n\n## Context\n\nSee [Foundations](%s.md).\n' "$draft" > docs/decisions/use-postgres.md
printf '# DEC-9 — Caching\n\nCache reads.\n' > docs/decisions/DEC-009-caching.md
printf '# Plan\n\nSee %s first.\n' "$draft" > docs/plan.md
printf 'draft\t%s\nadopt\tdocs/decisions/use-postgres.md\nadopt\tdocs/decisions/DEC-009-caching.md\n' "$draft" > .tessera/moves
-->
<!-- replay: in fresh -->

```
$ tessr sync --plan
read from origin (not fetched): default branch main unchanged
  decisions  ledger unchanged
  tasks      ledger unchanged
configuration: default branch at 87a8d8d3d640
would grant DEC-draft-d92d8a-2 -> DEC-1 docs/decisions/DEC-001-foundations.md
would grant adopt docs/decisions/use-postgres.md -> DEC-2 docs/decisions/use-postgres.md
would grant adopt docs/decisions/DEC-009-caching.md -> DEC-9 docs/decisions/DEC-009-caching.md
would leave DEC-3 to DEC-8 ungranted (a stated number skips them)
would rewrite DEC-draft-d92d8a-2 -> DEC-1 docs/plan.md:3:5
would rewrite link DEC-draft-d92d8a-2.md -> DEC-001-foundations.md docs/decisions/use-postgres.md:7:5
decisions: computed against ledger d3cfdc5bdef53d58cf312cdfd2848029612f2f36
digest d1fb383192137d66
```

A file whose name states a number keeps it, so the counter may jump past numbers no grant takes. They are never
granted, and the plan says so before you sync: one `would leave … ungranted` line per run of them, named with the
prefix the grants use. `tessr sync` then grants the numbers the Ledger gives at that moment, and prints each grant it
makes. When another clone has minted meanwhile, those numbers differ from the plan's.

A `next:` that asks you to refresh your clone's view of the ledgers names `tessr system fetch`, never `tessr sync`. A
`next:` that previews a grant, as the draft notice's, names `tessr sync --plan`.

### 4.2. `tessr sync --digest <digest>`

`tessr sync --digest <digest>` applies the plan of that digest alone. When a Ledger, your Default branch or your
working tree moved since, it is refused `E-SYNC-MOVED`, exit 1, and no ref and no file moves. Without `--digest`,
sync applies the plan as it then is.

### 4.3. `--json`

`tessr sync --json` and `tessr sync --plan --json` add two fields to their answer, which UGD-21 gives whole:

- `fetch`, the object `tessr system fetch --json` answers, without its `configuration`. It is `null` in Local mode,
  and carries `"read": true` under `--plan`, which read the refs and moved none.
- `configuration`, the configuration sync read after the fetch.

## 5. The order of the grants: the Moves file

You choose the order in the Moves file, `.tessera/moves`, which you commit with your drafts. Within a Registry, sync
grants first what its lines list, in their order.

| Line | What it lists |
|---|---|
| `draft<TAB><Provisional id>` | a draft |
| `draft<TAB><Provisional id><TAB><path>` | a file or a row you want numbered with the drafts, as `tessr adopt --provisional` writes it. Its id is recorded in the `map` (section 9) |
| `adopt<TAB><path>` or `adopt<TAB><path>#<key>` | a file or a row, in a line you write by hand |

The drafts no line lists come after, by their clone part, then by `k`. Sync handles registries in the order of their
keys. Sync deletes the lines it consumes, and the file when no byte of it is left.

<!-- replay: shows cat .tessera/moves -->

```
$ cat .tessera/moves
draft	DEC-draft-d92d8a-2
adopt	docs/decisions/use-postgres.md
adopt	docs/decisions/DEC-009-caching.md
```

## 6. Other rules of a draft

To have a file or a row numbered later, run `tessr adopt --provisional <path>[#<key>]`. It writes the line
`draft<TAB><Provisional id><TAB><path>`, and grants nothing. `tessr sync` adopts it in its turn and records the id in
the `map`. A file another clone adopted at that path meanwhile is then `E-DRAFT-CONFLICT`, and is never read as its
Entry (section 9). A row keyed by its text carries no id, so `tessr mint --provisional` writes such a row together
with its `draft` line.

A draft is granted once. The Ledger records each pair, Provisional id to final id. A draft committed on a branch and
synced from another clone, or synced again, keeps the number it was first granted. So it does after you retitle it, or
move a file you drafted for adoption, in a commit of that branch.

Two clones can write one Provisional id for two documents: a clone put back from a backup counts again, and machines
started from one image that holds a clone share its id. Tessera compares the title of the draft, or the path of a
drafted adoption, with the one the number was given under, and gives another one a new number. Two drafts under one id
and one title, or one path, are read as one.

Sync skips a draft your checked-out branch does not hold, and nothing waits for it. Run `tessr sync` on the branch
that holds it.

Once a Provisional id is synced, every tree that still cites it gets `E-CITE-STALE`, with the rewrite to its final id. A
draft file still named after it gets `E-CITE-STALE` too, with `next: tessr sync`, which renames it. Where two documents
had that id, the finding names both numbers with their titles, and you choose: no command rewrites it.

A Provisional id is written in the Registry's declared prefix. One written in a Former prefix is refused
`E-CITE-STALE` like any token in a Former prefix. Its rewrite is the same draft in the declared prefix, or its final
id once synced. `tessr sync` makes that rewrite and every other stale one that offers a single rewrite.

`tessr sync` also rewrites every Citation of a section that moved, the moves `tessr fix renumber` writes into the
Moves file included (`tessr help fix renumber`). It prints one line for each, after the drafts' lines:
`rewrote stale <from> -> <to> at <path>:<line>:<column>`. A move `tessr fix renumber` wrote into a draft, its target
written with the draft's Provisional id, needs nothing more: its line stays valid once the draft is granted.

A row is a draft only while it carries its Provisional id, or while a `draft` or an `adopt` line names it. A row
whose Provisional id you deleted is no draft: `tessr sync` passes it by, and `tessr check` reports it as any
unregistered row.

## 7. When `tessr sync` refuses to grant

`tessr sync` grants each Registry whole, or not at all, so the order you chose is never broken. It checks everything
it can before it grants, builds the commit of every Registry it grants in, and pushes them all in one push. Each
Registry then lands or not on its own: one whose race is lost is built again on the Ledger as it now stands, and
pushed again with the others that lost.

| Cause | Code | What is granted |
|---|---|---|
| a draft file, named after its Provisional id, no longer carries it on its first line | `E-SYNC-CONFLICT` | nothing, in any Registry |
| `tessr sync --digest` after its plan changed: a Ledger, your Default branch or your working tree moved | `E-SYNC-MOVED` | nothing, in any Registry |
| a file to rewrite has a git conversion that changes more than its line endings | `E-REWRITE-FILTER` | nothing, in any Registry |
| a line the branch's landing needs (UGD-8.3.4) gives a section another target Address than a line of the Moves file, or the same one in another Entry under another title, unless the line is a `section` line of a Citation that the run rewrites (ADR-6.2) | `E-MOVES-CONFLICT` | nothing, in any Registry |
| another file holds a final path, the template's rendering of a number the Registry's grant would give | `E-SYNC-CONFLICT` | before the push, nothing, in any Registry; once a lost race made the Registry build again, the registries that landed |
| a final path holds a component over 255 bytes | `E-MINT-TITLE` | before the push, nothing, in any Registry; once a lost race made the Registry build again, the registries that landed |
| the remote refuses a Ledger, the race is lost until the retry budget has passed and eight attempts have lost, or a Ledger moved backwards | `E-ALLOC-*` | the registries that landed |
| the remote is unreachable before the push | `E-ALLOC-REMOTE` | nothing, in any Registry |

A refusal that comes after a push ends with what landed and what did not: `; already landed: adr (DEC-4); not
landed: tasks`. The registries that landed keep their numbers, and their files are written, except after a Ledger
that moved backwards or a read of the remote that failed: then no file is written, since the next sync writes them.

Fix the cause, then run `tessr sync` again. It grants only what did not land: a draft whose number a Ledger
records is renamed to that number and granted no other. A write can also fail after a Registry's numbers are
granted, by a full disk, another file system error or a file that appeared at a final path meanwhile:
`E-SYNC-CONFLICT`. Those numbers stay its drafts' the same way. `tessr sync` deletes a Registry's draft files last, so
each document is whole in its draft file or its final file. A final file may then stand beside its draft: leave both,
and run the same command again, which finishes the file and deletes the draft. If you edit either one first, it refuses
`E-SYNC-CONFLICT` rather than choose between them.

A drafted line the Ledger contradicts, `E-DRAFT-CONFLICT`, does not refuse the sync, which exits 0 (section 10).

- A drafted adoption whose file another clone adopted meanwhile is granted nothing, and every other draft is granted.
- A drafted act the Ledger contradicts keeps every drafted act of its Registry unrecorded. `tessr sync --plan` names
  it, `would record nothing in its registry: E-DRAFT-CONFLICT at .tessera/moves:<line>:1: …`, and `tessr sync` names
  it the same way, `recorded nothing in its registry: …`.
- `tessr check` refuses each, and its `next:` says what to edit.

## 8. A drafted ending: a line of the Moves file

An act that ends or rebinds what a Citation means is drafted: it writes a line of `.tessera/moves`, and no Ledger. The
line travels with your branch, is reviewed in its diff, and lands with it. Once it is on your Default branch,
`tessr sync` records it in the Ledger, and deletes it. A grant stays immediate: `tessr mint` and `tessr adopt` write
the Ledger at once, as a name's binding does.

| The act | Its line |
|---|---|
| `tessr retire <id>`, with `--by` and `--reason` | `retire<TAB><id><TAB><generation>`, then the successor, then the reason |
| `tessr retire --name "<name>"`, with `--by` | `retire-name<TAB><name><TAB><generation>`, then the successor |
| a release, `--release` | `release-name<TAB><name><TAB><generation>`, one per name |
| `tessr ledger restore` | `restore<TAB><id><TAB><generation>`, or `restore-name<TAB><name><TAB><generation>` |
| `tessr relink` | `relink<TAB><id><TAB><path>` (UG-9.2) |

Here a branch withdraws `DEC-1`. The line is read as made in the tree that holds it, and the commit hook passes:

<!-- replay: in acme -->
<!-- replay
git add -A && git commit -q -m "Record what tessr sync wrote"
git switch -q main && git pull -q origin main && git switch -q -c withdraw
-->

```
$ tessr retire DEC-1 --force
DEC-1	retired
drafted in .tessera/moves (not committed): retire	DEC-1	0
$ git add .tessera
$ tessr check --tree staged
✓ 0 findings
tessr: notice[draft]: branch withdraw holds 1 drafted act, read as made here; tessr sync records it once the branch lands
  next: land the branch, then record it: tessr sync
stamp: staged 8b39aa85ac22, 2 paths differ (ad7e981c2924) · default branch 8b39aa85ac22 · ledgers 12caa40c5fa2
```

- A drafted act is read as made. In every tree that holds the line, the working tree, the staged tree and a commit,
  `tessr check`, `tessr status`, `tessr resolve` and `tessr brief` answer as they will once the Ledger records the
  act. A tree that does not hold it answers as before. Your Default branch's tree is one of those until the branch
  lands.
- The hook counts the drafted acts of a branch that its Default branch does not hold in one `notice[draft]`, and
  passes.
- Deleting the line undoes the act until `tessr sync` records it, since no Ledger ever held it. A branch you abandon
  leaves nothing. When it was the only line and `git status` lists `.tessera/moves` untracked, the act created that
  file and `.tessera/.gitattributes` beside it: delete both.
- `--now` writes the Ledger at once, in one Ledger commit, and writes no line. It first records the lines your
  Default branch holds, as `tessr sync` does, and so does every command that writes a Ledger.
  `tessr ledger restore --now` keeps its key and its digest (UG-9.6).
- A rename binds its successor at once. `tessr retire --name "<old>" --by "<new>"`, with `"<new>"` bound by no Ledger
  row, binds it in one signed Ledger commit, then writes the line that retires `"<old>"`. A name must win its binding
  when it is made.

## 9. Drafting every act

`tessr draft start` writes the line `drafting` at the head of `.tessera/moves`, and from then on every act of the
tree is drafted. `policy.draft = "all"` on your Default branch does the same for every tree (section 9.3). Nothing is
spent, bound or written to a Ledger until you validate the branch. UG-3.1 gives the route, step by step.

The line is read from `HEAD`'s tree too. A tree drafts while the line stands in its Moves file or in `HEAD`'s:

| Your working tree holds the line | `HEAD`'s tree holds it | The tree |
|---|---|---|
| yes | yes | drafts |
| yes | no | drafts, and nothing but that file says so: commit the line, as `tessr draft start`'s `next:` says |
| no | yes | drafts: the deletion is not committed, and `tessr draft start` writes the line back |
| no | no | does not draft by its line |

The commit that deletes the line ends the mode only where its tree holds no draft left to grant. Otherwise it is
refused `E-MOVES-DRAFTING` at `.tessera/moves`, its `next:` `tessr draft start`. `tessr status` prints which state your
tree is in, on its `drafting:` line (UGD-17).

| The act | Its draft |
|---|---|
| `tessr mint <registry> "<title>"` | a draft file or row under a Provisional id, as `--provisional` writes it (section 2) |
| `tessr adopt <path>` | `draft<TAB><Provisional id><TAB><path>` per candidate, `<path>#<key>` for a row, as `adopt --provisional` writes it; an Unregistered file no line names stays an Unregistered file |
| `tessr mint <global> "<name>"`, `tessr adopt <file>#<name>` | the declaring row, and `draft<TAB><Provisional id><TAB><file>#<key>`, the row's Locator |
| an ending | its line, as in section 8 |

### 9.1. What a drafting tree refuses

Until the validation, no command writes a Ledger or a ref of your remote, in Remote mode or in Local mode, whoever
runs it, you or an agent. A command whose own act would is refused `E-DRAFT-SHARED` before it writes anything, the
working tree and the index included (UG-3.2 shows the refusal):

- an act with `--now`;
- `tessr sync --digest`;
- an applied `tessr ledger reset`, `tessr ledger purge` or `tessr setup clear`;
- an applied `tessr setup converge`, or a `tessr init` that would write in a Ledger already started. A missing Ledger
  never stops `tessr init`: the validation starts it (UGD-17.7).

Each plan prints as in any tree. `tessr sync` and `tessr sync --plan` print the validation's plan, which is
`tessr draft stop --plan`'s, and write nothing. A repair that cannot wait runs from a tree that does not draft:
another worktree of your Default branch.

### 9.2. The validation, and the line `drafting`

`tessr draft stop` is the validation, and the one command of a drafting tree that writes the Ledger. It runs
`tessr sync`, then deletes the line `drafting` from `.tessera/moves`, last. A refusal on the way, a remote out of
reach or a conflict, leaves the line, so the tree still drafts, and the same command run again resumes.

`tessr draft stop --digest <digest>` applies the plan of that digest alone, or is refused `E-SYNC-MOVED` when a
Ledger, your Default branch or your working tree moved since. With no line, `tessr draft stop` prints
`drafting: .tessera/moves holds no line "drafting"` and writes nothing.

The validation grants nothing to a tree its own commit would be refused in. `tessr draft stop`, with `--plan`,
`--digest` or neither, and `tessr sync` or `tessr sync --plan` in a tree that drafts, judge the working tree as the
commit hook judges a staged tree: a finding a commit refuses, the unfinished ones included, refuses the command
`E-DRAFT-FINDINGS`, `next: tessr check`, and nothing is granted, bound, recorded or written. The Citations of the
drafts the validation grants, and the line `drafting` it deletes, are not counted.

The validation grants each drafted number and adopts each drafted adoption. It binds each drafted name, and records
the name's Provisional id in the Ledger's `map`. It rewrites the ids (`tessr help draft start`). Your Default branch
refuses a tree that holds a drafted number or name.

The line `drafting` never lands. It is refused `E-MOVES-DRAFTING`, with
`next: stop here, and tell the human the draft is ready for review`, in two kinds of tree:

- a staged tree on your Default branch or with `HEAD` detached;
- every commit tree, the merge a pull request's check judges and your Default branch's own tree included.

In the working tree on your Default branch or with `HEAD` detached, it is an unfinished finding. A line that reached
your Default branch by a fast-forward, which runs no hook, is red there. Every clone on that branch then drafts until
`tessr draft stop` runs there and its commit lands. `tessr draft start` on your Default branch is refused
`E-MOVES-DRAFTING` too.

A branch deleted before any sync leaves every ref of your remote as it was.

### 9.3. Agents, the hook and `policy.draft`

An agent drafting for you runs what you run: Tessera cannot tell you apart. The block `tessr setup agents` writes
tells it to draft unless you told it not to, to run `tessr draft stop --plan` and report what it prints, and never to
run `tessr draft stop` without `--plan`; the red pull request waits for your review (UG-3.2). No `next:` line names the
validation, but the last line of its plan.

The commit hook adopts nothing in a drafting tree, whatever `policy.adopt_on_commit` says, and counts each draft in
its `notice[draft]`. It refuses an Unregistered file no line names, `E-ENTRY-UNREGISTERED`, with
`next: tessr adopt <path>`, which drafts it.

Under `policy.draft = "all"` every tree of every clone drafts, with or without a line: each branch, your Default
branch's checkout and a detached `HEAD`. Everything above holds there, `E-DRAFT-SHARED` naming `policy.draft = "all"
in the configuration of main`, and `tessr draft stop` is the one writer, on your Default branch too, where it records
the endings that landed. At a terminal, it asks before it starts the numbers of a Registry it writes in that has no
Ledger (UGD-17.7). `tessr mint` and `tessr adopt` take no `--now`. The policy is read from your Default branch, never
from your working tree, so it is turned off as it was turned on: by a commit that sets it back to `"endings"`, or
removes it, landed on your Default branch. A repair that needs `--now` or a red button waits for that landing.

### 9.4. A drafted adoption, a drafted name, a drafted rename

A drafted adoption is the file its `draft` line names. Its Provisional id cites that file in your tree, as a draft's
does: `tessr resolve <Provisional id>` prints it. Once the `map` grants the line's id, the file is that Entry's, and
sync deletes the line.

While the `map` does not grant it, and a Ledger row records the file's path, another act adopted, minted or relinked an
Entry there meanwhile. That is `E-DRAFT-CONFLICT` at the file. Its `next:` is to move the file and edit its line, or,
where that Entry is this very file, to delete the line. For a row keyed by its text, change its title and the key in its
line. Your tree never reads the file as that Entry's: every read, `check`, `status`, `resolve` and `brief`, holds that
Entry pending, its document not in your tree. So it stays once you did what the `next:` says, though your earlier commits
held your draft at that place.

A drafted name is the row its `draft` line names. Once the `map` grants the line's id, the row is that Entry's and
sync deletes the line. While it does not, and the Ledger binds one of the row's names, another clone bound it
meanwhile. That is `E-DRAFT-CONFLICT` at the declaring row, whose `next:` is to declare another name, in the row and
in its line. Your tree reads neither the row as that Entry's, nor its names as that Entry's names. A declaring row
that no line names and no Ledger row binds is `E-NAME-UNREGISTERED`, as in any tree.

In a drafting tree, a rename `tessr retire --name "<old>" --by "<new>"`, with `"<new>"` bound by no Ledger row, writes
its line and binds nothing. Every tree that holds the line reads `"<new>"` as that Entry's name, and the validation
binds it, before any other grant of the Global registry. Another clone that bound `"<new>"` meanwhile makes the line
`E-DRAFT-CONFLICT` at its line: name another successor, in the line and in the row.

## 10. The generation of a line

Each line names the generation of its Entry or name it was written against. The generation is the count of the acts
the Ledger recorded on it, retirements, corrections of a successor, releases and restores, with the lines before it
in your tree applied. A first retirement is `0`, and the restore drafted after it in the same tree is `1`.

- A line applies while the Ledger's generation, the lines before it applied, is the line's.
- Below it, a line is inert when an act the Ledger recorded at that generation is the line's: it was recorded, or
  another clone made the same act. A reset that joined histories records each history's act at a generation
  (UGD-18). Two branches that draft one act write one line. `tessr sync` deletes an inert line from your working
  tree's Moves file.
- Any other line is contradicted, `E-DRAFT-CONFLICT`, at its line: another act was recorded at its generation, the
  Entry or name cannot take the act there, its number was never allocated, or its successor was retired meanwhile. The
  message says which. Edit the line or delete it. Above your clone's Ledger view, fetch first: `tessr system fetch`. A
  line whose id is of no declared Registry is `E-MOVES-LINE`.
- Two lines of one Entry or name and one generation the Ledger has not reached, stating two acts, as two merged
  branches can leave them, are each `E-MOVES-CONFLICT`, and neither is read.

## 11. What `tessr sync` records

Sync records your Default branch's lines, in their order, in one Ledger commit per Registry. It records a restore
with no key typed. A line already recorded is inert, so a second sync writes nothing. While a finding of those lines
stands, sync
records nothing in their Registry. `tessr check --tree default` prints the same findings before a sync and after it.

`tessr sync --plan` lists each act it would record and each finding that keeps a Registry's acts back, and ends with
a digest of its plan and of every Ledger head it read (section 4).

Until a sync records a line, the commit that removes it undoes the act. Once recorded, the act is the Ledger's, and
removing the line changes nothing. A revert after that drafts the opposite act: a `restore` line for a retirement, a
`retire` line for a restore.

| Code | When | What to do |
|---|---|---|
| `E-DRAFT-CONFLICT` | a drafted line the Ledger contradicts, at `.tessera/moves:<line>:1`; or a drafted name's row, one of whose names the Ledger binds | edit the line to the act you mean at the Ledger's generation, or delete it; declare another name |
| `E-MOVES-CONFLICT` | two lines give one Entry or name two acts at one generation (`tessr explain E-MOVES-CONFLICT` lists every case) | keep the one line you mean |
| `E-SYNC-MOVED` | `tessr sync --digest` after its plan changed | read the plan again: `tessr sync --plan` |
