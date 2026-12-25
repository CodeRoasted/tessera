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
from collections import Counter, deque
from dataclasses import dataclass, replace
from typing import Any, Callable, Iterable, Iterator

from ..foundation.gitio import Git
from ..foundation.wire import canonical_json
from ..registries.index import DerivedIndex
from .pending import BATCH, RENAMES, WRITES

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

    @property
    def blobs(self) -> tuple[str, ...]:
        return self.before if self.blob is None else (*self.before, self.blob)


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


def _entry_id(address: str) -> str:
    return address.split(".", 1)[0]


def _entry(address: str) -> str:
    """What tells the Entry of an Address in every spelling of its prefix and of its number."""
    return address.split(".", 1)[0].rsplit("-", 1)[-1].lstrip("0")


class Written:
    """Every version of every file that a commit reached from `tips` wrote: one `git log`. A merge wrote a file only where
    it differs from each parent's."""

    def __init__(self, git: Git, tips: tuple[str, ...]) -> None:
        self.git = git
        self.parents: dict[str, list[str]] = {}
        self._renames: dict[tuple[str, str], dict[str, str]] = {}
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

    def apart(self, paths: Iterable[str], commits: list[str]) -> bool:
        """Whether one of `paths` was written by a commit that some of `commits` reach and others do not."""
        return any(len({self.behind(write.commit, commit) for commit in commits}) > 1
                   for path in paths for write in self.files.get(path, ()))

    def since(self, path: str, credits: Iterable[str]) -> list[Write]:
        """The writes of `path` by each commit that one of `credits` does not reach."""
        return [write for write in self.files.get(path, ())
                if any(not self.behind(write.commit, credit) for credit in credits)]

    def renames(self, parent: str, commit: str) -> dict[str, str]:
        """The files that `commit` renames since `parent`, each by its new name; git is asked once, and only where some
        commit takes a file out."""
        if (parent, commit) not in self._renames:
            asked = commit in self._out or len(self.parents[commit]) > 1
            fields = self.git.check("diff-tree", *RENAMES, parent, commit).stdout.split(b"\0") if asked else []
            names = [name.decode("utf-8", "surrogateescape") for name in fields]
            self._renames[(parent, commit)] = {names[at + 2]: names[at + 1] for at in range(0, len(names) - 2, 3)}
        return self._renames[(parent, commit)]

    def names(self, paths: Iterable[str], credits: Iterable[str]) -> set[str]:
        """`paths`, and the names their files had since `credits`: where a commit adds one, the file it takes out with the
        same bytes, or else each file it takes out; where a side of a merge lacks one, those of the commit that added it."""
        found = set(paths)
        pending = list(found)
        while pending:
            name = pending.pop()
            for write in self.since(name, credits):
                if write.blob is None or write.before and len(write.before) == len(self.parents[write.commit]):
                    continue
                former = set()
                for added in [one for one in self.files[name] if not one.before] if write.before else [write]:
                    out = self._out.get(added.commit, ())
                    former |= {path for path, blob in out if blob == added.blob} or {path for path, _ in out}
                pending += former - found
                found |= former
        return found


Held = tuple[str, str]
"""What a commit holds of a file: the version, by the commit that gave it, and its blob."""


class Graph:
    """The versions of one file under the tips of `written`: what each commit holds of it (`at`), and the versions before each
    (`before`), one for each side of a merge that holds the file. A merge is a version where it wrote the file, or where two
    of its sides gave it the same bytes by two versions: these can mean two things, and no side is preferred."""

    def __init__(self, git: Git, written: Written, path: str, graph: Callable[[str], Graph]) -> None:
        """`graph`: the versions of a file by its path, those of another name of this one included."""
        self.written, self.path, self.graph = written, path, graph
        wrote = {write.commit: write.blob for write in written.files.get(path, ())}
        merged: dict[str, str | None] = {}
        self.at, self.before, unread = self._walked(written, wrote, merged)
        if unread:
            read = git.object_ids([f"{commit}:{path}" for commit in unread])
            merged = {commit: found[0] if (found := read[f"{commit}:{path}"]) is not None and found[1] == "blob" else None
                      for commit in unread}
            self.at, self.before, _ = self._walked(written, wrote, merged)

    @staticmethod
    def _walked(written: Written, wrote: dict[str, str | None], merged: dict[str, str | None]
                ) -> tuple[dict[str, Held | None], dict[str, tuple[str, ...]], list[str]]:
        """Every commit read from the oldest. The last of the three: the merges whose blob is not known, whose sides hold
        two, and which `merged` lacks."""
        at: dict[str, Held | None] = {}
        before: dict[str, tuple[str, ...]] = {}
        unread: list[str] = []
        for commit in reversed(written.parents):
            sides = [at.get(parent) for parent in written.parents[commit]]
            versions = tuple(dict.fromkeys(side[0] for side in sides if side is not None))
            if commit in wrote:
                blob = wrote[commit]
                at[commit] = None if blob is None else (commit, blob)
                before[commit] = versions
            elif len(set(sides)) == 1:
                at[commit] = sides[0]
            elif sides:
                blobs = {side[1] if side is not None else None for side in sides}
                if len(blobs) == 1 and "" not in blobs:
                    blob = blobs.pop()
                elif commit in merged:
                    blob = merged[commit]
                else:
                    unread.append(commit)
                    blob = ""
                same = tuple(dict.fromkeys(side[0] for side in sides if side is not None and side[1] == blob))
                if len(same) > 1:
                    before[commit] = same
                at[commit] = None if blob is None else (same[0] if len(same) == 1 else commit, blob)
        return at, before, unread


    def renamed(self, commit: str) -> list[tuple[str, str]]:
        """Each parent of the version `commit` that lacks the file and holds it under another name, with that name."""
        parents = self.written.parents[commit]
        lacking = [parent for parent in parents if self.at.get(parent) is None]
        holders = [parent for parent in parents if parent not in lacking]
        return [(parent, name) for parent in lacking
                for name in [self.former(holders, parent) or self.written.renames(parent, commit).get(self.path)] if name is not None]

    def former(self, holders: Iterable[str], commit: str) -> str | None:
        """The last name that `commit` knows the file by, among those it had in the history of `holders`, commits that hold
        it."""
        pending = deque((self.path, held[0]) for holder in holders if (held := self.at.get(holder)) is not None)
        seen = set(pending)
        while pending:
            name, version = pending.popleft()
            graph = self if name == self.path else self.graph(name)
            if graph.at.get(commit) is not None:
                return name
            older = [(name, before) for before in graph.before.get(version, ())]
            older += [(old, held[0]) for parent, old in graph.renamed(version) if (held := self.graph(old).at.get(parent)) is not None]
            pending += [one for one in older if one not in seen]
            seen.update(older)
        return None


