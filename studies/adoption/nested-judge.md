Verdict: accepted with reserves

Judged at `defe5f74`, against `origin/main` at `be154a71`. While I worked, the clone moved to `b5347a15` (not by me): tests only,
eleven lines `# refs: AC-draft-d3bced-1` and one stronger assertion. I read that diff; src and texts are the same bytes.
At `b5347a15` the 31 cases pass (113 s).
The code does what it says, and I could not refute it. Reserve 1 should be fixed before landing: it is one clause in two texts. The others may wait.
## Reserves
1. **Two texts are false for the case the builder left open.** `ADR-5.2`: "A path that only an outer Registry's `include` lists stays
   the outer's". Guide chapter 15, section 4: "unless only an outer one lists it in `include`". Where the inner template names the file
   (or the inner one is `"all"`), only the outer one lists it, and the build gives it to the inner one. The criterion has the right
   condition ("whose name the template of `inner` does not name"). Proposed: "A path that is a candidate of an outer Registry alone,
   by its `include`, stays the outer's"; guide: "unless it is a candidate of an outer one alone, which lists it in `include`".
2. **One file can hold two numbers** (section 5). It is older than this change, and this change neither makes nor closes it. It needs a
   defect of its own: `ADR-5.2` refuses containment under `"all"` for exactly this reason. My recommendation: the configuration refuses
   an `include` path that an inner registry holds as a candidate, by a rule beside S21.
3. **`tessr adopt <inner folder>` does not take a file that the outer one includes there**, though `check` refuses that file. On main it
   did when the outer key came first (and then missed the inner files). The file's path and `tessr adopt docs` both work. No wrong id.
   One sentence in the criterion would settle it.
4. **One part of the sort key has no test**: `not reg.at_root` can be removed and all 31 cases pass. It is needed for a one-letter
   folder: registries at `.` and at `a`, outer key first, `tessr adopt a`. Main says `nothing to adopt`, this build adopts `INNR-2`.
## 1. The defect's script
Main (`tessr` on `PATH`, build `3a7544fe983f`, and a build of `be154a71`): `E-ADOPT-OUTSIDE`, `next: to adopt it as DEC-2 …`, then
`nothing to adopt` for the folder. The repair: the plan and the adoption give `SPEC-2`, `check` has 0 findings, `mint --plan` says
`SPEC-3`, and the folder adopts its next file. The defect is gone.
## 2. The exhaustive driver
- **In process**: 13,500 valid configurations (five layouts of two or three folders, one at the root; every order of the keys; four
  templates; `"named"` and `"all"`; five `include`, three `exclude`; a table in a folder), 83 paths each. `owning_registry` against the
  registries of which the path is a candidate:

| | main | repair |
|---|---|---|
| one candidate registry, another one answered | 56,837 | 0 |
| no candidate, the answer is not the innermost | 218,674 | 0 |
| the answer depends on the key order | 271,460 | 0 |
| two candidate registries (section 5) | 1,158 | 1,158, the innermost answered |

- **By the command line**: 8 layouts, every order (20 repositories). For each file: `check`, `adopt --plan` by path and by folder,
  `adopt --provisional` then `brief`, the printed `next:` and the apply its plan names, `mint` in each registry, `check` again. All
  name one registry, all `next:` succeed, but for reserve 3 (4 lines, layout `include`). A row of the table and a file at the root included.
## 3. Planted faults, one at a time, in a copy (31 cases)
| Fault | Caught by |
|---|---|
| `min` for `max` | 25 cases |
| candidacy removed from the key; or ranked last (two faults) | `test_adr26_a_file_the_outer_registry_includes…`, both orders |
| length removed | `…adopted_there_by_its_path_and_by_its_folder`, folder and slash, outer first |
| root ranked innermost | `…a_registry_at_the_repository_root…`, folder, both orders |
| a registry's own folder not held | `…by_its_path_and_by_its_folder`, the outer guard and the sibling guard, among others |
| a table compared by its row, not its file | `…a_row_of_a_file_registry…`, row, both orders |
| `drafts.lined` as on main | `test_adr34_a_draft_line…`, outer first |
| `default=None` removed | not in this file; `test_entries.py::test_ac39_error_shape` catches it |
| `not reg.at_root` removed | **none here** (reserve 4) |
| folder compared without its `/` | none here: candidacy and length still give the right id; only a path that is no candidate changes |
A twelfth, `reg.is_file or` removed, is no fault: the in-process driver finds no answer changed (rule S8 keeps the table no candidate of the outer).
## 4. Who has no nested registries
This repository at `be154a71` with three new files, over a local bare remote (13 commands), and a small tree of one folder and one table
(11): `check --json`, `adopt --plan`, `status`, `mint --plan`, output and exit code. 23 of 24 are the same bytes. The one that differs is the
first `check --json` of the fresh clone, which had fetched (`"fetched":"run"`) for the build run first; run again on both, same bytes.
## 5. A file that the inner template names and the outer one includes
Registries at `docs` (`include = ["specs/2-s.md"]`) and `docs/specs`, both `{n}-{title}.md`. `tessr setup validate` accepts it.
- **Both builds**: `check` prints two findings for the file with one same `next:`; `init` numbers it in the inner registry alone.
- **Main**: the first key wins. Outer first, after `init`, the printed `next:` gives a second number: `INNR-2` and `OUTR-2` are both
  `bound` to the file, `check` has 0 findings. Inner first, `tessr adopt docs` does the same.
- **The repair**: by its path, always the inner one. The remaining finding's `next:` is then refused `E-ADOPT-KNOWN`, "nothing to adopt",
  so `check` stays red with no way out printed. `tessr adopt docs` gives the second number, in both orders, and `check` is green.
So yes, one file can take two numbers, before and after. The repair removes the path by which a printed `next:` alone did it.
## 6. The texts
Short, in reference form, names cased by the house rule, lines within 120, `tessr check` 0 findings. False only in reserve 1. The
draft criterion is testable: each clause names its fixture and its answer, and each has a test. "Its `next:`, run as printed, adopts" is loose: the
line ends in `--plan`, and the plan's own `next:` adopts; the file's other criteria say "followed by the apply its plan names".
**Must a test name it?** Yes: `ADR-1.2` calls a criterion that no test cites "forgotten: refused", and the citation is a line `# refs:` under
the header; the older form, the name `test_ac<n>_…`, needs a number a draft has not. The test that enforces it (`AC-509`) is not built, so
nothing was red. At `defe5f74` none cited it; `b5347a15` adds the lines, in the right form.
## 7. `test_git_processes_do_not_grow_with_section_findings`
Alone, ten times each, in turn, under a load of about 20: main fails 6 of 10, the branch 6 of 10. Of the 12 failures, 10 count
`rev-parse` 1 at one size and the full list of git calls at the other, in either direction; 2 differ by one `rev-parse` (main 7, branch 8).
Flaky on main in the same way, and not this change's.
Drivers and outputs: `/tmp/claude-0/s/749649225957/scratchpad/judge/nested/`. My engines are stopped; nothing changed in the clone.
