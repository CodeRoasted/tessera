# UGD-7 — Check: arms and verdicts, what it prints, and the commit hook

In depth for UG-7, in three parts: what each arm of `tessr check` judges and which configuration judges a tree
(section 1); every line `check` prints and the Coordinate stamp (section 2); and the commit hook, with the ignore list
(section 3).

## 1. Check: arms, verdicts and the configuration that judges

This part holds what each of the six arms of `tessr check` judges, the one verdict every Citation gets, and which
configuration judges a tree.

### 1.1. The six arms

`check` runs six arms, C1 to C6, over the Judged tree: a commit, the index or the working tree. The Desired state is
the configuration your Default branch holds (UG-15.1). Section 1.10 says which of the two configurations each arm reads.

| Arm | Judges | Codes |
|---|---|---|
| C1 configuration | the configuration (UGD-15) at the Judged tree's `.tessera/` (for `default`, the Desired state), its ignore list included (UGD-7.3) | `E-CONFIG-*`, `E-IGNORE-CODE`, `E-IGNORE-DUPLICATE`; `E-CONVERGE-PREFIX` for a Registry's key renamed (section 1.17) |
| C2 entries | every Ledger row's state (UGD-9), every file name (UGD-16.1, UGD-9), every form rule (UGD-8.1, UGD-12); the Global registry's entries, names and declaring rows (UGD-12) | `E-ENTRY-UNBOUND`, `E-FORM-NAME`, `E-FORM-PORTABLE`, `E-ENTRY-NAME`, `E-FORM-ANCHOR`, `E-FORM-LABEL`, `E-FORM-ROWS`, `E-NAME-SHAPE`, `E-NAME-DUPLICATE`, `E-NAME-UNBOUND`, `E-NAME-RELEASED`; for a tree that changes the declared registries (section 1.17), `E-CONVERGE-REMOVED` and `E-CONVERGE-PREFIX` |
| C3 unregistered | every candidate no row resolves to, and every declared name no Ledger row binds (UGD-12); refused in `staged` and in a commit, allowed in `worktree` (unfinished, printed as a notice: UGD-7.2) | `E-ENTRY-UNREGISTERED`, `E-NAME-UNREGISTERED` |
| C4 citations | every Citation of the scope (UGD-8.2), exactly one verdict each (sections 1.5 and 1.7) | `E-CITE-UNKNOWN`, `E-CITE-PADDED`, `E-CITE-WIDTH`, `E-CITE-SECTION`, `E-CITE-PENDING`, `E-CITE-PROVISIONAL`, `E-CITE-STALE`, `E-CITE-IDENTITY`, `E-CITE-HISTORY`, `E-CITE-DROPPED`, `E-RESOLVE-SHALLOW`; `E-CITE-RELEASED`, `E-CITE-REMOVED`, `E-CITE-FROM`; `E-CITE-NAME-RETIRED`; every unresolved git conflict of a markdown file of the scope, `E-CHECK-CONFLICT`; and every markdown file of the scope nested too deep, `E-CHECK-DEPTH`, or holding a NUL byte, `E-CHECK-BINARY` (UGD-8.2.8) |
| C5 links | every relative markdown link, image and reference definition in a markdown file of the scope, outside code, not in a history file: its target path, and its `#anchor` | `E-LINK-TARGET`, `E-LINK-ANCHOR` |
| C6 shapes | every Entry of a Registry declaring an Entry shape (UGD-14): its sections and fields, its caps in lines, bytes and sections, the cap on each heading's own text, and the Registry's Entry count; refused in `staged` and in a commit, allowed in `worktree` (unfinished, printed as a notice: UGD-7.2), read with the configuration C2 to C4 use; under `enforce = "new"`, a text unchanged since the baseline is not refused, and a grandfathered Entry is judged by its caps alone (UGD-14.5) | `E-SHAPE-SECTION`, `E-SHAPE-FIELD`, `E-SHAPE-LINES`, `E-SHAPE-BYTES`, `E-SHAPE-SECTIONS`, `E-SHAPE-COUNT` |

### 1.2. C4: unresolved merge conflicts

A merge that stops on a conflict leaves its markers in the file. `check` refuses them in every tree: the working tree
during the merge, the staged tree once you `git add` the file, and a commit that holds them. The output ends with the
stamp, which says what was judged:

<!-- replay
cat > build.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
mkdir "$1" && cd "$1" && git init -q -b main
mkdir -p .tessera && cp "../$1.toml" .tessera/registries.toml
if [ -d "../$1.files" ]; then cp -R "../$1.files/." .; fi
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
if [ -n "$(git status --porcelain)" ]; then git add . && git commit -q -m "Converge" && git push -q origin main; fi
SCRIPT
cat > acme.toml <<'TOML'
schema = <schema>

[project]
name = "acme"

[allocator]
remote = "origin"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n}-{title}.md"
TOML
cp acme.toml merge.toml
sh -e build.sh merge
cd merge
mkdir -p docs && printf '# Notes\n\nOne.\n' > docs/notes.md
git add docs && git commit -q -m "Notes" && git push -q origin main
git checkout -q -b other
printf '# Notes\n\nTwo.\n' > docs/notes.md
git commit -q -a -m "Two"
git checkout -q main
printf '# Notes\n\nThree.\n' > docs/notes.md
git commit -q -a -m "Three" && git push -q origin main
git merge -q other > /dev/null 2>&1 || true
-->
<!-- replay: in merge -->

```
$ tessr check  # exits 1
1 finding in 1 file
tessr: error[E-CHECK-CONFLICT]: docs/notes.md:3:1: the file holds an unresolved merge conflict; expected no conflict marker, found <<<<<<< at line 3, ======= at line 5, >>>>>>> at line 7.
  next: keep what each side means between the markers, delete the marker lines, then stage the file: git add docs/notes.md
stamp: worktree 15c8d034a811, 1 path differs (7da8ed37d555) · default branch 15c8d034a811 · ledgers 78d4b0f523aa
```

A conflict is three lines in order:

- a line opening with exactly seven `<`, then a space or the end of the line;
- a later line of exactly seven `=`;
- a later line opening with exactly seven `>`, then a space or the end of the line.

A `|||||||` line between the first two, git's `diff3` style, belongs to the conflict. Each conflict is one finding, at
its first line.

Only markdown files of the Citation scope are read, whole, code included. A conflict is text only where one fenced code
block, or one raw HTML block, holds its three marker lines, as a guide to merging shows one. A conflict with a marker
outside that block, or in another one, is refused: git writes its markers on a line that opens or closes a fence as on
any other. One case passes. In a file that itself shows a conflict, or one of its marker lines, one block can hold
markers of git's beside the example's, and together they can read as a whole conflict. After a merge that stops on such
a file, look for the markers yourself.

Where one of the markers stands in a code block, the `next:` begins `if the markers are text, show all three in one code
block, or indent each by one space; else `. A test fixture or a source file that holds markers is not read. A line of
seven `=` under a paragraph, with no marker around it, is a heading's underline and no conflict.

In the file of a File registry of heading rows, each side's rows are many lines. The `next:` then reads `keep both
sides' rows, each heading with its own lines, delete the marker lines, then stage the file: git add docs/tasks.md`.

`git show :2:docs/tasks.md` prints your side whole, and `git show :3:docs/tasks.md` the other one. They write nothing,
so you can run them at any time. `git checkout --conflict=diff3` rewrites the file in place and loses a resolution
already begun: do not use it.

A File registry of table rows merges with no conflict on its rows.

`E-CHECK-CONFLICT` is never ignored (UGD-7.3).

### 1.3. C5: links

C5 judges every tree, as C4 does: a link is a Citation of a path.

#### 1.3.1. How a link is judged

A destination with a URI scheme (`https:`, `mailto:`) or starting with `//` is external and never judged. Any other
destination is percent-decoded, split at `#`, and resolved against the file's directory, or against the repository
root when it starts with `/`.

The path must name a tracked path of the Judged tree, or a directory holding one. Otherwise the link is refused
`E-LINK-TARGET`, which names the resolved path. A path above the root is refused the same way. A `/` at the end of the
destination of a tracked file changes nothing: `notes.md/` resolves to `notes.md`.

The fragment, on a markdown target, or on the file itself for `#x` alone, must be one of that file's anchors.
Otherwise the link is refused `E-LINK-ANCHOR`. A file's anchors are:

- each heading's GitHub anchor, built in four steps:
  - the heading is put in lower case;
  - every character is dropped that is not a letter, a mark, a number, a space, `-` or `_` of the pinned Unicode 15.0
    table;
  - each space becomes a `-`;
  - the second heading with one anchor gets `-1`, the third `-2`, in document order;
- an `id` or `name` attribute of its HTML.

On any other text file, `#L<n>` and `#L<n>-L<m>` must name lines the file has. Any other fragment there is not judged.

#### 1.3.2. Links to built files

A link to a file your build writes and git does not track, such as a generated site, a coverage report or a built
PDF, is judged unless you list where those files live in `links.untracked` (UGD-15):

<!-- replay: not run: an excerpt of the configuration the reader writes -->

```toml
[links]
untracked = ["site/**", "coverage/**"]
```

A destination that matches a pattern and is not tracked is not judged, target or fragment. One that matches and is
tracked is judged as every link is. A line before the stamp counts the links left unjudged this way, and `--json`
lists them under `untracked_links` (UGD-7.2). The links notice of `tessr status` leaves them out.

The patterns are git wildmatch patterns relative to the repository root, as the patterns of `citations.exclude` are. A
destination that resolves above the repository root matches none and stays `E-LINK-TARGET`, whose `next:` sends you
to a URL: no file added to this repository can be its target.

A pattern takes effect once it lands on the Default branch. Removing one is read from your tree at once.

No relocation rewrites a pattern, since a built file lives outside every Registry's storage. A relocation that also
adds a pattern is refused `E-CHECK-RELOCATE`, as any loosening beside it is. A relocation that only removes patterns
carries a tightening, which rides in any commit and is read from the tree (section 1.11).

#### 1.3.3. A dead link to a path `.gitignore` excludes

A dead link may resolve to a path that a `.gitignore` file of the Judged tree excludes, whether the path is on disk or
not. A sibling checkout beside the repository is the usual case. The link stays `E-LINK-TARGET`, and the finding says
so:

<!-- replay
cd ..
cp acme.toml links.toml
sh -e build.sh links
cd links
printf 'sibling/\n' > .gitignore
printf '# Acme\n\nSee [sibling](sibling/README.md).\n' > README.md
git add .gitignore README.md
-->
<!-- replay: in links -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 E-LINK-TARGET
tessr: error[E-LINK-TARGET]: README.md:3:5: the link to sibling/README.md resolves to sibling/README.md, which the tree's .gitignore excludes, so no clone holds it; expected a tracked path, or a directory holding one, found sibling/README.md.
  next: if it belongs in the repository: git add -f sibling/README.md; if every clone holds it beside the repository: list its pattern in links.untracked; if neither: link a tracked file
```

Only the tree's own `.gitignore` files are read, never your clone's `.git/info/exclude` or a global excludes file,
so every clone that judges that tree gives the same finding.

#### 1.3.4. A Registry whose links are not judged

C5 leaves out every link written in the files of a Registry that declares `check_links = false` (UGD-15). For a
directory Registry under `candidates = "all"` that means every file under its storage path, and for a File registry
its one file. Under `candidates = "named"` it means the files the template names and the entries' files: a file under
the storage path that the template does not name, a `README.md` included, shares the folder, and its links are judged
as any other file's. A link written anywhere else that points into the Registry's files is judged as usual, target and
anchor.

The key is read with the configuration C2 to C4 use. So the commit that declares a Registry with it is judged
by its own configuration, and is not refused for that Registry's old links.

The draft of `tessr init` and `tessr setup detect` write the key for every Registry they discover over existing
documents (UGD-2). The dead links of a documentation set you adopt then do not block its first commit, and every file
outside those registries is judged from the start.

#### 1.3.5. Three keys that leave a link unjudged

For a link to a file your build generates, list where the built files live in `links.untracked` first. It leaves
those links unjudged and nothing else. Two other keys leave such a link unjudged, and each takes more of the file
with it:

- In a Registry's files, `check_links = false` on that Registry leaves every link unjudged.
- In a file outside every Registry, such as a `README.md`, listing the file in `citations.history` leaves its links
  unjudged. Its citations stay listed and are never a finding, so a wrong id in it is listed and not refused (UGD-8.2).

`citations.exclude` leaves a file's links unjudged too, at a higher cost. The file leaves the Citation scope, so its
citations are neither judged nor listed, and `tessr brief` names it among no Entry's citers.

#### 1.3.6. The links notice

`check_links = false` does not hide the links it leaves unjudged. `tessr status` prints one links notice per Registry
that declares it, in the advisory class of the age notice (UG-13.4). To count, C5 runs over that Registry's files in the
Default branch's commit, as if the key were absent, and gives the number of links it would refuse. Here `notes` declares
the key, and one of its files links a missing `runbook.md`:

<!-- replay
cd ..
sed -e 's/decisions/notes/g; s/DEC/NOTE/; s/Decisions/Notes/; s/{PREFIX}-{n}-{title}.md/{PREFIX}-{n}.md/' -e '/^title = "Notes"/s/$/\
check_links = false/' acme.toml > notice.toml
mkdir -p notice.files/docs/notes
printf '# NOTE-1 — Runbook\n\nSee [the runbook](runbook.md).\n' > notice.files/docs/notes/NOTE-1.md
sh -e build.sh notice
-->
<!-- replay: in notice -->

```
$ tessr status
mode: remote (origin)
configuration: default branch at 8d8bfc40e6b3
drafting: off
registries:
  KEY    PREFIX  COUNTER  PATH        TITLE
  notes  NOTE          1  docs/notes  Notes
notice[links]: notes: 1 unjudged link would be refused
  next: list them: tessr status --json; fix each, then remove check_links = false from [registries.notes]
```

With none refused, the head reads `notice[links]: <key>: no unjudged link would be refused`, and the `next:` is
`remove check_links = false from [registries.<key>]: every link it holds lands`.

`--json` carries each notice as `{"kind": "links", "registry", "path", "commit", "refused", "findings"}`. `findings`
holds the `E-LINK-TARGET` and `E-LINK-ANCHOR` findings C5 would give, in `check`'s order and shape.

The notice reads the Default branch's commit and nothing else. Like every notice, it changes no exit code. `status`
alone prints it.

### 1.4. When an arm does not run

A C1 defect that leaves the configuration unreadable stops the run after C1, and the output says which arms did not run.
A syntax error does this, and so does a schema defect in a key the other arms need. Otherwise every arm runs and every
defect is reported: a defect of the `[mcp]` table or of the ignore list stops no arm.

One defect gives one error. A candidate that C2 refuses `E-FORM-NAME` is not also reported `E-ENTRY-UNREGISTERED` by
C3, because renaming the file is the one action either finding would ask for.

### 1.5. The verdict of a Citation of an Address

For a Citation of Address A in the Judged tree T, the first row that applies decides:

| Condition | Verdict |
|---|---|
| A's id is a Provisional id already synced: its Registry's Ledger records the final id `tessr sync` granted it, and no other draft of the tree states it (UGD-3) | `E-CITE-STALE` in every tree, with the rewrite to its final id |
| A's id is any other Provisional id (UGD-3) | `E-CITE-PROVISIONAL`, except as note 1 says |
| A's id was never allocated in its Registry's Ledger | `E-CITE-UNKNOWN`; above the counter of the Ledger this clone of a remote last fetched, the message names that Ledger's fetched head (12 hex digits) and `next:` the fetch and the `check` that states it, never `tessr mint` (the Ledger may be stale: section 1.8) |
| A's Entry is retired | resolves (a Tombstone is never dangling) |
| A's Entry is released by a reset | `E-CITE-RELEASED` in every tree, naming the reset's epoch and the released row's last Locator; `next:` cite that document's new id, or remove the Citation |
| A's Entry is removed: an Entry deleted from a Temporary registry's file (a Registry whose entries are meant to end, such as tasks: UGD-13), or a number the history of a Durable registry's folder held in a file deleted before its Ledger was created, which that first Ledger records as removed | resolves when A stands in a place its Registry's Cite-from policy (`shape.cited_from`, UG-14.4) admits: another temporary Entry when a Temporary registry declares none, no place when a Durable registry declares none; `E-CITE-REMOVED` in every tree otherwise, naming the removing commit by its first 12 hex digits; `next:` for a Temporary registry, `remove the citation, or cite the durable record of what the entry produced`; for a Durable registry, `cite what <id> produced, remove the citation, or, if <file> records history, list it in citations.history` |
| A's Entry is pending in T (its recorded file is one T never held: minted, or relinked by an earlier build, on a branch that has not landed, or landed on the Default branch after T's branch forked from it) | `E-CITE-PENDING` (note 2) |
| A's Entry is unbound in T | no Citation verdict: the Entry's own `E-ENTRY-UNBOUND` covers it (one defect, one error) |
| A stands in a place its Registry's Cite-from policy does not admit (UG-14.4; a Temporary registry declaring none: outside every temporary Entry, UG-13.3) | `E-CITE-FROM`, its subject the citing Entry or file; in `worktree` an unfinished finding (UGD-7.2) |
| A names the whole Entry, and the Entry is bound | resolves |
| A has segments, and A's Entry is a table row | `E-CITE-SECTION` (no Address inside a table row, UGD-12) |
| A has segments, and the Entry's document holds form errors (UGD-8.1, UGD-12) | no Citation verdict: the form error C2 reports is the one error (a document with form errors addresses nothing) |
| A has segments, and its line was introduced before its readable boundary, the oldest commit of its Entry's chain from which every commit declares a configuration this build reads, in a commit whose configuration this build does not read, and no confirmation of A covers it | `E-CITE-HISTORY`, naming the boundary and the title A holds there; `next:` `tessr fix confirm <A>` if it meant that section, else cite the section it meant |
| A has segments, and A resolved where its line was introduced (the introducing commit, or T itself for a line not yet committed; a line older than its Registry's adoption commit, the Default branch's commit that first declared the Registry, is introduced there: UGD-8.3) | UGD-8.3's verdict: resolves, `E-CITE-STALE` or `E-CITE-IDENTITY` (or `E-RESOLVE-SHALLOW`) |
| otherwise (A's segments did not resolve when the line was written, nor now) | `E-CITE-SECTION`, naming the nearest existing ancestor Address and its children's segments; when a tracked path's file name equals the Citation's text, its `next:` says a file name in prose belongs in a code span |

Note 1. A Provisional id not yet synced is refused `E-CITE-PROVISIONAL`, `next: tessr sync`, in a staged tree and in a
commit. There are two exceptions:

- In a staged tree on a branch other than the Default branch, while a draft of that tree states the id, it is counted
  in the draft notice (section 1.6).
- In the working tree, while a draft of the working tree states the id, it is an unfinished finding (UGD-7.2).

Note 2. `E-CITE-PENDING` says the cited document is not in this tree, so a reader of this tree cannot follow the
Citation. Its message names the recorded file or row, and its cause:

- The Default branch, as this clone last fetched it, holds that file or row. The message says `origin/main holds it,
  so this tree is behind the default branch`, and the whole `next:` is `git merge origin/main` (`git merge main` in
  Local mode).
- Otherwise, the message says the Entry was minted or relinked on a branch that has not landed on `origin/main` as
  last fetched. The `next:` is `fetch origin/main, on which it may have landed since this clone last fetched it: tessr
  system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the document
  under another name: tessr relink <id> <its file in this tree>`. The fetch comes first, because a merge chosen before
  it merges a branch whose landing the clone has not seen. In Local mode the `next:` names no fetch: `merge the branch
  that holds its document first; …`.

`E-CITE-PENDING` never names `tessr retire`. From this tree, a branch that has not landed yet, or that landed after
the last fetch, reads like an abandoned one. A recorded retirement is returned only by `tessr ledger restore`
(UG-9.6). Whoever knows the branch was abandoned retires the Entry's number (UG-9.4).

#### 1.5.1. A draft's own first line

A draft's own first line, `# <Provisional id> — <title>` or the row that carries the id, is judged by the first two
rows of the table. Once its Ledger records its final id, its `E-CITE-STALE` says `next: tessr sync`, which renames the
draft, and `tessr fix` plans no rewrite of it.

