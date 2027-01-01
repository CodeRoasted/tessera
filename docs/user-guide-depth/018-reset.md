# UGD-18 — Recovery: what a reset writes, its witnesses and its floor

In depth for UG-18: the commit and refs a reset writes, its plan line by line, the witnesses that set its floor, what
happens to entries and citations, the reset in Local mode, and the undo of a clear that git stops.

## 1. The reset commit and its parents

A reset writes one reset commit on the Registry's Ledger. Its parents are every Ledger history the reset knows, in
this order, each once:

1. the remote's Ledger head, when the remote holds one;
2. the head this clone last saw, its High-water mark (UG-17.5), when that is another commit;
3. each `--include` commit, in the order you gave them. A head that git still holds in your clone, though no command
   read it (UGD-17.11), is joined so and in no other way.

A parent that is an ancestor of an earlier parent is left out, since its history is already joined. An `--include`
commit must be a Ledger commit of this Registry, else `E-RESET-INCLUDE`.

The Ledger's head may be no Tessera Ledger commit, such as a commit pushed to the ref by hand (UG-17.5). It stays a
parent, so the reset commit is its child and its push a fast-forward. No row is read from it. Its rows are read from
its nearest ancestors that are Ledger commits of the Registry, beside the other parents. The floor also counts the
`counter` it states when that file is a number. With no Ledger commit among its ancestors it gives no row, and the
other parents and the witnesses decide.

The commit's counter is the floor (section 9). Its epoch is one more than the greatest epoch any parent or reset ref of
the Registry holds.

## 2. Which rows are kept

Every number that any joined history records gets exactly one row in the reset commit:

| The number's rows across every joined history | Its row after the reset |
|---|---|
| some joined head records it `retired` | `retired`, as before. A restore made in a history whose head the reset joins with another that records the number retired is lost, and is made again (UG-9.6) |
| every history records it `active`, and its document states the number | `active`: kept |
| every history records it `active`, and its document does not state the number: an unnumbered file, a row keyed by its text | `released`, reason `unnumbered` |
| two histories gave it to two documents | `released`, reason `granted twice before this reset` |
| one history records it `active`, and an earlier reset released it in another | `released`, reason `released by an earlier reset` |

- **A document states its number** where a run of digits in its path under the storage is that number, leading zeros
  aside, or where its row's key is its id. The path counts whatever `file_name` your configuration declares, and the id
  under the Registry's current prefix or a former one that a joined history records. So no change of `file_name`,
  prefix or storage releases a number, whether `tessr sync` has recorded the moves or not.
- **A document that moved** is also read where it stands in the commit the plan read: at the end of an exact move that
  git proves, or at the path of a landed `relink` line (UGD-9). A clone too shallow to tell is refused
  `E-RESOLVE-SHALLOW`, `next:` `git fetch --unshallow`.
- **One grant, two places.** Two histories that share the commit which gave a number, and record it at two places, gave
  it once: it is kept at the place that one of them changed it to. Where both changed it, it is kept at the one your
  Default branch holds, and where it holds both or neither, at the first parent's. Two histories that share no such
  commit gave it to one document where they record one place, or two places that an exact move joins.
- A kept row holds a recorded place. The next `tessr sync` records a move that none had recorded.

Read `kept` and `released` in the plan before you apply it. Under `kept`, one line for each number that only the path
of its file states, under no template of your configuration, says so: `kept DEC-3: its path holds 3
(docs/adr/chapter-3.md)`. `--json` lists them as `kept_by_path`. Check three cases:

- A file adopted by mistake whose path holds the number it was given, such as `chapter-3.md` as `DEC-3`, is kept.
  `tessr retire` ends it.
- Two documents that two histories gave one number, at one path, are kept as one. Where their titles differ, the plan
  says so: `kept DEC-7: two histories gave it to docs/adr/DEC-7.md, as "Harbour gate" and as "Day shift"`, listed under
  `kept_twice` in `--json`. git stops the merge of the second file: give that document another number there. After the
  reset, `check` accepts either of them at that path.
- An unnumbered file since renamed to its number, and edited in the same commit with no `relink` line, is released.

## 3. The two refs an apply moves

The apply moves two refs together, in one atomic push without force. In Local mode, where the ledgers are your clone's
own refs (section 12), it is one ref transaction.

- `refs/tessera/alloc/<registry>`, the Ledger, moves from the remote's head to the reset commit.
- `refs/tessera/reset/<registry>/<k>` is created at the reset commit. It is the reset's name, and `<k>` is its epoch.

Both move, or neither does. The old histories stay reachable, as the reset commit's parents. When another clone mints
between your plan and your apply, the push loses, the reset is never retried, and the apply refuses `E-RESET-MOVED`.
Run the plan again.

## 4. What a reset adds to the Ledger's files

Read sections 4 to 6 when you read Ledger commits yourself, or when an apply reports a failed push.

