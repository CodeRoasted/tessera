# Is a number ever given to a second holder? A search for a counterexample

Session of 2026-12-23, 15:02 to 15:50 UTC. Builds: `main` = `origin/main` eac7a81, `trust` = `origin/heph/ledger-trust` 6e9b155.
Linux, git 2.43.0, Python 3.13.18, 4 cores. No product code was changed. Everything ran in throwaway repositories with a local
bare remote. The harness and the replays are in `trials/uniqueness/`.

## Result

**Yes, on both branches.** The Ledger's write protocol gave no number twice in any random run, interleaving or kill. The
counterexamples come from around it: what a clone holds outside the Ledger, what a `next:` line says, and rules that compare too
little.

Read these three first:

1. **`trust`'s new guard misses the commonest case.** A Ledger rewound by one grant gives that number again although it stands on
   `origin/main` (`rec_landed_next`). `E-ALLOC-LANDED` lets a plain mint through when the number it is about to give *is* the
   greatest that landed.
2. **Two plain mints are enough in a text-keyed table** (`dra_rowkey_landed`). No fault, no draft, no hand-written number.
3. **`tessr check` prints a command that moves a number to another document** (`relink_next`): clone a minted DEC-1 and has not
   landed it; clone b is told `next: tessr relink DEC-1 <b's file>`.

## 1. What is promised, and its written exceptions

**The promise.**

- ADR-2.1: "once `ADR-12` names a document, no other document may ever receive it, whatever branch, clone or agent minted it".
- ADR-2.2: a mint is won only if the remote's Ledger holds its commit, read back; a won number whose Entry is never committed "is a
  gap, never a reuse"; a draft "is therefore granted once, whichever clone syncs it and on whichever branch".
- ADR-2.4: "**Non-goal:** reusing or renumbering a number, ever."
- ADR-5.2: a removed number "is never granted again, by `mint`, numbered adoption" or a new Ledger; a retired id's number "is never
  given to another"; `relink` means "this file is that id".
- ADR-26.2.24.7: a file that states a pending Entry's id "is that Entry's" and is offered `tessr relink` alone.
- RUL-19, RUL-201: a lost race is retried, and refused `E-ALLOC-CONTENTION` only after 30 s **and** eight lost attempts. They bound
  time, and add no exception to the promise.

**The written exceptions.**

| Exception | Where | `main` | `trust` |
|---|---|---|---|
| Two clones whose random clone parts match, 1 in 16 777 216 a pair | ADR-2.4 | yes | yes |
| A Ledger moved backwards, for a clone that never saw what was lost | ADR-2.4 | yes | only if the lost numbers "left nothing on the Default branch" |
| A deleted Ledger, a fresh clone, nothing landed since the declaration | ADR-2.4 | yes | no: a person's word is asked |
| Two clones that both ran Local mode, then add one remote | ADR-2.4 | yes: publishing refuses, a human decides | same |
| A `--mirror` copy that holds `refs/tessera/` too | ADR-2.4 | not written | yes |
| A clone set to a fork, whose user pushes the Ledger there | ADR-2.4 | not written | yes |
| A wrong word given to start a Ledger; an older `tessr` | ADR-2.4 | not written | yes |
| A purged Registry's numbers, once the horizon moves past the purge | ADR-13.4 | yes | yes |
| `relink` given to a file that only quotes another Entry's id "binds that Entry to it" | ADR-26.2.24.7, as a risk | yes | yes |

## 2. Verified: the counterexamples

Each replay ran twice on each build. To run one: `python3 -B trials/uniqueness/case_<name>.py <build>/src <scratch dir>`; all of
them: `trials/uniqueness/replay.sh <main>/src <trust>/src <scratch dir>`. "Broken" means that two documents hold one number.

