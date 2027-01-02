"""Every small input of the rule of a cited section, and the rule said apart from the code (ADR-6.2, *A section is followed by
its title* and *An answer is a line of the tree*). Values only: a page is a tuple of `S`, its place in the page its Address
unless `S.address` says another."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import combinations, count, permutations, product
from typing import NamedTuple

from support.meanings import OUT


class S(NamedTuple):
    title: str
    text: str
    address: int | None
    """None: the form gives the heading none."""


class A(NamedTuple):
    at: int
    title: str
    to: int | str
    now: str


class V(NamedTuple):
    page: tuple[S, ...] | None
    """None: nothing tells which file was the page."""
    answers: tuple[A, ...] = ()
    vouched: bool = True


def pages(titles: tuple[str, ...], texts: tuple[str, ...], sections: int) -> list[tuple[S, ...]]:
    return [tuple(S(title, text, place) for place, (title, text) in enumerate(held, 1))
            for size in range(sections + 1) for held in product(tuple(product(titles, texts)), repeat=size)]


LINES = tuple(A(*line) for line in product((1, 2), "AB", (1, 2), "AB"))
LEAVING = tuple(A(at, title, *to) for at, title, to in product((1, 2), "AB", ((OUT[0], ""), (OUT[1], "A"), (OUT[1], "B"), (OUT[2], ""))))
TINY = pages(("A", "B"), ("x",), 2)


def next_place(old: tuple[S, ...], new: tuple[S, ...], k: int) -> int | None:
    """Where the section at place `k` of `old` is in `new`: the table of UGD-8.3.3, row by row."""
    if old == new:  # the page did not change: a version can hold new answers alone
        return k
    title, text, address = old[k]

    def stands(page):
        return {place for place, held in enumerate(page) if held.title == title}

    def same(page):
        return {place for place, held in enumerate(page) if held[:2] == (title, text)}
    if title and stands(old) == {k} and len(stands(new)) == 1:
        return min(stands(new))
    if same(old) == {k} and len(same(new)) == 1 and new[min(same(new))].address == address:
        return min(same(new))
    return None


def unread(page: tuple[S, ...], k: int) -> bool:
    """Whether no Address leads to the section at place `k` alone: it has none, or another section has the same."""
    return page[k].address is None or sum(one.address == page[k].address for one in page) > 1


def said(versions: list[V], k: int | None, number: int = 1) -> tuple:
    """What `support.meanings.told` answers of the section at place `k` of the first version; where that one is not told, of the
    Citation of `number`."""
    first = versions[0].page
    if len(versions) == 1:
        return ("asks", 0, k) if k is None or unread(first, k) else ("stands", k)

    def rest(n: int, at: int) -> tuple:
        word, *more = said(versions[n:], at)
        return (word, more[0] + n, more[1]) if word == "asks" else (word, *more)
    if k is not None and (there := next_place(first, versions[1].page, k)) is not None:
        return rest(1, there)

    def times(version: V, line: A) -> int:
        return sum(held == line for held in version.answers)

    def new_in(n: int) -> set[A]:
        return {line for line in versions[n].answers if versions[n].vouched and times(versions[n], line) <= times(versions[-1], line)
                and all(times(before, line) < times(versions[n], line) for before in versions[:n])}

    def chained(node: tuple, lines: frozenset[A]) -> set[tuple]:
        return {end for line in lines if line[:2] == node for end in {line[2:]} | chained(line[2:], lines - {line})}

    def place(n: int, end: tuple) -> int | tuple | None:
        """An Address and the title held there, as a place of version `n`; a target out of the page as it is."""
        to, title = end
        if to in OUT:
            return end
        held = [at for at, one in enumerate(versions[n].page) if one.title == title]
        return held[0] if len(held) == 1 and versions[n].page[held[0]].address == to else None
    for n in range(1, len(versions)):
        if k is None:
            found = {place(n, line[2:]) for line in new_in(n) if line[:2] == line[2:] and line.at == number}
        else:
            found = {place(n, end) for end in chained((first[k].address, first[k].title), frozenset(new_in(n)))}
        found -= {None}
        if len(found) == 1:
            [end] = found
            return ("left", *end) if isinstance(end, tuple) else rest(n, end)
    return "asks", 0, k


def needed(versions: list[V], n: int, line: A) -> int:
    """How many times the last version must hold `line` to stand once more than in any version since `n`."""
    return next(count for count in range(1, 9) if all(version.answers.count(line) < count for version in versions[n:]))


def answered(p: tuple[S, ...]) -> Iterator[tuple[list[V], int]]:
    """Three versions from the page `p`, the second and the third each with one answer at most, that the first held already or not; the second also
    a merge that no parent vouches for, or holding its answer twice; then two versions, the second with two answers."""
    some = [(), *((line,) for line in LINES)]
    for q, r in product(TINY, repeat=2):
        for k in range(len(p)):
            for x, y in product(some, repeat=2):
                for z in dict.fromkeys(((), x)):
                    yield [V(p, z), V(q, z + x), V(r, z + x + y)], k
                    yield [V(p, z), V(q, z + x, False), V(r, z + x + y)], k
                    yield [V(p, z), V(q, z + x + x), V(r, z + x)], k
    for q in TINY:
        for k in range(len(p)):
            yield from (([V(p), V(q, two)], k) for two in combinations(LINES, 2))


def leaving() -> Iterator[tuple[list[V], int]]:
    """Two versions, the second with a line that leads out of the page, alone or beside another."""
    for p, q in product(TINY, repeat=2):
        for k in range(len(p)):
            for one in LEAVING:
                yield [V(p), V(q, (one,))], k
                yield from (([V(p), V(q, (one, other))], k) for other in (*LINES, *LEAVING)
                            if other != one and (other.at, other.title, other.to) != (one.at, one.title, one.to))


def bare(titles: str, texts: str, headings: int) -> Iterator[tuple[S, ...]]:
    """Each page of `headings` headings at most, each with an Address, its number among those that have one, or with none."""
    for size in range(headings + 1):
        for held in product(tuple(product(titles, texts, (True, False))), repeat=size):
            numbers = count(1)
            yield tuple(S(title, text, next(numbers) if labelled else None) for title, text, labelled in held)


def unlabelled() -> Iterator[tuple[list[V], int]]:
    """Two versions of three headings at most, from each heading that has an Address; two versions, the second with one answer;
    then three versions, and four, of fewer headings."""
    def whole(*pages: tuple[S, ...]) -> Iterator[tuple[list[V], int]]:
        yield from (([V(page) for page in pages], k) for k, one in enumerate(pages[0]) if one.address is not None)
    for pages in product(tuple(bare("AB", "xy", 2)), tuple(bare("AB", "xy", 3))):
        yield from whole(*pages)
        yield from whole(*pages[::-1]) if len(pages[1]) == 3 else ()
    small = tuple(bare("AB", "x", 2))
    for p, q in product(small, repeat=2):
        for versions, k in whole(p, q):
            yield from (([versions[0], V(q, (line,))], k) for line in (*LINES, *LEAVING))
    for pages in product(small, repeat=3):
        yield from whole(*pages)
    for pages in product(tuple(bare("AB", "x", 1)), *[small] * 2, tuple(bare("AB", "x", 1))):
        yield from whole(*pages)


def sharing() -> Iterator[tuple[list[V], int]]:
    """Two versions whose sections can share an Address, the second with one answer at most, then a third with none; for each Address."""
    held = [S(title, "x", address) for title, address in product("AB", (1, 2))]
    some = [page for size in range(3) for page in product(held, repeat=size)]
    for p, q, r in product(some, repeat=3):
        for x in [(), *((line,) for line in LINES)]:
            for number in (1, 2):
                yield [V(p), V(q, x), V(r, x)], number


def untold() -> Iterator[tuple[list[V], int]]:
    """Three versions, nothing telling the page of the first, for each Address."""
    some = [(), *((line,) for line in LINES)]
    for q, r in product(TINY, repeat=2):
        for x, y in product(some, repeat=2):
            for number, vouched in product((1, 2), (True, False)):
                yield [V(None), V(q, x, vouched), V(r, x + y)], number


# -- a line of an old tip, whose section enters the rewritten history after it ------------------------------------------------

class H(NamedTuple):
    """A section with who it is, a number that no act changes."""

    who: int
    title: str
    text: str


class Entering(NamedTuple):
    """The page where the line was written and the place there of the section it cites; the page at the fork; and the pages from
    the rewritten commit that brought the line on."""

    written: tuple[H, ...]
    k: int
    fork: tuple[H, ...]
    after: tuple[tuple[H, ...], ...]


def acts(page: tuple[H, ...], who: int) -> Iterator[tuple]:
    """Every commit that changes one thing of `page`; a section it adds is `who`."""
    yield from (("add", H(who, title, text), top) for title, text, top in product("AB", "xy", (True, False)))
    for held in page:
        yield "drop", held.who
        yield "retitle", held.who, "B" if held.title == "A" else "A"
        yield "reword", held.who, "y" if held.text == "x" else "x"
    if len(page) > 1:
        yield ("turn",)


def acted(page: tuple[H, ...], act: tuple) -> tuple[H, ...] | None:
    """`page` after `act`; None where it has not the section that `act` changes."""
    match act:
        case ("add", section, top):
            return (section, *page) if top else (*page, section)
        case ("turn",):
            return page[::-1]
    if act[1] not in [held.who for held in page]:
        return None
    match act:
        case ("drop", who):
            return tuple(held for held in page if held.who != who)
        case ("retitle", who, title):
            return tuple(held._replace(title=title) if held.who == who else held for held in page)
        case (_, who, text):
            return tuple(held._replace(text=text) if held.who == who else held for held in page)


def lines_of_work(page: tuple[H, ...], commits: int, who: int = 10) -> Iterator[tuple[tuple, ...]]:
    yield ()
    if commits:
        for act in acts(page, who):
            yield from ((act, *rest) for rest in lines_of_work(acted(page, act), commits - 1, who + 1))


def entering(fork: tuple[H, ...], commits: int, main: int, later: int) -> set[Entering]:
    """The work of `commits` commits at most on `fork`, each of one thing, a line written after any of them for any section; then
    written again on a `main` of `main` commits more: any of the work's commits dropped, the others in any order, the line after
    any of them, and `later` commits at most after the rewrite."""
    found = set()
    bases = {page_of(fork, moved) for moved in lines_of_work(fork, main, 20)}
    for work in lines_of_work(fork, commits):
        own = {page_of(fork, work[:n]) for n in range(len(work) + 1)}
        afters = set()
        for base, size in product(bases, range(len(work) + 1)):
            for order in permutations(work, size):
                chain = [base]
                for act in order:
                    if (made := acted(chain[-1], act)) is not None:
                        chain.append(made)
                afters.update((*chain[n:], *more) for more in followed(chain[-1], later) for n in range(len(chain)))
        found.update(Entering(page, k, fork, after) for page in own for k in range(len(page)) for after in afters)
    return found


def page_of(page: tuple[H, ...], work: tuple[tuple, ...]) -> tuple[H, ...]:
    for act in work:
        page = acted(page, act)
    return page


def followed(page: tuple[H, ...], commits: int) -> Iterator[tuple[tuple[H, ...], ...]]:
    """The pages that each work of `commits` commits at most makes of `page`."""
    for work in lines_of_work(page, commits, 30):
        yield tuple(page_of(page, work[:n]) for n in range(1, len(work) + 1))


def enters(one: Entering) -> int:
    """Where the line enters, as ADR-6.2 says it (*Its section can come after it*), of pages that are all read."""
    _, title, text = one.written[one.k]
    texts = [[held.text for held in page if held.title == title] for page in (one.fork, *one.after)]
    first = next((n for n, held in enumerate(texts) if held), 0)
    return first - 1 if first and texts[first] == [text] else 0
