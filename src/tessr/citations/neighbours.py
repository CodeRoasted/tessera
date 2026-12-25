"""Where blame's commit can be another row's (ADR-6.2): a repair gives a row the bytes of its neighbour, and blame follows
bytes. The history of a file decides what its rows mean (`pending`), and blame is a short cut, kept where it cannot differ.

It can differ for a line only where both hold:

- a commit since the one blame names rewrote rows alike to it that cite the same Entry, two or more in one version: the
  neighbour is such a row;
- its Address was another section's, in a version of the Entry between the two. A commit that rewrites no such row hands
  each its meaning on, so what the Entry became later moves both answers alike.

A file is followed through each name it had (`Written.names`), on every side of a merge."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from ..foundation.gitio import Git
from ..foundation.wire import canonical_json
from ..registries.index import DerivedIndex
from .pending import WRITES

LOG = ("log", "--topo-order", "--full-history", "--diff-merges=combined", "--root", "--raw", "--no-renames", "--no-abbrev", "-r", "-z",
       "--format=%x01%H %P")
_LINE_END = re.compile(rb"\r\n|\n|\r")
Alike = tuple[str, str]
"""Rows that can be each other's neighbour: the digest of their shape, and what tells the Entry they cite."""


@dataclass(frozen=True)
class Write:
    """A version of a file: the commit that wrote it, the blobs its parents held, and its own, None for a file taken out."""

    commit: str
    before: tuple[str, ...]
    blob: str | None


@dataclass(frozen=True)
class Row:
    """A citation blame credits to the commit `credit`: its file, the shape of its line, its Address, and the files its Entry
    is known by."""

    path: str
    shape: str
    address: str
    credit: str
    files: frozenset[str]


def shape_of(line: bytes) -> str:
    return hashlib.sha256(WRITES.sub(b"\0", line)).hexdigest()[:16]


def shape_between(texts: Iterable[str]) -> str:
    """`shape_of` a line, given the texts between its Addresses."""
    return shape_of(b"X-1.1".join(text.encode("utf-8", "surrogateescape") for text in texts))


def _entry(address: str) -> str:
    """What tells the Entry of an Address in every spelling of its prefix and of its number."""
    return address.split(".", 1)[0].rsplit("-", 1)[-1].lstrip("0")


class Written:
    """Every version of every file that a commit reached from `tips` wrote: one `git log`. A merge wrote a file only where
    it differs from each parent's."""

    def __init__(self, git: Git, tips: tuple[str, ...]) -> None:
        self.parents: dict[str, list[str]] = {}
        self.files: dict[str, list[Write]] = {}
        self._out: dict[str, list[tuple[str, str]]] = {}
        self._behind: dict[str, set[str]] = {}
        self._bits: dict[str, int] = {}
        self._reach: dict[str, int] = {}
        commit = ""
        tokens = iter(git.check(*LOG, *tips).stdout.split(b"\0"))
        for token in tokens:
            token = token.lstrip(b"\n")
            if token.startswith(b"\x01"):
                commit, *parents = token[1:].decode("ascii").split()
                self.parents[commit] = parents
            elif token.startswith(b":"):
                count = len(token) - len(token.lstrip(b":"))
                fields, path = token[count:].decode("ascii").split(), next(tokens).decode("utf-8", "surrogateescape")
                *before, blob = (None if not oid.strip("0") else oid for oid in fields[count + 1:2 * count + 2])
                held = tuple(oid for oid in before if oid is not None)
                self.files.setdefault(path, []).append(Write(commit, held, blob))
                if blob is None:
                    self._out.setdefault(commit, []).extend((path, oid) for oid in held)

    def ask(self, commits: Iterable[str]) -> None:
        """Read what each of `commits` reaches, in one pass over the history."""
        self._bits = {commit: at for at, commit in enumerate(sorted(set(commits)))}
        reach = {commit: 1 << at for commit, at in self._bits.items()}
        for commit, parents in self.parents.items():
            for parent in parents if commit in reach else ():
                reach[parent] = reach.get(parent, 0) | reach[commit]
        self._reach = reach

    def behind(self, commit: str, at: str) -> bool:
        """Whether `at` reaches `commit`."""
        if at in self._bits:
            return bool(self._reach.get(commit, 0) >> self._bits[at] & 1)
        if at not in self._behind:
            found, pending = {at}, [at]
            while pending:
                for parent in self.parents.get(pending.pop(), ()):
                    if parent not in found:
                        found.add(parent)
                        pending.append(parent)
            self._behind[at] = found
        return commit in self._behind[at]

    def since(self, path: str, credits: Iterable[str]) -> list[Write]:
        """The writes of `path` by each commit that one of `credits` does not reach."""
        return [write for write in self.files.get(path, ())
                if any(not self.behind(write.commit, credit) for credit in credits)]

    def names(self, paths: Iterable[str], credits: Iterable[str]) -> set[str]:
        """`paths`, and the names their files had since `credits`: where a commit adds one, the file it takes out with the
        same bytes, or else each file it takes out."""
        found = set(paths)
        pending = list(found)
        while pending:
            for write in self.since(pending.pop(), credits):
                if write.before or write.blob is None:
                    continue
                out = self._out.get(write.commit, ())
                former = {path for path, blob in out if blob == write.blob} or {path for path, _ in out}
                pending += former - found
                found |= former
        return found


