"""Who is given a number in a Registry (ADR-2.2, *One pure function gives numbers*). `decide` alone makes a `Grant`, and the
functions that write a Ledger's rows take nothing else; `stands` judges what a read-back brings. Neither reads git or the
disk: their callers hand them what the names, the Ledger and the history say."""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from dataclasses import InitVar, dataclass
from itertools import count

from ..foundation import deal

READ, HELD, OUT = "s", "m", "o"
"""How a file's name holds its number: read by the declaration, held and not read, or held by a file that is no candidate."""
Reading = tuple[str, int]
Files = Mapping[str, Reading | None]
"""What the name of each file holds, by its place; None for no number."""

GONE, ENDED = "gone", "ended"
"""What stands for the place of an Entry whose file is gone, and of a row recorded removed or released."""

GIVEN, BACK, IS, REFUSED, ASIDE, UNSEEN = "given", "back", "is", "refused", "asked", "unseen"
"""A new row; a removed row active again; the unbound Entry's own document, no row changed; refused; left aside; refused for
a history that the clone does not hold."""

MINT, FOLDER, PATH = "mint", "folder", "path"
"""An act: `(MINT, place, …)` for new documents, `(FOLDER,)` for every candidate, `(PATH, place, …)` for those named."""

Recorded = Mapping[int, tuple[str, Mapping[str, str]]]
"""Of a removed or unbound number: its place, and which file has the `TEXT` or the `TITLE` alone recorded for it (ADR-5.2)."""
TEXT, TITLE = "text", "title"

_SEAL = object()


@dataclass(frozen=True)
class Grant:
    """That the document at `place` is given `number`. `decide` alone makes one."""

    number: int
    place: str
    seal: InitVar[object] = None

    def __post_init__(self, seal: object) -> None:
        if seal is not _SEAL:
            raise TypeError("a Grant is made by decide alone")


@dataclass(frozen=True)
class Decision:
    """What an act gives: `verdicts`, the word and the number of each place it judged; `grants`, one for each number given or
    returned; `passed`, the numbers it stepped over. A refused act grants nothing."""

    verdicts: Mapping[str, tuple[str, int]]
    grants: tuple[Grant, ...] = ()
    passed: tuple[int, ...] = ()

    @property
    def refused(self) -> tuple[int, ...]:
        """The numbers it is refused for."""
        return tuple(number for word, number in self.verdicts.values() if word == REFUSED)


@deal.ensure(lambda counter, passed=(), *, result: result > counter and result not in passed,
             message="a number given is above the counter, and is none of those passed over")
def following(counter: int, passed: Collection[int] = ()) -> Iterator[int]:
    """The numbers a grant gives above `counter`, in order, those of `passed` over."""
    yield from (number for number in count(counter + 1) if number not in passed)


def held_by_name(files: Files) -> frozenset[int]:
    """The numbers that a name holds, however it holds them: no document that bears none is given one."""
    return frozenset(held[1] for held in files.values() if held is not None)


def taken(files: Files, rows: Collection[int], hist: Collection[int], elsewhere: Collection[int]) -> frozenset[int]:
    """The numbers that no document which bears none is given."""
    return held_by_name(files) | frozenset(rows) | frozenset(hist) | frozenset(elsewhere)


def _bearers(files: Files, number: int) -> list[str]:
    return [place for place, held in files.items() if held == (READ, number)]


def _bound(rows: Mapping[int, str]) -> frozenset[str]:
    return frozenset(place for place in rows.values() if place not in (GONE, ENDED))


def _landed(files: Files, rows: Mapping[int, str], counter: int, hist: Collection[int], kept: Collection[int]) -> int:
    """The greatest number above `counter` that no row holds and that a file which is no Entry bears, or that was removed;
    0 for none."""
    bound = _bound(rows)
    borne = [held[1] for place, held in files.items() if held is not None and held[0] == READ and place not in bound]
    return max((number for number in (*borne, *(number for number in hist if number not in kept))
                if number > counter and number not in rows), default=0)


