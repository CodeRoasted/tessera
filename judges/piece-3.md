# Judge 3: 6ef366d1 (epic/numbers--full-disk-build-2), REFUSED

Red tests: branch epic/numbers--full-disk-judge, tests/registries/test_drafts_sync_stopped_edges.py (6 fail on
6ef366d1). The same branch: test_allocator_mark_unwritten_rewound.py, guards for two gaps of the tests (section 4).
"Stopped" below: the engine ended (`os._exit`) just before one step, in a repository of my own: `adr` named
`{n:03}-{title}.md`, `design` in another folder, `tasks` rows, a drafted name, a drafted adoption, all citing and
linking to each other, citing files in 5 places. Real tessr, one engine per trial.

## 1. A title edited after a stop splits the document (high)
File names that hold the title. Stop before the first draft is deleted; edit the draft's title; run `tessr sync` or
`tessr draft stop` again. Observed: exit 0; `001-better-thing.md` created, the draft deleted, `001-first-thing.md`
left. The number stays bound to the old file; the edited text is an unregistered file; `tessr check` exits 1,
E-ENTRY-UNREGISTERED, whose `next:` would adopt it under a second number. The validation so grants a tree its own
commit is refused in. No byte is lost. Contract (AC-draft-fd2ea1-2, UGD-3): E-SYNC-CONFLICT, both files kept.
Cause: `_final_path_refusal` and `_finals_left` look only at the path the title gives now.
Smallest change: for a draft the `map` already gives a number, also look at the path the Ledger's row records
(`_recorded`): a file there, at another path than the title gives, is E-SYNC-CONFLICT.

## 2. The finishing run's `next:` commits a part of the work (medium)
Stop before `.tessera/moves` is deleted, run `tessr draft stop`: exit 0, `next: git add .tessera/moves && git commit`.
Done as told: the four final files stay untracked, `tessr check --tree HEAD` has 47 findings. Stop before the second
draft's deletion: the first draft's deletion is not in `git add`; 13 findings. Documents are safe in the tree, but the
commit is refused where it lands. e05ceffe prints the same line at the same stop, so this is older than the piece.

## 3. The suite's reds
- AC-312: the code's (service.py:5823, `mark_next`).
- AC-481: the printed text ends `tessr draft stop --plan`; the collector reads STOP inside STOP_AGAIN. Source to change.
- AC-354 [other-5]: same change of the test on epic/numbers--ledger-tests-b, not a defect. AC-130 [other-2]: that branch
  changes it the same way; I did not run it.
- Criterion 4 (index records, no room to start): no source of this diff does it.
- AC-244: 59.984 s for 60 s, in code this diff does not touch; probably timing, not proven.

## 4. Faults planted
| Fault | The builder's tests |
|---|---|
| each draft deleted once its final file is written | caught (2, the test of the order; the kill tests ran past my 10 minutes) |
| findings of the draft files ignored too | caught (1 failed) |
| link findings ignored when a final file is left | caught (1) |
| a final file never compared with its draft | caught (6) |
| the mark's error swallowed in `Allocator.write` | caught (9) |
| the mark's error swallowed in `mint_first` | NOT caught (13 passed); whether anything a user sees changes was not looked at |
| a batch's second refusal hidden | caught (4) |
| `fetch` without `move_marks` | NOT caught (7 passed): with the remote rewound, `adopt` then exits 0 and pushes a number again |
| the lazy fetch raises the mark's error | NOT caught (5 passed): `check`, `brief`, `resolve` then exit 2 |

The build itself behaves in the last two; only the tests are blind. test_allocator_mark_unwritten_rewound.py catches the
`move_marks` one (adopt, converge); its lazy-fetch test passes on the build; I did not run it on that fault, a script of the same steps shows it.

## Held
- Sweep, real tessr, my repository: `draft stop` (141 steps) killed at 16 steps with `tessr fix` before the next run,
  ENOSPC at 15 others; `sync` (116 steps) killed at 8, ENOSPC at 4 with `tessr fix`. Each time: no prose out of every
  file, E-SYNC-CONFLICT on the failures, and the next run ends with the undisturbed tree. A sample, not every step.
