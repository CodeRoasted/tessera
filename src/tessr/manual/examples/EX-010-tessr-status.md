# EX-10 — tessr status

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
```

## 2. List the registries and their counters

```console
$ tessr status
mode: remote (origin)
configuration: default branch at 203da6d45812
drafting: off
registries:
  KEY        PREFIX  COUNTER  PATH            TITLE
  decisions  DEC           1  docs/decisions  Decisions
```

## 3. List one Registry's entries

```console
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 1 · 1 active, 0 retired, 0 released, 0 removed · forms: id, default
DEC-1 "Use git" · bound · docs/decisions/DEC-1.md:1
stamp: worktree 203da6d45812 · default branch 203da6d45812 · ledgers 925be45cf080
```
