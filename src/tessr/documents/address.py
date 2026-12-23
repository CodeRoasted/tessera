"""The address grammar:

    address  := id ( "." segment )*
    id       := PREFIX "-" n                 n: decimal, no leading zero, at most `MAX_DIGITS` digits
    segment  := anchor | slug | position | label-part

A segment is checked here only for its characters (ASCII letters, digits and `-`, or the letters, marks
and numbers a `unicode` slug keeps); which segments resolve is the document form's (`forms.py`)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..foundation.slug import category_class

_ID = re.compile(r"([A-Z][A-Z0-9]{0,7})-([1-9][0-9]*)\Z")
_PROVISIONAL = re.compile(r"([A-Z][A-Z0-9]{0,7})-draft-[0-9a-f]{6}-[1-9][0-9]*\Z")
PROVISIONAL_TOKEN = re.compile(r"(?<![A-Za-z0-9_-])(?<!::)[A-Z][A-Z0-9]{0,7}-draft-[0-9a-f]{6}-[1-9][0-9]*")
"""A provisional id written in a text, bounded as a Citation's token is: what a grant rewrites."""
_SEGMENT_CLASSES = frozenset("ncedNL")
MAX_DIGITS = 4300
"""The digits the number of an id holds at most, its leading zeros aside: the most Python converts by default."""


def number_of(digits: str) -> int | None:
    """The number the ASCII digits `digits` write, leading zeros or not; None for one of more than `MAX_DIGITS`, which
    is the number of no id."""
    read = digits.lstrip("0")
    return int(read or "0") if len(read) <= MAX_DIGITS else None


@dataclass(frozen=True)
class Address:
    prefix: str
    number: int
    segments: tuple[str, ...]

    @property
    def entry_id(self) -> str:
        return f"{self.prefix}-{self.number}"

    def __str__(self) -> str:
        return ".".join((self.entry_id, *self.segments))


def _segment_ok(segment: str) -> bool:
    return segment != "" and all(
        char == "-" or (char.isascii() and char.isalnum()) or (not char.isascii()
                                                              and category_class(ord(char)) in _SEGMENT_CLASSES)
        for char in segment)


def parse(text: str) -> Address | None:
    head, _, rest = text.partition(".")
    match = _ID.match(head)
    if match is None:
        return None
    number = number_of(match.group(2))
    if number is None:
        return None
    segments = tuple(rest.split(".")) if rest else ()
    if not all(_segment_ok(segment) for segment in segments) or (rest == "" and text.endswith(".")):
        return None
    return Address(match.group(1), number, segments)


def entry_of(address: str) -> str:
    """The Address of the Entry holding the node at `address`, written as `address` is, its scope kept: the id, final
    or provisional, before the first `.` (ADR-12.2). `address` must name a node: its id is of the grammar."""
    scope, separator, bare = address.rpartition("::")
    head = bare.partition(".")[0]
    if _ID.match(head) is None and _PROVISIONAL.match(head) is None:
        raise ValueError(f"{address!r} is no address of a node")
    return f"{scope}{separator}{head}"


def provisional_prefix(text: str) -> str | None:
    """The prefix of a provisional id (`<PREFIX>-draft-<clone6>-<k>`), or None."""
    match = _PROVISIONAL.match(text)
    return match.group(1) if match else None
