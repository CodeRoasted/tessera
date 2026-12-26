"""Where blame's commit can be another row's (ADR-6.2): a repair gives a row the bytes of its neighbour, and blame follows
bytes. The history of a file decides what its rows mean (`pending`), and blame is a short cut, kept where it cannot differ.

It can differ for a line only where both hold:

- a commit rewrote rows alike to it that cite the same Entry: one that the commit blame names does not reach, where the
  neighbour is such a row, or, on the other side of a merge, the same bytes written for another section; or that commit
  itself, where it found such rows there (`Neighbours._remade`): the row can be one of these, repaired, moved or ended by
  another mark, or asked about;
- its Address held another title, or no section, in a version of the Entry that one of the two commits reaches and the
  other does not, or, where the commit that blame names found such rows, in any that it reaches. A commit that rewrites no
  such row hands each its meaning on, so what the Entry became later moves both answers alike.

A merge that wrote the line itself read it against its parents: it stands there for what all of them reach.

A file is followed through each name it had (`Written.names`), on every side of a merge."""

from __future__ import annotations

import hashlib
import re
from collections import deque
from dataclasses import dataclass, replace
from typing import Any, Callable, Collection, Iterable

from ..foundation import leftout
from ..foundation.gitio import Git
from ..foundation.wire import canonical_json
from ..registries.index import DerivedIndex
from ..registries.trees import under
from .pending import ENDS, RENAMES, WRITES

LOG = ("log", "--topo-order", "--full-history", "--diff-merges=separate", "--ignore-submodules=none", "--root", "--raw",
       "--no-renames", "--no-abbrev", "-r", "-z", "--format=%x01%H %T %P")
"""Every commit, its tree and its parents, and what it changed from each parent whose tree is another."""
PAIRS = 2
"""How many changes of a file are read from git at once: the versions of the largest are held twice, as read and cut."""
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
    return hashlib.sha256(WRITES.sub(b"\0", line).rstrip(ENDS)).hexdigest()[:16]


def shape_between(texts: Iterable[str]) -> str:
    """`shape_of` a line, given the texts between its Addresses."""
    return shape_of(b"X-1.1".join(text.encode("utf-8", "surrogateescape") for text in texts))


def _entry_id(address: str) -> str:
    return address.split(".", 1)[0]


def _entry(address: str) -> str:
    """What tells the Entry of an Address in every spelling of its prefix and of its number."""
    return address.split(".", 1)[0].rsplit("-", 1)[-1].lstrip("0")


Step = list[str]
"""What a commit changed of one file, as `identity.PathLog` holds it: path, status, both modes and both blobs."""


