# EX-3 — tessr setup detect

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n**Status:** accepted\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\n**Status:** proposed\n\n## Decision\n\nCache every read.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Write into the configuration the Entry shape the files already share

```console
$ tessr setup detect --shape
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -15,3 +15,12 @@
 [registries.decisions.storage]
 kind = "directory"
 path = "docs/decisions"
+
+[registries.decisions.shape]
+headings = "closed"
+
+[[registries.decisions.shape.sections]]
+title = "Decision"
+
+[[registries.decisions.shape.fields]]
+name = "Status"
wrote the working-tree configuration (not committed)
decisions: file_name {PREFIX}-{n}.md (unchanged)
  2 numbered, DEC-1 to DEC-2
  document form: the default (no document table)
  shape: 2 entries, the longest 7 lines
  shape: the largest entry 83 bytes, the largest own text of a heading 45 bytes, the most direct child sections 1
  shape: section Decision, the longest 3 lines
configuration: working tree (detect proposes against it); declared set from default branch at cb2e3865e028
next: git add .tessera/registries.toml && git commit -m "Change Tessera registries" -- .tessera/registries.toml && git push origin main
```

## 3. See how one Registry's files fit its Entry shape, writing nothing

```console
$ tessr setup detect decisions --shape --plan
no change to the configuration
decisions: file_name {PREFIX}-{n}.md (unchanged)
  2 numbered, DEC-1 to DEC-2
  document form: the default (no document table)
  shape: 2 entries, the longest 7 lines
  shape: the largest entry 83 bytes, the largest own text of a heading 45 bytes, the most direct child sections 1
  shape rule fields.Status: refuses no entry
  shape rule sections.Decision: refuses no entry
  shape rule headings: refuses no entry
configuration: working tree (detect proposes against it); declared set from default branch at cb2e3865e028
```
