# EX-30 — tessr system hint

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

## 2. List the declared addresses a text names

```console
$ tessr system hint "Why did we pick git in DEC-1?"
tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or name> shows where each is written; read those lines before you answer.
- DEC-1 "Use git"
```
