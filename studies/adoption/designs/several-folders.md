# One numbering over several folders

Contract: `ADR-draft-7a1c9d-1` and `AC-draft-7a1c9d-2` to `AC-draft-7a1c9d-19`. **V**: a command or a script showed it. **I**: inferred.
The review is answered in `several-folders-answers.md`; what fails on main without this piece is in `several-folders-defects.md`.
**The judge accepts it with reserves** (`several-folders-judge.md`). They are settled here on paper, and not built: section 11.

**The promise.** A project that adopts with the mark keeps it over every folder, but for what it leaves out by `exclude`.
**`exclude` hides a number**: a mint skips one that an excluded file states, which the prototype does not do, and one that only a
deleted excluded file stated is free. **Widening an existing Registry endangers it**: the new folders may state, or have
deleted, numbers that the next mint would grant. So the first act that grants after a widening records them first. **One case
stays**: a clone that has not fetched the widening mints by the old reach, before any other clone has recorded the new one.
The other designs have the same cases. A Registry of one folder, on main, has the first and skips nothing (D6).

## 1. The need
- Need 3: five projects, 1,316 documents kept out by it alone, 843 false findings, and a mint that gives a number twice.
- Need 15: three projects, 33 documents alone, 159 more with need 3.
- mastg shows the harm (V, `git log`): on 2026-06-16 two pull requests, 90 minutes apart, each added `MASTG-TEST-0381`,
  one in `MASVS-PLATFORM/`, one in `MASVS-CODE/`. git saw no conflict. The second was deleted seven days later. In its
  history, eleven numbers of four series stood in two files at some commit.

## 2. Three designs
**A. The template opens with any folders**, on k8s-keps: `path = "keps"`, `file_name = "**/{n}-{title}/README.md"`.
`tessr mint keps "Pod widget" --in keps/sig-node`. The maintainer sees one Registry, `KEP`. A new SIG needs nothing.

**B. A list of folders**, on mastg: `paths = ["tests/android/MASVS-AUTH", "tests-beta/ios/MASVS-CODE", …]`, 30 lines for
`TEST` alone. `mint --in` one of them. A file in a folder not listed is silent, and its number is free to a mint.

**C. Registries that share a Ledger**, on k8s-keps: 31 tables such as `[registries.sig-node]`, each with `numbering =
"kep"`. `tessr mint sig-node "Pod widget"`: the key says where. A new SIG needs a table landed first, and is silent before.

| | A, `**/` | B, a list | C, a shared Ledger |
|---|---|---|---|
| Opens in k8s-keps, of 683 | 681 | 681 | 681 |
| Opens in mastg, of 1,005 | 1,005, in 7 registries | 1,005; `DEMO` needs 159 folders listed | 1,005; one table for each folder |
| Cost to the user | one mark; `--in` at each mint | a line for each folder, for ever | a table and a key for each folder, for ever |
| Cost to build | template, mint, drafts, S3, `registry move`, the reach in the Ledger | the same, and Locators over several roots | the same, and the Ledger's key, S1, the declaration's life |
| Breaks | the limit of `RUL-199` point 6 | the same | the same, and S1: one prefix, one Registry |
| The promise | every folder is read | a folder not listed is not | a folder not declared is not |

**The choice is A.** It is the only one where forgetting a line of configuration cannot hide a number. It is also the
smallest: no key, and a build that does not know it refuses the file (V: T5 today). It needs one more rule, for
registries that share a place: S3 asks whether a path can belong to both.

**If the choice is wrong**: a project keeps a second numbering below the first, under names of the same shape. Every
collision is then a finding. `exclude` is the remedy when the second is to stay outside `tessr`. When it is to be a Registry
too, as `proposals/testing` of swift-evolution, S3 refuses both, and the first is declared without the mark. stylecop is a case: `**/SA{n:04}.md` would meet 207 numbers in
four folders each (V), so its configuration has no mark. The template's grammar is permanent once written, so the mark
is refused everywhere but at the start.

## 3. The questions
- **Which Registry holds a file?** At most one, proved from the configuration, before any tree is read. Two patterns that
  can match one path are refused at `setup validate`, with such a path in the message. `exclude` is not read by the rule.
- **How deep?** Any depth, the storage path included. What follows `**/` has a fixed number of components, so a path has
  one reading.
- **Where does a mint write?** In the folder `--in` names, an option `mint` has already for the Global registry. Without
  it: `E-MINT-FOLDER`, before any number is taken, with the five fullest folders. No default: `sig-node`, the largest,
  holds 139 of 683. A new folder is accepted and said, so a typing error is seen.
- **Whose file is it?** The Registry of which it is an Entry's file, a draft or a candidate: one at most. No other Registry
  reports it, notices it or proposes to rename it. `tessr adopt <folder>` serves every Registry with candidates there.
