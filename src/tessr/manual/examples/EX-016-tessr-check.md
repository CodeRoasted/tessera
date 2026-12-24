# EX-16 — tessr check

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

## 2. Judge the working tree

```console
$ tessr check
✓ 0 findings
stamp: worktree 203da6d45812 · default branch 203da6d45812 · ledgers 925be45cf080
```

## 3. Judge what is staged, as the commit hook does

```sh
printf 'See DEC-9.\n' > README.md
git add README.md
```

```console
$ tessr check --tree staged  # exits 1
1 finding in 1 file
stamp: staged 203da6d45812, 1 path differs (e762a9e40667) · default branch 203da6d45812 · ledgers 925be45cf080 (fetched by this run)
```

```stderr
tessr: error[E-CITE-UNKNOWN]: README.md:1:5: DEC-9 was never allocated, though the ledgers were just fetched; expected an id up to DEC-1, found DEC-9.
  did you mean: tessr brief DEC-1
                "Use git"
  next: correct the id
```

## 4. Print only the findings of one code

```sh
printf 'See DEC-9 and [x](missing.md).\n' > README.md
git add README.md
```

```console
$ tessr check --code E-CITE-UNKNOWN  # exits 1
2 findings in 1 file, 1 shown
by code:
  1  E-CITE-UNKNOWN
  1  E-LINK-TARGET
by folder:
  2  .
stamp: worktree 203da6d45812, 1 path differs (5a74f713c644) · default branch 203da6d45812 · ledgers 925be45cf080 (fetched by this run)
```

```stderr
tessr: error[E-CITE-UNKNOWN]: README.md:1:5: DEC-9 was never allocated, though the ledgers were just fetched; expected an id up to DEC-1, found DEC-9.
  did you mean: tessr brief DEC-1
                "Use git"
  next: correct the id
```

## 5. Judge a rebased branch with what its lines meant before

A rebase writes no line of its own, so a Citation whose section `main` moved reads as the section now there. The tip the
branch had before, which `git reflog` names, tells what each line meant.

```sh
printf '# DEC-1 — Use git\n\n- Tag every release.\n' > docs/decisions/DEC-1.md
git rm -q --cached README.md && rm README.md
git add docs && git commit -q -m "A rule"
git switch -q -c topic
printf 'We tag, see DEC-1.1.\n' > README.md
git add README.md && git commit -q -m "Cite the rule"
git switch -q main
printf '# DEC-1 — Use git\n\n- Test first.\n- Tag every release.\n' > docs/decisions/DEC-1.md
git commit -q -a -m "A rule above the other"
git switch -q topic
git rebase -q main > /dev/null 2>&1
```

```console
$ tessr check --was topic@{1}  # exits 1
1 finding in 1 file
stamp: worktree 1b344b4fe94a, was 9177d1b72fe6 · default branch 203da6d45812 · ledgers 925be45cf080
```

```stderr
tessr: error[E-CITE-STALE]: README.md:1:13: DEC-1.1 cites "Tag every release.", which your rewrite of 9177d1b72fe6 moved unchanged to DEC-1.2; expected DEC-1.2, found DEC-1.1.
  next: if you meant "Tag every release.": tessr fix --was 9177d1b72fe6; if you meant "Test first.": nothing to do
```
