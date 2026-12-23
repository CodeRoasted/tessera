# The judge's instruments for piece 2: renamed files under `enforce = "new"`

Each command takes a commit (or a directory that holds `src/tessr`, such as a worktree). `build.sh` makes a clone of
that commit under `builds/`, which borrows the repository's objects and writes nothing there. Every run goes through the
lanes of `/home/user/lab/slot`. Run them from this directory. Exit 0: nothing found; 1: something found.

| What | One command |
|---|---|
| The generator, 4 lanes, about a minute, one merged record | `./drive.sh <commit>` |
| The same for a verdict (10 minutes a lane, every failure listed) | `./drive.sh <commit> 600 4 --stop 99` |
| Other seeds | `./drive.sh <commit> 600 4 --seeds 100000:900000` |
| One kind of failure alone, others counted and passed over | `./drive.sh <commit> 60 4 --only b` |
| One seed, shrunk to its fewest steps, with its replay line | `./gen.sh <commit> --seeds 22:23 --only b --shrink 90` |
| Replay a plan; `--keep` leaves the repositories, `-v` tells each step | `./gen.sh <commit> --replay '<json or file>' --keep -v` |
| The tests of the piece in parts, merged count, each failure alone and on origin/main | `./parts.py <commit>` |
| Every test of the directories the piece touches | `./parts.py <commit> --all` |
| The red tests of another branch over a build | `./parts.py <commit> --tests origin/kleio/dated-places` |
| The faults, in words, with their patches | `./plant.py --list` |
| Plant one, run its tests and the generator | `./plant.py <commit> <fault> --tests origin/kleio/dated-places` |
| The model against cases worked by hand | `./selftest.py` |

`parts.py`, `plant.py` and `selftest.py` need `. /home/user/venv/bin/activate` first.

## What a failure's kind means

- `a`: a document whose text the baseline's storage held, unchanged but for line endings and blank ends, is refused by a
  rule of the shape. Read from two trees alone: no Ledger, no history, no rename.
- `b`: the build lets pass what the contract's own rule (`model.py`) refuses, or an Entry passes over its cap and over the
  size its own document had, with no licence of the contract. `licensed gain by …` in the record counts the gains that
  "What takes another document's room" (ADR-21.2) allows.
- `old-as-new`: the build refuses what the model lets pass; an old Entry lost its room.
- `c`: a fresh, a shallow or a colleague's clone gives other findings of the shape, or another baseline, than the full one.
  A clone that binds an Entry otherwise is `noted`, and that Entry's document left out: binding is not this piece.
- `d`: a landing lost a binding that the branch's own `check --tree staged` gave no notice of (AC-28).
- `room`: a finding names another size of the baseline than the model. `baseline`: another B. `crash`: an internal error.
- `harness`: the generator itself broke. Read it before anything else.

## How it works

- `gen.py` draws a plan from a seed: a start (registries `notes`, a folder; `jobs`, heading rows; `items`, table rows), up
  to four acts, the shape's commit (half the time with the horizon at its parent, which a shallow clone needs), then two
  to four branches in two clones, each landed by a third one with plain git. The plan is a list of steps with numbers, each
  resolved against what stands when it runs, so a shorter list still runs. It is what `--replay` takes.
- After each step the tree it left is judged: on a branch `staged`, on the default branch `default`. After each landing
  every Entry is also edited at once, to the whole of its room and to one byte more (`probe`).
- `model.py` finds B, the records in the Ledger's order, the document of each Entry in B's tree, and each finding of the
  shape. It imports nothing of tessr. What it takes from the build: which file each number is bound to, and the Ledger head
  the answer names.
- A seed gives the same plan on every machine. The Ledger's commit ids differ from run to run (its commits hold a nonce);
  they decide an answer only after a reset, which the generator does not draw.
- Repositories stand under `/home/user/lab/trials/judge2` and are removed at the end.

## A fault for a new build

`faults/<fault>@<12 of the commit>.patch` serves one build, `faults/<fault>.patch` any. Write one as a `git diff` in a copy of
the build; `plant.py` says when none applies. Those there were made for afec7575.
A fault counts as seen only when the build without it passes the same tests and the same seeds: run those first.

## State at the handover

- Shown on origin/main 0e2b4969: `a` (seeds 3, 4, 10), `b` (seeds 11, 22), `c` (seed 2), `old-as-new` (seeds 0, 1, 5, 6, 12).
- Never yet seen to fail: `d`, `room`, `baseline`, `crash`. No history has yet validated a draft on a build of the contract.
- Not run to an end: `parts.py`, and the generator's half of `plant.py`. No planted fault has been shown to reach the generator.
- The 14 patches apply to afec7575; one, `newest-first`, had its tests run (one failed), with no control run without it.
