"""Which old line each line of a file is, where Addresses alone changed (ADR-6.2, a pending change is read against `HEAD`).

- **Alike** (`Shape`): two lines equal once each Address of a section is taken out.
- **A line with no other alike** (`read_lone`) is read Citation by Citation.
- **Lines alike** (`read_rows`) are read as a whole: all as they were, all repaired, or asked about together. `settled`
  asks at once about the rows whose repair would leave a list to ask about.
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
from ..foundation.errors import Diagnostic
from ..foundation.gitio import Git
from ..registries.index import DerivedIndex
from ..registries.trees import Tree
from .citations import Citation

Shape = tuple[str, ...]
Node = tuple[str, str]
"""A version of a file: its commit and the file's name there."""
BATCH = 32
"""How many versions of a file are read from git at once."""
RENAMES = ("-r", "-M50%", "-l1000", "--diff-filter=R", "--name-status", "-z")
"""How git is asked which files a commit or a tree renames, whatever the user's configuration says."""
_SECTION = rb"[A-Z][A-Z0-9]{0,7}-(?:draft-[0-9a-f]{6}-)?[0-9]+(?:\.[A-Za-z0-9_\x80-\xff-]+)+"


@dataclass(frozen=True)
class Unread:
    """What a Citation means where no version that is read tells its section: the commit and the Address it was cited at."""

    credit: str
    address: str


class Leads(Protocol):
    """Where the section that an Address named at a credit is, in one version (`identity._Leads`): its Address there, or None
    where nothing leads to one; `gone`, what tells such a section from another, or `Unread`."""

    def __call__(self, address: str, credit: str) -> str | None: ...
    def gone(self, address: str, credit: str) -> object: ...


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
    """For a line asked about, the credits of the older rows that the question is about."""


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
        out.setdefault(tuple(text[edges[at]:edges[at + 1]] for at in range(0, len(edges), 2)), []).append((number, cited))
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
    return replace(new, credits=tuple(credits), asked=tuple(asked), since=new.credits[asked[0]] if asked else "",
                   before=old.credits[0])


def read_rows(old: Sequence[Line], new: Sequence[Line], leads: Leads, version: str, keep: bool) -> list[Line]:
    """`new`, each row credited to `version`, read against the rows alike `old` of the version before. `keep`: a repaired
    row keeps the credit of each Citation the repair left as written, as a pending change does."""
    if [row.addresses for row in old] == [row.addresses for row in new]:
        return [replace(row, number=now.number, before=row.credits[0]) for row, now in zip(old, new)]
    out = list(new)
    places: dict[tuple[str, ...], deque[int]] = {}
    for at, row in enumerate(new):
        places.setdefault(row.addresses, deque()).append(at)

    def stands(row: Line) -> None:
        if places.get(row.addresses):
            at = places[row.addresses].popleft()
            out[at] = replace(row, number=new[at].number, before=row.credits[0])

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
    kept = Counter(row.addresses for row in gone) & free

    def reads(held: Counter[tuple[str, ...]]) -> tuple[bool, bool]:
        """Whether every row of `moved` is there as it was, and whether every one is as its repair writes it."""
        return was == Counter({addresses: count for addresses, count in held.items() if addresses in was}), repairs <= held

    as_were, as_repaired = reads(free - kept)
    if moved and not as_were and not as_repaired and repairs <= free and not (free - repairs).keys() & was.keys():
        as_repaired, kept = True, kept & (free - repairs)
    entries = {entry_of(address) for row, to in moved for address, now in zip(row.addresses, to) if address != now}
    unplaced = bool(kept.keys() & repairs.keys() & (free - kept).keys())
    if unplaced:
        gone = [row for row in gone if not entries.intersection(map(entry_of, row.addresses))]
    if not moved or as_were != as_repaired and not unplaced:
        goes = {id(row): to for row, to in moved}
        for row in old:
            to = goes.get(id(row))
            if to is None or as_were:
                if to is not None or row in gone and kept[row.addresses] > 0:
                    kept.subtract([row.addresses] if to is None else ())
                    stands(row)
            elif places.get(to):
                at = places[to].popleft()
                credits = tuple(before if keep and address == now else credit for address, now, before, credit
                                in zip(row.addresses, to, row.credits, new[at].credits, strict=True))
                out[at] = replace(row, number=new[at].number, addresses=to, credits=credits, before=row.credits[0])
        return out
    for row in gone:
        stands(row)
    rest = sorted(at for held in places.values() for at in held)
    positions = sorted({at for row, to in moved for at, pair in enumerate(zip(row.addresses, to)) if pair[0] != pair[1]})
    for at in rest:
        asked = tuple(position for position in positions if entry_of(new[at].addresses[position]) in entries)
        if asked:
            out[at] = replace(new[at], asked=asked, since=version, rests=_can_be(new[at], moved))
    return out


