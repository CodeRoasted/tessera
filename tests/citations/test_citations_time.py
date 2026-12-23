"""The time `scan_line` takes on one long line: in proportion to the line, not to its square. A line's link destinations
and code spans are the ranges it excludes, and each id written on the line is compared with every one of them."""

from __future__ import annotations

import re
import time

from tessr.citations.citations import scan_line

LINK = "[l](REC-1.md) "


def seconds(links: int) -> float:
    """The least processor time of three scans of a line of `links` links, their destinations excluded."""
    text = LINK * links
    excluded = [(at + 3, at + len(LINK) - 1) for at in range(0, len(text), len(LINK))]
    taken = []
    for _ in range(3):
        began = time.process_time()
        assert scan_line(text, re.compile(r"REC-[0-9]+"), excluded) == []
        taken.append(time.process_time() - began)
    return min(taken)


def test_a_line_of_four_times_the_links_takes_about_four_times_as_long():
    few, many = seconds(1000), seconds(4000)
    assert many < 8 * few, f"4 times the links on one line took {many / few:.1f} times as long ({few:.3f} s, {many:.3f} s)"
