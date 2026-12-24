# The builder's report on the numbers, for the epic numbers

The numbers contract is built and ready for a judge. The branch is `heph/ledger-trust` at `e7be3d7d`, worktree `/home/windows/workspace/heph-trust`. That last commit is empty, so the code is that of `6291196c`, with your `adced29b` merged. After the run, main moved to `be154a71`; it merges without conflict, but the two have not been run together.

## Whole run on GitHub (51440574242, on `6291196c`)
Six parts: **9990 passed, 80 failed**. The slow part is green (24 tests). I know of no failure that is the code's. No test was changed.

| Cause | Tests | Count |
|---|---|---|
| A convergence, mint or install is run with no word, or the test expects the old `next:` | `AC-253` ×17, `AC-261`, `AC-106`, `AC-165`, `AC-139`, `AC-15`, `AC-16`, `AC-535`, `AC-273`, `AC-473`, `AC-11` `deleted_ref`, `AC-14b`, `a_response_carries_the_coordinate`, both `test_names_registries` | 31 |
| The harness gives the word first and reruns, so the Ledger already exists | `AC-174` ×7, `AC-125` ×3, `AC-5`, `AC-23`, `AC-275`, `AC-347`, `AC-471`, `AC-512`, `AC-513`, `init_leaves_an_unnumbered_file`, `detect_proposes_renames`, `a_side_effect_names_the_other_registry` | 20 |
| The fixture lands a number above the counter: `E-ALLOC-LANDED` | four "released" tests, `AC-11` `rewound_head`, `AC-219`, `AC-64` | 7 |
| Another old rule | `AC-82a`, `AC-135`, `AC-265` ×2, `AC-287`, `AC-472`, `UC-1`, and the verbs table without `put back` | 8 |
| The test itself | `AC-138`, `AC-189`, `AC-386`, and `every_wait` (two unbounded waits in `question.py`) | 4 |
| Contract text | `AC-17`, `AC-88`, `AC-422` | 3 |
| Questioned, see below | `AC-130`, `AC-354`, three `adopt --plan` cases, the reset that joins histories | 6 |
| `AGENTS.md` not regenerated | `the_committed_agent_files…` | 1 |

**The three tests you named:**
- **`AC-23` and `init_leaves…`:** an adoption no longer starts a Ledger, so the harness runs `setup converge` first.
- **The reset test:** its clause holds, because the draft gets a new number. Only its last line fails.

**`AGENTS.md`:** `tessr setup agents` adds one line, telling agents to stop and ask the human before a registry's numbers are started. I left it out because it changes the agents' own instructions. That needs the Founder's yes.

## Rule 5
- **Whose number it is:** `src/tessr/registries/mapped.py`: `with_drafts` (35), `number_of` (107), `_landed_elsewhere` (122), and `values` (161), which follows merges.
- **What a citation means, and the choice between two numbers:** `src/tessr/registries/drafts.py`: `given`, `granted`, `choices` (36 to 79).
- **The stated limit:** `b`'s validation now prints `already granted: `DEC-1` <path>`.

## The other items
- **High-water mark:** it is on the disk before a command answers.
- **`E-DEBT-STALE`:** no test fails on it.
- **Explain texts and guides:** both guides were replayed with their setups corrected, and the guide tests pass on GitHub.
- **Defects of mine that the runs showed, now repaired:**
  - a language-server crash;
  - `status` writing a record;
  - `reset --plan` fetching before it read the marks;
  - a false "landed after its declaration" notice;
  - a validation's plan refusing where its run asks.

## Costs, main against mine
400 entries, 20 alternated rounds. The machine's load was about 34, so the times are rough.

| | git processes | median ms |
|---|---|---|
| check | 17 / 17 | 277 / 291, then 249 / 245 |
| mint after a landing | 23 / 25 | 348 / 422 |
| mint, nothing landed | 29 / 26 | 375 / 380 |

Kleio's bounds hold.

## Not verified
- Windows, macOS, and Python 3.13 or 3.14.
- Times on a quiet machine, and engine start and queue time.
- The merges with `heph/object-view` and `tessr-defect-repairs`. Both conflicted textually when I last tried.

## For Kleio
- **`AC-130` and `AC-354`:** a refused fetch now records a head that git had already brought, as `AC-draft-ac9003-1` asks (*What each clone saw is read first*). The tests want the marks unchanged.
- **Three `adopt --plan` cases:** clone `b` is not level with the remote, and that plan never fetches (`ADR-5.2`, `AC-219`).
- **`costs_no_act_a_git_process`:** it sometimes fails while copying a repository that git is maintaining.

## For Daidalos
1. `ADR-2.2` says a refused fetch "moves no mark". Does that include the heads git brought before it?
2. After a reset, should a number given twice go to the document that landed? Today it is released (`AC-106`).
3. The five drafted criteria would get their numbers out of file order, which breaks `AC-17` once validated.
4. Two texts need a repair: the wrapped line at `ADR-002`:1230 (`AC-88`), and `TASK-2` in `ADR-002` (`AC-422`).

## What the judge should attack first
1. Two `draft` lines with one id in one tree, after a union merge: a citation is rewritten to only one of the two.
2. A draft whose landed document was then moved on main takes a second number.
3. A read whose mark cannot be written still answers, and says nothing.
4. The merge with main's planned names: a validation with drafted names and no Global Ledger. I tried it by hand, and no test covers it.
5. Races between the fetch and the push in a validation over several registries.
