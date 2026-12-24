Status: running

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`.
**Base:** `origin/main` at `9d125bac`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade | **a pull request of the owner's side since 2026-12-24 00:30**; nothing more is pushed on its branch | `epic/check--ready-schema-upgrade` | 7c4bf796 |
| 2. Renamed files | **a pull request of the owner's side since 2026-12-24 01:30 (its clock)**; nothing more is pushed on its branch. The tests asked for are ready, on `epic/check--ready-renamed-tests` | `epic/check--ready-renamed-files` | 0edddc3f |
| 3a. A conflict across a fence; git settings that change a verdict (findings 4, 38) | **a pull request of the owner's side since 2026-12-24 02:45 (its clock)**; nothing more is pushed on its branch | `epic/check--ready-conflicts` | 622848c1 |
| 3. What else falsifies a citation (1, 3, 6, the waiting line, a prefix changed twice) | contract final after two reviews; two testers (`--falsified-tests`, `--scope-tests`) | `epic/check--falsified` | 062a2115 |
| 3b. Exchanged names | written upstream; second review at e5998882: 8 of 16 points closed, **four block** (`REVIEW-names-change-hands.md`). For its author; judged apart, after piece 2 | `contract/dated-places-2` | e5998882 |
| 4. The hook's one verdict | build refused at 3bf29fd2 (nine cases). Last round: the contract is settled with its independent reviewer (a7bd9e7b); **the tests are complete (006e11bb: 47 red, 284 green on the refused build)**; a fresh builder passes those pushed so far and finishes, then tries it on `claudia/dev7-train` (`epic/check--hook-on-train`); then one more judge. If that judge refuses, it is handed off. Not for dev7. To know: `--changed --debt` and the JSON `debt` hold the debt of the changed files alone, after a change of the configuration too, where main lists every debt file | `epic/check--hook-build-2`, `epic/check--hook-tests-2` | 006e11bb |
| 5a. The rest of the audits, nine findings | **a pull request of the owner's side since 2026-12-24 02:15 (its clock)**; nothing more is pushed on its branch. Its flaw on web addresses is in `HANDOFF.md`; its red test is being written, on a branch of its own | `epic/check--ready-audits` | 849941db |
| 5c. The class of each configuration key, in a repair and a bump (r2675g 14, 15) | contract and red tests written, no build: hand-off (`HANDOFF.md`) | `epic/check--audits`, `epic/check--keys-tests` | 5076b707, 9f40ead7 |
| 5b. The line of `setup declare` | contract written, not reviewed; not for dev7: hand-off | `epic/check--declaration` | 8ffb30a7 |
| 6. Many registries | red tests written: 28 of 44 fail today, all 44 pass with the older patch d and the shallow boundary in its key; not built: hand-off | `epic/check--many-tests` | 7cdf61c4 |
| 7. Search for a tree judged two ways | not started: hand-off | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.
- Piece 5, older decisions accepted: one list of loosening keys for the repair and the bump; `check` may refuse a file that cites its own future id; a declaration holds the documents it does not number. Refused in part: "unless the change only tightens" does not reach `cite_policy` and `lifetime`, which loosen in both directions; leaving out every line a move rewrote would hide an old path left in a comment on it; for a Registry that the last valid configuration lacks, the tree's own keys are read, not the defaults.

- Piece 6, points its tester left open. (a) Where documents cite entries, a first check still reads R×V versions, even with patch d (414 reads at 65 registries and 6 versions; inferred cause: `identity.adoption_commit` walks once per registry). Real documents cite, so the builder measures it at 200 registries and takes the adoption commits from the same walk if they cost more than about a second; otherwise it is stated as a limit. (b) A run of `"new"` that reaches the shallow boundary, and (c) a version that does not parse inside the run: no record decides the baseline; the tests keep today's answers, since this piece changes the cost and no verdict. (d) The draft criterion AC-draft-ca41c2-1 is to be listed in ADR-21, section 6, by the builder's documentation commit.
- Piece 6, for its builder: keep `rollout.baseline(git, coordinate, key, start)` and `rollout._baselines`, whose writer asks `failed()` itself (AC-312); the boundary comes from the clone's own file, never from a linked worktree's git directory; the answer is kept before the horizon applies, for at least 4 commits.

- Piece 3, decision A of the older session (finding 4 of r2675g: "nothing changes") is refused. `tessr fix` on a line that holds a moved section and a refused neighbour re-approves the neighbour, and so does `tessr sync` when it grants a draft on such a line (both reproduced by the reviewer on the contract's worktree, whose code is main's). While a line holds a refused citation, `fix` and `sync` write nothing on it.
- Piece 3, a prefix changed twice before it lands: the reviewer finds no record that decides it, so the owner's rule applies: a finding, no rewrite. It is written into ADR-1.2.
- Piece 3, stores of a scope with no recorded URL: they go on counting after an upgrade unless the project's own history shows another URL, since an upgrade changes no verdict.

- Found by the tester of piece 3, in the piece: with an entry moved and rewritten in one landed commit, an uncommitted `tessr relink` leaves `check` green over a replaced section, and the same tree once committed is `E-CITE-IDENTITY`. One tree judged two ways, against ADR-6.2: red test in piece 3.
- The hook passes a refused prefix change in silence, since `E-CONVERGE-PREFIX` has no location: repaired by piece 4 for every such finding.

- Piece 4, AC-393 against AC-74: where a commit adds an old finding's file to `citations.debt` beside another file, the finding was there before, so the hook lets the commit pass; the full check refuses it as today and prints the notice that explains it. AC-393 is amended for the hook alone.
- Piece 4, AC-345: the messages of the tree and of its base are compared as each was first written, before the `next:` and the words of a change in flight are put on them.
- Piece 4: a debt entry committed alone and not yet pushed must not make the next, unrelated commit fail: the base is judged with the lists that judge the tree, plus each entry that the change takes out (a9e39aba). Undoing an acceptance brings its finding back, landed or not.
- Piece 4's build starts before piece 1 has landed, on top of `epic/check--upgrade-build`: it lands after it all the same.

- Piece 1: after the upgrade, `tessr status` says "unknown" where it said since when a debt stands. Left as it is: ADR-26.2.25.6 ties that line to `check --tree <commit>`, which judges no tree of a released schema; both the judge and the builder read it so. No guide says it to the user: to be written with the guide of piece 1.

- **For the release notes of dev7, if it lands before AC-draft-1d70a7-1 is built:** where the default branch already holds an unregistered file, a pull request that moves the repository to schema 15 is refused by a CI that runs the full check (`E-ENTRY-UNREGISTERED`), and the printed `tessr adopt` waits for the landing. The way out, which no line names: take that file out in the bump's commit, land it, then put the file back and adopt it. The commit hook passes such a bump. Seen by the reviewer of piece 1's contract on 7bd4fa74.

- Piece 1, left for after dev7: ADR-6.2's "every reader of history" against UGD-17.4 on `tessr status`, whose "since adoption" is unknown for a debt older than the bump. A designer is to say which holds; the code stays.

- **For the release notes of dev7,** two detours that end, run by the second judge on 87c3cab1: a never-converged registry with a file at or below a floor is told twice what to do before the bump lands; on a branch forked before the horizon its default branch declares, `check --tree HEAD` ends in `E-ENGINE-INTERNAL` until the default branch is merged (dev6 does the same).

- Piece 3a: finding 31 leaves the piece. With it, where two entries exchanged two sections and the entry's file moved too, `tessr fix`, a commit and `tessr fix` again leave two citations on one section with a green check, where main refuses. The same happens on main when the file is kept (`judges/falsified-a/dm3.py`). A refusal is safe, a silence is not: it needs a contract of its own.

- Piece 2, two points its tests leave open: an archived file whose name states a number, excluded at the baseline, then moved **and edited**: ADR-21.2 does not say whether an excluded file states its number, and it is judged as new, as before. The count of git processes in `test_check_cite_from_unedited.py` is a fixed number: a piece that adds a process to `check` turns it red, and is then to change the number, not the rule.

- Older than piece 1, left as it is: in a registry never converged whose number was given twice and written again after the declaration, the horizon's move leaves the default branch green, and `tessr setup converge` is then refused `E-ALLOC-ABSENT` (found by the tester of piece 1, on 87c3cab1 too).

- Piece 4: where HEAD already refuses a citation, a commit that edits another node may change that refusal (`E-CITE-STALE` to `E-CITE-IDENTITY`): the full check says it, the hook does not. The cost clause of AC-74 wins over its equality: no clean tree meets the case, and the full check stays red at the same place. **Corrected the same night:** false where an ignore item accepts that refusal, since HEAD is then green and the full check turns red unseen (found by the piece's judge). The exception now holds only for a refusal that nothing accepts.

- **For the release notes of dev7,** from the second judge of piece 1, beside the points above: while the bump waits, some lines still name `sync`, `adopt`, `relink` or `ledger reset`, which wait too; after the upgrade, a horizon cannot be set at a commit of the older schema, and the refusal names one that passes; in a never-converged registry, undecided documents leave the tree for the bump, one refusal each, and a link to such a document must be taken out too; `tessr status` no longer knows the age of a debt older than the move.
- Piece 1, left for after dev7: on a branch that holds the line `drafting`, over a default branch newer than the tool, `tessr draft stop` says `E-DRAFT-FINDINGS`, `next: tessr check`, where AC-draft-3b2d9d-2 asks for the upgrade line at once; five planted faults that no test sees, each found right by hand: `horizon-own-start`, `horizon-no-fallback`, `cap-drafted-kept`, `ledger-line-reach`, `ledger-foreign`; one not tried by hand: `draft-stop-unlocated`.

- Piece 3a lands with a stated limit rather than with the wider rule its judge tried (`HANDOFF.md`): main has the same hole, the build narrows it, and the rule is intricate and refused 8 honest documents of 26,354.

## Whole suite on GitHub

- Piece 1, 87c3cab1: run 51449515977: 2 failed, all other tests of six parts and the slow half pass. Both are repaired on the branch since: a test of AC-395 that calls an internal function whose signature had changed, and `test_ac17_dogfooding`, which wants the drafted criteria in the order in which a validation numbers them (by their provisional ids). The final commit gets one more run.
- Piece 2, 43a9f115: the same files as 5dad3b1e, run 51407786276: 2 failed, both the tests' own.
- Piece 3a, b8e8ab3c: run 51429797411: green.
- **For whoever lands several of these branches:** each adds drafted criteria at the end of `docs/acceptance-criteria.md`; after a merge, put them in the order of their provisional ids, or `test_ac17_dogfooding` fails.

## Piece 1: what the judge refuses, and who repairs it

The verdict on f547cd20 names points 2, 3, 4 and 6; points 8, 9 and 10 were found since, by the designer, the reviewer and the lead. **This epic repairs them on `epic/check--upgrade-contract`, `--upgrade-tests` and `--upgrade-build`; a builder elsewhere need not.** 33 of 41 planted faults ran, 29 were caught; tests are being added for three of the four that survived (the fourth is asked by a docstring alone).

| | Defect | State |
|---|---|---|
| 1 | Three `next:` lines held a command in prose | repaired upstream, f14a5a71 |
| 2 | **Blocking.** Under `enforce = "new"`, an old entry that grew over a cap: `check` offers "raise max_lines", refused `E-CHECK-BUMP`, whose `next:` leads back: a loop | contract written and reviewed (3fba484f), red tests and build in hand |
| 3 | After a bump that landed with a defect, its repair is refused on a file the configuration excludes | built, ecd9fe8d: its 20 tests pass |
| 4 | `tessr setup clear` begun with dev6: after the upgrade, its plan leaves out in silence the deletion of the shared Ledger | built, 0209b78e: its 6 tests pass |
| 5 | `tests/fixtures/schema_upgrade/scopes.tar.gz` holds a CR byte (AC-186) | repaired upstream, 748d3439: the archive is base64 text, with no CR byte in the directory |
| 6 | `tessr draft stop --plan` does not wait while the bump waits: exit 0, "holds no line drafting", over two drafts (RUL-208.4) | contract written, with a tester |
| 7 | Findings and a notice offer `sync --plan`, `adopt`, `relink` or `retire`, each refused while the bump waits | a detour, no loop. Ruled as a criterion of its own, AC-draft-1d70a7-1, decided and not built: after dev7 |
| 8 | With the bump committed on its branch, `tessr init` prints `next: set schema = 15`, which the file already holds | reproduced by the designer; contract written, with a tester |
| 9 | **Falsifies in silence.** A bump that also sets `[horizon] start` makes an existing `E-CITE-IDENTITY` disappear, and it stays green once landed; alone, at schema 14, dev6 refuses the same start `E-CHECK-START` (AC-352) | verified by the lead on `epic/check--upgrade-build`, with that control; for dev7; contract written (`epic/check--upgrade-contract` 3fba484f), red test and build in hand |
| 10 | **A second loop.** A registry declared and landed with dev6, never converged, with a document that has no number: the bump is refused `E-CHECK-LEDGER`, whose `next:` (`tessr setup converge`) waits for the bump. With every document numbered, the bump passes | verified by the lead on the same build, and so is the way out in Local mode: the file out of the bump's commit, the bump landed, the file back and adopted; for dev7; contract written (`epic/check--upgrade-contract` 3fba484f), red test and build in hand |
| 11 | **Falsifies in silence.** Once the bump has landed, `tessr setup horizon X` accepts a commit of schema 14 whose check gives `E-CITE-IDENTITY`, and the finding is gone for good; dev6 refuses it `E-CHECK-START` | found by the second judge on 87c3cab1, `horizon_after_landing.py`; for dev7; the first repair, 0445798a, was too wide and is reworked: a commit with no configuration stays accepted, as `E-HISTORY-NUMBER` itself prints such a move; one of an older schema is refused, its `next:` naming a commit that passes |
| 12 | **A third loop.** A registry declared and never converged, whose history gave one number to two documents: the bump asks for `tessr setup horizon`, which waits for the bump. Declaring the number `reused` in the bump's own commit passes, and no line says it | found by the second judge on 87c3cab1, `hist2.py`, `hist3.py`; for dev7; the line is written (`epic/check--upgrade-contract` 5a8b1805), test and build in hand |
| 13 | A registry's key renamed on the default branch past the hook, never converged: each way out waits for the bump or is refused beside it, and only dev6 gets out | found by the second judge; for the release notes, see the question below |

## Piece 2: what its judge has found so far

On `heph/dated-places` 5dad3b1e; the verdict is not given yet. **Its builder may repair these at once: this epic writes nothing on that branch.** If nobody has when the verdict falls, a builder of this epic does it on `epic/check--renamed-build`.

| | Defect | State |
|---|---|---|
| 1 | Under `candidates = "named"`, a document that stood under an `exclude` pattern at the baseline is refused after an unedited `git mv` out of it and `tessr adopt` (`E-SHAPE-BYTES`, `E-SHAPE-FIELD`). ADR-21.2 excuses each document "that B's tree held in the Registry's storage, an Entry's or not". Cause, read: `Held.files` in `citations/held.py` keeps a path only if `registry.holds(path) or registry.follows(path)` | a defect, decided by the lead: the ruling refuses no unedited document "in any case"; narrow |
| 2 | 326654e3, which turned the build against AC-28, was undone upstream; `test_entries_relink.py::…[held-name]` still states old words | the test is to follow AC-28 |
| 3 | **A gap between two texts, for the contract's author.** Under `enforce = "new"` with `cited_from`, an unedited page renamed onto a name `main` still holds passes on the branch, with its `relink` line written, and is refused `E-CITE-FROM` once landed by squash (by merge and rebase it passes). A page deleted in one commit and put back byte for byte in the next is refused too. ADR-21.2 spares a Citation by the commit `git blame` gives its line; the drafted ruling refuses no unedited document "in any case". Verified by the judge at 5dad3b1e; `main` 0e2b4969 refuses both histories too | proposed text for ADR-21.2: "A Citation is grandfathered as well where its document is unchanged, as an Entry's text is: byte for byte one that B's tree held." It uses the comparison this build already makes. Until then it is no regression, and may follow dev7 if the contract says so |

## Questions for the owner

A question is written here with its recommendation and never waited for.

1. **May dev7 leave this to its release notes?** A repository whose default branch dev6 itself refuses with exit 2, because a registry's key was renamed past the hook, cannot move to schema 15 with the new build alone: it repairs the key with dev6 first. Recommendation: yes. It takes a commit that dev6's hook refused and a default branch red since; closing it needs a new rule on what a bump may carry. The notes' sentence: "Before you upgrade, `tessr check --tree default` with your present version should not exit 2; if it does, repair that first." Found by reading for two of its three ways out, run for the first.

The owner's side answers in `origin/owner/answers:ANSWERS.md`, read at each step.

**Answered on 2026-12-23:**

1. RUL-109, RUL-13 and RUL-38 stand: a declaration's commit holds no document it does not number. In place of the change, `setup declare` prints a commit that leaves those documents out, names them, and says to adopt them once the declaration has landed. It must run as printed. It builds on `contract/ledger-trust-2`, which lands first; it is not for dev7. Branch: `epic/check--declaration`.
2. A prefix changed twice before it lands: if no record decides it, the simplest rule that never leaves a citation as plain text in silence. A finding is enough, no rewrite is needed. It is being written into piece 3's contract.
3. A document that nobody edited, refused once after a shift or an exchange of names, with the line that clears it: accepted.

4. The upgrade: repaired by this epic, before everything else; where two lines compete, the one that never raises `max_lines` for the user in silence.
6. The upgrade is a pull request; the second review of the exchanged names is taken, its four blocking points for dev7, by their author.
5. The renamed files: D1 is repaired on `epic/check--renamed-build`; the held-name test is taken from `kleio/exchanged-names` 0043534d; the sentence on `cited_from` goes into dev7 once reviewed by someone who did not write it (with that reviewer now). `heph/exchanged-names` is not judged tonight unless pieces 1 and 2 are done.

The whole suite runs on GitHub: `gh api -X POST repos/CodeRoasted/tessera/actions/workflows/tests.yml/dispatches -f ref=<branch>` works from this session (`gh workflow run` is refused, being no REST call). Look first for a run already on the same commit.

## For `epic/numbers`

From piece 3's contract (`epic/check--falsified`, 062a2115: ADR-6.2, ADR-2.2, ADR-5.2, AC-276, the drafts AC-draft-afeeb4-1 to -6). A line that holds a refused citation *waits*: `fix` and `sync` write nothing on it.

1. `--sync-landing` (findings 2 and 19): `_grant_edits` and `layout.stale` leave out every edit on a waiting line, links included, before the grant is pushed. `_branch_landing` then judges the line as committed: a `confirm` line there would restate a proof that nobody gave. `_stale_planned` is the one place to filter stale rewrites.
2. In `_layout`, only the `stale =` line changes: it reads the working tree's configuration.
3. A draft can be granted while a citation of it stays provisional, `E-CITE-STALE` through the `map`: `--full-disk` and `draft stop` must not read that as an unfinished sync.
4. ADR-5.2 is yours, and the contract adds to it: `relink` and `retire` without `--now` judge the working tree's configuration in place of the default branch's, or the `next:` printed after an uncommitted prefix change is refused. Please accept it or say what to write instead, in your EPIC.md.
5. `registry move` and `registry migrate` refuse `E-MIGRATE-STATE`, before any write, while a line they would rewrite holds a refused citation. The refusal is in migrations/, this epic's; it touches service.py only where the plan is made.

For `epic/numbers`: `--sync-landing` carries another version of `tests/support/landed.py` than `--repairs-nine` and this epic's branches (blob b7a08fa3): both add the file, so the second to land conflicts. Please take the common one.

Taken from `epic/numbers`, not begun and handed off (`HANDOFF.md`): finding 27 (the count of debt, `citations/check.py`, AC-391; red tests in `test_adoption_debt.py`), group A's question 8 (`migrations/migrate.py`, AC-126), and whether the age of a debt and the start of a cite policy read a replace ref as a cut of the history.

## Changes outside the files owned

- `src/tessr/registries/adoption.py` (`adoptable_unregistered`) and five functions of `src/tessr/engine/service.py` (`_draft_citations`, `lazy_fetch` with `_lazy_scopes`, `_fetched_configuration`, `_move`, `_mentions`), on `epic/check--ready-audits` (piece 5a).
- `src/tessr/recovery/clear.py`, three lines, in the upgrade (piece 1).
- `src/tessr/foundation/gitio.py` and one line of `foundation/errors.py`, on `epic/check--ready-conflicts` (piece 3a): four git settings are fixed and four pathspec modes dropped in the environment of every git process that Tessera starts. The arguments do not change (AC-225).

## Ready

### 1. The move to the next schema

- **Branch and commit:** `epic/check--ready-schema-upgrade` 7c4bf796, which holds main be154a71. **Before it:** nothing.
- **Verdict:** accepted by a second judge who wrote none of it (`epic/check--judges`, `judges/schema-upgrade/second/REPORT.md`). The first judge had refused f547cd20.
- **Tests:** the whole suite on GitHub, run 51458344407: 10107 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed.
- **Not proved:** Windows, macOS, a hosted remote, the MCP door; caps other than `max_lines` by hand; `tessr draft stop` where no default branch is located; five planted faults that no test sees, their behaviour found right by hand.
- **It holds four drafted criteria** under provisional ids: AC-draft-1d70a7-1 (decided, not built: after dev7), AC-draft-3b2d9d-1, AC-draft-3b2d9d-2, AC-draft-6e5bb0-1. It changes RUL-208 and RUL-213 in docs/rulings.md as `contract/schema-upgrade` had them, and nothing more there.

For the pull request:

> A repository on schema 14 moves to schema 15 with the new tessr alone, by one changed line.
> 1. `schema = 15` is judged against history read through a reader of each released schema; no identity baseline is asked of it.
> 2. While the bump waits to land, one route is printed: its landing. No size cap offers to be raised, and `tessr draft stop`, `init` and `setup validate` say to land it.
> 3. A repair after a bump that landed with a defect, and a `tessr setup clear` begun with 0.1.0.dev6, read the older configuration.
> 4. A horizon set beside the bump, or at a commit of the older schema, can no longer hide a finding.
> 5. A registry that was never converged no longer keeps the bump from landing: `check` prints the way out.
> 6. A default branch newer than the tool is told so, once, and is never taken for a bump.
> 7. Judged on ten repositories made with 0.1.0.dev6, each printed line run as printed, and on 130 comparisons over 980 findings: no verdict changes but what AC-593 allows (one seed of thirteen was the instrument's own error). No slowdown.
> 8. `recovery/clear.py` changes by three lines; the rest is in citations/, config/, the doors and service.py.
> 9. For the release notes: repair a default branch that your present version refuses before you upgrade.
> 10. After the release: lines that still name `sync`, `adopt`, `relink` or `ledger reset` while the bump waits (AC-draft-1d70a7-1).

### 2. Renamed files under `enforce = "new"`

- **Branch and commit:** `epic/check--ready-renamed-files` 0edddc3f, which holds main be154a71. **Before it:** nothing. Trial merges, text only: with the upgrade's pull request and with `epic/numbers--ready-1a`, one conflict, in docs/acceptance-criteria.md; with `heph/exchanged-names`, none. After any of them, the drafted criteria go in the order of their provisional ids (`test_ac17_dogfooding`).
- **Verdict:** accepted by a second judge who wrote none of it (`epic/check--judges`, `judges/renamed-files/second/REPORT.md`). The first had refused 43a9f115 for one defect, now repaired.
- **Tests:** the whole suite on GitHub, run 51461569414: 9946 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed.
- **Not proved:** Windows, macOS, histories with foreign scopes, editor buffers. Of 17 faults planted in the last hunks, 7 were caught by the tests, 8 only by the judge's own scripts, 2 by nothing (only the first 256 files read; a file that is not `.md` in the storage): a gap of the tests, not a defect seen.
- **Known limits, older than the piece:** a clone cut at the horizon can refuse an old line in an edited page that the full clone passes; a row of the global registry moved in its file is refused for `cited_from`, as the contract speaks of a File registry alone.
- **It holds** the drafts AC-draft-26e73e-2 and -3 and RUL-draft-26e73e-4, as `contract/dated-places-2` had them at 4e204918. Exchanged names are not in it: they come on top, judged apart.

For the pull request:

> Under `enforce = "new"`, a document that nobody edited is never refused after a rename, however the branch lands, and nobody gains room by moving a file.
> 1. An entry is old when the baseline held it: by its number, by a text the ledger recorded for it, or by its first adoption (ADR-21.2).
> 2. A text the baseline held passes while it is unchanged, wherever it stands now, a document out of an excluded folder included.
> 3. A citation in an unedited file or row is never refused for `cited_from`, after a squash, a move onto a held name, or a file put back.
> 4. A move to a name that main still holds gets a notice and the line that lets it land by a merge or a squash.
> 5. Judged on 281 generated histories by an independent model (6,860 verdicts), landed six ways and read by a fresh, a shallow and a colleague's clone.
> 6. One difference remained: a clone cut at the horizon, which main has too.
> 7. The cost of an ordinary check is main's. The first `E-CITE-FROM` that `git blame` does not clear reads the baseline's tree once: about 5 s on 20,000 files or 800 MB of binaries.
> 8. One new module, `citations/held.py`; `rollout.py` and `check.py` change with it, `registries/index.py` by six lines.
> 9. For the release notes: with `cited_from` under `"new"`, give CI the full history.
> 10. After it: files that exchange names (`heph/exchanged-names`).

### 3. Nine findings of the audits

- **Branch and commit:** `epic/check--ready-audits` 849941db, which holds main be154a71. **Before it:** nothing. Trial merges, text only: clean with the upgrade, with `epic/check--ready-conflicts` and with `epic/numbers--ready-1a`; with the renamed files, one conflict in docs/user-guide-depth/014-entry-shapes.md (UGD-14): keep both sides' sentences. Both hold the same one-line commit of `rollout.py`.
- **Verdict:** accepted by a judge who wrote none of it, at 01eec059, on two conditions, both met since: one sentence of ADR-26.2.13 narrowed (849941db changes docs alone), and the suite green on the commit that lands (`epic/check--judges`, `judges/ten-findings/REPORT.md`).
- **Tests:** the whole suite on GitHub, run 51475543605: 9868 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed.
- **Not proved:** Windows, the editor and MCP doors, `check --propose`, declared foreign scopes during a repair; the cost with a cold engine is not resolved (6.4 and 7.4 s against 5.8 and 6.3 s, two runs each on a loaded machine). Of 32 planted faults the piece's tests catch 20; the 12 others are in `HANDOFF.md`.
- **A known flaw, new and rare:** a URL that ends in the project's own scope and an id, `http://e.com/priv::REQ-001`, is read as a citation under a strict registry, and `tessr fix` rewrites it.
- **It holds no drafted criterion.** It amends AC-131, 162, 180, 289, 298, 378, 381, 382, 424 and 466, and no ruling.

