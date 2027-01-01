# UGD-9 — Entry states and followed moves

In depth for UG-9: every state of an Entry and the order in which they apply, what `tessr status <registry>` prints,
the exact rule a move is judged by, and how a row of a File registry stays bound. How a Temporary registry ends its
entries is UGD-13's.

## 1. The nine states, and their order

Tessera judges one tree at a time: a commit, the staged content (the git index), or your working tree. That tree is
the Judged tree. The Ledger stores four states: `active`, `retired`, `released` and `removed`. Tessera derives every
other state from the Judged tree, so one Entry can be bound on `main` and pending on your branch.

`tessr status <registry>` prints each Entry with its state in your working tree. Here `DEC-1` was renamed in a commit
of its own, `DEC-3`'s file was deleted, and `DEC-7` was minted on a branch not merged yet. The others are bound, each
at the file its Ledger row records, whatever its name, or retired:

<!-- replay
git init -q --bare -b main states.git
mkdir states && cd states && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "states"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../states.git && git push -q origin main && git remote set-head origin --auto > /dev/null
git branch -q --set-upstream-to=origin/main
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
printf '# DEC-2 — Cache with Redis\n' > docs/decisions/DEC-2-cache-reads.md
tessr adopt docs/decisions/DEC-2-cache-reads.md > /dev/null
tessr mint decisions "API versioning" > /dev/null
printf '# Queue jobs in Postgres\n' > docs/decisions/queue-in-postgres.md
tessr adopt docs/decisions/queue-in-postgres.md > /dev/null
tessr mint decisions "Queue jobs in Kafka" > /dev/null
tessr mint decisions "Queue jobs in Redis streams" > /dev/null
git add docs && git commit -q -m "Decisions" && git push -q origin main
tessr retire DEC-4 --by DEC-5 --reason "Kafka replaces the Postgres queue" --now > /dev/null
tessr retire DEC-5 --by DEC-6 --reason "Redis streams replace Kafka" --now > /dev/null
git mv docs/decisions/DEC-1-use-postgres.md docs/decisions/DEC-1-postgres.md
git commit -q -m "Rename DEC-1" && git push -q origin main
git switch -q -c queue
tessr mint decisions "Retry failed jobs" > /dev/null
git add docs && git commit -q -m "Retry failed jobs"
git switch -q main
rm docs/decisions/DEC-3-api-versioning.md
-->
<!-- replay: in states -->

```
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 7 · 5 active, 2 retired, 0 released, 0 removed · forms: id, default
DEC-1 "Use Postgres" · followed · docs/decisions/DEC-1-postgres.md:1
DEC-2 "Cache with Redis" · bound · docs/decisions/DEC-2-cache-reads.md:1
DEC-3 · unbound
DEC-4 "Queue jobs in Postgres" · retired · docs/decisions/queue-in-postgres.md:1
DEC-5 "Queue jobs in Kafka" · retired · docs/decisions/DEC-5-queue-jobs-in-kafka.md:1
DEC-6 "Queue jobs in Redis streams" · bound · docs/decisions/DEC-6-queue-jobs-in-redis-streams.md:1
DEC-7 · pending
stamp: worktree 73e797944f36, 1 path differs (df5a85ec5263) · default branch 73e797944f36 · ledgers a81aee41e4ac
```

The first state that applies, in this order, is the Entry's: `retired`, `released`, `removed`, `bound`, `followed`,
`relinked`, `bound, other kind`, `pending`, `unbound`.

