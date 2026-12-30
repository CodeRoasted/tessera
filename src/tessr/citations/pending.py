"""Which old line each line of a file is, where Addresses alone changed (ADR-6.2, a pending change is read against `HEAD`).

- **Alike** (`Shape`): two lines equal once each Address of a section, and the marks that end the line, are taken out.
- **A line with no other alike** (`read_lone`) is read Citation by Citation.
- **Lines alike** (`read_rows`) are read as a whole: all as they were, all repaired, or asked about together. `settled`
  asks at once about the rows whose repair would leave a list to ask about.
- **A merge** (`read_merge`) is read against each of its parents: what each says of a row (`Word`), the side that went on
  believed (`_went_on`) unless the merge's author can have chosen the row (`_chosen`).
- **History** (`Lists`): the lines of one shape followed from version to version of their file (`Versions`), each version
  read against its parents by the same rule, where blame refuses one of them.
- **The question** (`lone_question`, `rows_question`): `E-CITE-STALE` with no rewrite.

A line carries for each Citation its credit, the commit that wrote it, in the words of `identity.Attributor`. What a
credit means is the citation judge's (`Leads`); nothing here reads an Entry."""

from __future__ import annotations

import re
from collections import Counter, deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import Any, Protocol

from ..documents.markdown import split_lines
from ..foundation import leftout
from ..foundation.errors import Diagnostic, in_next, literal, title_in_next
from ..foundation.gitio import Git
from ..registries.index import DerivedIndex
from ..registries.trees import Tree
from .citations import Citation

Shape = tuple[str, ...]
Node = tuple[str, str]
"""A version of a file: its commit and the file's name there."""
Side = tuple[str, Node | None]
"""A parent of a commit, and the version of a file it holds, None where it holds none."""
BATCH = 8
"""How many versions of a file are read from git at once, and held."""
RENAMES = ("-r", "-M50%", "-l1000", "--diff-filter=R", "--name-status", "-z")
"""How git is asked which files a commit or a tree renames, whatever the user's configuration says."""
ENDS = b",;."
"""The marks at the end of a line that are no part of its shape: the last element of a list ends otherwise."""
_SECTION = rb"[A-Z][A-Z0-9]{0,7}-(?:draft-[0-9a-f]{6}-)?[0-9]+(?:\.[A-Za-z0-9_\x80-\xff-]+)+"


@dataclass(frozen=True)
class Unread:
    """What a Citation means where no version that is read tells its section: the commit and the Address it was cited at."""

    credit: str
    address: str


class Leads(Protocol):
    """Where the section that an Address named at a credit is, in one version (`identity._Leads`): its Address there, or None
    where nothing leads to one; `gone`, what tells such a section from another, or `Unread`; `holds`, whether an Address
    holds a section in that version; `enters`, whether that version is the first that counts for a credit, one of a side
    that parted before the documents were adopted."""

    def __call__(self, address: str, credit: str) -> str | None: ...
    def gone(self, address: str, credit: str) -> object: ...
    def holds(self, address: str) -> bool: ...
    def enters(self, address: str, credit: str) -> bool: ...


@dataclass(frozen=True)
class Line:
    """A line that cites a section. `asked`: the positions of the Citations nothing places, and `since` the version that
    leaves them so, in the words of a credit; `before`, the credit of the older line it is, whatever it cited."""

    number: int
    addresses: tuple[str, ...]
    credits: tuple[str, ...]
    asked: tuple[int, ...] = ()
    since: str = ""
    before: str = ""
    rests: tuple[str, ...] = ()
    """The credits of the older line it is, one for each Citation; for a line asked about, those of every older row that the
    question is about."""


def _as(row: Line, now: Line) -> Line:
    """The older `row` that stands in the place of `now`."""
    return replace(row, number=now.number, before=row.credits[0], rests=row.rests if row.asked else row.credits)


def entry_of(address: str) -> str:
    return address.split(".", 1)[0]


def shaped(data: bytes, tokens: Iterable[Citation]) -> dict[Shape, list[tuple[int, list[Citation]]]]:
    """The lines of `data` that cite a section, by shape, each with its number and those Citations, in order."""
    held: dict[int, list[Citation]] = {}
    for token in tokens:
        if "." in token.address:
            held.setdefault(token.line, []).append(token)
    texts = split_lines(data) if held else []
    out: dict[Shape, list[tuple[int, list[Citation]]]] = {}
    for number in sorted(held):
        cited = sorted(held[number], key=lambda token: token.start)
        text = texts[number - 1].text
        edges = [0, *(edge for token in cited for edge in (token.start, token.end)), len(text)]
        *parts, last = (text[edges[at]:edges[at + 1]] for at in range(0, len(edges), 2))
        out.setdefault((*parts, last.rstrip(ENDS.decode("ascii"))), []).append((number, cited))
    return out


Addressed = dict[Shape, list[tuple[int, tuple[str, ...]]]]
"""The lines of a text that cite a section, by shape, each its number and Addresses."""


def _addressed(lines: dict[Shape, list[tuple[int, list[Citation]]]]) -> Addressed:
    return {shape: [(number, tuple(token.address for token in cited)) for number, cited in held]
            for shape, held in lines.items()}


# -- the rule ------------------------------------------------------------------------------------------------

def read_lone(old: Line, new: Line, leads: Leads, asks: Callable[[str, str, str], bool]) -> Line:
    """`new`, credited to its version, read against `old`, each the only line of its shape: a Citation as it was keeps its
    credit. `asks(was, to, now)`: whether one rewritten to `now` is asked about, where its section is at `to`."""
    credits, asked = list(new.credits), []
    for at, (was, now) in enumerate(zip(old.addresses, new.addresses, strict=True)):
        if was == now:
            credits[at] = old.credits[at]
        elif (to := leads(was, old.credits[at])) not in (None, was, now) and asks(was, to, now):
            asked.append(at)
    return replace(new, credits=tuple(credits), asked=tuple(asked), before=old.credits[0])


