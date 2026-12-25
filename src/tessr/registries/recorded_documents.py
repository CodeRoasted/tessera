"""What the Ledger says each number names (ADR-5.2, *A number stays with its document when names change hands*): every text
its rows recorded, the titles of those texts and the titles it was given under, and every place it was recorded at. A
commit says which file stood at a name once; this alone says whose a document is, wherever it stands.

The rows are those of every commit of the Ledger, a join's every parent followed, ordered by the longest path from a commit
with no parent, then by commit id, so no parent order and no date changes them (`recorded`)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import cached_property
from typing import Any

from ..config.config import Registry
from ..documents.forms import body_text
from ..foundation.errors import TesseraError, fail
from ..foundation.gitio import Git
from .index import DerivedIndex
from .kept_places import document_title, entry_title, given_titles
from .ledger import VACATED, LedgerHead, ledger_ref, read_heads, title_line
from .states import shallow_error

RECORDS = "ledger-records"
"""The derived index's record of every row a Ledger recorded, by number, oldest first, up to the head it names."""
RECORDED_TITLES = "recorded-titles"
"""The derived index's record of the title of each text a Ledger recorded, by its blob."""
TITLES = "titles"
"""The derived index's record of the title of one other document, by its blob."""
HEADS_READ = 64
"""How many commits of a Ledger are held in memory at once while its records are read."""
TEXTS_READ = 256
"""How many recorded texts are held in memory at once while their titles are read."""

Record = tuple[str, str]
"""What a Ledger commit records of one Entry: its locator and its blob."""
Bytes = Callable[[], bytes | None]
"""The bytes of a document that git may not store yet, a file of the working tree's."""


class RecordedDocuments:
    """The record of one directory registry at one Ledger head. A number that the head records released or removed names
    no document. A text or a title recorded for two entries says only that a document is no third one's."""

    def __init__(self, git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead):
        self.git, self.index, self.registry, self.head = git, index, registry, head
        self._read: dict[str, str] = {}

    # -- what is recorded ------------------------------------------------------------------------------------------------

    @cached_property
    def _records(self) -> dict[int, list[Record]]:
        ended = {row.number for row in self.head.rows if row.state in VACATED}
        return {number: records for number, records in recorded(self.git, self.index, self.head).items()
                if number not in ended}

    @cached_property
    def _given(self) -> dict[int, list[str]]:
        return given_titles(self.git, self.index, self.registry, self.head.commit)

    @cached_property
    def _by_text(self) -> dict[str, frozenset[int]]:
        return _gathered((blob, number) for number, records in self._records.items() for _, blob in records)

    @cached_property
    def _by_title(self) -> dict[str, frozenset[int]]:
        known = self._recorded_titles
        return _gathered((title, number) for number, records in self._records.items() for title in
                         (*self._given.get(number, ()), *(known.get(blob, "") for _, blob in records)))

    @cached_property
    def _recorded_titles(self) -> dict[str, str]:
        """The title of each recorded text that this clone holds, an id of the registry before it left out."""
        key = {"registry": self.registry.key}
        kept = dict(self.index.get(RECORDED_TITLES, key) or {})
        unread = [blob for blob in self._by_text if blob not in kept]
        for start in range(0, len(unread), TEXTS_READ):
            read = self.git.read_paths(unread[start:start + TEXTS_READ])
            kept.update((blob, document_title(data)) for blob, data in read.items() if data is not None)
        if any(blob in kept for blob in unread):
            self.index.put(RECORDED_TITLES, key, kept)
        return {blob: self._shown(title) for blob, title in kept.items()}

    def places(self, number: int) -> frozenset[str]:
        """Every locator the Ledger recorded for the entry, the current one included."""
        return frozenset(locator for locator, _ in self._records.get(number, ()))

    # -- the title of a text ---------------------------------------------------------------------------------------------

    def _shown(self, title: str) -> str:
        return title_line(entry_title(self.registry, title))

    def title(self, blob: str, read: Bytes | None = None) -> str:
        """The title of the document whose text is `blob`, on one line, an id of the registry before it left out; empty for
        one with none, or that this clone does not hold."""
        if blob not in self._read:
            kept = self.index.get(TITLES, {"blob": blob})
            if kept is None:
                data = read() if read is not None else self.git.read_paths([blob])[blob]
                if data is None:
                    return ""
                kept = {"title": document_title(data)}
                self.index.put(TITLES, {"blob": blob}, kept)
            self._read[blob] = self._shown(kept["title"])
        return self._read[blob]

    def title_of_entry(self, number: int, blob: str) -> str:
        """The title of the entry's document, whose text is `blob`: the one it was given under last where this clone lacks
        that text."""
        return self.title(blob) or ("" if self.held(blob) else next(iter(self._given.get(number, ())), ""))

    def retitled(self, blob: str, was: str, read: Bytes | None = None) -> bool:
        """Whether the document `blob` is the text `was` under another title, a text that is not empty."""
        body = self._body(blob, read)
        return bool(body) and body == self._body(was)

    def _body(self, blob: str, read: Bytes | None = None) -> str:
        data = read() if read is not None else self.git.read_paths([blob])[blob] if blob else None
        return body_text(data) if data is not None else ""

    def held(self, blob: str) -> bool:
        """Whether this clone holds the text: a mint records one that no commit may ever hold."""
        return self.git.objects([blob])[0] is not None

    def has_title(self, number: int, title: str) -> bool:
        """Whether `title` is one that the entry was given under, or the title of a text recorded for it."""
        return bool(title) and (title in self._given.get(number, ()) or any(
            title == self.title(blob) for blob in dict.fromkeys(blob for _, blob in self._records.get(number, ()))))

    # -- whose a document is ---------------------------------------------------------------------------------------------

    def holds(self, number: int, blob: str | None) -> bool:
        """Whether the text is recorded for the entry, for another too or not."""
        return blob is not None and number in self._by_text.get(blob, ())

    def of_text(self, blob: str) -> int | None:
        """The one entry that the text is recorded for; None for none, or for two."""
        return _alone(self._by_text.get(blob, frozenset()))

    def owner(self, blob: str, read: Bytes | None = None) -> int | None:
        """The one entry whose document it is, by its text, else by its title; None where nothing says one."""
        if blob in self._by_text:
            return self.of_text(blob)
        title = self.title(blob, read)
        return _alone(self._by_title.get(title, frozenset())) if title else None

    def of_another(self, number: int, blob: str, read: Bytes | None = None) -> bool:
        """Whether the document is recorded for others, one or more, and not for entry `number`. The entry's own title is
        asked first: a document that keeps it needs no title of any other."""
        if blob in self._by_text:
            return number not in self._by_text[blob]
        title = self.title(blob, read)
        return bool(title) and not self.has_title(number, title) and title in self._by_title

    def text_of_another(self, number: int, blob: str) -> bool:
        """`of_another`, by the text alone."""
        return blob in self._by_text and number not in self._by_text[blob]


