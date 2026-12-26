"""What a registry held in its baseline's tree (ADR-21.2, *What is old under `"new"`*): the texts that pass while they
are unchanged, and the one document there that each old Entry was.

- **The documents** (`Held`) are read where B's configuration places the registry: every markdown file of its storage,
  an Entry's or not, or every row of its file. One that B's configuration left out, under an `exclude` pattern or off a
  `"named"` template, is compared with as well, and is no Entry's document. A locator is relative to that storage, so a
  storage moved since B hides none.
- **Unchanged** (`Held.unchanged`) compares whole texts, apart from line endings and what is blank at their end. It
  reads no Ledger.
- **An Entry's document** (`Held.document`) is the one that alone states its number; else the one its own records give,
  the oldest first, each by its text, then by its place.
- **The records** (`recorded`) are the rows of every commit of the Ledger, a join's every parent followed, ordered by
  the longest path from a commit with no parent, then by commit id, so no parent order and no date changes them."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ..config.config import CANDIDATE_SUFFIX, ROOT, Registry
from ..config.template import NUMBERED
from ..documents.forms import form_key, outline
from ..documents.markdown import canonical_body
from ..documents.rows import TABLE
from ..documents.shapes import Sizes, measure, row_sizes
from ..foundation.errors import TesseraError
from ..foundation import leftout
from ..foundation.gitio import Git, kept_property, recorded_parents
from ..registries.entries import shallow_error
from ..registries.index import DerivedIndex
from ..registries.ledger import LedgerHead, former_of, ledger_ref, read_heads
from ..registries.trees import Tree, shallow_commits

SIZES = "sizes"
"""The derived index's record of an entry's sizes (`shapes.Sizes`), by the blob of its document, or by the bytes of a
heading row, and the form that reads it."""
TEXTS = "baseline-texts"
"""The derived index's record of what each file of a storage in one commit compares by (`Text`)."""
EVERY_TEXT = "baseline-every-text"
"""The derived index's record of what every file of one commit compares by (`every_text`)."""
RECORDS = "ledger-records"
"""The derived index's record of every row a Ledger recorded, by number, oldest first, up to the head it names."""
FILES_READ = 256
"""How many files of a commit are held in memory at once while every one is read."""
HEADS_READ = 64
"""How many commits of a Ledger are held in memory at once while its records are read."""

Record = tuple[str, str]
"""What a Ledger commit records of one Entry: its locator and its blob."""


@dataclass(frozen=True)
class Text:
    """What a whole text is compared by: `unchanged`, the digest that line endings and what is blank at its end leave
    alone; `blobs`, its blob id as it stands, with LF line endings and with CR LF ones."""

    unchanged: str
    blobs: tuple[str, ...]

    @staticmethod
    def of(git: Git, data: bytes) -> "Text":
        lines = canonical_body(data)
        return Text(unchanged(data), tuple(git.object_oid("blob", form)
                                           for form in (data, lines, lines.replace(b"\n", b"\r\n"))))


def unchanged(data: bytes) -> str:
    return hashlib.sha256(canonical_body(data).rstrip(b" \t\n")).hexdigest()


def every_text(git: Git, index: DerivedIndex, tree: Tree) -> frozenset[str]:
    """What each regular file of `tree`, a commit's, compares by (`unchanged`), at any path, whether a registry or the
    citation scope reads it or not. Every file is read once per commit, and only the answer is kept."""
    key = {"commit": tree.commit}
    found = index.get(EVERY_TEXT, key, frozenset)
    if found is None:
        blobs = sorted(set(tree.files(ROOT).values()))
        found = frozenset(unchanged(held[2]) for start in range(0, len(blobs), FILES_READ)
                          for held in git.objects(blobs[start:start + FILES_READ]))
        index.put(EVERY_TEXT, key, sorted(found), found)
    return found


