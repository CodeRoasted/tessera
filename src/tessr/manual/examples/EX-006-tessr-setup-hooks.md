# EX-6 — tessr setup hooks

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git clone -q ../remote.git ../teammate
cd ../teammate && mkdir -p docs/decisions && printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
cd ../teammate && git add . && git commit -q -m "First decision" && git push -q -u origin main
cd ../teammate && git remote set-head origin --auto > /dev/null && tessr init --defaults > /dev/null
cd ../teammate && git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
cd ../teammate && tessr init > /dev/null && tessr system engine stop > /dev/null
git clone -q ../remote.git .
```

## 2. Install the hooks that check every commit, in a new clone

```console
$ tessr setup hooks
wrote .git/hooks/pre-commit
wrote .git/hooks/pre-merge-commit
wrote .git/hooks/post-merge
wrote .git/hooks/post-rewrite
wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers
next: tessr system fetch
```
