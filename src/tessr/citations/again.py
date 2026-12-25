"""The lines a commit writes again after a `git reset` (ADR-6.2, *A commit after a `git reset`*): what each cited in the
commits the branch went back from, the last one left asked first.

Each question is asked only where the one before leaves a doubt, so that a commit pays for the lines it writes again and
never for the commits left:

- **Written again** (`_added`): the lines citing a section that the staged tree adds to `HEAD`.
- **Held** (`_held`): those of them that a tip holds byte for byte, in the file or under the name it had there.
- **Moved** (`_unmoved`): whether `.tessera/` or a Registry's storage differs between the staged tree and one of the
  tip's own commits; where none does, no section moved, and the tip settles its lines.
- **Whole** (`_documents`): whether the clone still holds each document those commits hold otherwise; where it lacks
  one, nobody knows what a line cited, and nothing is judged.
- **Judged**: one judgement of these files, told that tip alone. A line it matches is settled, whatever it finds; one it
  does not is asked of the tip left before it. Once lines alike are said not to be checked, an older tip is judged for
  them only where it holds as many (`_as_many`)."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from ..documents.markdown import split_lines
from ..foundation.errors import fail
from ..foundation.gitio import Found, Git, ReaderFailed, serve_apart
from ..registries.trees import IndexTree
from .citations import Citation
from .rewritten import BY_HAND, Told, in_number, names_in, uncommitted_files

Place = tuple[str, int]
"""A line of the staged tree: its file and its number."""
_ADDRESS = rb"[A-Z][A-Z0-9]*-[\w.-]+"
_FOLDER, _SUBMODULE = b"40000", b"160000"
_NO_FILE = frozenset({"000000", "160000"})


@dataclass
class WrittenAgain:
    """`tree`, the staged tree above `HEAD`; `citations`, every one of its; `stored`, `.tessera/` and each Registry's
    storage; `judge`, what the judgement of some files says when it is told one tip (`Rewriting.notices`)."""

    git: Git
    tree: IndexTree
    citations: Iterable[Citation]
    stored: list[str]
    judge: Callable[[Told, frozenset[str]], dict[str, Any]]
    _changed: set[str] = field(default_factory=set)
    _texts_of: dict[tuple[str, str], bytes | None] = field(default_factory=dict)
    """By tip and name, each file read."""
    _moved_from: dict[tuple, dict[str, str]] = field(default_factory=dict)
    """By what a tip holds at each stored path, its documents that the staged tree holds otherwise (`_moved`)."""

    def said(self, tips: list[str]) -> dict[str, Any]:
        """What the commit hook is told of the tips, the last one left first: `left`, the lines that cite another section
        now; `alike`, those no tip matches; `unproved`, the Addresses of these that hold by a position in a list."""
        added = self._added()
        if not added:
            return {}
        self._readable(tips)
        held, renamed = self._held(tips, added)
        tips = [tip for tip in tips if held[tip] or tip in renamed]
        if not tips:
            return {}
        settled: set[Place] = set()
        left: list[dict[str, Any]] = []
        alike: list[tuple[dict[str, Any], list[str]]] = []
        judged: set[tuple] = set()
        for tip in tips:
            if renamed.get(tip, set()) - settled:
                held[tip].update(self._names_then(tip, {place: added[place] for place in renamed[tip] - settled}))
            noted = {place for item, _ in alike for place in _places(item)}
            due = {place for place in held[tip].keys() - settled
                   if place not in noted or self._as_many(place, tip, held[tip][place])}
            if not due:
                continue
            own = self._own(tip)
            work = self._work(own)
            if self._unmoved(tip, work):
                settled |= due
                continue
            files = frozenset(path for path, _ in due)
            alike_to = (work, self._ids(own, {held[tip][place] for place in due}), files)
            if alike_to in judged:
                continue
            judged.add(alike_to)
            self._documents(tip, own, work, {held[tip][place] for place in due})
            found = self.judge(Told((tip,), BY_HAND, left=True), files)
            left += [item for item in found.get("left", ()) if _place(item["location"]) not in settled]
            for item in found.get("alike", ()):
                places = {(item["path"], line) for line in item["lines"]}
                if places & due and not any(places & _places(other) for other, _ in alike):
                    alike.append((item, found.get("unproved", [])))
            settled |= found.get("matched", set())
        alike = [(item, unproved) for item, unproved in alike if _places(item) - settled]
        unproved = sorted({address for _, addresses in alike for address in addresses}, key=in_number)
        return {**({"left": sorted(left, key=lambda item: in_number(item["location"]))} if left else {}),
                **({"alike": [item for item, _ in alike]} if alike else {}),
                **({"unproved": unproved} if unproved else {})}

    def _added(self) -> dict[Place, bytes]:
        """The lines the staged tree adds to `HEAD` that cite a section, and those with the bytes of one: blame alone tells
        lines alike apart."""
        self._changed = uncommitted_files(self.git, self.tree)
        cited: dict[str, set[int]] = {}
        for citation in self.citations:
            if citation.path in self._changed and "." in citation.address:
                cited.setdefault(citation.path, set()).add(citation.line)
        paths = sorted(cited)
        if not paths:
            return {}
        now = self.tree.read_many(paths)
        before = self.git.read_paths([f"{self.tree.commit}:{path}" for path in paths])
        out: dict[Place, bytes] = {}
        for path in paths:
            lines = _lines(now[path])
            mine = [lines[number - 1] for number in sorted(cited[path])]
            wanted = set(mine)
            theirs = [line for line in _lines(before[f"{self.tree.commit}:{path}"]) if line in wanted]
            new = {line for tag, _, _, start, end in SequenceMatcher(None, theirs, mine, autojunk=False).get_opcodes()
                   if tag != "equal" for line in mine[start:end]}
            out.update({(path, number): lines[number - 1] for number in cited[path] if lines[number - 1] in new})
        return out

    def _readable(self, tips: list[str]) -> None:
        self._held_whole({**{f"{tip}^{{commit}}": f"commit {tip[:12]}" for tip in tips},
                          **{f"{tip}^{{tree}}": f"the tree of commit {tip[:12]}" for tip in tips}})

    def _held_whole(self, named: dict[str, str]) -> None:
        """Fetches each object of `named` that the clone lacks, asked in a part of the request that may fail; one still
        lost ends the reading, under the name `named` gives it. A file that its commit does not hold is not lost."""
        if not (lost := self._lacked(named)):
            return
        try:
            serve_apart(lambda: self.git.objects(list(lost)))
        except ReaderFailed as failed:
            raise _absent(next(iter((self._lacked(lost) or lost).values()))) from failed

    def _lacked(self, named: dict[str, str]) -> dict[str, str]:
        """Those of `named` that the clone lacks, each with the name of what is lost on its way."""
        there = self.git.stored(list(named))
        found = {}
        for question, name in named.items():
            commit, inside, path = question.partition(":")
            lost = None if question in there else self._lost(commit, path) if inside else name
            if lost is not None:
                found[question] = lost
        return found

    def _lost(self, commit: str, path: str) -> str | None:
        specs = {folder: f"{commit}:{folder}" if folder else f"{commit}^{{tree}}" for folder in ("", *_above(path))}
        there = self.git.stored(list(specs.values()))
        held = {folder: spec for folder, spec in specs.items() if spec in there}
        trees = dict(zip(held, self.git.objects(list(held.values())), strict=True))
        lost = _lost(path, trees.get)
        return None if lost is None else f"{lost or 'the tree'} of commit {commit[:12]}"

    def _held(self, tips: list[str], added: dict[Place, bytes]) -> tuple[dict[str, dict[Place, str]], dict[str, set[Place]]]:
        """By tip, each line of `added` it holds in the file of the same name, with that name; and each it may hold in a
        file renamed since."""
        paths = sorted({path for path, _ in added})
        texts = self._texts([(tip, path) for tip in tips for path in paths])
        out: dict[str, dict[Place, str]] = {tip: {} for tip in tips}
        absent: dict[str, set[str]] = {}
        for tip in tips:
            for path in paths:
                text = texts[(tip, path)]
                if text is None:
                    absent.setdefault(tip, set()).add(path)
                    continue
                held = set(_lines(text))
                out[tip].update({place: path for place, line in added.items() if place[0] == path and line in held})
        return out, self._renamed(absent, added)

    def _texts(self, asked: list[tuple[str, str]]) -> dict[tuple[str, str], bytes | None]:
        """The text of each file `asked`, by its tip and its name there, None where the tip holds none; refused where the clone lacks it."""
        self._held_whole({f"{tip}:{name}": f"{name} of commit {tip[:12]}" for tip, name in asked})
        read = self.git.read_paths([f"{tip}:{name}" for tip, name in asked])
        texts = {(tip, name): read[f"{tip}:{name}"] for tip, name in asked}
        self._texts_of.update(texts)
        return texts

    def _renamed(self, absent: dict[str, set[str]], added: dict[Place, bytes]) -> dict[str, set[Place]]:
        """By tip, the lines of `added` in a file it does not hold, and that stand in a file it holds and the staged tree
        does not: what a rename can explain. One process for all the tips."""
        if not absent:
            return {}
        asked = "".join(f"{tip} {self.tree.commit}\n" for tip in absent).encode("ascii")
        raw = self.git.check("diff-tree", "--stdin", "-r", "--raw", "--no-renames", "--no-abbrev", "-z",
                             input_bytes=asked).stdout
        staged = self.tree.index_entries()
        sources = {tip: {name for name in self._changed if name not in staged} for tip in absent}
        for tip, name, _, _ in _records(raw):
            if name not in staged:
                sources[tip].add(name)
        asked_of = [(tip, name) for tip, names in sources.items() for name in sorted(names)]
        texts = self._texts(asked_of)
        lines: dict[str, set[bytes]] = {}
        for tip, name in asked_of:
            lines.setdefault(tip, set()).update(_lines(texts[(tip, name)]))
        out = {tip: {place for place, line in added.items() if place[0] in absent[tip] and line in held}
               for tip, held in lines.items()}
        return {tip: places for tip, places in out.items() if places}

    def _names_then(self, tip: str, lines: dict[Place, bytes]) -> dict[Place, str]:
        """Those of `lines` that `tip` holds in the file git reads as renamed since, with its name there."""
        named = names_in(self.git, tip, self.tree)
        names = sorted({named[path] for path, _ in lines if path in named})
        texts = self._texts([(tip, name) for name in names])
        held = {name: set(_lines(texts[(tip, name)])) for name in names}
        return {place: named[place[0]] for place, line in lines.items() if line in held.get(named.get(place[0], ""), ())}

    def _as_many(self, place: Place, tip: str, name: str) -> bool:
        """Whether the file `name` of `tip` holds as many lines like the one at `place`, whatever sections they cite, as
        the staged file: else that tip matches none of them, and what is said of them stands."""
        path, number = place
        now = self.tree.read_many([path])[path]
        line = split_lines(now)[number - 1].text
        spans = sorted({(citation.start, citation.end) for citation in self.citations
                        if (citation.path, citation.line) == place and "." in citation.address})
        edges = [0, *(edge for span in spans for edge in span), len(line)]
        like = re.compile(_ADDRESS.join(re.escape(line[edges[at]:edges[at + 1]].encode("utf-8", "surrogateescape"))
                                        for at in range(0, len(edges), 2)))
        theirs, mine = (sum(like.fullmatch(each) is not None for each in _lines(text))
                        for text in (self._texts_of[(tip, name)], now))
        return theirs == mine

    def _own(self, tip: str) -> list[str]:
        """The commits of the tip's own: those that `HEAD` does not hold."""
        read = self.git.check("rev-list", "--parents", tip, f"^{self.tree.commit}").lines
        return [line.split()[0] for line in read]

    def _ids(self, commits: list[str], paths: Iterable[str]) -> tuple:
        """What each of `commits` holds at each of `paths`: two works of the same answer moved the same sections."""
        specs = [f"{commit}:{path}" for commit in commits for path in sorted(paths)]
        found = self.git.object_ids(specs)
        return tuple(held[0] if (held := found[spec]) is not None else None for spec in specs)

    def _work(self, commits: list[str]) -> tuple:
        return len(commits), self._ids(commits, self.stored)

    def _unmoved(self, tip: str, work: tuple) -> bool:
        """Whether the staged tree and each of the tip's own commits hold the same documents and configuration."""
        count, ids = work
        size = len(self.stored)
        return all(ids[at * size:(at + 1) * size] == ids[:size] for at in range(count)) and not self._moved(tip, work)

    def _moved(self, tip: str, work: tuple) -> dict[str, str]:
        """By name, the object of each document and configuration file of `tip` that the staged tree does not hold as it
        is there."""
        first = work[1][:len(self.stored)]
        if first not in self._moved_from:
            read = self.git.check("diff-index", "--cached", "--raw", "--no-renames", "--no-abbrev", "-z", tip, "--",
                                  *_literal(self.stored)).stdout
            self._moved_from[first] = {name: old for _, name, old, _ in _records(read) if old is not None}
        return self._moved_from[first]

    def _documents(self, tip: str, own: list[str], work: tuple, names: Iterable[str]) -> None:
        """Refuses a work that the clone does not hold whole: each version, in `tip` and in its `own` commits, of a
        document, of the configuration and of the files `names`, but those the staged tree holds, is read. The judgement
        takes one that is not there for a file that holds no section."""
        versions = {old: f"{name} of commit {tip[:12]}" for name, old in self._moved(tip, work).items()}
        read = self.git.check("diff-tree", "--stdin", "--root", "-m", "-r", "--raw", "--no-renames", "--no-abbrev", "-z", "--",
                              *_literal([*self.stored, *names]), input_bytes="".join(f"{each}\n" for each in own).encode("ascii"))
        changes = list(_records(read.stdout))
        for commit, name, _, new in changes:
            if new is not None:
                versions.setdefault(new, f"{name} of commit {commit[:12]}")
        for commit, name, old, _ in changes:
            if old is not None:
                versions.setdefault(old, f"{name} before commit {commit[:12]}")
        self._held_whole(versions)


