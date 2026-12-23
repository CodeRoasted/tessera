# Red tests for defects 1 to 12 of the decision-record audit

Tested `main` at `eac7a81` on 2026-12-23, against table 1 of `REPORT.md` on `claude/adr-25-38-audit-qqdw5p`.
Only tests were added; no product code changed.

**Result.** All twelve defects are reproduced and none is refuted. Each has at least one red test. Number 13 of the
same table has one too, because it sits beside number 12. In four places the record does not settle everything, and
the tests stop there: see the questions on numbers 1, 4, 6 and 8.

**Before you merge this branch:** its tests are red on purpose, so its CI fails until the repairs land.

How to read this report:

- Code paths start at `src/tessr/`, test paths at `tests/`. Line numbers are those of `eac7a81`.
- The lines to change come from reading the code. No repair was tried, so they and the difficulty are inferred.
- "Hand" means that I ran the audit's trial again in an empty throwaway repository with a local bare remote. "Test"
  means that the defect was reproduced through the new test alone.

## 1. One row per number

| # | Verdict | Record that decides | Test | Lines to change | Repair |
|---|---|---|---|---|---|
| 1 | Reproduced (hand, test) | ADR-33.2.4, ADR-33.2.6 | `citations/test_scopes_renames.py`: `test_a_foreign_section_that_stands_at_the_tip_is_verified_though_a_section_of_its_number_moved` | `citations/scopes.py:913`: `section_move` is asked before the section is looked up. Ask it only when the section is not found. | Medium to easy. Keep AC-431, where the source is gone. |
| 2 | Reproduced (hand, test) | ADR-34.2.9, ADR-34.2.11.4 | `registries/test_drafted_validation.py`: five tests, listed in section 2 | `engine/service.py:6270` (`_sync_plan`) holds neither drafted names nor drafted successors; `:5816` binds them; `:5923` reads the plan to decide that there is nothing to write. The text is printed in `doors/cli.py`. | Medium to hard: the plan, its digest, its text and its JSON all change. |
| 3 | Reproduced (hand, test) | ADR-26.2.7, ADR-26.2.24.2 | `registries/test_drafted_sync.py`: `test_a_sync_rewrites_every_citation_of_its_grant_in_a_file_that_is_not_utf_8_too`; `citations/test_citations_cite_policy.py`: `test_fix_rewrites_a_padded_id_in_a_file_that_is_not_utf_8` | `citations/citations.py:1406`: the strict decode in `rewrite_spans`. `engine/service.py:6503` writes file by file after the push, hence the half-written tree. | Easy for the decode. |
| 4 | Reproduced (hand, test) | ADR-26.2.18, AC-317 | `citations/test_check_conflict.py`: `test_a_conflict_that_opens_in_prose_is_refused_whatever_code_its_sides_hold` (4 cases); `test_a_merge_that_conflicts_on_the_line_opening_a_fence_is_refused_by_the_hook` | `documents/markdown.py:833` to `:880` and `citations/citations.py:560` to `:594`. There are two causes, given in section 3. | Medium |
| 5 | Reproduced (hand, test) | ADR-26.2.24.2, ADR-34.2.6, ADR-26.2.24.7 | `recovery/test_purge_undo.py`: `test_the_way_back_the_commit_hook_names_after_a_purge_runs_from_the_state_it_refuses`; `test_a_reset_refused_for_an_unlanded_declaration_repeats_its_include` | `registries/ledger.py:1168`, `engine/service.py:2030`, and `:10433`, which rebuilds the command without its options | Medium for the circle, easy for the lost `--include` |
| 6 | Reproduced (hand, test) | ADR-33.2.4 | `citations/test_scopes.py`: `test_a_scope_whose_table_was_added_again_is_unverified_until_it_is_fetched_from_its_url` | `citations/scopes.py:499`: the store is keyed by the scope's name. Keep the URL beside it. | Medium to easy |
| 7 | Reproduced (hand, test) | ADR-26.2.13 | `citations/test_check_untracked.py`: `test_check_exits_1_on_a_candidate_whose_adoption_the_commit_hook_is_refused` (4 cases) | `citations/check.py:4899` counts every unregistered file; `adoptable` at `:3902` | Medium |
| 8 | Reproduced (hand, test) | ADR-26.2.21, ADR-26.2.24.2 | `registries/test_adoption_first_configuration.py`: `test_the_line_a_declaration_with_an_untracked_document_prints_runs_and_lands_the_document` | The `next:` line of `setup declare` in `engine/service.py`, or the judgment of a declaration in `citations/check.py` | Medium, after your answer to question 1 |
| 9 | Reproduced (hand, test) | ADR-26.2.18 | `doors/test_cli_merge_hook.py`: `test_a_hook_of_tesseras_that_git_would_skip_is_made_executable_again` (`setup hooks`, `init`) | `engine/service.py:3442` (`hooks_install`) compares the bytes alone | Easy |
| 10 | Reproduced (test) | ADR-38.2.2 | `kb/test_merge.py`: `test_a_scope_a_citation_writes_naming_a_later_export_of_its_target_is_refused` | `kb/merge.py:321` tests the scope before `:332` narrows the target. Test the narrowed target. | Easy |
| 11 | Reproduced (test) | ADR-33.2.11 | `citations/test_scopes_names.py`: `test_a_word_a_foreign_name_only_begins_is_refused_once_the_scope_is_fetched` (2 cases) | `citations/naming.py:324` (`foreign_scan`) | Easy. AC-434 keeps `pub::Ledger-2` silent. |
| 12 | Reproduced (test, as an unprivileged user) | ADR-30.2.7 | `engine/test_kbservice_import.py`: `test_a_file_the_engine_cannot_read_is_left_out_and_named_and_the_others_are_served`. **It skips under root.** | `engine/kbservice.py:303` (`_import`) reads each file unguarded | Easy |
| 13 | Reproduced (test) | ADR-38.2.4, AC-581 | `engine/test_kbservice_merged.py`: `test_a_scoped_argument_is_refused_no_part_over_one_file_of_no_scope` (`brief`, `resolve`) | `engine/kbservice.py:152` joins a scope that is `None` | Easy |

