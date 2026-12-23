# Twelve reported defects, judged
Each claim was rebuilt from nothing on 2026-12-23, in throwaway repositories with local bare remotes, by a judge asked to
refute it. The `tessr` on `PATH` says `0.1.0.dev6+unreleased, build 3a7544fe983f`; its installed package is byte for byte
this worktree's `src/tessr`, which equals that of `1c8aa0b8`. "The promise": `RUL-3` says two clones can never receive the
same number; `ADR-2` says no other document may ever receive a number once it names one.

| # | Verdict | Severity | The promise |
|---|---|---|---|
| 1 | Holds, and goes further: the first document can lose its number, every check green | critical | broken (`ADR-2`) |
| 2 | Holds when the renamed files were also edited; refuted for pure renames | high | broken (`ADR-2`) |
| 7 | Holds; a limit `ADR-2` states, which neither the command nor the user guide says | medium | broken across the two remotes |
| 8 | Holds | medium | kept to the letter; the converse fails: one row, two ids |
| 4 | Holds | high | kept; no granted number resolves |
| 3 | Holds; the plan shows the ids, nothing says they differ | high | kept; the wrong number is for good |
| 6 | Holds; `setup declare` gives the right way out | medium | not touched |
| 10 | Holds | medium | touched: a number an unread file states is granted |
| 12 | Holds; `tessr status` does count the links | medium | not touched |
| 5 | Conditional: "only after" is false for the second `init --plan` | low | kept, and the cause of the jump |
| 9 | Holds, by documented design (`UGD-9.5`) | medium | not touched |
| 11 | Mostly refuted: the refusal is right, the second `next:` clears both | low | not touched |
Paste this prelude once, then any block below. Each block makes its own folder.
```bash
export W=$(mktemp -d) GIT_CONFIG_GLOBAL=/dev/null GIT_{AUTHOR,COMMITTER}_NAME=t GIT_{AUTHOR,COMMITTER}_EMAIL=t@t
new() { mkdir $W/$1; cd $W/$1; git init -q --bare -b main r.git; git init -q -b main a; cd a
        git remote add origin ../r.git; mkdir -p docs/adr; }
doc() { mkdir -p docs/adr; printf "# $2\n\nBody of $2, long enough to differ.\n" > docs/adr/$1; }
land() { git add -A; git commit -q --no-verify -m x; git push -q origin HEAD:main; git remote set-head origin main; }
setup() { land; tessr init --defaults >/dev/null; land; tessr init >/dev/null; }
two() { git clone -q r.git b; cd b; tessr setup hooks >/dev/null; tessr system fetch >/dev/null; }
stop() { for d in $W/*/*/; do [ -e $d/.git ] && (cd $d; tessr system engine stop); done; }
```
## 1. The hook tells the second clone to take the first one's number
**Holds.** `UC-4.19` promises the opposite: "the second adoption is refused, and that file is renamed". `adopt` does say
rename; the hook then says `relink`. The first number may come from `adopt` or from `tessr mint`: both were tried.
```bash
new c1; doc 0001-one.md One; setup; cd ..; two; cd ../a; git checkout -qb fa; doc 0003-first.md First
tessr adopt docs/adr/0003-first.md; printf '# One\n\nReplaced by ADR-3, the First.\n' > docs/adr/0001-one.md
git add -A; git commit -qm first; git push -q origin fa
cd ../b; git checkout -qb fb; doc 0003-second.md Second; git add -A
tessr adopt docs/adr/0003-second.md            # E-ADOPT-NUMBER-TAKEN, next: rename the file
git commit -qm second                          # next: tessr relink ADR-3 docs/adr/0003-second.md
tessr relink ADR-3 docs/adr/0003-second.md; git add -A; git commit -qm second
git checkout -q main; git merge -q fb; git push -q origin main; tessr check    # 0 findings
tessr sync; git add -A; git commit -qm rec; git push -q origin main            # the Ledger now says Second
cd ../a; tessr check                           # 0 findings on the first author's branch, before a fetch
git checkout -q main; git fetch -q; git reset -q --hard origin/main; git merge -q --no-edit fa   # refused
git mv docs/adr/0003-first.md docs/adr/0004-first.md; tessr adopt docs/adr/0004-first.md
git add -A; git commit -qm merge; tessr check; tessr brief ADR-1; stop
```
```
recorded move ADR-3 docs/adr/0003-first.md -> docs/adr/0003-second.md
adopted ADR-4	docs/adr/0004-first.md
✓ 0 findings
Replaced by ADR-3, the First.
ADR-3 "Second" · adr · docs/adr/0003-second.md:1 · bound
```
**After both merges**, one tree never binds the number to two documents. Which one keeps it depends on the order:
- Both branches merged before any `tessr sync`, in either order: `check` is red, `E-MOVES-LINE` ("the relink line …
  binds nothing") and `E-ENTRY-UNREGISTERED` for the second file. The first document keeps its number.
- The second lands and `tessr sync` runs before the first lands, as above: the first document **loses** its number for
  good. The refused merge never says that the number was its own. A citation written for it now reads the second document.

**With the default template `{PREFIX}-{n}.md` no wrong advice is needed.** The colliding file has the path the Ledger
recorded, so the hook passes it in silence. Only git's own `add/add` conflict shows it, when the first branch merges:
```bash
new c1t; doc ADR-1.md One; setup; cd ..; two; cd ../a; git checkout -qb fa; tessr mint adr First; git add -A
git commit -qm first; git push -q origin fa; cd ../b; tessr system fetch >/dev/null; git checkout -qb fb
doc ADR-2.md Second; git add -A; git commit -qm second; tessr check; tessr brief ADR-2 | grep node; stop
```
`✓ 0 findings`, then `node: ADR-2 "Second" · … · docs/adr/ADR-2.md:1-3 · bound`.
Cause: `remedy` in `src/tessr/citations/check.py` gives `relink` for a file that states a pending Entry's number. That is
right for the Entry's own file under another name, and wrong for another document.
**Verdict on the promise:** it holds for `mint` and `adopt`, which never grant twice. It does not hold for a `relink`
followed by `sync`, nor for a file written at a recorded path: a number given to one document came to name another.
## 2. A renumbering by renames, then the printed `relink`
**Holds if the files were edited in the same step.** `UG-9.2` reserves `relink` for the same document, so obeying is a
wrong use; but the exact command is what `next:` prints, and `AGENTS.md` orders agents to do what it says.
```bash
new c2; for p in "0001-params Params" "0002-sql SQL"; do set -- $p; { echo "# $2"; echo
  for i in 1 2 3 4 5 6 7 8 9; do echo "$2 line $i."; done; } > docs/adr/$1.md; done
echo 'Params are ADR-1.' > README.md; setup
git rm -q docs/adr/0001-params.md; git mv docs/adr/0002-sql.md docs/adr/0001-sql.md; sed -i 's/line 4/line four/' docs/adr/0001-sql.md     # without this line, the relink is refused
git add -A; git commit -qm renumber
tessr relink ADR-1 docs/adr/0001-sql.md; tessr retire ADR-2 --force; git add -A; git commit -qm renumber
tessr check; tessr brief ADR-1 | grep -E 'node|README'; stop
```
```
  next: tessr relink ADR-1 docs/adr/0001-sql.md
ADR-1	docs/adr/0001-sql.md	(was docs/adr/0001-params.md)
✓ 0 findings
node: ADR-1 "SQL" · … · docs/adr/0001-sql.md:1-11 · relinked
```
git itself reports the file as a rename of `0002-sql.md`, which `tessr` holds under the other id; nothing says so. With pure
renames `tessr` is right: `E-ENTRY-NAME` at each file, and `relink` refuses `E-RELINK-TARGET … found a file of ADR-2`.
## 3. Adoption under a number other than the one the name states
**Holds.** The plan pairs each id with its file, and `UG-2.1` says to read it. But `tessr` has a rule for this
(`withheld … the name states EIP-9, an id of another numbering`), and it misses two-word prefixes and numbers
inside a name. The file beside it that does match is withheld:
```bash
new c3; mkdir t; for f in MASTG-TECH-0058 0x15-V6-Authentication eip-9; do echo "# $f" > t/$f.md; done; land
tessr setup declare t --prefix V; land; tessr init; tessr adopt t --plan; tessr adopt t; tessr check; stop
```
```
would adopt V-1	t/0x15-V6-Authentication.md
would adopt V-2	t/MASTG-TECH-0058.md
withheld	t/eip-9.md	(the name states EIP-9, an id of another numbering; if it is a record of t, adopt it by its path)
```
A template written by hand, `file_name = "MASTG-TECH-{n:04}.md"`, adopts at 58 and mints rightly. No line proposes it.
## 4. The template `#{n} - {title}.md`
**Holds.** `validate` accepts it, `init` adopts, then every Entry is unbound: a locator that starts with `#` is read as a
row. The same `init` says both `adopted 2` and `not adopted: 2`.
```bash
new c4; mkdir s; echo '# Panes' > 's/#532 - Panes.md'; echo '# Tabs' > 's/#7 - Tabs.md'; land
tessr setup declare s --prefix SPEC >/dev/null; sed -i 's|^path = "s"|&\nfile_name = "#{n} - {title}.md"|' .tessera/registries.toml
tessr setup validate --worktree; land; tessr init; tessr check; tessr mint s "New one"; git add -A; git commit -qm n; stop
```
```
valid (worktree)
adopted 2 in s
tessr: error[E-ENTRY-UNBOUND]: s: SPEC-7 is unbound … the ledger records it as #7 - Tabs.md, a locator of the other storage kind
```
The printed `relink`, one per file, clears each on the branch (its landing was not tried); every new
mint is refused the same way.
## 5. A misnamed file, long deleted, sets the counter
**Conditional.** The jump is real. It is told before any number is granted by the *second* `tessr init --plan` (or `setup
converge --plan`), once the declaration has landed. The first `init`, its plan and its `next:` say nothing.
```bash
new c5; doc 0001-one.md One; doc 0575-last.md Last; doc 0831-x.md Typo; git add -A; git commit -qm a
git rm -q docs/adr/0831-x.md; git commit -qm b; echo n > n; land
tessr init --defaults; land; tessr init --plan; tessr init; tessr mint adr Next --plan; stop
```
```
  2 numbered, ADR-1 to ADR-575
would record ADR-831	docs/adr/0831-x.md	(removed by 4c08a5ca93fe, at ledger creation)
would mint ADR-832	docs/adr/0832-next.md
```
Keeping 831 taken is the promise at work. Before the first `init` that creates the Ledger, `tessr setup horizon <the
deleting commit>`, landed, gives 576: tried.
## 6. One number, two documents in history
**Holds.** With Enter at each question, tried through a pseudo-terminal, or with `--defaults`:
```bash
new c6; doc 0002-old.md Old; git add -A; git commit -qm a; git rm -q docs/adr/0002-old.md; git commit -qm b
doc 0002-new.md "Entirely new and different"; land; tessr init --defaults; git add .tessera; git commit -m declare
rm -r .tessera; tessr setup declare docs/adr --prefix ADR; stop
```
```
tessr: error[E-CHECK-LEDGER]: … found E-HISTORY-NUMBER at ADR-2: docs/adr/0002-old.md stated 2 until commit 884aa76bc85b …
  next: move the horizon past the deletion: tessr setup horizon 884aa76bc85b…
  next: tessr setup declare docs/adr --prefix ADR --reused ADR-2
```
The last line is `setup declare`'s, once the draft is removed. While the draft stands it refuses `E-DECLARE-KNOWN`, with a
`next:` that is the refused commit. `UG-18.5` explains `--reused`, but the hook does not name it. Obeying the hook gives up
the history behind the Horizon, which never moves back once landed.
## 7. A fork taken before any mint
**Holds.** `ADR-2` records it as "a stated limit"; `UGD-17.7` implies it. A fork taken after one minted document landed is
refused `E-ALLOC-ABSENT` with the right `next:`: tried.
```bash
new c7; doc 0001-one.md One; setup; cd ..; git init -q --bare -b main fork.git; git -C a push -q ../fork.git main
git clone -q fork.git f; cd f; tessr mint adr "Fork doc"; git ls-remote origin
git add -A; git commit -qm f; cd ../a; tessr mint adr "Upstream doc"; land
git fetch -q ../f HEAD; git merge -q --no-edit FETCH_HEAD; stop
```
`ADR-2	docs/adr/0002-fork-doc.md`, then `ADR-2	docs/adr/0002-upstream-doc.md`. The mint creates the fork's Ledger without a
word; its one notice is about the hook. The merge upstream refuses the fork's file, unless the template has no title: then
its path can be the one the upstream recorded, and it passes as that Entry (`ADR-2`'s own words; the second block of claim 1
shows the mechanism). Every contributor's fork meets this between an adoption and the first landed mint.
## 8. One row key, two ids
**Holds.** The second mint has fetched the first's row, and `E-MINT-EXISTS` looks at the file only.
```bash
coins() { mkdir .tessera; printf '%s\n' 'schema = 15' '[project]' 'name = "r"' '[allocator]' 'remote = "origin"' \
 '[registries.coins]' 'prefix = "COIN"' 'title = "Coins"' 'counter_start = 1' '[registries.coins.storage]' 'kind = "file"' \
 'path = "docs/coins.md"' '[registries.coins.rows]' 'on = "table"' 'column = "Name"' 'key = "text"' > .tessera/registries.toml
printf '# Coins\n\n| Name | Note |\n|---|---|\n| Bitcoin | x |\n'"$1" > docs/coins.md; land; tessr init; land; }
new c8; coins; tessr adopt docs/coins.md; cd ..; two; cd ../a; tessr mint coins Ether; land
cd ../b; git checkout -qb fb; tessr mint coins Ether; git add -A; git commit -qm b; git fetch -q; git merge -q --no-edit origin/main; tessr check; tessr status coins; stop
```
```
✓ 0 findings
COIN-2 "Ether" · bound · docs/coins.md:6
COIN-3 "Ether" · bound · docs/coins.md:6
```
`tessr retire COIN-3 --by COIN-2` repairs it, once someone notices; no command points at it.
## 9. One duplicated row key blocks every row
**Holds, as designed:** `UGD-9.5` and `ADR-9` say adoption is refused while the file holds a row defect. Paste claim 8's block first.
```bash
new c9; coins '| Zeno | 1 |\n| Zeno | 2 |\n'; tessr adopt docs/coins.md; tessr adopt docs/coins.md#bitcoin
printf '[citations]\ndebt = ["docs/coins.md"]\n' >> .tessera/registries.toml; land; tessr check 2>&1 | grep error; for c in E-ADOPT-DUPLICATE E-FORM-ROWS; do printf '%s\n' 'schema = 1' '[[ignore]]' "code = \"$c\"" \
  'path = "docs/coins.md"' 'count = 1' 'reason = "Two coins."' > .tessera/ignore.toml; tessr check 2>&1 | grep -E 'IGNORE|ignored'; done
tessr adopt docs/coins.md; tessr mint coins Doge; stop
```
Every `adopt`, the one of a sound row included, answers `E-ADOPT-DUPLICATE`. Debt answers `E-DEBT-STALE`; an ignore item for
`E-ADOPT-DUPLICATE`, `E-IGNORE-CODE`; one for `E-FORM-ROWS` lifts that finding, and adoption still refuses. `tessr init` creates
the Ledger with no `not adopted:` line. A mint still works, and takes `COIN-1` ahead of the waiting rows. Changing one key
cell lifts it all.
## 10. A folder of `.rst` files
**Holds.** The guide says candidates are `.md` files (`UG-15.4`); the command does not. The declaration's coverage lines are
those of an empty folder, and `init --plan` says `No folder of documents`.
```bash
new c10; mkdir peps; for n in 0001 0008; do echo "PEP: $n" > peps/pep-$n.rst; done; land
tessr setup declare peps --prefix PEP; land; tessr init; tessr mint peps "A new proposal" --plan; stop
```
`would mint PEP-1	peps/PEP-1.md`, beside `peps/pep-0001.rst`. A mint without `--plan` grants it, and `check` is green.
## 11. A new record and a citation of it in one commit
**Mostly refuted.** The refusal is right, because the record was written by hand and has no number; with `tessr mint` first,
the same commit passes. Of the two `next:` printed, the second clears both.
```bash
new c11; doc 0001-one.md One; setup; doc 0002-two.md Two; printf '# One\n\nSee ADR-2.\n' > docs/adr/0001-one.md
git add -A; git commit -qm x; tessr system fetch; tessr check --tree staged --fetched; tessr adopt docs/adr/0002-two.md; git commit -qm x && echo passed; stop
```
What stands: after the printed fetch, the citation's `next:` becomes `correct the id`, which is wrong advice for a right id.
## 12. `check_links = false` for one dead link
**Holds**, by a documented rule (`UGD-2`): any dead link in a folder's documents turns link judging off for all of it.
```bash
new c12; for i in 1 2 3; do printf "# D$i\n\nSee [next](000$((i%3+1))-d.md).\n" > docs/adr/000$i-d.md; done
echo '[gone](gone.md)' >> docs/adr/0003-d.md; land; tessr init --defaults | grep drafted; land; tessr init >/dev/null
git mv docs/adr/0001-d.md docs/adr/0001-uno.md; git commit -qm rename; git push -q origin main; tessr check; tessr status | grep links; stop
```
`3 files, {n:04}-{title}.md, links not judged`, then `✓ 0 findings`, then `tessr status` prints
`notice[links]: adr: 2 unjudged links would be refused` (1 before the rename). `init` gives no count, reason or choice. Deleting the line and listing the one file in `citations.debt` works: the same rename is then refused.
