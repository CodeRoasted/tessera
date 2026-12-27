# UG-9 — Moving, replacing and ending a document

A number, once given, belongs to its document. You can rename the file, replace the document or end it, and the number
is never given to another, unless your team moves the Horizon past it (UG-18.5). This chapter says how to do each
without breaking what cites it.

In depth: UGD-9 (every state of an Entry, the moves Tessera follows, the rule a move is judged by).

## 1. The state of a document

`tessr status <registry>` lists every Entry of a Registry with its state in your tree:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache with Redis\n\nCache reads in Redis.\n' > docs/decisions/DEC-2.md
printf '# DEC-3 — Log to files\n\nWrite logs to files.\n' > docs/decisions/DEC-3.md
printf '# DEC-4 — Queue jobs in Postgres\n\nQueue jobs in a Postgres table.\n' > docs/decisions/DEC-4.md
printf '# DEC-5 — Queue jobs in Kafka\n\nQueue jobs in Kafka.\n' > docs/decisions/DEC-5.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
git mv docs/decisions/DEC-1.md docs/decisions/DEC-1-postgres.md && git commit -q -m "Rename DEC-1's file"
git push -q origin main
cd .. && git clone -q acme.git other && cd other
tessr mint decisions "Expire cached reads" > /dev/null
cd ../acme
tessr system fetch > /dev/null
rm docs/decisions/DEC-3.md
-->
<!-- replay: in acme -->

```
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 6 · 6 active, 0 retired, 0 released, 0 removed · forms: id, default
DEC-1 "Use Postgres" · followed · docs/decisions/DEC-1-postgres.md:1
DEC-2 "Cache with Redis" · bound · docs/decisions/DEC-2.md:1
DEC-3 · unbound
DEC-4 "Queue jobs in Postgres" · bound · docs/decisions/DEC-4.md:1
DEC-5 "Queue jobs in Kafka" · bound · docs/decisions/DEC-5.md:1
DEC-6 · pending
stamp: worktree 1e338e533d83, 1 path differs (37ed96a2c84a) · default branch 1e338e533d83 · ledgers cad3de396828
```

| State | Means | What to do |
|---|---|---|
| bound | its file is where the Ledger records it | nothing |
| followed | its file moved, and git proves the move | nothing |
| pending | its number exists and its file is not in your tree: minted on a branch that has not reached you | merge the branch that holds it. A Citation of it is refused until then |
| unbound | its file is gone, or was moved and edited in one step | red until you decide: restore the file, relink it, or retire it |
| retired | ended. Every Citation of it still resolves, as retired, with its successor when it has one | nothing |

`tessr explain <state>` defines each one.

## 2. Renaming or moving a file

Use `git mv`, and commit the move alone. Tessera follows it, and the document keeps its number.

A file moved and edited in one step is no longer recognised. Tie it back:

<!-- replay: not run: a synopsis, whose id and path are the reader's -->

```
tessr relink <id> <new path>
```

The relink is a line of `.tessera/moves`, which you commit with your branch. Once the line is on your Default branch,
`tessr sync` records it.

Commit a page that you have just numbered before you move and retitle it. Until a commit holds the page, nothing ties
the moved file to its number: `check` offers `tessr adopt` alone, which gives the page a second one. If you have moved
it already, run the `tessr relink` above in its place. `tessr status <registry>` lists the first number as pending.

To change a document's title, edit the title line of the file and keep its id. The file keeps its name; rename it too
if you wish, in a commit of its own.

## 3. Replacing a document

Land the new document first. Then retire the old one and name its successor:

```
$ tessr retire DEC-4 --by DEC-5 --reason "jobs moved to Kafka"
DEC-4	retired	jobs moved to Kafka	(superseded by DEC-5)
drafted in .tessera/moves (not committed): retire	DEC-4	0	DEC-5	jobs moved to Kafka
```

The retirement is a line of `.tessera/moves`. Commit it, land it like any change, then run `tessr sync`, which records
it in the Ledger and deletes the line. Commit what `sync` wrote, as its `next:` says:

<!-- replay
git add .tessera && git commit -q -m "Retire DEC-4" && git push -q origin main
-->

```
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 6ffca31554e3
recorded retire	DEC-4	0	DEC-5	jobs moved to Kafka in decisions
recorded move DEC-1 docs/decisions/DEC-1.md -> docs/decisions/DEC-1-postgres.md
deleted drafted line retire	DEC-4	0	DEC-5	jobs moved to Kafka (recorded)
next: git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push origin main
```

From then on every read of the old id names the new one:

<!-- replay
git add .tessera && git commit -q -m "Record what tessr sync wrote" && git push -q origin main
-->

```
$ tessr resolve DEC-4
DEC-4	retired	jobs moved to Kafka	(superseded by DEC-5 "Queue jobs in Kafka", bound)
stamp: default branch 1364717d64cd · ledgers ea7edbdeb384
```

Citations of the old id keep working and are not rewritten. You edit the ones you want to move.

## 4. Ending a document

- A number you minted and do not need: `tessr retire <id> --now --reason "<why>"`, and delete its file if it has one.
The
  Registry keeps a gap there, which harms nothing.
- A document your Default branch already holds: `tessr retire <id> --force`, and delete its file in the same commit.
  Deleting the file alone is refused at the commit, because the number would point at nothing.

`tessr retire <id> --force --plan` shows what the retirement would record.

## 5. Why a retirement is a line in a file

An act that ends a document changes what other people's citations mean, so it travels with your branch and is
reviewed in its diff. Until `tessr sync` records it, deleting the line undoes it. A branch you abandon leaves nothing.

`--now` skips the line and writes the Ledger at once. Use it for a number that never reached your Default branch.

## 6. Undoing

- A retirement not yet recorded: delete its line from `.tessera/moves`.
- A retirement recorded: `tessr ledger restore <id> --plan`, then the restore. The same number returns to the same
  document, whose file must stand at its path on your Default branch.
- A wrong successor: name the right one, `tessr retire <id> --by <right id>`. The last one recorded wins.
- A document minted in the wrong Registry: no command moves it. Retire the number, mint again in the right Registry,
  and move your text.

`tessr` has no general undo, so read the `--plan` of a command before you let it write.

## 7. What `tessr sync` does

`tessr sync` settles what branches left pending. It fetches the ledgers, gives drafts their
numbers (UG-3), follows moved files, rewrites the citations of moved sections (UG-8), and records the lines of
`.tessera/moves` that reached your Default branch. Run it when a `next:` names it, and commit what it writes. `tessr
sync --plan` lists what it would do and writes nothing.

More: `tessr help retire`, `tessr help relink`, `tessr help sync`, `tessr help ledger restore`, `tessr explain UC-2`
(questions 13 and 17 to 20), `tessr explain UC-6`.
