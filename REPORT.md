# Nine defects of `tessr`, their red tests, and the `next:` lines run as printed

Base: `origin/main` at `eac7a81`. No product file is changed. Every trial ran in a throwaway repository with a local
bare remote.

- All nine defects are reproduced, and each has a red test.
- Running the `next:` lines as printed found three more dead ends (A, B, C below), each with a red test.
- 18 general tests hold the lines I could reach, and pass today, in about 25 s run one after the other.
- The four questions of the first version of this report are decided in section 5. AC-445 is amended on this branch, one
  line. One question is left to the owner: how dead end C ends.

## 1. The nine defects

The tests are in `tests/doors/test_cli_next_forward.py`, except the first, in `tests/engine/test_kbservice_merged.py`.
"Prints" is what the command printed when I ran it.

| # | Reproduced by | Prints | What decides the right answer | Red test |
|---|---|---|---|---|
| 1 | `tessr find --every-registry ledger`, knowledge folder of two parts | `KeyError: 'ledger_digest'`; with `--json`, exit 0 and the hits | AC-574, AC-496 | `test_find_with_words_and_no_registry_prints_its_text_over_a_folder_of_two_parts` |
| 2 | `tessr ledger restore` of a retired entry, on a branch | `git add .tessera/moves && git commit -m "Restore …", then land that commit on main (merge or pull request)`; `sh`: `Syntax error: "(" unexpected`, exit 2 | AC-39, ADR-26.2.24.7 (row 20 of its table), and AC-445 as amended here (decision 1) | `test_a_restore_drafted_on_a_branch_prints_a_commit_its_reader_can_run` |
| 3 | `tessr explain E-DECLARE-PATH`, then `tessr setup declare . --key root --prefix RT --plan` | The first lists "the root of the working tree" among the refused paths; the second exits 0 | ADR-26.2.19, as amended by RUL-182.1 | `test_the_catalogue_does_not_refuse_the_root_a_declaration_accepts` |
| 4 | `tessr find decisions cache`, in the folder above the clone | `E-ROOT-WRITE`, `next: cd widget && tessr find decisions cache`; `tessr brief` is served there | ADR-37.2.3, AC-553 | `test_find_is_served_from_the_folder_above_its_clone` |
| 5 | `tessr brief "Read Model" --short` | `list: tessr brief Read Model --list cited-by`; run, `E-CLI-USAGE`: `Model is no operand of tessr brief` | ADR-26.2.24.2, AC-199, UGD-20.1 | `test_every_list_line_of_a_brief_of_a_name_of_two_words_runs` |
| 6 | `tessr mint adr "Use queues"`, project with no Global registry | `next: declare one: tessr setup declare docs/lexicon.md --global`; run, exit 0; the mint prints the same line again; run again, `E-DECLARE-TAKEN` | ADR-26.2.24.2 for the loop; AC-417 and ADR-32.2.12 fix the line itself (decision 2) | `test_a_mint_with_an_unknown_key_leaves_its_reader_a_route_that_ends` |
| 7 | `tessr setup declare docs/terms.md --global`, then `tessr mint lexicon Door` | "this project declares no global registry", with the same `next:` as 6; run, `E-DECLARE-TAKEN`, which names the same mint | AC-414, ADR-32.2.11 | `test_a_name_minted_before_its_global_registry_lands_is_bound_by_following_the_next_lines` |
| 8 | `tessr setup declare docs/specs --prefix SPEC`, then `tessr adopt docs/specs --plan` | `next: … tessr setup declare docs/specs --key specs --prefix SPECS`. For a file of the folder: "adopt a file of a declared registry, or declare the registry first" | AC-414, ADR-32.2.11, which names `adopt` | `test_a_folder_adopted_before_its_declaration_lands_is_not_declared_again` (folder and file) |
| 9 | `tessr mint decisions two words` | `E-CLI-USAGE`: `words is no operand of tessr mint`, `next: tessr mint --help` | ADR-26.2.24.7 (decision 3) | `test_a_title_of_two_words_left_unquoted_is_answered_with_the_command_quoted` |

For the repair:

- Defect 1 has two causes. Once `ledger_digest` is dealt with, the stamp line fails on `coordinate`, which is a string
  in a merged answer (`src/tessr/doors/cli.py:2509`).
- Defect 2 is not cured by `; then land that commit on main …`: AC-467's judge refuses a `then` clause that ends on
  words. `; land that commit on main …` passes.
- Defect 3 is also in the table of `docs/user-guide-depth/020-errors-by-code.md:62`.
- AC-39's static judge does not see defect 2, because the template starts with a value, `{commit}`, and is not read as
  a command.

## 2. More dead ends, found by running the lines

**A. A branch older than the configuration.** `main` holds `.tessera/registries.toml`; the branch, made before it
landed, does not. The route, each line run as printed:

1. `tessr check`: `E-CONFIG-SOURCE`, `next: … tessr init`
2. `tessr init`: `E-INIT-ASK`, `next: … tessr init --defaults`
3. `tessr init --defaults`: `E-INIT-EMPTY`, `next: tessr setup declare docs/dec --key dec --prefix DEC`
4. That declaration: `E-DECLARE-TAKEN`, which asks for another prefix, so for a second declaration of the same folder.

`status`, `mint`, `sync` and `brief` start the same route. Red test, on `check`, `brief` and `status`:
`test_a_branch_older_than_the_configuration_is_sent_to_merge_the_default_branch` (decision 4).

**B. A branch behind a relocation.** `main` moved a registry's folder; the branch is behind and holds a new document.
`tessr adopt docs/dec/n.md --plan` answers `E-ADOPT-CONFIG`, `next: land the commit that changes .tessera/registries.toml
on main …, then adopt again`. The branch made no such commit, so nothing can be landed, and the line repeats itself.
After `git merge origin/main`, `tessr check` exits 0. Red test:
`test_an_adoption_on_a_branch_behind_a_relocation_is_sent_to_merge_the_default_branch` (decision 4).

**C. A Global registry whose removal landed while its Entries are active.** `tessr init` answers `E-CONVERGE-REMOVED`:
`to remove lexicon instead, first end each active Entry on a branch that still declares it: tessr retire TERM-1 --force`.
On such a branch, that command is refused `E-RESOLVE-ADDRESS`, `next: name the entry by its id, <PREFIX>-<n>`, because
the prefix is looked up in the Default branch's configuration. The line's other route, restoring `[global]`, was not
run. Red test: `test_the_retirement_named_for_a_registry_removed_runs_on_a_branch_that_declares_it`.

Smaller, seen once each, no test:

- `tessr status n` on a declared, unlanded registry says to land it *without* `docs/n/a.md`; `tessr setup declare` says to
  land it *with* `docs/n`.
- With a storage path edited by hand and the files not moved, `tessr check` says `put docs/adr/DEC-1.md back`, a file
  that never stood there.
- `tessr brief DCE-1`, a slip for `DEC-1`, proposes declaring a registry.
- `tessr fix` that leaves a finding exits 1 with no `next:`; its text names `tessr check`.
- `tessr adopt` of a git-ignored file says to adopt a file of a declared registry, which it is.

## 3. The general tests

Three tests, 18 cases, in `tests/doors/test_cli_next_forward.py`. They pass today.

| Test | Holds | Cases |
|---|---|---|
| `test_the_next_line_of_a_command_that_writes_nothing_runs_as_printed` | The first command of the line exits 0 and does not send its reader back to itself | 24 commands, in one clone |
| `test_the_next_lines_of_a_refusal_reach_what_was_typed` | The lines, followed as printed, reach what was typed, none printed twice | 9 states |
| `test_the_last_next_line_of_a_command_that_passes_runs_as_printed` | Every command of the last line exits 0 | 8 acts |

## 4. What I checked

| Command | Result |
|---|---|
| `python -m pytest tests/doors/test_cli_next_forward.py -n 2 -q` | 14 failed, 18 passed in 53.63 s: defects 2 to 9 (9 cases, 8 having two) and dead ends A (3 cases), B and C |
| `python -m pytest tests/engine/test_kbservice_merged.py -k prints_its_text` | 1 failed, `KeyError: 'ledger_digest'` |
| `tests/doors/test_cli_next_paste.py`, `tests/system/test_layout.py`, `tests/system/test_criteria_coverage.py`, `tests/system/test_next_grammar.py` | 189 passed |
| `tests/recovery/test_restore.py`, `tests/registries/test_moves_small_lines.py`, after the change to AC-445 | 14 passed |
| The new file, in a scratch copy where I made trial repairs | 31 passed, 1 failed: C, which I did not try to repair |
| The test of defect 1, in the same scratch copy | Passed |
| `ruff check` 0.17.3 on both test files | All checks passed |
| `tessr check --tree staged`, in a throwaway clone holding these files | `✓ 0 findings` |