A reset adds a row state, a file and ops to the Ledger's tree (UGD-17).

The row state is `released`: `<n>\treleased\t<locator>\t<blob>`.

- The Locator is the row's last one.
- The blob is the released document's content as the Default branch held it when the reset was planned. It is the
  blob at that Locator, or at the path git proves the document moved to, in the tree of the Default branch's commit
  the plan reads. For a File registry's row, it is the row's bytes under its key in the file there. When that tree
  holds neither, it is the blob the row recorded last.
- `fix renumber` compares a Citation's segments with that blob, and says so when the clone holds no object for it
  (section 11). A File registry's released blob is an id only, as every row's blob is (UGD-17).
- No resolution reads either field.
- A number released by `--unknown released` has both empty: `<n>\treleased\t\t`.

The file is `epoch`: the decimal epoch, ending with LF. A Ledger without it is at epoch 0.

The ops are `reset <k>`, then one `release <n>` line per Released number, ascending.

The commit's `minter` is written as for a mint. Its identity and date are the Ledger's fixed ones (UGD-17), so its
tree depends on its parents and the plan only.

## 5. How an apply judges its push

The apply reads both refs back from the remote after the push. It reports what the read-back shows, never what git's
report of the push says. It succeeds only when the push exits 0, the reset ref reads back at the reset commit, and
the Ledger reads back at the reset commit or at a commit built on it. Such a commit is another clone's mint that
landed after your reset and before the read-back, counting from the reset's counter.

A refused push to `refs/tessera/*` quotes git's words the same way for a mint, a publish and a reset:

1. it takes every line of git's standard error, then each line of its standard output that starts with `!`, a refused
   ref with its reason;
2. it strips each line of the spaces around it, and leaves out a blank line and a line that is `remote:` alone;
3. it joins them by ` | ` after `git said: `, or writes the words `no output from git` when no line is left.

The rest of git's output is never quoted: its `To <url>` line, each ref it reports updated, and `Done`. The code
follows the quoted words:

| Git's words hold | Code |
|---|---|
| `GH013` | `E-ALLOC-REMOTE-RULESET` |
| `archived` and `read-only` | `E-ALLOC-REMOTE-ARCHIVED` |
| anything else | `E-ALLOC-REMOTE`, or `E-GIT` in Local mode |

A refusal whose read-back shows that a ref landed or moved quotes nothing. The read-back is its whole finding.

## 6. Drafted lines after a reset

An Entry or a name keeps its generation when every joined history recorded the same acts on it and the epoch keeps its
state. A line of the Moves file (UGD-3) written against it reads as before.

Any other Entry or name takes, at each generation, every act a joined history recorded there. It then takes one
generation more, the join, which no line states. A line any history recorded is inert in every tree. A line drafted
before the reset and not recorded is `E-DRAFT-CONFLICT` until you write it again against the epoch's generation.

## 7. Resetting the Global registry: a join by its names

A global row states no number, so the rows rule of section 2 would release every Global entry. A reset of the Global
registry, `tessr ledger reset <its key>`, joins its histories by their names instead. It has the same plan, digest,
typed key, witnesses and floor as any reset.

Two clones that ran Local mode, or a Ledger rewound and minted on again, leave two histories. The reset gives them
one, and nothing in it reads the order of its parents.

- An Entry is its Locator: its Declaring file and the slug of the name it was minted under, which no rename moves.
  Two histories that minted one name in one file hold one Entry, whatever number each gave it, listed `merged <id>`.
  Its state is the most ended a history records: retired before active.
- Its number is the lowest it holds that no other Entry holds in any history. An Entry whose every number another
  Entry holds too takes the next number above the floor, in the byte order of the locators, listed
  `<old id> -> <new id> "<primary name>"`. The plan then prints `counter <n>`. A number two entries held is released,
  as is any number a history granted that no Entry keeps. No Citation changes meaning, because a name is cited by its
  name, never by its number.
- A name one Entry holds in every history is kept, in the most ended state a history records: released, then retired,
  then active.
- An active name of an Entry the epoch holds retired is retired with it, for example when one history retired
  the Entry and the other bound it a new name. No active name stands on a retired Entry. `tessr ledger restore --name`
  returns one of them, and the Entry with it (UG-18.4).
- When two histories recorded two successors for a name, it keeps none. The plan lists both,
  `"<name>" two successors, none kept: …`, and `tessr fix name` then rewrites its citations.
- A name two histories bound to two entries was granted twice, `"<name>" granted twice: unbound`. The epoch binds it
  to no Entry, with one `unbind-name <n> <name>` op line per binding it voids. Its declaring row is then
  `E-NAME-UNREGISTERED`. `tessr adopt <file>#<name>` binds it to the Entry of the row that declares it. When a history
  records it released, it stays released: `granted twice: released`.
- A name a branch tip declares and no history binds is listed `"<name>" declared, bound by no history`. It reads
  `E-NAME-UNREGISTERED`, and its row is adopted.