class Held:
    """The documents `registry`, placed and read as B's configuration declares it, held in `tree`, B's, each named by
    its locator, in path or row order. `judging` is the registry as the judged tree's shape reads it."""

    def __init__(self, git: Git, index: DerivedIndex, judging: Registry, registry: Registry, head: LedgerHead | None,
                 tree: Tree):
        if head is not None:
            registry = registry.reading(former_of(registry.prefix, head.prefixes, registry.inert))
        self.git, self.index, self.judging, self.registry, self.head, self.tree = (git, index, judging, registry, head,
                                                                                   tree)

    @kept_property
    def stood(self) -> dict[str, str]:
        """The blob of each markdown file under a directory registry's storage path, by locator, one its configuration
        leaves out there included: what a text is compared with, and never what an Entry was (`files`)."""
        registry = self.registry
        if registry.is_file:
            return {}
        paths = sorted((path for path in self.tree.files(registry.path) if path.endswith(CANDIDATE_SUFFIX)
                        and registry.contains(path)), key=lambda path: path.encode("utf-8", "surrogateescape"))
        return {registry.locator(path): blob for path, blob in self.tree.blobs(paths).items()}

    @kept_property
    def files(self) -> dict[str, str]:
        """Those of `stood` that the registry's configuration reads: the documents an Entry can have been."""
        registry = self.registry
        return {locator: blob for locator, blob in self.stood.items()
                if registry.holds(path := registry.repo_path(locator)) or registry.follows(path)}

    @kept_property
    def rows(self) -> list[tuple[str, int | None, bytes]]:
        """Each row of a file registry's file, one repeating another's key included: its locator, the number it
        states and its bytes."""
        registry = self.registry
        if not registry.is_file or registry.path not in self.tree.files(registry.path):
            return []
        data = self.tree.read(registry.path)
        with leftout.of(self.tree):
            table = self.index.rows(data, registry)
        return [(row.locator, row.number, data[row.start:row.end])
                for row in sorted((*table.rows, *table.duplicates), key=lambda row: row.start)]

    @kept_property
    def stated(self) -> dict[int, str]:
        """The locator of the one document that states each number, in its file name or its row; a number two state
        names none."""
        registry = self.registry
        found: dict[int, list[str]] = {}
        for locator, number, _ in self.rows:
            if number is not None:
                found.setdefault(number, []).append(locator)
        for locator in self.files:
            if registry.is_candidate(registry.repo_path(locator)):
                named = registry.template.parse(locator)
                if named.kind == NUMBERED:
                    found.setdefault(named.number, []).append(locator)
        return {number: locators[0] for number, locators in found.items() if len(locators) == 1}

    @kept_property
    def texts(self) -> list[tuple[str, Text]]:
        """Each document's locator and `Text`; the files' read once per commit and storage, and kept."""
        if self.registry.is_file:
            return [(locator, Text.of(self.git, piece)) for locator, _, piece in self.rows]
        key = {"commit": self.tree.commit, "storage": self.registry.path}
        kept = self.index.get(TEXTS, key) or {}
        missing = {locator: self.registry.repo_path(locator) for locator in self.stood if locator not in kept}
        if missing:
            read = self.tree.read_many(sorted(missing.values()))
            texts = {locator: Text.of(self.git, read[path]) for locator, path in missing.items()}
            kept = {**kept, **{locator: [text.unchanged, *text.blobs] for locator, text in texts.items()}}
            self.index.put(TEXTS, key, kept)
        return [(locator, Text(kept[locator][0], tuple(kept[locator][1:]))) for locator in self.stood]

    @kept_property
    def _unchanged(self) -> frozenset[str]:
        return frozenset(text.unchanged for _, text in self.texts)

    @kept_property
    def _by_blob(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for locator, text in self.texts:
            if locator not in self._places:
                continue
            for blob in dict.fromkeys(text.blobs):
                found.setdefault(blob, []).append(locator)
        return found

    @kept_property
    def _places(self) -> frozenset[str]:
        return frozenset((*self.files, *(locator for locator, _, _ in self.rows)))

    @kept_property
    def blobs(self) -> frozenset[str]:
        """The blobs of the files as they stand: equal ones are unchanged, and no text is read to say so."""
        return frozenset(self.files.values())

    def unchanged(self, piece: bytes) -> bool:
        """Whether a document or a row holds, whole, the text of one of these."""
        return unchanged(piece) in self._unchanged

    def document(self, number: int | None, records: Iterable[Record]) -> str | None:
        """The locator of the document an Entry was here: the one that alone states `number`, else the first that one
        of its `records` gives, in their order; None when it was none. Postcondition: a record added after `records`
        never changes a document found."""
        if number in self.stated:
            return self.stated[number]
        for locator, blob in records:
            same = self._by_blob.get(blob, ())
            if same:
                return locator if locator in same else same[0]
            if locator in self._places:
                return locator
        return None

    def adopted(self, number: int | None, place: str) -> str | None:
        """The locator of the document a drafted adoption was here, as its grant would find it: the one that alone states
        the `number` it states, else the one at its `place`, the text it would record being asked before (`unchanged`)."""
        if number in self.stated:
            return self.stated[number]
        return place if place in self._places else None

    def sizes(self, locators: Iterable[str]) -> dict[str, Sizes]:
        """The sizes of the documents at `locators`, less those that could not be read, read through the judging registry's form, so a section is followed
        as the judged tree reads it. A document's are kept by its blob, so a blob measured once is never read again."""
        wanted, form = set(locators), self.judging.form
        if self.registry.is_file:
            table = self.registry.rows.on == TABLE
            return {locator: size for locator, _, piece in reversed(self.rows) if locator in wanted
                    if (size := row_sizes(piece) if table else self._measured(
                        {"bytes": hashlib.sha256(piece).hexdigest(), "form": form_key(form, self.judging.slugs, True)},
                        piece, True, self.registry.path)) is not None}
        keys = {locator: {"blob": self.files[locator], "form": form_key(form, self.judging.slugs)}
                for locator in sorted(wanted)}
        out = {locator: found for locator, key in keys.items()
               if (found := self.index.get(SIZES, key, Sizes.from_json)) is not None}
        paths = {locator: self.registry.repo_path(locator) for locator in keys if locator not in out}
        read = self.tree.read_many(sorted(paths.values()))
        return {**out, **{locator: size for locator, path in paths.items()
                          if (size := self._measured(keys[locator], read[path], False, path)) is not None}}

    def _measured(self, key: dict[str, str], data: bytes, row: bool, path: str) -> Sizes | None:
        """The sizes of `data`, of the file at `path`; None where it was not read (`leftout.reading`)."""
        found = self.index.get(SIZES, key, Sizes.from_json)
        if found is None:
            with leftout.of(self.tree), leftout.reading(path, data):
                found = measure(outline(data, self.judging.form, row=row))
                self.index.put(SIZES, key, found.to_json(), found)
        return found

    def records(self) -> dict[int, list[Record]]:
        """What the Ledger recorded of each Entry, the oldest first; nothing where no Ledger is, or where one is
        projected from the files alone (ADR-8.2)."""
        return recorded(self.git, self.index, self.head) if self.head is not None and not self.head.projected else {}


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
    hidden: set[str] = set()
    line = [head.commit]
    while line[-1] != kept:
        parents.update(_parents(git, head, line[-1:], hidden))
        above = parents[line[-1]]
        if len(above) != 1:
            break
        line.append(above[0])
    if line[-1] == kept:
        return line[-2::-1], True
    asked = [parent for parent in dict.fromkeys(parents[line[-1]])]
    while asked:
        parents.update(_parents(git, head, asked, hidden))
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


def _parents(git: Git, head: LedgerHead, commits: list[str], hidden: set[str]
             ) -> dict[str, tuple[str, ...]]:
    """The parents of each of `commits`, read from its object; `hidden` gains those that the clone's shallow boundary
    hides. Refused when one of `commits` is hidden: an order drawn from a part of the Ledger could give another document."""
    if not hidden.isdisjoint(commits):
        raise TesseraError(shallow_error(ledger_ref(head.registry), f"what the Ledger of {head.registry} recorded", "shallow"))
    boundary = shallow_commits(git)
    out = {}
    for commit, found in zip(commits, git.objects([f"{commit}^{{commit}}" for commit in commits])):
        out[commit] = tuple(recorded_parents(found))
        if commit in boundary:
            hidden.update(out[commit])
    return out
