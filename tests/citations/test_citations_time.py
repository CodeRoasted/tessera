"""The time `scan_line` takes on one long line: in proportion to the line, not to its square. A line's link destinations
and code spans are the ranges it excludes, and each id written on the line is compared with every one of them."""

from __future__ import annotations

import re
from collections.abc import Callable

from support.linear import MOST, growth
from tessr.citations.citations import scan_line

LINK = "[l](REC-1.md) "


def scanning(links: int) -> Callable[[], None]:
    """A scan of a line of `links` links, their destinations excluded."""
    text = LINK * links
    excluded = [(at + 3, at + len(LINK) - 1) for at in range(0, len(text), len(LINK))]

    def scan() -> None:
        assert scan_line(text, re.compile(r"REC-[0-9]+"), excluded) == []
    return scan


def test_a_line_of_four_times_the_links_takes_about_four_times_as_long():
    ratio = growth(scanning, 1000)
    assert ratio < MOST, f"4 times the links on one line took {ratio:.1f} times as long"
