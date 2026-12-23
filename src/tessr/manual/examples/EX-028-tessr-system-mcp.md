# EX-28 — tessr system mcp

## 1. Setup

```sh
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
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
