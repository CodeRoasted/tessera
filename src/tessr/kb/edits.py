"""The edits a view makes in a root's text (ADR-30.2.5), and the served text's offsets."""

from __future__ import annotations

import bisect
from dataclasses import dataclass

MARKER = b"[withheld]"
"""The one marker (ADR-30.2.4): the same bytes at every place it stands, never numbered, never derived from what it
replaces, holding no line ending."""


@dataclass(frozen=True)
class Edit:
    """Bytes `[start, end)` of a root's text replaced by `new`."""

    start: int
    end: int
    new: bytes

    def meets(self, start: int, end: int) -> bool:
        return self.start < end and start < self.end


def line_end(text: bytes, at: int) -> int:
    """The offset just past the line ending at or after `at`, or the text's end."""
    found = text.find(b"\n", at)
    return len(text) if found < 0 else found + 1


def link_edits(text: bytes, within: list[int], destination: list[int]) -> list[Edit]:
    """What leaves of a markdown link when its destination goes: a reference definition is cut, its line ending
    included, from its line's first byte; an inline link or an image keeps its link text, or its alternative text, and
    loses the brackets around it and its destination."""
    start, end = within
    head = text[start:destination[0]]
    if head.rstrip().endswith(b"]:"):
        return [Edit(text.rfind(b"\n", 0, start) + 1, line_end(text, end), b"")]
    opening = 2 if head.startswith(b"![") else 1
    closing = head.rfind(b"](")
    return [Edit(start, start + opening, b""), Edit(start + closing, end, b"")]


def applied(text: bytes, edits: list[Edit]) -> tuple[bytes, list[Edit]]:
    """The text with `edits` applied, from its last byte to its first, and the edits kept, sorted: an edit inside
    another goes with it (a Citation inside a cut reference definition). The graph's spans nest or stand apart, so
    two edits that overlap otherwise are a defect of the graph, never an input to serve."""
    kept: list[Edit] = []
    for edit in sorted(edits, key=lambda edit: (edit.start, -edit.end)):
        if kept and kept[-1].start <= edit.start and edit.end <= kept[-1].end:
            continue
        if kept and edit.start < kept[-1].end:
            raise RuntimeError(f"two cuts of one root overlap, [{kept[-1].start}, {kept[-1].end}) and "
                               f"[{edit.start}, {edit.end}): the graph's spans neither nest nor stand apart")
        kept.append(edit)
    served = bytearray(text)
    for edit in reversed(kept):
        served[edit.start:edit.end] = edit.new
    return bytes(served), kept


class Offsets:
    """Positions in a root's text moved into its served text by the edits kept on it, sorted and apart: a position
    moves by every edit that ends at or before it. So a range's end standing at a cut's end, a section whose last
    subsection is cut, takes the cut in; a range starting where a cut ends starts after it. `served`, the text they
    serve."""

    def __init__(self, edits: list[Edit], served: bytes):
        self.edits = edits
        self.served = served
        self.ends = [edit.end for edit in edits]
        self.shifts = [0]
        for edit in edits:
            self.shifts.append(self.shifts[-1] + len(edit.new) - (edit.end - edit.start))

    def touched(self, start: int, end: int) -> bool:
        """Whether `[start, end)` meets the bytes of an edit."""
        return any(edit.meets(start, end) for edit in self.edits)

    def at(self, position: int) -> int:
        return position + self.shifts[bisect.bisect_right(self.ends, position)]

    def range(self, within: list[int]) -> list[int]:
        return [self.at(within[0]), self.at(within[1])]
