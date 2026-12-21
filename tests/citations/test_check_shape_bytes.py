"""AC-591's clauses that `tessr check` judges: an Entry capped in bytes (`max_bytes`), each direct child section in
bytes (`section_max_bytes`, or a declared section's own `max_bytes`), and the Entry's direct child sections in number
(`max_sections`), a byte counted as UTF-8 with one for each line break (ADR-21). Every expected count is
`support.capped.count`, the contract's, so a fixture's text is built to its count before the build reads it."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from support.capped import HEADING_COLUMN, TITLE_COLUMN, block, count, entry, lines_of, names
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

NOTES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "caps"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

CAPS = """
[registries.notes.shape]
max_bytes = 400
section_max_bytes = 120
max_sections = 3

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_bytes = 200
"""

NOTE_1 = "docs/notes/NOTE-1.md"
TITLE = "# NOTE-1 — One"
AT_TITLE = f"{NOTE_1}:1:{TITLE_COLUMN}"


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def capped_repo(world, registries: str = NOTES + CAPS, name: str = "caps") -> Path:
    """AC-591's repository: `notes` under the three caps and its `Context` section's own, NOTE-1 committed within
    every one of them."""
    return local_repo_with(world, {NOTE_1: TITLE + "\n\nShort.\n"}, registries=registries, name=name)


def staged(world, repo: Path, rel: str, text: str):
    write_lf(repo / rel, text)
    world.git(repo, "add", "--", rel)
    return world.tessr(repo, "check", "--tree", "staged", "--json")


def heading_at(text: str, heading: str) -> int:
    """The 1-based line of `heading` in `text`."""
    return text.replace("\r\n", "\n").split("\n").index(heading) + 1


# -- The Entry -------------------------------------------------------------------------------------------------------

def test_ac591_an_entry_of_401_bytes_is_refused_at_its_title_naming_max_bytes_400_and_401(world):
    repo = capped_repo(world)
    text = entry(TITLE, 401)
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_TITLE)]), refused.out
    error = errors_of(refused)[0]
    assert names(error, "max_bytes", 400, 401), error


def test_ac591_an_entry_of_400_bytes_followed_by_blank_lines_passes(world):
    repo = capped_repo(world)
    text = entry(TITLE, 400) + "\n\n\n"
    assert count(text) == 400
    passed = staged(world, repo, NOTE_1, text)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


def test_ac591_an_entry_of_401_bytes_in_the_working_tree_is_an_unfinished_finding(world):
    """The working tree allows the finding as unfinished, and `tessr check` exits 1, as AC-298 rules for every
    finding a commit refuses."""
    repo = capped_repo(world)
    write_lf(repo / NOTE_1, entry(TITLE, 401))
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    payload = drafted.json()
    assert (drafted.code, payload["errors"],
            [(item["code"], item["location"]) for item in payload.get("unfinished", [])]) == \
        (1, [], [("E-SHAPE-BYTES", AT_TITLE)]), drafted.out
    text = world.tessr(repo, "check", "--tree", "worktree")
    assert text.code == 1, text.out + text.err
    assert f"tessr: notice[unfinished]: E-SHAPE-BYTES: {AT_TITLE}: " in text.err, text.err


# -- A section ---------------------------------------------------------------------------------------------------------

def notes_section(size: int) -> str:
    """`## Notes` of `size` bytes, a subsection `### Detail` among them."""
    sub = block("### Detail", 30)
    head = "## Notes\n\n"
    filler = size - count(head + "y\n\n" + sub) + 1
    text = head + "y" * filler + "\n\n" + sub
    assert count(text) == size, (count(text), size)
    return text


@pytest.mark.parametrize("size,refused", [(120, False), (121, True)])
def test_ac591_a_section_is_capped_by_section_max_bytes_its_subsections_included(world, size, refused):
    repo = capped_repo(world)
    text = entry(TITLE, 300, notes_section(size))
    line = heading_at(text, "## Notes")
    result = staged(world, repo, NOTE_1, text)
    if not refused:
        assert (result.code, errors_of(result)) == (0, []), result.out
        return
    assert (result.code, located(result)) == (1, [("E-SHAPE-BYTES", f"{NOTE_1}:{line}:{HEADING_COLUMN}")]), result.out
    assert names(errors_of(result)[0], "section_max_bytes", 120, 121), errors_of(result)[0]


@pytest.mark.parametrize("size,refused", [(200, False), (201, True)])
def test_ac591_a_declared_section_is_capped_by_its_own_max_bytes(world, size, refused):
    repo = capped_repo(world)
    text = entry(TITLE, 350, block("## Context", size, lines=4))
    line = heading_at(text, "## Context")
    result = staged(world, repo, NOTE_1, text)
    if not refused:
        assert (result.code, errors_of(result)) == (0, []), \
            f"Context's own max_bytes, 200, stands in place of section_max_bytes, 120: {result.out}"
        return
    assert (result.code, located(result)) == (1, [("E-SHAPE-BYTES", f"{NOTE_1}:{line}:{HEADING_COLUMN}")]), result.out
    error = errors_of(result)[0]
    assert names(error, "max_bytes", 200, 201) and not names(error, "section_max_bytes"), error


@pytest.mark.parametrize("size,refused", [(200, False), (201, True)])
def test_ac591_a_second_context_heading_is_bound_by_the_declared_max_bytes_not_section_max_bytes(world, size, refused):
    """A first `## Context` of 40 bytes, then a second `## Context` of `size` bytes: at 200 it holds no byte finding,
    which `section_max_bytes = 120` would give it; at 201 it is refused at its own heading by the declared
    `max_bytes`."""
    repo = capped_repo(world)
    text = entry(TITLE, 330, block("## Context", 40), block("## Context", size, lines=4))
    line = [n for n, written in enumerate(text.split("\n"), 1) if written == "## Context"][1]
    result = staged(world, repo, NOTE_1, text)
    sized = [error for error in errors_of(result) if error["code"] == "E-SHAPE-BYTES"]
    if not refused:
        assert sized == [], result.out
        return
    assert [error["location"] for error in sized] == [f"{NOTE_1}:{line}:{HEADING_COLUMN}"], result.out
    assert names(sized[0], "max_bytes", 200, 201) and not names(sized[0], "section_max_bytes", 120), sized[0]


# -- The sections ----------------------------------------------------------------------------------------------------

def sections(n: int) -> list[str]:
    """`n` direct child sections, each holding a subsection of its own."""
    return [f"## Part {k}\n\nText {k}.\n\n### Below {k}\n\nMore {k}." for k in range(1, n + 1)]


def test_ac591_four_direct_child_sections_are_refused_at_the_title_naming_max_sections_3_and_4(world):
    repo = capped_repo(world)
    refused = staged(world, repo, NOTE_1, "\n\n".join([TITLE, "Lead.", *sections(4)]) + "\n")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-SECTIONS", AT_TITLE)]), refused.out
    assert names(errors_of(refused)[0], "max_sections", 3, 4), errors_of(refused)[0]


def test_ac591_three_direct_child_sections_pass_whatever_headings_they_hold_below(world):
    repo = capped_repo(world)
    passed = staged(world, repo, NOTE_1, "\n\n".join([TITLE, "Lead.", *sections(3)]) + "\n")
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


# -- The unit --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("accents,refused", [(1, False), (2, True)])
def test_ac591_a_line_holding_e_acute_counts_it_as_two_bytes(world, accents, refused):
    """399 bytes of ASCII, then `accents` of its `x` replaced by `é`: 400 bytes for one, 401 for two, though the
    characters stay 399."""
    repo = capped_repo(world)
    ascii_text = entry(TITLE, 399)
    text = ascii_text.replace("p", "é", accents)
    assert (count(text), len("\n".join(lines_of(text)))) == (399 + accents, 399 - 2)
    result = staged(world, repo, NOTE_1, text)
    expected = [("E-SHAPE-BYTES", AT_TITLE)] if refused else []
    assert (result.code, located(result)) == (int(refused), expected), result.out
    if refused:
        assert names(errors_of(result)[0], 400, 401), errors_of(result)[0]


@pytest.mark.parametrize("size", [400, 401])
def test_ac591_crlf_line_endings_count_as_lf_and_every_tree_gives_one_verdict(world, size):
    """NOTE-1 of `size` bytes written with `\\r\\n`: the working tree, the staged tree and the commit judge it as its
    `\\n` twin, which a `\\n` copy in a second repository confirms."""
    lf = entry(TITLE, size, lines=12)
    crlf = lf.replace("\n", "\r\n")
    assert count(crlf) == count(lf) == size and len(crlf.encode("utf-8")) > size + 10
    verdicts = {}
    for ending, text in (("crlf", crlf), ("lf", lf)):
        repo = capped_repo(world, name=f"unit-{ending}")
        (repo / NOTE_1).write_bytes(text.encode("utf-8"))
        worktree = world.tessr(repo, "check", "--tree", "worktree", "--json").json()
        world.git(repo, "add", "--", NOTE_1)
        blob = world.git(repo, "hash-object", "--no-filters", "--", NOTE_1).strip()
        assert world.git(repo, "rev-parse", f":{NOTE_1}").strip() == blob, f"the staged blob is the bytes written ({ending})"
        stage = world.tessr(repo, "check", "--tree", "staged", "--json")
        sha = world.commit_all(repo, f"NOTE-1 of {size} bytes, {ending}")
        commit = world.tessr(repo, "check", "--tree", sha, "--json")
        verdicts[ending] = ([(e["code"], e["location"]) for e in worktree.get("unfinished", [])],
                            located(stage), located(commit))
    refused = [("E-SHAPE-BYTES", AT_TITLE)] if size == 401 else []
    assert verdicts["crlf"] == verdicts["lf"] == (refused, refused, refused), verdicts


LINE_CAPPED = NOTES + "\n[registries.notes.shape]\nmax_lines = 3\n"


def test_ac591_a_paragraph_of_401_bytes_on_one_line_is_refused_by_max_bytes_where_a_line_cap_passes_it(world):
    """NOTE-1 is three lines, its title, a blank and one paragraph, 401 bytes in all: `max_lines = 3` passes it and
    `max_bytes = 400` refuses it."""
    text = entry(TITLE, 401)
    assert len(lines_of(text)) == 3
    by_lines = capped_repo(world, LINE_CAPPED, name="by-lines")
    passed = staged(world, by_lines, NOTE_1, text)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
    by_bytes = capped_repo(world, LINE_CAPPED + "max_bytes = 400\n", name="by-bytes")
    refused = staged(world, by_bytes, NOTE_1, text)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_TITLE)]), refused.out


# -- A heading row ---------------------------------------------------------------------------------------------------

TASKS = "docs/tasks.md"
ROWS = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "rows"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]
max_bytes = 400
section_max_bytes = 120
max_sections = 3
"""
ROW_TITLE = "## JOB-1 — One"
HEAD = "# Tasks\n\n"
NEXT_ROW = "\n## JOB-2 — Two\n\nShort.\n"
"""A second row, within every cap, after the judged one: a row ends where the next begins."""


