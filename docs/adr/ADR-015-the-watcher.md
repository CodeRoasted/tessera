# ADR-15 — The watcher

## 1. Context

The Derived index is filled on demand and keyed by content, so it is never stale, only cold. A watcher, a
background part of the engine computing as inputs change the records the next request would compute, was
decided and its design accepted, both since withdrawn (RUL-119), when the measured trigger fired: `check --tree worktree
--changed` after a one-file edit with the index deleted took 2 237 ms at the 95th percentile against a 2 s
budget on the reference machine, while the same edit with the index warm took 365 ms. It was never built.

The performance audit (2026-10-28) then profiled that cold row. On this repository it spends 2.3 s of its
4.1 s in 734 `fsync` calls, one per index record written (2.9 ms each against 0.1 ms without), which alone accounts for
the 1 853 ms the rebuild cost on a quiet machine; the scan and parse a watcher would move earlier are 0.9 s. A watcher
performs the same writes in the background, so a fresh clone still pays them, and of the twelve measured gaps over 2 s
it closes one, which removing the per-record `fsync` closes with no watcher.

## 2. Decision

- **WITHDRAWN** (2026-10-28, RUL-119). No watcher is built: the Derived index stays filled on demand, by the
  request that needs a record, and nothing in the engine watches files or refs.
- **What would bring it back, as a new decision and never as a revival of this one**: a row of the performance audit,
  re-measured after the four fixes that come next (index records without `fsync`, Entry reads in one batch,
  one history pass for every timeline, a record cache in the engine), that still needs a warm index: a
  warm-against-cold gap on the worktree row (V against I) or a cost after a `HEAD` move (row P) that misses its
  budget once the per-tip records are incremental. Such a decision starts from that measurement,
  not from the design withdrawn here.
- **Watch, never mint** (RUL-14) stays a rule of the index writer that exists: no `refs/tessera/*` ref moves
  across 1 000 edits each followed by a query (AC-31).

## 3. Why

- The trigger was the cold rebuild, and the cold rebuild is an I/O cost of the index writer: a durability
  guarantee a derived, rebuildable record does not need. Removing it removes the trigger itself.
- The cost a watcher could still hide, re-warming per-tip records after each commit, is the one it cannot
  keep up with: one full history log per cited Entry, 84 s per commit on a 1 000-commit corpus and about 2 h on
  a 5 000-commit one (on 2026-10-28). One history pass for every timeline fixes it for every caller.
- A watcher is a second writer of the index with its own event semantics, platform code (inotify, polling,
  `ReadDirectoryChangesW`) and ref hygiene to keep correct for good; withdrawn, none of it exists to maintain.

## 4. Consequences

- **A fresh clone pays its cold rebuild at its first request**, as before; the four fixes are what make that
  row cheap, and their re-measurement says whether it meets its budget.
- **The editor's steady state across fetches and `HEAD` moves** is warm only through the records' own keys and
  the incremental walks and attributions; the cost after a `HEAD` move is row P, re-measured with the fixes.
- **AC-77's edit-time budget** is decided with the engine's language (ADR-3), not here.

## 5. Alternatives rejected

- **Build the watcher as designed** (the design RUL-119 withdrew). It moves the cold rebuild's writes earlier instead of removing
  them, and cannot keep per-tip records warm while each costs one history log per Entry.
- **Defer it until after the fixes**, keeping this decision open. A design that no measured row needs is
  dormant plumbing; a new need starts from its measurement.
- **Restate the trigger to the warm steady state**, with a separate cold budget. Overtaken: the profile this
  record once declined to run, the performance audit's, located the cold cost.

## 6. Acceptance criteria

None. `AC-124`, the watcher's criterion, is retired with it, and AC-77, the edit-time budget, has its home in
ADR-3.
