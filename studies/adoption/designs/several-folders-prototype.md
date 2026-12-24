# The prototype of several folders

It builds `ADR-draft-7a1c9d-1` and `AC-draft-7a1c9d-2` to `AC-draft-7a1c9d-14`, on `epic/adoption--several-folders`. "3" is
`AC-draft-7a1c9d-3`, "2.8" a section of the record. `AC-draft-7a1c9d-15` waits for the piece `binding` (defect 1).

## 1. What is built

| | Where, under `src/tessr` |
|---|---|
| The mark `**/`, a locator's folder, an Entry's own directory | `config/template.py` |
| Rule S3 as an exact question, a search over both patterns at once, asked by S8 and S14 too | `config/overlap.py` (new), `config/config.py` |
| Whose file a path is; a draft in any folder; a file another Registry holds gets nothing | `config/config.py`, `registries/adoption.py`, `drafts.py`, `entries.py` |
| `mint --in`, `new folder:`, `E-MINT-FOLDER`, `exclude` tested on each number, a race included | `engine/service.py`, `registries/allocator.py` |
| The reach: the Ledger's file `reach`, read before a grant, the `read:` line | `registries/converge.py`, `ledger.py`, `recovery/reset.py` |
| The widening, its lists and its `next:`; the commit hook accepts it as a relocation | `engine/service.py`, `migrations/move.py`, `citations/check.py` |
| Every proposed path keeps its folder | `config/detect.py`, `registries/adoption.py` |

**How the reach is read.** The convergence that every granting act runs first plans one more action, `record-reach`. It writes
one Ledger commit of its own, then the act grants. So a relink or a retirement made with `--now` records it too.

**Not built**: the texts of the guide and of the manual, but one row for `E-MINT-FOLDER` in the table of errors; what
`tessr setup agents` writes, which does not say `--in`; what `init` proposes (`first-minute`).

## 2. The tests

`pytest <files> -p no:cacheprovider -n 2`, load 20 to 45. The new tests ran on the final code (`65aa92b8bd32`), and so did the
older ones but for the configuration, layout and coverage files, which ran before its last change, the order of two arguments in S3.

**The new ones: 67 of 71 pass**, no test changed.

| Red | Why it stays red |
|---|---|
| 3, `test_a_first_mint_beside_unregistered_files_…` | the contract and the test are both wrong: section 6 |
| 8, `test_an_exclude_line_changes_no_verdict` | S3's verdict is as asked. In one case, `exclude = ["**"]` covers the `include` line of the same Registry, so rule S21, which stood before, adds its own defect. The test allows S3 alone |
| 12, `test_the_reach_is_read_once_…` | the test compares ledgers of two depths: section 6 |
| 15, `test_before_the_merge_the_hook_and_check_never_offer_the_number` | waits for `binding`. The three others of 15 pass |

**The older ones**: 35 files of the domains touched, 1,385 tests pass. Red:

| Red | |
|---|---|
| `test_adoption_root_registry.py`, two cases of S3: `{title}/{PREFIX}-{n}.md` at `.` beside `docs/rulings`, and `adr-…` beside `rul-{n}.md`, both at `.` | the new rule accepts both, as the design says (section 7). They change with the build |
| `test_cli_init.py::test_a_convergence_says_each_action_…` | it lists every kind of action, and `record-reach` is new |
| `test_layout.py`, the two tests that build a wheel | red on main too (`work/base`): `pip wheel` exits 1 |

Not run: the rest of the suite. `ruff check src tests`: all checks passed.

## 3. The trials, before and after

Before: `trials/<id>/result.json`. After: the harness, with the configurations of the design, section 4. For k8s-keps
and mastg, `citations.debt` lists the files a first check named. Load 20 to 50 on 4 cores, so the times are not comparable. They ran
on build `31598ae8c965`. Four small changes came after: a widening reads no link, a move is never followed into a neighbour's file,
S8's order, and the `next:` of S3 for an `include` line. The widening of k8s-keps ran after the first two.

| | Documents | Adopted | Findings | False | Citations read | The window |
|---|---|---|---|---|---|---|
| k8s-keps | 683 | 139 → **681** | 1,057 → 217 | 904 → **64** | `KEP-n`: see below; bare paths 45 → 79; relative links 23 → 34 | 14 commits: 13 pass, 1 refused rightly, unseen before: `0000-community-forum` renumbered 6534, which the printed `tessr adopt` clears |
| mastg | 1,005 | 75 → **1,005** | 38 → 38 | 0 → 0 | 0 → 0 | 8 commits, 7 pass, 1 refused rightly. It names 10 new documents, where it named 1 |
| ms-terminal | 52 | 19 → **34** | 28 → 28 | 2 → 2 | links 5 → 10 | 37 commits: 35 pass, 1 refused rightly, as before |
| stylecop | 210 | 207 → **210** | 0 → 0 | 0 → 0 | 248 → 248 | 23 commits: 19 pass, 4 refused rightly, as before |

