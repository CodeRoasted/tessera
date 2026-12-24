**This is the working file of the epic as it stood at the end, kept as it was written. What is true today is in `EPIC.md`: many defects below are repaired since.**

# Epic: the numbers

**Goal.** A number is never given to a second document, nothing in use is ever deleted, and the plan that an owner approves shows everything that it does.

**Branch:** `epic/numbers`; pieces on `epic/numbers--<piece>`. **Files owned:** `src/tessr/registries/`, `src/tessr/recovery/`, the parts of `engine/service.py` that mint, adopt, retire, draft, sync and converge; ADR-2, 5, 9, 13, 34 and their guides.
**Base:** `origin/main` at `34bdd7d8`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1a. Nine repairs of what deletes or loses | **landing**: a pull request of the owner's side from `epic/numbers--ready-1a`; nothing more is pushed there. It is being joined to the ledger contract, so that the judges read the tree that lands | `epic/numbers--ready-1a` | `69987c49` |
| 1b. The race of a clear or a purge with a landing | contract accepted but for two edits; no tests, no code. **Lands only after the ledger contract:** putting a Ledger back beside its floor gives a number twice on today's code | `epic/numbers--race` | |
| 2. Three repairs of what falsifies | **closed, outside this epic**: two landed (#394); for the foreign sections the owner's judge chose `claudia/foreign-moves`, now a pull request. Ours (`epic/numbers--three-repairs`) is dropped, nothing of it lands | | |
| 3. A granted draft survives a full disk | **accepted by its judge, joined with every other piece** (`judges/piece-3.md`, fourth part, 02:25 UTC); whole suite of that join: 10781 passed, 1 failed, `AGENTS.md`. It lands from the join with the first batch | `epic/numbers--join-disk` | its tip |
| 4. A sync finds every sentence it must fix (findings 2, 19, 20) | **pull request** (a draft); nothing more is pushed there | `epic/numbers--ready-4` | `69f9d2fe` |
| 5. The ledger contract, first piece of the release | **pull request** (a draft until 1a has landed); nothing more is pushed there. The Founder reads the rulings and `AGENTS.md` in the morning | `epic/numbers--ready-5` | `977a3b90` |
| 6. The rest of the audits, and group A of the questions | **pull request** (a draft until 1a has landed); nothing more is pushed there. 6b, the stale reset, stays handed off: first in the morning, for the release | `epic/numbers--ready-6` | `921ad707` |
| 6c. A ref that holds another registry's Ledger | **handed off**: judged, refused (a fresh clone's reset gives WORD-1 twice); its new contract was reviewed and five changes are asked. All is in `HANDOFF.md` on its branch. **Beware:** piece 6 took this code out by one revert, `55005b7b`; after merging piece 6 there, revert that commit, or the code goes in silence | `epic/numbers--wrong-ref` | `6e484d2e` |
| 6b. A reset judges by the remote's branch, and by where each document stands today | **handed off, no code.** Its one rule is accepted, three findings are left on its text; 35 tests, 26 red. All is in `HANDOFF.md` on its branch. Severe: take it first. Piece 6 lands without it: its contract ends at `4c8cb549`, its tests at `8484931c` | `epic/numbers--reset`, `epic/numbers--reset-tests` | |
| 7. The guide and the refusals say the same as the code | after 1 to 6 | | |
| 8. Search further | after 5 | | |

## Findings of the ledger contract's judges: refused as it stands

22:02 UTC. **A mint that pushes first gives again a number that a floor records**, at `e7be3d7d`, and on main `be154a71` too. Run with the real `tessr`:

1. Clone `a` is given DEC-1 and DEC-2 and goes idle; clone `b` is given DEC-3; the Ledger stands again at 2 on the remote.
2. `b` purges `dec`: `floor DEC at 3`. It then follows the line that the purge prints, whose plan ends on `git push origin <head>:refs/tessera/alloc/dec`.
3. In `a`, `tessr mint dec` gives **DEC-3**, exit 0. `b`'s DEC-3 is another document.

The contract says: "A grant counts from the greatest counter on record: the Ledger's own, the floor of its prefix …". Cause, by the judge: `Allocator.mint_first` judges by the floors that this clone has fetched, and its read-back compares with the Default branch alone. A fresh builder has it (`epic/numbers--ledger-build`). The judges go on, to bring every way at once.