def _can_be(row: Line, moved: Sequence[tuple[Line, tuple[str, ...]]]) -> tuple[str, ...]:
    """The credits of the rows of `moved`, each with the Addresses its repair writes, that `row` can be: those that have or
    would have its bytes, else any."""
    held = [old for old, to in moved if row.addresses in (old.addresses, to)] or [old for old, _ in moved]
    return tuple(credit for old in held for credit in old.credits)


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
    has its own verdict."""
    meant: dict[tuple[str, ...], list[set[object]]] = {}
    doubtful: dict[tuple[str, ...], set[int]] = {}
    for at, row in enumerate(rows):
        held = meant.setdefault(row.addresses, [set() for _ in row.addresses])
        for place, meaning in enumerate(means(row, leads)):
            found = said[at][place] if said is not None and said[at][place] else {meaning}
            held[place] |= {one for one in found if not isinstance(one, Unread)}
        if row.asked and row.since == version:
            doubtful.setdefault(row.addresses, set()).update(row.asked)
    out = []
    for row in rows:
        doubt = doubtful.get(row.addresses, ())
        asked = tuple(at for at, found in enumerate(meant[row.addresses]) if at in doubt or len(found) > 1)
        out.append(row if row.asked or not asked else replace(row, asked=asked, since=version))
    return out


def settled(read: Callable[[Sequence[Line]], list[Line]], new: Sequence[Line], leads: Leads, version: str) -> list[Line]:
    """`read(new)`, where a repair that would leave a list to ask about is asked about at once."""
    said = read(new)
    after = [row.addresses if row.asked else repaired(row, leads) for row in said]
    if after == [row.addresses for row in new]:
        return said
    again = read([replace(row, addresses=addresses) for row, addresses in zip(new, after)])
    if not any(row.asked and row.since == version for row in again) \
            and [repaired(row, leads) for row in again if not row.asked] == [row.addresses for row in again if not row.asked]:
        return said
    return [row if row.asked or addresses == row.addresses and not then.asked else replace(
        row, asked=tuple(at for at, pair in enumerate(zip(row.addresses, addresses)) if pair[0] != pair[1]) or then.asked,
        since=version) for row, addresses, then in zip(said, after, again)]


def repaired(row: Line, leads: Leads) -> tuple[str, ...]:
    return tuple(leads(address, credit) or address for address, credit in zip(row.addresses, row.credits, strict=True))


@dataclass(frozen=True)
class Word:
    """What the parent `commit` of a merge says of one Citation: the section it means, None for a question, and the credits
    that rests on; `row`, the line as that parent reads it."""

    commit: str
    meaning: object | None
    rests: tuple[str, ...]
    row: Line


def read_merge(parents: Sequence[tuple[str, Sequence[Line]]], new: Sequence[Line], leads: Leads, version: str, keep: bool,
               within: Callable[[str, str], bool]) -> list[Line]:
    """`new`, the rows of a merge, read against its `parents`, each a commit and its rows: those that equal them, else every
    one. A Citation means what the parents say of it; two sections said, or a question left, are asked about.
    `within(credit, commit)`: whether `commit` holds the commit of a credit."""
    addresses = [row.addresses for row in new]
    said = [(commit, [_words(commit, replace(row, before=row.credits[0]), leads) for row in rows])
            for commit, rows in parents if [row.addresses for row in rows] == addresses] \
        or [(commit, _against(commit, rows, new, leads, version, keep)) for commit, rows in parents]
    out: list[Line] = []
    meant: list[list[set[object]]] = []
    for at, now in enumerate(new):
        held = [[word for word in words if not any(_went_on(word, other, within) for other in words)]
                for place in range(len(now.addresses))
                for words in [[rows[at][place] for _, rows in said if place in rows[at]]]]
        meanings: list[set[object]] = [{word.meaning for word in words if word.meaning is not None} for words in held]
        doubts = [word.row for words in held for word in words if word.meaning is None]
        asked = tuple(place for place, words in enumerate(held)
                      if len(meanings[place]) > 1 or any(word.meaning is None for word in words))
        out.append(replace(now, asked=asked, since=doubts[0].since if doubts else version if asked else "",
                           before=next((word.row.before for words in held for word in words if word.row.before), ""),
                           credits=tuple(credit if place in asked or not words else words[0].row.credits[place]
                                         for place, (credit, words) in enumerate(zip(now.credits, held)))))
        meant.append(meanings)
    return apart(out, leads, version, meant)


def _went_on(word: Word, other: Word, within: Callable[[str, str], bool]) -> bool:
    """Whether `word` is set aside for `other`: another section, from a side that holds the commits `word` rests on and
    wrote more since."""
    return other.meaning is not None and other.meaning != word.meaning \
        and all(within(credit, other.commit) for credit in word.rests) \
        and not all(within(credit, word.commit) for credit in other.rests)


def _words(commit: str, row: Line, leads: Leads) -> dict[int, Word]:
    """What a parent says of each Citation of a line it holds as `row`, by its place."""
    return {place: Word(commit, None, row.rests or row.credits, row) if place in row.asked
            else Word(commit, meaning, (row.credits[place],), row)
            for place, meaning in enumerate(means(row, leads)) if place in row.asked or row.before}


def _against(commit: str, old: Sequence[Line], new: Sequence[Line], leads: Leads, version: str, keep: bool
             ) -> list[dict[int, Word]]:
    """What the parent `commit`, whose rows are `old`, says of `new`. Of a line alone on both sides, it says what it holds of
    each Address that is there as it was. A row left over with the bytes of a row of its own whose section moved is one that
    nothing tells."""
    if len(old) == len(new) == 1:
        was, now = old[0], new[0]
        held = _words(commit, replace(was, before=was.credits[0]), leads)
        return [{place: word for place, word in held.items() if was.addresses[place] == now.addresses[place]}]
    moved = {row.addresses: row for row in old if None not in (led := tuple(map(leads, row.addresses, row.credits)))
             and led != row.addresses}
    return [_words(commit, row if row.before or row.asked or row.addresses not in moved else replace(
        row, asked=tuple(range(len(row.addresses))), since=version, rests=moved[row.addresses].credits), leads)
        for row in read_rows(old, new, leads, version, keep)]


# -- the history of a file -------------------------------------------------------------------------------------

class Graph(Protocol):
    """The versions of a file (`neighbours.Graph`): what each commit holds of it, the commit that gave it and its blob, and
    the versions before each."""

    at: dict[str, tuple[str, str] | None]
    before: dict[str, tuple[str, ...]]

    def renamed(self, commit: str) -> list[tuple[str, str]]: ...


class Versions:
    """The versions of one file reachable from a commit (`graph`, by path; `texts`, the bytes of blobs), followed across a
    rename of the whole file. Of each, the lines that write an Address of a section are kept, never the text."""

    def __init__(self, graph: Callable[[str], Graph], texts: Callable[[list[str]], dict[str, bytes]]) -> None:
        self.graph, self.texts = graph, texts
        self._cut: dict[Node, tuple[bytes, ...]] = {}

    def newest(self, commit: str, path: str) -> Node | None:
        """The version `commit` holds, by the commit that gave it."""
        held = self.graph(path).at.get(commit)
        return None if held is None else (held[0], path)

    def parents(self, node: Node) -> list[Node]:
        """The versions before `node`: those that hold the file, and for each parent that lacks it, the one it was renamed
        from there."""
        commit, path = node
        graph = self.graph(path)
        before = [(parent, path) for parent in graph.before.get(commit, ())]
        for parent, name in graph.renamed(commit):
            if (held := self.newest(parent, name)) is not None and held not in before:
                before.append(held)
        for name in {name for _, name in (node, *before)}:
            self._read([one for one in (node, *before) if one[1] == name])
        return before

    def lines(self, node: Node) -> tuple[bytes, ...]:
        """The lines of `node` that write an Address of a section, code included."""
        self._read([node])
        return self._cut[node]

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
            self._cut[node] = tuple(line for line in re.split(rb"\r\n|\n|\r", found[self.blob(node)]) if WRITES.search(line))


WRITES = re.compile(_SECTION)


class Lists:
    """The lines of one shape in the versions of a file, each credited (`at`). `written`, the lines of the shape a
    version holds, each credited to it; `leads`, those of the version named first; `ends`, whether no older version is read;
    `within`, whether a commit holds the commit of a credit; `kept`, what an earlier judgement recorded of a version."""

    def __init__(self, versions: Versions, shape: Shape, written: Callable[[Node], list[Line]],
                 leads: Callable[[str], Leads], ends: Callable[[Node], bool], within: Callable[[str, str], bool],
                 kept: Callable[[Node], "Kept"]) -> None:
        self.versions, self.written, self.leads, self.ends, self.within, self.kept = versions, written, leads, ends, within, kept
        self._line = re.compile(_SECTION.join(re.escape(text.encode("utf-8", "surrogateescape")) for text in shape))
        self._credited: dict[Node, list[Line]] = {}

    def at(self, node: Node) -> list[Line]:
        """The lines of the shape in `node`, credited."""
        self._follow(node)
        lines = self.written(node)
        found = self._credited[node]
        if [line.addresses for line in found] == [line.addresses for line in lines]:
            return [replace(line, number=now.number) for line, now in zip(found, lines)]
        return read_change(found, lines, self.leads(node[0]), node[0], False)

    def _follow(self, node: Node) -> None:
        """Every version up to `node` credited, from the newest that is kept; `node`'s then kept."""
        pending = [node]
        while pending:
            top = pending[-1]
            if top in self._credited:
                pending.pop()
                continue
            if (held := self.kept(top).read()) is not None:
                self._credited[top] = held
                continue
            parents = [] if self.ends(top) else self.versions.parents(top)
            before = [parent for parent in parents if parent not in self._credited]
            if before:
                pending += before
                continue
            self._credited[top] = self._read(top, parents)
            pending.pop()
            if top == node:
                self.kept(node).write(self._credited[node])

    def _cut(self, node: Node) -> list[bytes]:
        return [line for line in self.versions.lines(node) if self._line.fullmatch(line)]

    def _read(self, node: Node, parents: list[Node]) -> list[Line]:
        """The lines of `node`: its one parent's where it wrote none of them, and then its text is not scanned. A line
        alone in `node` and in each parent is a parent's as it is, or else its author's word."""
        if len(parents) == 1 and self._cut(parents[0]) == self._cut(node):
            return self._credited[parents[0]]
        lines = self.written(node)
        if not parents:
            return lines
        before = [self._credited[parent] for parent in parents]
        if len(before) > 1:
            return read_merge([(parent[0], rows) for parent, rows in zip(parents, before)], lines, self.leads(node[0]), node[0],
                              False, self.within)
        if len(lines) < 2 and len(before[0]) < 2:
            return before[0] if [row.addresses for row in before[0]] == [line.addresses for line in lines] else lines
        return read_change(before[0], lines, self.leads(node[0]), node[0], False)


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
        self.index.put(self.kind, self.key, [[line.number, list(line.addresses), list(line.credits), list(line.asked), line.since,
                                              line.before, list(line.rests)] for line in lines])