def heading_row_cases() -> list:
    sub = [f"### Part {k}\n\nText {k}." for k in range(1, 5)]
    return [
        pytest.param(entry(ROW_TITLE, 401), [("E-SHAPE-BYTES", ROW_TITLE, ("max_bytes", 400, 401))], id="row-bytes"),
        pytest.param(entry(ROW_TITLE, 400), [], id="row-at-its-cap"),
        pytest.param(entry(ROW_TITLE, 300, block("### Notes", 121)),
                     [("E-SHAPE-BYTES", "### Notes", ("section_max_bytes", 120, 121))], id="section-bytes"),
        pytest.param(entry(ROW_TITLE, 300, block("### Notes", 120)), [], id="section-at-its-cap"),
        pytest.param("\n\n".join([ROW_TITLE, "Lead.", *sub]) + "\n",
                     [("E-SHAPE-SECTIONS", ROW_TITLE, ("max_sections", 3, 4))], id="sections"),
        pytest.param("\n\n".join([ROW_TITLE, "Lead.", *sub[:3], "#### Deeper\n\nBelow."]) + "\n", [],
                     id="three-sections"),
    ]


@pytest.mark.parametrize("row,expected", heading_row_cases())
def test_ac591_a_heading_row_is_the_entry_rooted_at_its_heading_its_child_headings_its_sections(world, row, expected):
    repo = local_repo_with(world, {TASKS: HEAD + "## JOB-1 — One\n\nShort.\n" + NEXT_ROW}, registries=ROWS,
                           name="rows")
    text = HEAD + row + NEXT_ROW
    result = staged(world, repo, TASKS, text)
    want = [(code, f"{TASKS}:{heading_at(text, heading)}:{heading.index(' ') + 2}") for code, heading, _ in expected]
    assert (result.code, located(result)) == (int(bool(expected)), want), result.out
    for error, (_, _, words) in zip(errors_of(result), expected):
        assert names(error, *words), error


