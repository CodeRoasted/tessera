# EX-27 — tessr ledger purge

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
mkdir -p docs/notes
printf '# NOTE-1 — Kickoff\n' > docs/notes/NOTE-1.md
tessr setup declare docs/notes --prefix NOTE > /dev/null
git add . && git commit -q -m "Declare notes"
git push -q origin main
tessr setup converge > /dev/null
```

## 2. Print the purge of a Registry no longer declared, and its digest

A purge deletes the Ledger of a Registry that the Default branch no longer declares. Here the commit that declared
`notes` is reverted, and the revert is landed, before the plan is asked for.

```sh
git revert --no-edit HEAD > /dev/null
git push -q origin main
```

```console
$ tessr ledger purge notes --plan
purge notes (remote origin)
reads 3c75d7b3321fc3689e38e2f5ed0bcee673b855ba on the default branch
delete refs/tessera/alloc/notes at 2b8d3a3eac244978b112a562339589146c0198d4 (counter 1)
floor NOTE at 1: refs/tessera/floor/NOTE, created
forgets 1 row:
  NOTE-1	active	NOTE-1.md
if this purge was a mistake: declare notes again and land it; then, in a clone that holds this Ledger: git pull origin main && tessr ledger reset notes --plan --include 2b8d3a3eac244978b112a562339589146c0198d4 --floor 1
digest d2136f836ad4a6f7
configuration: default branch at 3c75d7b3321f
```

## 3. Apply it: delete the Registry's Ledger and keep a floor ref for its prefix

The digest typed is the one the plan printed. The line that begins `if this purge was a mistake` names the way back.

```console
$ tessr ledger purge notes --confirm notes --digest d2136f836ad4a6f7
purge notes: landed
deleted refs/tessera/alloc/notes
floor NOTE at 1: refs/tessera/floor/NOTE at 3c6eaf38fe8f9c3cd0f45ca06505412569174705
if this purge was a mistake: declare notes again and land it; then, in a clone that holds this Ledger: git pull origin main && tessr ledger reset notes --plan --include 2b8d3a3eac244978b112a562339589146c0198d4 --floor 1
next: to number NOTE from 1 again, move the horizon and land that move before you declare it again: tessr setup horizon 3c75d7b3321fc3689e38e2f5ed0bcee673b855ba; to keep its numbers taken, declare it again: mkdir -p docs/notes && tessr setup declare docs/notes --key notes --prefix NOTE
```

## 4. Ask to purge a Registry still declared, and read what to do first

```console
$ tessr ledger purge decisions --plan  # exits 1
```

```stderr
tessr: error[E-PURGE-DECLARED]: registries.decisions: a purge deletes only an undeclared registry's history; expected registry decisions no longer declared on the default branch, found registry decisions declared.
  next: remove [registries.decisions] from the configuration on the default branch first, or reset it and keep it declared
```