- An active Entry the join leaves with no active name is retired, listed `left with no name: <id>`. `tessr ledger
  restore --name` returns one of its names, and the Entry with it (UG-18.4).
- A successor that named a renumbered Entry is rewritten to its new id. A successor two histories recorded otherwise
  is kept by neither.
- `--json` adds `"counter"`, `"moved"` (each `{"from", "to", "name"}`), `"merged"`, `"twice"`, `"unbound"` (each
  `{"name", "ids"}`), `"successors"` (each `{"name", "successors"}`), `"nameless"` and `"declared"`.

## 8. The plan, line by line

`tessr ledger reset <registry> --plan` prints these lines, in this order. `--json` gives the same as fields.

| Lines | What they say |
|---|---|
| `reset <registry> (remote <name>): epoch <k>` | the Registry, the mode, and the epoch the reset will write; `(local mode)` in Local mode |
| `parent <sha> counter <n> (<source>)` | each parent and its counter; the source is `remote head`, `last seen`, `--include`, or `ledger head` in Local mode |
| `parent <sha> not a ledger commit (<source>): rows read from <sha>, …` | a parent that is not a Tessera Ledger commit, and the Ledger commits its rows are read from; `no row: no ledger commit among its ancestors` when there is none (section 1). Its `--json` item adds `"ledger": false` and `"rows_from"` |
| `witnesses:` and `W1` to `W5` | each witness, its value and where it was read (section 9) |
| `floor <n> (set by <witness>)` | the floor, and the witness that set it |
| `kept`, `retired`, `released` | the rows: the kept ids, the retired ids, and each released id with its last file and its reason |
| `citations of released ids on the default branch: <n>` | each Citation of a released id in your Default branch's tree, as `<path>:<line>:<column><TAB><id>`: the lines `check` will refuse once the reset lands |
| `not listed: any entry given after <id>, …` and `citations on the default branch of numbers with no row: <n>` | only where the remote holds no Ledger and `--floor` sets the floor above every number the joined histories gave: an Entry given later has no row here, and loses its number if its document states none. Then each Citation of a number at or below the floor that no row records, as `<path>:<line>:<column><TAB><id>`; `--json` lists them under `unseen` |
| `nothing to reset: applying this plan is refused` | only for a plan with nothing to do (section 8.3) |
| `next:` | `tessr adopt <storage path> --plan` for the released documents, and `tessr check --tree default`; for a plan with nothing to do, the `next:` its apply's refusal gives, byte for byte (section 8.3), never `tessr check --tree default` alone |
| `step:` | each step a released document needs before or after its adoption, one line each (section 8.1) |
| `digest <hex>` | the digest you confirm. The commit of the Default branch that the plan read is part of it, so any landing changes it |
| `configuration: default branch at <12 hex>` | the commit of the Default branch whose configuration the plan read, and what your working tree changes in it (UG-15.1) |

### 8.1. The steps

Every released row's document is listed, from every history the reset joins. Its lines are read from the Default
branch's tree at the commit the plan reads. Adoption changes no file, so each is a step for you:

| Step | Text | `--json` |
|---|---|---|
| a file whose name states its Released number | `step: git mv <path> <a name stating no number>` | `{"path", "rename"}` |
| a row of a File registry whose key states its Released number | `step: <path>:<line>: change the row's key so it states no released number, then adopt the row under its new key` | `{"path", "line", "rekey"}` |
| each line of a released document, file or row, that cites a Released number, its title heading included | `step: <path>:<line>: rewrite <id> or remove it` | `{"path", "line", "cites"}` |

File registries get their steps too. A heading row's key states its id as a file name does, and a row's lines cite as
a file's do.

### 8.2. What the plan reads and needs

- The plan writes nothing. It fetches the remote's Ledger and reset refs as objects only. No ref moves, even when
  your `remote.<name>.fetch` maps `refs/tessera/*`, and git runs no automatic maintenance.
- It reads your configuration and your documents at the commit where your Default branch stands on the remote, not where
  your clone last fetched it. Any landing after that voids the plan: the apply refuses `E-RESET-MOVED`.
- The plan is computed even while the Registry refuses `E-ALLOC-REGRESSION`. `ledger reset` is the one command that
  reads a regressed Ledger, since it is the recovery.
- It asks your remote first. Offline, the plan and the apply are each refused `E-ALLOC-REMOTE`, exit 2, and write
  nothing. In Local mode no remote is asked.
- The plan reads this clone's High-water mark, and moves none. It also reads each head that git still holds in your
  clone, though no command read it (UGD-17.11). While one of them records a number that no joined history does, the
  plan refuses `E-RESET-HISTORY`, naming the number and the head. Join it with `--include <commit>` where the Ledger
  lost it. Leave it out with `--unknown released` where it was taken back on purpose: joined, its greatest number sets
  the floor for good. When the mark moves before you apply, the digest changes, and the apply refuses `E-RESET-MOVED`.