def _alone(numbers: frozenset[int]) -> int | None:
    return next(iter(numbers)) if len(numbers) == 1 else None


def _gathered(pairs: Iterable[tuple[str, int]]) -> dict[str, frozenset[int]]:
    out: dict[str, set[int]] = {}
    for value, number in pairs:
        if value:
            out.setdefault(value, set()).add(number)
    return {value: frozenset(numbers) for value, numbers in out.items()}


# -- the records of a Ledger -----------------------------------------------------------------------------------------

def recorded(git: Git, index: DerivedIndex, head: LedgerHead) -> dict[int, list[Record]]:
    """Every locator and blob the Ledger whose head is `head` recorded for each number, each once, in the order of the
    Ledger's commits. A commit that is no Ledger commit records nothing. The record kept for an earlier head on the
    same line of commits is continued, so each commit is read once."""
    key = {"registry": head.registry}
    kept = index.get(RECORDS, key)
    if kept is not None and kept["head"] == head.commit:
        return _by_number(kept["rows"])
    commits, continued = _in_order(git, head, kept["head"] if kept is not None else None)
    rows = {(number, locator, blob): None for number, locator, blob in (kept["rows"] if continued else ())}
    for start in range(0, len(commits), HEADS_READ):
        read = read_heads(git, commits[start:start + HEADS_READ])
        for commit in commits[start:start + HEADS_READ]:
            found = read[commit]
            if found is not None and found.registry == head.registry:
                rows.update(((row.number, row.locator, row.blob), None) for row in found.rows if row.locator)
    index.put(RECORDS, key, {"head": head.commit, "rows": [list(row) for row in rows]})
    return _by_number(rows)


def _by_number(rows: Iterable[Any]) -> dict[int, list[Record]]:
    out: dict[int, list[Record]] = {}
    for number, locator, blob in rows:
        out.setdefault(number, []).append((locator, blob))
    return out


def _in_order(git: Git, head: LedgerHead, kept: str | None) -> tuple[list[str], bool]:
    """The commits of the Ledger in their order, and whether they continue the head `kept`: then only those after it.
    On a line of commits each stands after every one before it, so `kept` is continued only when no join lies between."""
    parents: dict[str, tuple[str, ...]] = {}
    line = [head.commit]
    while line[-1] != kept:
        parents.update(_parents(git, head, line[-1:]))
        above = parents[line[-1]]
        if len(above) != 1:
            break
        line.append(above[0])
    if line[-1] == kept:
        return line[-2::-1], True
    asked = [parent for parent in dict.fromkeys(parents[line[-1]])]
    while asked:
        parents.update(_parents(git, head, asked))
        asked = [parent for parent in dict.fromkeys(parent for commit in asked for parent in parents[commit])
                 if parent not in parents]
    depths = _depths(parents)
    return sorted(depths, key=lambda commit: (depths[commit], commit)), False


def _depths(parents: dict[str, tuple[str, ...]]) -> dict[str, int]:
    """The length of the longest path to each commit from one with no parent."""
    children: dict[str, list[str]] = {}
    waiting = {commit: len(set(above)) for commit, above in parents.items()}
    for commit, above in parents.items():
        for parent in set(above):
            children.setdefault(parent, []).append(commit)
    depths = {commit: 0 for commit in parents}
    ready = [commit for commit, count in waiting.items() if not count]
    while ready:
        commit = ready.pop()
        for child in children.get(commit, ()):
            depths[child] = max(depths[child], depths[commit] + 1)
            waiting[child] -= 1
            if not waiting[child]:
                ready.append(child)
    return depths


def _parents(git: Git, head: LedgerHead, commits: list[str]) -> dict[str, tuple[str, ...]]:
    """The parents of each of `commits`, read from its object. Refused when the clone lacks one: an order drawn from a
    part of the Ledger could give another document."""
    out = {}
    for commit, found in zip(commits, git.objects([f"{commit}^{{commit}}" for commit in commits])):
        if found is None:
            ref = ledger_ref(head.registry)
            if git.is_shallow():
                raise TesseraError(shallow_error(ref, f"what the Ledger of {head.registry} recorded", "shallow"))
            raise fail("E-GIT", ref, "this clone lacks a commit of the Ledger", "every commit of the Ledger", commit,
                       "git fsck")
        header = found[2].split(b"\n\n", 1)[0]
        out[commit] = tuple(line[len(b"parent "):].decode("ascii") for line in header.split(b"\n")
                            if line.startswith(b"parent "))
    return out
