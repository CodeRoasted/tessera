# EX-draft-a3505f-2 — tessr find

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\n## Decision\n\nReads go through a cache.\n\n## Expiry\n\nA cache entry expires after 30 seconds.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Find the passages of a registry that hold a word

```console
$ tessr find decisions cache
stage filter              entries    parts passages
0     registry decisions        2        5        8  by state: bound 2
4     cache                     1        3        3  any word 3; cache 3
1  DEC-2 · entry · depth 0 · bound · docs/decisions/DEC-2.md:1-1
    # DEC-2 — Cache reads
2  DEC-2.decision · heading · depth 1 · bound · docs/decisions/DEC-2.md:5-5
    Reads go through a cache.
3  DEC-2.expiry · heading · depth 1 · bound · docs/decisions/DEC-2.md:9-9
    A cache entry expires after 30 seconds.
stamp: worktree 5b010895eade · default branch 5b010895eade · ledgers ba069d21a97c
```

## 3. List what each registry declares, before a first query

```console
$ tessr find --plan
decisions DEC "Decisions" · durable · directory docs/decisions · 2 entries
declared:
  1 Registry form   {PREFIX}-{n}.md  ->  --n, --title
  2 Document form   default; no section declared (open)  ->  --section, --heading, --depth, --kind
  3 Entry shape     no field declared; Ledger: state, superseded-by  ->  --where
  4 content         words, or --regex
stamp: worktree 5b010895eade · default branch 5b010895eade · ledgers ba069d21a97c
```

## 4. Search one section of the entries that are still active

```console
$ tessr find decisions --section expiry --where 'state = active' seconds
stage filter                  entries    parts passages
0     registry decisions            2        5        8  by state: bound 2
2     --section expiry              1        1        2
3     --where state = active        1        1        2  not written 0, off shape 0
4     seconds                       1        1        1  any word 1; seconds 1
1  DEC-2.expiry · heading · depth 1 · bound · docs/decisions/DEC-2.md:9-9
    A cache entry expires after 30 seconds.
stamp: worktree 5b010895eade · default branch 5b010895eade · ledgers ba069d21a97c
```

## 5. Name a field the registry does not declare, and be told what it declares

```console
$ tessr find decisions --where 'Status = accepted'  # exits 1
```

```stderr
tessr: error[E-FIND-FIELD]: tessr find: decisions declares no field Status; expected one of state; superseded-by, found "Status".
  next: decisions declares no field, so a predicate reads state or superseded-by alone; to propose a shape from what its documents hold: tessr setup detect decisions --shape --plan
```
