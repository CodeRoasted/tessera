"""The time `parse` and `written_links` take on a document of many links: in proportion to the document, not to its
square, whether link reference definitions follow one another, each stands alone after a paragraph that stays, or a
paragraph's lines each hold a link."""

from __future__ import annotations

import pytest

from support.growth import TIMES, in_proportion
from tessr.documents.markdown import parse, written_links


@pytest.mark.parametrize("written", ["[r{}]: a.md\n", "Text.\n\n[r{}]: a.md\n\n"], ids=["in-a-row", "one-by-one"])
def test_the_time_to_parse_reference_definitions_grows_with_their_number(written):
    short, long = ("".join(map(written.format, range(count))).encode() for count in (750, 750 * TIMES))
    in_proportion(lambda: parse(short, tables=True), lambda: parse(long, tables=True))


def test_the_time_to_find_the_links_of_a_paragraph_grows_with_its_lines():
    short, long = (parse(b"[l](a.md)\n" * count, tables=True) for count in (500, 500 * TIMES))
    in_proportion(lambda: written_links(short), lambda: written_links(long))
