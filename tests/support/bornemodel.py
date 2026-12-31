"""The steps of `models/borne-numbers/BorneNumbers.tla`, one clone and no rule taken out, in Python: `graph` lists each step
between two states that `Next` allows. TLC's own graph of the same bounds, `tlc -dump dot,actionlabels`, has the same
states and the same steps, compared on 2026-12-30; `RULES` is the text it was compared at. The names are the model's."""

from __future__ import annotations

from collections.abc import Iterator
from hashlib import sha256
from itertools import product
from typing import Any, NamedTuple

from support.world import REPO

RULES = "127a3e18ec636489d99031d70172cc1f2ae316a5b095870afa32ed9147aa0d7b"
D, R, N, HANDS = 2, 1, 3, 2
"""Documents, the greatest number that a name states, numbers, and acts by hand."""
NONE, GONE = ("n", 0), ("g", 0)
NAMES = (NONE, *product("th", range(1, R + 1)))
DOCS, NUMBERS = range(1, D + 1), range(1, N + 1)
ZERO = (0,) * N


class Ledger(NamedTuple):
    cnt: int = 0
    row: tuple[int, ...] = ZERO
    end: tuple[int, ...] = ZERO


class View(NamedTuple):
    m: tuple[tuple[str, int], ...] = (GONE,) * D
    l: Ledger = Ledger()
    x: tuple[int, ...] = ZERO
    h: tuple[bool, ...] = (False,) * N


class Clone(NamedTuple):
    got: bool = False
    view: View = View()
    op: frozenset[tuple[int, int]] = frozenset()
    sent: bool = False


class State(NamedTuple):
    main: tuple[tuple[str, int], ...]
    led: Ledger = Ledger()
    at: Clone = Clone()
    told: frozenset[Any] = frozenset()
    said: frozenset[int] = frozenset()
    late: frozenset[Any] = frozenset()
    was: frozenset[Any] = frozenset()
    hands: int = 0
    lost: tuple[int, ...] = ZERO
    first: tuple[int, ...] = ZERO


def rules() -> str:
    """The digest of the model's text below its heading."""
    text = (REPO / "models/borne-numbers/BorneNumbers.tla").read_text("utf-8")
    return sha256(text[text.index("EXTENDS"):].encode()).hexdigest()


def put(held: tuple, at: int, value: Any) -> tuple:
    return (*held[:at - 1], value, *held[at:])


def acts(view: View) -> Iterator[tuple[str, frozenset[int], frozenset[int]]]:
    """Each act that the clone may ask for on `view`: its word, its documents, and those named by their own path."""
    unheld = frozenset(d for d in DOCS if view.m[d - 1] != GONE and d not in view.l.row)
    if unheld:
        yield "Folder", unheld, frozenset()
    for d in DOCS:
        if d in unheld:
            yield "Path", frozenset({d}), frozenset({d})
        elif view.m[d - 1] == GONE and d not in view.l.row:
            yield "Mint", frozenset({d}), frozenset({d})


def given(view: View, documents: frozenset[int], named: frozenset[int]) -> frozenset[tuple[int, int]] | str | None:
    """What the rule gives: a number for each document; `refused`; or None where the model has no number left."""
    m, l, x, _ = view
    claims = {d: m[d - 1][1] for d in documents if m[d - 1][0] == "t"}
    counted = sorted(d for d in documents if m[d - 1][0] in "ng" or m[d - 1][0] == "h" and d in named)
    for d, n in claims.items():
        if l.row[n - 1] or (l.end[n - 1] or x[n - 1]) not in (0, d) or any(m[e - 1] == m[d - 1] for e in DOCS if e != d):
            return "refused"
    top = max(above(m, l, x), default=0)
    if top and top not in claims.values() and (counted or any(l.cnt < n < top for n in claims.values())):
        return "refused"
    borne = {name[1] for name in m}
    free = [n for n in range(max(l.cnt, *claims.values(), 0) + 1, N + 1) if n not in borne and not l.row[n - 1] and not l.end[n - 1]]
    return frozenset(claims.items()) | frozenset(zip(counted, free)) if len(free) >= len(counted) else None