class Sections(Protocol):
    """What the citation judge knows of the sections cited (`identity._Sections`): `uncommitted` is the credit of the
    judged tree's own lines, and the name of its version."""

    uncommitted: str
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


Readings = dict[tuple[str, int, int], Reading]
"""By path, line and first column."""


def read(git: Git, sections: Sections, tree: Tree, blobs: dict[str, str], uncommitted: set[tuple[str, int]],
         refused: set[tuple[str, int]]) -> Readings:
    """The reading of each Citation of the lines of `tree` that blame credits to no commit (`uncommitted`) or refuses, by
    path and line, and of the lines alike to them; none for a line that keeps blame's answer."""
    paths = sorted({path for path, _ in uncommitted | refused}, key=lambda path: path.encode("utf-8", "surrogateescape"))
    texts = tree.read_many(paths)
    out: Readings = {}
    for path in paths:
        file = _File(git, sections, tree, path)
        for shape, held in file.lines(blobs[path], texts[path] or b"").items():
            places = {(path, line) for line, _ in held}
            if places & uncommitted or places & refused:
                out.update(file.read(shape, held, bool(places & uncommitted), bool(places & refused)))
    return out


class _File:
    """One citing file of the judged tree, read against the same file in the commits beneath it."""

    def __init__(self, git: Git, sections: Sections, tree: Tree, path: str) -> None:
        self.git, self.sections, self.tree, self.path = git, sections, tree, path
        self.versions = Versions(sections.graph, sections.texts)
        self._older: dict[tuple[str, str], Addressed] = {}
        self._cited: dict[str, Addressed] = {}
        self._git_lines: dict[tuple[str, str], dict[int, int]] = {}

    def lines(self, oid: str, data: bytes) -> dict[Shape, list[tuple[int, list[Citation]]]]:
        return shaped(data, self.sections.tokens(self.path, oid, lambda: data)[0])

    def read(self, shape: Shape, held: list[tuple[int, list[Citation]]], uncommitted: bool, refused: bool) -> Readings:
        """The readings of the lines `held` of one shape, one of which blame credits to no commit or refuses."""
        sections = self.sections
        judged, leads, merging = sections.uncommitted, sections.leads(sections.uncommitted), bool(sections.merging)
        beneath = [commit for commit in (self.tree.commit, *sections.merging) if self._lines(commit, shape)]
        alone = len(held) == 1 and bool(beneath) and len(self._lines(beneath[0], shape)) == 1
        if alone and refused and not uncommitted and not merging:
            row = replace(self._committed(beneath[0], shape)[0], number=held[0][0])
            return self._readings(held, [row], lambda row, _: self._alike([row], row, 1))
        if not beneath or not merging and (alone and not uncommitted or len(held) == 1 and not alone and self.tree.kind == "commit"):
            return {}
        new = [Line(number, tuple(token.address for token in cited), (judged,) * len(cited)) for number, cited in held]
        old = self._committed(beneath[0], shape)
        if alone and not merging:
            row = read_lone(old[0], new[0], leads, lambda was, to, now: entry_of(was) == entry_of(now)
                            and sections.title(now, judged) is not None)
            left = tuple(at for at in old[0].asked if row.addresses[at] == old[0].addresses[at])
            return self._readings(held, [replace(row, asked=(*row.asked, *left))], lambda row, at: (
                self._alike(old, old[0], 1) if at in left else self._lone(old[0], row, at)))
        against = partial(read_merge, [(commit, self._committed(commit, shape)) for commit in beneath], within=sections.within) \
            if merging else partial(read_change, old)
        rows = against(new, leads=leads, version=judged, keep=True)
        if (gone := self._before_repair(rows, leads)) is None and not merging:
            rows = settled(lambda lines: against(lines, leads=leads, version=judged, keep=True), new, leads, judged)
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

    def _lone(self, old: Line, row: Line, at: int) -> Callable[[Citation], Diagnostic]:
        sections, commit = self.sections, self.tree.commit
        was, credit = old.addresses[at], old.credits[at]
        to = sections.leads(sections.uncommitted)(was, credit)
        title = sections.title(sections.leads(commit)(was, credit) or was, commit) or sections.title(
            to, sections.uncommitted) or was
        return lambda citation: lone_question(citation, sections.title(row.addresses[at], sections.uncommitted) or "",
                                              title, to)

    def _alike(self, old: list[Line], row: Line, count: int) -> Callable[[Citation], Diagnostic]:
        """The question about rows alike, by the commit it lasts from: the one that left it, or where no section moved
        or was taken out since `HEAD`, the one that moved them."""
        sections = self.sections
        judged, commit = sections.leads(sections.uncommitted), sections.leads(self.tree.commit)
        moved = any(means(line, judged) != means(line, commit) for line in old)

        def question(citation: Citation) -> Diagnostic:
            since = row.since if row.since != sections.uncommitted else None
            if since is None and not moved and not sections.merging:
                since = sections.since(citation.address)
            return rows_question(citation, sections.title(citation.address, sections.uncommitted), count,
                                 None if since is None else sections.step(since))
        return question

    # -- the commits beneath

    def _name(self, commit: str) -> str:
        """The file's name in `commit`, a commit beneath the judged tree."""
        return self.sections.named(self.path, commit)

    def _lines(self, commit: str, shape: Shape, path: str | None = None) -> list[tuple[int, tuple[str, ...]]]:
        """The lines of the shape in `commit`, each its number and Addresses; `path`, the file's name there, by default the
        one a commit beneath the judged tree knows it by."""
        path = path or self._name(commit)
        if (commit, path) not in self._older:
            data = self.sections.beneath(commit).read_many([path])[path]
            tokens, self._git_lines[(commit, path)] = ([], {}) if data is None else self.sections.tokens(
                path, self.git.object_oid("blob", data), lambda: data)
            self._older[(commit, path)] = _addressed(shaped(data or b"", tokens))
        return self._older[(commit, path)].get(shape, [])

    def _committed(self, commit: str, shape: Shape) -> list[Line]:
        """The lines of the shape in `commit`, credited, and kept (`_credited`)."""
        cited = [address for _, addresses in self._lines(commit, shape) for address in addresses]
        kept = self.sections.kept("credited-lines", commit, self._name(commit), shape, cited)
        held = kept.read()
        if held is None:
            held = self._credited(commit, shape)
            kept.write(held)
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
        node = self.versions.newest(commit, path)
        if node is None:
            return rows
        history = self._history(shape, [address for _, addresses in lines for address in addresses])
        found = history.at(node)
        return [replace(row, number=number) for row, (number, _) in zip(found, lines, strict=True)]

    def _history(self, shape: Shape, addresses: list[str]) -> Lists:
        def ends(node: Node) -> bool:
            return all(self.sections.behind(node[0], address) for address in addresses) and all(
                credit != node[0] for line in self._written(shape, node) for credit in line.credits)
        return Lists(self.versions, shape, partial(self._written, shape), self.sections.leads, ends, self.sections.within, lambda node: (
            self.sections.kept("credited-versions", *node, shape, addresses)))

    def _written(self, shape: Shape, node: Node) -> list[Line]:
        """The lines of the shape in the version `node`, each credited to it; a floor (ADR-6.2) that stands after it is
        credited in its place with as many lines of the same Addresses as the floor holds."""
        left: dict[str, Counter[tuple[str, ...]]] = {}
        out = []
        for number, addresses in self._cites(shape, node, self.versions.blob(node)):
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
            self._cited[oid] = _addressed(shaped(data, self.sections.tokens(node[1], oid, lambda: data)[0]))
        return self._cited[oid].get(shape, [])