The trial repairs are rough and are not pushed. They only show that each red can turn green.

## 5. Decisions

All follow one rule: a `next:` line, run as printed where it says to run it, moves its reader forward. Where a record
already gives the words, the record's words stand.

1. **Defect 2: AC-445 changes.** It now quotes `git add .tessera/moves && git commit -m "Restore ADR-3"; land that commit
   on main (merge or pull request)`. That is the form row 20 of the table of 2026-11-30 in ADR-26.2.24.7 already rules
   for a landing of the Moves file on another branch. I had missed that row, and AC-445 was simply out of date. A line
   is run clause by clause, as AC-467 splits it: a clause that is a command is pasted, a clause in words is done by
   hand. AC-39 needs no change.
2. **Defect 6: the line of AC-417 stays.** The keys that exist are already in the message. The defect is only that the
   line comes back once it has been run: from then on the refusal says how to land the declaration (ADR-32.2.11), which
   also repairs defect 7.
3. **Defect 9: the `next:` is the corrected command**, `tessr mint decisions "two words"`. AC-268 lists the command lines
   it covers, and a `mint` with a word too many is not among them, so it does not change.
4. **Dead ends A and B: `git merge origin/main`** when the branch is only behind. AC-421 gives it to the commit hook for A,
   and `tessr check` already prints it for a branch behind a relocation. For B, the line keeps its landing route when the
   change is the branch's own.

**Left to the owner, dead end C.** When a removal has landed with Entries still active, may `tessr retire` run on a branch
that still declares the registry, though the Default branch does not? *Recommendation:* no. Keep the Default branch's
configuration as the one that says what exists, and give the line one route: restore the declaration and land it, retire
each Entry, land that, then remove the declaration. My test accepts either answer: it asks only that a command the line
names run where the line says.

## 6. The `next:` lines reached

I ran 419 cases, six of them discarded because the script followed them in the wrong folder (their states were run again
correctly). They gave 213 distinct pairs of code and line:

- 80 whose every command exits 0, and 5 `cd <clone> && …` lines run apart, exit 0 too
- 58 in words, with no command
- 34 with a value to choose, or whose later alternatives were not run
- 12 the script did not run
- 24 where a command was refused, each explained in its row

"Exit 0" says the line runs. It does not say that the typed command then passes: many lines correct a mistyped command,
or only read. The first column is the case number in my trials. A line starting `if …` offers alternatives, which the
script ran one after the other.

