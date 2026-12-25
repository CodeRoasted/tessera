"""The address grammar:

    address  := id ( "." segment )*
    id       := PREFIX "-" n                 n: decimal, no leading zero
    segment  := anchor | slug | position | label-part

A segment is checked here only for its characters (ASCII letters, digits and `-`, or the letters, marks
and numbers a `unicode` slug keeps); which segments resolve is the document form's (`forms.py`). A number of more than
`MAX_DIGITS` digits is that of no Entry (ADR-draft-32c1f8-13.2.3): an Address that writes one is read as any other whose
number was never granted (`LongNumber`)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..foundation.numbers import MAX_DIGITS, number_of
from ..foundation.slug import category_class

_ID = re.compile(r"([A-Z][A-Z0-9]{0,7})-([1-9][0-9]*)\Z")
_PROVISIONAL = re.compile(r"([A-Z][A-Z0-9]{0,7})-draft-[0-9a-f]{6}-[1-9][0-9]*\Z")
PROVISIONAL_TOKEN = re.compile(r"(?<![A-Za-z0-9_-])(?<!::)[A-Z][A-Z0-9]{0,7}-draft-[0-9a-f]{6}-[1-9][0-9]*")
"""A provisional id written in a text, bounded as a Citation's token is: what a grant rewrites."""
_SEGMENT_CLASSES = frozenset("ncedNL")


class LongNumber(int):
    """A number of more than `MAX_DIGITS` digits: written as it is, equal to itself alone, and above every number that
    `number_of` reads. Python writes no such integer, so its value stands for each of them."""

    digits: str

    def __new__(cls, digits: str) -> LongNumber:
        made = super().__new__(cls, 10 ** MAX_DIGITS)
        made.digits = digits
        return made

    def __eq__(self, other: object) -> bool:
        return isinstance(other, LongNumber) and other.digits == self.digits

    def __ne__(self, other: object) -> bool:
        return not self == other

    def __hash__(self) -> int:
        return hash(self.digits)

    def __repr__(self) -> str:
        return self.digits

    def __format__(self, spec: str) -> str:
        return self.digits


def cited_number(digits: str) -> int:
    """The number an id writes in the ASCII digits `digits`, leading zeros or not, a `LongNumber` past `MAX_DIGITS`."""
    number = number_of(digits)
    return number if number is not None else LongNumber(digits.lstrip("0"))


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
    segments = tuple(rest.split(".")) if rest else ()
    if not all(_segment_ok(segment) for segment in segments) or (rest == "" and text.endswith(".")):
        return None
    return Address(match.group(1), cited_number(match.group(2)), segments)


def states_long(text: str) -> bool:
    """Whether `text` is an Address whose number is that of no Entry, for its length."""
    parsed = parse(text)
    return parsed is not None and isinstance(parsed.number, LongNumber)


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