- `draft stop --plan` then `--digest` after 5 stops; `git restore .` between runs (4); a second clone finishing (2): the
  tree equals the undisturbed one; no draft got a second number.
- False findings after a stop: dead link in draft and final, wrong section, wrong anchor, unknown number or draft, bogus
  `draft` line, copy of a final file, deleted document: refused E-DRAFT-FINDINGS wherever run, nothing pushed.
- After an unwritten mark and a rewound remote: mint (adr, another registry, a name), sync, adopt, converge, and mint
  after check, status or an engine restart: E-ALLOC-REGRESSION, no number given. With the mark still unwritable: status,
  check, brief, resolve, fix, `sync --plan`, `mint --plan` and `mint --provisional` answer, the lazy fetch included.
- Unwritten mints, 8 cases (`--also`, rows, a text key holding `|`, a name with an alias, two adoptions; file, mark or
  both): each number told with its `next:`; `tessr system fetch` then exits 0. I did not write the rows by hand: the
  builder's tests do.
- Against e05ceffe, 22 commands (sync, draft stop, mint, adopt, check): same output; same git processes, but 2 more in
  one refused `draft stop --plan` (47 for 45).
- Time, a clone of this repository, `draft stop --plan`, itself refused for 6 findings on both builds, 2 rounds of 3 on
  a loaded machine: e05ceffe 29.4, 3.9, 3.8 / 30.2, 4.7, 4.3 s; 6ef366d1 28.9, 3.7, 4.1 / 30.5, 4.4, 3.9 s. No plan
  that passes, and no `sync`, was timed there.

# Second part: b6055374, then 173df364 (epic/numbers--full-disk-joined): ACCEPTED

173df364 differs from b6055374 in one move, `nameless` from doors/client.py to foundation/runtime.py, same body; a cold
start, a kill in the probe and a 32 KiB file limit were run again on it. Everything else below ran on b6055374.
Same kind of repository as in part one, `adr` file names holding the title.

## What was refused is repaired
- Title edited, or two titles exchanged, after a stop: with a final file written, E-SYNC-CONFLICT, nothing pushed, all
  bytes kept; with none written, the document goes to its recorded path and `check` passes. Moving the file away as the
  `next:` says, the next validation finishes with the edited text.
- Changed `file_name` template between the runs: same tree, `check` passes. Edited title of a drafted row: finished.
  Not tested: a changed prefix (my configuration was refused E-CONFIG-SCHEMA).
- The finishing run's `next:` left no file of the act out at 27 stops, a write's leftover temporary file aside.

## Low, none refuses the piece
1. `next:` names a tracked or new file of the user's that holds a number of the act (`user.md`, `mine-new.md`), in a
   finishing run and in a sync after an earlier one never committed; not in an ordinary later sync. Pasted, it commits
   a half-written page on the work branch. No byte is lost. Narrower: for a tracked file, ask that HEAD's text cite or
   link a draft.
2. It leaves one out if the user committed the final files by hand between the runs: `onlylink.md`, whose only change is
   a link's destination. HEAD then keeps a dead link until that file is committed.
3. A final file the user moved into a subfolder while its draft still stands: `tessr sync` writes it again at its
   recorded path and exits 0, so two files hold the text; `check` then exits 1 (I read its first finding only, a relative link
   of the moved copy). The validation refused (8 findings).
4. E-SYNC-CONFLICT in a validation ends `tessr sync`, not `tessr draft stop --plan`; there `tessr sync` prints the plan.

## A link to a deleted draft (2f2cb019), one draft left
Refused E-DRAFT-FINDINGS, nothing pushed: in `aa.md` inline, with an anchor after accents, reference-style; in a draft of
another Registry; in a draft minted since. Let through and rewritten: Citations of it, in text and in a link's text, and
in a new draft. In the draft the run deletes: good with an anchor and by reference, refused with a wrong anchor.

