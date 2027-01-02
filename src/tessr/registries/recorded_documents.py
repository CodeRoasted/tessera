"""What the Ledger says each number names (ADR-5.2, *A number stays with its document when names change hands*): every text
its rows recorded, the titles of those texts and the titles it was given under, and every place it was recorded at. A
commit says which file stood at a name once; this alone says whose a document is, wherever it stands.

The rows are those of every commit of the Ledger, a join's every parent followed, in the order of `ledger.ordered`."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Mapping
from copy import copy
from functools import cached_property, partial
from typing import Any, TypeVar

from ..config.config import Registry
from ..documents.forms import body_text
from ..documents.forms import document_title
from ..documents.markdown import front_matter_end, parse
from ..foundation import leftout
from ..foundation.errors import literal
from ..foundation.gitio import Git, remembered
from .index import DerivedIndex
from .kept_places import entry_title, given_titles
from .ledger import VACATED, LedgerHead, ordered, read_heads, title_line
from .trees import blobs_at, holder, versions_before

RECORDS = "ledger-records"
"""The derived index's record of every row a Ledger recorded, by number, oldest first, up to the head it names."""
RECORDED_TITLES = "recorded-titles"
"""The derived index's record of the title of each text a Ledger recorded, by its blob."""
BODIES = "bodies"
"""The derived index's record of what a text says beside its title, by its blob."""
TITLES = "titles"
"""The derived index's record of the title of one other document, by its blob."""
HEADS_READ = 64
"""How many commits of a Ledger are held in memory at once while its records are read."""
TEXTS_READ = 256
"""How many recorded texts are held in memory at once while their titles are read."""

FIRST_LINE = 60
"""How many characters of a document's first line a message quotes."""

Record = tuple[str, str]
"""What a Ledger commit records of one Entry: its locator and its blob."""
Bytes = Callable[[], bytes | None]
"""The bytes of a document that git may not store yet, a file of the working tree's."""
T = TypeVar("T")