# -- A table row -----------------------------------------------------------------------------------------------------

TABLE = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "table"

[registries.tasks]
prefix = "ROW"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"

[registries.tasks.shape]
max_bytes = 80
"""
TABLE_HEAD = "# Tasks\n\n| ID | Title |\n|---|---|\n"


def table_row(size: int) -> str:
    start = "| ROW-1 | "
    row = start + "t" * (size - len(start) - 2) + " |"
    assert len(row.encode("utf-8")) == size
    return row


@pytest.mark.parametrize("size,refused", [(80, False), (81, True)])
def test_ac591_a_table_row_is_capped_by_max_bytes_its_line_ending_excluded(world, size, refused):
    repo = local_repo_with(world, {TASKS: TABLE_HEAD + "| ROW-1 | One |\n"}, registries=TABLE, name="table")
    result = staged(world, repo, TASKS, TABLE_HEAD + table_row(size) + "\n")
    if not refused:
        assert (result.code, errors_of(result)) == (0, []), result.out
        return
    assert (result.code, [code for code, _ in located(result)]) == (1, ["E-SHAPE-BYTES"]), result.out
    assert errors_of(result)[0]["location"].startswith(f"{TASKS}:5:"), f"refused at the row, line 5: {result.out}"
    assert names(errors_of(result)[0], "max_bytes", 80, 81), errors_of(result)[0]



@pytest.mark.parametrize("size,refused", [(80, False), (81, True)])
def test_ac591_a_table_row_counts_utf8_bytes_and_excludes_a_crlf_line_ending(world, size, refused):
    """The unit on a table row: `é` counts 2 bytes, and a `\\r\\n` ending is a line ending, excluded like `\\n`."""
    repo = local_repo_with(world, {TASKS: TABLE_HEAD + "| ROW-1 | One |\n"}, registries=TABLE, name="table")
    start = "| ROW-1 | "
    row = start + "é" * 10 + "t" * (size - len(start) - 20 - 2) + " |"
    assert len(row.encode("utf-8")) == size and len(row) == size - 10
    (repo / TASKS).write_bytes((TABLE_HEAD + row + "\n").replace("\n", "\r\n").encode("utf-8"))
    world.git(repo, "add", "--", TASKS)
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    if not refused:
        assert (result.code, errors_of(result)) == (0, []), result.out
        return
    assert (result.code, [code for code, _ in located(result)]) == (1, ["E-SHAPE-BYTES"]), result.out
    assert names(errors_of(result)[0], "max_bytes", 80, 81), errors_of(result)[0]

# -- With the line caps ----------------------------------------------------------------------------------------------

def test_ac591_an_entry_over_both_max_lines_and_max_bytes_is_refused_by_each_at_its_title(world):
    repo = capped_repo(world, NOTES + "\n[registries.notes.shape]\nmax_lines = 10\nmax_bytes = 400\n", name="both")
    text = entry(TITLE, 401, lines=12)
    assert len(lines_of(text)) == 14
    refused = staged(world, repo, NOTE_1, text)
    assert (refused.code, sorted(located(refused))) == (1, [("E-SHAPE-BYTES", AT_TITLE), ("E-SHAPE-LINES", AT_TITLE)]), \
        refused.out


# -- The count, as a law ---------------------------------------------------------------------------------------------

WORDS = ("alpha", "beta", "é", "ü", "€", "中文", "𝄞", "x", "  y", "z  ")
"""A line's pieces: ASCII, 2-, 3- and 4-byte characters, and spaces leading and trailing a word."""
LAW = NOTES + "\n[registries.notes.shape]\nmax_bytes = 300\nsection_max_bytes = 100\n"
DRAWS = 24


