# Nine more reported defects, judged
Each claim was rebuilt from nothing on 2026-12-23, in throwaway repositories with local bare remotes, by a judge asked to
refute it. The `tessr` on `PATH` says `0.1.0.dev6+unreleased, build 3a7544fe983f`, as in `defects.md`. "The promise" is that
of `defects.md`: `RUL-3` and `ADR-2`. **None of the nine is refuted.** Claims 4, 6 and 8 are narrower than reported.

| # | Verdict | Severity | How a user meets it | In the user guide? | Responsible |
|---|---|---|---|---|---|
| 1 | Holds; the refused author who obeys each `next:` ends there too | critical | ordinary: next number by hand, in a table | no; `UG-6.1` says the contrary | `_judge_file`, `registries/entries.py` |
| 2 | Holds, by a git conflict or by the `next:` of a union merge | critical | ordinary, once a row was written by hand | no; `UG-10` says only that rows merge by themselves | the same |
| 5 | Holds, as 1 | critical | ordinary, as 1 | no | the same |
| 9 | Holds, and goes further: `adopt` grants the number, then loses its answer | high | ordinary: files named by a timestamp, in the first two commands | no | `skipped_runs`, `registries/converge.py` |
| 3 | Holds; a file at the old path passes too | high | uncommon: a retired number taken again by hand | half: `UGD-4` describes it, nobody warns | `_judge_file` and `judge`, `entries.py` |
| 7 | Holds; depends on the alphabet | high | ordinary, wherever two registries nest | no; rule S3 (`UGD-15`) allows the nesting | `owning_registry`, `registries/adoption.py` |
| 8 | Holds, but `check` is red; only the hook is silent | medium | ordinary: a stub left at the old path | half: `UGD-9.1`, "bound … whatever its content" | `judge`, `entries.py` |
| 6 | Holds, through `tessr registry move` too | medium | uncommon: needs a deleted number in the new folder | no; `ADR-5.2`, *Limits*, has it | `removed_rows`, called at creation alone, `converge.py` |
| 4 | Holds when the table's own ids disagree with those adopted | medium | uncommon: one correction of a wrong key | the contrary: `UGD-7.1.14` says that it shows | `_judge_file`, `entries.py` |

One cause serves 1, 2, 3, 4, 5 and 8: an Entry is bound as soon as its path or key exists, "whatever its content". The
Ledger holds the blob of what was granted, and no judgement compares it.