class Written:
    """Every version of every file that a commit reached from `tips` wrote: one `git log`. A merge wrote a file only where
    it differs from each parent's (`files`); what it holds of one that differs from some parent's is in `held`."""

    def __init__(self, git: Git, tips: tuple[str, ...]) -> None:
        self.git, self.tips = git, tips
        self.parents: dict[str, list[str]] = {}
        self._trees: dict[str, str] = {}
        self._renames: dict[tuple[str, str], dict[str, str]] = {}
        self.files: dict[str, list[Write]] = {}
        self.held: dict[str, dict[str, str | None]] = {}
        self._out: dict[str, list[tuple[str, str]]] = {}
        self._without: set[tuple[str, str]] = set()
        """Each parent and commit between which a file is taken out."""
        self._wrote: dict[tuple[str, str], Write] = {}
        """The version of a file that a commit wrote, by both."""
        self._every: dict[str, set[str]] = {}
        self._joined: dict[str, list[str]] = {}
        """The merges that hold a file and one of whose sides does not, by the file's name."""
        self._first: dict[str, list[Step]] = {}
        self._under: dict[tuple[str, ...], dict[str, list[Step]]] = {}
        for commit, changes in self._listed(tips):
            if changes:
                self._keep(commit, changes)
        self.bits = {commit: 1 << at for at, commit in enumerate(reversed(self.parents))}
        self.reached: dict[str, int] = {}
        """The commits each commit reaches, itself included: one bit of `bits` for each."""
        for commit, bit in self.bits.items():
            for parent in self.parents[commit]:
                bit |= self.reached.get(parent, 0)
            self.reached[commit] = bit

    def _listed(self, tips: tuple[str, ...]) -> list[tuple[str, dict[str, list[Step]]]]:
        """Each commit, newest first, with what it changed from each parent, from no parent for a root."""
        trees = self._trees
        changes: dict[str, list[list[Step]]] = {}
        commit, steps = "", []
        tokens = iter(self.git.check(*LOG, *tips).stdout.split(b"\0"))
        held: dict[str, str] = {}
        """Each word once: a path, a mode and a blob are named again by each commit that changes them."""
        for token in tokens:
            token = token.lstrip(b"\n")
            if token.startswith(b"\x01"):
                commit, tree, *parents = token[1:].decode("ascii").split()
                trees[commit], self.parents[commit], steps = tree, parents, []
            elif token.startswith(b":"):
                if not steps:
                    changes.setdefault(commit, []).append(steps)
                old_mode, new_mode, old, new, status = token[1:].decode("ascii").split()
                steps.append([held.setdefault(word, word) for word in (
                    next(tokens).decode("utf-8", "surrogateescape"), status, old_mode, new_mode, old, new)])
        return [(commit, {parent: steps for parent, steps in zip(
            [parent for parent in parents if trees.get(parent) != trees[commit]] or [""], changes.get(commit, ()))})
            for commit, parents in self.parents.items()]

    def _keep(self, commit: str, changes: dict[str, list[Step]]) -> None:
        parents = self.parents[commit] or [""]
        self._first[commit] = changes.get(parents[0], [])
        before: dict[str, list[str | None]] = {}
        for parent, steps in changes.items():
            for path, _, old_mode, new_mode, old, new in steps:
                blob = new if new_mode.startswith("100") else None
                before.setdefault(path, []).append(old if old_mode.startswith("100") else None)
                self.held.setdefault(path, {})[commit] = blob
                if blob is None:
                    self._without.add((parent, commit))
                elif len(parents) > 1 and not old_mode.startswith("100"):
                    self._joined.setdefault(path, []).append(commit)
        for path, blobs in before.items():
            blob, older = self.held[path][commit], tuple(blob for blob in blobs if blob is not None)
            if len(blobs) == len(parents) and (older or blob is not None):
                self._wrote[(path, commit)] = Write(commit, older, blob)
                self.files.setdefault(path, []).append(self._wrote[(path, commit)])
                if blob is None:
                    self._out.setdefault(commit, []).extend((path, oid) for oid in older)

    def chain(self, tip: str) -> tuple[str, ...]:
        """The first-parent chain of `tip`, newest first."""
        chain = [tip]
        while parents := self.parents.get(chain[-1]):
            chain.append(parents[0])
        return tuple(chain)

    def log(self, chain: Iterable[str], paths: tuple[str, ...]) -> list[list[Any]]:
        """What each commit of a first-parent `chain` changed under `paths`, those that changed nothing left out."""
        if paths not in self._under:
            found = {commit: [step for step in steps if any(under(step[0], path) for path in paths)]
                     for commit, steps in self._first.items()}
            self._under[paths] = {commit: steps for commit, steps in found.items() if steps}
        held = self._under[paths]
        return [[commit, held[commit]] for commit in chain if commit in held]

    def behind(self, commit: str, at: str) -> bool:
        """Whether `at` reaches `commit`."""
        return bool(self.reached.get(at, 0) & self.bits.get(commit, 0))

    def stands(self, credit: str) -> int:
        """What the author of a line credited to `credit` had read, in `reached`'s form: for a merge, what each parent holds."""
        parents = self.parents.get(credit, ())
        if len(parents) < 2:
            return self.reached.get(credit, 0)
        held = -1
        for parent in parents:
            held &= self.reached.get(parent, 0)
        return held

    def over(self, names: Iterable[str], commit: str) -> list[Write]:
        """The versions of the files `names` that `commit` wrote over an older one, of this name or of a file it takes out."""
        return [write for name in names if (write := self._wrote.get((name, commit))) is not None
                and (write.before or commit in self._out)]

    def every_name(self, path: str) -> set[str]:
        """`names` of `path` in the whole history."""
        if path not in self._every:
            self._every[path] = self.names([path], [commit for commit, parents in self.parents.items() if not parents])
        return self._every[path]

    def lived(self, path: str, commit: str) -> int:
        """The commits that `commit` reaches and that the author of some version of `path` before it, under any of its names,
        had not read."""
        writes = [write for name in self.every_name(path) for write in self.files.get(name, ())
                  if self.behind(write.commit, commit)]
        return self.reached.get(commit, 0) & ~self._read_by({write.commit for write in writes})

    def apart(self, paths: Iterable[str], commits: list[str]) -> bool:
        """Whether one of `paths` was written by a commit that some of `commits` reach and others do not."""
        return any(len({self.behind(write.commit, commit) for commit in commits}) > 1
                   for path in paths for write in self.files.get(path, ()))

    def since(self, path: str, credits: Iterable[str]) -> list[Write]:
        """The writes of `path` that the author of a line credited to one of `credits` had not read (`stands`)."""
        held = self._read_by(credits)
        return [write for write in self.files.get(path, ()) if not self.bits[write.commit] & held]

    def _read_by(self, credits: Iterable[str]) -> int:
        held = -1
        for credit in credits:
            held &= self.stands(credit)
        return held

    def renamed(self, path: str, parent: str, commit: str) -> str | None:
        """The name in `parent` of the file `path` that `commit` renames, None where it renames none so; only a commit that
        takes a file out is asked about. One git process for every commit that wrote the file under one of its names: whoever
        writes a branch chooses how many times a file goes and comes back."""
        if (parent, commit) not in self._without:
            return None
        if (parent, commit) not in self._renames:
            asked = {(before, wrote) for name in self.every_name(path) for wrote in self.held.get(name, ())
                     for before in self.parents[wrote]}
            self._read_renames(({(parent, commit)} | asked & self._without) - self._renames.keys())
        return self._renames[(parent, commit)].get(path)

    def _read_renames(self, pairs: Iterable[tuple[str, str]]) -> None:
        """What each commit of `pairs` renames since its parent, by the two trees, each file by its new name."""
        trees = {pair: f"{self._trees[pair[0]]} {self._trees[pair[1]]}" for pair in pairs}
        found: dict[str, dict[str, str]] = {asked: {} for asked in trees.values()}
        fields = iter(self.git.check("diff-tree", "--stdin", *RENAMES, input_bytes="".join(
            f"{asked}\n" for asked in sorted(found)).encode("ascii")).stdout.split(b"\0"))
        asked = ""
        for field_read in fields:
            # The trees asked about end by a line feed, before a record: its status, then two names, whole.
            *before, status = field_read.split(b"\n")
            asked = before[-1].decode("ascii") if before else asked
            if status:
                former, name = (next(fields).decode("utf-8", "surrogateescape") for _ in range(2))
                found[asked][name] = former
        self._renames.update((pair, found[asked]) for pair, asked in trees.items())

    def names(self, paths: Iterable[str], credits: Iterable[str]) -> set[str]:
        """`paths`, and the names their files had since `credits`: where a commit adds one, the file it takes out with the
        same bytes, or else each file it takes out; where a side of a merge lacks one, those of the commit that added it."""
        found, held = set(paths), self._read_by(credits)
        pending = list(found)
        while pending:
            name = pending.pop()
            joined = any(not self.bits[commit] & held for commit in self._joined.get(name, ()))
            former = set()
            for added in self.files.get(name, ()) if joined else self.since(name, credits):
                if added.blob is not None and not added.before:
                    out = self._out.get(added.commit, ())
                    former |= {path for path, blob in out if blob == added.blob} or {path for path, _ in out}
            pending += former - found
            found |= former
        return found


