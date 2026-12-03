# EX-39 — tessr ledger restore

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/records
printf '# REC-1 — Use git\n' > docs/records/REC-1.md
printf '# REC-2 — Use git and a remote\n' > docs/records/REC-2.md
git add . && git commit -q -m "Two records"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr setup declare docs/records --key rec --prefix REC > /dev/null
git add . && git commit -q -m "Declare the records"
git push -q origin main
tessr setup converge > /dev/null
tessr retire REC-1 --by REC-2 --now > /dev/null
```

## 2. See what a restore would return, and its digest, writing nothing

REC-1 was retired by mistake. The plan names the Ledger commit it undoes and the successor it removes.

```console
$ tessr ledger restore REC-1 --plan
restore REC-1: retired -> active
undoes: Retire REC-1 (905ad4751cbe)
removes the successor of REC-1: REC-2
returns with it: nothing
stands: citations rewritten to REC-2 stay as written
digest ee7ba2bc59e7a6cb
configuration: default branch at 1a6136871d43
next: to draft it: tessr ledger restore REC-1; to restore it at once: tessr ledger restore REC-1 --now --confirm rec --digest ee7ba2bc59e7a6cb
```

## 3. Apply it: the same number returns to the same document

The digest typed is the one the plan printed, with the Registry's key.

```console
$ tessr ledger restore REC-1 --now --confirm rec --digest ee7ba2bc59e7a6cb
restored REC-1: active, ledger 65d92d586efe
```

## 4. Ask to restore an Entry that is active, and read why nothing changes

```console
$ tessr ledger restore REC-2 --plan  # exits 1
```

```stderr
tessr: error[E-RESTORE-STATE]: REC-2: REC-2 is active: nothing to restore; expected a retired entry, or a retired or released name, found REC-2 active.
  next: nothing to restore; to read it: tessr resolve REC-2
```