def drawn_line(draw: random.Random) -> str:
    return " ".join(draw.choice(WORDS) for _ in range(draw.randint(1, 6))).rstrip() or "w"


def drawn_entry(draw: random.Random, number: int) -> str:
    """An Entry of random lines, blank lines and sections, its line endings `\\n` or `\\r\\n` at random."""
    lines = [f"# NOTE-{number} — Drawn {number}", ""]
    for _ in range(draw.randint(1, 4)):
        lines += [drawn_line(draw) for _ in range(draw.randint(1, 3))] + [""] * draw.randint(1, 2)
        if draw.random() < 0.6:
            lines += [f"{'#' * draw.choice((2, 2, 3))} Part {len(lines)}", ""]
    lines += [drawn_line(draw)]
    text = "\n".join(lines) + "\n" * draw.randint(1, 3)
    pad = draw.randint(296, 304) - count(text)
    if pad > 0:
        text = text.rstrip("\n") + " " + "q" * (pad - 1) + "\n"
    return text.replace("\n", "\r\n") if draw.random() < 0.5 else text


def expected_findings(rel: str, text: str) -> list[tuple[str, str]]:
    """The contract's findings on `text` under `LAW`: its title past 300 bytes, and each direct child section past 100.
    A direct child section is a heading with no heading of a lower level above it below the title, a `###` before
    any `##` among them; its range runs to the next heading of its level or lower."""
    lines = lines_of(text)
    out = [("E-SHAPE-BYTES", f"{rel}:1:{TITLE_COLUMN}")] if count(text) > 300 else []
    levels = {n: len(line) - len(line.lstrip("#")) for n, line in enumerate(lines) if n and line.startswith("#")}
    for start, level in levels.items():
        if any(other < level for n, other in levels.items() if n < start):
            continue
        end = next((n for n, other in levels.items() if n > start and other <= level), len(lines))
        if count("\n".join(lines[start:end])) > 100:
            out.append(("E-SHAPE-BYTES", f"{rel}:{start + 1}:{level + 2}"))
    return out


def test_ac591_over_seeded_entries_a_count_is_the_utf8_length_with_one_byte_per_line_break(world):
    """24 Entries drawn with seed 591, around the 300-byte cap and the 100-byte section cap, judged in one staged tree:
    the refused ranges are exactly those whose `count` passes their cap."""
    draw = random.Random(591)
    repo = capped_repo(world, LAW, name="law")
    expected: list[tuple[str, str]] = []
    for number in range(1, DRAWS + 1):
        minted = world.tessr(repo, "mint", "notes", f"Drawn {number}", "--json")
        assert minted.code == 0, minted.out
        rel = minted.json()["path"]
        text = drawn_entry(draw, minted.json()["number"])
        (repo / rel).write_bytes(text.encode("utf-8"))
        expected += expected_findings(rel, text)
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    refused = sorted((code, location) for code, location in located(judged) if code == "E-SHAPE-BYTES")
    assert refused == sorted(expected), f"the build's count against the contract's:\n{judged.out}"
    assert {False, True} <= {any(location.startswith(f"docs/notes/NOTE-{n}") for _, location in expected)
                             for n in range(2, DRAWS + 2)}, "the draws hold refused and passing Entries both"
