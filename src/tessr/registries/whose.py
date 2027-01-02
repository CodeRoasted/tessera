"""Whose document each file of a directory registry is (ADR-5.2, *A file name that an Entry has had is never given to another
Entry*). `whose` alone says it, of values: it reads no git, no disk and no clock."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from functools import cached_property

from ..foundation import deal

NONE: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Document:
    """A document: the id of its text, what its text says with its title left out, and its title, empty for none."""

    text: str
    body: str
    title: str


@dataclass(frozen=True)
class Unread:
    """A document that a reader fails on (ADR-40.2.5): the id of its text is all that is known of it."""

    text: str


Held = Document | Unread


@dataclass(frozen=True)
class Entry:
    """What the record says of one Entry: each name that it has had; the one where the Default branch has it, None where that
    branch holds it no more; the one that the Ledger records; where git's exact moves take it, commit by commit on the branch;
    its newest version on the Default branch; the texts and the titles recorded for it."""

    names: frozenset[str]
    place: str | None
    recorded: str
    followed: tuple[str, ...]
    newest: Held
    texts: frozenset[str]
    titles: frozenset[str]
    retired: bool = False


@dataclass(frozen=True)
class Tree:
    """The judged tree: the document at each name, the name that a `relink` line gives each Entry, the names whose file is not
    the Default branch's, the texts that say nothing of whose they are, and the files that wait for a merge."""

    files: Mapping[str, Held]
    lines: Mapping[int, str] = field(default_factory=dict)
    changed: Collection[str] = frozenset()
    blank: Collection[str] = frozenset()
    behind: Collection[str] = frozenset()


@dataclass(frozen=True)
class Merge:
    """The branch is behind, and the Default branch changed the file since."""


@dataclass(frozen=True)
class Name:
    """A name that the entries `had`, over the document of `holds`."""

    had: frozenset[int]
    holds: frozenset[int]


@dataclass(frozen=True)
class NotRead:
    """The place of an Entry whose newest version does not read; `anothers`, whether the record gives the file to another."""

    entry: int
    anothers: bool


@dataclass(frozen=True)
class May:
    """A file that may be the document of each of `entries`, those of `moved` under another name alone; what it lacks to be a
    new document: a `title`, a `name`."""

    entries: frozenset[int]
    moved: frozenset[int]
    title: bool
    name: bool


@dataclass(frozen=True)
class Had:
    """A page at a name that `entries` have had."""

    entries: frozenset[int]


@dataclass(frozen=True)
class Copy:
    """The text or the title of `entry`, whose place holds another text under its newest title."""

    entry: int


@dataclass(frozen=True)
class Fails:
    """A file that a reader fails on."""


@dataclass(frozen=True)
class Gone:
    """A line to no file, or of a retired Entry."""


@dataclass(frozen=True)
class Twice:
    """A line to a file that another line gives to another Entry."""


@dataclass(frozen=True)
class Elsewhere:
    """A line that does not bind its Entry; `name`, whether another Entry has had the name of its file."""

    name: bool


Finding = Merge | Name | NotRead | May | Had | Copy | Fails
Stale = Gone | Twice | Elsewhere


@dataclass(frozen=True)
class Told:
    """The file of each Entry, None for none; the finding of each file, and of each Entry's line, that has one."""

    places: Mapping[int, str | None]
    files: Mapping[str, Finding]
    lines: Mapping[int, Stale]


def _owners(pairs: Collection[tuple[str, int]]) -> dict[str, frozenset[int]]:
    out: dict[str, set[int]] = {}
    for value, number in pairs:
        out.setdefault(value, set()).add(number)
    return {value: frozenset(numbers) for value, numbers in out.items()}


