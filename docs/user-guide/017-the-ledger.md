# UG-17 — The Ledger: where numbers live

This chapter says where the numbers are kept, what leaves your machine, and what to do when the numbers on your
remote are not what your clone expects.

In depth: UGD-17 (`tessr status` line by line, which number an Entry gets, the Ledger commit, how `git pull` brings the
ledgers).

## 1. Where numbers live

Each Registry's numbers live in its Ledger, a git ref on your remote: `refs/tessera/alloc/<registry>`. No branch
points at it and no merge touches it, so every branch and every clone draws from one counter. A mint is a push to
that ref.

A `git clone` does not bring the ledgers. Once `tessr init` or `tessr setup hooks` has run in a clone, `git fetch` and
`git pull` bring them with your branches. Every command that mints, converges or syncs fetches them into your clone's
view; one that gives a number fetches your Default branch too. `tessr check`, `tessr brief` and `tessr resolve` read
that view, and fetch once when they meet a number above it, or no Ledger. `tessr find` fetches once where your clone
lacks a Ledger that a fetch could bring. The commit hook fetches once, only before it refuses a commit for numbers above
the view. Your editor never fetches. The MCP door fetches once where your clone lacks a Ledger that a fetch could
bring. `tessr system fetch` fetches them on demand.

A host's fork, or a copy made by `git clone --bare`, has the branches and none of the ledgers. In a clone of one, a mint
is refused `E-ALLOC-ABSENT`: ask the repository's owner which remote gives the numbers, and make it your `origin` as
`tessr explain E-ALLOC-ABSENT` shows. Your fork stays, as the remote `fork`. Only whoever owns the numbers starts a
Ledger: a Registry's first, or a new one once no clone holds the one that was lost (UG-1.2).

A copy made by `git clone --mirror` has the ledgers too, and Tessera cannot tell it from the original. Never mint on
one: the original gives the same numbers to other documents. Where the remote holds no Ledger, `tessr check` judges from
the files alone, and lets a Citation of a retired Entry pass. When a number that landed shows that a Ledger may be
missing, it prints `notice[ledger]`, and a CI job stays green and shows a warning.

`tessr status` prints the view beside your configuration. It fetches only when nothing shows that the ledgers were
fetched, as in a fresh clone:

<!-- replay
cat > build-acme.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
mkdir "$1" && cd "$1" && git init -q -b main
mkdir -p .tessera docs
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Lexicon"' 'files = ["docs/glossary.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' 'aliases = "Aliases"' > .tessera/registries.toml
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n' > docs/glossary.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
SCRIPT
cat > write-acme.sh <<'SCRIPT'
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Cache |  | The read cache that DEC-2 decides. |\n' > docs/glossary.md
printf '# DEC-1 — Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1-use-postgres.md
printf '# DEC-2 — Cache reads\n\n## Decision\n\nReads go through a Cache in front of the database DEC-1.decision chose.\n' > docs/decisions/DEC-2-cache-reads.md
mkdir -p src && printf '# The read cache of DEC-2.\n# Cache entries expire after 30 seconds.\nCACHE_SECONDS = 30\n' > src/cache.py
git add docs src && git commit -q -m "Cache reads" && git push -q origin main
SCRIPT
sh -e build-acme.sh acme
cd acme
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint lexicon "Cache" > /dev/null
sh -e ../write-acme.sh
-->
<!-- replay: in acme -->

```
$ tessr status
mode: remote (origin)
configuration: default branch at 782b927a36e8
drafting: off
registries:
  KEY        PREFIX  COUNTER  PATH              TITLE
  decisions  DEC           2  docs/decisions    Decisions
global registry:
  lexicon    TERM          1  docs/glossary.md  Lexicon
```

`COUNTER` is the highest number the Ledger ever granted, as your clone last fetched it. In a fresh clone `status`
fetches the ledgers first. Before the first convergence, a Registry with no Ledger yet shows the counter its first
convergence would write, with the line `<key> absent, judged as its initialisation` under the table. If the fetch
fails, the counter reads `unknown`, and the last line, `next: tessr system fetch && tessr status`, fetches and asks
again.

## 2. Which number a document gets

A mint always gives the next number. A number once given is never given again, even when its document is gone, and no
command closes a gap. Only a move of the Horizon, a decision of the whole team, numbers a Registry from 1 again
(UG-18.5). You choose two things: where a new Registry starts counting
(`counter_start`), and a file you name yourself with a number nobody holds, which `tessr adopt` then claims.