def read_rows(old: Sequence[Line], new: Sequence[Line], leads: Leads, version: str, keep: bool) -> list[Line]:
    """`new`, each row credited to `version`, read against the rows alike `old` of the version before. `keep`: a repaired
    row keeps the credit of each Citation the repair left as written, as a pending change does; without it, of one whose
    section is gone alone, which no repair can write."""
    if [row.addresses for row in old] == [row.addresses for row in new]:
        return [_as(row, now) for row, now in zip(old, new)]
    out = list(new)
    places: dict[tuple[str, ...], deque[int]] = {}
    for at, row in enumerate(new):
        places.setdefault(row.addresses, deque()).append(at)

    def stands(row: Line) -> None:
        if places.get(row.addresses):
            at = places[row.addresses].popleft()
            out[at] = _as(row, new[at])

    moved: list[tuple[Line, tuple[str, ...]]] = []
    gone: list[Line] = []
    for row in old:
        led = [leads(address, credit) for address, credit in zip(row.addresses, row.credits, strict=True)]
        to = tuple(now or address for now, address in zip(led, row.addresses))
        if to != row.addresses:
            moved.append((row, to))
        elif None in led:
            gone.append(row)
        else:
            stands(row)

    was, repairs = Counter(row.addresses for row, _ in moved), Counter(to for _, to in moved)
    free = Counter({addresses: len(held) for addresses, held in places.items()})
    kept = Counter(row.addresses for row in gone)

    def reads(held: Counter[tuple[str, ...]]) -> tuple[bool, bool]:
        """Whether every row of `moved` is there as it was, and whether every one is as its repair writes it."""
        there = repairs <= held
        return was == Counter({addresses: count for addresses, count in held.items() if addresses in was}) \
            or there and was <= held, there

    as_were, as_repaired = reads(free - kept)
    if repairs <= free and not (free - repairs).keys() & was.keys():
        as_repaired, kept = True, kept & (free - repairs)
    entries = {entry_of(address) for row, to in moved for address, now in zip(row.addresses, to) if address != now}
    unplaced = bool(kept.keys() & repairs.keys() & (free - kept).keys())
    if unplaced:
        gone = [row for row in gone if not entries.intersection(map(entry_of, row.addresses))]
    if not moved or as_were != as_repaired and not unplaced:
        goes, left = {id(row): to for row, to in moved}, {id(row) for row in gone}
        for row in old:
            to = goes.get(id(row))
            if to is None or as_were:
                if to is not None or id(row) in left and kept[row.addresses] > 0:
                    kept.subtract([row.addresses] if to is None else ())
                    stands(row)
            elif places.get(to):
                at = places[to].popleft()
                credits = tuple(before if address == now and (keep or leads(address, before) is None) else credit
                                for address, now, before, credit
                                in zip(row.addresses, to, row.credits, new[at].credits, strict=True))
                out[at] = replace(row, number=new[at].number, addresses=to, credits=credits, before=row.credits[0], rests=row.credits)
        return out
    for row in gone:
        stands(row)
    can_be = _can_be(moved)
    rest = sorted(at for held in places.values() for at in held)
    positions = sorted({at for row, to in moved for at, pair in enumerate(zip(row.addresses, to)) if pair[0] != pair[1]})
    for at in rest:
        asked = tuple(position for position in positions if entry_of(new[at].addresses[position]) in entries)
        if asked:
            out[at] = replace(new[at], asked=asked, since=version, rests=can_be(new[at]))
    return out


Moved = Sequence[tuple[Line, tuple[str, ...]]]
"""Rows whose section moved, each with the Addresses its repair writes."""


def _alikes(moved: Moved) -> dict[tuple[str, ...], list[tuple[Line, tuple[str, ...]]]]:
    """The rows of `moved` that a row can be, by its Addresses: those that have its bytes, as they were or as repaired."""
    out: dict[tuple[str, ...], list[tuple[Line, tuple[str, ...]]]] = {}
    for old, to in moved:
        for addresses in {old.addresses, to}:
            out.setdefault(addresses, []).append((old, to))
    return out


def _can_be(moved: Moved) -> Callable[[Line], tuple[str, ...]]:
    """What gives the credits of the rows of `moved` that a row can be, else of each, each credit once: no list as long as
    the rows alike for every one of them."""
    def credits(rows: Moved) -> tuple[str, ...]:
        return tuple(dict.fromkeys(credit for old, _ in rows for credit in old.credits))

    alikes, every = {addresses: credits(rows) for addresses, rows in _alikes(moved).items()}, credits(moved)
    return lambda row: alikes.get(row.addresses, every)


def read_change(old: Sequence[Line], new: Sequence[Line], leads: Leads, version: str, keep: bool) -> list[Line]:
    """`read_rows`, with one answer for the rows of the same bytes."""
    rows = read_rows(old, new, leads, version, keep)
    return rows if [row.addresses for row in old] == [row.addresses for row in new] else apart(rows, leads, version)


def means(row: Line, leads: Leads) -> tuple[object, ...]:
    """The section each Citation of `row` means in the version read: its Address there, or where nothing leads to one,
    what tells the section that is gone."""
    return tuple(leads(address, credit) or leads.gone(address, credit) for address, credit in zip(row.addresses, row.credits, strict=True))


def apart(rows: Sequence[Line], leads: Leads, version: str,
          said: Sequence[Sequence[set[object]]] | None = None) -> list[Line]:
    """`rows`, where those of the same bytes that mean two sections, or one of which is asked about, are all asked about.
    `said`: every meaning found for each Citation of each row, its own by default. One that is `Unread` is no section, and
    has its own verdict. Where their Address holds no section, none is asked about: a row that `version` wrote is then
    refused as the older row that it copies, by the credit of that one."""
    meant: dict[tuple[str, ...], list[set[object]]] = {}
    doubtful: dict[tuple[str, ...], set[int]] = {}
    for at, row in enumerate(rows):
        held = meant.setdefault(row.addresses, [set() for _ in row.addresses])
        for place, meaning in enumerate(means(row, leads)):
            found = said[at][place] if said is not None and said[at][place] else {meaning}
            held[place] |= {one for one in found if not isinstance(one, Unread)}
        if row.asked and row.since == version:
            doubtful.setdefault(row.addresses, set()).update(row.asked)
    older = {(row.addresses, at): credit for row in reversed(rows) for at, credit in enumerate(row.credits) if credit != version}
    out = []
    for row in rows:
        doubt = doubtful.get(row.addresses, ())
        split = [at for at, found in enumerate(meant[row.addresses]) if at in doubt or len(found) > 1]
        asked = tuple(at for at in split if at in doubt or leads.holds(row.addresses[at]))
        if row.asked or not split:
            out.append(row)
        elif asked:
            out.append(replace(row, asked=asked, since=version))
        else:
            out.append(replace(row, credits=tuple(
                older.get((row.addresses, at), credit) if at in split and credit == version else credit
                for at, credit in enumerate(row.credits))))
    return out


