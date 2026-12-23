"""The ranges `scan_line` leaves out of a line, whatever their order: a token is out when it shares one character with a
range, and in when it only touches one."""

from __future__ import annotations

import random
import re

import pytest

from tessr.citations.citations import scan_line

TEXT = "REC-1 REC-2 REC-3 REC-4"
TOKENS = re.compile(r"REC-[0-9]+")


def kept(excluded: list[tuple[int, int]]) -> list[str]:
    return [token for _, _, token in scan_line(TEXT, TOKENS, excluded)]


@pytest.mark.parametrize("excluded, expected", [
    pytest.param([], ["REC-1", "REC-2", "REC-3", "REC-4"], id="none"),
    pytest.param([(18, 23), (0, 5)], ["REC-2", "REC-3"], id="later-range-first"),
    pytest.param([(0, 20), (1, 2)], [], id="long-range-over-a-short-one"),
    pytest.param([(0, 1), (2, 3), (4, 8)], ["REC-3", "REC-4"], id="several-ranges-before-one-end"),
    pytest.param([(5, 6), (11, 12)], ["REC-1", "REC-2", "REC-3", "REC-4"], id="touching-both-ends"),
    pytest.param([(4, 7)], ["REC-3", "REC-4"], id="one-character-of-two-tokens"),
])
def test_a_token_that_shares_a_character_with_a_range_is_left_out(excluded, expected):
    before = list(excluded)
    assert kept(excluded) == expected
    assert excluded == before, "the caller's ranges are read, never reordered"


def test_every_token_is_compared_with_every_range():
    """200 sets of ranges, empty, overlapping and out of order, against the definition: a token is left out when a range
    starts before its end and ends after its start."""
    chosen = random.Random(1)
    spans = [match.span() for match in TOKENS.finditer(TEXT)]
    for _ in range(200):
        excluded = [tuple(sorted(chosen.choices(range(len(TEXT) + 1), k=2))) for _ in range(chosen.randint(1, 5))]
        expected = [TEXT[start:end] for start, end in spans
                    if not any(low < end and start < high for low, high in excluded)]
        assert kept(excluded) == expected, excluded