## 2. Verified: each failure, quoted

Hand trials ran `tessr` from this checkout's `src`. The failures come from `python3 -m pytest -n 4` on the new tests.

**Number 1.** By hand, on a citation that was right as written: `tessr fix` rewrote `num::ADR-1.1` to `num::ADR-1.2`,
then `num::ADR-1.3`, then `num::ADR-1.4`. `tessr check` then printed `✓ 0 findings` on "Gamma", a section that the
author never cited. The test:

```text
AssertionError: fix rewrote a citation that resolves:
assert '...b::ADR-1.4.\n' == '...b::ADR-1.3.\n'
```

**Number 2.** By hand, the digest was `f53309915b45e713` before and after I drafted the name `Portal`. The validation
with the first digest then printed `bound "Portal" to TERM-2`. The five tests:

```text
test_the_validation_s_plan_names_each_drafted_name_it_binds
  AssertionError: the validation binds a name its plan does not list: ... nothing to sync
test_a_digest_printed_before_a_name_was_drafted_is_refused_and_binds_nothing
  AssertionError: a name the reviewed plan never held is bound:
test_the_plan_of_a_drafted_rename_says_the_validation_binds_its_successor
  AssertionError: no act of the plan binds the successor: {'above': [], 'acts': [], ...
test_the_plan_of_a_sync_names_a_provisional_name_in_a_tree_that_does_not_draft
  AssertionError: sync binds a name its plan does not list:
test_where_every_act_is_drafted_the_validation_binds_a_branch_that_drafted_names_alone
  AssertionError: drafting: nothing to validate; this repository drafts every act, as policy.draft says
```

**Number 3.** By hand, the remote held `Mint ADR-2` and `a.md` was rewritten, while `latin.md` and `z.md` were not.
`tessr sync` and `tessr fix` then failed at each run. The tests:

```text
exit 2: ... can't decode byte 0xe9 in position 3: invalid continuation byte.
  {'latin.md': b'caf\xe9: see DEC-draft-f1f1f1-1.\n'} != {'latin.md': b'caf\xe9: see DEC-6.\n'}
  {'z.md': b'See DEC-draft-f1f1f1-1.\n'} != {'z.md': b'See DEC-6.\n'}
fix: assert b'caf\xe9: see DEC-001.\n' == b'caf\xe9: see DEC-1.\n'
```

**Number 4.** By hand, `check`, the commit hook and `check --tree HEAD` were all green over the markers. The tests:

```text
AssertionError: each side opens a fence
  Right contains one more item: ('E-CHECK-CONFLICT', 'docs/notes.md:3:1')
AssertionError: the hook let the markers land: [main d1aaed6] Merge branch 'side'
```

The other three cases (one side opens a fence, each side is indented code, each side opens a comment) fail alike.

**Number 5.** By hand, the hook's `next:` names `tessr ledger reset notes --plan --include <commit>`. That command is
refused `E-MINT-REGISTRY`, and its own `next:` begins with the commit that the hook has just refused. The tests:

```text
AssertionError: the hook's next: is refused in the state it was printed in:
AssertionError: ... next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries"
  && git push origin main && tessr ledger reset decisions --plan        (--include is lost)
```

**Number 6.** By hand, I edited the URL in place. The old clone gave `✓ 0 findings` at the old repository's commit. A
fresh clone gave `E-CITE-UNKNOWN`, and so did the old one after `tessr system fetch`. The test removes the table, lands
that, then adds the table again with another URL:

```text
AssertionError: judged at the store of the repository the table no longer names: ... 'verdict': 'verified'
```

**Number 7.** By hand, both cases were green, then the commit was refused. An adoptable file was green and landed,
which is the control. The test:

```text
AssertionError: check passed a tree whose commit the hook refuses:
  ✓ 0 findings (2 untracked files checked)
  tessr: error[E-ADOPT-DUPLICATE]: docs/dec/DEC-7-p.md: two files carry the same number
```

The other candidate, a number already taken, fails alike with `E-ADOPT-NUMBER-TAKEN`.

**Number 8.** By hand and in the test, the printed line was run through `sh`:

```text
git add .tessera/registries.toml docs/notes && git commit -m "Declare Tessera registries" && ...
tessr: error[E-CHECK-LEDGER]: ... found docs/notes/a.md, a candidate of notes its initialisation does not adopt.
assert 1 == 0
```

**Number 9.** By hand, the three hooks stood at mode 644. `setup hooks` and `init` said `unchanged`, `status` said
nothing, and a commit that `check` refuses landed. The test:

```text
{'.git/hooks/pre-commit': '0o644'} != {'.git/hooks/pre-commit': '0o755'}
```

**Number 10.**

```text
AssertionError: bound to a part the written scope does not name: [('lib', 'verified', 'old'), ...
```

**Number 11.** After the fetch, the word is neither refused nor listed as unverified:

```text
AssertionError: ([], [], [])
  assert [] == [('E-CITE-UNK...ames.md:3:5')]
```

**Number 12.** Run as the user `nobody` in a throwaway clone, `status --json` exits 2 with `E-ENGINE-INTERNAL`
(`1 failed`). Under root the test skips, because root reads every file.

**Number 13.**

```text
exit 2: tessr: error[E-ENGINE-INTERNAL]: ... TypeError: sequence item 0: expected str instance, NoneType found.
```

## 3. Neighbours

Reproduced, and covered by a test above:

- **Number 2, outside drafting:** a provisional name in a tree that does not draft. `sync --plan` says `nothing to
  sync`, then `sync` prints `bound "Porch" to TERM-2`.
- **Number 2, a drafted rename:** the plan says that the act is "written by no validation", yet the validation pushes
  `Bind "Portal" to TERM-1`. Its JSON answer has `"bound": []`.
- **Number 2, `policy.draft = "all"`:** with names alone, `draft stop` binds nothing, and `check --tree HEAD` then
  refuses the name.
- **Number 3, another command:** `fix` on a padded id.
- **Number 4, a second cause:** `parse` blanks the marker lines, so two indented sides join into one code block that is
  then skipped. Closing the fence early will not repair this one.
- **Number 5, another option:** any reset refused for a declaration that has not landed drops `--include`.