A draft, of any clone, is never a candidate for adoption and never `E-ENTRY-UNREGISTERED`.

Two other candidates are drafts too (UGD-3):

- a candidate that an `adopt` line of the tree's Moves file names, a text-keyed row included;
- a candidate named by a `draft` line of a drafted adoption whose id the Ledger's `map` does not grant.

Such a candidate is an unfinished finding in the working tree (UGD-7.2). In a staged or committed tree it is
`E-ENTRY-UNREGISTERED` with `next: tessr sync`.

### 1.6. Two notices of a staged tree on a branch

#### 1.6.1. Drafts on a branch

When `HEAD` is a branch other than the Default branch, `--tree staged` reports the drafts of the staged tree, its
provisional ids and its `adopt` lines, as one notice. The notice comes after the errors and before the stamp, and the
run exits as it would without them:

<!-- replay
cd ..
cp acme.toml cache.toml
sh -e build.sh cache
cd cache
git checkout -q -b cache
tessr mint decisions "Cache reads" --provisional > /dev/null
tessr mint decisions "Cache writes" --provisional > /dev/null
git add docs
-->
<!-- replay: in cache -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 'notice\[draft\]'
tessr: notice[draft]: branch cache holds 2 drafts; a draft lands only through tessr sync
  next: tessr sync --plan
```

The same notice counts the drafted acts that the staged tree reads as made and your Default branch's tree does not
hold: a retirement, a release or a restore (UGD-3). It then reads `holds 1 draft and 1 drafted act`.

With drafted acts alone, the notice reads `holds 1 drafted act, read as made here; tessr sync records it once the
branch lands`. Its `next:` is `land the branch, then record it: tessr sync`, with `them` for several.

On the Default branch, with `HEAD` detached, and under `--tree HEAD`, `--tree default` or any commit, each draft
keeps its error. So a draft never lands: CI, which checks a commit, refuses a pull request that holds one.

#### 1.6.2. A shape edit held for the Default branch

A staged shape that both tightens and loosens is read from the Default branch until it lands (section 1.11), so the
branch cannot show what it will refuse. On a branch other than the Default branch, `--tree staged` then prints one
line per such Registry. The line comes after the errors and before the stamp, and the run exits as it would without
it:

<!-- replay
cd ..
sed -e 's/decisions/notes/g; s/DEC/NOTE/; s/Decisions/Notes/; s/{PREFIX}-{n}-{title}.md/{PREFIX}-{n}.md/' acme.toml > shape.toml
printf '\n[[registries.notes.shape.fields]]\nname = "Owner"\n' >> shape.toml
mkdir -p shape.files/docs/notes
printf '# NOTE-1 — Expiry\n\n**Owner:** Ada\n\nNotes on expiry.\n' > shape.files/docs/notes/NOTE-1.md
sh -e build.sh shape
cd shape
git checkout -q -b shape
sed -i.orig 's/^name = "Owner"$/&\
required = false/' .tessera/registries.toml && rm .tessera/registries.toml.orig
printf '\n[[registries.notes.shape.fields]]\nname = "Status"\n' >> .tessera/registries.toml
git add .tessera
-->
<!-- replay: in shape -->

```
$ tessr check --tree staged 2>&1 | grep 'notice\[shape\]'
tessr: notice[shape]: this change edits registries.notes.shape; read from the default branch until it lands, then it refuses NOTE-1
```

The ids are the entries of the staged tree that its own shape refuses and the Default branch's shape does not.
`tessr status` prints another `notice[shape]` (UGD-14), told apart by its text.

`--json` carries these notices as `"held_shapes"`, one `{"registry", "refuses"}` per Registry whose notice prints,
with `refuses` its ids in number order. The key is absent when none prints.

### 1.7. The verdict of a name Citation

A name Citation (UGD-12) of the name N, bound to the Entry E, is judged by its name's state in the Ledger and by
whether T declares N. Blame plays no role.

| Condition | Verdict |
|---|---|
| N is `active` and T declares it | resolves |
| N is `retired` and T still declares it | resolves: a Tombstone T holds declares it |
| N is `retired`, T no longer declares it, and T's history (every commit T reaches) declared it | `staged` or commit: `E-CITE-NAME-RETIRED`, naming E and the successor the Ledger records, `next: tessr fix name --plan`; for a name retired with its Entry, E's chain of successors (UG-12.4); for a name nothing replaces, `next: write it as a common word, in lower case or in other words`, or `next: write it in other words` where lower case would still cite a name; `worktree`: an unfinished finding (UGD-7.2) |
| N is `retired`, T no longer declares it, and no version of a Declaring file in T's history declared it | no Citation: plain words |
| T declares N and no Ledger row binds it | no Citation: the match takes its span and cites no Entry; the one finding is its declaring row's `E-NAME-UNREGISTERED` (UGD-12) |
| N is `released`, and T and the Default branch's tree both declare it | resolves: the release is not in effect in T yet, and N reads as a retired name T still declares (UG-12.4) |
| N is `released`, T declares it and the Default branch's tree does not | no Citation: plain words, or the next shorter name at that position; the one finding is its declaring row's `E-NAME-RELEASED` |
| N is `released` and T does not declare it | no Citation: plain words, or the next shorter name at that position |

A retired name is refused only where the Judged tree no longer declares it. So a Ledger act never turns a
green tree red, a release aside. A branch that still declares the name stays green until it removes the name from its
row. The commit that removes it either carries the rewrite of the branch's prose, or lands with the name's release
and keeps the prose. A release reddens only a tree that declares the name while the Default branch's tree, the one
the configuration line stamps, no longer does.

### 1.8. An id above this clone's view

`check` judges against the ledgers as this clone last fetched them. A number above that fetched counter may have been
granted on the remote since. Minting it again would give a second number to a document that already has one, so a
stale clone is never told to mint.

#### 1.8.1. The lazy fetch

`tessr check`, run from the command line in a clone of a remote, fetches the ledgers once when its first judgement
holds one of these:

- a number above the fetched counter, as a Citation (`E-CITE-UNKNOWN`), as a candidate's stated number
  (`E-ENTRY-UNREGISTERED`), or as the id or the successor of a drafted act (`E-DRAFT-CONFLICT`);
- a declared Registry with no Ledger in the view (`E-CHECK-LEDGER`);
- no Ledger of the Global registry in the view, where your Default branch declares it, or where a declaring row holds a
  name. The files alone do not show a bound name that lost its row (UGD-12.5.2).

It then judges again, and answers the second judgement alone.

Where a fetch found that the remote holds no Ledger yet, the Tessera engine remembers it for every later command of the
clone. So `check` and the commit hook judge the files at once, and fetch again only to refuse, or once your Default
branch has moved, the remote or its URL has changed, or the engine was started again. If a teammate has started the
ledgers meanwhile, run `tessr system fetch`.

The run fetches the ledgers, the reset refs and the floor refs, as a mint fetches them (`tessr help system fetch`).
It never fetches the Default branch, so the configuration and `--tree default` stay those the first judgement read.
Each Ledger head is checked against the clone's High-water mark, and a Ledger that moved backwards ends the run with
`E-ALLOC-REGRESSION`, exit 1 (UG-17.5). A run that starts on a view already in that state, its Ledger gone or replaced
by another history, fetches first: it judges if the Ledger was repaired, and is refused with that code if not.

After the fetch, the stamp's line ends `ledgers <12 hex> (fetched by this run)` (UGD-7.2). A number granted elsewhere
then resolves, and its finding goes. A number still unknown is a wrong id, and its `next:` says so, as `--fetched`
writes it (section 1.8.3).

The staged tree, by hand or in the commit hook, fetches only when every finding of its first judgement is a number above
the view, or a Registry with no Ledger in it: a commit that passes, or that is refused for anything else, never reaches
the network. A missing Ledger of the Global registry alone starts no fetch there. Offline it answers at once, as below,
and tries again a minute later at most.

`tessr brief` and `tessr resolve` fetch so for an Address above the view or a Registry with no Ledger. `tessr find`
fetches only the ledgers your clone lacks, as in a fresh clone, and never to be fresher (UGD-4.8.1).

The run does not fetch:

- in Local mode;
- with `--fetched`;
- with `--propose`;
- from the MCP door (UGD-6) or from your editor (UGD-5);
- for a finding that refuses nothing. A finding your ignore list ignores (UGD-7.3), or one held as debt, starts no
  fetch, so its message stays that of a view not fetched (section 1.8.2).

Offline, the fetch has 5 s, counted from the moment the run asks for it. Its wait behind another fetch or write of
the Tessera engine is included. When the fetch fails or runs out of time, the run answers its first judgement, with
the `next:` lines of section 1.8.2 and the stamp's line ending `ledgers <12 hex>`, as a run that never tried.

Once a fetch has failed or run out of time, the engine tries no lazy fetch for 60 s for a run of the same environment.
Each such run in those 60 s answers at once, with the bytes a failed fetch gives. `tessr sync` and `tessr system fetch`
always fetch, and one that succeeds ends the 60 s. So does `tessr system engine stop`.

When the working tree or the index changes while the fetch runs, the run also answers its first judgement, so an
answer never mixes two states of your files.

#### 1.8.2. What `E-CITE-UNKNOWN` says where `check` does not fetch

For a number above the fetched counter, `E-CITE-UNKNOWN` keeps its verdict. Its message names the head this clone
last fetched: `<id> is above this clone's view of the <registry> ledger, last fetched at head <12 hex>`. Its `next:`
is one command line, the fetch and then the same `check` stating it: `tessr system fetch && tessr check --fetched`,
with the `--tree` of the run (`--tree staged` from the commit hook). For a finding in a debt file the line ends
`--fetched --debt`, since only `--debt` lists it. Paste the line whole: the second `check` answers the number as
fetched, and nothing is left to do.

That message always names a head. With no Ledger of that Registry in the clone and none judged as its initialisation
(section 1.19), `check` stops at `E-CHECK-LEDGER` before any Citation's verdict (UGD-7.2).

A number at or below the fetched counter, and every number in Local mode, has `next: correct the id`.

No `next:` of `E-CITE-UNKNOWN` names a mint, which would grant the next number and never the one cited. None names an
exemption either: an id written as an example goes in a code span, and a file of fixtures goes in
`citations.exclude`, as `tessr explain E-CITE-UNKNOWN` says.

The fetch is offered for every number above the fetched counter, however recent the fetch. No verdict reads a clock,
so the age of the view does not count. Only a fetch tells a typo from a number granted since.

`tessr status` names a number the Default branch holds above the fetched counter before a Citation meets it
(`tessr explain UC-4.7`).

#### 1.8.3. `--fetched`

`--fetched` is the caller's statement that the ledgers were fetched just before this run, as the ledgers step of the
GitHub Action does (UGD-11). `check` then fetches nothing, and its stamp's line ends `ledgers <12 hex> (stated
fetched)`.

For a number above the fetched counter, the message is then `<id> was never allocated, though the ledgers were just
fetched`, and the `next:` is `correct the id`. `E-ENTRY-UNREGISTERED` for a candidate that states such a number names
its claim (section 1.9) instead of the fetch: `<id> was never allocated, though the ledgers were just fetched: claim it:
<claim>`.

Where the clone holds a Ledger, the flag changes no code, no location and no exit code, only those messages and `next:`
lines, and `check` does not verify the statement. Where it holds none, `check` takes the statement only once a fetch of
Tessera's, such as `tessr system fetch`, has run in the clone, and then judges each Registry as section 1.19 says. Where
none ran, it refuses `E-CHECK-LEDGER`, exit 2, its `next:` the fetch, and its stamp does not say `stated fetched`.

After the lazy fetch, the `next:` reads as under `--fetched`. `resolve` and `brief` answer `E-RESOLVE-UNKNOWN` by the
same rule, and fetch the same way (`tessr help resolve`, UGD-4).

#### 1.8.4. The ids a typo most likely meant

Whatever its `next:`, an `E-CITE-UNKNOWN` lists the ids a typo most likely meant, as `brief` of that id would
(UGD-4). It prints one `did you mean:` line per id of its Registry that is one edit away from the cited number,
`tessr brief <id>`, with the title on the line under it. `DEC-42` in a Registry holding `DEC-1` to `DEC-11` names
`DEC-4` and `DEC-2`. Do not take a suggestion as the answer: brief it, then correct the id, and fetch first when the
`next:` says so.

#### 1.8.5. A Registry that holds no Entry

A Registry whose Ledger holds no row and whose storage holds no markdown file is more likely in the wrong place than
cited by a wrong id. Whatever the counter, the `next:` of its `E-CITE-UNKNOWN` and `E-RESOLVE-UNKNOWN` names the move.
`<folder>` is filled when the discovery of `tessr init` finds exactly one folder recognised as the Registry's key
(`tessr help init`), and left as `<folder>` otherwise:

<!-- replay
cd ..
cp acme.toml empty.toml
mkdir -p empty.files/technical_docs/decisions
printf '# Use Postgres\n' > empty.files/technical_docs/decisions/0001-use-postgres.md
sh -e build.sh empty
-->
<!-- replay: in empty -->

```
$ tessr resolve DEC-6  # exits 1
tessr: error[E-RESOLVE-UNKNOWN]: DEC-6: the id was never allocated in registry decisions; expected an allocated id of decisions (counter 0), found DEC-6.
  next: registry decisions holds no entry at docs/decisions: if DEC documents live in another folder, move the registry there: tessr registry move decisions --path technical_docs/decisions
```

Once the Registry holds an Entry, the `next:` is the one for a wrong id again.

### 1.9. A candidate above this clone's view

The same gap reaches C3. A pull that names its refspec, `git pull origin main`, brings the entries another clone
landed and leaves the Ledger view as it was (UG-17.1, `tessr explain UC-4.7`). A number granted there then stands in
the Judged tree with no row in this clone, and C3 finds an unregistered candidate. A stale clone is never told to
adopt it. The verdict stays `E-ENTRY-UNREGISTERED`, exit 1. What changes is what the finding says it found and what it
says to do. Here the remote does not answer, so the staged tree's one fetch fails:

<!-- replay
cd ..
cp acme.toml view.toml
sh -e build.sh view
cd view
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
git add docs && git commit -q -m "Two decisions" && git push -q origin main
cd ..
git clone -q view.git colleague
cd colleague
tessr mint decisions "Queue jobs" > /dev/null
git add docs && git commit -q -m "Queue jobs" && git push -q origin main
cd ../view
git pull -q origin main
git remote set-url origin ../gone.git
-->
<!-- replay: in view -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 E-ENTRY-UNREGISTERED
tessr: error[E-ENTRY-UNREGISTERED]: docs/decisions/DEC-3-queue-jobs.md: the file is a candidate of registry decisions and no ledger row resolves to it; DEC-3 stands above this clone's ledger view at counter 2, so it may have been granted since the last fetch; expected every candidate an entry, found DEC-3 above this clone's ledger view at counter 2; it may have been granted.
  next: tessr system fetch && tessr check --tree staged --fetched
```

#### 1.9.1. When the finding takes this form

It takes this form in a clone of a remote, for a candidate that states a number above the counter of its Registry's
Ledger as last fetched, where `check` does not fetch or after a fetch that failed. A candidate states a number when
it is a file name the Registry's template numbers, or a row keyed by its id.

The test compares two things `check` already holds, the stated number and that counter. It reads no clock, so a
branch whose commits hold a number the Default branch does not yet hold is told the same. After the lazy fetch, a
granted number resolves and its finding goes.

#### 1.9.2. What the finding says

`found` is the view notice's own words: `<id> above this clone's ledger view at counter <c>; it may have been granted`.
`next` is the fetch and the same `check` stating it, as in section 1.8.2. `location` is unchanged. `message` adds `;
<id> stands above this clone's ledger view at counter <c>, so it may have been granted since the last fetch`. Once the
ledgers were fetched, `found` ends at the counter, and `message` adds instead `; still above after the fetch, it was
never allocated: claim it with <claim>, or rename it`.

#### 1.9.3. A candidate no commit holds

When neither `HEAD` nor the Default branch as last fetched states the number, the file or row reached your clone
through no commit, as a file another numbering tool just wrote. No fetch can make it resolve. Its `next:` is `tessr
adopt <path> --plan`, and applying that adoption reads the remote's Ledger before it grants (`tessr help adopt`).

#### 1.9.4. The claim makes the file present first

`<claim>` is `tessr adopt <path> --plan` when `HEAD` holds the file or row stating the number, or when the Default
branch does not state it. Otherwise the claim first brings the file into your tree, in the form that fits the branch you
stand on (`tessr explain UC-4.7`).

Here the tree is judged on the Default branch from a `main` behind it, where `DEC-3` was written by hand and never
granted. The run fetches the ledgers, the number is still above, and the `next:` takes its after-fetch form:

<!-- replay
cd ..
cp acme.toml behind.toml
sh -e build.sh behind
cd behind
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
git add docs && git commit -q -m "Two decisions" && git push -q origin main
cd ..
git clone -q behind.git hand
cd hand
printf '# DEC-3 — Queue jobs\n' > docs/decisions/DEC-3-queue-jobs.md
git add docs && git commit -q -m "Queue jobs" && git push -q origin main
cd ../behind
git fetch -q
-->
<!-- replay: in behind -->

```
$ tessr check --tree default  # exits 1
1 finding in 1 file
tessr: error[E-ENTRY-UNREGISTERED]: docs/decisions/DEC-3-queue-jobs.md: the file is a candidate of registry decisions and no ledger row resolves to it; still above after the fetch, it was never allocated: claim it with git merge --ff-only origin/main && tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan, or rename it; expected every candidate an entry, found DEC-3 above this clone's ledger view at counter 2.
  next: DEC-3 was never allocated, though the ledgers were just fetched: claim it: git merge --ff-only origin/main && tessr adopt docs/decisions/DEC-3-queue-jobs.md --plan
stamp: commit b0aa442a5f98 · default branch b0aa442a5f98 · ledgers 759e76f2bfad (fetched by this run)
```

#### 1.9.5. A number written by hand stays distinguishable

Without a fetch, `check` cannot tell a granted number from a hand-written one, so the text says "may have been
granted", never "granted". The fetch tells them apart:

- A granted number becomes an Entry, and its finding goes.
- A number never granted stays above the fetched counter, and the same finding prints again. A file states the
  number, so it is a document to claim with its `<claim>`, or to rename, and never a wrong id. A numbered adoption
  claims its number (UGD-17).

In CI the Action fetched the ledgers before judging (UGD-11), so a finding read there is already the second case.

#### 1.9.6. What keeps `tessr adopt`

These candidates keep `tessr adopt <path> --plan` as their `next:`:

- a candidate that states no number: a file the template does not number, or a row keyed by its text;
- a number at or below the view's counter;
- every candidate in Local mode;
- a Registry with no Ledger in the view, which `E-CHECK-LEDGER` or the projection of section 1.19 decides.

Two of those can still be granted elsewhere: an unnumbered file another clone adopted, and a skipped number another
clone claimed (UGD-17). `check` cannot see either without the network. The plan reads the ledgers as last fetched, and
prints `would adopt`. The `tessr adopt` it names fetches before it writes, so following it is refused `E-ADOPT-KNOWN`
(`the file already resolves to DEC-3`, its `next:` beginning `nothing to adopt: the file is DEC-3 at its recorded
path`), writes nothing, and leaves the view refreshed.

### 1.10. Which configuration judges your tree

C1 judges the Judged tree's own `.tessera/`: the index's or the commit's blobs, or the working tree's files. For
`default` it judges the Desired state.

C2 to C4 judge with the Desired state, the Default branch's configuration (UG-15.1), as `resolve` and the allocator
do. A configuration change takes effect once it lands, so a branch that declares a new Registry is never judged
against a Ledger that cannot exist yet.

Two sections say when your tree's own `.tessera/` is read. Section 1.11 covers a key that only tightens. Section 1.12
lists the changes judged by the tree's own configuration.

#### 1.10.1. A loosening lands first, alone

A change that loosens a policy, such as a pattern added to `citations.exclude`, is judged by the configuration it
replaces. Land it first, in a commit of its own, then the documents it governs.

