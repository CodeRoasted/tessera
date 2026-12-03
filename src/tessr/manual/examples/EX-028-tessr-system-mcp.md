# EX-28 — tessr system mcp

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

## 2. See whether this clone's MCP door is open

```console
$ tessr system mcp status
open
```

## 3. Close the MCP door at once: it refuses every request

```console
$ tessr system mcp close
closed
```

## 4. Open the MCP door again

```console
$ tessr system mcp open
open
```