Reproduced, with no test:

- **Number 3, another command:** `tessr fix name Gate Portal` over a latin-1 file ends in the same `UnicodeDecodeError`,
  exit 2, and rewrites none of the three files. It comes from the same line of code.
- **Number 4:** a fence closed inside the conflict, and a conflict inside front matter, are green (question 3).
- **Number 5:** `tessr ledger reset notes --floor 7 --plan` is refused with a `next:` that drops `--floor 7`. The
  repair at `engine/service.py:10433` should carry every option.
- **Number 7, the other way round:** with `policy.adopt_on_commit`, an unnumbered file that cites the id it is about to
  receive is refused by `check` (`E-CITE-UNKNOWN`), yet the hook adopts it and the commit lands (question 7).
- **Number 9:** a hook of the user's own at mode 644 that runs the gate is reported `unchanged` (question 4).

Tried, and sound:

- **Number 4:** plain paragraphs, a list, a code span and a complete fence on each side are refused as they should be.
- **Number 12:** over an unreadable file, `kb merge`, `kb verify` and `kb import` each answer a clean `E-KB-MEMBER`,
  exit 1. Only the engine's import of the folder fails.

## 4. Questions for the owner

1. **Number 8: which of the two yields?** ADR-26.2.21, ADR-26.2.24.2 and AC-299 want the printed commit to hold the
   document and to run. AC-135 demands `E-CHECK-LEDGER` for that same commit. My test follows the record: the line runs
   and the document lands. If AC-135 stands, the test must change.
2. **Number 1: what of a citation whose number now names another section?** After the shift, `num::ADR-1.1` still
   resolves, to the new "Preface", and is `verified`. By ADR-33.2.4 that is right, and the reader is silently led
   elsewhere. My test asserts only that a citation already correct is left alone.
3. **Number 4: how far does the exemption for code go?** The record exempts a conflict shown in a code block. I read it
   as one whose three markers all stand in a block opened before the conflict. Is a conflict in front matter refused?
4. **Number 9: a hook that Tessera did not write, at mode 644.** Should `setup hooks` or `status` say that git skips it?
5. **Number 6: a URL edited in place.** The record says "not since its table was added", which does not name an edit. My
   test removes the table and adds it again. Is an edited URL a new table?
6. **Number 3: rewrite or refuse?** The plan lists the citation in the file that is not UTF-8 as one it would rewrite,
   so my test expects the rewrite. Would you rather refuse before the number is spent?
7. **Number 7: a candidate that cites its own future id.** Should `check` pass it, since the commit does?
8. **Number 10: a citation whose target is ambiguous.** Is it also refused when its scope names one of two parts of the
   same repository? The letter of ADR-38.2.2 says so; I did not try it.
9. **Number 12: which code does an unreadable file get in `refused`?** The record gives none, so my test asserts only
   that the file is named.

## 5. Checks on this branch

Verified, with the output:

- The 20 new tests alone: `28 failed, 1 skipped in 55.88s`. The one skipped is number 12's, under root.
- Every other test of the 14 files touched, with `system/test_layout.py` and `system/test_criteria_coverage.py`:
  `459 passed in 738.12s (0:12:18)`.
- `python3 -m ruff check src tests tools ci`, version 0.17.3: `All checks passed!`
- `tessr check --tree staged` on these tests and this report, in a throwaway clone with a local bare remote:
  `✓ 0 findings`.

The full suite was not run.

## 6. Not covered

- I read the sections cited above and the later entries that amend them. I did not read ADR-26, ADR-30, ADR-34 and
  ADR-38 whole, so an amendment elsewhere in them may have escaped me.
- Numbers 10, 11 and 13 were run through their tests alone, and number 12 through its test and the probes of section 3.
- Number 3: I did not get a valid trial of `fix renumber` or `registry move` on a file that is not UTF-8.
- Number 6 was not tried for the names or the shared knowledge bases of a scope.
- The MCP server, the editor extension, Windows and macOS were not tried. Everything ran on Linux with git 2.43.0 and
  Python 3.13.18.
- The rest of table 1, section 2 of the audit and its findings held back were left alone.