Paste this prelude once, then any block below. Each block makes its own folder.
```bash
export W=$(mktemp -d) GIT_CONFIG_GLOBAL=/dev/null GIT_{AUTHOR,COMMITTER}_NAME=t GIT_{AUTHOR,COMMITTER}_EMAIL=t@t
new() { mkdir $W/$1; cd $W/$1; git init -q --bare -b main r.git; git init -q -b main a; cd a; git remote add origin ../r.git
        mkdir .tessera docs; printf '%s\n' 'schema = 15' '[project]' 'name = "r"' '[allocator]' 'remote = "origin"' > .tessera/registries.toml; }
rows() { printf '%s\n' '[registries.coins]' 'prefix = "COIN"' 'title = "Coins"' 'counter_start = 1' '[registries.coins.storage]' \
         'kind = "file"' 'path = "docs/coins.md"' '[registries.coins.rows]' "$@" >> .tessera/registries.toml; }
table() { rows 'on = "table"' 'column = "Id"' 'key = "id"' 'title_column = "Name"'
          printf '# Coins\n\n| Id | Name |\n|---|---|\n| COIN-1 | Alpha |\n| COIN-2 | Beta |\n' > docs/coins.md; }
reg() { printf '%s\n' "[registries.$1]" "prefix = \"$2\"" "title = \"$1\"" 'counter_start = 1' "[registries.$1.storage]" \
        'kind = "directory"' 'candidates = "named"' "path = \"$3\"" "file_name = \"$4\"" >> .tessera/registries.toml; }
doc() { mkdir -p $(dirname $1); printf "# $2\n\nBody of $2, long enough to differ.\n" > $1; }
land() { git add -A; git commit -q --no-verify -m x; git push -q origin HEAD:main; git remote set-head origin main; }
setup() { land; tessr init >/dev/null; [ -z "$(git status -s)" ] || land; }
two() { cd ..; git clone -q r.git b; cd b; tessr setup hooks >/dev/null; tessr system fetch >/dev/null; }
save() { git add -A; git commit -qm x; }
node() { tessr brief $1 | grep -E '^node|:[0-9]+ · not'; }
stop() { for d in $W/*/*/; do [ -e $d/.git ] && (cd $d; tessr system engine stop); done; }
```
## 1. A hand-written row takes a number granted on another branch
**Holds.** The hook refuses it once, while B's view is older than A's mint. Any fetch makes it green, and the `next:` lines ask
for one. A then finds his number taken, and what he wrote about it now names B's coin.
```bash
new c1; table; setup; two; cd ../a; git checkout -qb fa; tessr mint coins Gamma; echo 'Gamma is COIN-3.' > n.md; save; git push -q origin fa
cd ../b; git checkout -qb fb; echo '| COIN-3 | Delta |' >> docs/coins.md; save                # refused, next: tessr adopt … --plan
tessr adopt docs/coins.md#COIN-3 --plan; tessr system fetch; tessr adopt docs/coins.md#COIN-3
save; git push -q origin HEAD:main; tessr check; node COIN-3
cd ../a; git fetch -q; tessr check; git merge -q origin/main                                 # refused, next: change one of the two rows
sed -i 's/COIN-3 | Gamma/COIN-4 | Gamma/' docs/coins.md; tessr adopt docs/coins.md; save; tessr check; node COIN-3; stop
```
```
tessr: error[E-ADOPT-KNOWN]: docs/coins.md#COIN-3: the row already resolves to COIN-3 …
  next: nothing to adopt: the row is COIN-3; if it is another entry, change its key and adopt the row under its new key
✓ 0 findings
node: COIN-3 "Delta" · coins (Coins) · docs/coins.md:7-7 · bound
✓ 0 findings
node: COIN-3 "Delta" · coins (Coins) · docs/coins.md:8-8 · bound
  n.md:1 · not in a numbered document
```
That `next:` is the only warning. B does not see it if he fetched before he wrote the row, or if he commits again after the fetch:
the hook and `check` then say nothing. For a file, claim 1 of `defects.md` is the same case.
## 2. The other order: a landed number changes row
**Holds**, on `main`, in the two ways a merge can go. Without the union line that `tessr init` asks to commit:
```bash
new c2; table; land; tessr init >/dev/null; two; cd ../a; git checkout -qb fa; tessr mint coins Gamma; git add docs; git commit -qm a
cd ../b; tessr system fetch >/dev/null; git checkout -qb fb; echo '| COIN-3 | Delta |' >> docs/coins.md; git add docs; git commit -qm b
cd ../a; git checkout -q main; git merge -q fa; git push -q origin main; node COIN-3
cd ../b; git fetch -q; git checkout -q .; tessr check; git merge origin/main; git checkout --ours docs/coins.md
git add docs; git commit -qm merge; git push -q origin HEAD:main; tessr check; node COIN-3; stop
```
```
node: COIN-3 "Gamma" · coins (Coins) · docs/coins.md:7-7 · bound
CONFLICT (content): Merge conflict in docs/coins.md
✓ 0 findings
node: COIN-3 "Delta" · coins (Coins) · docs/coins.md:7-7 · bound
```
With the union line (`setup` in place of `land; tessr init`), both rows stay and the merge is refused `E-FORM-ROWS`, `next: change
one of the two rows so that every key is unique`. It does not say which row landed. Changing Gamma to `COIN-4`, then `tessr adopt`,
was tried: `✓ 0 findings` in both clones, and `COIN-3` is Delta.
## 3. A new row under a retired number
**Holds**, before and after `tessr sync`. The retirement needs `--force` or `--by`.
```bash
new c3; table; setup; tessr retire COIN-2 --reason gone --force; sed -i '/Beta/d' docs/coins.md; save; git push -q origin main
tessr sync >/dev/null; save; git push -q origin main; echo '| COIN-2 | Zeta |' >> docs/coins.md; tessr adopt docs/coins.md
save; git push -q origin main; tessr check; tessr status coins; tessr brief COIN-2 | grep -A2 -E '^node|last'; stop
```
```
nothing to adopt
✓ 0 findings
COIN-2 "Zeta" · retired · docs/coins.md:6
node: COIN-2 · coins (Coins) · no file in this tree · retired
== last text, commit e39e6a728b0b (retired) ==
| COIN-2 | Beta |
```
So `status` names the new row and `brief` the old one. `UGD-4` says why for `brief`: "even when its path or key holds something again".
A new file at the retired document's own path is green too; one at another path with that number is refused: both tried.
**Without any retirement**, a commit that deletes the row and adds another under the number is green as well: tried.
## 4. `rows.key` from text to id
**Holds**, when the id column already holds ids in another order than the file's. The change is the right correction of a wrong
declaration, and the ids then agree with the table; what was cited in between changes meaning.
```bash
new c4; table; sed -i 's/"Id"/"Name"/; s/"id"/"text"/; /title_column/d' .tessera/registries.toml
printf '# Coins\n\n| Id | Name |\n|---|---|\n| COIN-2 | Alpha |\n| COIN-1 | Beta |\n' > docs/coins.md; setup; tessr adopt docs/coins.md; node COIN-1
sed -i 's/"Name"/"Id"/; s/"text"/"id"\ntitle_column = "Name"/' .tessera/registries.toml; save; git push -q origin main
tessr check; node COIN-1; tessr sync; node COIN-1; stop
```
```
node: COIN-1 "Alpha" · coins (Coins) · docs/coins.md:5-5 · bound
✓ 0 findings
node: COIN-1 "Beta" · coins (Coins) · docs/coins.md:6-6 · other-kind
recorded move COIN-1 docs/coins.md#alpha -> docs/coins.md#COIN-1
node: COIN-1 "Beta" · coins (Coins) · docs/coins.md:6-6 · bound
```
`UGD-7.1.14` says of such a change: "it shows: rows whose keys change read as unbound or unregistered". Here they do not. When
the rows were not adopted under the text key, the change is refused, `E-ENTRY-UNREGISTERED`: tried.
## 5. Heading rows
**Holds**, as claim 1, and this repository's rulings and criteria are such rows. No union line exists for them, so A's merge is a
git conflict, and claim 2 follows from keeping one side (inferred for headings, run for tables).
```bash
new c5; rows 'on = "heading"' 'level = 2'; printf '# Coins\n\n## COIN-1 — Alpha\n\nA.\n' > docs/coins.md; setup; two
cd ../a; git checkout -qb fa; tessr mint coins Gamma; save; git push -q origin fa; cd ../b; tessr system fetch >/dev/null
printf '\n## COIN-2 — Delta\n\nD.\n' >> docs/coins.md; save; git push -q origin main; tessr check; node COIN-2; stop
```
`✓ 0 findings`, then `node: COIN-2 "Delta" · coins (Coins) · docs/coins.md:7-9 · bound`.
## 6. A path changed to a folder that deleted number 2
**Holds.** The declaration of the same folder from the start keeps the number: a control gave `would mint KEP-3`.
```bash
new c6; reg keps KEP keps/a '{n}-{title}.md'; doc keps/a/1-one.md One; doc keps/b/2-two.md Two; land; git rm -q keps/b/2-two.md; setup
tessr registry move keps --path keps/b; save; git push -q origin main; tessr sync; tessr mint keps Next; save; tessr check; stop
```
`nothing to sync`, `KEP-2	keps/b/2-next.md`, `✓ 0 findings`. The plan and the move say nothing of the number. The first document never was
an Entry, so `RUL-3` is kept; what breaks is the rule that a number the folder's history removed is "never granted again" (`UGD-2`).
## 7. Nested registries: the printed `next:` gives the other's id
**Holds** when the outer registry's key comes first in the alphabet; with the inner one first, `tessr adopt` is right (tried).
```bash
new c7; reg decisions DEC docs '{n}-{title}.md'; reg specs SPEC docs/specs '{n}-{title}.md'; doc docs/1-a.md A; doc docs/specs/1-s.md S; setup
doc docs/specs/2-s.md S2; tessr check; tessr adopt docs/specs/2-s.md --plan
mv docs/specs/2-s.md docs/2-s.md && tessr adopt docs/2-s.md; save; tessr check; tessr mint specs S3 --plan
doc docs/specs/2-t.md T; tessr adopt docs/specs; stop
```
```
E-ENTRY-UNREGISTERED: docs/specs/2-s.md: the file is a candidate of registry specs …   next: tessr adopt docs/specs/2-s.md --plan
error[E-ADOPT-OUTSIDE]: … (registry decisions holds only the files its template, {n}-{title}.md, names) …
  next: to adopt it as DEC-2, the number its name states: mv docs/specs/2-s.md docs/2-s.md && tessr adopt docs/2-s.md --plan
adopted DEC-2	docs/2-s.md
✓ 0 findings
nothing to adopt
```
No number names two documents: one document gets a wrong id, for good. `tessr adopt` takes a new file of `specs` neither by its path nor by
its folder: the last line is the folder's answer while `2-t.md` waits. `tessr mint specs` works. Way out: a key that sorts the inner registry first.
## 8. A new file at the old path of a moved document
**Holds, but not in green.** `check` and CI are red at the moved file; the commit hook is silent when only the new file is in the
commit, and refuses when both are. While the new file is on a branch only, `tessr sync` repairs it: it records the move from `main`,
and the new file is then the one refused. Once the new file has landed, it prints `nothing to sync`. Both tried.
```bash
new c8; reg adr ADR docs/adr '{n}-{title}.md'; doc docs/adr/1-one.md One; doc docs/adr/2-x.md X; echo 'X is ADR-2.' > n.md; setup
git mv docs/adr/2-x.md docs/adr/2-y.md; save; git push -q origin main; tessr check; node ADR-2
printf '# Moved\n\nSee [y](2-y.md).\n' > docs/adr/2-x.md; save; tessr check --tree HEAD; node ADR-2
tessr adopt docs/adr/2-y.md --plan; tessr relink ADR-2 docs/adr/2-y.md; tessr sync; stop
```
```
node: ADR-2 "X" · adr (adr) · docs/adr/2-y.md:1-3 · followed
error[E-ENTRY-UNREGISTERED]: docs/adr/2-y.md: the file is a candidate of registry adr and no ledger row resolves to it …
node: ADR-2 "Moved" · adr (adr) · docs/adr/2-x.md:1-3 · bound
error[E-ADOPT-NUMBER-TAKEN]: docs/adr/2-y.md …   next: rename the file to another number, or adopt it without a number in its name
error[E-RELINK-STATE]: ADR-2: only an unbound or pending entry can be relinked …
recorded move ADR-2 docs/adr/2-x.md -> docs/adr/2-y.md
```
Obeying gives the real document `ADR-3`, and the citation in `n.md` then reads the stub: tried. No line says to remove the new file.
## 9. A large id: every integer is walked
**Holds.** `skipped_runs` lists the skipped numbers one by one for a report. Alone it took 18.5 s for 20 million (4 cores, load 21), so
1.87 billion is about half an hour (inferred). `init --plan` fails alike, and `engine stop` got no answer in 90 s: end the process yourself.
```bash
new c9; table; echo '| COIN-1870000000 | Omega |' >> docs/coins.md; land; time tessr init; git ls-remote origin
kill $(sed 's/.*"pid":\([0-9]*\).*/\1/' .git/tessera/engine.json)
new c9a; reg notes NOTE docs/n '{n}-{title}.md'; doc docs/n/1-a.md A; setup; doc docs/n/20240115103000-b.md B
time tessr adopt docs/n/20240115103000-b.md; kill $(sed 's/.*"pid":\([0-9]*\).*/\1/' .git/tessera/engine.json); sleep 1; tessr status notes; stop
```
```
error[E-ENGINE-LOST]: /v1/init: no answer within the answer bound the engine names … found no answer within 90 seconds
real	1m45.716s                       (the remote holds no Ledger afterwards)
error[E-ENGINE-LOST]: /v1/adopt: … found no answer within 90 seconds.
notes NOTE "notes" · … · counter 20240115103000 · 2 active …
```
The second is worse: the adoption **was** granted, and the counter stays there for good. Two files named by a day (`20240115-a.md`) under a
declared `{n}` make `init` answer after 41 s, `skipped 20240218 numbers`. For names with a time, `tessr` proposes that template itself,
so its own first two commands end there:
```bash
new c9d; rm -r .tessera; doc docs/adr/20240115103000-a.md A; doc docs/adr/20240215103000-b.md B; land
tessr init --defaults; land; time tessr init; kill $(sed 's/.*"pid":\([0-9]*\).*/\1/' .git/tessera/engine.json); stop
```
`2 numbered, ADR-20240115103000 to ADR-20240215103000`, `next: … && tessr init`, then `error[E-ENGINE-LOST]: /v1/init` after 90 s.
