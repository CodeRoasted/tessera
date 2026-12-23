# EX-16 — tessr check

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
