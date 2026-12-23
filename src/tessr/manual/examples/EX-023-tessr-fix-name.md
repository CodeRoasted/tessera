# EX-23 — tessr fix name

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
tessr setup declare docs/names.md --global > /dev/null
git add . && git commit -q -m "Declare the global registry" && git push -q origin main
printf '| Knowledge base | | What tessr answers from. |\n| Read cache | | The answers kept between two fetches. |\n' >> docs/names.md
tessr setup converge > /dev/null
tessr adopt docs/names.md > /dev/null
printf '# Acme\n\nThe Knowledge base is rebuilt after every fetch.\n\nThe Read cache is emptied with it.\n' > README.md
git add . && git commit -q -m "Name the Knowledge base and the Read cache" && git push -q origin main
```

## 2. Rewrite each Citation of a retired name to its successor

```sh
tessr retire --name "Knowledge base" --by "Knowledge graph" --now > /dev/null
printf '| Name | Aliases | Meaning |\n|---|---|---|\n| Knowledge graph | | What tessr answers from. |\n| Read cache | | The answers kept between two fetches. |\n' > docs/names.md
git add docs/names.md
```

```console
$ tessr fix name
--- a/README.md
+++ b/README.md
@@ -1,5 +1,5 @@
 # Acme
 
-The Knowledge base is rebuilt after every fetch.
+The Knowledge graph is rebuilt after every fetch.
 
 The Read cache is emptied with it.
rewrote "Knowledge base" -> "Knowledge graph" at README.md:3:5
wrote README.md (not committed)
```

## 3. See what is left to rewrite, writing nothing

```sh
tessr retire --name "Read cache" --by "Answer cache" --now > /dev/null
printf '| Name | Aliases | Meaning |\n|---|---|---|\n| Knowledge graph | | What tessr answers from. |\n| Answer cache | | The answers kept between two fetches. |\n' > docs/names.md
git add docs/names.md
```

```console
$ tessr fix name --plan
--- a/README.md
+++ b/README.md
@@ -2,4 +2,4 @@
 
 The Knowledge graph is rebuilt after every fetch.
 
-The Read cache is emptied with it.
+The Answer cache is emptied with it.
would rewrite "Read cache" -> "Answer cache" at README.md:5:5
configuration: default branch at cdff4df05bdd
```
