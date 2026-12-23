# Judgement of the four linear readings of markdown

Written on 2026-12-23 by the judge, who wrote none of the change. Subject: `claude/tessr-check-performance-u0b7sp` at
`1ba47c9`, five commits and a report over `origin/main` at `eac7a81`. One Linux container of 4 cores, Python 3.13.

## Verdict

**Accepted.** No document was found on which a reading differs, and the four readings now take time in proportion. No
product code needs to change.

One gap, which does not hold up the change: the branch adds time tests only, and the existing tests missed eight of
the ten faults I planted that a document can show (section 3). The missing tests, 31 cases in two files, are on this
branch; they should land with the change.

`origin/main` has since moved to `1c8aa0b`. That move changes no Python file, so the judgement holds for it.

## Verified

### 1. The comparison, written before reading the author's

Written after reading the source it judges and before opening the author's tests and report. One check in it was
corrected after a first run, and both trees were read again in full. One process per source tree reads the same documents and writes one digest per document; the digests are compared. A
digest covers, with and without tables: every field of every block of the tree (kind, lines, columns, texts, ends,
open or closed) and each block's parent, the reference map in its order, the definitions, the source lines,
`written_links`, the inline reading of each paragraph with its code spans and where each character comes from. Then
`markdown_code`, `top_headings`, `masked_form` (positions in bytes), `redirect`, `scan` as markdown and as text,
`evidence_of`, `markdown_links` and `markdown_scope`.

| Cases | Count | Differ |
|---|---|---|
| generated documents, seeds `judge-uca9w2-0` to `39999` | 40,000 | 0 |
| lines with random excluded ranges (empty, reversed, overlapping, past the end), four patterns each | 80,000 | 0 |
| the 652 examples of the CommonMark 0.31.2 specification, each in 7 forms (as is, CR LF, CR, in a quote, in an item, after and before definitions) | 4,564 | 0 |
| every markdown file of the repository | 192 | 0 |

`cmp main.t head.t && echo IDENTICAL` printed `IDENTICAL`, on 124,756 lines.

The repository does not hold the specification's examples; they come from the npm package `commonmark-spec` 0.31.2.

What the 44,756 documents held, counted on `origin/main` with tables: 14,164 with at least one definition, of which
6,584 with two or more; 6,967 with a destination and 4,516 with a title on a later line; 8,476 paragraphs left opening
with `[` after a definition, mostly definitions that fail part way; 979 quotes and 1,082 items left empty; 24,811 with a
CR; 13,975 with a NUL (which `scan` does not read when it is near the start).

### 2. The diff, line by line

| What could be wrong | Finding |
|---|---|
| D9, `children.pop()`: is the closed paragraph always the last child? | Yes. With an assertion planted in a copy, 100,000 generated documents, read twice each, dropped 28,944 emptied paragraphs and none was not the last. A table, which appends itself without `add_child`, closes its paragraph first. |
| D8, `_source_position` lost its case for an offset past the end | Not reachable: over 100,000 documents, an assertion that the offset lies within the content never failed. A destination or a title always stops before the last line feed. |
| D8, `content` is now the whole paragraph, not what is left of it | The patterns used have no look-behind and no `^`, and `$` sees the same end. Nothing before the position is read. |
| D8, `bisect_left(starts, consumed)` | `consumed` is always the start of a line or the end of the content, so it counts the lines taken exactly. |
| D7, the ranges are sorted | Order is assumed only of the tokens, which `search` yields left to right with growing ends. The caller's list is copied, not reordered. |
| D10 | `bisect_right(starts, x) - 1` is the old `max(index where start <= x)`, `starts` being strictly growing. |

**Time**, processor time of the function, least of 3 runs, before then after:

| Shape | 500 | 1,000 | 2,000 | 4,000 |
|---|---|---|---|---|
| D7, links on one line | 0.0064, 0.0005 | 0.0243, 0.0009 | 0.0944, 0.0019 | 0.3674, 0.0037 |
| D8, definitions in a row | 0.0094, 0.0040 | 0.0288, 0.0081 | 0.0987, 0.0168 | 0.3788, 0.0344 |
| D9, each definition after a paragraph | 0.0157, 0.0165 | 0.0485, 0.0479 | 0.1612, 0.0751 | 0.5751, 0.1572 |
| D10, a link on each line | 0.0228, 0.0033 | 0.0864, 0.0066 | 0.3372, 0.0134 | 1.3212, 0.0282 |

**No cost moved elsewhere.** The three places that could have taken it, before then after, at 4,000: a line of ranges
and no id, 0.0007 and 0.0008 s; paragraphs opening with `[` that hold no definition, 0.0391 and 0.0429 s; one such
paragraph of 4,000 lines, 0.0129 and 0.0131 s.

**Ordinary documents**: the 192 files of this repository, scanned by each tree in turn, 8 rounds: median 2.70 s before
and 2.84 s after, least 2.28 s and 1.98 s, with the test suite running beside. On the quiet machine, 4 scans each:
1.84 to 1.92 s before, 1.85 to 1.98 s after. No difference larger than the noise, which is about 5 %.

### 3. Faults planted

Eleven faults of my own, each alone in a copy of the branch. "Comparison": documents or lines that differ, over 1,000
documents and 2,000 lines. "Engine-free tests": the 11 test files of the branch that start no engine and read
markdown (166 tests). "New tests": the 31 cases of this branch.

