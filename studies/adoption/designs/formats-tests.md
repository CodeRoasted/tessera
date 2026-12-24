# The tests of `formats`, for the builder and the judge

Written on 2026-12-23 from the contract, before any code. C2 to C9 are `AC-draft-198223-2` to `AC-draft-198223-9`.
The shared fixture is `tests/support/formats.py`.

## The red run, on the code of `main` under this branch
`<python> -m pytest tests/*/test_*formats*.py tests/*/test_*roles*.py tests/registries/test_allocator_passed_over.py -p no:cacheprovider`

`115 failed, 15 passed, 35 errors in 1522.66s`, at `7922d90c` with two workers and a load of 45 on 4 cores. All but one of the 150 red are red for the
contract. That one, `init --plan` beside unnumbered files, met `E-ENGINE-UNREACHABLE` (no engine within 15 s) and passed alone. One more test, of this whole
repository, ran apart: `1 passed in 705.32s`. The mixed folder of C8 was mended after that run, and is red on `[2] == [4]`.
The interpreter was `S/work/venv/bin/python`: `S/venv`, which the rules name, does not exist.

| Reason, from the assertions | Tests | Where |
|---|---|---|
| `E-CONFIG-SCHEMA`, "T6: the template does not end with the literal `.md`" | 95 | every test over a `.rst` or `.adoc` Registry; many stop in the fixture, so pytest prints ERROR |
| `E-CONFIG-SCHEMA`, "unknown key cite_roles" | 16 | the tests of roles |
| the number a file states is granted: 10 for 11, 2 for 4, 2024 for 2025 | 22 | C8 over a Markdown Registry: defect 10 itself, and C9's mint |
| `file_name = "{n:04}-{title}.md"` or none, where `.rst` is expected | 16 | the drafts of `init` and `setup declare` |

**What this run does not prove.** A test that stops at the declaration never ran its later lines. So I ran six files with the suffixes rewritten to
`.md` in a scratch copy: 19 passed, and each of the others failed at a line that Markdown rightly answers otherwise, at a trace of the rewriting, or at a
mistake of mine, since mended.
The tests of roles have no such twin: their later lines have run on no build.

**Green today, on purpose** (guards for who uses none of it): C9's answers and reads, a Markdown Registry that reads no deleted `.rst`, a move or a block
for agents of Markdown alone, an undeclared role, and the seven names of C8 that state no number to come.
`tests/system/test_criteria_coverage.py` is red until the builder takes `Decided, not built` off the eight criteria.

## The faults that each file must catch
| File under `tests/` | Criterion | Faults to plant |
|---|---|---|
| `registries/test_adoption_formats.py` | C2, C5 | the four names kept in `.md`; `eip-1.rst` adopted; a rename offered in `.md`; `move --template` that changes the suffix; `.md` files adopted by a `.rst` Registry |
| `registries/test_history_formats.py` | C2 | deleted `.txt` not read; read as a reuse, so `E-HISTORY-NUMBER`; a living candidate's number recorded removed; a `.md` Registry that reads them too |
| `config/test_declare_formats.py` | C2, C5, C7 | the first format found, not the one with more files; `.rst` on a tie; the limit not printed; a role drafted on two numbers, with a dead number, or counting `0` |
| `citations/test_brief_formats.py` | C3 | the first section title before `Title:`; `Queues: a plan` read as a header; an underline of 3 under 6 characters; `# Notes` as a title; `= ` read after a section or in a block; the own id listed as a citer |
| `registries/test_allocator_formats.py` | C4 | an underline one mark short, or by bytes; `# ` left on a draft; the draft's `next:` in Markdown; the id written at column 3 in `.rst` |
| `citations/test_check_formats.py` | C5 | the Markdown reader left on for sections, links, names or code; the directive named in a `next:`; `document` or `shape` taken |
| `migrations/test_move_formats.py` | C5 | a link rewritten in `.adoc`; Markdown links no longer rewritten; the masked form applied, so an edited move is followed |
| `kb/test_export_formats.py` | C5 | the document exported beside a withheld Entry; the export refused when nothing is withheld |
| `registries/test_agents_formats.py` | C5 | the sentence missing, or in a Markdown repository |
| `citations/test_citations_roles.py` | C6, C7 | the text of a role read; a role in `.md`; a role over two lines; `x:pep:` read; `` `0` `` as an unknown id; case kept; a role rewritten; a removed key read at once |
| `config/test_config_roles.py` | C7 | one role in two Registries, by case; a string in place of a list; the key taken by the Global registry |
| `registries/test_allocator_passed_over.py` | C8 | one ending forgotten; only the first grant; only the working tree; a lost race that reuses its first number; excluded files skipped; a date read as a year; the number barred for its own file |
| `engine/test_service_formats_unused.py` | C9 | one key more in an answer; an undeclared role read; one more file opened by `check` |

Two of the last were planted in a scratch clone, and both were caught: a key added to `brief`, and one document opened by the engine. The second showed a
defect of the test, which failed on any other build because the engine deletes the index of the build before. It is mended: a build that differs by one
comment passes. The judge plants the rest once the code is there.

`test_this_repository_gets_the_bytes_of_the_build_before` compares the graph of this repository (each node and Citation), `check`, `status`, a mint's
plan and one brief for each Registry. **It is a sample where C9 says each Entry**: 967 briefs of 4 to 41 s each, twice, at a load of 50, fit no suite. The
fixture of 50 documents asks for the brief of each. The judge can ask for all 967 on a quiet machine.

## What cannot be tested as written
I chose nothing. Where a test had to run, it says which reading it takes.
1. **C2**, "a second clone that adopts another file at 9 is refused `E-ADOPT-NUMBER-TAKEN`". Under `pep-{n:04}.rst` one path alone states 9, and
   Markdown answers `E-ADOPT-KNOWN` for it (run). The code is tested under `pep-{n:04}-{title}.rst`; under the fixture's template, only that it is refused.
2. **C3 and C6**, "after `tessr registry migrate` to a longer prefix". On `main` that command prints `nothing to migrate`; `tessr fix` rewrites the ids
   (run, and UG-16.4). The tests run both, in that order.
3. **C4**, "two for each character from U+1100 up". The dash of every title line is U+2014, which is above U+1100, so each underline is one mark longer
   than its title. The tests take the sentence as written. If one mark for each was meant, the sentence and `underline` in the test change.
4. **C6**, "`PEP 1` in its text where the Registry reads a space". No key reads a space: `cite_separator` is decided and not built. No test.
5. **C5**, the export's location, "the Registry of that format". Its form is not given: the test asks that the location names the key.
6. **C7**, the line of a role that is not drafted, and **C2**, the line that names the other format. Their words are not given: the tests ask for the
   counts and the ending on one line. "The removal lands alone" names no refusal: the tests ask that the removal alone passes, and is not read before.
7. **C8**, "a Markdown Registry of the default template, `0001-a.md` adopted at 1". Under `{PREFIX}-{n}.md` that file is refused `E-ADOPT-NAME-NUMBER` (run).
   The test takes `{n:04}-{title}.md`, which `setup declare` drafts for the folder.