- **What does a widening read?** The Default branch's tree and history under the new reach, once, in the act that grants
  next, for every clone that has fetched it. Deleted numbers are recorded as removed, and the counter goes above every
  number stated. A branch that has not merged the widening is asked to, before it takes a number.
- **A move between two folders?** The same Entry. An exact move is followed. Today k8s-keps gets `E-ENTRY-UNBOUND` for
  one it did itself. Four KEPs of its history changed folder without an edit, `4816` among them (V, by the review).
- **A number two folders already hold?** Excluded, both, until the owner names the record: `KEP-2133`. The other never
  gets that id.
- **Drafts.** They stand in the folder named, and may be moved. Today a draft moved one folder down is forgotten in
  silence: `check` finds nothing and `sync` prints `nothing to sync` (V).

## 4. The configurations
Each holds `schema = 15`, `[project]` and `[allocator] remote = "origin"` first. None was run whole: no
build reads `**/`. With the mark taken out and shared folders set apart, `setup validate` accepts all five (V).

**k8s-keps**: 681 of 683. Out: one `2133`, and `0752-endpointslices`, padded where no other is. Three folders state 0.

```toml
[registries.keps]
prefix = "KEP"
title = "Kubernetes Enhancement Proposals"
counter_start = 1
[registries.keps.storage]
kind = "directory"
path = "keps"
candidates = "named"
file_name = "**/{n}-{title}/README.md"
exclude = [
  "**/0000-*/**",                                             # a KEP that has no number yet
  "**/20[0-9][0-9][0-9][0-9][0-9][0-9]-*/**",                  # dated folders, in the history alone
  "sig-network/0752-endpointslices/README.md",
  "sig-cloud-provider/2133-out-of-tree-credential-provider/README.md",  # the owner chooses which 2133 stays
]
```

The dated line matters: a deleted `20200309-…` would make the next mint `KEP-20200310` (V: found in the history). With it
the next is 6535. The `citations.debt` list is the one `setup declare` drafts.

**mastg**: 1,005 of 1,005. `TEST` lies in `tests` and `tests-beta`, so its storage is the root. Inline tables, to be
short; history gave 14 to two texts of one demo, hence `reused`.

```toml
[registries]
test = { prefix = "TEST", title = "Tests", counter_start = 1, storage = { kind = "directory", path = ".", candidates = "named", file_name = "**/MASTG-TEST-{n:04}.md" } }
tech = { prefix = "TECH", title = "Techniques", counter_start = 1, storage = { kind = "directory", path = "techniques", candidates = "named", file_name = "**/MASTG-TECH-{n:04}.md" } }
demo = { prefix = "DEMO", title = "Demos", counter_start = 1, storage = { kind = "directory", path = "demos", candidates = "named", file_name = "**/MASTG-DEMO-{n:04}.md" }, reused = { 14 = "1cfafe3535ed2267c615b40c0a717baa03977703" } }
know = { prefix = "KNOW", title = "Knowledge", counter_start = 1, storage = { kind = "directory", path = "knowledge", candidates = "named", file_name = "**/MASTG-KNOW-{n:04}.md" } }
tool = { prefix = "TOOL", title = "Tools", counter_start = 1, storage = { kind = "directory", path = "tools", candidates = "named", file_name = "**/MASTG-TOOL-{n:04}.md" } }
app = { prefix = "APP", title = "Apps", counter_start = 1, storage = { kind = "directory", path = "apps", candidates = "named", file_name = "**/MASTG-APP-{n:04}.md" } }
best = { prefix = "BEST", title = "Best practices", counter_start = 1, storage = { kind = "directory", path = "best-practices", candidates = "named", file_name = "MASTG-BEST-{n:04}.md" } }
```

A demo lives in a folder of its own name. The mark reads it; a mint writes the file one folder too high, and a person
moves it. Its ids, `TEST-26`, are not the project's: that is the piece `spelling`.

**ms-terminal**: 34 of 52, against 19 today. `path = "doc"` avoids defect 4, a Locator that begins with `#`, as long as no
spec stands in `doc` itself: `--in doc` would mint one. Defect 4 should be repaired first.

```toml
[registries.specs]
prefix = "SPEC"
title = "Windows Terminal specifications"
counter_start = 1
[registries.specs.storage]
kind = "directory"
path = "doc"
candidates = "named"
file_name = "**/#{n} - {title}.md"
exclude = ["specs/#2046 - Unified keybindings and commands, and synthesized action names.md"]
```

**stylecop**: two prefixes in one folder, 210 of 211 English pages. Out: `SX1309S`, a letter after its number.

```toml
[registries]
rules = { prefix = "SA", title = "Rules", counter_start = 1, storage = { kind = "directory", path = "documentation", candidates = "named", file_name = "SA{n:04}.md" } }
alternative-rules = { prefix = "SX", title = "Alternative rules", counter_start = 1, storage = { kind = "directory", path = "documentation", candidates = "named", file_name = "SX{n:04}.md" } }
```