| Case | Typed | Code | `next:` | Result |
|---|---|---|---|---|
| a0 | `tessr mint adr "Use queues"` | E-MINT-REGISTRY | `declare the registry on the default branch, or use a declared key` | words, no command |
| a1 | `tessr mint DEC "Use queues"` | E-MINT-REGISTRY | `DEC is the prefix of registry decisions: tessr mint decisions "Use queues"` | exit 0 |
| a2 | `tessr mint decsions "Use queues"` | E-MINT-REGISTRY | `tessr mint decisions "Use queues"` | exit 0 |
| a3 | `tessr mint decisions two words` | E-CLI-USAGE | `tessr mint --help` | exit 0; **defect 9** |
| a4 | `tessr mint decisions ""` | E-MINT-TITLE | `pass a one-line title` | words, no command |
| a5 | `tessr mint decisions "x" --alias y` | E-CLI-USAGE | `mint into lexicon, or drop the option` | words, no command |
| a6 | `tessr mint lexicon "Ledger"` | E-NAME-TAKEN | `cite TERM-1 by its name, or declare another name` | words, no command |
| a8 | `tessr mint lexicon "Ledger (old)"` | E-NAME-SHAPE | `declare a form the grammar admits; no number was allocated` | words, no command |
| a9 | `tessr mint tasks "Second"` | (passes) | `tessr setup hooks` | exit 0 |
| a11 | `tessr brief DEC-99` | E-RESOLVE-UNKNOWN | `correct the address` | words, no command |
| a13 | `tessr brief DCE-1` | E-RESOLVE-ADDRESS | `declare the registry of DCE first, its key permanent and its prefix taken for good once its ledger exists: tessr setup declare <folder> --prefix DCE` | not run: a value to choose |
| a14 | `tessr brief "Read Modl"` | E-BRIEF-TERM | `tessr brief "Read Model"` | exit 0 |
| a16 | `tessr brief DEC-1.9` | E-RESOLVE-SECTION | `correct the address, reading the entry first: tessr brief DEC-1` | exit 0 |
| a17 | `tessr brief E-CITE-UNKNOWN` | E-BRIEF-TERM | `tessr explain E-CITE-UNKNOWN` | exit 0 |
| a18 | `tessr brief docs/dec/DEC-1.md` | E-BRIEF-TERM | `list the declared names: tessr status lexicon` | exit 0 |
| a22 | `tessr resolve "Read Model"` | E-RESOLVE-ADDRESS | `write the id as a declared prefix, a dash and a number without leading zero` | words, no command |
| a24 | `tessr retire DEC-1` | E-RETIRE-BOUND | `if DEC-1 is superseded: tessr retire DEC-1 --by <its successor>; if it is withdrawn for good: tessr retire DEC-1 --force` | not run: a value to choose |
| a25 | `tessr retire DEC-1 --reason gone` | E-RETIRE-BOUND | `if DEC-1 is superseded: tessr retire DEC-1 --by <its successor> --reason gone; if it is withdrawn for good: tessr retire DEC-1 --reason gone --force` | not run: a value to choose |
| a27 | `tessr retire DEC-99 --reason gone --force` | E-RETIRE-STATE | `name an allocated, active entry` | words, no command |
| a28 | `tessr retire DEC-1 --by DEC-99` | E-RETIRE-BY | `land the successor on the default branch first, or correct its address` | words, no command |
| a30 | `tessr retire --name "Read Model"` | (passes) | `write another active name of TERM-2 in place of "Read Model" as the name of its row at docs/lexicon.md:4` | words, no command |
| a31 | `tessr retire --name "Nope It"` | E-RETIRE-STATE | `name a bound name` | words, no command |
| a33 | `tessr retire --name "Read Model" --release` | E-RETIRE-RELEASE | `delete "Read Model" from its declaration at docs/lexicon.md:4:3, then release it, then commit` | words, no command |
| a35 | `tessr adopt docs/nope.md` | E-ADOPT-MISSING | `check the path, or create the file first` | words, no command |
| a36 | `tessr adopt README.md` | E-ADOPT-OUTSIDE | `adopt a file of a declared registry, or declare the registry first` | words, no command; on a file of an unlanded folder: **defect 8** |
| a37 | `tessr adopt docs/dec/DEC-1.md` | E-ADOPT-KNOWN | `nothing to adopt: the file is DEC-1 at its recorded path; if it is another document, rename it and adopt it there: git mv docs/dec/DEC-1.md <new name> && tessr adopt <new name> --plan` | not run: a value to choose |
| a38 | `tessr adopt` | E-CLI-USAGE | `name a candidate file or a storage directory` | words, no command |
| a39 | `tessr adopt docs/n --plan` | E-ADOPT-OUTSIDE | `declare the registry first, its key permanent and its prefix taken for good once its ledger exists: tessr setup declare docs/n --key n --prefix N` | exit 0; on a declared, unlanded folder: **defect 8** |
| a41 | `tessr adopt docs/dec --plan` | (passes) | `tessr adopt docs/dec` | exit 0 |
| a42 | `tessr check` | E-CITE-SECTION | `correct the address` | words, no command |
| a42 | `tessr check` | E-CITE-SECTION | `tessr adopt docs/dec/new.md --plan` | not run by the script |
| a44 | `tessr check` | E-CITE-SECTION | `tessr system fetch && tessr check --fetched` | not run by the script |
| a45 | `tessr check` | E-CITE-UNKNOWN | `correct the id` | words, no command |
| a45 | `tessr check` | E-CITE-UNKNOWN | `correct the address` | words, no command |
| a49 | `tessr check --tree staged` | E-CITE-UNKNOWN | `tessr system fetch && tessr check --tree staged --fetched` | **refused**: exit 1; the finding stands: it states it |
| a51 | `tessr check` | E-ENTRY-UNBOUND | `origin/main binds DEC-1 at docs/dec/DEC-1.md: git checkout origin/main -- docs/dec/DEC-1.md; to bind it to another file: tessr relink DEC-1 <its file>; to end it, drafted, if it is superseded: tessr retire DEC-…` | not run: a value to choose |
| a54 | `tessr check` | E-FORM-NAME | `rename the file to the template's rendering of its number, or declare a template that owns it` | words, no command |
| a54 | `tessr check` | E-FORM-NAME | `correct the address` | words, no command |
| a55 | `tessr check` | E-CITE-SECTION | `change one of the two rows so that every key is unique` | words, no command |
| a56 | `tessr check` | E-CITE-SECTION | `tessr adopt docs/tasks.md#TSK-2 --plan` | not run by the script |
| a58 | `tessr check --code E-NOPE` | E-CLI-USAGE | `see the code of each finding: tessr check` | **refused**: exit 1; the finding stands: it states it |
| b0 | `tessr setup declare docs/n` | E-DECLARE-PREFIX | `choose the key and the prefix, the key permanent and the prefix taken for good once the ledger exists: tessr setup declare docs/n --key n --prefix N` | exit 0 |
| b0 | `tessr setup declare docs/n` | E-DECLARE-KNOWN | `git add .tessera/registries.toml docs/n && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/n --plan; then, once adopted: tessr init` | exit 0 |
| b0 | `tessr setup declare docs/n` | E-DECLARE-KNOWN | `tessr status n` | exit 0 |
| b1 | `tessr setup declare docs/n --prefix NEW` | (passes) | `git add .tessera/registries.toml docs/n && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/n --plan; then, once adopted: tessr init` | exit 0 |
| b2 | `tessr setup declare docs/n --prefix DEC` | E-DECLARE-TAKEN | `choose another prefix, taken for good once its ledger exists: tessr setup declare docs/n --key n --prefix <PREFIX>` | not run: a value to choose |
| b5 | `tessr mint n "First"` | E-MINT-REGISTRY | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr mint n "First"` | exit 0 |
| b6 | `tessr status n` | (passes) | `land the declaration without docs/n/a.md, or with a name stating its number; then converge and adopt it: tessr setup converge && tessr adopt docs/n/a.md --plan` | **refused**: exit 1; the words step first (rename the file) |
| b7 | `tessr brief NEW-1` | E-CHECK-LEDGER | `land the declaration without docs/n/a.md, or with a name stating its number; then converge and adopt it: tessr setup converge && tessr adopt docs/n/a.md --plan` | **refused**: exit 1; the words step first (rename the file) |
| b8 | `tessr retire NEW-1 --reason x --force` | E-RESOLVE-ADDRESS | `name the entry by its id, <PREFIX>-<n>` | words, no command |
| b10 | `tessr mint n "First"` | E-MINT-REGISTRY | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries"; then land that commit on main (merge or pull request), and run it again: tessr mint n "First"` | **refused**: exit 1; the words step first (land); then it runs |
| b10 | `tessr mint n "First"` | E-MINT-REGISTRY | `land the commit of .tessera/registries.toml on main (merge or pull request), and run it again: tessr mint n "First"` | **refused**: exit 1; the words step first (land); then it runs |
| b11 | `tessr setup declare docs/n --prefix NEW` | (passes) | `git add .tessera/registries.toml docs/n && git commit -m "Declare Tessera registries"; then land that commit on main (merge or pull request), and adopt its documents: tessr adopt docs/n --plan; then, once adopt…` | **refused**: exit 1; the words step first (land); then it runs |
| b11 | `tessr setup declare docs/n --key n --prefix N` | E-DECLARE-KNOWN | `land the commit of .tessera/registries.toml on main (merge or pull request), and adopt its documents: tessr adopt docs/n --plan; then, once adopted: tessr init` | **refused**: exit 1; the words step first (land); then it runs |
| b12 | `tessr setup declare docs/dec --prefix X` | E-DECLARE-KNOWN | `tessr status decisions` | exit 0 |
| b13 | `tessr setup declare docs/nope --prefix X` | E-DECLARE-PATH | `name the folder that holds the documents or the one markdown document: tessr setup declare <path>` | not run: a value to choose |
| b16 | `tessr setup declare docs/other.md --global` | E-DECLARE-TAKEN | `declare a name in it: tessr mint lexicon <name>; to see it: tessr status` | not run: a value to choose |
| b17 | `tessr setup declare . --prefix RT` | (passes) | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt . --plan; then, once adopted: tessr init` | exit 0 |
| b18 | `tessr setup detect nope` | E-MINT-REGISTRY | `name a registry declared in .tessera/registries.toml` | words, no command |
| b19 | `tessr setup detect` | (passes) | `in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr fix renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix` | not run: a value to choose |
| b21 | `tessr setup validate --worktree` | E-CONFIG-SEMANTIC | `choose a different prefix for one of the two registries` | words, no command |
| b22 | `tessr setup validate --worktree` | E-CONFIG-SYNTAX | `fix the TOML syntax at that position` | words, no command |
| b23 | `tessr check` | E-CONFIG-SCHEMA | `remove zork from [allocator]` | words, no command |
| b24 | `tessr check` | E-ENTRY-UNBOUND | `to restore it: put docs/adr/DEC-1.md back; to bind it to another file: tessr relink DEC-1 <its file>; to end it, drafted, if it is superseded: tessr retire DEC-1 --by <its successor>; if it is withdrawn for goo…` | not run: a value to choose |
| b25 | `tessr check` | E-CITE-SECTION | `tessr fix` | not run by the script |
| b27 | `tessr setup agents` | (passes) | `git add AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md…` | not run by the script |
| b29 | `tessr setup horizon HEAD` | (passes) | `git add .tessera/registries.toml && git commit -m "Move the horizon to 993f1dc49cbb" && git push origin main` | exit 0 |
| b30 | `tessr setup horizon nope` | E-CLI-USAGE | `name a first-parent commit of the default branch: git log --first-parent --format=%H origin/main` | exit 0 |
| b31 | `tessr setup clear` | E-CLEAR-CONFIRM | `read the plan: tessr setup clear --plan; then confirm it with its digest: tessr setup clear --confirm p --digest <its digest>` | not run: a value to choose |
| b33 | `tessr init` | (passes) | `tessr setup agents` | exit 0 |
| b35 | `tessr init --preset decisions` | E-INIT-EXISTS | `to set up the configuration already there: tessr init; to change it: edit .tessera/registries.toml by hand` | exit 0 |
| b36 | `tessr find nope word` | E-FIND-REGISTRY | `name one registry: decisions (DEC), tasks (TSK), lexicon (TERM)` | words, no command |
| b40 | `tessr find decisions zzzz body` | (passes) | `no passage holds every word (zzzz 0, body 1); to keep a passage that holds one of them: tessr find decisions --any zzzz body` | exit 0 |
| b43 | `tessr find decisions --where "Status = x" body` | E-FIND-FIELD | `decisions declares no field, so a predicate reads state or superseded-by alone; to propose a shape from what its documents hold: tessr setup detect decisions --shape --plan` | exit 0 |
| b45 | `tessr relink DEC-1 docs/nope.md` | E-RELINK-STATE | `relink an entry whose file is gone, or that is pending; to see its state: tessr resolve DEC-1` | exit 0 |
| b50 | `tessr ledger restore DEC-1` | E-RESTORE-STATE | `nothing to restore; to read it: tessr resolve DEC-1` | exit 0 |
| b51 | `tessr ledger restore DEC-3 --plan` | (passes) | `to draft it: tessr ledger restore DEC-3; to restore it at once: tessr ledger restore DEC-3 --now --confirm decisions --digest 33e095b35b415025` | **refused**: exit 1; the first alternative already restored it |
| b52 | `tessr ledger restore DEC-3` | (passes) | `git add .tessera/moves && git commit -m "Restore DEC-3" && git push origin main` | exit 0 |
| b53 | `tessr ledger restore DEC-3` | (passes) | `git add .tessera/moves && git commit -m "Restore DEC-3", then land that commit on main (merge or pull request)` | **refused**: exit 2; **defect 2** |
| b54 | `tessr ledger restore DEC-3 --now` | E-RESTORE-CONFIRM | `read the plan: tessr ledger restore DEC-3 --plan; then confirm it with its digest: tessr ledger restore DEC-3 --now --confirm decisions --digest <its digest>` | not run: a value to choose |
| b55 | `tessr ledger restore DEC-99` | E-RESTORE-STATE | `nothing to restore; to list the numbers granted: tessr status decisions` | exit 0 |
| b56 | `tessr ledger restore DEC-3 --plan` | E-RESTORE-UNBOUND | `put its file back at its recorded path, land it and restore again: git checkout cbf895e8ca36^ -- docs/dec/DEC-3.md && git commit -m "Put back DEC-3 at docs/dec/DEC-3.md" && git push origin main && tessr ledger …` | exit 0 |
| b57 | `tessr ledger restore --name Ledger` | E-RESTORE-STATE | `nothing to restore; to read it: tessr brief "Ledger"` | exit 0 |
| b58 | `tessr ledger purge decisions` | E-PURGE-CONFIRM | `read the plan: tessr ledger purge decisions --plan; then confirm it with its digest: tessr ledger purge decisions --confirm decisions --digest <its digest>` | not run: a value to choose |
| b59 | `tessr ledger purge decisions --plan` | E-PURGE-DECLARED | `remove [registries.decisions] from the configuration on the default branch first, or reset it and keep it declared` | words, no command |
| b60 | `tessr ledger reset decisions` | E-RESET-CONFIRM | `read the plan: tessr ledger reset decisions --plan; then confirm it with its digest: tessr ledger reset decisions --confirm decisions --digest <its digest>` | not run: a value to choose |
| b61 | `tessr ledger reset decisions --plan` | (passes) | `nothing to do` | words, no command |
| c0 | `tessr draft start` | E-MOVES-DRAFTING | `to draft on a branch of your own: git switch -c <branch> && tessr draft start` | not run: a value to choose |
| c1 | `tessr draft start` | (passes) | `git add .tessera/moves .tessera/.gitattributes && git commit -m "Draft every act"` | exit 0 |
| c4 | `tessr draft stop --plan` | E-DRAFT-FINDINGS | `tessr check` | **refused**: exit 1; the check still has its finding: it states it |
| c8 | `tessr mint decisions "Drafted" --now` | E-CLI-USAGE | `write -- before an operand that starts with -; to list the options: tessr mint --help` | exit 0 |
| c10 | `tessr retire DEC-1 --reason gone --force --now` | E-DRAFT-SHARED | `tessr retire DEC-1 --reason gone --force` | exit 0 |
| c12 | `tessr ledger restore DEC-3 --now` | E-DRAFT-SHARED | `tessr ledger restore DEC-3` | exit 0 |
| c19 | `tessr sync` | (passes) | `git add docs/dec/DEC-4.md && git commit -m "Record what tessr sync wrote" && git push origin main` | not run by the script |
| c20 | `tessr check` | E-CITE-SECTION | `tessr sync` | not run by the script |
| c21 | `tessr status` | (passes) | `tessr sync --plan` | exit 0 |
| c24 | `tessr fix renumber DEC-1.1=DEC-1.2` | E-RENUMBER-TARGET | `name the address the section now has; to confirm it: tessr resolve <address>` | not run: a value to choose |
| c26 | `tessr fix renumber DEC-1.1` | E-CLI-USAGE | `write each pair <from>=<to>: tessr fix renumber --plan <from>=<to>` | not run: a value to choose |
| c27 | `tessr fix name Ledger` | E-CLI-USAGE | `to rewrite one name's citations: tessr fix name --plan "<old name>" "<new name>"; to rewrite every retired name's: tessr fix name --plan` | not run: a value to choose |
| c28 | `tessr fix name --plan Ledger Book` | E-READDRESS-TARGET | `name an active name; to read one: tessr brief <name>` | not run: a value to choose |
| c29 | `tessr fix confirm DEC-1.1` | E-CONFIRM-STATE | `rewrite it to the section's new address: tessr fix renumber --plan DEC-1.1=<its new address>` | not run: a value to choose |
| c35 | `tessr explain nope` | E-EXPLAIN-UNKNOWN | `list every word and code tessr explains: tessr explain` | exit 0 |
| c37 | `tessr help nope` | E-CLI-USAGE | `tessr --help` | exit 0 |
| c39 | `tessr --verison` | E-CLI-USAGE | `write the command first and its options after it; to list the commands: tessr --help` | exit 0 |
| c40 | `tessr setup delcare docs` | E-CLI-USAGE | `tessr setup --help` | exit 0 |
| c43 | `tessr registry move nope --path docs/adr` | E-MINT-REGISTRY | `name a declared registry` | words, no command |
| c48 | `tessr kb export all` | E-KB-POLICY | `write the view policy file, or name it with --policy` | words, no command |
| c49 | `tessr kb verify nope.kb.zip` | E-KB-MEMBER | `name the knowledge base file the export wrote` | words, no command |
| c50 | `tessr kb merge nope` | E-CLI-USAGE | `name a knowledge folder: tessr kb merge <folder>` | not run: a value to choose |
| c51 | `tessr kb import nope.kb.zip` | E-KB-IN-CLONE | `send the file to the knowledge folder: tessr kb import …/nope.kb.zip --kb <folder>` | not run: a value to choose |
| c55 | `tessr system fetch` | E-ALLOC-REMOTE | `check that this clone reaches the remote: git ls-remote origin; once it answers, run it again: tessr system fetch` | **refused**: exit 128; the remote is unreachable, as the line asks to see |
| c56 | `tessr mint decisions "x"` | E-ALLOC-REMOTE | `if this clone should reach the remote: git ls-remote origin; if you work offline: run the command again with --provisional` | **refused**: exit 128; the remote is unreachable, as the line asks to see |
| c57 | `tessr status` | E-CONFIG-SOURCE | `this clone names its remote up, and the configuration names it origin: git remote rename up origin` | exit 0 |
| c58 | `tessr mint decisions "x"` | E-CONFIG-SOURCE | `add the remote the configuration names: git remote add origin <url>` | not run: a value to choose |
| c63 | `tessr system mcp open --client nope` | E-CLI-USAGE | `drop --client: tessr system mcp open` | exit 0 |
| c65 | `tessr system hint` | E-CLI-USAGE | `tessr system hint --help` | exit 0 |
| c67 | `tessr check` | E-CONFIG-SOURCE | `if the project has a clone elsewhere: run the command inside it; if this repository is the project: tessr init` | **refused**: exit 1; **finding A** |
| c67 | `tessr init` | E-INIT-ASK | `to take every default, when the repository's owner chose them: tessr init --defaults; to answer in writing, print the proposal for the repository's owner and save the answers as .tessera/registries.toml: tessr …` | **refused**: exit 1; **finding A** |
| c67 | `tessr init --defaults` | E-INIT-EMPTY | `tessr setup declare docs/dec --key dec --prefix DEC` | **refused**: exit 1; **finding A** |
| c67 | `tessr setup declare docs/dec --key dec --prefix DEC` | E-DECLARE-TAKEN | `choose another prefix, taken for good once its ledger exists: tessr setup declare docs/dec --key dec --prefix <PREFIX>` | not run: a value to choose |
| c68 | `tessr check` | E-CONFIG-SOURCE | `restore the file: git checkout HEAD -- .tessera/registries.toml` | exit 0 |
| c69 | `tessr check --tree staged` | E-CONFIG-SOURCE | `restore .tessera/registries.toml in the judged tree` | words, no command |
| c76 | `cd ../n && tessr init --defaults` | E-INIT-EMPTY | `if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr` | not run: a value to choose |
| c77 | `tessr system fetch --rebuild-marks` | E-CLI-USAGE | `fetch as ever: tessr system fetch` | exit 0 |
| c82 | `tessr check --tree nope` | E-CLI-USAGE | `pass --tree default, worktree, staged or an existing revision` | words, no command |
| d0 | `tessr init --plan` | E-CONFIG-SOURCE | `git add .tessera && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| d1 | `tessr mint decisions "x"` | E-MINT-REGISTRY | `declare one: tessr setup declare docs/lexicon.md --global` | exit 0; **defects 6, 7** |
| d2 | `tessr init --defaults` | (passes) | `git add .tessera && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| d3 | `tessr init --preset decisions` | E-INIT-ASK | `to take every default, when the repository's owner chose them: tessr init --preset decisions --defaults; to answer in writing, print the proposal for the repository's owner and save the answers as .tessera/regi…` | **refused**: exit 1; the first alternative already wrote the file |
| d4 | `tessr setup declare docs/lexicon.md --global` | E-CONFIG-SOURCE | `declare a registry first: tessr setup declare <folder> --prefix <PREFIX>; then the global registry: tessr setup declare docs/lexicon.md --global` | not run: a value to choose |
| d5 | `tessr init --defaults` | (passes) | `git add .tessera docs/adr && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| d6 | `tessr init --plan` | E-CONFIG-SOURCE | `git add .tessera docs/adr && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| d7 | `tessr setup declare docs/adr` | (passes) | `git add .tessera/registries.toml docs/adr && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| d10 | `tessr status` | E-GIT | `if the project has a clone elsewhere: run the command inside it; if this directory is the project: git init` | exit 0 |
| d17 | `tessr check` | E-CHECK-SHALLOW | `git fetch --unshallow; in CI, check out with fetch-depth 0` | exit 0 |
| d19 | `tessr sync` | E-RESOLVE-SHALLOW | `git fetch --unshallow` | exit 0 |
| d20 | `tessr mint decisions "Next step"` | E-ROOT-WRITE | `cd w && tessr mint decisions "Next step"` | exit 0 (run apart, five commands tried) |
| d21 | `tessr retire DEC-1 --reason "it is gone" --force` | E-ROOT-WRITE | `cd w && tessr retire DEC-1 --reason "it is gone" --force` | exit 0 (run apart, five commands tried) |
| d22 | `tessr find decisions body` | E-ROOT-WRITE | `cd w && tessr find decisions body` | exit 0 (run apart, five commands tried) |
| d23 | `tessr find --every-registry body` | E-ROOT-WRITE | `cd w && tessr find --every-registry body` | exit 0 (run apart, five commands tried) |
| d25 | `tessr sync` | E-ROOT-WRITE | `cd "my w" && tessr sync` | exit 0 (run apart, five commands tried) |
| d26 | `tessr status` | E-ROOT-CLONES | `run the command inside the clone it is about, one of: v, w` | words, no command |
| d36 | `tessr setup hooks` | (passes) | `make this line the first command of that hook, or add it to the configuration of the tool that runs it: "tessr system pre-commit \|\| exit $?"` | words, no command |
| d38 | `tessr mint decisions "x"` | E-ALLOC-MARK | `rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks` | exit 0 |
| d40 | `tessr mint decisions "x"` | E-ALLOC-REGRESSION | `restore it with: git push origin d6a507e4f2a7b6a964553ef5b9495e78edfd8725:refs/tessera/alloc/decisions` | exit 0 |
| d46 | `tessr mint lexicon "Fresh" --in docs/other.md` | E-CLI-USAGE | `name a declaring file of [global]` | words, no command |
| d53 | `tessr check` | E-LINK-TARGET | `correct the link's path, or add the file it names` | words, no command |
| d54 | `tessr check` | E-CITE-SCOPE | `declare this repository's scope as project.scope in .tessera/registries.toml, then the scope it cites as [scopes.other] with its url` | words, no command |
| e0 | `tessr check` | E-CITE-STALE | `tessr fix` | exit 0 |
| e1 | `tessr fix` | (passes) | `git add docs/dec/DEC-1.md docs/dec/DEC-2.md` | not run by the script |
| e4 | `tessr check` | E-CITE-IDENTITY | `if the section moved: tessr fix renumber --plan DEC-1.1-first=<its new address>` | not run: a value to choose |
| e6 | `tessr check` | E-ENTRY-UNBOUND | `to keep the move git proves, commit it alone, then the edit: git commit -m "Move DEC-1"; to bind it to the new path instead: tessr relink DEC-1 docs/dec/moved.md` | **refused**: exit 1; the first alternative already bound it |
| e6 | `tessr check` | E-ENTRY-UNBOUND | `if it is that entry: tessr relink DEC-1 docs/dec/moved.md; if it is a new document: tessr adopt docs/dec/moved.md --plan` | **refused**: exit 1; the first alternative already bound it |
| e9 | `tessr relink DEC-1 docs/dec/DEC-2.md` | E-RELINK-TARGET | `name an unregistered .md file of the same registry` | words, no command |
| e10 | `tessr check` | E-ENTRY-UNBOUND | `origin/main binds DEC-1 at docs/dec/DEC-1.md: git checkout origin/main -- docs/dec/DEC-1.md; to bind it to another file: tessr relink DEC-1 docs/dec/z.md; to end it, drafted, if it is superseded: tessr retire D…` | not run: a value to choose |
| e14 | `tessr check` | (passes) | `tessr adopt "docs/dec/my doc.md" --plan` | exit 0 |
| e17 | `tessr adopt docs/dec/DEC-9.md --plan` | (passes) | `tessr system fetch` | not run by the script |
| e18 | `tessr system pre-commit` | E-ENTRY-UNREGISTERED | `tessr adopt docs/dec/DEC-9.md --plan` | exit 0 |
| e20 | `tessr check` | E-NAME-DUPLICATE | `remove this declaration, or declare another name` | words, no command |
| e21 | `tessr check` | E-NAME-UNBOUND | `restore "Read Model" in its row; a name is removed by retiring it, never by deleting it` | words, no command |
| e21 | `tessr check` | E-NAME-UNBOUND | `tessr adopt "docs/lexicon.md#Reading Model" --plan` | not run by the script |
| e22 | `tessr check` | E-ENTRY-UNBOUND | `restore its row in a declaring file` | words, no command |
| e25 | `tessr ledger restore --name RM --plan` | E-RESTORE-TREE | `put back the row that declares "RM" in docs/lexicon.md, then plan the restore again: tessr ledger restore --name "RM" --plan` | **refused**: exit 1; the words step first (put the row back) |
| e28 | `tessr check` | E-CITE-NAME-NUMBER | `write the name Ledger in its place` | words, no command |
| e32 | `tessr check` | E-CONVERGE-REMOVED | `restore [registries.decisions] in .tessera/registries.toml, which keeps DEC-1; to remove decisions instead, first end each active Entry on a branch that still declares it: tessr retire DEC-1 --force; land that …` | exit 0 |
| e32 | `tessr check` | E-MOVES-LINE | `edit or delete the line in .tessera/moves` | words, no command |
| e32 | `tessr check` | E-MOVES-LINE | `restore [registries.decisions] in .tessera/registries.toml, which keeps DEC-1; to remove decisions instead, first end each active Entry on a branch that still declares it: tessr retire DEC-1 --force; land that …` | exit 0 |
| e38 | `tessr draft stop --plan` | (passes) | `once its owner has reviewed the draft: tessr draft stop --digest 7e837029984e6d62` | not run by the script |
| e40 | `tessr draft stop` | (passes) | `git add .tessera/moves docs/dec/DEC-4.md docs/dec/DEC-draft-b2ea7b-1.md && git commit -m "Validate the draft"; until this commit, the branch still drafts and cannot land; land that commit on main (merge or pull…` | exit 0 |
| e41 | `tessr draft stop` | (passes) | `git add .tessera/moves && git commit -m "Validate the draft"; until this commit, the branch still drafts and cannot land; land that commit on main (merge or pull request), then record its drafted act there: tes…` | exit 0 |
| e42 | `tessr check` | (passes) | `stop here, and tell the human the draft is ready for review` | words, no command |
| e51 | `tessr retire DEC-2 --by DEC-1` | E-RETIRE-BY | `name the entry that replaced it` | words, no command |
| e57 | `tessr setup agents` | E-AGENTS-ASK | `to answer at a terminal: tessr setup agents; to answer in writing, read what it would add, then answer each file with --edit or --leave: tessr setup agents --plan` | **refused**: exit 1; needs a terminal; the second alternative runs |
| e58 | `tessr setup declare docs --prefix ALL` | (passes) | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs --plan; then, once adopted: tessr init` | exit 0 |
| e59 | `tessr kb export` | E-CLI-USAGE | `tessr kb export --help` | exit 0 |
| e60 | `tessr kb verify` | E-CLI-USAGE | `tessr kb verify --help` | exit 0 |
| g8 | `tessr setup declare docs/adr` | (passes) | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/adr --plan; then, once adopted: tessr init` | exit 0 |
| g11 | `tessr mint decisions "x" && tessr retire DEC-1 --reason x --force` | E-RETIRE-STATE | `tessr setup hooks` | exit 0 |
| g13 | `tessr check` | E-CHECK-CONFLICT | `keep what each side means between the markers, delete the marker lines, then stage the file: git add docs/dec/DEC-1.md` | exit 0 |
| g19 | `tessr adopt docs/dec/DEC-8.md` | E-ADOPT-SYMLINK | `adopt the file the link points to, at its own path` | words, no command |
| g24 | `tessr brief DEC-4` | E-RESOLVE-PENDING | `fetch origin/main, on which it may have landed since this clone last fetched it: tessr system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the document under a…` | not run: a value to choose |
| g25 | `tessr brief DEC-1 --list nope` | E-CLI-USAGE | `tessr brief DEC-1 --list cited-by` | exit 0 |
| g26 | `tessr brief DEC-1 --offset 5` | E-CLI-USAGE | `tessr brief DEC-1 --list cited-by --offset 5` | exit 0 |
| g27 | `tessr brief DEC-1 --list cites --short` | E-CLI-USAGE | `tessr brief DEC-1 --list cites` | exit 0 |
| g28 | `tessr sync --digest x` | E-SYNC-MOVED | `read the plan again, then apply it by its digest: tessr sync --plan` | exit 0 |
| g32 | `tessr ledger restore DEC-3 --now --confirm decisions --digest aa` | E-RESTORE-MOVED | `plan it again, read it, and confirm the new digest: tessr ledger restore DEC-3 --plan` | exit 0 |
| g33 | `tessr fix name Ledger Ledger` | E-READDRESS-SOURCE | `list the refused citations: tessr check --tree staged` | exit 0 |
| g35 | `tessr retire --name Ledger --by Ledger` | E-CLI-USAGE | `to name another successor: tessr retire --name "Ledger" --by "<another name>"; to name none: tessr retire --name "Ledger"` | not run: a value to choose |
| g36 | `tessr retire --name Ledger --by "Read Model"` | E-RETIRE-NAME | `to keep TERM-1, retire the name --by the name that replaces it; to retire the entry with its names: tessr retire TERM-1 --force` | exit 0 |
| g36 | `tessr retire --name Ledger --by "Read Model"` | E-RETIRE-STATE | `nothing to retire: a retired name is never retired again, and gains no successor` | words, no command |
| g37 | `tessr retire --name Ledger --reason x` | E-CLI-USAGE | `retire the entry by its id alone, or the name with --name alone` | words, no command |
| g38 | `tessr retire` | E-CLI-USAGE | `name the entry by its id, or the name with --name` | words, no command |
| g41 | `tessr adopt "docs/lexicon.md#Nope"` | E-ADOPT-MISSING | `name a row as <declaring file>#<one of its names>` | words, no command |
| g42 | `tessr adopt docs/tasks.md#TSK-9` | E-ADOPT-MISSING | `name a row as <file>#<key>, or adopt the whole file` | words, no command |
| g52 | `tessr system hooks` | E-CLI-USAGE | `tessr system --help` | exit 0 |
| g55 | `tessr find decisions --regex "["` | E-FIND-PATTERN | `write the pattern with literals, classes over ASCII, ., ^ and $, \|, groups ( ) and (?: ), ? * + and {m} {m,} {m,n} up to 255, \d \w \s \b and their negations, \n \t, and a backslash before a punctuation sign` | words, no command |
| g57 | `tessr find decisions --kind zork body` | E-FIND-KIND | `write --kind as one of entry, heading, item` | words, no command |
| g58 | `tessr find decisions --order zork body` | E-FIND-ORDER | `write --order as one of rank, address` | words, no command |
| h0 | `mkdir -p docs/adr && tessr setup declare docs/adr` | (passes) | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && tessr init` | exit 0 |
| h8 | `tessr brief DEC-4` | E-RESOLVE-PENDING | `git merge origin/main` | exit 0 |
| h11 | `tessr adopt docs/dec/n.md --plan` | E-ADOPT-CONFIG | `land the commit that changes .tessera/registries.toml on main (merge or pull request), then adopt again: tessr adopt docs/dec/n.md --plan` | **refused**: exit 1; **finding B** |
| h14 | `tessr check` | E-CONFIG-SCHEMA | `add allocator to .tessera/registries.toml` | words, no command |
| h17 | `tessr setup declare docs/lexicon.md --global` | E-DECLARE-TAKEN | `choose another key, permanent once its ledger exists: tessr setup declare docs/lexicon.md --global --key <key>` | not run: a value to choose |
| h17 | `tessr setup declare docs/lexicon.md --global` | E-DECLARE-TAKEN | `choose another prefix, taken for good once its ledger exists: tessr setup declare docs/lexicon.md --global --prefix <PREFIX>` | not run: a value to choose |
| h18 | `tessr setup clear --confirm p --digest zz` | E-CLEAR-MOVED | `plan it again, read it, and confirm the new digest: tessr setup clear --plan` | not run by the script |
| h19 | `tessr brief Chores` | E-ENTRY-UNREGISTERED | `tessr adopt .tessera/registries.toml#Chores --plan` | exit 0 |
| i3 | `tessr setup declare docs/lexicon.md --global --key words` | E-DECLARE-TAKEN | `choose another prefix, taken for good once its ledger exists: tessr setup declare docs/lexicon.md --global --key words --prefix <PREFIX>` | not run: a value to choose |
| i4 | `tessr setup declare docs/lexicon.md --global --prefix WRD` | E-DECLARE-TAKEN | `choose another key, permanent once its ledger exists: tessr setup declare docs/lexicon.md --global --key <key> --prefix WRD` | not run: a value to choose |
| i5 | `tessr init` | E-CONVERGE-REMOVED | `restore [global] with key = "lexicon" in .tessera/registries.toml, which keeps TERM-1; to remove lexicon instead, first end each active Entry on a branch that still declares it: tessr retire TERM-1 --force; lan…` | **refused**: exit 1; **finding C** |
| i9 | `tessr registry move n --path docs/m` | E-MINT-REGISTRY | `land the declaration of n on the default branch: until then it has no entry to migrate or move` | words, no command |
| i11 | `tessr ledger reset n --plan` | E-MINT-REGISTRY | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr ledger reset n --plan` | exit 0 |
| i12 | `tessr setup declare docs/n --prefix NEW` | E-DECLARE-KNOWN | `git add .tessera/registries.toml && git commit -m "Declare Tessera registries" && git push origin main && tessr adopt docs/n --plan; then, once adopted: tessr init` | exit 0 |
| i13 | `tessr mint n "First" --provisional` | E-MINT-REGISTRY | `land the commit of .tessera/registries.toml on main (merge or pull request), and run it again: tessr mint n "First" --provisional` | **refused**: exit 1; the words step first (land) |
## 7. The lines not reached

Of the 1072 distinct templates AC-39's collector finds, 5 were left out by a word filter (schema,
upgrade, migration), for the subjects you set aside. 814 matched no line I reached: 180 hold a command and are listed here, and 634 hold words
alone. The match is by text and is rough: a template cut into parts in the code counts as not reached even when its
printed line was. The 634 in words, by file:

engine/service.py 89, config/config.py 71, citations/check.py 70, citations/find.py 53, registries/adoption.py 29,
doors/cli.py 22, engine/engine.py 21, documents/shapes.py 20, registries/names.py 16, doors/client.py 14,
doors/mcp.py 14, kb/merge.py 13, kb/policy.py 13, engine/kbservice.py 12, kb/trust.py 12, citations/scopes.py 11,
engine/bounds.py 10, registries/converge.py 10, config/detect.py 9, documents/forms.py 8, migrations/migrate.py 8,
registries/drafted.py 8, citations/brief.py 7, citations/identity.py 7, registries/allocator.py 7,
citations/ignore.py 6, citations/navigation.py 6, foundation/gitio.py 6, foundation/settings.py 6, kb/container.py 6,
citations/released.py 5, citations/resolution.py 5, registries/entries.py 5, documents/rows.py 4, migrations/move.py
4, registries/ledger.py 4, registries/moves.py 4, kb/export.py 3, kb/verify.py 3, recovery/reset.py 3,
engine/imported.py 2, recovery/purge.py 2, citations/citations.py 1, citations/links.py 1, citations/suggestions.py
1, doors/lsp.py 1, recovery/clear.py 1, registries/trees.py 1

The 180 that hold a command:

- citations/brief.py (1)
  - `read the Entry it named: tessr brief {}`
- citations/check.py (22)
  - `name a commit whose check, in JSON, names it as baseline_candidate: tessr check --tree <commit> --json`
  - `a validation granted this draft and its commit never landed; the next validation renames it under its number (an agent shows its plan to its human): tessr draft stop --plan`
  - `{path} moved whole to {to}, which keeps its debt: tessr setup detect`
  - `{} is no number the initialisation adopts: converge, then check again: tessr setup converge && tessr check`
  - `if its work is done: delete this {}; if it goes on, reopen it under a new number, move its text there and delete this {}: tessr mint {} "<title>"`
  - `rename {} to a name stating no number and land it, then converge and adopt the renamed file: tessr setup converge && tessr adopt <renamed file> --plan`
  - `if it is no record of {}, exclude it ({}); if it is: tessr setup converge && tessr adopt {} --plan`
  - `if it is no record of {}, land the declaration with it in {}; if it is: land the declaration, then converge and adopt it: tessr setup converge && tessr adopt {} --plan`
  - `land the declaration without the unnumbered rows of {}, or with each row stating its number; then converge and adopt it: tessr setup converge && tessr adopt {} --plan`
  - `repair the form at {}, then check again: tessr check; if no heading is meant to hold {}, correct the address`
  - `land {}, already committed: git push {} {}; {}`
  - `repair the form at {}, then check again: tessr check`
  - `if it means the retired {}, write {}; if it means its successor, write {}; read them first: tessr brief {}`
  - `if it means the {} {}, read it first, then write {}: tessr brief {}`
  - `this branch is behind {}, which relocated the storage of {}: merge it first: git merge {}`
  - `git remote set-head {} --auto`
  - `to give this file a number of its own, move it, edit line {} of {} to its new path, then grant it: tessr sync; if {} is this very file, delete that line`
  - `rename it to a name stating no number, then adopt it there: git mv {} <new path> && tessr adopt <new path> --plan`
  - `if it is one of the unbound entries {}: tessr relink <its id> {}; if it is a new document: {}`
  - `if it is no record of {}, exclude it (registries.{}.storage.exclude); if it is: tessr adopt {} --plan`
  - `git remote set-branches --add {} '*' && {}`
  - `git fetch {} && {}`
- citations/horizon.py (4)
  - `name a first-parent commit after the horizon: git log --first-parent --format=%H {}..{}`
  - `name a commit this lists: git log --first-parent --format=%H {}`
  - `move the identity baseline first, declare [identity] baseline = {} and land it alone, then move the horizon: tessr setup horizon {}`
  - `name a later commit whose check gives none: tessr check --tree <commit> --json`
- citations/identity.py (3)
  - `git replace --convert-graft-file`
  - `if it meant {}: tessr fix confirm {}; else cite the section it meant`
  - `see why git cannot read the objects of this clone: git fsck`
- citations/links.py (1)
  - `if it belongs in the repository: git add -f {}; if every clone holds it beside the repository: list its pattern in links.untracked; if neither: link a tracked file`
- citations/navigation.py (3)
  - `edit the heading, then rewrite its citations: tessr fix renumber --plan <old address>=<new address>`
  - `a name changes only by a ledger act, and the language server writes no ledger: tessr retire --name {} --by "<new name>"; then write "<new name>" in the name's row, and rewrite its citations: tessr fix`
  - `check the tree, then rename again: tessr check`
