# EX-5 — tessr setup converge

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
```

## 2. Create each declared Registry's Ledger and folder

```console
$ tessr setup converge
created ledger decisions refs/tessera/alloc/decisions
adopted 1 in decisions
```

## 3. See what a newly declared Registry needs created, creating nothing

```sh
mkdir -p docs/notes
printf '# NOTE-1 — Hello\n' > docs/notes/NOTE-1.md
tessr setup declare docs/notes --prefix NOTE > /dev/null
git add . && git commit -q -m "Declare the notes" && git push -q origin main
```

```console
$ tessr setup converge --plan
would create ledger notes refs/tessera/alloc/notes
would adopt 1 in notes
configuration: default branch at 5fda6fa006ea
```
