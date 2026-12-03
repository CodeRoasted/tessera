# EX-38 — tessr system complete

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

## 2. List the commands that complete the letters sta

```console
$ tessr system complete -- sta
words
status	word	the registries and their counters, or one registry's entries
```

## 3. List the Registry keys that complete the letters dec after mint

```console
$ tessr system complete -- mint dec
words worktree:203da6d458121c4b13463394e4a18b736099b8cf 925be45cf080
decisions	word	Decisions
```