Held = tuple[str, str]
"""What a commit holds of a file: the version, by the commit that gave it, and its blob."""


class Graph:
    """The versions of one file under the tips of `written`: what each commit holds of it (`at`), and the versions before each
    (`before`), one for each side of a merge that holds the file. A merge is a version where it wrote the file, and where
    its sides hold two, whichever of them it kept: these can mean two things, and no side is preferred."""

    def __init__(self, written: Written, path: str, graph: Callable[[str], Graph]) -> None:
        """`graph`: the versions of a file by its path, those of another name of this one included."""
        self.written, self.path, self.graph = written, path, graph
        self.at: dict[str, Held | None] = {}
        self.before: dict[str, tuple[str, ...]] = {}
        self._sides: dict[str, list[tuple[str, str | None]]] = {}
        held = written.held.get(path, {})
        for commit in reversed(written.parents):
            sides = [self.at.get(parent) for parent in written.parents[commit]]
            if commit not in held and len(set(sides)) < 2:
                self.at[commit] = sides[0] if sides else None
                continue
            blob = held[commit] if commit in held else sides[0][1]
            self.at[commit] = None if blob is None else (commit, blob)
            self.before[commit] = tuple(dict.fromkeys(side[0] for side in sides if side is not None))

    def sides(self, commit: str) -> list[tuple[str, str | None]]:
        """Each parent of the version `commit`, with the file's name there, None where it holds the file under none."""
        pending: list[tuple[Graph, str]] = [(self, commit)]
        while pending:
            graph, version = pending[-1]
            if version not in graph._sides and (first := graph._settle(version)) is not None:
                pending.append(first)
            else:
                pending.pop()
        return self._sides[commit]

    def _settle(self, commit: str) -> tuple[Graph, str] | None:
        """Fills `sides` for the version `commit`, or gives the older version whose own come first."""
        parents = self.written.parents[commit]
        holders = [parent for parent in parents if self.at.get(parent) is not None]
        out: list[tuple[str, str | None]] = []
        for parent in parents:
            name = self.path if parent in holders else self._former(holders, parent)
            if isinstance(name, tuple):
                return name
            out.append((parent, name or self.written.renamed(self.path, parent, commit)))
        self._sides[commit] = out
        return None

    def former(self, holders: Collection[str], commit: str) -> str | None:
        """The last name that `commit` knows the file by, among those it had in the history of `holders`, commits that hold
        it."""
        while isinstance(name := self._former(holders, commit), tuple):
            graph, version = name
            graph.sides(version)
        return name

    def _former(self, holders: Collection[str], commit: str) -> str | tuple[Graph, str] | None:
        """`former`, or a version it goes through whose `sides` are not known yet."""
        if all(self.graph(name).at.get(commit) is None for name in self.written.every_name(self.path)):
            return None
        pending = deque((self.path, held[0]) for holder in holders if (held := self.at.get(holder)) is not None)
        seen = set(pending)
        while pending:
            name, version = pending.popleft()
            graph = self if name == self.path else self.graph(name)
            if graph.at.get(commit) is not None:
                return name
            if version not in graph._sides:
                return graph, version
            older = [(old, held[0]) for parent, old in graph._sides[version]
                     if old is not None and (held := self.graph(old).at.get(parent)) is not None]
            pending += [one for one in older if one not in seen]
            seen.update(older)
        return None


