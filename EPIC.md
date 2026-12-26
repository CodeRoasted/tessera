Status: running

Orders read: up to A6 and F6 (`origin/claudia/epic-orders`, 07:07 UTC; read it every 30 minutes)

# Epic: citations of another project (`epic/foreign-citations`), for dev7

**Goal.** `tessr fix` rewrites the citation of another project's section (`pub::ADR-1.2`) only where that project's own
history shows that one section ever stood at that address. The smallest of three epics: keep it small.

## Pieces

| # | Piece | State | Branch, commit |
|---|---|---|---|
| 1 | The contract `origin/contract/foreign-history` 43b8d701 joined with main | reviewed, corrected (ca0ee940) and frozen; joined with main 72030e9c | `epic/foreign-citations--contract` |
| 2 | The rule, its bounds of time and of git processes | red tests of -2 and -3 done (56f62038: 26 red, 24 green, 1 skipped for zsh); those of -1 done (af341f67: 81 tests, 47 red today; 50 planted faults, 50 caught) | `epic/foreign-citations--tests` |
| 3 | `tessr fix`: one call from `engine/service.py`, the texts of the doors | 2 and 3 written together (b29b85ad); refused by two judges, repaired (8b8ee42f); the second judge of safety refuses for memory alone, the second judge of the rule for four ways in which an old version is missed; repaired (a0086ae1); the third judges refuse for a taken-away `relink` line and for five bounds of memory; a builder closes them | `epic/foreign-citations--build` |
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

12. **The bound of 60 s holds only once `epic/hostile-files--markdown` is in** (order F5): `fix` never interrupts the parse
    of one document, and that epic makes every reader linear in this same release. It lands before us, and our last run
    is made on a tree that holds it.

13. **The read stays as it is, 938 lines** (order F6). A limit that leaves macOS and Windows open is refused. The trial of a
    shorter form, by a subagent who had not seen ours, stopped with a proof that it cannot be safe: a document born at its
    path, and one that came there by an exact move that nothing recorded, give the same Ledger and the same git answers at
    every recorded path, and the first rewrite is right where the second is wrong. To refuse every birth would refuse
    1,359 of the 1,490 numbered headings of this project. Nothing of the trial is in a branch.

## Changes outside this epic's files

As of `epic/foreign-citations--build` 8b8ee42f, against main 805541ad. Our own file is `citations/foreign_history.py`, 722
lines.

| File | Lines | What |
|---|---|---|
| `engine/engine.py` | +37 -7 | `fix` runs in three parts; a stop ends the read |
| `doors/cli.py` | +31 -5 | the counts, the refusals, the exit code, one help line |
| `engine/service.py` | +29 -8 | `fix` and `_fix_plan`: the one call, `unproved` |
| `citations/scopes.py` | +20 -16 | `section_move`'s texts; `Foreign.body` parses a document once for a judgement, for `check` too |
| `foundation/gitio.py` | +18 -7 | `run_watched` takes an input and an output file |
| `citations/identity.py` | +9 -8 | `node_facts(every=True)`: each node of an address given twice. Merges on `heph/fix-knows-4` with no conflict |
| `foundation/objectview.py` | +3 -3 | the environment of the history's gits |
| `foundation/errors.py` | +2 -1 | the meaning of `E-CITE-STALE` |
| `CONTRIBUTING.md` | +1 -1 | the module table |

## Found beside, not repaired

- **A child that a git leaves behind when it exits normally is not ended on Linux**, for any git Tessera starts:
  `gitio._session_left` does nothing there, by its docstring. Seen with a planted child in 8 processes of the read: six
  leave it running, two make the answer wait for the 60 s. No real git of this read is known to leave one.

## The judges on b29b85ad: refused

**The rule.** One wrong rewrite: a section takes the number from an address that the version before gives twice, and step 2
does not see it there (`identity.node_facts` drops such an address). Otherwise no difference from an oracle of the judge's
own over 7,110,158 small cases, and none over 830 rewrites through git and the command line. Of 25 planted faults 18 passed
the tests: ten now have a test, five change nothing or nearly.

