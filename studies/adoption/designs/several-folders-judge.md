Verdict: accepted with reserves

# The judge of several folders

Judged at `77716016`, build `65aa92b8bd32`, against main's build `3a7544fe983f`. Load 17 to 30 on 4 cores. Every line below was run,
unless it says "read".

## 1. Why accepted

**No number was given twice once the new places had been read, and no two accepted registries share a path.** What breaks the
promise either stands on main in one folder already, or is the stated limit. Four sentences of the contract are false as written, two
printed `next:` lead nowhere, and six guards have no test. The mark is not released before section 2 is done.

## 2. The reserves: what must change

1. **A number that only excluded files state is free to a mint, and the tool writes that `exclude`.** `keps/x/9-d` and
   `keps/y/9-e` both state 9, with 7 and 8 beside them. `setup detect` proposes to exclude both, `init` accepts, and
   `tessr mint keps "Third" --in keps/x` prints `KEP-9`; `check`: 0 findings. So "a project that adopts with the mark from the start
   keeps it, over every folder" is false, and so is the route of criterion 4 (take one out of `exclude`, then adopt it at its number).
   At a widening too: `exclude = ["net/3-c/**"]` gives `KEP-3` to a new file, and the `read:` line is silent. Main does the same in
   one folder, and doubt 2 says so, but neither the record nor a criterion does. **Repair**: the read raises the counter above a number
   that an excluded file of the tree states, or the plan and the `read:` line name it. At least, state it in 2.1, 2.5 and 2.8.
2. **"It is read once for each change, for every clone" is false (2.8).** A clone that has not fetched the widening writes its old reach over
   the new one: `read: keps now reaches keps/node`. The next mint of the other clone reads again, and so on: one history read
   and one more Ledger commit at each turn. No number was lost by it. Either an older configuration does not replace a reach, or
   the record states it.
3. **A mint on a branch cut before the widening is refused by the hook, with a `next:` that is wrong.** The clone has fetched the widening,
   its branch has not merged it. The mint grants `KEP-4 keps/node/4-b/README.md`; the hook says `E-ENTRY-UNREGISTERED` on it, `next: git
   restore --staged -- … && git commit -m "Change the storage of keps"`. In another state of the counter `check` prints
   `tessr relink KEP-2 <its own file>`; the relink I ran answered `E-RELINK-STATE`. `git merge origin/main` clears it, and nothing says so. After an
   ordinary `registry move` on main, the same steps give 0 findings. Every branch open at the widening meets this.
4. **The `next:` of `E-MINT-FOLDER` for `exclude` can be a dead end.** With `**/3-*/**` and 3 the next number, every folder is refused and each
   refusal says `name another folder`. Criterion 5 uses such a line (`**/7-*/**`). It must name the pattern to remove.
5. **S3 says "both would hold" of a path that `exclude` leaves out.** swift-evolution keeps a second numbering in `proposals/testing`.
   With the mark on the first and `exclude = ["testing/**"]`, declaring the second is refused: `both would hold
   proposals/testing/1111-1.md`. The rule is the contract's, the words are false, and the design's "`exclude` is the remedy" for a second
   numbering below the first fails when that one is to be a Registry too. Say it in the record, and let the `next:` say to drop the mark.
6. **Texts.** 2.8 "in the Ledger commit of the act": the build writes a commit of its own. Criterion 3, second fixture: cannot happen (section 4).
   The refusal of a shallow clone says "the initialisation of the ledger" during a widening. `recorded move KEP-1 keps/node/1-a/README.md ->` the
   same path is printed for each Entry after a widening. `--in .tessera` "lies outside the storage" of a Registry at `.`.
7. **Tests**: the three red ones of section 4 repaired, and one for each survivor of section 5.
8. **Before landing**: `src/tessr/engine/service.py` conflicts with main (`be154a71`), and six files with `heph/ledger-trust`, among them
   `converge.py` and `allocator.py`, where the reach is written. The search of section 3 must run again on the joined tree.

**Defect 1, not counted, but easier to meet with the mark**: (a) the hook of a second branch offers `tessr relink KEP-7 keps/b/7-two/README.md`,
and git reports no conflict at the merge; (b) new: after a stale clone took 3, `check` on the widened Default branch
offers `tessr relink KEP-3 keps/net/3-here/README.md` for a document that stood there before the widening. Criterion 15 has no case (b).

## 3. The counterexample search