def _claim(place: str, number: int, files: Files, rows: Mapping[int, str], hist: Collection[int], rec: Recorded,
           seen: bool) -> tuple[str, int]:
    """What the document at `place` gets of `number`, which it bears."""
    alone = len(_bearers(files, number)) == 1
    recorded_at, same = rec.get(number, ("", {}))
    row = rows.get(number)
    if row == GONE:
        bound = _bound(rows)
        first = sum(bearer not in bound for bearer in _bearers(files, number)) == 1
        return (IS if recorded_at == place and place in same and first else REFUSED), number
    if row is not None and row != ENDED:
        return REFUSED, number
    if row is None and not seen:
        return UNSEEN, 0
    if not alone or (row == ENDED or number in hist) and same.get(place) != TEXT:
        return REFUSED, number
    return (GIVEN if row is None else BACK), number


def decide(files: Files, rows: Mapping[int, str], counter: int, act: tuple[str, ...], hist: Collection[int] = (),
           kept: Collection[int] = (), rec: Recorded = {}, seen: bool = True, elsewhere: Collection[int] = ()) -> Decision:
    """What `act` gives in a Registry whose Ledger stands at `counter` with `rows`, each number's place, `GONE` or `ENDED`.
    `hist`, the numbers of no row that the history shows removed; `kept`, those of them that stop no act, an exclusion or a
    `reused` line covering them; `rec`, what is recorded of the removed and of the unbound numbers; `seen`, whether the clone
    holds the history; `elsewhere`, the numbers that another head of the Ledger records. An act gives all its numbers or
    none, and those that no name claims in the order of its places."""
    bound = _bound(rows)
    named = act[1:] if act[0] != FOLDER else sorted(files)
    judged = named if act[0] == MINT else [place for place in named if place not in bound
                                           and not ((held := files[place]) is not None and held[0] == OUT)]
    said: dict[str, tuple[str, int]] = {}
    counted: list[str] = []
    for place in judged:
        held = None if act[0] == MINT else files[place]
        if held is not None and held[0] == READ:
            said[place] = _claim(place, held[1], files, rows, hist, rec, seen)
        elif held is not None and act[0] == FOLDER:
            said[place] = ASIDE, held[1]
        else:
            said[place] = (GIVEN if seen else UNSEEN), 0
            counted.append(place)
    if any(word in (REFUSED, UNSEEN) for word, _ in said.values()):
        return Decision({place: verdict for place, verdict in said.items() if verdict[0] in (REFUSED, UNSEEN)})
    claimed = {number for word, number in said.values() if word == GIVEN and number}
    landed = _landed(files, rows, counter, hist, kept)
    if landed and landed not in claimed:
        below = [place for place, (word, number) in said.items() if word == GIVEN and (not number or counter < number < landed)]
        if below:
            return Decision(dict.fromkeys(below, (REFUSED, landed)))
    start = max(counter, *claimed, 0)
    given = dict(zip(counted, following(start, taken(files, rows, hist, elsewhere))))
    said.update((place, (GIVEN, number)) for place, number in given.items())
    fresh = frozenset(given.values())
    return Decision(said, tuple(Grant(number, place, _SEAL) for place, (word, number) in said.items() if word in (GIVEN, BACK)),
                    tuple(number for number in range(start + 1, max(fresh, default=start)) if number not in fresh))


def stands(grants: Collection[Grant], before: Files, files: Files, rows: Mapping[int, str], counter: int,
           hist: Collection[int], kept: Collection[int], rec: Recorded) -> bool:
    """Whether `grants`, decided on the files `before`, stand on what the read-back brings (ADR-2.2, *Every grant compares
    again on its read-back*): each document still has its number, or no other has taken it, and no number that landed is
    above `counter`."""
    return first_lost(grants, before, files, hist, rec) is None and not _landed(files, rows, counter, hist, kept)


def first_lost(grants: Collection[Grant], before: Files, files: Files, hist: Collection[int], rec: Recorded) -> Grant | None:
    """The first of `grants` that another document has taken, None for none."""
    for grant in grants:
        claimed = before.get(grant.place) == (READ, grant.number)
        others = [held[0] for place, held in files.items() if held is not None and held[1] == grant.number
                  and place != grant.place]
        if files.get(grant.place) != (READ, grant.number) and (READ in others or others and not claimed):
            return grant
        if grant.number in hist and rec.get(grant.number, ("", {}))[1].get(grant.place) != TEXT:
            return grant
    return None
