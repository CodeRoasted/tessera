# UGD-19 — The Derived index, and what is byte-identical

In depth for UG-19: what the Derived index keeps and deletes, the engine's record cache, and the list of outputs that
are the same bytes in every clone.

## 1. The Derived index: where it lives, and what it keeps

- It lives in `$GIT_DIR/tessera/index/`, per clone: `.git/tessera/index/` in a plain clone. It is never committed or
  pushed, and is never the source of truth.
- It holds the records of one build of `tessr`, in `index/<build>/`. `<build>` is the 64 hex digits of the build that
  `tessr system engine status` names by its first 12 (UGD-21). Any change to the installed package, an upgrade
  included, starts an empty index, and the first commands after it take longer.
- It is filled on demand by the command that needs a record. Every record is keyed by what its value was computed
  from, so a record can be cold but never stale. No watcher keeps the index warm between commands.
- Its records name commits of the clone that wrote them. A record may name a commit this checkout lacks, as in an
  index restored from another checkout's CI cache. That record is a miss and is rebuilt, never an error (UGD-8.3).
- It never writes a Ledger ref and never mints.
- A record computed from the same inputs is the same bytes in two clones. Which records a clone holds differs: the
  commands it ran filled it, and the 30-day deletion removed some.

## 2. What the engine deletes, and what you can delete

The Tessera engine keeps the index small when it starts:

- it deletes every other entry of `index/`, another build's records included, in the background;
- at most once in 24 hours, it deletes the records of its build that no command read or wrote in the last 30 days.
  The empty file `index/<build>/PRUNED` records when that last ran, by its modification time.

Deleting the index changes no answer, only latency. `tessr system index rebuild` deletes every record of the build.
Deleting the directory by hand does the same, with or without a running engine.

## 3. The record cache

The engine keeps the records it reads and writes in memory, bounded by a byte budget. They depend on content alone, so
commands of every environment share them. The budget is 64 MiB by default,
set per user by the environment variable `TESSR_RECORD_CACHE_BYTES` (UG-19.1). `0` caches nothing.

To make room for a record it missed, a command evicts only a record that neither it nor the command before it read or
wrote, the least recently used first. When no such record is left, the missed record is not kept. So when a command
needs more records than the budget holds, a budget's worth of them stays cached, and the same command run again finds
each of those.

`tessr system index rebuild` empties the cache with the directory.

## 4. The language server's graph

The language server keeps the last graph it built in the engine's memory, one for each environment that an editor runs
in. It reuses that graph while nothing it reads has changed: your files, your git index, your refs, your git
configuration, your open buffers. A program that git runs for a file, such as a clean filter, is not watched: after you
replace one, a hover can show the earlier text until the file changes.

If a hover, a definition or a colour ever lags your tree while `check` is current, that is a defect. `tessr system
index rebuild` or `tessr system engine stop` clears it, and the engine log helps report it.

## 5. What is byte-identical across clones

The inputs are the commit, the ledger heads, the configuration, the `tessr` version, and the freshness of the ledgers.
The stamp states that freshness as `fetched`: by this run, stated with `--fetched`, or neither (UGD-7.1). Given the same
inputs, these outputs are the same bytes on two machines, at two paths, under any locale and any order in which the
file system lists files:

| Output | Deterministic | Exception |
|---|---|---|
| the JSON of `check`, `status`, `resolve` and `setup validate` | yes | none |
| the `--plan` output of `adopt`, `registry migrate`, `setup detect`, `fix`, `fix renumber` and `fix confirm` | yes | none |
| the Ledger's files and its commits | yes | the `minter` nonce and the clone id, which make a push attributable (UGD-17); the `granted` file, the UTC day each number was granted, read from the clock at the grant (UGD-17). The commits' author and dates are fixed, `Tessera <tessera@invalid>` at 1970-01-01, so they differ in nothing else |
| the Derived index's files | yes | which records a clone holds, since the commands it ran fill it and the 30-day deletion removes some; each file's modification time, which that deletion reads (section 2) |

- JSON is canonical: sorted keys, no insignificant whitespace, integers only. Text is UTF-8 with LF.
- Every listing is sorted by an explicit key: a number, or a path as UTF-8 bytes.
- No wall-clock value enters any of them, except the Ledger's grant days.
- Which number a mint gets depends on when requests reach the Tessera engine. The Ledger commit that grants it is
  deterministic.