For the pull request:

> `check` and what it prints say the same as the commands that follow them: nine findings of the audits of the decision records.
> 1. `check` counts as adopted only a candidate that the commit hook would adopt; a duplicate, a taken number or a foreign id is a finding.
> 2. The diffs of `fix`, `fix renumber` and `fix name` are taken by `git apply`: no final newline, form feeds and odd separators included (UTF-8 files).
> 3. During a repair, or a move to Local mode, a refused fetch no longer hides the findings.
> 4. An id written after the project's own scope is judged as the bare id, and rewriters keep the scope.
> 5. A finding names a token as it is written, `DEC-001.2` and not `DEC-1.2`.
> 6. A field of addresses reads padded ids as the cited registry's policy says; a moved horizon is the baseline of citations as of entries.
> 7. A link in the title of a refused form no longer ends in an internal error; a move lists only the mentions it left.
> 8. Judged on 137 random sets of candidates against the real hook, 1,238 rewritten files applied by git, 74 generated histories against main.
> 9. `registries/adoption.py` and `engine/service.py`, of the epic of the numbers, change by 31 and 40 lines.
> 10. For the release notes: a padded id after the project's own scope is now reported; `tessr fix` corrects the common case.

### 4. A merge conflict across a code fence, and git settings that changed a verdict

