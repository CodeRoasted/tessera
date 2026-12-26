Status: blocked

Orders read: up to A7 and F7 (`origin/claudia/epic-orders`, 2026-12-26 08:27 UTC)

# Epic: citations of another project (`epic/foreign-citations`)

**Paused by order F7** (2026-12-26). The owner's word is awaited: does this epic land in dev7, or in the version after? Nothing
runs, everything is pushed, and nobody starts before that word.

**Goal.** `tessr fix` rewrites the citation of another project's section (`pub::ADR-1.2`) only where that project's own
history shows that one section ever stood at that address. On main, `fix` can still write the wrong section without a word.

## Where it stands

| Piece | State | Branch, commit |
|---|---|---|
| 1. The contract, joined with main 805541ad | written, reviewed; three sentences owed (below) | `--contract` 7ec629a0, merged here |
| 2. The rule and the read of the history | refused by three pairs of judges, repaired each time; **the last repair is not judged** | `--build` c6f0d32d |
| 3. `tessr fix`, its one call, its texts | written with 2; nothing left against it but what is under 2 | `--build` c6f0d32d |
| 4. The final branch | not begun | |

Tests: `--tests-read` 4a70699a; `--build` holds them up to 61079426. The judges' scripts: `--judges` 9da42f40, never to
land (its README says what each is). The simulation of the rule: `--sim` 41cf0ce5, never to land. Short names begin with
`epic/foreign-citations`.

## What is known of `--build` c6f0d32d

**Run on it** (the builder's runs): `test_foreign_history*` 197 passed, 1 failed; `test_scopes*` and `test_layout.py` 218
passed; `tests/foundation` 999 passed; ruff clean. The one red test is out of date:
`test_forty_citations_of_three_moved_sections_take_three_fetches…` must admit `.tessera/moves` among the contents fetched.

**Closed in it, with evidence, and read by no judge**: a `relink` line that a later commit reverted or deleted is read; each
attack of memory that was repeated stays under 500 MB (engine 337 MB, git 455 MB at most).

**Not run on it**: the tests 49144d47 and 4a70699a of `--tests-read`; `tests/documents`; the engine tests that name `fix` or
stop; the 1,486 sections of this project (before: 1,474 rewritten, 12 refused, 48 s); the 60 s on a tree that holds
`epic/hostile-files` (order F5); the third judge's random comparison; the attacks `led.py` and `honest_run.py`.

**Found by the judges before it**: on a0086ae1, no difference from the contract in 9,058 rewrites, and no attack on the
reading wrote a wrong rewrite; on 8b8ee42f, no difference in the seven steps over 7,110,458 small histories.

## To finish, in this order (order A7: one judge at a time, on what changed alone)

1. Merge `--tests-read` 4a70699a into `--build`, correct the red test, run what is listed as not run.
2. The contract owes: the limits the code has and it does not state (50,000 signs `[`, heading, list or quote in a document;
   65,536 characters for a title; two limits on a configuration); "and no other", on what is fetched, must admit the Moves
   file; its 100,000 lines hold only under those signs.
3. One judge, on `git diff a0086ae1 c6f0d32d` alone.
4. Merge main once `epic/hostile-files` is in it: conflicts expected in `scopes.py` and `engine.py`;
   `foreign_history.py` then reads TOML by `foundation.toml`, and its own check of a key's points can go.
5. The final branch: our three drafts after the last numbered criterion (order A4), few commits, one whole run by
   `gh workflow run tests.yml --ref <branch>`, the owner's page, `Status: done`.

## If the owner wants something in dev7 without this epic

On main, `fix` writes a rewrite that no history proves. A smaller change was weighed by the contract's author and set aside:
write no rewrite of a foreign section, and leave each to a person. In the author's trial it stops all of the 152 wrong
rewrites, and none of the 11,218 right ones is written for the user any more. Not built, not asked for here.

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

As of `--build` c6f0d32d, against main 805541ad, changed lines in each. Our own file is `citations/foreign_history.py`, 976
lines.

| File | Lines | What |
|---|---|---|
| `engine/engine.py` | 44 | `fix` runs in three parts; a stop ends the read |
| `citations/scopes.py` | 37 | `section_move`'s texts; `Foreign.body` parses a document once for a judgement, for `check` too; git's error before its warning |
| `engine/service.py` | 37 | `fix` and `_fix_plan`: the one call, `unproved` |
| `doors/cli.py` | 36 | the counts, the refusals, the exit code, one help line |
| `documents/forms.py` | 21 | tells a label that cannot be read |
| `citations/identity.py` | 19 | `node_facts(every=True)`; merged on `heph/fix-knows-4` with no conflict when tried |
| `foundation/gitio.py` | 19 | `run_watched` takes an input and an output file |
| `foundation/errors.py` | 13 | the meaning of `E-CITE-STALE`; a foreign title is cut |
| `CONTRIBUTING.md` | 5 | the module table, and the thread a stopped `fix` ends on |

## Found beside, not repaired

- **A child that a git leaves behind when it exits normally is not ended on Linux**, for any git Tessera starts:
  `gitio._session_left` does nothing there, by its docstring. Seen with a planted child in 8 processes of the read: six
  leave it running, two make the answer wait for the 60 s. No real git of this read is known to leave one.
- **`tessr init` after `tessr setup clear`** ended twice in `E-ENGINE-INTERNAL` in a judge's trial. Not looked into.
- **A parse on main has no bound of memory**: a document of 8 MB of `- a` takes 34 s and 2,243 MB, on main and on
  `epic/hostile-files--markdown` (0358a4a4) alike, so `check` of such a tip does too.
- **29 tests of `test_check_damaged_*` failed in this container**; two of them, run on main, fail there too.
- **The ordinary fetch of a scope** has no limit on one object, on main.

## Limits that the contract states (`ADR-33.2.6.4`)

A history rewritten before the clone's last two fetches; a section written new, in one commit, under the title or the body
of the one it replaces; a move that changed line endings or link destinations alone and was never recorded; `tessr setup
clear`, which ends the record of the earlier paths. Not proved at all: Windows, macOS, git other than 2.43.0, a real ssh
remote, https with TLS.

## Questions for the owner

**The owner's word**: does this epic land in dev7, or in the version after (F7)? Recommendation: after. Each of three pairs
of judges refused it, the last repair is unread, and its bound of 60 s waits for the epic on hostile files to land first.
Questions 1 to 6 were answered by the orders F1 to F6.

## How to work here

- Tools: `uv venv --python /usr/bin/python3.12 /opt/tv`, then `uv pip install --python /opt/tv/bin/python --require-hashes
  -r .github/test-requirements.txt`, then `-e .`; put `/opt/tv/bin` first in `PATH`. Unshallow the clone, `tessr setup hooks`.
- git identity `Claudia <agents@coderoast.fr>`.
- A merge of an old branch of this epic takes f49a6fe3 first, then the newer commit: a sentence of ADR-29 was moved, and the
  hook refuses the direct merge with `E-CITE-IDENTITY`. Without `tessr` on `PATH`, the hook leaves a merge half made.
- The harness of the tests puts its own tree's `src` first: to run tests against another commit, export it with `git
  archive`, copy `tests/` over it, `git init` and `git add -A` there.
