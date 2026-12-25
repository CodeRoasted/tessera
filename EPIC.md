Status: running

Orders read: up to A6 and F4 (`origin/claudia/epic-orders`, 21:47 UTC; read it every 30 minutes)

# Epic: citations of another project (`epic/foreign-citations`), for dev7

**Goal.** `tessr fix` rewrites the citation of another project's section (`pub::ADR-1.2`) only where that project's own
history shows that one section ever stood at that address. The smallest of three epics: keep it small.

## Pieces

| # | Piece | State | Branch, commit |
|---|---|---|---|
| 1 | The contract `origin/contract/foreign-history` 43b8d701 joined with main | reviewed, corrected (ca0ee940) and frozen; joined with main 72030e9c | `epic/foreign-citations--contract` |
| 2 | The rule, its bounds of time and of git processes | red tests of -2 and -3 done (56f62038: 26 red, 24 green, 1 skipped for zsh); those of -1 done (af341f67: 81 tests, 47 red today; 50 planted faults, 50 caught) | `epic/foreign-citations--tests` |
| 3 | `tessr fix`: one call from `engine/service.py`, the texts of the doors | 2 and 3 written together (b29b85ad), under two judges | `epic/foreign-citations--build` |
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

8. **Orders F1 to F4** (Claudia, for the owner): the previous tip stays; `file_name` leaves the comparison; the rule gains
   the step "S", a section that takes another's number, with its tests; no larger candidate for dev7. The simulation and
   its full output are `sim/README.md` on `epic/foreign-citations--sim` (41cf0ce5), which never lands.
9. **What decides an address**: `project.slugs`, and a registry's `document`, `rows`, and `storage` `kind` and `path`.
   Another pattern of `exclude`, or another `file_name`, stops no rewrite.
10. **A `section` line with no body proves nothing** where its title stood at the address with more than one body.

11. **Five readings where the contract is silent**, given to the builder, for the judge to check: an address given twice in
    one document is refused as "more than one section stood"; versions are not compared across a commit that declares no
    registry of the prefix; every version of a parent is compared with every version of its commit; step 2 takes an empty
    body literally; where several reasons hold, a history that cannot be read whole comes first, then the order of the
    list in ADR-33's section 2.6.3.

## Changes outside this epic's files

As of `epic/foreign-citations--build` b29b85ad. Our own file is `citations/foreign_history.py`.

| File | Lines | What |
|---|---|---|
| `citations/scopes.py` | +7 -6 | `section_move`: message, `expected`, `next:` |
| `engine/engine.py` | +23 -4 | `fix` runs in three parts: judge, read beside the queue, judge again and write |
| `engine/service.py` | +29 -8 | `fix` and `_fix_plan`: the one call, `unproved` |
| `doors/cli.py` | +31 -5 | the counts, the refusals, the exit code, one help line |
| `foundation/errors.py` | +2 -1 | the meaning of `E-CITE-STALE` |
| `CONTRIBUTING.md` | +1 -1 | the module table |

`identity.py`, `pending.py` and `gitio.py` are untouched. The signatures and fields we use of `identity.py` are the same on
`heph/fix-knows-4` (read, not run).

## Found beside, not repaired

- **A child that a git leaves behind when it exits normally is not ended on Linux**, for any git Tessera starts:
  `gitio._session_left` does nothing there, by its docstring. Seen with a planted child in 8 processes of the read: six
  leave it running, two make the answer wait for the 60 s. No real git of this read is known to leave one.

## Questions for the owner

None open. Questions 1 to 4 were answered by the orders F1 to F4.

## Next step

1. Two judges read b29b85ad: one the rule, one the reading, its time, its safety and its size. The tests of the
   reading and the messages are final (0816b499): 27 passed against b29b85ad, bash and zsh.
2. A fresh builder takes what the judges refuse; the judges read again; the contract gets the sentences they ask for.
3. Before the final branch: merge main (805541ad, order A6: conflicts in `service.py`, `engine.py` and the criteria), and keep our three
   drafts after the last numbered criterion (order A4).