- **Branch and commit:** `epic/check--ready-conflicts` 622848c1, which holds main be154a71. **Before it:** nothing. Trial merges, text only: clean with the nine findings; with the upgrade, the renamed files and `epic/numbers--ready-1a`, one conflict in docs/acceptance-criteria.md, where each adds drafts at the end: keep all, in the order of their provisional ids.
- **Verdict:** accepted by a second judge who wrote none of it, once the judge's own words on the limit were taken as written (`epic/check--judges`, `judges/falsified-a/second/REPORT.md`). The first had refused b8e8ab3c. Since the code that was judged, e16774d2, docs alone changed.
- **Tests:** the whole suite on GitHub, run 51480424449: 9807 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed. Of 23 planted faults, 17 are caught; three more ask for a test, three change nothing that was seen (`HANDOFF.md`).
- **Not proved:** Windows; an http fetch on git 2.34.1; a real gpg.
- **A stated limit:** in a guide that shows an example of a conflict, a conflict of git's over the fence's opening line can still pass (main too). A rule that closes it is written and tried, and handed off: it is intricate, and refused 8 honest documents of 26,354.
- **It holds** the drafts AC-draft-7099c5-1 and AC-draft-afeeb4-3, and no ruling. It changes `foundation/gitio.py` and one line of `foundation/errors.py`, which every domain shares.

