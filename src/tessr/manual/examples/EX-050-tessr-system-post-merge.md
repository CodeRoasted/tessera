# EX-50 — tessr system post-merge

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

## 2. Run the post-merge hook's check after a clean merge: it prints nothing

```sh
git switch -q -c side
printf 'See DEC-1.\n' > README.md
git add README.md && git commit -q -m "Cite DEC-1"
git switch -q main
printf '# Notes\n' > NOTES.md
git add NOTES.md && git commit -q -m "Notes"
git merge -q --no-ff --no-edit side 2> /dev/null
```

```console
$ tessr system post-merge
```

## 3. Run it on a merge commit CI will refuse, and read how to undo the merge

`git merge --no-verify` skips the hook that would have refused the merge, and makes the merge commit.

```sh
git switch -q -c later main~1
printf 'See DEC-9.\n' > LATER.md
git add LATER.md && git commit -q --no-verify -m "Cite DEC-9"
git switch -q main
git merge -q --no-ff --no-edit --no-verify later 2> /dev/null
```

```console
$ tessr system post-merge  # exits 1
1 finding in 1 file
tessr: error[E-CITE-UNKNOWN]: LATER.md:1:5: DEC-9 was never allocated, though the ledgers were just fetched; expected an id up to DEC-1, found DEC-9.
  did you mean: tessr brief DEC-1
                "Use git"
  next: correct the id
stamp: commit f496523828d4 · default branch 203da6d45812 · ledgers 925be45cf080 (fetched by this run)
tessr: CI will refuse this merge commit; undo or repair it before you push
next: undo the merge: git reset --merge ORIG_HEAD; or repair the finding and commit the repair
```