A commit that changes the three outcome lists, `citations.exclude`, `citations.history` and `citations.debt`
(UGD-8.2), and nothing else is judged with its own lists, since it brings no finding of its own. "Nothing else" is
measured against your Default branch, and the commit before yours does not count. On a branch that holds other
commits, the lists wait until those commits land.

When a refused commit stages a change to these lists beside any other file, `check` and the hook print one notice
before the findings, `notice[config]: this change edits citations.debt beside other files`, whose `next:` lands
`.tessera/registries.toml` alone first, where you stand.

The hook does not refuse a finding that `HEAD` already gives in a file you did not change (section 3.2). So it can pass
such a commit, and it then prints no notice. The item still counts only once it is on your Default branch: until then,
a full `check` refuses the finding and prints the notice.

#### 1.10.2. A mixed change, and the order that passes

Four changes are judged by their own configuration, and each lands alone: a declaration, a relocation, a form change
and a schema bump (sections 1.13, 1.14, 1.16 and 1.17).

A declaration that adds a Registry may carry the items it adds to the three outcome lists. They are read for the
findings of the registries it adds alone, so the declaration silences nothing the Default branch already holds. Here
a declaration of `notes` adds a pattern to `citations.exclude`, and passes:

<!-- replay
cd ..
cp acme.toml declare.toml
sh -e build.sh declare
cd declare
mkdir -p docs/notes
printf '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\nfile_name = "{PREFIX}-{n}.md"\n' >> .tessera/registries.toml
printf '\n[citations]\nexclude = ["docs/fixtures/**"]\n' >> .tessera/registries.toml
-->
<!-- replay: in declare -->

```
$ tessr check
✓ 0 findings
stamp: worktree 532f1e9b0607, 1 path differs (41e33bc99c0b) · worktree (declares notes) · ledgers a603d105ad6f (fetched earlier)
```

Any other change mixed with one of the four is refused before C2. The refusal's `next:` names the parts in an order
that passes:

1. A schema bump comes first of all, since this build judges with no configuration of the schema before it.
2. Then, beside a relocation, a form change, or a declaration that edits a Registry the Default branch holds, come
   the change to the outcome lists and the patterns added to a Registry's `storage.exclude`. The judgement reads
   those lists over the whole Registry. The added patterns alone pass as an ordinary configuration change.
3. Then the declaration, relocation or form change.
4. Then every other key.

The same declaration with a pattern added to `links.untracked` is refused:

<!-- replay
printf '\n[links]\nuntracked = ["site/**"]\n' >> .tessera/registries.toml
-->

```
$ tessr check  # exits 1
1 finding in 1 file
tessr: error[E-CHECK-DECLARE]: .tessera/registries.toml: the judged tree declares notes and also changes links.untracked; expected a declaration alone, found a declaration that also changes links.untracked.
  next: commit the declaration of notes alone and push it to origin main, then commit the change to links.untracked and push it
not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (a declaration changes more than the registries it adds)
stamp: worktree 532f1e9b0607, 1 path differs (fb1e173ee185) · ledgers none read
```

#### 1.10.3. What "land" means in a `next:`

The `next:` says what landing is where you stand:

- with a remote, committed and pushed to the Default branch;
- in Local mode (`allocator.remote = ""`, a repository with no remote, whose ledgers live in the clone: UG-17.4),
  committed;
- from another branch, merged into the Default branch.

A part is landed once the Desired state holds it, so a part you committed and did not push is named by its push:

- With the declaration committed and not pushed, the hook refuses the change to `links.untracked` with `next: land the
  declaration of notes, already committed: git push origin main; commit the change to links.untracked and push it`.
- On another branch the `next:` reads `land the declaration of notes alone on main (merge or pull request), then the
  change to links.untracked`.
- In Local mode it reads `commit the declaration of notes alone, then the change to links.untracked`.

#### 1.10.4. What the stamp says

The stamp's configuration part says which configuration judged: `default branch <commit>`, or your tree with what it
changes, such as `staged (declares notes)` (UGD-7.2).

### 1.11. A tightening is read from your tree

A policy key whose value in the Judged tree only tightens the Default branch's is read from the tree at once, key by
key. These are tightenings:

- items removed from `citations.history` or `citations.exclude`. Patterns are compared as written, so a rewritten
  pattern counts as a loosening;
- `check_links` turned back on;
- an Entry shape added where none was;
- a shape that only adds requirements: a required section or field, a cap lowered, a place taken off `cited_from`,
  `headings` closed, or `enforce` raised to `"all"` (UGD-14).

A shape edit that loosens anything, even beside a tightening, is read from the Default branch.

So a branch that removes a record pattern is refused on the branch for the citations it now judges, and never on the
Default branch after the merge.

A tightening may ride in any commit, beside any change of section 1.12. A loosening still lands in its own commit and
takes effect once it has landed.

Lists are compared as sets, so a pattern written twice and removed once changes nothing. During a schema bump the
Default branch's configuration is compared as plain TOML text.

A tree read this way says so: its configuration line, which `check` prints under `--verbose`, ends `; tightened by
the <tree> tree: <dotted key>[, <dotted key>…]`. `--json`'s `configuration` adds `"tightened"`, the list of those
keys, and `"tree"`, the Judged tree's kind, even when the selection is otherwise the Default branch's.

### 1.12. The changes judged by the tree's own configuration

No other list says which configuration changes are judged by the Judged tree's own configuration. A tree whose
configuration differs from the Desired state:

| Only by | Is | C2 to C4 judge it with |
|---|---|---|
| registries it adds or removes, each its whole table with its storage table; the `title`, `names`, `description` and `prefix` of registries it keeps; `global.prefix`; a `[global]` table the Desired state lacks; and, beside a Registry it adds, entries added to the three outcome lists | a declaration (section 1.17) | its own configuration, the entries it adds to the outcome lists read for the findings of the registries it adds alone |
| one or more registries' `storage.path`, `storage.kind` with the `rows` table the new kind needs or forbids, `storage.file_name` and `storage.exclude`, a directory Registry's `storage.candidates`, and `citations.exclude` and `citations.history` patterns re-rooted from the old path to the new one | a relocation (section 1.16) | its own configuration |
| its schema, raised to this tool's | a schema bump (section 1.14) | its own configuration |
| the Document form or the Row form of registries it keeps | a form change (section 1.13) | its own configuration |
| `identity.baseline`, and `identity.vouched` with it, once `E-CHECK-BASELINE` accepts the declaration (section 1.15) | a baseline declaration | the configuration it replaces, but for the identity baseline, which is the declared one |
| items added to or removed from `citations.exclude`, `citations.history` and `citations.debt`, every other file of the tree equal to the Default branch's | an outcome-only change | its own three lists, and the configuration it replaces for every other key |
| anything else: a change to the outcome lists beside any other change, a policy key that loosens | an ordinary change | the configuration it replaces, until it lands |

A tree that mixes a declaration, a relocation, a bump or a form change with any other change is refused before C2:
`E-CHECK-DECLARE`, `E-CHECK-RELOCATE`, `E-CHECK-BUMP` or `E-CHECK-FORM`.

The Moves file, `.tessera/moves`, is no configuration. It is read from the Judged tree in every case, and never
changes which row applies.

### 1.13. A form change

A tree whose configuration differs from the Desired state only by the Document form or the Row form of registries it
keeps is judged by C2 to C4 with its own configuration. Its configuration line ends `(reforms <key>, …)`.

Each commit of a cited section's history is read in the form it declares. A Citation whose Address the change moves
is then `E-CITE-STALE` with its exact rewrite (UGD-8.3). The commit carries those rewrites, and passes once it
does (UGD-2).

Any other configuration change beside it is refused `E-CHECK-FORM` (exit 1, at `.tessera/registries.toml`, before
C2): a form change lands alone. `--changed` judges the whole tree for it (section 3.2).

### 1.14. A schema bump

A bump is in flight while the Default branch's configuration is of an older schema than this tool's. C2 to C4 then judge
a `staged`, `worktree` or `<rev>` tree with that tree's own configuration. `--tree default` is unchanged.

The output says so in three places:

- The stamp's configuration part reads `<tree> (default branch at schema <n>, this tool reads schema <m>)`.
- The `configuration:` line reads the same under `--verbose`.
- `--json`'s top-level `configuration` object is `{"source": "tree", "tree", "default_schema", "tool_schema"}`.

`<tree>` is the Judged tree's kind (`staged`, `worktree` or `commit`), never the argument as typed.

During a bump, any C1 defect in the tree's own configuration stops the run after C1, since C2 to C4 would otherwise
judge with it.

#### 1.14.1. What a bump may not carry

Some keys of the configuration land apart from the bump. The bump is refused `E-CHECK-BUMP` (exit 1, at
`.tessera/registries.toml`, before C2) when any of these differs from the Desired state's:

- its Registry set (keys and prefixes);
- the `[global]` table (UGD-12);
- the `[allocator]`, `[project]` and `[scopes]` tables, each compared whole, which locate the Default branch and
  declare the foreign scopes a fetch reads during the bump (section 1.14.3);
- `citations.exclude`;
- any Document form.

The same refusal meets a tree whose `citations.history`, any `check_links`, `links.untracked` or any `shape` (its
`cited_from` included) differs from the Desired state's other than by a tightening. Each is compared after its
default:

- an absent `check_links` is `true`;
- an absent `citations.history` or `links.untracked` is `[]`;
- an absent shape is none.

A list is compared as written, so a reordered `citations.history` differs.

A tree judged by its own configuration must not loosen that judging. A policy key therefore lands after the bump, in
its own commit, judged by the Desired state.

These are not compared, or not refused:

- `registries.<key>.max_age` is not compared. It changes no verdict of `check`, only the age notice of `status`
  (UG-13.4), so a bump that carries it cannot loosen its own judging.
- A change to a Row form is not refused. Judged by its own configuration, it shows: rows whose keys change read as
  unbound or unregistered.
- A storage table is not compared. A storage a bump changes is judged as a relocation's is, by the tree's own
  configuration, where an Entry that no longer binds is refused.

The comparison reads the Desired state's `registries.toml` as plain TOML, since this tool cannot load it.

#### 1.14.2. The history a bump is judged through

This build judges your tree with its own schema alone. In history, and at the tip of a Scope (UGD-8.2), it also reads
every released schema, one that a version of `tessr` on the package index has carried. So a bump from a released schema
needs no identity baseline: each Citation is judged through the history written before the bump, as in any other commit.

- An identity baseline you declared before the bump stays valid, wherever it stands.
- A document may change beside the bump, and is judged as in any commit. Use it to repair an Entry the new schema
  refuses. If the Entry must stay that long, shorten it in the bump's commit. Once the bump has landed, raise the cap
  in a commit of its own, land it, then put the text back.
- A change to `[identity] baseline` is refused `E-CHECK-BUMP`. Its `next:` lands the bump first, in the words of where
  you stand: `commit the schema bump alone and push it to origin main, then commit the change to identity.baseline and
  push it` in Remote mode, `land the schema bump, already committed: git push origin main; commit the change to
  identity.baseline and push it` once you committed the bump there, `commit the schema bump alone, then the change to
  identity.baseline` in Local mode, and `land the schema bump alone on main (merge or pull request), then the change to
  identity.baseline` from another branch. The new baseline names the landed bump or a later commit.

A bump from a schema no release has carried is refused `E-CHECK-BUMP` before C2 unless an identity baseline covers it:
its Default branch declares one that advances to its tip (section 1.15), and the bump changes no judged path but the
configuration. The `next:` is `with a tessr that reads schema <n>, set baseline = "<the default branch's tip>" under
[identity] and land it alone, then stage the bump on it`. When a baseline reaches the bump and the bump also changes it,
the `next:` is the one above, which lands the bump first.

A configuration of a newer schema than this build's is no bump. Whether the Judged tree or the Default branch holds it,
the run stops after C1 with `E-CONFIG-SCHEMA`, whose `next:` is `upgrade tessr to a build that reads schema <n>, and
leave schema = <n> as it is`. On a newer Default branch, every command that reads its configuration is refused the same
way, whatever number your tree states.

#### 1.14.3. The other commands during a bump

- **A fetch.** `tessr system fetch`, the lazy fetch of `check`, `brief` and `resolve`, and the fetch `tessr sync`
  makes first, locate the remote and the Default branch from the working tree's `allocator.remote` and
  `project.default_branch`, read as plain TOML. They fetch the Default branch, the ledgers, the reset refs and the
  floors, and check each Ledger head against its High-water mark, before any configuration is read. A fetch then
  reads the Desired state as just fetched. While it is of an older schema, the working tree's own configuration takes
  its place, if this tool reads it: the foreign scopes fetched are its own, and the configuration line is `worktree
  (default branch at schema <n>, this tool reads schema <m>)`, `{"source": "tree", "tree": "worktree",
  "default_schema", "tool_schema"}` under `--json`. In Local mode the answer carries that line too.
- **Neither configuration read.** What the fetch brought stays fetched, no Scope is fetched and no store is deleted,
  and the command exits 1 with `E-CONFIG-SCHEMA` at `<default branch>:.tessera/registries.toml#schema`.
- **Every writer waits for the landing.** `tessr sync` and `tessr draft stop` (each with `--plan` too), `tessr mint`,
  `tessr retire`, `tessr adopt`, `tessr setup converge` and the `tessr ledger` commands exit 1 with `E-CONFIG-SCHEMA`
  at the Desired state's `schema` key, after any fetch they make. The staged adoption of the commit hook writes
  nothing (section 3.3.2).
- **The refusal names the bump.** Its `next:` names both schemas and one route: land the bump alone, judged by its own
  configuration (`tessr check --tree staged`).

### 1.15. An identity baseline

`[identity] baseline = "<commit>"` declares the point behind which a Citation's judgement reads no history (UGD-8.3).
Every line present there is judged as introduced there.

#### 1.15.1. Declaring one

Once its declaration is accepted, a tree that changes the baseline is judged with the identity baseline it declares,
at once. Every other key is judged with the configuration the tree replaces.

The declaration is refused `E-CHECK-BASELINE` (exit 1, at `.tessera/registries.toml#identity.baseline`, before C2)
unless the commit it names:

- is a first-parent commit of the Default branch;
- descends from the current identity baseline;
- can be judged by `check --tree <commit>`, which gives no Citation with segments outside the records the verdict
  `E-CITE-STALE`, `E-CITE-IDENTITY`, `E-CITE-DROPPED` or `E-CITE-HISTORY`, ignored or not. This build judges no tree of
  an older schema, so after a schema bump, name the landed bump or a later commit.

When the commit `check` judges is a first-parent commit of the Default branch that would pass that test, `--json`
names it as `baseline_candidate`. Otherwise `baseline_candidate` is `null`.

#### 1.15.2. How it advances by itself

The identity baseline advances by itself across every commit that touches no judged path. `check` reads it at the
newest commit that meets three conditions. The commit is a first-parent commit of the Default branch. It is an
ancestor of the Judged tree. It is reached from the declared one by commits of two kinds:

- commits that change no Registry's storage path, nothing under `.tessera/` and no `.gitattributes` file;
- commits that change only `.tessera/registries.toml` and leave the Registry set, `[global]`, `citations.exclude`,
  every Document form and every storage declaration equal, as the commit declaring the baseline does.

A merge counts with every branch it brings. It is crossed only when each commit of those branches was made after the
declared baseline and is crossable itself, so a branch forked before the baseline stops the advance at its merge.

A commit that edits only other files, such as a README that cites or a source file, moves the baseline with no action
of yours. A commit that edits a Registry's document, the Moves file or a form stops it there, until you declare a
newer one.

`--json`'s `configuration.baseline` is `{"declared", "effective", "read_at"}`.

#### 1.15.3. A first baseline no build can verify

A repository whose older history no build reads can verify no first identity baseline. It may declare that one on a
ruling instead: `[identity] vouched = "<address>"` names the ruling. The key waives the test of section 1.15.1 for that
one declaration, and only while the Default branch declares no identity baseline. Any later declaration that keeps
the key is refused `E-CHECK-BASELINE`.

### 1.16. A relocation

Ledger locators are relative to the storage path (UGD-17). Changing a Registry's `path` or its `kind` re-roots every
Locator at once, and judging that commit with the Desired state would guarantee a red.

#### 1.16.1. What counts as a relocation

A tree is a relocation when its configuration differs from the Desired state only by these, for one or more
registries:

- `registries.<key>.storage.path`;
- `registries.<key>.storage.kind`, with the `rows` table the new kind requires or forbids;
- `registries.<key>.storage.file_name` and `registries.<key>.storage.exclude`, as the new kind requires or as a
  directory Registry's new template and path require;
- `registries.<key>.storage.candidates` of a directory Registry, which decides which files under its path are the
  Registry's. Such a change moves no file, and `--changed` judges the whole tree for it (section 3.2): the files it
  takes into or out of the Registry are no changed path;
- in `citations.exclude` and `citations.history`, patterns rewritten by replacing the old path prefix with the new
  one.