- citations/released.py (3)
  - `adopt the row: tessr adopt {}#{} --plan; then, once adopted, rewrite its citations to the id it gives: tessr fix renumber {}=<the id it gives> --plan`
  - `adopt the file of {}: tessr adopt <that file> --plan; then, once adopted, rewrite its citations to the id it gives: tessr fix renumber {}=<the id it gives> --plan`
  - `if a section holds it now: tessr fix renumber --plan {}=<its address>; if only the Entry does: tessr fix renumber --plan {}={}; if nothing does: tessr fix renumber --plan {}=-`
- citations/resolution.py (4)
  - `tessr {} {}{} if it means that of registry {}`
  - `choose the folder and the prefix of these records: mkdir -p <folder> && {} <folder>/ && tessr setup declare <folder> --prefix <PREFIX>`
  - `mkdir -p {} && {} {}/ && {}`
  - `{} is a former prefix of registry {}: tessr {} {}{}`
- config/config.py (6)
  - `fix the working-tree files it names: tessr setup validate --worktree`
  - `git fetch {} && {} && tessr init`
  - `(merge or cherry-pick), {}: tessr init`
  - `(merge or pull request), {}: git fetch {} && tessr init`
  - `the default branch cleared Tessera at {}: take the clear: git merge {}{}`
  - `once {} answers: {}; offline: git remote set-head {} <branch>, <branch> the branch {}'s HEAD names`
