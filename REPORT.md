# `tessr check` over many registries under `enforce = "new"`: measured, then proposed

2026-12-23, commit a679143, a cloud machine of 4 CPUs (Linux 6.18, Python 3.13.18, git 2.43.0).
Tools and patches: `tools/measure/many_registries/`. Nothing under `src/` changes on this branch.

## Answer

- **The slow case is confirmed.** Going from 60 to 65 registries, a warm full check goes from 0.68 s to 6.05 s. At
  200 registries every full check takes about 53 s, warm or not, and every commit through the hook about 26 s.
- **Cause:** each registry's baseline re-reads and re-parses the whole configuration history
  (`src/tessr/citations/rollout.py:99-132`), and above 64 registries the memo (`rollout.py:47` and `:141`) has always
  dropped an answer before it is asked again.
- **Recommended: repair d.** One walk of the history finds every registry's baseline, the result is kept for 4
  commits, and each baseline's configuration is parsed once per request. At 200 registries: a warm check goes from
  52.73 s to 1.45 s, a first check from 55.12 s to 3.23 s, a warm commit from 25.72 s to 1.13 s.
- **A larger cache alone is not enough**: it repairs the warm runs and leaves the first check of each engine at 33 s.

## Verified: the timings

`python3 measure.py <repository> --build <name>=<src>… --rows check-first,…,commit-warm --out <json>`

Each cell is **median / worst** in seconds, of 10 runs. "First" stops the engine before each run and keeps the Derived
index; "warm" follows two untimed runs. `changed` is `check --changed` with one document edited; `commit` is
`git commit` through the installed hook, one document edited. "Engine MiB" is the highest `VmHWM` read. Load is the
one-minute average, read before each run.

Builds: **base** is the code as it is; **a** a cache by commit; **b** one walk per request, nothing kept; **c** one
walk, kept; **d** is c, and one parse of each baseline's configuration per request.