| Space | Result |
|---|---|
| Nine random walks of two or three clones, 665 acts: mint in four folders, file by hand, adopt, delete, move, land, widen, change `exclude`, sync, merge late | 0 number granted twice, 0 number that changed document, 0 green check on a duplicate. In the logged walks, each mint of a number that a landed file states came before the widening, from a file landed past the hook (D2, on main) |
| Widening: the stale clone first, then second; a file and a deletion on another branch, merged later | first: it takes 3, which a landed file states: the stated limit. Second: 5, above all. Branch: `E-ADOPT-NUMBER-TAKEN` |
| Widening: drafts pending, a draft moved, then the validation; a Ledger that never granted; a shallow clone | the deleted 3 is recorded first, drafts get 4; 9 recorded, the mint gets 10; refused, `git fetch --unshallow` |
| Two branches, one number, both orders of merge | no conflict; `check` names the second file alone; the number stays with the first |
| Moves: to a folder and another document at the old path; to another number; into `exclude`; two clones to two folders; identical bytes elsewhere | each refused. In the first, `KEP-2` stays with the path, so it names the new document: as on main, and `number-names-document` owns it |
| S3, every pair of 834 storages: templates of up to 3 parts, 3 paths, both `candidates`, an `include` | 695,556 pairs, against each of 6,180 paths of up to 5 characters: **0 accepted that share one**; 36,564 refused, each path shown is held by both |
| S3, 20,000 random pairs of 3 to 6 parts | 0 wrong acceptance found by 40 draws from each side; 498 refused, every path right |
| S3, 6,000 unmarked pairs, main against prototype | 643 refused by main alone; 48 by the prototype alone, each for an `include` path that the other Registry holds, as the design says |

Refused though no file can be an Entry of both: `docs` `{n}-{title}/README.md` beside `docs/1-x` with `"all"`, since `README.md` is never an Entry there.
Accepted though NFC joins them: `{title}` followed by a lone combining accent. Both are corners; neither gives a file two registries at run time.

## 4. The red tests

**New: 66 of 71 passed under load.** The fifth red, the git processes of forty folders, passes alone. The four others are what the builder says:
- 3, second fixture: the mint adopts `DEC-4` and `DEC-7`, then grants 8, on main as well. Its plan refuses `E-MINT-NUMBERING`, so
  **the plan and the act disagree**; on main the plan says `DEC-1`. The criterion must say which one is right.
- 8: rule S21 adds its own defect when `exclude = ["**"]` covers the `include` line. The test asks too much.
- 12: the cause is the test's: with one mint more on each side, in my copy, it passes.
- 15: waits for `binding`.

**Older**: `test_adoption_root_registry.py` and `test_cli_init.py`: 3 failed, 76 passed here; 79 passed on `work/base`. Two are S3's old rule, one the
new action `record-reach`: a rule that the contract changes. `test_layout.py`: the same two tests of the wheel fail here and on `work/base`.
No test was changed since `2fb128bc` (empty diff). I did not run the rest of the builder's 35 older files.

## 5. Planted faults: 12, one at a time, against the files of their criteria

| Caught | |
|---|---|
| a Ledger with no reach is not read; the removed rows are not recorded | 6 tests; 5 |
| numbers that present files state left out of the read | 1: the `E-HISTORY-NUMBER` case alone |
| S3 without letter case; a move followed into the other Registry's file | 1; 1 |

**Seven survive:**
- the reach leaves out `candidates` and `include`;
- a race: the read writes a removed row over a number that another clone was just granted. The worst one: it ends a live Entry;
- a reset that joins two reaches keeps one of them (no test names it: read; the files of `tests/recovery` were not run);
- a draft minted in a folder that `exclude` leaves out;
- S3 reads only numbers as a mint writes them, so `0752-x` is held by nobody;
- the old folder's name not escaped in the moved `exclude` line, `[x]`;
- a file that nobody holds is answered by every Registry around it, and not by the deepest.

## 6. The trials

- **k8s-keps widened**, run again: the plan prints `counter 6386 to 20200309`; with the design's `exclude`, `8 removed numbers recorded, counter 6386 to 6534`,
  then `KEP-6535` and `KEP-6536`; none in the history's numbers. As claimed.
- **mastg, 2026-06-16**, run again: 939 adopted; the second `TEST-0381` refused `E-ADOPT-NUMBER-TAKEN`, no conflict in git, `check` names it alone. As claimed.
- **golang/proposal**, not named by the design: with the mark, 87 of 91 adopted, 4 excluded as duplicates. The dated files of `design/15292/`
  (`2013-12-type-params.md`) are left out, and the next number is 76332. Right.
- **swift-evolution**, not named: the mark is the wrong choice there, and `setup detect` shows it: 30 numbers stated twice by the two folders. See reserve 5.

## 7. Who does not use it

modernisation-platform (45 records), two clones, a build each: 11 commands print the same bytes, and so does every `check`.
60 checks for each build, alternated, the builds then exchanged between the clones. Engine CPU for one check: 0.41 to 0.46 s on main, 0.44 to 0.47 s
on the prototype; clock 2.31 to 2.84 s and 2.43 to 3.01 s. No difference that I can tell from noise.
A first figure of twice the cost came from two trees that differed; it is void. swift-evolution, rfcs of ember and jabref, whose Ledger could not be
created: same bytes for 9 to 12 commands.

## 8. Not covered

The other two trials (ms-terminal, stylecop); the 14 commits of k8s-keps and its count of 64 false findings; an idle machine; a case-insensitive
disk; a race of two readers at the push (planted, not provoked); reset, purge and clear on a marked Registry; `[global]` beside the mark.
Scripts: `S/trials/several-folders-judge/` (`brute.py`, `rand.py`, `plant.py`, `s1.py` to `s17.py`).
