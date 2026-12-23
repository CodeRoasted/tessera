# EX-36 — tessr system pre-commit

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

## 2. Run the commit hook's check on what is staged: nothing found, exit 0

```sh
printf 'See DEC-1.\n' > README.md
git add README.md
```

```console
$ tessr system pre-commit
```

## 3. Run it on a commit citing a number never granted, and read the finding

The hook prints `check`'s finding and its stamp together on standard output, in the order git shows them.

```sh
printf 'See DEC-9.\n' > README.md
git add README.md
```

```console
$ tessr system pre-commit  # exits 1
1 finding in 1 file
tessr: error[E-CITE-UNKNOWN]: README.md:1:5: DEC-9 was never allocated, though the ledgers were just fetched; expected an id up to DEC-1, found DEC-9.
  did you mean: tessr brief DEC-1
                "Use git"
  next: correct the id
stamp: staged 203da6d45812, 1 path differs (e762a9e40667) · default branch 203da6d45812 · ledgers 925be45cf080 (fetched by this run)
```
