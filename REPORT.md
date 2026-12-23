# Does the code do what ADR-1 to ADR-9 say?

Audit of `src/tessr` at `eac7a81` (`origin/main`), 2026-12-23. Nothing was corrected.

**Result.** 44 statements do not hold as written. I ran every trial below myself, in throwaway repositories with a local
bare remote. In 42 of them the code, or the code and the record, should change; in 2 the record alone. Correct these first:

- **Finding 1.** Following two printed `next:` lines makes Citations of one Registry cite another one, and `check` is green.
- **Finding 2.** `tessr sync` on a branch writes a `confirm` line that nobody confirmed, and a real break turns green.
- **Findings 5 to 9.** The guard against granting a number twice has five holes. The widest: any schema bump on `main` disarms it.
- **Findings 11 and 12.** The commit hook passes commits that turn `main` red, the loss of a numbered record included.
- **Finding 18.** One Latin-1 byte on a line that cites a draft crashes `tessr sync` after the number is granted.

How to read it: `ADR-001-*.md:511` is line 511 of the file of that name in `docs/adr`. Code paths start at `src/tessr/`.
**Proof** names the script in section 5, with its output. **Change** says which side should change.

## 1. Findings

### A. A silent wrong answer, or a number granted twice

**1. `tessr fix` under a refused prefix change rewrites Citations into another Registry.**
- Says: “each old token has exactly one rewrite: refusing it with that rewrite is a proof, never a guess” (`ADR-001-*.md:511`).
- Does: `former_error` (`citations/check.py:3731`) plans rewrites into the new prefix although `prefix_errors` (`:1953`) refuses
  it in the same run. After `adr` takes the prefix `RFC` and `rfc` takes `NEW`, `fix` writes `RFC-1` for `ADR-1`. The refusal's
  `next:` says to choose another prefix; `fix` then writes `NEW-1`. Two Citations of `ADR-1` now cite the RFC. Check and hook pass.
- Hurt: whoever renames a prefix and follows the printed lines. The old meaning survives only in git.
- Change: the code. Plan no rewrite into a refused prefix. Proof: P1.

**2. `tessr sync` on a branch writes a false `confirm` line.**
- Says: “Each line restates a proof the branch already holds … it is never a guess” (`ADR-006-*.md:192-193`).
- Does: `sync` rewrites the stale Citations, then computes the landing lines (`engine/service.py:5817`, `:5823`;
  `citations/check.py:4059`). The rewritten line now counts as new, so its untouched neighbour `ADR-1.3` seems to resolve, and
  `sync` appends `confirm ADR-1.3 Three Different`. That line also clears `other.md`, which nobody touched. `sync --plan` does not
  list it.
- Hurt: anyone who syncs a branch after a section was replaced. The break vanishes for the whole tree.
- Change: the code. Judge the landing lines before the rewrite, and show them in the plan. Proof: P2.

**3. A prefix change hides that a cited section was replaced.**
- Says: a Citation “must not silently start meaning whatever `ADR-3.2` holds today” (`ADR-006-*.md:7-8`); “No finding is
  hidden behind another” (`ADR-008-*.md:851`).
- Does: a token in a former prefix gets `E-CITE-STALE` alone. `tessr fix` rewrites it, and the new line means what the section holds
  now. Without the prefix change, the same tree gives `E-CITE-IDENTITY`.
- Hurt: a branch that lives across a prefix change and a restructure. Change: the code. Proof: P3, with its control.

**4. `tessr fix` clears the finding it says it left.**
- Says: a line that `tessr fix` rewrites “keeps that line's commit for each Citation left as written” (`ADR-006-*.md:20-23`).
- Does: `Attributor.carried` (`citations/identity.py:658`) knows only rewrites that come from a `section` line, not those that
  follow an exact move. `fix` prints `2 rewritten, 1 left`; the next `check` prints `0 findings`.
- Hurt: the author never makes the choice they were told remains. It happens on `main` too.
- Change: the code, and the record, whose sentence names only `section` lines. Proof: P4.

**5. A schema bump on `main` disarms the guard against a second Ledger.**
- Says: “A Ledger is never created where the history shows that one granted numbers” (`ADR-002-*.md:613`), read from the commit
  that declares the Registry (`:618`).
- Does: `declared_at` (`registries/converge.py:778`) reads a configuration of another schema as declaring nothing. The bump commit
  then passes for the declaration, and numbers landed before it are no evidence. In a fork, `tessr mint` grants `ADR-4`, which
  upstream had granted. Without the bump, the same fork is refused `E-ALLOC-ABSENT`. A configuration broken for one commit does the same.
- Hurt: contributors in a fork, and any fresh clone after a lost ref, until a number lands after the bump.
- Change: the code. An unreadable parent is not “does not declare”. Proof: P5.

**6. A `reused` entry that names a number's last deletion frees the number.**
- Says: “a removed number is never granted again, by `mint`, numbered adoption or a reset” (`ADR-005-*.md:291-292`).
- Does: `registries/converge.py:358` drops the number's removal, and nothing states it afterwards. The declaring commit passes,
  convergence prints no `removed`, and `tessr mint` grants `GG-3` again.
- Hurt: an owner who writes the table by hand, as `E-HISTORY-REUSED`'s `next:` asks. Old Citations then resolve to a new document.
- Change: the code (record the number removed, or refuse the entry); the refusal rule at `:354` needs the case. Proof: P6.

**7. A shallow clone skips the same guard for a File registry.**
- Says: `ADR-002-*.md:613`, as in 5.
- Does: `absent_evidence` (`registries/converge.py:794`) never checks that the history is whole. A directory Registry is stopped
  later by another read; a File registry is not (`:248`). A full clone refuses; a `--depth 1` clone grants `RUL-2` again.
- Hurt: shallow clones and CI jobs that mint, where only File registries lack their Ledger. Change: the code. Proof: P7.

**8. A clone behind `main` skips it too.**
- Says: “After a deleted ref, a fresh clone creates a new Ledger … only while no number has landed” (`ADR-002-*.md:773-774`).
- Does: the evidence is read at the last fetched `origin/main`. `confirm_default_branch` (`registries/allocator.py:491`) asks the
  remote for its branch and does not compare the commit. The clone grants `ADR-3`, already on the remote's `main`.
- Hurt: a colleague with an older clone, after a ref is lost. Change: the code; or the record adds “as last fetched”. Proof: P7.

**9. The Global registry has no such guard.**
- Says: “Every command that converges refuses `E-ALLOC-ABSENT`” (`ADR-002-*.md:624`).
- Does: its Ledger is built in a branch that never calls the guard (`registries/converge.py:962-972`; the one call is `:920`).
  A fork and a fresh clone each grant `TERM-2` again.
- Hurt: little, since a name's number is an internal handle. Change: the code, or a stated limit in the record. Proof: P8.

**10. One glossary row can hold two ids, with `check` green.**
- Says: “git keeps both rows, one line each, and `check` refuses a key kept twice” (`ADR-009-*.md:35-36`).
- Does: under `key = "text"` two clones write the same bytes, so git keeps one line. `GL-1` and `GL-2` are both `bound` to
  line 3. `_check_row` (`engine/service.py:5427`) looks for the key in the working tree, never in the Ledger.
- Hurt: a team glossary, whose Citations split between two permanent ids. Change: the code. Proof: P9.

### B. The gate passes what it should refuse

**11. The commit hook passes the deletion of a record that an earlier commit moved.**
- Says: `--changed` errors “are exactly the full check's errors in that set” of “what a change can have affected”
  (`ADR-008-*.md:549-550`).
- Does: `E-ENTRY-UNBOUND` is located at the path the Ledger records. The commit touches the newer path, so `in_scope`
  (`citations/check.py:4843`) drops the finding. Commit exit 0; `check --tree HEAD` exit 1.
- Hurt: a numbered record that others cite disappears with no line printed. Only a full check in CI catches it.
- Change: the code, and the criterion `AC-74` (`docs/acceptance-criteria.md:1123-1124`), whose “located in changed files” allows it. Proof: P10.

**12. The commit hook passes configuration changes that turn `main` red.**
- Says: “never a green that the merge turns red” (`ADR-008-*.md:96-97`); “the commit that changes a prefix carries the rewrite of
  every old token” (`:368-369`); “a configuration change can affect every finding, so `--changed` judges it as the full check does”
  (`ADR-026-*.md:2490-2491`).
- Does: `citations/check.py:4770-4773` widens `--changed` for some configuration changes only. A changed prefix, storage path or
  file-name template commits with exit 0, then `check --tree default` exits 1. A subagent saw the same with a new Registry, a removed
  ignore item, a removed moves file and one file left behind; I did not repeat those four.
- Hurt: the next person, who meets findings in files nobody touched.
- Change: the code. `tests/migrations/test_move_redeclare.py:232` relies on one such pass and must be kept in mind. Proof: P11.

**13. A new Citation of an unbound Entry passes the hook.**
- Says: “A Citation the change judges never passes without a verdict” (`ADR-008-*.md:568`).
- Does: `withheld_states` (`citations/check.py:2594`) keeps the Entry's error for a shallow clone only, never for `UNBOUND`.
- Hurt: an author who cites a record that is gone. Finding 11 leads there. Change: the code. Proof: P10.

**14. A commit that repairs the configuration can grant itself `links.untracked`.**
- Says: “a repair never grants itself leniency” (`ADR-008-*.md:884-885`); `links.untracked` “loosens judging” (`:518` on).
- Does: `LENIENT_LISTS` (`citations/check.py:1803`) lacks that key. The repair alone is refused `E-LINK-TARGET`; the repair that
  also adds the pattern passes, and no line says so.
- Hurt: the reviewer of a repair. Change: the code, and the key lists at `:878` of the record. Proof: P12.

**15. A schema bump can loosen its own judging by removing `cite_policy` or `lifetime`.**
- Says: “a commit judged by its own configuration never loosens it” (`ADR-008-*.md:182-183`).
- Does: `_bump_changes` (`citations/check.py:668`) compares neither key. The bump alone exits 1; with the key removed, 0.
- Hurt: the reviewer of a bump; the diff does show it. Change: the code, and the list at `:179-182`. Proof: P13.

**16. Under `cite_policy = "strict"`, a padded id after the repository's own scope is not judged.**
- Says: a token that would be a Citation but for its zeros is a finding; two exemptions keep it silent “and nothing else does”
  (`ADR-007-*.md:466-470`). `ADR-033-*.md:99` makes an own-scope id a local Citation.
- Does: `padded_pattern` (`citations/citations.py:169`) skips what follows `::`, and `:1289` drops it. `remote::ADR-0099.7` passes.
- Hurt: a `strict` repository, where a dead id passes. Change: the code. Proof: P14.

**17. A label syntax with `{label}` between two identity fields is accepted.**
- Says: it “is refused `E-CONFIG-SCHEMA`” (`ADR-004-*.md:327`).
- Does: `parse_syntax` (`documents/forms.py:195`) counts fields and ignores their order. `{PREFIX}.{label}.{n}` is `valid`.
- Hurt: a team that declares it. Change: the code. Proof: P15.

### C. A crash, or a grant followed by a refusal

**18. A non-UTF-8 byte on a citing line crashes `sync`, `registry move` and `fix`.**
- Says: the one Citation table serves every consumer, “`fix renumber`, `sync`” included (`ADR-007-*.md:363`).
- Does: the scan decodes with replacement (`documents/markdown.py:250`); `rewrite_spans` (`citations/citations.py:1397`) decodes
  strictly. `check` and `sync --plan` pass. `sync` pushes the number, rewrites some files, then dies `E-ENGINE-INTERNAL`.
  A second `sync` and `fix` die too. `registry move` leaves the same half-written tree.
- Hurt: any repository with one Latin-1 file that cites an id. Change: the code. Proof: P16.

**19. `sync` and `fix confirm` on a branch crash when a citing file has uncommitted lines.**
- Says: both append the landing's lines on a branch (`ADR-006-*.md:189-195`).
- Does: `Attributor.at_tree` (`citations/identity.py:617`) blames `B..`, so git reads the committed file with the working tree's line
  numbers: `file n.md has only 1 line`, `E-GIT`, exit 2. `sync` has already granted `ADR-3` and renamed the draft.
- Hurt: anyone who edits prose, then runs the `next:` that `check` printed. Change: the code. Proof: P17.

**20. Adopting a timestamp number hangs the engine after the grant.**
- Says: the adoption prints “one line per run of consecutive numbers the adoption skips” (`ADR-005-*.md:411`, `:419`).
- Does: `skipped_runs` (`registries/converge.py:195`) visits every integer of the gap, after the push (`engine/service.py:7152`).
  `ZK-202612231507.md` gives `E-ENGINE-LOST` after 91 s, exit 2, with the number and the counter already on the remote.
- Hurt: anyone whose notes are named by timestamp. Change: the code. Proof: P18.

**21. A link in a section's heading, with a duplicate label elsewhere in the file, blocks `check` for good.**
- Says: an Entry refused `E-FORM-LABEL` “keeps the nodes its form still reads” (`ADR-008-*.md:855`).
- Does: `_masked_titles` (`citations/identity.py:1590`) keeps the duplicates that `node_facts` (`:1503`) drops, and raises
  `E-ENGINE-INTERNAL`, exit 2. It still does once the repair has landed, because the bad commit is in the history.
