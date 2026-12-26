"""Heading rows (AC-63) are read from a file's top-level headings, which `markdown.top_headings` reads a segment at a
time: each segment ends at a line opening a top-level ATX heading, and a segment an earlier document already held is
not read again. Its answer is the top-level headings `parse(data, tables=True)` gives, on documents built from lines
that open, continue or end every block a segment can leave open (fences, HTML blocks, lists, block quotes, tables,
setext underlines, front matter, conflict markers), with every line ending; a version of a file with one row changed
reads that row's segment alone again; and the segments kept stay within their budget, the least recently read
dropped first."""

from __future__ import annotations

import random

import pytest

from tessr.documents import markdown
from tessr.documents.forms import DocumentForm, LabelRule, heading_table, node_table
from tessr.documents.markdown import SourceLines, parse, split_lines, top_headings

LINES = ("", "## AC-1 — one", "## AC-2 — two", "# Top", "### deeper", "#no space", "#", "  ## two spaces",
         "   # three", "\t## tab", "    ## code", "```", "~~~", "```python", "# comment in code?", "<div>", "</div>",
         "<!--", "-->", "<pre>", "</pre>", "<script>", "</script>", "<p>", "text line", "more text", "Setext", "===",
         "---", "------", "***", "- item", "  - nested", "- ## in item", "1. first", "1. ## ordered", "> quote",
         "> ## quoted", "[ref]: /url", "## [link][ref]", "## AC-3 — [x](y)", "| a | b |", "| --- | --- |", "| 1 | 2 |",
         "a | b", "--- | ---", "<<<<<<< ours", "=======", ">>>>>>> theirs", "+++", "...", "    code")
"""Lines that open, continue or end each block a segment can leave open, and lines that look like a cut and are not."""


def headings(blocks) -> list[tuple]:
    return [(block.start_line, block.end_line, block.level, block.setext,
             [(line.line, line.column, line.text) for line in block.lines]) for block in blocks]


def parsed(data: bytes) -> list[tuple]:
    return headings(block for block in parse(data, tables=True).root.children if block.kind == "heading")


@pytest.fixture
def segments(monkeypatch):
    """An empty store of segments for the test, so what another test kept is never read."""
    store = markdown._Segments()
    monkeypatch.setattr(markdown, "_SEGMENTS", store)
    return store


@pytest.fixture
def lines_read(monkeypatch):
    """The lines the block parser reads, one entry per line, from now on."""
    read: list[str] = []
    incorporate = markdown._BlockParser.incorporate

    def counted(parser, source):
        read.append(source.text)
        incorporate(parser, source)

    monkeypatch.setattr(markdown._BlockParser, "incorporate", counted)
    return read


def test_top_headings_are_the_parse_s_on_tricky_documents(segments):
    rng = random.Random(20261123)
    pieces = [[rng.choice(LINES) for _ in range(rng.randint(0, 8))] for _ in range(60)]
    differing = []
    for number in range(3000):
        lines = [line for piece in (rng.choice(pieces) for _ in range(rng.randint(0, 12))) for line in piece]
        if rng.random() < 0.1:
            lines = ["---", "title: x", "---", *lines]
        ending = rng.choice(("\n", "\r\n", "\r"))
        data = (ending.join(lines) + (ending if rng.random() < 0.8 else "")).encode("utf-8")
        found = top_headings(data)
        if headings(found.headings) != parsed(data) or found.source != parse(data, tables=True).source:
            differing.append((number, data, headings(found.headings), parsed(data)))
    assert differing == [], "documents whose top headings differ from the parse's (number, bytes, read, parsed):\n" + \
        "\n".join(repr(case) for case in differing[:5])


def test_a_cut_is_a_top_level_heading_alone():
    """A `#` line inside a fence, an HTML block, a list item or a block quote ends no segment: the line after it is
    read in that block, as the parse reads it; and a conflict's markers are blanked, so `=======` under a line of text
    is no setext underline."""
    for data in (b"```\n# not a heading\n## AC-1 \xe2\x80\x94 x\n```\n## AC-2 \xe2\x80\x94 y\n",
                 b"<div>\n# html\n</div>\n\n## AC-1 \xe2\x80\x94 x\n",
                 b"- ## in item\n  ## still in the item\n## AC-1 \xe2\x80\x94 x\n",
                 b"> ## quoted\n> more\n## AC-1 \xe2\x80\x94 x\n",
                 b"Setext\n## AC-1 \xe2\x80\x94 x\n---\n",
                 b"<<<<<<< ours\ntext\n=======\nother\n>>>>>>> theirs\n## AC-1 \xe2\x80\x94 x\n"):
        assert headings(top_headings(data).headings) == parsed(data), data



def test_source_lines_are_split_lines_line_for_line():
    """The lines `top_headings` reads from a document's bytes (`SourceLines`) are `split_lines`' lines: each line,
    asked for by index, from the end or by a slice, and the line past the last an `IndexError`, on documents mixing
    every line ending with NUL, invalid UTF-8 and multibyte text split around a CR."""
    rng = random.Random(20261214)
    pieces = (b"\r", b"\n", b"\r\n", b"\n\r", b"\0", b"\xff", b"\xe2\x80", b"\xe2\x80\x94", b"# a", b"   #", b"text", b"")
    differing = []
    for number in range(4000):
        data = b"".join(rng.choice(pieces) for _ in range(rng.randint(0, 20)))
        expected = split_lines(data)
        lines = SourceLines(data)
        read = [lines[at] for at in range(len(lines))]
        ends = [lines[-at] for at in range(1, len(lines) + 1)]
        start, stop = sorted(rng.randint(-len(expected) - 1, len(expected) + 1) for _ in range(2))
        if (read != expected or ends != expected[::-1] or lines[start:stop] != expected[start:stop]
                or lines != expected or len(lines) != len(expected)):
            differing.append((number, data, read, expected))
        with pytest.raises(IndexError):
            lines[len(expected)]
        with pytest.raises(IndexError):
            lines[-len(expected) - 1]
    assert differing == [], "documents whose lines differ from split_lines' (number, bytes, read, expected):\n" + \
        "\n".join(repr(case) for case in differing[:5])

