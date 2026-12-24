# Prototype of `row-number`, first half: the four repairs of all rows

Built from `ADR-draft-4b6ca5-10` and its criteria 3, 7, 8 and 9. **The key `"number"` is not built.** 2026-12-23, prototype against the build of
main `3a7544fe983f`, local bare remotes, a machine at load 20 to 50: processor time is the figure to read, the clock is beside it.

## Built

| Criterion | What | Where |
|---|---|---|
| 3 | Rows that share a key, and a row with no key of its own, are withheld and named; the others are adopted. A lower heading still refuses the file | `adoption.withheld_rows`, `rows.RowTable.repeated` |
| 7 | An id stays with its row when `rows.key`, `rows.column` or both change, else `E-ENTRY-UNBOUND`, `keep the declared form …` | `entries._rekeyed`, `entries._reformed` |
| 8 | A mint whose Row key an active Entry has is refused, on each head the grant is built on, so also in a race. New code `E-ENTRY-SHARED` | `allocator.Wanting.held`, `entries.shared_errors` |
| 9 | Runs of skipped numbers are read from the numbers held. A missing id is looked for in the versions that hold its digits, newest first; the answer is kept in the derived index | `converge.skipped_runs`, `entries.numbers_held` |

The marks "Decided, not built" of the four criteria are gone, and `UGD-9.5`, `UGD-12.2` and `UGD-20` say what the build does. The example of
`UGD-9.5` was replayed: `guide_replay: 1 chapters run, 0 difference(s)`.

## Before and after

| Trial | main | prototype |
|---|---|---|
| slips, the table alone, `key = "text"`: `tessr adopt slip-0044.md` | exit 1, 0 adopted of 1,505 | exit 0, **1,503 adopted**, the pair `h1019` withheld with lines 1092 and 1093 |
| the same, `check` after it | the rows unregistered | one finding, `E-FORM-ROWS` at 1093 |
| the same row minted in two clones (slips, riscv-isa) | granted twice: `COIN-1` and `COIN-2`, `MARCHID-56` and `57` | the second refused, `E-MINT-EXISTS`, names the id |
| slips' 1,417 versions, cells rewritten as ids: `init`, ids up to 1,869,902,947 | no answer in 90 s; **not finished after 50 minutes**, then stopped | 13.7 s of clock, 1.0 s of processor |
| the same, ids up to 100,000: the first `check` of a fresh clone that lacks a row minted on another branch | no answer in 90 s, twice; 61 s of processor and not finished | 5.6 s of clock, 0.4 s of processor; then 1.9 s and 0.2 s |
| **slips as it is, `key = "text"`: the same first `check`** | no answer in 90 s | **no answer in 90 s: not repaired** |
| riscv-isa, `marchid.md` | 55 adopted, 0 findings | the same |
| riscv-isa, `635f911c` then `a5a4b760` | cells 22, 20, 21 get ids 20, 21, 22 | the same: only the key `"number"` can change it |

**slips, its proposals alone** (the harness, `registries.toml`, both builds): the same counts in `land`, `findings`, `citations` and `replay`: 31
commits, 30 pass, 1 refused, by both. **riscv-isa was run by hand**, not by the whole harness: its window never touches `marchid.md`.

## Who does not use it

| | main | prototype |
|---|---|---|
| govuk-aws, `check --tree HEAD`, warm, mean of 5, alternately | 310 ms of processor, 4.7 s of clock | 324 ms, 4.8 s |
| this repository at `9d125bac`, 9 ledgers, the same | 3,956 ms, 25.0 s | 3,948 ms, 24.2 s |
| this repository, first `check` of a fresh clone, once each | 31.8 s of processor (40.7 s in an earlier run) | 37.0 s |

The answers are the same bytes on both (`cmp`), and `0 findings` here: no ruling, criterion or name is held twice. The differences are within the
noise of this machine. Lines of `src`: 10 files changed, 327 insertions(+), 63 deletions(-).

## Tests

The four files of these criteria, `-n 2`: **every test passes but one, which I leave red**. `test_an_ignore_item_lifts_one_pair_and_no_second` writes an
`ignore.toml` without `schema = 1`, so the check answers `E-CONFIG-SCHEMA`. By hand with that line (`small.sh`): the pair ignored, exit 0; a second pair, exit 1.

Older files: 275 tests in 13 files, 268 pass; then `test_converge`, `test_drafted_sync`, `test_index_cache`, `test_errors` and `test_errors_catalog`, all pass on
the final code. The seven red:
- four of `AC-66` in `test_rows.py`: they ask that an adoption refuse the whole file for one bad row, which criterion 3 reverses. `AC-66` and these
  tests must change with the record. I changed neither;
- `test_no_criterion_marked_not_built_has_a_test`: criteria 2, 4, 5 and 6, which wait for the key;
- two that build a wheel: `No module named pip`, red on main too (`S/work/base`, the same command).

`test_entries.py`: 61 pass; its test of 1,000 edits (`test_ac31_derived_index`) was stopped past 600 s under this load. The whole suite was not run.

## Guesses

1. A withheld row prints in the form of every other: `withheld`, its place, `(lines 6, 7: rows with one key; …)`. In `--json` it carries `lines`, or `defect` for a row without a key.
2. The commit hook's own adoption does not name them: the `check` that follows it refuses the same rows in the same breath.
3. A key named alone is `E-ADOPT-DUPLICATE` even when one of its rows is already an Entry.
4. A row that a changed form disowns gives one finding, its Entry's `E-ENTRY-UNBOUND`, and no `E-ENTRY-UNREGISTERED` beside it.
5. A table changed to headings, or back, still binds by the number: no line of the file is a row of both forms.
6. With three ids on one row, the `next:` chains one retirement for each later id.

## Not built, and limits

- **The text key keeps its cost.** A row without a number has no digits to look for, so the first `check` that lacks one still parses every version. The
  criterion speaks of a number alone; the record's sentence and D6 speak of any File registry. A way, not tried: read the key of each distinct
  line of the history once.
- **Digits split by markup** (`COIN-1**5**`) in an old version are not found, and that row then reads as pending, not unbound. The criterion forbids to parse such a version.
- Three places still count from 1 to a floor: `citations/horizon.py` (`Freed`), and `recovery/reset.py` twice, for `--unknown released`, which writes one Ledger row for each number. The record says "no act"; no criterion covers them.
- `brief` of a retired row, and Temporary registries, still walk every version (`_row_removals`, `_fold_rows`).
- `ADR-3.2` says that the session reads every version's keys beside its fetch. It now does so for text-keyed tables only. The design does not list this sentence: it must change with the record.
- A changed column in the working tree of the Default branch, once pushed, reads as green there; `check --tree HEAD` is red while that commit is the tip.

## Run again

Scripts and outputs: `S/trials/row-number/builder/` (`slips.sh`, `slips-id.sh`, `slips-id-small.sh`, `riscv.sh`, `cost.sh`), each with `TB=<bin of the build>`.
