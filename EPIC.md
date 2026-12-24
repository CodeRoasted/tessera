Status: done

# Epic: the numbers

**Goal.** A number is never given to a second document, nothing in use is ever deleted, and the plan that an owner approves shows everything that it does.

This file is the state on 2026-12-24. How it came to it, with every finding and refusal, is in `HISTORY.md`; the judges' reports and their scripts are in `judges/`.

## For the owner, on one page

**What a user gains**

- **A number names one document, for good.** A ledger no longer starts because a clone sees none: a person says so. A number that reached main, or that a purge or a clear recorded, is given to nothing else. Before, a ledger that was lost, moved back or deleted could give the same number again, with no error.
- **Nothing in use is deleted by a purge or a clear** run in a clone that is behind, or after the team renamed its default branch. The plan lists what goes, and the line that brings a ledger back holds the right counter. One window is left, and the guide says so: a configuration that lands while git pushes the deletion (piece 1b).
- **A full disk or a kill loses no draft.** In every stop tried, the text was whole in one of its two files, and running the same command again finishes the work.
- **A sync says what the merge will say.** It writes the lines that the landing needs, and refuses before a number is spent, not after. One case is still silent: a section renamed in one commit and its file in another; the merge is then refused.

**What was proved**

- Everything together, on the first batch of the other epics (`epic/numbers--train-disk`): run 51497547852 on `e27cb4a8`: **11574 passed, 1 failed, 26 skipped, 2 xfailed**; the one is the test of `AGENTS.md`, red until the Founder's yes.
- Each piece was judged by someone who wrote none of it, and most were refused at least once. The ledger contract had two judges, who refused three builds; every defect that they found is repaired and held by a test, or stated as a limit in ADR-2.4.
- A search ran the real `tessr` in hundreds of histories with several clones, lost ledgers and killed engines. On the last builds it found no way to give a number twice that the contract does not state.
- The 80 older tests that the ledger contract turned red were read one by one against it, by testers who did not build it. For most of them, a fault put in the code was seen to turn the changed test red.

**What was not proved**

- No hosted remote, no Windows, no macOS: every trial ran on Linux against a local bare repository.
- Kills and full disks were tried at a sample of the steps, not at each of them.
- The search ran before the join with the first batch, not on it.

**The first open risk: `tessr ledger reset`.** It judges by what the clone last fetched. In a clone that did not fetch since the team changed a prefix and moved its files, it releases numbers in use, for good, with exit 0. The plan lists them, and nothing else warns. **Until piece 6b lands: run `tessr system fetch` before every reset, and read each number that the plan releases.** 6b has its contract and 35 tests, and no code: it is the first thing to take up.

**What the owner decides:** the four changes to rulings and `AGENTS.md`, below under "Questions for the owner".

## Landing order

1. The first batch, `claudia/dev7-train` (it holds piece 1a). Not ours.
2. **Pieces 5, 6 and 4**, after the Founder's yes: `epic/numbers--train`, `79fdeb7e`, which is `epic/numbers--join-sync` `a0cadd67` with the first batch taken in.
3. **Piece 3, full disk:** `epic/numbers--train-disk`, `e27cb4a8`, which holds 2 as well.

Each is a plain merge of the one before. After each merge, run `tessr check`: `src/tessr/manual/words.md` and `docs/lexicon.md` merge by union, so git can keep a row twice with no conflict. The pull requests of `--ready-4`, `--ready-5` and `--ready-6` are replaced by 2: close them by hand. `--ready-5` alone lacks the repair of the replace refs, with which a number is given twice.