@dataclass(frozen=True)
class _Rule:
    entries: Mapping[int, Entry]
    tree: Tree

    # -- by the record ---------------------------------------------------------------------------------------------------

    @cached_property
    def had(self) -> dict[str, frozenset[int]]:
        return _owners([(name, number) for number, entry in self.entries.items() for name in entry.names])

    @cached_property
    def _texts(self) -> dict[str, frozenset[int]]:
        return _owners([(text, number) for number, entry in self.entries.items() for text in entry.texts])

    @cached_property
    def _titles(self) -> dict[str, frozenset[int]]:
        return _owners([(title, number) for number, entry in self.entries.items() for title in entry.titles])

    @cached_property
    def _bound(self) -> dict[str, frozenset[int]]:
        return _owners([(entry.place, number) for number, entry in self.entries.items() if entry.place is not None])

    @cached_property
    def _by(self) -> dict[str, frozenset[int]]:
        return {}

    def by(self, name: str) -> frozenset[int]:
        """The entries whose document the file is by the record."""
        if name not in self._by:
            held = self.tree.files[name]
            titled = self._titles.get(held.title, NONE) if isinstance(held, Document) and held.title else NONE
            self._by[name] = self._texts.get(held.text, NONE) | titled | {
                number for number in self._bound.get(name, NONE) if self._retitled(number, name)}
        return self._by[name]

    def _retitled(self, number: int, name: str) -> bool:
        held, newest = self.tree.files[name], self.entries[number].newest
        return isinstance(held, Document) and isinstance(newest, Document) and bool(held.body) and held.body == newest.body

    def text_of(self, number: int, name: str) -> bool:
        """Whether the file holds the newest text of the Entry, under any title."""
        return self.tree.files[name].text == self.entries[number].newest.text or self._retitled(number, name)

    def newest(self, number: int, name: str) -> bool:
        held, newest = self.tree.files[name], self.entries[number].newest
        return self.text_of(number, name) or isinstance(held, Document) and isinstance(newest, Document) \
            and bool(held.title) and held.title == newest.title

    def anothers(self, number: int, name: str) -> bool:
        return bool(self.by(name)) and number not in self.by(name) and self.tree.files[name].text not in self.tree.blank

    # -- the place of an Entry -------------------------------------------------------------------------------------------

    @cached_property
    def _followers(self) -> dict[str, frozenset[int]]:
        return _owners([(name, number) for number, entry in self.entries.items() for name in entry.followed])

    @cached_property
    def _lined(self) -> dict[str, frozenset[int]]:
        return _owners([(name, number) for number, name in self.tree.lines.items()])

    def moved(self, number: int) -> str | None:
        fit = [name for name in self.entries[number].followed if name in self.tree.files and not self.anothers(number, name)
               and not (self.had.get(name, NONE) | self._lined.get(name, NONE) | self._followers[name]) - {number}]
        return fit[0] if len(fit) == 1 else None

    def unlined(self, number: int) -> str | None:
        """Where the Entry is with no line of the tree."""
        entry, files = self.entries[number], self.tree.files
        stands = entry.place in files
        if stands and self.newest(number, entry.place):
            return entry.place
        recorded = entry.recorded if entry.recorded in files and number in self.by(entry.recorded) else None
        return self.moved(number) or (entry.place if stands else recorded)

    def twice(self, number: int) -> bool:
        return len(self._lined[self.tree.lines[number]]) > 1

    def binds(self, number: int) -> bool:
        """Whether the line of the Entry says where it is."""
        name = self.tree.lines.get(number)
        if name not in self.tree.files or self.had.get(name, NONE) - {number} or self.twice(number) or self.anothers(number, name):
            return False
        if name not in self.entries[number].names:
            return True
        here = self.unlined(number)
        return here in (None, name) or number in self.by(name) and not self.newest(number, here)

    @cached_property
    def places(self) -> dict[int, str | None]:
        return {number: None if entry.retired else self.tree.lines[number] if self.binds(number) else self.unlined(number)
                for number, entry in self.entries.items()}

    @cached_property
    def unsettled(self) -> frozenset[int]:
        return frozenset(number for number, place in self.places.items() if not self.entries[number].retired
                         and (place is None or not self.newest(number, place)))

    # -- what is said ----------------------------------------------------------------------------------------------------

    @cached_property
    def _placed(self) -> dict[str, int]:
        return {place: number for number, place in self.places.items() if place is not None}

    def finding(self, name: str) -> Finding | None:
        """The first that applies (*One file, one answer*)."""
        if isinstance(self.tree.files[name], Unread):
            return Fails()
        found = self._at_anothers(name) or (self._not_read(name) if name in self._placed else self._may(name) or self._had(name))
        if found is not None:
            return Merge() if name in self.tree.behind else found
        return None if name in self._placed else self._copy(name)

    def _says(self, name: str) -> frozenset[int]:
        """The unsettled entries whose document the file is. A blank says so of one with no file alone."""
        open_ = self.by(name) & self.unsettled
        return frozenset(number for number in open_ if self.places[number] is None) \
            if self.tree.files[name].text in self.tree.blank else open_

    def _at_anothers(self, name: str) -> Name | None:
        had, holds = self.had.get(name, NONE), self._says(name)
        return Name(had, holds) if had and holds and not had & self.by(name) else None

    def _not_read(self, name: str) -> NotRead | None:
        number = self._placed[name]
        newest = self.entries[number].newest
        if isinstance(newest, Document) or self.tree.lines.get(number) == name or self.tree.files[name].text == newest.text \
                or not any(other != name for other in self.tree.changed):
            return None
        return NotRead(number, self.anothers(number, name))

    def _may(self, name: str) -> May | None:
        says, had = self._says(name), self.had.get(name, NONE)
        named = NONE if self.by(name) else had & self.unsettled
        if not says | named:
            return None
        return May(says | named, frozenset(number for number in says | named if had - {number}
                                           or number in named and self.places[number] is not None), bool(says), bool(had))

    def _had(self, name: str) -> Had | None:
        return Had(self.had[name]) if name in self.had else None

    def _copy(self, name: str) -> Copy | None:
        if self.tree.files[name].text in self.tree.blank:
            return None
        return next((Copy(number) for number in sorted(self.by(name) - self.unsettled)
                     if self.places[number] is not None and not self.text_of(number, self.places[number])), None)

    def stale(self, number: int, files: Mapping[str, Finding]) -> Stale | None:
        name = self.tree.lines[number]
        if name not in self.tree.files or self.entries[number].retired:
            return Gone()
        if self.twice(number):
            return Twice()
        if self.places[number] == name or name in self.entries[number].names or name in files:
            return None
        return Elsewhere(bool(self.had.get(name, NONE) - {number}))

    def told(self) -> Told:
        files = {name: found for name in self.tree.files if (found := self.finding(name)) is not None}
        return Told(self.places, files, {number: found for number in self.tree.lines
                                         if (found := self.stale(number, files)) is not None})


