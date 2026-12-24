Status: done

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`. `HANDOFF.md`: what is left to build. `HISTORY.md`: decisions and their reasons. `epic/check--judges`: every judge's report and instruments. **Last push due:** 2026-12-25 06:30 UTC.

## For the owner

### What a user gains

1. **The move to the next version is one changed line.** A project on 0.1.0.dev6 moves with the new tool alone, and no verdict changes on the way.
2. **A renamed document keeps its age.** Where a rule applies to new documents only, renaming or moving an old one no longer gets it refused, and nobody gains room by moving a file.
3. **An unresolved merge conflict no longer lands** because it crosses a code block.
4. **A user's own git settings no longer change what `check` answers,** or break the commit hook.
5. **What `check` prints matches what the next command does:** it counts no file as adopted that the hook would refuse for its number, its diffs are taken by `git apply`, and a refused fetch no longer hides the real findings.
6. **The commit hook says what the full check says about your own commit,** no less and no more (after dev7). A commit that breaks a citation in another file is told at once, not by CI; an old problem elsewhere no longer stops your commit.

### What was proved

Each of the six points was accepted by a judge who wrote none of the work, and each branch's whole suite is green on GitHub. Points 1 to 5 are on main since 05:27 UTC, joined with the pieces of the other epics (#408); that join's suite was green too (ecd8f7fe, run 51493939759). Point 6 waits on its own branch, `epic/check--ready-hook`, until #409 has landed.

### What was not proved

- Nothing ran on Windows or macOS, nor through the MCP door.
- The hook's judge read its build before main was merged into it; that merge changed no code of the hook, and its suite is green.
- No judge read the ten tests added for the renamed files; each was seen to fail with its fault planted.
- Of the faults the judges planted, the tests miss some: the lists are under `## Ready` and in `HANDOFF.md`.
- **One cost.** With point 6, a commit that changes a file under `.tessera/` takes the time of a full check: 5.3 s in this repository, against 0.7 s.
- **Two known flaws.** In a guide that shows an example of a merge conflict, a real one can still pass in one shape, as on main. And `tessr fix` can rewrite a web address that ends in the project's own scope and an id: rare, and new with point 5.
- What was not built at all: citations under a changed prefix, the line that `setup declare` prints, the rules for each configuration key in an upgrade, the speed with many registries, and the general search for a tree that two readers judge differently. The goal is therefore not reached in full.

### The first open risk

**A citation can still change its meaning in silence when a registry's prefix changes.** Under a refused prefix, `tessr fix` then `tessr sync` can turn a citation of one registry into a citation of another. Its contract is reviewed and its red tests are written; no code is. It is the first thing to build (`HANDOFF.md`, piece 3).

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade | **on main** since 2026-12-24 05:27 UTC, by #408 | `epic/check--ready-schema-upgrade` | 7c4bf796 |
| 2. Renamed files | **on main** since 2026-12-24 05:27 UTC, by #408; its ten added tests too | `epic/check--ready-renamed-files` | 0edddc3f |
| 3a. A conflict across a fence; git settings that change a verdict (findings 4, 38) | **on main** since 2026-12-24 05:27 UTC, by #408 | `epic/check--ready-conflicts` | 622848c1 |
| 3. What else falsifies a citation (1, 3, 6, the waiting line, a prefix changed twice) | contract final after two reviews; red tests written; not built: hand-off (`HANDOFF.md`) | `epic/check--falsified` | 062a2115 |
| 3b. Exchanged names | written upstream; second review at e5998882: 8 of 16 points closed, **four block** (`REVIEW-names-change-hands.md`). For its author; judged apart, after piece 2 | `contract/dated-places-2` | e5998882 |
| 4. The hook's one verdict | **ready**: accepted at 1589a227, brought up to main 14b9ff5f, whole suite green (run 51523730748); opens after #409 | `epic/check--ready-hook` | 7364f953 |
| 5a. The rest of the audits, nine findings | **on main** since 2026-12-24 05:27 UTC, by #408; its flaw on web addresses: `HANDOFF.md`, red test on `epic/check--url-own-scope-test` 72f46f5b | `epic/check--ready-audits` | 849941db |
| 5c. The class of each configuration key, in a repair and a bump (r2675g 14, 15) | contract and red tests written, no build: hand-off (`HANDOFF.md`) | `epic/check--audits`, `epic/check--keys-tests` | 5076b707, 9f40ead7 |
| 5b. The line of `setup declare` | contract written, not reviewed; not for dev7: hand-off | `epic/check--declaration` | 8ffb30a7 |
| 6. Many registries | red tests written: 28 of 44 fail today, all 44 pass with the older patch d and the shallow boundary in its key; not built: hand-off | `epic/check--many-tests` | 7cdf61c4 |
| 7. Search for a tree judged two ways | not started: hand-off | | |

