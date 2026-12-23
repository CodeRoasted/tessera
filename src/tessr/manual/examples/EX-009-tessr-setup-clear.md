# EX-9 — tessr setup clear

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

## 2. See what clearing Tessera would remove, and the digest that confirms it

```console
$ tessr setup clear --plan
clear acme (remote origin)
reads 203da6d458121c4b13463394e4a18b736099b8cf on the default branch main
delete .tessera/registries.toml
delete .git/hooks/pre-commit, which tessr setup hooks wrote
delete .git/hooks/pre-merge-commit, which tessr setup hooks wrote
delete .git/hooks/post-merge, which tessr setup hooks wrote
digest dfe6dcb7bf392b73
after main declares no registry: delete refs/tessera/alloc/decisions at 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e on origin
```