## The probe
Only before a start: 3 steps cold, none warm. 6 and 8 clients cold at once: all exit 0. A tmpfs of 256 KiB filled:
E-ENGINE-EXHAUSTED in 0.3 s, `clone-id` there or not, and with 45 KiB free (refused by choice, under 64 KiB); room again:
exit 0. Read-only folder: E-ENGINE-UNREACHABLE at `.git/tessera/engine.lock` in 0.4 s, no traceback. Killed in the probe:
no file left, the next command exits 0. RLIMIT_FSIZE of 32 KiB: exit 0. A quota (EDQUOT) was not set up: read only.

## The three faults, and four more
| Fault | Now |
|---|---|
| `fetch` without `move_marks` | caught (2: adopt, converge) |
| the lazy fetch raises the mark's error | caught (2) |
| the mark's error swallowed in `mint_first` | was still missed; it matters: of two mints, the Ledger that lost is built again and a number granted. New test on my branch, green on the build, red on the fault |
| recorded path not used by the grant | caught (1) |
| `_left_uncommitted` skipped | caught (4) |
| every link settled | caught (1) |
| no probe | caught (1) |

## Kills, cost
- Stops of the new build: `draft stop` 9 of 135 steps, `sync` 12 of 106, killed and ENOSPC in turn: no prose lost, same
  tree, `next:` whole. A sample.
- git processes against 6ef366d1, 8 commands: the same, but 171 for 170 in a sync that grants while the Ledger's `map` holds
  drafts.
- This repository, three warm `sync --plan`, engine and git CPU: new 14.1 and 14.7 s, 6ef366d1 13.3 s, on a loaded
  machine; wall times too noisy to compare. A `sync` that writes was not timed there.

# Third part: the merge aa6bf284 (epic/numbers--join-disk): REFUSED on one promise

No prose was lost in any trial. One promise accepted at 173df364 is broken by the join.
Red test: df53d873 on epic/numbers--full-disk-judge (2 fail on aa6bf284).

## 1. A draft no commit holds, retitled after a stop, takes a second number (medium)
Draft minted, never committed. `tessr sync` or `tessr draft stop` grants DEC-1, writes its final file, cannot delete the
draft (ENOSPC). Title edited, same command: exit 0, DEC-2 granted to the edited text, `001-first-thing.md` left as DEC-1,
both in the `next:`, `check` passes. With plain names (`DEC-1.md`) too. The same with two drafts whose titles are
exchanged: four documents. A committed draft is still refused E-SYNC-CONFLICT, nothing pushed.
Cause: the ledger contract tells a draft by its title now or in its file's history; here there is none. It accepts "a
second number" before the first commit (ADR-2.2, *It errs towards a gap*), but this is no gap: the first number has a
document, the old text. AC-draft-fd2ea1-2 and UGD-3 ask E-SYNC-CONFLICT.
Smallest change: before a grant, for a draft whose id the `map` holds and reads as another document's, look at the path
each of those numbers' rows records: a file there that HEAD does not hold is E-SYNC-CONFLICT. A document of another clone
that landed is in HEAD, so it is not caught.
With no final file written, the retitled draft takes a new number and the first is a gap: as the ledger contract says.

## 2. A mint over a purge it never fetched, with the mark unwritable, tells no number (low, very rare)
Clone at counter 4, floor at 6 unseen, `mint A --also B --also C` pushes first, high-water.json raises ENOSPC. Exit 2,
E-ENGINE-EXHAUSTED only: DOC-5, 6, 7 are in the Ledger, none is named, no file written. DOC-7 is above the floor, so it
is a granted number not told. `tessr status adr` lists the three as pending; the next mint gives DOC-8. DOC-5 and 6
stay `active`, not released, in the later acts I ran. Cause: the grant counts as lost, so `_unmarked` sees nothing landed.
Smallest change: where `_unsettled` holds a commit, name its numbers in that refusal.

## Held on aa6bf284
- Kills and ENOSPC in turn: `draft stop` 11 of 123 steps, `sync` 9 of 94: no prose lost, same tree, `next:` whole.
- Title edited or exchanged, committed drafts: conflict beside a final file, else the recorded path.
- Unwritten mark, remote rewound: mint, other Registry, name, adopt, sync, converge, fetch, mint after check or restart: all
  E-ALLOC-REGRESSION, remote untouched; `sync --plan` and brief answer.
