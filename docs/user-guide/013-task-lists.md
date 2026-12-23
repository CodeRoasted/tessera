# UG-13 — Task lists: registries whose entries end

A decision record is meant to last. A task is meant to end. A Temporary registry holds entries of the second kind: a
task, a work item, a question open for a week. When one is done you delete it, and its number is never used again.

In depth: UGD-13 (removal, the Citations of a removed id, rooting).

## 1. Declaring a task list

Add a Registry with `lifetime = "temporary"`. Here its entries are the level-2 headings of one file:

<!-- replay: not run: a configuration the reader writes; the steps below write the same -->

```toml
[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
```

Land the table on your Default branch with a `docs/tasks.md` that holds a title, then run `git fetch`. `tessr mint
tasks "<title>"` appends a row for each task; commit the file:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "Decisions"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml && rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers" && git push -q origin main
tessr init > /dev/null
printf '\n[registries.tasks]\nprefix = "TK"\ntitle = "Tasks"\ncounter_start = 1\nlifetime = "temporary"\n\n[registries.tasks.storage]\nkind = "file"\npath = "docs/tasks.md"\n\n[registries.tasks.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n' >> .tessera/registries.toml
printf '# Tasks\n' > docs/tasks.md
git add . && git commit -q -m "Declare the task list" && git push -q origin main
git fetch -q
tessr setup converge > /dev/null
-->
<!-- replay: in acme -->

```
$ tessr mint tasks "Write the cache"
TK-1	docs/tasks.md
```

## 2. Closing a task

Delete its heading from the file, commit, and land the deletion. The removal is final from then on. `tessr sync`
records it in the Ledger:

<!-- replay
git add . && git commit -q -m "TK-1: Write the cache" && git push -q origin main
printf '# Tasks\n' > docs/tasks.md
git add . && git commit -q -m "Close TK-1" && git push -q origin main
-->

```
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
  tasks      ledger unchanged
configuration: default branch at 1fbe290835fa
recorded removal TK-1 (removed by 1fbe290835fa)
```

The next `tessr mint tasks` grants a new number. `tessr brief TK-1` still prints the task's last text, marked as
removed.

## 3. Where a task may be cited

A task may cite any document and any other task, a closed one included. A lasting document may not cite a task,
because it would lose its meaning when the task is closed:

<!-- replay
tessr mint tasks "Measure the cache" > /dev/null
git add . && git commit -q -m "TK-2: Measure the cache" && git push -q origin main
printf '\nThe cache is measured under TK-2.\n' >> docs/decisions/DEC-1.md
git add docs/decisions/DEC-1.md
-->
<!-- replay: shows tessr check --tree staged 2>&1 | grep -A1 E-CITE-FROM -->

```
$ tessr check --tree staged 2>&1 | grep -A1 E-CITE-FROM
tessr: error[E-CITE-FROM]: docs/decisions/DEC-1.md:5:29: DEC-1 cites TK-2, an entry of the temporary registry tasks, which only a temporary entry may cite: DEC-1 would lose its meaning when TK-2 is closed; expected TK-2 cited from a temporary entry, found it cited from DEC-1.
  next: cite the durable record of what TK-2 produced, or move the citation into a temporary entry
```

The same holds for a README or source code.

## 4. Tasks left open too long

`max_age`, a number of days set on the Registry, is the age past which `tessr status` gives a notice.

More: `tessr explain UC-4.15`, `tessr help mint`, `tessr explain removed`.