ROW_SHAPES = ("## AC-{n} — row {n}\n\ntext {n}\n\n",
              " ## AC-{n} — indented one space\n\ntext {n}\n\n",
              "   ## AC-{n} — indented three spaces\n\ntext {n}\n\n",
              "## AC-{n} — a setext subheading\n\nSub {n}\n---\n\ntext {n}\n\n",
              "## AC-{n} — indented code\n\n    # not a heading {n}\n\ntext {n}\n\n")
"""Rows whose heading is indented, or that hold a setext heading or a `#` line read as code: a segment ends at each
row's heading line and at no other line."""


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"], ids=["LF", "CRLF", "CR"])
def test_a_version_with_one_row_changed_reads_that_row_alone(segments, lines_read, ending):
    def written(rows: list[str]) -> bytes:
        return "".join(rows).replace("\n", ending).encode("utf-8")

    rows = [ROW_SHAPES[number % len(ROW_SHAPES)].format(n=number) for number in range(1, 201)]
    top_headings(written(rows))
    first = len(lines_read)
    top_headings(written(rows))
    assert len(lines_read) == first, f"the same document read again read {len(lines_read) - first} lines"
    rows[99] = "## AC-100 — row 100\n\ntext changed\n\n"
    changed = written(rows)
    del lines_read[:]
    found = top_headings(changed)
    assert lines_read == ["", "text changed", "", rows[100].split("\n")[0]], lines_read
    assert headings(found.headings) == parsed(changed)


def test_kept_segments_stay_within_their_budget(segments, monkeypatch, lines_read):
    """Past the budget the least recently read segment is dropped, and a segment read again is the last dropped; a
    segment longer than the whole budget is not kept, and drops nothing."""
    monkeypatch.setattr(markdown, "SEGMENT_BUDGET", 64)
    first, second, third = (f"## AC-{number} — {'x' * 20}\n".encode("utf-8") for number in (1, 2, 3))
    top_headings(first + second)
    top_headings(first)
    top_headings(third)
    assert segments.held <= 64
    assert segments.held == sum(len(text) + 1 for _, text in segments._items)
    del lines_read[:]
    top_headings(first)
    assert lines_read == [], "the segment read most recently before the drop was dropped"
    top_headings(second)
    assert lines_read == [second.decode("utf-8").rstrip("\n")], "the least recently read segment was kept"
    kept = dict(segments._items)
    top_headings(b"## AC-4 \xe2\x80\x94 " + b"y" * 80 + b"\n")
    assert segments._items == kept, "a segment longer than the whole budget was kept, or dropped what was kept"


FOOTNOTE = b"[^1]: foot\n===\n\n## 1. Alpha\n"
"""A title with a setext underline where tables are read, and a link's definition where they are not."""
TABLE = b"a | b\n--- | ---\nc\n===\n\n## 1. Alpha\n"
"""A table and its rows where tables are read, and a title where they are not."""


@pytest.mark.parametrize("order", [(True, False), (False, True)], ids=["with tables first", "without first"])
@pytest.mark.parametrize("data", [FOOTNOTE, TABLE], ids=["a footnote", "a table"])
def test_a_segment_read_with_tables_is_not_the_answer_without_them(segments, data, order):
    # refs: ADR-6.2, ADR-29.2.2
    read = {tables: headings(block for block in parse(data, tables).root.children if block.kind == "heading")
            for tables in order}
    assert read[True] != read[False], "both read it alike: the case proves nothing"
    for tables in (*order, *order):
        assert headings(top_headings(data, tables).headings) == read[tables]


def rule(on: str, syntax: str = "{label}.") -> LabelRule:
    return LabelRule(on=on, shape="number", syntax=syntax)


FORMS = {
    "headings alone": DocumentForm((rule("heading"),)),
    "headings and items": DocumentForm((rule("heading"), rule("item", "({label})"))),
    "headings, the rest by default": DocumentForm((rule("heading"),), unlabelled="default"),
    "the default form": None,
}


@pytest.mark.parametrize("name", FORMS)
def test_a_table_of_headings_holds_what_the_whole_document_gives(segments, name):
    # refs: ADR-6.2, ADR-4.2
    """The sections and items that a form reads: from the headings alone where it reads no more, else not so read."""
    data = b"# Title\n\n## 1. Alpha\n\n1. First.\n2. Second.\n\n## Beta\n\n- (3) Third.\n"
    whole = node_table(data, "DEC-1", FORMS[name])
    short = heading_table(data, "DEC-1", FORMS[name])
    if name == "headings alone":
        assert short is not None and [node.address for node in whole.nodes] == ["DEC-1.1"]
    if short is not None:
        assert [(node.address, node.title, node.start, node.end) for node in short.nodes] == [
            (node.address, node.title, node.start, node.end) for node in whole.nodes]
    else:
        assert len(whole.nodes) > 1