- Hurt: the whole repository, after one bad commit landed past the hook. Change: the code. Proof: P19.

**22. A large `TESSR_MINT_RETRY_SECONDS` breaks every command, `engine stop` included.**
- Says: a value that is not a number of seconds is refused before any engine starts (`ADR-003-*.md:188-193`).
- Does: any finite value passes (`foundation/settings.py:36`). `9999999999` gives a Python traceback at `doors/client.py:163`, and
  every later command fails the same way with the variable unset, until the engine leaves by itself or is killed.
- Hurt: whoever means “never give up”. Change: the code; the record states the maximum. Proof: P20.

**23. A mint into a heading-row file that ends in an open code fence creates no Entry.**
- Says: “Mint appends a heading row at the end of the file” (`ADR-009-*.md:30`).
- Does: `_write_file_row` (`engine/service.py:5495`) never reads its result back. The mint prints `RM-2`, check and hook pass, and
  `tessr resolve RM-2` says `pending`.
- Hurt: the writer; the number is spent. Change: the code, before the grant. Proof: P21.

**24. `sync` grants a number at a path that `mint` refuses.**
- Says: no two paths compared may be equal under case folding (`ADR-004-*.md:53-58`).
- Does: `_final_path_refusal` (`engine/service.py:6463`) tests only that the exact path is free. `mint` is refused `E-MINT-EXISTS`;
  a draft's `sync` grants the same path, then the hook refuses the commit `E-FORM-PORTABLE`.
- Hurt: whoever drafts, the route set for agents. Change: the code; the record's sentence says “mint” only. Proof: P15.

**25. The hook adopts a record moved into another Registry's folder, then refuses the commit.**
- Says: “The hook adopts no file an existing Entry may own” (`ADR-005-*.md:573`). The next sentence covers one Registry only, and
  the code follows it (`registries/adoption.py:397`).
- Does: `git mv docs/adr/… docs/notes/…` under `adopt_on_commit` grants `NOTE-2` to the text of `ADR-1`, exit 1.
- Hurt: a number of the shared Ledger spent for good. Change: the code, or narrow the bold rule. Proof: P22.

**26. `retire --by` accepts a successor that is itself retired.**
- Says: “The successor must be bound … no chain can close on itself” (`ADR-005-*.md:559-562`).
- Does: `_successor` (`engine/service.py:7877`) ignores a retirement that landed and is not yet recorded. `ADR-2` retired by
  `ADR-1`, itself retired by `ADR-2`: exit 0, then `check` refuses the line. After `sync` the same command is refused.
- Hurt: an agent told that it succeeded. No loop reaches the Ledger. Change: the code. Proof: P22.

**27. A text-keyed mint can write a row that `check` refuses.**
- Says: “an empty key cell” is refused `E-FORM-ROWS` (`ADR-009-*.md:42`).
- Does: the title `<T>` reads as empty, but `row_text_key` (`documents/rows.py:511`) turns it into `section`. The number is granted,
  then `check` refuses the row. Hurt: a glossary of generic types. Change: the code, before the grant. Proof: P9.

**28. `ledger reset` would release an Entry that `mint` named itself.**
- Says: `parse(render(n, t)) = n` holds “for every number and title, proven” (`ADR-004-*.md:432-433`).
- Does: a number from 1900 to 2099 before a title opening with 01 to 12 reads as a date (`config/template.py:298`).
  `LOG-2026`, “10-year plan”, is minted and passes `check`; `ledger reset log --plan` lists it under `released`. I ran the plan only.
- Hurt: a Registry numbered from a year, on the day of a recovery. Change: both; `mint` refuses the name. Proof: P23.

### D. A wrong refusal, a hidden cause, a wrong plan

**29. Two accepted configuration changes hide the real finding behind a refusal of the change itself.**
- Says: a repair “is judged by its own configuration” (`ADR-008-*.md:874`), a change of mode too (`:991`), and “No finding is
  hidden behind another” (`:851`).
- Does: when the tree cites an unknown id, `check` fetches first (`engine/service.py:3971`, `:4365`), and that fetch reads the old
  configuration. A repair is refused with “repair .tessera/registries.toml and land it”; a move to Local mode is told to set the two
  keys it has just set. `--fetched` shows the true `E-CITE-UNKNOWN`.
- Hurt: whoever repairs `main`, in a loop. Change: the code. Proof: P24 (repair), P12 (mode).

**30. “The move first, then the edit” does not work for a debt file on a branch.**
- Says: “A move that also edits is two commits, the move first” (`ADR-008-*.md:721-722`).
- Does: `moved_debt_files` (`citations/check.py:1300`) compares with `HEAD`, where the old path is already gone. The second commit and
  the merge are refused for debt already accepted.
- Hurt: an owner who follows the record. Change: the record (“the move landed first”), and the `next:`. Proof: P12.

**31. A recorded section move does not cover a file that also moved.**
- Says: the Citation is `E-CITE-STALE`, “with its exact fix, in every tree that holds both the step and the line”
  (`ADR-006-*.md:242-243`).
- Does: `_unreached` (`citations/identity.py:2398`) reads `confirm` lines and never `section` lines, so a later branch gets
  `E-CITE-IDENTITY`, a question already answered. If the file did not move, the exact fix comes.
- Hurt: each later branch. Change: the code. Proof: P25, with its control.

**32. `tessr setup horizon` writes a start that `check` refuses.**
- Says: it writes “after the checks below” (`ADR-006-*.md:599`); the criterion `AC-352` says refused “before any write”
  (`docs/acceptance-criteria.md:8291-8300`).
- Does: `setup_horizon` (`engine/service.py:10351`) does not check the commit. It exits 0, prints a commit line, then `check` gives
  `E-CHECK-START`. Hurt: a dead end; nothing unsafe lands. Change: the code. Proof: P26.

**33. Connections with no proof still cost a thread each.**
- Says: the engine “defends its availability against connections that have not proved the key”; a thread each was the bill to end
  (`ADR-003-*.md:92-103`).
- Does: a whole head gets a thread, and after the 403 `_drain` (`engine/engine.py:1322`) waits up to 5 s for a body that never comes.
  900 such connections: 904 threads and +30 MB. 900 unfinished heads, the only flood tested: 4 threads. Commands still answered.
- Hurt: an account on a shared machine, by its process limit. Change: the code; or the record limits its promise. Proof: P27.

**34. `sync --plan` says “nothing to sync”, then `sync` rewrites Citations.**
- Says: the plan lists “every Citation and link it would rewrite” (`ADR-002-*.md:552-554`).
- Does: with a prefix change not yet landed, the plan judges by `main`'s configuration (`engine/service.py:6214`) and the run by the
  tree's own (`:3758`). Three rewrites are not announced. Hurt: whoever reviews the plan. Change: the code. Proof: P28.

