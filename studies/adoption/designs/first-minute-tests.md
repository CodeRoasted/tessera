# The tests of `first-minute`, for the judge

Written from `ADR-draft-77aa66-1` and its ten criteria, before any code. C2 to C11 are `AC-draft-77aa66-2` to `AC-draft-77aa66-11`.
143 tests in ten files, then the 40 of the last section. The harness is `tests/support/firstminute.py`: a terminal session that reads whatever is asked,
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

## After the judge: 40 more tests, on the prototype at `a64fd220`
The nine points the contract left open are settled in `first-minute-answers.md`. One run of the eleven files and the coverage test: `25 failed, 205
passed in 201.10s`. Then three tests were corrected; all three stay red. **The 25 red**, each an assertion, are 23 new and the 2 that `DEBT` changes; 17 new ones are guards:

| Rule | Red | What the prototype does |
|---|---|---|
| 1, `adr` beside records | `no`: 7 | drafts an empty `docs/adr`; `links` ignores the folder `links`; the offer says "Markdown file" |
| 2, pages without numbers | `fits`: 4 | `docs/design` is a yes; no line on `docs/adr` of `.txt` |
| 3, links to itself, links that disagree | `fits`: 3, `choose`: 1 | the prefix is barred, and the line says that none gives it |
| 4, numbers passed over | `passed_over`: 5 | `PEP-1` by mint, plan, adoption and draft |
| 5, `.md` | `citations/test_links_alone.py`: 3 | `in 1 of 2 files` |
| 6, the draft built twice | `history`: 2 | 4 judgements, where 2 and 3 are asked |

**The six surviving faults.** Planted again in a copy, four are caught: the tenth (`one_repeat`), a title of `12` for 1, `TECH-73a`, links of a hidden
file. The two others have a test that is red already, so the proof waits for the build: a link under another prefix, `.txt` alone.

- **For the builder.** In `a link under another prefix`, the file names state `REC`, and one link under `XY` bars it (`_read_folder`). The criterion wants
  `2 linked by it`, so the prefix of the names must stand. The count of judgements wraps `Service._judged_draft`: keep that name.
- **Changed**: `DEBT` alone. **Not changed**: the AC-542 tests. The answers say that `init` no longer drafts their `docs/design`, but its files `s1.md` to
  `s3.md` are read by the text they share, so it still does, and they pass. `setup declare` prints no `include` or `held:` line to test. `formats` has a `test_allocator_passed_over.py` too: they meet at the merge.
- **Without a test**: the yes at the root, the names of `counts`, the last line after a
  no to history, a longer list of endings, the forms `they give …` of `links disagree`.