**ss14-docs**: 36 proposals known by name. What changes is that a mint can write in the right `proposals` folder.

```toml
[registries.proposals]
prefix = "PROP"
title = "Design proposals"
counter_start = 1
[registries.proposals.storage]
kind = "directory"
path = "src/en/space-station-14"
file_name = "**/{PREFIX}-{n}.md"
exclude = [
  "**/[!p]*/*.md", "player-interaction/*.md",
  "accessibility.md", "admin-tools.md", "art.md", "characters-species.md", "combat.md", "core-design.md",
  "departments.md", "mapping.md", "player-interaction.md", "roleplay-lore.md", "round-flow.md", "user-interface.md",
]
```

**The three others.** wstg keeps its trial's 13 registries: each category counts for itself. rgaa could hold its 106
criteria in 13 registries over one folder, `1.{n}/index.md` to `13.{n}/index.md`, which S3 refuses today, but nobody
writes those ids: its need is a number of several parts. rhel9-cis has no document, so no configuration.

## 5. What it costs
Measured on copies whose files a script moved into one folder, with today's build, load 15 on 4 cores (V):

| | Documents | First check | Next checks |
|---|---|---|---|
| k8s-keps, one Registry | 681 | 154 s | 3.3 to 4.6 s |
| mastg, seven registries | 1,005 | 32 s | 1.5 to 1.7 s |

- That is the cost of the documents. The folders add the match: 35 ms for mastg's seven templates over 2,288 paths, 7 ms
  for k8s-keps, in plain Python (V). git lists every storage path in one process already.
- The history read of a storage at the root took git 0.6 s, against 0.2 s for `tests` (V).
- On the k8s-keps copy, 72 findings name an unknown id, where the trial had 904 false findings, nearly all of that
  kind (V). The first check, 154 s, is paid once in a clone. The judge measures it on an idle machine.
- **A widening costs one history read for every clone that has fetched it**, and one at each grant of a clone that has not: git took 0.8 s for `keps`, 0.6 s for a root storage (V), then a
  read of the deleted files. A change of `exclude` costs the same once. Any other grant compares two short texts (I).
- Not measured: the effect of a root storage on records renewed when a storage changes (I: every commit touches it).

## 6. What it does to the promise
- **Better**: a second file with a held number is refused in any folder. Two branches that write one number in two folders
  merge without a conflict, and `check` refuses the second file.
- **The hole that grows**: defect 1. The `next:` printed there may be `tessr relink`, and a person who obeys gives the number
  to the other document. Two folders make this common, since git no longer warns. `AC-draft-7a1c9d-15` waits for the
  repair, which the piece `binding` owns, and the mark is not released before it.
- **The hole that stays**: a mint takes a number that an unregistered file states, landed past the hook. It is on main.
- **Still unseen**: a numbered file whose name the template does not name: eight `#n - T/spec.md` of ms-terminal.

## 7. What must change
| Text | Old | New |
|---|---|---|
| `RUL-199`, point 6 | "**One Registry is one folder and one file-name template.** One numbering spread over several folders is a stated limit, and no template field is decided for it." | "**One Registry is one storage path and one file-name template.** A template that opens with `**/` numbers the files of every folder below that path, and a mint into such a Registry names its folder." |
| `RUL-199`, title | "number 0 and one numbering across folders stay limits" | "number 0 stays a limit, one numbering may lie across folders" |
| `ADR-4.2` | "**One Registry is one folder and one template** (RUL-199, a stated limit)", and its two points | a pointer to the new record |
| `UGD-15.8`, S3 | "No storage path equals, contains or is contained by another", with its one case | "No path can be a candidate of two registries", with the examples of `AC-draft-7a1c9d-8` |
| `UGD-16.1` | the grammar, T5 | `template := "**/"? part+` |
| `UGD-15.8`, S8 and S14 | read by the template's first component | no directory Registry's storage may hold that path |
| `ADR-5.2`, four places | S3 by the first path component; "two storages at one path stay refused, as today"; the name notice "where the template names files"; deleted numbers read at the creation alone | the rules of the new record |
| `ADR-2.2`, the Ledger's records | no reach | the file `reach` |
| `UGD-21.14.9`, `UGD-16.1.3` | `in` for the Global registry alone; a name with no folder | `in` for a marked Registry; the folder named |
| `UGD-7.1.16.3` | "that Entry's directory" | what the template names after the mark |
| `UC-1.18`, `AC-465` | "Each folder of documents is a Registry of its own"; "one folder holds one Registry" | one numbering may lie in several, and several in one |

`UG-15.3`, `UG-16.1` and the help of `mint` follow. **If the owner keeps point 6**, sharing a folder (S3) still stands
alone: it serves stylecop and touches no ruling.

