Verdict: refused

# `given-number`: the judgement

Judged at `cf39c55e`, code `758cabd9`, on 2026-12-24, by an agent that wrote none of it. **V**: I ran it. **I**: inferred. My drivers are in the scratchpad,
`judge-gn/`: `walk.py` (random histories), `tree/tests/registries/test_judge_given.py` (clones and a host, the command line), `faults.py`, `moj.py`,
`scale.py`. Load 24 to 30 on 4 cores: a clock time says little.

**Why.** The design's first lines admit three cases in which a number is lost before its recording. I found five others, 1 to 5 below: in
four the number is lost behind a green check, in one it is granted where nobody may choose. The core holds: no Ledger held a number twice, and once a row stood, nothing I did moved it.

## What the first lines do not admit
Toy of the criteria. `x` and `other` are two documents at 4033. "Counts" is the same Registry with `counter_start` and a Ledger, before the key.

| | The steps | What happens (V) |
|---|---|---|
| **1. A document the key's commit renames** | counts; `text/4033-x.md` lands, not adopted; the commit that declares the key also renames it, unchanged, to `4033-xx.md` | `main` is red, `next: tessr sync`; `tessr sync` says `nothing to sync`, exit 0, for ever. The next recording takes R past it. The file deleted, `main` is green, and `other` is recorded as `RFC-4033`. The same where the key was dropped, the file moved, the key put back |
| **2. The same, two files at one number** | counts; `x` and `other` at 4033, neither adopted; the key's commit renames `x` | `tessr sync` grants 4033 to `other`, exit 0, and asks nobody. Section 2.2 says granted to neither |
| **3. A key declared, then dropped, before the first recording** | counts; the key lands; branch `cfg`, green, drops it; `x` lands; `cfg` is merged on that green; `x` is deleted | `main` is green; `tessr mint` is not refused. The key put back, `other` passes and is recorded as `RFC-4033`. Every pull request was green at its check, with no direct push and no forced one |
| **4. R under a schema this build no longer reads** | the Ledger's R names a commit under the schema before a bump; `x` lands, is deleted, then the bump lands | nothing is due: 4033 is free (V in the walk alone, schema 14 in the place of the older one). It waits for the first bump after a release |
| **5. A forced push that drops no landing** | R names a commit whose `exclude` hides `40*.md`; `main` is forced back before it; `x` lands after, then is deleted | in a clone that holds the dropped commit: green, `other` passes, `tessr sync` says `nothing to sync`. In one that does not: red. Two clones, two answers at one commit; C17 says that no finding depends on what a clone saw |

**The causes**, in `src/tessr/registries/given.py`:
- 1 and 2: `_apply` follows a file that no declaration had given yet as a document with `landed` None; `_redeclared` then passes over it, since it is
  `followed`. A document that the declaration brings in must land there, moved in that commit or not.
- 3: with no R, `read_tree` reads nothing once the tip counts, and `_declared_since` stops at the last run of declarations. The record says that a
  Registry that drops the key "is read until what is due has its row". That is false until a first recording has granted something, since a
  `tessr sync` with nothing to grant writes no R. **It is the state of every repository that already uses Tessera and adds the key.**
- 4: `_walk` takes "the last one before it that this build can read" from R alone, and never looks before R.
- 5: `_walk` starts from R's configuration even where R is no ancestor of the tip.

## Two answers that are false
- **6. Two maintainers settle a contested number at once**: `A` runs `tessr adopt text/4033-x.md`, `B` `tessr adopt text/4033-other.md`, their pushes held to
  meet. Both exit 0, both print `(granted: the document main holds keeps the number)`. The Ledger holds `other` alone. `_adopt_given` drops the row
  the other clone wrote and keeps its own answer. Expected: `E-ENTRY-TAKEN`, exit 1.
- **7. A Registry that counts is granted a number.** The key dropped, `text/4035-z.md` lands, nobody adopts it, a commit moves it to `4036-z.md`:
  `tessr sync` prints `recorded RFC-4036`. Section 2.2 and C15 say that such a file is granted nothing. `_apply` sets `landed` without asking whether the
  numbers are given at that commit.

## What must change
1. Cases 1, 2, 6 and 7: the code, and a test for each. They contradict the record as it stands.
2. Case 3: the code (a first R written when the key lands, or every run of declarations read), or the first lines and section 2.2 admit it.
3. Cases 4 and 5: the code, or the first lines, section 2.2 and "every way a number can still name two documents" admit them. For 4, a look before R
   for a readable configuration; for 5, R left aside when the tip does not descend from it.
4. The two surviving faults below that touch the promise, F1 and F2, need a test.
No redesign: the Ledger alone as holder, and the read since R, are sound.