**The reading.** Four must-fix: a hostile history takes over 5 GB of memory; the rule itself does not look at the 60 s; a
damaged `refs/tessera/previous/tessera/tip` is passed over and `fix` writes; `tessr system engine stop` during a read
blocks the clone (`stop` fails at 15.9 s, a `mint` at 19.6 s). 22 of 27 planted faults passed the fast tests.
Held: 12 kinds of git failure at each process, a full disk, kill -9 at seven moments, no login printed, the same cost as
main where nothing is to be proved.

**The repair** (8b8ee42f, the builder's figures, before its judges): the same attacks peak at 52 MB for the engine and
542 MB for its git; `stop` answers in 0.5 s. All 1,486 sections of this project cited at once, which gave
`E-ENGINE-LOST` before, take 48.4 s: 1,474 rewritten, 12 refused. A run of the read alone took 55.5 s on a loaded machine:
that size is near the bound.

**Not proved yet**: Windows, git 2.34.1, a real ssh remote, https with TLS.

## Questions for the owner

None open. Questions 1 to 6 were answered by the orders F1 to F6.

## The second judges on 8b8ee42f: refused

**Memory.** Git's `diff-tree` queues every changed path: over 5 GB from a remote under 1 KB. The printed reason has no
bound, and three lists in the engine pass 500 MB. Held: a stop at each git of the read, the second judgement, the cost.

**The versions read.** Each of these writes a wrong rewrite: a row dropped for a prefix that the tip alone declares (an
adopted heading `HTTP-2 …`, then a registry `HTTP`: ordinary acts reach it); a row key given twice where one copy holds
the address; a path that ends in a carriage return; a link left where the document stood, which then moves back.
The seven steps hold: 7,110,458 small histories, no difference. Of the 12 refusals over this project's own sections, 6
are of another section, and 6 of a section retitled and rewritten in one commit with no `confirm` line, as the rule asks.

**Decided for the repair**: a row is found by its recorded keys, whatever prefixes a configuration declares; a key given
twice refuses where one of its rows holds the address; a path with a carriage return is past the limits; a link holds no document; a Ledger list that does not
parse is a history not read whole; the 500 MB hold for the engine and for each git of the read. The contract states
them, with every bound (90d01041).

## The third judges on a0086ae1: refused

**The rule.** No difference from the contract in 9,058 rewrites, and the folder comparison equals `diff-tree -r` in 3,972
repositories. But the contract missed one case that ordinary acts reach: a `relink` line that a later commit reverted or
deleted (as a `next:` of `tessr` tells to) is not in the tip's moves file, so the path it named was not read. **Decided**: the
`relink` lines of every version of the moves file are read. Two rarer cases are limits, stated in `ADR-33.2.6.4`: a move
that changed line endings or link destinations alone, never recorded, through which no citation was ever verified; and
`tessr setup clear`, which ends the record.

**The reading.** No attack writes a wrong rewrite. Five shapes still pass 500 MB. **Decided**: bounds on the input, no child
process: 100,000 lines for a file, a key of a configuration, one thread for git's fetch, folder lists counted down to the
deepest path, titles counted by their bytes. Measured here: 8 MB of `- a` take 34 s and 2,243 MB in the parser, on main and on
`epic/hostile-files--markdown` (0358a4a4) alike; 100,000 lines of `a`, 0.5 s and 70 MB.

**Beside**: `tessr init` after `tessr setup clear` ended twice in `E-ENGINE-INTERNAL` in a judge's trial; not looked into.
29 tests of `test_check_damaged_*` failed in this container; two of them were run on main and fail there too.

## Next step

1. Running: a builder (`--build`) and a tester (`--tests-read`) on the above. Then one last judge for each half.
2. Then the final branch: main merged with `epic/hostile-files--markdown` in it (order F5), our three drafts after the last
   numbered criterion (order A4), commits grouped, the whole suite, the owner's page.