- **k8s-keps.** The 843 false findings on a KEP of another folder are gone. Every finding judged true before stays (135), none
  is new. 72 name an id that no Entry holds, as the design foresaw: 64 false (an open proposal, another repository), 7
  true, 1 undecided. The citations of an adopted document grew with the documents: 755 `KEP-n` outside a document's own number are read, of 768.
- **The mint**: `KEP-6535` in `keps/sig-node`, as the design foresaw.
- **mastg, 2026-06-16.** The two pull requests, cherry-picked on the tree before them. The first adopts `TEST-381` in
  `MASVS-PLATFORM`. In the second, `tessr adopt tests-beta` answers `E-ADOPT-NUMBER-TAKEN` and names the first file.
  git merges both with no conflict; then `check` names the second file alone, and `TEST-381` stays bound to the first.
- **k8s-keps widened** from `sig-node`. The counter stood at 6386, and the other folders state 6395, 6404, 6406, 6456 and
  6534: the ninth mint would have taken 6395. The plan, before any `exclude`, prints `10 removed numbers recorded, counter
  6386 to 20200309`: the dated folder is seen while it costs nothing. With the design's `exclude`, the mint prints `read: keps
  now reaches keps/**: 8 removed numbers recorded, counter 6386 to 6534` and grants `KEP-6535`, then `KEP-6536`. None of
  them is in the 694 numbers that the history of `keps/` states.

## 4. What it costs who does not use it

910 lines of `src` added and 239 removed, 180 of them the search of S3. Two clones of one remote that main's build landed, one per
build, `tessr check` run alternately after a first one, load 20 to 40 (`main` is build `3a7544fe983f`, the prototype `65aa92b8bd32`):

| | Runs each | Main, median | Prototype, median | The engine's CPU | Output |
|---|---|---|---|---|---|
| govuk-aws | 12 | 1.48 s | 1.50 s | 0.19 and 0.20 s | the same bytes; `status` and `check --json` too |
| cosmos-sdk | 12 | 3.85 s | 3.29 s | 0.39 and 0.34 s | the same bytes; `status` and `check --json` too |

The spread between two runs of one build is larger than any difference here. The guards of 11 agree: the 12 recorded outputs and the
git processes of 4 commands are those of main. **What changes without the mark**: the text of S3's refusal, which now shows a path;
two storages that share a place and no path are accepted; `tessr adopt <folder>` serves each of them.

## 5. Where the contract left a guess

1. **The reach has a Ledger commit of its own.** Record 2.8 says "in the Ledger commit of the act, before its own grant", the
   answers say "in its own Ledger commit". Nothing is granted between the two. The act costs one push more, once.
2. **A name off the template that states a prefix**, in a folder two registries share: each reports its own prefix. In a
   folder where a deeper storage lies, only the deepest one does (2.6).
3. **`tessr adopt <folder>`** serves every Registry when the folder lies in one. For `docs`, above every storage, it stays
   `E-ADOPT-OUTSIDE`, as on main. The rows of a File registry are not among what a folder names.
4. **A widening's commit may add lines to `exclude`.** Otherwise the hook refuses what the plan asks for (2.8).
5. **S3 takes any digits for a number**, since `0752-x` is a candidate too, refused `E-FORM-NAME`. A name that ADR-4.2 reads as a
   date is not set aside: two storages that share dated names alone are refused.
6. **A reset that joins histories read under two reaches** records an empty one, so the next act reads again.
7. **The `exclude` of a marked Registry refuses a draft** in a folder it leaves out at the mint too. The refusal of the sync is
   `E-SYNC-CONFLICT`.

## 6. Surprises

- **3, second fixture, cannot happen, and its test stays red.** `tessr mint` first converges, and ADR-8.2 adopts every
  candidate of a Ledger that granted nothing. So the mint adopts `DEC-4` and `DEC-7`, then grants `DEC-8`, with or without the mark.
  `E-MINT-NUMBERING` with `tessr adopt docs/dec` is given by the plan, and by the mint when a candidate cannot be decided.
- **On main, the plan of that mint is wrong**: `tessr mint dec New --plan` prints `DEC-1`, and the mint grants `DEC-8`. To
  repeat it: `DEC-4.md` and `DEC-7.md` landed in `docs/dec` after `tessr init`, `{PREFIX}-{n}.md`, build `3a7544fe983f`.
- **12, the count of processes, stays red for a cause of the test.** It compares ledgers of unequal depth. After the read,
  the clone wrote the last two commits, so its mint pushes before it fetches (ADR-2.2): 1 fetch where the other makes 2.
  With one mint more on each side, in a scratch copy, the counts are equal and the test passes.
- **`tessr registry move` read every link of the repository** for nothing in a widening: no answer in 90 s on
  k8s-keps, at load 35. It reads none now: 7 s.
- **The adoption of k8s-keps took 9 s**, and its first check 193 s, at load 20: the documents' cost, as the design says.