| Fault | Comparison | Engine-free tests | New tests |
|---|---|---|---|
| F1 ranges not sorted | 18 documents, 488 lines | pass | 2 fail |
| F2 a token touching a range's end is excluded | 6, 38 | pass | 2 fail |
| F3 one range read per token | 8, 592 | pass | 2 fail |
| F4 the line after a definition is swallowed | 307 | 1 fails | 19 fail |
| F5 a failed definition returns before the paragraph is cut | 217 | pass | 9 fail |
| F6 the same for a footnote | 15 | pass | 3 fail |
| F7 an indented label placed at the line's start | 0 | pass | pass |
| F8 an emptied paragraph kept in a quote or an item | 53 | pass | 4 fail |
| F9 line starts counted in bytes | 208 | pass | 4 fail |
| F10 a position at a line's end goes to the next line | 335 | pass | 4 fail |
| F11 the column of the first line used for all | 230 | pass | 19 fail |

A twelfth, reading every definition after the second at the second's place, never ends, so any test of three
definitions catches it; it was left out of the table.

F7 changes nothing any document can show: the block reader removes the leading spaces before the text gets there. An
assertion of that held over 20,000 documents.

**The branch's engine-backed tests catch one more, F3.** The nine faults that passed the engine-free tests were planted
together, and the 108 test files of the three directories that write a link or a definition were run on them. The run
was interrupted for time near its end: 1,772 passed, 6 failed. Four of the six fail without any fault too, for want of
the repository's history in the copy. The other two (`test_links.py::test_ac171_links_written_in_an_unjudged_registry…`
and `test_check_worktree_staged.py::test_the_working_tree_gives_the_staged_findings…`) pass on the unfaulted copy; run
on each fault alone, F3 fails both and the other eight pass both.

So of the ten faults a document can show, the branch's tests catch F4 and F3, my comparison catches all ten, and
**eight (F1, F2, F5, F6, F8, F9, F10, F11) were caught by the comparison alone**. The new tests catch all ten.

The missing tests are `tests/documents/test_markdown_definitions.py` and `tests/citations/test_citations_excluded.py`.
They pass on `origin/main` too (`31 passed`), so they state what was already true. `ruff` 0.17.3, the repository's pin,
passes on them and on the branch, where the author could not run it. `tessr check` with the branch's source, in a clone
of a local mirror, on the commit that adds them: `✓ 0 findings`.

### 4. The two readings named and not repaired

**No user meets either in a document written by hand.** Whole `tessr check` with the branch's source, engine start
included, in a throwaway repository with a local bare remote, two runs each; plain prose of 81 kB takes 0.72 and 0.79 s.

| Reading | Document | One scan | `tessr check` |
|---|---|---|---|
| `siblings.index`, underlined headings | a changelog of 300 underlined releases, 15 kB | 0.059 s | 0.72, 0.73 s |
| | 1,500 headings, 16 kB | 0.114 s | 1.01, 0.96 s |
| | 6,000 headings, 66 kB | 1.106 s | 4.71, 4.77 s |
| | 12,000 headings, 132 kB | 5.280 s | not run |
| ids of another repository in `scan` | 50 lines of 40 links and 40 ids each, 40 kB | 0.040 s | 0.78, 0.82 s |
| | one line of 500 of each, 10 kB | 0.023 s | 0.85, 0.85 s |
| | one line of 2,000 of each, 40 kB | 0.355 s | 1.36, 1.33 s |
| | one line of 8,000 of each, 160 kB | 3.577 s | 5.94, 4.89 s |

In this repository the most underlined headings in a file is 4. The first is the likelier one to be met, by a generated
file of several thousand underlined headings, where it costs seconds; it is worth the same small repair one day, but
not in this change. The second needs thousands of links and of foreign ids on one line.

Two more of the same kind, which the report does not name, both there before the change: `evidence_of`, read by a
draft, for links and ids written with a space on one line (0.165 s for 2,000 of each), and `_parse_close_bracket`,
for unclosed `[` before links in one paragraph (0.078 s for 2,000).

### 5. The tests of the three directories, on the branch

| Command, over `tests/citations tests/documents tests/foundation` | Result |
|---|---|
| `pytest -q -n 6 --dist worksteal -m "not slow" -p no:cacheprovider` | 2843 passed, 13 skipped, 2 xfailed |
| `pytest -q -m slow -p no:cacheprovider` | 8 passed |

These are the counts the author reports. Nothing failed, so nothing was run again on `origin/main`.

## Inferred

- That the four readings are linear beyond 4,000: no pass over a whole paragraph or its siblings is left per link in
  the four functions, and the times double with the size.
- That no reader outside the ones compared is affected: `parse_reference` and `_source_position` are called in
  `markdown.py` alone, and `scan_line` leaves its caller's list as it was.

## Not covered

- The end of the run of the nine faults together, interrupted; and one fault can hide another in such a run, so a test
  that catches one of the eight alone may exist.
- The other test directories, Windows and macOS.
- The time of the whole `tessr check` before and after, for the four shapes: only the functions were timed.
- Python 3.12, the oldest version the package takes.
- The comparison's scripts are not committed: the generator and the faults live in the session's scratch. The new tests
  hold what they found.