- The plan itself refuses `E-RESET-MOVED` when someone forces a ref it listed to another history before its fetch. Plan
  again.
- `ledger reset` needs git 2.34.1 or later, and checks it first: `E-GIT-VERSION`.

### 8.3. A plan with nothing to do

A plan has nothing to do when nothing would be released, there is one parent, and the floor equals the counter. Nor has
it where the Ledger was deleted and no `--floor` stands above every other witness: another clone may have seen later
numbers, so `tessr setup converge` asks a person instead. Such a plan ends `nothing to reset: applying this plan is
refused`, and the apply refuses `E-RESET-CONFIRM`. The plan prints the `next:` that refusal gives, byte for byte, so the
plan alone says what unblocks the clone:

| Case | `next:` |
|---|---|
| the remote holds no Ledger, and the parent is this clone's last-seen head | the `next:` of `E-ALLOC-REGRESSION` (UG-17.5): the way out of a fork, or `tessr setup converge`, which asks before it puts that head back. After a purge or a clear by an earlier build, `git push <remote> <head>:refs/tessera/alloc/<registry>` |
| the remote holds no Ledger, and the `--floor` you gave is not above every other witness | `raise --floor above n, the greatest number this plan reads: tessr ledger reset <registry> --floor <a number above n> --plan`, with the options you typed |
| no Ledger exists anywhere, or the remote's head is the one parent | `nothing to do` |

The refusal's first line says that a reset that changes nothing is not written:

<!-- replay
cat > land.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
cd "$1" && git init -q -b main
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
SCRIPT
mkdir -p acme/.tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' > acme/.tessera/registries.toml
sh -e land.sh acme
cd acme
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint decisions "Queue jobs" > /dev/null
tessr mint decisions "Shard by tenant" > /dev/null
git add . && git commit -q -m "Four decisions" && git push -q origin main
-->
<!-- replay: in acme -->

```
$ tessr ledger reset decisions --confirm decisions --digest "$(tessr ledger reset decisions --plan --json | sed -n 's/.*"digest":"\([0-9a-f]*\)".*/\1/p')" 2>&1 | sed -n 1p
tessr: error[E-RESET-CONFIRM]: decisions: the reset would change nothing, and a reset that changes nothing is not written; expected a reset that releases a number, joins histories or raises the counter, found nothing to reset.
```

A remote ref rewound to an ancestor of the head this clone saw never gives an empty plan. That ancestor and the head
are the reset commit's two parents (section 1), and the reset joins them.

## 9. Where the next number starts: the witnesses and the floor

The Reset floor is the reset's counter: the next mint gets the floor plus one. It is the greatest value of five
witnesses. A Reset witness is a source of evidence about the numbers the Registry has granted:

| Witness | Value |
|---|---|
| W1 the histories | each joined commit's counter, and the greatest number in its rows |
| W2 the High-water mark | the counter this clone last saw (UG-17.5), even when its commit is gone from the clone |
| W3 the reset refs | the counters of every commit reachable from a `refs/tessera/reset/<registry>/*` ref, local or on the remote |
| W4 the branch tips | the greatest number the Registry's storage states at the tip of each local branch and remote-tracking branch: file names its template numbers, ids of numbered rows. The Default branch's tip is read as it stands on the remote |
| W5 `--floor` | the number you give with `--floor <n>`, which may only raise the floor |

The floor is never below the number before the Registry's `counter_start`. When you raised that key after the first
mint, a reset is what starts the numbers there, where the remote holds the Ledger, and the plan reads `(set by
counter_start)`.

### 9.1. Run `git fetch` before the plan

W4 reads the branch tips your clone holds. Here a colleague pushed a branch `draft` that holds a file
`docs/decisions/DEC-9-sharding.md`. Before the fetch, the plan read `W4 branch tips: 4
(refs/heads/main:docs/decisions)` and `floor 4 (set by W1)`. After it:

<!-- replay
cd ..
git clone -q acme.git colleague
cd colleague
git checkout -q -b draft
printf '# DEC-9 — Sharding\n' > docs/decisions/DEC-9-sharding.md
git add . && git commit -q -m "Sharding" && git push -q origin draft
-->
<!-- replay: in acme -->

```
$ git fetch
$ tessr ledger reset decisions --plan | grep -E "W4|^floor"
  W4 branch tips: 9 (refs/remotes/origin/draft:docs/decisions)
floor 9 (set by W4)
```

### 9.2. A missing history

The plan refuses `E-RESET-HISTORY` where this clone knows of numbers that no joined history records. Its `next:`
depends on what the clone holds:

