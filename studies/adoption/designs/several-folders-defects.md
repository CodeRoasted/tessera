# Defects of today's build, met by the piece `several-folders`

They stand on main without the mark `**/`. Run on 2026-12-23 with build `3a7544fe983f`, local bare remotes. The design states
the rule it needs for a marked Registry; the repair on main is another piece's. Paste the prelude once, then any block.

```bash
export W=$(mktemp -d) GIT_CONFIG_GLOBAL=/dev/null GIT_{AUTHOR,COMMITTER}_NAME=t GIT_{AUTHOR,COMMITTER}_EMAIL=t@t
new() { mkdir $W/$1; cd $W/$1; git init -q --bare -b main r.git; git init -q -b main a; cd a; git remote add origin ../r.git
        mkdir .tessera; printf '%s\n' 'schema = 15' '[project]' 'name = "r"' '[allocator]' 'remote = "origin"' > .tessera/registries.toml; }
reg() { printf '%s\n' "[registries.$1]" "prefix = \"$2\"" "title = \"$1\"" 'counter_start = 1' "[registries.$1.storage]" \
        'kind = "directory"' 'candidates = "named"' "path = \"$3\"" "file_name = \"$4\"" >> .tessera/registries.toml; }
doc() { mkdir -p $(dirname $1); printf "# $2\n\nBody of $2.\n" > $1; }
land() { git add -A; git commit -q --no-verify -m x; git push -q origin HEAD:main; git remote set-head origin main; }
```

## D1. A Registry whose storage changes mints a number that its new place deleted
Breaks the promise. ADR-5.2 reads deleted numbers at the Ledger's creation alone.
```bash
new d1; reg keps KEP keps/a '{n}-{title}.md'; doc keps/a/1-one.md One; doc keps/b/2-two.md Two; land; git rm -q keps/b/2-two.md; land
tessr init >/dev/null 2>&1; sed -i 's|keps/a|keps|; s|{n}-|b/{n}-|' .tessera/registries.toml; mkdir -p keps/b
git mv keps/a/1-one.md keps/b/; land; tessr sync >/dev/null; tessr mint keps Next --plan; tessr system engine stop
```
`would mint KEP-2	keps/b/2-next.md`. Rule: `ADR-draft-7a1c9d-1.2.8`, which would serve every change of storage, marked or not.

## D2. A mint takes the number that an unregistered file of the Default branch states
Two files then state one number. The file must have landed past the hook, or before the hook was there.
```bash
new d2; reg adr ADR docs/adr '{n}-{title}.md'; doc docs/adr/1-one.md One; land; tessr init >/dev/null 2>&1
doc docs/adr/2-two.md Two; land; tessr mint adr New; ls docs/adr; tessr system engine stop
```
`ADR-2	docs/adr/2-new.md`, beside `2-two.md`. The design closes it for the files a widening meets, and not for later ones.

## D3. A file of a nested Registry is given to the outer one (the review's B2)
`owning_registry` in `src/tessr/registries/adoption.py`, and `lined` in `src/tessr/registries/drafts.py`, take the first
Registry in key order whose folder contains the path.
```bash
new d3; reg aouter AA docs '{n}-{title}.md'; reg binner BB docs/sub '{n}-{title}.md'; doc docs/1-a.md A; doc docs/sub/1-s.md S; land
tessr init >/dev/null 2>&1; doc docs/sub/2-s.md S2; tessr check; tessr adopt docs/sub/2-s.md --plan; tessr system engine stop
```
`check` prints `next: tessr adopt docs/sub/2-s.md --plan`. That answers `E-ADOPT-OUTSIDE`, `next: to adopt it as AA-2 …: mv
docs/sub/2-s.md docs/2-s.md && …`. Rule: `ADR-draft-7a1c9d-1.2.6`, which path belongs to which Registry.

## D4. A draft moved one folder down is forgotten in silence
```bash
new d4; reg adr ADR docs/adr '{n}-{title}.md'; doc docs/adr/1-one.md One; land; tessr init >/dev/null 2>&1
tessr mint adr New --provisional; mkdir docs/adr/x; mv docs/adr/ADR-draft-* docs/adr/x/; tessr check; tessr sync --plan
tessr system engine stop
```
`✓ 0 findings`, then `nothing to sync`. The design answers it for a marked Registry alone.

## D5. A file that one Registry includes and another holds is a finding of both
```bash
new d5; reg outer OO docs '{n}-{title}.md'; echo 'include = ["sub/notes.md"]' >> .tessera/registries.toml
reg inner II docs/sub '{n}-{title}.md'; sed -i '/registries.inner.storage/,$s/"named"/"all"/' .tessera/registries.toml
doc docs/1-a.md A; doc docs/sub/1-b.md B; land; tessr setup validate --worktree; tessr init >/dev/null 2>&1
doc docs/sub/notes.md N; git add -A; tessr check; tessr system engine stop
```
`valid (worktree)`, then `docs/sub/notes.md` is reported as a candidate of `inner` and of `outer`. Rule: S3 as rewritten.

## D6. A mint takes a number that an excluded file states, and `tessr` writes that `exclude`
Found by the judge, in one folder as in several. `setup detect` excludes two files that state one number; a mint then gives it to a
third. `AC-draft-7a1c9d-16` closes it under the mark alone.
```bash
new d6; reg adr ADR docs/adr '{n}-{title}.md'; for f in 7-a 8-b 9-c 9-d; do doc docs/adr/$f.md "$f"; done; land
tessr setup detect adr; land; tessr init >/dev/null 2>&1; tessr mint adr Third; tessr check; tessr system engine stop
```
`+exclude = ["9-c.md", "9-d.md"]`, then `ADR-9	docs/adr/9-third.md`, then `✓ 0 findings`.

## D7. The plan of a first mint and the mint disagree
```bash
new d7; reg dec DEC docs/dec '{PREFIX}-{n}.md'; doc README.md R; land; tessr init >/dev/null 2>&1; doc docs/dec/DEC-4.md Four
doc docs/dec/DEC-7.md Seven; land; tessr mint dec New --plan; tessr mint dec New; tessr system engine stop
```
`would mint DEC-1`, then `DEC-8`: the mint adopts 4 and 7 first. The act is right. Under the mark, the prototype's plan refuses
`E-MINT-NUMBERING`, which is wrong too.

## Defect 1 of `defects.md`
The `next:` that names `tessr relink` for another document. Its commands stand there. **The piece `binding` owns its repair.** Two folders
make it more frequent, since git reports no conflict. `AC-draft-7a1c9d-15` states what the repair must give, and waits for it.
