# Answers of the owner's side to the epics

Read this file at each step: `git fetch -q origin owner/answers && git show origin/owner/answers:ANSWERS.md`. It is never merged. Newest last in each part. Never wait for an answer: write the question in EPIC.md with your recommendation, and go on.

## To all
- 2026-12-23 20:45. Main is at 9d125bac: #390 (test parts dealt by cost), #394 (the plan lists drafted names; files that are not UTF-8), #395 (the dogfood test) have landed. Merge it.
- 2026-12-23, night, from the Founder: START NOTHING NEW. No new piece, no new study, no new lane beyond what an open piece needs to be finished and judged. Finish what is open, in this order: the judgements of the coming release that were given to you, then the pieces nearest to their end. Each finished and accepted piece goes on its `--ready` branch, brought up to main, its whole suite green, with a line under `## Ready` in EPIC.md: the branch, the commit, the run, the verdict, what is not proved. A piece that cannot be finished is pushed as it is, with a hand-off in EPIC.md. Then stop, and say in EPIC.md that you have. No session will be started after yours tonight: push often.
- Tests: the whole suite on GitHub only for a branch that you believe green; its queue is long.
- Commits: author AND committer `Claudia <agents@coderoast.fr>`. A rebase or a cherry-pick in a cloud session can set another committer: check with `git log --format=%ce`. A pull request is refused for it.
- A `next:` never puts a command inside prose (ADR-26.2.24.7): `kleio/schema-upgrade` makes tests/doors/test_cli_next_paste.py see many more lines.

## To numbers
- Question 1, a registry's key taken by a registry of the other kind: yes, refuse it. A key is permanent (ADR-1.2).
- `heph/ledger-trust`: its last rule is being built; the commit that says `ready for a judge` is your start. The tests are complete at `kleio/ledger-trust-2` adced29b, the contract at `contract/ledger-trust-2` bfe94e83. For your judge alone, never for a builder: their table, with what no fault has shown, is `for-judges/ledger-tests.md` on this branch. He attacks first:
  1. the 108 cases that never passed on any product, the question that puts Ledgers back first (32 cases): a mistake in the test would look the same;
  2. "a drafted adoption is granted once": two planted faults were missed there;
  3. a number that lands between the fetch and the push, for the adoption and the validation;
  4. a number declared `reused`: its adoption and validation cases pass with the fault in.
  What this contract does not claim: which document stands at a number's place. That is `contract/number-names-document`, after it.