| Piece | State | Where |
|---|---|---|
| 1a. Nine repairs of what deletes or loses | pull request, in the first batch | `epic/numbers--ready-1a` `69987c49` |
| 5. The ledger contract | ready, waits for the Founder | in 2 |
| 6. The rest of the audits | ready | in 2 |
| 4. A sync finds every sentence it must fix | ready | in 2 |
| 3. A granted draft survives a full disk | ready | in 3 |
| 6b. A reset judges by where each document stands today | **handed off, severe, take it first**: contract, 35 tests, no code; `HANDOFF.md` on its branch | `epic/numbers--reset`, `--reset-tests` |
| 1b. A purge or a clear against a landing during its push | handed off: contract only; build it on the ledger contract | `epic/numbers--race` `e9912502` |
| 6c. A ref that holds another registry's ledger | handed off: judged, refused, contract rewritten; `HANDOFF.md` says why one revert must be reverted | `epic/numbers--wrong-ref` `6e484d2e` |
| Withdrawn names (findings 6 and 26) | handed off: red tests, no repair | `epic/numbers--withdrawn-names` `d82ab45e` |
| A remote with two addresses | handed off, not begun; below | |
| 2. Three repairs of what falsifies | closed: landed or chosen elsewhere | |
| 7. The guide and the refusals; 8. Search further | not started, by the Founder's order | |

## Questions for the owner

1. **RUL-153, item 5, must change with the ledger contract.** A number can now be released by the act that gave it by mistake, not by a reset alone, and a draft must then not take it back.
   - Old: "or, for a file drafted for adoption, its path or row."
   - New: "or, for a file drafted for adoption, its path or row, unless the Ledger released that number."
   - **Recommendation: yes.** Without it the ruling tells a validation to give a released number again. This epic touched nothing in `docs/rulings.md`; the "old" sentence is the one of `heph/ledger-trust`, which main does not have yet (see `## Ready`, piece 5). The code is built as the new sentence says.

2. **RUL-193, item 4, needs an exception with the ledger contract.** Of several numbers given together, only those that a purge or a clear already recorded are taken back; the others stay with their documents. So a batch hit by that rare race may read 8, 9 and 7.
   - Old: "**Batch mint:** `tessr mint <registry> "<title>" --also "<title>"…` grants several numbers in one Registry, in the order typed, whole or not at all."
   - New: the same, then: "Where a purge or a clear, found once the numbers are given, already recorded some of them, those titles alone take later numbers, and the others keep theirs."
   - **Recommendation: yes.** The other way is to release the whole batch and give it again, and releasing honest numbers is what the judges refused. The code is built as the new sentence says.

3. **Two rulings are already changed in the branch**, by `heph/ledger-trust`, which this epic took over: RUL-11 (Local mode works once its owner has answered `y`) and RUL-153, item 5 (a recorded draft keeps its number by its title). Both sentences are quoted under piece 5 below. **Recommendation: yes**; the code is built so.
4. **`AGENTS.md`**: `the_committed_agent_files…` is red until the Founder's yes, then `tessr setup agents` writes the files.

## Ready

**The third landing, piece 3 with everything before it.** Branch `epic/numbers--train-disk`, commit `e27cb4a8`. Whole suite: run 51497547852 on `e27cb4a8`: **11574 passed, 1 failed, 26 skipped, 2 xfailed**; the one is the test of `AGENTS.md`, red until the Founder's yes. `tessr check`: provisional ids only (628). Judge: accepted, on the pieces and on this join (`judges/piece-3.md`, five parts).

For the pull request:

1. The text of a draft is whole in its draft file or in its final file, whatever stops the run: a full disk, an I/O error, a kill. Before, a write that failed could leave the document cut or empty.
2. Drafts are deleted last. Running the same command again finishes the work, with the same numbers.
3. A mint whose file cannot be written says which number was given, and what to write by hand.
4. When the clone cannot write down the last number that it saw, the command says so, and the next one gives no number twice.
5. A draft whose title was edited after a stop stays with its number; where Tessera cannot tell it from a second document, it refuses, keeps both files and prints a way out for each case.
6. A disk that is full before the engine starts is said in less than a second. Before: fifteen seconds, and no word of the disk.
7. A read answers even when its cache cannot be written.
8. It rests on `kleio/whole-writes`, which is in the first batch. No git process more, but one in a `sync` that grants beside drafts already recorded.
9. **Left for later:** two documents drafted under one provisional id, with a third that cites one of them, and a kill between two deletions: the next run is refused, no text is lost. The printed `git add` can name a file that the user is editing.
10. **Not proved:** Windows, macOS, a quota, every step of a run.