**35. Convergence lets `[global]` take the key of a Registry that owns active numbers.**
- Says: it refuses “to drop a Registry that still owns an active number” (`ADR-001-*.md:16-17`).
- Does: `_check_unaccepted` (`registries/converge.py:714`) returns when the key names any Ledger, `[global]`'s included. `check --tree
  staged` refuses the tree; landed anyway, it converges, and names are granted on the decision records' Ledger.
- Hurt: a team whose change lands past the gate. Change: the code. Proof: P29.

### E. Minor

| # | The record says | The code does | Hurt | Change | Proof |
|---|---|---|---|---|---|
| 36 | `fix --plan` prints a diff “which `git apply` applies” (`ADR-008-*.md:591-592`) | a rewritten last line with no final newline gives `corrupt patch` (`migrations/migrate.py:217`) | who applies the plan | code | P24 |
| 37 | “Every reader reads the one table” (`ADR-007-*.md:41`) | terminal links skip `remote::ADR-1`, which the editor links (`citations/navigation.py:445`) | a missing link | code | P30 |
| 38 | verdicts are “a function of the repository, not of a user's git settings” (`ADR-006-*.md:831`) | with `log.diffMerges=off`, a merge that repairs a line stays refused until the index is deleted (`citations/identity.py:613`) | a user with that rare setting | code | P31 |
| 39 | “Every command works with no engine running” (`ADR-003-*.md:923`) | at a non-ASCII path of 2 942 bytes the engine closes its own client's head as too large (`foundation/wire.py:87`): `E-ENGINE-UNREACHABLE` | very long paths | either | P32 |
| 40 | a finding on a padded Citation “names the token as written” (`ADR-007-*.md:38-39`) | `E-CITE-STALE` names `ADR-1.2` where the file holds `ADR-001.2` (`citations/check.py:3731`) | who searches for the token | code | P33 |
| 41 | `registry move` rewrites every debt entry it renames (`ADR-008-*.md:722-724`) | it does, then prints that the line “names an old path (not rewritten)” (`doors/cli.py:3268`) | who edits a right line | code | P12 |
| 42 | the evidence is a number “that D's tree does not state” (`ADR-002-*.md:620-621`) | D's tree is read at today's folder, so a folder moved before the first convergence is refused as a fork (`registries/converge.py:794`) | a first install | code | P34 |
| 43 | the language server's references carry the kind `link` (`ADR-007-*.md:323`, `AC-517`) | they carry a place and no kind (`doors/lsp.py:1056`); the protocol has no such field | a reader | record | P30 |
| 44 | a history cut by “a replace ref” is refused `E-RESOLVE-SHALLOW` (`ADR-005-*.md:441`) | replace refs are ignored and the true history is read (`registries/trees.py:596`), which is better | a reader | record | P22 |

## 2. Statements that matter and that no test holds

I put the ten mutations below into one copy of the repository and ran the test files most likely to notice them: 1 000 tests ran, in
69 files. 999 passed and 1 failed, a test of the reinstalled package that fails here on the original code too. The whole suite was too slow to run over the mutants here, so a file I did not pick may still
hold one of them. Subagents saw the behaviour in a trial for all but number 4, which was read in the code only, and searched
`tests/` for an assertion.

| # | Statement | Code | What I changed, and no test noticed | If it broke |
|---|---|---|---|---|
| 1 | The engine listens on `127.0.0.1` (`ADR-003-*.md:109`) | `engine/engine.py:1763` | the address, to `0.0.0.0` | the port opens to the network in silence, and finding 33 becomes remote |
| 2 | A repair takes every loosening key from the last valid configuration (`ADR-008-*.md:876-885`) | `citations/check.py:1803-1829` | only `citations.exclude` kept | a repair silences `history`, `debt`, `check_links`, shapes and `policy` for itself |
| 3 | The guard against a second Ledger covers a File registry (`ADR-002-*.md:613-621`) | `registries/converge.py:794` | File registries skipped | each fork grants its rulings' numbers again |
| 4 | A number landed, then deleted, is still evidence (`ADR-002-*.md:620`) | `registries/converge.py:794` | only the newest commit read | a fork grants again |
| 5 | A rewriter keeps the repository's own scope: `tessr::ADR-10` is a local Citation (`ADR-033-*.md:99`; `ADR-007-*.md:363`) | `citations/citations.py:1290` | the span starts at the scope | `fix`, `sync` and `registry migrate` strip scopes from the text |
| 6 | A repair is judged in full by the hook (`ADR-026-*.md:2490-2491`) | `citations/check.py:4773` | the condition removed | a repair hides the older findings of its tree |
| 7 | A link to a directory needs a tracked file in it (`ADR-008-*.md:482-485`), under `--changed` too (`:549`) | `citations/links.py:229-234` | parent folders not looked at | the hook passes dead folder links |
| 8 | Convergence refuses a name that is not portable (`ADR-004-*.md:59`) | `registries/converge.py:76-78` | the refusal removed | a Ledger adopts a file that Windows cannot check out |
| 9 | Ages and grant days count to the committer date (`ADR-001-*.md:464-465`) | `registries/granted.py:27-47` | the author date read | wrong days on rebased commits |
| 10 | `sync` leaves a directive's line alone (`ADR-007-*.md:228-229`), in an untracked file too | `citations/citations.py:941` | directives ignored there | `sync` rewrites a line the author marked |

## 3. Statements checked and true

The subagents checked more than a hundred. The ones a user relies on most, each by a trial unless marked:

- **Numbers.** 30 mints at once from 3 clones gave 30 ids. An engine killed after its push loses no number and grants none twice.
  A rewound or deleted Ledger ref is `E-ALLOC-REGRESSION` for a clone that had seen it. A remote that always refuses gets two
  pushes, then exit 2.
- **Engine.** Twelve cold clients start one engine. `engine.json` is 0600. A wrong `Host` or a missing proof gives 403. A copied or
  moved clone gets the right engine.
- **Configuration.** A branch's own `citations.exclude`, `check_links` and `policy` give it no leniency. A Registry with active
  numbers cannot be removed (finding 35 is the exception). Another schema gives one error, at `schema`.
- **Identity.** A swap of two unedited sections is followed. Two exact copies are a break, never a pick. 23 git settings change no
  verdict (finding 38 is the exception).
- **Citations.** Token boundaries, code spans, front matter, directives and link destinations read as written. `brief`, the MCP
  door and the language server list the same places.
- **Adoption.** Removed numbers are recorded and refused everywhere. The first adoption ignores untracked and edited files.
- **Gate.** Shallow and grafted clones exit 2 before judging. Conflict markers are refused. `check` and every `--plan` tried wrote
  no file and no ref.

## 4. Inferred, not proved

- In finding 29, the path through the fetch is read in the source; that `--fetched` gives the right answer supports it.
- Linked worktrees keep separate high-water marks, so after a rewind one of them can grant a number again. A subagent saw it. UG-10
  says that a worktree is like a clone, so it may be intended.
- An own-scope Provisional id (`remote::ADR-draft-…`) seems to be left dangling by `sync`, with `check` silent.
- `TESSR_ENGINE_IDLE_SECONDS=0.0001` is accepted, and the engine can leave before it serves (seen once, at the end of P20).
- A deleted `clone-id` seems to lock every command out until the engine's idle exit (seen once by a subagent).
- An unstaged change of mode seems to make `check --tree staged` refuse an index it does not touch (seen once by a subagent).

## 5. Proofs

Each block is what I ran, then what it printed; `…` marks a cut line. Notices about hooks, stamps and blank lines are left out.
Lines that only load the helpers are left out too. `$S` is a scratch folder and `$S/newrepo.sh <dir>` makes a bare remote and a
clone `w` with the Registry `adr`:

````sh
# $S/env.sh: puts this checkout's tessr on PATH (an editable install), GIT_CONFIG_GLOBAL on a file with a name and an email
# $S/newrepo.sh, after loading it:
mkdir -p "$1"; cd "$1"; git init -q --bare -b main remote.git; git clone -q remote.git w; cd w; git checkout -q -b main
mkdir -p docs/adr
printf '# ADR-001 — First\n\n## 1. One\n\nText one.\n\n## 2. Two\n\nText two.\n' > docs/adr/ADR-001-first.md
printf '# ADR-002 — Second\n\nSee ADR-1.2.\n' > docs/adr/ADR-002-second.md
git add -A; git commit -qm base; git push -q -u origin main; git remote set-head origin main
tessr init --defaults >/dev/null; git add -A; git commit -qm "Declare Tessera registries"; git push -q origin main; tessr init >/dev/null
# helpers; D is the trial's folder:
new(){ D=$S/me/t/$1; rm -rf $D; $S/newrepo.sh $D >/dev/null 2>&1; cd $D/w; }
fork(){ git clone -q --bare $D/remote.git $D/$1.git; git clone -q "${@:2}" file://$D/$1.git $D/$1; cd $D/$1; }
c(){ git add -A; git commit -qnm "$1"; }; p(){ c "$1"; git push -q origin HEAD:main; }
# P2 to P4, P17, P19, P25, P26 and P31 start in a new repository made this way.
````

**P1.**

````sh
# self-contained: bash f1.sh <new dir>
rm -rf $1; $S/newrepo.sh $1 >/dev/null 2>&1; cd $1/w
printf '# First decision\n\nText.\n' > docs/adr/ADR-001-first.md; printf '# Second decision\n\nSee ADR-1.\n' > docs/adr/ADR-002-second.md
sed -n '/^\[registries.adr\]/,$p' .tessera/registries.toml | sed 's/registries\.adr/registries.rfc/;s/"ADR"/"RFC"/;s#docs/adr#docs/rfc#;s/Architecture decision records/RFCs/' > b; cat b >> .tessera/registries.toml; rm b
mkdir docs/rfc; printf '# An RFC\n\nIt follows ADR-1.\n' > docs/rfc/RFC-001-r.md; git add -A; git commit -qm add --no-verify; git push -q; tessr setup converge
tessr check | head -1
echo "## 1. rfc -> NEW, adr -> RFC in one edit"; sed -i 's/prefix = "RFC"/prefix = "NEW"/; s/prefix = "ADR"/prefix = "RFC"/' .tessera/registries.toml
tessr check | grep -A1 error; tessr fix; cat docs/rfc/RFC-001-r.md
echo "## 2. the refusal's next: choose another prefix (adr -> DEC)"; sed -i 's/prefix = "RFC"/prefix = "DEC"/' .tessera/registries.toml
tessr check | grep -A1 error; tessr fix; echo "## 3"; tessr check
git add -A; git commit -qm "Rename prefixes"; echo "commit hook exit $?"; tail -n1 docs/adr/ADR-002-second.md docs/rfc/RFC-001-r.md; tessr resolve NEW-1; tessr system engine stop
````

````
created ledger rfc refs/tessera/alloc/rfc
adopted 1 in rfc
✓ 0 findings
## 1. rfc -> NEW, adr -> RFC in one edit
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:3:5: ADR-1 is written in ADR, a former prefix of registry adr, whose prefix is RFC; expected RFC-1, found ADR-1.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/rfc/RFC-001-r.md:3:12: ADR-1 is written in ADR, a former prefix of registry adr, whose prefix is RFC; expected RFC-1, found ADR-1.
  next: tessr fix
tessr: error[E-CONVERGE-PREFIX]: registries.adr.prefix: the prefix RFC is recorded by the registry rfc, whose ledger refs/tessera/alloc/rfc granted its ids under it; expected a prefix no other ledger records, found prefix = "RFC"…
  next: choose another prefix
wrote docs/adr/ADR-002-second.md (not committed)
wrote docs/rfc/RFC-001-r.md (not committed)
fixed: 2 rewritten, 1 left (each offers a choice or no rewrite: tessr check lists them)
next: git add docs/adr/ADR-002-second.md docs/rfc/RFC-001-r.md
# An RFC
It follows RFC-1.
## 2. the refusal's next: choose another prefix (adr -> DEC)
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:3:5: RFC-1 is written in RFC, a former prefix of registry rfc, whose prefix is NEW; expected NEW-1, found RFC-1.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/rfc/RFC-001-r.md:3:12: RFC-1 is written in RFC, a former prefix of registry rfc, whose prefix is NEW; expected NEW-1, found RFC-1.
  next: tessr fix
wrote docs/adr/ADR-002-second.md (not committed)
wrote docs/rfc/RFC-001-r.md (not committed)
fixed: 2 rewritten, 0 left
next: git add docs/adr/ADR-002-second.md docs/rfc/RFC-001-r.md
## 3
✓ 0 findings
commit hook exit 0
==> docs/adr/ADR-002-second.md <==
See NEW-1.
==> docs/rfc/RFC-001-r.md <==
It follows NEW-1.
NEW-1	docs/rfc/RFC-001-r.md:1-3	bytes 0-28	bound
````

**P2.**

````sh
printf '\n## 3. Three\n\nText three.\n' >> docs/adr/ADR-001-first.md; sed -i 's/See.*/None./' docs/adr/ADR-002-second.md; p base
git checkout -qb feat; echo 'See ADR-1.2 and ADR-1.3.' > notes.md; echo 'Elsewhere, ADR-1.3.' > other.md; c cite; git checkout -q main
printf '# ADR-001 — First\n\n## 1. One\n\nText one.\n\n## 3. Different\n\nOther body.\n\n## 4. Two\n\nText two.\n' > docs/adr/ADR-001-first.md; p restructure
git checkout -q feat; git merge -q --no-verify -m merge main >/dev/null 2>&1
echo "-- before"; tessr check 2>&1 | grep -o '^tessr: error.*cites "[A-Za-z]*"'; echo "-- plan"; tessr sync --plan | grep -v '^ '; echo "-- sync"; tessr sync | grep 'rewrote\|appended'
tessr check | head -1; git add -A; git commit -qm synced; echo "hook $?"; git checkout -q main; git merge -q --no-ff -m land feat; tessr check --tree HEAD | head -1; cat notes.md other.md .tessera/moves
````

````
-- before
tessr: error[E-CITE-STALE]: notes.md:1:5: ADR-1.2 cites "Two"
tessr: error[E-CITE-IDENTITY]: notes.md:1:17: ADR-1.3 cites "Three"
tessr: error[E-CITE-IDENTITY]: other.md:1:12: ADR-1.3 cites "Three"
-- plan
read from origin (not fetched): default branch main unchanged
configuration: default branch at 39d744c5c4f3
would rewrite stale ADR-1.2 -> ADR-1.4 at notes.md:1:5
digest e3bab1bfcd73e78e
-- sync
rewrote stale ADR-1.2 -> ADR-1.4 at notes.md:1:5
appended to .tessera/moves for the landing of ADR-1.3: confirm	ADR-1.3	Three	Different	fa89af68dee12923219b3855b9a1b6273b16caea
✓ 0 findings
hook 0
✓ 0 findings
See ADR-1.4 and ADR-1.3.
Elsewhere, ADR-1.3.
confirm	ADR-1.3	Three	Different	fa89af68dee12923219b3855b9a1b6273b16caea
````

**P3.**

````sh
echo 'We follow ADR-1.2 here.' > base.md; echo 'none' > docs/adr/x; rm docs/adr/x; p base
git checkout -qb feat; echo 'We follow ADR-1.2 here.' > n.md; c cite; git checkout -q main
sed -i 's/^## 2. Two$/## 2. Fresh/; s/^Text two.$/Other./' docs/adr/ADR-001-first.md; sed -i 's/ADR-1.2/ADR-1/' base.md docs/adr/ADR-002-second.md; p "section 2 replaced"
[ "$1" = noprefix ] || { sed -i 's/prefix = "ADR"/prefix = "DEC"/' .tessera/registries.toml; p prefix; tessr init >/dev/null 2>&1; tessr fix >/dev/null; p rewritten; }
tessr check --tree HEAD | head -1
git checkout -q feat; git merge -q --no-verify -m merge main >/dev/null 2>&1; tessr check 2>&1 | grep -A1 'error\['; [ "$1" = noprefix ] && exit
tessr fix; cat n.md; git add -A; git commit -qm fixed; echo "hook $?"; tessr check --tree HEAD | head -1
````

````
✓ 0 findings
tessr: error[E-CITE-STALE]: n.md:1:11: ADR-1.2 is written in ADR, a former prefix of registry adr, whose prefix is DEC; expected DEC-1.2, found ADR-1.2.
  next: tessr fix
wrote n.md (not committed)
fixed: 1 rewritten, 0 left
next: git add n.md
We follow DEC-1.2 here.
hook 0
✓ 0 findings
````

**P3 control.**

````sh
# the script of P3, called with the argument: noprefix
````

````
✓ 0 findings
tessr: error[E-CITE-IDENTITY]: n.md:1:11: ADR-1.2 cites "Two"; commit aef8a12e1b51 (T) gives ADR-1.2 the title "Fresh" and a different body, so Tessera cannot prove it is the same section; expected "Two", found "Fresh".
  next: if the section moved: tessr fix renumber --plan ADR-1.2=<its new address>; if it is the same section renamed: tessr fix confirm --plan ADR-1.2
````

**P4.**

````sh
printf '\n## 3. Three\n\nText three.\n' >> docs/adr/ADR-001-first.md; echo 'See ADR-1.2 and ADR-1.3.' > notes.md; p base
printf '# ADR-001 — First\n\n## 1. One\n\nText one.\n\n## 3. Different\n\nOther body.\n\n## 4. Two\n\nText two.\n' > docs/adr/ADR-001-first.md
tessr check 2>&1 | grep -o '^tessr: error.*cites "[A-Za-z]*"'; tessr fix; tessr check | head -1; git add -A; git commit -qm x; echo "hook $?"; tessr check --tree HEAD | head -1; cat notes.md
````

````
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 cites "Two"
tessr: error[E-CITE-STALE]: notes.md:1:5: ADR-1.2 cites "Two"
tessr: error[E-CITE-IDENTITY]: notes.md:1:17: ADR-1.3 cites "Three"
wrote docs/adr/ADR-002-second.md (not committed)
wrote notes.md (not committed)
fixed: 2 rewritten, 1 left (each offers a choice or no rewrite: tessr check lists them)
next: git add docs/adr/ADR-001-first.md docs/adr/ADR-002-second.md notes.md
✓ 0 findings
hook 0
✓ 0 findings
See ADR-1.4 and ADR-1.3.
````

**P5.**

````sh
bump(){ sed -i "s/^schema = .*/schema = $1/" .tessera/registries.toml; git commit -qnam "$2"; git push -q origin main; }
for bumped in no yes; do
echo "##### schema bump in history: $bumped"; new t4$bumped
tessr mint adr "Third"; git add docs; git commit -qnm "land ADR-3"
if [ $bumped = yes ]; then
  # the same history as a project that crossed a schema bump: every commit before the last holds schema 14
  git filter-branch -f --tree-filter '[ ! -f .tessera/registries.toml ] || sed -i "s/^schema = 15/schema = 14/" .tessera/registries.toml' HEAD >/dev/null 2>&1
  git push -qf origin main; bump 15 "Schema 15"
else git push -q origin main; fi
git log --format='%h %s' --reverse | while read h s; do echo "$h $(git show $h:.tessera/registries.toml 2>/dev/null | head -1) | $s"; done
tessr mint adr "Unlanded"
fork f; echo "-- fork"; tessr mint adr Mine; echo "exit $?"
done
echo "##### C broken"; new t4c
tessr mint adr Third; git add -A; git commit -qnm "ADR-3"; bump '"15' typo; bump 15 "typo fixed";  tessr mint adr "Unlanded"; git log --oneline | cat
fork f; echo "-- fork"; tessr mint adr Mine; echo "exit $?"
````

````
##### schema bump in history: no
ADR-3	docs/adr/ADR-003-third.md
a69c36d  | base
70745b3 schema = 15 | Declare Tessera registries
d439753 schema = 15 | land ADR-3
ADR-4	docs/adr/ADR-004-unlanded.md
-- fork
tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/adr: origin holds no ledger of registry adr, though the default branch added ADR-3 at d439753bf64e after declaring the registry at 70745b39b29a: a ledger granted it on another remo…
  next: git remote rename origin fork && git remote add origin <the URL of the repository you forked> && git fetch origin && git remote set-head origin --auto && tessr system fetch
exit 1
##### schema bump in history: yes
ADR-3	docs/adr/ADR-003-third.md
89b9e2e  | base
c193f14 schema = 14 | Declare Tessera registries
343e7a9 schema = 14 | land ADR-3
11bcd2c schema = 15 | Schema 15
ADR-4	docs/adr/ADR-004-unlanded.md
-- fork
ADR-4	docs/adr/ADR-004-mine.md
exit 0
##### C broken
ADR-3	docs/adr/ADR-003-third.md
ADR-4	docs/adr/ADR-004-unlanded.md
a65ec5d typo fixed
136786c typo
d1926f0 ADR-3
7f3d4eb Declare Tessera registries
cd73a74 base
-- fork
ADR-4	docs/adr/ADR-004-mine.md
exit 0
````

**P6.**

````sh
decl(){ printf "\n[registries.%s]\nprefix = \"%s\"\ntitle = \"G\"\ncounter_start = 1\ncheck_links = false\n\n[registries.%s.storage]\nkind = \"directory\"\npath = \"%s\"\nfile_name = \"%s\"\n" $1 $2 $1 "$3" "$4" >> .tessera/registries.toml; }
raw(){ git add -A; git commit -qnm "$1"; git push -q origin main; }
new n2; mkdir docs/n; for i in 1 2; do echo "# $i" > docs/n/GG-$i.md; done
echo A > docs/n/GG-3.md; raw a; git rm -q docs/n/GG-3.md; raw d1; D1=$(git rev-parse HEAD)
echo B > docs/n/GG-3.md; raw b; git rm -q docs/n/GG-3.md; raw d2; D2=$(git rev-parse HEAD)
decl gg GG docs/n '{PREFIX}-{n}.md'; cp .tessera/registries.toml ../c
for c in $D1 $D2; do cp ../c .tessera/registries.toml; printf '\n[registries.gg.reused]\n3 = "%s"\n' $c >> .tessera/registries.toml
 echo "See GG-3." > c.md; git add -A; git commit -m decl 2>&1 | grep error; git reset -q; rm c.md; done
git add -A; git commit -qm decl; echo "commit $?"; git push -q origin main
tessr setup converge --plan; tessr setup converge; tessr mint gg New; echo "exit $?"
````

````
tessr: error[E-CITE-REMOVED]: c.md:1:5: GG-3 was removed from registry gg by commit e2744422c7fb; expected an id that resolves, found GG-3 removed by e2744422c7fb.
tessr: error[E-CITE-UNKNOWN]: c.md:1:5: GG-3 was never allocated in registry gg; expected an id up to GG-2, found GG-3.
commit 0
would create ledger gg refs/tessera/alloc/gg
would adopt 2 in gg
configuration: default branch at f188e95a4195
created ledger gg refs/tessera/alloc/gg
adopted 2 in gg
GG-3	docs/n/GG-3.md
exit 0
````

**P7.**

````sh
echo "##### D file registry only, shallow"; D=$S/me/t/t3d; rm -rf $D; mkdir -p $D; cd $D; git init -q --bare -b main remote.git; git clone -q remote.git w 2>/dev/null; cd w; git checkout -qb main; git config user.name T; git config user.email t@e
mkdir -p docs .tessera; printf '# Rulings\n' > docs/rulings.md;
cat > .tessera/registries.toml <<'P'
schema = 15

[project]
name = "w"
scope = "remote"

[allocator]
remote = "origin"

[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
P
git add -A; git commit -qm D; git push -qu origin main; git remote set-head origin main; tessr setup converge; tessr mint rul One; git add -A; git commit -qm "land RUL-1"; git push -q origin main; tessr mint rul Unlanded
fork f; echo "-- full fork"; tessr mint rul Mine; echo "exit $?"
fork s --depth 1; echo "-- shallow fork"; tessr mint rul Mine; echo "exit $?"
````

````
##### D file registry only, shallow
created ledger rul refs/tessera/alloc/rul
RUL-1	docs/rulings.md
RUL-2	docs/rulings.md
-- full fork
tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/rul: origin holds no ledger of registry rul, though the default branch added RUL-1 at f7c02abbf91f after declaring the registry at 12d2b62a120c: a ledger granted it on another remo…
  next: git remote rename origin fork && git remote add origin <the URL of the repository you forked> && git fetch origin && git remote set-head origin --auto && tessr system fetch
exit 1
-- shallow fork
RUL-2	docs/rulings.md
exit 0
````

**P7, a clone behind.**

````sh
echo "##### E stale clone"; new t3e; git clone -q file://$D/remote.git $D/w2; tessr mint adr Three; git add -A; git commit -qm 3; git push -q origin main; tessr mint adr Unlanded; git --git-dir=$D/remote.git update-ref -d refs/tessera/alloc/adr; cd $D/w2;  git config user.name T; git config user.email t@e; tessr mint adr Mine; echo "exit $?"
````

````
##### E stale clone
ADR-3	docs/adr/ADR-003-three.md
ADR-4	docs/adr/ADR-004-unlanded.md
ADR-3	docs/adr/ADR-003-mine.md
exit 0
````

**P8.**

````sh
echo "##### A global, fork"; new t2a
tessr setup declare docs/lexicon.md --global >/dev/null; git add -A; git commit -qm "Declare names"; git push -q origin main; tessr setup converge >/dev/null
tessr mint lexicon "Alpha"; git add -A; git commit -qm "land Alpha"; git push -q origin main
tessr mint lexicon "Beta"
fork f; echo "-- in the fork"; tessr mint lexicon Gamma; echo "exit $?"; git show origin/main:docs/lexicon.md | tail -2; git ls-remote origin 'refs/tessera/*'
echo "##### A2 global ref deleted, fresh clone"
git --git-dir=$D/remote.git update-ref -d refs/tessera/alloc/lexicon; git clone -q file://$D/remote.git $D/fresh; cd $D/fresh; git config user.name T; git config user.email t@e; tessr mint lexicon Delta; echo "exit $?"
echo "##### B schema bump, fork"; new t2b
````

````
##### A global, fork
TERM-1	docs/lexicon.md
"Alpha" makes 0 citations in 0 files
TERM-2	docs/lexicon.md
"Beta" makes 0 citations in 0 files
-- in the fork
TERM-2	docs/lexicon.md
"Gamma" makes 0 citations in 0 files
exit 0
|---|---|---|
| Alpha |  |  |
d5827026c6dc545be62c1afb66a40ce1dbf5e34f	refs/tessera/alloc/adr
98e823c83b9026db2e322813fe6fbcd7eee9bdd1	refs/tessera/alloc/lexicon
##### A2 global ref deleted, fresh clone
TERM-2	docs/lexicon.md
"Delta" makes 0 citations in 0 files
exit 0
##### B schema bump, fork
````

**P9.**

````sh
decl(){ cat >> .tessera/registries.toml; git add -A; git commit --no-verify -qm declare; git push -q --no-verify origin main; tessr setup converge >/dev/null; git add -A; git commit -qm converge; git push -q origin main; }
new h1; printf '| Term | Meaning |\n|---|---|\n' > docs/gl.md
printf '\n[registries.gl]\nprefix = "GL"\ntitle = "Terms"\ncounter_start = 1\n[registries.gl.storage]\nkind = "file"\npath = "docs/gl.md"\n[registries.gl.rows]\non = "table"\ncolumn = "Term"\nkey = "text"\n' | decl
cd ..; git clone -q remote.git w2; cd w2; tessr init >/dev/null 2>&1
cd ../w; git checkout -qb a; tessr mint gl Cache; git commit -qam a; git push -q origin a:main
cd ../w2; git checkout -qb b; tessr mint gl Cache; git commit -qam b; git fetch -q; git merge --no-edit origin/main|head -3
grep -c Cache docs/gl.md; tessr check; tessr status gl | grep GL-
git push -q origin b:main; tessr check --tree default; echo "exit $?"
echo "--- key cell empty"; tessr mint gl '<T>'; echo "exit $?"; tail -1 docs/gl.md; tessr check | head -3
````

````
GL-1	docs/gl.md
GL-2	docs/gl.md
Merge made by the 'ort' strategy.
1
✓ 0 findings
GL-1 "Cache" · bound · docs/gl.md:3
GL-2 "Cache" · bound · docs/gl.md:3
✓ 0 findings
exit 0
--- key cell empty
GL-3	docs/gl.md
exit 0
| <T> |  |
tessr: error[E-FORM-ROWS]: docs/gl.md:4:3: the key cell is empty; expected a non-empty cell under column Term, found an empty cell.
  next: write the row's key in the cell, or remove the row
````

**P10.**

````sh
new l1; git checkout -qb br
git mv docs/adr/ADR-001-first.md docs/adr/ADR-001-uno.md; git commit -qm "exact move"; git rm -q docs/adr/ADR-001-uno.md
tessr check --tree staged|head -4; tessr check --tree staged --changed; git commit -qm "delete ADR-1"; echo "commit exit $?"; tessr check --tree HEAD | grep error; echo "HEAD exit ${PIPESTATUS[0]}"
echo "--- control, no earlier move"; new l1c; git rm -q docs/adr/ADR-001-first.md; git commit -qm del 2>&1 | grep error; echo "commit exit ${PIPESTATUS[0]}"
echo "--- F3"; new l3; git rm -q docs/adr/ADR-001-first.md; git commit -qnm "delete outside the hook"
echo 'See ADR-1 and ADR-1.9.' > note.md; git add -A; tessr check --tree staged | grep error; tessr check --tree staged --changed; git commit -qm cite; echo "commit exit $?"
````

````
tessr: error[E-ENTRY-UNBOUND]: docs/adr/ADR-001-first.md: ADR-1 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file docs/adr/ADR-001-first.md, or an exact move of it, found no f…
  next: origin/main binds ADR-1 at docs/adr/ADR-001-first.md: git checkout origin/main -- docs/adr/ADR-001-first.md; to bind it to another file: tessr relink ADR-1 <its file>; to end it, drafted, if it is superseded: tessr retire…
✓ 0 findings
commit exit 0
tessr: error[E-ENTRY-UNBOUND]: docs/adr/ADR-001-first.md: ADR-1 is unbound in the HEAD tree: its file is gone, or was moved and edited in one step; expected the file docs/adr/ADR-001-first.md, or an exact move of it, found no fil…
  next: origin/main binds ADR-1 at docs/adr/ADR-001-first.md: git checkout origin/main -- docs/adr/ADR-001-first.md; to bind it to another file: tessr relink ADR-1 <its file>; to end it, drafted, if it is superseded: tessr retire…
HEAD exit 1
--- control, no earlier move
tessr: error[E-ENTRY-UNBOUND]: docs/adr/ADR-001-first.md: ADR-1 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file docs/adr/ADR-001-first.md, or an exact move of it, found no f…
commit exit 1
--- F3
tessr: error[E-ENTRY-UNBOUND]: docs/adr/ADR-001-first.md: ADR-1 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file docs/adr/ADR-001-first.md, or an exact move of it, found no f…
  next: origin/main binds ADR-1 at docs/adr/ADR-001-first.md: git checkout origin/main -- docs/adr/ADR-001-first.md; to bind it to another file: tessr relink ADR-1 <its file>; to end it, drafted, if it is superseded: tessr retire…
✓ 0 findings
commit exit 0
````

**P11.**

````sh
try(){ git add -A; echo "full: $(tessr check --tree staged | grep -o 'error\[[A-Z-]*' | sort | uniq -c | tr '\n' ' ')"; git commit -qm x; echo "commit exit $?"; git push -q origin main; tessr check --tree default >/dev/null 2>&1; echo "default exit $?"; }
echo "1 prefix"; new l2a; sed -i 's/prefix = "ADR"/prefix = "DEC"/' .tessera/registries.toml; try
echo "2 path"; new l2b; sed -i 's#path = "docs/adr"#path = "rec"#' .tessera/registries.toml; try
echo "3 template"; new l2c; sed -i 's#^file_name = .*#file_name = "{PREFIX}-{n:04}-{title}.md"#' .tessera/registries.toml; try
````

````
1 prefix
tessr: error[E-CITE-STALE]: docs/adr/ADR-001-first.md:1:3: ADR-1 is written in ADR, a former prefix of registry adr, whose prefix is DEC; expected DEC-1, found ADR-1.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:1:3: ADR-2 is written in ADR, a former prefix of registry adr, whose prefix is DEC; expected DEC-2, found ADR-2.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 is written in ADR, a former prefix of registry adr, whose prefix is DEC; expected DEC-1.2, found ADR-1.2.
  next: tessr fix
full: 
commit exit 0
default exit 1
2 path
tessr: error[E-ENTRY-UNBOUND]: rec/ADR-001-first.md: ADR-1 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file rec/ADR-001-first.md, or an exact move of it, found no file git pr…
  next: to restore it: put rec/ADR-001-first.md back; to bind it to another file: tessr relink ADR-1 <its file>; to end it, drafted, if it is superseded: tessr retire ADR-1 --by <its successor>; if it is withdrawn for good: tessr…
tessr: error[E-ENTRY-UNBOUND]: rec/ADR-002-second.md: ADR-2 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file rec/ADR-002-second.md, or an exact move of it, found no file git …
  next: to restore it: put rec/ADR-002-second.md back; to bind it to another file: tessr relink ADR-2 <its file>; to end it, drafted, if it is superseded: tessr retire ADR-2 --by <its successor>; if it is withdrawn for good: tess…
full: 
commit exit 0
default exit 1
3 template
tessr: error[E-FORM-NAME]: docs/adr/ADR-001-first.md: the file name states a number the file-name template of `adr` cannot own; expected a name the template {PREFIX}-{n:04}-{title}.md renders from a number >= 1, found the digits …
  next: rename the file to the template's rendering of its number, or declare a template that owns it
tessr: error[E-FORM-NAME]: docs/adr/ADR-002-second.md: the file name states a number the file-name template of `adr` cannot own; expected a name the template {PREFIX}-{n:04}-{title}.md renders from a number >= 1, found the digits…
  next: rename the file to the template's rendering of its number, or declare a template that owns it
full: 
commit exit 0
default exit 1
````

**P12.**

````sh
echo "== finding 14"; $S/newrepo.sh $S/me/t/a1 >/dev/null 2>&1; cd $S/me/t/a1/w; cp .tessera/registries.toml ../good.toml
echo 'build/' > .gitignore; git add -A; git commit -qnm ign; git push -q origin main
loosen(){ sed 's/^\[registries.adr\]$/[links]\nuntracked = ["build\/**"]\n\n[registries.adr]/' ../good.toml > .tessera/registries.toml; }
printf '# N\n\n[x](build/out.md)\n' > n.md; loosen; git add -A; git commit -m c; echo "control exit $?"; git reset -q --hard
sed 's/^counter_start = 1/counter_start = "x"/' ../good.toml > .tessera/registries.toml; git add -A; git commit -qnm broken; git push -q origin main
printf '# N\n\n[x](build/out.md)\n' > n.md; cp ../good.toml .tessera/registries.toml; git add -A; git commit -m "repair"; echo "repair alone exit $?"
loosen; git add -A; git commit -m "repair + loosen"; echo "exit $?"
echo "== finding 30"; $S/newrepo.sh $S/me/t/a2 >/dev/null 2>&1; cd $S/me/t/a2/w
printf '# Notes\n\nSee ADR-77.\n' > notes.md
sed -i 's/^\[registries.adr\]$/[citations]\ndebt = ["notes.md"]\n\n[registries.adr]/' .tessera/registries.toml
git add -A; git commit -qnm seed; git push -q origin main; git checkout -qb topic
git mv notes.md journal.md; sed -i 's/"notes.md"/"journal.md"/' .tessera/registries.toml
git add -A; git commit -qm "move whole"; echo "move $?"
echo 'an edit' >> journal.md; git add -A; git commit -m edit; echo "edit $?"
git commit -qnm edit; git checkout -q main; git merge -q --no-ff --no-verify -m m topic; tessr check --tree HEAD; echo "CI $?"
echo "== finding 29, the mode"; $S/newrepo.sh $S/me/t/a3 >/dev/null 2>&1; cd $S/me/t/a3/w
echo 'See ADR-99.' > z.md
sed -i -e 's/^remote = "origin"/remote = ""/' -e 's/^scope = "remote"/scope = "remote"\ndefault_branch = "main"/' .tessera/registries.toml; git add -A
tessr check --tree staged; echo "exit $?"; tessr check --tree staged --fetched; echo "exit $?"
git rm -q --cached z.md; rm z.md; git commit -qm "move to Local mode"; echo "exit $?"
echo "== finding 41"; $S/newrepo.sh $S/me/t/a4 >/dev/null 2>&1; cd $S/me/t/a4/w
printf '\nADR-80\n' >> docs/adr/ADR-002-second.md
sed -i 's/^\[registries.adr\]$/[citations]\ndebt = ["docs\/adr\/ADR-002-second.md"]\n\n[registries.adr]/' .tessera/registries.toml
git add -A; git commit -qnm d; git push -q origin main
tessr registry move adr --path docs/dec; grep -n '^debt' .tessera/registries.toml
````

````
== finding 14
tessr: error[E-LINK-TARGET]: n.md:3:1: the link to build/out.md resolves to build/out.md, which the tree's .gitignore excludes, so no clone holds it; expected a tracked path, or a directory holding one, found build/out.md.
  next: if it belongs in the repository: git add -f build/out.md; if every clone holds it beside the repository: list its pattern in links.untracked; if neither: link a tracked file
control exit 1
tessr: error[E-LINK-TARGET]: n.md:3:1: the link to build/out.md resolves to build/out.md, which the tree's .gitignore excludes, so no clone holds it; expected a tracked path, or a directory holding one, found build/out.md.
  next: if it belongs in the repository: git add -f build/out.md; if every clone holds it beside the repository: list its pattern in links.untracked; if neither: link a tracked file
tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.adr.counter_start), and this tree repairs it: land it
  next: git push origin main
repair alone exit 1
tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.adr.counter_start), and this tree repairs it: land it
  next: git push origin main
[main b1a158f] repair + loosen
 2 files changed, 7 insertions(+), 1 deletion(-)
 create mode 100644 n.md
exit 0
== finding 30
move 0
tessr: notice[config]: this change edits citations.debt beside other files, so the default branch's lists judge it until .tessera/registries.toml lands alone
  next: land .tessera/registries.toml alone on main (merge or pull request), then the other files
tessr: error[E-CITE-UNKNOWN]: journal.md:3:5: ADR-77 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-77.
  next: correct the id
edit 1
tessr: notice[config]: this change edits citations.debt beside other files, so the default branch's lists judge it until .tessera/registries.toml lands alone
  next: commit .tessera/registries.toml alone and push it to origin main, then commit the other files and push it
tessr: error[E-CITE-UNKNOWN]: journal.md:3:5: ADR-77 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-77.
  next: correct the id
tessr: CI will refuse this merge commit; undo or repair it before you push
next: undo the merge: git reset --merge ORIG_HEAD; or repair the finding and commit the repair
tessr: notice[config]: this change edits citations.debt beside other files, so the default branch's lists judge it until .tessera/registries.toml lands alone
  next: commit .tessera/registries.toml alone and push it to origin main, then commit the other files and push it
tessr: error[E-CITE-UNKNOWN]: journal.md:3:5: ADR-77 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-77.
  next: correct the id
CI 1
== finding 29, the mode
tessr: error[E-CONFIG-SOURCE]: .tessera/registries.toml#allocator.remote: the working tree and the default branch locate the desired state differently; expected default_branch "main" and remote "", as the working tree declares, f…
  next: if you are moving to Local mode, set allocator.remote to "" and project.default_branch to "main" in one commit; to undo the change: git checkout refs/heads/main -- .tessera
exit 1
tessr: error[E-CITE-UNKNOWN]: z.md:1:5: ADR-99 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-99.
  next: correct the id
exit 1
exit 0
== finding 41
--- a/.tessera/registries.toml
+++ b/.tessera/registries.toml
@@ -8,7 +8,7 @@
 remote = "origin"
 [citations]
-debt = ["docs/adr/ADR-002-second.md"]
… (cut)
````

**P13.**

````sh
D=$S/me/t/bump; rm -rf $D; $S/newrepo.sh $D 2>/dev/null; cd $D/w; R=.tessera/registries.toml
t(){ tessr check --tree $1 > $D/f 2>&1; c=$?; echo "  $2: exit $c $(grep -o 'error\[[A-Z-]*\]: [^ ]*' $D/f | tr '\n' ' ')$(grep -o '^stamp.*' $D/f | cut -c1-150)"; }
sed -i 's/^\[allocator\]/[identity]\nbaseline = "'$(git rev-parse HEAD)'"\n\n&/; s/^title = "Arch.*/&\nKEYLINE/' $R; cp $R ../base
for pair in 'cite_policy = "strict"|See ADR-001.' 'lifetime = "temporary"|See ADR-1.'; do key=${pair%%|*}; line=${pair##*|}
 echo "== default branch: $key; note.md: $line"
 sed "s/KEYLINE/$key/" ../base > $R; echo "$line" > note.md; git add -A; git commit -qnm "15 $key"; git push -q origin main
 sed -i "/^$key/d" $R; git add -A; t staged "schema unchanged, key removed on the branch"; git reset -q --hard
 sed -i 's/^schema = 15/schema = 14/' $R; git add -A; git commit -qnm "14 $key"; git push -q origin main
 sed -i 's/^schema = 14/schema = 15/' $R; git add -A; t staged "bump alone"
 sed -i "/^$key/d" $R; git add -A; t staged "bump + key removed"
 git commit -qm bump; echo "  git commit exit $?"; git push -q origin main; t default "once pushed"
done
````

````
== default branch: cite_policy = "strict"; note.md: See ADR-001.
  schema unchanged, key removed on the branch: exit 1 error[E-CITE-PADDED]: note.md:1:5: stamp: staged 752c40034263, 1 path differs (b937e72e8fce) · default branch 752c40034263 (your working tree differs, and takes effect once it…
  bump alone: exit 1 error[E-CITE-PADDED]: note.md:1:5: stamp: staged 4a39336e24e4, 1 path differs (ad4329f1090e) · staged (default branch at schema 14, this tool reads schema 15) · ledgers 2887cb41b525
  bump + key removed: exit 0 stamp: staged 4a39336e24e4, 1 path differs (b937e72e8fce) · staged (default branch at schema 14, this tool reads schema 15) · ledgers 2887cb41b525
  git commit exit 0
  once pushed: exit 0 stamp: commit 133a6ee09fcb · default branch 133a6ee09fcb · ledgers 2887cb41b525
== default branch: lifetime = "temporary"; note.md: See ADR-1.
  schema unchanged, key removed on the branch: exit 1 error[E-CITE-FROM]: note.md:1:5: stamp: staged 13147ef325b5, 1 path differs (b937e72e8fce) · default branch 13147ef325b5 (your working tree differs, and takes effect once it l…
  bump alone: exit 1 error[E-CITE-FROM]: note.md:1:5: stamp: staged 7b6b2d3d3d44, 1 path differs (58e6ccc1558e) · staged (default branch at schema 14, this tool reads schema 15) · ledgers 2887cb41b525
  bump + key removed: exit 0 stamp: staged 7b6b2d3d3d44, 1 path differs (b937e72e8fce) · staged (default branch at schema 14, this tool reads schema 15) · ledgers 2887cb41b525
  git commit exit 0
  once pushed: exit 0 stamp: commit e6a3918ef117 · default branch e6a3918ef117 · ledgers 2887cb41b525
````

**P14.**

````sh
T=$S/me/t/j2; $S/newrepo.sh $T >/dev/null 2>&1; cd $T/w
sed -i 's/^prefix = "ADR"/&\ncite_policy = "strict"/' .tessera/registries.toml; git commit -qnam strict; git push -q; grep '^scope' .tessera/registries.toml
printf 'See remote::ADR-1.\n' > t.md; git add t.md; tessr brief ADR-1 | grep t.md
printf 'See remote::ADR-001 and remote::ADR-0099.7.\n' > t.md; git add t.md; tessr check --tree staged; echo "exit $?"; tessr brief ADR-1 | grep -c t.md
printf 'See ADR-001 and ADR-0099.7.\n' > t.md; git add t.md; tessr check --tree staged | grep error; echo "exit ${PIPESTATUS[0]}"; tessr system engine stop
````

````
scope = "remote"
node: ADR-1 "ADR-001 — First" · adr (Architecture decision records) · docs/adr/ADR-001-first.md:1-9 · bound
  t.md:1 · not in a numbered document
✓ 0 findings
exit 0
1
tessr: error[E-CITE-PADDED]: t.md:1:5: ADR-001 reads as ADR-1 but for the zeros of its number, so it cites nothing; expected an address without leading zeros, found ADR-001.
  next: tessr fix
tessr: error[E-CITE-WIDTH]: t.md:1:17: ADR-0099.7 reads as ADR-99.7 but for a padding of 4 digits, where registry adr pads the numbers of its file names to 3 digits, never those of its ids, so it may cite another numbering of ADR…
  next: if it means ADR-99.7, write ADR-99.7; if it cites another numbering, list its file in citations.exclude, or write it in a code span
exit 1
````

**P15.**

````sh
decl(){ cat >> .tessera/registries.toml; git add -A; git commit --no-verify -qm declare; git push -q --no-verify origin main; tessr setup converge >/dev/null; git add -A; git commit -qm converge; git push -q origin main; }
new h4; printf 'n\n' > docs/adr/adr-003-five.md; git add -A; git commit --no-verify -qm five
tessr mint adr Five; echo "exit $?"; tessr mint --provisional adr Five; tessr sync; echo "exit $?"; git add -A; git commit -qm s; echo "commit $?"
echo "--- label syntax"; new h5; for s in '{PREFIX}.{label}.{n}' '{id}{label}'; do sed -i "s/^syntax = .*/syntax = \"$s\"/" .tessera/registries.toml;  tessr setup validate --worktree 2>&1 | cut -c1-200; done
````

````
tessr: error[E-MINT-EXISTS]: docs/adr/ADR-003-five.md: a tracked file holds the entry path under case folding and NFC; expected no tracked path equal to the entry path under full case folding and NFC (UGD-16.1), found docs/adr/ad…
  next: rename or move the tracked file, then mint again
exit 1
ADR-draft-79c885-1	docs/adr/ADR-draft-79c885-1.md	(provisional)
fetched from origin: default branch main unchanged
configuration: default branch at f18e8d6643ce
granted ADR-draft-79c885-1 -> ADR-3 docs/adr/ADR-003-five.md
next: git add docs/adr/ADR-003-five.md && git commit -m "Record what tessr sync wrote" && git push origin main
exit 0
tessr: error[E-FORM-PORTABLE]: docs/adr/ADR-003-five.md: another tracked path equals this one under case folding and NFC; expected paths that differ on a case-insensitive filesystem, found docs/adr/ADR-003-five.md, docs/adr/adr-0…
  next: an exact move is followed, so rename one of the files: git mv <file> <new name>
commit 1
--- label syntax
valid (worktree)
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registries.adr.document.labels[0].syntax: not an acceptable label syntax; expected literals around exactly one {label} field, at most one number
  next: write the syntax like "{label}. ", " {{#{label}}}" or "{id}.{label} — "
````

**P16.**

````sh
T=$S/me/t/j1; $S/newrepo.sh $T >/dev/null 2>&1; cd $T/w; git switch -qc feat
tessr mint --provisional adr "Third thing" >/dev/null; I=$(basename docs/adr/ADR-draft-*.md .md)
echo "see $I" > a.md; printf "caf\351 $I\n" > n.txt; echo "see $I" > z.md; git add -A; git commit -qnm d
tessr check; echo "check exit $?"; tessr sync --plan | tail -9; tessr sync 2>&1 | cut -c1-140; echo "sync exit ${PIPESTATUS[0]}"
git status --short; git -C ../remote.git log --oneline refs/tessera/alloc/adr | head -2; tail -n +1 a.md z.md
tessr sync >/dev/null 2>&1; echo "second sync exit $?"; tessr fix >/dev/null 2>&1; echo "fix exit $?"; cat z.md; tessr system engine stop
````

````
✓ 0 findings
check exit 0
read from origin (not fetched): default branch main unchanged
configuration: default branch at 7a98ecf903af
would grant ADR-draft-c734db-1 -> ADR-3 docs/adr/ADR-003-third-thing.md
would rewrite ADR-draft-c734db-1 -> ADR-3 a.md:1:5
would rewrite ADR-draft-c734db-1 -> ADR-3 n.txt:1:6
would rewrite ADR-draft-c734db-1 -> ADR-3 z.md:1:5
adr: computed against ledger d5827026c6dc545be62c1afb66a40ce1dbf5e34f
digest 56becceb208c7248
tessr: error[E-ENGINE-INTERNAL]: engine: the engine failed unexpectedly; expected a completed operation, found a failure while sync ran (its
  next: report this defect with the engine log; sync is not idempotent, so read the state before retrying: tessr status && git status
sync exit 2
 M a.md
 D docs/adr/ADR-draft-c734db-1.md
?? docs/adr/ADR-003-third-thing.md
ae08e82 Mint ADR-3
d582702 Initialise ledger adr
==> a.md <==
see ADR-3
==> z.md <==
see ADR-draft-c734db-1
second sync exit 2
fix exit 2
see ADR-draft-c734db-1
````

**P16, registry move.**

````sh
new j6; printf 'caf\351 ADR-1.2 [a](docs/adr/ADR-001-first.md)\n' > m.md; echo '[a](docs/adr/ADR-001-first.md)' | tee a.md > z.md; git add -A; git commit -qnm l; git push -q origin main; tessr check | head -1
tessr registry move adr --path docs/records 2>&1 | tail -3 | cut -c1-200; git status --short; cat a.md z.md
````

````
✓ 0 findings
tessr: error[E-ENGINE-INTERNAL]: engine: the engine failed unexpectedly; expected a completed operation, found a failure while move ran (its effect may be partial): Traceback (most recent call last): 
  next: report this defect with the engine log; move is not idempotent, so read the state before retrying: tessr status && git status
 M .tessera/registries.toml
 M a.md
R  docs/adr/ADR-001-first.md -> docs/records/ADR-001-first.md
R  docs/adr/ADR-002-second.md -> docs/records/ADR-002-second.md
[a](docs/records/ADR-001-first.md)
[a](docs/adr/ADR-001-first.md)
````

**P17.**

````sh
echo 'Cites ADR-1.1.' > n.md; p base; git checkout -qb f; sed -i 's/^## 1. One/## 1. Uno/' docs/adr/ADR-001-first.md; c rename
tessr mint adr Third --provisional >/dev/null; c draft
printf 'Cites ADR-1.1.\n\nNew line, ADR-1.2.\n' > n.md; tessr check | head -1; tessr sync; echo "sync $?"; git status --short; tessr status adr | head -1
echo "-- fix confirm"; git checkout -q . ; git clean -fdq; sed -i 's/^## 2. Two/## 2. Zwei/; s/^Text two/Edited/' docs/adr/ADR-001-first.md
printf 'Cites ADR-1.1.\n\nNew line, ADR-1.1.\n' > n.md; tessr check 2>&1 | grep -A1 'error\[' | head -2; tessr fix confirm ADR-1.2; echo "confirm $?"
````

````
✓ 0 findings
tessr: error[E-GIT]: git blame: a git command failed; expected exit status 0, found exit status 128: fatal: file n.md has only 1 line.
  next: run the command by hand in this clone to see why git refuses it
sync 2
 D docs/adr/ADR-draft-b83ec1-1.md
 M n.md
?? docs/adr/ADR-003-third.md
adr ADR "Architecture decision records" · durable · directory docs/adr · counter 3 · 3 active, 0 retired, 0 released, 0 removed · forms: id, heading number "{label}. "
-- fix confirm
tessr: error[E-CITE-IDENTITY]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 cites "Two"; your change gives ADR-1.2 the title "Zwei" and a different body, so Tessera cannot prove it is the same section; expected "Two", found "Zwei".
  next: if the section moved: tessr fix renumber --plan ADR-1.2=<its new address>; if it is the same section renamed: tessr fix confirm --plan ADR-1.2
tessr: error[E-GIT]: git blame: a git command failed; expected exit status 0, found exit status 128: fatal: file n.md has only 1 line.
  next: run the command by hand in this clone to see why git refuses it
confirm 2
````

**P18.**

````sh
decl(){ printf "\n[registries.%s]\nprefix = \"%s\"\ntitle = \"G\"\ncounter_start = 1\ncheck_links = false\n\n[registries.%s.storage]\nkind = \"directory\"\npath = \"%s\"\nfile_name = \"%s\"\n" $1 $2 $1 "$3" "$4" >> .tessera/registries.toml; }
raw(){ git add -A; git commit -qnm "$1"; git push -q origin main; }
new n1; mkdir docs/zk; echo '# I' > docs/zk/ZK-1.md
decl zk ZK docs/zk '{PREFIX}-{n}.md'; raw d; tessr init >/dev/null
echo '# I' > docs/zk/ZK-202612231507.md; T0=$(date +%s); tessr adopt docs/zk/ZK-202612231507.md; echo "exit $? after $(($(date +%s)-T0)) s"
git --git-dir ../remote.git show refs/tessera/alloc/zk:entries; pkill -9 -f "engine --repo $PWD"
````

````
tessr: error[E-ENGINE-LOST]: /v1/adopt: no answer within the answer bound the engine names, so the request may still be served; it was not sent again; expected the engine's whole answer within its answer bound, found no answer wi…
  next: stop the engine, whose answer waits for the request to end: tessr system engine stop; then read the state before sending it again: tessr status && git status
exit 2 after 91 s
1	active	ZK-1.md	0b51b2c6ea47dabf813442f57262911c27b6c903
202612231507	active	ZK-202612231507.md	0b51b2c6ea47dabf813442f57262911c27b6c903
````

**P19.**

````sh
sed -i 's/^## 2. Two$/## 2. Two [x](http:\/\/a)/' docs/adr/ADR-001-first.md; p link; tessr check | head -1
printf '\n## 2. Again\n\nb\n\n## 3. T\n\nc\n\n## 3. T\n\nd\n' > /dev/null
printf '\n## 3. T\n\nc\n\n## 3. T\n\nd\n' >> docs/adr/ADR-001-first.md; echo "-- duplicate label"; tessr check; echo "rc $?"; p dup
head -n -4 docs/adr/ADR-001-first.md > t; mv t docs/adr/ADR-001-first.md; sed -i 's/Two \[x\]/Two b [x]/' docs/adr/ADR-001-first.md; p repaired; tail -4 docs/adr/ADR-001-first.md; echo "-- repaired and landed"; tessr check; echo "rc $?"
````

````
✓ 0 findings
-- duplicate label
tessr: error[E-ENGINE-INTERNAL]: ADR-1: masking a document's link destinations changed its nodes; expected the same addresses in the masked form, found ADR-1.1, ADR-1.2, ADR-1.3, ADR-1.3.
  next: report this document to the Tessera maintainers
rc 2
## 3. T
c
-- repaired and landed
tessr: error[E-ENGINE-INTERNAL]: ADR-1: masking a document's link destinations changed its nodes; expected the same addresses in the masked form, found ADR-1.1, ADR-1.2, ADR-1.3, ADR-1.3.
  next: report this document to the Tessera maintainers
rc 2
````

**P20.**

````sh
D=$S/me/t/z1
$S/newrepo.sh $D >/dev/null 2>&1; cd $D/w; tessr system engine stop
echo '$ TESSR_MINT_RETRY_SECONDS=9999999999 tessr status'; TESSR_MINT_RETRY_SECONDS=9999999999 tessr status 2>&1 | sed -n '1p;$p'; echo "exit ${PIPESTATUS[0]}"
echo "-- variable no longer set"
for c in "status" "check" "mint adr X" "system engine status" "system engine stop"; do tessr $c >/dev/null 2>$D/e; echo "tessr $c: exit $?: $(tail -1 $D/e)"; done
grep -o '"answer_seconds":[^,]*' .git/tessera/engine.json; pkill -f "engine --repo $D/w"; sleep 1; tessr status | tail -1; tessr system engine stop
echo '$ TESSR_ENGINE_IDLE_SECONDS=0.0001 tessr status'; s=$(date +%s); TESSR_ENGINE_IDLE_SECONDS=0.0001 tessr status; echo "exit $? after $(( $(date +%s)-s )) s"; tail -2 .git/tessera/engine.log
````

````
$ TESSR_MINT_RETRY_SECONDS=9999999999 tessr status
Traceback (most recent call last):
OverflowError: timestamp out of range for C PyTime_t
exit 1
-- variable no longer set
tessr status: exit 1: OverflowError: timestamp out of range for C PyTime_t
tessr check: exit 1: OverflowError: timestamp out of range for C PyTime_t
tessr mint adr X: exit 1: OverflowError: timestamp out of range for C PyTime_t
tessr system engine status: exit 1: OverflowError: timestamp out of range for C PyTime_t
tessr system engine stop: exit 1: OverflowError: timestamp out of range for C PyTime_t
"answer_seconds":20000000028.0
  adr  ADR           2  docs/adr  Architecture decision records
$ TESSR_ENGINE_IDLE_SECONDS=0.0001 tessr status
tessr: error[E-ENGINE-UNREACHABLE]: $S/me/t/z1/w/.git/tessera/engine.json: no engine answers; expected an engine serving this clone, found no answer within 15 seconds after 7 engine starts.
  next: read $S/me/t/z1/w/.git/tessera/engine.log for each start's report
exit 2 after 15 s
2026-12-23T15:24:47.302Z tessr engine 5600: serving at most 928 connections (descriptor budget 1024, 4 workers for 4 CPUs)
2026-12-23T15:24:47.303Z tessr engine 5600: stopping, idle for 0 seconds
````

**P21.**

````sh
decl(){ cat >> .tessera/registries.toml; git add -A; git commit --no-verify -qm declare; git push -q --no-verify origin main; tessr setup converge >/dev/null; git add -A; git commit -qm converge; git push -q origin main; }
new h2; printf '# Roadmap\n\n## RM-1 — A\n\n```sh\nmake\n' > docs/rm.md
printf '\n[registries.rm]\nprefix = "RM"\ntitle = "Roadmap"\ncounter_start = 1\n[registries.rm.storage]\nkind = "file"\npath = "docs/rm.md"\n[registries.rm.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n' | decl
tessr mint rm "Second"; echo "exit $?"; tessr check; git add -A; git commit -qm m; echo "commit $?"; tessr resolve RM-2; echo "exit $?"
````