C2 to C4 judge it with its own configuration. The stamp's configuration part reads `<tree> (relocates <key>[,
<key>…])`, and `--json`'s `configuration` gains `"relocates"`.

#### 1.16.2. What is refused beside it

A relocation lands alone, and never with a bump. It is refused `E-CHECK-RELOCATE` (exit 1, at
`.tessera/registries.toml`) for:

- any other change beside it: another key, a Registry added or removed, a Document form, a schema change;
- a pattern of `citations.exclude` or `citations.history` that matches, in the Judged tree, a tracked file its
  desired-state value does not match at that file's path before the relocation. A relocation must not widen what its
  own configuration leaves unjudged (UG-16.2).

A C1 defect during a relocation stops the run after C1.

#### 1.16.3. A file's path before the relocation

The widening test compares each file at its path before the relocation. That path is read in this order, and the
first rule that applies decides:

1. An Entry file of a relocated Registry that the judgement under the Judged tree's own configuration follows
   (UGD-9) maps to the path it was followed from. Every other file inside that Entry's directory, when the
   template's rendering has a directory part, maps by that directory: the Entry's old directory, the rest of the path
   unchanged.
2. A file the Desired state's tree holds at its own path is where it was.
3. Any other file maps back by the relocated storage paths: the new path prefix replaced by the old one.

So a file that `--template` renamed is compared at its old name. An unchanged `docs/decisions/DEC-*` record
pattern that matches `docs/decisions/DEC-003-notes.md`, renamed from `docs/decisions/0003-notes.md`, widens what the
relocation leaves unjudged and is refused, as `tessr registry move` refuses it (`E-MOVE-PATTERN`, UG-16.2).

An Entry the judgement does not follow reads unbound, and `check` says so. The same holds for an Entry whose file
did not move with the relocation.

A file that is no Entry and that the relocation's commit renames by hand is compared at its new name, as any commit's
rename is. What the rename does to a pattern is the author's visible change, and the relocation's own configuration
does not grant it.

The judgement this order needs runs before C1's verdict on the relocation. When the relocation is refused, C2 to C4
do not run.

#### 1.16.4. The old template, and the command that writes the commit

The old file-name template, which "a file name states its number" needs, is the one of the last directory declaration
of the Registry on the Default branch's first-parent history.

`tessr registry move <registry> [--path <path>] [--template <template>] [--plan]` makes exactly that commit
(UG-16.2). It moves the files, rewrites the configuration, and accepts uncommitted configuration changes that are
themselves relocations, so two moves can share one commit: the second prints `commit the moves of adr and spec
together`. Where the second would write a file that the first changed, it is refused `E-REWRITE-DIRTY`: commit the
first, then run it again. Commit the first too if you may want to undo the second alone. A target path that already
holds a file, tracked or untracked, is refused `E-MIGRATE-TARGET`.

### 1.17. A declaration

A commit that declares a Registry would otherwise be judged by the configuration it replaces, which does not know the
Registry. The pull request would pass without judging it, and its first verdict would come on the Default branch
after the merge.

#### 1.17.1. What counts as a declaration

A tree is a declaration when its configuration differs from the Desired state only by:

- registries it adds, each a `[registries.<key>]` table, its storage table included, under a key and a prefix the
  Desired state does not declare;
- registries it removes, each its whole table;
- the `title`, `names`, `description` and `prefix` of registries it keeps;
- `global.prefix`;
- the Global registry's `[global]` table (UGD-12), when the Desired state has none.

C2 to C4 judge it with its own configuration, in every project. A Registry's names are an identity once a Global
registry is declared (UGD-12), and the configuration a commit replaces would judge it by the old ones.

The stamp's configuration part reads `<tree> (declares <key>…; redeclares <key>…; edits <key>…; removes <key>…)`,
each part present, and `--json`'s `configuration` holds `"declares"`, `"redeclares"`, `"edits"` and `"removes"`.

#### 1.17.2. A Registry that holds no Entry is redeclared

A Registry that holds no Entry is redeclared, and never relocated. Its Ledger holds no row, or it has no Ledger, so a
relocation has no Entry to keep.

A tree is a declaration of such a Registry when it keeps the Registry's key and prefix and changes any of these: its
storage path, kind, template, `exclude` or `candidates`, its Document form, Row form, Entry shape or `check_links`. The tree is
judged by its own configuration, with all of those in one commit and nothing else beside them. The stamp reads
`configuration: staged (redeclares decisions)`.

Anything else beside them is refused `E-CHECK-DECLARE`. The message names the change as the stamp does, `the judged
tree redeclares decisions and also changes citations.exclude`. The `next:` names `the redeclaration of decisions`.

The Registry's Ledger is read as it stands, so the files of its new storage are candidates for `tessr adopt` once the
commit lands.

The same change on a Registry that holds an Entry is a relocation, refused `E-CHECK-RELOCATE` for every change beside
the storage.

#### 1.17.3. A Registry it adds

A Registry the tree adds has no Ledger yet, so it is judged as its initialisation (section 1.19). The exception is a
key that belonged to a Registry no longer declared: the new Registry resumes that Ledger.

The Global registry's creation binds the `names` of every Registry the tree declares, then every declaring row the
tree accepts (UGD-12), so a declaring row in the tree resolves. A row the tree refuses keeps its own finding,
`E-NAME-SHAPE` or `E-NAME-DUPLICATE`.

#### 1.17.4. A Registry it removes

A Registry the tree removes is refused `E-CONVERGE-REMOVED` (C2, at `.tessera/registries.toml`) while its Ledger, as
last fetched, holds an active row, as convergence would refuse the removal once landed (UGD-16.2).

A tree may remove a Registry and declare, under another key, a prefix the removed Registry's Ledger records. It is
refused `E-CONVERGE-PREFIX` at the new key's `prefix`, because a key is permanent (UGD-16.2). This C1 refusal needs no
Ledger, and nothing else is judged.

#### 1.17.5. A prefix it changes

A changed prefix is the declaration's prefix case. The stamp reads `configuration: staged (edits decisions)`, or
`(edits global)` for `global.prefix`.

The Ledger records the old prefix, so in that tree it is a Former prefix (UGD-16.2). Every id still written in it is
refused `E-CITE-STALE` with its rewrite, and the commit that changes a prefix carries the rewrites.

A new prefix that another Ledger records is refused `E-CONVERGE-PREFIX` (C2, at `registries.<key>.prefix`), as
convergence would refuse it once landed. So is any declared prefix convergence would refuse (UGD-16.2), whatever the
Judged tree changes.

#### 1.17.6. What is refused beside it

Any other configuration change beside a declaration is refused `E-CHECK-DECLARE` (exit 1, at
`.tessera/registries.toml`): another Registry's keys, a Document form, a storage path, a schema change. A declaration
lands alone, and never with a bump or a relocation.

One change may ride with a declaration that only adds registries: the items it adds to an outcome list,
`citations.exclude`, `citations.history` or `citations.debt` (section 1.10.2).

A C1 defect stops the run after C1.

#### 1.17.7. Only the judging changes

`mint`, `setup converge` and every side effect allocate and write from the Desired state of the Default branch
(UG-15.1). Nothing is allocated for the new Registry before the declaration lands.

Four commands judge and preview the working tree as `check --tree worktree` chooses its configuration, and still take
their numbers from the Desired state's Ledger: `mint` of a global name, `adopt <file>#<name>`, `retire --name` and,
for the names it retires, `retire <global id>`.

### 1.18. One configuration selection for every command

`resolve`, `brief` and the language server choose the configuration as `check` does, so the question "which
configuration judges this tree?" has one answer.

While the working tree's `.tessera/` is unreadable, the command line's `resolve` and `brief` refuse with the C1
errors (`E-CONFIG-SYNTAX`, `E-CONFIG-SCHEMA`, `E-CONFIG-SOURCE`), as `check` does. The language server behaves
differently:

- It answers hover, definition, references and completion with the Default branch's configuration, and says so on the
  hover card: `configuration: default branch (the working tree's .tessera/ is unreadable)`.
- It keeps `check`'s diagnostics, so the C1 errors are shown on the configuration file.
- When the working tree cannot name the Default branch, the fallback locates it from `HEAD`'s committed `.tessera/`.
- If that copy is unreadable too, or the Default branch holds no configuration, the language server's reads answer
  nothing, never an error, while its diagnostics still show the configuration error (UGD-5).

`fix`, `fix renumber` and `fix confirm` judge as `check` does. They judge the identity of cited sections in the
working tree, so they choose its configuration as `check --tree worktree` chooses it. Judging with the Desired state
whatever the working tree's `.tessera/` holds would, during any change that section 1.12's table judges by its own
configuration, judge a tree that `check` judges otherwise.

`tessr fix` writes the working tree only, and its `--plan` plans that write, so both judge with the selection of
`check --tree worktree`. The plan lists a rewrite for exactly the citations that `check` reports `E-CITE-STALE`,
under the configuration `check` names. A line that `check` asks about (UGD-8.3.2.8) has no rewrite.

`fix renumber` and `fix confirm` write their lines into the tree's Moves file, which the same configuration judges,
so they judge as `check` does in every case (`tessr help fix renumber`, `tessr help fix confirm`).

### 1.19. An absent Ledger judged as its initialisation

An absent Ledger is judged against its projection when the ledgers were fetched: at least one declared Registry's
Ledger is present, the allocator runs in Local mode, or the run's own fetch of the ledgers found that Ledger absent on
the remote. So it is under `--fetched` once Tessera has fetched in the clone (section 1.8.3). An empty storage with no
Citation of the prefix is the same case with nothing adopted.

A number that landed after the declaration shows that a Ledger may be missing (UGD-17.7). `check`, the commit hook and
`tessr status` then print `notice[ledger]`, and `--json` lists the Registry under `missing`. For an absent Ledger of
the Global registry, see UGD-12.5.2.

#### 1.19.1. What the projection is

The projection is the initial Ledger commit `tessr setup converge` would write for the Registry on a working tree
equal to the Judged tree (UGD-2). It is computed by the same function and written nowhere.

- It adopts every candidate the template numbers (for a File registry, every numbered row) at its stated number, with
  the Judged tree's blob. It skips the drafts the Judged tree states, as convergence does.
- It records as removed every number the folder's history removed (UGD-2), read from the history of your Default
  branch that the Judged tree contains. A shallow clone that lacks that history cannot project the Ledger, and
  refuses `E-RESOLVE-SHALLOW`.
- Its counter is the greatest of `counter_start − 1`, the counter of the prefix's floor ref as last fetched (UGD-18)
  and the highest adopted or removed number.
- It records the declared prefix.

#### 1.19.2. When the projection is used

The projection is used only when it decides everything the Judged tree gives that Ledger. Three conditions must hold.

First, convergence would write it without refusal: no number stated twice (`E-CONVERGE-DUPLICATE`), none at or below
the counter of the prefix's floor ref (`E-ADOPT-FLOOR`), no prefix another Ledger records (`E-CONVERGE-PREFIX`), no
name the template refuses (`E-FORM-NAME`).

Second, every candidate in the Registry's storage is one of its rows. An unnumbered file is not, unless a `draft` line
of the Moves file names it. There is one exception: for a Registry the Judged tree declares and the Default branch does
not, a candidate the Default branch's tree already holds is left unregistered, and no finding names it. The declaration
does not bring it in, and once the declaration lands it is adopted as for a Registry the Default branch declares
(section 1.19.4). So a commit that declares a Registry over documents your Default branch already holds passes the
commit hook (UGD-2).

Third, for a Registry the Default branch declares, every Citation of its prefix, provisional ones aside, names one of
its numbers, adopted or removed.
A Citation of a removed number is then refused `E-CITE-REMOVED`, as it would be once the Ledger exists. A Citation in
a file `citations.debt` lists is left out of this condition: convergence writes nothing from a Citation, so the
projection is made without it, and the Citation is then judged against the projection as debt, `E-CITE-UNKNOWN` under
`--debt` for a number it does not adopt. A candidate stays in the second condition even when `citations.debt` lists
its file.

The whole Judged tree counts, under `--changed` too, and a zero-padded lookalike is no Citation (UGD-8.2).

#### 1.19.3. What is judged, and what the output says

The Registry is judged with the projection's rows: an adopted Entry is bound, a Citation of it resolves, and its
sections are judged as for any Entry.

Under `--verbose`, the Registry's Ledger line in the stamp reads `<key> absent, judged as its initialisation: counter
<c>, adopted <ids>` (`adopted none` when it adopts nothing). `, removed <ids>` follows when the history removed any.

`--json` gives `null` under `ledgers`. It adds a top-level `projected`, present only when a Ledger is projected.
`projected` holds the Registry's `counter`, its `adopted` ids, its `removed` ids when there are any, and the `commit`
convergence will write.

Here a Registry is declared in the commit itself, over a folder whose history removed `SPEC-3`, with a note citing
it:

<!-- replay
cd ..
cp acme.toml spec.toml
sh -e build.sh spec
cd spec
mkdir -p docs/spec
for n in 1 2 3; do printf '# SPEC-%s — Part %s\n' $n $n > docs/spec/SPEC-$n.md; done
git add docs && git commit -q -m "Three specifications"
git rm -q docs/spec/SPEC-3.md && git commit -q -m "Drop SPEC-3" && git push -q origin main
printf '\n[registries.spec]\nprefix = "SPEC"\ntitle = "Specifications"\ncounter_start = 1\n\n[registries.spec.storage]\nkind = "directory"\npath = "docs/spec"\nfile_name = "{PREFIX}-{n}.md"\n' >> .tessera/registries.toml
printf '# Notes\n\nThe old format SPEC-3 is gone.\n' > notes.md
git add .tessera notes.md
-->
<!-- replay: in spec -->

```
$ tessr check --tree staged --verbose  # exits 1
1 finding in 1 file
tessr: error[E-CITE-REMOVED]: notes.md:3:16: SPEC-3 was removed from registry spec by commit f045d87b2a2b; expected an id that resolves, found SPEC-3 removed by f045d87b2a2b.
  next: cite what SPEC-3 produced, remove the citation, or, if notes.md records history, list it in citations.history
coordinate: staged at f045d87b2a2bce683c3daf1cf0aeb7fc2939e6dd, 2 paths differ (digest 9e492018e202)
configuration: staged (declares spec)
ledgers:
  decisions 30a41e9d84f05671ec4899c8664bf1e9535ecc9b
  spec absent, judged as its initialisation: counter 3, adopted SPEC-1, SPEC-2, removed SPEC-3
```

#### 1.19.4. When a projection fails

If any absent Ledger's projection fails a condition, nothing is judged. The run exits 2 with one `E-CHECK-LEDGER` per
such Ledger. Its `found` names the first undecided item: the Citation, the file, or the refusal convergence would
make. Its `next:` decides that item.

For a Registry the Default branch declares:

- an unnumbered file (the Registry's file, for unnumbered rows): `tessr setup converge && tessr adopt <file> --plan`, or
  `tessr adopt <file> --plan` in a tree that drafts;
- a Citation: `<id> is no number the initialisation adopts: converge, then check again: tessr setup converge && tessr
  check`, or, in a tree that drafts, to cite a number it adopts;
- either, where a landed number shows a missing Ledger: the `next:` of `E-ALLOC-ABSENT`.

For a Registry the Judged tree declares:

- a file the Judged tree adds: `land the declaration without <file>, or with a name stating its number; then converge
  and adopt it: tessr setup converge && tessr adopt <file> --plan` (for rows, `the unnumbered rows of <file>` and `with
  each row stating its number`).

A Citation that names none of its numbers is decided there: the run exits 1 with `E-CITE-UNKNOWN`.

In both cases, a file at or below a floor ref's counter gets `rename <file> to a name stating no number and land it,
then converge and adopt the renamed file: tessr setup converge && tessr adopt <renamed file> --plan`, and any other
refusal gets its own `next:`.

#### 1.19.5. What a stale fetch can do

Every verdict the projection gives is positive. A clone whose fetch is stale can at worst read green for one run, and
the next run after a fetch judges the real Ledger.

#### 1.19.6. `resolve`, `brief` and `status` before the first convergence

`resolve` and `brief` read an Address of a Registry whose Ledger is absent as `check` judges that Ledger. From the
command line they fetch the ledgers once, as `check` does, and that fetch shows the ledgers were fetched: in a
repository whose Registry was declared before any Ledger existed, `tessr resolve ERC-20` then names the file the
projection adopts, and `tessr resolve ERC-30`, a number the projection skipped, is refused `E-RESOLVE-UNKNOWN` with
`expected an id the ercs ledger holds`, its counter the projection's.

Where the projection does not decide everything, the read gives the finding `check` gives that Ledger,
`E-CHECK-LEDGER`, exit 2, with the same `found` and the same `next:`. Where nothing shows the ledgers were fetched (the
MCP door, whose one fetch has not brought them, or a fetch that failed), the read gives `E-CHECK-LEDGER` with `next: tessr system fetch
&& tessr resolve <the Address as typed>` (`brief` for `brief`).

`tessr status` reads the same projection for each counter (UGD-17).

The projection of the Default branch's commit is exactly the first Ledger commit convergence writes, because that
adoption reads the same commit (UGD-2).

## 2. The Coordinate stamp, and what `check` prints

This part holds every line `tessr check` can print, in the order printed, its `--json` object and its exit codes, and
the fields of the Coordinate stamp that `check`, `brief`, `resolve` and `tessr status <registry>` all print.

### 2.1. The order of the output

`check` prints these lines, in this order:

1. the verdict, on the first line of standard output;
2. one message per finding, on standard error;
3. the unfinished notices, when the working tree holds unfinished findings, on standard error;
4. the debt findings, under `--debt`, on standard error;
5. on standard output, the lines between the verdict and the stamp: `ignored[…]`, the fix plan, `not run:`, `history:`,
   `untracked links:`, `debt:`, and, with two findings or more, the summary, `by code:` and `by folder:`;
6. the stamp, the last line of standard output.

The lines of step 5 keep their text and their order whatever the options. Every line ends in LF and none holds trailing
whitespace.

The verdict is written before any finding reaches standard error, so a terminal that shows both streams shows it first.

`check` exits 0 when the tree holds no finding, 1 when it holds at least one, and 2 when it could not judge.

### 2.2. The verdict line

| Exit | Verdict |
|---|---|
| 0 | `✓ 0 findings` |
| 1 | `<n> findings in <m> files` |
| 1 | `<d> unfinished findings in <m> files, which a commit refuses` |
| 2 | `cannot judge: <n> findings in <m> files` |

- `<n>` counts the findings, each once.
- `<m>` counts the distinct files the findings are located in. A finding located in no file of the Judged tree, such as
  a Ledger ref or the clone's `.git/shallow`, counts none. A configuration key counts as one file.
- When `<m>` is 0, ` in <m> files` is left out: `cannot judge: 1 finding`.
- A count of 1 takes its noun in the singular: `1 finding in 1 file`.
- An ignored finding is no finding (UGD-7.3). A run whose findings are all ignored prints `✓ 0 findings`, then its
  `ignored[…]` lines.

On a terminal the verdict, with its clauses, is green on exit 0 and red otherwise (UG-5.4). `--json` prints no verdict:
its `exit` and `errors` state it. `tessr fix --plan` prints its `fix:` line and no verdict.

#### 2.2.1. The unfinished clause: what a commit would refuse

On the same bytes, configuration and Ledger view, the working tree and the staged tree compute the same findings. The
working tree allows the unfinished ones:

- C3's findings and C6's (UGD-7.1 describes the arms);
- `E-CITE-FROM`;
- `E-CITE-PROVISIONAL` for a draft the tree states;
- `E-CITE-NAME-RETIRED`;
- `E-MOVES-DRAFTING` on your Default branch (UGD-3).

It never drops one in silence. With no other finding the verdict is `<d> unfinished findings in <m> files, which a
commit refuses`, exit 1. Beside findings, the verdict ends with ` (<d> unfinished findings, which a commit refuses)`. Each
unfinished finding is printed on standard error after the findings, as the staged tree prints its error, with
`notice[unfinished]: <CODE>: ` in place of `error[<CODE>]: ` and its `next:` below it. `--json` lists them under
`unfinished`, each as its finding, and the key is present only when it holds one; it keeps `errors` empty while `exit`
is 1.

So `✓ 0 findings` and exit 0 mean a commit of those bytes passes, but for what the commit alone shows of a file the
commit hook adopts (section 3.3):

<!-- replay
cd ..
cat > rulings.toml <<'TOML'
schema = <schema>

[project]
name = "rulings"

[allocator]
remote = "origin"

[registries.rulings]
prefix = "RL"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[[registries.rulings.shape.fields]]
name = "Date"
value = "date"

[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
TOML
mkdir -p rulings.files/docs
printf '# Rulings\n' > rulings.files/docs/rulings.md
printf '# Tasks\n' > rulings.files/docs/tasks.md
sh -e build.sh rulings
cd rulings
tessr mint rulings "Postgres" > /dev/null
tessr mint rulings "Cache reads" > /dev/null
tessr mint tasks "Write the cache" > /dev/null
printf '# Rulings\n\n## RL-1 — Postgres\n\n**Date:** 2026-01-01\n\nJobs live in Postgres.\n\n## RL-2 — Cache reads\n\n**Date:** 2026-01-02\n' > docs/rulings.md
git add docs && git commit -q -m "Two rulings and a task" && git push -q origin main
printf '# Rulings\n\n## RL-1 — Postgres\n\n**Date:** 2026-01-01\n\nJobs live in Postgres.\n\n## RL-2 — Cache reads\n\nClose TK-1 and TK-1.\n' > docs/rulings.md
-->
<!-- replay: in rulings -->

```
$ tessr check  # exits 1
3 unfinished findings in 1 file, which a commit refuses
tessr: notice[unfinished]: E-SHAPE-FIELD: docs/rulings.md:9:4: RL-2 lacks the required field Date; expected a line **Date:** in the entry's lead, before its first heading, found no such line.
  next: write **Date:** <value> in the lead of RL-2
tessr: notice[unfinished]: E-CITE-FROM: docs/rulings.md:11:7: RL-2 cites TK-1, an entry of the temporary registry tasks, which only a temporary entry may cite: RL-2 would lose its meaning when TK-1 is closed; expected TK-1 cited from a temporary entry, found it cited from RL-2.
  next: cite the durable record of what TK-1 produced, or move the citation into a temporary entry
tessr: notice[unfinished]: E-CITE-FROM: docs/rulings.md:11:16: RL-2 cites TK-1, an entry of the temporary registry tasks, which only a temporary entry may cite: RL-2 would lose its meaning when TK-1 is closed; expected TK-1 cited from a temporary entry, found it cited from RL-2.
  next: cite the durable record of what TK-1 produced, or move the citation into a temporary entry