**The second landing on the first batch.** `epic/numbers--train` `79fdeb7e`. Whole suite on `628c51a2`, run 51493891157: 11315 passed, 5 failed: `AGENTS.md`, and four tests changed since in test files alone; the run above holds them. **For the owner's side:** AC-298, a text of the first batch, now names a ledger that waits for a person's word. Seven breaks were found that git does not show: four reads of oddly named refs, `check` content where a commit is refused, two rows kept twice in `words.md`; all repaired, listed in `HISTORY.md` ("Joins").

**The second join: pieces 5, 6 and 4 together.** Branch `epic/numbers--join-sync`, commit `a0cadd67`, on piece 1a and main `be154a71`. Whole suite on GitHub, run 51488827424, on `039a77a9`: **10378 passed, 1 failed (`AGENTS.md`), 26 skipped, 2 xfailed**; the tip adds three test files only, 16 passed here. `tessr check`: provisional ids only (295). Judges: each piece accepted; the ledger contract's first judge accepted the join of everything (`judges/ledger-first-judge.md`, last part). **Before it: `claudia/dev7-train`, which holds 1a; the join with that is `epic/numbers--train`. Before it lands: the Founder's yes on `AGENTS.md` and on the rulings listed under piece 5.**

For the pull request: the lines of pieces 5, 6 and 4 below, and these, which none of the three has:

1. **No git that Tessera starts reads a replace ref any more** (`git replace`). Before, one could hide a number that landed: a mint gave DOC-5 twice, and `tessr ledger purge adr --plan` planned to delete a live ledger. The user guide already promised it.
2. One line in `foundation/gitio.py`, which is not this epic's file; no git process more.
3. For users: when `HEAD` itself is replaced, `git status` and `tessr` may differ; a user's own pre-push hook, started by Tessera's push, inherits the setting.
4. **Stated limits, old:** a non-empty `.git/info/grafts` with a rewound ledger can still have a number given again; so can a default branch renamed on the remote while the old one is kept. ADR-2.4 has both, with the way out.
5. This branch holds the commits of `--ready-5` and `--ready-6`, and of piece 4 the same files as `--ready-4` under other commits (`d93643b4`): GitHub will not close that pull request by itself; close it by hand, never merge it after this one. `--ready-5` alone lacks point 1.

**4. A sync finds every sentence that it must fix (findings 2, 19, 20).** Branch `epic/numbers--ready-4`, commit `69f9d2fe`: three commits on main `be154a71`. Its tree is, file for file, that of `epic/numbers--sync-landing` `d93643b4`, on which the whole suite ran on GitHub, run 51482563678: **9811 passed, 0 failed, 26 skipped, 2 xfailed**. `tessr check`: 0 findings. Judge: accepted (`judges/piece-4.md`), with the last small commit that he chose. **It needs no other piece**, but conflicts with pieces 5 and 6 (`engine/service.py`, UGD-20, `tests/support/landed.py`): `epic/numbers--join-sync` holds that join.

For the pull request:

1. A `sync` no longer confirms a sentence that nobody proved, on a line it had just rewritten itself.
2. Everything a `sync` can refuse for the landing is judged before a number is given, not after.
3. The plan of a `sync` lists exactly the lines that the act writes, declared names included.
4. A section renamed in a commit and edited since in the working tree gets the line that its merge needs. Before, `sync` was content and the merge was refused.
5. An uncommitted edit of the citing file no longer stops `sync` with a git error, nor hides a line.
6. Adopting a document numbered by a date and hour ends at once. Before, the engine counted every number below it and was given up as lost.
7. A line of the Moves file keeps a draft's own id, never a number that is not given yet.
8. Cost, on 7,200 citations: nothing to do, `check` 25 git processes for 25, `sync` 111 for 113. With 155 rewrites, `sync --plan` 409 for 77, and 5.3 s for 2.6 s.
9. **Left for later:** a section renamed in one commit and its file in another: `sync` says that nothing more is needed, and the merge is refused (red test `b68c6a33`). After a purge of a number written as a date and hour, `tessr setup horizon` and `ledger reset --unknown released` fail for want of memory.
10. **Not proved:** Windows, macOS, a hosted remote, a kill in the middle of these acts.