| Replay | What happens | `main` | `trust` | Written exception? |
|---|---|---|---|---|
| `rec_landed_next` | The Ledger rewound by one grant; the lost number stands on the default branch | broken | **broken** | main: written exception. trust: **no**, its own guard misses it |
| `dra_rowkey`, `dra_rowkey_landed` | Two mints whose titles have one key, in a text-keyed table | broken | broken | **no** |
| `relink_next` | `check`'s `next:` relinks a pending number to a second document | broken | broken | a risk named in ADR-26.2.24.7, in no list of exceptions |
| `dra_restore`, `rec_restored_clone` | `.git` put back in place from a backup; `k` counts again | broken | broken | **no**: excepted as chance, here certain |
| `dra_image` | One disk image started as two machines | broken | broken | **no**: likewise |
| `dra_lostseq` | `provisional.json` deleted alone | broken | broken | **no**: likewise |
| `rec_reset_below_floor`, `rec_purge_undo` | `ledger reset --plan` puts a Ledger back below a purge's floor | broken | broken | **no**: breaks ADR-13.4 |
| `rec_reset_below_cleared` | The same below the counter a clear recorded | broken | broken | **no**: breaks ADR-13.2 |
| `rec_to_local_mode` | The configuration moves to Local mode; a clone behind restores its own head | broken | broken | **no** |
| `rec_regression_next` | A deleted Ledger; the `next:` pushes an older head back | broken | broken | the grant yes, the printed line no |
| `rec_publish_late` | A fresh clone mints before a Local-mode Ledger is published | broken | held | main: **no** |
| `dra_movedname` | A mint takes the path another Entry was moved to; `check` is red | broken | broken | **no** |
| `dra_relinknow` | `relink --now` on a number not landed yet | broken | broken | largely, ADR-34.2.9 |
| `dra_adoptpath` | One path adopted on two branches | broken | broken | yes, ADR-5.2 |
| `known_clonepart` | Clone parts that match by chance (known) | broken | broken | yes, ADR-2.4 |
| `known_mirror` | A mirror without its ledgers (known) | broken | held | repaired on trust |
| `rec_landed_control` | As `rec_landed_next`, with DEC-2 and DEC-3 landed | broken | held | main: written exception |
| `dra_adoptpath_drafted` | One path adopted as a draft on two branches | held | held |  |
| `crash_rename` | A validation killed between its last two writes (section 3) | leftover | leftover | no number at stake |

The verdicts are those of `replay.sh` from the committed files: two runs a build, the same verdict both times.

### 2.1 `rec_landed_next`: the landed number itself is let through (the one to fix before `trust` lands)

b mints DEC-1. a mints DEC-2 and lands it. The remote's Ledger is rewound to counter 1. b fetches and mints. On `trust`:

```
[b] $ git fetch -q
[b] $ tessr mint dec tok003
[0] DEC-2	docs/dec/DEC-002-tok003.md
held by two documents: {'DEC-2': {'tok002': {'a:main', 'r.git:main', 'a:worktree'}, 'tok003': {'b:worktree'}}}
```

- Breaks `trust`'s ADR-2.4, "a number that landed stops the grant (section 2)".
- Cause, read in the code: `passes()` in `src/tessr/registries/landed.py` returns true on `greatest in fresh`. That clause is for an
  act that *adopts* the landed number, and a plain mint of exactly that number meets it too. With DEC-2 **and** DEC-3 landed, the
  same mint is refused as designed: `rec_landed_control`, twice a build, held on `trust` and broken on `main`. Without the clause, in a throwaway copy, the mint is refused `E-ALLOC-LANDED`; what
  that does to adoptions was not checked, so it is a pointer and no fix.
- `draft stop --digest` gives the landed number the same way (one run a build, no replay kept).

### 2.2 `dra_rowkey_landed`: two plain mints in a text-keyed table

a mints `"fix login"` and is given WIP-1; b mints `"fix, login"` and is given WIP-2. Both titles have the key `fix-login`, so the
Ledger holds two rows at one place. b merges a's landed row, does what `next: change one of the two rows so that every key is unique`
asks, and adopts its own row, which becomes WIP-3. Then:

```
[b] $ tessr check
[0] ✓ 0 findings
[b] $ tessr brief WIP-2
node: WIP-2 "fix login" · wip (Work) · docs/wip.md:3-3 · bound
| fix login | the work of a |
```

The same command, before the merge, showed `the work of b`. A mint compares the new key with the clone's file only, never with the
places the Ledger records; `adopt` does compare them (`E-ADOPT-KNOWN`). ADR-9's "`check` refuses a key kept twice" covers the
duplicate key, not the number that changed holder. `dra_movedname` is the same gap in a directory Registry, and there `check` is red.

### 2.3 `relink_next`: the printed `next:` gives a pending number away

```
[b] $ tessr check --tree staged
tessr: error[E-ENTRY-UNREGISTERED]: docs/dec/DEC-001-tok002.md: the file is a candidate of registry dec and no ledger row resolves to it; …
  next: tessr relink DEC-1 docs/dec/DEC-001-tok002.md
[b] $ tessr check --tree staged          (after that relink, staged)
[0] ✓ 0 findings
[b] $ tessr sync                         (once landed)
recorded move DEC-1 docs/dec/DEC-001-tok001.md -> docs/dec/DEC-001-tok002.md
[a] $ tessr check --tree HEAD
  next: tessr relink DEC-1 docs/dec/DEC-001-tok001.md
```

DEC-1 was a's finished mint. Its row now names b's document, and a is told to take it back, so the two can go on in turn. It needs a
file numbered by hand, which AGENTS.md forbids and `tessr` meets anyway. ADR-26.2.24.7 names the risk in "What breaks if this is
wrong"; neither branch's list of exceptions in ADR-2.4 has it. `dra_relinknow` is the same act with `--now`, which ADR-34.2.9 largely covers.

