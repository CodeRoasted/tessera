# EX-8 — tessr setup horizon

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

## 2. Move the Horizon to the last commit of the Default branch

```console
$ tessr setup horizon HEAD
the horizon 203da6d45812 leaves no number unread
wrote the working-tree configuration (not committed)
next: git add .tessera/registries.toml && git commit -m "Move the horizon to 203da6d45812" -- .tessera/registries.toml && git push origin main
```
