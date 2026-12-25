"""The time a document of a Registry takes to read: in proportion to its bytes, whatever construct fills it, for the
anchors of a page, the parts of an Entry, the heading rows of a File registry and the table rows of a Lexicon
(`support.linear`)."""

from __future__ import annotations

import pytest

from support.linear import CONSTRUCTS, HOLDERS, ID, assert_linear, numbered, used_here
from tessr.documents.anchors import markdown_anchors
from tessr.documents.forms import node_table, outline
from tessr.documents.rows import RowForm, read_rows
from tessr.foundation.slug import DEFAULT_POLICY


def _heading_rows(data: bytes) -> None:
    read_rows(data, RowForm("heading", level=2), "RULE", ["REC"], DEFAULT_POLICY)


def _table_rows(data: bytes) -> None:
    read_rows(data, RowForm("table", column="Name", key="text"), "NAME", ["REC"], DEFAULT_POLICY)


def _page(data: bytes) -> None:
    """A Lexicon, and any page a link names: its table rows, and its anchors."""
    _table_rows(data)
    markdown_anchors(data)


def _entry(data: bytes) -> None:
    """An Entry, alone in its file or a row of one: the file's heading rows, and the Entry's parts and outline."""
    _heading_rows(data)
    node_table(data, ID, None)
    outline(data, None)


@pytest.mark.parametrize("construct", CONSTRUCTS)
@pytest.mark.parametrize("reader, holder", [(_page, "lexicon"), (_entry, "entry")], ids=["page", "entry"])
def test_a_document_of_four_times_the_bytes_takes_about_four_times_as_long(reader, holder, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert_linear(used_here(reader, HOLDERS[holder][1]), lambda size: CONSTRUCTS[construct](size).encode("utf-8"),
                  judged=40_000)


@pytest.mark.parametrize("reader, row", [(_heading_rows, "## RULE-@ \u2014 Rule @\n\nA reason.\n\n"),
                                         (_heading_rows, "## RULE-1 \u2014 Again\n\n"),
                                         (_table_rows, "| Word @ | a |\n"), (_table_rows, "| Word | a |\n")],
                         ids=["heading-rows", "one-heading-row-again", "table-rows", "one-table-row-again"])
def test_a_file_of_four_times_the_rows_takes_about_four_times_as_long(reader, row):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    table = row.startswith("|")
    text = numbered(row, HOLDERS["lexicon" if table else "file-registry"][1].rstrip("\n") + ("\n" if table else "\n\n"))
    assert_linear(used_here(reader), lambda size: text(size).encode("utf-8"))