````
RM-2	docs/rm.md
exit 0
✓ 0 findings
commit 0
tessr: error[E-RESOLVE-PENDING]: RM-2: the entry is pending in this tree (RM-2 is allocated but its row docs/rm.md#RM-2 is not in this tree); expected an entry whose document is in the judged tree, found no row.
  next: fetch origin/main, on which it may have landed since this clone last fetched it: tessr system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the document under another name…
exit 1
````

**P22.**

````sh
decl(){ printf "\n[registries.%s]\nprefix = \"%s\"\ntitle = \"G\"\ncounter_start = 1\ncheck_links = false\n\n[registries.%s.storage]\nkind = \"directory\"\npath = \"%s\"\nfile_name = \"%s\"\n" $1 $2 $1 "$3" "$4" >> .tessera/registries.toml; }
raw(){ git add -A; git commit -qnm "$1"; git push -q origin main; }
new n3; decl notes NOTE docs/notes '{PREFIX}-{n}-{title}.md'
mkdir docs/notes; echo n > docs/notes/NOTE-1-a.md; raw d; tessr init >/dev/null
sed -i 's/^\[allocator\]/[policy]\nadopt_on_commit = true\n\n[allocator]/' .tessera/registries.toml; raw pol
git mv docs/adr/ADR-001-first.md docs/notes/first.md; git commit -m mv 2>&1 | head -4; echo "exit ${PIPESTATUS[0]}"
git show refs/tessera/fetched/origin/notes:entries
echo "--- 4"; new n4; tessr retire ADR-1 --by ADR-2; raw one
tessr resolve ADR-1; tessr retire ADR-2 --by ADR-1; echo "exit $?"; tessr check | head -3; tessr sync >/dev/null; tessr retire ADR-2 --by ADR-1; echo "exit $?"
echo "--- 5"; new n5; mkdir docs/n; for i in 1 2 3; do echo "# $i" > docs/n/GG-$i.md; done
raw a; git rm -q docs/n/GG-3.md; raw d; decl gg GG docs/n '{PREFIX}-{n}.md'; raw decl; echo x>q; raw q
git replace --graft HEAD~1; tessr setup converge; echo "exit $?"; git show refs/tessera/fetched/origin/gg:entries
````

````
adopted NOTE-2	docs/notes/first.md
tessr: error[E-ENTRY-UNBOUND]: docs/adr/ADR-001-first.md: ADR-1 is unbound in the staged tree: its file is gone, or was moved and edited in one step; expected the file docs/adr/ADR-001-first.md, or an exact move of it, found no f…
  next: origin/main binds ADR-1 at docs/adr/ADR-001-first.md: git checkout origin/main -- docs/adr/ADR-001-first.md; to bind it to another file: tessr relink ADR-1 <its file>; to end it, drafted, if it is superseded: tessr retire…
exit 1
1	active	NOTE-1-a.md	8ba3a16384aacc37d01564b28401755ce8053f51
2	active	first.md	4fec62c876ee1e42f361a0027454799ea50fc477
--- 4
ADR-1	retired	(superseded by ADR-2)
drafted in .tessera/moves (not committed): retire	ADR-1	0	ADR-2
ADR-1	retired	(superseded by ADR-2 "ADR-002 — Second", bound)
ADR-2	retired	(superseded by ADR-1)
drafted in .tessera/moves (not committed): retire	ADR-2	0	ADR-1
exit 0
tessr: error[E-DRAFT-CONFLICT]: .tessera/moves:2:1: the Ledger contradicts this drafted act of ADR-2, so it is not read: its successor ADR-1 is retired; expected a retire the Ledger's acts on ADR-2 leave to be made at generation …
  next: edit the line to the act you mean at the generation the Ledger now records, or delete it, in .tessera/moves; to read the Entry or the name as the Ledger records it: tessr status
tessr: notice[moves]: .tessera/moves holds 1 line tessr sync has not recorded
  next: tessr sync --plan
tessr: error[E-RETIRE-BY]: ADR-1: the successor cannot be named; expected an address bound in the default branch's tree, other than ADR-2 and its sections, found ADR-1, retired.
  next: name the entry that replaced it
exit 1
--- 5
created ledger gg refs/tessera/alloc/gg
adopted 2 in gg
exit 0
1	active	GG-1.md	d654202c6425c1c2873fb6a605e19780c260e36e
2	active	GG-2.md	b1eab243c801f7c90a3d4f83ff188b6b0d85bab4
3	removed	GG-3.md	c96899d1a1785500ea8922219b89b84bf72752bf
````

**P23.**

````sh
decl(){ cat >> .tessera/registries.toml; git add -A; git commit --no-verify -qm declare; git push -q --no-verify origin main; tessr setup converge >/dev/null; git add -A; git commit -qm converge; git push -q origin main; }
new h3
printf '\n[registries.log]\nprefix = "LOG"\ntitle = "Log"\ncounter_start = 2026\n[registries.log.storage]\nkind = "directory"\npath = "docs/log"\nfile_name = "{n}-{title}.md"\n' | decl
tessr mint log "10-year plan"; tessr mint log "Rust 2"; git add -A; git commit -qm m; git push -q origin main
tessr check --tree default; tessr ledger reset log --plan; echo "exit $?"
````

````
LOG-2026	docs/log/2026-10-year-plan.md
LOG-2027	docs/log/2027-rust-2.md
✓ 0 findings
reset log (remote origin): epoch 1
parent 7e6becc49d7c640782e5addd105455f684b5e48d counter 2027 (remote head)
witnesses:
  W1 histories: 2027 (7e6becc49d7c640782e5addd105455f684b5e48d)
  W2 high-water mark: 2027 (7e6becc49d7c640782e5addd105455f684b5e48d)
  W3 reset refs: none
  W4 branch tips: 2027 (refs/heads/main:docs/log)
  W5 --floor: none
floor 2027 (set by W1)
kept 1: LOG-2027
retired 0
released 1:
  LOG-2026	docs/log/2026-10-year-plan.md	unnumbered
citations of released ids on the default branch: 0
step: docs/log/2026-10-year-plan.md:1: rewrite LOG-2026 or remove it
digest 5a2b5d1dbc219fe2
configuration: default branch at f11a5c23d959
next: tessr adopt docs/log --plan
next: tessr check --tree default
exit 0
````

**P24.**

````sh
new l4; R=.tessera/registries.toml
echo 'See ADR-88.' > d.md; echo 'bogus = 1' >> $R; git add -A; git commit -qnm broken; git push -q origin main
sed -i '/^bogus/d' $R; git add -A; tessr check --tree staged; tessr check --tree staged --fetched | head -6; git commit -qm repair 2>&1 | head -2; git log --oneline | head -1
echo "--- F6"; new l6
printf 'See ADR-1.2, no final newline' > note.md; git add -A; git commit -qm note; git push -q origin main
sed -i 's/## 2. Two/## 3. Two/' docs/adr/ADR-001-first.md
tessr fix --plan > ../plan.txt; cat ../plan.txt; git apply --check ../plan.txt; echo "apply exit $?"
````

````
tessr: error[E-CONFIG-SCHEMA]: origin/main:.tessera/registries.toml#registries.adr.document.labels[0].bogus: unknown key bogus; expected one of on, shape, syntax, at, scope, required, found key bogus.
  next: repair .tessera/registries.toml and land it: the commit hook judges a repair by its own configuration
tessr: error[E-CITE-UNKNOWN]: d.md:1:5: ADR-88 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-88.
  next: correct the id
tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.adr.document.labels[0].bogus), and this tree repairs it: land it
  next: commit it, then push it: git push origin main