stamp: worktree 9e07a487f050, 1 path differs (c66ff306ad7c) · default branch 9e07a487f050 · ledgers 05c27ac017b0
```

`tessr check --tree staged` on those bytes exits 1 with the same three findings as errors.

#### 2.2.2. The untracked clause

When the run judged untracked candidates of the working tree (UGD-8.2), the verdict's parenthesis holds
`<u> untracked files checked`. It comes after the unfinished clause and `; `, as in
`1 finding in 1 file (3 unfinished findings, which a commit refuses; 1 untracked file checked)`. Three forms of the verdict line, each
from a different run:

<!-- replay: not run: three verdict lines, each from a different run -->

```
✓ 0 findings (1 untracked file checked)
2 findings in 1 file (1 untracked file checked)
cannot judge: 1 finding (3 untracked files checked)
```

`<u>` counts the untracked candidates whose citations the run read. A history file is counted. A file
`citations.exclude` matches is not. An unmerged path is no untracked file.

A run that stops before C4 prints no clause. The staged tree and a commit never print one. `--changed` prints the full
run's clause.

### 2.3. The findings, the summary, and `--code` and `--path`

Each finding is one message on standard error, in the shape UG-20.1 describes: the file, line and column, what was
expected and what was found, and a `next:` line that says what to do. The messages are sorted by location (path as UTF-8
bytes, line, column), then by code.

With two findings or more, standard output sums them up just before the stamp, after the `ignored[…]` lines:

- `by code:` lists every code with its count, by count descending, then by code.
- `by folder:` lists the folder that holds each finding's file, by count descending, then by path. The root is `.`, and
  a finding located in no file falls under `(no file)`. It prints at most ten lines, then
  `  and <k> more folders, <n> findings`.
- Each count is right-aligned to the widest of its block.

The summary counts the findings the verdict counts, and never an unfinished one. `--json` holds no summary.

`--code` and `--path` select which findings are printed on standard error. A finding is printed when it matches one
`--code` value, when any is given, and lies in or under one `--path` value, when any is given. The verdict adds
`, <k> shown`. The verdict's counts, the summary and the exit stay the whole judgement's, so
`tessr check --path docs/decisions && git push` never passes a tree that holds a finding elsewhere.

Two uses are refused `E-CLI-USAGE`, exit 1:

- either option with `--json`, with a `next:` that is the command without them;
- a `--code` that names no code `tessr` raises, with a message naming the codes within two edits of it.

On the committed tree of three unknown ids in `docs/a/x.md`, one in `README.md` and two unnumbered notes in `docs/b`:

<!-- replay
cd ..
cp acme.toml codes.toml
printf '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/b"\nfile_name = "{PREFIX}-{n}.md"\n' >> codes.toml
sh -e build.sh codes
cd codes
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
git add docs && git commit -q -m "Two decisions" && git push -q origin main
mkdir -p docs/a docs/b
printf '# X\n\nSee DEC-7, DEC-8 and DEC-9.\n' > docs/a/x.md
printf '# Acme\n\nSee DEC-9.\n' > README.md
printf '# P\n' > docs/b/p.md
printf '# Q\n' > docs/b/q.md
git add . && git commit -q -m "Notes"
-->
<!-- replay: in codes -->

```
$ tessr check --tree HEAD --code E-ENTRY-UNREGISTERED  # exits 1
6 findings in 4 files, 2 shown
tessr: error[E-ENTRY-UNREGISTERED]: docs/b/p.md: the file is a candidate of registry notes and no ledger row resolves to it; adopting it gives it a number for good; expected every candidate an entry, found an unregistered file.
  next: tessr adopt docs/b/p.md --plan
tessr: error[E-ENTRY-UNREGISTERED]: docs/b/q.md: the file is a candidate of registry notes and no ledger row resolves to it; adopting it gives it a number for good; expected every candidate an entry, found an unregistered file.
  next: tessr adopt docs/b/q.md --plan
by code:
  4  E-CITE-UNKNOWN
  2  E-ENTRY-UNREGISTERED
by folder:
  3  docs/a
  2  docs/b
  1  .
stamp: commit c788d339966d · default branch e7765aa9f82f · ledgers 8701f90ac104 (fetched by this run)
```

### 2.4. Debt, apart from the verdict

A debt finding (UG-2.2) is no finding of the verdict: `✓ 0 findings` with debt still means a commit of those bytes
passes.

Whenever `citations.debt` lists a file, the full check prints one `debt:` line after the `untracked links:` line and
before the summary and the stamp. Here a repository in Local mode has a `journal.md`, listed in `citations.debt`, that
cites `NOTE-9`, never allocated, and links `plan.md`, which no commit holds:

<!-- replay
cd ..
mkdir journal && cd journal && git init -q -b main
mkdir -p .tessera docs/notes
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "journal"' 'default_branch = "main"' '' '[allocator]' 'remote = ""' '' '[registries.notes]' 'prefix = "NOTE"' 'title = "Notes"' 'counter_start = 1' '' '[registries.notes.storage]' 'kind = "directory"' 'path = "docs/notes"' 'file_name = "{PREFIX}-{n}.md"' '' '[citations]' 'debt = ["journal.md"]' > .tessera/registries.toml
printf '# NOTE-1 — Kickoff\n\nWhat we start with.\n' > docs/notes/NOTE-1.md
printf '# Journal\n\nThe kickoff of NOTE-9 set the scope.\nSee [the plan](plan.md).\n' > journal.md
git add . && git commit -q -m "Declare Tessera registries"
tessr setup converge > /dev/null
-->
<!-- replay: in journal -->

```
$ tessr check
✓ 0 findings
debt: 2 findings in 1 file, not counted in the verdict (tessr check --debt lists them)
stamp: worktree 4c13919ac563 · default branch 4c13919ac563 · ledgers ac2acf54f010
```

With none left the line reads `debt: 0 findings, not counted in the verdict (tessr check --debt lists them)`.

#### 2.4.1. When an item of `citations.debt` is stale

An item of `citations.debt` is refused `E-DEBT-STALE` when it names a file that holds no finding debt takes. That
happens when none is left, when the file is gone, or when `citations.exclude` or `citations.history` matches the file.
The finding is located at the item's string in `.tessera/registries.toml`. An item is not stale, here or in the ignore
list, while its file cannot be read: one that Tessera failed to read, or that `E-CHECK-BINARY` refuses.

- For a file that stands, its `next:` is `tessr fix`, which deletes the item from the list, the one write `tessr fix`
  makes to the configuration: `tessr fix --plan` shows it in its diff, and `fixed:` counts it. For a file gone, the
  `next:` removes the item, and says to write the file's new path in place of the old one in the commit that moves
  it.
- For a file gone that your working tree holds unchanged at a new path, as `git mv` leaves it, the `next:` is
  `<old> moved whole to <new>, which keeps its debt: tessr setup detect`, which writes the new path
  (`tessr help setup detect`).
- An item naming a folder is refused with `found a folder.`, because debt is held per file. Its `next:` replaces the
  folder by the path of each of its files that holds a finding.
- A finding the item does not count yet keeps the item. In a commit that changes another file too, or on a branch ahead
  of your Default branch, the lists are your Default branch's, so the commit is refused for that finding, and the item
  counts it once it lands.

The commit hook judges it too: the commit that clears the last finding of a listed file removes its item, even when
the finding is cleared from another file, as when the commit adds the file a link missed.

`E-DEBT-STALE` cannot be ignored (UGD-7.3).

#### 2.4.2. Listing debt: `--debt`

`--debt` lists each debt finding on standard error, after the findings and the unfinished notices. Each has the shape of
a finding with `debt[<CODE>]` in place of `error[<CODE>]`, and its `next:` below it, so you pay debt down from the list.
The `debt:` line then ends `not counted in the verdict`:

```
$ tessr check --debt
✓ 0 findings
tessr: debt[E-CITE-UNKNOWN]: journal.md:3:16: NOTE-9 was never allocated in registry notes; expected an id up to NOTE-1, found NOTE-9.
  did you mean: tessr brief NOTE-1
                "Kickoff"
  next: correct the id
tessr: debt[E-LINK-TARGET]: journal.md:4:5: the link to plan.md resolves to plan.md, no tracked path of the worktree tree; expected a tracked path, or a directory holding one, found plan.md.
  next: correct the link's path, or add the file it names
debt: 2 findings in 1 file, not counted in the verdict
stamp: worktree 4c13919ac563 · default branch 4c13919ac563 · ledgers ac2acf54f010
```

No `next:` says to list a file in `citations.debt`: a finding a change brings cannot be debt in that change's own
commit.

Elsewhere:

- `--json` holds `debt` whenever `citations.debt` lists a file, with or without `--debt`. It is every debt finding of
  the run, under `--changed` those in the files your commit changes. Each is an item of `errors`' shape, in `check`'s
  order.
- `--json` holds `debt_grown`, `{"base", "files"}`, whenever the tree has a base and `citations.debt` lists a file
  (UGD-7.3).
- The language server shows a debt finding as a diagnostic of severity Information, with the finding's code (UGD-5).
- The GitHub Action never counts one (UG-11).

### 2.5. The lines between the verdict and the stamp

UGD-7.3 covers the `ignored[…]` lines, UGD-7.1 the arms the `not run:` line names, and `tessr help fix` the fix plan.

The `history:` line counts the citations of the history files and those that do not resolve (UGD-8.2).

The `untracked links:` line follows it. It is printed only when C5 left at least one link unjudged under
`links.untracked` (UGD-7.1):

`untracked links: <n> links in <m> files, to paths links.untracked lists (tessr check --json lists them)`

Each count takes its noun in the singular when it is 1 (`1 link in 1 file`).

`--json` lists those links under `untracked_links`, one object per link, in location order (path as UTF-8 bytes, line,
column):

| Field | Value |
|---|---|
| `path`, `line`, `column` | where the destination is written, as a finding's location would say |
| `destination` | the destination as written |
| `resolved` | the repository path it resolves to, without its fragment |
| `pattern` | the first pattern of `links.untracked`, in the order written, that matches it |

The key is present whenever `links.untracked` is declared and C5 ran. It is an empty list when no link was left
unjudged.

### 2.6. The stamp line

Standard output ends with the stamp, one line whose parts are separated by ` · `:

<!-- replay: not run: the shape of a line, written with placeholders -->

```
stamp: <tree> · <configuration> · ledgers <12 hex>
```

Two runs whose lines are equal judged the same tree, under the same configuration, at the same ledger heads, unless two
12-digit prefixes collide. `--verbose` and `--json` give the full ids.

`check`, `brief`, `resolve` and `tessr status <registry>` print the same line, and the same ledgers digest at the same
heads. `resolve`'s line has no tree part.

#### 2.6.1. The tree part

`--tree` chooses the tree read, for `check` and for `brief` alike:

| `--tree` | The tree read | Its part of the line | Its line under `--verbose` |
|---|---|---|---|
| `worktree`, the default | your working tree's tracked files, its unmerged paths, and the untracked candidates of its registries (UGD-8.2) | `worktree <HEAD, 12 hex>` | `coordinate: worktree at <HEAD, 40 hex>, <k> paths differ (digest <12 hex>)` |
| `staged` | the index | `staged <HEAD, 12 hex>` | `coordinate: staged at <HEAD, 40 hex>, <k> paths differ (digest <12 hex>)` |
| `default` | your Default branch, as this clone last fetched it | `commit <12 hex>` | `coordinate: commit <40 hex>` |
| a revision, such as `HEAD` or a commit id | that commit | `commit <12 hex>` | `coordinate: commit <40 hex>` |

- The 12 hex digits are the first 12 of `HEAD`. With no commit yet, they are twelve `0`.
- When paths differ, the part adds `, <k> paths differ (<12 hex>)`, or `, 1 path differs (<12 hex>)`. The digest is the
  one section 2.8 defines.
- Under `--propose`, the part then adds `, proposed <path> <12 hex>`, the first digits of the proposed bytes' blob id
  (UGD-14).
- Under `--was`, the part ends `, was <12 hex>` (UGD-8.3).

#### 2.6.2. The configuration part

The configuration part names the configuration that judged the tree. `brief` chooses it as `check` does (UGD-7.1). It
takes one of two forms.

The first form is `default branch <12 hex>`, followed by:

- ` (your working tree differs)` when the working tree's `.tessera/` files differ from the Default branch's;
- ` (your working tree differs, and takes effect once it lands on <default branch>)` when those files include
  `.tessera/registries.toml`.

The second form is the Judged tree's own configuration, written as its `configuration:` line writes it (UG-15.1):

- `staged (declares notes)`;
- `staged (relocates decisions)`;
- `staged (reforms decisions)`;
- `staged (default branch at schema <n>, this tool reads schema <m>)`.

The part is absent only when the run stopped before choosing a configuration. That covers a shallow clone and an
unreadable configuration, which the `not run:` line before the stamp says, and a change of the configuration refused as
a whole, such as `E-CHECK-DECLARE` (UGD-7.1).

#### 2.6.3. The ledgers part

`ledgers <12 hex>` is the digest of the ledger heads the judgement read. An absent Ledger is counted with an empty head.
UGD-4 gives the computation, under `ledger_digest`. Two clones holding the same heads print the same digest.

The part is followed by:

- ` (fetched by this run)` after a lazy fetch;
- ` (stated fetched)` under `check --fetched`, where that statement is taken (UGD-7.1.8.3);
- ` (fetched earlier)` where your clone's last fetch found that the remote holds no Ledger yet for a declared Registry.

`check`'s lazy fetch is described in UGD-7.1. `brief` fetches when the Address you asked for stood above this clone's
view. It never fetches in Local mode, where the ledgers live in your repository with no remote
(UG-17.4).

A run that read no Ledger prints `ledgers none read`.

### 2.7. The stamp in full: `--verbose`

`--verbose` prints the stamp in full, where the line stands, one fact per line, in this order.

1. `coordinate: <tree>`, the tree as the table of section 2.6.1 writes it. The line says `1 path differs` for one path,
   and adds `(digest <12 hex>)` when any differ. Under `--propose` it ends `; proposed: <path> <blob id>` (UGD-14).
2. `configuration: <source>`, byte for byte the `configuration:` line of every verb that prints one (UG-15.1), with its
   clauses, in this order:
   - its plain form, `default branch at <12 hex>`;
   - `; your working tree's .tessera/registries.toml differs, and takes effect once it lands on <default branch>` when
     the differing paths include it;
   - `; your working tree differs (<path>)` for the ignore list;
   - or, in place of the plain form, the bump's form, the relocation's, the declaration's
     (`(declares <key>…; edits <key>…; removes <key>…)`) or the form change's (`(reforms <key>, …)`);
   - `; tightened by the <tree> tree: <dotted key>[, <dotted key>…]` when a tightening is read from the tree (UGD-7.1);
   - `; outcome lists: <tree> (only the lists differ from the default branch)` when the change to the outcome lists is
     alone (UGD-7.1);
   - at the end, `; ignore list: <tree> (only the list differs from the default branch)` when the list-only rule chose
     the Judged tree's list (UGD-7.3).

   The line is absent in the same cases as the configuration part of section 2.6.2.