**5. The ledger contract, first piece of the release after 1a.** Branch `epic/numbers--ready-5`, commit `977a3b90`: three commits on piece 1a (`69987c49`) and main `be154a71`. Its tree is, file for file, that of `epic/numbers--ready-ledger` `de405b29`, on which the whole suite ran on GitHub, run 51469446493: **10238 passed, 1 failed, 26 skipped, 2 xfailed**. The one is `the_committed_agent_files…` (`AGENTS.md`), red until the Founder's yes. `tessr check`: provisional ids only (262). Judges: two, both accepted the code (`judges/ledger-first-judge.md`, `judges/ledger-second-judge.md`). **Before it: 1a. Before it lands, the Founder's yes on three things: `AGENTS.md`, and the rulings below.**

**Rulings that this branch changes in `docs/rulings.md`.** Both edits came with `heph/ledger-trust` (`ae6a6f1e`, `9a2b3d4f`); this epic wrote none. They are for the Founder to read in the pull request:
- RUL-11: Local mode works "once its owner has answered `y` to the one question that starts its numbers", where main says "from the first command".
- RUL-153, item 5: main says "A pair already recorded keeps its number, so a draft is granted once whichever clone syncs it." The branch says that a recorded draft keeps its number if it has, or had, the title it was granted under, or, for an adoption, its path or row.
- Not in the branch, and asked under "Questions for the owner": a further clause in RUL-153, item 5, and an exception in RUL-193, item 4.

For the pull request:

1. A registry's numbers start only on a person's word, at a terminal or by `--new-ledger`; a missing ledger is never quietly begun again at 1.
2. A number that has landed on main, or that a purge or a clear recorded, is given to no other document, whatever the ledger says.
3. When a purge or a clear passes a mint on its way, the numbers it recorded are taken back and the next ones given; the rest stay with their documents.
4. A draft keeps its number by its title, not by its id alone: another document under the same id gets a new one.
5. A ledger deleted by mistake is put back from what a clone still holds, after a question that says what will come back.
6. A ledger published from Local mode takes account of the floors and records of the remote.
7. Proof: two judges refused three builds; twelve defects were repaired, each with a test. Search on the repaired code: 218 trials, 6 broken, none an unstated way to give a number twice. The 80 older tests that the contract turned red were read one by one by testers who did not build it.
8. Cost in git processes, main / new: check 46 / 46, mint 33 / 30, sync 118 / 121, adopt 39 / 34, `adopt --plan` 16 / 29.
9. **For the release notes:** every new registry now asks a question; an agent without a terminal cannot start one. After the upgrade, a stray number that landed and was deleted long ago stops every mint and adoption until the printed way out lands.
10. **Not proved:** a hosted remote, Windows, macOS, 255 of 294 points where a run can be killed. The stated limits are in ADR-2.4; the open points of both judges are under "Follow-ups".

