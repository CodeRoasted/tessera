# Last judgement of piece 4, epic/check--hook-build-2 1589a227 (as it goes)
Sources judged: git archives of each commit in trials/verdict9/src-{new,main,joined,train,up}. Oracle: orc.py, mine, written from AC-74 and ADR-8.2 before I read the builder's or the judges' (HEAD judged as a second staged index with the lists that judge the change).
## Earlier cases, run again on 1589a227 (jobs-old, out/o6-*, out/o4-*)
All of verdict6 (hand1-4, journeys, bump) and review4 (c1-c6, d1, d2) as the contract says. Left: E-ENGINE-INTERNAL on a declared, landed, never converged Registry with a debt list (hand4 crash2): main be154a71 does the same (verdict6/hand8m.txt).
## Zoo (zoo.py): 31 old defects in HEAD x main/topic x (another file, a new document, a key): every one left out, but refused configurations, which the contract refuses.
## Differences from the rule
D1 (does not block). An item added that makes .tessera/ignore.toml defective (E-IGNORE-CODE): the hook also prints the findings the list accepted, that the item was not removed for. The commit is refused anyway. Fuzz 105/42, 106/43.
D2 (does not block, older). An item added for a finding that citations.debt accepts: E-DEBT-STALE, next `tessr fix`; followed, E-CITE-UNKNOWN whose next offers "land the item alone", which is where the user began. The other way it offers (fix the finding at its line), or dropping the item, leads out. The full check of main gives the same lines; the hook of main passed the commit.
D3 (older, main the same). E-CITE-IDENTITY of a section that moved, then was retitled: `tessr fix confirm --plan REC-1.1` answers E-CONFIRM-STATE; the other clause, renumber, leads out (t1.py).
D4 (does not block). Editor: under a change of ignore.toml that removes an item, main gave E-IGNORE-STALE in the editor, the build gives none (fuzz 109/57, 113/75, 114/6); the editor also shows a finding of a closed, unchanged file whose cited Entry goes (first run of seed 11/0).
## Search: fuzz9.py. 1589a227 seeds 101-115: 1510 commits, 822 from a green HEAD (381 of them red after), 705 under .tessera/, 119 merges, 252 over accepted findings; 507 compared with be154a71 (full, worktree, two editor calls); 261 with check --tree HEAD --changed. Two differences, both D1. Earlier short seeds 11-15: 251 commits, none.
Joined 4181341a, against the train ecd8f7fe: seeds 201-205, SECS=200.
On the 507 compared, the hook of main missed a finding that the full check gives in 32.
## Hand cases: h9.py, h9b.py, follow.py, t1.py, scr/t/tests/citations/test_j9_released_merge.py (12 clean merges over released ids, all right)
## Faults: faults9.py (all files of the piece), faults9b.py (the likely files alone): out/fault-*.txt, out/fb-*.txt
## Cost: out/cost-*.txt
## Verdict: ACCEPTED. Stopped by the owner's time: faults 10, 13, 15, 20, 29, 31, 35, 38 have no result; those "not caught" in faults9b were run against 1 to 3 files only.
Joined 4181341a: 308 commits (147 from green), no difference; hand1, hand3, hand4, bump, c1, c2, c4 give the outputs of 1589a227.
