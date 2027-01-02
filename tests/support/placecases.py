"""Every small tree of the rule on file names (ADR-5.2; `support.placerule`). Three entries stand at `a`, `b` and `c` on the
Default branch, or the first two alone, and one more name is free, or is one that an Entry has had."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import chain, combinations, permutations, product

from support.placerule import Doc, Entry, Tree

NEWEST, EDITED, OLD, RETITLED, NEW, FAILS, ALIKE = "newest", "edited", "old", "retitled", "new", "fails", "alike"
SAME = Doc("the one text", "the one body", "the one title")
Held = tuple[str, int] | None


def document(held: tuple[str, int], name: str, alike: bool) -> Doc:
    """What a name holds: a version of the Entry's document, a text of nobody's, a file that no reader reads."""
    kind, n = held
    if kind == ALIKE:
        return SAME
    return {NEWEST: Doc(f"newest {n}", f"body {n}", f"title {n}"), EDITED: Doc(f"edited {n} {name}", f"edited {n} {name}", f"title {n}"),
            OLD: Doc(f"old {n}", f"old {n}", f"old title {n}"), RETITLED: Doc(f"retitled {n}", f"body {n}", f"new title {n}"),
            NEW: Doc(f"new {name}", f"new {name}", f"new {name}"), FAILS: Doc(f"fails {name}", "", None)}[kind]


def contents(numbers: tuple[int, ...], alike: bool, unread: frozenset[int]) -> list[Held]:
    """What one name can hold. Of two entries with one text, and of one whose newest version fails, no file is the same text
    under another title: nothing could tell it."""
    found: list[Held] = [None, (NEW, 0), (FAILS, 0)]
    for n in numbers:
        if alike and n in (1, 2):
            found.append((OLD, n))
            continue
        found += [(NEWEST, n), (EDITED, n), (OLD, n)] + ([] if n in unread else [(RETITLED, n)])
    return [*found, (ALIKE, 0)] if alike else found


def tree(held: dict[str, Held], *, had: dict[int, set[str]], lines: dict[int, str] | None = None,
         unread: frozenset[int] = frozenset(), alike: bool = False, retired: frozenset[int] = frozenset(),
         recorded: dict[int, str] | None = None, place: dict[int, str | None] | None = None,
         followed: dict[int, tuple[str, ...]] | None = None, blank: bool = False,
         behind: frozenset[str] = frozenset()) -> Tree:
    homes = {n: "abc"[n - 1] for n in had}
    files = {name: document(what, name, alike) for name, what in held.items() if what}
    entries, main = {}, {}
    for n, home in homes.items():
        newest = SAME if alike and n in (1, 2) else document((NEWEST, n), home, False)
        main[home] = newest.text
        titles = {f"old title {n}"} | (set() if n in unread else {newest.title})
        moves = tuple(name for name, one in files.items() if name not in main and name not in homes.values()
                      and one.text == newest.text) if home not in files else ()
        entries[n] = Entry(frozenset({home, *had[n]}), (place or {}).get(n, home), (recorded or {}).get(n, home),
                           (followed or {}).get(n, moves), Doc(newest.text, "", None) if n in unread else newest,
                           frozenset({newest.text, f"old {n}"}), frozenset(titles), n in retired)
    changed = frozenset(name for name in {*held, *main} if (files[name].text if name in files else None) != main.get(name))
    return Tree(entries, files, lines or {}, changed, frozenset({SAME.text}) if blank else frozenset(), behind)


def _each(numbers: tuple[int, ...], names: str, alike: bool, unread: frozenset[int]) -> Iterator[dict[str, Held]]:
    for held in product(contents(numbers, alike, unread), repeat=len(names)):
        yield dict(zip(names, held))


def _had(numbers: tuple[int, ...], spare: str) -> list[dict[int, set[str]]]:
    return [{n: {spare} if n == owner else set() for n in numbers} for owner in (0, *numbers)]


def _subsets(numbers: tuple[int, ...]) -> list[frozenset[int]]:
    return [frozenset(some) for size in range(len(numbers) + 1) for some in combinations(numbers, size)]


def two_entries() -> Iterator[Tree]:
    """Two entries and three names, each with each pair of lines, each newest version read or not."""
    for alike, unread in product((False, True), _subsets((1, 2))):
        for held, had, first, second in product(_each((1, 2), "abc", alike, unread), _had((1, 2), "c"), ("", *"abc"), ("", *"abc")):
            lines = {n: name for n, name in ((1, first), (2, second)) if name}
            yield tree(held, had=had, lines=lines, unread=unread, alike=alike)


def beside_it() -> Iterator[Tree]:
    """Two entries and three names, each with one more fact: a text that says nothing, a branch that is behind, a retired Entry,
    a document that landed elsewhere than the Ledger records, and git's moves as the commits of a branch give them."""
    none = frozenset()
    for held, had in product(_each((1, 2), "abc", True, none), _had((1, 2), "c")):
        yield tree(held, had=had, alike=True, blank=True)
    for held, had in product(_each((1, 2), "abc", False, none), _had((1, 2), "c")):
        for name in "abc":
            yield tree(held, had=had, behind=frozenset(name))
        for line in ({}, {2: "c"}, {1: "b"}):
            yield tree(held, had=had, lines=line, retired=frozenset({2}))
        for name in "abc":
            yield tree(held, had=had, followed={1: (name,)})
        for pair in (("a", "c"), ("b", "c")):
            yield tree(held, had=had, followed={1: pair})
        yield tree(held, had=had, followed={1: ("c",), 2: ("c",)})
    for held, line, gone in product(_each((1, 2), "abc", False, none), ("", *"abc"), (False, True)):
        yield tree(held, had={1: {"c"}, 2: set()}, lines={1: line} if line else {}, recorded={1: "a"},
                   place={1: None if gone else "c"})


def three_entries(held_by_d: int) -> Iterator[Tree]:
    """Three entries and four names, one line or none, the first newest version read or not; `held_by_d` has had `d`, 0 for
    none. Of the trees that exchanging two entries makes one of the other, one."""
    for alike, unread in product((False, True), (frozenset(), frozenset({1}))):
        alone = {1} | ({2} if alike else set()) if unread or alike else set()
        orders = [order for order in permutations((1, 2, 3)) if all(order[n - 1] == n for n in alone | {held_by_d} - {0})]
        for held in _each((1, 2, 3), "abcd", alike, unread):
            for n, name in chain([(0, "")], product((1, 2, 3), "abcd")):
                if all(_key(held, n, name) <= _key(*_swapped(held, n, name, order)) for order in orders[1:]):
                    yield tree(held, had={m: {"d"} if m == held_by_d else set() for m in (1, 2, 3)},
                               lines={n: name} if n else {}, unread=unread, alike=alike)


def _swapped(held: dict[str, Held], n: int, name: str, order: tuple[int, ...]) -> tuple[dict[str, Held], int, str]:
    to = {"abc"[k]: "abc"[order[k] - 1] for k in range(3)} | {"d": "d", "": ""}
    there = {to[spot]: what and (what[0], order[what[1] - 1] if what[1] else 0) for spot, what in held.items()}
    return there, order[n - 1] if n else 0, to[name]


def _key(held: dict[str, Held], n: int, name: str) -> tuple:
    return tuple(held[spot] or ("", 0) for spot in "abcd"), n, name