class Neighbours:
    """Which of the lines blame credits can be another row's, under one or more `tips`. `sections(row, blobs, commits)` gives
    what each Address of the row's Entry held, by title and by body, in each version `blobs`, by its file, in the form each
    of `commits` declares; `declares`, the file whose writes can change that form, and `reformed(address, commits)` whether
    `commits` declare the Entry of `address` in several."""

    def __init__(self, git: Git, index: DerivedIndex, tips: tuple[str, ...], declares: str, shallow: str,
                 reformed: Callable[[str, set[str]], bool],
                 sections: Callable[[Row, set[tuple[str, str]], set[str]], Iterable[list[tuple[str, tuple[Any, ...]]]]]) -> None:
        self.git, self.index, self.tips, self.declares, self.shallow = git, index, tips, declares, shallow
        self.reformed, self.sections = reformed, sections
        self._written: Written | None = None
        self._rows: dict[str, dict[Alike, tuple[str, ...]]] = {}
        self._forms: dict[str, list[str]] = {}
        self._answers: dict[Row, bool] = {}

    @property
    def written(self) -> Written:
        if self._written is None:
            self._written = Written(self.git, self.tips)
        return self._written

    def among(self, cited: list[tuple[str, int, str, str, frozenset[str]]], blobs: dict[str, str],
              texts: Callable[[list[str]], dict[str, bytes | None]], reader: Any) -> set[tuple[str, int]]:
        """The lines, by path and number, among `cited`, each its path, line, Address, credit and Entry's files, `blobs` the
        citing files' and `reader` what else decides the answer: kept in the Derived index for the same commit."""
        cited = sorted(set(cited), key=lambda one: (*one[:4], sorted(one[4])))
        said = [(*one[:4], blobs[one[0]], *sorted(one[4])) for one in cited]
        key = {"tips": list(self.tips), "shallow": self.shallow,
               "cited": hashlib.sha256(canonical_json([said, reader])).hexdigest()}
        held = self.index.get("neighbours", key)
        if held is None:
            held = self._among(cited, texts)
            self.index.put("neighbours", key, held)
        return {cited[at][:2] for at in held}

    def _among(self, cited: list[tuple[str, int, str, str, frozenset[str]]],
               texts: Callable[[list[str]], dict[str, bytes | None]]) -> list[int]:
        """The places of those lines in `cited`. A citing file is read only for the lines whose Entry was written since."""
        written = self.written
        written.ask(credit for _, _, _, credit, _ in cited)
        moved: dict[tuple[str, frozenset[str], str], bool] = {}
        asked = []
        for at, (path, _, address, credit, files) in enumerate(cited):
            slot = (credit, files, address.split("-", 1)[0])
            if slot not in moved:
                moved[slot] = any(written.since(name, [credit]) for name in [*files, *self._declaring(address)])
            if moved[slot]:
                asked.append(at)
        credits: dict[str, set[str]] = {}
        for at in asked:
            credits.setdefault(cited[at][0], set()).add(cited[at][3])
        writes = {path: [write for name in written.names([path], since) for write in written.since(name, since)]
                  for path, since in credits.items()}
        self._read_rows(write for found in writes.values() for write in found)
        rewritten = {path: rows for path, found in writes.items() if (rows := {
            alike for write in found for blob in (*write.before, write.blob) if blob is not None
            for alike in self._rows[blob] if self._rewrites(write, alike)})}
        lines = {path: _LINE_END.split(data or b"") for path, data in (texts(sorted(rewritten)) if rewritten else {}).items()}
        held = []
        for at in asked:
            path, line, address, credit, files = cited[at]
            if path in rewritten:
                shape = shape_of(lines[path][line - 1])
                if (shape, _entry(address)) in rewritten[path] and self.can_be(Row(path, shape, address, credit, files)):
                    held.append(at)
        return held

    def _declaring(self, address: str) -> list[str]:
        """The configuration file, where one of its versions declares the Registry of `address` in another form."""
        prefix = address.split("-", 1)[0]
        if prefix not in self._forms:
            commits = {write.commit for write in self.written.files.get(self.declares, ())}
            self._forms[prefix] = [self.declares] if self.reformed(address, commits) else []
        return self._forms[prefix]

    def can_be(self, row: Row) -> bool:
        """Whether the bytes of `row` can be another row's by now."""
        if row not in self._answers:
            self._answers[row] = self._shifted(row, (row.shape, _entry(row.address)))
        return self._answers[row]

    def _rewrites(self, write: Write, alike: Alike) -> bool:
        """Whether `write` changed the rows `alike`. A file added counts as one, for its rows under another name; so does a
        merge, which wrote none of its parents' versions."""
        if write.blob is None:
            return False
        rows = self._rows[write.blob].get(alike)
        return len(write.before) != 1 or rows != self._rows[write.before[0]].get(alike)

    def _shifted(self, row: Row, alike: Alike) -> bool:
        written = self.written
        writes = [write for name in written.names([row.path], [row.credit]) for write in written.since(name, [row.credit])]
        self._read_rows(writes)
        if not any(alike in self._rows[blob] for write in writes for blob in (*write.before, write.blob) if blob is not None):
            return False
        ends = {write.commit for write in writes if self._rewrites(write, alike)}

        def until(paths: Iterable[str]) -> list[tuple[str, Write]]:
            return [(path, write) for path in paths for write in written.since(path, [row.credit])
                    if any(written.behind(write.commit, end) for end in ends)]

        entry = until(written.names(row.files, [row.credit]))
        declaring = {write.commit for _, write in until(self._declaring(row.address))}
        if not entry and not declaring:
            return False
        versions = {(path, blob) for path, write in entry for blob in (*write.before, write.blob) if blob is not None}
        if not entry:
            versions = {(path, found[0]) for path in row.files
                        for found in self.git.read_objects([f"{row.credit}:{path}"]).values() if found is not None}
        stood: dict[Any, set[str]] = {}
        held = set()
        for version in self.sections(row, versions, {row.credit, *declaring}):
            for address, marks in version:
                for mark in marks:
                    stood.setdefault(mark, set()).add(address)
                    if address == row.address:
                        held.add(mark)
        return any(len(stood[mark]) > 1 for mark in held)

    def _read_rows(self, writes: Iterable[Write]) -> None:
        """For each version of a citing file, the rows alike it holds, two or more."""
        blobs = {blob for write in writes for blob in (*write.before, write.blob) if blob is not None} - self._rows.keys()
        for blob, found in self.git.read_objects(sorted(blobs)).items() if blobs else ():
            alike: dict[Alike, list[str]] = {}
            data, end = found[1].replace(b"\r", b"\n") if found is not None else b"", 0
            for token in WRITES.finditer(data):
                if token.start() < end:
                    continue
                start, end = data.rfind(b"\n", 0, token.start()) + 1, data.find(b"\n", token.end())
                end = len(data) if end < 0 else end
                line = data[start:end]
                cited = [address.decode("utf-8", "surrogateescape") for address in WRITES.findall(line)]
                for entry in {_entry(address) for address in cited}:
                    alike.setdefault((shape_of(line), entry), []).append(" ".join(cited))
            self._rows[blob] = {rows: tuple(held) for rows, held in alike.items() if len(held) > 1}