class Neighbours:
    """Which of the lines blame credits can be another row's, under one or more `tips`, whose history `listed` lists.
    `sections(row, blobs, commits)` gives the title that each Address of the row's Entry held in each version
    `blobs`, by its file, in the form each of `commits` declares; `texts`, the bytes of blobs; `declares`, the file whose
    writes can change that form, and `reformed(address, commits)` whether `commits` declare the Entry of `address` in several."""

    def __init__(self, git: Git, index: DerivedIndex, tips: tuple[str, ...], listed: Callable[[tuple[str, ...]], Written],
                 declares: str, view: str, texts: Callable[[list[str]], dict[str, bytes]], reformed: Callable[[str, set[str]], bool],
                 sections: Callable[[Row, set[tuple[str, str]], set[str]], Iterable[dict[str, str]]]) -> None:
        self.git, self.index, self.tips, self.listed, self.declares, self.view = git, index, tips, listed, declares, view
        self.texts, self.reformed, self.sections = texts, reformed, sections
        self._rewritten: dict[Change, dict[Alike, bool]] = {}
        """By change, the rows alike that differ, and whether the older version held some."""
        self._kept: dict[str, Any] | None = None
        self._ends: dict[tuple[str, Alike, str], frozenset[str]] = {}
        self._moved: dict[tuple[Row, frozenset[str], int], frozenset[str]] = {}
        self._forms: dict[str, list[str]] = {}
        self._graphs: dict[str, Graph] = {}
        self._answers: dict[Row, bool] = {}

    def graph(self, path: str) -> Graph:
        if path not in self._graphs:
            self._graphs[path] = Graph(self.written, path, self.graph)
        return self._graphs[path]

    @property
    def written(self) -> Written:
        return self.listed(self.tips)

    def among(self, cited: list[tuple[str, int, str, str, frozenset[str]]], blobs: dict[str, str], former: dict[str, str],
              texts: Callable[[list[str]], dict[str, bytes | None]], reader: Any) -> set[tuple[str, int]]:
        """The lines, by path and number, among `cited`, each its path, line, Address, credit and Entry's files, `blobs` the
        citing files', `former` the name a commit knows a file by that the judged tree renames, and `reader` what else decides
        the answer: kept in the Derived index for the same commit."""
        cited = sorted(set(cited), key=lambda one: (*one[:4], sorted(one[4])))
        said = [(*one[:4], blobs[one[0]], *sorted(one[4])) for one in cited]
        key = {"tips": list(self.tips), "view": self.view,
               "cited": hashlib.sha256(canonical_json([said, sorted(former.items()), reader])).hexdigest()}
        held = self.index.get("neighbours", key)
        if held is None:
            held = self._among(cited, former, texts)
            if leftout.complete():
                self.index.put("neighbours", key, held)
        return {cited[at][:2] for at in held}

    def _among(self, cited: list[tuple[str, int, str, str, frozenset[str]]], former: dict[str, str],
               texts: Callable[[list[str]], dict[str, bytes | None]]) -> list[int]:
        """The places of those lines in `cited`. A citing file is read only for the lines whose Entry was written by a commit
        that one side alone reaches: the line's credit, or a commit that wrote the file since; or was written twice before the
        credit wrote over an older version of the file."""
        written = self.written
        credits: dict[str, set[str]] = {}
        for path, _, _, credit, _ in cited:
            credits.setdefault(path, set()).add(credit)
        entries: dict[tuple[frozenset[str], str], int] = {}
        reach: dict[tuple[str, str], tuple[int, int]] = {}
        asked = []
        own: dict[str, set[Write]] = {}
        found: dict[str, dict[str, list[Write]]] = {}
        for at, (path, _, address, credit, files) in enumerate(cited):
            if path not in found:
                found[path] = {name: written.since(name, credits[path])
                               for name in written.names([former.get(path, path)], credits[path])}
            if (path, credit) not in reach:
                reach[(path, credit)] = self._reach(credit, {write.commit for held in found[path].values() for write in held})
            slot = (files, address.split("-", 1)[0])
            if slot not in entries:
                entries[slot] = 0
                for name in (*files, *self._declaring(address)):
                    for write in written.files.get(name, ()):
                        entries[slot] |= written.bits[write.commit]
            stands, (some, every) = written.stands(credit), reach[(path, credit)]
            before = entries[slot] & written.reached.get(credit, 0)
            if before & before - 1 and (over := written.over(found[path], credit)):
                own.setdefault(path, set()).update(over)
            elif not entries[slot] & (some & ~stands | stands & ~every):
                continue
            asked.append(at)
        writes = {path: {**found[path], "": sorted(own.get(path, ()), key=lambda write: write.commit)}
                  for path in {cited[at][0] for at in asked}}
        self._read_changes(writes.values())
        rewritten = {path: rows for path, by_name in writes.items() if (rows := {
            alike for held in by_name.values() for write in held for alike in self._rewrites(write)})}
        held = []
        read, lines = "", []
        for at in asked:
            path, line, address, credit, files = cited[at]
            if path in rewritten:
                if path != read:
                    read, lines = path, _LINE_END.split(texts([path])[path] or b"")
                shape = shape_of(lines[line - 1])
                if (shape, _entry(address)) in rewritten[path] and self.can_be(
                        Row(former.get(path, path), shape, address, credit, files)):
                    held.append(at)
        return held

    def _reach(self, credit: str, commits: set[str]) -> tuple[int, int]:
        """What one of `commits` reaches, and what each does, of those that a line credited to `credit` had not read."""
        some, every, stands = 0, -1, self.written.stands(credit)
        for commit in commits:
            if not self.written.bits[commit] & stands:
                some |= self.written.reached[commit]
                every &= self.written.reached[commit]
        return some, every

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

    def _rewrites(self, write: Write) -> frozenset[Alike]:
        """The rows alike that `write` changed: for a merge, from each parent. A file added counts for all of its rows, which
        can be those of another name."""
        if write.blob is None:
            return frozenset()
        return frozenset.intersection(*(frozenset(self._rewritten[change]) for change in _changes(write)))

    def _remade(self, path: str, alike: Alike, credit: str) -> int:
        """Where `credit` rewrote the rows `alike` of `path` and found some, or renamed the file: the commits it
        reaches that the author of one of these can have not read."""
        over = self.written.over(self.written.names([path], [credit]), credit)
        self._read_changes([{path: over}])
        found = any(alike in self._rewrites(write) and (not write.before or self._rewritten[(write.before[0], write.blob)][alike])
                    for write in over)
        return self.written.lived(path, credit) if found else 0

    def _ends_of(self, path: str, alike: Alike, credit: str) -> frozenset[str]:
        """The commits since `credit` that rewrote the rows `alike` of `path`."""
        slot = (path, alike, credit)
        if slot not in self._ends:
            writes = {name: self.written.since(name, [credit]) for name in self.written.names([path], [credit])}
            self._read_changes([writes])
            self._ends[slot] = frozenset(write.commit for found in writes.values() for write in found
                                         if alike in self._rewrites(write))
        return self._ends[slot]

    def _shifted(self, row: Row, alike: Alike) -> bool:
        ends, remade = self._ends_of(row.path, alike, row.credit), self._remade(row.path, alike, row.credit)
        return bool(ends or remade) and row.address in self._others(
            replace(row, path="", shape="", address=_entry_id(row.address)), ends, remade)

    def _others(self, row: Row, ends: frozenset[str], remade: int) -> frozenset[str]:
        """The Addresses of the Entry `row.address` that held two titles, or none, in the versions that one of `row.credit` and
        `ends` reaches and the other does not, and in those of `remade`."""
        if (row, ends, remade) in self._moved:
            return self._moved[(row, ends, remade)]
        written = self.written
        between = remade
        for end in ends:
            between |= written.stands(row.credit) ^ written.reached[end]

        def until(paths: Iterable[str]) -> list[tuple[str, Write]]:
            return [(path, write) for path in paths for write in written.files.get(path, ())
                    if written.bits[write.commit] & between]

        entry = until(written.names(row.files, [row.credit]))
        declaring = {write.commit for _, write in until(self._declaring(row.address))}
        versions = {(path, blob) for path, write in entry for blob in write.blobs}
        if declaring and not entry:
            versions = {(path, found[0]) for path in row.files
                        for found in self.git.read_objects([f"{row.credit}:{path}"]).values() if found is not None}
        read = list(self.sections(row, versions, {row.credit, *declaring})) if versions else []
        found = frozenset(address for version in read for address in version if len({one.get(address) for one in read}) > 1)
        self._moved[(row, ends, remade)] = found
        return found

    def _read_changes(self, files: Iterable[dict[str, list[Write]]]) -> None:
        """The rows alike that each of these versions of citing files, by name, changed: kept in the Derived index by the two
        blobs, so that no version is read twice."""
        if self._kept is None:
            self._kept = self.index.get("rewritten", {}) or {}
        found: dict[str, list[list[str | bool]]] = {}
        for by_name in files:
            changes = [change for held in by_name.values() for write in held for change in _changes(write)]
            wanted = []
            for change in dict.fromkeys(changes):
                if change in self._rewritten:
                    continue
                if (kept := self._kept.get(" ".join(change))) is not None:
                    self._rewritten[change] = {(shape, entry): there for shape, entry, there in kept}
                else:
                    wanted.append(change)
            parts: dict[str, list[bytes]] = {"": []}
            read: dict[bytes, list[tuple[Alike, str]]] = {}
            for at in range(0, len(wanted), PAIRS):
                batch = wanted[at:at + PAIRS]
                blobs = {blob for change in batch for blob in change}
                parts = {blob: held for blob, held in parts.items() if blob in blobs or not blob}
                parts.update((blob, data.replace(b"\r", b"\n").split(b"\n\n"))
                             for blob, data in self.texts(sorted(blobs - parts.keys())).items())
                for change in batch:
                    self._rewritten[change] = _rewritten(*(parts[blob] for blob in change), read)
                    found[" ".join(change)] = [[*alike, there] for alike, there in sorted(self._rewritten[change].items())]
        if found:
            self._kept = {**self._kept, **found}
            self.index.put("rewritten", {}, self._kept)


