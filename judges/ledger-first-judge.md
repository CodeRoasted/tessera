# Judge 5a: heph/ledger-trust e7be3d7d (search, planted faults, reviewer's cases, 11 points, six traces). 

**Verdict on e7be3d7d and 98174fff: REFUSED.** C1 breaks a sentence and a criterion of the contract, C2 a sentence, C5 its reset, C4 a criterion. C1, C2, C3, C5 are on main too: the build adds no
new way to give a number twice that I found; it closes the reviewer's purge and clear and most of the five old points.

| Rule | Verdict | Evidence |
|---|---|---|
| R0 compare-and-swap | held | plants `force`, `deaf` found; its one BROKEN is C3 |
| R1 a word | broken | C2 |
| R2 landed numbers | held | plants `blind-main`, no read-back comparison: found |
| R3 greatest counter | broken | C1, C3 |
| R4 a place, one Entry | held | 11 cases; no fault planted for it |
| R5 a map line | broken | C4, C5; limits: point 2, trace 6, `tessr fix` on a stale view (below) |
| R6 newest head seen | held but for limits | plants `forget-mark` found; point 4, a backup, rebuilt marks |
| K nothing in use deleted | held | every command of every case; the kill points: see the search |
| W a way out | broken | C7, points 8, 9, 11; all but C7 on main too, or not compared |


## C1. BROKEN, R3: a mint that pushes first gives again a number that a floor records. Also on main be154a71. Against the contract
Trace 1 of the model, seen with the real tessr. Trials: /dev/shm/p5-judge/a/x/t1.py, t2.py (undo_printed: every line followed is printed).
a is given DEC-1, DEC-2 and goes idle; b is given DEC-3; the Ledger is rewound to 2 (or a third clone holds that head); b purges:
`floor DEC at 3`; its line `tessr ledger reset dec --plan --include <head>` prints `next: restore it with: git push origin <head>:refs/tessera/alloc/dec`;
pushed. In a: `tessr mint dec` -> `DEC-3`, exit 0, then DEC-4. b's DEC-3 is another document.
Contract: "A grant counts from the greatest counter on record: the Ledger's own, the floor of its prefix ... A mint ... then take[s] the number after the greatest."
Cause: Allocator.mint_first judges the view's floors, which the clone never fetched, and `_overtaken` on the read-back compares with the Default branch only.
More ways into C1, all seen: a mint, an ADOPTION and (b5p) a validation that fetched before the purge and push after its undo give DEC-3 again
(t8.py tr1w, tr1x). The clear: `if this clear was a mistake: git push origin <head>:refs/tessera/alloc/dec` is printed, the idle clone then repeats the number.

## C2. BROKEN, R1: a Ledger published from Local mode is put back in silence by a plain mint. Also on main. Against the contract
a: Local mode, DEC-1; a remote is declared, `tessr setup converge` publishes. b: DEC-2. The remote's ref is deleted.
a: `tessr mint dec x` -> `DEC-2`, exit 0, no question (t4.py p1). a holds a High-water mark, so the contract asks E-ALLOC-REGRESSION
("Where this clone holds a High-water mark of the Registry, the Ledger existed"). With a's .git/tessera gone (p1b): `published ledger dec`, then DEC-2;
there the text itself allows it ("A Ledger that waits is published with no question"). Cause: refs/tessera/alloc/dec stays in the clone for ever after a publication.

## C3. BROKEN, not stated: the floor of a purge, or the witness of a clear, made in Local mode is never published (model 4). Also on main
Local mode: DEC-1, DEC-2 (never landed); purge dec (`floor DEC at 2`, printed: `to keep its numbers taken, declare it again`); a remote is declared;
`tessr setup converge` answered y in the SAME clone, whose own refs/tessera/floor/DEC still says 2; `tessr mint dec` -> `DEC-2` (t8.py l4a; another clone: l4b; a clear: l4c).