- config/declare.py (1)
  - `to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>`
- doors/cli.py (14)
  - `undo the merge: git reset --merge ORIG_HEAD; or repair the finding and commit the repair`
  - `fetch the ledgers: {}; if this notice stays, see each number and its claim: tessr status`
  - `name the knowledge folder: tessr kb merge <folder>`
  - `install it: pip install <the project directory>; for a checkout you edit: pip install -e <the project directory>`
  - `plan it first: tessr ledger restore `
  - `list them: tessr status --json; fix each, then {}`
  - `read the plan first: tessr draft stop --plan`
  - `rebuild them: tessr system fetch --rebuild-marks`
  - `read the plan first: tessr sync --plan`
  - `drop --kb: tessr system mcp {}`
  - `once {} answers, record it: git fetch {}`
  - `when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; nothing is granted until the draft is validated`
  - `land the branch, then record {}: tessr sync`
  - `convert that hook's line endings to LF, then: tessr setup hooks`
- doors/client.py (5)
  - `read the state before sending it again: tessr status && git status`
  - `before minting again, read every number granted and the entry the mint wrote: tessr status {} && git status`
  - `end the process that holds this clone's engine lock, which this command names: lsof {}`
  - `stop the engine, whose answer waits for every request it accepted to end, then run the command again: tessr system engine stop`
  - `stop the engine, whose answer waits for the request to end: tessr system engine stop; then {}`