Change = tuple[str, str]
"""Two versions of a file, by their blobs, the older one empty for a file added."""


def _changes(write: Write) -> list[Change]:
    return [] if write.blob is None else [(before, write.blob) for before in write.before or ("",)]


def _rewritten(old: list[bytes], new: list[bytes], read: dict[bytes, list[tuple[Alike, str]]]) -> dict[Alike, bool]:
    """The rows alike that differ between two texts, each cut at its blank lines: what both begin and end with is not read; and
    whether the older one holds some.
    `read`: the rows of the parts read before, which the next versions hold too."""
    first, most = 0, min(len(old), len(new))
    while first < most and old[first] == new[first]:
        first += 1
    last = 0
    while last < most - first and old[-1 - last] == new[-1 - last]:
        last += 1
    was: dict[Alike, list[str]] = {}
    now: dict[Alike, list[str]] = {}
    for parts, found in ((old, was), (new, now)):
        for part in parts[first:len(parts) - last]:
            if part not in read:
                read[part] = _rows_in(part) if WRITES.search(part) else []
            for alike, cited in read[part]:
                found.setdefault(alike, []).append(cited)
    return {alike: alike in was for alike in was.keys() | now.keys() if was.get(alike) != now.get(alike)}


def _rows_in(text: bytes) -> list[tuple[Alike, str]]:
    """The rows of a text, each by its rows alike, with its Addresses and the marks that end it: blame names a commit that
    changed these alone."""
    found = []
    for line in text.split(b"\n"):
        cited = [address.decode("utf-8", "surrogateescape") for address in WRITES.findall(line)]
        if not cited:
            continue
        shape, written = shape_of(line), " ".join(cited) + line[len(line.rstrip(ENDS)):].decode("ascii")
        found += [((shape, entry), written) for entry in {_entry(address) for address in cited}]
    return found
