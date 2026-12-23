# EX-35 — tessr system fetch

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

## 2. Bring the remote's ledgers and Default branch to this clone

```console
$ tessr system fetch
fetched from origin: default branch main unchanged
  decisions  ledger unchanged
configuration: default branch at 203da6d45812
```

## 3. Print the git fetch it would run, running nothing

```console
$ tessr system fetch --plan
git fetch --prune --end-of-options origin '+refs/heads/main:refs/remotes/origin/main' '+refs/tessera/alloc/*:refs/tessera/fetched/origin/*' '+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*' '+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*' '+refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*' '+refs/tessera/identity*:refs/tessera/fetched-identity/origin*'
configuration: default branch at 203da6d45812
```