## C4. One draft, two numbers, NEW (main keeps DEC-1): a landed document moved on main (builder's point 2)
Draft of a, validated by b as DEC-1, landed; `git mv` on main and `tessr sync`. The old branch validated in a: DEC-2 (t5.py b2; retitled and renamed: p5b).
AC-draft-65e3d9-1: "A branch that holds a's draft, validated in a third clone, or synced again, gets DEC-1 and no new number." `tessr check`: 0 findings. No number given twice.

## C5. BROKEN promise, on main too: the number that a reset released is given again to drafts (C6 in the messages)
Two drafts validated as DEC-1 on two histories; `tessr ledger reset dec` joins them, `released DEC-1`; each branch validated again:
`granted DEC-draft-… -> DEC-1`, exit 0, for BOTH documents (t12.py rel; cases:validated_after_a_reset_released_its_number). `check` is red afterwards.

## C7. A question answered `y` puts nothing back, exit 1 (new)
a's mark on one history, its view on another, git pruned the mark's commit (`git gc --prune=now`), the remote's ref deleted.
`tessr setup converge` asks "saw up to DEC-4 … Put it back?" (the view's head); `y`: E-ALLOC-REGRESSION, exit 1, the remote holds nothing, and the
view is pruned, so the question is not asked again; `converge --plan` refuses instead of printing it (t15.py L3p). No number twice.
The text at bfe94e83 and at 14874453 ("Where git pruned the mark's commit, the head is the view's") says otherwise.

## The limits, each run (scratch scripts in /dev/shm/p5-judge/a/x; each command and its output is in out/*.txt)
| Case | Trial | Seen |
|---|---|---|
| point 1 / trace 3 | t4 p1, p1b; t10 l_fork | C2. Only where a had not fetched b's grant; with `origin` set to a fork, the mint publishes the Ledger there in silence |
| point 2 | t6 p2c; t5 p2 | b: `would grant DEC-draft-x-1 -> DEC-1` though a holds DEC-1; both retitled first: DEC-2 |
| points 3, 6 | t4 p3, t15 L2; t7 p6 | after `reset --floor`, DEC-002/003 by hand adopted at a number already given; both plans say `up to DEC-20`, DEC-10 adopted twice |
| point 4 | t7 p4, t15 L3, L3p | the mark (DEC-3) is named and put back, the view (DEC-4) is not; advice `answer no`, `--floor 9`: next is DEC-10, the other clone joins later |
| point 5 | t5 p5, p5b | landed with a new title at the same path: DEC-1 kept; renamed too: DEC-2 (C4) |
| point 7 | t7 p7 | open: NOT-1's file moved onto NOT-2's path: `resolve NOT-2` answers it, `sync`: nothing to sync (not this contract's claim) |
| point 8 | t11 p8; t16 L1c | not reproduced as written, but a loop of the same kind: see below |
| point 9 | t7 p9, t11 wi | open: on a branch with its own commit the printed `git merge --ff-only` fails, 128; a real merge then leads out |
| point 10 | t9 p10; t13 reb; t14 reb2 | backup: DEC-2 again. Rebuilt marks: refused while the view stands at the lost head; after git's own fetch moved the view, DEC-2 again |
| point 11 | t11 p11b | open: NOT-1's file landed as NOT-2.md: every mint of `not` refused, its claim `nothing to adopt`; only `explain` leads out |
| trace 2 | t13 two, t15 L4 | both mints print DEC-2, exit 0, after the reset released it; `check` refuses both files; the advice gives DEC-3 and DEC-4 |
| trace 5 | t7 tr5 | `--floor 2` after DEC-3 was given: DEC-3 again; the plan warns |
| trace 6 | t7 tr6 | `tessr sync` rewrites the Citation to DEC-1, the other document's, exit 0, silent; main too |
| a rewind past a reset | t10 rst, rst2 | DEC-3 again though `refs/tessera/reset/dec/1` on the remote records more: covered by the limit on rewinds, but the evidence is within reach |
| a replace ref | t10 repl, repl2 | the landed check of a grant is not fooled; the start's refusal becomes the question, so a word is still needed |
| reviewer's cases | t3 reviewer_purge, reviewer_clear | closed: DEC-4, DEC-5, DEC-6 |
| builder 1 | t5 b1, t9 b1v, b1d | closed: two numbers, a choice for each Citation |
| builder 5 | t9 b5, b5r | no number twice; `not landed: dec` is printed though DEC-2 is in dec's Ledger, held by no file |

Point 8, seen (t16.py L1c): a tree that drafts holds a Citation of a draft another clone validated, its view not fetched. `draft stop --plan` and `sync`:
E-DRAFT-FINDINGS, `next: tessr check`; `check`: E-CITE-PROVISIONAL, `next: tessr sync`; `fix`: 0 rewritten. A loop until `tessr system fetch`.

C7, the way out: in that clone `tessr ledger reset dec --floor 9 --plan` is E-RESET-HISTORY; with `--unknown released` the plan reads `parent none`,
`released 9`, `nothing to reset`, and its apply E-RESET-CONFIRM: a dead end (t17.py out). ADR-2.2 lets a reset of a deleted Ledger write with a --floor above every witness.

The window of a kill (t17.py k1), on 98174fff, as a base for the new build: b's validation granted DEC-3 under a floor at 3 and killed: a third clone and b
validate again, both `granted -> DEC-3`, check green. The Ledger alone then looks as if DEC-3 were the draft's.


## The search
- First pass on e7be3d7d: 52 cases, then stopped by the coordinator's order (the machine's slot was not free for 50 minutes). Cases of R3 to R6, K and W: 47 of 47 on 98174fff, 497 commands, 8 broken, each transcript read:
  the four of C1, C3, C4, C5; replaced_then_deleted (point 4); stale_citation_of_two; draft_of_a_held_key (point 8); purge_by_mistake_while_minting (the clone's origin/main was old: not this contract).
- `stale_citation_of_two`: `tessr fix` in a clone whose view holds one map line rewrites the Citation to DEC-1, exit 0, though DEC-2 has the id too. As trace 6; after a fetch it is a choice.
- point 8, the ordinary way in: two people take one row title; the one who drafts gets `draft stop`: E-DRAFT-FINDINGS, `next: tessr check`: 0 findings, for ever, until `tessr system fetch`
  (then E-DRAFT-CONFLICT with a good `next:`). On main too (t18.py).
- Harness repaired: three BROKEN of the first pass were its own (a wrapped route of `explain`; Local mode judged by the remote). Three cases added; two cases of purge and clear now start in a fresh clone,
  since the plant `blind-record` was not seen before that.
- Faults in the code (faults/plant.py): 5 faults, 9 trials, 8 found. Not found: no witness in the counter, by cases:reset_below_cleared (the clear lands the documents, so the landed check stops it first).
- Not run: the faults of FAULTS.md for R1, R4 and W in the code; a kill window after the repair (t17.py, five points, ready).

# Second round: 2f9096d7

## N1. NEW: a number in use, landed, is released by another clone's act (race)
t20.py h1. Counter 2; DEC-3 given and lost; b validates two drafts, fetched before; c's purge (floor 3) and its undo; b's push gives DEC-3 and DEC-4.
Before b's next push, d validates the same branch: `granted …-2 -> DEC-4`, exit 0, and lands DEC-004 on main. b goes on: its commit releases 3 AND 4, and gives `…-2 -> DEC-6`.
Then `tessr check` on main: E-ENTRY-UNREGISTERED DEC-004; `resolve DEC-4`: `released: another document had this number`, which is untrue. One draft, two numbers.
## N2. NEW: an honest number is released, with no race
t20.py h4. b validates a draft: DEC-2 (not landed). a third clone is given DEC-3 (head S); it purges (`delete … at S (counter 3)`), and the head at counter 2 is pushed back by hand,
the case of AC-draft-32b49e-1 ("pushed by hand from a clone that saw no more"). In b, which never held S, the branch validated again: `granted … -> DEC-4`, and DEC-2 is RELEASED.
A clone that holds S answers DEC-2. The text keeps it ("whose commit no head that the floor … lists as deleted holds": S holds it); `_Judge._taken` reads "I lack S" as "S does not hold it".
N2 bounds (t25.py): the same after a clear (s3); not by the printed way back, `reset --include H --floor n` (s2); reads, `check` and `sync` of a landed or committed DEC-2 are unchanged (s1).
## N3. NEW: a floor or witness of Local mode is deleted, though the remote's ref holds something that is no floor (t22.py bad). Tests: test_ledger_floor_unread.py
## N5. NEW: a floor in force is lost behind a remote witness that the Horizon freed: DEC-1 given twice (t24.py; the same test file)
## N4. NEW, a dead end: own witness and a remote's whose read commit this clone lacks: E-GIT on every mint (t23.py m1, m2)

## Held in the second round (each by hand on 2f9096d7, output in x/out2)
- Kill points k1 to k5 (t17.py), with a third clone between: one release, one number, check green.
- C1 (trace1, trace1b, tr1w, tr1x; 8 tests green), C2 (p1, p1b, l_fork), C3 (l4a, l4c; l4b, another clone starts first, repeats DEC-2: a wrong word), C4 (b2, p5b), C5 (rel: DEC-2 and DEC-3), C7 (L3p).
- A failed release push (h5), a mint of two titles with a mint in between (h3), an adoption of 3, 5 and a loose file with floor 3 in flight (h6), a table keyed by its text and names over a clear (t22 rows_, names).
- The way back as printed: rewound remote; two purges in a row; two purges of two Ledgers, both undone; a clear; after a publication (t21.py).
  Not good: a purge made in Local mode, then a remote (pub_back2): the printed plan ends `if origin is a fork … setup converge`, not in the head; numbers are safe, the floor is published.
- Remote refuses floors; kill after the publishing push; floors and witnesses of two repositories in both orders; two publications at once.
## Faults planted in the code of 2f9096d7 (faults/plant2.out): 8 faults, 13 trials; found 11. Not found: `shallow_and_deleted` with the shallow guard off, `row_of_a_held_key` with places not compared (its adoption meets another refusal first).

# Third round: d27e1f84, then ce286e18, then the tip 7c3c0381 (three lines in clear.py)
- My six files of red tests: 30 passed on d27e1f84; test_ledger_release_in_use.py, with N6 and N7 as the stated limit: 4 passed on ce286e18.
- By hand on ce286e18 (x/out4): the release in 18 orders (t20 h1-h5, t31 n8, adopt_kept, also_kept, json_kept, t26, t17 k1 k3 k4 k5, t23 h6), C3 in 12 (t23 m1-m4, race; t22 bad, refused, moved, rows_, names; t24; t21 pub_back, pub_back2), C1, C2, the ways back: right.
- N2 against the remote (on d27e1f84, x/out3): S given back by id: DEC-2 kept; S pruned there, or protocol 0, which gives no id: E-RESOLVE-SHALLOW, exit 2, nothing given, and a clone that holds S validates; S a blob: the same refusal;
  S a commit that is no Ledger: DEC-2 released (N6, the limit); the fetch cut: refused, right at the next run.
  Left: where no clone holds S any more, that draft can never be validated, and the refusal names no way out (draft it again under a new Provisional id).
## The three lines of clear.py (7c3c0381; t40.py, t41.py)
A clear records what a grant counts from, by the same reader (`Floor.in_force`), so never less. Seen: Horizon before the purge's commit: 5 (floor 3, then 4 and 5 given), next DEC-6; at it, and after it: the freed 3 is left out, 2 recorded, next DEC-3;
two purges, the first freed, the second by a clone whose mark (3) stood above the head (2): its line says 3, recorded 3, next DEC-4, with a clear and without; a mark above a rewound Ledger and no purge: 3, next DEC-4;
two prefixes, the Horizon between their purges: 5 and 1, next DEC-6 and NOT-2. No number that is held is left out. Not tried: a Registry whose prefix changed between the two; a reinstall whose configuration drops the Horizon.

# VERDICT on 7c3c0381 (epic/numbers--ledger-build, text at abc71a7e): ACCEPTED, with the limits of ADR-2.4. C3 stays.
Search on ce286e18: 87 cases, 6 interleavings, 7 walks, 29 killed engines (20 of 294 kill points). On 7c3c0381, seed 100: 21 interleavings, 14 walks and more, none broken.

| Case broken | What happened | What it is |
|---|---|---|
| replaced_then_deleted (R6) | mark on one history at 3, view on another at 4, ref deleted, `y`: the mark put back, DEC-4 again | limit: "A mark and a view on two histories, the Ledger then deleted … What the other history gave is given again" |
| validated_after_a_reset_released_its_number (R5) | two drafts had DEC-1 on two histories; the reset released it; each has a new number, 2 and 3 | right: "A number that the Ledger released is no draft's" (ADR-2.2). The harness calls DEC-1 then DEC-2 two numbers |
| stale_citation_of_two (R5) | `tessr fix`, which fetches nothing, in a clone whose view holds one `map` line: the Citation goes to DEC-1, silent | the case is that of "A Citation of a draft that stands on another branch" (ADR-2.4), but the sentence names `tessr sync --plan` alone, and here both numbers were given: `tessr fix` on an old view is NOT stated. Finding F1 |
| two_local_publish (K) | "its ledger was deleted by: setup converge": the clone's own ref goes once the remote holds the Ledger | the harness: it is the contract ("A Ledger that was published waits no more"); repaired (5224eb98), run again: held |
| draft_of_a_held_key (W) | another clone took the row's key; `draft stop`: E-DRAFT-FINDINGS, `next: tessr check`: 0 findings, for ever | NOT stated. Finding F2, on main too, the same printed line `next: tessr check`; `tessr system fetch` leads out |
| purge_by_mistake_while_minting (W) | b minted while dec was withdrawn on main; once declared again its mint: E-MINT-REGISTRY, `next: git push origin main && …`, rejected | NOT stated, NEW: held on main be154a71, whose mint does not move origin/main. Finding F3 (t50.py); `tessr system fetch` leads out |

Second seed whole, on 7c3c0381 (seed 100): 21 interleavings, 20 walks, 48 killed engines (39 of 294 points): 89 trials, 0 broken. R3 is not put to the test by these three parts: only by the 12 to 14 cases and by hand.
Not tried: 235 of 294 kill points or more; the 87 cases on 7c3c0381 itself (they ran on ce286e18; three lines of clear.py differ); a hosted remote; a prefix changed between two purges; a reinstall that drops the Horizon;
partial and shallow clones for the fetch of a deleted head; faults for `reused`, for the shallow guard (planted, not seen) and for `row_of_a_held_key` (planted, not seen).

# The JOIN: aa6bf284 against 977a3b90
**ACCEPTED: the join gives no number twice, and loses no promise, that 977a3b90 held.** One defect older than the join is found on the way (J1), with its repair.
## J1. Old, on 977a3b90 too: a replace ref hides a landed number from a GRANT, and it is given twice
`converge.stated_at` reads the Default branch's tree by the plain git. DEC-2 landed, the Ledger rewound to 1; in a clone `git replace <tip of main> <the commit before>` (or of its tree): `tessr mint` -> DEC-2, exit 0; an adoption too
(x/t60.py r1, r1a, r1t). `git = git.history()` in `stated_at` closes the three (scratch copy). Red: tests/registries/test_ledger_landed_replaced.py, epic/numbers--join-judge ad0d132c, 4 failed on aa6bf284, 4 passed with that line.
Not fooled: a removed number (r2), the mark (r4), the proof of a release (r5).
J2, old in the code, far-fetched: a replace ref on the Ledger's own head (r6): a mint pushes a child counted from the older head; it is refused at the read-back, but the remote's counter fell from 3 to 2 and rows are lost. The Ledger's readers (`read_head`) too belong on `history()`.
## J3. An adoption refused for a full disk after its first push keeps a number that a floor holds (t60.py e5, e5r); same rows on 977a3b90
Floor 3 in flight, the mark unwritable at the read-back: E-ENGINE-EXHAUSTED, no number named; once there is room, `adopt`: `nothing to adopt`, l1.md is DEC-3, another document's, `check` green.
ADR-2.4 states it for "an adoption killed between its push and that release"; add "or refused for a full disk". There too, DEC-4, given in the same commit and good, is not named, though AC-draft-fd2ea1-5 promises each number.
## Right, by hand
- Mark unwritable (ENOSPC) at the first push, at the release, at a third push: a validation of two drafts with and without a third clone between, with a new engine (e1, e1t, e1r, e12, e12t, e13): DEC-3 released, one number a draft, once there is room.
  Mints (e2, e2r, e22): no number told twice; the numbers of the refused run are gaps. A rewind after a number was told with its mark unwritten: refused, same engine and new (e4, e4n).
  Publication from Local mode: the mark unwritable, then the Ledger deleted: refused; a floor: published, next DEC-3 (pub6, pub7).
- Default branch renamed, the old one kept or gone: purge and clear refused E-CONFIG-SOURCE, nothing deleted; after `set-head` the purge runs, its floor holds, an idle clone gets DEC-4 (d1, d2, d3). In d2 my script confirmed the clear with a wrong name: a clear that lands there is not tried.
- Old and on both: after a rename that keeps the old branch, a mint asks nothing of the remote's HEAD, so a number landed on the new branch alone does not stop it after a rewind (d4). ADR-2.4 does not say it.
- A clear that lands after the rename, undone by the older head: next DEC-4 (d5).
## Search on aa6bf284
87 cases: 5 broken, all among the six known (two_local_publish was the harness's, repaired). Seed 201: 21 interleavings, 20 walks, 42 killed engines; seed 302: 15, 14, 41. 2 walks broken, 201:207 and 201:218, both W and the harness's own: `check` and
`adopt --plan` name a duplicate that a person made (one key in two rows, one number in two files) and must change; both the same on 977a3b90.
## The rule on replace refs, 98a4b464: holds (x/out6, built from it)
r1, r1a, r1t: refused; r6: DEC-4, no row lost; a purge whose declaration is hidden: E-PURGE-DECLARED (p1); an index filled by aa6bf284 under the replace ref, then this build: refused (c1, c2); HEAD replaced: git status shows a change, `check` none, `check --tree staged` none,
and a commit made there is whole and green in a fresh clone (hd). Every git of src/tessr starts in foundation/gitio.py (the only other process started is the engine, doors/client.py); no reader of ours opens refs/replace or packs; the editors start none.
Read, not run: a user's pre-push hook inherits the variable; ci/action.sh starts its own git, for fetch, ls-remote and set-head alone.
## J4. info/grafts is not covered, and gives a number twice; on 977a3b90 too
g2: DEC-2 landed and was removed, the Ledger rewound; `.git/info/grafts` names main's tip: mint -> DEC-2. g1: a graft puts the rewound Ledger head after the lost one: the first mint is refused, the second gives DEC-2. A start is refused (g3).
`"GIT_GRAFT_FILE": os.devnull` beside the other variable closes both (scratch copy, git 2.43.0, Linux; Windows not tried). Red: epic/numbers--join-judge cb53c957. Shallow (s2) is the stated limit.