# -- the question ----------------------------------------------------------------------------------------------

def _is(address: str, title: str | None) -> str:
    return f"{address} is no section" if title is None else f'{address} is "{title}"'


def lone_question(citation: Citation, title: str, was: str, to: str) -> Diagnostic:
    """The question about a line of `HEAD` with no other alike: `title`, the section its Address holds now; `was`, the one
    it cites in `HEAD`, which is at `to` now."""
    address = citation.address
    return Diagnostic("E-CITE-STALE", citation.location,
                      f'{_is(address, title)} now, and in HEAD this line cites "{was}", which is at {to} now: nothing '
                      "tells which one it means", to, address,
                      f'if you meant "{was}": write {to}; if you meant "{title}": add to this line a word that no such '
                      "line holds", path=citation.path)


def waits(citation: Citation, to: str, line: int) -> Diagnostic:
    """A row whose list is repaired once `line`, whose section is gone, no longer has the bytes that a repair writes."""
    return Diagnostic("E-CITE-STALE", citation.location, f"{citation.address} cites a section that is at {to} now, and line "
                      f"{line}, alike to it, cites one that Tessera cannot follow", to, citation.address,
                      f"answer line {line} first", path=citation.path)


def rows_question(citation: Citation, title: str | None, lines: int, step: str | None) -> Diagnostic:
    """The question about `lines` lines alike, answered in one edit; `step` names the commit that leaves it, None for a
    pending change."""
    these = "this line" if lines == 1 else f"these {lines} lines"
    on, end = ("on this line" if lines == 1 else f"on each of these {lines} lines"), ""
    if step is None:
        since = f"{_is(citation.address, title)} now, and nothing tells whether {these} {'was' if lines == 1 else 'were'} " \
                "repaired since HEAD"
    else:
        since = f"{_is(citation.address, title)} now, and nothing tells whether {step} repaired {these}"
        end = ", in a new commit"
    return Diagnostic("E-CITE-STALE", citation.location, since, "a line that tells", citation.address,
                      f"{on}, write the address you mean and a word that no such line holds{end}", path=citation.path)