- **The clone no longer holds the commit that W2 names**, or W2's counter is above every joined one: `git fetch
  <remote> <sha>`, then `--include <sha>`. A Ledger commit stays fetchable by its id until the host cleans up
  unreachable objects (UG-17.3).
- **git still holds a head that no command read** (UGD-17.11): there is nothing to fetch, and the remote may no longer
  have it. The refusal names each such head and its numbers. Join each one that the Ledger lost with `--include <sha>`.
  If its owner took one back on purpose, add `--unknown released`, which leaves out every head you did not join.
- **A head holds lost numbers and one taken back**, as a lost `DEC-4` and then a mistaken `DEC-9000`: `git log
  --oneline <sha>` lists its commits, `Mint DEC-4`, then `Adopt 1 in decisions`. Join the last one before the mistake,
  with `--unknown released`. If the mistake came first, join none: pass `--unknown released`, and `--floor` with a
  number above every other one given.

If a missing history is truly lost, `--unknown released` releases every number from 1 to the floor that no joined
history records, with an empty file. Those numbers are given up for good, even to a numbered adoption: a document whose
name states one of them must be minted anew. The plan lists them.

## 10. What a reset guarantees across clones

Once a reset lands:

- no command, on any clone, gives a number any joined history recorded to another document than the one recorded;
- every number granted after it is above the floor;
- a clone whose last-seen head the reset joined accepts the new epoch at its next fetch, and mints on it;
- a clone that saw a history the reset did not join refuses `E-ALLOC-REGRESSION`, and grants nothing until a new reset
  includes that history with `--include`;
- of two resets planned from one head at once, exactly one lands, and the other refuses `E-RESET-MOVED`.

There is one limit. A number granted in a history that no parent of the reset holds, that no live clone saw last,
and whose document is on no branch tip of the resetting clone, is known to no one. No tool can honour it. W4 narrows
this to numbers whose documents never reached a branch.

## 11. What happens to your entries and citations

| Row after the reset | Its Entry | A Citation of its id |
|---|---|---|
| kept | unchanged: bound, pending or unbound as before | means what it meant |
| retired | unchanged: a Tombstone, which still resolves | resolves, as before (UGD-7.1) |
| released | resolves to nothing; its document is an unregistered candidate (UGD-9), adopted again with `tessr adopt` above the floor | refused `E-CITE-RELEASED` in every tree, the working tree included |

`tessr status` lists each Registry's epoch and the epochs of its reset refs, in its `EPOCH` and `RESETS` columns
(UGD-17).

### 11.1. Branches that cite a Released number

Every branch that cites a Released number is red once the reset lands, in every tree, until it is rewritten. The plan
lists the citations on your Default branch only. A branch's citations show up at its next `check`. Here the branch
`feature` cites `DEC-2`:

<!-- replay
cd ..
mkdir -p rel/.tessera rel/docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rel"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' > rel/.tessera/registries.toml
printf '# API versioning\n' > rel/docs/decisions/api-versioning.md
printf '# Cache reads\n' > rel/docs/decisions/cache-reads.md
sh -e land.sh rel
cd rel
tessr adopt docs/decisions > /dev/null
git checkout -q -b feature
printf 'Cache: read DEC-2.\n' > notes.md
git add . && git commit -q -m "Cite DEC-2" && git push -q origin feature
git checkout -q main
tessr ledger reset decisions --confirm decisions --digest "$(tessr ledger reset decisions --plan --json | sed -n 's/.*"digest":"\([0-9a-f]*\)".*/\1/p')" > /dev/null
tessr adopt docs/decisions > /dev/null
-->
<!-- replay: in rel -->

```
$ tessr check --tree origin/feature  # exits 1
1 finding in 1 file
tessr: error[E-CITE-RELEASED]: notes.md:1:13: DEC-2 was released by reset 1 of registry decisions (its document was docs/decisions/cache-reads.md); expected an id that resolves, found a released id.
  next: cite the document's new id, which its adoption printed, or remove the citation
