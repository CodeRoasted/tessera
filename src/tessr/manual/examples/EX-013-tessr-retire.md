# EX-13 — tessr retire

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. End an Entry, naming the Entry that replaces it

The retirement is a line of `.tessera/moves`: commit it and land it, and `tessr sync` records it. Every reader then
reads the Entry retired. Only `tessr ledger restore` returns it, and `tessr ledger reset` keeps a retired number
retired.

```console
$ tessr retire DEC-1 --by DEC-2
DEC-1	retired	(superseded by DEC-2)
drafted in .tessera/moves (not committed): retire	DEC-1	0	DEC-2
```

## 3. End an Entry minted by mistake, before it lands

```sh
tessr mint decisions "Use Redis" > /dev/null
```

```console
$ tessr retire DEC-3 --reason "Minted by mistake"
DEC-3	retired	Minted by mistake
drafted in .tessera/moves (not committed): retire	DEC-3	0		Minted by mistake
```

## 4. See what a retirement would record, writing nothing

```console
$ tessr retire DEC-2 --force --plan
would retire DEC-2 "Cache reads"
configuration: default branch at 8faf2cf54204
```

## 5. Retire an Entry the Default branch binds, and read the two ways to end it

```console
$ tessr retire DEC-2  # exits 1
```

```stderr
tessr: error[E-RETIRE-BOUND]: DEC-2: origin/main binds DEC-2 at docs/decisions/DEC-2.md, and a retirement ends it for every reader; expected a successor named with --by, or --force to withdraw it, found neither.
  next: if DEC-2 is superseded: tessr retire DEC-2 --by <its successor>; if it is withdrawn for good: tessr retire DEC-2 --force
```

## 6. End an Entry in the Ledger at once

`--now` records the retirement in the Ledger and drafts no line. The line section 2 drafted states the same act, so it
is now inert, and the next `tessr sync` deletes it.

```console
$ tessr retire DEC-1 --by DEC-2 --now
DEC-1	retired	(superseded by DEC-2)
```

## 7. In a tree that drafts, --now is refused with the same act drafted

While a branch drafts, nothing it runs writes the Ledger: an act with `--now` is refused, and its `next:` is the same
act without `--now`, which drafts it.

```sh
git switch -q -c agent-work
tessr draft start > /dev/null
git add .tessera && git commit -q -m "Draft every act"
```

```console
$ tessr retire DEC-2 --force --now  # exits 1
```

```stderr
tessr: error[E-DRAFT-SHARED]: --now: this tree drafts, and this command writes what others share, which nothing does before the draft is validated; expected a tree that does not draft, found the line "drafting" at .tessera/moves:1.
  next: tessr retire DEC-2 --force
```