| State | When | What it means for you |
|---|---|---|
| retired | the Ledger says `retired` | Each Citation of it resolves, as retired, with its successor when one is recorded (UG-9.3). Its file stays tied to the id while it stays at its recorded path. |
| released | the Ledger says `released`, after a reset (UGD-18), or a grant below a floor or a clear's counter (UGD-17.8) | It resolves to nothing. Each Citation of it is refused `E-CITE-RELEASED`. Its former file is an Unregistered file. |
| removed | the Ledger says `removed`. Either a Temporary registry's Entry was deleted from the tree's history (UGD-13), or your folder's history held the number and no longer held it when the Registry's Ledger was created (UGD-2) | A Citation of it resolves from a place its Registry's Cite-from policy admits. Under a Temporary registry's default that place is another task. A Registry of any other kind that declares no policy admits no place (UG-14.4). In a record file (`citations.history`, UGD-15) the Citation is listed and is never a finding. From anywhere else it is refused `E-CITE-REMOVED`, naming the commit that removed the Entry. `tessr resolve` refuses it `E-RESOLVE-REMOVED`, and `tessr brief` prints its last text. |
| bound | the file or row the Ledger records exists and holds the Entry's document, whatever its content (section 1.3) | It resolves. An edit in place keeps it bound. |
| followed | the recorded file is gone, and git proves a move to a path in the tree (sections 3 and 4) | It resolves at the new path. |
| relinked | the recorded file or row is not in the tree, or its name changed hands (section 3.7), and the tree's Moves file relinks the Entry to a file or row the tree holds (UG-9.2) | It resolves there. `tessr sync` records the new path once the line is on your Default branch. |
| bound, other kind | the Registry changed its storage kind, and exactly one file or row states the Entry's number under the new declaration (UGD-16.2) | It resolves there, and `tessr sync` records the new place. A shallow clone cannot judge it until then (section 3.6). |
| pending | the recorded file never existed in the tree's history | It was minted or adopted on a branch that has not landed here, or on the Default branch after your branch forked from it. It is not red, but a Citation of it is refused `E-CITE-PENDING` until it lands. When the Default branch holds it, run `git merge origin/main`. If its branch was abandoned, relink the Entry to its file in this tree (UG-9.2). |
| unbound | no other state applies: the file is gone, or it was moved and edited in one step | Red until you decide. Restore the file, retire the Entry (UG-9.4), or tie the new file to it with `tessr relink` (UG-9.2), on any branch. |

### 1.1. Files that are no Entry yet

An Unregistered file is a file in a Registry's folder that no Ledger row resolves to. Your working tree may hold one
while you write: `tessr check` counts it as an unfinished finding, exit 1 (UGD-7.2.2.1), unless
`policy.adopt_on_commit` lets the commit adopt it (UGD-7.3). The change that adds it is refused,
`E-ENTRY-UNREGISTERED`, by the hook and by CI, until you adopt the file or list it in the Registry's `exclude`. One that
was there before is told at each run and refuses nothing (UGD-7.1.6.2).

Keep a document you are still writing outside every Registry's folder. There it is no candidate, no number is spent,
and nothing is refused, on any branch. When it is ready, move it into the folder and adopt it. Inside the folder,
`git commit --no-verify` skips the commit hook and leaves the check in place: CI (UG-11) refuses the file until it
leaves the folder or is adopted. With `policy.adopt_on_commit` on, the commit hook adopts the file instead, and its
number is spent for good (`tessr help adopt`).

### 1.2. A file name never contradicts its id

A bound file whose name states another number than its id's is refused `E-ENTRY-NAME`. Rename it so that its name
states its id's number, or no number.

### 1.3. A place keeps its Entry's document

Two branches can each write `COIN-3`: one minted it, the other typed the next number by hand. The number stays with
the first document. The second is refused `E-ENTRY-UNREGISTERED`, in a table, under a heading or in a file named by
its number alone, such as `ADR-2.md`. A file whose name holds its title is judged this way only where a new storage path
gives it the Entry's place (UGD-7.1.16.2).

What stands at the place is the Entry's document when any of these holds:

- your branch has it from your Default branch, and left it or edited it, its title included;
- your branch added it, and it has the title or the text that the number was given under, or that your Default branch
  holds or once held there;
- your branch added it and changed the title later, and a commit of your branch still shows the first title.