- doors/mcp.py (1)
  - `to launch it as {} declares, a file this writes: tessr setup agents; to launch it by hand: tessr system mcp --client <name>`
- engine/engine.py (7)
  - `report this defect with the engine log; {} is not idempotent, so read the state before retrying: tessr status && git status`
  - `if a process you started holds the engine's connections: end it, then send the request again; if none does: stop the engine, then send the request again: tessr system engine stop`
  - `if a process you started holds the engine's connections: end it, then send the request again; if none does: raise the shell's limits with ulimit -n and ulimit -u, stop the engine so its next start inh`
  - `if a process you started holds the engine's connections: end it; if none does: tessr system engine stop; then read the state before sending it again: tessr status && git status`
  - `if a process you started holds the engine's connections: end it; if none does: raise the shell's limits with ulimit -n and ulimit -u, then stop the engine so its next start inherits them: tessr system`
  - `, then fetch it: git fetch`
  - `{} is not idempotent, so read the state before sending it again: tessr status && git status`
- engine/kbservice.py (3)
  - `run the command in a clone of the part's repository; each part is named by: tessr status`
  - `, then stop the folder's engine: tessr system engine stop --kb {}`
  - `fix each file this merge refuses: tessr kb merge {} --out {}`
- engine/service.py (47)
  - `if your documents are in a folder, as a not declared: line above names it: tessr setup declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr`
  - `uncomment the table of each folder to declare in .tessera/registries.toml, then run again: tessr init`
  - `fix the cause, then sync again, which renames each draft to its recorded number: tessr sync`
  - `restore the first line "{} — <title>", then sync again: tessr sync`
  - `start a door on the knowledge folder: tessr system mcp --kb <folder>`
  - `see what it names, and delete it by hand if it names nothing you keep: git cat-file -p {}; then run it again: tessr system identity`
  - `tessr registry move {} --path {}`
  - `relink it without --now, and land its line with the move: tessr relink {} {}`
  - `to retire it now, delete that line of {}, then run again: {}; to keep the move, land the line on {}, then record it and retire it: tessr sync && {}`
  - `nothing to retire: deleting its row or file ends {}, and the deletion lands as it is; its last text: tessr brief {}`
  - `; then, before its first mint, number the other {} records in {} as its refusal names: tessr mint {} "<title>" --plan`
  - `see {} in flight: git diff -- {}; then land it, and detect again: {}`
  - `if a table there names its rows in another column: tessr setup declare {} --global --column <header>; if it holds none: add a table whose header row is \| Name \| Aliases \| Meaning \| to {}`
  - `if the section at {} is the same section renamed: tessr fix confirm {}`
  - `run it from the commit hook, which names the index: tessr check --tree staged`
  - `send one pair or more; to rewrite every stale citation instead: tessr fix`
  - `if it is mistyped: name an address that resolves; if the draft is not written yet: tessr mint {} --provisional "<title>"`
  - `name each address once: tessr fix confirm <address>…`
  - `name a declared registry; to list the keys: tessr status`
  - `drop --plan; to see the ids its drafts would get: tessr sync --plan`
  - `no number was allocated; set your identity, then bind again: git config user.name "<name>" && git config user.email "<email>"`
  - `move {} away, then sync again: tessr sync`
  - `drop --plan; to see the grants: tessr sync --plan`
  - `run it from the commit hook, which names the index by absolute path: tessr system pre-commit`
  - `retire it without --release, since only a ledger reset releases a registry's numbers: tessr retire {}`
  - `retire it by {} now: tessr retire --name {} --by {}; then release it, once the working tree declares only "{}": tessr retire --name {} --release`
  - `plan it first: tessr retire --name {}`
  - `; to release it: tessr retire --name {} --release`
  - `tessr retire {} --by {} && tessr retire {} --release`
  - `name its successor: tessr retire {} --by <address>`
  - `bind each first, as its own finding says: tessr check --tree worktree`
  - `name the new path, the new template or both: tessr registry move {} --path <path> --template <template>`
  - `move its one file: tessr registry move {} --path <path>`
  - `check out the default branch, then init again: tessr init`
  - `see the configuration change in flight: git diff {} -- {}; then land it or undo it, and declare again: {}`
  - `name the declaring file: tessr setup declare docs/lexicon.md --global`
  - `see the configuration change in flight: git diff -- {}; then land it or undo it, and move the horizon: tessr setup horizon {}`
  - `to return an entry: tessr ledger restore <id> --plan; to return a name: tessr ledger restore --name "<name>" --plan`
  - `list the refused citations: tessr check --tree worktree`
  - `nothing to confirm; list the refused citations: tessr check --tree worktree`
  - `if it is a document of yours: tessr adopt {} --plan; if it is not: move it away, then mint again`
  - `plan it again: tessr retire --name {} --plan`
  - `to draft the restore beside them: {}; to restore it at once, land those lines, then record them and plan it again: tessr sync && {} --plan`
  - `plan it again: tessr retire {} --release --plan`
  - `read which files it asks about, then answer only those: tessr setup agents --plan`
  - `give it one answer, --edit or --leave; to read what each would add: tessr setup agents --plan`
  - `to see the citations of its names, run it again: tessr retire {}`
