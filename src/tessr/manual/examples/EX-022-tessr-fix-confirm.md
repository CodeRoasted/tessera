# EX-22 — tessr fix confirm

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\n## Decision {#decision}\n\nKeep every document in git.\n\n## Consequences {#consequences}\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Cache reads\n\nReads follow DEC-1.decision.\n\nA cache is within what DEC-1.consequences allows.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Record that a renamed section is the one its citers meant

```sh
printf '# DEC-1 — Use git\n\n## Where documents live {#decision}\n\nKeep documents and plans in git.\n\n## Consequences {#consequences}\n\nA clone holds them all.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix confirm DEC-1.decision
appended to .tessera/moves: confirm	DEC-1.decision	Decision	Where documents live	6f1aa958275c53f28f6e3358c8e3e0aae21a0597
wrote .tessera/moves (not committed)
```

## 3. See the line a confirmation would record, writing nothing

```sh
printf '# DEC-1 — Use git\n\n## Where documents live {#decision}\n\nKeep documents and plans in git.\n\n## Costs {#consequences}\n\nEvery clone holds every document.\n' > docs/decisions/DEC-1.md
```

```console
$ tessr fix confirm --plan DEC-1.consequences
would append to .tessera/moves: confirm	DEC-1.consequences	Consequences	Costs	6c4eaae4af9e5f03295001e2aadca27016f67ccf
configuration: default branch at 601460b55873
```