22:12 UTC. **One drafted document is given a second number once its landed file was renamed on main**, at `98174fff`; main `be154a71` does it right. With `file_name = "{PREFIX}-{n}-{title}.md"`: a draft is validated as DEC-1 and lands; main renames the file, bytes unchanged; a clone still on the branch validates again: `granted … -> DEC-2`, exit 0, its citations rewritten, and `check` finds nothing after the merge. Against AC-draft-65e3d9-1, "Once is once". Cause, by reading: `_landed_elsewhere` in `registries/mapped.py` does not follow a later move. With the same builder.

22:20 UTC, from the first judge, all with the same builder:

- The first finding holds for **every grant**: a mint, an adoption or a validation that fetched before the purge and pushes after its undo gives DEC-3 again too.
- **A Ledger published from Local mode, then deleted on the remote**, is put back by a plain `tessr mint`, with no question, and DEC-2 is given twice. On main too; against the contract. (Point 1 of the list below, trace 3 of the model.)
- **A floor or a clear's witness written in Local mode is not published**, so the first Ledger on the remote gives DEC-2 again. On main too; stated nowhere. (Trace 4.) We add the sentence and build it: a publication carries them in the same push.
- Closed by the build: the reviewer's purge and clear; two drafts under one id retitled before the first validation; two `draft` lines with one id; the races of a validation over several registries.

22:33 UTC, from the first judge:

- **A released number is given again to both its documents.** Two drafts are given DEC-1 on two histories, a reset joins them and releases DEC-1; each branch validated again prints `granted … -> DEC-1`, exit 0. On main too; against ADR-13.2. With the builder.
- **Confirmed by a run, to be stated as limits in ADR-2.4:** points 2, 3, 4 and 6 of the list below, point 10 for a restored backup, traces 2, 5 and 6 of the model. Not confirmed: point 10 for rebuilt marks, which is refused while the clone's view stands at the lost head.

The texts are on `epic/numbers--ledger-docs`; the builder's questions 1, 3 and 4 are answered there.

23:10 UTC, second round, on the repaired build `2f9096d7`. **Refused again, for two defects of the repair itself**, both new: it releases numbers in use.

- A clone that never held the head that a purge deleted takes that for proof, and releases an honest number (DEC-2) of a draft validated but not landed. No race is needed.
- One validation gives a number that a floor records and an honest one in the same commit; its next commit releases both, though another clone was told the honest one and landed it.

Rule given to the builder: a number is released only on proof that the record holds it for another. Held so far: a run killed at four points between a wrong grant and its release, with a third clone in between; the way back of piece 1a as printed; the bounds on git processes.

23:25 UTC, second round, all with the builder:

- The first defect above was found by both judges, each alone; a fresh clone is enough.
- **Publishing what Local mode recorded** (added in this repair; main has the hole it closes) brought three defects: a clone's own record deleted though the remote does not hold it; a floor left out because of a record that a Horizon had freed, so DEC-1 is given again; a dead end where two histories meet. One simpler rule is asked. **If the next round finds one more there, this part is taken out and stated as a limit**: the rest of the contract does not need it.
- Held: today's `tessr` reads the new records rightly and gives the next free number; a renamed document keeps its number; two clones that publish at once.

## Order of the Founder, 2026-12-23, night: start nothing new

Finish what is open, push often, then stop. So:

1. **Piece 5**, the verdict on `heph/ledger-trust`, before all else, the minute it says `ready for a judge`.
2. **Pieces nearest to their end:** 1a, then 6 (it stands on 1a), 4, then 3 (after `heph/whole-writes`). Each goes to its `epic/numbers--ready-<piece>` branch once judged, brought up to main, its whole suite green.
3. **Handed off, not finished here:** 1b (waits for the ledger contract), 6b (contract and red tests, no code: its builder is not started), 6c (refused by its judge, contract rewritten and reviewed), the withdrawn names of findings 6 and 26 (`epic/numbers--withdrawn-names`, red tests, no repair).
4. **Not started, and will not be:** pieces 7 and 8. Each piece corrected its own guides and refusals.

## For the ledger contract, before its judge starts

Found while the judge's search was built from `contract/ledger-trust-2` at `5349298e`, without reading its code. "Seen": reproduced with the real `tessr` of main; the others are read in the text. **The first five can give a number, or a draft, twice.** Please settle them, or state them as limits.

