"""The numbers that landed on the default branch above a Ledger's counter (ADR-2.2, AC-draft-32b49e-1): what a Ledger
rewound on the remote leaves for a clone that never saw what it lost, and what a number written by hand leaves too. No
number is granted at or below one while it stands above the counter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Protocol

from ..foundation.errors import TesseraError


@dataclass(frozen=True)
class LandedNumbers:
    """The numbers the default branch's commit `tip` shows of one Registry: `stated`, those its tree states in the
    storage, and `removed`, those its history down to the start in force stated and no file of `tip` does, each with the
    commit that removed it (`converge.landed`); none for a File registry."""

    tip: str
    stated: frozenset[int]
    removed: dict[int, str]

    def above(self, counter: int) -> int | None:
        """The greatest number above `counter`, None when there is none."""
        greatest = max([counter, *self.stated, *self.removed])
        return greatest if greatest > counter else None


class Landings(Protocol):
    """What a grant asks of the default branch (`Allocator`)."""

    def of(self, key: str) -> LandedNumbers | None:
        """What the default branch, as the last fetch left it, shows of the Registry `key`; None for a Ledger whose
        numbers no storage states, the Global registry's."""

    def moved(self) -> None:
        """A fetch ran: the default branch is read again."""

    def refusal(self, key: str, counter: int) -> TesseraError:
        """`E-ALLOC-LANDED` of a grant on the Ledger `key` at `counter`."""


class LandedAbove(TesseraError):
    """`E-ALLOC-LANDED`; `settled`, whether the run fetched again before it, so that no ref read a moment before another
    makes it (ADR-2.2)."""

    def __init__(self, refused: TesseraError, settled: bool = False):
        super().__init__(refused.diagnostics[0])
        self.settled = settled


def passes(found: LandedNumbers, counter: int, given: Iterable[int], claimed: Iterable[int]) -> bool:
    """Whether an act may give the numbers `given` on a Ledger at `counter`: none at or below the greatest that landed
    above it, or an act that adopts that one, which `claimed` then holds: the numbers the act's documents state."""
    greatest = found.above(counter)
    return greatest is None or greatest in claimed or not any(counter < number <= greatest for number in given)
