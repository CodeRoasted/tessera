# The prototype of `address-citation`

Built from `ADR-draft-4ba790-1` and its seven criteria on 2026-12-23, over the red tests of 66a91b3b. "C4" is `AC-draft-4ba790-4`, and so
on. The load was 20 to 50: only processor times are compared.

## 1. What is built

- **The two keys**: templates, their refusals, the reading of a URL and the end of a bare one (`documents/destinations.py`, `config/config.py`).
- **The edges** in `brief`, both doors, the language server, the graph and the kept index. A bare URL is kept apart from the
  links, so no reader that judges or rewrites a link meets one.
- **The finding** of a dead path, and the rewrite by `tessr registry move` and by a validation that renames a draft.
- **The ids named elsewhere**, taken out where the citation table is made, so for every reader at once.
- **Both configurations** at the gate, `both` in the stamp, the debt of a first landing, and the changes that must land apart.
- **The view**: a URL never leaves it, and its bytes hide nothing from the residue gate.

**Not built**: the rewrite by `tessr fix`, which waits for AC-518; `tessr find --follow`; the user guide's entries on the keys. The
marks "Decided, not built" are out of the criteria; C4 keeps one, on the clause of `tessr fix`.

## 2. The tests

`python -m pytest <files> -p no:cacheprovider -q -n 2`, over the seven files of the contract: 105 tests, 100 pass, 5 fail.

| Red | Why |
|---|---|
| `test_fix_rewrites_the_path_…`, `test_fix_rewrites_the_folder_…`, `test_an_entry_moved_by_hand_…` | they wait for AC-518: the `next:` is still "correct the link's path" |
| `test_the_seven_ids_are_counted_…` | **the test and C5 are wrong.** Before any key is declared it awaits two findings for `[NOTE-2]` and `[NOTE-3]`. A retired id gives none, file or no file (`entry_verdict`): `len(other)` is 1. A copy with 1 in place of 2 passes whole |
| `test_every_other_reader_…` | the load: the engine sent `102 Processing` first, which the helper `engine_post` takes for the answer. `test_ac517_…` of main fails the same way. With a client that waits past a 102 it passes |

The older files of the domains touched (34 files, `tests/system/test_layout.py` among them): 628 pass, 1 skipped, 3 fail.
- Two need `pip`, which `S/venv` has not: `No module named pip`.
- One was mine: `test_ac138_…` lists the modules of `documents` by name, and I had added one. The code now stands in
  `destinations.py`, and the test passes.
- `tests/system/test_dogfood.py` does not finish here: `tessr draft stop` exceeds 300 s. The same test on 66a91b3b, run beside it, fails
  the same way.

`ruff check src tests` is clean.

## 3. The six trials, before and after

`trial.py prepare`, `land`, `findings`, `citations`, with the trial's `patterns.json`. Before: the build of 66a91b3b and the trial's
`registries.toml`. After: the prototype, and the same file with the lines of section 5 of the design.

| Trial | Places read | URL edges read | The design's | False findings gone | New findings, true / false |
|---|---|---|---|---|---|
| `rust-rfcs` | 35 → 563 of 1,344 | 539 | 539 | 2 of 2 | 4 / 0 |
| `ember-rfcs` | 25 → 271 of 607 | 258 | 258 | none held | 0 |
| `go-proposals` | 6 → 33 of 367 | 38 | 38 | none held | 0 |
| `swift-evolution` | 1,261 → 1,428 of 1,509 | 647 | 738 | 0 of 4 | 2 / 0 |
| `jabref` | 118 → 123 of 161 | 7 | 7 | none held | 2 / 0 |
| `slips` | 80 → 98 of 343 | 41 | 41 | 0 of 2 | 0 |

A place is a file, a line and a document; one place can hold several edges. "None held": no id was refused. The Ledgers are the same,
by the digest of the stamp, so the documents adopted are too.

**Each difference with the design, place by place:**
- `go-proposals`: 4 edges of the design go to files in the folder `design/15292/`, which are not the Entry's document: no edge,
  as the record says. 4 others stand in documents the configuration excludes, or in such a folder, and cite the number they
  carry. The equal total is a chance.
- `swift-evolution`: 108 are links outside any Entry whose text holds the id, so each is a Citation already and no second edge. 17
  more go to the Swift Testing proposals, which the design did not count.

**The eight new findings, each read against the tree.** All name a file that moved:
- `rust-rfcs`: `text/0218-…:376`, `0380-…:289`, `0385-…:27`, `0560-…:378`, to `complete/0025-…`, `active/0031-…`, `complete/0050-…` and
  `active/0040-…`, folders that are gone.