| Your Default branch | What `next:` offers for the second document |
|---|---|
| holds the Entry's document, or the Entry is retired | a number of its own: a new row that takes its text, or the file adopted once the id is out of its name and its first line. Then change each Citation of the first number that means this document: left as it is, it leads to the other one, and `check` passes |
| does not hold it yet | the same, or `tessr relink <id> <its place>` when the document is the Entry's own |

The relink is for a number you minted, whose title you then changed while no commit of your branch shows the first one:
you changed it before your first commit, or you squashed or amended the commit that held it. `check` then sees one new
document under another title, and asks. Run the relink, and commit the line it writes. After it lands, `tessr sync`
deletes the line. With `--now` this relink is refused, `E-RELINK-BOUND`: the line is what a reviewer reads. Until then
the line names the place alone: another document that you write there passes too, and
`check` only tells you its title. A squash by your git host asks nothing.

A union merge can leave two rows with one id: a second document's beside the Entry's, or two versions of one row that
two branches edited. The `next:` asks which. Make the two rows one, or give the second document a number of its own.

`check` and the commit hook tell you of every title your branch changed, and refuse nothing for it:

<!-- replay: not run: the notice of a changed title, in a repository the replay does not hold -->

```
tessr: notice[title]: COIN-2 was "Beta" on origin/main and is "Omega" here; if this is another document, it needs a number of its own
tessr: notice[title]: COIN-3 was given to "Gamma" and is "Renamed" here: once a squash or an amend of yours erases the first title, check asks whose document it is
  next: if it is still that document: tessr relink COIN-3 docs/coins.md#COIN-3; if it is another: move its text into the row that this writes, delete it here, and change each citation of COIN-3 that means it: tessr mint coins Renamed
```

The first form is for a document your Default branch holds, or for a retired Entry, and has no `next:`. The second is
for one it does not hold yet. The title named is the last one your Default branch held there, else the first one the
number was given under. Once your branch holds the relink line, it is one line too: `COIN-3 was given to "Gamma" and is
"Renamed" here; if this is another document, it needs a number of its own`. `--json` lists each under `retitled`. A
title that your Default branch changed, and your branch did not, is not told.

Tessera cannot tell a new title from another document in three cases, and only prints the notice: you write another
document over a landed one in one commit; you rebase and keep your own side; you merge a second document, then put it
in place of the first. A document with no title is not judged. Nor is one that was adopted by a build that records no
title at an adoption, until it is on your Default branch: nothing tells you so.

## 2. What `tessr status <registry>` prints

<!-- replay: not run: a synopsis -->

```
tessr status <registry> [--tree default|worktree|staged|<rev>] [--offset <n>] [--verbose] [--json]
```

The first line is the Registry's: its key, prefix and title, its lifetime, its storage kind and path, its counter,
the count of its numbers in each state, and its Address forms.

Then comes every number the Registry's Ledger has allocated, ascending, one line each:
`<id> "<title>" · <state> · <path>:<line>`, where `<line>` is the Entry's first line. An Entry the tree holds no file
or row of prints `<id> · <state>`. A Registry with no number yet prints `no allocated number in registry <key>`.

The Global registry's key lists its numbers too, each titled by its declaring row's primary name (UG-12). Its lines
differ in two ways:

- A retired name whose row a Declaring file still holds is printed with that row, as a retired Entry's file is:
  `TERM-9 "Folder verdict" · retired · docs/lexicon.md:47`. A retired Global entry no row declares is printed with
  the primary name its Ledger row records: `TERM-9 "Folder verdict" · retired`.
- Under each Global entry comes one line per name of it that is not active, in the order of the names record, whether
  a row still declares it or not (UG-12.4). A retired name prints `  "Withdrawn" · retired`, then
  ` · succeeded by "<name>"` when its successor is recorded. A released name prints `  "Horizon" · released`. A name
  returned while neither the tree you judge nor your Default branch declares it prints
  `  "Horizon" · restored from released` (UG-9.6).

The last line is the stamp, `stamp: <tree> · <configuration> · ledgers <12 hex>` (UGD-7.2). Two runs whose stamps are
equal show the same counter and the same states. `tessr status` fetches only when nothing shows that the ledgers
were fetched (UGD-17.2): after a mint in another clone, run `tessr system fetch` first.