1. "A Ledger that waits is published with no question: it got its word when it started." Nothing says that a published Ledger stops waiting. Seen: a clone that published from Local mode publishes its old head again after a deletion, and DEC-2 is given twice. Proposal: one whose ref the remote ever held needs the word that puts it back.
2. "the title or the place its number was given under is that draft's … now or in an earlier state". Two drafts under one id, both first titled `Decision`, then retitled apart: the second takes the first one's number. The limits name only a shared title.
3. "at or below the greatest of them and above the counter". Below the counter nothing guards an adoption. Seen: after `reset --floor 3`, a file written by hand as DEC-2 takes a DEC-2 already given.
4. "The head put back is the newest this clone holds, its mark or the head its view of the remote stood at". Undefined when the two are on different histories: either choice drops grants.
5. "A `map` line whose number C states in another document is no draft's". A draft validated, retitled and landed, then validated late from its old branch, may read as another document and get a second number.
6. "the greatest is the one to put back": two clones can print the same last number while one lacks a later retirement, or an adoption in a gap.
7. "Each new row's place is compared": moves and relinks are not new rows. Seen: a file moved onto a path held by NOT-2 reads as NOT-2, with nothing recorded.
8. `E-DRAFT-FINDINGS`, `next: tessr check`: the validation judges the remote's Ledgers and the check a stale view. Seen: 2 findings against 0, for ever. `tessr system fetch && tessr check` leads out.
9. "`git merge --ff-only origin/main && ` … where the checkout is behind" fails on a branch with a commit of its own.
10. "A clone that saw a lost grant refuses": not one restored from a backup, nor after `--rebuild-marks`. The list of double grants omits both.
11. "A mint that would write that path … is refused `E-ALLOC-LANDED`": the claim it prints has nothing to adopt, the file being bound already.

Also seen on main: DEC-3 granted, the remote rewound to counter 2, a purge (its floor at 3), the purged Ledger pushed back as ADR-34.2.6 allows, then `tessr mint dec` gives DEC-3 again, exit 0; the same with a clear. "A grant counts from the greatest counter on record" must close both.

### What the model adds, with every rule of the contract kept

A TLA+ model written from the contract alone (`epic/numbers--trust-model`, `afc002ce`; the contract at `5bd4c23b`). Four of the five old ways to give a number twice are closed or stated, and the fifth, a number that lands between the fetch and the push, is closed. Six ways are stated nowhere. **Please settle 1, 3 and 4 first.**

1. **A purge undone.** Clone 1 is given 1 and 2 and goes idle; clone 2 is given 3; the Ledger is purged. Clone 3, which saw only 2, undoes the purge with the printed push. Clone 1 mints with its push first and gets 3 again: it never fetched the floor. A mint already on its way does the same. So "a grant counts from the greatest counter on record" must also hold for a mint that pushes first.
2. **A reset joins two histories.** After a rewind, two mints each land number 1 and wait for their read-back; a reset joins both, and both report success. Comparing the read-back with the joined grants closes it.
3. **Published again**: the point 1 of the list above, shown by the model too, if the clone keeps its own ref after publishing (the contract does not say).
4. **A floor not published.** A number is given and purged in Local mode, then the registry starts on a new remote without the floor. Publishing the floor closes it.
5. **A reset of a deleted Ledger** with too low a `--floor`, or held up on its way.
6. **Two drafts that share one Provisional id**: a Citation of the draft on another branch is rewritten to the other document's number.

Bounds: 2 or 3 clones, 1 or 2 mints each, at most 4 Ledger commits. All 38 rules dropped one by one break the promise expected of them. **Not proved:** one draft validated by several clones under crashes, and putting back a deleted Ledger: their full runs have not finished.

## For the judge of `heph/whole-writes`

**Run by the tester of the full-disk contract at `e5554639`:** `test_runtime_short_write.py` and `test_runtime_whole_file.py` pass whole; `test_engine_full_disk.py`: 10 pass, 3 fail, points 1 (`ENOSPC` exits 2 `E-ENGINE-EXHAUSTED`; `EIO` exits 2 `E-ENGINE-INTERNAL`; for `check`, `status` and `brief`) and 2 (`status`: `E-ENGINE-UNREACHABLE`, "no answer within 15 seconds after 7 engine starts"). The tests are at `85ebab1b`. Points 3 to 5 were read, not run, by the contract's designer. The text is on `epic/numbers--full-disk`, `fa8b39c3`.

