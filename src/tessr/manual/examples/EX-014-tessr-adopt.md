# EX-14 — tessr adopt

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

## 2. Give a file already there the number its name states, in place

```sh
printf '# DEC-7 — Cache reads\n' > docs/decisions/DEC-7.md
```

```console
$ tessr adopt docs/decisions/DEC-7.md
adopted DEC-7	docs/decisions/DEC-7.md
skipped DEC-2 to DEC-6: tessr mint never grants them; a file that states one is still adopted at it
```

## 3. Leave another file's grant to tessr sync

```sh
printf '# DEC-9 — Sign releases\n' > docs/decisions/DEC-9.md
```

```console
$ tessr adopt docs/decisions/DEC-9.md --provisional
appended to .tessera/moves: draft	DEC-draft-b11910-1	docs/decisions/DEC-9.md
wrote .tessera/moves (not committed); tessr sync adopts each in its turn
```
