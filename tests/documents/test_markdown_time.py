"""The time `parse` and `written_links` take on a document of many links: in proportion to the document, not to its
square, whether link reference definitions follow one another, each stands alone after a paragraph that stays, or a
paragraph's lines each hold a link."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

import pytest

from support.linear import MOST, growth
from tessr.documents.markdown import parse, written_links


@pytest.mark.parametrize("written", ["[r{}]: a.md\n", "Text.\n\n[r{}]: a.md\n\n"], ids=["in-a-row", "one-by-one"])
def test_four_times_the_reference_definitions_take_about_four_times_as_long(written):
    def reading(count: int) -> Callable[[], object]:
        return partial(parse, "".join(map(written.format, range(count))).encode(), tables=True)

    ratio = growth(reading, 1500)
    assert ratio < MOST, f"4 times the definitions took {ratio:.1f} times as long"


def test_the_links_of_a_paragraph_of_four_times_the_lines_take_about_four_times_as_long():
    ratio = growth(lambda count: partial(written_links, parse(b"[l](a.md)\n" * count, tables=True)), 1000)
    assert ratio < MOST, f"4 times the lines took {ratio:.1f} times as long"
