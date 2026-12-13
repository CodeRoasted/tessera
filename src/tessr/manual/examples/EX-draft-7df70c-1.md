# EX-draft-7df70c-1 — tessr system identity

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

## 2. Give the repository its fingerprint

```console
$ tessr system identity
0eeb59768c362ba57e2ed31dab358e78208dffcc
```

## 3. Every later run prints the same one, and creates nothing

```console
$ tessr system identity --json
{"coordinate":"203da6d458121c4b13463394e4a18b736099b8cf","created":false,"engine_version":"<version>","identity":"0eeb59768c362ba57e2ed31dab358e78208dffcc"}
```
