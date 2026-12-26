# EX-1 — tessr init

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
```

## 2. Write the draft configuration from the folders already there

```console
$ tessr init --defaults
drafted .tessera/registries.toml
default branch: main
drafted decisions at docs/decisions: 1 file, {PREFIX}-{n}.md
  1 numbered, DEC-1
wrote .git/hooks/pre-commit
wrote .git/hooks/pre-merge-commit
wrote .git/hooks/post-merge
wrote .git/hooks/post-rewrite
wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers
next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr init
```

## 3. Create each Registry's Ledger, once the draft is on the Default branch

It asks first, and `y` is typed here. In a fork or a copy, answer no.

```sh
git add .tessera && git commit -q -m "Declare Tessera registries" && git push -q origin main
```

```console
$ tessr init
unchanged .tessera/registries.toml
valid (default)
created ledger decisions refs/tessera/alloc/decisions
adopted 1 in decisions
unchanged .git/hooks/pre-commit
unchanged .git/hooks/pre-merge-commit
unchanged .git/hooks/post-merge
unchanged .git/hooks/post-rewrite
unchanged remote.origin.fetch
for coding agents: instructions, skills and the Claude Code plugin
next: tessr setup agents
```

```stderr
origin (../remote.git) holds no ledger of decisions. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N] y
```

## 4. See what a run would write, writing nothing

Before a configuration is there, it prints the whole draft. With one there, it leaves the file unchanged. Here a
Global registry is declared after the first run: the plan names the Ledger a run would create, and each name that
Ledger would bind with the count of its citations. Its `would write union merge` line names the Global registry's file,
`docs/names.md`: a run would add that file's `merge=union` line to the root `.gitattributes`, so that when two branches
each add a row to it, git's merge keeps both rows. `tessr setup declare` creates `docs/names.md` with its table's
header, so the setup only appends a row.

```sh
tessr setup declare docs/names.md --global > /dev/null
printf '| Knowledge base | | What tessr answers from. |\n' >> docs/names.md
printf '\nThe Knowledge base holds every decision.\n' >> docs/decisions/DEC-1.md
git add . && git commit -q -m "Declare the global registry" && git push -q origin main
```

```console
$ tessr init --plan
unchanged .tessera/registries.toml
valid (default)
would ask: origin (../remote.git) holds no ledger of lexicon. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N]
would create ledger lexicon refs/tessera/alloc/lexicon
  would bind "Knowledge base" to TERM-1: 1 citation in 1 file
would write union merge lexicon docs/names.md
unchanged .git/hooks/pre-commit
unchanged .git/hooks/pre-merge-commit
unchanged .git/hooks/post-merge
unchanged .git/hooks/post-rewrite
unchanged remote.origin.fetch
configuration: default branch at 000c295f814f
```