| Option | Effect |
|---|---|
| `--tree` | judges the tree it names. Without it, `tessr status <registry>` judges your working tree |
| `--offset <n>` | starts the list at position `n`, counted from 0 |
| `--verbose` | prints the stamp in full: its `coordinate:` and `configuration:` lines as UGD-7.2 describes them, then `ledgers: <12 hex>`, followed as the one line is by the words that say how the ledgers were fetched |
| `--json` | prints the Tessera engine's answer (UGD-21) |

In the JSON, `kind` holds the Registry's line, `ledger_digest` the 12 hex digits, and `fetched` what `tessr brief`'s
holds (UGD-4). Each item of `entries` holds `address`, `title`, `state`, `path` and `line`, with `null` where the text
line prints none. A Global entry also holds `names`, one `{"name", "state", "successor", "restored_from"}` for each line
printed under it. `successor` is `null` when none is recorded. `restored_from` is the state a returned name is read in
while its restore is not in effect, and `null` otherwise.

Three uses are refused:

- `--tree`, `--offset` or `--verbose` without a Registry: `E-CLI-USAGE`.
- An undeclared key: `E-MINT-REGISTRY`, with `next: declare the registry on the default branch, or use a declared key`.
  Where no Global registry is declared, the `next:` is `declare one: tessr setup declare docs/lexicon.md --global`.
- A key your working tree declares and the Default branch does not yet, under `--tree` with any tree that does not
  declare it. The refusal says so, and its `next:` names the landing of the configuration, then `tessr status <key>`.
  Without `--tree`, the working tree declares it, and its line reads `counter 0 (absent, judged as its initialisation)`.

## 3. Which moves Tessera follows

### 3.1. A move in a commit of its own

Rename or move an Entry's file with `git mv`, commit, and the Entry follows it. Its id, and every Citation of it, stay
valid. `tessr status <registry>` and `tessr resolve` print `followed`. A move is still followed when the same step
also does one of these:

- changes the file's line endings, LF to CR LF, or back;
- rewrites link destinations inside the file, and nothing else, as `tessr registry move` does (UG-16.2).

### 3.2. A move, then an edit, landed by a merge commit or a squash

A merge commit, GitHub's default way to merge a pull request, lands on your Default branch as one step, and so does a
squash. A branch that moves a file, then edits it in a later commit, therefore lands as a move and an edit in one
step, which is not followed. On the branch, `tessr check --tree staged` and the commit hook say so, one notice per
Entry:

<!-- replay
cd ..
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
git branch -q --set-upstream-to=origin/main
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache with Redis" > /dev/null
printf '# API versioning\n' > docs/decisions/api-versioning.md
tessr adopt docs/decisions/api-versioning.md > /dev/null
git add docs && git commit -q -m "Decisions" && git push -q origin main
git switch -q -c cache
git mv docs/decisions/DEC-2-cache-with-redis.md docs/decisions/DEC-2-cache-reads.md
git commit -q -m "Rename DEC-2"
printf '\nCache reads for 30 seconds.\n' >> docs/decisions/DEC-2-cache-reads.md
git add docs
-->
<!-- replay: in acme -->

```
$ tessr check --tree staged | sed -n 2,3p
tessr: notice[move]: branch cache moves and edits DEC-2: a merge or a squash will not follow it until tessr sync writes its relink line
  next: tessr sync
```

Run `tessr sync` on the branch. It writes the line to `.tessera/moves`, and `tessr sync --plan` lists it first as
`would relink <id> <path>`. Commit the line, and the branch lands followed, however it is merged. `tessr sync`'s
output begins with its fetch lines (UGD-3):

```
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at bddcdc90a195
relinked DEC-2 docs/decisions/DEC-2-cache-reads.md (line in .tessera/moves)
next: git add .tessera/.gitattributes .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/.gitattributes .tessera/moves; land that commit on main (merge or pull request)
$ git add .tessera/.gitattributes .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/.gitattributes .tessera/moves
```