| registries | build | check, first | check, warm | changed, first | changed, warm | commit, first | commit, warm | load | engine MiB |
|---|---|---|---|---|---|---|---|---|---|
| 1 | base | 0.65 / 1.13 | 0.21 / 0.23 | 1.04 / 1.14 | 0.22 / 0.25 | 1.08 / 1.59 | 0.26 / 0.27 | 1.4-2.9 | 44 |
| 1 | a | 0.63 / 1.59 | 0.20 / 0.23 | 0.98 / 1.08 | 0.21 / 0.27 | 1.02 / 1.16 | 0.22 / 0.27 | 2.9-3.3 | 44 |
| 1 | b | 0.61 / 1.56 | 0.19 / 0.25 | 0.95 / 1.01 | 0.23 / 0.31 | 0.97 / 1.06 | 0.23 / 0.28 | 3.3-4.2 | 44 |
| 1 | c | 0.62 / 1.22 | 0.20 / 0.22 | 1.07 / 1.34 | 0.20 / 0.27 | 0.93 / 1.07 | 0.23 / 0.28 | 4.2-5.0 | 44 |
| 1 | d | 0.51 / 0.93 | 0.17 / 0.18 | 0.80 / 0.94 | 0.18 / 0.19 | 0.87 / 0.91 | 0.22 / 0.26 | 4.3-4.6 | 44 |
| 10 | base | 0.79 / 1.22 | 0.24 / 0.26 | 1.03 / 1.14 | 0.21 / 0.23 | 1.11 / 1.27 | 0.25 / 0.30 | 3.9-4.4 | 44 |
| 10 | a | 0.75 / 1.30 | 0.25 / 0.28 | 1.10 / 1.23 | 0.22 / 0.25 | 1.12 / 1.17 | 0.28 / 0.30 | 3.9-4.3 | 44 |
| 10 | b | 0.74 / 1.17 | 0.28 / 0.31 | 1.00 / 1.11 | 0.22 / 0.26 | 1.00 / 1.07 | 0.28 / 0.29 | 3.8-4.2 | 44 |
| 10 | c | 0.68 / 1.17 | 0.24 / 0.27 | 0.92 / 0.99 | 0.23 / 0.27 | 1.01 / 1.18 | 0.28 / 0.33 | 3.7-4.1 | 44 |
| 10 | d | 0.70 / 1.28 | 0.27 / 0.30 | 0.96 / 1.03 | 0.20 / 0.23 | 1.00 / 1.16 | 0.27 / 0.43 | 3.8-4.3 | 44 |
| 60 | base | 3.77 / 4.17 | 0.68 / 0.71 | 3.74 / 3.78 | 0.30 / 0.33 | 4.06 / 4.25 | 0.53 / 0.55 | 3.4-3.9 | 48 |
| 60 | a | 4.26 / 5.25 | 0.71 / 0.79 | 3.84 / 3.96 | 0.34 / 0.35 | 4.03 / 4.41 | 0.52 / 0.55 | 3.3-3.6 | 48 |
| 60 | b | 1.50 / 2.55 | 0.75 / 0.82 | 1.24 / 1.37 | 0.38 / 0.40 | 1.43 / 1.50 | 0.58 / 0.60 | 3.1-3.5 | 48 |
| 60 | c | 1.53 / 2.56 | 0.69 / 0.75 | 1.24 / 1.30 | 0.33 / 0.35 | 1.38 / 1.55 | 0.52 / 0.53 | 3.1-3.4 | 48 |
| 60 | d | 1.23 / 2.22 | 0.52 / 0.60 | 1.02 / 1.14 | 0.27 / 0.29 | 1.21 / 1.24 | 0.43 / 0.49 | 3.4-3.6 | 49 |
| 65 | base | 6.89 / 7.23 | 6.05 / 6.42 | 3.81 / 4.22 | 3.01 / 3.13 | 3.91 / 4.24 | 3.15 / 3.38 | 3.2-3.8 | 48 |
| 65 | a | 4.02 / 4.95 | 0.64 / 0.70 | 3.67 / 3.77 | 0.29 / 0.31 | 4.24 / 4.43 | 0.54 / 0.57 | 3.2-3.6 | 49 |
| 65 | b | 1.48 / 2.25 | 0.70 / 0.73 | 1.04 / 1.11 | 0.33 / 0.37 | 1.27 / 1.48 | 0.57 / 0.60 | 2.8-3.4 | 49 |
| 65 | c | 1.47 / 2.16 | 0.72 / 0.77 | 1.22 / 1.73 | 0.30 / 0.34 | 1.44 / 1.54 | 0.54 / 0.57 | 2.6-3.0 | 48 |
| 65 | d | 1.30 / 2.07 | 0.52 / 0.58 | 1.17 / 1.28 | 0.28 / 0.33 | 1.46 / 1.56 | 0.55 / 0.59 | 2.4-2.9 | 50 |
| 100 | base | 14.76 / 16.77 | 13.29 / 13.93 | 6.81 / 7.07 | 7.17 / 7.76 | 8.10 / 8.87 | 6.70 / 7.14 | 2.2-2.6 | 51 |
| 100 | a | 8.27 / 9.23 | 1.04 / 1.10 | 7.34 / 7.46 | 0.37 / 0.39 | 7.57 / 7.95 | 0.68 / 0.73 | 1.7-2.5 | 52 |
| 100 | b | 1.92 / 2.96 | 1.05 / 1.19 | 1.20 / 1.33 | 0.42 / 0.43 | 1.63 / 1.79 | 0.79 / 0.81 | 1.4-1.8 | 51 |
| 100 | c | 1.90 / 2.90 | 1.02 / 1.12 | 1.20 / 1.37 | 0.34 / 0.36 | 1.74 / 2.14 | 0.69 / 0.91 | 1.2-2.6 | 51 |
| 100 | d | 1.88 / 3.28 | 0.71 / 0.86 | 1.28 / 1.38 | 0.34 / 0.40 | 2.28 / 2.61 | 1.23 / 1.35 | 2.8-6.0 | 53 |
| 200 | base | 55.12 / 61.29 | 52.73 / 61.01 | 26.01 / 28.05 | 25.30 / 26.48 | 26.07 / 30.78 | 25.72 / 26.71 | 1.4-4.5 | 62 |
| 200 | a | 33.18 / 33.67 | 3.07 / 3.51 | 25.99 / 29.80 | 0.55 / 0.57 | 25.75 / 29.04 | 1.19 / 1.33 | 3.1-3.8 | 62 |
| 200 | b | 4.49 / 7.02 | 2.83 / 3.00 | 1.55 / 1.70 | 0.74 / 0.77 | 2.29 / 2.40 | 1.25 / 1.31 | 3.7-4.3 | 62 |
| 200 | c | 4.44 / 6.36 | 2.49 / 2.68 | 1.50 / 1.55 | 0.54 / 0.56 | 2.21 / 2.51 | 1.13 / 1.26 | 3.9-5.0 | 61 |
| 200 | d | 3.23 / 5.59 | 1.45 / 1.51 | 1.71 / 1.88 | 0.56 / 0.61 | 2.29 / 2.62 | 1.13 / 1.41 | 1.4-4.1 | 66 |

