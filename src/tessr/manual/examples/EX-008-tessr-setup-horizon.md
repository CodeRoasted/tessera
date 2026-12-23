# EX-8 — tessr setup horizon

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
tessr init > /dev/null
```

## 2. Move the Horizon to the last commit of the Default branch

```console
$ tessr setup horizon HEAD
the horizon 203da6d45812 frees no number
wrote the working-tree configuration (not committed)
next: git add .tessera/registries.toml && git commit -m "Move the horizon to 203da6d45812"
```
