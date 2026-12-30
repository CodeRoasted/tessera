"""What an act may give in a Registry (ADR-2.2): the one place where the numbers it gives are compared with the counters on
record, with the numbers that landed on the default branch, and with the places the Ledger holds. The allocator asks
it for every commit it builds and for every read-back (`Allocator.child`, `Allocator.write`), so no caller compares."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Protocol

from ..config.template import fold_key
from ..foundation import deal
from ..foundation.errors import TesseraError
from .deciding import Files, following as following
from .ledger import RELEASED, LedgerHead, Row


@dataclass(frozen=True)
class Given:
    """The numbers one act gives in a Registry: `places`, the locator each is given to; `claimed`, those the documents it
    adopts state, none for a number the counter gave; `gone`, those it records removed, which it gives to no document;
    `passed`, those it steps over because a held Ledger head records them, by which it is judged as by those it gives: it
    would have given one of them."""

    places: Mapping[int, str]
    claimed: frozenset[int] = frozenset()
    gone: frozenset[int] = frozenset()
    passed: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Removal:
    """The document that bore a number and that `commit` took out of the default branch, or the act that the Ledger records it
    by (ADR-2.2, *A removed number stays with its document, for ever*): where it stood, and its text; `commit`, empty where
    nothing tells it."""

    commit: str
    locator: str
    blob: str


@dataclass(frozen=True)
class LandedNumbers:
    """The numbers the default branch's commit `tip` shows of one Registry: `stated`, those its tree states in the
    storage, each with the locators that state it, and `removed`, those its history down to the start in force stated and
    no file of `tip` does, each with the commit that removed it (`converge.landed`); none for a File registry; `names`, what
    each file name of its storage holds (`deciding.Files`); `gone`, those removed that stop no grant: an exclusion covers
    them, or a row bore them, which no `reused` line can name; `documents`, the first document that bore each number that the
    history of a directory shows removed."""

    tip: str
    stated: Mapping[int, tuple[str, ...]]
    removed: Mapping[int, str] = field(default_factory=dict)
    names: Files = field(default_factory=dict)
    gone: frozenset[int] = frozenset()
    documents: Mapping[int, Removal] = field(default_factory=dict)

    def beside(self, places: Iterable[str]) -> LandedNumbers:
        """These numbers but those that the files at `places`, the Entries', alone state: an Entry has its own number."""
        held = frozenset(places)
        return replace(self, stated={number: free for number, found in self.stated.items()
                                     if (free := tuple(place for place in found if place not in held))})

    def above(self, counter: int) -> int | None:
        """The greatest number above `counter`, None when there is none."""
        greatest = max([counter, *self.stated, *self.removed])
        return greatest if greatest > counter else None

    def elsewhere(self, given: Given) -> int | None:
        """The greatest number of `given` that `tip` states in another document than the one it is given to: a claimed one
        at another place, and one the counter gave at any. None when there is none."""
        return max((number for number, place in [*given.places.items(), *((number, None) for number in given.passed)]
                    if number in self.stated and number not in given.gone
                    and not (number in given.claimed and place in self.stated[number])), default=None)

    def _claims(self, given: Given, number: int) -> bool:
        """Whether an act claims `number` where it landed, or for a document brought back, whose text its caller compares."""
        return number in given.claimed and (number in self.removed or given.places.get(number) in self.stated.get(number, ()))

    def _leaves(self, given: Given, counter: int) -> bool:
        """What ADR-2.2 asks of an act that may give `given`: no number is one that another document of the default branch
        states, and none is given below the last that landed unless the act accounts for that one."""
        def accounted(number: int) -> bool:
            return number in given.gone or self._claims(given, number)

        numbers = {*given.places, *given.passed}
        if not all(accounted(number) for number in numbers & self.stated.keys()):
            return False
        last = max((*self.stated, *self.removed), default=0)
        return last <= counter or accounted(last) or all(number <= counter or number > last for number in numbers)

    @deal.ensure(lambda self, given, counter, result: result is not None or self._leaves(given, counter),
                 message="a number that landed is given to no other document, and none is given below the last that landed")
    def stops(self, given: Given, counter: int) -> int | None:
        """The number that landed for which an act may not give `given` on a Ledger at `counter`, None when it may: the
        greatest above the counter, where one is given at or below it and the act does not claim it where it landed; else
        one given elsewhere than it landed."""
        greatest = self.above(counter)
        if greatest is not None and any(counter < number <= greatest for number in (*given.places, *given.passed)) and not (
                greatest in given.gone or self._claims(given, greatest)):
            return greatest
        return self.elsewhere(given)


