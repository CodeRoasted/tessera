# Four slow readings of `tessr check`, repaired

Written on 2026-12-23, on `origin/main` at `eac7a81f`, in one Linux container of 4 cores, Python 3.13.18.

The four readings, D7 to D10, now take time in proportion to the document. The old reader and the new one gave the same
result on every document compared: 24,000 generated ones and the 192 markdown files of this repository. Two further
readings of the same kind were found and are not repaired (last section).

## Verified

### Time, before and after

Processor time of the function alone, the least of 3 runs, at the sizes of the red tests. "Before" is `origin/main`.

| | Reading | Size | Before | After | 4 times the size, before | After |
|---|---|---|---|---|---|---|
| D7 | `scan_line`, links on one line | 1,000, then 4,000 | 0.031 s, 0.486 s | 0.001 s, 0.005 s | 15.7 times | 3.9 times |
| D8 | `parse`, definitions in a row | 1,500, then 6,000 | 0.086 s, 1.170 s | 0.017 s, 0.073 s | 13.5 times | 4.2 times |
| D9 | `parse`, each definition after a paragraph | 1,500, then 6,000 | 0.145 s, 1.779 s | 0.036 s, 0.156 s | 12.3 times | 4.3 times |
| D10 | `written_links`, a link on each line | 1,000, then 4,000 | 0.125 s, 1.933 s | 0.010 s, 0.039 s | 15.5 times | 4.1 times |

The whole command `tessr check`, engine start included, in a throwaway repository with a local bare remote, the document
written in `docs/adr/REC-4.md`. Two runs each. The test suite ran on the same machine, so these are rough.

| | Size | Before | After |
|---|---|---|---|
| D7 | 5,000 links, 70 kB | 3.3 s, 3.4 s | 1.7 s, 1.4 s |
| D7 | 10,000 links, 140 kB | 8.4 s, 9.1 s | 2.3 s, 2.4 s |
| D8 | 4,000 definitions, 54 kB | 5.3 s, 5.6 s | 1.8 s, 2.1 s |
| D8 | 8,000 definitions, 110 kB | 19.1 s, 16.9 s | 2.5 s, 3.1 s |
| D9 | 2,000 definitions, 42 kB | 4.4 s, 4.3 s | 2.2 s, 2.2 s |
| D9 | 4,000 definitions, 86 kB | 10.0 s, 10.3 s | 2.8 s, 2.7 s |
| D10 | 3,000 lines, 30 kB | 4.1 s, 4.0 s | 2.0 s, 1.8 s |
| D10 | 6,000 lines, 60 kB | 12.0 s, 11.4 s | 2.3 s, 2.1 s |
| plain prose | 3,000 paragraphs, 87 kB | 1.6 s, 1.7 s | 1.8 s, 1.8 s |
| plain prose | 6,000 paragraphs, 174 kB | 2.3 s, 2.1 s | 2.5 s, 2.4 s |

In each of the 10 cases the four runs, two before and two after, gave the same exit code and the same output. The small
difference on prose did not hold up: 6 alternating scans of 70 files of this repository and a page of prose took 2.77 to
3.23 s of processor time before and 2.73 to 3.27 s after.

### What changed

| | Commit | Lines | Change |
|---|---|---|---|
| tests | `c297b80` | the two test files, unchanged from `kleio/search-main` | red on `origin/main`'s source |
| D7 | `789b35e` | `citations.py`, +8 -2 | `scan_line` sorts the excluded ranges and reads each once, since tokens come left to right |
| D8 | `653f0f2` | `markdown.py`, +33 -30 | `_take_references` joins the paragraph once and reads each definition at its offset |
| D9 | `e8e0401` | `markdown.py`, +1 -1 | `finalize` drops the emptied paragraph as its parent's last child |
| D10 | `8432136` | `markdown.py`, +2 -7 | `written_links` finds a link's line by bisection |

No dependency and no public name is added. `parse_reference`, which only `markdown.py` calls, takes one more optional
parameter, `position`; its result's `consumed` is now an offset in the whole content, the same number at position 0.

The four red tests, run on each commit in turn:
`python3 -m pytest -q -p no:cacheprovider tests/citations/test_citations_time.py tests/documents/test_markdown_time.py`

