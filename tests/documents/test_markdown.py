"""The masked form (UG-9.2, ADR-5.2): a blob's canonical form with every markdown link destination outside code, read
with the table extension, replaced by one NUL byte, its whole written range, angle brackets included; none for a blob
that is not valid UTF-8 or holds a NUL; a blob holding neither `](` nor `]:` is its own canonical form."""

from __future__ import annotations

import pytest

from tessr.documents import markdown
from tessr.documents.markdown import delimiter_columns, masked_form, plain_text, plain_text_sources


@pytest.mark.parametrize("data, expected", [
    pytest.param(b"# T\r\n\r\nNo link here.\r\n", b"# T\n\nNo link here.\n", id="no-link-is-canonical"),
    pytest.param(b"[a](x.md) and ![b](<y z.png> \"t\")\n", b"[a](\0) and ![b](\0 \"t\")\n", id="inline-and-image"),
    pytest.param(b"[a]()\n", b"[a](\0)\n", id="empty-destination"),
    pytest.param(b"[a][r]\n\n[r]: <../r.md> 'title'\n", b"[a][r]\n\n[r]: \0 'title'\n", id="reference-definition"),
    pytest.param(b"| A | B |\n|---|---|\n| [c](c.md) | d |\n", b"| A | B |\n|---|---|\n| [c](\0) | d |\n", id="table-cell"),
    pytest.param(b"`[a](x.md)`\n\n    [b](y.md)\n\n```\n[c](z.md)\n```\n",
                 b"`[a](x.md)`\n\n    [b](y.md)\n\n```\n[c](z.md)\n```\n", id="code-is-not-masked"),
    pytest.param("# Café [été](é.md)\r\n".encode("utf-8"), "# Café [été](\0)\n".encode("utf-8"),
                 id="multibyte-and-crlf"),
    pytest.param(b"[a](x.md) \xff\n", None, id="not-utf-8"),
    pytest.param(b"[a](x.md)\0\n", None, id="nul"),
    pytest.param(b"plain \xff\n", None, id="not-utf-8-without-a-link"),
])
def test_masked_form(data, expected):
    assert masked_form(data) == expected


def test_two_files_differing_only_in_destinations_share_their_masked_form():
    before = b"# T\n\nSee [one](a/b.md#x), [two](/c.md).\n\n[r]: d.md\n"
    after = b"# T\n\nSee [one](../a/b.md#x), [two](</e f.md>).\n\n[r]: ../../d.md\n"
    assert masked_form(before) == masked_form(after) != masked_form(after.replace(b"one", b"One"))


SOURCED = ["plain words", "*em* and **strong**", "***a** b*", "`code` span", "``a\nb``", r"a \* b", "&amp; x",
           "a  \nb", "a\nb", "[link](x.md) text", "![image](x.png)", "<https://x.org> y", "<b>bold</b> z", "  lead"]
"""Subjects holding every construct the inline parser writes into the plain text, or drops from it."""


@pytest.mark.parametrize("subject", SOURCED)
def test_plain_text_sources_locate_every_character_of_the_plain_text(subject):
    """`plain_text_sources` reads the plain text `plain_text` reads, and names for each of its characters a character of
    the subject, in the subject's order. A rule of what a piece writes that drifted from the parser's own would leave a
    character unlocated, or locate one too many."""
    plain, sources = plain_text_sources(subject, {})
    assert plain == plain_text(subject, {}), (subject, plain)
    assert len(sources) == len(plain), (subject, plain, sources)
    assert list(sources) == sorted(sources), (subject, sources)
    assert all(0 <= at < len(subject) for at in sources), (subject, sources)


def test_plain_text_sources_name_where_each_part_is_written():
    plain, sources = plain_text_sources("  *Gates*, `Gt`, &amp;co", {})
    assert plain == "Gates, Gt, &co", plain
    assert [sources[plain.index(part)] for part in ("Gates", "Gt", "&co")] == [3, 12, 17], sources


@pytest.mark.parametrize("text, expected", [
    pytest.param("|---|---|", 2, id="piped"),
    pytest.param("--- | ---", 2, id="unpiped"),
    pytest.param("| :-- | :-: | --: |", 3, id="aligned"),
    pytest.param("|\t---\t|\t---\t|", 2, id="tabs"),
    pytest.param("-", 1, id="one-dash"),
    pytest.param("|", None, id="no-dash"),
    pytest.param("| --- | -x- |", None, id="a-letter"),
    pytest.param("| --- \\| --- |", None, id="an-escaped-pipe"),
    pytest.param("| — | — |", None, id="em-dashes"),
    pytest.param("AC-197 — a line of prose", None, id="prose"),
])
def test_delimiter_columns(text, expected):
    """A GFM delimiter row's column count, or None for a line that is not one, whatever character makes it so: the
    characters outside a delimiter row's (`-`, `:`, `|`, spaces and tabs) refuse a line before its cells are split."""
    assert delimiter_columns(text) == expected


@pytest.mark.parametrize("text", ["AC-197 — a line of prose", "| --- \\| --- |", "|-|x", "- item"])
def test_a_line_no_delimiter_row_holds_is_refused_before_its_cells_are_split(text, monkeypatch):
    """A paragraph's every line that holds a `-` is asked whether it is a delimiter row: one holding a character no
    delimiter row holds is refused with no cell split, so prose costs one match."""
    split = []
    monkeypatch.setattr(markdown, "split_row", lambda row: split.append(row) or [])
    assert delimiter_columns(text) is None
    assert split == [], f"{text!r} was split into cells"


@pytest.mark.parametrize("tables, definitions", [pytest.param(False, ["x.md"], id="commonmark"),
                                                 pytest.param(True, [], id="github")])
def test_a_footnote_definition_is_a_reference_definition_under_commonmark_alone(tables, definitions):
    """CommonMark 0.31.2 reads `[^1]: x.md` as a link reference definition of the label `^1`, which a document form's
    reading keeps; with the GitHub extensions (`tables`) it is a footnote definition, the paragraph's text (UGD-8.1)."""
    document = markdown.parse(b"Text.[^1]\n\n[^1]: x.md\n", tables=tables)
    assert [link.destination for link in document.definitions] == definitions, document.definitions
    paragraphs = [block for block in document.root.children if block.kind == "paragraph"]
    assert len(paragraphs) == (2 if tables else 1), [block.kind for block in document.root.children]
