# EX-15 — tessr relink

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
```

## 2. Tie a file moved and edited in one step back to its number

```sh
git mv docs/decisions/DEC-1.md docs/decisions/DEC-1-use-git.md
printf '# DEC-1 — Use git for every document\n' > docs/decisions/DEC-1-use-git.md
```

```console
$ tessr relink DEC-1 docs/decisions/DEC-1-use-git.md
DEC-1	docs/decisions/DEC-1-use-git.md	(was docs/decisions/DEC-1.md)
relink line in .tessera/moves (not committed): stage it with the file
```
