# EX-31 — tessr system graph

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

## 2. Count the nodes, citations and names of the working tree's graph

```console
$ tessr system graph
format 2: 1 node, 0 citations, 0 names
stamp: worktree 203da6d45812 · default branch 203da6d45812 · ledgers 925be45cf080
```

## 3. Write the Knowledge graph as JSON to a file, for an exporter

```console
$ tessr system graph --json > graph.json
```
