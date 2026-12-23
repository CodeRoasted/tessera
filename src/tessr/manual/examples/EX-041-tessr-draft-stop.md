# EX-41 — tessr draft stop

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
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
git checkout -q -b cache
tessr draft start > /dev/null
git add .tessera && git commit -q -m "Draft every act"
tessr mint decisions "Cache reads" > /dev/null
tessr retire DEC-1 --force > /dev/null
git add docs/decisions .tessera && git commit -q -m "Draft: cache reads"
```

## 2. Review what the validation would write

While the branch drafts, nothing it runs writes the Ledger. The plan lists what the validation would grant, then each
drafted ending that lands with the branch, and ends with a digest.

```console
$ tessr draft stop --plan
read from origin (not fetched): default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 203da6d45812
would grant DEC-draft-f32ef8-1 -> DEC-2 docs/decisions/DEC-2.md
would retire DEC-1 "Use git"
endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after the landing
decisions: computed against ledger 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e
drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" at .tessera/moves:1
digest 4db8dadaf43edad3
next: once its owner has reviewed the draft: tessr draft stop --digest 4db8dadaf43edad3
```

## 3. Validate the draft

The validation grants the drafts, then deletes the line `drafting`; commit what it wrote.

```console
$ tessr draft stop
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 203da6d45812
granted DEC-draft-f32ef8-1 -> DEC-2 docs/decisions/DEC-2.md
endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after the landing
drafting: validated; this branch drafts every act until the commit below
wrote .tessera/moves (not committed)
next: git add .tessera/moves docs/decisions/DEC-2.md docs/decisions/DEC-draft-f32ef8-1.md && git commit -m "Validate the draft"; until this commit, the branch still drafts and cannot land; land that commit on main (merge or pull request), then record its drafted act there: tessr sync
```

## 4. Run again: there is nothing left to validate

```sh
git add -A && git commit -q -m "Validate the draft"
```

```console
$ tessr draft stop
drafting: .tessera/moves holds no line "drafting"
```