class Neighbours:
    """Which of the lines blame credits can be another row's, under one or more `tips`. `sections(row, blobs, commits)` gives
    what each Address of the row's Entry held, by title and by body, in each version `blobs`, by its file, in the form each
    of `commits` declares; `texts`, the bytes of blobs; `declares`, the file whose writes can change that form, and `reformed(address, commits)` whether
    `commits` declare the Entry of `address` in several."""

    def __init__(self, git: Git, index: DerivedIndex, tips: tuple[str, ...], declares: str, shallow: str,
                 texts: Callable[[list[str]], dict[str, bytes]], reformed: Callable[[str, set[str]], bool],
                 sections: Callable[[Row, set[tuple[str, str]], set[str]], Iterable[list[tuple[str, tuple[Any, ...]]]]]) -> None:
        self.git, self.index, self.tips, self.declares, self.shallow = git, index, tips, declares, shallow
        self.texts, self.reformed, self.sections = texts, reformed, sections
        self._written: Written | None = None
        self._rows: dict[str, dict[Alike, str]] = {}
        self._kept: dict[str, Any] | None = None
        self._ends: dict[tuple[str, Alike, str], frozenset[str]] = {}
        self._moved: dict[tuple[Row, frozenset[str]], frozenset[str]] = {}
        self._forms: dict[str, list[str]] = {}
        self._graphs: dict[str, Graph] = {}
        self._answers: dict[Row, bool] = {}

    def graph(self, path: str) -> Graph:
        if path not in self._graphs:
            self._graphs[path] = Graph(self.git, self.written, path, self.graph)
        return self._graphs[path]

    @property
    def written(self) -> Written:
        if self._written is None:
            self._written = Written(self.git, self.tips)
        return self._written

    def among(self, cited: list[tuple[str, int, str, str, frozenset[str]]], blobs: dict[str, str], former: dict[str, str],
              texts: Callable[[list[str]], dict[str, bytes | None]], reader: Any) -> set[tuple[str, int]]:
        """The lines, by path and number, among `cited`, each its path, line, Address, credit and Entry's files, `blobs` the
        citing files', `former` the name a commit knows a file by that the judged tree renames, and `reader` what else decides
        the answer: kept in the Derived index for the same commit."""
        cited = sorted(set(cited), key=lambda one: (*one[:4], sorted(one[4])))
        said = [(*one[:4], blobs[one[0]], *sorted(one[4])) for one in cited]
        key = {"tips": list(self.tips), "shallow": self.shallow,
               "cited": hashlib.sha256(canonical_json([said, sorted(former.items()), reader])).hexdigest()}
        held = self.index.get("neighbours", key)
        if held is None:
            held = self._among(cited, former, texts)
            self.index.put("neighbours", key, held)
        return {cited[at][:2] for at in held}

    def _among(self, cited: list[tuple[str, int, str, str, frozenset[str]]], former: dict[str, str],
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
        writes = {path: {name: written.since(name, since) for name in written.names([former.get(path, path)], since)}
                  for path, since in credits.items()}
        self._read_rows({name: list({id(write): write for by_name in writes.values() for write in by_name.get(name, ())}.values())
                         for name in sorted({name for by_name in writes.values() for name in by_name})})
        rewritten = {path: rows for path, by_name in writes.items() if (rows := {
            alike for found in by_name.values() for write in found for blob in write.blobs
            for alike in self._rows[blob] if self._rewrites(write, alike)})}
        lines = {path: _LINE_END.split(data or b"") for path, data in (texts(sorted(rewritten)) if rewritten else {}).items()}
        held = []
        for at in asked:
            path, line, address, credit, files = cited[at]
            if path in rewritten:
                shape = shape_of(lines[path][line - 1])
                if (shape, _entry(address)) in rewritten[path] and self.can_be(
                        Row(former.get(path, path), shape, address, credit, files)):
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

    def _ends_of(self, path: str, alike: Alike, credit: str) -> frozenset[str]:
        """The commits since `credit` that rewrote the rows `alike` of `path`; none where no version holds two."""
        slot = (path, alike, credit)
        if slot not in self._ends:
            writes = {name: self.written.since(name, [credit]) for name in self.written.names([path], [credit])}
            self._read_rows(writes)
            every = [write for found in writes.values() for write in found]
            held = any(alike in self._rows[blob] for write in every for blob in write.blobs)
            self._ends[slot] = frozenset(write.commit for write in every if self._rewrites(write, alike)) if held else frozenset()
        return self._ends[slot]

    def _shifted(self, row: Row, alike: Alike) -> bool:
        ends = self._ends_of(row.path, alike, row.credit)
        return bool(ends) and row.address in self._others(replace(row, path="", shape="", address=_entry_id(row.address)), ends)

    def _others(self, row: Row, ends: frozenset[str]) -> frozenset[str]:
        """The Addresses of the Entry `row.address` that were another section's in a version between `row.credit` and one of
        `ends`."""
        if (row, ends) in self._moved:
            return self._moved[(row, ends)]
        written = self.written

        def until(paths: Iterable[str]) -> list[tuple[str, Write]]:
            return [(path, write) for path in paths for write in written.since(path, [row.credit])
                    if any(written.behind(write.commit, end) for end in ends)]

        entry = until(written.names(row.files, [row.credit]))
        declaring = {write.commit for _, write in until(self._declaring(row.address))}
        versions = {(path, blob) for path, write in entry for blob in write.blobs}
        if declaring and not entry:
            versions = {(path, found[0]) for path in row.files
                        for found in self.git.read_objects([f"{row.credit}:{path}"]).values() if found is not None}
        stood: dict[Any, set[str]] = {}
        for version in self.sections(row, versions, {row.credit, *declaring}) if versions else ():
            for address, marks in version:
                for mark in marks:
                    stood.setdefault(mark, set()).add(address)
        found = frozenset(address for addresses in stood.values() if len(addresses) > 1 for address in addresses)
        self._moved[(row, ends)] = found
        return found

    def _read_rows(self, writes: dict[str, list[Write]]) -> None:
        """For each version of a citing file, by its path, the rows alike it holds, two or more, each by a digest of their
        Addresses: kept in the Derived index by blob, so that no version is read twice."""
        if self._kept is None:
            self._kept = self.index.get("alike", {}) or {}
        found: dict[str, dict[Alike, str]] = {}
        for path, held in writes.items():
            wanted = [blob for blob in dict.fromkeys(blob for write in held for blob in write.blobs) if blob not in self._rows]
            for blob in wanted:
                if blob in self._kept:
                    self._rows[blob] = {(shape, entry): rows for shape, entry, rows in self._kept[blob]}
            wanted = [blob for blob in wanted if blob not in self._rows]
            pieces: dict[bytes, tuple[tuple[Alike, str], ...]] = {}
            for at in range(0, len(wanted), BATCH):
                for blob, data in self.texts(wanted[at:at + BATCH]).items():
                    found[blob] = self._rows[blob] = _alike(data, pieces)
        if found:
            self._kept = {**self._kept, **{blob: [[*alike, rows] for alike, rows in sorted(held.items())]
                                           for blob, held in found.items()}}
            self.index.put("alike", {}, self._kept)


def _alike(data: bytes, pieces: dict[bytes, tuple[tuple[Alike, str], ...]]) -> dict[Alike, str]:
    """The rows alike of a text. `pieces`: the rows of each part of it between two blank lines, kept from one version to the
    next, which hold nearly all of their parts in common."""
    parts = data.replace(b"\r", b"\n").split(b"\n\n")
    for part in parts:
        if part not in pieces:
            pieces[part] = tuple(_rows_in(part)) if WRITES.search(part) else ()
    rows = [row for held in map(pieces.__getitem__, parts) if held for row in held]
    counts = Counter(alike for alike, _ in rows)
    several: dict[Alike, list[str]] = {alike: [] for alike, count in counts.items() if count > 1}
    for alike, cited in rows if several else ():
        if alike in several:
            several[alike].append(cited)
    return {alike: hashlib.sha256("\n".join(held).encode("utf-8", "surrogateescape")).hexdigest()[:16]
            for alike, held in several.items()}


def _rows_in(text: bytes) -> Iterator[tuple[Alike, str]]:
    for line in text.split(b"\n"):
        cited = [address.decode("utf-8", "surrogateescape") for address in WRITES.findall(line)]
        for entry in sorted({_entry(address) for address in cited}):
            yield (shape_of(line), entry), " ".join(cited)