## Questions for the owner

A question is written here with its recommendation and never waited for.

1. **May dev7 leave this to its release notes?** A repository whose default branch dev6 itself refuses with exit 2, because a registry's key was renamed past the hook, cannot move to schema 15 with the new build alone: it repairs the key with dev6 first. Recommendation: yes. It takes a commit that dev6's hook refused and a default branch red since; closing it needs a new rule on what a bump may carry. The notes' sentence: "Before you upgrade, `tessr check --tree default` with your present version should not exit 2; if it does, repair that first." Found by reading for two of its three ways out, run for the first.

## For the release notes of dev7

- Before you upgrade, `tessr check --tree default` with your present version should not exit 2; if it does, repair that first.
- Where the default branch already holds an unregistered file, a pull request that moves the repository to schema 15 is refused by a CI that runs the full check (`E-ENTRY-UNREGISTERED`), and the printed `tessr adopt` waits for the landing. The way out, which no line names: take that file out in the bump's commit, land it, then put the file back and adopt it. The commit hook passes such a bump. Seen by the reviewer of piece 1's contract on 7bd4fa74.
- Two detours that end: a never-converged registry with a file at or below a floor is told twice what to do before the bump lands; on a branch forked before the horizon its default branch declares, `check --tree HEAD` ends in `E-ENGINE-INTERNAL` until the default branch is merged (dev6 does the same).
- While the bump waits, some lines still name `sync`, `adopt`, `relink` or `ledger reset`, which wait too; after the upgrade, a horizon cannot be set at a commit of the older schema, and the refusal names one that passes; in a never-converged registry, undecided documents leave the tree for the bump, one refusal each, and a link to such a document must be taken out too; `tessr status` no longer knows the age of a debt older than the move.
- A padded id written after the project's own scope is now reported; `tessr fix` corrects the common case.
- With `cited_from` under `enforce = "new"`, give CI the full history.
- After a merge that stops on a page that shows conflict markers as an example, look for git's markers yourself.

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

### 6. The commit hook and the full check give one verdict