- foundation/gitio.py (1)
  - `see why git cannot read the objects of this clone, then send the request again: git fsck`
- foundation/wire.py (1)
  - `name a file or a folder of the working tree: tessr fix <path>`
- kb/export.py (2)
  - `tessr system identity`
  - `include their targets or choose another dangling policy; to list them: tessr kb export {} --plan`
- kb/merge.py (2)
  - `write it outside the folder: tessr kb merge {} --out <a path outside it>`
  - `create the fingerprint in the repository of {}: tessr system identity; then, in the repository of {}, fetch it: tessr system fetch; then export that part again: tessr kb export {} --policy <its policy`
- kb/policy.py (1)
  - `correct {}; to list the registries: tessr status; to read a name: tessr brief <name>`
- migrations/migrate.py (1)
  - `write that heading at level 5 or above and commit it, then plan again; to list each citation its new address breaks: tessr check`
- recovery/clear.py (1)
  - `see the refs as they stand, then plan again: git ls-remote && tessr setup clear --plan`
- recovery/purge.py (9)
  - `name the registry no longer declared by its key; to list the keys: tessr status`
  - `restore {} on the default branch and converge once, which records its prefix, then remove its declaration and plan the purge again: tessr ledger purge {} --plan`
  - `name a registry no longer declared; to list them: tessr status`
  - `plan it again, read it, and confirm the new digest: tessr ledger purge {} --plan`
  - `restore the table declaring {}, which this prints, and land it: git show {}:{}`
  - `declare it again: mkdir -p {} && tessr setup declare {} --key {} --prefix {}`
  - `tessr setup horizon {}`
  - `see the refs as they stand, then plan again: git ls-remote && tessr ledger purge {} --plan`
  - `plan it again: tessr ledger purge {} --plan`
