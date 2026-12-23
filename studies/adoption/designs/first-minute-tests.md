# The tests of `first-minute`, for the judge

Written from ADR-draft-77aa66-1 and its ten criteria, before any code. C2 to C11 are AC-draft-77aa66-2 to AC-draft-77aa66-11.
143 tests in ten files. The harness is `tests/support/firstminute.py`: a terminal session that reads whatever is asked,
the verdict, a pasted command, an audit of every document opened. The trees copy the names of real projects' files.

**Run**, from the clone: `../venv/bin/python -m pytest <the ten files> -p no:cacheprovider -q -n 2`. The pinned tools are in
`S/work/venv`; `S/venv`, which the rules name, does not exist.

## The red run
`src/` was that of main, `0e2b4969`. First run: `128 failed, 14 passed in 840.99s`. Then one test was split, the draft's was given a branch, and the
links tests were given a configuration written by hand; the files and tests changed ran again: `18 failed, 2 passed in 210.92s`.
So 129 are red and 14 green. The 143 were not run together again. Every failure is an assertion, none an import.

| File | Red / all | Reason, as printed |
|---|---|---|
| `doors/test_cli_init_opens.py` (C2) | 10 / 10 | `41 documents read … where names decide`; no `verdict`; first line `init would ask, …` |
| `doors/test_cli_init_no.py` (C3) | 33 / 33 | the terminal opens with `Project name [corpus]`; no `verdict` |
| `doors/test_cli_init_choose.py` (C4) | 9 / 9 | the same; `design` is offered `[Y/n]` as `DN` |
| `doors/test_cli_init_fits.py` (C5) | 22 / 22 | the same; the three names of decision records draft nothing |
| `doors/test_cli_init_doors.py` (C6) | 13 / 13 | the same; `--links is no option of tessr init` |
| `citations/test_links_alone.py` (C7) | 5 / 5 | `#links.alone: unknown key alone`; `--links is no option` |
| `doors/test_cli_links_alone.py` (C8) | 4 / 5 | the same |
| `registries/test_adoption_stated_beside_prefix.py` (C9) | 16 / 24 | `MASTG-TECH-0058.md` adopted as number 1, by path, folder, draft and hook |
| `config/test_declare_format.py` (C10) | 10 / 14 | the folder is declared, exit 0; the shared text is not proposed |
| `doors/test_cli_init_history.py` (C11) | 7 / 8 | nothing asked, no `history:` line; the first landing prints no `notice[horizon]` |

**Weak red.** Most tests of C3 to C5 stop at the missing `verdict`, before their own bar. Only the planted faults below prove the bars.

**Green now, and to stay green** (14): six names that state no number, the file and template of C9 adopted right, `eip-*` withheld, three folders that are no
other format, a folder one of the twelve templates numbers, no history to tell, and the answers of a repository that declares a Registry. These
last are seven recorded texts in `tests/fixtures/links_alone/`, made by main's code: `adopt --plan`, `detect --plan`, `init`, `init --plan`, `check` twice, `status`.

**Red until the marks go**: `test_no_criterion_marked_not_built_has_a_test` fails, since the ten criteria say "Decided, not built" and now
have tests. The builder removes the marks with the build.

## The faults each test must catch
| Fault to plant | Caught by |
|---|---|
| Read documents before the names decide; count hidden or untracked files as documents | `opens`: the four trees, the untracked one |
| Never read (a verdict from names alone) | `opens`: a tree that may hold a yes, the roadmap |
| `<` for `<=` at one in ten; count over Markdown alone; count images or `.yml` | `no`: `tenth-met`, `tenth-missed`, `tenth-35`; the shapes `a-role` and `a-specification-by-issue` |
| `>` for `>=` at half, for format or name | `no`: `format-half`, `name-half`, and their `under` |
| Repeats judged on any one pair, or never | `no`: `repeat-under`, `repeat-over` |
| A date read as a number; a folder's name not read for its `README` or `spec` | `no`: `dated-minutes`, `month-minutes`, `a-folder-each-in-asciidoc`, `a-specification-by-issue` |
| The facts in another order | `no`: the first fact that holds |
| Enter leaves a folder, a hook, a ref or a line of git's configuration; a `next:` that does not run | `no`: Enter changes nothing |
| A recognised name excuses the range; the root is exempt | `choose`: 21 beside 102; `slip-<n>` |
| Two proofs accepted; links counted, not documents; tokens counted; `WSTG-REC` read as `REC`; any number in a title | `fits`: the seven of `UNPROVED` |
| 12 of 25 accepted, or 12 of 24 refused | `fits`: half of the range |
| `index.md` or `_index.md` taken for a record; `README.md` alone refused | `fits`: the empty collection and the pages |
| The project's name asked first, or asked on a no; a door with other words | `doors`: the order, the one question, the first line and `next:` |
| `alone` inferred from an empty configuration; accepted beside a Registry, a Global registry or a Scope | `links_alone`: neither, and both |
| Conflicts or anchors not judged; an id judged; debt that blocks | `links_alone`: a commit is judged |
| A Ledger or a ref created; `setup agents` named; `alone` left by a declaration, or any change of `[links]` let through | `cli_links_alone` |
| The rule judged by neighbours, or in the folder's adoption alone; the prefix matched in any case or inside a word | `beside_prefix`: alone and beside others; `SILENT` |
| `.txt` refused beside a document that can be numbered, or accepted beside a `README.md` | `format`: a document decides |
| The formats written in a message by hand | `format` and `no`: the build's own list, read from its refusal |
| The Horizon asked or moved; one line where two folders need two; a freed number left unnamed | `history`: the deleted file, the command, the notice |

## What the contract leaves open
Nothing was chosen. Where two readings differ, the tests stand clear of both, or accept both.

1. **The repeat's bar.** Section 2.3: "more than one in ten repeats a number of another", but its line says "one repeat in ten is too many". The exact
   tenth is both. Nor is it said whether two documents of one number are one repeat or two.
2. **"18 numbered documents share 6 numbers"**: all that are read, or those that share? In C3's fixture they are equal.
3. **`counts`** has no key names. C2 is tested by its two values. **`folder`** is not given for the root or for one file.
4. **Ties**: which folder is `nearest:`, or held, when two hold as many documents (C3's `book/a`, `book/b`, `book/c`).
5. **"Between separators"** (section 2.7) lists none. Only `-` and the ends are tested.
6. **The yes of a recognised name** has no whole line, nor has a yes for records at the root: that yes is not tested.
7. **After a no to the history question** in a tree of one folder: the exit code and the last line are not given.
8. **The first file named** by `E-DECLARE-FORMAT` for `jep/<n>/README.org` is not given.
9. **A build that holds `.rst`** does not exist. The tests follow the build they run on, so that half of C3 and C10 is unproved until one does.

Not tested here: the thirty trees, the ten projects outside them, and a reader who foretells (the design's proofs 1 to 3).