- `swift-evolution`: `0549-…:78` names `0535-swiftpm-global-mirrors-cli.md`, now `0535-global-mirrors-configuration-cli.md`; `0550-…:63`
  names `0537-section.md`, now `0537-function-sections.md`.
- `jabref`: `docs/code-howtos/faq.md:51`, now under `jablib/`; `code-quality.md:19`, a workflow split in three. The second is in a file
  that the trial lists as debt, so it is counted and does not block.

**The two ids gone** are `[RFC-3683]`, a definition and its use, in `text/3681-…`: a proposal that is not merged, and its pull request.
The ids still refused, 4 in `swift-evolution` and 2 in `slips`, stand in no link, or in a Registry with no `urls`.

**What `tessr brief` shows of one document**, before → after:

| Document | Cited by | Cites | What appears |
|---|---|---|---|
| `RFC-2071`, rust | 2 → 6 | 0 → 2 | `RFC-2515` twice, `RFC-3498`, and `RFC-2532` at one section, by the fragment of the file's URL |
| `RFC-176`, ember | 1 → 9 | 0 → 0 | `RFC-178`, `RFC-236`, `RFC-294`, `RFC-395` and `RFC-1003`, some at two places |
| `PROPOSAL-43651`, Go's type parameters | 0 → 5 | 0 → 1 | `PROPOSAL-47781`, `PROPOSAL-47916`, two older drafts, and `PROPOSAL-15292`, the first on generics |
| `SE-296` | 16 → 19 | 1 → 6 | `SE-298` and `SE-306` cite it; it cites `SE-235`, `SE-297`, `SE-304` and `SE-306` |
| `ADR-84`, jabref | 12 → 14 | 2 → 2 | two Java packages that name its page in a comment |
| `SLIP-44` | 8 → 12 | 0 → 0 | `SLIP-25` and `SLIP-27`, at two places each |

## 4. The cost

- **Lines**: 14 files of `src/`, 695 added, 90 removed, docstrings included.
- **Who declares nothing.** `check --json` gives the same bytes on `govuk-aws` and `cosmos-sdk`, and C7 passes.

Seconds of processor time, the engine's and its children's with the client's, `check --json`. The first checks ran in two
copies of one clone, by turns; the warm ones in one clone, a build after the other, since each build starts its own engine:

| | First check, 3 runs, build before / prototype | Warm check, 5 runs, build before / prototype |
|---|---|---|
| `govuk-aws` | 3.55 / 3.60 | 0.49 / 0.36 |
| `cosmos-sdk` | 25.3 / 26.3 | 0.46 / 0.56 |

  Medians; one first run of `govuk-aws` before was read as 0.04, its engine gone too soon, and left in. In the warm runs of one build the median itself moved from 0.36 to 0.49 from one series to the next, more than the
  builds differ. Clock, for the record: `cosmos-sdk` first 119 s and 91 s, `govuk-aws` 17 s and 18 s.
- **Who declares them**, `rust-rfcs` with the prototype, without and with the keys: first check 19.9 and 19.2 s (4 runs), warm 0.51 and
  0.59 s (5 runs). The first is far inside the 10 % of the design; the warm one costs 0.08 s more.

## 5. What I guessed

1. A number URL names an Entry only where the tree holds its document, as a path URL does. A retired Entry whose file is gone is no edge.
2. In `[text][NOTE-42]`, the id is the label of a use and no text: it stays refused, though the definition's label is excused. No trial holds one.
3. In the graph, `judged` is true for a link to a path URL alone, not for a bare or a number URL.
4. Where the two configurations differ, a directive takes a bare URL out only if both read it.
5. An id that a drafted adoption states is still counted as named elsewhere until the validation grants it.
6. A URL whose `..` climb above the root gets the ordinary words of `E-LINK-TARGET`.
7. A caller that judges no Entry (the links notice, `init`'s draft) excuses no id.

## 6. Surprises

- **One place was enough for the ids named elsewhere.** Taken out of the citation table, they are absent from every reader without a line in any.
- **The view was the trap.** The residue gate skips what a Citation covers. A URL listed in the graph would have hidden a link to a
  withheld document, and an export that is refused today would have passed.
- A clone copied with `cp -a` is judged at 2.5 times the processor time, by either build: warm times of two copies do not compare.
- **Not run**: `k8s-keps`, `ms-terminal` and the replays of the windows (points 3, 4 and 6 of the design's section 8).
