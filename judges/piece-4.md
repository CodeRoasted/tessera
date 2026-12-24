# Judge of piece 4 (sync and landing, far numbers): 3e7e6fca against origin/main

Verdict: **refused as it stands, for one regression in the new `_branch_lines`** (R1, two symptoms). Findings 2, 19, 20 as filed: repaired.
Evidence: `tests/citations/test_sync_lands.py`, `tests/support/sync_histories.py` (epic/numbers--sync-landing-judge).

## Regressions (green on origin/main, broken here): must be repaired before landing

R1. The landing is judged on the tree with each cited draft already written as its final id, so its line names a number not granted yet.
- R1a, false refusal, HIGH. A branch renames and edits a cited section in one commit, the new title citing a draft; `fix confirm`; `sync`:
  `error[E-MOVES-CONFLICT]: .tessera/moves:1:1 ... as this sync says DEC-1.1 titled "Uno of DEC-3", found line 1`. The line held says
  "Uno of DEC-draft-x-1", the same title. `sync`, `sync --plan` and `draft stop --plan` all refuse, so a drafting branch cannot be validated.
  Its `next:` (delete the line) removes the user's confirmation. Found by seed 3261.
- R1b, silent wrong line, MEDIUM (needs a race). Another clone takes DEC-3 between sync's computation and its push. sync exits 0, writes
  `confirm DEC-1.1 One "Uno of DEC-3"` while the title is "Uno of DEC-4"; the branch check is green, the merge is E-CITE-IDENTITY plan.md:1:7,
  and the next sync is E-MOVES-CONFLICT. For a `section` line the same wrong title is written; that trial still landed green.
- origin/main passes the three tests (3 passed).
- Repair tried in a scratch copy: judge the landing with draft Citations left as written (relinks still on the fully rewritten tree), and no
  final id put into the lines: readers read a draft id through the Ledger's map. With it and C1 below, all of test_sync_lands passed but two
  (C2, C4), and test_identity_landing, test_moves, test_identity_moves showed no failure in the part that ran (27 results; the run was cut).

## Counterexamples that origin/main has too

- C1. Renamed again after its line. PARTLY A REGRESSION: rename (committed), edit (uncommitted), sync, commit, rename again, sync: origin/main wrote no first line and landed green (seed 3275);
  here the first sync writes it (dc340e07) and the second refuses, so the user must delete a line sync wrote. (i) line written by `sync`: the refusal's `next:` works (delete, sync, lands green). (ii) line written by
  `fix confirm`: DEAD END. The branch's walk needs One->Uno, its landing One->Ein, one key, two targets. Deleting the line makes the branch
  E-CITE-IDENTITY; `fix confirm` then writes both lines itself and `check` says E-MOVES-CONFLICT twice. (iii) with no earlier line, two renames and
  one `fix confirm` write the two conflicting lines at once: `_refuse_clash` compares with the lines held, never the new ones with each other, so the
  new text of UGD-20 ("fix confirm ... before any write") is false. Seeds 35 and 3751. MEDIUM-HIGH.
  Tried: `clashes` true only when the target ADDRESS differs. Both lines stand, each covers its own step, branch and landing are green in (i)-(iii).
- C2. A section renamed in one commit, its file renamed in another (or uncommitted): sync writes `relink` only, says nothing more is needed, `check` and the staged check are
  green, the merge is E-CITE-IDENTITY. `landing_lines` reads RESOLVES there where the merge commit breaks. Seeds 1020, 2076. MEDIUM, silent.
- C3. sync rewrites a stale Address in the title of a cited section whose body has an uncommitted edit: exit 0, then `check` is E-CITE-IDENTITY for each
  Citation of that section, by sync's own act. Seed 3017. LOW, loud, `fix confirm` clears it.
- C4. `_section_left` replaces an Address in code too: the line says "One of DEC-3.2 and `DEC-3.2`", the file "... `DEC-3.1`"; a Citation main adds of the old Address
  then lands E-CITE-IDENTITY in place of E-CITE-STALE. origin/main wrote no line there: same outcome, no regression. LOW.
- C5. Far numbers, the two loops left. `setup horizon HEAD [--plan]` after a purge at 202612231507, and `ledger reset log --plan --unknown released`: under a 2.5 GB
  address limit, E-ENGINE-INTERNAL (after 2.6-3.3 s and 15.6 s). Not tried without the limit; the lists have 2e11 members, so they would take all memory. Reachable: `ledger purge` prints
  `next: ... tessr setup horizon <sha>` itself, and reset's own `next:` advises `--unknown released`. MEDIUM, rare.

## Doubts
(a) C1. (b) the search found no wrong `confirm`/`section` line but R1 and C4. (c) R1b. (d) right for prose, wrong for code (C4).
(e) the label: planting its removal turns only the new uncommitted-edit test red; no wrong verdict traced to it.

## The two repairs beside the red tests: right
dc340e07 and the unlisted `relink`: no test held them; written: `test_an_uncommitted_edit_of_the_cited_section_keeps_its_landing_line` (unstaged is the red case),
`test_the_plan_lists_the_relink_that_a_rewrite_makes_due`; also the section line, no grant on refusal, the gap of a far `adopt` line. The five are green here; on origin/main all are red but the staged case.

