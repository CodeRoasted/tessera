# Red tests for defects 1 to 12 of the decision-record audit

Tested `main` at `eac7a81` on 2026-12-23, against table 1 of `REPORT.md` on `claude/adr-25-38-audit-qqdw5p`.
Only tests were added; no product code changed.

**Result.** All twelve defects are reproduced and none is refuted. Each has at least one red test. Number 13 of the
same table has one too, because it sits beside number 12. The nine points left open at first are now decided, each by
the simplest rule that keeps the contract's promise: see section 4. No repair waits for an answer. The repair of
number 8 must land with an amendment of AC-135, whose text section 4 gives.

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
| 4 | Reproduced (hand, test) | ADR-26.2.18, AC-317 | `citations/test_check_conflict.py`: `test_a_conflict_that_opens_in_prose_is_refused_whatever_code_its_sides_hold` (4 cases); `test_a_conflict_that_closes_the_fence_it_opens_in_is_refused`; `test_a_merge_that_conflicts_on_the_line_opening_a_fence_is_refused_by_the_hook` | `documents/markdown.py:833` to `:880` and `citations/citations.py:560` to `:594`. There are two causes, given in section 3. | Medium |
| 5 | Reproduced (hand, test) | ADR-26.2.24.2, ADR-34.2.6, ADR-26.2.24.7 | `recovery/test_purge_undo.py`: `test_the_way_back_the_commit_hook_names_after_a_purge_runs_from_the_state_it_refuses`; `test_a_reset_refused_for_an_unlanded_declaration_repeats_its_include` | `registries/ledger.py:1168`, `engine/service.py:2030`, and `:10433`, which rebuilds the command without its options | Medium for the circle, easy for the lost `--include` |
| 6 | Reproduced (hand, test) | ADR-33.2.4 | `citations/test_scopes.py`: `test_a_scope_that_names_another_repository_is_unverified_until_it_is_fetched_from_its_url` (2 cases) | `citations/scopes.py:499`: the store is keyed by the scope's name. Keep the URL beside it. | Medium to easy |
| 7 | Reproduced (hand, test) | ADR-26.2.13 | `citations/test_check_untracked.py`: `test_check_exits_1_on_a_candidate_whose_adoption_the_commit_hook_is_refused` (4 cases) | `citations/check.py:4899` counts every unregistered file; `adoptable` at `:3902` | Medium |
| 8 | Reproduced (hand, test) | ADR-26.2.21, ADR-26.2.24.2 | `registries/test_adoption_first_configuration.py`: `test_the_line_a_declaration_with_an_untracked_document_prints_runs_and_lands_the_document` | The judgment of a declaration in `citations/check.py`, where its initialisation leaves an unnumbered document undecided. The printed line stays. | Medium, with AC-135 and its two tests (section 4) |
| 9 | Reproduced (hand, test) | ADR-26.2.18 | `doors/test_cli_merge_hook.py`: `test_a_hook_of_tesseras_that_git_would_skip_is_made_executable_again` (`setup hooks`, `init`); `test_a_hook_of_the_users_that_git_would_skip_is_kept_as_it_is_and_named` | `engine/service.py:3442` (`hooks_install`) reads the bytes alone, for its own hook and for the user's | Easy |
| 10 | Reproduced (test) | ADR-38.2.2 | `kb/test_merge.py`: `test_a_scope_a_citation_writes_naming_a_later_export_of_its_target_is_refused`; `test_a_scope_a_citation_writes_naming_one_of_two_parts_it_binds_to_neither_of_is_refused` | `kb/merge.py:321` tests the scope before `:332` narrows the target. Test the narrowed target. | Easy |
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
fresh clone gave `E-CITE-UNKNOWN`, and so did the old one after `tessr system fetch`. The test does it both ways, by
an edit in place and by a table removed, landed and added again:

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

The user's own hook at mode 644, which starts with the gate, is answered as if it ran:

```text
stdout: unchanged .git/hooks/pre-commit
```

**Number 10.** The later export under the cited scope, then two parts that the Citation binds to neither of:

```text
AssertionError: the written scope names a part that is no target: [('lib', 'ambiguous', None), ...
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

Reproduced and covered since the decisions of section 4:

- **Number 4:** a conflict that closes the fence it opens in is green.
- **Number 6:** a URL edited in place behaves as a table added again.
- **Number 9:** a hook of the user's own at mode 644 that starts with the gate is reported `unchanged`.
- **Number 10:** a scope that names one of two parts, neither of them at the cited commit, is accepted.

Reproduced, with no test:

- **Number 3, another command:** `tessr fix name Gate Portal` over a latin-1 file ends in the same `UnicodeDecodeError`,
  exit 2, and rewrites none of the three files. It comes from the same line of code.
- **Number 5:** `tessr ledger reset notes --floor 7 --plan` is refused with a `next:` that drops `--floor 7`. The
  repair at `engine/service.py:10433` should carry every option.
- **Number 7, the other way round:** with `policy.adopt_on_commit`, an unnumbered file that cites the id it is about to
  receive is refused by `check` (`E-CITE-UNKNOWN`), yet the hook adopts it and the commit lands. No repair is needed
  (section 4).

Tried, and sound:

- **Number 4, front matter:** a conflict inside it is refused as it should be. My first report said that it was green:
  that was wrong, because the probe had never written its file.
- **Number 4:** plain paragraphs, a list, a code span and a complete fence on each side are refused as they should be.
- **Number 12:** over an unreadable file, `kb merge`, `kb verify` and `kb import` each answer a clean `E-KB-MEMBER`,
  exit 1. Only the engine's import of the folder fails.

## 4. Decisions

You asked me to decide these. Each rule is the simplest one that keeps what the record already promises.

| Number | Rule | Why | Effect on the tests |
|---|---|---|---|
| 8 | **The commit that `setup declare` prints passes.** A declaration holds every unnumbered document of its registry as unregistered until it is adopted, whether the commit adds the document or the Default branch already holds it. | ADR-8.2 already says so of a first configuration, and AC-135 of a document that the Default branch holds. The commit that adds one is the only exception, and it breaks two promises: the printed line runs (ADR-26.2.24.2), and the commit holds what it adopts (ADR-26.2.21). | None. The test stands. |
| 1 | A foreign section number means what stands at the tip, even after a shift. | ADR-33.2.4 says it. The citing repository cannot know which section was meant. | None |
| 4 | A conflict is text only where one code block holds it whole, from its first marker to its last. | ADR-26.2.18 exempts "a conflict shown in a code block". | One test added |
| 9 | A hook that git skips does not run the gate. Tessera's own is made executable. The user's is left as it is and named by the notice. | ADR-26.2.18 never writes a hook of the user's, and `unchanged` says that the gate runs. | One test added |
| 6 | A store counts only for the URL it was fetched from. | A verdict is against the repository that the configuration names (ADR-33.2.4). | One case added |
| 3 | The Citation in a file that is not UTF-8 is rewritten, its other bytes kept. | `sync --plan` lists that rewrite, and ADR-26.2.7 rewrites every Citation of the grant. | None |
| 7 | `check` may refuse a candidate that cites its own future id. | ADR-26.2.13 promises that a green tree commits, not the reverse. The id is a guess until it is granted. | None |
| 10 | A written scope that names any part while the Citation has no target is refused. | The letter of ADR-38.2.2. The merge already refuses the other case with no target, a missing fingerprint. | One test added |
| 12 | An unreadable file is listed in `refused` with `E-KB-MEMBER`. | `kb merge`, `kb verify` and `kb import` give that code for the same file. | The code is now asserted |

**What number 8 changes in the contract.** I did not edit AC-135 or its tests, because a criterion and its proof change
together with the code. The repair must bring all three:

- In AC-135, the two clauses that refuse an added `docs/notes/draft.md`, and the one that refuses the unnumbered rows of
  `docs/chores.md`, give way to: "the same commit adding `docs/notes/draft.md`, a name the template does not number,
  exits 0, and the document is unregistered until `tessr adopt`; so are the unnumbered rows of a File registry that the
  commit declares". The floor, the duplicate and the prefix stay refused.
- In `citations/test_check.py`, the first two cases of
  `test_ac135_the_hook_refuses_a_declaration_its_initialisation_does_not_decide`, and the `draft.md` step of
  `test_ac135_a_declaration_over_unnumbered_documents_main_holds_lands_through_the_hook`, assert the old rule. **They
  are green today and will turn red with the repair.**

**The cost of number 8.** Between the landing and the adoption, `check --tree default` exits 2 and names the adoption.
That is already so when the Default branch held the document first, and the printed line goes on to the adoption's plan.

**Nothing is left for the owner alone.** Reverse any rule here and only the tests named in its row change.

## 5. Checks on this branch

Verified, with the output:

- The 23 new tests alone, after the decisions: `32 failed, 1 skipped in 56.44s`. The one skipped is number 12's, under
  root; run as `nobody` it fails with `E-ENGINE-INTERNAL`, exit 2.
- Every other test of the 14 files touched, with `system/test_layout.py` and `system/test_criteria_coverage.py`:
  `459 passed in 738.12s (0:12:18)`, before the decisions. After them, `citations/test_check_conflict.py`,
  `kb/test_merge.py`, `doors/test_cli_merge_hook.py` and the two system files were run whole again: only the new tests
  fail (`6 failed, 91 passed` and `5 failed, 71 passed`). In `citations/test_scopes.py` and
  `engine/test_kbservice_import.py`, only the new test changed.
- `python3 -m ruff check src tests tools ci`, version 0.17.3: `All checks passed!`
- `tessr check --tree staged` on these tests and this report, in a throwaway clone with a local bare remote:
  `✓ 0 findings`.

The full suite was not run.

## 6. Not covered

- I read the sections cited above and the later entries that amend them. I did not read ADR-26, ADR-30, ADR-34 and
  ADR-38 whole, so an amendment elsewhere in them may have escaped me.
- Numbers 10, 11 and 13 were run through their tests alone, and number 12 through its test and the probes of section 3.
- Number 3: I did not get a valid trial of `fix renumber` or `registry move` on a file that is not UTF-8.
- Number 8 was not tried through `setup declare` on a File registry.
- Number 6 was not tried for the names or the shared knowledge bases of a scope.
- The MCP server, the editor extension, Windows and macOS were not tried. Everything ran on Linux with git 2.43.0 and
  Python 3.13.18.
- The rest of table 1, section 2 of the audit and its findings held back were left alone.