Two clones that mint at the same moment get two different numbers: the one that loses the race retries at once. A
clone that keeps losing goes on until 30 seconds have passed and eight of its attempts have lost, then refuses
`E-ALLOC-CONTENTION`. On a slow machine those eight attempts can outlast the 30 seconds; the command keeps telling the
engine's clients it is still working, so none of them gives up meanwhile.

If the connection is cut just after a mint sent its number, `tessr` cannot tell whether the remote took it. The message
says so, `DEC-5 may be taken`, and you run the same mint again once the remote answers. If the remote had taken `DEC-5`,
your document gets the next number, and `tessr status decisions` shows `DEC-5 · pending`, with no document. Leave it so:
nobody else is given that number. Do not write a document under a number that `status` shows as pending: it can be a
colleague's, whose document has not landed yet.

## 3. What leaves your machine

Only git traffic. Your own remote receives the Ledger refs, which carry the Registry key, each number and title, the
clone id and a nonce, and the reason you give a retirement. A commit that binds or changes a name carries your git
author name and email too. A Scope you declare (UG-8.5) is fetched from its own repository, to which nothing is pushed.
There is no telemetry, no licence call and no vendor service.

Titles are permanent remote data. A Ledger commit stays fetchable on the remote even after its ref is rewound, so a
title must never carry a secret.

## 4. Working with no remote

A repository with no remote, or whose configuration sets `allocator.remote = ""`, runs in Local mode: its ledgers
live in the local repository, and `tessr status` prints `mode: local`. Mints work the same, without the push.

A clone that read its ledgers on a remote does not hold them itself. Set to Local mode, it refuses `E-ALLOC-REGRESSION`,
once for each Registry. Each `next:` prints the `git fetch` that brings that Ledger into the clone. In Local mode each
clone gives its own numbers: work in one.

To share them later, add the remote, push your Default branch, run `git remote set-head <remote> --auto`, set
`allocator.remote` to its name and remove `project.default_branch` in one commit, land it, then run `tessr setup
converge`:

<!-- replay: in . -->
<!-- replay
mkdir solo && cd solo && git init -q -b main
mkdir -p docs/decisions && printf '# DEC-1 — Use Postgres\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "Decisions"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
tessr mint decisions "Cache reads" > /dev/null
git add . && git commit -q -m "DEC-2: Cache reads"
git init -q --bare -b main ../solo.git
git remote add origin ../solo.git && git push -q origin main && git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml && rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers" && git push -q origin main
-->
<!-- replay: in solo -->

```
$ tessr setup converge
published ledger decisions refs/tessera/alloc/decisions
```

Each Ledger is pushed unchanged, with the floors and the clear's witness your clone wrote. When the remote already holds
another history of the same Registry, the publish is refused `E-ALLOC-PUBLISH`, and its `next:` is the plan of a reset
that joins both (UG-18).

Then run `tessr setup hooks` in your clone, so that `git fetch` and `git pull` bring the ledgers: `tessr init` could not
set that up while there was no remote.

## 5. When the Ledger on the remote moves backwards

The ledgers live outside every branch and tag, so a git operation that handles only those can lose them. `git push
--mirror` from a clone deletes every Ledger on the remote, and a migration to another host may copy branches and tags
only.

Each clone remembers the last Ledger head it saw, its High-water mark. A remote head that is neither that commit nor a
descendant of it is refused:

<!-- replay: not run: a remote whose Ledger was rewound by hand, which the replay does not rewind -->

```
tessr: error[E-ALLOC-REGRESSION]: refs/tessera/alloc/decisions: the ledger regressed: it is not the last-seen head or a descendant of it; if you may not push, ask the repository's owner to repair it, and take a fresh clone if they leave it as it is; expected ffd21f687bf2ac80d6e941374cccac9a7c517aad or a descendant, found b6075608396216edf79bc5a74135ea8f7731e38e.
  next: if the ledger lost this head, its owner restores it, and an agent stops and asks its user: git push origin ffd21f687bf2ac80d6e941374cccac9a7c517aad:refs/tessera/alloc/decisions; if its owner took it back on purpose: run nothing, and take a fresh clone
```

Ask the Ledger's owner which of the two happened before you run anything:

- **The Ledger lost that head.** Its owner runs the command that `next:` prints: a plain push, which puts the Ledger
  back, or the plan of a reset when the remote now holds another history.