| Commit | Result |
|---|---|
| `c297b80` (tests alone) | 4 failed: 15.6, 12.5, 12.6 and 16.8 times as long |
| `789b35e` (D7) | 3 failed, 1 passed |
| `653f0f2` (D8) | 2 failed, 2 passed |
| `e8e0401` (D9) | 1 failed, 3 passed |
| `8432136` (D10) | 4 passed |

### The same result

One script read every document with the source of `origin/main`, then with this branch's, in two processes, and compared
a digest of 9 readings: `parse` with and without tables (the whole block tree, reference map and definitions),
`written_links`, `masked_form`, `top_headings`, `read_parse`, `scan`, `evidence_of`, and `scan_line` with random ranges
(empty, overlapping, out of order).

| Documents | Holding | Readings compared | Documents that differ |
|---|---|---|---|
| 24,000 generated, seeds 0 to 23999, 21.5 MB | 134,002 links, 40,981 definitions, 215,629 citations, 10,895 tables, 58,813 quotes, 33,794 list items | 216,000 | 0 |
| every markdown file of this repository at `8432136`, 192 files, 5.1 MB | 455 links, 5 definitions, 6,546 citations | 1,728 | 0 |

The generated documents nest links, code spans, definitions, tables, quotes and lists in each other, with front matter,
merge conflicts, `tessr` directives and the three line endings in some.

**The comparison can fail.** Seven faults, each planted alone in a copy of the new source, over seeds 0 to 699:

| Fault planted | Documents that differ, of 700 |
|---|---|
| D7: a range that only touches the token's end excludes it | 293 |
| D7: the last range's end is kept, not the furthest | 333 |
| D8: an offset at a line's start read as the line before | 485 |
| D8: the footnote test reads the paragraph's first line only | 13 |
| D8: a definition always takes one line | 104 |
| D9: the first child is dropped, not the last | 147 |
| D10: a link's position read one character late | 571 |

The second fault shows only in the random ranges: the parser never produced ranges that reveal it.

### The tests of citations, documents and foundation

No failure on `8432136`, so there is none to look for on `origin/main`.

| Command, over `tests/citations tests/documents tests/foundation` | Result |
|---|---|
| `python3 -m pytest -q -n 3 --dist worksteal -p no:cacheprovider -m "not slow" -rfEs` | 2843 passed, 13 skipped, 2 xfailed |
| `python3 -m pytest -q -m slow -p no:cacheprovider -rfEs` | 8 passed |

The skips: 8 tests of Windows, 2 for the shells `fish` and `zsh`, 2 for a Python on Unicode 15.0.0, and 1 of a file
that a reader holds open, which POSIX replaces. `pytest-xdist` 3.8.0, the repository's pin, was installed in the
container for the run. The same run on `origin/main` was stopped at about 47 %, with no failure until then, to leave
time for the branch's.

`tessr check`, run with this branch's source in a throwaway clone of a local mirror, this report included:
`✓ 0 findings`.
`ruff` did not run: the container has 0.16.9 and the repository requires 0.17.3.

## Inferred

- **D9 drops the right block.** A parent takes a new child only once its last one is closed, so the block being closed
  is always the last. This was read in the code; the comparison agrees.
- **D8 at the end of the content.** The old `_source_position` had a case for an offset past the last line. No
  definition can produce one, since each of its offsets stops before a line end, so that case is gone.

## Not covered

- **Two more readings take time in the square of the document**, and are left as they were, being outside D7 to D10:
  - `markdown.py:654`, `siblings.index`, for underlined headings (`Title`, then `===`): 0.100 s for 1,500 and 1.328 s
    for 6,000.
  - `citations.py:585`, in `scan`, for ids of another repository (`kb::…`) on a line of many links: 0.030 s for 500 and
    0.337 s for 2,000.
- The comparison script is not committed, so its seeds cannot be replayed from this branch.
- The times of the whole command were not repeated on an idle machine.
- The other domains' tests, Windows and macOS were not run.
- `tests/support/hint_reference.py` holds its own copy of the old `scan_line`; it is a test reference and is unchanged.