class Landings(Protocol):
    """What a grant asks of the default branch (`Allocator`)."""

    def of(self, key: str) -> LandedNumbers | None:
        """What the default branch, as the last fetch left it, shows of the Registry `key`; None for a Ledger whose
        numbers no storage states, the Global registry's."""

    def files(self, key: str) -> Files:
        """What the names hold in the storage of the Registry `key`, on the default branch and in the working tree, whose
        files that the default branch lacks stop no act; none for the Global registry."""

    def removals(self, key: str, numbers: Collection[int]) -> Mapping[int, Removal]:
        """The document that bore each of `numbers` first, of those that the history of the default branch shows removed
        from the Registry `key`, or that a `reused` line names; one that this clone cannot tell is left out."""

    def removal(self, key: str, head: LedgerHead | None, number: int) -> Removal | None:
        """The removed document that `number` belongs to, as the Ledger `head` records it, else as the history shows it;
        None for a number that no document lost."""

    def cut(self) -> str | None:
        """Why this clone may not hold the history of the default branch down to the Horizon, None where it does."""

    def moved(self, tip: str | None = None) -> None:
        """A fetch ran: the default branch is at `tip`, read again when None."""

    def refusal(self, key: str, counter: int, number: int, granted: str | None = None) -> TesseraError:
        """`E-ALLOC-LANDED` of a grant on the Ledger `key` at `counter`, for `number`, which landed; `granted`, the locator
        the Ledger now records it at, where the refused act gave that very number."""


class LandedAbove(TesseraError):
    """`E-ALLOC-LANDED`; `settled`, whether the run fetched again before it, so that no ref read a moment before another
    makes it (ADR-2.2)."""

    def __init__(self, refused: TesseraError, settled: bool = False):
        super().__init__(refused.diagnostics[0])
        self.settled = settled


@dataclass(frozen=True)
class Taken:
    """A new row whose place `holder` holds: an Entry of the Ledger, or, `beside`, a row of the same commit."""

    row: Row
    holder: Row
    beside: bool


class Places:
    """The places one Registry's Entries hold (ADR-2.2, *A place holds one Entry*): each row's locator under full case
    folding and NFC, a released row's left out."""

    def __init__(self, rows: Iterable[Row]):
        self._held = {fold_key(row.locator): row for row in rows if row.state != RELEASED}

    def holder(self, locator: str) -> Row | None:
        """The row that holds the place `locator`, None when it is free."""
        return self._held.get(fold_key(locator))

    def _free(self, rows: Collection[Row]) -> bool:
        places = {fold_key(row.locator) for row in rows}
        return len(places) == len(rows) and self._held.keys().isdisjoint(places)

    @deal.ensure(lambda self, rows, result: (result is None) == self._free(rows),
                 message="a place holds one Entry: it is refused when another holds it, and then alone")
    @deal.ensure(lambda self, rows, result: result is None or result.row in rows
                 and fold_key(result.row.locator) == fold_key(result.holder.locator),
                 message="what is refused is a new row, with the row that holds its place")
    def taken(self, rows: Collection[Row]) -> "Taken | None":
        """The first of `rows`, new rows of one commit, whose place an Entry holds, a row before it in the same commit
        included; None when each place is free."""
        added: dict[str, Row] = {}
        for row in rows:
            key = fold_key(row.locator)
            holder = self._held.get(key) or added.get(key)
            if holder is not None:
                return Taken(row, holder, key not in self._held)
            added[key] = row
        return None