stamp: commit d1f6a82981a0 · default branch 8b6dab82264f · ledgers c7db60cc023e
```

`E-CITE-RELEASED` names the reset's epoch and the document's former file. Its `next:` is to cite the document's new
id, which `tessr adopt` prints, or to remove the Citation. A section Citation, `DEC-1.decision`, becomes the same
section of the new id, `DEC-6.decision`, while the file and the Document form are unchanged.

`tessr resolve` and `tessr brief` of a released id refuse `E-RESOLVE-RELEASED`:

  ```
  $ tessr resolve DEC-1  # exits 1
  tessr: error[E-RESOLVE-RELEASED]: DEC-1: DEC-1 was released by reset 1 of registry decisions (its document was docs/decisions/api-versioning.md); expected an id that resolves, found a released id.
    next: cite the document's new id, which its adoption printed, or remove the citation
  ```

### 11.2. A file whose name states a Released number

Such a file is unregistered, and its number can never be granted again. `tessr adopt <file>` would be refused
`E-ADOPT-NUMBER-TAKEN`, so its `E-ENTRY-UNREGISTERED` names the step that works instead: `rename it to a name stating
no number, then adopt it there: git mv <file> <new path> && tessr adopt <new path> --plan`. `E-ADOPT-NUMBER-TAKEN` for
such a file names the same step, word for word.

`tessr adopt --plan` of the renamed file lists every line of it that cites a Released number, its title heading `#
DEC-3 — …` included. Adoption changes no file, so each line reads `would leave <path>:<line> citing <id>, released by
reset <k>: rewrite it to <the id this adoption gives>`. After the apply, each such line is `E-CITE-RELEASED` until it
is rewritten.

A line may cite a released id whose document this adoption does not adopt. It reads `rewrite it to the id its document
is adopted under, or remove it`. When the adoption does adopt that document, the step is the renumber of section 11.3.
`--json` gives it as the line's `renumber`, `tessr fix renumber <released id>=<the id this adoption gives> --plan`, and
`null` otherwise.

### 11.3. Rewriting a released id's citations, once its document is adopted again

`tessr fix renumber <released id>=<id>` takes a released source when `<id>` is bound to the released row's last
document.

- In a directory Registry, that document is the row's last Locator, or a file git proves moved from it, or a file
  holding its last blob.
- In a File registry, it is the row at its last Locator, under its last Row key, the key that names the row (UGD-12).
  The key is a row's identity and a row never moves (UGD-8.3). So a row rekeyed by the plan's `rekey` step (section 8.1),
  its key having stated the Released number, is a new row bound to nothing released.

Its refusals, each before anything is written:

- An `<id>` that does not parse or resolve is refused first, as every `<to>` is, `E-RENUMBER-TARGET` (`tessr help fix
  renumber`). Its `next:` is the adoption of section 11.2.
- An `<id>` that resolves to anything but that document is refused `E-RENUMBER-SOURCE`, naming that document. Its
  `next:` is the same adoption or, for a row whose last Row key states the Released number, `rewrite each citation of
  <released id> by hand, or remove it`.

Its apply:

- rewrites every Citation of `<released id>` refused `E-CITE-RELEASED` in the working tree to `<id>`;
- rewrites a Citation with segments, `DEC-1.decision`, to the same segments under `<id>`, `DEC-6.decision`, when the
  node there has the title those segments held in the released row's blob (section 4), both blobs read in the
  Document form the working tree declares now. Any other is left as written and listed with the named choice,
  `if a section holds it now: tessr fix renumber --plan DEC-1.decision=<its address>; if only the Entry does: tessr
  fix renumber --plan DEC-1.decision=DEC-6; if nothing does: tessr fix renumber --plan DEC-1.decision=-`;
- for a pair of a section, `<released id>.<segments>=<to>`, appends a `section` line keyed by the title and the body
  hash of the node those segments held in the released row's blob, with the six fields of every `section` line
  (`tessr help fix renumber`). When that blob's content holds no node at those segments, it refuses
  `E-RENUMBER-SOURCE` saying so;
- appends the line `released<TAB><released id><TAB><id>` to the Moves file. A branch that merges the change then
  reads each of its own citations of the released id as `E-CITE-STALE`, with the same rewrite, which `tessr sync`
  makes there;
- writes no Ledger and needs no remote.

The apply reads a section's title only from content this clone holds, the released blob's object. A File registry's
row never has that object. Without it no title is known, and nothing says the content holds no node. In that
case:

- A Citation with segments is listed, and read `E-CITE-RELEASED` wherever a `released` line names its id. Its choice
  is `rewrite <address> by hand to an address of <id>, or remove it`, never a `fix renumber` it would refuse.
- A pair of a section is refused `E-RENUMBER-SOURCE`. Its `found:` is the cause: `blob <oid>, not in this clone`, or
  `a File registry's row, whose released content no object holds`.

