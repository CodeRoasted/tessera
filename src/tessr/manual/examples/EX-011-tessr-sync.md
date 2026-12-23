# EX-11 — tessr sync

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
git init -q --bare -b main ../remote.git
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
sed -i.orig -e 's/^remote = ""$/remote = "origin"/' -e '/^default_branch = /d' .tessera/registries.toml && rm .tessera/registries.toml.orig
git add . && git commit -q -m "Share the ledgers"
git push -q origin main
tessr init > /dev/null
```

## 2. Rewrite each Citation of a section renamed in place

`tessr sync` stages nothing: its `next:` commits every file it wrote, and each file whose change a rewrite
follows, here DEC-1, whose section you renamed, so that the commit's own tree resolves the rewritten Citation.

```sh
printf '# DEC-1 — Use git\n\n## Outcome\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 8faf2cf54204
rewrote stale DEC-1.decision -> DEC-1.outcome at docs/decisions/DEC-2.md:3:14
next: git add docs/decisions/DEC-1.md docs/decisions/DEC-2.md && git commit -m "Record what tessr sync wrote" && git push origin main
```

## 3. See the number each draft would get, writing nothing

```sh
tessr mint decisions "Use Redis" --provisional > /dev/null
```

```console
$ tessr sync --plan
read from origin (not fetched): default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 8faf2cf54204
would grant DEC-draft-a5bb76-1 -> DEC-3 docs/decisions/DEC-3.md
decisions: computed against ledger b5d694ae9512adb73756c88cdbbb08768bdca2b3
digest 55e189a4839800a2
```

## 4. Give each draft its final number

```console
$ tessr sync
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 8faf2cf54204
granted DEC-draft-a5bb76-1 -> DEC-3 docs/decisions/DEC-3.md
next: git add docs/decisions/DEC-3.md && git commit -m "Record what tessr sync wrote" && git push origin main
```
