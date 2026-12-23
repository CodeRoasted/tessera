# EX-26 — tessr ledger reset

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

## 2. See what a reset would do, and its digest, writing nothing

Here the reset raises the next number above 10. It applies only once the Registry's key is typed with the digest this
plan prints: `tessr ledger reset decisions --floor 10 --confirm decisions --digest <digest>`. A reset never undoes a
retirement: it keeps every retired number retired, and never gives it again. The Global registry's key joins its
histories by their names; a name's retirement or release is returned by `tessr ledger restore`, never by a reset.

```console
$ tessr ledger reset decisions --floor 10 --plan
reset decisions (remote origin): epoch 1
parent 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e counter 1 (remote head)
witnesses:
  W1 histories: 1 (3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e)
  W2 high-water mark: 1 (3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e)
  W3 reset refs: none
  W4 branch tips: 1 (refs/heads/main:docs/decisions)
  W5 --floor: 10 (--floor)
floor 10 (set by W5)
kept 1: DEC-1
retired 0
released 0
citations of released ids on the default branch: 0
digest cfaf563b909b0c7d
configuration: default branch at 203da6d45812
next: tessr check --tree default
```