def settled(said: list[Line], read: Callable[[Sequence[Line]], list[Line]], new: Sequence[Line], leads: Leads, version: str
            ) -> list[Line]:
    """`said`, what `new` reads as, where a repair that would leave a list to ask about, as `read` tells, is asked about at
    once."""
    after = [row.addresses if row.asked else repaired(row, leads) for row in said]
    again = read([replace(row, addresses=addresses) for row, addresses in zip(new, after)])
    wrote = {addresses for row, addresses in zip(said, after) if addresses != row.addresses}
    if not any(row.asked and (row.since == version or row.addresses in wrote) for row in again) \
            and [repaired(row, leads) for row in again if not row.asked] == [row.addresses for row in again if not row.asked]:
        return said
    return [row if row.asked or addresses == row.addresses and not then.asked else replace(
        row, asked=tuple(at for at, pair in enumerate(zip(row.addresses, addresses)) if pair[0] != pair[1]) or then.asked,
        since=version) for row, addresses, then in zip(said, after, again)]


def repaired(row: Line, leads: Leads) -> tuple[str, ...]:
    return tuple(leads(address, credit) or address for address, credit in zip(row.addresses, row.credits, strict=True))


def _reading(rows: Sequence[Line], new: Sequence[Line], leads: Leads, ordered: bool) -> dict[tuple[str, ...], tuple[object, ...]] | None:
    """What the Addresses of `new` mean, read as `rows` moved: as they were, or as their repair writes them, the rows whose
    section is gone there or taken out. None where they are neither; an empty dict where they are both, with two meanings."""
    now = [row.addresses for row in new]
    left = [row for row in rows if None not in map(leads, row.addresses, row.credits)]
    found = []
    for some in ([rows, left] if len(left) < len(rows) else [rows]):
        for moved in ((False, True) if len(some) == len(left) else (False,)):
            at = [repaired(row, leads) if moved else row.addresses for row in some]
            if (at if ordered else sorted(at)) != (now if ordered else sorted(now)):
                continue
            per: dict[tuple[str, ...], tuple[object, ...]] = {}
            if any(per.setdefault(place, means(row, leads)) != means(row, leads) for place, row in zip(at, some)):
                return {}
            found.append(per)
    return None if not found else found[0] if all(one == found[0] for one in found) else {}


def read_whole(parents: Sequence[Sequence[Line]], base: Sequence[Line], new: Sequence[Line], leads: Leads, version: str) -> list[Line]:
    """`new` read against each version before it, whole: a list where no section moved is its author's; else it stands as it
    was, or as its repair, or every row of it is asked about. The meanings of the sides of a merge are merged as git merges
    lines: `base`, plus what each side changed."""
    credits = {(row.addresses, means(row, leads)): row for rows in parents for row in rows}
    known = {row.addresses: row for rows in parents for row in rows}
    if all(row.addresses == means(row, leads) for rows in parents for row in rows):
        return [_as(replace(known[row.addresses], asked=()), row) if row.addresses in known else row for row in new]
    if len(parents) == 1:
        found = _reading(parents[0], new, leads, True) or {}
    else:
        before = Counter((row.addresses, means(row, leads)) for row in base)
        sides = [Counter((row.addresses, means(row, leads)) for row in rows) for rows in parents]
        kept = {key: before[key] + sum(side[key] - before[key] for side in sides) for key in {*before, *(key for side in sides for key in side)}}
        torn = min(kept.values(), default=0) < 0
        says: dict[tuple[str, ...], set[tuple[object, ...]]] = {}
        for (addresses, meant), count in kept.items():
            if count > 0:
                says.setdefault(addresses, set()).add(meant)
        every = {(row.addresses, means(row, leads)): row for row in (*base, *credits.values())}
        read = [None if torn else _reading([every[key] for key, count in kept.items() for _ in range(count)], new, leads, False)]
        for rows in parents:
            one = _reading(rows, new, leads, True)
            read.append({} if one and (torn or any(says.get(at, {meant}) != {meant} for at, meant in one.items())) else one)
        told = [one for one in read if one is not None]
        found = told[0] if told and all(one == told[0] for one in told) else {}
    out = []
    for row in new:
        if row.addresses not in found:
            out.append(replace(row, asked=tuple(range(len(row.addresses))), since=version))
        elif (old := credits.get((row.addresses, found[row.addresses]))) is not None:
            out.append(_as(replace(old, asked=()), row))
        else:
            out.append(row)
    return out


@dataclass(frozen=True)
class Word:
    """What the parent `commit` of a merge says of one Citation: a section it means, None for a question that stands there,
    and the credits that rests on; `row`, the line as that parent reads it. `told`: whether it is the parent's one answer,
    not one of the sections that a row it cannot tell can be."""

    commit: str
    meaning: object | None
    rests: tuple[str, ...]
    row: Line
    told: bool = True


Parent = tuple[str, Sequence[Line]]
"""A parent of a merge: its commit, and the rows alike it holds, credited."""


def read_merge(parents: Sequence[Parent], new: Sequence[Line], leads: Leads, version: str, keep: bool,
               within: Callable[[str, str], bool], rewrote: Callable[[str, str], bool]) -> list[Line]:
    """`new`, the rows of a merge, read against every one of its `parents`. A Citation means the one section that they say,
    where one of them can tell; else, and where a question is left, it is asked about. One that none speaks of is its
    author's, asked about where its Address held another section in a parent. `within(credit, commit)`: whether `commit`
    holds the commit of a credit; `rewrote(commit, other)`, whether the first rewrote rows alike by a commit that `other`
    does not hold."""
    if not any(rows for _, rows in parents):
        return list(new)
    if (same := _agreed([rows for _, rows in parents if rows], new, leads)) is not None:
        return same
    said = [_against(commit, rows, new, leads, version, keep) for commit, rows in parents]
    spoken = [[[word for rows in said for word in rows[at].get(place, ())] for place in range(len(now.addresses))]
              for at, now in enumerate(new)]
    chosen = _chosen(dict(parents), new, leads, rewrote)
    out: list[Line] = []
    meant: list[list[set[object]]] = []
    for at, now in enumerate(new):
        meanings: list[set[object]] = []
        asked, credits, since, before = [], list(now.credits), "", ""
        for place, address in enumerate(now.addresses):
            words = _believed(spoken[at][place], within, chosen)
            meanings.append({word.meaning for word in words if word.meaning is not None})
            told = next((word for word in words if word.told), None)
            standing = next((word.row.since for word in words if word.meaning is None), "")
            if standing or len(meanings[place]) > 1 or spoken[at][place] and told is None \
                    or not spoken[at][place] and any(_held_another(address, commit, leads) for commit, _ in parents):
                asked.append(place)
                since = since or standing
            elif told is not None:
                credits[place] = told.row.credits[place]
            before = before or next((word.row.before for word in words if word.told), "")
        out.append(replace(now, credits=tuple(credits), asked=tuple(asked), since=since or version if asked else "", before=before))
        meant.append(meanings)
    return apart(out, leads, version, meant)


