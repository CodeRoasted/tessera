# EX-40 — tessr draft start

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
git checkout -q -b cache
```

## 2. Draft every act of a branch

From then on every act of the branch is drafted, and nothing the branch runs writes the Ledger until you review it
and validate it with `tessr draft stop` (section 4).

```console
$ tessr draft start
drafting: every act of this tree is drafted from now on
wrote .tessera/moves (not committed)
wrote .tessera/.gitattributes (not committed)
next: git add .tessera/moves .tessera/.gitattributes && git commit -m "Draft every act" -- .tessera/moves .tessera/.gitattributes
```

## 3. Start again: the line is written once

```console
$ tessr draft start
drafting: .tessera/moves already holds the line "drafting"
next: git add .tessera/moves .tessera/.gitattributes && git commit -m "Draft every act" -- .tessera/moves .tessera/.gitattributes
```

## 4. Leave the mode before the branch lands, and the next branch starts afresh

On the branch, a mint writes a draft under a Provisional id and spends no number. Once you have reviewed the
branch, validate it: `tessr draft stop` gives the draft its number and deletes the line `drafting`, which never lands
on the Default branch. A branch forked from the Default branch afterwards holds no line, so `tessr draft start` writes
it again.

```sh
git add .tessera && git commit -q -m "Draft every act"
tessr mint decisions "Cache reads" > /dev/null
git add docs/decisions && git commit -q -m "Draft: cache reads"
tessr draft stop > /dev/null
git add -A && git commit -q -m "Validate the draft"
git checkout -q main
git merge -q --no-ff cache -m "Land cache"
git push -q origin main
tessr sync > /dev/null
git checkout -q -b expiry
```

```console
$ tessr draft start
drafting: every act of this tree is drafted from now on
wrote .tessera/moves (not committed)
next: git add .tessera/moves && git commit -m "Draft every act" -- .tessera/moves
```

## 5. An agent's branch

If you let an agent handle Tessera, you should probably draft. Before it begins, start a branch for it, start drafting
and commit the line, as the `next:` says: `git switch -c agent-work && tessr draft start && git add .tessera && git
commit -m "Draft every act"`. Every act it runs is then drafted, and an act with `--now` is refused with the same act,
drafted, as its `next:` (EX-13). When its work is done, you review `tessr draft stop --plan` and validate the
draft with `tessr draft stop`; `policy.draft = "all"` on your Default branch makes every branch draft.

```sh
rm .tessera/moves
git checkout -q main
git switch -q -c agent-work
```

```console
$ tessr draft start
drafting: every act of this tree is drafted from now on
wrote .tessera/moves (not committed)
next: git add .tessera/moves && git commit -m "Draft every act" -- .tessera/moves
```