1. **A read whose index record cannot be written is refused.** `index.put` lets the refused write through (`E-ENGINE-EXHAUSTED`). The record is a cache: the read should answer.
2. **An engine that cannot start on a full disk** is reported only for `clone-id`. When `engine.json` does not fit, the engine dies and the client waits out its 15 s. Asked: `E-ENGINE-EXHAUSTED` naming `engine.json`, in less than 5 s.
3. A mint refused after its grant reads as a shortage for `EACCES` and `EIO` too, which is untrue. Ours: `E-MINT-WRITE`.
4. `clone-id` is named by its whole path inside the repository; the contract asks for the path from its root. `tessr explain E-ENGINE-EXHAUSTED` does not mention the disk.
5. No test there covers `EIO` at any step; `mint --provisional` and `init --defaults` when the write fails; `provisional.json`, `high-water.json`, `clone-id`, `engine.json`. Ours do, naming no helper: `tests/foundation/test_runtime_whole_file.py` and `test_runtime_short_write.py` on `epic/numbers--full-disk-tests`.

Taken from that branch into the contract: the form of a batch that fits in part (`; granted and written: `).

## Ready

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

## Decisions

- The session's own instructions name the branch `claude/epic-the-numbers-brpi0m`; the owner's brief names `epic/numbers`. The brief decides, and nothing is pushed on the other one.
- Heavy runs take a machine-wide queue, one at a time, first come first served, model checkers last (4 cores). Workers commit in their own worktree; only the lead pushes.
- 2026-12-23 20:56 UTC: a worker's trial script lost its folder and ran in the lead's worktree: seven commits on the local `epic/numbers`, `origin` pointed elsewhere for about a minute, and attempts to push the local `main` to the real remote, all rejected or failed. Read on the remote right after: `main`, `epic/numbers` and the ten `refs/tessera` refs unchanged. Undone. Since then a push through `origin` fails in every worktree of the container; only the lead's script (`/opt/numbers/push`, this epic's branches, never forced) reaches the remote.
- 2026-12-23 18:02 UTC: a reviewer deleted another worker's scratch clone. Nothing was lost (a clean clone of main; trials run again, same results). Each worker now has a private scratch directory.
- The reviewers' and judges' full reports stay in the container, `/opt/numbers/reports/`; what matters is copied here.

## Verdicts

- **The ledger contract, first judge**, 2026-12-24, 00:14 UTC: **accepted** (`7c3c0381`), with the limits of ADR-2.4; the publication of what Local mode recorded stays. He refused `e7be3d7d`, `98174fff` and `2f9096d7`: twelve defects found, each repaired and held by a test. Search on `ce286e18`: 129 trials, 6 broken, transcripts read: one a stated limit, two faults of the harness, three small findings that give no number twice (below); on `7c3c0381`, another seed, 89 trials, 0 broken. By hand: 18 orders of the release outside a reset, 12 of the publication. Not tried: 255 of 294 kill points, a hosted remote, a shallow clone that fetches a deleted head. Report `judges/ledger-first-judge.md`, scripts `judges/ledger-trials/`, harness `epic/numbers--trust-search`.

- **The ledger contract, second judge**, 2026-12-24, 00:10 UTC: **accepted** (code `7c3c0381`, which is the code of the final tree `de405b29`), on condition of a green whole run but for `AGENTS.md`. Ordinary work holds: upgrade from main's build, both builds on one remote, fork, read mirror, shallow clone, Local mode and back, first install, a deleted Ledger put back. Git processes, main / new: check 46 / 46, mint 33 / 30, sync 118 / 121, adopt 39 / 34, validation's plan 846 / 855; `adopt --plan` 16 / 29. 12 of his 13 faults planted against the repaired tests were caught. Report: `judges/ledger-second-judge.md`.

- **Piece 1**, 2026-12-23. Recovery, registries and 23 related files, `-m "not slow"`: 2241 passed, 4 failed, 7 skipped, 2 xfailed; the 4 fail on main too (findings 6 and 26, not repaired here). `tessr check`: 0 findings. One more network call for a clear or a purge; `mint` and `check` unchanged. Without the repair, a test goes red for each, but for two halves that no test holds yet: a commit read by its own configuration (A4), and the drafts of one group of requests (A21).

