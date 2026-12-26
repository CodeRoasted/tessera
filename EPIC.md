Status: running

# Epic: safe exports

**Goal.** When somebody publishes a knowledge base with documents withheld, nothing withheld shows in what is published: no title, no path, no declared name, no address. And a copy of a Ledger pushed under another name stops no clone.

**Branch:** `epic/safe-exports`, from `origin/main` `9fdc7dc7`; pieces on `epic/safe-exports--<piece>`. **Started:** 2026-12-25 17:34 UTC. No deadline: the release waits.

**Orders read: up to E13, A8** (`origin/claudia/epic-orders`, EPIC-ORDERS.md: read before each piece, before a question, and every 30 minutes).

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 0. Compare main with the contract, then decide: join or build again | done: join (decision 3) | `--compare` | `91db0046` |
| 1. Contract of the residue gate, and of a file name that is no UTF-8 | done: reviewed twice, last sentences and the notice of E3 applied | `--gate-contract` | `606a6a210`, frozen |
| 2. Tests of the gate | done: 64 faults planted, each caught in the end | `--gate-tests` | `f0ffd8ab9` |
| 3. Code of the gate | **closed: accepted by its judge**, its last commit included; 1,732 tests green on and around it | `--gate-repair` | `e78a99b68` |
| 4. Contract of the stray copy of a Ledger, on main | done: reviewed twice, last sentences applied | `--stray-contract` | `f970a2f3`, frozen |
| 5. Tests of the stray copy | done: on main 56 red, 10 green; 18 faults planted, 17 caught, the other held by a second guard | `--stray-tests` | `28b34602b` |
| 6. Code of the stray copy | accepted at `abc993812`; the small commit refused since is repaired (`fff513920`), 406 tests green after it; its judge reads that commit alone | `--stray-repair` | `3f0a03f08` |
| 7. A file name that is no UTF-8: tests, then code | **closed: accepted by its judge**; two printed answers repaired since, with their tests | `--names-build` | `0967d27ca` |
| 8. The join of the three pieces | holds everything, and main with #438; the tests nearest to the conflicts: 1,200 green, 6 red for two small reasons, being repaired | `--join` | `27616664c` |

Order for each: designer, reviewer of the knowledge, tester, builder, judge; five different subagents.

## Decisions

1. **The quoting of commands stays out of this epic.** The record on values in suggested commands (section 2.24.14 of ADR-26) and `AC-draft-dce5e6-3` stand on `contract/nothing-withheld` alone. `contract/engine-environment-3` holds another rule: a character that a line cannot show is written as its escape, and a `next:` that would need one is words. We follow that one, print with the writers main has (`operand`, `command`), and bring neither the record nor its tests.
2. `heph/stray-refs` and `contract/stray-refs` are on main already; nothing is left to do there.
3. **The old code of the gate is joined to main file by file; it is not built again, and its branch is not merged.** The evidence, by the tests of `kleio/nothing-withheld` adapted to main (273 tests in 11 files): main's code gives 152 red and 121 green; with `src/tessr/kb` of `heph/nothing-withheld` put over main's, 1 conflict in all and 16 hunks elsewhere that apply cleanly, 368 of 369 green, these files and their nearest neighbours together. The one red is a golden file to write again. Main changed `src/tessr/kb` little since the branch began; most of the branch's 17 conflicts are in what we leave out, the quoting of commands. What the contract gained since is still to build, and nobody has judged that code on main: its judge reads it as new.
4. **The contract of the stray copy covers a copy and nothing more:** a ref whose head names another key than the ref's. A Ledger pushed under its own key behaves as on main, declared or not, since it cannot be told from a Registry's own. Nothing reads the history to say whether a key was declared before.

## Changes outside the files of this epic

Stray copy: `engine/service.py` (status names the copies, plans refuse as the act does), `doors/cli.py` (the line of status), `citations/horizon.py` (the check of a reinstall leaves copies out).

The names that are no UTF-8: `config/`, `documents/destinations.py`, `citations/links.py`, `citations/check.py`, `migrations/move.py`, `registries/adoption.py` and `entries.py`, `engine/service.py`, each a few lines.

The gate: `foundation/slug.py` and `unicode15.py` with their generator, `citations/knowledge.py` and `brief.py`, `documents/anchors.py`, `engine/imported.py` and `kbfind.py`.

Tests of others: the older expectations that the contracts change, and `tests/doors/test_cli_printed_writes.py`, which is to admit two leased deletions.

## Questions for the owner

**Answered by the orders:** the three limits of a stray copy are accepted, one sentence each in the guide (E1, done); `epic/numbers--wrong-ref` does not land in dev7, ADR-1.2 stands as we write it (E2); a withheld Registry's title, key and folder stay looked for under `redact` (E4); the other refs of Tessera are answered in the session (E5).

The notice before an export is built in this epic, with the gate's code: two sentences always printed when a view withholds something, the question only where a title of one word or in another case was seen, and with no terminal the same text, then the file (E3, E6, E7).

A withheld file's name inside a longer shown one stays a hit (E8), on her condition, now in the contract: the refusal shows the longer name and the withheld one in it, gives both ways out, and lists all such places at once.

Under `redact`, an Address with a letter joined to it, `ADR-12a`, is not refused, and is listed before the file is written, with the question (E9).

Where a withheld thing may stand in the text and a refusal would hit honest names, no refusal: a line in the list before the file is written, and a sentence in the record (E10, a rule for all that follow). First cases: a shown `audit-log.md` beside a withheld `audit_log.md`, and under `redact` the part of a withheld title before its `:`. Left as limits, since they would list too much: the same last name in two folders, and a path parted by a blank or a line break.

Nothing is open.

## Found beside the pieces, for after the release

- `tessr registry move` can stop half way on main where a file stands in the place of a folder at the destination, or where a moved file is marked skip-worktree and absent: files are moved, the configuration and the links are not. Recommendation: a small piece of its own that reads the destination before the first write.

- A ref that holds no Ledger, at a key that is declared, stops commands of other registries too, as on main. The record says so now. Recommendation: a small piece of its own, after dev7.

- The second half of the last planted faults on the gate, 10 of 20, was not run, by order A7; of the first ten, eight were caught, one changes nothing, and one has its test now.

- One ref of Tessera other than the Ledgers' waits for the version after dev7, by decision of the owner (E13); its account is in the session, not here.
- `tessr setup clear` where a Ledger is lost or replaced: what it records of the counters deserves a look, after the release.

## Next step

A trial join of the three pieces stands on `epic/safe-exports--join`: one conflict, two criteria added at one place. Before the last join, the words "Decided, not built" leave the texts that this epic builds.

2026-12-26 09:18 UTC, one subagent at a time (A8): the import that breaks the layering; the test of main that lists each printed command, which is to admit our two leased deletions; the judge's word on the last commit. Then: the commits grouped on a branch of its own name, one whole run on GitHub, the owner's page, `Status: done`.

Both contracts are settled. Read the builder of the stray copy, then give it to a judge. Read the gate's tester, then a builder starts from `--gate-build` with those tests, then a judge. Last: join, group the commits on a branch of its own name, one whole run on GitHub.

## For a successor

- A clone of this repository may be shallow: `git fetch --unshallow origin` first, or `ci/own_documents.py` and every count of commits are wrong.
- Tools: a venv with `.github/test-requirements.txt` and `pip install .`; `tessr setup hooks` puts the commit hooks in place; `apt-get install zsh fish`.
- Commit as `Claudia <agents@coderoast.fr>`.
