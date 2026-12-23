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

It asks first, and `y` is typed here. In a fork or a copy, answer no.

```console
$ tessr setup converge
created ledger decisions refs/tessera/alloc/decisions
adopted 1 in decisions
```

```stderr
origin (../remote.git) holds no ledger of decisions. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N] y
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
would ask: origin (../remote.git) holds no ledger of notes. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N]
would create ledger notes refs/tessera/alloc/notes
would adopt 1 in notes
configuration: default branch at 5fda6fa006ea
```
