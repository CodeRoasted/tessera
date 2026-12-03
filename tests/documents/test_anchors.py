"""AC-168's anchor rule (UGD-7.1, ADR-8.2): a heading's anchor by GitHub's rule from the pinned Unicode 15.0 tables,
identically on every supported Python release; the HTML ids and names of a markdown file; `#L` line fragments."""

from __future__ import annotations

import sys
import unicodedata

import pytest

from tessr.documents.anchors import heading_anchor, line_count, line_fragment, markdown_anchors
from tessr.foundation import unicode15
from tessr.foundation.slug import lowercase

NEW_IN_15 = "\U0001E030"
NEW_IN_16 = "\U00001C89"


@pytest.mark.parametrize("text, anchor", [
    ("Two words", "two-words"),
    ("Straße, Ünïcödé — 1st_try!", "straße-ünïcödé--1st_try"),
    ("İstanbul", "i̇stanbul"),
    ("ΣΑΣ", "σασ"),
    ("a ① b ½", "a-①-b-½"),
    (f"x{NEW_IN_15}y{NEW_IN_16}z", f"x{NEW_IN_15}yz"),
])
def test_ac168_a_heading_anchor_reads_the_pinned_tables(text, anchor):
    assert heading_anchor(text) == anchor, f"{text!r}: expected {anchor!r}, found {heading_anchor(text)!r}"


def test_ac168_the_runtime_is_never_read():
    """U+1E030 is a letter since Unicode 15.0 and U+1C89 only since 16.0: the anchor keeps the first and drops the
    second whatever the running Python's `unicodedata` says (3.11 ships 14.0.0, 3.14 ships 16.0.0)."""
    assert unicode15.UNIDATA_VERSION == "15.0.0"
    assert heading_anchor(NEW_IN_15 + NEW_IN_16) == NEW_IN_15, (sys.version, unicodedata.unidata_version)


@pytest.mark.skipif(unicodedata.unidata_version != "15.0.0", reason="a second producer only on a Unicode 15.0.0 runtime")
def test_the_lowercase_table_agrees_with_a_unicode_15_runtime():
    """Two producers of one fact: on a runtime of Unicode 15.0.0, `str.lower` of every single code point (no context,
    so no final sigma) equals the carried full lower-case mapping."""
    differing = [hex(code) for code in range(sys.maxunicode + 1)
                 if not 0xD800 <= code <= 0xDFFF and lowercase(chr(code)) != chr(code).lower()]
    assert differing == [], f"{len(differing)} code points differ, the first {differing[:10]}"


def test_ac168_markdown_anchors_in_document_order_then_html():
    data = ("# Guide\n\n## Two words\n\n> ## Two words\n\n- ## Two words\n\n<a id=\"custom\"></a>\n\n"
            "<div name='block'>\n</div>\n\n| h | `<a id=\"code\">` |\n|---|---|\n| <span id=\"cell\">c</span> | d |\n\n"
            "```\n# not a heading <a id=\"fenced\">\n```\n\nSetext *heading*\n---\n").encode("utf-8")
    assert markdown_anchors(data) == ["guide", "two-words", "two-words-1", "two-words-2", "setext-heading",
                                      "custom", "block", "cell"], markdown_anchors(data)


def test_ac168_line_fragments():
    assert [line_count(data) for data in (b"", b"a", b"a\n", b"a\nb", b"a\r\nb\r\n")] == [0, 1, 1, 2, 2]
    assert [line_fragment(text) for text in ("L10", "L2-L4", "L0", "L3-L1", "L2-4", "l2", "L2C5")] == [
        (10, 10), (2, 4), (0, 0), (3, 1), None, None, None]