## The search
- **The walk against a model**, commits of random landings, deletions, renames, edits, renumberings, changed exclusions, templates and folders, key dropped and
  put back, recordings at random. Without a change of the key: 700 histories, 7,081 commits (300 of them with a key newer than the Ledger), **no loss beyond
  the admitted ones** (3 flagged, each a recorded document replaced in place, then moved). With it: 500 histories, 5,039 commits, 35 flagged: case 3, 25; case 7, 5; cases 1 and
  2, one each; 3 admitted or harmless.
- **By hand, three clones and a host**: 22 scenarios, cases 1 to 3 and 5 to 7 by the commands themselves. What stood: landings under a configuration this build cannot read, with a
  readable R; `retire` and `relink`, `--now` included, of an unrecorded number, refused; a Registry's key renamed past the check, red; a repository
  where every branch drafts, recorded by its validation, as record 2.4 says and no test shows.
- **Seen, not counted**: a second document landed at a retired Entry's recorded path has a notice on its pull request and nothing on `main`: exit 0, `brief` still says `retired`. C18 allows
  the notice; nothing says that `main` is silent after it.
- **Not searched**: merges in the random histories (squash and merge commit by the piece's own tests alone), Scopes, a real host, Windows.

## Planted faults (`faults.py`, one at a time in a copy, the three red tests repaired there)
| Fault | Caught by |
|---|---|
| the first of two landings takes the number | C15, `sync_records_the_rest…` |
| a retired path brought back gives no notice | C18, `landed_again…` |
| the tip's binding of a moved Entry is not read | C5, `new_file_at_the_old_path` |
| **F1** a recorded document moved to another number gets that number too | **none**, of 88 |
| **F2** a recording names the tip as R though a number is contested, so the contest is forgotten | **none**, of 88 |
| **F3** an adoption overwrites the row another clone has just written | **none**, of 88 |
| **F4** the `landed` line is not carried by later commits | **none**, of 88 |
| **F5** a number at or below the Reset floor is granted | none of the 3 nearest tests; the rest not run |
| **F6** a shallow history is read as whole | none of the 6 nearest tests; the rest not run |
| **F7** with no R, the walk starts at the newest change of the configuration | none of the 8 nearest tests; the rest not run |
| **F8** a file that comes back before the recording is another document | **none**, of 88 |
| **F9** a document that a branch loses is not named under `--changed` | **none**, of 88 |

"Of 88": the four files `test_adoption_given*.py` and `test_check_given*.py`, whole. **F1, F2 and F3 each break the promise.** F3 is case 6 made worse: no test has two adoptions meet.
No test names a Reset floor or a shallow clone. F4 and F7 may cost time alone; I did not find a wrong answer from them.

## What the builder and the design say, checked
- **The three red tests are what he says** (V). C12 reads `entries` where the successor is in `superseded` (UGD-17); C15 leaves the untracked
  `.tessera/moves`, so the clone still drafts; C15 wants exit 1 where UGD-20 gives `E-ALLOC-REMOTE` 2. Each repaired in that one line, the three pass. The tester repairs
  the first two; the criterion takes exit 2.
- **That refusal's `next:` is wrong here**: `until then mint with --provisional`, in a Registry that refuses every mint.
- **Who does not use the key**: `bytes.py` run again, 9 Ledger commits in two Registries: every file but `minter` equal, the initial commits by the same id, the
  same exits. C14's four tests pass. His build of main is `0e2b4969`, file for file (V). Main has moved since: `src/tessr/engine/service.py` conflicts with it.
- **Trials run again**: ember-rfcs (5 landings, red twice, 2 syncs, 0 refused, the same 61 findings) and rust-rfcs (6, 3, 3, 1 refused, the same 314): his figures.
- **A project the design did not name, moj-modplatform** (`moj.py`; the records' folder alone, 22 commits, February 2025 to July 2026): 9 new records, `main` red 9 times, 9 `tessr sync`,
  2.6 to 4.2 s each, green after each but for one dead link. One sync for each document, as said: no day had two.
- **A cost the report does not give**: until its first recording, a Registry that adds the key reads all its documents at each `check`. At 1,500 documents, engine
  processor time for a warm check: 0.7 to 1.1 s before the key, 1.7 to 2.4 s after it, 0.8 to 1.1 s once something is recorded. A project may stay there for weeks. A first R cures this and case 3.
- **Older tests**: five files of the domains touched (`test_adoption`, `test_converge`, `test_ledger`, `test_entries`, `test_allocator_mint`): 166 passed. No older test was
  changed: the one shared hunk, in `tests/support/world.py`, admits the new notice alone.

## Not covered
The time of `check` without the key, his alternated runs taken as they are. The older files he ran and I did not. The guides and rulings, not written. Case 4 by the commands.