def _literal(paths: Iterable[str]) -> list[str]:
    return [f":(top,literal){path}" for path in paths]


def _records(raw: bytes) -> Iterator[tuple[str, str, str | None, str | None]]:
    """The changes that git lists under `--raw -z`: the commit it names above each, empty where it names none, the file,
    and its object before and after, None where that side holds no file."""
    fields, commit = iter(raw.split(b"\0")), ""
    for each in fields:
        if each.startswith(b":"):
            modes_and_ids = each[1:].decode("ascii").split()
            name = next(fields).decode("utf-8", "surrogateescape")
            before, after = (None if mode in _NO_FILE else oid
                             for mode, oid in zip(modes_and_ids[:2], modes_and_ids[2:4], strict=True))
            yield commit, name, before, after
        elif each:
            commit = each.decode("ascii").split()[0]


def _lines(text: bytes | None) -> list[bytes]:
    data = text or b""
    return [data[line.start:line.end] for line in split_lines(data)]


def _place(location: str) -> Place:
    path, line, _ = location.rsplit(":", 2)
    return path, int(line)


def _places(item: dict[str, Any]) -> set[Place]:
    return {(item["path"], line) for line in item["lines"]}


def _above(name: str) -> list[str]:
    """The folders above the file `name`, the outermost first."""
    parts = name.split("/")
    return ["/".join(parts[:at]) for at in range(1, len(parts))]


def _lost(name: str, held: Callable[[str], Found | None]) -> str | None:
    """The first of the folders of `name`, or `name` itself, that a tree of one commit lists and the clone does not hold;
    None where the commit holds no file of that name. `held`, what the clone holds of a folder."""
    for folder, below in zip(("", *_above(name)), (*_above(name), name), strict=True):
        tree = held(folder)
        if tree is None:
            return folder
        mode = _entries(tree[2], len(tree[0]) // 2).get(below.rsplit("/", 1)[-1].encode("utf-8", "surrogateescape"))
        if mode is None or mode == _SUBMODULE or below != name and mode != _FOLDER:
            return None
    return None if mode == _FOLDER else name


def _entries(tree: bytes, size: int) -> dict[bytes, bytes]:
    """By name, the mode of each entry of a tree object, whose object names are of `size` bytes."""
    out, at = {}, 0
    while at < len(tree):
        space, end = tree.index(b" ", at), tree.index(b"\0", at)
        out[tree[space + 1:end]] = tree[at:space]
        at = end + 1 + size
    return out


def _absent(what: str) -> Exception:
    return fail("E-GIT", what, "an object of a commit left cannot be read", "every object of that commit",
                "not in this clone", "git fsck")