For the pull request:

> An unresolved merge conflict no longer lands because it opens or closes a code fence, and no setting of the user's git changes what `check` answers.
> 1. A conflict is text only where one fenced block, or one raw HTML block, holds all of it. Otherwise `check` and the commit hook refuse it, whatever code its sides hold.
> 2. A guide may show a conflict, or one inside another, in one code block.
> 3. Where the markers stand in code, the message says how to show them as text.
> 4. `log.showSignature`, `log.diffMerges`, `i18n.logOutputEncoding` and `i18n.commitEncoding`, however they are set, and git's pathspec modes no longer reach the git processes that Tessera starts.
> 5. `git -c log.showSignature=true commit` over signed commits, or `git --literal-pathspecs commit`, no longer break the hook, nor the engine for the next command.
> 6. No argument is added to a git process: the way is the environment. A credential helper given by `git -c` still serves the engine that the command starts.
> 7. Judged on 64,185 generated merges, and on 37 ways of setting git under 2.43 and 2.34.1: main differs on 25, this build on none.
> 8. The cost of a check and of a commit is main's.
> 9. The limit is in the guide: after a merge that stops on a page that shows markers, look for the markers yourself.
> 10. Left out: a section moved in a file that itself moved, handed off with its code.

### 5. Ten more tests of the renamed files

