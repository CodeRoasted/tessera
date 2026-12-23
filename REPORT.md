# Red tests for findings A, B and C

Tester's report on `claude/tessr-audit-defects-tests-2hzkzf`, from `main` at `eac7a81`, 2026-12-23. No product code is
changed. The findings are A, B and C in section 3 of the audit's `REPORT.md`, with their trials V18 and V19.

**Result.** All three are confirmed by failing tests: 59 tests fail, and 35 pass as controls. The tests found more
places than the audit named. The three to know first:

- **A ref pushed to the remote puts a command into `tessr status`** (A, row A4). The attacker needs no control of the
  Default branch or of the remote's name, which the audit assumed.
- **A withheld file's name also leaks through setext titles, a retired Entry's successor and a table's header**
  (B, rows B3 to B5), under `redact` too.
- **`status`, `brief` and refusals print the escape byte of a title or a path** (C, rows C2 and C3), against AC-300.

A throwaway repair of 93 added and 40 deleted lines, never committed, turned every red test of A, B and C1 green, so
they can be met. It did not try C2 and C3. It broke five existing tests and one control test of mine (section 4).

## 1. The rows

Code paths start at `src/tessr/`. "Lines" are what a builder must change.

### B. A view's file tells what the view withholds

Test file: `tests/kb/test_view_non_interference.py`; generator: `tests/support/withheld.py`. Each row fails in the
property and as its own smallest case, `test_the_smallest_case_changes_no_byte…[<case>-<policy>]`.