Until the line is on the branch, CI on `pull_request`, as the Action's documented workflow runs (UG-11), judges the
merge commit GitHub computes, and refuses the Entry `E-ENTRY-UNBOUND`. A pull request that only moves files needs no
line, unless one takes a name that your Default branch still holds: the notice then reads `moves DEC-2 to a name main
still holds`, and `tessr sync` writes the line. A branch landed by fast-forward needs none.

### 3.3. Moves that are not followed

Each of these leaves the Entry unbound and the new file unregistered:

- a move and an edit in one step. A squash merge or a merge commit of a branch that moved a file, then edited it, with
  no relink line, is such a step. Relink it (UG-9.2);
- two new copies of the file in one step;
- a move to a path outside the Registry;
- a move of a retired Entry's file.

### 3.4. After a squash landed a move and an edit with no line

Your Default branch's check is red: the moved file is unregistered and its Entry unbound. Update your clone's Default
branch, relink there, and land the line it writes, through a pull request if your Default branch requires one. Here a
hosting service squashed a branch that renamed `DEC-1`'s file, then edited it:

<!-- replay
git commit -q -m "Cache reads for 30 seconds"
git switch -q main
git mv docs/decisions/api-versioning.md docs/decisions/DEC-3-api-versioning.md
git commit -q -m "Rename DEC-3" && git push -q origin main
git clone -q ../acme.git ../squash
cd ../squash
git mv docs/decisions/DEC-1-use-postgres.md docs/decisions/DEC-1-postgres.md
printf '\nUse Postgres 17.\n' >> docs/decisions/DEC-1-postgres.md
git add docs && git commit -q -m "Postgres 17 (#4)" && git push -q origin main
-->

```
$ git pull -q
$ tessr check --tree default  # exits 1
2 findings in 2 files
tessr: error[E-ENTRY-UNREGISTERED]: docs/decisions/DEC-1-postgres.md: the file is a candidate of registry decisions and no ledger row resolves to it; expected every candidate an entry, found an unregistered file.
  next: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md
tessr: error[E-ENTRY-UNBOUND]: docs/decisions/DEC-1-use-postgres.md: DEC-1 is unbound in the default tree: its file is gone, or was moved and edited in one step; expected the file docs/decisions/DEC-1-use-postgres.md, or an exact move of it, found no file git proves to be it.
  next: to restore it: put docs/decisions/DEC-1-use-postgres.md back; to bind it to another file: tessr relink DEC-1 docs/decisions/DEC-1-postgres.md; to end it, drafted, if it is superseded: tessr retire DEC-1 --by <its successor>; if it is withdrawn for good: tessr retire DEC-1 --force
by code:
  1  E-ENTRY-UNBOUND
  1  E-ENTRY-UNREGISTERED
by folder:
  2  docs/decisions
stamp: commit cc3fb4d4d463 · default branch cc3fb4d4d463 · ledgers 5cd758e9ec84
$ tessr relink DEC-1 docs/decisions/DEC-1-postgres.md
DEC-1	docs/decisions/DEC-1-postgres.md	(was docs/decisions/DEC-1-use-postgres.md)
relink line in .tessera/moves (not committed): stage it with the file
$ git add .tessera/.gitattributes .tessera/moves
$ git commit -q -m "Relink DEC-1"
$ git push -q origin main
$ tessr check --tree default
✓ 0 findings
stamp: commit a14d8f132675 · default branch a14d8f132675 · ledgers 5cd758e9ec84
```

### 3.5. What `tessr sync` records

Once a move is on your Default branch, `tessr sync` writes the Entry's new path in the Ledger, and the path of each
relink line there. `tessr status <registry>` then prints `bound`, and no clone needs the history to find the file. A
move on another branch is followed, and not recorded, until it lands. Here `tessr sync` records two moves that
landed: the rename of `DEC-1`'s file, and an earlier rename of `DEC-3`'s file, from `api-versioning.md`:

```
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at a14d8f132675
recorded move DEC-1 docs/decisions/DEC-1-use-postgres.md -> docs/decisions/DEC-1-postgres.md
recorded move DEC-3 docs/decisions/api-versioning.md -> docs/decisions/DEC-3-api-versioning.md
deleted relink line DEC-1 docs/decisions/DEC-1-postgres.md (recorded)
next: git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push origin main
$ git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push origin main
```

The last line says that `tessr sync` changed your working tree: it deleted the relink line from `.tessera/moves`,
since the Ledger now records that path. Commit the deletion, as above.

### 3.6. A shallow clone cannot follow a move

A shallow clone lacks the history. An Entry whose recorded path is gone is then "cannot judge": `E-RESOLVE-SHALLOW`,
exit 2, `next: git fetch --unshallow`. `tessr status <registry>` prints it `<id> · shallow`. Tessera never guesses a
state. The same holds after a Registry changed its storage kind (UGD-16.2), with no `next:` naming `tessr relink`. Run
`tessr sync` after your moves land: once the Ledger records the new path, a shallow clone resolves the Entry again.

A repository holding `info/grafts` is not judged either, and its `next:` says to turn its grafts into replace refs,
which `git replace --convert-graft-file` does.

In a shallow clone, under `policy.adopt_on_commit`, the commit hook withholds each candidate of a Registry whose Entry
needs that history, with `(git cannot prove which entry it is: this clone is shallow)`. The check of that commit is
refused anyway, `E-CHECK-SHALLOW` (UGD-7.3): commit from a full clone.

### 3.7. Two files that shift or exchange their names

`DEC-2`'s file takes a new name, and `DEC-1`'s file takes the one it left. Or two files, or more, exchange their names.
`check` then refuses the entries whose documents moved, `E-ENTRY-UNBOUND`, and says where each document stands now.

- **After a shift,** the `next:` of each is the `tessr relink` that ties its number to its own document. Run both lines,
  and commit `.tessera/moves` with the files. The branch lands like any other, and a Citation of a section follows its
  document.
- **After an exchange,** the `next:` is a choice, because two files whose names changed and two files whose texts were
  rewritten can look the same:
  - if the files changed names, run its `tessr relink`, then the one that `check` prints for the other file;
  - if each number is right where it stands, give each of the files it names a new title, in one commit. Past 20 files,
    it says `the files that changed names`, and each finding names its own.

You may also meet one of these:

- **You edited the files too.** That is fine if you kept their titles. `check` knows a document by a text that the
  Ledger recorded, else by its title. Change both, and the number can name the other document. So exchange, run the
  lines, and retitle in a later pull request.
- **You ran one line, and `check` is still red.** Each Entry whose document moved needs its line.
- **A new text stands at `DEC-1`'s old name.** `check` cannot tell a new document from `DEC-1` rewritten, and asks. If
  it is a new document, give it another name, and the two lines hold. If it is `DEC-1` rewritten, its old text is what
  stands at `DEC-2`'s name: give that file another name.
- **The `next:` renames a file, or several.** No line of `.tessera/moves` can say this change, so the renames put the
  names back, and the message says why. A file's name can state another number, one of the entries can be retired, or
  the Registry can be temporary. Your edits stay in the files.