`tessr adopt --plan` of a file that is a released row's last document names the step: `next: tessr fix renumber
<released id>=<the id this adoption gives> --plan`, one pair per released document the adoption gives a number, on one
line.

## 12. Resetting in Local mode, and publishing the reset

In Local mode (UG-17.4), a reset is the same command. The local Ledger ref stands for the remote head, and the local
refs under `refs/tessera/reset/` are W3. The apply is one ref transaction: the Ledger moves only from the head the
plan read, and the reset ref is created only if it does not exist. The plan labels its first parent `ledger head`.

A Ledger reset before you add a remote is published as it is, its reset refs included, by the first `tessr setup
converge` after the remote is declared (UG-17.4). The floors and the clear's witness that Local mode wrote are
published with it.

### 12.1. How the publish is judged

The publish pushes the Ledger and the Registry's reset refs in one atomic push without force, then reads them back
from the remote. Only the refs the push changes count. A ref landed when it reads back at the commit this clone
pushed. The Ledger has also landed when it reads back at a descendant, a mint built on it in between.

| What reads back | Outcome |
|---|---|
| every ref landed | published; but `E-ALLOC-REMOTE`, exit 2, when the remote holds a reset ref of another history (section 12.2) |
| some refs landed, others did not | `E-ALLOC-REMOTE`, exit 2: `the publish push did not complete as one transaction`, naming the refs that landed and those that did not |
| no ref landed, each where it stood before | the remote's refusal: `E-ALLOC-REMOTE`, `E-ALLOC-REMOTE-RULESET` or `E-ALLOC-REMOTE-ARCHIVED`, git's words quoted as section 5 says |
| no ref landed, and one moved | `E-ALLOC-PUBLISH`, exit 1: nothing of this publish landed; `next:` is `converge again: tessr setup converge` |

After a publish that landed in part:

| What landed | What to do |
|---|---|
| a reset ref, not the Ledger | run `tessr setup converge` again. It pushes the Ledger again. The reset ref that landed grants nothing |
| the Ledger, not a reset ref | the Registry is published, and you can mint. `next:` gives the exact `git push <remote> <commit>:refs/tessera/reset/<registry>/<k>` for each reset ref missing on the remote. `tessr setup converge` never pushes it on its own |

### 12.2. A reset ref of another history on the remote

Another Local-mode repository may have reset the same Registry and published its reset ref first, under the same
name. Tessera never pushes over such a name. The publish leaves it out, publishes the rest, and reports
`E-ALLOC-REMOTE`, exit 2.

In this example, two repositories each adopted an unnumbered file as `DEC-1` and reset `decisions`. The second pushed
its reset ref to the remote first, then the first published:

<!-- replay
cd ..
cat > local-reset.sh <<'SCRIPT'
mkdir -p "$1/.tessera" "$1/docs/decisions" && cd "$1" && git init -q -b main
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' 'default_branch = "main"' '' '[allocator]' 'remote = ""' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' > .tessera/registries.toml
git add . && git commit -q -m "Declare Tessera registries"
tessr setup converge > /dev/null
printf '# First\n' > "docs/decisions/$2.md"
git add . && git commit -q -m "First"
tessr adopt "docs/decisions/$2.md" > /dev/null
tessr ledger reset decisions --confirm decisions --digest "$(tessr ledger reset decisions --plan --json | sed -n 's/.*"digest":"\([0-9a-f]*\)".*/\1/p')" > /dev/null
SCRIPT
git init -q --bare -b main shared.git
sh -e local-reset.sh one first-of-a
sh -e local-reset.sh two first-of-b
git -C two push -q ../shared.git refs/tessera/reset/decisions/1
cd one
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' > .tessera/registries.toml
git commit -q -a -m "Declare the remote"
git remote add origin ../shared.git && git push -q origin main && git remote set-head origin --auto > /dev/null
-->
<!-- replay: in one -->

```
$ tessr setup converge  # exits 2
tessr: error[E-ALLOC-REMOTE]: refs/tessera/alloc/decisions: the publish left out the reset refs the remote holds at another commit: refs/tessera/reset/decisions/1; expected no reset ref of another history of this registry on the remote, before or after the push, found refs/tessera/alloc/decisions at 7971bea4cbc741dade3d9c1cb20ae39f334cc4ff; refs/tessera/reset/decisions/1 at 2e87df704233f5efd94f6f364ff7ed8da5dc64ae.
  next: the registry is published; refs/tessera/reset/decisions/1 on the remote stays at 2e87df704233f5efd94f6f364ff7ed8da5dc64ae, not this clone's reset; read whether the plan releases a number as granted twice before this reset: tessr ledger reset decisions --plan --include 2e87df704233f5efd94f6f364ff7ed8da5dc64ae
```

Run the plan it names when you read the report. It writes nothing, and lists each number the two histories gave to two
documents:

```
$ tessr ledger reset decisions --plan --include "$(git ls-remote origin refs/tessera/reset/decisions/1 | cut -f1)"
reset decisions (remote origin): epoch 2
parent 7971bea4cbc741dade3d9c1cb20ae39f334cc4ff counter 1 (remote head)
parent 2e87df704233f5efd94f6f364ff7ed8da5dc64ae counter 1 (--include)
witnesses:
  W1 histories: 1 (7971bea4cbc741dade3d9c1cb20ae39f334cc4ff)
  W2 high-water mark: 1 (7971bea4cbc741dade3d9c1cb20ae39f334cc4ff)
  W3 reset refs: 1 (origin:refs/tessera/reset/decisions/1)
  W4 branch tips: none
  W5 --floor: none
floor 1 (set by W1)
kept 0
retired 0
released 1:
  DEC-1	docs/decisions/first-of-a.md	granted twice before this reset