### 2.4 One Provisional id for two drafts, with no chance in it

`k` lives in `.git/tessera/provisional.json`; the clone part is kept while the device and inode of `.git` stay the same. Three
routes, both builds: `.git` put back in place from a backup (`dra_restore`, `rec_restored_clone`), one disk image started as two
machines (`dra_image`, on loop devices), `provisional.json` deleted alone (`dra_lostseq`). `tessr` prints the double grant itself:

```
granted DEC-draft-9f629f-2 -> DEC-1 docs/dec/DEC-001-tok002.md
granted DEC-draft-9f629f-2 -> DEC-1 docs/dec/DEC-001-tok003.md
```

ADR-2.4 excepts this collision as a chance of 1 in 16 777 216. Here it is certain. In `dra_lostseq` both documents take the path
`NOT-1.md` and `tessr check` exits 0 in each branch.

### 2.5 Repairs that put an older Ledger back

- `rec_reset_below_floor`, `rec_purge_undo`, `rec_reset_below_cleared`: `tessr ledger reset --plan` reads neither the floor a purge
  left nor the counter a clear recorded. It prints `floor 1` where the record says 2, and its `next:` pushes back a Ledger of
  counter 1. The next mint gives DEC-2 again. Breaks ADR-13.4, "A purged Registry's numbers are never granted again, unless the
  horizon moves past the purge", and ADR-13.2, "A clear frees no number". In `rec_purge_undo` every line followed is one `tessr` printed.
- `rec_regression_next`: the Ledger ref is deleted; a clone one grant behind is told `git push origin <its older head>:refs/tessera/alloc/dec`,
  does it, and mints DEC-2 again. The rewound Ledger is a written exception; here the printed line makes it.
- `rec_to_local_mode`: the landed configuration moves to Local mode; a clone behind is told `git update-ref refs/tessera/alloc/dec
  <its older head>` and gives DEC-2 again. Not covered.
- `rec_publish_late` (main only): a fresh clone starts a Ledger before a Local-mode clone published its own. `trust` refuses it `E-ALLOC-ABSENT`.

### 2.6 The known two

`known_clonepart` (match forced by writing the clone id): broken on both. `known_mirror`: broken on main, held on trust, so that repair works.

### 2.7 `dra_adoptpath`: one path, two documents

b's adoption is refused (`E-ADOPT-KNOWN`), yet b's own document at that path reads as NOT-1 and `check` is green. Covered by
ADR-5.2, "the recorded locator exists in the tree, whatever its content". The drafted form is refused (`E-DRAFT-CONFLICT`): `dra_adoptpath_drafted` held.

## 3. Verified: the random runs, the interleavings and the kills

| | `main` | `trust` |
|---|---|---|
| **Random runs** (`fuzz.py`), first seeds 1000, 2000, 3000, 5000, 6000 and on | 36 seeds, 272 grants (reruns of seed 5007 not counted); 208 faults planned, of which 36 kills and 52 git faults hit | 34 seeds, 253 grants; 200 planned, 36 kills and 49 git faults hit |
| **Interleavings** (`interleave.py`) | seeds 1 to 331, 2329 grants, 391 faults (193 of them deaths) | seeds 1 to 281, 1976 grants, 324 faults (161 deaths) |
| **Kill sweeps** (`sweep.py`) | 298 runs: 166 kill points, 132 git faults | 304 runs: 172 kill points, 132 git faults |
| Sweeps of an earlier harness (mint, validation) | 77 runs | 77 runs |
| **Numbers given twice, or finished mints lost** | **0** | **0** |

Kill points and git faults of the sweeps, each list run to its end:

| Command | `main` kills + git faults | `trust` kills + git faults |
|---|---|---|
| mint | 15 + 12 | 17 + 12 |
| first mint of a clone | 13 + 12 | 13 + 12 |
| mint while drafting | 7 + 0 | 7 + 0 |
| validation (`draft stop --digest`) | 34 + 16 | 34 + 16 |
| `sync` | 31 + 12 | 31 + 12 |
| adopt | 12 + 16 | 14 + 16 |
| retire | 12 + 16 | 14 + 16 |
| `ledger reset` | 12 + 16 | 12 + 16 |
| `ledger purge` | 11 + 12 | 11 + 12 |
| first convergence (`setup`) | 19 + 20 | 19 + 20 |

Command: `python3 trials/uniqueness/tally.py <outputs>`; its output is `results/tally.txt`, the raw lines are beside it.

**Seed 5007 ended red on both builds, three times each: a hung engine, and no number involved.** The harness made one `git cat-file
--batch` swallow its answers without ending. From then on that clone's engine answered nothing (`E-ENGINE-LOST`, "no answer within 36
seconds"), and the first repair printed does not work:

```
[b] $ tessr system engine stop && tessr status && git status
[2] tessr: error[E-ENGINE-STOP]: …/.git/tessera/engine.lock: the engine did not stop when asked; expected the engine's lock released, found no answer within 36 seconds, then the engine still holds its lock 15 seconds later.
  next: end the process that holds this clone's engine lock, which this command names: lsof …/.git/tessera/engine.lock
```

That second line is prose for a person, and the harness did not carry it out. The first two runs of the seed stopped earlier, on the harness
giving the first line whole to `sh`. A git that hangs for ever is an artificial fault; that one hung read keeps the whole engine from
stopping is what the runs show. One such engine was still alive 15 minutes later, reading from its `git cat-file --batch`.

What each instrument is:

- **`fuzz.py`**: the CLI and its engines, 2 or 3 clones, 8 to 18 rounds of mints (`--also` too), drafts, validations by plan and
  digest, `sync`, adoptions of hand-numbered and unnumbered files, retirements, landings, one branch taken by two clones; commands of
  several clones at once, and in 3 of 10 a git command failed, answered late, or done with its answer lost, or the engine killed.
  The seed fixes the choices, not the engines' own races.
- **`interleave.py`**: the product's `Allocator` and real git, 2 or 3 minters, one step at a time. The seed picks who goes on around
  each fetch and push, and where git fails, loses its answer, or the minter dies; half of the mints push first, on a stale view included.
- **`sweep.py`**: one command, its engine killed by SIGKILL just before each write (a file opened for writing, a rename, a
  deletion, a git command that writes), and each `push` and `fetch` failed, done with its answer lost, or the engine killed before or
  after it. Then the printed `next:` is followed, the command run again, both clones mint, and the oracle judges.

**The oracle** (`oracle.py`) reads the Ledger's commit chain and every worktree and branch by git alone: no number with two tokens,
no grant at or below the counter before it, no counter that falls, a row for every mint that ended 0, and `tessr check` at the end.

**The harness can fail.** `case_planted.py` makes the allocator ignore its read-back. Final replay, both builds, twice: broken;
the same steps with no fault (`plain`): held, twice each. The oracle's words:

```
TWICE DEC-1 printed for tok002 and tok001
LOST DEC-1 (tok002): its row is ['active', 'DEC-001-tok001.md', …]
```

`interleave.py … plant` finds it by itself, first at seed 2.

**What a crash leaves.** After each kill the oracle found no number given twice and no finished mint lost. One leftover is not
repaired by the printed commands alone (`crash_rename`, both builds; no number is at stake). A validation killed after it wrote the
final file and before it deleted the draft file leaves both. The plan then says `would grant DEC-draft-325586-1 -> DEC-1`, and applying that very digest is refused:

```
tessr: error[E-SYNC-CONFLICT]: docs/dec/DEC-001-tok001.md: another file holds the final path of DEC-draft-325586-1, DEC-1; …
  next: move docs/dec/DEC-001-tok001.md away, then sync again: tessr sync
```

`tessr sync` in a drafting tree only plans, so the command alone goes round. Moving the file away by hand, then applying the plan, repairs it.
The sweep met this leftover at 3 kill points of a validation and 3 of a plain `sync`, on each build.

**Whether `tessr check` says the truth.** It refused every hand-numbered file it should have in the random runs. It exits 0 while a number has two
holders in `dra_rowkey_landed`, `dra_lostseq`, `dra_relinknow`, and in `relink_next` until clone a fetches; except in the first, the
other document stands on a branch that this clone's `check` does not read.

## 4. Inferred, not run

- Cloud machines started from one snapshot, or containers from one image, collide as `dra_image` does where the device and inode
  match. One overlayfs trial on main did (no replay kept).
- One cause behind 2.4: `sync` trusts the Ledger's `map` by Provisional id alone. The grant's title is in the Ledger's `op`, so the second document could be told apart.
- One cause behind 2.5: a grant does not compare the Ledger it stands on with the floor and the clear's record.

## 5. Not covered

- Within the sweeps: git's loose objects and the Derived index were killed at their first and last write only, not at each one. A killed
  purge was checked and not run again. One fault a run: no second kill during the repair.
- Kills between two writes that Python does not announce (inside one `write`, inside git itself), and power loss: only processes were killed.
- Faults during a clear, a `ledger restore` or a publication.
- `ledger reset --unknown released`, `[registries.*.reused]`, a moving horizon, a changed `counter_start` or storage path.
- Heading-row registries, submodules, shallow clones, two schema versions at once, the MCP and LSP doors.
- In the random runs: Local mode, the Global registry, File registries, and the commit hook but for a few clones. Names were tried by hand only, once each, on main.
- A hosted remote, a network, Windows, macOS, and a disk that folds case.
- The "tried and held" single runs of the targeted hunts (two resets racing, prefix reuse, rebase, revert, cherry-pick, worktrees) have no replay in the repository.
