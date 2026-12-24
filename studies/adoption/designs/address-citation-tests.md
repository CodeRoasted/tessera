# The red tests of `address-citation`

Written from `ADR-draft-4ba790-1` and its criteria, before any code. "C2" is `AC-draft-4ba790-2`, and so on. A test states its criterion by
a `refs:` line. The fixtures' shared part is `tests/support/urls.py`.

## 1. Tests by criterion

| Criterion | File under `tests/` | What it holds |
|---|---|---|
| C2 | `citations/test_brief_url_edges.py` | the brief as text, both doors, the language server, the graph, the directive, the kept index, 21 spellings of a URL, front matter |
| C3 | `config/test_config_urls.py` | 17 wrong templates, the string, the File registry, 3 pairs that one URL cannot tell apart, what is accepted, the longest match |
| C4 | `citations/test_links_urls.py` | the two findings and their `next:`, debt, history, `check_links`, `links.untracked`, 8 paths, the staged tree, `--changed`, a registry move |
| C4, **waits for AC-518** | the same file: the two `test_fix_…` and `test_an_entry_moved_by_hand_…` | `next: tessr fix` run as printed, and the bytes written |
| C5 | `citations/test_citations_elsewhere.py` | the seven ids, the eight refused, the count line, no fetch, the graph, the language server, history, removal, adoption, 11 more links |
| C6 | `kb/test_export_urls.py` | a real repository exported under the five policies, read back as a folder, and the residue |
| C7 | `citations/test_check_urls_undeclared.py` | eight outputs in `fixtures/urls_undeclared/`, recorded at c2e560e7, whose `src/` is main's |
| C8 | `citations/test_check_url_readings.py` | each key added and removed, the debt of a first landing, a new Registry, the three refusals beside another change, the stamp |

## 2. The red run

`python -m pytest <the seven files> -p no:cacheprovider -q -n 2`, 2026-12-23, `src/` unchanged: **103 failed, 2 passed** in 812 s.

- Every failure is the refusal of the key: `E-CONFIG-SCHEMA`, `unknown key urls`, told by the test as "the configuration that declares the
  URLs is refused" or "a right template is refused". No import, fixture or harness error among them.
- The two that pass are guards by their nature: C7's, and C6's export with neither key declared.
- That red says one thing 103 times. So the tests were run again on a scratch copy whose schema accepts the two keys and whose code ignores them: 72
  failed, 33 passed, 780 s. The 72 fail at the assertion of the behaviour: `[]` where an edge or `E-LINK-TARGET` is due, a
  wrong template accepted, seven ids refused. The 33 are the cases where nothing must be read, and the refusals that a declaration and
  a relocation give already for any other key.
- That run and a trial with relative links in place of the URLs showed four faults of the tests, corrected since: `find --follow`
  used though it is not built, a diagnostic awaited for an untracked file, a bump with no identity baseline, a wrong field name.
  The files changed were run again, on the copy and on `src/`.
- Not proved: that a correct build passes. No build exists, and steps after a test's first failure ran only in the relative form.

## 3. The faults each file must catch, for the judge

| Plant this | Caught by |
|---|---|
| the templates left out of the key of the scan's cache | C2, the kept index |
| a bare URL read with its last `.`, `,` or `)`; `{n}` ending inside `1x`; a host compared by its beginning | C2, the spellings |
| a URL read in code, in a raw HTML block, or inside a link's text | C2, the spellings; the row of `0008` |
| a URL edge listed twice for a definition used twice, or beside the Citation of its own text | C2, the brief's text |
| the first template that matches read, not the longest | C3, the last test |
| hosts compared with their case when two templates are compared | C3, the pairs |
| a bare URL judged; a fragment judged; a number with no document judged | C4, the first test; `#nowhere` |
| a bare URL rewritten, by a move or by `fix` | C4, the two moves: the Entry loses its number |
| the new path written raw, or `%20` for the space alone | C4, `0001-c++ wire.md` |
| `links.untracked`, `check_links`, debt or history skipped for a URL | C4, one test each |
| the excuse given to another verdict than `E-CITE-UNKNOWN` | C5, `NOTE-2` and `NOTE-3` |
| the number not compared; another Registry's template or a path taken as elsewhere | C5, `NOTE-50`, `NOTE-52`, `NOTE-53` |
| the whole line or paragraph excused, not the link's text; an image's text excused | C5, `NOTE-40 again`, `NOTE-56` |
| an excused id that starts a fetch, or stands in the graph with `to` null | C5, the counted remote; the Entry's own graph |
| a URL to a withheld or absent Entry kept as an edge, a card or `E-KB-DANGLING` | C6, the first test |
| only the tree's keys read, or only the Default branch's | C8, added and removed, each key |
| the debt of a first landing applied to a finding its templates did not give, or beside another file | C8, the two debt tests |
| a key left out of what a bump compares: **the scratch copy did this** | C8, the bump |
| any new line, key or order in an answer of who declares nothing | C7 |

## 4. What the contract does not let a test decide

1. **`destination` in the graph and in `citations.jsonl`.** C2 and C6 say that it is the URL. Today it is a range of bytes,
   `[27, 39]`, for every link. The tests take either; one must be stated.
2. **The graph and the two limits.** Record 2.3 lists URLs there "as they list a relative link", and says of the same readers that they
   list no edge inside one Entry and none whose text cites it. AC-517 has the graph list both. The links of `NOTE-1` and `NOTE-7` are not
   compared.
3. **C6, last point**: "as on the same tree with neither key declared". There `check` refuses the ungranted id first, so
   the export is `E-KB-CHECK`, not `E-KB-RESIDUE`. The control leaves that line out.
4. **Where the stamp ends** (C8). Its last lines are the Ledgers. The tests read the words at the end of the `configuration:` line of
   `check --verbose`; where the short stamp shows them is not said.
5. **The `next:` of C3** is not written. The tests ask that it names `urls`, and then write a right value themselves.
6. **The count line for one id** is given in the plural alone. The tests read `--json` there.
7. **`tessr find --follow`** (record 2.3) is not built (AC-496): no test.
8. **A folder's URL left and refused** when the new file is no `README.md` (record 2.4) is in no criterion, and has no test.

`tests/system/test_criteria_coverage.py` now refuses the seven criteria, because a test states them while they are marked "Decided, not
built". The builder takes the marks out with the code.
