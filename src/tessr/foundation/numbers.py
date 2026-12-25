"""The one reader of digits (ADR-draft-32c1f8-13.2.3): a file that a stranger writes chooses how many there are, and
Python refuses to convert more than `MAX_DIGITS` of them, in either direction."""

from __future__ import annotations

MAX_DIGITS = 4300
"""The digits a number holds at most, its leading zeros aside: the most Python converts by default."""


def number_of(digits: str | bytes) -> int | None:
    """The number the ASCII digits `digits` write, leading zeros or not; None for one of more than `MAX_DIGITS`, which
    is the number of nothing, and for any other text."""
    if not (digits.isascii() and digits.isdigit()):
        return None
    read = digits.lstrip(b"0" if isinstance(digits, bytes) else "0")
    return int(read or b"0") if len(read) <= MAX_DIGITS else None
