# EX-49 — tessr system pre-merge-commit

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

## 2. Run the merge hook's check on a merge's staged tree: nothing found, exit 0

`git merge --no-commit` stops where git would run the hook, the merge's result staged.

```sh
git switch -q -c side
printf 'See DEC-1.\n' > README.md
git add README.md && git commit -q -m "Cite DEC-1"
git switch -q main
printf '# Notes\n' > NOTES.md
git add NOTES.md && git commit -q -m "Notes"
git merge -q --no-ff --no-commit side
```

```console
$ tessr system pre-merge-commit
```

## 3. Run it on a merge bringing a number never granted, and read the finding

```sh
git merge --abort
git switch -q side
printf 'See DEC-9.\n' > README.md
git commit -q --no-verify -am "Cite DEC-9"
git switch -q main
git merge -q --no-ff --no-commit side
```

```console
$ tessr system pre-merge-commit  # exits 1
1 finding in 1 file
tessr: error[E-CITE-UNKNOWN]: README.md:1:5: DEC-9 was never allocated, though the ledgers were just fetched; expected an id up to DEC-1, found DEC-9.
  did you mean: tessr brief DEC-1
                "Use git"
  next: correct the id
stamp: staged 2eb10c2ffd04, 1 path differs (e762a9e40667) · default branch 203da6d45812 · ledgers 925be45cf080 (fetched by this run)
```
