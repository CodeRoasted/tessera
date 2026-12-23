# EX-21 — tessr fix renumber

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n\n## Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n\nA cache is within what DEC-1.consequences allows.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Rewrite each Citation of a section that moved, and record the move

```sh
printf '# DEC-1 — Use git\n\n## Where documents live\n\nKeep documents and plans in git.\n\n## Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix renumber DEC-1.decision=DEC-1.where-documents-live
--- a/docs/decisions/DEC-2.md
+++ b/docs/decisions/DEC-2.md
@@ -1,5 +1,5 @@
 # DEC-2 — Cache reads
 
-Reads follow DEC-1.decision.
+Reads follow DEC-1.where-documents-live.
 
 A cache is within what DEC-1.consequences allows.
rewrote DEC-1.decision -> DEC-1.where-documents-live at docs/decisions/DEC-2.md:3:14
recorded DEC-1.decision -> DEC-1.where-documents-live
wrote docs/decisions/DEC-2.md (not committed)
wrote .tessera/moves (not committed)
wrote .tessera/.gitattributes (not committed)
```

## 3. See the rewrite and the move it would record, writing nothing

```sh
printf '# DEC-1 — Use git\n\n## Where documents live\n\nKeep documents and plans in git.\n\n## Costs\n\nEvery clone holds every document.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix renumber --plan DEC-1.consequences=DEC-1.costs
--- a/docs/decisions/DEC-2.md
+++ b/docs/decisions/DEC-2.md
@@ -2,4 +2,4 @@
 
 Reads follow DEC-1.where-documents-live.
 
-A cache is within what DEC-1.consequences allows.
+A cache is within what DEC-1.costs allows.
would rewrite DEC-1.consequences -> DEC-1.costs at docs/decisions/DEC-2.md:5:24
would record DEC-1.consequences -> DEC-1.costs
configuration: default branch at 8153904e7b9a
```
