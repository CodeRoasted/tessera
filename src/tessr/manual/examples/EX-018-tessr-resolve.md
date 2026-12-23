# EX-18 — tessr resolve

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Print the file and the lines an Address points to

```console
$ tessr resolve DEC-1
DEC-1	docs/decisions/DEC-1.md:1-5	bytes 0-62	bound
stamp: default branch 8faf2cf54204 · ledgers 84149fc6f875
```

## 3. Print the lines of one section

```console
$ tessr resolve DEC-1.decision
DEC-1.decision	docs/decisions/DEC-1.md:3-5	bytes 21-62	bound
stamp: default branch 8faf2cf54204 · ledgers 84149fc6f875
```

## 4. Ask for a number never granted, and read which ones exist

```console
$ tessr resolve DEC-9  # exits 1
```

```stderr
tessr: error[E-RESOLVE-UNKNOWN]: DEC-9: the id was never allocated in registry decisions; expected an allocated id of decisions (counter 2), found DEC-9.
  did you mean: tessr resolve DEC-2
                "Cache reads"
  did you mean: tessr resolve DEC-1
                "Use git"
  next: correct the address
```