def _agreed(sides: Sequence[Sequence[Line]], new: Sequence[Line], leads: Leads) -> list[Line] | None:
    """`new`, where every parent that holds such rows, `sides`, holds these ones, credited alike, none asked about and no two of
    the same bytes: each means what they say, wherever it leads. None where the parents have to be read."""
    first = sides[0]
    if [row.addresses for row in first] != [row.addresses for row in new] or len({row.addresses for row in new}) < len(new) \
            or any(row.asked for rows in sides for row in rows) \
            or any([(row.addresses, row.credits) for row in rows] != [(row.addresses, row.credits) for row in first] for rows in sides) \
            or any(all(map(leads.enters, row.addresses, row.credits)) for row in first):
        return None
    return [replace(now, credits=row.credits, before=row.credits[0]) for row, now in zip(first, new)]


def _believed(words: Sequence[Word], within: Callable[[str, str], bool], chosen: Callable[[Word, Word], bool]) -> list[Word]:
    """`words`, said of one Citation, without those of a side that another went on from."""
    return [word for word in words if not any(_went_on(word, other, within) and not chosen(word, other) for other in words)]


def _chosen(sides: dict[str, Sequence[Line]], new: Sequence[Line], leads: Leads, rewrote: Callable[[str, str], bool]
            ) -> Callable[[Word, Word], bool]:
    """Whether the merge's author can have taken a row as the side of a word wrote it, where the other side says another
    section. Not so where git gives the other's rows with no conflict: `new` is all of them, as they were or as repaired,
    and the word's side rewrote none."""
    merged = Counter(row.addresses for row in new)
    whole = {commit: merged in (Counter(row.addresses for row in rows), Counter(repaired(row, leads) for row in rows))
             for commit, rows in sides.items()}
    return lambda word, other: word.told and isinstance(other.meaning, str) and (
        not whole[other.commit] or rewrote(word.commit, other.commit))


def _held_another(address: str, commit: str, leads: Leads) -> bool:
    """Whether `address` held another section in `commit` than it holds in the version of `leads`."""
    return leads.holds(address) and leads(address, commit) != address and not isinstance(leads.gone(address, commit), Unread)


def _went_on(word: Word, other: Word, within: Callable[[str, str], bool]) -> bool:
    """Whether `word` is set aside for `other`: another section, from a side that holds the commits `word` rests on and
    wrote more since."""
    return other.meaning is not None and other.meaning != word.meaning \
        and all(within(credit, other.commit) for credit in word.rests) \
        and not all(within(credit, word.commit) for credit in other.rests)


def _against(commit: str, old: Sequence[Line], new: Sequence[Line], leads: Leads, version: str, keep: bool
             ) -> list[dict[int, list[Word]]]:
    """What the parent `commit`, whose rows are `old`, says of each Citation of `new`, by its place: nothing of one that its
    rows do not hold, as they are written or as repaired, nor of a row whose every Citation counts from the merge alone."""
    old = [row for row in old if not all(map(leads.enters, row.addresses, row.credits))]
    if len(old) == len(new) == 1:
        return [_of_lone(commit, old[0], new[0], leads)]
    moved = [(row, to) for row in old if (to := repaired(row, leads)) != row.addresses]
    alikes, out = _alikes(moved), []
    said: dict[tuple[tuple[str, ...], int], list[tuple[str, str]]] = {}
    for row in read_rows(old, new, leads, version, keep):
        rows = alikes.get(row.addresses, [])
        if row.asked and row.since == version or not row.asked and not row.before and rows:
            places = row.asked or range(len(row.addresses))
            for place in places:
                if (row.addresses, place) not in said:
                    said[(row.addresses, place)] = list(dict.fromkeys((to[place], held.credits[place]) for held, to in rows))
            out.append({place: [Word(commit, to, (credit,), row, told=False) for to, credit in said[(row.addresses, place)]]
                        for place in places})
        else:
            meanings = means(row, leads)
            out.append({place: [_word(commit, row, place, meanings[place])] for place in range(len(row.addresses))}
                       if row.before else {})
    return out


def _word(commit: str, row: Line, place: int, meaning: object) -> Word:
    asked = place in row.asked
    return Word(commit, None if asked else meaning, row.rests[place:place + 1] if not row.asked else row.rests or row.credits, row)


def _of_lone(commit: str, was: Line, now: Line, leads: Leads) -> dict[int, list[Word]]:
    """What `commit` says of the line `now`, where `was` is its one line of the shape: read Citation by Citation."""
    held, meanings, to = _as(was, now), means(was, leads), repaired(was, leads)
    out = {}
    for place, address in enumerate(now.addresses):
        if address == was.addresses[place]:
            out[place] = [_word(commit, held, place, meanings[place])]
        elif address == to[place] and place not in was.asked:
            out[place] = [_word(commit, replace(held, credits=now.credits), place, meanings[place])]
    return out


# -- the history of a file -------------------------------------------------------------------------------------

class Graph(Protocol):
    """The versions of a file (`neighbours.Graph`): what each commit holds of it, the commit that gave it and its blob, the
    versions before each, and the file's name in each parent of a commit, None where it was none."""

    at: dict[str, tuple[str, str] | None]
    before: dict[str, tuple[str, ...]]

    def sides(self, commit: str) -> list[tuple[str, str | None]]: ...