3. `ledgers:`, then one line per Ledger the judgement reads, in key order (the order of `--json`'s `ledgers`), indented
   two spaces:
   - `<key> <40 hex>`, the head as last fetched;
   - `<key> absent`;
   - `<key> absent, judged as its initialisation: counter <c>, adopted <ids>[, removed <ids>]` (section 2.11).

   The first line reads `ledgers: fetched by this run` after the lazy fetch, `ledgers: stated fetched (--fetched)` under
   `--fetched`, and `ledgers:` otherwise. A run that read no Ledger prints `ledgers: none read` and no Ledger line.

`tessr fix --plan` prints this block too, with or without `--verbose`, after its plan and no finding.

For example, a branch declares a Registry `notes` over two notes your Default branch already holds,
`docs/notes/NOTE-1.md` and `docs/notes/NOTE-3.md`. The Default branch holds an ignore list and
`docs/history/2019-notes.md`. The run prints the stamp line, and under `--verbose` the block stands in its place:

<!-- replay
cd ..
cp acme.toml acme.toml.keep
sh -e build.sh acme
cd acme
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
mkdir -p docs/history docs/notes
printf '# Notes of 2019\n\nIn the former project, see DEC-41 for the queue.\n' > docs/history/2019-notes.md
printf '# NOTE-1 — Expiry\n' > docs/notes/NOTE-1.md
printf '# NOTE-3 — Retries\n' > docs/notes/NOTE-3.md
git add docs && git commit -q -m "Two decisions, the notes and the history" && git push -q origin main
printf '%s\n' 'schema = 1' '' '[[ignore]]' 'code = "E-CITE-UNKNOWN"' 'path = "docs/history/2019-notes.md"' 'address = "DEC-41"' 'count = 1' "reason = \"A quotation of a former project's numbering, kept verbatim.\"" > .tessera/ignore.toml
git add .tessera/ignore.toml && git commit -q -m "Ignore the quotation of DEC-41" && git push -q origin main
tessr setup hooks > /dev/null
git checkout -q -b notes
printf '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\nfile_name = "{PREFIX}-{n}.md"\n' >> .tessera/registries.toml
git add .tessera
-->
<!-- replay: in acme -->

```
$ tessr check --tree staged
✓ 0 findings
ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:28: DEC-41 is above this clone's view of the decisions ledger, last fetched at head 4a885fd14468; reason: A quotation of a former project's numbering, kept verbatim.
stamp: staged 7f01898f6fa4, 1 path differs (c1304b668f6d) · staged (declares notes) · ledgers adf4d755e7fb
$ tessr check --tree staged --verbose
✓ 0 findings
ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:28: DEC-41 is above this clone's view of the decisions ledger, last fetched at head 4a885fd14468; reason: A quotation of a former project's numbering, kept verbatim.
coordinate: staged at 7f01898f6fa49418eee8a26eaded87054093cbab, 1 path differs (digest c1304b668f6d)
configuration: staged (declares notes)
ledgers:
  decisions 8d5ec9506f80b89aec51f73e31abe170e5f731e1
  notes absent, judged as its initialisation: counter 3, adopted NOTE-1, NOTE-3
```

`brief` prints the same block. Here `README.md` is staged:

<!-- replay
git reset -q --hard
git checkout -q main
git branch -q -D notes
cd ..
cat > build-brief.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
mkdir "$1" && cd "$1" && git init -q -b main
mkdir -p .tessera docs
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Lexicon"' 'files = ["docs/glossary.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' 'aliases = "Aliases"' > .tessera/registries.toml
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n' > docs/glossary.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
SCRIPT
sh -e build-brief.sh brief
cd brief
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint lexicon "Cache" > /dev/null
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Cache |  | The read cache that DEC-2 decides. |\n' > docs/glossary.md
printf '# DEC-1 — Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1-use-postgres.md
printf '# DEC-2 — Cache reads\n\n## Decision\n\nReads go through a Cache in front of the database DEC-1.decision chose.\n' > docs/decisions/DEC-2-cache-reads.md
mkdir -p src && printf '# The read cache of DEC-2.\n# Cache entries expire after 30 seconds.\nCACHE_SECONDS = 30\n' > src/cache.py
git add docs src && git commit -q -m "Cache reads" && git push -q origin main
tessr retire DEC-1 --force --now > /dev/null
git rm -q docs/decisions/DEC-1-use-postgres.md
git add -A && git commit -q -m "Retire DEC-1" && git push -q origin main
echo "Reads are cached for 30 seconds, see DEC-2." > README.md
git add README.md
-->
<!-- replay: in brief -->

```
$ tessr brief DEC-2 --tree staged --list cites --verbose
coordinate: staged at 1e40d6969aca0c7c33aca0d42fcf89fbfe57ce8b, 1 path differs (digest 8791d5d9d95d)
configuration: default branch at 1e40d6969aca
ledgers: 1d1eab8a3b5a
node: DEC-2 "Cache reads" · decisions (Decisions) · docs/decisions/DEC-2-cache-reads.md:1-5 · bound
== cites (2) ==
Cache · lexicon · docs/glossary.md:5 · bound
DEC-1.decision · decisions · no file in this tree · retired
```

### 2.8. The digest of the differing paths

Read this section when you compare stamps across clones.

The digest is the first 12 hex digits of the SHA-256 of the sorted `<path>\t<blob id>\n` lines of the paths that differ
from `HEAD`:

- for `staged`, each path the index changes, with the index's blob id;
- for `worktree`, each path whose blob differs from `HEAD`'s, with the blob git would commit: a file's bytes, a symbolic
  link's target, the zero id for a deleted path.

A file only touched, an edit undone, or a change of the executable bit alone, differs in none.

Those paths hold every path the judgement reads:

- every tracked path, and the file `check --propose` writes;
- of the untracked ones, the files of `.tessera/`, and every regular file under a Registry's storage path that git does
  not ignore, a candidate or not.

An untracked file outside them is neither counted nor digested. So two equal stamps always mean two equal answers, when
nothing writes the working tree or the index while the run reads them.

The paths of a Registry's storage are the judging configuration's. A tree whose configuration declares no Registry
reads, of its untracked files, those of `.tessera/` alone.

### 2.9. A file you have not added is neither read nor counted

`brief` reads your tracked files. Of the untracked ones it reads only a Registry's candidates (UGD-8.2), a draft's file
included, and the files of `.tessera/`. A new file you have not run `git add` on is no Citer, and the stamp does not
count it either. Here `--list cited-by` prints that block alone:

<!-- replay
git rm -q --cached README.md
rm README.md
-->

```
$ echo "Reads are cached for 30 seconds, see DEC-2." > README.md
$ tessr brief DEC-2 --list cited-by
stamp: worktree 1e40d6969aca · default branch 1e40d6969aca · ledgers 1d1eab8a3b5a
node: DEC-2 "Cache reads" · decisions (Decisions) · docs/decisions/DEC-2-cache-reads.md:1-5 · bound
== cited by (2) ==
DEC-2
  docs/glossary.md:5 · not in a numbered document
  src/cache.py:1 · not in a numbered document
$ git add README.md
$ tessr brief DEC-2 --list cited-by
stamp: worktree 1e40d6969aca, 1 path differs (8791d5d9d95d) · default branch 1e40d6969aca · ledgers 1d1eab8a3b5a
node: DEC-2 "Cache reads" · decisions (Decisions) · docs/decisions/DEC-2-cache-reads.md:1-5 · bound
== cited by (3) ==
DEC-2
  README.md:1 · not in a numbered document
  docs/glossary.md:5 · not in a numbered document
  src/cache.py:1 · not in a numbered document
```

`git add` changes the stamp and the citers together, so run it on a new file before you brief.

### 2.10. The `--json` object of `check`

The text is for people. A script reads `--json`, which prints this object canonically:

`{"coordinate", "configuration", "ledgers", "fetched", "errors", "arms_run", "exit", "engine_version", "baseline_candidate"}`

| Key | Value, or when it is present |
|---|---|
| `fetched` | how fresh the ledgers were: `"run"` when this run fetched them, `"stated"` where the stamp says `stated fetched`, `"earlier"` where it says `fetched earlier`, else `null` |
| `ledgers` | the heads the stamp line's digest is computed from |
| `configuration` | holds `baseline`, `{"declared", "read_at"}` or `null` (UGD-7.1) |
| `sync` | `{"count"}`, present when `--tree staged` prints the sync notice |
| `ignored`, `ignore_list` | beside `errors`, present when the Judged tree or the Default branch holds an ignore list (UGD-7.3) |
| `projected` | see UGD-7.1 |
| `unfinished` | the unfinished findings, each as its finding, present only when it holds one |
| `retitled` | the changed titles that `notice[title]` tells, present only when it tells one (UGD-9.1) |
| `untracked_judged` | the paths the verdict's untracked clause counts, sorted as UTF-8 bytes, present only when it holds one |
| `untracked_links` | section 2.5 |
| `debt`, `debt_grown` | section 2.4.2 |
| `directives` | present whenever C4 ran, empty when the files it read hold no directive (UG-8.7): one item per directive, in path and line order, with its `path`, `line` and `column`, its `form`, `"line"` or `"next-line"`, the line it names, `target` (`null` for a `tessr:ignore-next-line` on its file's last line), its `reason`, empty for none, and `unread`, each thing it takes out with its `kind`, `"citation"`, `"name"` or `"link"`, its `line`, `column` and text as `written`. Where several directives take out one line, the first lists it, and each later one has `unread` empty and `same_as`, the `<line>:<column>` of the first |

The object holds the same fields and bytes whatever the text layout, `--verbose` included.

### 2.11. Exit codes, and when `check` cannot judge

`check` never warns: a finding is an error, or nothing.

| Exit | Meaning |
|---|---|
| 0 | no defect |
| 1 | at least one defect |
| 2 | cannot judge: git missing, a shallow repository or a partial clone, a grafts boundary under a cited line, a Ledger ref absent and not judged as its initialisation, a file of the Judged tree that Tessera failed to read (an older version of a file changes no exit: `notice[unread]` names it); 2 also where there are other findings |

#### 2.11.1. A shallow repository, or a partial clone

In a shallow repository, `check` exits 2 `E-CHECK-SHALLOW` before judging, for every tree. The test is git's own:
`git rev-parse --is-shallow-repository` is `true`. The verdict therefore never depends on which citations happen to need
history.

A shallow clone fetched down to the Horizon is judged as a full one (UG-18.5).

A partial clone, made with `git clone --filter`, is refused the same way: `remote.<remote>.partialclonefilter` says so
in its configuration. `next:` is a line that completes it. The line downloads the clone twice, and changes none of your
branches and files. If it stops, run it again. If it stops each time, start again in a new clone, with no filter
(UGD-20.5). If it stops because that remote is gone, take its filter away alone: `git config --unset-all
remote.<remote>.partialclonefilter`. If git says of a tag that it `would clobber existing tag`, the remote has another
tag of that name: rename yours, `git tag <new name> <tag>` then `git tag -d <tag>`, and run the line again.

Each command that gives a number, or writes in your files or in a Ledger, is refused there like `check`. One that only
reads answers when the clone holds what it reads. When it does not, it is `E-GIT`, with the same `next:`. `tessr` itself
fetches no missing object. Git still can, inside a command such as `tessr status`.

#### 2.11.2. The Ledger is required

`check` reads every declared Registry's Ledger as last fetched. Where a declared Registry's Ledger ref is absent, as in
a fresh CI clone that did not fetch `refs/tessera/alloc/*`:

- Where the lazy fetch runs (UGD-7.1), `check` first fetches the ledgers. A Ledger still absent after the fetch is judged
  as section 2.11.3 says.
- Where no fetch runs, or the fetch fails, `check` exits 2, `E-CHECK-LEDGER`. Its `next:` is `tessr system fetch`, which
  fetches the ledgers (`tessr help system fetch`).

The stamp's Ledger lines, under `--verbose`, then say `<key> absent` for every absent Ledger.

A fresh CI clone that skips the fetch of the ledgers and states it with `--fetched` is not believed, and is refused,
exit 2:

<!-- replay
cd ..
git clone -q acme.git fresh
-->
<!-- replay: in fresh -->

```
$ tessr check --tree HEAD --fetched  # exits 2
cannot judge: 1 finding
tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/decisions: the ledger of registry decisions is not in this clone; expected a fetched ledger, found no ref.
  next: tessr system fetch
not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (the configuration cannot be read, or a ledger is absent)
stamp: commit 7f01898f6fa4 · default branch 7f01898f6fa4 · ledgers df6bd596521b
```

#### 2.11.3. An absent Ledger judged as its initialisation

When the ledgers were fetched and a declared Registry's Ledger is still absent, `check` judges that Registry as `tessr
setup converge` would first write it, or, where that does not decide everything, exits 2, `E-CHECK-LEDGER` (section
1.19). The stamp line's digest counts that Ledger with an empty head.

### 2.12. What the output depends on

`check` prints byte-identical output for the same tree, ledger heads and configuration on two machines, at two absolute
paths, and after the Derived index is deleted (UGD-19), when no colour is applied. A coloured run strips to those bytes.

A brief depends only on the Judged tree, the ledger heads, the configuration and the tool's version. It holds no clock
time, no absolute path and no locale-dependent order. Two clones at the same commit, with the same changes, print the
same bytes, in text and in `--json`, which is canonical JSON (UGD-19).

## 3. The commit hook and ignored findings

This part holds the three hook scripts and what `tessr system pre-commit` does in each case, the staged adoption, the
notices a passing commit prints, the pre-commit framework's hook, and every rule of the ignore list.

### 3.1. What `tessr setup hooks` writes

Run `tessr setup hooks` once in each clone. From then on every commit, and every merge git completes on its own, is
checked before it is made. A pass prints no finding, only the notices it has. A refusal prints `check`'s output, and the
commit is not made.

<!-- replay: not run: a synopsis -->

```
tessr setup hooks
```

The command writes four hooks under `git rev-parse --git-path hooks`, so `core.hooksPath` is honoured. Each has mode
0755. It prints one line per hook, `wrote <path>` or `unchanged <path>`, in the order `pre-commit`, `pre-merge-commit`,
`post-merge`, `post-rewrite`. Then, in Remote mode, it
adds the four lines to `remote.<R>.fetch` that make `git fetch` and `git pull` bring the ledgers, and prints `wrote
remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers` or `unchanged remote.origin.fetch` (UGD-17.11). When your clone's view then holds no Ledger of a Registry your
configuration declares, its last line is `next: tessr system fetch`. `--json` answers `{"hooks": [{"path", "changed"}, …]}`, in the same order, with `"fetch"`
for the lines.

Git runs the `pre-commit` hook before a commit. It runs the `pre-merge-commit` hook before a merge it completes on its
own, which runs no `pre-commit` hook, and the `post-merge` hook once that merge is made or a `git merge --squash` is
staged. It runs the `post-rewrite` hook
once a rebase or an amend is made. Each hook runs its own command,
`tessr system <hook>`, since git does not tell a hook which hook it is.

- `tessr system pre-commit` judges the staged tree, as section 3 describes. After a `git reset`, it also tells you which
  of the lines you commit again name another section now (UGD-8.3). It does not refuse the commit for them.
  - Whatever it cannot read for that, a reflog or an old commit, it says so and lets the commit go on: `tessr:
    notice[rewrite]: what a git reset may have moved is not checked:` and the cause, then `  next: if you reset this
    branch: tessr check --was <the commit you left>`.
- `tessr system pre-merge-commit` judges the merge's staged tree the same way, against `HEAD`, and refuses the merge on
  a finding that tree decides: a conflict marker, a row union keeping a number twice, an Address never allocated. It
  gives no verdict that reads the commit that wrote a line: neither the identity of a cited section nor the landing
  step. Git runs this hook before it records the commits merged, so such a verdict would read the merge as a squash
  and could pass a merge CI refuses. A Citation naming no node of the merged tree gets no verdict here either: its
  code, and so its fix, depends on when its line was written.
- `tessr system post-merge` gives those verdicts. When `HEAD` is a merge commit whose first parent is `ORIG_HEAD`, it
  judges `HEAD` as `tessr check --tree HEAD` does, which is what CI judges. On a finding it prints the findings, then
  `tessr: CI will refuse this merge commit; undo or repair it before you push` and `next: undo the merge: git reset
  --keep ORIG_HEAD; or repair the finding and commit the repair`. Git ignores this hook's exit, so the merge stays
  made until you undo it. A merge with no finding, and a fast-forward, which makes no merge commit, print nothing.
  - After `git merge --squash`, it judges the staged tree and prints what the squash moved, with the choice that the
    commit hook gives (UGD-8.3), then `tessr: the squash is staged: settle this before you reset, stash or switch
    branch, since git then forgets the squash and no later check repeats this`. A squash that moved nothing prints
    nothing.
  - When the squash stopped on a conflict, it prints `tessr: notice[squash]: this squash stopped on a conflict: what it
    moved is not checked yet`, then `  next: resolve it and stage it, then: tessr check --tree staged`.
  - When it cannot judge the squash, it prints the refusal, then `tessr: what this squash moved is not checked: once the
    above is settled, run: tessr check --tree staged --was <old tip>`.
  - A squash of more than 32 branches is not judged, and `tessr: notice[squash]` gives the command that asks for each.
- `tessr system post-rewrite` judges `HEAD` as `tessr check --tree HEAD --was <old tip>` does (UGD-8.3). The old tip is
  the one git kept for the rebase, when it holds each commit git lists on the standard input, and else each head of that
  list. With nothing on the standard input, with that input closed, or with a list cut before it names one commit whole,
  git's record of the rebase or the amend is read alone, and where git kept none, the hook says that nothing is checked.
  It prints only the findings that differ from those of `tessr check --tree HEAD`, each with its repair, then `tessr:
  the rebase is made, and no later check repeats this: settle it before you push`, or `the amend is made`. Where `check`
  refuses each of those places too, the line is `tessr: the rebase is made: settle this before you push`.
  - It prints nothing when no finding differs and no notice below is due, for an amend inside a rebase still in
    progress, and where `HEAD` holds no configuration. An aborted rebase runs no hook.
  - When a cited item holds its Address by its position in a list, one more line, `tessr: notice[anchor]`, names the
    item and the Anchor that would keep its citations on it. The commit hook prints it too, when it refuses a squash,
    and any `check` prints it after the lines alike it could not judge.
  - When several lines moved, `tessr: notice[rewrite]` says how to repair some of them and keep the others. It
    stands before the Anchor's.
  - A `tessr: notice[rewrite]` also names the lines alike that could not be checked, where one can be wrong
    (UGD-8.3), or a right line that every later check refuses. It comes with no last line when there is no finding.
  - When it cannot judge, it prints the refusal, then `tessr: the rebase is made, and what it moved is not checked: once
    the above is settled, run: tessr check --was <old tip>`. An engine that cannot start is one such case.

No hook judges a cherry-pick, and `git merge --no-verify` skips `pre-merge-commit` but still runs
`post-merge`. CI judges each of these on the pull request (UG-11.1).

Each script is fixed by the tool version, and is the same whatever the policy. On this build they read:

<!-- replay: in acme -->
<!-- replay: shows cat ../acme/.git/hooks/pre-commit -->

```sh
$ cat ../acme/.git/hooks/pre-commit
#!/bin/sh
# Tessera pre-commit hook (tessr <version>); edits are replaced.
command -v tessr >/dev/null 2>&1 || { printf '%s\n' 'tessr: error[E-HOOK-TESSR]: pre-commit: this hook runs tessr, which is not on the PATH git gave it, so the commit is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.' '  next: uv tool install tessr' >&2; exit 1; }
exec tessr system pre-commit
```

<!-- replay: shows cat ../acme/.git/hooks/pre-merge-commit -->

```sh
$ cat ../acme/.git/hooks/pre-merge-commit
#!/bin/sh
# Tessera pre-merge-commit hook (tessr <version>); edits are replaced.
command -v tessr >/dev/null 2>&1 || { printf '%s\n' 'tessr: error[E-HOOK-TESSR]: pre-merge-commit: this hook runs tessr, which is not on the PATH git gave it, so the merge is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.' '  next: uv tool install tessr' >&2; exit 1; }
exec tessr system pre-merge-commit
```

<!-- replay: shows cat ../acme/.git/hooks/post-merge -->

```sh
$ cat ../acme/.git/hooks/post-merge
#!/bin/sh
# Tessera post-merge hook (tessr <version>); edits are replaced.
command -v tessr >/dev/null 2>&1 || { printf '%s\n' 'tessr: error[E-HOOK-TESSR]: post-merge: this hook runs tessr, which is not on the PATH git gave it, so the merge it made is not checked; expected tessr on PATH, or no Tessera hook in this clone, found the hook and no tessr.' '  next: uv tool install tessr' >&2; exit 1; }
exec tessr system post-merge
```

The third line refuses the commit, or the merge, when git runs the hook with no `tessr` on its PATH. That happens on the
machine of a teammate who never installed it, or in a git client started with another PATH. In place of the shell's own
`not found`, the line prints `E-HOOK-TESSR`, and its `next:` installs `tessr` with the command of UG-1.1. With `tessr`
on the PATH the line does nothing. The `post-merge` hook runs once the merge is made, so its third line refuses
nothing: it says that the merge is not checked. The `post-rewrite` hook ends with `exec tessr system post-rewrite "$1"`,
`$1` being the word git gives it, `rebase` or `amend`, and its third line says that what the rebase moved is not
checked.

#### 3.1.1. A hook an earlier build wrote

Each hook is recognised by its own marker, its second line, which begins `# Tessera pre-commit hook`,
`# Tessera pre-merge-commit hook`, `# Tessera post-merge hook` or `# Tessera post-rewrite hook`.

- A hook an earlier build wrote is replaced: the script without the third line, and a `pre-merge-commit` hook running
  `tessr system pre-commit`, among them.
- A run with the four hooks current prints `unchanged` four times and writes nothing.
- A clone holding the `pre-commit` hook alone gains the other three at its next `tessr init` or `tessr setup hooks`.
  That run prints `unchanged .git/hooks/pre-commit`, then `wrote` for the other three.
- A clone whose hooks an earlier build wrote has no `post-rewrite` hook. Until `tessr setup hooks` runs there, the
  commands of section 3.4.3 print `tessr: notice[hook]: this clone has no post-rewrite hook: what a rebase moves is not
  checked`, then `  next: tessr setup hooks`.

#### 3.1.2. A hook Tessera did not write

Husky, lefthook and similar tools write their own pre-commit hook. An existing hook without Tessera's marker line is
never overwritten and never refused. `tessr setup hooks` keeps it, writes the other hooks, and exits 0:

<!-- replay: in fresh -->
<!-- replay
git config core.hooksPath .husky
mkdir .husky
printf '#!/bin/sh\nnpx lint-staged\n' > .husky/pre-commit
chmod +x .husky/pre-commit
-->

```
$ tessr setup hooks
wrote .husky/pre-merge-commit
wrote .husky/post-merge
wrote .husky/post-rewrite
tessr: notice[hook]: .husky/pre-commit: a pre-commit hook Tessera did not write, and tessr cannot see whether it runs tessr system pre-commit: commits are checked here only if it does
  next: make this line the first command of that hook, or add it to the configuration of the tool that runs it: "tessr system pre-commit || exit $?"
wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers
next: tessr system fetch
```

Make the line that hook's first command, right after its `#!` line. A hook that a tool generates (husky from version 9,
lefthook, the pre-commit framework) is rewritten by that tool, so its gate goes in the tool's configuration. A hook
manager adds `tessr system pre-merge-commit || exit $?` to its `pre-merge-commit` list, `tessr system post-merge ||
true` to its `post-merge` list, and `tessr system post-rewrite $1 </dev/null || true` to its `post-rewrite` list. Git
runs these two once the work is made and ignores their exit, so the line lets the rest of your hook run. The
`</dev/null` leaves your hook the list of commits git gives it. When git's PATH holds no `tessr`, the shell prints its
own `tessr: not found`, nothing is checked, and your hook goes on. A tool that starts its commands without a shell takes
the words before `</dev/null` and `||` alone, with `rebase` or `amend` in place of `$1`. Once the hook git runs starts
with the line, `tessr setup hooks` recognises it and prints no notice:

<!-- replay
printf '#!/bin/sh\ntessr system pre-commit || exit $?\nnpx lint-staged\n' > .husky/pre-commit
-->

```
$ tessr setup hooks
unchanged .husky/pre-commit
unchanged .husky/pre-merge-commit
unchanged .husky/post-merge
unchanged .husky/post-rewrite
unchanged remote.origin.fetch
next: tessr system fetch
```

Each path is judged alone, `pre-commit` first.

A free path, or one holding Tessera's hook, is written.

A foreign hook prints `unchanged <path>` when all of this holds:

- it has no carriage return byte;
- its first line is a `#!` line naming `sh`, `bash` or `zsh`, directly or through `/usr/bin/env`, and nothing after it;
- its first command is exactly `tessr system pre-commit || exit $?` or `exec tessr system pre-commit`, a trailing
  comment aside on each. In a `post-merge` or a `post-rewrite` hook, the line above is accepted too, and the first of
  these forms only when no command follows it: it ends the hook at a finding, and a notice gives you the line to write.

Before that first command, the hook may hold blank lines, comments, and lines that are exactly one of `set -e`,
`set -u`, `set -eu`, `set -ue`, `set -o errexit` and `set -o nounset`.

Every other hook is kept and named by one notice and its `next:`, the first of these that applies:

| The hook | The notice | Its `next:` |
|---|---|---|
| its lines end in CR LF | `tessr: notice[hook]: <path>: its lines end in CR LF, which the shell cannot run as written` | `  next: convert that hook's line endings to LF, then: tessr setup hooks` |
| it holds a line, a comment aside, that runs `tessr system <hook>`, or in a `pre-merge-commit` hook `tessr system pre-commit`, but is not that first command | `tessr: notice[hook]: <path>:<line>: this line runs <command>, but only the hook's first command, in an exact form, is known to run with its verdict` | `  next: make it the first command of that hook, after its #! line: "tessr system <hook> \|\| exit $?"`, with the line above for `post-merge` and `post-rewrite` |
| any other | `tessr: notice[hook]: <path>: a <hook> hook Tessera did not write, and tessr cannot see whether it runs tessr system <hook>: <what> checked here only if it does`, `<what>` being `commits are`, `merges are`, `merge commits are` or `rebases are`; for `post-rewrite`, `<hook>` is followed by `$1` | `  next: make this line the first command of that hook, or add it to the configuration of the tool that runs it: "tessr system <hook> \|\| exit $?"`, with the line above for those two |

`--json` lists every kept hook under `foreign`, the second kind under `lost`, each `{"path", "line", "runs"}`, `runs`
the command that line runs, which the notice names, and the CR LF ones under `crlf`. `tessr setup hooks` exits 0.

### 3.2. What the hook runs: `tessr system pre-commit`

`tessr system pre-commit` is the hook's whole behaviour, so a hook manager calls the same command:
`tessr system pre-commit` in husky's `.husky/pre-commit` or in lefthook's `pre-commit` list.

It runs two steps:

1. the staged adoption (section 3.3);
2. `tessr check --tree staged --changed`.

Its exit code is the first failing step's, else `check`'s.

`--changed` refuses what `check --tree staged` refuses, less the findings that were there before in files you did not
touch. A finding was there before when `check` of `HEAD` gives it too. What it is about decides, never its words:

- a Citation, a link or a directive that `HEAD` already refuses, at the same place of a file you did not touch, was
  there before, even if your commit changes its code or its message;
- so was any other finding with the same code at the same place;
- so was a name declared twice, or a file whose name is not portable, that your commit leaves with no number once the
  other row or file is gone, unless your commit also changes `.tessera/moves` or takes the file's number away;
- so was a Registry over its `max_entries`, while your commit adds no entry to it.

A file that Tessera failed to read was never there before: `E-ENGINE-INTERNAL` at a file refuses each commit until it is
read.

Any other finding in a file the commit changes refuses it, whether or not it was there before.

An ignore item or an item of the outcome lists that waits to land does not make its finding new, so your next commit
passes. An accepted finding was not there before. So these commits are refused:

- one that removes an item while its finding stands;
- one that turns an ignored finding into another: you rewrite the section that an ignored `E-CITE-STALE` moved to, and
  the Citation is now `E-CITE-IDENTITY`, which the item does not name;
- one that adds an item for a finding another list already accepts: the older item is then stale. Keep a finding in one
  list;
- one that changes `.tessera/registries.toml` or `.tessera/ignore.toml` and leaves a stale item in either. Remove the
  item in the same commit.

In five cases, a finding you did not cause stops your commit:

- `check` cannot judge everything: a Ledger is absent, or your clone lacks history (section 2.11). Run the `next:` line.
- `check` cannot judge `HEAD`, whose configuration is refused or whose absent Ledger nothing decides, and your commit
  repairs that. No finding can be told from an older one, so the commit repairs them all.
- `HEAD` holds a configuration of a schema that no published `tessr` read. Only Tessera's source repository does.
- Your commit adds an entry to a Registry that was already over its shape's `max_entries`.
- Your commit raises the schema, and an Entry breaks its Registry's shape. Each `E-SHAPE-…` finding stops it, since a
  new schema can change what a shape refuses. Correct the Entry in the same commit.

What the commit changes decides how much is judged:

| The commit | What is judged |
|---|---|
| changes a file under `.tessera/`: the configuration, the Moves file or the ignore list | the whole tree; an older finding in an untouched file still stays out |
| changes any other file | every Entry's file, name and number; the Citations and links of the changed files; each file an ignore item or a debt item names; each file that becomes a document's, or stops being one; in every other file, each Citation of an Entry, a section, a Draft or a name the commit changes, and each link to a file it changes |

A commit of the first kind takes the time of a full `check`, and so does one made while `check` cannot judge `HEAD`. Any
other takes the time of the files it judges: the more files your ignore items and debt items name, the longer. Where an
older finding stands in a file you did not touch, the hook also checks that file in `HEAD`.

#### 3.2.1. A storage change that takes in files already there

A commit that changes where a Registry's files are can make a candidate of a file that `HEAD` already holds. The file
has no number, and `tessr adopt` gives it one only once the change has landed. So the commit is refused
`E-ENTRY-UNREGISTERED`, and its `next:` keeps the file out of the Registry first:

`land the patterns "dec/notes.md" added to registries.dec.storage.exclude alone on main (merge or pull request), then this change`

1. Commit the patterns alone, and land them.
2. Commit the storage change again, and land it.
3. To number one of these files, remove its pattern, land that, then run `tessr adopt <path>`.

A File registry excludes no row. For a row, the `next:` lands the change without that row, then writes it back and
adopts it.

#### 3.2.2. What it prints

- When `check` exits 1 or 2, it prints `check`'s output. That is `check`'s standard output and standard error together,
  on standard output, unchanged but for its trailing newlines, which become one.
- On a pass, it prints no finding, only the lines of each `notice[draft]`, `notice[move]`, `notice[shape]`,
  `notice[moves]`, `notice[sync]`, `notice[config]`, `notice[name]`, `notice[title]`, `notice[debt]`, `notice[rewrite]`
  and `notice[squash]`. Git then prints its own summary of the commit.

On a terminal it colours that output as `check` does, and in a pipe it prints the plain bytes (UG-5.4).

`tessr check --tree staged --changed`, run by hand, prints what a passing commit was judged on, with the stamp and each
notice the hook prints. It also lists the ignored findings of every file that an item names, in the commit or not. Here
a passing commit holds a draft. Its stamp is left out, because the draft's file name differs
from clone to clone:

<!-- replay: in acme -->
<!-- replay
git checkout -q -b draft
tessr mint decisions "Retries" --provisional > /dev/null
git add docs
-->

```
$ tessr check --tree staged --changed 2>&1 | grep -v '^stamp:'
✓ 0 findings
tessr: notice[draft]: branch draft holds 1 draft; a draft lands only through tessr sync
  next: tessr sync --plan
ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:28: DEC-41 is above this clone's view of the decisions ledger, last fetched at head 4a885fd14468; reason: A quotation of a former project's numbering, kept verbatim.
$ git commit -m "Draft DEC on retries"
```

Here a commit moves and edits an Entry's file on a branch:

<!-- replay
git checkout -q main
git checkout -q -b mv
git mv docs/decisions/DEC-2-cache-reads.md docs/decisions/DEC-2-read-cache.md
git commit -q -m "Move DEC-2"
printf '\nReads expire after 30 seconds.\n' >> docs/decisions/DEC-2-read-cache.md
-->

```
$ git add -u
$ tessr check --tree staged --changed
✓ 0 findings
tessr: notice[move]: branch mv moves and edits DEC-2: a merge or a squash will not follow it until tessr sync writes its relink line
  next: tessr sync
ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:28: DEC-41 is above this clone's view of the decisions ledger, last fetched at head 4a885fd14468; reason: A quotation of a former project's numbering, kept verbatim.
stamp: staged 20a088afca5d, 1 path differs (04a2520e7249) · default branch 7f01898f6fa4 · ledgers 14a69ac4fd40
$ git commit -m "edit DEC-2"
```

### 3.3. The staged adoption

The hook adopts only when your Default branch's configuration sets `policy.adopt_on_commit = true`. Before it checks, it
then gives a number to each Unregistered file or row the commit stages that no existing Entry may own, and prints one
`adopted` line each. With the key absent or `false` it writes nothing and prints nothing, and the check refuses the
file.

Under the policy, outside a schema bump, `tessr check` of your working tree neither counts nor lists the candidates the
hook would adopt as unfinished. It prints one line for them all, which changes no exit: `tessr: notice[adopt]: the
commit hook adopts 1 candidate of this tree (policy.adopt_on_commit)`.

A candidate the hook would not adopt stays an unfinished finding, exit 1: one it withholds (section 3.3.1) or whose
number is taken or stated by two files, every one of a tree that drafts, and every one while the Default branch's
configuration is refused or the tree changes the mode. `check` decides it from this clone's view of the ledgers.

Three things show at the commit alone: a number another clone granted since your last fetch, and, of a candidate the
hook adopts, a refused Document form and a broken Entry shape. The hook adopts that candidate, then refuses the commit,
with `E-FORM-LABEL` or `E-SHAPE-FIELD` for instance.

The policy is read from the Desired state, never from the staged `.tessera/`, so a branch cannot grant itself the
consent. Turning it on or off never requires reinstalling the hook.

#### 3.3.1. What it adopts, and what it withholds

When the policy is `true`, the staged adoption adopts, in one `adopt`, every candidate C3 would report
`E-ENTRY-UNREGISTERED` in the staged tree, files and rows. It adopts none that an existing Entry may own:

- every candidate of a Registry holding an unbound Entry, because a file moved and edited in one step is that Entry's to
  `relink`;
- every exact move of a retired Entry's file;
- every candidate whose name states an id of another numbering, such as `eip-1.md` in an `ERC` Registry, which only its
  own path adopts (UGD-16.1.2.3).

Six more groups are withheld:

- Every document that stands at the place of an Entry and is another (UGD-9.1).
- In a shallow clone, every candidate of a Registry whose missing or moved Entry needs the history the clone lacks.
- Every candidate of a Registry whose `storage` table the staged configuration changes, as the Desired state or the
  staged configuration places it. An adoption grants for good, and `tessr adopt` waits for that change to land
  (`tessr help adopt`).
- The moved document of an Entry, when two files shift or exchange their names.
- A file that can be the document of an Entry whose own file holds another text (UGD-9.3.8).
- A file your branch did not create, that the Default branch changed since: merge that branch first (UGD-9.3.7).

Each withheld candidate is printed after the `adopted` lines, in path order. No Ledger row is written for it, and the
step exits 0. `check` then refuses the commit, with a `next:` naming `relink`, the move back (`tessr help relink`) or
the merge of the Default branch, or, for a name that states another numbering's id, the exclusion or the adoption by its
path.

| Case | The line printed | Its `--json` item |
|---|---|---|
| the Registry holds unbound entries | `withheld<TAB><path><TAB>(spec holds unbound SPEC-2, SPEC-3)` | `{"registry", "path", "unbound"}` |
| the file of a retired Entry, moved | `withheld<TAB><path><TAB>(the file of SPEC-3, retired, moved from docs/spec/four.md)` | `{"registry", "path", "retired", "from"}` |
| the file of an active Entry, moved in a shift or an exchange, or to another Registry's folder | `withheld<TAB><path><TAB>(the file of SPEC-3, moved from docs/spec/four.md)` | `{"registry", "path", "moved", "from"}` |
| the file can be the document of an Entry whose own file holds another text | `withheld<TAB><path><TAB>(it may be SPEC-3, whose file docs/spec/four.md holds another text)` | `{"registry", "path", "text", "file"}` |
| a file the branch did not create | `withheld<TAB><path><TAB>(main changed it since this branch forked)` | `{"registry", "path", "behind"}` |
| another document stands at an Entry's place (UGD-9.1) | `withheld<TAB><path><TAB>(another document at the place of COIN-3)` | `{"registry", "path", "place"}` |
| a shallow clone | `withheld<TAB><path><TAB>(git cannot prove which entry it is: this clone is shallow)` | `{"registry", "path", "unproven"}` |
| the commit changes the storage | `withheld<TAB>technical_docs/adr/003-c.md<TAB>(the commit changes registries.decisions.storage; adopt it once the change lands)` | `{"registry", "path", "storage"}` |
| the name states another numbering's id | `withheld<TAB>ERCS/eip-2.md<TAB>(the name states EIP-2, an id of another numbering; if it is a record of ercs, adopt it by its path)` | `{"registry", "path", "states"}` |

`--json` lists them under `withheld`, a key present only when one is withheld. `nothing to adopt` is printed only when
nothing is adopted or withheld.

In Remote mode the staged adoption needs the remote. When the remote is unreachable it fails the commit with
`E-ALLOC-REMOTE`, with no provisional fallback. A commit aborted after the hook adopted leaves pending gaps, which are
never reused, unless the Horizon moves past them (UG-17.2).

#### 3.3.2. During a schema bump the consent is absent

A bump is in flight when the Desired state is of an older schema than this tool's: its registries file parses as TOML
and declares a lower integer `schema` (UGD-7.1). The adoption does the same when that number is higher, and `check` then
refuses the commit.

The staged adoption then writes nothing, does not converge, prints nothing and exits 0, as with the policy absent,
whatever `policy.adopt_on_commit` that file holds. A consent is read only from a Desired state this tool validates, and
the staged configuration, the only one it could read, cannot grant it.

`check` then judges the bump (UGD-7.1), and C3 refuses every unregistered candidate the commit stages. So a bump lands
without new entries, and they are adopted after it.

Every other Desired state this tool cannot read (absent, unparseable, a defect at its own schema) still fails the commit
with its `E-CONFIG-*` code, exit 1, before `check` runs.

### 3.4. What the hook does, case by case

#### 3.4.1. A refused file that is no record yet

The `next:` of `E-ENTRY-UNREGISTERED` is the adoption, and an adoption gives a number for good. Whether the file is a
record is yours to say. `tessr explain E-ENTRY-UNREGISTERED` names the other case:

```
$ tessr explain E-ENTRY-UNREGISTERED | sed '1d;$d'
A staged tree or a commit holds a file its Registry's template numbers that no
Ledger row records. Adopt it, or relink it if it is a moved Entry's file. A
file that is no entry does not belong in the folder: move it out, since a
number is given for good.
```

Keep a document you are still writing outside every Registry's folder. Here `docs/decisions/expiry.md` holds notes on a
decision not taken yet, and the commit that stages it is refused. You move it out, and the commit is made:

<!-- replay
git checkout -q main
git checkout -q -b expiry
printf '# Expiry\n\nNotes on a decision not taken yet.\n' > docs/decisions/expiry.md
git add docs
-->

```
$ git commit -m "Notes on expiry"  # exits 1
$ git mv docs/decisions/expiry.md docs/notes/expiry.md
$ git commit -m "Notes on expiry"
```

#### 3.4.2. A merge that holds a finding stops

Here two branches each set the `Owner` cell of `RISK-1`, a row of a File registry of table rows that merges by union, so
the merge keeps both rows:

<!-- replay
git checkout -q main
cd ..
cat > risks.toml <<'TOML'
schema = <schema>

[project]
name = "risks"

[allocator]
remote = "origin"

[registries.risks]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risks.storage]
kind = "file"
path = "docs/risks.md"

