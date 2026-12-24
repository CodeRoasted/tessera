# The tests of `row-number`

Written from the contract, before any code. The key and the repairs stand apart: no test of a repair writes `key = "number"`
or `numbers_from`, and `tests/support/rowrepo.py`, which both share, names neither.

| Criterion | File | Tests |
|---|---|---|
| `AC-draft-4b6ca5-2` | `tests/config/test_config_row_number.py`, `tests/documents/test_rows_stated.py` | 8 and 18 |
| `AC-draft-4b6ca5-4` | `tests/citations/test_check_stated_landing.py` | 12 |
| `AC-draft-4b6ca5-5` | `tests/citations/test_check_stated_taken.py` | 10 |
| `AC-draft-4b6ca5-6`, and the case `"number"` of `AC-draft-4b6ca5-7` | `tests/citations/test_check_stated_over_time.py` | 15 |
| `AC-draft-4b6ca5-3` | `tests/registries/test_adoption_withheld.py` | 9 |
| `AC-draft-4b6ca5-7` | `tests/registries/test_entries_reform.py` | 7 |
| `AC-draft-4b6ca5-8` | `tests/registries/test_allocator_row_key.py` | 6 |
| `AC-draft-4b6ca5-9` | `tests/registries/test_converge_row_cost.py` | 13 |

## The red run

On the unchanged code (`src/` equal to `main` at `0e2b496949f6`), 2026-12-23, `-n 2`, load average 20 to 50: **98 tests, 82 fail, 16 pass.**
The three files changed for the settled contract (`c32f50d4`) ran again in a clone without the builder's work: 36 fail, 4 pass. The
other figures are those of the first run.

- **The key: 63 of 63 fail**, nearly all of them at the fixture's `tessr init`: `E-CONFIG-SCHEMA … unknown key numbers_from`, and
  `rows.key … expected a string matching ^(id|text)$, found "number"`. No assertion after that point has met a real answer. The git
  part of the files for criteria 4, 5 and 6 ran apart, `tessr` stubbed: the same place conflicts, two places merge into two rows 1505.
- **The repairs: 19 of 35 fail**, each at its own fact: `E-ADOPT-DUPLICATE` for the whole file; `COIN-1 "Beta" … other-kind`; exit 0 for the two columns exchanged;
  `COIN-3` granted for a second Ether, and in run 0 of the 20; `found []` in the place of `E-ENTRY-SHARED`; `init` and `adopt --plan`
  silent after 10 s, for rows and for files; `200 versions of the file parsed`.
- **16 guards pass before and after**, since the contract says "unchanged", "as today", or a hasty repair would break them:
  a repeated id at the creation; a lower heading; numbers that agree; the one row that differs; the columns that agree, and the renamed header (2); the adoption that names `COIN-2`; the draft
  granted meanwhile; `check` on a great number (2); the skipped line (3); 1,500 rows; a row that went; the transcript.
  `tests/fixtures/rows_unchanged/transcript.json` was written by that same code (`TESSR_WRITE_TRANSCRIPT=1`); never write it again.

## Faults that each test must catch, for the judge

| Fault to plant | Caught in |
|---|---|
| `int()` or `str.isdigit()` reads the cell (`+5`, `1_000`, `²`); a zero, a word or an empty name becomes an Entry | `test_rows_stated.py` |
| One bad cell or one pair withholds the whole table at `init`; the numbers follow the order of the file | the same |
| `init` counts up to 2,147,483,647, for rows or for files | the same, and `test_converge_row_cost.py` |
| The mint reaches the Ledger, or writes a row, before it is refused | `test_rows_stated.py` |
| A landed row is silent on the Default branch, or red on another branch | `test_check_stated_landing.py` |
| A change of `path`, `column`, `key` or `title_column` drops an unrecorded row; two rows with one number, the first is granted; a contested number holds back 1506 | the same |
| "Held" is read from the Ledger alone, so the second passes between the landing and its recording | `test_check_stated_taken.py` |
| "Held" is read from the tip alone, so a retired number is free | `test_check_stated_over_time.py` |
| "Adds" is judged against the tip and not the merge base: a branch older than a deletion turns red | the same |
| The same row is compared by its bytes, or by its name alone (`padded`, `symbol`); numbers compared as text (`01505`, `**1505**`) | `test_check_stated_taken.py` |
| The union line stays from a former key; the `next:` offers `tessr relink` | the same |
| A retired number passes for another row, or for Ether with another Symbol; Ether as it was is refused, or its landing makes the Entry active with no restore | `test_check_stated_over_time.py` |
| An edit of the Symbol gives a notice; an exchange of names gives one notice, or a notice on the Default branch | the same |
| A withheld pair is adopted once (first wins), or stays `E-ENTRY-UNREGISTERED`; a repeated id at the creation is withheld too | `test_adoption_withheld.py` |
| A changed form, of the key or of the column, binds by the number that the cell states; every changed form is refused, a sound one too; `sync` records the other row | `test_entries_reform.py` |
| The row key is looked up before the fetch, or outside the push's retry: two mints at once both succeed | `test_allocator_row_key.py` |
| `check` keeps silent on two ids, or its `next:` retires the older one; a retired row blocks its key for ever | the same |
| Every version is parsed; or none is, and a row that went reads as pending | `test_converge_row_cost.py` |
| Any byte of an answer changes for who has none of these cases | the same, by its transcript |

## What the first contract did not let me test

Seven points, each settled in `row-number-answers.md`, "Answers to the tester"; the tests follow that text. What was run for them on
the code of `main`:

- **The restore** of a row that has not landed: `error[E-RESTORE-UNBOUND]: COIN-2: origin/main holds no document of COIN-2 at  or …`,
  exit 1. So a lost row now lands first, as a Tombstone, and the restore follows.
- **`rows.column` changed** under `key = "id"`, between two columns that hold the ids exchanged: `✓ 0 findings`, and `COIN-1` goes from Alpha to
  Beta, `bound`.
- **A draft whose row was granted meanwhile**: `E-DRAFT-FINDINGS`, then `E-DRAFT-CONFLICT` by `tessr check` after a fetch.

Not tested, since the record states them as limits: a commit that changes the declared column and removes the former one, and a
changed column pushed past its red check, once another commit is the tip.

**The marks.** Each test states its criterion by a `# refs:` line, as `tests/system/test_criteria_coverage.py` asks, and that test refuses a
criterion that is tested and still marked "Decided, not built". So
`test_no_criterion_marked_not_built_has_a_test` is red now, for these eight, until the builder of each removes its mark.
