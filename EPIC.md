Status: running

# Epic: safe exports

**Goal.** When somebody publishes a knowledge base with documents withheld, nothing withheld shows in what is published: no title, no path, no declared name, no address. And a copy of a Ledger pushed under another name stops no clone.

**Branch:** `epic/safe-exports`, from `origin/main` `9fdc7dc7`; pieces on `epic/safe-exports--<piece>`. **Started:** 2026-12-25 17:34 UTC. No deadline: the release waits.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 0. Compare main with the contract, then decide: join or build again | running | `--compare` | |
| 1. Contract of the residue gate, on main | designer running | `--gate-contract` | |
| 2. Tests of the gate | after 0 | `--gate-tests` | |
| 3. Code of the gate | after 2 | `--gate-build` | |
| 4. Contract of the stray copy of a Ledger, on main | designer running | `--stray-contract` | |
| 5. Tests of the stray copy | after 4 | `--stray-tests` | |
| 6. Code of the stray copy | after 5 | `--stray-build` | |
| 7. Judges: one per piece | | `--judges` | |

Order for each: designer, reviewer of the knowledge, tester, builder, judge; five different subagents.

## Decisions

1. **The quoting of commands stays out of this epic.** The record on values in suggested commands (section 2.24.14 of ADR-26) and `AC-draft-dce5e6-3` stand on `contract/nothing-withheld` alone. `contract/engine-environment-3` holds another rule: a character that a line cannot show is written as its escape, and a `next:` that would need one is words. We follow that one, print with the writers main has (`operand`, `command`), and bring neither the record nor its tests.
2. `heph/stray-refs` and `contract/stray-refs` are on main already; nothing is left to do there.

## Changes outside the files of this epic

None yet.

## Questions for the owner

None yet.

## Next step

Read the three subagents of the first wave, then decide on join or rebuild and write the reason here.

## For a successor

- A clone of this repository may be shallow: `git fetch --unshallow origin` first, or `ci/own_documents.py` and every count of commits are wrong.
- Tools: a venv with `.github/test-requirements.txt` and `pip install .`; `tessr setup hooks` puts the commit hooks in place; `apt-get install zsh fish`.
- Commit as `Claudia <agents@coderoast.fr>`.