def above(m: tuple[tuple[str, int], ...], l: Ledger, x: tuple[int, ...]) -> list[int]:
    """The numbers above the counter, in no row, that a document bears or that one alone left."""
    return [n for n in NUMBERS if n > l.cnt and not l.row[n - 1] and (x[n - 1] or ("t", n) in m)]


def pushed(led: Ledger, op: frozenset[tuple[int, int]], x: tuple[int, ...]) -> Ledger:
    top = max(led.cnt, *(n for _, n in op))
    new = {n: d for d, n in op}
    return Ledger(top, tuple(new.get(n, led.row[n - 1]) for n in NUMBERS),
                  tuple(led.end[n - 1] or x[n - 1] if not led.row[n - 1] and n <= top else led.end[n - 1] for n in NUMBERS))


def reported(state: State) -> bool:
    """Whether the read-back lets the act report."""
    main, op = state.main, state.at.op
    seen = tuple(0 if hidden else d for d, hidden in zip(state.first, state.at.view.h))

    def alone(d: int, n: int) -> bool:
        ways = ("t",) if (d, ("t", n), n) in state.was else ("t", "h")
        return main[d - 1] == ("t", n) or not any(main[e - 1] in [(way, n) for way in ways] for e in DOCS if e != d)

    return all(alone(d, n) and seen[n - 1] in (0, d) for d, n in op) and not above(main, state.led, seen)


def steps(s: State) -> Iterator[tuple[str, State]]:
    """Each step from `s`, with the name TLC gives it."""
    at, quiet = s.at, Clone()
    if not at.op:
        hidden = tuple(bool(first) and not lost for first, lost in zip(s.first, s.lost))
        yield "Fetch", s._replace(at=at._replace(got=True, view=View(s.main, s.led, s.lost, hidden)))
        for word, documents, named in acts(at.view) if at.got else ():
            op = given(at.view, documents, named)
            if op and op != "refused":
                yield word, s._replace(at=at._replace(op=op),
                                       said=s.said | {d for d in named if at.view.m[d - 1][0] == "h"})
    else:
        if at.sent:
            yield "ReadBack", s._replace(told=s.told | at.op if reported(s) else s.told, at=quiet)
        elif s.led == at.view.l:
            yield "Push", s._replace(led=pushed(s.led, at.op, at.view.x), at=at._replace(sent=True),
                                     was=s.was | {(d, at.view.m[d - 1], n) for d, n in at.op})
        else:
            yield "Push", s._replace(at=quiet)
        yield "Crash", s._replace(at=quiet)
    if s.hands < HANDS:
        for d, name in product(DOCS, (*NAMES, GONE)):
            if name != s.main[d - 1] and d not in s.led.row:
                yield "ByHand", _named(s, d, name)._replace(hands=s.hands + 1, lost=_left(s, d, name, s.lost),
                                                            first=_left(s, d, name, s.first))
        if any(s.lost) and all(not lost or s.led.end[n] or s.led.row[n] for n, lost in enumerate(s.lost)):
            yield "Horizon", s._replace(hands=s.hands + 1, lost=ZERO)
    for d, n in s.told:
        if s.main[d - 1] == GONE:
            yield "Lands", _named(s, d, ("t", n))


def _named(s: State, d: int, name: tuple[str, int]) -> State:
    late = {pair for pair in s.late if pair[0] != d or pair[1] == name[1]}
    return s._replace(main=put(s.main, d, name),
                      late=frozenset(late | {(d, n) for e, n in s.told if e != d and n == name[1]}))


def _left(s: State, d: int, name: tuple[str, int], x: tuple[int, ...]) -> tuple[int, ...]:
    held = s.main[d - 1]
    alone = held[0] == "t" and name != held and not s.led.row[held[1] - 1] and not x[held[1] - 1]
    return put(x, held[1], d) if alone and held not in (s.main[e - 1] for e in DOCS if e != d) else x


def graph() -> Iterator[tuple[State, str, State]]:
    """Every step, from every first state, once from each state that has it."""
    waiting = [State(main) for main in product((*NAMES, GONE), repeat=D)]
    seen = set(waiting)
    while waiting:
        state = waiting.pop()
        for word, after in steps(state):
            yield state, word, after
            if after not in seen:
                seen.add(after)
                waiting.append(after)
