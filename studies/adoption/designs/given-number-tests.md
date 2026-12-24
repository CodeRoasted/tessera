# `given-number`: the red tests

Written from the contract alone, before any code. *C5* is `AC-draft-a47165-5`. The fixture is `tests/support/given.py`. `tests/support/world.py`
gained one hunk: the harness admits `notice[given]` from `check` and the commit hook.

| File | Criteria |
|---|---|
| `tests/config/test_config_given.py` | C2 |
| `tests/registries/test_allocator_mint_given.py` | C3 |
| `tests/citations/test_check_given.py` | C4, C6, C9, C10, C16, C18 |
| `tests/citations/test_check_given_window.py` | C7, C8, C12, C17, the stated limits |
| `tests/registries/test_adoption_given.py` | C5, C15, C16 (the rebase merge) |
| `tests/registries/test_adoption_given_races.py` | the races: C5, C6, C7 |
| `tests/citations/test_scopes_given.py` | C11 |
| `tests/registries/test_converge_given.py` | C13 |
| `tests/registries/test_ledger_given_absent.py` | C14, against `tests/fixtures/given/` |

## The red run, on the unchanged code (2026-12-23)
`python -m pytest <the nine files> -p no:cacheprovider -q -n 2`: **125 failed, 2 passed**.
- 123 fail because the configuration is refused: `E-CONFIG-SCHEMA`, `numbers_from` is no key of this build.
- 2 fail because `setup declare` has no `--numbers-from` and `adopt` no `--landed` (`E-CLI-USAGE`).
- **The 2 that pass must pass**: C14's frozen transcript and trace, made from this build. They guard who does not use the key.

One missing key hides what each test asserts. So I ran them a second time over a Registry that counts, `counter_start = 1` in the place
of the key and `tessr adopt text` before each `tessr sync` (a pytest plugin kept in the scratchpad, `trials/given-number/tester/counting.py`).
Before three small repairs of the tests: 119 failed, 5 passed. Most failures were then at the test's own assertion, as `E-ENTRY-UNREGISTERED`
where the contract wants `E-ENTRY-TAKEN`, `✓ 0 findings` where it wants `E-ENTRY-UNRECORDED`, or a `next:` that is `tessr relink RFC-1
text/0001-uno.md` alone. Five stopped at a commit with no change, since the key they add or remove was not there. **What stands after a
test's first failing line has, for most of them, not run against any code that satisfies it**: a slip there would show only to the builder. The held
push of the races was tried with two of today's `tessr adopt`: the two did meet there, and the loser then exited 1, where C5 wants 0.

## The faults that the judge can plant
| Fault | Caught by |
|---|---|
| Read the tip alone, not the commits since the last recording | C17, `landing_hidden…[git-rm, exclude, …]` |
| Read each commit under the tip's configuration | C15, `read_under_its_own_configuration`; C17 |
| Let the history choose: the first landing, or the one document left, is the holder | races, `granted_to_neither`; C7, `landed_twice…[adopted]` |
| Record the last landing alone, or the files of the tip alone | C15, `a_day_with_no_recording`, `deleted_since` |
| Read the working tree or the branch in place of the Default branch | C15, `sync_from_another_branch` |
| A lost push is not tried again, or grants a second row | races, `meet_at_the_push` |
| Bind the recorded path before the path where the tip binds the document | C5, `new_file_at_the_old_path` |
| Judge a pull request by the Default branch's `exclude` | C5 `[excluded]`; C7 `[exclude]` |
| `next: tessr relink` alone for a number whose file is gone | C8, all; C6, `second_is_refused` |
| A pending row from before the key is given to the file that states it | C8, `pending_number` |
| A mint after the key is dropped, before what is due | C17, `drops_the_key` |
| `tessr sync` adopts a file of a Registry that counts | C15, `counting_registry_nobody_adopted` |
| Fetch for a number above the highest; a `git log` for who has no key | C4, `no_fetch`; C14 |
| Name the highest id in `E-CITE-UNKNOWN` | C10 |
| Take a number seen only between two commits of one push | C16, `left_between_two_commits` |
| Refuse a fork, or read its missing Ledger as a lost one | C13 |

`three_cases_the_contract_says_are_not_seen` fails once a build closes one of the three limits: the record must then change.

## What could not be tested, or not as written
1. **A host**: the remotes are local. No job writes any more, so the open question of a run's token went with it. C15 shows only that
   `tessr sync` pushes no branch and quotes a refusal.
2. **C3, "through the MCP door"**: that door only reads, and has no mint (`unknown tool mint`; UGD-6). Not tested.
3. **C3, "a mint that names both registries"**: `tessr mint` takes one Registry. The test shows only that a mint in the other one works.
4. **C12 against C18**: C12 refuses `text/4303-later.md` at a retired number, `E-ENTRY-TAKEN`. C18, and record 2.3, pass
   `text/4033-other.md` at a retired number with a notice. Both are tested as written. They differ in one thing: in C12 the document stands
   at another number. The record does not say that this decides.
5. **C5, C7 and C17, a branch that changes `exclude`**: today `check` judges a pull request by the Default branch's `exclude` until the
   change lands (seen: 0 findings, "takes effect once it lands"). The three criteria need the branch's own. The record does not say so.
6. **C13, "at the Registry"**: no location is given. The test asks that the message names `rfcs`.
7. **`tessr sync` with a contested number**: its exit code is not given. The tests read the Ledger alone.
8. **C17, "`git log` processes for this read"**: counted as the difference from the same history under a Registry that counts.
9. **The working tree of a clone that stands on `main`'s tip**: finding or notice, the table of record 2.3 can be read both ways. Not tested.
10. **Record 2.2** reads "never a Registry that counts", yet one that drops the key and counts must still be read (C17). C17 is tested.

## After the designer's answers (`c843d0af`)
Points 2 to 10 are settled in `given-number-answers.md`. Changed: another document at a retired number is `E-ENTRY-TAKEN` (4); C13 asserts the
location `rfcs` (6); a contested `tessr sync` exits 1, its `--plan` 0 (7). New: that document at the recorded path; the rest recorded first; the
commit tree against the working tree on `main` (9). A fault more: pass any file at a retired number with a notice (C18).

## After the owner's answer: no job (`0a8f1852`)
`--landed` and `--at` left the tests: three tests dropped, eight changed, three without their job cases, as `given-number-answers.md` lists.
New in C15: a day with no recording; a `tessr sync` from another branch with edited files. The counts above are of before.
**Not tested**: record 2.4 has the validations record a landing where every branch drafts; no criterion says it.
The 38 tests of *A*, *B* and *C* were run on the code without the design: 38 failed. Over a Registry that counts, 33 failed and 5 passed; one
failed in its fixture, now repaired (`tessr init` refuses where every branch drafts, so the policy lands after it).