## Search
340 histories: seeds 1-82, 1000-1038, 2000-2088, 3000-3032, 3250-3282, 3500-3530, 3750-3782 (the harness was corrected between batches: its
rules for what a merged line means, and denser renames from 3000). In every sync that was not refused, plan = written lines, rewrites, grants, files. 6 refusals, all E-MOVES-CONFLICT, all before a grant (3261 is R1a; 3022, 3259, 3268 answered E-GIT on
origin/main; 3275 is C1 (i), green on origin/main; 3031 not run there). Meaning changes in seeds 32, 81, 1019, 2048, 3518: 1019 is a harness fault, traced; 3518 replayed: the citing line stands in a moved section, which blame with no -M reads as new, as ADR-6.2 decides;
2048 replayed with the hook run before each commit: not reproduced. 32 and 81 read from their logs only as finding 4 (a rewritten line means what it holds now): inferred.
The seeds are those of the harness as it stood: the committed module also runs the hook's check before each commit, so a seed there gives another history. Raw output: judge-4-search.txt.
The committed module ran on seeds 13, 15, 1035, 2013, 2024: one broken promise, C2.

## Planted faults
Eight attempted. Red as they should: blame from HEAD (4 of the builder's tests); landing in two steps, and lines computed after the rewrites with no section line kept, by the new tests; the counting loop (3); no section line (1).
"Lines computed after the rewrites" does NOT turn test_sync_confirms_no_section_the_branch_never_proved red: my plant kept the judgement on the rewritten layout, so it is not finding 2's fault; that test's force
here rests on the auditor's red run. "Section title as before" is not caught by a separate test. Not run: no clash refused, relinks before the rewrites, no landing line applied, plan without relinks.

## Cost: not established
Machine load 12-22; two of my own measurements overlapped, so their git counts are void. Single overlapping samples are 7-18 s a command on this repository for both builds.
One figure stands out and is unconfirmed: `sync` with stale Citations 18.4 s against 11.7 s. The code judges twice there (`judged(rewritten)`, `judged({})`).

## Not tried
Kills; other Document forms, setext and anchors; Windows; `draft stop` in the search; a second Registry's race; time of far numbers in `kb export`, LSP, MCP.

## A limit seen in passing
`sync --plan` lists no deletion of a consumed `draft ... docs/lexicon.md#name` line, which sync prints as deleted (`deleted_lines` [] against one). Not compared with origin/main.

# Second part: d6acc44e (2026-12-24)

R1 and C1 repaired; the four readers right. 3022: accept (c), the patch.

3022, three ways (origin/main, d6acc44e, d6acc44e + tried.patch), line by `sync` or `fix confirm`, section moved by an insertion or an exchange, `late.md` citing DEC-1.1 added to main meanwhile:
- origin/main and patch: outputs equal but for commit ids. sync 0, branch green, merge: `E-CITE-IDENTITY late.md:1:7`; `tessr fix` leaves it. Never silent.
- d6acc44e: sync 1, E-MOVES-CONFLICT. Led out (delete the line, sync; after fix confirm: renumber first): late.md is E-CITE-STALE and `tessr fix` rewrites it to DEC-1.2: better by one step, loud either way.
- d6acc44e, `tessr fix` in place of the first sync (what `check`'s own next: says): sync answers "nothing to sync", the branch lands green, no section line: the patch's result. The refusal protects nothing.
- Silent in all three alike, no refusal in any: the branch puts ANOTHER section at the old Address under the title the held line gives ("Uno"), or under the old title ("One"): late.md resolves to it. Pre-existing, by the title rule (ADR-6.2).

Readers: test_identity_draft_readers.py, 6 cases, green on d6acc44e. Undone one at a time: `_unreached` 2 red; `_before_boundary` 1; `check`'s 2 (check, fix); fix/sync's: sync red (its fix case was then failing for the test's own fault, corrected since, not replanted).

Search: d6acc44e seeds 5000-5055, 5100-5136: 93 histories, no refusal, no promise broken. With the patch 3000-3055, 3600-3634: 91, no refusal; 3017 (C3), 3035 and 3614 (a rename staged, the body edited after, both committed at once: read from the logs).

Cost, 7200 citations, 180 citing files, 60 entries of 8 sections, 61 commits; 6 runs each, interleaved, load about 13; git counts equal in all six runs; min seconds, origin/main -> d6acc44e:
  nothing to do: check 25 -> 25 git, 0.88 -> 0.98 s; sync --plan 77 -> 75, 2.47 -> 2.71; sync 113 -> 111, 2.36 -> 2.59
  155 rewrites:  check 25 -> 25, 1.18 -> 1.32; sync --plan 77 -> 409, 2.64 -> 5.34; sync 328 -> 447, 4.22 -> 5.86
Local: test_layout + test_criteria_coverage 80 passed, 2 failed (pip wheel exits 1 on this machine, cause not looked into).