class Versions:
    """The versions of one file reachable from a commit (`graph`, by path; `texts`, the bytes of blobs), followed across a
    rename of the whole file. Of each, the lines that write an Address of a section are kept, never the text."""

    def __init__(self, graph: Callable[[str], Graph], texts: Callable[[list[str]], dict[str, bytes]]) -> None:
        self.graph, self.texts = graph, texts
        self._cut: dict[Node, tuple[bytes, ...]] = {}
        self._drawn: dict[Node, dict[bytes, list[bytes]]] = {}

    def newest(self, commit: str, path: str) -> Node | None:
        """The version `commit` holds, by the commit that gave it."""
        held = self.graph(path).at.get(commit)
        return None if held is None else (held[0], path)

    def sides(self, node: Node) -> list[Side]:
        """The version before `node` in each parent of its commit."""
        out = [(parent, None if name is None else self.newest(parent, name)) for parent, name in self.graph(node[1]).sides(node[0])]
        nodes = [node, *(version for _, version in out if version is not None)]
        for name in {name for _, name in nodes}:
            self._read([one for one in nodes if one[1] == name])
        return out

    def lines(self, node: Node, outline: bytes) -> list[bytes]:
        """The lines of `node` that write an Address of a section, code included, of the outline `outline` (`_outline`), less
        the marks that end them: split by it once, for as many shapes as the file holds."""
        if node not in self._drawn:
            self._read([node])
            self._drawn[node] = drawn = {}
            for line in self._cut[node]:
                drawn.setdefault(_outline(line.rstrip(ENDS)), []).append(line.rstrip(ENDS))
        return self._drawn[node].get(outline, [])

    def blob(self, node: Node) -> str:
        return self.graph(node[1]).at[node[0]][1]

    def _read(self, nodes: list[Node]) -> None:
        """Reads `nodes`, and with them the next versions of the file not read yet."""
        wanted = [node for node in dict.fromkeys(nodes) if node not in self._cut]
        if not wanted:
            return
        path = wanted[0][1]
        pending = list(wanted)
        while pending and len(wanted) < BATCH:
            for commit in self.graph(path).before.get(pending.pop(0)[0], ()):
                if (commit, path) not in self._cut and (commit, path) not in wanted:
                    wanted.append((commit, path))
                    pending.append((commit, path))
        found = self.texts(sorted({self.blob(node) for node in wanted}))
        for node in wanted:
            self._cut[node] = _writing(found[self.blob(node)])


def _writing(data: bytes) -> tuple[bytes, ...]:
    """The lines of `data` that write an Address of a section; the others are not cut out."""
    text, at, out = data.replace(b"\r", b"\n") if b"\r" in data else data, 0, []
    while (found := WRITES.search(text, at)) is not None:
        end = text.find(b"\n", found.end())
        at = len(text) if end < 0 else end
        out.append(text[text.rfind(b"\n", 0, found.start()) + 1:at])
    return tuple(out)


WRITES = re.compile(_SECTION)
_WORD = re.compile(rb"[A-Za-z0-9_.\x80-\xff-]+")


def _outline(line: bytes) -> bytes:
    """`line` with each word that writes an Address of a section taken out whole: the same for every line of one shape,
    wherever the Address begins and ends in its word."""
    return _WORD.sub(lambda word: b"\0" if WRITES.search(word[0]) else word[0], line)


OWN_WORD = "add to this line a word that no such line holds"
"""The answer that keeps a line as written: it is then alike to none, and its author's own."""
MERGED = "merged"
"""What a question of a merge in progress lasts from, once that merge is a commit and a repair of it is read."""


class Lists:
    """The lines of one shape in the versions of a file, each credited (`at`). `written`, the lines of the shape a
    version holds, each credited to it, read from those of another version that holds the same, where one is given;
    `leads`, those of the version named first; `ends`, whether no older version is read;
    `within`, whether a commit holds the commit of a credit; `kept`, what an earlier judgement recorded of a version."""

    def __init__(self, versions: Versions, shape: Shape, written: Callable[[Node, Sequence[Line] | None], list[Line]],
                 leads: Callable[[str], Leads], ends: Callable[[Node], bool], within: Callable[[str, str], bool],
                 kept: Callable[[Node], "Kept"]) -> None:
        self.versions, self.written, self.leads, self.ends, self.within, self.kept = versions, written, leads, ends, within, kept
        texts = [text.encode("utf-8", "surrogateescape") for text in shape]
        self._line, self._outline = re.compile(_SECTION.join(map(re.escape, texts))), _outline(b"A-1.1".join(texts))
        self._credited: dict[Node, list[Line]] = {}
        self._over: dict[Node, list[Side]] = {}
        """Each version that a reader fails on, passed over: what stands before it."""

    def at(self, node: Node) -> list[Line]:
        """The lines of the shape in `node`, credited."""
        self._follow(node)
        lines = self.written(node, None)
        found = self._credited[node]
        if [line.addresses for line in found] == [line.addresses for line in lines]:
            return [replace(line, number=now.number) for line, now in zip(found, lines)]
        return read_change(found, lines, self.leads(node[0]), node[0], False)

    def _follow(self, node: Node) -> None:
        """Every version up to `node` credited, from the newest that is kept; `node`'s then kept."""
        pending = [node]
        while pending:
            top = pending[-1]
            if top in self._credited or top in self._over:
                pending.pop()
                continue
            if (held := self.kept(top).read()) is not None:
                self._credited[top] = held
                continue
            with leftout.passing():
                sides = [] if self.ends(top) else self._sides(top)
                before = [version for _, version in sides if version is not None and version not in self._credited]
                if before:
                    pending += before
                    continue
                self._credited[top] = self._read(top, sides)
            if top not in self._credited:
                self._over[top] = self.versions.sides(top)
            pending.pop()
            if top == node:
                self.kept(node).write(self._credited[node])

    def _sides(self, node: Node) -> list[Side]:
        """The version before `node` in each parent, or those before one passed over."""
        sides = self.versions.sides(node)
        while any(version in self._over for _, version in sides):
            sides = [side for one in sides for side in self._over.get(one[1], [one])]
        return list(dict.fromkeys(sides))

    def rewrote(self, sides: dict[str, Node | None], commit: str, other: str) -> bool:
        """Whether a commit that `commit` holds and `other` does not changed the lines of the shape in the file, whose
        version in each of these commits is in `sides`."""
        newest = sides[commit]
        pending, seen = [] if newest is None else [newest], set()
        while pending:
            node = pending.pop()
            if node in seen or self.within(node[0], other):
                continue
            seen.add(node)
            before = [version for _, version in self.versions.sides(node) if version is not None]
            if all(self._cut(version) != self._cut(node) for version in before):
                return True
            pending += before
        return False

    def _cut(self, node: Node) -> list[bytes]:
        return [line for line in self.versions.lines(node, self._outline) if self._line.fullmatch(line)]

    def _read(self, node: Node, sides: list[Side]) -> list[Line]:
        """The lines of `node`: its one parent's where it wrote none of them; its text is scanned only where no parent
        holds the same lines. A line alone in `node` and in its one parent is the parent's as it is, or else its author's
        word."""
        if len(sides) == 1 and sides[0][1] is not None and self._cut(sides[0][1]) == self._cut(node):
            return self._credited[sides[0][1]]
        lines = self.written(node, next((self._credited[version] for _, version in sides
                                         if version is not None and self._cut(version) == self._cut(node)), None))
        parents = [(parent, [] if version is None else self._credited[version]) for parent, version in sides]
        if len(parents) > 1:
            return read_merge(parents, lines, self.leads(node[0]), node[0], False, self.within, partial(self.rewrote, dict(sides)))
        before = parents[0][1] if parents else []
        if len(lines) < 2 and len(before) < 2:
            return before if [row.addresses for row in before] == [line.addresses for line in lines] else lines
        return read_change(before, lines, self.leads(node[0]), node[0], False)


