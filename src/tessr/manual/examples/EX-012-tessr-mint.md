# EX-12 — tessr mint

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

## 2. Number a new decision record

```console
$ tessr mint decisions "Use Postgres for the ledger"
DEC-2	docs/decisions/DEC-2.md
```

## 3. Number several decision records at once, in the order typed

```console
$ tessr mint decisions "Cache reads" --also "Queue writes"
DEC-3	docs/decisions/DEC-3.md
DEC-4	docs/decisions/DEC-4.md
```

## 4. See the number and the file a mint would write, writing nothing

```console
$ tessr mint decisions "Use Postgres" --plan
would mint DEC-5	docs/decisions/DEC-5.md
# DEC-5 — Use Postgres
configuration: default branch at 203da6d45812
```

## 5. Mistype a Registry's key, and read the declared one

```console
$ tessr mint decision "Use Postgres"  # exits 1
```

```stderr
tessr: error[E-MINT-REGISTRY]: decision: unknown registry; expected one of decisions, found "decision".
  did you mean: tessr mint decisions "Use Postgres"
  next: tessr mint decisions "Use Postgres"
```
