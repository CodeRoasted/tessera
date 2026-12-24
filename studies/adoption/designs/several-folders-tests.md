# The tests of several folders, before the build

Written from the contract alone, at `fb0d7c4c`. Shared fixtures: `tests/support/folders.py`. A test states its criterion by a
`# refs:` line. Below, "12" is `AC-draft-7a1c9d-12`.

| Criterion | File | Tests |
|---|---|---|
| 2 | `tests/config/test_template_any_folder.py` | 4 |
| 3, 4, 10, 14 | `tests/registries/test_adoption_several_folders.py` | 13 |
| 5 | `tests/registries/test_allocator_folder.py` | 8 |
| 6 | `tests/registries/test_drafts_folder.py` | 7, one a guard |
| 7 | `tests/registries/test_entries_folder.py` | 6 |
| 8 | `tests/config/test_config_shared_storage.py` | 5 |
| 9, 14, 12 (the plan) | `tests/migrations/test_move_widening.py` | 4 |
| 11 | `tests/engine/test_service_folders_cost.py` | 4, three of them guards |
| 12 | `tests/registries/test_converge_reach.py` | 7 |
| 13 | `tests/registries/test_adoption_shared_storage.py` | 9 |
| **15, waiting** | `tests/registries/test_entries_second_document.py` | 4 |

**15 waits for the repair of defect 1.** Its tests cite it in words, by no refs line, so that its mark can stay. They stay red
after the mark `**/` is built, and the builder is not judged on them.

## The red run

`pytest <the eleven files> -p no:cacheprovider -q -n 2`, unchanged code, 4 cores at load 30 to 50: **67 failed, 4 passed in 483 s**.

| Failures | What the build says today |
|---|---|
| 53 | `E-CONFIG-SCHEMA … not an acceptable file-name template (T5: … the component "**" holds *, …)` |
| 13 | `E-CONFIG-SEMANTIC … storage paths overlap`, rule S3: two equal storage paths, or no shared path shown |
| 1 | `E-ADOPT-OUTSIDE: docs/sub/2-s.md … next: to adopt it as AA-2`: the nested file given to the outer Registry (D3) |

The 4 green are guards for who does not use the mark, and must stay green: the recorded bytes (12 commands), the recorded git
processes (4 commands), the record's own sanity, a draft without the mark. The record is main's `src/` at `0e2b4969`; three
runs gave the same bytes and counts.

**Most reds stop at the fixture**, so what follows it has not run on a marked template. To find faults of the tests themselves,
the files of 3, 4, 7 and 15 ran on a scratch copy with the folders and the mark taken out: 15 of 23 passed, and the 8 failures
came from what the copy lacks, the folders or rule S3 (7), and from defect 1 (1): `tessr relink KEP-7` offered by the commit hook for the other document. The
two tests of 15 after the merge passed there: on main the merged tree does not show that defect in this fixture. The fixture of the
picture (7) tells the two readings apart: with `{title}/{n}.md` it is refused `E-CHECK-RELOCATE`. 5, 6, 9, 12 have had no such run.


## The faults that each test must catch

| | Plant this in the build | Caught by |
|---|---|---|
| 2 | the mark takes one folder and not any; it does not take the storage path itself; `x-8-b` read as 8; `a/**/` accepted | `test_template_any_folder` |
| 3 | the folder left out of the Locator; deleted numbers read at the storage path alone; the old `next:` of `E-MINT-NUMBERING` | the first three adoption tests |
| 4 | the duplicate looked for within one folder; `check` keyed by file name; the merge order decides who holds 7 | the three of 4 |
| 5 | `--in` read from the root and not the current directory; `new folder` never said, or always; letter case compared on the last component alone; `exclude` tested before the race and not after | `test_allocator_folder` |
| 6 | a moved draft granted where it was minted; a draft one folder down forgotten; the grant made before `exclude` is read | `test_drafts_folder` |
| 7 | an Entry's own directory read from the `/` of the Locator: the picture of `sig-b` is then said to come from `sig-a`; a move followed into another Registry's names | the last two of `test_entries_folder` |
| 8 | S3 on the first component alone; letter case ignored; `include` or `exclude` read wrongly; a path shown that one side does not hold | the five of 8 |
| 9 | `git mv` planned for files already named; `exclude` left as it was; the `citations` lists rewritten | `test_move_widening` |
| 10 | the folders listed once, at the creation of the Ledger | the folder that appears later |
| 11 | one git process for each folder; any changed byte without the mark | the two counts, the recorded bytes |
| 12 | the reach read by `mint` alone; read at each mint; recorded in the clone and not in the Ledger; 5 adopted by the read; the Entry at 3 replaced by the deleted file | `test_converge_reach` |
| 13 | the first key in order takes a path; the name notice given to another's file; a draft read as `{title}-{n}` | `test_adoption_shared_storage` |
| 14 | a rendering at the storage path | the renames of `test_adoption_several_folders` |
| 15 | `relink` offered for another document; `relink` offered to nobody | `test_entries_second_document` |

## What the contract does not let a test say

1. **2, third bullet.** "`keps/sig-a/0752-e/README.md` and `…/0000-f/README.md` are refused `E-FORM-NAME`, as they are without
   folders". Without folders they are not, on main: with `{n}-{title}/README.md`, `check` prints `✓ 0 findings`, and `adopt` answers
   `E-ADOPT-OUTSIDE` (a `README.md` that the template does not number is never an Entry). `setup detect` alone says `E-FORM-NAME`,
   for 0752. Tested: with that template neither becomes an Entry; with `**/{n}-{title}.md`, both are `E-FORM-NAME`.
2. **5, last bullet, against 11.** Without a `[global]` table, main answers `--in` with `E-MINT-REGISTRY`, not `E-CLI-USAGE`. To
   follow 5 there changes a byte for who does not use the mark. Tested with a `[global]` table, where both agree. The recorded
   bytes leave `--in` out.
3. **8, "each by its own rule's name".** No output of `setup validate` names a rule. Read in the process, from the defect's `rule`.
4. **14, the first bullet.** Its two refusals cannot come from the template of the fixture: `E-FORM-NAME` for a stated prefix is
   not given under `…/README.md`, and `E-ADOPT-NAME-NUMBER` needs `candidates = "all"`. Tested under `**/{n}-{title}.md`.
5. **8, the search.** The bound of length holds for the 200 pairs drawn, but the test needs none: it merges strings that leave
   both templates in one state. Drawn freely, 88 % of the pairs share nothing, so the generator keeps 140 of those and 60 others.
6. **12, a limit.** The clone that has not fetched the widening has no test: the record states it as a limit, not a behaviour.
7. **The gate `test_criteria_coverage.py`** refuses a test that states a criterion still marked `Decided, not built`. It is red
   for 2 to 14 until the builder removes those marks.
