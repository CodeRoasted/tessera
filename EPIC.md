Status: running

# Epic: citations of another project (`epic/foreign-citations`), for dev7

**Goal.** `tessr fix` rewrites the citation of another project's section (`pub::ADR-1.2`) only where that project's own
history shows that one section ever stood at that address. The smallest of three epics: keep it small.

## Pieces

| # | Piece | State | Branch, commit |
|---|---|---|---|
| 1 | The contract `origin/contract/foreign-history` 43b8d701 joined with main | design running | `epic/foreign-citations--contract` |
| 2 | The rule, its bounds of time and of git processes | not begun | |
| 3 | `tessr fix`: one call from `engine/service.py`, the texts of the doors | not begun | |
| 4 | Final: main merged, commits grouped, one run on GitHub | not begun | |

## Facts (verified, 2026-12-25 17:40 UTC)

- `origin/main` is 9fdc7dc7. The contract's merge base is c7580bdb, 1,152 commits behind. Its merge conflicts in
  `docs/acceptance-criteria.md`, `docs/adr/ADR-033…`, `docs/user-guide-depth/020-errors-by-code.md`
  (`git merge-tree --write-tree`).
- `origin/heph/object-view-6` (1445faa7) is not in main yet. `origin/heph/fix-knows-4` does not exist on the remote;
  the last one is `heph/fix-knows-3` (3e807ba4).
- The simulation and the prototype's tests lie under `/home/windows`, which this session cannot read: only
  `foreign_history.py` came with the brief. The numbers of the trials cannot be run again from their source.

## How to work here

- Tools: `uv venv --python /usr/bin/python3.12 /opt/tv`, then `uv pip install --python /opt/tv/bin/python --require-hashes
  -r .github/test-requirements.txt`, then `-e .`; put `/opt/tv/bin` first in `PATH`. Unshallow the clone, `tessr setup hooks`.
- git identity `Claudia <agents@coderoast.fr>`.

## Decisions

None yet.

## Changes outside this epic's files

None yet.

## Questions for the owner

None yet.

## Next step

Close piece 1: join, review by a fresh reader, judge.
