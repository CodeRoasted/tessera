"""Where the link reference definitions that open a paragraph are read, and what they leave of it: each at its own line
and character whatever came before it, the lines after the last one a paragraph again, and nothing in the paragraph's
place when it held definitions alone."""

from __future__ import annotations

import pytest

from tessr.documents.markdown import WrittenLink, masked_form, parse, written_links

ENDINGS = pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])


def read(text: str, ending: str = "\n", tables: bool = True):
    return parse(text.replace("\n", ending).encode(), tables=tables)


def paragraphs(block) -> list[list[tuple[int, int, str]]]:
    """The content lines, `(line, column, text)` each, of every paragraph under `block`, in order."""
    own = [[(line.line, line.column, line.text) for line in block.lines]] if block.kind == "paragraph" else []
    return own + [found for child in block.children for found in paragraphs(child)]


@ENDINGS
def test_each_definition_is_read_at_its_own_line_and_character(ending):
    """Destinations and titles on the label's line, on the next one, and over two lines, after characters of more than
    one byte: every position counts characters of its own line, which a container or an indentation moves."""
    document = read('> [é]: é.md\n>   [b]:\n>  <u v>\n> [漢]: c.md\n>    "one\n> two"\n> [d]: d.md \'t\'  \n', ending)
    assert document.definitions == [
        WrittenLink(1, 2, 1, 7, 11, "é.md", 1, 11),
        WrittenLink(2, 4, 3, 3, 8, "u v", 3, 8),
        WrittenLink(4, 2, 4, 7, 11, "c.md", 6, 6),
        WrittenLink(7, 2, 7, 7, 11, "d.md", 7, 15),
    ]
    assert list(document.refmap.items()) == [("é", ("é.md", "")), ("b", ("u v", "")), ("漢", ("c.md", "one\ntwo")),
                                             ("d", ("d.md", "t"))]


@ENDINGS
@pytest.mark.parametrize("rest, tables", [
    pytest.param("[c]: c.md trailing", True, id="a-definition-that-fails"),
    pytest.param("[c]:", True, id="a-label-with-no-destination"),
    pytest.param("[c](c.md) prose", True, id="a-link"),
    pytest.param("[^1]: c.md", True, id="a-footnote"),
    pytest.param("prose", False, id="prose"),
])
def test_the_line_after_the_last_definition_stays_the_paragraph(ending, rest, tables):
    document = read(f'[a]: a.md\n[b]: b.md\n"t"\n{rest}\n  last [d](d.md)\n', ending, tables)
    assert [(link.line, link.destination) for link in document.definitions] == [(1, "a.md"), (2, "b.md")]
    assert paragraphs(document.root) == [[(4, 0, rest), (5, 2, "last [d](d.md)")]]
    assert written_links(document)[-1] == WrittenLink(5, 7, 5, 11, 15, "d.md", 5, 16)


@pytest.mark.parametrize("text, kinds", [
    pytest.param("Text.\n\n[a]: a.md\n\nText.\n", ["paragraph", "paragraph"], id="document"),
    pytest.param("> Text.\n>\n> [a]: a.md\n>\n> Text.\n", ["paragraph", "paragraph"], id="quote"),
    pytest.param("> [a]: a.md\n", [], id="quote-of-definitions-alone"),
    pytest.param("- Text.\n\n  [a]: a.md\n", ["paragraph"], id="item"),
    pytest.param("- [a]: a.md\n", [], id="item-of-definitions-alone"),
])
def test_a_paragraph_of_definitions_alone_leaves_no_block(text, kinds):
    document = read(text)
    holder = document.root
    while holder.children and holder.children[0].kind in ("block_quote", "list", "item"):
        holder = holder.children[0]
    assert [child.kind for child in holder.children] == kinds
    assert [link.destination for link in document.definitions] == ["a.md"]


def test_the_masked_form_masks_every_definition_of_a_row():
    text = '[é]: é.md\n[b]:\n  <u v> "t"\n[c]: c.md\n"漢"\n[d]: d.md x [e](e.md)\n'
    assert masked_form(text.encode()) == (
        '[é]: \0\n[b]:\n  \0 "t"\n[c]: \0\n"漢"\n[d]: d.md x [e](\0)\n'.encode())