tessr: error[E-CONFIG-SCHEMA]: origin/main:.tessera/registries.toml#registries.adr.document.labels[0].bogus: unknown key bogus; expected one of on, shape, syntax, at, scope, required, found key bogus.
  next: repair .tessera/registries.toml and land it: the commit hook judges a repair by its own configuration
9eaba22 broken
--- F6
--- a/docs/adr/ADR-002-second.md
+++ b/docs/adr/ADR-002-second.md
@@ -1,3 +1,3 @@
 # ADR-002 — Second
-See ADR-1.2.
+See ADR-1.3.
--- a/note.md
+++ b/note.md
@@ -1 +1 @@
-See ADR-1.2, no final newline+See ADR-1.3, no final newline
fix: 2 planned, 0 not planned
configuration: default branch at 87cceb82ac8a
ledgers:
  adr d5827026c6dc545be62c1afb66a40ce1dbf5e34f
error: corrupt patch at line 12
apply exit 128
````

**P25.**

````sh
echo 'none' > docs/n; rm docs/n; sed -i 's/See.*/None./' docs/adr/ADR-002-second.md; echo 'Main, ADR-1.2.' > m.md; p base
git checkout -qb side; echo 'Side, ADR-1.2.' > s.md; c side; git checkout -q main; F=docs/adr/ADR-001-first.md
[ "$1" = inplace ] || { git rm -q $F; F=docs/adr/ADR-001-renamed.md; }
printf '# ADR-001 — Rewritten\n\n## 1. One\n\nAll new.\n\n## 2. Fresh\n\nNew.\n\n## 3. Twofold\n\nText two, edited.\n' > $F
[ "$1" = inplace ] || tessr relink ADR-1 $F >/dev/null; tessr fix renumber ADR-1.2=ADR-1.3 | grep recorded; p restructure; tessr sync >/dev/null; [ -z "$(git status --short)" ] || p synced
git merge -q --no-verify -m merge side >/dev/null 2>&1; grep section .tessera/moves; tessr check 2>&1 | grep -A1 'error\['
````