- **Piece 6**, 2026-12-23, 22:10 UTC, at `953ba2a4`. Items 1 (the renamed default branch), 3 (acts above the clone's view), 5 (horizon, plans, circles) and 6 (group A): **accepted**. **Refused:**
  - item 2, a ref that holds another registry's Ledger: a clone that never saw the lost Ledger is told to reset, the plan warns of nothing, and the next mint gives WORD-1 again. Run. And with an undeclared ref, a sound registry is refused with a `next:` that retires live decisions;
  - item 4, a key keeps its kind: after a reset with `--unknown released` on a Global registry that binds no name, every mint of the repository is refused. A one-line repair was tried and passes.
  Evidence: `epic/numbers--audits-judge`. Contract, then a fresh builder, then the judge.
- **Piece 6, item 1 (the renamed default branch, `c3b1df26`)**, 2026-12-23: **accepted, may land** after 1a. Tried with a HEAD that is changed, detached or names no branch, protocols 0, 1 and 2, plain HTTP, single-branch and shallow clones, odd branch names; no false refusal. The other items are still being judged.

## Joins, in landing order

`epic/numbers--ready-5` and `--ready-6` conflict (`citations/check.py`, the criteria): whichever lands second needs the join. Three branches, each on the one before: `epic/numbers--join-5-6` `fd8b4634`; **`--join-sync` `a0cadd67`, with piece 4: the one that the owner's side lands** (`039a77a9`, on which the suite runs, plus three test files of the replace refs, 16 passed here, 9 red without the setting), whole suite of the join of 5 and 6 (`98a4b464`, run 51486429372): 10349 passed, 1 failed, `AGENTS.md`; of `--join-sync` (run 51488827424): 10378 passed, 1 failed, `AGENTS.md`: see `## Ready`; `--join-disk` `c2657cba`, with piece 3.

With the check epic's pull request `epic/check--ready-audits` (`849941db`), tried with `git merge-tree` at 01:09 UTC: the ledger contract conflicts in `citations/check.py`, sync in `tests/support/landed.py`; 1a, 6 and full disk merge without conflict.

**A defect of the ledger contract's pull request, found by the join** (tried by its worker, a full clone, `977a3b90`): where a git replace ref hides a part of the history, `converge.absent_evidence` does not see the numbers that landed, and a lost Ledger is offered as a new one instead of `E-ALLOC-ABSENT`; a person's `y` would then start again at 1. Rare: replace refs are written by hand. Confirmed by a second worker with a test (`16a5424c`: 3 red on `977a3b90`, green on the join). `mint` is still refused there; it is `setup converge` that offers. The same through `ledger.behind`, after a purge or a clear, when the horizon itself is grafted: tests `65064276`. Both repaired in `epic/numbers--join-5-6`, `acfd2bed`: **that join must land soon after piece 5 and with piece 6.** Its whole suite: run 51486429372 on `98a4b464`, since 01:52 UTC.

**A third reader, and this one gives a number twice** (run by the ledger contract's first judge, on `977a3b90` and on the join; red test on `epic/numbers--join-judge`): `converge.stated_at` reads main's tree through replace refs. With DEC-2 landed, the Ledger rewound to 1 and `git replace` put on main's tip in a clone, `tessr mint` gives DEC-2 again, exit 0. It takes both faults at once. Being repaired on `epic/numbers--join-5-6`, with a sweep of every such reader.

**The sweep, 01:50 UTC:** nearly every read that decides a grant went through replace refs. Two more cases were run: `git replace` on a Ledger's head gives DOC-5 twice; one that hides `[registries.adr]` lets `tessr ledger purge adr --plan` plan to delete a live Ledger. One rule closes them all: `GIT_NO_REPLACE_OBJECTS=1` in the environment of every git that Tessera starts (`foundation/gitio.py`, which is not this epic's file; ADR-5.2 on `epic/numbers--join-docs`). UGD-8 already promised it. The extra git process is gone. Tests of the two new cases are being written, and the ledger judge attacks the rule.

**The join with full disk (`aa6bf284`) is refused by the judge of full disk** for one promise that pieces 3 and 5 break together (`judges/piece-3.md`, third part): a draft never committed, granted by a run that a full disk stopped, then retitled, becomes a second document under a second number, exit 0. No text is lost. Red test `df53d873`; a builder repairs it on `epic/numbers--join-disk-fix`, with a refusal that names no number. Everything else of the piece held in the join. Piece 5 and the join of 5 and 6 are not concerned.

**All the pieces together, `aa6bf284`:** whole suite, run 51483021094: **10758 passed, 2 failed**: `AGENTS.md`, and the order of three drafted criteria, corrected since. The first ledger judge accepted that join (`judges/ledger-first-judge.md`, last part): 153 random trials and the 87 cases, no number given twice that `977a3b90` did not give. He asked for one line more, for git's `info/grafts`, which hides history as a replace ref does: tried, and left out tonight (below, Follow-ups). Three old limits are now stated in ADR-2.4.

**Found in the join with `claudia/dev7-train`** (`epic/numbers--train`; git shows none of them):
- Four reads of refs that a remote lists, in `service.py`, `reset.py`, `forks.py`, `allocator.py`: with a ref whose name is not UTF-8, `E-ENGINE-INTERNAL` on `ledger reset --plan`, `mint`, `mint --plan`, `adopt --plan`. Run before the repair, repaired in `5519db50`. `forks.py` also took a ref that only ends like a Ledger's for that Ledger, and its `next:` pointed `origin` to the wrong remote.
- With `adopt_on_commit`, `tessr check` said that all was well where the commit was refused `E-ALLOC-LANDED`: repaired in `9d96786f`. The same with a Ledger that waits for a word: `check` exits 0 and the commit is refused `E-ALLOC-ABSENT`. That stays: ADR-2.2 says that no tree is refused for a missing Ledger. AC-298 of the first batch is amended to name it.
- **For whoever merges the two sides: `src/tessr/manual/words.md` merges by union, so git keeps a row twice with no conflict (`E-NAME-DUPLICATE`). Run `tessr check` after the merge.**

**`epic/numbers--train`, `628c51a2`: the second join on the first batch** (`claudia/dev7-train` `21c3b1cb`). Whole suite (run 51493891157): **11315 passed, 5 failed**: `AGENTS.md`, and four tests repaired since (`test_check_old_found.py` twice, `test_check_old_held.py`, `test_rollout_moved_horizon.py`; each passes alone at the tip, by its worker). It changes one text of the first batch, AC-298 (a Ledger that waits), and one fixture, `tests/support/upgrade.py`.

That join is now at `79fdeb7e`: four test files more than the suite's commit, the test of question 0b changed as the owner's side decided.

**`epic/numbers--train-disk`, `e27cb4a8`: everything of this epic on the first batch, full disk included.** Whole suite: run 51497547852, since 03:07 UTC. One conflict, settled: where an Entry cannot be written after its grant, full disk's `E-MINT-WRITE` stays, in place of the batch's `E-ENGINE-EXHAUSTED`. No break found that git does not show. **Its judge accepted `e27cb4a8`** (`judges/piece-3.md`, fifth part).

**What is left of the full join (piece 3):** both repairs that its judge asked for are in `epic/numbers--join-disk` `c2657cba` with everything else of the epic (a retitled draft that no commit holds, beside its final file, is refused `E-SYNC-CONFLICT`, since nothing on disk tells it from a second document). Whole suite (run 51490436773): **10781 passed, 1 failed, `AGENTS.md`**; since then one test file, by the judge; its judge has accepted them and closed his verdict; tests of four small rules are being written (`--join-tests-3`). Then the join with `epic/numbers--train`: one conflict, in `service.py`.

**The second join, asked for by the owner's side:** `epic/numbers--join-sync` takes `claudia/dev7-train` in (`cf6eb3e6` at 01:58 UTC: 1a, whole-writes and six pieces of the other epics). Conflicts in ten files (criteria, `check.py`, `horizon.py`, `scopes.py`, `cli.py`, `service.py`, `gitio.py`, `reset.py`, `allocator.py`, `ledger.py`). A worker makes it on `epic/numbers--train`, and looks for breaks that git does not show, as `_write_file_row` was. The full join with full disk then goes on top.

## Merging piece 3 with the ledger contract

By its builder, who read their code and did not try it. Conflicts in `citations/scopes.py` (the helper's, not looked at), `engine/service.py`, `registries/allocator.py`, `registries/drafts.py`, the criteria, ADR-2 and UGD-20.

- `_fetch_all`: theirs; their `_level_marks` does what our `move_marks` does: drop ours there and in `fetch()`.
- `_written_before` and `kept`: replace by our `_left_by_a_stop`, which also covers drafts already deleted; pass it to their `_final_path_refusal`, and keep their checks of case folding and of a name misread.
- `_write_grants`: ours (drafts deleted last). `_finals_left` and `_as_finished`: read the number with their `drafts.given`. The end of `sync`: their lines, inside our `with self._after_grants(...)`.
- `write()`: ours around `_hand`, then their `overtaken` refusal. `mint_first`: their `missing`, then our `unmarked` check. `fetch_within`: theirs, with `accept` in our `try`. Imports, constructor arguments, `drafts.py`: both.

## Merging piece 6 with `heph/ledger-trust`

Trial merge at `6af0e69e` with `44e941ef`; seven files conflict. In `recovery/reset.py`, keep their `mark = self._mark(...)`, then our check of a foreign mark. In `citations/check.py`, an import and the signature of `removal_errors`. In the criteria, keep both sides; UGD-20, `E-ALLOC-REGRESSION`: keep their row, and after "or it holds another Registry's Ledger" insert ", its `next:` `tessr ledger reset <key> --plan`".
**What git will not show** (read, not run): their new `ledger.granted_under` walks every parent, and must pass through our `own_commits`, or it reads another registry's grants after the reset of a wrong ref.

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

## Changes outside the files owned

- Piece 6, contract: a few lines of ADR-6.2, ADR-26.2 and UGD-7 (a replace ref cuts nothing; the lazy fetch also for a drafted act's id and successor). Changed promises: AC-210 refuses `A by B` then `B by A`; ADR-1.2 no longer lets a retired registry's key go to the other kind.
- **To check with `epic/check`:** whether the age of a debt and the start of a cite policy still read a replace ref as a cut.

## Defects known and not repaired yet

- **NUMBERS IN USE RELEASED, severe, easy to reach.** `tessr ledger reset` judges by the clone's last fetch: after the team changed a prefix and moved its files, a clone that did not fetch plans both live numbers as `unnumbered`, and its apply releases them for good, exit 0. Run by the judge of piece 6 at `6af0e69e`. The same loss meets an up-to-date clone between a landing that moves files and the next `tessr sync`. Rule: a reset reads the remote's branch, and keeps a number at the place where `check` finds its document. And after a change of file names, it releases the number of a document that has not landed yet. Piece 6b.
- **A remote with two addresses, handed off** (not begun: the Founder's order came with it). `remote.origin.pushurl` names the primary and `url` a mirror that is behind.
  - The mint, run by the lead on `3e7e6fca`: `DEC-2` is granted on the primary, the read-back asks the mirror, and the command says `E-ALLOC-REMOTE … was refused`, exit 2. No number was given twice, but `DEC-2` is spent and never told, no file is written, and the next mint of that clone is refused too, until the mirror catches up.
  - The purge, run by the judge of piece 6: it deletes the ledger on the primary and says "nothing landed".
  - Rule accepted by the owner: read the branch, the refs and the answer at the push address; refuse several push addresses; the mint first. It touches the same lines of `allocator.py` as `heph/ledger-trust`: build it after that lands. Trial: a bare primary, `git clone --mirror` of it, a clone of the mirror with `git config remote.origin.pushurl <primary>`, then `tessr mint`.

- **A number given twice.** (Run on piece 1a, `27581f23`; not tried on main.) The line that a purge prints, `if this purge was a mistake: …`, has no `--floor`: on a remote whose Ledger had been rewound, following it puts back an older head, and the next mint gives a number again. To be repaired in piece 1a.
- **A number in use released.** (Run on piece 1a, `27581f23`; not tried on main.) `tessr ledger reset --include <head> --floor <n>` after a purge releases the number of a document whose file name states none, against ADR-13.2 and ADR-34.2.6. The plan lists it. To be repaired in piece 1a.
- **DATA LOSS.** When the default branch was renamed on the remote and the old one kept, `ledger purge` and the clear delete the live Ledger that the new branch declares. Reproduced by the designer of piece 6, on main and with the nine repairs. Contract: AC-draft-63bdd2-1.
- After a full disk or a kill, `tessr sync` can stay refused for good, or exit 0 and leave links to deleted drafts (piece 3).

## Questions for the owner

0. Answered 2026-12-24, 01:57 UTC (`owner/answers`): pieces 5, 6 and 4 land together, as the second join, from `epic/numbers--join-sync`, after the first batch `claudia/dev7-train`. That join also holds the repairs of the replace refs, which `--ready-5` lacks.

0b. Answered 2026-12-24, 02:58 UTC (`owner/answers`): the refusal stays, the test's last lines change, and the `next:` must lead out when followed. **Run: it does not** (Follow-ups, first item; red test on `epic/numbers--landed-way-out`). **The ledger contract and a test of the first batch contradicted each other** (`epic/numbers--train`, one test left red: `tests/citations/test_check_old_held.py::test_a_drafted_adoption_whose_name_states_a_number_is_old_by_the_document_that_stated_it`).
   - The case: `NOTE-5-x.md` landed on main by hand, never adopted. A branch renames it to `NOTE-5-y.md`, edits it and drafts its adoption.
   - Ours, ADR-2.2: a number that landed is given to nobody but the file that states it on main; "so is its adoption in another file" refused. The validation is `E-ALLOC-LANDED`.
   - The batch's test, in its last lines, expects the validation to give 5. Its worker found no sentence of the batch that promises it: ADR-21.2 speaks of what is old, not of the number.
   - **Recommendation: keep the refusal**, since nothing tells a renamed file from another document that states the same number, and change the last three lines of the test. The way: adopt the file on main under its first name, then rename it. Nobody has changed the test.
1. **RUL-153, item 5, must change with the ledger contract.** A number can now be released by the act that gave it by mistake, not by a reset alone, and a draft must then not take it back.
   - Old: "or, for a file drafted for adoption, its path or row."
   - New: "or, for a file drafted for adoption, its path or row, unless the Ledger released that number."
   - **Recommendation: yes.** Without it the ruling tells a validation to give a released number again. This epic touched nothing in `docs/rulings.md`; the "old" sentence is the one of `heph/ledger-trust`, which main does not have yet (see `## Ready`, piece 5). The code is built as the new sentence says.

2. **RUL-193, item 4, needs an exception with the ledger contract.** Of several numbers given together, only those that a purge or a clear already recorded are taken back; the others stay with their documents. So a batch hit by that rare race may read 8, 9 and 7.
   - Old: "**Batch mint:** `tessr mint <registry> "<title>" --also "<title>"…` grants several numbers in one Registry, in the order typed, whole or not at all."
   - New: the same, then: "Where a purge or a clear, found once the numbers are given, already recorded some of them, those titles alone take later numbers, and the others keep theirs."
   - **Recommendation: yes.** The other way is to release the whole batch and give it again, and releasing honest numbers is what the judges refused. The code is built as the new sentence says.

Answered (`owner/answers`): any landing voids the plan of a clear or a purge, kept. A remote with two addresses: read at the address pushed to, as recommended, the mint first. Answered 2026-12-23 (`owner/answers`): a registry's key is never taken by a registry of the other kind (ADR-1.2).

## Notes for the other epics

- **Merging the ready pieces of `epic/check` with ours** (trial merges, 23:22 UTC; text conflicts only). With 1a: at most the criteria. With the ledger contract: `citations/check.py`, and for `check--ready-hook` also `doors/cli.py` and `engine/service.py`. With piece 6: `check--ready-hook` in `citations/check.py`, `citations/horizon.py` and `engine/service.py`.


- Not ours (owner's answers): the ways for a number to change document found by `epic/adoption`; foreign sections.

- `epic/check`: finding 27 (debt count, `citations/check.py`; AC-391 decides, two red tests in `test_adoption_debt.py`); group A question 8 (`migrations/migrate.py`, AC-126).
- The ledger contract (`contract/ledger-trust-2`): finding 42. It should say that a tree is read "at the storage that tree's configuration declares", and `test_a_folder_moved_before…` should then expect the new question.

## Next step

At each step, read `git show origin/owner/answers:ANSWERS.md` and the `## Ready` of `epic/check`.

Read each worker's reply; give each result to a judge who wrote none of it.