How to read it:

- **The machine was shared by my own runs**: two or three measuring streams at once, on 4 CPUs. Differences under about
  20 % mean nothing here; the ones that decide are 3 to 40 times.
- **The worst of a "check, first" cell is the build's first run**, which also fills an empty Derived index (its records
  belong to one build).
- **100 registries, build d, the two commit cells** ran while I had started comparisons (load up to 6.0). The quiet
  repeat is below.
- At 1 and 10 registries no build differs from another beyond that noise.

Repair d again as pushed, alone on the machine:

| registries | check, first | check, warm | changed, first | changed, warm | commit, first | commit, warm | load |
|---|---|---|---|---|---|---|---|
| 100 | 1.49 / 2.62 | 0.72 / 0.75 | 1.22 / 1.32 | 0.35 / 0.41 | 1.61 / 1.75 | 0.71 / 0.73 | 1.2-1.5 |
| 200 | 2.92 / 5.03 | 1.26 / 1.38 | 1.66 / 1.73 | 0.55 / 0.58 | 2.56 / 2.90 | 1.04 / 1.21 | 1.3-1.6 |

What was reported, against what was measured:

| Reported | Measured |
|---|---|
| above 64 registries, the memo misses each time | confirmed: at 65, 130 baselines asked and 130 walks made in one *warm* check (profile below) |
| a full check takes about 41 s | the count of registries was not given. Here 13 to 15 s at 100 and 53 to 55 s at 200, so 41 s is plausible between them |
| at 60, an engine's first check spends about 4.8 s on the baselines | confirmed in kind: 3.33 s in process for the 60 baselines (`baselines_equal.py --time`), of a first check of 3.77 s |

The time grows with the length of the history of the configuration and with its size, so another repository gives other
seconds. The generated ones have 18 commits that change the configuration, in 300 first-parent commits (334 in all),
4 documents per registry, and a configuration of 0.3 to 54 KB.

## Verified: where the time goes

`python3 profile_check.py <repository> --src <src> [--warm]` (cProfile inflates Python: read the shares)

| | 60, first, base | 65, warm, base | 200, warm, c |
|---|---|---|---|
| whole check | 8.84 s | 15.99 s | 7.16 s |
| `rollout._baseline` | 6.82 s, 120 calls, 60 walks | 14.77 s, 130 calls, **130 walks** | not in the 30 longest |
| `tomllib.loads` | 6.89 s, 779 calls | 14.23 s, **1 592 calls** | 4.88 s, 203 calls |
| git processes | 157 | 167 | 37 |

Git is a small part: 0.65 s and 0.86 s of the two base profiles. The time is TOML parsing.

## Verified: the cause, at `path:line`

1. **`src/tessr/citations/rollout.py:132`**: `while … _declares_new(version(run), key)` parses one whole version of the
   configuration (`:59`) per step and **per registry**, after a `git log` of its own. The versions are the same for all of
   them. For R registries and V versions that is up to R × V parses of a file whose size grows with R, so about R² × V.
   This is the cost of every first check.