def _places_apart(told: Told) -> bool:
    placed = [place for place in told.places.values() if place is not None]
    return len(placed) == len(set(placed))


def _names_kept(entries: Mapping[int, Entry], told: Told) -> bool:
    had = _owners([(name, number) for number, entry in entries.items() for name in entry.names])
    return not any(had.get(place, NONE) - {number} for number, place in told.places.items() if place is not None)


def _no_document_of_another(entries: Mapping[int, Entry], tree: Tree, told: Told) -> bool:
    """Whether each Entry that a question names is one that the text of the file, where the record has it, is recorded for."""
    recorded = frozenset(text for entry in entries.values() for text in entry.texts)
    return not any(tree.files[name].text in recorded and not any(
        tree.files[name].text in entries[number].texts or isinstance(tree.files[name], Document)
        and tree.files[name].title in entries[number].titles for number in found.entries)
        for name, found in told.files.items() if isinstance(found, May))


@deal.ensure(lambda entries, tree, result: _places_apart(result), message="a file is the place of one Entry")
@deal.ensure(lambda entries, tree, result: _names_kept(entries, result),
             message="no Entry stands at a name that another Entry has had")
@deal.ensure(lambda entries, tree, result: _no_document_of_another(entries, tree, result),
             message="no question offers an Entry a document that the record gives to others alone")
@deal.ensure(lambda entries, tree, result: all(isinstance(held, Unread) == isinstance(result.files.get(name), Fails)
                                               for name, held in tree.files.items()),
             message="a file that a reader fails on never passes, and no other file is said to fail")
def whose(entries: Mapping[int, Entry], tree: Tree) -> Told:
    """Where each Entry is in `tree`, and what each file and each line of it is asked."""
    return _Rule(entries, tree).told()