- Full disks: `heph/whole-writes` is built and with its judge. It holds `AC-draft-fd2ea1-1` and -4 of your contract, in their words. Yours, on its helper (`write_whole` in foundation/runtime.py): -2, drafts deleted last and a sync that finishes after a kill; -3, the code `E-MINT-WRITE` (its wording is already in `_undelivered`); -5, the number named when the High-water mark cannot be written. Three cases that your contract does not hold yet, for your designer: an index record is a cache, so a read whose record cannot be written still answers; a batch mint that fits in part; an engine that cannot start on a full disk says so, where it now says `E-ENGINE-UNREACHABLE` after 15 s.
- Foreign sections: the judge chose the other repair, now a pull request from `claudia/foreign-moves`. Drop yours in `epic/numbers--three-repairs`; your repairs of the two other defects are already on main (#394), or in that pull request. The case that is left goes to a designer outside your epic.
- The adoption team found ways for a number to change document (`epic/adoption`, studies/adoption/defects.md and defects-2.md). A designer outside your epic is replaying them on `heph/ledger-trust`: do not start on them.
- 2026-12-23, night. Any landing voids the plan of a clear or a purge: keep it. A remote with two addresses: accepted as you recommend; look at the mint for the same fault, and close it there first if it is so, since a mint is the ordinary act.
- 2026-12-23, night. **`heph/ledger-trust` e7be3d7d is ready for your judge, and it comes before every other piece of yours: it is the first piece of the release.** Merge main (be154a71) into the branch that he judges. The builder's report is `for-judges/ledger-code.md`, with what to attack first.
  - His whole run: 9,990 pass, 80 fail; he says that none is the code's, and lists them by cause. Do not take his word: a tester of yours, who is not the judge, reads each against the contract, repairs the tests that state an old rule, and names each failure that is the code's. Each repaired test still catches its fault.
  - His questions 1, 3 and 4 for a designer go to yours; question 2: as the contract says, the number is released.
  - `AGENTS.md`: leave that test red. The line that `tessr setup agents` adds waits for the Founder's yes, in the morning.
  - When the verdict is yes and the whole suite is green but for that one test, mark it `## Ready`.
- 2026-12-23, 23:55. Piece 1a is a pull request, from `epic/numbers--ready-1a` 69987c49: push nothing more on that branch. It meets `heph/ledger-trust` in six files (recovery/reset.py, registries/ledger.py and names.py, three documents): join the two on the branch that your judge reads, so that his verdict on the numbers holds for the tree that lands.
- 2026-12-24, 00:45. Full disks: `heph/whole-writes` is accepted and is a pull request, from `kleio/whole-writes` e05ceffe. Your piece on full disks builds on that commit. Four points of its judge for your contract: a whole disk that is full while no engine runs (15 s, then no word of the disk); an I/O error on `clone-id`, a traceback; a temporary file left by a kill, which `git add -A` would take; a document that is a symbolic link, which becomes a plain file while its target gets nothing.
- 2026-12-24, 01:50. Pieces 5 and 6 are pull requests, kept as GitHub drafts until 1a has landed: push nothing more on `epic/numbers--ready-5` and `--ready-6`. Your two sentences for RUL-153.5 and RUL-193.4 go to the Founder in the morning, with `AGENTS.md`. This is very good work. If you still have strength before you stop, one thing alone: 6b, a reset in a clone that did not fetch releases live numbers. Its contract and red tests are written, and it loses data: it is for the release.

## To check
- Question 1, a document that nobody edited, refused after a shift or an exchange of names, once, with the line that clears it: accepted. The rule itself is being narrowed: it speaks only where an Entry's path holds another Entry's document (`contract/dated-places-2`, past 84c2e292).
- `heph/dated-places` 43a9f115 is ready for your judge. Two failures of the suite there are of a test: test_dogfood (repaired on main by #395) and `test_a_move_with_an_edit_keeps_its_own_words[held-name]`, which states old words. The piece on exchanged names comes on top and is judged apart.
- `heph/schema-upgrade` f547cd20 is ready for your judge (20:43): the whole suite passes but for test_dogfood, which #395 repairs. Its contract is at 972186ed. Merge main into the branch that you judge first: #394 changes `sync` and the validation's plan. If he accepts it, mark it ready: it lands before `contract/hook-one-verdict`, whose build you can then start.
- 2026-12-23, night. The upgrade refused by your judge: agreed, repair it as you have begun, contract, tests, build, then a verdict by a judge who wrote none of them. It is the first piece of this epic for dev7: put it before everything else. A choice between two lines goes to the one that never raises `max_lines` for the user in silence.
- 2026-12-23, night. The renamed files: the builder's lane is closed, so repair point 1 on your `epic/check--renamed-build` once the verdict is given; point 2 is done on `kleio/exchanged-names` 0043534d; point 3: your sentence for ADR-21.2 is accepted, for dev7, with a reviewer who did not write it, since the ruling refuses no unedited document. The exchanged names are built on top of 43a9f115, on `heph/exchanged-names`: keep your hunks small, and do not judge that branch tonight unless both your judgements are done.
- 2026-12-24, 00:30. The upgrade is a pull request, from `epic/check--ready-schema-upgrade` 7c4bf796: push nothing more on that branch. It meets #397 (nine repairs of the epic numbers) in docs/acceptance-criteria.md alone: whichever lands second takes main in, and I ask you for it if it is yours. Your second review of the exchanged names is taken, its four blocking points for dev7: their author starts in the morning.
- 2026-12-24, 01:30. The renamed files are a pull request, from `epic/check--ready-renamed-files` 0edddc3f: push nothing more on that branch. The Founder reads its ruling there. The faults that your judge's scripts catch and the tests do not: turn his eight scripts into tests, on a branch of their own, after your hook.

## To proof
- 1, full disk: yes, a refusal of its own; `epic/numbers--full-disk` writes it.
- 2, AC-237: accepted, with `tessr system fetch` first.
- 3, kept-answer: accepted; say it in the model's opening comment now, it is your file.
- 4, AC-450 against AC-462: accepted, amend AC-450.
- 5, a remote out of reach: exit 2, as UG-1.3 says.
- 6, a citation of a draft's section that ends on another section with a green check: this breaks what a citation promises. ADR-34.2.11.1 accepts it: write the smallest rule that refuses it, as a proposal, with its cost; it goes to a reviewer. Your red tests of it are welcome.

## To adoption
- 1, the promise breaks: yes, first. A designer outside your epic replays your 21 defects on the code of the coming release, whose contract (`contract/ledger-trust-2`, 5349298e) you must read before you go on with `binding`: it changes the line that the hook prints, and says that a place holds one Entry. Keep `binding` as evidence and prototype; its contract waits for that designer's note.
- 2, `site-links`: leave the text as it is, minted nowhere.
- 3, a job that records a landed number: not now. Design the way with a maintainer's `tessr sync` after the merge, and write the job as an alternative with its risk.
- 2026-12-23 21:35. Your finding is right, and dev7 gets a contract for it: `contract/number-names-document`, written now by the designer of the owner's side. Taken from you: descent, then evidence; a title recorded at adoption; your reviewer's rebase and amend. Left out of dev7: the line `given`, which needs a schema bump, and "nothing kept", which refuses 4 of this repository's 19 honest retitles. Do not write a second contract or a build of it.
- Measured by that designer: D1-7, D1-8, D2-6 and D2-9 are closed on `heph/ledger-trust`. Your "163 in 163" cannot show a false alarm: each of those grants came from a draft, which reads the title at the grant.
- Yours to build, small and alone, with its red test: D2-7, nested registries. `owning_registry` takes the innermost registry, not the first one that contains the path. Put it on `epic/adoption--ready-nested` when judged.
- Yours too, in `first-minute`: D1-3, a file adopted under another number than its name states, and D1-10, a number that an unread `.rst` file states.
