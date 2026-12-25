"""The time `parse` and `written_links` take on a document of many links: in proportion to the document, not to its
square, whether link reference definitions follow one another, each stands alone after a paragraph that stays, or a
paragraph's lines each hold a link."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest

from tessr.documents.markdown import parse, written_links


SPELL_SECONDS = 0.25


def seconds(work: Callable[[], object]) -> float:
    """The least processor time of a run of `work`, over three spells of at least `SPELL_SECONDS` each: Windows counts
    that time by ticks of 15.6 ms, so one short run may read as none."""
    taken = []
    for _ in range(3):
        began, runs = time.process_time(), 0
        while (spent := time.process_time() - began) < SPELL_SECONDS:
            work()
            runs += 1
        taken.append(spent / runs)
    return min(taken)


@pytest.mark.parametrize("written", ["[r{}]: a.md\n", "Text.\n\n[r{}]: a.md\n\n"], ids=["in-a-row", "one-by-one"])
def test_four_times_the_reference_definitions_take_about_four_times_as_long(written):
    few, many = ("".join(map(written.format, range(count))).encode() for count in (1500, 6000))
    ratio = seconds(lambda: parse(many, tables=True)) / seconds(lambda: parse(few, tables=True))
    assert ratio < 8, f"4 times the definitions took {ratio:.1f} times as long"


def test_the_links_of_a_paragraph_of_four_times_the_lines_take_about_four_times_as_long():
    few, many = (parse(b"[l](a.md)\n" * count, tables=True) for count in (1000, 4000))
    ratio = seconds(lambda: written_links(many)) / seconds(lambda: written_links(few))
    assert ratio < 8, f"4 times the lines took {ratio:.1f} times as long"