# -- one judgement ---------------------------------------------------------------------------------------------

class Kept:
    """The record of the lines of one shape, credited, in one version of a file or in one commit: a function of what `key`
    names, all of it committed but the declarations, the floors, the moves file's lines and the Ledgers `key` holds."""

    def __init__(self, index: DerivedIndex, kind: str, key: dict[str, Any]) -> None:
        self.index, self.kind, self.key = index, kind, key

    def read(self) -> list[Line] | None:
        held = self.index.get(self.kind, self.key)
        return None if held is None else [Line(number, tuple(addresses), tuple(credits), tuple(asked), since, before, tuple(rests))
                                          for number, addresses, credits, asked, since, before, rests in held]

    def write(self, lines: list[Line]) -> None:
        if not leftout.complete():
            return
        self.index.put(self.kind, self.key, [[line.number, list(line.addresses), list(line.credits), list(line.asked), line.since,
                                              line.before, list(line.rests)] for line in lines])


class Sections(Protocol):
    """What the citation judge knows of the sections cited (`identity._Sections`): `uncommitted` is the credit of the
    judged tree's own lines, and the name of its version; `unknown`, how many answers of `leads` a version not read hid."""

    uncommitted: str
    unknown: int
    merging: tuple[str, ...]

    def beneath(self, commit: str) -> Tree: ...
    def named(self, path: str, commit: str) -> str: ...
    def tokens(self, path: str, oid: str, data: Callable[[], bytes]) -> tuple[list[Citation], dict[int, int]]: ...
    def blamed(self, commit: str, path: str, lines: list[tuple[int, tuple[str, ...]]]) -> list[tuple[str, ...]]: ...
    def wrote(self, commit: str, address: str, held: Callable[[str], bool]) -> str: ...
    def behind(self, commit: str, address: str) -> bool: ...
    def within(self, credit: str, commit: str) -> bool: ...
    def leads(self, at: str) -> Leads: ...
    def title(self, address: str, at: str) -> str | None: ...
    def stood(self, path: str, shape: Shape, address: str, credit: str, at: str) -> bool: ...
    def since(self, address: str) -> str: ...
    def step(self, commit: str) -> str: ...
    def graph(self, path: str) -> Graph: ...
    def texts(self, blobs: list[str]) -> dict[str, bytes]: ...
    def kept(self, kind: str, commit: str, path: str, shape: Shape, addresses: Iterable[str]) -> Kept: ...


@dataclass(frozen=True)
class Reading:
    """How a Citation reads: its credit, or the question it is asked about by; `line`, the credit of the older line its line
    is, empty for one the author wrote."""

    credit: str
    line: str
    question: Callable[[Citation], Diagnostic] | None = None
    sure: bool = True
    """Whether every version that the line was read by was read, those of the files it cites included."""


Readings = dict[tuple[str, int, int], Reading]
"""By path, line and first column."""


def read(git: Git, sections: Sections, tree: Tree, blobs: dict[str, str], uncommitted: set[tuple[str, int]],
         refused: set[tuple[str, int]], unread: set[tuple[str, int]]) -> Readings:
    """The reading of each Citation of the lines of `tree` that blame credits to no commit (`uncommitted`) or refuses, by
    path and line, and of the lines alike to them; none for a line that keeps blame's answer. `unread` gains the lines whose
    file has a version among those read that a reader fails on (`leftout`): passed over, or where it cannot be, no reading;
    and those beside one whose meaning such a version hides."""
    paths = sorted({path for path, _ in uncommitted | refused}, key=lambda path: path.encode("utf-8", "surrogateescape"))
    texts = tree.read_many(paths)
    out: Readings = {}
    for path in paths:
        file, whole = _File(git, sections, tree, path), leftout.whole()
        for shape, held in file.lines(blobs[path], texts[path] or b"").items():
            places = {(path, line) for line, _ in held}
            if places & uncommitted or places & refused:
                unread |= places
                unknown = sections.unknown
                with leftout.passing():
                    found = file.read(shape, held, bool(places & uncommitted))
                    out.update(found if whole() else {place: replace(reading, sure=False) for place, reading in found.items()})
                    if not file.failed and sections.unknown == unknown:
                        unread -= places
    return out


