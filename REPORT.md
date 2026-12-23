# Repair of defects 1, 2 and 3 of the audit

Branch `claude/tessr-defects-repair-ud8fyk`, from `origin/main` at `eac7a81`, on 2026-12-23. One commit per defect.
The three defects are repaired: their eight tests fail on `origin/main` and pass here. No test was changed, and none
of the eight is wrong.

**First open risk.** The pull request comment and the check `drafts`, which the owner reads before approving, still
omit names. `ci/validator.py:655` (`grants`) reads the plan's `"grants"` alone, never the new `"bound"`. A head that
drafts names alone is announced as drafting nothing. I left `ci/` alone: it is the gate, which lands in a pull request
of its own, and it runs a pinned build (`TESSR_COMMIT`), which must move too.

## 1. The three defects

Line numbers are those of this branch; paths start at `src/tessr/`.

### Defect 1: `fix` rewrote a correct foreign citation (`3502872`)

- **Cause.** `verdict` asked the Moves file where the section had gone before it looked the section up. A section
  that takes the number of one that moved was then read as moved (ADR-33.2.4).
- **Lines.** `citations/scopes.py`: `section_move`, its call in `verdict`, `Foreign.nodes`, and the new
  `Foreign.title`.
- **Now.** A section that stands at the tip is verified. The Moves file is read only when it does not stand there.
- **The audit's note is not exact.** It says that the source is gone in AC-431's fixture. It still stands there, in a
  retired Entry. So one standing section is still read as moved: a retired Entry's own, under the title its line
  records, when that line gives it to another Entry.
- **Added with it.** A section that moved twice is followed to its last place. Without this, `fix` would stop at the
  middle number, which may now name another section.
- **Test turned green:**
  `test_a_foreign_section_that_stands_at_the_tip_is_verified_though_a_section_of_its_number_moved`.

### Defect 3: a citing file that is not UTF-8 (`e96a0ea`)

- **Cause.** `rewrite_spans` decoded each line strictly, after the number was pushed, file by file.
- **Lines.** `citations/citations.py`: `byte_offset` and `rewrite_spans`. `engine/service.py`: `_sync_layout` and
  `_granted_row`. `migrations/migrate.py`: `unified`.
- **Now.** The file is rewritten and its other bytes stay, those in a rewritten link's `#fragment` included. `sync`
  computes every rewrite before it grants a number.
- **Same cause elsewhere, repaired:** the diff that `fix`, `fix name` and their plans print, and the Ledger's record
  of a draft row.
- **Tests turned green:** `test_a_sync_rewrites_every_citation_of_its_grant_in_a_file_that_is_not_utf_8_too` and
  `test_fix_rewrites_a_padded_id_in_a_file_that_is_not_utf_8`.

### Defect 2: the plan left names out (`4eb85a7`)

- **Cause.** `_sync_plan` never computed the names. So the text, the JSON, the digest and the question "is there
  anything to write?" all missed them.
- **Lines.** `engine/service.py`: `_planned_names`, `_drafted_names`, `_drafted_successors`, `_sync_plan`, `sync` and
  `SYNC_WRITES`. `doors/cli.py`: `_bound_line` and `_sync_plan_text`.
- **Now.** The plan lists each name with the id it would get, under `"bound"`, the key an applied sync already used.
  The key is absent when there is no name, so the JSON of other plans is unchanged. The applied validation now lists
  the successors too.
- **Refusals come first.** A colliding name or a missing git identity is found before the first push. Until now,
  names were judged after the numbers had been pushed.
- **Guide.** UGD-3.4.1 and UGD-21.19.2 listed what a plan holds, so each gains the names. No recorded help text
  became false.
- **Tests turned green,** all in `registries/test_drafted_validation.py`:
  - `test_the_validation_s_plan_names_each_drafted_name_it_binds`
  - `test_a_digest_printed_before_a_name_was_drafted_is_refused_and_binds_nothing`
  - `test_the_plan_of_a_drafted_rename_says_the_validation_binds_its_successor`
  - `test_the_plan_of_a_sync_names_a_provisional_name_in_a_tree_that_does_not_draft`
  - `test_where_every_act_is_drafted_the_validation_binds_a_branch_that_drafted_names_alone`

## 2. What a reader of the plan now sees

`tessr draft stop --plan` in a throwaway repository, on a branch that drafted a decision, two names and a rename. The
three `would bind` lines are new:

```text
read from origin (not fetched): default branch main unchanged
  decisions  ledger unchanged
  lexicon    ledger unchanged
configuration: default branch at 877cb0226e50
would grant DEC-draft-67f6fa-1 -> DEC-6 docs/decisions/DEC-6.md
would bind "Hatch" to LEX-1
would bind "Portal", "Porch" to LEX-3
would bind "Attic" to LEX-4
would retire the name "Door", superseded by "Hatch"
endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after the landing
decisions: computed against ledger 117b0923172b18b76bceb8d5a582b3ea4a008817
drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" at .tessera/moves:1
digest ae83e83a781b7eeb
next: once its owner has reviewed the draft: tessr draft stop --digest ae83e83a781b7eeb
```

Applied by that digest, it printed `bound "Hatch" to LEX-1`, `bound "Portal", "Porch" to LEX-3` and
`bound "Attic" to LEX-4`.

## 3. Verified

| What | Command | Output |
|---|---|---|
| The eight tests on `origin/main`'s code | `pytest -k <the eight>` | `8 failed in 13.23s` |
| The three directories | `pytest -m "not slow" -n 8 tests/registries tests/citations tests/recovery` | `2 failed, 2994 passed, 5 skipped, 2 xfailed in 2500.54s` |
| The two failures on `origin/main`, same container | `pytest -k ac589 tests/registries/test_entries_history_keys.py` | `2 failed in 0.03s` |
| The same file on this branch, in a clone with full history | `pytest tests/registries/test_entries_history_keys.py` | `2 passed in 24.20s` |
| The two sync tests that skip under root, as `nobody` | `pytest tests/registries/test_drafts.py -k "a_write_that_fails or a_draft_line_whose_number"` | `2 passed, 34 deselected in 6.87s` |
| This repository, in a throwaway full clone | `tessr check` | `✓ 0 findings`, exit 0 |
| The linter | `ruff check src tests tools ci` (0.17.3) | `All checks passed!` |
| 17 test files of `engine`, `migrations`, `doors` and `system` that read a sync, a plan or the guide, in the full clone | `pytest -m "not slow" -n 6 <the 17 files>` | `470 passed in 353.13s` |
| The 12 tests marked `slow` of the three directories, one at a time | `pytest -m slow`, then the last one alone | 11 passed before my 10-minute limit stopped the run; then `1 passed in 64.97s` |

The run of the three directories was made on `493eda7`, the same code before two guide edits and one re-wrapped import
line.

**The failures left** are the two `test_ac589_…` tests. They read commit `feae07a`, which this session's shallow
clone does not hold (`fatal: ambiguous argument 'feae07a'`). The defect is the container's, not the branch's.

Also tried by hand, in throwaway repositories:

- `fix name` rewrote `Door` to `Portal` in a latin-1 file. A latin-1 draft file, and a link whose fragment is
  `#caf\xe9`, kept every other byte through `sync`.
- `byte_offset` agreed with the reader's decoding on 40,000 random lines of mixed bytes.
- A draft row of a File registry holding `caf\xe9`: `sync` granted `CHORE-2`, kept the byte, and `check` was green.
- A foreign section moved twice, two sections shifted together, and a shift in a retired Entry: `fix` ended on the
  right section and `check` was green.
- A drafted name with a duplicate row: `sync` refused `E-NAME-DUPLICATE` and no remote ref moved.
- With no Ledger yet, the plan said `would bind "Portal" to LEX-2` and the sync bound it to `LEX-2`.

## 4. Inferred, or left as it is

- **A folder that cannot be written is still found after the push.** AC-275 decides that: the numbers stay granted
  and the next sync resumes. I added no earlier check.
- **A race remains.** If another clone binds the same name between this clone's fetch and its push, the numbers may
  already be granted when the name is refused.
- **The diff of a file that is not UTF-8** shows U+FFFD for its odd bytes, so `git apply` would refuse the output of
  `fix --plan` for that file. `fix` itself writes the right bytes.
- **A citation whose number now names another section** stays verified, as ADR-33.2.4 says (the audit's question 2).
- **A neighbour seen, not repaired.** `_column_bytes` in `citations/knowledge.py:78` returns one byte too many just
  after a byte that is not UTF-8 (`caf\xe9 abc`, column 4: it gives 5, not 4). No record cited here covers it.

## 5. Not covered

- `fix renumber`, `registry move` and `registry migrate` on a file that is not UTF-8. They share the repaired
  function, but no trial of them reached the rewrite.
- The MCP server, the editor extension, Windows, macOS, and the tests outside the three directories and those 17 files.
- A merge with `heph/ledger-trust`. The changes in `engine/service.py` stay in the sync, its plan and the binding of
  names.