class RecordedDocuments:
    """The record of one directory registry at one Ledger head. A number that the head records released or removed names
    no document. A text or a title recorded for two entries says only that a document is no third one's."""

    def __init__(self, git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead):
        self.git, self.index, self.registry, self.head = git, index, registry, head
        self.elsewhere: frozenset[int] = frozenset()
        """The numbers given on a branch that has not landed (ADR-5.2): no text and no title of theirs says whose a
        document is."""
        self._whole = self
        self._read: dict[str, str] = {}
        self._bodies: dict[str, str] = {}
        self._obtained: dict[str, bool] = {}
        self._unread: dict[tuple[Callable[[bytes], Any], str], leftout.Unread] = {}

    def leaving(self, numbers: frozenset[int]) -> RecordedDocuments:
        """This record, read where `numbers` are given on a branch that has not landed."""
        if not numbers:
            return self
        left = copy(self)
        left.elsewhere = numbers
        return left

    @property
    def coordinate(self) -> list[Any]:
        """What every answer of the record is a function of: the head it was read at, and the numbers it leaves out."""
        return [self.head.commit, sorted(self.elsewhere)]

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
        """The title of each recorded text that this clone holds, an id of the registry before it left out. The first text of a
        number is not asked for where the Ledger says the title that it was given under, which is that text's."""
        key = {"registry": self.registry.key}
        kept = dict(self.index.get(RECORDED_TITLES, key) or {})
        given = self._whole._given
        unread = [blob for blob in dict.fromkeys(
            blob for number, records in self._whole._records.items() for _, blob in records[1 if given.get(number) else 0:])
                  if blob not in kept]
        kept.update((blob, read["title"]) for blob in unread if (read := self.index.get(TITLES, {"blob": blob})) is not None)
        left = [blob for blob in unread if blob not in kept]
        for start in range(0, len(left), TEXTS_READ):
            read = self._texts(left[start:start + TEXTS_READ])
            kept.update((blob, title) for blob, data in read.items() if (title := self._told(document_title, blob, data)) is not None)
        if any(blob in kept for blob in unread):
            self.index.put(RECORDED_TITLES, key, kept)
        return {blob: self._shown(title) for blob, title in kept.items()}

    @cached_property
    def empty(self) -> str:
        """The blob of an empty document."""
        return self.git.object_oid("blob", b"")

    def places(self, number: int) -> frozenset[str]:
        """Every locator the Ledger recorded for the entry, the current one included."""
        return frozenset(locator for locator, _ in self._whole._records.get(number, ()))

    def given_first(self, number: int) -> str:
        """The title that the number was given under, empty for none."""
        return next(reversed(self._whole._given.get(number, [""])), "")

    def of_entry(self, number: int, newest: str) -> tuple[frozenset[str], frozenset[str]]:
        """The texts recorded for the entry, its `newest` with them, and the titles that it was given under or that one of
        these has."""
        texts = frozenset([newest, *(blob for _, blob in self._whole._records.get(number, ()))])
        known = self._recorded_titles
        return texts, frozenset([*self._whole._given.get(number, ()), self.title(newest),
                                 *(known.get(blob, "") for blob in texts)]) - {""}

    @cached_property
    def last_at(self) -> dict[str, int]:
        """The entry that the Ledger recorded last at each locator, of those that it never recorded there before."""
        return {locator: number for number, locator, _ in recorded_rows(self.git, self.index, self.head)}

    # -- the title of a text ---------------------------------------------------------------------------------------------

    def _told(self, reader: Callable[[bytes], T], blob: str, data: bytes, path: str | None = None) -> T | None:
        """What `reader` gives of `data`, the text `blob`; None where it fails on it, which each ask says (`leftout.again`):
        of the file at `path` of the tree being read, else of the commit that holds the text (ADR-40.2.5)."""
        with leftout.passing():
            if (reader, blob) in self._unread:
                raise leftout.again(self._unread[reader, blob])
            try:
                with leftout.refusing(path or self.registry.path, data, None if path is not None else partial(self._holder, blob)):
                    return reader(data)
            except leftout.Unread as exc:
                self._unread[reader, blob] = exc
                raise
        return None

    def _holder(self, blob: str) -> tuple[str, str]:
        """The path and the commit of a recorded text: the Ledger's own commit where no branch ever held it, as for a mint
        that was edited before its commit."""
        place = next((locator for records in self._whole._records.values() for locator, held in records if held == blob), "")
        return holder(self.git, blob, self.registry.path) or (self.registry.repo_path(place) if place else self.registry.path,
                                                              self.head.commit)

    def _shown(self, title: str) -> str:
        return title_line(entry_title(self.registry, title))

    def title(self, blob: str, read: Bytes | None = None, path: str | None = None) -> str:
        """The title of the document whose text is `blob`, on one line, an id of the registry before it left out; empty for
        one with none, that this clone does not hold, or that a reader fails on. `read` and `path`, for a file of the tree
        being read, in every question of a document: its bytes, and its place, where a failure is said (`_told`)."""
        self.read_titles([blob], self._texts if read is None else lambda blobs: {blob: read()},
                         {} if path is None else {blob: path})
        return self._read.get(blob, "")

    def read_titles(self, blobs: Iterable[str], texts: Callable[[list[str]], Mapping[str, bytes | None]] | None = None,
                    paths: Mapping[str, str] | None = None) -> None:
        """The title of each of `blobs` that no index holds, read with the others by `texts`, else as this clone holds
        them: what `title` then answers with no read of its own. `paths`: where those of the tree being read stand."""
        unread, paths = [], paths or {}
        for blob in dict.fromkeys(blobs):
            if (document_title, blob) in self._unread:
                self._told(document_title, blob, b"")
            elif blob not in self._read:
                kept = self.index.get(TITLES, {"blob": blob})
                if kept is None:
                    unread.append(blob)
                else:
                    self._read[blob] = self._shown(kept["title"])
        for start in range(0, len(unread), TEXTS_READ):
            for blob, data in (texts or self._texts)(unread[start:start + TEXTS_READ]).items():
                if data is not None and (title := self._told(document_title, blob, data, paths.get(blob))) is not None:
                    self.index.put(TITLES, {"blob": blob}, {"title": title})
                    self._read[blob] = self._shown(title)

    def reads(self, blob: str) -> bool:
        """Whether no reader fails on the title of the text `blob`."""
        self.read_titles([blob])
        return (document_title, blob) not in self._unread

    def standing(self, commit: str, files: Mapping[str, str]) -> dict[str, list[str]]:
        """`files`, path to the blob that `commit` holds there, each with its own version alone, or, where a reader fails on it,
        with the ones before it that read (`versions_before`), and left out where there is none."""
        self.read_titles(files.values())
        out = {path: [blob] if self.reads(blob) else list(versions_before(
            self.git, commit, path, lambda older, path=path: blobs_at(self.git, older, [path]).get(path),
            lambda _, blob: self.reads(blob))) for path, blob in files.items()}
        return {path: blobs for path, blobs in out.items() if blobs}

    def title_of_entry(self, number: int, blob: str) -> str:
        """The title of the entry's document, whose text is `blob`: the one it was given under last where this clone lacks
        that text, or no reader reads it."""
        return self.title(blob) or ("" if self.held(blob) and self.reads(blob) else next(iter(self._whole._given.get(number, ())), ""))

    def said(self, number: int, blob: str) -> str:
        """What a person can know the entry's recorded document `blob` by, said of the entry: its title, else its first
        line of text; empty where this clone lacks the text and the entry was given under no title."""
        if title := self.title_of_entry(number, blob):
            return f"was {literal(title)}"
        data = self.text(blob)
        if data is None:
            return ""
        read = self._told(parse, blob, data)
        if read is None:
            return ""
        lines = read.source
        line = next((title_line(line.text) for line in lines[front_matter_end(lines):] if line.text.strip()), "")
        if not line:
            return "was a page with no text"
        return f"began {literal(line if len(line) <= FIRST_LINE else line[:FIRST_LINE] + '…')}"

    def retitled(self, blob: str, was: str, read: Bytes | None = None, path: str | None = None) -> bool:
        """Whether the document `blob` is the text `was` under another title, a text that is not empty."""
        body = self.body(blob, read, path)
        return bool(body) and body == self.body(was)

    def body(self, blob: str, read: Bytes | None = None, path: str | None = None) -> str:
        """A digest of what the text says with its title left out; empty for a text that says nothing else, and for one that this
        clone does not hold."""
        if not blob:
            return ""
        if blob not in self._bodies and (kept := self.index.get(BODIES, {"blob": blob})) is not None:
            self._bodies[blob] = kept["body"]
        if blob not in self._bodies:
            data = read() if read is not None else self._texts([blob]).get(blob)
            said = self._told(body_text, blob, data, path) if data is not None else None
            if said is None:
                return ""
            self._bodies[blob] = hashlib.sha256(said.encode("utf-8", "surrogateescape")).hexdigest() if said else ""
            self.index.put(BODIES, {"blob": blob}, {"body": self._bodies[blob]})
        return self._bodies[blob]

    def held(self, blob: str) -> bool:
        """Whether this clone holds the text: a mint records one that no commit may ever hold."""
        return self._stored([blob]) == [blob]

    def text(self, blob: str) -> bytes | None:
        """The bytes of `blob`, None where this clone lacks it."""
        return self._texts([blob]).get(blob)

    def _texts(self, blobs: list[str]) -> dict[str, bytes]:
        """The bytes of those of `blobs` that this clone holds."""
        read = self.git.read_paths(self._stored(blobs))
        return {blob: data for blob, data in read.items() if data is not None}

    def _stored(self, blobs: list[str]) -> list[str]:
        """Those of `blobs` that this clone holds, once those that a partial clone left out are fetched."""
        unasked = [blob for blob in blobs if blob not in self._obtained]
        if unasked:
            obtained = self.git.recorded(unasked)
            self._obtained.update((blob, blob in obtained) for blob in unasked)
        return [blob for blob in blobs if self._obtained[blob]]

    def has_title(self, number: int, title: str) -> bool:
        """Whether `title` is one that the entry was given under, or the title of a text recorded for it."""
        return bool(title) and (title in self._whole._given.get(number, ()) or any(
            title == self.title(blob) for blob in dict.fromkeys(blob for _, blob in self._whole._records.get(number, ()))))

    # -- whose a document is ---------------------------------------------------------------------------------------------

    def _with_text(self, blob: str) -> frozenset[int]:
        return self._whole._by_text.get(blob, frozenset()) - self.elsewhere

    def _with_title(self, title: str) -> frozenset[int]:
        return self._whole._by_title.get(title, frozenset()) - self.elsewhere

    def holders(self, blob: str | None) -> frozenset[int]:
        """The entries that the text is recorded for, wherever their numbers were given."""
        return self._whole._by_text.get(blob, frozenset())

    def holds(self, number: int, blob: str | None) -> bool:
        """Whether the text is recorded for the entry, for another too or not, wherever the number was given."""
        return number in self.holders(blob)

    def knows(self, blob: str) -> bool:
        """Whether the text is recorded for an entry, one or more."""
        return bool(self._with_text(blob))

    def knows_title(self, title: str) -> bool:
        """Whether an entry was given under the title, or a text of that title is recorded for one."""
        return bool(self._with_title(title))

    def of_text(self, blob: str) -> int | None:
        """The one entry that the text is recorded for; None for none, or for two."""
        return _alone(self._with_text(blob))

    def owner(self, blob: str, read: Bytes | None = None, path: str | None = None) -> int | None:
        """The one entry whose document it is, by its text, else by its title; None where nothing says one."""
        if self.knows(blob):
            return self.of_text(blob)
        title = self.title(blob, read, path)
        return _alone(self._with_title(title)) if title else None

    def numbers_of(self, blob: str, read: Bytes | None = None, path: str | None = None) -> frozenset[int]:
        """Each entry whose document it may be, by its text or its title, wherever the number was given."""
        title = self.title(blob, read, path)
        return self.holders(blob) | (self._whole._by_title.get(title, frozenset()) if title else frozenset())

    def of_another(self, number: int, blob: str, read: Bytes | None = None, path: str | None = None) -> bool:
        """Whether the document is recorded for others, one or more, and not for entry `number`. The entry's own title is
        asked first: a document that keeps it needs no title of any other."""
        if self.knows(blob):
            return not self.holds(number, blob)
        title = self.title(blob, read, path)
        return bool(title) and not self.has_title(number, title) and self.knows_title(title)

    def untold(self, blob: str, read: Bytes | None = None, path: str | None = None) -> bool:
        """Whether nothing says whose the document is: its text is recorded for no entry, and it has no title."""
        return not self.knows(blob) and not self.title(blob, read, path)