`UGD-15.8` gives `{title}/{PREFIX}-{n}.md` at `.` beside `docs/rulings` as refused. The new rule accepts it: a path of
two components is never below `docs/rulings`. One accepted case is newly refused: an `include` path that another Registry
holds, which `check` reports twice today (V). Its owner removes the line.

## 8. What the prototype proved
Measures in `several-folders-prototype.md`, run again by the judge: k8s-keps 681, mastg 1,005, ms-terminal 34, stylecop 210; the second
`MASTG-TEST-0381` refused; `sig-node` widened grants `KEP-6535`, in none of its history; same bytes and time without the mark.

## 9. Left out
- **Several templates in one Registry**: eight documents of one project. S3 as stated would decide it later.
- **A folder read by name alone**, `**/proposals`: ss14-docs only, which does not need numbers.
- **What `init` and `setup declare` propose**: the piece `first-minute`. Offered to it: try each candidate template with the
  mark when names it numbers lie in two folders or more, and print the numbers stated twice.
- **A mint barred where an issue gives the number** (k8s-keps, ms-terminal): the piece `given-number`.

## 10. Doubts
1. A Former prefix is known to the Ledger alone, so S3 does not catch a literal template that spells one.
2. `--in` at every mint is one more word where one folder is plainly the main one. No maintainer was asked.

## 11. For who lands it
The prototype is `65aa92b8bd32`. "12" is `AC-draft-7a1c9d-12`, "2.8" a section of the record. **The mark is not released before 15 to 19 pass.**

**What the prototype does otherwise than the contract**
- It gives a number that an excluded file states: 2.5, 16.
- An older clone writes its reach over the new one, at one Ledger commit a turn. The record holds no commit: 2.8, 19.
- It mints on a branch cut before the widening, then prints a wrong `next:`, `Change the storage of keps` or `tessr relink`: 2.9, 17.
- `E-MINT-FOLDER` says `name another folder` where a pattern bars the number in all: 2.2, 18. S3 says `both would hold`: 2.6, 18.
- The plan of a first mint refuses `E-MINT-NUMBERING` where the mint adopts, then grants: 2.1, D7.
- Words: a shallow clone is told of "the initialisation of the ledger"; a sync prints `recorded move` from a path to the same path, once
  for each Entry; `--in .tessera`, under a storage at `.`, "lies outside the storage". It holds no document: say that.
- Not written: the guide, the manual, and `--in` in what `tessr setup agents` writes.

**Seven planted faults that no test catches**: write the test first. The second ends a live Entry.

| The fault | The test to add |
|---|---|
| the reach leaves out `candidates` and `include` | 12: change each alone; the next mint reads |
| the read writes a removed row over a number that another clone was just granted | 12: a race at the push of the reach |
| a reset that joins two reaches keeps one | `tests/recovery`: the next act reads again |
| a draft is minted in a folder that `exclude` leaves out | 6: refused at the mint |
| S3 reads only numbers as a mint writes them, so nobody holds `0752-x` | 8: a pair that shares a padded name alone |
| the old folder's name is not escaped in the moved `exclude` line | 9: a folder named `[x]` |
| a file nobody holds is answered by every Registry around it | 13: one answer, by the deepest |

**Tests to change.** 3, second fixture: the mint adopts, then grants 8. 8: `exclude = ["**"]` adds S21 where it covers an `include`, and the
pattern `both would hold` follows the new words. 12: one mint more on each side before the processes are counted. 15: the case without
a branch. Older: two cases of S3 in `test_adoption_root_registry.py`, and the list of actions in `test_cli_init.py`.

**Conflicts**, by `git merge-tree` from `b1277e52` on 2026-12-24
- `origin/main` (`be154a71`): `engine/service.py`, two places: `SYNC_WRITES` and the plan of a sync, `read` beside `bound`. Keep both.
- `origin/heph/ledger-trust` (`e7be3d7d`): `docs/acceptance-criteria.md`, `doors/cli.py`, `engine/service.py`, `registries/allocator.py`,
  `converge.py` and `entries.py`. **The two rules meet, and not the lines alone.** There, `E-ALLOC-LANDED` refuses a grant at or below a
  number that landed, by file or by history; here, the read raises the counter over it. Decide first whether the reach is still
  needed. Excluded files are read by neither (its `stated_places` reads candidates alone), so 16 stands. Its advice to list a mistaken file in `exclude` frees that
  number, which 16 then skips while the file stands. `Allocator.child` must take both `reach` and `claimed`.
- `origin/epic/adoption--nested` states D3 as "the innermost Registry whose storage holds it". For two registries at one path that
  decides nothing: 2.6 must come first, the innermost where nobody holds the file.
- After the join, run the judge's search again: `brute.py`, `rand.py` and the walks, in `S/trials/several-folders-judge/`.
