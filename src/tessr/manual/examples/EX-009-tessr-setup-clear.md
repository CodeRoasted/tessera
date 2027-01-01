# EX-9 — tessr setup clear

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

## 2. See what clearing Tessera would remove

```console
$ tessr setup clear --plan
clear acme (remote origin)
delete .tessera/registries.toml
delete .git/hooks/pre-commit, which tessr setup hooks wrote
delete .git/hooks/pre-merge-commit, which tessr setup hooks wrote
delete .git/hooks/post-merge, which tessr setup hooks wrote
delete .git/hooks/post-rewrite, which tessr setup hooks wrote
remove remote.origin.fetch +refs/tessera/alloc/*:refs/tessera/fetched/origin/*, which tessr setup hooks wrote
remove remote.origin.fetch +refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*, which tessr setup hooks wrote
remove remote.origin.fetch +refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*, which tessr setup hooks wrote
remove remote.origin.fetch +refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*, which tessr setup hooks wrote
delete .git/tessera/, once the engine stops
delete refs/tessera/fetched/origin/decisions at 3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e
kept: the ledgers of decisions on origin, so an installation later goes on counting
```
