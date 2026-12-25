Status: running

# Epic: safe exports

**Goal.** When somebody publishes a knowledge base with documents withheld, nothing withheld shows in what is published: no title, no path, no declared name, no address. And a copy of a Ledger pushed under another name stops no clone.

**Branch:** `epic/safe-exports`, from `origin/main` `9fdc7dc7`; pieces on `epic/safe-exports--<piece>`. **Started:** 2026-12-25 17:34 UTC. No deadline: the release waits.

**Orders read: up to E7, A6** (`origin/claudia/epic-orders`, EPIC-ORDERS.md: read before each piece, before a question, and every 30 minutes).

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 0. Compare main with the contract, then decide: join or build again | done: join (decision 3) | `--compare` | `91db0046` |
| 1. Contract of the residue gate, and of a file name that is no UTF-8 | done: reviewed twice, last sentences and the notice of E3 applied | `--gate-contract` | `70d6a95d` |
| 2. Tests of the gate | done: 64 faults planted, each caught in the end | `--gate-tests` | `56bc401f` |
| 3. Code of the gate | builder running, from the old code joined to main | `--gate-build` | |
| 4. Contract of the stray copy of a Ledger, on main | done: reviewed twice, last sentences applied | `--stray-contract` | `4e2259a0` |
| 5. Tests of the stray copy | done: on main 56 red, 10 green; 18 faults planted, 17 caught, the other held by a second guard | `--stray-tests` | `069ac312` |
| 6. Code of the stray copy | builder running | `--stray-build` | |
| 7. A file name that is no UTF-8: tests, then code | built: 39 new tests green, 2,565 around them, none red; judge running | `--names-build` | `8e3bf117` |
| 8. Judges: one per piece | | `--judges` | |

Order for each: designer, reviewer of the knowledge, tester, builder, judge; five different subagents.

## Decisions

1. **The quoting of commands stays out of this epic.** The record on values in suggested commands (section 2.24.14 of ADR-26) and `AC-draft-dce5e6-3` stand on `contract/nothing-withheld` alone. `contract/engine-environment-3` holds another rule: a character that a line cannot show is written as its escape, and a `next:` that would need one is words. We follow that one, print with the writers main has (`operand`, `command`), and bring neither the record nor its tests.
2. `heph/stray-refs` and `contract/stray-refs` are on main already; nothing is left to do there.
3. **The old code of the gate is joined to main file by file; it is not built again, and its branch is not merged.** The evidence, by the tests of `kleio/nothing-withheld` adapted to main (273 tests in 11 files): main's code gives 152 red and 121 green; with `src/tessr/kb` of `heph/nothing-withheld` put over main's, 1 conflict in all and 16 hunks elsewhere that apply cleanly, 368 of 369 green, these files and their nearest neighbours together. The one red is a golden file to write again. Main changed `src/tessr/kb` little since the branch began; most of the branch's 17 conflicts are in what we leave out, the quoting of commands. What the contract gained since is still to build, and nobody has judged that code on main: its judge reads it as new.
4. **The contract of the stray copy covers a copy and nothing more:** a ref whose head names another key than the ref's. A Ledger pushed under its own key behaves as on main, declared or not, since it cannot be told from a Registry's own. Nothing reads the history to say whether a key was declared before.

## Changes outside the files of this epic

None yet.

## Questions for the owner

**Answered by the orders:** the three limits of a stray copy are accepted, one sentence each in the guide (E1, done); `epic/numbers--wrong-ref` does not land in dev7, ADR-1.2 stands as we write it (E2); a withheld Registry's title, key and folder stay looked for under `redact` (E4); the other refs of Tessera are answered in the session (E5).

The notice before an export is built in this epic, with the gate's code: two sentences always printed when a view withholds something, the question only where a title of one word or in another case was seen, and with no terminal the same text, then the file (E3, E6, E7).

**Open, and it stops nothing:** under every policy, a withheld file's name is a hit inside a longer one, `011-ci.md` in a shown `011-ci-action.md`, so numbered registries on the same subjects meet it often: here, withholding the user guide refuses 34 lines in place of 11, and five entries of the guide in depth for their own file's name. The way out is to exclude or rename them. Recommendation: keep it, since the other rule lets `001-acquire-initech-old.md` out.

## Next step

2026-12-25 22:15 UTC: the builder of the stray copy checks the last older tests; the builder of the gate begins (a first one was stopped before it wrote); the judge of the unwritable names runs; the designer of the gate adds two sentences that its tester asked for.

Both contracts are settled. Read the builder of the stray copy, then give it to a judge. Read the gate's tester, then a builder starts from `--gate-build` with those tests, then a judge. Last: join, group the commits on a branch of its own name, one whole run on GitHub.

## For a successor

- A clone of this repository may be shallow: `git fetch --unshallow origin` first, or `ci/own_documents.py` and every count of commits are wrong.
- Tools: a venv with `.github/test-requirements.txt` and `pip install .`; `tessr setup hooks` puts the commit hooks in place; `apt-get install zsh fish`.
- Commit as `Claudia <agents@coderoast.fr>`.
