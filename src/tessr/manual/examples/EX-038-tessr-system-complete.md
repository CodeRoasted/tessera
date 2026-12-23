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

## 3. Complete a Registry key while no engine runs: unanswered, and one starts

```sh
tessr system engine stop > /dev/null
```

```console
$ tessr system complete -- mint dec
unanswered
```
