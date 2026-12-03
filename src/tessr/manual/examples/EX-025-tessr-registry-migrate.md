# EX-25 — tessr registry migrate

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions docs/roadmap
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n' > docs/decisions/DEC-2.md
printf '# RM-1 — Serve reads from a cache\n\n## Goal\n\nAnswer every read without a fetch.\n' > docs/roadmap/RM-1.md
git add . && git commit -q -m "First decisions and roadmap item"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Rewrite a Registry's documents into its newly declared Document form

```sh
printf '\n[registries.decisions.document]\nkind = "markdown"\n\n[[registries.decisions.document.labels]]\non = "heading"\nshape = "token"\nsyntax = " {{#{label}}}"\nat = "end"\nrequired = true\n' >> .tessera/registries.toml
```

```console
$ tessr registry migrate decisions
--- a/docs/decisions/DEC-1.md
+++ b/docs/decisions/DEC-1.md
@@ -1,5 +1,5 @@
 # DEC-1 — Use git
 
-## Decision
+## Decision {#decision}
 
 Keep every document in git.
appended to .tessera/moves: section	DEC-1.decision	Decision	DEC-1.decision	Decision	6f1aa958275c53f28f6e3358c8e3e0aae21a0597
wrote docs/decisions/DEC-1.md (not committed)
wrote .tessera/moves (not committed)
wrote .tessera/.gitattributes (not committed)
```

## 3. See what a migration would rewrite, writing nothing

A migration refuses to write a file that holds an uncommitted change, so the first rewrite is committed before the
next is planned.

```sh
git add . && git commit -q -m "Label each decision's sections"
printf '\n[registries.roadmap.document]\nkind = "markdown"\n\n[[registries.roadmap.document.labels]]\non = "heading"\nshape = "token"\nsyntax = " {{#{label}}}"\nat = "end"\nrequired = true\n' >> .tessera/registries.toml
```

```console
$ tessr registry migrate roadmap --plan
--- a/docs/roadmap/RM-1.md
+++ b/docs/roadmap/RM-1.md
@@ -1,5 +1,5 @@
 # RM-1 — Serve reads from a cache
 
-## Goal
+## Goal {#goal}
 
 Answer every read without a fetch.
would append to .tessera/moves: section	RM-1.goal	Goal	RM-1.goal	Goal	0a5b858a3953ff54cb2ae0347cd6ee7780123d57
configuration: default branch at 477ec6c6251a, target working tree; your working tree's .tessera/registries.toml differs, and takes effect once it lands on origin/main
```
