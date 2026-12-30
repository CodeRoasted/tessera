"""Every case of a grant up to a number of files and of numbers, and what ADR-2.2 says of each, written apart from the
code. `cases` yields each case once; `differs` compares one answer of `decide` with it."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import product
from typing import Any

from support.deciding import ASIDE, BACK, ENDED, GIVEN, GONE, HELD, IS, OUT, READ, REFUSED, UNSEEN, Case

PLACES = "a", "b", "c"
NEW = "new"
"""The place of a mint: no file of a case."""


def readings(numbers: int) -> list[tuple[str, int] | None]:
    """What one name can hold."""
    return [None, *((way, number) for way in (READ, HELD, OUT) for number in range(1, numbers + 1))]


def cases(files: int, numbers: int, first: tuple[str, int] | None | str = "any") -> Iterator[Case]:
    """Each case of `files` files and `numbers` numbers; `first`, those whose first file's name holds that alone."""
    places = PLACES[:files]
    for held in product(*([first] if at == 0 and first != "any" else readings(numbers) for at in range(files))):
        names = dict(zip(places, held))
        for states in product((None, "removed", "covered", GONE, ENDED, *places), repeat=numbers):
            bound = [state for state in states if state in names]
            if len(bound) == len(set(bound)):
                yield from _of(names, dict(enumerate(states, 1)), [place for place in places if place not in bound])


def _of(names: dict[str, Any], states: dict[int, str | None], free: list[str]) -> Iterator[Case]:
    rows = {number: state for number, state in states.items() if state not in (None, "removed", "covered")}
    hist = tuple(number for number, state in states.items() if state in ("removed", "covered"))
    kept = tuple(number for number, state in states.items() if state == "covered")
    known = [[(number, record) for record in _records(number, state, names, free)]
             for number, state in states.items() if number in hist or state in (GONE, ENDED)]
    acts = [("mint", NEW), ("folder",), *(("path", place) for place in free)]
    for counter in range(max(rows, default=0), len(states) + 1):
        for act, record, seen in product(acts, product(*known), (True, False)):
            yield Case(names, rows, counter, act, hist, kept, dict(record), seen)


def _records(number: int, state: str | None, names: dict[str, Any], free: list[str]) -> Iterator[tuple[str, dict[str, str]]]:
    """Where the document of `number` stood, and which of the files that state it has its text, its title or neither."""
    who = [place for place in free if names[place] == (READ, number)]
    for place in ("elsewhere", *(who if state == GONE else ())):
        for same in product((None, "title", "text"), repeat=len(who)):
            yield place, {at: what for at, what in zip(who, same) if what}


def expected(case: Case) -> tuple[dict[str, tuple[str, int]], dict[str, set[str]]]:
    """What the act answers for each place, and, when it is refused, the refusals open to each place: an act gives all its
    numbers or none."""
    files, rows, counter, act, hist, kept, rec, seen = case
    free = {place: held for place, held in files.items() if place not in rows.values()}
    bears = {place: held[1] for place, held in free.items() if held and held[0] == READ}
    bearers = [held[1] for held in files.values() if held and held[0] == READ]
    candidates = sorted(place for place, held in free.items() if not (held and held[0] == OUT))
    named = {"mint": act[1:], "folder": candidates, "path": [place for place in act[1:] if place in candidates]}[act[0]]
    aside = [place for place in named if act[0] == "folder" and files[place] and files[place][0] == HELD]
    claims = {place: bears[place] for place in named if place in bears}
    counted = [place for place in named if place not in claims and place not in aside]
    said: dict[str, tuple[str, int]] = {place: (ASIDE, files[place][1]) for place in aside}
    refused: dict[str, set[str]] = {}

    for place, number in claims.items():
        where, same = rec.get(number, ("", {}))
        row = rows.get(number)
        if row == GONE:
            said[place], owner = (IS, number), where == place and place in same
        elif row == ENDED or number in hist:
            said[place], owner = (BACK if row == ENDED else GIVEN, number), same.get(place) == "text"
        else:
            said[place], owner = (GIVEN, number), row is None
        if not owner or (list(bears.values()) if row == GONE else bearers).count(number) > 1:
            refused.setdefault(place, set()).add(REFUSED)
    if not seen:
        for place in (*counted, *(place for place, number in claims.items() if number not in rows)):
            refused.setdefault(place, set()).add(UNSEEN)

    claimed = {number for word, number in said.values() if word == GIVEN}
    landed = max((number for number in (*bears.values(), *(number for number in hist if number not in kept))
                  if number > counter and number not in rows), default=0)
    if landed and landed not in claimed and (counted or any(counter < number < landed for number in claimed)):
        for place in (*counted, *(place for place, (word, _) in said.items() if word == GIVEN)):
            refused.setdefault(place, set()).add(REFUSED)

    taken = {held[1] for held in files.values() if held} | set(rows) | set(hist)
    last = max(counter, *claimed, 0)
    for place in counted:
        last = min(number for number in range(last + 1, last + len(taken) + 2) if number not in taken)
        said[place] = GIVEN, last
    return said, refused


def differs(case: Case, answer: Any) -> str | None:
    """What of `answer`, the answer of `decide` to `case`, the contract does not say; None where it says it all."""
    said, refused = expected(case)
    got = {place: tuple(verdict) for place, verdict in answer.verdicts.items()}
    grants = sorted((grant.place, grant.number) for grant in answer.grants)
    if refused:
        shown = {place: word for place, (word, _) in got.items() if word in (REFUSED, UNSEEN)}
        if grants or not shown or any(word not in refused.get(place, ()) for place, word in shown.items()) or any(
                word in (GIVEN, BACK, IS) for word, _ in got.values()):
            return f"refused: {refused}"
        return None
    if got != said:
        return f"{said}"
    if grants != sorted((place, number) for place, (word, number) in said.items() if word in (GIVEN, BACK)):
        return f"one Grant for each number given or returned: {said}"
    if case.act[0] == "mint":
        given = said[NEW][1]
        over = {number for number in range(case.counter + 1, given)}
        if set(answer.passed) != over:
            return f"the numbers stepped over: {sorted(over)}"
    return None