````
recorded ADR-1.2 -> ADR-1.3
section	ADR-1.2	Two	ADR-1.3	Twofold	36900be1f23f6104576b437ab986259a234db1bc
tessr: error[E-CITE-IDENTITY]: s.md:1:7: ADR-1.2 cites "Two"; commit 6b49dfcc3223 (T) gives ADR-1.2 the title "Fresh" and a different body, so Tessera cannot prove it is the same section; expected "Two", found "Fresh".
  next: if the section moved: tessr fix renumber --plan ADR-1.2=<its new address>; if it is the same section renamed: tessr fix confirm --plan ADR-1.2
````

**P25 control.**

````sh
# the script of P25, called with the argument: inplace
````

````
recorded ADR-1.2 -> ADR-1.3
section	ADR-1.2	Two	ADR-1.3	Twofold	36900be1f23f6104576b437ab986259a234db1bc
tessr: error[E-CITE-STALE]: s.md:1:7: ADR-1.2 cites "Two", which commit dba2685fd0b4 (T) moved to ADR-1.3, as the moves file records; expected ADR-1.3, found ADR-1.2.
  next: tessr fix
````

**P26.**

````sh
sed -i '1s/$/\n/; s/^## 1. One$/## 3. One/' docs/adr/ADR-001-first.md; sed -i 's/ADR-1.2/ADR-1.1/' docs/adr/ADR-002-second.md; git checkout -q docs; sed -i 's/ADR-1.2/ADR-1.1/' docs/adr/ADR-002-second.md; p cite
sed -i 's/^## 1. One$/## 3. One/' docs/adr/ADR-001-first.md; p "moved, citation left stale"; X=$(git rev-parse HEAD); tessr check --tree $X 2>&1 | grep -o 'E-CITE-[A-Z]*' | head -1
sed -i 's/ADR-1.1/ADR-1.3/' docs/adr/ADR-002-second.md; p repaired
tessr setup horizon $X; echo "setup horizon $?"; git diff --stat; tessr check 2>&1 | grep -A1 'error\['
````