class _File:
    """One citing file of the judged tree, read against the same file in the commits beneath it."""

    def __init__(self, git: Git, sections: Sections, tree: Tree, path: str) -> None:
        self.git, self.sections, self.tree, self.path = git, sections, tree, path
        self.versions = Versions(sections.graph, sections.texts)
        self._older: dict[tuple[str, str], Addressed] = {}
        self._cited: dict[str, Addressed] = {}
        self._git_lines: dict[tuple[str, str], dict[int, int]] = {}
        self.failed: dict[str, leftout.Unread] = {}
        """The versions of the file that a reader fails on, by blob."""
        self._said: dict[int, tuple[list[Line], dict[str, Any]]] = {}

    def lines(self, oid: str, data: bytes) -> dict[Shape, list[tuple[int, list[Citation]]]]:
        return shaped(data, self.sections.tokens(self.path, oid, lambda: data)[0])

    def _tokens(self, path: str, oid: str, data: bytes) -> tuple[list[Citation], dict[int, int]]:
        if oid in self.failed:
            raise leftout.again(self.failed[oid])
        try:
            return self.sections.tokens(path, oid, lambda: data)
        except leftout.Unread as exc:
            self.failed[oid] = exc
            raise

    def read(self, shape: Shape, held: list[tuple[int, list[Citation]]], uncommitted: bool) -> Readings:
        """The readings of the lines `held` of one shape, one of which blame credits to no commit (`uncommitted`) or
        refuses."""
        sections = self.sections
        judged, leads, merging = sections.uncommitted, sections.leads(sections.uncommitted), bool(sections.merging)
        parents = tuple(self._read_at(commit, shape) for commit in (self.tree.commit, *sections.merging))
        beneath = [commit for commit in parents if self._lines(commit, shape)]
        alone = len(held) == 1 and bool(beneath) and len(self._lines(beneath[0], shape)) == 1
        if alone and not uncommitted and not merging and parents[0] == self.tree.commit:
            row = replace(self._committed(beneath[0], shape)[0], number=held[0][0])
            return self._readings(held, [row], lambda row, _: self._alike([row], row, 1))
        if not beneath:
            return {}
        new = [Line(number, tuple(token.address for token in cited), (judged,) * len(cited)) for number, cited in held]
        old = then = self._committed(beneath[0], shape)
        if merging:
            sides = [self._committed(commit, shape) for commit in parents]
            fork = self.git.merge_base(*parents[:2])
            rows = read_whole(sides, self._committed(fork, shape) if fork is not None else [], new, leads, judged)
        else:
            rows = read_whole([old], [], new, leads, judged)
        gone = None
        counts = Counter(row.since for row in rows if row.asked)
        if gone is not None:
            rows = [row if row.asked else replace(row, asked=tuple(
                at for at, pair in enumerate(zip(row.addresses, repaired(row, leads))) if pair[0] != pair[1])) for row in rows]
            return self._readings(held, rows, lambda row, at: self._alike(old, row, counts[row.since]) if row.since in counts
                                  else partial(waits, to=repaired(row, leads)[at], line=gone))
        return self._readings(held, rows, lambda row, _: self._alike(old, row, counts[row.since]))

    @staticmethod
    def _before_repair(rows: list[Line], leads: Leads) -> int | None:
        """The first line whose section is gone and whose bytes the repair of another row would write."""
        writes = {repaired(row, leads) for row in rows if not row.asked and repaired(row, leads) != row.addresses}
        return next((row.number for row in rows if not row.asked and row.addresses in writes
                     and None in map(leads, row.addresses, row.credits)), None)

    def _readings(self, held: list[tuple[int, list[Citation]]], rows: list[Line],
                  asks: Callable[[Line, int], Callable[[Citation], Diagnostic]]) -> Readings:
        return {(self.path, number, token.start): Reading(row.credits[at], row.before, asks(row, at) if at in row.asked else None)
                for (number, cited), row in zip(held, rows, strict=True) for at, token in enumerate(cited)}

    def _section_of(self, old: Line, at: int) -> Cited:
        """The section that the line `old` of `HEAD` cites at the place `at`, one that the judged tree holds."""
        sections, commit = self.sections, self.tree.commit
        was, credit = old.addresses[at], old.credits[at]
        to = sections.leads(sections.uncommitted)(was, credit)
        return sections.title(sections.leads(commit)(was, credit) or was, commit) or sections.title(
            to, sections.uncommitted) or was, to

    def _lone(self, old: Line, row: Line, at: int) -> Callable[[Citation], Diagnostic]:
        return lambda citation: lone_question(citation, self.sections.title(row.addresses[at], self.sections.uncommitted) or "",
                                              *self._section_of(old, at))

    def _moved(self, old: list[Line], entry: str) -> list[Cited]:
        """The sections of `entry` that the lines `old` of `HEAD` cite and that moved since, each once."""
        judged = self.sections.leads(self.sections.uncommitted)
        return list(dict.fromkeys(self._section_of(row, at) for row in old for at, (address, credit) in enumerate(
            zip(row.addresses, row.credits)) if entry_of(address) == entry and judged(address, credit) not in (None, address)))

    def _alike(self, old: list[Line], row: Line, count: int) -> Callable[[Citation], Diagnostic]:
        """The question about rows alike, by the commit it lasts from: the one that left it, or where no section moved
        or was taken out since `HEAD`, the one that moved them. What it says of `old` is read once for all of them."""
        sections = self.sections
        said = self._said.setdefault(id(old), (old, {}))[1]
        if "" not in said:
            judged, commit = sections.leads(sections.uncommitted), sections.leads(self.tree.commit)
            said[""] = any(means(line, judged) != means(line, commit) for line in old)
        moved = said[""]

        def question(citation: Citation) -> Diagnostic:
            since = row.since if row.since != sections.uncommitted else None
            if since is None and not moved and not sections.merging:
                since = sections.since(citation.address)
            title = sections.title(citation.address, sections.uncommitted)
            if since is not None:
                return rows_question(citation, title, count, sections.step(since))
            entry = entry_of(citation.address)
            if entry not in said and not sections.merging:
                said[entry] = self._moved(old, entry)
            return rows_question(citation, title, count, None, [] if sections.merging else said[entry])
        return question

    # -- the commits beneath

    def _name(self, commit: str) -> str:
        """The file's name in `commit`, a commit beneath the judged tree."""
        return self.sections.named(self.path, commit)

    def _read_at(self, commit: str, shape: Shape) -> str:
        """`commit`, or the one before it whose version of the file reads, as if those that a reader fails on were not there;
        refused where a merge has several."""
        while True:
            with leftout.passing():
                self._lines(commit, shape)
                return commit
            sides = self.versions.sides(self.versions.newest(commit, self._name(commit)))
            if len(sides) != 1:
                self._lines(commit, shape)
            commit = sides[0][0]

    def _lines(self, commit: str, shape: Shape, path: str | None = None) -> list[tuple[int, tuple[str, ...]]]:
        """The lines of the shape in `commit`, each its number and Addresses; `path`, the file's name there, by default the
        one a commit beneath the judged tree knows it by."""
        path = path or self._name(commit)
        if (commit, path) not in self._older:
            data = self.sections.beneath(commit).read_many([path])[path]
            tokens, self._git_lines[(commit, path)] = ([], {}) if data is None else self._tokens(
                path, self.git.object_oid("blob", data), data)
            self._older[(commit, path)] = _addressed(shaped(data or b"", tokens))
        return self._older[(commit, path)].get(shape, [])

    def _committed(self, commit: str, shape: Shape) -> list[Line]:
        """The lines of the shape in `commit`, credited, and kept (`_credited`); by the history of the file for a parent of a
        merge in progress, as the commit of that merge will read it, and where a credit leads nowhere in the judged tree."""
        cited = [address for _, addresses in self._lines(commit, shape) for address in addresses]
        if self.sections.merging:
            return self._followed(commit, shape, cited)
        kept = self.sections.kept("credited-lines", commit, self._name(commit), shape, cited)
        held = kept.read()
        if held is None:
            held = self._credited(commit, shape)
            kept.write(held)
        judged = self.sections.leads(self.sections.uncommitted)
        if any(judged(address, credit) is None for row in held for address, credit in zip(row.addresses, row.credits)):
            return self._followed(commit, shape, cited)
        return held

    def _credited(self, commit: str, shape: Shape) -> list[Line]:
        """The lines of the shape in `commit`, credited: by blame, or by the history of the file where blame leaves
        one refused there that is, or was in an older version, alike to another."""
        path, lines = self._name(commit), self._lines(commit, shape)
        numbers = self._git_lines[(commit, path)]
        credited = self.sections.blamed(commit, path, [(numbers[number], addresses) for number, addresses in lines])
        rows = [Line(number, addresses, credits) for (number, addresses), credits in zip(lines, credited)]
        leads = self.sections.leads(commit)
        if all(leads(address, credit) == address and self.sections.stood(path, shape, address, credit, commit)
               for row in rows for address, credit in zip(row.addresses, row.credits)):
            return rows
        return self._followed(commit, shape, [address for _, addresses in lines for address in addresses])

    def _followed(self, commit: str, shape: Shape, cited: list[str]) -> list[Line]:
        """The lines of the shape in `commit`, which cite `cited`, credited by the history of the file."""
        node = self.versions.newest(commit, self._name(commit)) if cited else None
        found = self._history(shape, cited).at(node) if node is not None else []
        return [replace(row, number=number) for row, (number, _) in zip(found, self._lines(commit, shape), strict=True)]

    def _history(self, shape: Shape, addresses: list[str]) -> Lists:
        def ends(node: Node) -> bool:
            return all(self.sections.behind(node[0], address) for address in addresses) and all(
                credit != node[0] for line in self._written(shape, node) for credit in line.credits)
        return Lists(self.versions, shape, partial(self._written, shape), self.sections.leads, ends, self.sections.within, lambda node: (
            self.sections.kept("credited-versions", *node, shape, addresses)))

    def _written(self, shape: Shape, node: Node, same: Sequence[Line] | None = None) -> list[Line]:
        """The lines of the shape in the version `node`, `same` where another version holds the same, each credited to it; a
        floor (ADR-6.2) that stands after it is
        credited in its place with as many lines of the same Addresses as the floor holds."""
        left: dict[str, Counter[tuple[str, ...]]] = {}
        out = []
        for number, addresses in self._cites(shape, node, self.versions.blob(node)) if same is None else (
                (line.number, line.addresses) for line in same):
            taken: dict[str, bool] = {}

            def held(floor: str) -> bool:
                if floor not in taken:
                    if floor not in left:
                        left[floor] = Counter(found for _, found in self._lines(floor, shape, node[1]))
                    taken[floor] = left[floor][addresses] > 0
                    left[floor][addresses] -= 1
                return taken[floor]

            out.append(Line(number, addresses, tuple(self.sections.wrote(node[0], address, held) for address in addresses)))
        return out

    def _cites(self, shape: Shape, node: Node, oid: str) -> list[tuple[int, tuple[str, ...]]]:
        if oid not in self._cited:
            data = self.sections.texts([oid])[oid]
            self._cited[oid] = _addressed(shaped(data, self._tokens(node[1], oid, data)[0]))
        return self._cited[oid].get(shape, [])


