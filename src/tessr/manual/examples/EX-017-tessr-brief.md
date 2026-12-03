# EX-17 — tessr brief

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

## 2. Print everything the repository declares about an Entry

```console
$ tessr brief DEC-1
stamp: worktree 8faf2cf54204 · default branch 8faf2cf54204 · ledgers 84149fc6f875
resolved: address DEC-1
node: DEC-1 "Use git" · decisions (Decisions) · docs/decisions/DEC-1.md:1-5 · bound

== text ==
# DEC-1 — Use git

## Decision

Keep every document in git.

== cites (0) ==

== cited by (1) ==
DEC-1.decision
  DEC-2 "Cache reads" · docs/decisions/DEC-2.md:3

== coverage ==
beyond one hop: 0 addresses cited by neighbours, 0 citers of neighbours
equal titles: none
excluded from citation scope: 0 files
```

## 3. List only what cites one section

```console
$ tessr brief DEC-1.decision --list cited-by
stamp: worktree 8faf2cf54204 · default branch 8faf2cf54204 · ledgers 84149fc6f875
node: DEC-1.decision "Decision" · decisions (Decisions) · docs/decisions/DEC-1.md:3-5 · bound
== cited by (1) ==
DEC-1.decision
  DEC-2 "Cache reads" · docs/decisions/DEC-2.md:3
```

## 4. Ask for an error code, and be pointed to tessr explain

```console
$ tessr brief E-CITE-UNKNOWN  # exits 1
```

```stderr
tessr: error[E-BRIEF-TERM]: E-CITE-UNKNOWN: the argument is not an address of a declared prefix, and the project declares no global registry; expected an address, or a name of a global registry, found "E-CITE-UNKNOWN".
  next: tessr explain E-CITE-UNKNOWN
```
