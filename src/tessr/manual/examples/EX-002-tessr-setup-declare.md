# EX-2 — tessr setup declare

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

## 2. Declare a Registry over a folder of notes already there

```sh
mkdir -p docs/notes
printf '# NOTE-1 — Hello\n' > docs/notes/NOTE-1.md
```

```console
$ tessr setup declare docs/notes --prefix NOTE
declared notes at docs/notes: prefix NOTE, title "Notes"
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -15,3 +15,12 @@
 [registries.decisions.storage]
 kind = "directory"
 path = "docs/decisions"
+
+[registries.notes]
+prefix = "NOTE"
+title = "Notes"
+counter_start = 1
+
+[registries.notes.storage]
+kind = "directory"
+path = "docs/notes"
wrote the working-tree configuration (not committed)
notes: file_name {PREFIX}-{n}.md (unchanged)
  1 numbered, NOTE-1
  document form: the default (no document table)
configuration: working tree (detect proposes against it); declared set from default branch at 203da6d45812
next: git add .tessera/registries.toml docs/notes/NOTE-1.md && git commit -m "Declare Tessera registries" -- .tessera/registries.toml docs/notes/NOTE-1.md && git push origin main && tessr setup converge && tessr adopt docs/notes --plan
```

## 3. See the Global registry a glossary file would declare, writing nothing

A declaration lands alone, so the notes' declaration is on the Default branch before this one.

```sh
git add . && git commit -q -m "Declare the notes" && git push -q origin main
printf '| Name | Aliases | Meaning |\n|---|---|---|\n| Widget | | A part. |\n' > docs/glossary.md
```

```console
$ tessr setup declare docs/glossary.md --global --plan
would declare the global registry lexicon over docs/glossary.md: prefix TERM, title "Lexicon", names column Name, aliases column Aliases
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -24,3 +24,14 @@
 [registries.notes.storage]
 kind = "directory"
 path = "docs/notes"
+
+[global]
+key = "lexicon"
+prefix = "TERM"
+title = "Lexicon"
+files = ["docs/glossary.md"]
+
+[global.rows]
+on = "table"
+column = "Name"
+aliases = "Aliases"
configuration: working tree; declared set from default branch at 5fda6fa006ea
```
