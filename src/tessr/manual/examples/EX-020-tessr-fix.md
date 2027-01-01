# EX-20 — tessr fix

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

## 2. Write every repair a finding names

Its `next:` stages each file it wrote, and DEC-1, whose moved section the rewrite follows: the
commit then holds both, and its own tree resolves the rewritten Citation.

```sh
printf '# DEC-1 — Use git\n\n## Outcome\n\n### Decision\n\nKeep every document in git.\n\n## Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix
wrote docs/decisions/DEC-2.md (not committed)
fixed: 1 rewritten, 0 left
next: git add docs/decisions/DEC-1.md docs/decisions/DEC-2.md
```

## 3. Show the repairs as a diff, writing nothing

The plan exits as `tessr check` judges the tree before any rewrite: 1 while a finding is left, as here. It ends with
the stamp in full: the coordinate, the configuration and each Ledger head, one to a line.

```sh
printf '# DEC-1 — Use git\n\n## Outcome\n\n### Decision\n\nKeep every document in git.\n\n### Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix --plan  # exits 1
--- a/docs/decisions/DEC-2.md
+++ b/docs/decisions/DEC-2.md
@@ -2,4 +2,4 @@
 
 Reads follow DEC-1.outcome.decision.
 
-A cache is within what DEC-1.consequences allows.
+A cache is within what DEC-1.outcome.consequences allows.
fix: 1 planned, 0 not planned
coordinate: worktree at 8153904e7b9a51b5d63ad416ad6f97c0b7377bd5, 2 paths differ (digest 5bb71af81e1e)
configuration: default branch at 8153904e7b9a
ledgers:
  decisions 1b4d862030e33c5f68a118f1fdd44a37e50ad0ef
```

## 4. Repair what a rebase moved, the branch's old tip named

```sh
tessr fix > /dev/null
printf '# DEC-1 — Use git\n\n## Outcome\n\n### Decision\n\n- Tag every release.\n\n### Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "A rule"
git switch -q -c topic
printf 'We tag, see DEC-1.outcome.decision.1.\n' > README.md
git add README.md && git commit -q -m "Cite the rule"
git switch -q main
printf '# DEC-1 — Use git\n\n## Outcome\n\n### Decision\n\n- Test first.\n- Tag every release.\n\n### Consequences\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
git commit -q -a -m "A rule above the other"
git switch -q topic
git rebase -q main > /dev/null 2>&1
```

```console
$ tessr fix --was topic@{1}
wrote README.md (not committed)
fixed: 1 rewritten, 0 left
next: git add README.md
```