- **Branch and commit:** `epic/check--ready-renamed-tests` d265e6de: 0edddc3f and tests alone, 232 lines in two files. **Before it:** the pull request of the renamed files (2).
- **Verdict:** no judge read them; they are asked for by the owner's side. Each passes on the build and was seen to fail with its fault planted: the eight that only the judge's scripts caught, and the two that nothing caught.
- **Tests:** the whole suite on GitHub, run 51481642785: 9956 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed.
- **To know:** two of them hold what the build does where ADR-21.2 decides nothing (a text, or a place, that an `exclude` left out at the baseline makes no entry old).

For the pull request:

> Ten tests for the renamed files under `enforce = "new"`, each for a fault that no test caught: files outside `docs/`, files that are not markdown, table rows, a storage moved since the baseline, more than 256 files, the horizon, one record kept for two commits, and what an exclude left out. No product code.

**All five are joined on `claudia/dev7-train`** (21c3b1cb, seen 2026-12-24 02:10 UTC; ours are #398, #401, #405 and #406, and the ten tests). The clash of #397 with #399 touches none of ours. The hook's contract merges into the train without a conflict; its build (3bf29fd2) conflicts in `citations/check.py`, so its repair must be tried on the train before it lands.

The join's one red test at 21c3b1cb (a page of #405's test that #401 rightly spares as a copy) is repaired by the owner's side at ecd8f7fe, with the same reading; `epic/check--join-repair` is not needed, its run cancelled as asked.

**On question 0b of `epic/numbers`** (their ledger contract against `test_a_drafted_adoption_whose_name_states_a_number_is_old_by_the_document_that_stated_it`, of our #401): this epic agrees with their recommendation. Our contract (ADR-21.2, AC-594) promises what is *old*, not who receives the number, so the refusal breaks nothing of ours. The test keeps its point up to the first `is_old`, on the drafted adoption; its last four lines, from `draft_stop` on, expect their refusal `E-ALLOC-LANDED` instead. It is theirs to change, with their rule.

## Next step

**The Founder's order of 2026-12-23, night: start nothing new; finish what is open; hand off the rest; then stop.** As of 2026-12-24 00:29 UTC:

1. Piece 5a: ready since 2026-12-24.
2. Piece 3a: ready since 2026-12-24.
3. Piece 4: its judge closes with two inventories; the designer writes one general rule for each root; the tester ends (`epic/check--hook-tests` 47fb562e holds the first three points); one repair on `epic/check--ready-hook`; one more judge. If that judge refuses, it is handed off.
4. The tests asked for on the renamed files: ready since 2026-12-24.
5. `Status: done`, and the page for the owner.

Handed off (`HANDOFF.md`): the rest of 3 (prefixes, waiting lines, the scope's URL, exchanged sections), finding 17, 5b, 5c, 6, 7, and what `epic/numbers` found in our files.