citations of released ids on the default branch: 0
digest 5a3c231b6b44255b
configuration: default branch at 0775faefefaa
next: tessr adopt docs/decisions --plan
next: tessr check --tree default
```

Run it soon. Nothing in your clone keeps the other history's commit past git's pruning of unreachable objects
(`gc.pruneExpire`, by default `2.weeks.ago`). Whether to apply it is your decision (UG-18.1). The next `tessr setup
converge` prints `converged: no action`, and the name stays where the remote holds it.

### 12.3. Every case of the report

Read this section when you parse the report. It meets a reset name of another history in three ways:

| When | What happens |
|---|---|
| before the push, in the fetched view | the publish leaves that name out, and pushes the rest |
| during the push, at the read-back | on a host that honours `--atomic`, nothing landed and the name moved: `E-ALLOC-PUBLISH`, and the next `tessr setup converge` meets the name before the push. On a host that does not, the Ledger landed and the name did not: the publish that landed in part (section 12.1) |
| a name only the remote holds, at a commit outside the history of the Ledger pushed | reported. A name at a commit inside that history is another clone's reset of the same history, and is not |

When the Ledger landed, the message is one or both of these parts, joined by `; `:

- `the publish left out the reset refs the remote holds at another commit: ` followed by those refs, joined by `, `;
- `the remote holds reset refs this clone does not, at commits outside the published ledger: ` followed by those refs.

Its `expected` is `no reset ref of another history of this registry on the remote, before or after the push`. Its
`found` is the read-back of the Ledger, then of each reset ref of this clone, then of each name only the remote holds.
Git's words are not quoted.

Its `next:` is built from these parts, in order, each only when it has an item:

1. `the registry is published`;
2. `; to publish its reset refs too, run ` followed by each `git push` of the second table of section 12.1, joined by
   `; `;
3. `; ` followed by one item per name of another history, joined by `; `, then `; read whether the plan releases a
   number as granted twice before this reset: tessr ledger reset <registry> --plan --include <commit>`, one
   `--include` per distinct commit the items name. An item reads:
   - `<ref> on the remote stays at <commit>, not this clone's reset`, for a reset ref of this clone that reads back
     at another commit, and for a name only the remote holds;
   - `<ref> on the remote was at <commit> before this publish, not this clone's reset, and reads back as no ref`, for
     a name left out that the remote deleted during the push. That name also gets part 2's `git push`.

The order of the items:

- Reset refs are listed by epoch, as a number: `/2` before `/10`. A name whose last part is no number comes after
  every epoch, in byte order.
- In `found`, the Ledger ref comes first.
- Part 3's `--include` commits come in reverse ref order: each distinct commit once, at the place of the greatest ref
  that names it, the greatest first.

## 13. Edge cases of a reset

Read this section when a plan surprises you.

| Case | What the plan does |
|---|---|
| a number released in every joined history | carried unchanged, listed `already released, unchanged: <ids>`, and under `already_released` in `--json`; the reset writes no `release` op for it |
| a number released in one history, active at the same file in another | released, listed `released by an earlier reset` |
| a number that two histories gave to two documents, and released in one of them | released, listed `granted twice before this reset`, the stronger reason |
| `--unknown released` | covers every number from 1 to the floor, not from `counter_start`, since a numbered adoption may claim a number below `counter_start` (UGD-17) |
| no Ledger anywhere | an empty plan; the apply refuses `E-RESET-CONFIRM` with `nothing to reset`, and writes no Ledger. `tessr init` creates the first one, once you answer `y` (UG-1.2) |
| two witnesses of equal value | the plan names the newest commit, then the first ref in sorted order, so two clones name the same witness |
| a reset made in another clone | every clone sees it at its next fetch, which maps `refs/tessera/reset/*` to `refs/tessera/fetched-reset/<remote>/*`. An apply that lands writes those views itself, and moves the High-water mark to the reset. A mark that another command moved meanwhile to the reset or past it stays. Where that command moved it to another history, it stays too, and the reset exits 1, naming what landed |

## 14. When git stops the undo of a clear

Each run of `tessr setup clear` prints a line that undoes it, beginning `if this clear was a mistake`. Where git stops
that line, no work is lost.

The first run's line puts the files back with `git apply`:

- **git refuses it whole.** You edited one of its files since, and nothing changed. Take that edit out, keeping a copy,
  then run the line again.
- **git says `Directory not empty`.** A folder stands where the clear deleted a file, and git stopped partway.

  1. Move that folder aside, and each file that `git status` shows as modified and not staged.
  2. Run the line with `--cached` in place of `--index`.
  3. Run `git checkout-index -- <each file of the line>`, which writes the missing files. It says `already exists` of
     each other one, and writes over none.

The second run's line pushes the ledgers back, then reverts the clear on your Default branch. Run it there, up to date
and with nothing uncommitted:

- **`git revert` refuses to start.** Commit your changes, or finish the merge or the rebase under way, then run the line
  again.
- **`git revert` stops on a conflict.** Resolve it, then run `git revert --continue` and push that branch. Do not run
  the line again: its revert would find nothing left to do.