2. **`rollout.py:47` and `:141`**: 64 entries, one per registry, first in first out. `check` asks for every registry in
   one fixed order, twice: once to judge the shapes (`src/tessr/citations/check.py:3220`), once to name the baselines in
   its answer (`check.py:5067`). With 65 registries or more, each answer is dropped before its turn returns, so nothing
   is ever found again. `check --changed` pays the second pass alone, hence half the time.
3. **`rollout.py:176`**: `grandfathered_entries` parses B's whole configuration once per registry, on every check, with
   no memo at all. Hidden by the two above, it is most of what remains once they are repaired: 4.8 s of the 7.16 s in
   the last column. Repair d removes it.

## What must stay true for a cached baseline to be right

From the decision records, each read with `tessr brief` in a throwaway clone:

- **B is a function of the default branch's history at the Desired state's commit** (ADR-21.2). So the commit and the
  registry are the whole key as far as history goes, and a baseline never goes stale while the commit stays.
- **When the run starts at the registry's adoption, B is that adoption commit** (ADR-21.2, RUL-178.2, AC-439), which is
  derived and never stored in a Ledger (ADR-6.2). An engine's memo is allowed; a record on a Ledger is not.
- **A configuration that does not parse neither starts nor ends a run of declarations** (ADR-6.2), and each version is
  read as plain TOML whatever its schema (ADR-1.2). One walk for all registries must keep the three answers apart:
  declares it, does not, cannot be read.
- **The horizon is applied after the memo** (ADR-6.2; `rollout.py:93-96`), so a kept answer must be the raw one.
- **Nothing is kept once the request's object reader failed** (ADR-29.2.2, AC-312). AC-312's static census demands that
  the function which writes the memo asks `failed()` itself: my first version of c and d relied on `Memo` for it and
  failed that test. The patches here are the corrected ones.
- **A record's key names exactly what its value was computed from** (ADR-6.2). **Today's key does not quite**: it leaves
  out the clone's shallow boundary, which the adoption commit's record does name (`identity.py:746`). Verified in process
  on a clone of depth 40: base, a, c and d keep the old baseline after `git fetch --unshallow`
  (`e4d1cc7fa750`, where a fresh memo gives `51d2ecf828d5`); b does not. This defect is there today, and no repair here
  adds to it. *Inferred:* it needs an engine that lives across the unshallowing, and a full `check` of a shallow clone is refused
  unless the horizon covers it, so few would meet it.

## The repairs

Each patch applies alone to `src/` (`git apply --check` passes).

| | Kind | First | Warm | What stays in memory |
|---|---|---|---|---|
| **a** `a-cache-by-commit.patch` | a smarter cache: 4 whole commits, not 64 registries | not repaired | repaired | 9.7 KB per commit at 60 registries |
| **b** `b-one-walk-per-request.patch` | one walk, remembered for the request | repaired | repaired, but walks again on each request | nothing |
| **c** `c-one-walk-kept.patch` | one walk, its answers kept for 4 commits | repaired | repaired | 44 KB per commit at 200 |
| **d** `d-one-walk-kept-and-one-parse-of-each-baseline.patch` | c, and cause 3 | repaired | repaired | as c; the parsed configurations live for one request |

In process, all 200 baselines take 0.13 to 0.15 s in one walk; the 60 of the smaller repository take 3.33 s in 60.

### Verified: the answers are identical

`python3 answers_equal.py <repository> --build base=<src> --build a=… --build b=… --build c=… --build d=…` compares 15
outputs per repository, byte for byte, the build's own digest and path aside: `check` as text and JSON, on the working,
staged and default trees, `--changed`, and `status --json`; clean, then with a new entry that breaks its shape, an old
capped entry that grew, and a citation of an id never granted.

| Repository | Result |
|---|---|
| 1, 10, 60, 65, 100, 200 registries | `IDENTICAL`, 15 of 15 each, for a, b, c and d |
| this repository, a clone of a679143 | `IDENTICAL`, 15 of 15 (it declares no registry under `"new"`) |
| the same clone, 7 more registries put under `"new"` | 14 of 15 at once; the last explained below |

