# `given-number`: the prototype

Built from the record and its criteria as they stand at `0a8f1852`, after the owner's answer: no job. Code at `758cabd9`, 2026-12-23. **V**: a
command showed it. **I**: inferred. The scripts are in the scratchpad, `trials/given-number/builder/`. The machine had 4 cores at load 30 to
50, so a clock time says little; the processor time stands beside it.

## What is built
- **The key**: `numbers_from` in the schema, its rules (`E-CONFIG-SEMANTIC`, rule S23), `tessr setup declare --numbers-from`, `given` in `tessr status`.
- **What landed**: `src/tessr/registries/given.py`. It walks the first-parent commits after R, each under its own configuration, follows each
  document, sets them against the rows, then sets a judged tree beside both.
- **What `check` says**: `src/tessr/citations/landed.py`: `E-ENTRY-TAKEN`, `E-ENTRY-UNRECORDED`, `notice[given]`, the file that states 0, the
  Citation of a number nobody holds. `tessr brief` says `unrecorded`.
- **`tessr sync`** records, in one Ledger commit for each Registry; a contested number makes it exit 1 once the rest is done. `tessr adopt <path>`
  writes nothing before the landing, and grants a contested number to the document a person names. `tessr mint` is refused, `relink` to a
  document of another history too, and the block of `tessr setup agents` names such a Registry apart.
- **The Ledger's form**: one line of `op`, `landed <commit>`, R. No new file, no change of `entries`.
- **Outside `src`**: three rows in the table of `UGD-20`, which `AC-405` compares with the catalogue of codes.

**Not built**: a job and its command (the owner). A hosted trial, point 2 of the design's list: no host was reached. The guides, records and
rulings the design lists. stylecop's replay, k8s-keps and ms-terminal by hand. The key on a branch that adds it beside a new document in a Registry that counts today (guess 5). An unrecorded number of a
Registry whose whole table was removed past the check: `check` names it, `tessr sync` stops at `E-CONVERGE-REMOVED` before it records (V).

## The tests
**The nine files of the piece: 119 passed, 3 failed** (`final.txt`, 23:33 UTC, `-n 2`, over a copy of the clone at `758cabd9`). The 3 are the tests of the next
paragraph. The races, C5 to C7 and C15, pass, and so do the three stated limits.

**Older files** (`o1.txt`, `o2.txt`, `o3.txt`): 36 files of configuration, entries, adoption, convergence, ledgers, mints, scopes, `check`, the command line and
the manual. At least 1,696 tests passed (1,429, 191 and 76). The largest run was cut by its own limit of 100 minutes, and the files it had not reached ran after it. Red: two of `test_layout.py`, which build a wheel with a `pip` this container lacks and are red in
`S/work/base` too with the same message; and the coverage test, below. `ruff check src tests`: nothing.

**Three things in the tests or the contract are wrong as they stand.** I changed none.
1. C12, `a_wrong_number_is_corrected…`: it looks for the successor in the row of `entries`. A Ledger keeps it in its file `superseded` (`UGD-17`). A copy
   of the test that reads that file passes to its last line (`test_builder_probe.py::test_twelve`).
2. C15, `a_tree_that_drafts_records_nothing`: `git checkout -f` and `git reset --hard` leave the untracked `.tessera/moves` that `tessr draft start` wrote, so the
   clone still drafts on `main` (`tessr status`: `drafting: on (main), not committed`). With that file removed, `tessr sync` records.
3. C15 says that `tessr sync` *exits 1* when the remote refuses the Ledger's ref. Every refused push exits 2 today, `E-ALLOC-REMOTE`, and the prototype
   keeps that, since a script tells it from a finding by that code. It quotes the host's words.

`test_every_criterion_has_its_test` is red: no test carries the line `# refs: AC-draft-a47165-…` that a drafted criterion needs. It is the tester's to
add. The criteria say "Decided by no ruling yet, not built", which that test does not read as "not built", so no state line had to change.

## The trials, before and after
The five projects and govuk-aws ran at `c05547b7`. The two commits after it join equal declarations and change words; jabref ran with the first of them, the piece's tests with both, the older files in part before them.

`replay_given.py` is `harness/trial.py` with one act added: once a commit is on `main`, the Default branch's own check, and where it is red for a
landing, one `tessr sync` and that check again. Before: `trials/<id>/result.json` and its records. The configurations are the trials' own with the
key in the place of `counter_start`, and `candidates = "named"` where the key wants it (ember-rfcs, Swift Testing).

| Project | Adopted | Commits refused, before → after | Refused for a new document | Findings | Citations read |
|---|---|---|---|---|---|
| rust-rfcs | 647 → 647 | 3 → 1, of 6 | 3 → 0 | 314, the same | the same |
| ember-rfcs | 266 → 266 | 2 → 0, of 5 | 2 → 0 | 61, the same | the same |
| go-proposals | 89 → 89 | 2 → 0, of 7 | 2 → 0 | 53, the same | the same |
| slips | 23 → 23 | 1 → 0, of 31 | 1 → 0 | 5, the same | the same |
| swift-evolution | 606 → 606 | 6 → 1, of 35 | 6 → 0 | 41, the same | the same |

