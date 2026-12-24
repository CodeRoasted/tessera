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