````
E-CITE-STALE
the horizon 10c41f84be59 frees no number
wrote the working-tree configuration (not committed)
next: git add .tessera/registries.toml && git commit -m "Move the horizon to 10c41f84be59" && git push origin main
setup horizon 0
 .tessera/registries.toml | 3 +++
 1 file changed, 3 insertions(+)
tessr: error[E-CHECK-START]: .tessera/registries.toml#horizon.start: the horizon 10c41f84be59 cannot be declared: tessr check --tree 10c41f84be59 gives E-CITE-STALE at docs/adr/ADR-002-second.md:3:5; expected a commit whose check…
  next: name a later commit whose check gives none: tessr check --tree <commit> --json
````

**P27.**

````sh
D=$S/me/t/z2
$S/newrepo.sh $D >/dev/null 2>&1; cd $D/w; tessr status >/dev/null; ulimit -n 4096
python - <<'P'
import json,socket,time
e=json.load(open('.git/tessera/engine.json'))
def proc():
    d=dict(l.split(':',1) for l in open(f"/proc/{e['pid']}/status").read().splitlines()); return d['Threads'].strip()+' threads, '+d['VmRSS'].strip()
def opened(tail,n=900):
    held=[]
    for _ in range(n):
        c=socket.create_connection(('127.0.0.1',e['port'])); c.sendall(b'POST /v1/mint HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n'%e['port']+tail); held.append(c)
    return held
print('before                              ',proc())
h=opened(b'X: '); time.sleep(1.5); print('900 heads left unfinished           ',proc()); [c.close() for c in h]; time.sleep(1)
h=opened(b'Content-Length: 65536\r\n\r\n'); time.sleep(1.5); print('900 whole heads, no proof, body unsent',proc()); [c.close() for c in h]
P
tessr system engine stop
````

````
before                               4 threads, 44656 kB
900 heads left unfinished            4 threads, 45064 kB
900 whole heads, no proof, body unsent 904 threads, 74676 kB
````

**P28.**

````sh
rm -rf $1; $S/newrepo.sh $1 >/dev/null 2>&1; cd $1/w; git checkout -q -b x
sed -i 's/prefix = "ADR"/prefix = "DEC"/' .tessera/registries.toml; git commit -qam p --no-verify
echo "## plan"; tessr sync --plan; tessr sync --plan --json; echo; echo "## run"; tessr sync; git diff --stat; tessr system engine stop
````