**6. The rest of the audits.** Branch `epic/numbers--ready-6`, commit `921ad707`, on piece 1a (`69987c49`) and main `be154a71`. Whole suite on GitHub, run 51468929479: 9961 passed, 0 failed, 26 skipped, 2 xfailed. `tessr check`: provisional ids only. Judge: accepted (`judges/piece-6.md`), one follow-up. **Before it: 1a.** With the ledger contract: conflicts in `citations/check.py` and the criteria; read "Merging piece 6 with `heph/ledger-trust`" below, for what git does not show. (Its first commit's message says four new criteria: there are three.)

For the pull request:

1. When a team renamed its default branch and kept the old one, a purge, a clear or a reset no longer works from the old one: it asks the remote. Before, a purge or a clear deleted the live ledger.
2. A registry's key stays with its kind, even once every entry is retired: `DEC-1` never comes to name something else. **A changed promise**, confirmed by the owner.
3. `A by B` followed by `B by A`, and longer circles, are refused where they are typed, with a way out. **A changed promise**: the command accepted it, and `check` refused the result.
4. A retirement of a number that this clone has not fetched yet is no longer called "never allocated"; one fetch settles it.
5. The plans of a sync, of a horizon and of a name's retirement refuse or list exactly what the command then does.
6. A git replace ref no longer reads as a cut in the history.
7. The sixteen questions of group A, on resets, purges and retirements, are answered in the records; most have a test.
8. Cost: `sync` 148 git processes for 142; `check` and `mint` unchanged; `tessr setup horizon --plan` runs a whole check (14.6 s for 0.6 s on this repository).
9. **Left for later:** after a rare reset that voids every name of a project, every mint is refused until two printed steps are followed (main mints there). And a reset still judges documents by the clone's last fetch: piece 6b, handed off, to be taken first.
10. **Not proved:** a hosted remote, Windows, macOS. A default branch renamed on the remote during the push itself is not seen; the record says so.

**1a. Nine repairs of what deletes or loses.** Branch `epic/numbers--ready-1a`, commit `69987c49`, on main `be154a71`. Whole suite on GitHub, run 51453737298: 9862 passed, 0 failed, 26 skipped, 2 xfailed. `tessr check`: 19 findings, all provisional ids of its two drafted criteria's citations. Judge: accepted (his report is summed up under Verdicts; he wrote none of it). Before it: nothing. With the ledger contract: seven files conflict (`recovery/reset.py`, `registries/converge.py`, `ledger.py`, `names.py`, ADR-34, the criteria, UGD-20). Whichever lands second is merged by us, and its suite runs again.

For the pull request:

1. A clear and a purge no longer delete a ledger that the default branch still declares, when they run in a clone that did not fetch.
2. A clear records the greatest number this clone saw, so a reinstall gives none of them again.
3. The plan of a clear names every retired entry and name that a reinstall cannot bring back.
4. A retired name stays retired when its file moves or its column is renamed.
5. Drafts count against a registry's limit before a number is granted, and a mint whose row nobody could read is refused before the grant.
6. A purge and a clear print the whole command that brings a ledger back, with the right counter. From a remote that had been rewound, following today's line can give a number twice.
7. That command releases nothing where the old ledger stands whole; before, it took the number of a document whose file name states none.
8. In Local mode, a configuration that lands during a clear or a purge keeps its ledger.
9. **Not repaired, and said in the guide:** with a remote, a configuration that lands while git pushes the deletion (the team's `pre-push` hook runs then) still loses its ledger; the guide says how to see it and how to bring it back. And a way back printed before a later purge can hold too low a counter: the guide says which one to write.
10. **Not proved:** a hosted remote, Windows, macOS. Any landing on main, even an unrelated one, now voids the plan of a clear or a purge (accepted by the owner).

## Follow-ups

- Full disk, low (its judge's trial alone): a file that writes another scope before this clone's own Provisional id (`other::DEC-draft-<this clone>-1`) keeps a stopped validation refused `E-DRAFT-FINDINGS` until the text is removed. In `drafts.settled`: rewrite no id after `::` but after the repository's own scope.
- **The way out of `E-ALLOC-LANDED` goes round in a circle on a drafting branch** (run through the CLI on `ebd0d9ab`, 03:02 UTC; asked by the owner's side). The case: `NOTE-5-x.md` landed on main by hand, renamed `NOTE-5-y.md` on a branch that drafts, edited, its adoption drafted.
  - Printed: `if it is a record written by hand, claim it: tessr adopt docs/notes --plan`. Followed: the adoption is only drafted, and was already; `tessr draft stop` prints the same refusal again.
  - Adopting on main and coming back is not enough: the validation is then refused `E-DRAFT-FINDINGS`, the file having been moved and edited.
  - **The line that works** (run, exit 0): `git switch main && tessr adopt docs/notes/NOTE-5-x.md && git switch work && tessr relink NOTE-5 docs/notes/NOTE-5-y.md && tessr draft stop --plan`; then `tessr draft stop`: NOTE-5 is bound to the renamed file, `check` 0 findings. It needs main up to date, a clean tree and no commit hook; one `draft` line stays in `.tessera/moves`.
  - To do: in a tree that drafts, print that line in place of `tessr adopt <path> --plan`. Nobody has built it.
- Full disk with the ledger contract: numbers that a purge had recorded, told "not yours" to a mint while the mark could not be written, are not released afterwards: they stay `active` and `status` lists them as pending. They are given to nobody else. After a validation they are released at the next run.
- **`info/grafts` can still make a mint give a number again**, with the Ledger rewound (old; red test `cb53c957`, `epic/numbers--join-judge`; ADR-2.4 states it). The judge's line, `GIT_GRAFT_FILE` set to `os.devnull` in `foundation/gitio.py`, closes it but makes `git rev-parse --git-path info/grafts` answer `/dev/null`, so that three readers lose the file and the refusals with it, and git prints a hint that our refusals would quote. A way seen, not built: the path `/dev/null/none`, and the variable left out of the calls that ask `--git-path`.
- An adoption refused for a full disk after its first push does not name the good numbers of the same commit (AC-draft-fd2ea1-5 promises each).
- Where pieces 3 and 5 meet (seen by the joiner): two documents drafted under one Provisional id, a third draft that cites one of them, and a validation killed between the deletion of the two: the next run is refused `E-SYNC-CONFLICT` instead of finishing. No text is lost: the draft and its final file both stand.
- Sync, open faults for which its judge did not refuse the piece (`judges/piece-4.md`; only of C4 does he say that main does no better):
  - C2, medium, silent: a section renamed in one commit and its file in another: `sync` says that nothing more is needed, and the merge is `E-CITE-IDENTITY`. Red test `b68c6a33`, `epic/numbers--sync-landing-judge`;
  - C5, medium, rare: after a purge of a number written as a date and hour, the printed `tessr setup horizon`, and `ledger reset --unknown released`, walk a list of 2e11 numbers: under a 2.5 GB limit, `E-ENGINE-INTERNAL`; without a limit, not tried, probably all the memory;
  - C3 and C4, low: loud or without effect on the landing. C4 has a red test in the same commit.
- Sync's cost. With many citations to rewrite, `sync --plan` takes twice the time (155 rewrites: 409 git processes for 77, 5.3 s for 2.6 s).
- Full disk, three small ones (`judges/piece-3.md`): a final file that the user moved into a subfolder after a stop is written again by `sync`; the finishing run's `git add` can name a file the user is editing, if it holds one of the numbers; it can leave one out when the user committed between the runs.
- Ledger contract, from its first judge: `tessr fix` on a view not fetched rewrites a citation of an id that two documents had, in silence (ADR-2.4 names `sync` alone); a number minted while its registry was withdrawn on main is refused with a push that is rejected, where main accepts it (`tessr system fetch` leads out).
- **For the release notes of the ledger contract:** after the upgrade, a stray number that landed above the counter and was deleted long ago stops every mint and adoption; `check` and `init` say nothing before. The printed way out works, but it has to land.
- Ledger contract, left open by its second judge, none a number given twice but the third, which main has too:
  - a badly named file of a registry that waits for its Ledger also stops `adopt` and `sync` in the other registries (`mint` goes on); tested by nothing;
  - a title freed by a `relink` is refused until `tessr sync` records it, and the message does not say so;
  - a High-water mark that cannot be written: a read answers and says nothing, and after a rewind DEC-2 is given again (piece 3 repairs the writes that follow a grant).
- **Piece 6, item 4, a regression that its judge lets wait** (run): the same name adopted as WORD-1 from two files on two histories, joined by a reset, and no other name bound: every mint of the repository is refused `E-CONVERGE-REMOVED`; main mints. No number is lost, and the printed lines lead out in two steps. Repair: the reset's epoch records that it is the Global registry's. Recipe: the judge's report, copied to `judges/piece-6.md` on this branch.
- Ledger contract: AC-386 says that `setup converge --plan` prints `would adopt NOTE-1` and `NOTE-2`; ADR-26.2.24.9, the code and the test have `would adopt 2 in notes`: amend the criterion. ADR-10.2 still speaks of "a row of another term minted under the same key", which ADR-2.2 now refuses.
- For `epic/check` (`citations/identity.py`, `_paired`): one `section` line into another entry is followed without comparing its title with the one standing there, against ADR-6.2, so `sync` can rewrite a citation to a section that now means something else, and `check` is green. Read in the code, not tried.
- From the judge of piece 4, all on main too, none a number given twice:
  - a section renamed in one commit and its file in another: `sync` and `check` are green on the branch, and the merge is refused `E-CITE-IDENTITY` (silent; seeds 1020, 2076 of `tests/support/sync_histories.py`);
  - `sync` rewrites an old address in the title of a section whose body has an uncommitted edit, then `check` refuses its citations (`fix confirm` clears it);
  - an address inside code, in a section's title, is replaced in the line but not in the file;
  - far numbers: `tessr setup horizon` after a purge at `202612231507`, and `ledger reset … --unknown released`, run out of memory; `ledger purge` prints that first command itself.
- **Ledger contract, three printed instructions that lead nowhere**; no number is given twice (points 8, 9 and 11 of the list above; 8 run by the judge: `tessr check`, then `tessr sync`, in a loop until `tessr system fetch`). `next: tessr system fetch && tessr check` for 8; a merge that is not `--ff-only` on a branch with commits of its own for 9; the rename for 11.
- **1b must also cure this:** the way back that a purge or a clear prints holds the counter of its day. After a later purge or clear of the same prefix, an older line gives a number twice (run by the judge of 1a). Stated in the guide; the cure is a reset that reads the floor and the witness itself.
- Two clears with a Horizon move between them: `merged_counters` takes the freed counter again, so numbers are skipped, none given twice (read, not run; older than this work).
- `tessr retire --name` as a draft, without `--plan`, still judges by the clone's last fetch. Recommendation: read the remote, as `retire <id>` does; it needs a line of contract first.
- `rev-list` in `registries/converge.py` (near lines 870 and 910) lacks `--no-replace-objects`: a replace ref could hide the evidence of a grant. Read, not run.
- A far number (`202612231507`): `ledger reset --unknown released` and a purge floor in `citations/horizon.py` still walk every number, and should hang (read in the code, not run). Needs a design decision.

- Findings 6 and 26 of the first report (withdrawn names, `tests/registries/test_names_withdrawn.py` 3 tests, `tests/citations/test_naming_successor.py` 1): their red tests leave piece 1 and get a piece of their own.
- Any landing, even an unrelated one, voids the plan of a clear or a purge. Kept: safe, and planning again is quick.
- Several clears at once: the loser may be told that its push landed in part, which is false; the refs are right.
- A clone of depth 1 says "nothing to clear" after the removal landed; nothing is lost.

**A defect older than this epic, handed off:**

- **A remote with two addresses, handed off** (not begun: the Founder's order came with it). `remote.origin.pushurl` names the primary and `url` a mirror that is behind.
  - The mint, run by the lead on `3e7e6fca`: `DEC-2` is granted on the primary, the read-back asks the mirror, and the command says `E-ALLOC-REMOTE … was refused`, exit 2. No number was given twice, but `DEC-2` is spent and never told, no file is written, and the next mint of that clone is refused too, until the mirror catches up.
  - The purge, run by the judge of piece 6: it deletes the ledger on the primary and says "nothing landed".
  - Rule accepted by the owner: read the branch, the refs and the answer at the push address; refuse several push addresses; the mint first. It touches the same lines of `allocator.py` as `heph/ledger-trust`: build it after that lands. Trial: a bare primary, `git clone --mirror` of it, a clone of the mirror with `git config remote.origin.pushurl <primary>`, then `tessr mint`.

## Notes for the other epics

- **Merging the ready pieces of `epic/check` with ours** (trial merges, 23:22 UTC; text conflicts only). With 1a: at most the criteria. With the ledger contract: `citations/check.py`, and for `check--ready-hook` also `doors/cli.py` and `engine/service.py`. With piece 6: `check--ready-hook` in `citations/check.py`, `citations/horizon.py` and `engine/service.py`.


- Not ours (owner's answers): the ways for a number to change document found by `epic/adoption`; foreign sections.

- `epic/check`: finding 27 (debt count, `citations/check.py`; AC-391 decides, two red tests in `test_adoption_debt.py`); group A question 8 (`migrations/migrate.py`, AC-126).
- The ledger contract (`contract/ledger-trust-2`): finding 42. It should say that a tree is read "at the storage that tree's configuration declares", and `test_a_folder_moved_before…` should then expect the new question.
