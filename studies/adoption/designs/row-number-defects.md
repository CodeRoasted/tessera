# Defects of today's build in rows, apart from the design

They stand on main whether or not `row-number` is accepted, under `key = "id"`, `key = "text"` and heading rows, where Tessera counts.
Run on 2026-12-23, build `3a7544fe983f`, local bare remotes. Defects 8 and 9 of `defects.md` have their scripts there.

| # | Under | What happens, every check green | The promise | Repaired by |
|---|---|---|---|---|
| D1 | `"id"`, headings | A row written by hand takes a number granted to a row of another branch, and lands | **broken** | nobody here: the second block of defect 1 in `defects.md`, for rows |
| D2 | `"id"` | A row written by hand keeps a number that landed meanwhile, by a conflict resolved for it | **broken** | nobody here |
| D3 | `"id"`, headings | A new row stands under a retired number | **broken** | nobody here |
| D4 | `"text"` to `"id"` | Every id moves to the row whose cell states it; `tessr sync` then records it (the review ran it) | **broken** | `ADR-draft-4b6ca5-10` |
| D5 | `"id"`, one large number | `tessr init` counts up to it: 30 s for 20,000,000; no answer in 90 s for 1,869,902,947 | kept | `ADR-draft-4b6ca5-10` |
| D6 | any File registry with a long history | The first check of a tree that lacks a granted row parses every version of the file: 56 s of processor time for slips' 1,416 | kept | `ADR-draft-4b6ca5-10`, for ids; a text key keeps the cost |
| D9 | `"text"` to `"id"` | A row deleted or retitled in the commit that changes the form reads as pending (run by the judge) | kept | `ADR-draft-4b6ca5-10` |
| D7 | `"id"`, `"text"` | `rows.column` changed to a column that holds the ids, or the text keys, exchanged: every id moves (run by the tester, and by the judge for text) | **broken** | `ADR-draft-4b6ca5-10` |
| D8 | `"id"` | `tessr ledger restore` of a row not on the Default branch: its `next:` reads `commit COIN-2's document at , land that commit`, the place left empty (run by the tester) | kept | nobody here |
| 8 | `"text"` | One key minted twice, one row with two ids | kept to the letter | `ADR-draft-4b6ca5-10` |
| 9 | all | One repeated key blocks every row | kept | `ADR-draft-4b6ca5-10` |

**Why D1 to D3 have no repair here.** In a Registry that counts, a number is granted before its row lands, so the author's branch and a
stranger's both state a number that the Default branch lacks, and nothing in the tree tells them apart. That needs a
witness of the row, which the review showed to be a design of its own (B1, B3, B4). It belongs with the repair of defect 1, which has
the same question for files. This repository's rulings and criteria are heading rows, so it is exposed.

## The commands
Paste the prelude once, then any block.
```bash
export W=$(mktemp -d) GIT_CONFIG_GLOBAL=/dev/null GIT_{AUTHOR,COMMITTER}_NAME=t GIT_{AUTHOR,COMMITTER}_EMAIL=t@t
land() { git add -A; git commit -q --no-verify -m x; git push -q origin HEAD:main; git remote set-head origin main; }
form() { printf '%s\n' 'schema = 15' '[project]' 'name = "r"' '[allocator]' 'remote = "origin"' '[registries.coins]' \
 'prefix = "COIN"' 'title = "Coins"' 'counter_start = 1' '[registries.coins.storage]' 'kind = "file"' \
 'path = "docs/coins.md"' '[registries.coins.rows]' "$1" > .tessera/registries.toml; }
new() { mkdir $W/$1; cd $W/$1; git init -q --bare -b main r.git; git init -q -b main a; cd a; git remote add origin ../r.git
 mkdir -p .tessera docs; form "$2"; printf "$3" > docs/coins.md; land; tessr init >/dev/null; land; }
two() { cd ..; git clone -q r.git b; cd b; tessr setup hooks >/dev/null; tessr system fetch >/dev/null; }
see() { tessr check; tessr brief COIN-$1 | grep node; }
stop() { for d in $W/*/*/; do [ -e $d/.git ] && (cd $d; tessr system engine stop); done; }
ID=$'on = "table"\ncolumn = "Type"\nkey = "id"\ntitle_column = "Name"'; TEXT=$'on = "table"\ncolumn = "Type"\nkey = "text"'
HEAD=$'on = "heading"\nlevel = 2'; T='| Type | Name |\n|---|---|\n'
```
**D1**, a table, then headings:
```bash
new d1 "$ID" "$T| COIN-1 | Alpha |\n"; two; cd ../a; git checkout -qb fa; tessr mint coins Gamma
cd ../b; tessr system fetch >/dev/null; echo '| COIN-2 | Delta |' >> docs/coins.md; tessr adopt docs/coins.md
git add -A; git commit -qm b; git push -q origin main; see 2
new d1h "$HEAD" '# C\n\n## COIN-1 — Alpha\n'; two; cd ../a; git checkout -qb fa; tessr mint coins Gamma
cd ../b; tessr system fetch >/dev/null; printf '\n## COIN-2 — Delta\n' >> docs/coins.md
git add -A; git commit -qm b; git push -q origin main; see 2; stop
```
**D2**, with git's own merge in place of the union line:
```bash
new d2 "$ID" "$T| COIN-1 | Alpha |\n"; two; cd ../a; tessr mint coins Gamma; land
cd ../b; git checkout -qb fb; git fetch -q; tessr system fetch >/dev/null; echo '/docs/coins.md merge=text' > .git/info/attributes
echo '| COIN-2 | Delta |' >> docs/coins.md; git add -A; git commit -qm b; tessr check
git merge -q origin/main; git checkout --ours docs/coins.md; git add -A; git commit -qm m; git push -q origin fb:main; see 2; stop
```
**D3**, a table, then headings:
```bash
new d3 "$ID" "$T| COIN-1 | Alpha |\n| COIN-2 | Beta |\n"; tessr retire COIN-2 --force --now; sed -i '/COIN-2/d' docs/coins.md
git add -A; git commit -qm del; git push -q origin main; echo '| COIN-2 | Zeta |' >> docs/coins.md
git add -A; git commit -qm z; see 2; tessr status coins | grep COIN-2
new d3h "$HEAD" '# C\n\n## COIN-1 — Alpha\n\n## COIN-2 — Beta\n'; tessr retire COIN-2 --force --now; sed -i '/COIN-2/d' docs/coins.md
git add -A; git commit -qm del; git push -q origin main; printf '\n## COIN-2 — Zeta\n' >> docs/coins.md
git add -A; git commit -qm z; see 2; tessr status coins | grep COIN-2; stop
```
**D4**:
```bash
new d4 "$TEXT" "$T| COIN-2 | Alpha |\n| COIN-1 | Beta |\n"; tessr adopt docs/coins.md; form "$ID"; git add -A; git commit -qm f; see 1; stop
```
**D5**:
```bash
time new d5 "$ID" "$T| COIN-1 | Alpha |\n| COIN-20000000 | Big |\n"; stop
```