````
## plan
read from origin (not fetched): default branch main unchanged
configuration: default branch at e154bc9ef953; your working tree's .tessera/registries.toml differs, and takes effect once it lands on origin/main
nothing to sync
digest 0ef688fcc1201137
## run
fetched from origin: default branch main unchanged
configuration: default branch at e154bc9ef953; your working tree's .tessera/registries.toml differs, and takes effect once it lands on origin/main
rewrote stale ADR-1 -> DEC-1 at docs/adr/ADR-001-first.md:1:3
rewrote stale ADR-2 -> DEC-2 at docs/adr/ADR-002-second.md:1:3
rewrote stale ADR-1.2 -> DEC-1.2 at docs/adr/ADR-002-second.md:3:5
next: git add docs/adr/ADR-001-first.md docs/adr/ADR-002-second.md && git commit -m "Record what tessr sync wrote"; land that commit on main (merge or pull request)
 docs/adr/ADR-001-first.md  | 2 +-
 docs/adr/ADR-002-second.md | 4 ++--
 2 files changed, 3 insertions(+), 3 deletions(-)
````

**P29.**

````sh
rm -rf $1; $S/newrepo.sh $1 >/dev/null 2>&1; cd $1/w
python3 - <<'P'
p='.tessera/registries.toml';s=open(p).read();i=s.index('[registries.adr]')
rfc=s[i:].replace('registries.adr','registries.rfc').replace('"ADR"','"RFC"').replace('docs/adr','docs/rfc')
open(p,'w').write(s[:i]+rfc+'\n[global]\nkey = "adr"\nprefix = "ADR"\ntitle = "Names"\nfiles = ["docs/lexicon.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n')
P
printf '# Lexicon\n\n| Id | Name | Aliases | Meaning |\n|---|---|---|---|\n' > docs/lexicon.md
git add -A; tessr check --tree staged | grep -A1 REMOVED; git commit -qm "global takes key adr" --no-verify; git push -q
echo "## converge"; tessr setup converge; echo "exit $?"
echo "## mint"; tessr mint adr Word; echo "exit $?"
echo "## check default"; tessr check --tree default | grep error
git ls-remote origin 'refs/tessera/alloc/adr'; git show refs/tessera/fetched/origin/adr:entries; git show refs/tessera/fetched/origin/adr:prefixes
tessr system engine stop
````

````
tessr: error[E-CONVERGE-REMOVED]: .tessera/registries.toml: the judged tree removes registry adr, whose ledger still holds an active row; expected every row of registry adr retired before it is removed, found ADR-1, ADR-2 active.
  next: restore [registries.adr] in .tessera/registries.toml, which keeps ADR-1; to remove adr instead, first end each active Entry on a branch that still declares it: tessr retire ADR-1 --force; land that branch, then record it:…
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-001-first.md:1:3: ADR-001 reads as ADR-1: ADR-1 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-1.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-002-second.md:1:3: ADR-002 reads as ADR-2: ADR-2 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-2.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-1.2.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-ENTRY-UNBOUND]: docs/lexicon.md: ADR-1 is unbound in the staged tree: no declaring row declares any of its names; expected a row declaring one of its names, found no name bound to it.
  next: to keep it: restore its row in a declaring file; to end it, drafted: tessr retire ADR-1
tessr: error[E-ENTRY-UNBOUND]: docs/lexicon.md: ADR-2 is unbound in the staged tree: no declaring row declares any of its names; expected a row declaring one of its names, found no name bound to it.
  next: to keep it: restore its row in a declaring file; to end it, drafted: tessr retire ADR-2
  1  E-CONVERGE-REMOVED
## converge
created directory rfc docs/rfc
created ledger rfc refs/tessera/alloc/rfc
wrote union merge adr docs/lexicon.md
next: git add .gitattributes && git commit -m "Merge registry rows by union" && git push origin main
exit 0
## mint
ADR-3	docs/lexicon.md
"Word" makes 0 citations in 0 files
exit 0
## check default
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-001-first.md:1:3: ADR-001 reads as ADR-1: ADR-1 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-1.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-002-second.md:1:3: ADR-002 reads as ADR-2: ADR-2 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-2.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-CITE-NAME-NUMBER]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 is a number of the global registry adr; a name is cited by writing it, never by its number; expected the words you mean, found ADR-1.2.
  next: write the words you mean: a name is never cited by a number
tessr: error[E-ENTRY-UNBOUND]: docs/lexicon.md: ADR-1 is unbound in the default tree: no declaring row declares any of its names; expected a row declaring one of its names, found no name bound to it.
  next: to keep it: restore its row in a declaring file; to end it, drafted: tessr retire ADR-1
tessr: error[E-ENTRY-UNBOUND]: docs/lexicon.md: ADR-2 is unbound in the default tree: no declaring row declares any of its names; expected a row declaring one of its names, found no name bound to it.
  next: to keep it: restore its row in a declaring file; to end it, drafted: tessr retire ADR-2
65c83372a14ca7feabd2a1f3207782008650e66b	refs/tessera/alloc/adr
1	active	ADR-001-first.md	4fec62c876ee1e42f361a0027454799ea50fc477
2	active	ADR-002-second.md	4fb4ebdbd0f8e7b9f2896e59a105eb2793af2b13
3	active	docs/lexicon.md#word	7d427bbd89c7100db48265a5ab5d46c5a25d17ef
ADR
````

**P30.**

````sh
T=$S/me/t/j5; $S/newrepo.sh $T >/dev/null 2>&1; cd $T/w
printf 'see remote::ADR-1 and ADR-1\n' > t.md; git add -A
python - <<'P'
import sys,os,json,types
sys.path.insert(0,'/home/user/tessera/tests')
from pathlib import Path
import support.lsp as L
W=types.SimpleNamespace(clones=[],doors=[],env=dict(os.environ)); repo=Path.cwd(); s=L.Session(W,repo)
text=(repo/'t.md').read_text(); u=(repo/'t.md').as_uri()
s.notify('textDocument/didOpen',{"textDocument":{"uri":u,"languageId":"markdown","version":1,"text":text}})
print('tokens  ',s.request('textDocument/semanticTokens/full',{"textDocument":{"uri":u}})['data'])
print('terminal',[(x['start'],x['end']) for x in s.request('tessr/terminalLinks',{"text":text.strip(),"cwd":repo.as_uri()})['links']])
a=(repo/'docs/adr/ADR-001-first.md'); (repo/'l.md')
r=s.request('textDocument/references',{"textDocument":{"uri":u},"position":{"line":0,"character":24},"context":{"includeDeclaration":False}})
print('refs',json.dumps(r[0]))
for d in W.doors: d.kill()
P
tessr system hint "see remote::ADR-1" | tail -1; tessr system engine stop
````

````
tokens   [0, 12, 5, 0, 0, 0, 10, 5, 0, 0]
terminal [(22, 27)]
refs {"range": {"end": {"character": 11, "line": 2}, "start": {"character": 4, "line": 2}}, "uri": "file://$S/me/t/j5/w/docs/adr/ADR-002-second.md"}
- ADR-1 "ADR-001 — First"
````

**P31.**

````sh
echo 'Cites ADR-1.2.' > n.md; sed -i 's/See.*/None./' docs/adr/ADR-002-second.md; p base
sed -i 's/^## 2. Two$/## 2. Fresh/; s/^Text two.$/Other./' docs/adr/ADR-001-first.md; p replaced
git config log.diffMerges off; tessr check --tree HEAD 2>/dev/null >/dev/null; echo "before merge $?"
git checkout -qb s; echo hi > z.txt; c z; git checkout -q main; git merge -q --no-commit --no-ff s 2>/dev/null; echo 'Cites ADR-1.2, reread.' > n.md; git add -A; git commit -qnm merge
tessr check --tree HEAD 2>&1 | head -1 | cut -c1-120; rm -rf .git/tessera/index; echo "-- index deleted"; tessr check --tree HEAD | head -1
````

````
before merge 1
-- index deleted
✓ 0 findings
````

**P32.**

````sh
D=$S/me/t/z3
$S/newrepo.sh $D >/dev/null 2>&1; cd $D
P=$(python -c "print('/'.join(['文'*80]*12))"); mkdir -p "$P"; git clone -q remote.git "$P/w"; cd "$P/w"; echo "path: $(pwd | wc -m) characters, $(pwd | wc -c) bytes"
git log --oneline | tail -1; tessr status 2>&1 | grep -o 'E-ENGINE[A-Z-]*\|found no.*'; echo "exit ${PIPESTATUS[0]}"; tail -1 .git/tessera/engine.log | cut -c1-140; pkill -f "engine --repo $D"
````

````
path: 2942 characters, 2942 bytes
7eb5e82 base
E-ENGINE-UNREACHABLE
found no answer within 15 seconds after 1 engine start.
exit 2
2026-12-23T15:24:32.222Z tessr engine 27831: 2 unadmitted connections closed in the last 60 s (0 past the head deadline, 2 over the head siz
````

**P33.**

````sh
T=$S/me/t/j3; $S/newrepo.sh $T >/dev/null 2>&1; cd $T/w
printf 'ADR-099\nADR-001.9\nADR-001.2\n' > t.md; git add -A; tessr check | grep 't.md:'
sed -i 's/^prefix = "ADR"/prefix = "DR"/' .tessera/registries.toml; git add -A; tessr check | grep ' t.md:'; tessr check --json | python -c "import json,sys;[print(json.dumps(e)) for e in json.load(sys.stdin)['errors'] if e['location']=='t.md:3:1']"
tessr system engine stop
````

````
tessr: error[E-CITE-UNKNOWN]: t.md:1:1: ADR-099 reads as ADR-99: ADR-99 was never allocated, though the ledgers were just fetched; expected an id up to ADR-2, found ADR-99.
  next: correct the id
tessr: error[E-CITE-SECTION]: t.md:2:1: ADR-001.9 reads as ADR-1.9: ADR-1 resolves, its section does not, and the line is not committed yet; expected an address under ADR-1 (1, 2), found ADR-1.9.
  next: correct the address
tessr: error[E-CITE-STALE]: docs/adr/ADR-001-first.md:1:3: ADR-1 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-1, found ADR-1.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:1:3: ADR-2 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-2, found ADR-2.
  next: tessr fix
tessr: error[E-CITE-STALE]: docs/adr/ADR-002-second.md:3:5: ADR-1.2 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-1.2, found ADR-1.2.
  next: tessr fix
tessr: error[E-CITE-STALE]: t.md:1:1: ADR-99 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-99, found ADR-99.
  next: tessr fix
tessr: error[E-CITE-STALE]: t.md:2:1: ADR-1.9 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-1.9, found ADR-1.9.
  next: tessr fix
tessr: error[E-CITE-STALE]: t.md:3:1: ADR-1.2 is written in ADR, a former prefix of registry adr, whose prefix is DR; expected DR-1.2, found ADR-1.2.
  next: tessr fix
{"code": "E-CITE-STALE", "expected": "DR-1.2", "found": "ADR-1.2", "location": "t.md:3:1", "message": "ADR-1.2 is written in ADR, a former prefix of registry adr, whose prefix is DR", "next": "tessr fix"}
````

**P34.**

````sh
echo "### path moved before first convergence"; new mv; git --git-dir=$D/remote.git update-ref -d refs/tessera/alloc/adr; git mv docs/adr docs/decisions; sed -i 's#docs/adr#docs/decisions#' .tessera/registries.toml; git commit -qnam move; git push -q origin main; git clone -q file://$D/remote.git $D/w2; cd $D/w2; git config user.name T; git config user.email t@e; tessr setup converge
````

````
### path moved before first convergence
tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/adr: origin holds no ledger of registry adr, though the default branch added ADR-2 at fd04fe210c12 after declaring the registry at fc820c7b275e: a ledger granted it on another remo…
  next: git remote rename origin fork && git remote add origin <the URL of the repository you forked> && git fetch origin && git remote set-head origin --auto && tessr system fetch
````


## 6. Not covered

- **Not repeated by me:** four of the seven cases of finding 12, and most of section 3. Subagents ran them, one per record, with
  ADR-8 cut in two and ADR-9 beside ADR-4. Each read its record whole; I read the parts the findings quote.
- **The suite:** never run whole, on the original or on the mutants.
- **Platforms:** Windows, macOS, disks that fold case, hosted remotes, and every time or cost figure (the machine was shared).
- **ADR-1:** the doors in a clone without the Default branch, states where two Ledgers own a prefix, the shape and view notices.
- **ADR-2:** drafts under a former prefix, damaged `granted` files, the exact `--json` of `sync`.
- **ADR-3:** the scan pool's failures, a package changed on disk, clients of another build, the record cache.
- **ADR-4 and ADR-9:** the template `setup detect` picks, `relink` of a renamed row, slugs under `unicode`.
- **ADR-5:** the cost of the history read, a horizon together with `reused` or `include`, an applied `registry move`.
- **ADR-6:** form changes across history, `E-CITE-HISTORY`, `E-GIT-VERSION`, `E-REWRITE-FILTER`, start-stamp conflicts.
- **ADR-7:** `registry migrate` and the Knowledge base file, the Global registry's cite policy, scopes with an address.
- **ADR-8:** the language server's statements, `setup declare` over paid debt, hook locations in rare clones.
- **Left out on purpose:** all that is marked decided and not built, to sign, or postponed; and what the earlier report holds.
