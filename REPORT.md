# Report: what `tessr` answers on three odd inputs

Branch `claude/tessr-odd-inputs-contract-kilea8`, from `kleio/robust-inputs` (`e6de1eec`). Contract only: no product
code and no test is changed. Every id below is in backticks, so this report cites nothing.

## The answers

| Question | Answer | Decided in |
|---|---|---|
| A number of more than 4,300 digits | It is a Citation. `check` refuses it `E-CITE-UNKNOWN`, `next: correct the id`, as any number above the counter, and judges the rest | `ADR-7.2`, first bullet |
| A word that is not UTF-8 | `E-CLI-USAGE`, exit 1, before the parser and the engine, for every command but `system complete` and `system hint`: `tessr: a word of the command line is not UTF-8; expected words in UTF-8, found "caf\udce9".` | `ADR-3.3.11` |
| One file that cannot be read | The whole answer is refused, `E-GIT`, exit 2, located at the file. A command that does not need the file still answers | `ADR-8.2`, under "Exit 0, 1 or 2" |
| What the engine log holds | One record for each `E-ENGINE-INTERNAL`: method and path, phase, whole traceback. The exception's text is left out for the Prompt hint. An answer that cannot be encoded is answered and logged too | `ADR-3.2`, "An internal failure says what completed" |

The tests' clauses are one new criterion, `AC-draft-bd6c7f-1`, home `ADR-3.6`. Each of its four clauses ends with what
makes it fail. No new error code.

**Why a new criterion, and one.** Main's `ADR-1.2` (#388, landed during this work) says that a clause not built moves
to a postponed criterion, so the clauses could not go into `AC-69`, `AC-268` or `AC-14.b`, which are built.

**Refuse, or answer from the other files (question 3).** Refuse. The other choice keeps `brief` working while one file
is closed. But `cited by` and the counts would be wrong for a script that skips the notice, and the stamp could not
name what was read. The cost of refusing: one closed file, even one no Registry holds, stops every `brief` and `find`.

## Decided here, with the simplest rule that keeps the promise

The promise is that each odd input is refused by its name, at once, and never by an internal error. The ADR sections
already say each of these:

1. **A file that cannot be read keeps `E-GIT`.** The location and the message name the file, whatever the code, and exit
   2 already means "could not judge". A new code would add a row to the catalog and tell the user nothing more. The
   cost: the explanation of `E-GIT` gains a case.
2. **The word rule covers every command** but `system complete` and `system hint`. One rule needs no list of operands.
   The cost: `tessr kb verify <path>` accepts a path that is not UTF-8 today, and would then need a path relative to its
   folder.
3. **An answer the engine cannot encode is answered and logged, never dropped.** Without this clause, an input other
   than a word still ends in two minutes of resends.

## Only the owner can do

**Sign the four amendments and validate the draft?** I recommend yes, once main is merged into this branch with both
criteria kept. Run `tessr draft stop --plan` again then, since the merge can change the digest. Nothing here waits on it.

## The red tests: what changes

All 9 failing cases stay valid as they are. To prove the contract they must also say:

| Test | Change |
|---|---|
| `test_check_judges_the_citation_beside_a_number_of_any_length` | Expect exactly two `E-CITE-UNKNOWN`, at `notes.md:1:5` and `notes.md:1:16`. Compare the second with the 4,300-digit one, digits aside. Add 20,000 digits, and `LEX-` with 4,301 (`E-CITE-NAME-NUMBER`). Drop "is not decided" |
| `test_fix_plans_over_a_number_of_any_length` | Exit 1, not "0 or 1", and nothing planned. Add `system graph --json`, exit 0 |
| `test_a_word_that_is_not_utf8_is_refused_by_an_engine_that_answers` | For the word that is not UTF-8: `E-CLI-USAGE`, its `found` and `next`, no request sent, no engine started. `café` keeps its own refusal. Add the other commands of the clause, the text form, and the two exempt commands |
| `test_a_document_that_cannot_be_read_is_no_internal_error` | Exit 2, `E-GIT`, location `docs/dec/DEC-2.md`, always: the branch `if closed.code != 0` goes. Add `resolve`, `check`, `fix --plan`, a closed `notes.md`, and the two commands that still answer |
| none today | A new test for the log clause, beside the `AC-14.b` tests in `tests/engine/test_engine.py` |

Each test's refs line names `AC-draft-bd6c7f-1`. The criterion's opening `Decided, not built` paragraph leaves in the
same change, since `tests/system/test_criteria_coverage.py` refuses a mark on a criterion that a test states.

## What the builder must know

- **The number.** `grammar.parse` returns None past 4,300 digits, and many callers read `.prefix` or `.number` of it
  unguarded: `check.py:4167`, `4196`, `4389`, `4406`, and others. Python refuses the conversion both ways, `int()` and
  `str()`. Do not raise Python's limit for the process: `AC-237` relies on it to refuse a long JSON integer. The Prompt
  hint relies on None to say `unresolved` (`AC-599`).
- **The word.** The place is `_run` (`src/tessr/doors/cli.py:5091`), before `_helped`. Test that the word encodes as
  UTF-8, not the raw bytes, so that a Latin-1 locale works. `sent()` already writes `"caf\udce9"`. `--json` must be
  honoured there. The branch at `find.py:526` keeps its false message for the other doors: correct it.