[registries.risks.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Risk"
TOML
mkdir -p risks.files/docs
printf '# Risks\n\n| Id | Risk | Owner |\n|---|---|---|\n' > risks.files/docs/risks.md
sh -e build.sh risks
cd risks
tessr setup hooks > /dev/null
tessr mint risks "Outage" > /dev/null
git add docs && git commit -q -m "RISK-1" && git push -q origin main
git checkout -q -b feature
sed -i.orig 's/| RISK-1 | Outage | *|/| RISK-1 | Outage | Bob |/' docs/risks.md && rm docs/risks.md.orig
git commit -q -a -m "Bob owns RISK-1"
git checkout -q main
sed -i.orig 's/| RISK-1 | Outage | *|/| RISK-1 | Outage | Ada |/' docs/risks.md && rm docs/risks.md.orig
git commit -q -a -m "Ada owns RISK-1"
-->
<!-- replay: in risks -->

```
$ git merge feature  # exits 1
$ tessr check --tree staged  # exits 1
1 finding in 1 file
tessr: error[E-FORM-ROWS]: docs/risks.md:6:3: two rows have one key; expected a key unique in the file, found key RISK-1, also the row at line 5.
  next: change one of the two rows so that every key is unique
stamp: staged d1160a751292, 1 path differs (110fbc23aab1) · default branch 9b7d7268eb59 · ledgers 7a2060973ad8
```

The merge exits 1 and stays in progress: `MERGE_HEAD` is kept and the merge's result is staged. Delete the row you do
not keep, run `git add docs/risks.md`, then `git commit`, which runs the `pre-commit` hook on the repair.

A merge that holds no finding prints git's lines alone and completes. `git pull` merges the same way.

Before a `git merge` or a `git pull`, a printed one included, move aside a file that `.gitignore` excludes and that the
other branch holds: git replaces it with the branch's, and says nothing.

Some operations run neither hook, and the CI gate (UG-11) judges each of them on the pull request:

- a fast-forward, which makes no merge commit;
- `git rebase`, of which the `post-rewrite` hook speaks once it is made, and a cherry-pick;
- `git merge --no-verify`, which skips the hook as `git commit --no-verify` does.

#### 3.4.3. A clone with no hook is told

A clone does not get its hooks from the remote, so a teammate's fresh clone commits unchecked until it runs
`tessr setup hooks`. In such a clone, two lines follow a command's output on standard error:

- after a command that writes what a commit carries, whether or not standard error is a terminal: `mint`, `sync`,
  `adopt`, `relink`, `fix` and its subcommands, `setup agents`, `registry move` and `registry migrate`;
- after `status`, `check` other than `--tree staged`, `brief`, `resolve`, and any `--plan`, on a terminal only.

<!-- replay
git merge --abort
cd ..
git clone -q acme.git teammate
-->
<!-- replay: in teammate -->

<!-- replay: at a terminal -->

```
$ tessr status
mode: remote (origin)
configuration: default branch at 7f01898f6fa4
drafting: off
registries:
  KEY        PREFIX  COUNTER  PATH            TITLE
  decisions  DEC           2  docs/decisions  Decisions
tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked
  next: tessr setup hooks
```

`tessr setup hooks` installs the hooks, and the lines stop. Any file at `git rev-parse --git-path hooks/pre-commit`
silences them, a hook manager's included, whether or not a `pre-merge-commit` hook is there. The lines are never printed
under `--json` or after a refusal, and they change no exit code.

#### 3.4.4. A commit that repairs the Default branch's configuration passes

The configuration on your Default branch can end up refused, through a commit made without the hook or pushed from
elsewhere. Every side effect, `mint` among them, then refuses with
`next: repair .tessera/registries.toml and land it: the commit hook judges a repair by its own configuration`.

`check` on the staged tree, the working tree or a commit, the commit hook and CI all judge a tree whose own
configuration validates by that configuration, and print:

<!-- replay
cd ..
cp acme.toml repair.toml
sh -e build.sh repair
cd repair
sed -i.orig 's/^title = "Decisions"$/title = 5/' .tessera/registries.toml && rm .tessera/registries.toml.orig
git commit -q -a -m "Retitle the decisions" && git push -q origin main
sed -i.orig 's/^title = 5$/title = "Decisions"/' .tessera/registries.toml && rm .tessera/registries.toml.orig
git add .tessera
-->
<!-- replay: in repair -->

```
$ tessr check --tree staged 2>&1 | grep -A 1 'notice\[config\]'
tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.decisions.title), and this tree repairs it: land it
  next: commit it, then push it: git push origin main
```

Here `check` judges the staged repair, so its `next:` commits it before the push. The commit hook prints the same notice
for the commit it is making, and its `next:` is the push alone, which lands that commit.

The keys that loosen judging, and the ignore list, come from the newest commit of the Default branch's first-parent
history whose configuration validated. The repair therefore grants itself no leniency.

A tree whose own configuration is refused too is refused at its own key. The Default branch's refusal is located at its
ref, `origin/main:.tessera/registries.toml#registries.decisions.title`.

`tessr system fetch`, and the lazy fetch of `check`, `brief` and `resolve`, read the configuration that judges your
working tree, so both run during a repair. They run during a move between Local mode and a remote too, whose tree is
judged by the mode it leaves: a move to Local mode still fetches from the remote, and a move to a remote fetches no
Ledger. Where the tree is judged by neither configuration, `tessr system fetch` gives the refusal, and a lazy fetch
counts as failed: the run gives its first answer.

#### 3.4.5. A move staged, then an edit not staged

The working tree is judged as `git commit -a` would record it. A move the index holds, then an edit of the moved file
the index does not hold, is one step from `HEAD`. The Entry is `E-ENTRY-UNBOUND` in the working tree as in that commit.
Its `next:` names the order that passes:

`to keep the move git proves, commit it alone, then the edit: git commit -m "Move DEC-1"; to bind it to the new path instead: tessr relink DEC-1 docs/decisions/DEC-1-one.md`

Run that `git commit` before you stage anything else or begin a merge. It names no file, so that your edit stays out of
it. So it takes everything that is staged, and would end that merge under its own message.

#### 3.4.6. A commit that adds to a debt file passes and says so

The findings a file adds are counted by identity, the ignore list's (section 3.7), against the commit's base. The base is
the first parent for a commit, and `HEAD` for the staged or working tree. Lines are not part of the identity, so moving
lines adds nothing, and a file moved whole is compared with its old path.

Where a debt file adds at least one finding, `check` and the hook print one line per file, in path order, on standard
error after the findings. On the same commit, `tessr check --tree <commit>` names it:

<!-- replay: in journal -->
<!-- replay
printf 'The budget of NOTE-8 is in [the budget](budget.md).\n' >> journal.md
-->

```
$ git commit -q -a -m "journal grows"
$ tessr check --tree HEAD
✓ 0 findings
tessr: notice[debt]: commit 7129714e022d adds 2 findings to the debt of journal.md (2 → 4)
debt: 4 findings in 1 file, not counted in the verdict (tessr check --debt lists them)
stamp: commit 7129714e022d · default branch 7129714e022d · ledgers ac2acf54f010
```

On the working tree the line reads `the working tree adds`. A commit that only pays debt down, or trades nothing, prints
nothing. A root commit has no base and prints none. The notice changes no exit code, and nothing of it is stored: it is
read from the two trees on every run.

#### 3.4.7. Before the first configuration lands

A commit whose staged tree holds no `.tessera/registries.toml` passes with nothing printed only when your Default branch
holds no configuration or has no commit yet. So the hooks that `tessr init`'s draft installs never stop your other work.
Another branch of your clone, such as a draft in review, is no evidence either way.

The hook locates your Default branch as every command does: from a configuration in your working tree, else in `HEAD`.
With none, it reads each remote's `HEAD` record, or in Local mode the branches that the configurations at your local
branches name.

When a configuration locates it and your clone records no `HEAD` for the remote, the hook asks the remote, as every
command does, and records nothing. When it cannot locate the Default branch, the commit is refused `E-CONFIG-SOURCE`
at `refs/remotes/<remote>/HEAD`: a remote that does not answer, or a `HEAD` record, or the remote's answer, naming a
branch your clone does not hold, as a single-branch or shallow clone leaves it; with no configuration, a missing
record too. Its `next:` is
`git fetch <remote> && git remote set-head <remote> --auto`, prefixed `git remote set-branches --add <remote> '*' && `
when the clone fetches no other branch.

Once the Default branch holds a configuration, every commit is judged:

- a commit on a branch that never held the configuration is refused `E-CONFIG-SOURCE`, `next: git merge origin/main`
  (`git merge main` in Local mode);
- a commit that removes the configuration is refused too.

`tessr check --tree staged` still refuses a tree with no configuration, with `next: restore .tessera/registries.toml in
the judged tree`.

#### 3.4.8. The commit that adds the first configuration

While your Default branch holds no configuration, the hook and `tessr check` judge a tree whose configuration validates
by that configuration, each Registry as its creation would adopt it. They write no Ledger, and print
`tessr: notice[config]: the default branch holds no configuration, and this tree declares the first one: land it`, then
the landing that remains.

A tree that installs Tessera again after a clear is judged first against the start a reinstall's draft takes. That start
is your clone's view of the clear's witness, else the newest `[horizon] start` your Default branch's history declares. A
tree that does not descend from it is refused `E-CHECK-START`, `next: tessr fix` (UG-18.6).

The editor keeps answering nothing until the configuration lands (UG-5.3).

#### 3.4.9. After a `git pull`

In a clone where `tessr setup hooks` ran, a pull brings the ledgers with the entries (UGD-17.11), and the
hook judges, offline, against what it brought. A pull that names its own refspec, `git pull origin main`, brings none,
and leaves the Ledger view behind the entries it brings. Since the hook runs `--changed`, it is then refused only for a
commit whose changed paths hold the finding:

- an edit of a File registry's file holding a row granted elsewhere;
- an edit of an Entry file granted elsewhere.

A commit elsewhere passes. Such a refusal, a number above the view and nothing else, fetches the ledgers once (UGD-7.1),
and the commit passes on it. Offline, its `next:` is the fetch, and the same commit passes after it.

With `policy.adopt_on_commit = true` the hook's adoption fetches before it adopts, so the commit passes and adopts
nothing that was granted.

#### 3.4.10. The sync notice

On any branch, when your Default branch, as last fetched, states numbers above their Registry's Ledger view, the hook
and `tessr check --tree staged` print one notice, after the errors and before the stamp. It counts each number once
within its Registry, however many files state it, summed over the registries.

Here a pull that named its refspec, which brings no Ledger, brought `DEC-4` and `DEC-5`, and a commit elsewhere
passes. The hook's own check, run by hand, prints the
notice:

<!-- replay
cd ..
cp acme.toml sync.toml
sh -e build.sh sync
cd sync
tessr setup hooks > /dev/null
tessr mint decisions "One" > /dev/null
tessr mint decisions "Two" > /dev/null
tessr mint decisions "Three" > /dev/null
git add docs && git commit -q -m "Three decisions" && git push -q origin main
cd ..
git clone -q sync.git peer
cd peer
tessr mint decisions "Four" > /dev/null
tessr mint decisions "Five" > /dev/null
git add docs && git commit -q -m "DEC-4 and DEC-5" && git push -q origin main
cd ../sync
git pull -q origin main
printf '# Notes\n' > notes.md
git add notes.md
-->
<!-- replay: in sync -->

```
$ tessr check --tree staged --changed
✓ 0 findings
tessr: notice[sync]: 2 numbers on the default branch are above this clone's ledger view (tessr status lists them)
  next: fetch the ledgers: tessr system fetch; if this notice stays, see each number and its claim: tessr status
stamp: staged 3af2c04ae114, 1 path differs (47fa877bfeef) · default branch 3af2c04ae114 · ledgers 18ed433d2978
$ git commit -m "Add notes"
```

- Its `next:` is the fetch. A number the fetch leaves above was never granted, and `tessr status`'s view notice names it
  and its claim (`tessr explain UC-4.7`).
- Its test is the one `tessr status`'s view notice makes.
- It reads no network, fetches nothing, and changes no exit code.
- For one number it reads `1 number on the default branch is`.
- `--json` carries it as `"sync": {"count": <n>}`, a key absent when no notice prints.

#### 3.4.11. A printed commit takes each named file whole

A `next:` that commits names its files, and git commits each one with every edit that you made in it. Where such an edit
cites a document that no commit holds, the hook refuses the commit, and nothing is committed or pushed. Commit that
document too, then run the line again.

### 3.5. With the pre-commit framework

A repository that manages its hooks with [pre-commit](https://pre-commit.com) does not run `tessr setup hooks`. It names
Tessera's source repository and the hook ids `tessr-check` and `tessr-check-merge` in its `.pre-commit-config.yaml`,
then runs `pre-commit install --hook-type pre-commit --hook-type pre-merge-commit`. The `.pre-commit-hooks.yaml` of
Tessera's source repository declares both hooks:

<!-- replay: not run: a configuration the reader writes -->

```yaml
repos:
  - repo: https://github.com/CodeRoasted/tessera
    rev: <commit sha>
    hooks:
      - id: tessr-check
      - id: tessr-check-merge
```

The framework installs `tessr` from that ref into an environment of its own. Every clone's hook therefore runs the one
`tessr` that `rev` names, the single version a team keeps (UG-1.6).

What the framework's hook does:

- `tessr-check` runs `tessr system pre-commit` before every commit, at the `pre-commit` stage alone.
- `tessr-check-merge` runs `tessr system pre-merge-commit` before every merge git completes on its own, at the
  `pre-merge-commit` stage. The framework runs no `post-merge` or `post-rewrite` stage for this check, so a clone
  using it hears CI's verdict on a merge commit, and what a rebase moved, only from the hooks `tessr setup hooks`
  writes.
- It passes no file names (`pass_filenames: false`), because `check` reads the index itself.
- It runs on every commit (`always_run: true`), so a commit that only deletes files is judged too.
- Its exit code is `check`'s.
- The framework prints `check`'s output when the hook fails, and only then. A draft notice is therefore not shown: the
  commit passes, and a check of the commit refuses the draft.
- When your Desired state sets `policy.adopt_on_commit = true`, it adopts, as the hook of `tessr setup hooks` does.

### 3.6. Validators never write your files

`setup validate`, `check`, `status`, `resolve`, `brief`, every `--plan` and the Derived index write no file of the
working tree, no git index, no Ledger and no branch.

A fetch one of them makes moves only your clone's view of the remote: its fetched refs, the Default branch's
remote-tracking ref and the high-water marks.

- `check`, `brief` and `resolve` fetch the ledgers once for a number above that view (UGD-7.1).
- `setup converge --plan` fetches as its act does.
- `sync --plan`, `mint --plan` and `retire --plan` read the remote and move no ref (UGD-3).

`fix`, `fix confirm`, `fix renumber` and `registry migrate` write only the working tree, the Moves file included.
`fix confirm` and `fix renumber` append a line to the Moves file (`tessr help fix renumber`). None of them writes a
Ledger.

### 3.7. The ignore list

A finding your Default branch holds, and that your team judges a false positive, is ignored by name. One item of
`.tessera/ignore.toml` names that one finding, and `check` lists it where it would refuse it. UG-7.3 gives the route for
landing an item.

No flag, environment variable or hook option silences `check`, and nothing in the list can ignore a whole code, a whole
path or a pattern.

For example, `docs/history/2019-notes.md`, on the Default branch, quotes a former project's `DEC-41`, and
`tessr check --tree default` refuses it `E-CITE-UNKNOWN`. The list that ignores it:

<!-- replay: in acme -->
<!-- replay: shows cat ../acme/.tessera/ignore.toml -->

```toml
$ cat ../acme/.tessera/ignore.toml
schema = 1

[[ignore]]
code = "E-CITE-UNKNOWN"
path = "docs/history/2019-notes.md"
address = "DEC-41"
count = 1
reason = "A quotation of a former project's numbering, kept verbatim."
```

Once that list has landed, alone, `tessr check --tree default` passes, with its `ignored[…]` line:

```
$ tessr check --tree default
✓ 0 findings
ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:28: DEC-41 is above this clone's view of the decisions ledger, last fetched at head 4a885fd14468; reason: A quotation of a former project's numbering, kept verbatim.
stamp: commit 7f01898f6fa4 · default branch 7f01898f6fa4 · ledgers 14a69ac4fd40
```

The line reads `is above this clone's view` because an ignored finding starts no fetch (UGD-7.1): this run did not ask the
remote. It says nothing about your clone being behind. After a fetch, `tessr check --tree default --fetched` prints the
same line as `DEC-41 was never allocated, though the ledgers were just fetched`.

To back out, remove the item and fix the finding in the same change. Once the item is gone, the finding is refused again
at once, on your branch.

#### 3.7.1. Where the list lives

The list is `.tessera/ignore.toml`, its own file beside `registries.toml`, so its diffs are reviewed on their own. With
the file absent, nothing is ignored. The file carries its own `schema = 1`. Its JSON Schema ships beside the
configuration's, at `src/tessr/config/schema/tessera-ignore-1.json` in Tessera's source repository.

#### 3.7.2. The keys of an item

An item names one finding, never a class.

| Key | Required | Rule |
|---|---|---|
| `code` | yes | one code exactly, from the list below |
| `path` | yes | one repository path exactly, matched byte for byte. A glob or a directory matches nothing. It is the path the finding is located in, before its `:line:col`. For `E-ENTRY-UNBOUND`, it is the path the Ledger records for the Entry, where the finding is located |
| `address` | when the finding carries one, absent otherwise | for every `E-CITE-*` finding, the cited Address as written. For `E-CITE-PADDED` and `E-CITE-WIDTH`, which cite nothing, the lookalike token as written (`DEC-0041`), so a quotation of a project that pads its numbers is ignored like any other quotation |
| `count` | no, default 1 | the number of findings with this code, path and Address the item ignores |
| `reason` | yes | 1 to 500 characters, no newline: the review record |

Lines are not named, because a line moves with every edit above it. The count keeps an item from silently ignoring a
second, new occurrence.

`code` takes the codes `check` reports with exit 1 in C2 to C4 (UGD-7.1):

`E-ENTRY-UNBOUND`, `E-FORM-NAME`, `E-ENTRY-NAME`, `E-FORM-ANCHOR`, `E-FORM-LABEL`, `E-FORM-ROWS`,
`E-ENTRY-UNREGISTERED`, `E-CITE-UNKNOWN`, `E-CITE-PADDED`, `E-CITE-WIDTH`, `E-CITE-SECTION`, `E-CITE-PENDING`,
`E-CITE-PROVISIONAL`, `E-CITE-STALE`, `E-CITE-IDENTITY`, `E-CITE-HISTORY`, `E-CITE-DROPPED`, `E-CITE-RELEASED`,
`E-CITE-REMOVED` and `E-CITE-FROM`.

Every other code is refused `E-IGNORE-CODE`, at the item's `code` key:

- a configuration code (`E-CONFIG-*`, C1);
- a code of a cannot-judge exit 2 (`E-CHECK-LEDGER`, `E-CHECK-SHALLOW`, `E-RESOLVE-SHALLOW`, `E-GIT-VERSION`);
- `E-CHECK-BUMP`;
- `E-CHECK-CONFLICT`: a conflict is never a false positive, and markers meant as text belong in one code
  block that holds them all;
- `E-CHECK-DEPTH`: past the limit the file is not read as a page shows it, so a Citation could hide there;
- `E-CHECK-BINARY`: nothing of the file is read, so every Citation in it is hidden;
- `E-FORM-PORTABLE`: a name that is not portable, or that collides, breaks a checkout on another system, so it is never
  a false positive (UGD-16.1);
- a code of C5 or C6;
- a code `check` never reports;
- this section's own codes;
- the Global registry's codes (`E-NAME-*`, UGD-12): a declaration is corrected in its row or by a Ledger act;
- `E-CITE-NAME-RETIRED`: the line that writes a retired name already holds the exact, local escape, a code span or a
  block quote, and an ignore item would keep a withdrawn name making an edge to its Entry (UG-12.4).

Other defects of the file:

- An `address` missing where the finding carries one, or present where it carries none, is refused `E-CONFIG-SCHEMA` at
  the item's `address` key.
- Two items with one (`code`, `path`, `address`) are refused `E-IGNORE-DUPLICATE`, at the second.
- Every other defect is `E-CONFIG-SYNTAX` or `E-CONFIG-SCHEMA` at its position or key, as for the configuration (UGD-15):
  an unknown key, a missing `schema`, `path` or `reason`, a `count` below 1.

#### 3.7.3. Which list applies

A branch never grants itself a silence, and may always drop one. Two lists are read:

- the Desired state's, at the Default branch's commit (UG-15.1);
- the Judged tree's own: the index's or the commit's blob, or the working tree's file. For `--tree default`, it is the
  same list.

The intersection is the general rule. An item applies when both lists hold its (`code`, `path`, `address`), with the
lower of its two counts. The reason printed is the Judged tree's. So a branch that removes an item, or lowers a count,
is judged without it at once. An item or a raised count that a branch adds applies nowhere until it lands.

The list-only change is the exception. A Judged tree is a list-only change when both of these hold:

- its `.tessera/ignore.toml` differs from the Default branch's: added, removed or changed;
- every other path it lists is a path of the Default branch's commit, with the same blob and mode, and the reverse.

A list-only change is judged with its own list.

- The paths compared are those the judgement reads, the ones its stamp counts (UGD-7.2), so an untracked file that nothing
  reads does not count.
- A tree equal to the Default branch's commit is no list-only change: the two lists are one, and its stamp carries no
  ignore-list clause.
- A list-only change holds no finding the Default branch does not hold. What it adds silences a finding already there,
  and its diff is the list alone, reviewed alone.
- On a pull request, CI judges the merge (UG-11), so a list-only change is a pull request that changes nothing but the
  list. A branch behind the Default branch that still differs elsewhere gets the intersection.

It follows that an item applies only to a finding your Default branch already holds:

- A branch that adds a file and its item together gets the intersection, and the finding stays an error. A new file can
  never land with its own item.
- A list-only change naming a finding the Default branch does not hold is refused `E-IGNORE-STALE`.
- For a new file, take what is no Citation out in the same commit: a code span in markdown, or a directive with its
  reason, `tessr:ignore <reason>`, on the line in any file (UGD-8). `check` counts each directive. Or land a pattern of
  `citations.history` or `citations.exclude` first, alone: it may name a file that does not exist yet.
- For a Citation that must stay one, no commit lands the finding with its item: correct the Citation.

A list with any defect ignores nothing, because it is reviewed whole. `check` reports the defects of the Judged tree's
list in C1's place, so a pull request breaking the list is refused before it lands. While the Default branch's list is
defective, only a list-only change that repairs it ignores anything.

A finding can stay an error while the Judged tree's list holds an item for it beyond what applies: an item the Default
branch's list lacks, or a count above its count. The finding keeps its message, and its `next:` is:

`an item applies once it is on the default branch, and only to a finding already there: fix a finding your change brings at its line (a code span or a quotation for a citation), or land the item alone if the finding is on the default branch`

When the list-only rule chose the Judged tree's list, the stamp's `configuration:` line, under `--verbose`, ends
`; ignore list: <tree> (only the list differs from the default branch)`, and `--json` carries `"ignore_list": "tree"`.
Otherwise `--json` carries `"ignore_list": "intersection"`. The key is present whenever `ignored` is.

#### 3.7.4. How an item applies

After C2 to C4, each finding whose (`code`, `path`, `address`) matches an applying item is ignored, up to the applying
count, in location order. It is not an error, and the exit code does not count it. A finding beyond the count stays an
error.

An ignored finding is listed with its reason:

- In text, one line per ignored finding on standard output, after the errors and before the stamp:
  `ignored[<code>]: <location>: <message>; reason: <reason>`.
- In `--json`, an `ignored` list beside `errors`. Each item is the finding's error object plus its `reason`. The list is
  present whenever the Judged tree or the Default branch holds the file.

Ignoring applies on every tree and under `--changed`. The language server, which judges as `check --tree worktree` does,
publishes no diagnostic for an ignored finding.

#### 3.7.5. An item accepts one verdict

A Citation of a section outside its Registry's Cite-from policy has one verdict, `E-CITE-FROM`. When an item accepts it,
the Citation is judged by the next verdict: a section whose title changed is `E-CITE-STALE`, shown, with
`next: tessr fix`.

`tessr fix` rewrites the Citation, never the list. The item then matches nothing and is `E-IGNORE-STALE`, and the
rewritten Citation's own `E-CITE-FROM` is reported. Accepting the new token is your decision, as accepting the old one
was. An item for that `E-CITE-STALE` accepts it in its turn.

#### 3.7.6. A stale item is itself a finding

Staleness is judged on the Judged tree's list, by a full `check` and by `--changed` alike. So the commit that clears an
ignored finding removes its item, or lowers its count. That holds for a finding cleared from another file, as when the
commit adds the file a link missed. An item that was stale before does not stop a commit that leaves
`.tessera/ignore.toml` and `.tessera/registries.toml` alone and clears no more of the item's findings. The merge hook
leaves an item for a cited section's identity to the `post-merge` hook.

An item of the Judged tree's list is refused `E-IGNORE-STALE` (exit 1) when the tree's findings,
counted before any is ignored, hold its (`code`, `path`, `address`) fewer times than its `count`.

- The finding is located at the item's `[[ignore]]` line in the Judged tree's `.tessera/ignore.toml` (`:<line>:1`). An
  item written in an inline array is located at its key, `#ignore[<i>]`.
- Its `next:` is to remove the item or lower its count.

So a pull request that fixes an ignored finding removes its item in the same change. CI runs the full check, where
staleness is judged.