- **Its owner took the head back on purpose**, as after a mistaken `9000-notes.md` was adopted. Run nothing: the push
  would bring the mistake back for everyone. Take a fresh clone, once your branches are pushed or copied. So does the
  owner, whose own clone is refused too.

An agent stops there and asks its user. A clone is not refused where no `tessr` command ran between the `git fetch`
that brought that head and one made after its owner took it back (UGD-17.11).

When the remote holds no Ledger at all, `next:` gives two commands. In a fork or a copy, as after `gh repo fork`, run
the first. If the Ledger was deleted, whoever owns the numbers runs the second, `tessr setup converge`, at a terminal,
in the clone that saw the greatest number. It says which number this clone saw last, and asks before it puts the Ledger
back.

Before you answer, compare your clones. `tessr setup converge --plan` writes nothing, and prints that question with the
number each clone saw last:

- Answer `y` in the clone that saw the greatest number. Put back from one that was behind, the Ledger would give the
  later numbers again.
- If the clone that saw the last number is gone, answer `n`. Choose a number above every one that was given, 40 here,
  and start from it: `tessr ledger reset decisions --floor 40 --plan`, then the command it prints. The next mint gives
  41. An Entry whose document does not state its number loses it. The plan lists those your clone knows. It cannot list
  one given after the last number your clone saw, so it lists the citations of such numbers on your Default branch.

Until then, what your other commands do depends on what the remote holds:

| The Ledger on the remote | `tessr check`, `tessr brief` and every other read |
|---|---|
| deleted, or replaced by another history | refused with the same code, every time |
| rewound to an earlier head | answered from the newest head your clone saw. `tessr check` and `tessr status` also print `notice[ledger]` |

After the repair, there is nothing to clear: the next command that fetches answers. Where a command did not fetch, its
`next:` is `tessr system fetch`.

If you may not push, ask the repository's owner to repair the Ledger. They may keep one that lacks numbers your clone
saw. Your clone then stays refused, and a fresh clone is the way out. `tessr ledger reset <registry> --plan` lists those
numbers first, and writes nothing. Push your branches, or copy them, before you leave the old clone. In a CI job that
keeps a clone between runs, clear that cache.

A clone that never saw the lost part cannot tell that the Ledger moved backwards. When a number on your Default branch
stands above the Ledger's counter, `tessr mint`, `tessr adopt` and `tessr sync` give no number in that Registry, and
refuse `E-ALLOC-LANDED`. Either the Ledger lost it, or someone wrote it by hand and landed it. Ask whoever landed it to
run `tessr system fetch` in their clone: `E-ALLOC-REGRESSION` there means that the Ledger lost it, and its `next:`
repairs it. If someone wrote it by hand, run the command that the refusal prints: an adoption, or `tessr relink` when
your own command was just given that number. An adoption is for good, so never adopt a mistake, such as `9000-notes.md`
or `2024-roadmap.md`: list the file in `registries.<key>.storage.exclude`, or remove its row from a Registry kept in one
file, and land that. Where the file is already gone, the refusal prints two ways. Land the line it gives under
`[registries.<key>.reused]`, which keeps the number from every document, or bring the document back and adopt it. Drafts
go on meanwhile.

Never push a ref under `refs/tessera/` with force, and never delete one. That is how a number gets given twice. The
only push to make by hand is one a refusal prints.

Before a risky act, you can keep a copy: the ledgers are ordinary git refs, and any clone can fetch them into a
namespace of its own.

## 6. When your clone seems confused

Its own state can be started over, and it touches nobody else:

<!-- replay: in acme -->

```
$ tessr system fetch && tessr system index rebuild && tessr system engine stop
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
  lexicon    ledger unchanged
configuration: default branch at 782b927a36e8
derived index deleted; answers are recomputed on demand
engine stopped
```

When a command refuses `E-ALLOC-MARK`, the file of High-water marks no longer reads, or could not be written after a
number was given. Never delete it by hand. Rebuild one that no longer reads with `tessr system fetch --rebuild-marks`.
When the message names a number, that number is yours: do not mint again. Free the disk, or fix what the message names,
then run `tessr system fetch`.

More: `tessr help status`, `tessr help system fetch`, `tessr explain UC-6` (questions 10, 11, 24, 25, 27 and 30),
`tessr explain UC-1.10`.
