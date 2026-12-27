"""The time `scan_line` takes on one long line: in proportion to the line, not to its square. A line's link destinations
and code spans are the ranges it excludes, and each id written on the line is compared with every one of them."""

from __future__ import annotations

import re
from collections.abc import Callable

from support.growth import TIMES, in_proportion
from tessr.citations.citations import scan_line

LINK = "[l](REC-1.md) "


def scan(links: int) -> Callable[[], None]:
    """A scan of a line of `links` links, their destinations excluded."""
    text = LINK * links
    excluded = [(at + 3, at + len(LINK) - 1) for at in range(0, len(text), len(LINK))]

    def scanned() -> None:
        assert scan_line(text, re.compile(r"REC-[0-9]+"), excluded) == []
    return scanned


def test_the_time_to_scan_a_line_grows_with_its_links():
    in_proportion(scan(500), scan(500 * TIMES))