- recovery/reset.py (8)
  - `tessr check --tree default`
  - `git update-ref {} {}`
  - `restore commit {}, then plan the reset with it: tessr ledger reset {} --plan --include {}`
  - `git fetch {} {} && tessr ledger reset {} --plan --include {}`
  - `plan it again, read it, and confirm the new digest: tessr ledger reset {} --plan`
  - `see the ledger as it stands: tessr status && git ls-remote`
  - `plan it again: tessr ledger reset {} --plan`
  - `fetch it, then plan again: git fetch {} {}`
- recovery/restore.py (3)
  - `a released or removed number is never returned, since its document may stand under another number; to read it: tessr resolve {}`
  - `nothing to restore; to list the names and their states: tessr status {}`
  - `restore one of its names, and {} returns with it: tessr ledger restore --name {} --plan`
- registries/adoption.py (5)
  - `an exact move is followed, so rename the file to a portable name: git mv <file> <portable name>`
  - `an exact move is followed, so rename one of the files: git mv <file> <new name>`
  - `adopt the document, which receives a new id: tessr adopt {} --plan`
  - `rename it and adopt it under its new name: {} <new name> && tessr adopt <new name> --plan; then land the move, and name its successor: tessr retire {} --by <its new id>`
  - `rename it, then adopt it there: git mv {} <new path> && tessr adopt <new path> --plan`
- registries/allocator.py (4)
  - `raise the floor to this clone's mark: tessr ledger purge {} --plan`
  - `converge again: tessr setup converge`
  - `if the remote is on a hosting service: make {} its default branch in the service's settings; if it is a bare repository: git -C <its path> symbolic-ref HEAD refs/heads/{}`
  - `; {}; read whether the plan releases a number as granted twice before this reset: tessr ledger reset {} --plan {}`
- registries/converge.py (8)
  - `move the horizon past the deletion: tessr setup horizon {}`
  - `if nothing cites the purged ids: tessr setup horizon {}; if something does: choose another prefix`
  - `git remote rename {} fork && git remote add {} {} && git fetch {} && git remote set-head {} --auto && tessr system fetch`
  - `git remote rename {} fork && git remote rename {} {} && tessr system fetch`
  - `if it is that registry: declare it again in {}; if nothing cites that ledger's ids: tessr ledger purge {} --plan; if something does: choose another prefix`
  - `if both are records, rename one to a name stating no number: git mv {} <new path>; if one is not: exclude it in registries.{}.storage.exclude`
  - `the reset's plan joins both histories: tessr ledger reset {} --plan --include {}`
  - `converge again, which judges the ledger as it now stands: tessr setup converge`
- registries/drafted.py (1)
  - `edit the line to the act you mean at the generation the Ledger now records, or delete it, in {}; to read the Entry or the name as the Ledger records it: tessr status`
- registries/entries.py (2)
  - `bind it to its {}: tessr relink {} <its {}>`
  - `to restore it, put its row back in {}; to bind it to its new key: tessr relink {} {}; {}`
- registries/history.py (1)
  - `check the objects of this clone: git fsck`
- registries/names.py (4)
  - `to keep it: {}; to end it, drafted: tessr retire {}`
  - `restore "{}" in its registry in {}; a name is removed by retiring it, never by deleting it: tessr retire --name {}`
  - `merge {}, whose tree declares "{}": git merge {}; to remove the name on this branch, retire it: tessr retire --name {}`
  - `if this branch has not merged the release yet: git merge {}; if you declared it since: remove "{}" from the row, since a released name is never bound again`
- registries/trees.py (1)
  - `edit the citation by hand, then check it: tessr check --tree worktree`
## 8. What I did not cover

- The 814 templates of section 7, chiefly the kb commands (merge, trust, policy), the editor and MCP doors, scopes, and
  the engine's own failures.
- `tessr draft stop --digest`, `tessr setup clear --confirm`, `ledger reset` and `ledger purge` with a digest: only their
  plans and refusals.
- Questions asked at a terminal: every trial ran without one.
- Windows shells and `zsh`: lines were run with `bash` in the trials and `sh` in the tests.
- A repository in Local mode (no remote), beyond the first commands of a new one.
- The whole test suite: I ran only the files named in section 4.
- Lines about the schema upgrade, `sudo` and who starts a Ledger, left out as asked.