- Number released by a reset, its draft validated again and killed at 4 places: finished as DOC-6, no third number.
- A purge landing between a validation's fetch and its push, with ENOSPC on the file, a kill, or the mark unwritable: the
  next run ends as DOC-4, DOC-3 released, `check` passes.
- The same mint as in 2 with two files unwritable instead: both numbers told, the third listed as written.
- A new Registry whose Ledger waits for a word, met by the finishing run: E-ALLOC-ABSENT, no file or ref moved; once the
  owner starts it from another clone, the run finishes. I did not type the word at the validation's own question.
- My three faults replanted: all caught (1, 2 and 1 tests). Unplanted, the 32 tests of three files pass (both files of the unwritten mark, the edges of a stop).
- tests/support/pairs.py: no teeth lost. The word is given in the template's own world, in Local mode alone; each copy runs
  in the test's world, which does not own it, so a Ledger lost there is still refused.
- Read, not run: a number that landed above the counter (`overtaken`) while the mark cannot be written: the mark's refusal
  comes first and names it as not landed. The listed limit (two documents, one id) was not run.

# Fourth part: c2657cba (epic/numbers--join-disk): ACCEPTED; the verdict on the join is closed

## 000a4413, the retitled draft
- Refused E-SYNC-CONFLICT for `sync` and `draft stop`, `--plan` included, files kept. Both ways out were followed as
  printed: the title given back ends under DEC-1; the final file committed, the draft takes DEC-2. `check` passes after each.
- Title and body both edited: the title given back meets the older conflict, whose `next:` (move the file away) then
  ends under DEC-1. Two steps, no text lost.
- Never met by: drafts synced one after the other with no commit, titles edited before each; the same by validations; a
  drafted adoption; a row; a second branch over untracked final files; `git stash -u` and pop after a stop; a draft that another
  clone validated; a lost provisional.json with the first document committed. With it uncommitted: refused, as decided;
  committing it, as printed, goes on.
- As the contract says ("errs towards a gap"), with no final file in the tree a never-committed draft or row retitled
  after its grant takes a second number: final file deleted by hand, a row not rewritten yet, a copy validated elsewhere.
- A number a reset released is left out of the test by `giving`: read, not run. One a purge took: run, not met.

## 8aa372bf, the numbers of a mint over an unseen purge
`DOC-7 landed with no file written; DOC-5, DOC-6 landed, not yours: recorded before by a purge or a clear`. Not misleading:
none of the three is given again, a DOC-7 written by hand is bound, the validation in the same case goes on under
DOC-4. Exit 1 is E-ALLOC-MARK's own. Low: it names neither DOC-7's title nor its path, and `status` lists DOC-5 and
DOC-6 as pending. No test held it: added, on epic/numbers--full-disk-judge.

# Fifth part: e27cb4a8 (epic/numbers--train-disk): ACCEPTED
- Read: the one code conflict (service.py) leaves no trace of the batch's helper; ruff passes. The refusal says E-MINT-WRITE.
- Real tessr, `scope = "acme"`, `api` stored inside `adr`'s folder (`candidates = "named"`), ids cited bare, as `acme::<id>`,
  in a link's text and in code: `draft stop` 13 of 63 steps and `sync` 7 of 62, killed and ENOSPC in turn, `tessr fix`
  before every third: no prose lost, same tree, the scope kept.
- Entry unwritable, with `--also`: Directory, nested Directory, heading rows: each number told, E-MINT-WRITE, exit 2; the
  same for one table row; with the mark too, both refusals. A first line written by hand is bound in `adr` and in `api`.
- Clear's way back: test_purge_undo, test_reset_way_back and _digest, 32 pass; no trial of my own.
  The four files of unwritten mints and marks and of a stop's edges: 37 pass.
- Low, comes from piece 3, not from this merge: a file that writes another scope before this clone's own Provisional id
  (`other::DEC-draft-<this clone>-1`) stops a stopped validation from finishing: `drafts.settled` rewrites it in the copy
  that is judged, which gives a false E-CITE-SCOPE, so E-DRAFT-FINDINGS until that text goes. Nobody has a reason to write
  it; my trial did. Change: rewrite no id after `::` but the repository's own scope's, in `settled`.