- **Branch and commit:** `epic/check--ready-hook` 7364f953, which holds main 14b9ff5f, with the first group landed and validated. **Before it:** nothing more. **It opens after #409,** whose main the owner's side brings in. The judge read 1589a227; since then one merge of main, whose one conflict was a sentence of ADR-8.2 (the criterion's final number). On 7364f953: `tessr check` in a full clone, 0 findings; the 161 hook tests pass. Whole suite, run 51519679010: 10924 passed and 24 slow, **1 failed**: `test_ac238_a_peer_that_reads_no_answer…`, not the hook's (next lines). The same commit again, unchanged, run 51523730748: 10925 passed and 24 slow, 26 skipped, 2 expected failures, none failed.
- **A test that fails now and then, for the owner's side:** `tests/engine/test_engine_silent_connection.py::test_ac238_a_peer_that_reads_no_answer_holds_the_stop_no_longer_than_the_5_s_write_bound`, "the engine never began to answer the peer's request" within 15 s. Three runs since the first group was joined: 51514346915 and 51519679010 here, and 51518103672 on `claudia/dev7-group2` d3e181c2, which does not hold the hook and passed in the run started four seconds later. **Its cause, found by the owner's side:** no race. Since #400, `literal` in `foundation/errors.py` calls `escaped` for each character, so that quoting a refused text of 16 MiB takes 3.8 s in place of 0.65 s. The repair comes with #409 (`heph/fast-escape`). This lead had not reproduced it (24 of 24 pass in the container).
- **With the second group,** `claudia/dev7-group2`: conflicts in `citations/check.py` (signature and docstring of `run`), `engine/service.py` (its two calls) and that sentence of ADR-8.2. `epic/check--hook-on-group2` 3c5bc1b7 shows how the code's four hunks are solved, on the group's older tip 7cbc4866; no judge read it. Its whole suite (run 51514346915): 11713 passed and 24 slow, 2 failed, neither by the hook: `test_ac17_dogfooding`, since #408 landed during the run and gave final numbers to drafts of that branch; and `test_ac238_a_peer_that_reads_no_answer…` (above). One thing to settle there: under `--changed --fetched` over a missing Ledger the base counts as one that no check can judge, so nothing is left out; `base_reach` takes `refreshed` where the tree takes `fetched and looked`. The hook never passes `--fetched`.
- **Verdict:** accepted by a third judge, who wrote none of it and wrote their own oracle from the contract (`epic/check--judges`, `judges/hook/second/REPORT.md`). An earlier build had been refused with nine cases. 1,510 generated commits, 822 from a green `HEAD`: no new finding passed and no innocent commit was refused; main's hook missed a finding in 32 of the 507 that were compared. 308 more commits on the first join (`epic/check--hook-on-train` 4181341a, whole suite green, run 51503180749): no difference.
- **Tests:** the whole suite on GitHub, run 51502669423 on 1589a227: 10271 passed in the six parallel parts, 24 in the slow part, 26 skipped, 2 expected failures, none failed.
- **What it costs:** an ordinary commit costs what it did. **A commit that touches a file under `.tessera/` takes the time of a full check: in this repository 5.3 s, against 0.7 s.** With 500 files listed as debt, 0.47 s against 0.26 s; over an old unbound entry in this repository, 1.1 s against 0.7 s.
- **Not proved:** the generated search ran `check --changed`, not the hook itself, which ran in the hand cases; `status` and `tessr fix` were not compared with main; accepted findings on a branch were covered by hand only; shallow clones; the 800-entry cost by the judge. Of 39 planted faults, 31 ran and 21 were caught; the ten others were tried on a few files only (`HANDOFF.md`).
- **Small deviations, none blocks:** `HANDOFF.md`, "Left by the hook".
- **Two of its merges,** 2fff7edc and 196259af, lack the attribution lines; left, since history is not rewritten.
- **It holds no drafted criterion of its own** and no ruling. It amends ADR-8.2, ADR-11, ADR-23, ADR-26.2.25.5, AC-74, AC-122, AC-294, AC-345, AC-392 and AC-393.

For the pull request:

> The commit hook refuses what the full check refuses, less what was there before your commit: no more and no less.
> 1. An old finding is known by what it is about, never by its words: an edit elsewhere that rewords it no longer refuses your commit.
> 2. A commit that breaks a citation in another file is told so by the hook, no longer by CI alone; so is one that makes an accepted finding stale.
> 3. A change under `.tessera/` judges the whole tree, and so does a commit over a `HEAD` that no check can judge.
> 4. Every file that an ignore item or a debt entry names is judged at each commit.
> 5. A clean merge is not refused for an accepted citation that the merge hook cannot judge; the `post-merge` hook judges it.
> 6. To accept a finding of your own commit, write `tessr:ignore` and a reason on its line, in the same commit. The guide says so.
> 7. `check --changed --debt` lists the debt of the changed files alone.
> 8. Judged on 1,510 generated commits against an independent oracle: no difference that lets something pass or refuses an innocent commit.
> 9. An ordinary commit costs the same; one that changes `.tessera/` costs a full check.
> 10. `citations/check.py` changes most; its judgement of what is old is one function, `caused`.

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

## Next step

**This session has stopped.** Nothing runs, everything is pushed. Next, by the owner's side: the hook after #409; then the first open risk above, from `HANDOFF.md`.
