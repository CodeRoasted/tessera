# EX-33 — tessr system engine stop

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

## 2. Stop this clone's engine; the next command that needs one starts it

```console
$ tessr system engine stop
engine stopped
```

## 3. Stop the engine of a knowledge folder, named by its folder

The engine reads a knowledge folder once, when it starts, so a change to the folder takes effect once that engine stops.
`--kb` names the folder from anywhere, inside a clone too. Here no engine runs for it yet.

```sh
mkdir ../kb
```

```console
$ tessr system engine stop --kb ../kb
no engine running
```
