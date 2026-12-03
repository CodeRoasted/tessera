# EX-4 — tessr setup validate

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

## 2. Check the Default branch's configuration

```console
$ tessr setup validate
valid (default)
```

## 3. Check the working tree's configuration before committing it

```console
$ tessr setup validate --worktree
valid (worktree)
```

## 4. Check a configuration with a mistyped table, and read the key refused

```sh
printf '\n[registry.notes]\n' >> .tessera/registries.toml
```

```console
$ tessr setup validate --worktree  # exits 1
```

```stderr
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registry: unknown key registry; expected one of schema, project, scopes, allocator, registries, global, citations, links, policy, identity, horizon, mcp, found key registry.
  next: remove registry from .tessera/registries.toml
```
