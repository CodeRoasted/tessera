# EX-24 — tessr registry move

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

## 2. Move a Registry's files to another folder, keeping every number

```console
$ tessr registry move decisions --path docs/adr
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -14,4 +14,4 @@
 
 [registries.decisions.storage]
 kind = "directory"
-path = "docs/decisions"
+path = "docs/adr"
git mv docs/decisions/DEC-1.md docs/adr/DEC-1.md
staged .tessera/registries.toml (not committed)
```

## 3. See a move to another folder, writing nothing

```sh
git add . && git commit -q -m "Move the decisions to docs/adr"
```

```console
$ tessr registry move decisions --path docs/records --plan
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -14,4 +14,4 @@
 
 [registries.decisions.storage]
 kind = "directory"
-path = "docs/adr"
+path = "docs/records"
git mv docs/adr/DEC-1.md docs/records/DEC-1.md
configuration: default branch at 8b9ef9df4b75, decisions as the working tree declares it
```