# -- the question ----------------------------------------------------------------------------------------------

Cited = tuple[str, str]
"""A section that a line of `HEAD` cites: its title there, and its Address now."""
NAMED = 3
"""How many sections a question names."""


def _is(address: str, title: str | None) -> str:
    return f"{address} is no section" if title is None else f"{address} is {literal(title)}"


def _no_word(lines: str, them: str, addresses: str) -> str:
    """The answer in a file whose lines take no word more, as JSON: two commits."""
    return f"; where the file takes no word: commit without {lines}, then write {them} again with {addresses} you mean"


def lone_question(citation: Citation, title: str, was: str, to: str) -> Diagnostic:
    """The question about a line of `HEAD` with no other alike: `title`, the section its Address holds now; `was`, the one
    it cites in `HEAD`, which is at `to` now."""
    address = citation.address
    return Diagnostic("E-CITE-STALE", citation.location,
                      f"{_is(address, title)} now, and in HEAD this line cites {literal(was)}, which is at {to} now: nothing "
                      "tells which one it means", to, address,
                      either(address, title, was, to) + _no_word("this line", "it", "the address"), path=citation.path)


def either(address: str, title: str | None, was: str, to: str) -> str:
    """What to do with a line that cites `address`: one that means the section `was`, at `to` now, or the one there now,
    `title`, None where there is none."""
    said = in_next(address, "this line")
    before = f"if you meant {title_in_next(was, f'what {said} cited before')}: write {in_next(to, 'the address named above')}"
    return before if title is None else f"{before}; if you meant {title_in_next(title, f'what {said} cites now')}: {OWN_WORD}"


def waits(citation: Citation, to: str, line: int) -> Diagnostic:
    """A row whose list is repaired once `line`, whose section is gone, no longer has the bytes that a repair writes."""
    return Diagnostic("E-CITE-STALE", citation.location, f"{citation.address} cites a section that is at {to} now, and line "
                      f"{line}, alike to it, cites one that Tessera cannot follow", to, citation.address,
                      f"answer line {line} first", path=citation.path)


def rows_question(citation: Citation, title: str | None, lines: int, step: str | None, moved: Sequence[Cited] = ()) -> Diagnostic:
    """The question about `lines` lines alike, answered in one edit; `step` names the commit that leaves it, None for a
    pending change, and then `moved`, the sections that such lines of `HEAD` cite and that moved."""
    these = "this line" if lines == 1 else f"these {lines} lines"
    on, end = ("on this line" if lines == 1 else f"on each of these {lines} lines"), ""
    if step is None:
        since = f"{_is(citation.address, title)} now, and nothing tells whether {these} {'was' if lines == 1 else 'were'} " \
                "repaired since HEAD"
        if moved:
            named = [f"{literal(was)}, at {to} now" for was, to in moved[:NAMED]] + (
                [f"{len(moved) - NAMED} more"] if len(moved) > NAMED else [])
            since += ", where such lines cite " + (", ".join(named[:-1]) + ", and " if len(named) > 1 else "") + named[-1]
    else:
        since = f"{_is(citation.address, title)} now, and nothing tells whether {step} repaired {these}"
        end = ", in a new commit"
    return Diagnostic("E-CITE-STALE", citation.location, since, "a line that tells", citation.address,
                      f"{on}, write the address you mean and a word that no such line holds{end}"
                      + (_no_word("it", "it", "the address") if lines == 1 else _no_word("them", "them", "the addresses")),
                      path=citation.path)