def recorded_documents(git: Git, index: DerivedIndex, registry: Registry, head: LedgerHead) -> RecordedDocuments:
    """The record of `registry` at `head`, one for a request: what it computed ends with the request (ADR-29.2.2)."""
    return remembered(("recorded-documents", git.reader_key, registry, head.commit),
                      lambda: RecordedDocuments(git, index, registry, head))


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
    """`recorded_rows`, by number."""
    return _by_number(recorded_rows(git, index, head))


def recorded_rows(git: Git, index: DerivedIndex, head: LedgerHead) -> Iterable[Any]:
    """Every locator and blob the Ledger whose head is `head` recorded for each number, each once, in the order of the
    Ledger's commits. A commit that is no Ledger commit records nothing. The record kept for an earlier head on the
    same line of commits is continued, so each commit is read once."""
    key = {"registry": head.registry}
    kept = index.get(RECORDS, key)
    if kept is not None and kept["head"] == head.commit:
        return kept["rows"]
    commits, continued = ordered(git, head.registry, head.commit, kept["head"] if kept is not None else None)
    rows = {(number, locator, blob): None for number, locator, blob in (kept["rows"] if continued else ())}
    for start in range(0, len(commits), HEADS_READ):
        read = read_heads(git, commits[start:start + HEADS_READ])
        for commit in commits[start:start + HEADS_READ]:
            found = read[commit]
            if found is not None and found.registry == head.registry:
                rows.update(((row.number, row.locator, row.blob), None) for row in found.rows if row.locator)
    index.put(RECORDS, key, {"head": head.commit, "rows": [list(row) for row in rows]})
    return rows


def _by_number(rows: Iterable[Any]) -> dict[int, list[Record]]:
    out: dict[int, list[Record]] = {}
    for number, locator, blob in rows:
        out.setdefault(number, []).append((locator, blob))
    return out
