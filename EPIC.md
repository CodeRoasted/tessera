Status: running

# Epic: citations of another project (`epic/foreign-citations`), for dev7

**Goal.** `tessr fix` rewrites the citation of another project's section (`pub::ADR-1.2`) only where that project's own
history shows that one section ever stood at that address. The smallest of three epics: keep it small.

## Pieces

| # | Piece | State | Branch, commit |
|---|---|---|---|
| 1 | The contract `origin/contract/foreign-history` 43b8d701 joined with main | reviewed, corrected (ca0ee940) and frozen; the join with the object view's main is running | `epic/foreign-citations--contract` |
| 2 | The rule, its bounds of time and of git processes | red tests of -2 and -3 done (56f62038: 26 red, 24 green, 1 skipped for zsh), those of -1 running | `epic/foreign-citations--tests` |
| 3 | `tessr fix`: one call from `engine/service.py`, the texts of the doors | not begun | |
| 4 | Final: main merged, commits grouped, one run on GitHub | not begun | |

## Facts (verified, 2026-12-25 17:40 UTC)

- `origin/main` is 9fdc7dc7. The contract's merge base is c7580bdb, 1,152 commits behind. Its merge conflicts in
  `docs/acceptance-criteria.md`, `docs/adr/ADR-033…`, `docs/user-guide-depth/020-errors-by-code.md`
  (`git merge-tree --write-tree`).
- The object view is in main since #423 (72030e9c). `origin/heph/fix-knows-4` (7e810705) changes, under `src/`, neither
  `engine/service.py`, `engine/engine.py`, `doors/cli.py` nor `citations/scopes.py`: it meets this epic in
  `citations/identity.py`, which we call, and `foundation/errors.py` alone (`git diff --stat`).
- The simulation and the prototype's tests lie under `/home/windows`, which this session cannot read: only
  `foreign_history.py` came with the brief. The numbers of the trials cannot be run again from their source.

## How to work here

- Tools: `uv venv --python /usr/bin/python3.12 /opt/tv`, then `uv pip install --python /opt/tv/bin/python --require-hashes
  -r .github/test-requirements.txt`, then `-e .`; put `/opt/tv/bin` first in `PATH`. Unshallow the clone, `tessr setup hooks`.
- git identity `Claudia <agents@coderoast.fr>`.

## Decisions

1. **The read has three fetches at most, not two**: the configurations name the folders, so they come before the documents.
2. **The fetch names its remote**, the fixed text `tessera-scope`: git 2.43.0 refuses `--filter` with a path as operand
   ("promisor remote name cannot begin with '/'"). ADR-29.2.4 admits that one operand.
3. **The read uses git processes of its own**, whose number does not grow with the commits. A git that fails there leaves
   the rewrite unproved, and never replaces the answer with `E-GIT`.
4. **The reset's search of lost heads never reads a Scope's store.** But a reset joins two histories of a Ledger, and
   `ledger.recorded_locators` walks first parents only: the paths are taken from each joined history.
5. **Former prefixes count**: a citation corrected from `DEC-1.2` to `DR-1.2` still means the older section.
6. **`fix` judges the tree again after the read**, before it writes, since the read runs beside the serial queue.
7. **Written to hold before and after the object view lands.** The sentences to add once it does are listed below.

## To add when `heph/object-view-6` is in main

Two conflicts with the contract (`git merge-tree`): the criteria file, and ADR-33 section 3 (write "which no verdict reads").

- `ADR-33.2.6.2`, "Into a repository of its own": "It is a repository of Tessera's own, as a Scope's store is: git is led to
  no other, and its objects are read in an object view of its own, deleted with it (`ADR-29.2.5`)."
- `ADR-33.2.6.2`, "An object that is still missing is not fetched": "So the fetch apart and the repairs of `ADR-29.2.5` do
  not apply there."
- `ADR-29.2.5`: its list of stores gains "that of a Scope's history while it is read (`ADR-33.2.6.2`)"; its list of
  repositories that are a view gains "the one that a Scope's history is read in"; after "makes the request `E-GIT`": "In the
  read of a Scope's history, it leaves the rewrite unproved instead."
- `ADR-29.2.1`, after "Every read of a git object that an engine request makes": "but those of a Scope's history".

8. **The rule stays the contract's.** A better one is a question for the owner (3), as the brief says. The simulation
   and its full output are `sim/README.md` on `epic/foreign-citations--sim` (41cf0ce5), which never lands.
9. **What decides an address**: `project.slugs`, and a registry's `document`, `rows`, and `storage` `kind`, `path` and
   `file_name`. Another pattern of `exclude` stops no rewrite.
10. **A `section` line with no body proves nothing** where its title stood at the address with more than one body.

## Changes outside this epic's files

None yet.

## Questions for the owner

1. **May the proof use `refs/tessera/previous/tessera/tip`?** It is a ref that git keeps, and an earlier fetch wrote it, so
   two clones at one tip can answer differently. It can only refuse a rewrite, never permit one. Recommendation: keep it;
   without it, a Scope that rewrites its history is a stated limit.
2. **Should a changed `file_name` template stop a rewrite?** It sits in the `storage` table, so it does, though it cannot
   change what an Address names. Recommendation: leave it out of the comparison. Until you answer, the contract stands.

3. **Should the rule become stricter where a section takes another's number in the same document?** `ADR-1` has two
   sections "Example", the first is deleted, the second takes its number with no line, then moves with a line: a citation
   of the first is rewritten to the second. Ordinary edits reach it, so your rule on ordinary acts asks to close it; the
   contract names it as a limit, because the brief says to tell you rather than build. The candidate "S": two sections,
   where the title and body now at the address stood at another address of the parent's version. It reads nothing more.
   Over 456,918 simulated citations (1,373 wrong and 7,426 right rewrites offered) the rule lets 186 wrong through and
   loses 1,736; with S, 155 and 1,757. **Recommendation: add S.**
4. **Two larger candidates**, same runs. S, its mirror, and equal title and non-empty body always one section: 147 wrong,
   1,678 lost, nothing more read. The whole path to the target as one section: 84 wrong, 1,678 lost, but every version of
   the moves file and of each document on the way is read. Neither is better on both counts in every mix of acts.
   Recommendation: not for dev7. Trust the order of the rules, not the percentages: the author's weights are lost.

## Next step

1. Join main 72030e9c into the contract, then the contract and `epic/foreign-citations--tests` into this branch.
2. The builder: one new module `src/tessr/citations/foreign_history.py`, called once from `Service.fix`. The tests expect that
   name (`tests/system/test_layout.py`). Then a judge who wrote none of it.