The two that stay are links: a dead section in `0575-oneway-methods.md`, a dead section and a link to a file outside the folder in
`4016-registry-crate-unavailability.md`. "The same" is each finding by code, file, line, column and target (`diff.py`). **The 8 refusals of these four given
projects fall to 0**; stylecop's 4 were not run. The mint: `RFC-4031`, wrong, before; `E-MINT-GIVEN`, exit 1, nothing written, now.

slips' one refusal was judged right before, by the rule of a Registry that counts. Now the document lands, and `tessr sync` records it.

### How often the Default branch was red until a `tessr sync`
| Project | The window | Landings on `main` | Red until a sync | On how many days | If nobody ever ran it: red |
|---|---|---|---|---|---|
| rust-rfcs | 25 days | 6 | **3** | 3 | 6 of 6 |
| ember-rfcs | 22 days | 5 | **2** | 2 | 2 of 5 |
| go-proposals | 29 days | 7 | **2** | 2 | 7 of 7 |
| slips | 20 days | 31 | **1** | 1 | 31 of 31 |
| swift-evolution | 22 days | 35 | **6** | 5 | 33 of 35 |

So one `tessr sync` for each new document, no more: 14 in 84 landings, one to six a month for a project. The last column is computed (I). Each took 2.7 to 9.1 s here and made
the same commit's check green, the links aside. On GitHub the maintainer also starts the failed check again. One sync a day would have been 13.

### Six years with nothing recorded (`hist.py`, ember-rfcs)
The last 600 first-parent commits landed on `main` after the key, none recorded, the six exclusions of the trial taken out: 241 documents due.
- The first check of `main` names each of the 241, and `0051-packaging.md`, landed then deleted, with both commits. A second check: 3.3 s, 2.9 s
  once all is recorded.
- Seven files are `E-ENTRY-TAKEN`: the six imported Ember CLI documents whose number was held when the Ledger was made, and `0772`, which two documents
  landed with. **No number went to two documents.** One `tessr sync` records all but 772, exits 1 for it, and no `E-ENTRY-UNRECORDED` is left.
- 772 is one document, renamed and edited in a later commit. Git proves no move there, so it is asked of a person: a case the contract counts as two documents.

## Who does not use the key
- **The same bytes.** `bytes.py`, run at the last commit against a build of `0e2b4969`, runs one list of acts with both, on a directory Registry and a File
  one: creation, three mints, one of them a batch, an adoption, a move, a retirement and a successor. The initial commits have **the same id**; every file of
  all 9 Ledger commits, `minter` aside (a clone's id and a nonce), and every message are equal (V). `landed` is written by a recording or a creation of such
  a Registry alone, and carried only by a child of a head that holds it (`ledger.build_child`).
- **The same git commands and answers**: C14's frozen transcript and trace pass. The head's `op` is read in the batch that read its other files.
- **govuk-aws**, 15 commits: every verdict, notice and finding equal to main's trial. **jabref**: 150 commits (the harness's own limit; main's trial had 221): the same, its three refusals included; it was never red for a landing.
- **The time of a warm `check`**, a build of `0e2b4969` and the prototype alternated, medians of five runs, the same output:

| Clone | main: clock, processor | prototype: clock, processor |
|---|---|---|
| govuk-aws | 2.08 s, 0.39 s | 2.23 s, 0.41 s |
| rust-rfcs, no key | 3.58 s, 0.59 s | 3.51 s, 0.58 s |
| jabref | 2.69 s, 0.62 s | 2.81 s, 0.62 s |
| rust-rfcs, with the key | — | 3.55 s, 0.59 s |

- **Lines**: 1212 added and 55 removed under `src`, 685 of them the two new files.

## Guesses, where the contract left one
1. **Every later commit of such a Ledger carries the `landed` line**, not the recordings alone: the head then answers without a walk of the chain. A reset
   drops it (I), and the read then starts at the commit that declared the key: longer, the same answer.
2. **R missing from the clone**, as after a forced push: the same longer read.
3. A candidate that a change of the configuration brings in has landed at that commit. The record speaks of a commit's own files alone; without this, a
   lifted `exclude` or a key declared late would leave numbers nobody records.
4. A file that comes back at the path it left, before the recording, is the same document, as section 4.3 says of a replaced one.
5. The key counts for a branch once the configuration that judges it has it. A branch that adds the key to a Registry that counts, with a new
   document, still reads `E-ENTRY-UNREGISTERED`; once landed, the document is due.
6. A document that a move took to a name that states another number, once recorded, stays its Entry's (`E-ENTRY-NAME`), and nothing is due for the new number
   until the old one is retired. R waits before it.
7. The finding for a document that a branch loses is kept under `--changed` whatever the change touched: a new `exclude` alone loses one.

## Surprises
- Defect 1's cause is gone, but **`tessr setup converge` could have recorded landings in a Ledger with no row** (`ADR-8.2`, `adopt-ledger`). It passes over such
  a Registry now, since `tessr sync` alone records.
- A Ledger with no history to read is judged by its projection: a number two documents landed with is then `E-CHECK-LEDGER` with `E-CONVERGE-DUPLICATE`'s
  words, not `E-ENTRY-TAKEN`, and no `tessr sync` creates the Ledger until one is renamed (V).
- `E-HISTORY-NUMBER` still stops `tessr init` where history gave a number twice before the key: ember-rfcs needs `reused` or a horizon, as today.
