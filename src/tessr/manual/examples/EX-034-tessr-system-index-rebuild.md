# EX-34 — tessr system index rebuild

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

## 2. Delete the Derived index; the next answers compute it again

```console
$ tessr system index rebuild
derived index deleted; answers are recomputed on demand
```
