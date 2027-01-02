"""The rule on file names, said apart from the code, from the words of ADR-5.2 (*A file name that an Entry has had is never
given to another Entry*) and its criteria. Values only: no git, no file, and nothing of `tessr`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

MERGE, NAME, NOT_READ, MAY, HAD, COPY, FAILS = "merge", "name", "not read", "may", "had", "copy", "fails"
GONE, TWICE, ELSEWHERE = "gone", "twice", "elsewhere"


class Doc(NamedTuple):
    """`title` is `""` for a document that has none, and None for one that a reader fails on."""

    text: str
    body: str
    title: str | None


class Entry(NamedTuple):
    names: frozenset[str]
    place: str | None
    recorded: str
    followed: tuple[str, ...]
    newest: Doc
    texts: frozenset[str]
    titles: frozenset[str]
    retired: bool = False


class Tree(NamedTuple):
    entries: Mapping[int, Entry]
    files: Mapping[str, Doc]
    lines: Mapping[int, str] = {}
    changed: frozenset[str] = frozenset()
    blank: frozenset[str] = frozenset()
    behind: frozenset[str] = frozenset()


class Told(NamedTuple):
    places: dict[int, str | None]
    files: dict[str, tuple]
    lines: dict[int, tuple]


def whose(tree: Tree) -> Told:
    return Rule(tree).told()


class Rule:
    def __init__(self, tree: Tree):
        self.tree, self.entries, self.files = tree, tree.entries, tree.files
        self.owners = {name: frozenset(n for n, entry in tree.entries.items() if name in entry.names) for name in tree.files}
        self.by = {name: frozenset(n for n in tree.entries if self.by_record(n, name)) for name in tree.files}
        self.places = {n: None if entry.retired else self.place(n) for n, entry in tree.entries.items()}
        self.unsettled = {n for n, entry in tree.entries.items() if not entry.retired and not self.settled(n)}

    # -- by the record ---------------------------------------------------------------------------------------------------

    def by_record(self, n: int, name: str) -> bool:
        """*By the record, a document is ADR-5's*: its text, else its title; at its own place, its newest text too."""
        entry, held = self.entries[n], self.files[name]
        return held.text in entry.texts or bool(held.title) and held.title in entry.titles \
            or name == entry.place and self.newest_body(n, held)

    def newest_body(self, n: int, held: Doc) -> bool:
        newest = self.entries[n].newest
        return None not in (held.title, newest.title) and bool(held.body) and held.body == newest.body

    def newest(self, n: int, name: str) -> bool:
        """*An Entry is settled*: its newest text, under any title, or its newest title."""
        held, newest = self.files[name], self.entries[n].newest
        return held.text == newest.text or self.newest_body(n, held) or bool(held.title) and held.title == newest.title

    def anothers(self, n: int, name: str) -> bool:
        return n not in self.by[name] and bool(self.by[name])

    # -- its own place ---------------------------------------------------------------------------------------------------

    def place(self, n: int) -> str | None:
        """*An Entry is judged at its own place*: the line; the Default branch's place while its newest version stands there;
        git's moves; that place again; the recorded path, for a document of its own."""
        return self.tree.lines[n] if self.counts(n) else self.unlined(n)

    def unlined(self, n: int) -> str | None:
        entry = self.entries[n]
        stands = entry.place in self.files
        if stands and self.newest(n, entry.place):
            return entry.place
        if self.moved(n) is not None:
            return self.moved(n)
        if stands:
            return entry.place
        return entry.recorded if entry.recorded in self.files and self.by_record(n, entry.recorded) else None

    def moved(self, n: int) -> str | None:
        """*None is followed to a file that has the name, the document by the record, or the line of another, or that git gives
        to two entries with one text.*"""
        fit = [name for name in self.entries[n].followed if name in self.files and not self.owners[name] - {n}
               and not self.anothers(n, name) and all(self.tree.lines.get(m) != name for m in self.entries if m != n)
               and all(name not in self.entries[m].followed for m in self.entries if m != n)]
        return fit[0] if len(fit) == 1 else None

    def counts(self, n: int) -> bool:
        """Whether the line of `n` binds it: *An old line*, *One file, one number*, *A line takes no other's document*."""
        name = self.tree.lines.get(n)
        if name not in self.files or self.owners[name] - {n} or self.twice(n) or self.anothers(n, name):
            return False
        here = self.unlined(n)
        return name not in self.entries[n].names or here in (None, name) \
            or n in self.by[name] and not self.newest(n, here)

    def twice(self, n: int) -> bool:
        return any(name == self.tree.lines[n] for m, name in self.tree.lines.items() if m != n)

    def settled(self, n: int) -> bool:
        return self.places[n] is not None and self.newest(n, self.places[n])

    # -- what `check` says -----------------------------------------------------------------------------------------------

    def told(self) -> Told:
        files = {name: found for name in self.files if (found := self.finding(name))}
        return Told(self.places, files, {n: found for n in self.tree.lines if (found := self.line(n, files))})

    def finding(self, name: str) -> tuple | None:
        """*One file, one answer*."""
        if self.files[name].title is None:
            return (FAILS,)
        found = self.name_of_another(name) or self.not_read(name) or (
            None if name in self.places.values() else self.may(name) or self.had(name) or self.copy(name))
        return (MERGE,) if found and name in self.tree.behind and found[0] != COPY else found

    def says(self, name: str) -> frozenset[int]:
        """The unsettled entries whose document the file is by the record. A blank says it of none that has a file."""
        blank = self.files[name].text in self.tree.blank
        return frozenset(n for n in self.by[name] & self.unsettled if not (blank and self.places[n]))

    def name_of_another(self, name: str) -> tuple | None:
        had, holds = self.owners[name], self.says(name)
        return (NAME, had, holds) if had and holds and not had & self.by[name] else None

    def not_read(self, name: str) -> tuple | None:
        for n in self.entries:
            if self.places[n] == name and self.entries[n].newest.title is None and self.tree.lines.get(n) != name \
                    and self.files[name].text != self.entries[n].newest.text and self.tree.changed - {name}:
                return NOT_READ, n, self.anothers(n, name)
        return None

    def may(self, name: str) -> tuple | None:
        says = self.says(name)
        named = self.owners[name] & self.unsettled if not self.by[name] else frozenset()
        if not says | named:
            return None
        renamed = frozenset(n for n in says | named if self.owners[name] - {n} or n in named and self.places[n])
        return MAY, says | named, renamed, bool(says), bool(self.owners[name])

    def had(self, name: str) -> tuple | None:
        return (HAD, self.owners[name]) if self.owners[name] else None

    def copy(self, name: str) -> tuple | None:
        """A file with the text or the title of an Entry whose place, settled by its title, holds another text."""
        for n in sorted(self.by[name]):
            place = self.places[n]
            if n not in self.unsettled and place and self.files[name].text not in self.tree.blank \
                    and self.files[place].text != self.entries[n].newest.text and not self.newest_body(n, self.files[place]):
                return COPY, n
        return None

    def line(self, n: int, files: dict[str, tuple]) -> tuple | None:
        name = self.tree.lines[n]
        if name not in self.files or self.entries[n].retired:
            return (GONE,)
        if self.twice(n):
            return (TWICE,)
        if self.places[n] == name or name in self.entries[n].names or name in files:
            return None
        return ELSEWHERE, bool(self.owners[name] - {n})