- **The file.** The read is `Tree._disk` (`trees.py:458`); a closed folder fails there too. Ask `limits.refusal` first,
  so that a lack of descriptors stays `E-ENGINE-EXHAUSTED`. After a refusal, `_outcome` (`engine.py`) still asks for the
  coordinate, which must not turn it into an internal error.
- **The log.** `_internal_payload` (`engine.py:1148`) cuts the trace with `limit=8`, which keeps the outermost calls: the
  failing line is not in `found`. For the Prompt hint, leave out the text of chained exceptions too.
- **Words to change with the build**, not before, since the guide states the current build: the `E-GIT` and
  `E-CLI-USAGE` explanations in `errors.py`, and their rows in `UGD-20.2`.
- **Merging main conflicts once**, in `docs/acceptance-criteria.md`: `AC-609` and this draft are both added at the end.
  Keep both.

## Verified

Trials ran as `nobody`, in throwaway repositories with a local bare remote, with this branch's source.

| Command | Output |
|---|---|
| the three red test files, `-k "utf8 or cannot_be_read or of_any_length"` | `9 failed, 4 passed` |
| `tessr check`, 4,300 digits | exit 1, two `E-CITE-UNKNOWN`, the second with `next: correct the id` |
| `tessr check`, `fix --plan`, `system graph --json`, 4,301 and 20,000 digits | exit 2, `E-ENGINE-INTERNAL`, `'NoneType' object has no attribute 'prefix'` |
| `LEX-` with 1, 4,300 and 4,301 nines | `E-CITE-NAME-NUMBER` twice, then `E-ENGINE-INTERNAL` |
| `brief`, `resolve`, `find <w> engine`, `mint <w> x`, `adopt`, `status`, `check --tree`, `setup declare` with `caf\xe9` | no answer in 8 s, stopped by the trial |
| `find decisions <w>` | `E-FIND-QUERY`, "a word of the query holds no character", `found "caf\udce9"` |
| `mint decisions <w> --plan` | `E-ENGINE-INTERNAL` |
| `help <w> --json`, `kb verify <w> --json` | a Python traceback, `UnicodeEncodeError` |
| `docs/decisions/DEC-2.md` at mode 0: `brief DEC-1`, `brief DEC-2`, `find`, `resolve DEC-2`, `check`, `fix --plan` | exit 2, `E-ENGINE-INTERNAL`, `PermissionError` |
| the same: `resolve DEC-1`, `check --tree staged`, `status` | exit 0 |
| `notes.md` at mode 0, in no Registry: `brief DEC-1`, `find`, `check` | exit 2, `E-ENGINE-INTERNAL` |
| `git add` and `git diff` of the closed file | `Permission denied`, `fatal: cannot hash docs/decisions/DEC-2.md` |
| `engine.log` after the internal errors on the closed files | its start line, no trace. The unencodable answers did leave tracebacks |

On this repository:

- `tessr check`: `✓ 0 findings`. `tessr check --tree staged`: `✓ 0 findings`. `tessr check --tree HEAD` gives 6
  `E-CITE-PROVISIONAL`, the provisional id alone.
- `tessr draft stop --plan`, exit 0: `would grant AC-draft-bd6c7f-1 -> AC-610`, 5 rewrites in `ADR-3`, `ADR-7` and
  `ADR-8`. It also lists 5 retirements (`AC-77`, `AC-89`, `AC-205`, `AC-262`, `AC-508`): they are main's, from #388, not this branch's.
- In a throwaway clone, main merged and both criteria kept: `✓ 0 findings`.
- `tests/system/test_criteria_coverage.py` and `tests/system/test_dogfood.py`, in a throwaway clone: `1 failed, 61 passed`.
  The failure is `test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound`. It adds three drafts and
  expects three grants, and this branch's own draft makes four (`assert 4 == 3`). The validation itself succeeded there.
  The count is three again once this draft is validated. The rest of the suite was not run.

## Inferred, not run

- Windows and macOS. The Latin-1 locale: none is installed here, so that sentence rests on how Python reads arguments.
- That the stamp needs the closed file's bytes: read in the code (`trees.py`), not isolated in a trial.
- That the MCP door reaches the same endless resend with a lone surrogate: my trial was refused earlier, for want of an
  `[mcp]` table.

## Not covered

- **A document whose file name is not UTF-8** makes `tessr check` hang as the word does (no answer in 8 s). With this
  contract it becomes a prompt `E-ENGINE-INTERNAL`, which is still no proper refusal. It needs its own decision.
- **A request body holding a lone surrogate**, from the MCP door or another client: the same, and the same decision.
- **A number of 4,301 digits given to `brief` or `resolve`** is refused at once today, but as an address that "does not
  parse", with a `next:` about leading zeros. The answer could be `E-RESOLVE-UNKNOWN`, as for 4,300 digits.
- **An untracked folder at mode 0** is passed over: `check` says `0 findings`. Git lists nothing in it.
- **A file deleted between its listing and its read**, a finding that prints a 4,301-digit number whole, twice, and the editor's
  display of a closed file.
- **There is no `writing-rules` skill** under `.claude/skills`: I read `ADR-24`, which holds the writing rules.
- The clone was shallow, and `tessr check` cannot judge one: I ran `git fetch --unshallow`.
