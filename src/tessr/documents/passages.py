"""Passages and the passage score (ADR-35.2.3), the one statement of both for their two users: `tessr find`
(ADR-36.2.2, ADR-36.2.7) and the review packet.

- **A passage** (`passages`) is a run of non-blank lines inside one part, the lines that part holds and none of its
  child nodes'. A run over `RUN_CHARACTERS` characters is split at line ends: each piece takes lines while it stays
  within the cap, and a single line longer than it is a piece of its own. A piece's characters are those of its text as
  it is served: its lines, decoded, joined by one line feed.
- **A term** (`terms`) is a maximal run of ASCII letters, ASCII digits and bytes of value 128 or more, at least
  `TERM_BYTES` bytes long, its ASCII letters lowered. A passage's features are its terms; a query's, the terms of its
  words.
- **The score** (`Weights`): with N the number of passages counted and df(x) the number of them that hold the feature
  x, the weight w(x) is the whole part of the base-2 logarithm of N / df(x), the number of bits of the integer quotient
  less one; the mass of a passage is the sum of w(x)² over its features, and K the whole part of the mean mass. The
  score of a passage c against a subject q is S² / (K + the mass of c), S the sum of w(x)² over the features they
  share. The mean mass is the sum of df(x) · w(x)² over every feature, divided by N: each feature adds its square to
  the mass of each passage that holds it.

Every number here is an integer or a fraction of two integers (`fractions.Fraction`), compared exactly: no logarithm
and no floating-point number is computed, and no table of Unicode is read."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Mapping, Sequence

from .markdown import SourceLine

RUN_CHARACTERS = 4000
"""The most characters of one passage; a longer run of lines is split at line ends."""
TERM_BYTES = 3
"""The fewest bytes of a term."""
_TERM = re.compile(rb"[0-9a-z\x80-\xff]{%d,}" % TERM_BYTES)


@dataclass(frozen=True)
class Passage:
    """One passage: its first and last lines in its file, counted from 1, and its bytes there, from the start of the
    first line to the end of the last, that line's terminator left out."""

    first: int
    last: int
    start: int
    end: int


def passages(lines: Sequence[SourceLine], held: Iterable[int]) -> list[Passage]:
    """The passages of one part: `lines`, its file's lines (`markdown.split_lines`), and `held`, the numbers of the
    lines the part holds, ascending. Two lines stand in one run when both are non-blank and no other line of the file
    stands between them."""
    out: list[Passage] = []
    run: list[SourceLine] = []

    def close() -> None:
        piece: list[SourceLine] = []
        size = 0
        for line in run:
            grown = size + len(line.text) + (1 if piece else 0)
            if piece and grown > RUN_CHARACTERS:
                out.append(Passage(piece[0].number, piece[-1].number, piece[0].start, piece[-1].end))
                piece, grown = [], len(line.text)
            piece.append(line)
            size = grown
        if piece:
            out.append(Passage(piece[0].number, piece[-1].number, piece[0].start, piece[-1].end))
        run.clear()

    for number in held:
        line = lines[number - 1]
        if line.blank or (run and run[-1].number != number - 1):
            close()
        if not line.blank:
            run.append(line)
    close()
    return out


def text_of(lines: Sequence[SourceLine], first: int, last: int) -> str:
    """The text of lines `first` to `last` as it is served: each line decoded as the engine decodes a line, joined by
    one line feed, with none after the last."""
    return "\n".join(line.text for line in lines[first - 1:last])


def terms(raw: bytes) -> frozenset[bytes]:
    """The terms of `raw`, each once."""
    return frozenset(_TERM.findall(raw.lower()))


@dataclass(frozen=True)
class Weights:
    """What the score reads of the passages counted: `count`, how many there are (N), and `holding`, for each feature
    the number of them that hold it (df)."""

    count: int
    holding: Mapping[bytes, int]

    def weight(self, feature: bytes) -> int:
        """w(x): the bits of the integer quotient N / df(x), less one; 0 for a feature no passage counted holds."""
        held = self.holding.get(feature, 0)
        return (self.count // held).bit_length() - 1 if held else 0

    def mass(self, features: Iterable[bytes]) -> int:
        """The sum of w(x)² over `features`."""
        return sum(self.weight(feature) ** 2 for feature in features)

    @property
    def mean_mass(self) -> int:
        """K: the whole part of the mean mass of the passages counted, 0 when none is."""
        if not self.count:
            return 0
        return sum(held * self.weight(feature) ** 2 for feature, held in self.holding.items()) // self.count

    def scorer(self, subject: frozenset[bytes]):
        """The score of a passage's features against `subject`, as a function: S² / (K + the passage's mass), an
        exact fraction, 0 where the two share no weighted feature."""
        mean = self.mean_mass
        squares = {feature: self.weight(feature) ** 2 for feature in subject}

        def score(features: frozenset[bytes]) -> Fraction:
            shared = sum(squares[feature] for feature in subject & features)
            if not shared:
                return Fraction(0)
            return Fraction(shared * shared, mean + self.mass(features))

        return score