| # | Smallest case, policies that fail | Failure quoted | Lines | Repair |
|---|---|---|---|---|
| B1 (V19) | a link in the title of an Entry of equal title; `remove`, `redact` | `"equal_titles":[{"address":"ADR-3",…,"title":"See [the plan](../priv/001-acquire-initech.md)"}]` | `kb/view.py:352` | easy: take the title served for that Entry |
| B2 (V19) | a link in the title of a retired Entry's card; `block`, `remove`, `redact` | `\| ADR-4 \| See [the plan](../priv/001-acquire-initech.md) \| retired \|` in `README.md` | `kb/view.py:254`, `:309`, `:376` | medium: a card's citations are never read, so its title needs its own cut, and `block` must count it |
| B3 (new) | a link in the title of a retired Entry's successor; `remove`, `redact` | `"superseded_by":[{"address":"ADR-2",…,"title":"See [the plan](../priv/001-…)"}]`, twice in the line | `kb/view.py:281`, `:354`, `:356` | easy, with B1 |
| B4 (new) | a link in a setext title (`===` under it); `remove`, `redact` | `\| ADR-2 \| See [the plan](../priv/001-acquire-initech.md) \| bound \|` | `kb/view.py:408`: `heading` knows only `#` | easy |
| B5 (a reader's, now a test) | a link in the header of a shown row's table; `block`, `remove`, `redact` | `"table_header":{"lines":[3,4],"text":"\| Id \| Row \| See [the plan](../priv/001-…) \|…"}` | `kb/view.py:181`: copied by `NODE_KEYS`; no gate reads it | medium: refuse it, or cut it and set the row's `lines` and `bytes` to null |
| B6 (V19) | an autolink `<https://…>`; all four | the two files differ by the path | `kb/view.py:491`, `documents/markdown.py:1643` | easy; leave code alone (a control test holds that) |
| B7 (new) | a URL link in a table row between two cells that hold a backtick; all four | as B6 | `kb/view.py:492`: `parse(text)` without `tables=True`, so the backticks pair up across cells | one word |
| B8 (V19) | a name in a code span over two lines; `redact` | as B6 | `kb/view.py:570` | easy; inside a quote the line starts with `>` |
| B9 (V19) | the length of a withheld section before a shown one; all four | `"address":"ADR-1.3",…"line":7` against `"line":9` | `kb/view.py:181`, `:339`; its readers `engine/kbfind.py:132`, `engine/kbservice.py:722`, `engine/imported.py:365`, `:520` | **medium**: with null, as `lines` is, `find` over an import breaks (section 4) |
| B10 (new) | the length of a withheld row before a shown row that holds a cut; `redact` | `"address":"LOG-3",…"line":9` against `"line":11` | as B9 | with B9 |

**What the engine answers over the file.** `test_the_answers_over_the_file_are_the_same…` asks `brief`, `list`, `find`
and `hint` through the MCP door, over the file alone and merged with a second one, under `remove`. It fails for B1 to
B5, alone and merged:
`brief {'address': 'generated::ROW-1'} answers 001-acquire-initech.md`. `brief`, `list` and `hint` leaked; `find` did
not in these cases. No repair is needed there: the answers repeat the file.

**Refused, though it could be cut.** Under `redact` an Address or a name in one of B1 to B5's places does not leak: the
gate refuses the export. But it names `nodes.jsonl  line 2  Falcon Wing`, not the document's line to rewrite.

### A. An unquoted value in a command

Test file: `tests/doors/test_cli_next_operands.py`. The static check
(`test_every_value_a_suggested_command_holds_is_fixed_or_quoted`) reads the source: it found 462 values inside a
command, and 38 of them are neither quoted nor proved safe. Seven other tests print the line over hostile names, then
let bash read it, with programs that only record their words.

| # | Place | Failure quoted | Lines | Who chooses the value |
|---|---|---|---|---|
| A1 (V18) | the `next:` and the undo of a clear | `bash reads another command in: git commit -m "Clear Tessera" && git push up;echo${IFS}INJECTED rel;echo${IFS}INJECTED && …` | `recovery/clear.py:547`, `:583`, `:584` | the remote's name, the Default branch |
| A2 (V18) | `E-ALLOC-ABSENT` in a clone of a fork | `git remote rename up;echo${IFS}INJECTED fork && …` | `registries/converge.py:849` to `:852` | the remotes' names |
| A3 | `git merge <default branch>` of two name findings | static check only | `registries/names.py:652`, `:678`: quote at `merged = state.default_ref` | the Default branch |
| **A4 (new)** | `tessr status`, an undeclared Ledger | `bash reads another command in: tessr ledger purge x;echo${IFS}INJECTED` | `engine/service.py:2157` | **anyone who may push a ref under `refs/tessera/alloc/`** |
| A5 (new) | `E-CONVERGE-PREFIX` | static check only | `registries/converge.py:662` | as A4 |
| A6 (new) | the commits a horizon may name | `git log --first-parent --format=%H up;echo${IFS}INJECTED/rel;echo${IFS}INJECTED` | `engine/service.py:10370`, `citations/horizon.py:150`, `:162` | the Default branch |
| A7 (new) | the confirmation of a clear's second run | `tessr setup clear --confirm acme; echo INJECTED --digest <its digest>` | `recovery/clear.py:522` | the clone's folder name |
| A8 (new) | a merge whose `--out` is inside its folder | `tessr kb merge …/kb; echo INJECTED --out <a path outside it>` | `kb/merge.py:554` | a path |
| A9 (new) | a view's name, read from another team's file | static check only | `kb/merge.py:320`; the caller's own view: `kb/export.py:197` | the file's publisher |
| A10 (new) | a Registry's path, a row's key | static check only | `recovery/purge.py:243`, `citations/released.py:295` | whoever edits the configuration or the document |
| A11 (new) | `tessr brief <name>` for a successor's name; a name may hold a space, `&` or `'` | static check only | `doors/cli.py:3469`, `:3612` | whoever declares a name |
| A12 (new) | words the caller typed, repeated | static check only; seen by hand: `next: tessr brief ADR-2 --list cited-by --offset 1;echo A` | `doors/cli.py:1470`, `:1473`, `:1476`, `:1867`; `engine/service.py:1067`, `:8046`, `:8061` | the caller |

The repair is easy: `operand()` at each place, about 30 small edits in 10 files. A value that is safe by its grammar goes
into the test's `JUDGED` table with its reason.

### C. Control characters

Test file: `tests/doors/test_completion_controls.py`.

| # | Test | Failure quoted | Lines | Repair |
|---|---|---|---|---|
| C1 (V18) | every control character of a description; a title with U+009B, for an Entry and for a section | `32 control characters reach the terminal: U+0080, … U+009F` | `doors/completion.py:28` | one character class |
| C2 (new) | `status <key>` and `brief --short` under `--color=never` (AC-300: no escape byte) | `DOC-1 "Bad \x1b[31m title" · bound · docs/adr/DOC-1.md:1` | `doors/cli.py:2577`, `:3513`, `:3616` | medium: many places print a title; one function should write it |
| C3 (new) | a path in a refusal of `check` | `error[E-CITE-UNKNOWN]: note\x1b[31m.md:1:5: DOC-9 was never allocated` | `foundation/errors.py:1399` | medium, with C2; existing tests fix the messages' bytes |

## 2. The property

One generated repository holds one shown Entry per case, so a failing case is already alone in its Entry. Two committed
trees differ by withheld things alone: which withheld Entry and name are written, and the length of a withheld section,
row and document. The engine reads both graphs. A case passes when its bytes are equal or its export is refused.

- **Covered:** 18 forms (Address, name, links, images, reference definitions, URLs, autolinks, raw HTML, code spans, over
  two lines) at 16 places (paragraph, titles, sections, tables, lists, quotes, a field, front matter, HTML, a fence),
  then in table headers, equal titles, retired cards and successors; the four policies, with and without `history`.
- **Each run** adds 150 cases of two or three forms side by side, from a random seed that the failure prints.

| Code | Seed | Cases | Judged, over the 8 views | Refused | Failed | Failed with no single form that explains it |
|---|---|---|---|---|---|---|
| `main` | 1 | 534 | 1 772 | 1 163 | 305 | 0 |
| `main` | 2 | 534 | 1 762 | 1 142 | 318 | 0 |
| throwaway repair | 3 | 534 | 1 768 | 1 398 | 0 | 0 |
| throwaway repair | 4 | 534 | 1 780 | 1 394 | 0 | 0 |

## 3. Questions, where no record decides

1. **A bare URL**, with no `<` `>`. GitHub shows it as a link. Does the residue gate read it? Today it exports.
2. **Other HTML attributes**, `srcset` for one. ADR-30.2.5 names `href` and `src` alone.
3. **A name parted by markup**, `Falcon *Wing*` or `Falcon&#32;Wing`: is it a name, or the author's own words?
4. **A relative link where markdown reads none**: front matter, an HTML comment, an HTML block. Today it exports.
5. **A retirement's reason** under `history = true` keeps `[x](docs/priv/001-acquire-initech.md)`, under `redact` too. Is a
   reason shown text that the gate reads?
6. **Under `redact`, a token in a copied title**: cut it, or keep refusing? If refusing, should it name the document's line?
7. **Titles on a terminal.** AC-300 speaks of the escape byte alone. What do `status`, `brief`, `find` and refusals write
   for U+009B, BEL and the others? ADR-31.2.3's space would be one rule for all.
8. **A document's own bytes** in `brief`, `find` and `mint --plan` also carry the escape byte. Does AC-300 reach them?
9. **`operand()` itself** returns `-rf` and `=ls` as they are, and keeps a raw line break or escape byte. Must a path that
   starts with `-` get `--` or `./`? zsh expands a leading `=`.
10. **ADR-30.2.9** still lists "an external URL to a private file, which no policy judges", which ADR-30.2.5 replaced.

## 4. Verified

- **The tests, on this branch** (Linux, Python 3.13.18; the 59 are the failures of section 1):
  ```
  $ python3 -m pytest -q --tb=no -n 2 --dist loadscope -p no:cacheprovider tests/kb/test_view_non_interference.py \
        tests/doors/test_cli_next_operands.py tests/doors/test_completion_controls.py
  59 failed, 35 passed in 58.62s
  $ python3 -m ruff check tests                         All checks passed!
  $ tessr check --tree staged        (in a scratch clone)    ✓ 0 findings
  ```
- **On `main` as it is now**, `1c8aa0b`, merged with this branch in a scratch clone: the same 59 failed and 35 passed.
- **The static check's list** (38 values) is printed by its failing test, each with its file, line and expression.
- **`operand`** on odd words:
  ```
  operand('-rf'), operand('=ls'), operand('a\x9bb')   ->   -rf   =ls   a\x9bb
  ```
- **The throwaway repair**, in a scratch clone:
  - my three files: 90 passed, 4 failed. Three are C2 and C3, which it did not try. The fourth is a control: its crude
    pattern for B6 also read an autolink inside a code span, which must export;
  - `tests/kb`, `test_clear`, `test_converge_never_twice`, `test_horizon`, `test_cli_completion`, `test_cli_next_paste`:
    987 passed; one failure was the repair's; the other failure and the 80 errors were the missing `ssh-keygen`, since
    installed;
  - `test_merge`, `test_trust`, `test_signature`, `test_verify` and `tests/engine/test_kb*`: 785 passed, 4 failed.
- **Existing tests a builder will meet**, all from B9's null `line`; they pass on `main`:
  - `test_ac326_the_manifest_is_the_same_bytes_under_every_python_release`: its golden manifest holds the old lines;
  - four of `tests/engine/test_kbservice_find.py`: `a_field_whose_line_the_view_rewrites…`,
    `a_hit_in_a_root_the_view_cut…`, `every_row_of_stages_counts…`, `the_order_is_taken_over…`.
- **Seen by hand**: `brief`, `find`, `mint --plan` and `status` print U+009B, ESC and BEL of a title as they are. `kb export`
  under `redact` with `history = true` keeps a private path in a retirement's reason. The forms of questions 1 to 4 made
  the two trees differ in an early run of the generator, through `kb.view.cut`, not through a whole export.
- **Closed**: a name cannot hold a quote, which JSON would hide from the gate (`E-NAME-SHAPE`).

## 5. Inferred

- The rows marked "static check only" are read from the source; I did not print those lines.
- B9 and B10: ADR-30.2.5 names `lines`, `bytes` and `range`, not `line`. I read "changes no byte of its file" as covering
  it. ADR-30.2.9 allows sizes only for a root that holds no cut, and no test asks more.
- B5: the test also wants the row's `bytes` equal, so a header that is cut must null them; a refusal needs nothing.
- `ALPHABETS` and `JUDGED` in the static check are my reading of about 80 expressions. Registry keys, scopes and
  addresses are proved by a test; the object ids, refs and fixed words are not.
- I saw the control characters in captured output, and tried no real terminal emulator.

## 6. Not covered

- The full test suite, Windows, macOS and zsh. Of the existing suite-wide checks, only the layout, criteria-coverage and
  read-audit tests ran over the final files (91 passed).
- The extension under `editors/`, `action.yml` and `ci/`, for A and C.
- For B: foreign citations and `open` scopes, `foreign_broken = "mark"`, names the configuration declares, former
  prefixes, `.tessera/moves` lines, entries as a folder's `README.md`, `unicode` slugs, and CRLF files.
- The answers over the file were asked under `remove` alone, and for one form, a link.
- Commands an agent file or a hook prints from a fixed template, unless the static check reads them as a string.