- **One file was renamed over another,** as `git mv old.md other.md` does. If the text is `DEC-2`'s new version, run the
  `tessr retire DEC-1 --by DEC-2` it prints. If it was a mistake, or if `DEC-1` replaces `DEC-2`, do the rename it
  names. `check` then refuses `DEC-2`, and its `next:` says to put the file back, or retires `DEC-2` by `DEC-1`. If the
  rename is already on main, main has lost `DEC-2`'s text: find the rename with `git log -1 origin/main -- <DEC-2's
  path>`, and take the text from the commit before it, `git checkout <the rename's commit>^ -- <DEC-2's path>`.
- **The `next:` is `merge origin/main`.** Main already holds the change of names, and your branch is behind. On a
  release branch that never merges main, take the files alone: `git checkout origin/main -- <their paths on main>`, and
  `git rm` the file that a shift left behind. That `git checkout` takes main's files whole: commit your own edits of
  them first.
- **Main is red, and the message says that main holds this change.** Two files exchanged or shifted their names in the
  past, and no line said so, so each number may have passed to another document. An upgrade can show it for the first
  time. You need not have made the change. Open the files that the message names, and see which document each Citation
  means. On a branch, run the `tessr relink` lines to give each number back to the document it was given to. Or, after
  an exchange, give each file a new title to keep the numbers where they stand. `check` can then ask you to confirm the
  Citations of their sections. Land the branch, and main is green.
- **You undo an exchange that landed with its lines.** Exchange the two files again and answer as for the first one. The
  line you write can be one that an older branch still holds, and it counts all the same.
- **`check` prints `notice[moves]: .tessera/moves:<line> puts DEC-1 at <path>, where the Ledger had it before`.** The
  line is an old one: `DEC-1`'s document is elsewhere now. It counts for nothing, and `tessr sync` deletes it. If you
  wrote it because the document did go back there, `check` did not know it by its text or its title: run `git mv <path>
  <a new name>`, then `tessr relink DEC-1 <the new name>`.
- **`check` prints `notice[moves]: .tessera/moves:<line> and .tessera/moves:<line> take DEC-1 to <path> and DEC-2 to
  <path>, where the Ledger had them before`.** The lines answer for this exchange, and they can be those of an earlier
  one. If you wrote them now, there is nothing to do. If not, delete them: `check` then asks which of the two you mean.
- **A file takes another Entry's title.** You copied `DEC-1`'s page over `DEC-2`'s, or you exchanged their two titles.
  `check` passes, and prints `notice[title]: DEC-2 was "<its title>" on origin/main and is "<DEC-1's title>" here, the
  title of DEC-1`. If you wanted another document, give it a number of its own. Once your branch has landed, nothing
  tells it any more.

`check` cannot tell these cases, and each number can then name another document with no finding:

- two files with the same text, two empty files for instance, or one document that a merge left at two paths: delete
  one of the two before you exchange names;
- two documents with one title, or with no title, that exchange names and are both edited;
- a document with no title that you edited while two files shifted their names: `check` refuses its Entry, and can offer
  it the wrong file. Open the file before you run the `tessr relink`;
- an exchange that landed, after which one of the two files moved again and `tessr sync` recorded that move under
  0.1.0.dev6 or earlier: the Ledger holds one text for two numbers, and main stays green. To look for one, run `git log
  --name-status -- <the folder>`, find each commit that changed two files of the folder, and compare what they held
  before it and after it;
- a file renamed over another Entry's file, once it has landed. Or, on your branch too, a file with no title renamed
  over another's while a new page with no title takes its old name: neither answer of the `next:` is right. Give the
  renamed file a name of its own, and take the other one from main;
- a new document written in the file of an Entry: it is an edit of that Entry;
- a file that takes the name of a retired Entry, while a new text stands at its old name;
- two files that exchange again while the lines of an earlier exchange are still there: `check` passes, and prints the
  notice above;
- files whose names change again while main is red for one of them: answer main's findings first;
- a retired Entry's document that you adopted again, once it has exchanged names and landed with no check;
- a document that main holds twice, as an archived copy, then renamed while a new text takes its name.

### 3.8. A page rewritten, or a document renamed with a new text at its old name

Each leaves the same files: `DEC-2`'s file holds a new text, and an unregistered file holds the text main has for
`DEC-2`. `DEC-2` stays with its file, and `check` asks at the other one:

- it is `DEC-2`, moved: give the file at the old name another name, or delete it, then run the `tessr relink` it prints;
- it is a new document, as the old text of a page you rewrote is: run its `tessr adopt`.

You may have edited the renamed document too. `check` still asks if you kept its title and the new page has another. It
also asks when the document has no title, or a new one, and stands at a name it had before: `the file may be DEC-2's
document: DEC-2 was "Cache reads", and its file <path> holds another text`. For a page with no title, it gives the first
line that the page had. Open both files. If the one that the message is at is that page, take the first action.

An empty file, or a template of which main holds another copy, asks nothing: the new file gets its adoption. If the
rename and the new text have landed with no check, `check` asks on main too. Until you answer, no command that you run
in that working tree records a new place for `DEC-2`. A document with no title or a new one, edited and renamed to a
name it never had, gets its adoption alone. To give `DEC-2` its document again, delete or rename the file at the old
name, then run `tessr relink DEC-2 <its file>`.

## 4. The rule a move is judged by

Git proves a move on the Judged tree's first-parent history. Take the last first-parent commit that holds the recorded
path, with blob b. The next first-parent step may remove that path and add a blob that is the same Entry as b, at
exactly one new candidate path that is no other row's path. The Entry then follows there, and the rule repeats from
that path. For the staged tree and the working tree, the last steps are from HEAD to the index and from the index to the
working tree, by the
same rule. Anything else ends the chain.

Two blobs are the same Entry under the first of two forms that finds a copy among the step's added candidates.

1. The canonical form is the bytes with every line terminator (CR LF, a bare CR) written as LF. It is the body hash's
   form (UGD-8.3). Byte-identical blobs are equal under it. When it finds exactly one copy, the Entry follows it,
   whatever the masked form would find. When it finds two or more, the chain ends, even when one is byte-identical.
2. The masked form is read only when the canonical form finds no copy, and only for an Entry whose path before the
   step ends in `.md`. It is the canonical form with every markdown link destination replaced by one NUL byte. These
   are exactly the destinations `tessr registry move` rewrites (UG-16.2): each inline link's, image's and reference
   definition's, outside code, as the file is read with the table extension. Each destination's whole written range is
   replaced, angle brackets included, an empty destination too. A blob that is not valid UTF-8, or that holds a NUL
   byte, has no masked form. Two new copies equal under the masked form end the chain.

## 5. When a row of a File registry stays bound

A row of a File registry, a Registry whose entries are the rows of one file (UG-12.5), is bound while its key is in
the file, whatever the row now holds, unless its key is an id and another document has taken the row (section 1.3).
Reordering the rows, or the tables, keeps every row bound. A row has no move
inside its file: its key is its identity. Moving the whole file, by changing the Registry's `storage` path and
running `git mv` in one commit, keeps every row bound.

A row whose key changed, in its key cell or its heading, is unbound, and the new key is an unregistered row. Relink
it as for a file, on any branch (UG-9.2), naming the row `<file>#<key>`, and stage the line `tessr relink` writes
with the file. Once it lands, `tessr sync` records the new key.

Adopting a file, or one of its rows, is refused while the file holds a row defect. Each defect is reported at its
place: two rows with one key as `E-ADOPT-DUPLICATE`, the others as `E-FORM-ROWS`. Here, a table row with an empty key
cell:

<!-- replay
cd ..
git init -q --bare -b main risks.git
mkdir risks && cd risks && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "risks"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[registries.risks]' 'prefix = "RISK"' 'title = "Risks"' 'counter_start = 1' '' '[registries.risks.storage]' 'kind = "file"' 'path = "docs/risks.md"' '' '[registries.risks.rows]' 'on = "table"' 'column = "Risk"' 'key = "text"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../risks.git && git push -q origin main && git remote set-head origin --auto > /dev/null
git branch -q --set-upstream-to=origin/main
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
printf '# Risks\n\n| Risk | Owner |\n|---|---|\n| Disk full | ops |\n| Slow queries | dba |\n|  | dev |\n' > docs/risks.md
-->
<!-- replay: in risks -->

```
$ tessr adopt docs/risks.md  # exits 1
tessr: error[E-FORM-ROWS]: docs/risks.md:7:2: the key cell is empty; expected a non-empty cell under column Risk, found an empty cell.
  next: write the row's key in the cell, or remove the row
```