- **The one difference is not the repairs'.** Base answered first in a new clone and so fetched the Ledgers:
  `"fetched": "run"`, where every later answer holds `null`. Asked again in two fresh clones, base and d gave the same
  bytes (sha256 d745419c11b7 first, 2c559d3a9686 second, for both).
- **After c and d were corrected** (AC-312, above), d was compared again with its earlier version: `IDENTICAL`, 15 of 15,
  on all six repositories and both clones; c on 1, 10, 60, 65 and 100.
- **Every baseline, in process**, for every registry at the 35 commits around each configuration change
  (`baselines_equal.py`): `IDENTICAL` to base for a, b, c and d at 1, 10, 60 and 65 registries (70, 385, 2 135 and 2 310
  answers) and for d at 100 (3 535). They hold all the kinds of answer: the judged tree, the commit itself, an older
  one. At 200 (7 035), b, c and d were compared with each other only: base would have taken too long.

### Verified: the tests

- With a, c and d as pushed: `tests/engine/test_service_stores.py` and `tests/citations/test_check_rollout_adoption.py`
  pass, 60 of 60.
- With b, `test_service_stores.py` fails: it names the memo `_baselines`, which b removes. Taking b means editing that test.
- With d before its last correction, the tests of the rollout, the ratchet, `--changed` and moved storage: 117 passed, 3
  failed. One was the census above, now corrected. The other two (`test_check_bump_moved_storage.py`) fail the same way on
  the unpatched code in my copy, which has no git history for them to read.

## The branch `contract/dated-places-2`

Read at 28dd2ec. It changes four documents and no code. It changes **which entries are old** at the baseline, and leaves
**what the baseline is** as it was: the text of ADR-21.2 still says that B is a function of the default branch's history.

- **a, b and c survive as they are**: they change only how B is found.
- **d survives in substance, and its last hunk will conflict.** That hunk sits in `grandfathered_entries`, which the branch's
  build must rewrite. The need stays, since the storage is still the one B's configuration declares; the one line that
  remembers B's configuration has to be put back in the new code.
- *Inferred:* the branch makes repairing the first run matter more. It reads more of B's tree, for each registry, and it
  promises one answer to a full clone and a shallow one, which the missing shallow boundary above could break.

## Recommendation

Take **d**. Its gain at 200 registries is 36 times on a warm check, 17 times on a first check and 23 times on a warm commit;
at 60, below the cliff, a first check still goes from 3.77 s to 1.23 s. It costs under 0.2 MB kept in the engine
(4 commits of 44 KB) and about 4 MiB more peak engine memory at 200 registries (66 against 62). If you would rather have the smallest
change, c is d without its last hunk.

Its limits:

- **It keeps 4 commits per engine, and the working tree's path is part of the key**, as today. A fifth in rotation walks
  again: about 0.15 s at 200 registries, not 25 s.
- **Checks still grow with the registries**: 1.45 s warm at 200. What is left is judging each registry at its baseline. A first
  check with an empty Derived index still started 438 git processes at 200 registries, one of them the walk.
- **The walk reads every version of the configuration at once.** With thousands of versions of a large configuration this
  holds them all in memory for the walk, as today.
- **It leaves the shallow boundary out of the key**, as today. I would add it in the same change, with a test.

## Not covered

- **No quiet machine**: I ran at most three streams at once to finish in time, and every row carries its load.
- **An empty Derived index was not measured as a row**, only seen as the worst of "check, first".
- **One history shape**: 18 configuration versions, directory registries only, one seed. No heading-row or table-row
  registries, no `cited_from` in the generated repositories, so the blame of old citations was not exercised there.
- **The horizon was not exercised** with any repair, nor two requests at once in one engine.
- **The full test suite was not run**, only the files named above; the repairs come with no test of their own.
- **macOS and Windows** were not tried.
- **The cost of the branch's future code** cannot be measured: it does not exist yet.
- This repository declares no registry under `"new"`, so on it as it stands the repaired code does not run.
