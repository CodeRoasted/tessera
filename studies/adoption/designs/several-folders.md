# One numbering over several folders

Contract: ADR-draft-7a1c9d-1 and AC-draft-7a1c9d-2 to AC-draft-7a1c9d-11. **V**: a command or a script showed it. **I**: inferred.

**The promise is kept, and reaches further.** No Ledger changes. A number is looked for in every folder of the numbering,
where today a second folder is not read. One existing hole is met more often, below: "What it does to the promise".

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
| Cost to build | template, mint, drafts, S3, `registry move` | the same, and Locators over several roots | the same, and the Ledger's key, S1, the declaration's life |
| Breaks | the limit of `RUL-199` point 6 | the same | the same, and S1: one prefix, one Registry |
| The promise | every folder is read | a folder not listed is not | a folder not declared is not |

**The choice is A.** It is the only one where forgetting a line of configuration cannot hide a number. It is also the
smallest: no key, and a build that does not know it refuses the file (V: T5 today). It needs one more rule, for
registries that share a place: S3 asks whether a path can belong to both.

**If the choice is wrong**: a project keeps a second numbering below the first, under names of the same shape. Every
collision is then a finding, and `exclude` is the remedy. stylecop is the case: `**/SA{n:04}.md` would meet 207 numbers in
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
- **A move between two folders?** The same Entry. An exact move is followed. Today k8s-keps gets `E-ENTRY-UNBOUND` for
  one it did itself. Two `README.md` of its history changed parent without an edit (V).
- **A number two folders already hold?** Excluded, both, until the owner names the record: `KEP-2133`. The other never
  gets that id.
- **A new folder?** Read from its first commit.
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

**ms-terminal**: 34 of 52, against 19 today. `path = "doc"` avoids defect 4, a Locator that begins with `#`.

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
- Not measured: the effect of a root storage on records renewed when a storage changes (I: every commit touches it).

## 6. What it does to the promise

- **Better**: a second file with a held number is refused in any folder. Two branches that write one number in two folders
  merge without a conflict, and `check` refuses the second file.
- **The hole that grows**: defect 1. The `next:` printed there is `tessr relink`, and a person who obeys gives the number
  to the other document. Two folders make this meeting common, since git no longer warns. **Build this after its repair.**
- **Still unseen**: a numbered file whose name the template does not name: eight `#n - T/spec.md` of ms-terminal.

## 7. What must change

| Text | Old | New |
|---|---|---|
| `RUL-199`, point 6 | "**One Registry is one folder and one file-name template.** One numbering spread over several folders is a stated limit, and no template field is decided for it." | "**One Registry is one storage path and one file-name template.** A template that opens with `**/` numbers the files of every folder below that path, and a mint into such a Registry names its folder." |
| `RUL-199`, title | "number 0 and one numbering across folders stay limits" | "number 0 stays a limit, one numbering may lie across folders" |
| `ADR-4.2` | "**One Registry is one folder and one template** (RUL-199, a stated limit)", and its two points | a pointer to the new record |
| `UGD-15.8`, S3 | "No storage path equals, contains or is contained by another", with its one case | "No path can be a candidate of two registries", with the examples of AC-draft-7a1c9d-8 |
| `UGD-16.1` | the grammar, T5 | `template := "**/"? part+` |
| `ADR-2.2`, the draft's path | `<storage>/<Provisional id>.md` | in any folder below, under the mark |

`UG-15.3`, `UG-16.1` and the help of `mint` follow. **If the owner keeps point 6**, sharing a folder (S3) still stands
alone: it serves stylecop and touches no ruling.

`UGD-15.8` gives `{title}/{PREFIX}-{n}.md` at `.` beside `docs/rulings` as refused. The new rule accepts it: a path of
two components is never below `docs/rulings`. For a configuration without the mark, S3 only lifts refusals.

## 8. What the prototype must prove

The ten criteria, then these trials again: k8s-keps (681 adopted, 72 unknown ids or fewer, its 14 commits), mastg (1,005,
and the two pull requests of 2026-06-16 replayed: the second refused), ms-terminal (34), stylecop (207 and 3). The judge
adds a repository without the mark: same bytes, same git processes, same time.

## 9. Left out

- **Several templates in one Registry**: eight documents of one project. S3 as stated would decide it later.
- **A folder read by name alone**, `**/proposals`: ss14-docs only, which does not need numbers.
- **What `init` and `setup declare` propose**: the piece `first-minute`. Offered to it: try each candidate template with the
  mark when names it numbers lie in two folders or more, and print the numbers stated twice.
- **A mint barred where an issue gives the number** (k8s-keps, ms-terminal): the piece `given-number`.

## 10. Doubts

1. A Former prefix is known to the Ledger alone. S3 reads the configuration, so a literal template that spells another
   Registry's Former prefix is not caught there.
2. An `exclude` written to silence a duplicate also hides its number, as today.
3. `--in` at every mint is one more word where one folder is plainly the main one. No maintainer was asked.
