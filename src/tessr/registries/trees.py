"""Judged trees: a commit, the index (staged content) or the working tree, each
listing its regular files under a path with their blob ids and reading a file's bytes. Every read
leaves the working tree, the git index and every ref unchanged (`GIT_OPTIONAL_LOCKS=0`, `gitio`)."""

from __future__ import annotations

import re
import threading
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from .. import quantity
from ..config.config import ROOT
from ..config.template import Folded
from ..documents.markdown import line_texts
from ..foundation import clonefiles
from ..foundation.environment import Remembered
from ..foundation.errors import fail
from ..foundation.gitio import Git, Memo, Pathspec, failed
from ..foundation import ownfiles
from ..foundation.leftout import IN_NAME

if TYPE_CHECKING:
    from ..config.config import Registry

DEFAULT = "default"
WORKTREE = "worktree"
STAGED = "staged"
INDEX = "the index"
"""What names the index beneath a working tree in the place of a commit (`Tree.older`)."""
_REGULAR_MODES = ("100644", "100755")
_FOLDER_MODE = "40000"
_BLOB_MODES = (*_REGULAR_MODES, "120000")
"""The index modes whose entry is a blob: a regular file's, and a symbolic link's, whose blob holds its target."""
MODIFIED = ("diff-files", "--name-only", "-z")
"""The listing of the tracked paths whose stat data differs from the index, their content changed or not: what
`WorktreeTree.modified` reads the disk at, and the warm graph's key lists (ADR-25.2.10), one argv for both."""
_STAGED_RECORD = re.compile(rb"([0-7]{6}) ([0-9a-f]{40,64}) ([0-3])\t(.+)", re.DOTALL)


@dataclass(frozen=True)
class IndexListing:
    """The index as one `git ls-files -s` read it: its stage-0 entries, path -> (mode, blob id), and the paths it holds
    at stages 1 to 3 alone, unmerged while a merge is in progress, each with the first version it holds."""

    entries: dict[str, tuple[str, str]]
    unmerged: dict[str, tuple[str, str]]


@dataclass(frozen=True)
class RawRecord:
    status: str
    path: str
    old_mode: str
    new_mode: str
    old_blob: str
    new_blob: str


def under(path: str, folder: str) -> bool:
    """Whether `path` is `folder` or lies below it, as `by_prefix` matches one prefix."""
    folder = folder.rstrip("/")
    return folder == ROOT or path == folder or path.startswith(f"{folder}/")


def by_prefix(prefixes: list[str], records: Iterable[tuple[str, str | None]]) -> dict[str, dict[str, str | None]]:
    """The records (path, value) under each of `prefixes`, a path under a prefix when it is the prefix or lies below
    it, component by component, as a literal pathspec matches it; every path under `.`, the repository root."""
    out: dict[str, dict[str, str | None]] = {prefix: {} for prefix in prefixes}
    wanted: dict[str, list[str]] = {}
    for prefix in prefixes:
        wanted.setdefault(prefix.rstrip("/"), []).append(prefix)
    for path, value in records:
        for prefix in wanted.get(ROOT, ()):
            out[prefix][path] = value
        parts = path.split("/")
        for depth in range(1, len(parts) + 1):
            for prefix in wanted.get("/".join(parts[:depth]), ()):
                out[prefix][path] = value
    return out


def parse_raw(data: bytes) -> list[RawRecord]:
    """`git diff-* --raw -z --no-renames` records."""
    tokens = data.split(b"\0")
    out = []
    index = 0
    while index + 1 < len(tokens):
        meta = tokens[index].lstrip(b"\n")
        if not meta.startswith(b":"):
            index += 1
            continue
        old_mode, new_mode, old_blob, new_blob, status = meta[1:].decode("ascii").split()[:5]
        out.append(RawRecord(status, tokens[index + 1].decode("utf-8", "surrogateescape"), old_mode, new_mode,
                             old_blob, new_blob))
        index += 2
    return out


class Tree:
    """One judged tree. `kind` is `commit`, `index` or `worktree`; `commit` is the judged commit, or the
    `HEAD` commit beneath the index and the working tree (None on an unborn branch)."""

    kind = ""
    proposed: str | None = None
    older: str | None = None
    """What a failure to read a file of it names beside its path (`leftout.of`): its commit, for a tree the judged one is
    only compared with; None for the judged tree."""
    scope: str = ""
    """The Scope whose repository it is of, `<scope>::`; empty for this one."""

    def __init__(self, git: Git, label: str, commit: str | None):
        self.git = git
        self.label = label
        self.commit = commit
        self._files: Memo[str, dict[str, str | None]] = Memo()
        self._folded: Memo[str, Folded] = Memo()
        self._lines: Memo[str, list[str] | None] = Memo()

    def files(self, prefix: str) -> dict[str, str | None]:
        """Regular files under `prefix`: path -> blob id (None in the working tree until `blobs` is asked)."""
        return self.list_under([prefix])[prefix]

    def list_under(self, prefixes: Iterable[str]) -> dict[str, dict[str, str | None]]:
        """The regular files under each of `prefixes`, those not listed yet listed by one git process, and kept."""
        asked = set(prefixes)
        missing = sorted(asked - self._files.keys())
        listed = self._list(missing) if missing else {}
        self._files.update(listed)
        return {prefix: listed[prefix] if prefix in listed else self._files[prefix] for prefix in asked}

    def prepare(self, registries: Iterable[Registry]) -> None:
        """Before every registry of `registries` is judged on this tree: their storage listed by one git process,
        and the files of the file registries the tree holds read by one batch, rather than both once per registry."""
        registries = list(registries)
        listed = self.list_under(registry.path for registry in registries)
        self.read_many([registry.path for registry in registries
                        if registry.is_file and registry.path in listed[registry.path]])

    def folded(self, prefix: str) -> Folded:
        """The regular files under `prefix` by their fold key (UGD-16.1), each path folded once per tree."""
        if prefix in self._folded:
            return self._folded[prefix]
        return self._folded.keep(prefix, Folded(self.files(prefix)))

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        raise NotImplementedError

    def read(self, path: str) -> bytes | None:
        raise NotImplementedError

    def read_many(self, paths: list[str]) -> dict[str, bytes | None]:
        raise NotImplementedError

    def shown(self, path: str) -> bytes | None:
        """The bytes a read that only shows text reads (`brief`, `resolve`, the LSP door's cards): a commit's and
        the index's are their blobs; the working tree's, the disk's (ADR-6.2). Each path is read once per tree."""
        return self.read(path)

    def shown_lines(self, path: str) -> list[str] | None:
        """The texts of the lines of `shown(path)` (`markdown.line_texts`), None where it is None; split once per tree,
        so the graph the engine keeps splits a file once, however many requests then measure a position in it."""
        if path not in self._lines:
            data = self.shown(path)
            return self._lines.setdefault(path, line_texts(data) if data is not None else None)
        return self._lines[path]

    def blobs(self, paths: list[str]) -> dict[str, str]:
        out = {}
        for path in paths:
            for files in self._files.values():
                if files.get(path):
                    out[path] = files[path]
        return out

    def differing_from(self, held: dict[str, str | None]) -> list[str]:
        """The paths of `held` whose file may not be the blob that `held` gives, None for none."""
        blobs = self.blobs(list(held))
        return [path for path, oid in held.items() if blobs[path] != oid]


class StoredTree(Tree):
    """A tree whose files are blobs git already stores (a commit's, the index's): every path is read once per tree,
    and the paths one `read_many` asks are read by one `git cat-file --batch`."""

    def __init__(self, git: Git, label: str, commit: str | None):
        super().__init__(git, label, commit)
        self._read: Memo[str, bytes | None] = Memo()

    def _spec(self, path: str) -> str:
        raise NotImplementedError

    def read(self, path: str) -> bytes | None:
        return self.read_many([path])[path]

    def read_many(self, paths: list[str]) -> dict[str, bytes | None]:
        missing = sorted({path for path in paths if path not in self._read})
        read = {}
        if missing:
            found = self.git.read_paths([self._spec(path) for path in missing])
            read = {path: found[self._spec(path)] for path in missing}
            self._read.update(read)
        return {path: read[path] if path in read else self._read[path] for path in paths}


COMMIT_LISTINGS = 256
_commit_listings: Remembered[dict[str, str | None]] = Remembered("commit listings", dict)
_commit_listings_lock = threading.Lock()


class CommitTree(StoredTree):
    """A commit's tree. A commit's listing under a prefix never changes, so it is memoised per clone, commit and prefix
    (the last `COMMIT_LISTINGS`), and the trees of one commit that one judgement opens (the `--changed` base, the
    `HEAD` beneath the working tree) list it once."""

    kind = "commit"

    def __init__(self, git: Git, label: str, commit: str | None):
        super().__init__(git, label, commit)
        self.older = commit

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        worktree = str(self.git.worktree)
        with _commit_listings_lock:
            found = {prefix: _commit_listings[key] for prefix in prefixes
                     if (key := (worktree, self.commit, prefix)) in _commit_listings}
        unlisted = [prefix for prefix in prefixes if prefix not in found]
        if unlisted:
            out = self.git.check("ls-tree", "-r", "-z", "--full-tree", self.commit, "--", *unlisted).stdout
            files: dict[str, str | None] = {}
            for record in out.split(b"\0"):
                if not record:
                    continue
                meta, _, path = record.partition(b"\t")
                mode, kind, oid = meta.decode("ascii").split()
                if kind == "blob" and mode in _REGULAR_MODES:
                    files[path.decode("utf-8", "surrogateescape")] = oid
            listed = by_prefix(unlisted, files.items())
            found.update(listed)
            self._memoise(listed)
        return {prefix: dict(found[prefix]) for prefix in prefixes}

    def _memoise(self, listed: dict[str, dict[str, str | None]]) -> None:
        """Keep each listing of `listed`, by prefix, unless the request's reader has failed (ADR-29.2.2)."""
        if failed():
            return
        with _commit_listings_lock:
            for prefix, held in listed.items():
                while len(_commit_listings) >= COMMIT_LISTINGS:
                    _commit_listings.pop(next(iter(_commit_listings)))
                _commit_listings[(str(self.git.worktree), self.commit, prefix)] = held

    def listed(self, prefix: str) -> dict[str, str | None]:
        """`files(prefix)`, read from the commit's tree objects by the request's one object reader: no git process of
        its own. A `prefix` the commit holds no directory at lists nothing."""
        key = (str(self.git.worktree), self.commit, prefix)
        with _commit_listings_lock:
            known = _commit_listings.get(key)
        if prefix in self._files or known is not None:
            return self.files(prefix)
        found: dict[str, str | None] = {}
        level = [("" if prefix == ROOT else f"{prefix}/", f"{self.commit}:{'' if prefix == ROOT else prefix}")]
        while level:
            read = self.git.objects([question for _, question in level])
            beneath = []
            for (folder, _), held in zip(level, read):
                if held is None or held[1] != "tree":
                    continue
                for mode, name, oid in tree_records(held[2], len(held[0]) // 2):
                    if mode == _FOLDER_MODE:
                        beneath.append((f"{folder}{name}/", oid))
                    elif mode in _REGULAR_MODES:
                        found[folder + name] = oid
            level = beneath
        self._memoise({prefix: found})
        return self.files(prefix)

    def _spec(self, path: str) -> str:
        return f"{self.commit}:{path}"


def tree_records(data: bytes, width: int) -> Iterator[tuple[str, str, str]]:
    """The records of a git tree object, whose object ids are `width` bytes long: each mode, name and object id."""
    at = 0
    while at < len(data):
        named, ended = data.index(b" ", at), data.index(b"\0", at)
        yield (data[at:named].decode("ascii"), data[named + 1:ended].decode("utf-8", "surrogateescape"),
               data[ended + 1:ended + 1 + width].hex())
        at = ended + 1 + width


class PastTree(CommitTree):
    """The tree of one of the many commits of a history, whose folders are read as the objects they are: it starts no git
    process of its own."""

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        files: dict[str, str | None] = {}
        folders = {"": f"{self.commit}^{{tree}}"}
        while folders:
            read, below = self.git.objects(list(folders.values())), {}
            for folder, found in zip(folders, read):
                for mode, name, oid in tree_records(found[2], len(found[0]) // 2):
                    path = folder + name
                    if mode in _REGULAR_MODES:
                        files[path] = oid
                    elif mode == _FOLDER_MODE and any(under(path, prefix) or under(prefix, path) for prefix in prefixes):
                        below[f"{path}/"] = oid
            folders = below
        return by_prefix(prefixes, files.items())


class BlobTree(StoredTree):
    """Blobs git stores, each under a name its reader gives it: many texts of a file, read as the files of one tree."""

    kind = "blobs"
    older = IN_NAME

    def __init__(self, git: Git, held: dict[str, str]):
        """`held`: the blob id of each name, `<commit>/<path>` (`leftout.IN_NAME`)."""
        super().__init__(git, "history", None)
        self.held = held

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        return by_prefix(prefixes, self.held.items())

    def _spec(self, path: str) -> str:
        return self.held[path]


class IndexTree(StoredTree):
    """The index: listed once (`read_index`), its files read by the blob ids of that listing, never by an index path,
    so every file it reads is of the one moment its listing read (ADR-29.2.1)."""

    kind = "index"

    def __init__(self, git: Git, label: str, commit: str | None, listing: IndexListing | None = None):
        """`listing`: the index as a judged tree already read it (`index_beneath`), else read at the first need."""
        super().__init__(git, label, commit)
        self._listing = listing

    def index_listing(self) -> IndexListing:
        """The index, read once (`read_index`), published whole."""
        found = self._listing
        if found is None:
            found = read_index(self.git)
            if not failed():
                self._listing = found
        return found

    def index_entries(self) -> dict[str, tuple[str, str]]:
        """The index's stage-0 entries, path -> (mode, blob id)."""
        return self.index_listing().entries

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        files = {path: oid for path, (mode, oid) in self.index_entries().items() if mode in _REGULAR_MODES}
        return by_prefix(prefixes, files.items())

    def read_many(self, paths: list[str]) -> dict[str, bytes | None]:
        """Each path's staged blob, None where the index holds no blob at stage 0 for it."""
        missing = sorted({path for path in paths if path not in self._read})
        read = {}
        if missing:
            entries = self.index_entries()
            blobs = {path: entries[path][1] for path in missing if path in entries and entries[path][0] in _BLOB_MODES}
            found = self.git.read_paths(sorted(set(blobs.values()))) if blobs else {}
            read = {path: found[blobs[path]] if path in blobs else None for path in missing}
            self._read.update(read)
        return {path: read[path] if path in read else self._read[path] for path in paths}


class WorktreeTree(Tree):
    """The working tree; `overlay` maps a path to the unsaved bytes of an editor buffer that replace the file's
    bytes on the disk (UGD-5), for a regular file the disk holds.

    Every judgement reads it as the bytes git would commit (ADR-6.2, UGD-8.3): a tracked path the index holds
    unmodified (no `git diff-files` record, no buffer) is the index's blob, and every other file or buffer is the
    blob `Git.committed_bytes` has git compute. `shown` is the disk's bytes, for the reads that only show text,
    each path read once per tree, as a stored tree reads each blob once.
    A tracked path's kind is the index's: a symbolic link checked out as a file (`core.symlinks=false`) is no
    regular file here, as at `HEAD`.

    `proposed` names the one path of `overlay` that `check --propose` writes: it is a regular file of
    this tree whether or not the disk holds it, and it joins the citation scope as the file a commit would stage."""

    kind = "worktree"

    def __init__(self, git: Git, label: str, commit: str | None, overlay: dict[str, bytes] | None = None,
                 proposed: str | None = None):
        super().__init__(git, label, commit)
        self._hashed: Memo[str, str] = Memo()
        self._committed: Memo[str, bytes | None] = Memo()
        self._staged: IndexListing | None = None
        self._modified: set[str] | None = None
        self._changed_under: Memo[str, frozenset[str]] = Memo()
        self._shown: Memo[str, bytes | None] = Memo()
        self._followed: Memo[str, bytes | None] = Memo()
        self._unindexed: Memo[str, None] = Memo()
        self.proposed = proposed
        root = Path(git.worktree)
        self.overlay = {path: data for path, data in (overlay or {}).items()
                        if path == proposed or clonefiles.regular(root / path)}

    def _list(self, prefixes: list[str]) -> dict[str, dict[str, str | None]]:
        out = self.git.check("ls-files", "-z", "-s", "--cached", "--others", "--exclude-standard", "--",
                             *_literal(prefixes)).stdout
        files: dict[str, str | None] = {}
        for record in out.split(b"\0"):
            if not record:
                continue
            staged = _STAGED_RECORD.fullmatch(record)
            path = (staged.group(4) if staged is not None else record).decode("utf-8", "surrogateescape")
            if staged is not None and staged.group(1).decode("ascii") not in _REGULAR_MODES \
                    and path not in self.modified():
                continue
            if self._on_disk(path):
                files[path] = None
                if staged is None:
                    self._unindexed.keep(path, None)
        if self.proposed is not None:
            files[self.proposed] = None
        return by_prefix(prefixes, files.items())

    def links(self) -> list[str]:
        """The paths where a link stands and the index holds no link: git ignores none of them."""
        out = self.git.check("ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
        entries = self._index()
        names = sorted({record.decode("utf-8", "surrogateescape") for record in out.split(b"\0") if record})
        return [path for path in names if clonefiles.is_link(Path(self.git.worktree) / path)
                and (path not in entries or entries[path][0] in _REGULAR_MODES)]

    def tracked(self, path: str) -> bool:
        """Whether the index holds `path` at stage 0."""
        return path in self._index()

    def _on_disk(self, path: str) -> bool:
        return clonefiles.regular(Path(self.git.worktree) / path)

    def index_entries(self) -> dict[str, tuple[str, str]]:
        """The index's stage-0 entries, path -> (mode, blob id), as this tree read them once: the listing its stamp
        names (ADR-26.2.8), which every later read of the tree answers from."""
        return self._index()

    def index_listing(self) -> IndexListing:
        """The index as this tree read it once, its unmerged paths with its stage-0 entries (`_listing`)."""
        return self._listing()

    def _index(self) -> dict[str, tuple[str, str]]:
        """The index's stage-0 entries, from its one listing (`_listing`)."""
        return self._listing().entries

    def _listing(self) -> IndexListing:
        """The index as this tree read it once (`read_index`), published whole once read, since a kept graph's tree
        is read by concurrent requests (ADR-25.2.10)."""
        found = self._staged
        if found is None:
            found = read_index(self.git)
            if not failed():
                self._staged = found
        return found

    def unmerged(self) -> list[str]:
        """The paths the index holds at stages 1 to 3 alone, from the listing this tree read once, in path order: a
        file of the working tree, read from the disk as a modified tracked file is (ADR-26.2.17)."""
        return sorted(self._listing().unmerged, key=lambda path: path.encode("utf-8", "surrogateescape"))

    def untracked_candidates(self, registries: Iterable[Registry]) -> list[str]:
        """The untracked files of `registries`' storage that the working tree's citation scope holds (ADR-26.2.17,
        `Registry.scopes`), from this tree's listing, the one its stamp counts, in path order."""
        registries = list(registries)
        self.list_under(registry.path for registry in registries)
        found = {path for registry in registries for path in self.untracked(registry.path) if registry.scopes(path)}
        return sorted(found, key=lambda path: path.encode("utf-8", "surrogateescape"))

    def modified(self) -> set[str]:
        """The tracked paths whose disk file may differ from the index (`git diff-files`, stat-dirty included).
        Git says on its standard error which files it could not look at, those below a link into a folder that the account
        may not enter, and leaves them out: they are modified too, as below a link that leads nowhere."""
        found = self._modified
        if found is None:
            listed = self.git.check(*MODIFIED)
            found = {raw.decode("utf-8", "surrogateescape") for raw in listed.stdout.split(b"\0") if raw}
            if listed.stderr:
                found |= self._unseen()
            if not failed():
                self._modified = found
        return found

    def _unseen(self) -> set[str]:
        """The tracked paths that the disk shows no regular file at, those that git could not look at among them."""
        return {path for path, (mode, _) in self._index().items() if mode in _REGULAR_MODES
                and not clonefiles.regular(Path(self.git.worktree) / path)}

    def changes_under(self, prefixes: Iterable[str]) -> list[RawRecord]:
        """What differs under `prefixes` between the index and the disk, one record a path (`git diff-files --raw`):
        its paths, with those git could not look at (`modified`), answer for a file there, which then needs no listing of
        the whole tree (`_differs`)."""
        prefixes = tuple(prefixes)
        listed = self.git.check("diff-files", "--raw", "--no-renames", "--no-abbrev", "-z", "--", *prefixes)
        records = parse_raw(listed.stdout)
        changed = frozenset(record.path for record in records) | (self._unseen() if listed.stderr else set())
        self._changed_under.update({prefix.rstrip("/"): changed for prefix in prefixes})
        return records

    def _differs(self, path: str) -> bool:
        """Whether git finds the tracked `path` changed on the disk, from a listing this tree already read."""
        if self._modified is None:
            for folder in (ROOT, *(path[:at] for at, char in enumerate(path) if char == "/"), path):
                if folder in self._changed_under:
                    return path in self._changed_under[folder]
        return path in self.modified()

    def regular(self, path: str) -> bool:
        """A regular file of this tree: on the disk as one, and, when tracked, a regular file in the index."""
        if path == self.proposed:
            return True
        staged = self._index().get(path)
        return self._on_disk(path) and (staged is None or staged[0] in _REGULAR_MODES or self._differs(path))

    def _unchanged(self, path: str) -> str | None:
        """The index's blob id of a path git holds unmodified there (no buffer, no `diff-files` record)."""
        staged = self._index().get(path)
        if staged is None or path in self.overlay or self._differs(path):
            return None
        return staged[1]

    def blobs(self, paths: list[str]) -> dict[str, str]:
        """Blob ids as git would store each file (its path's filters and line-ending rules applied): the index's for a
        path it holds unmodified, else the id of the bytes `read_many` read and keeps, so a file's id and its bytes come
        from one read. A path that is no regular file of this tree has git hash what the disk holds there, refused as
        any git failure when it holds nothing."""
        found = self.committed_blobs(paths)
        absent = sorted({path for path, oid in found.items() if oid is None})
        hashed = dict(zip(absent, self.git.hashed_as_they_stand(absent))) if absent else {}
        self._hashed.update(hashed)
        return {path: found[path] or hashed[path] for path in paths}

    def committed_blobs(self, paths: list[str]) -> dict[str, str | None]:
        """The blob id of each of `paths` as git would commit it, None for a path that is no regular file of this tree
        and holds no editor buffer: the index's for a path it holds unmodified, read from no disk; for any other, the
        id of the bytes `read_many` read and keeps. The stamp's blobs (`check.stamp`, ADR-26.2.8): every later read of
        the tree judges the bytes the stamp names, never the disk again."""
        known = {path: self._hashed.get(path) or self._unchanged(path) for path in paths}
        read, hashed = self._committed_many([path for path, oid in known.items() if oid is None])
        return {path: known[path] or (hashed.get(path) or self._hashed[path] if read[path] is not None else None)
                for path in paths}

    def read(self, path: str) -> bytes | None:
        return self.read_many([path])[path]

    def read_many(self, paths: list[str]) -> dict[str, bytes | None]:
        """The bytes git would commit for each path, None for a path that is no regular file of this tree."""
        return self._committed_many(paths)[0]

    def _committed_many(self, paths: list[str]) -> tuple[dict[str, bytes | None], dict[str, str]]:
        """`read_many`'s bytes of each path, and the blob id git computed for each path it read whose bytes it
        converted or no index entry names; both kept unless the request's reader has failed (ADR-29.2.2)."""
        missing = sorted({path for path in paths if path not in self._committed})
        ownfiles.allow(self.git.worktree, *(path for path in missing if path.startswith(ownfiles.FOLDER)))
        committed: dict[str, bytes | None] = {}
        hashed: dict[str, str] = {}
        unchanged: dict[str, str] = {}
        computed: list[str] = []
        for path in missing:
            if path not in self.overlay and not self.regular(path):
                committed[path] = None
                continue
            oid = self._unchanged(path)
            if oid is None:
                if path not in self.overlay:
                    computed.append(path)
                continue
            data = self._disk(path)
            if data is None:
                committed[path] = None
            elif self.git.object_oid("blob", data) == oid:
                committed[path] = data
            else:
                unchanged[path] = oid
        if unchanged:
            found = self.git.read_objects(sorted(set(unchanged.values())))
            for path, oid in unchanged.items():
                committed[path] = found[oid][1] if found.get(oid) else None
        buffers = {path: self.overlay[path] for path in missing if path in self.overlay}
        disk = {path: self._disk(path) for path in computed}
        committed.update((path, None) for path, data in disk.items() if data is None)
        for path, (oid, data) in self.git.committed_bytes({path: data for path, data in disk.items()
                                                           if data is not None}, buffers).items():
            hashed[path] = oid
            committed[path] = data
        self._hashed.update(hashed)
        self._committed.update(committed)
        return {path: committed[path] if path in committed else self._committed[path] for path in paths}, hashed

    def _disk(self, path: str) -> bytes | None:
        """A regular file's bytes, read from the disk unless `shown` holds them, then held there: a path is read from
        the disk once per tree, for what it judges and what it shows alike; None when `shown` found no regular file, or
        a link took the file's place since. A file of Tessera's own is refused then (`ownfiles.held`)."""
        if path in self._shown:
            return self._shown[path]
        return self._shown.setdefault(path, ownfiles.held(self.git.worktree, path) if path.startswith(ownfiles.FOLDER)
                                      else clonefiles.read_regular(Path(self.git.worktree) / path))

    def followed(self, path: str) -> bytes | None:
        """The bytes of `path`, a file that Tessera names itself, the links of its folders followed and none at its own
        name (`ownfiles`), or the editor buffer overlaying that file; None when no file is there. Read once per tree: C1 reads the configuration file so (`config.worktree_files`), and a
        second judgement of the tree reads the bytes the first read (ADR-26.2.8). A regular file of the tree is read
        once for this, its judgement and its showing alike (`_disk`)."""
        if path not in self._followed:
            if not ownfiles.is_file(self.git.worktree, path):
                data = None
            elif path in self.overlay:
                data = self.overlay[path]
            else:
                data = self._disk(path) if self.regular(path) else ownfiles.held(self.git.worktree, path)
            return self._followed.setdefault(path, data)
        return self._followed[path]

    def shown(self, path: str) -> bytes | None:
        """The disk's bytes (an editor buffer's, when one overlays the path), for a read that only shows text; None
        where the tree holds no regular file. Read once per tree, so every reader of one tree (of one graph: the
        resolution of an address and the titles of a retired entry's successors, the spans and the documents, the
        lines a range or a position is measured on, a brief's mentions) gets the same bytes of a file, whatever the
        disk does meanwhile. Assigned only once read, the first assignment kept: two concurrent first reads may both
        read the disk, and every reader gets the one assigned first."""
        if path not in self._shown:
            if path in self.overlay:
                data = self.overlay[path]
            elif not self.regular(path):
                data = None
            else:
                return self._disk(path)
            return self._shown.setdefault(path, data)
        return self._shown[path]

    def differing_from(self, held: dict[str, str | None]) -> list[str]:
        """As for any tree; while no listing says which files changed, each whose bytes on the disk are not the blob's,
        so none is asked of git."""
        if self._modified is not None:
            return super().differing_from(held)
        return [path for path, oid in held.items() if (data := self.shown(path)) is None
                or self.git.object_oid("blob", data) != oid]

    def differing(self, paths: set[str]) -> list[str]:
        """The paths of `paths` whose bytes may differ from the index's: a `diff-files` record or an editor buffer."""
        return sorted((path for path in paths if path in self.modified() or path in self.overlay),
                      key=lambda path: path.encode("utf-8", "surrogateescape"))

    def rewritable(self, paths: list[str]) -> None:
        """Refuse an in-place rewrite of a file that a link leads out of the clone (`ownfiles`), and of one whose git
        conversion changes more than its line endings (`E-REWRITE-FILTER`): its locations, found in git's bytes, would not
        hold on the disk's."""
        ownfiles.allow_folders(self.git.worktree, paths)
        committed = self.read_many(paths)
        for path in sorted(paths, key=lambda name: name.encode("utf-8", "surrogateescape")):
            disk = self.shown(path)
            if disk is None or committed[path] is None:
                continue
            if committed[path] not in (disk, disk.replace(b"\r\n", b"\n")):
                raise fail("E-REWRITE-FILTER", path,
                           "git's conversion of this file changes more than its line endings, so a rewrite located in "
                           "the bytes git would commit cannot be applied to the bytes on the disk",
                           "a file whose conversion (clean filter, text, eol, core.autocrlf) changes line endings only",
                           "a conversion that changes other bytes (a clean filter or ident)",
                           "edit the citation by hand, then check it: tessr check --tree worktree")

    def untracked(self, prefix: str) -> list[str]:
        """The regular files under `prefix` the index holds no entry of, from this tree's listing (`files`), read once:
        the untracked files the stamp counts are the ones every later read of the tree finds (ADR-26.2.8)."""
        names = {path for path in self.files(prefix) if path in self._unindexed}
        if self.proposed is not None and self.proposed in self.files(prefix) and not self.tracked(self.proposed):
            names.add(self.proposed)
        return sorted(names, key=lambda path: path.encode("utf-8", "surrogateescape"))


def index_beneath(git: Git, tree: Tree) -> IndexTree:
    """The index beneath `tree`, a judged tree of kind `index` or `worktree`, read through `git`: its files the blobs
    of the index listing `tree` already read, so a request lists the index of a judged tree once (ADR-29.2.1)."""
    if isinstance(tree, (IndexTree, WorktreeTree)):
        beneath = IndexTree(git, "staged", tree.commit, tree.index_listing())
        beneath.older = INDEX if isinstance(tree, WorktreeTree) else None
        return beneath
    raise ValueError(f"a {tree.kind} tree has no index beneath it")


def read_index(git: Git) -> IndexListing:
    """The index's stage-0 entries and its unmerged paths, read by one `git ls-files`."""
    found = {}
    staged_above: dict[str, tuple[str, str]] = {}
    for record in git.check("ls-files", "-s", "-z").stdout.split(b"\0"):
        staged = _STAGED_RECORD.fullmatch(record) if record else None
        if staged is None:
            continue
        path = staged.group(4).decode("utf-8", "surrogateescape")
        version = (staged.group(1).decode("ascii"), staged.group(2).decode("ascii"))
        if staged.group(3) == b"0":
            found[path] = version
        else:
            staged_above.setdefault(path, version)
    return IndexListing(found, {path: version for path, version in staged_above.items() if path not in found})


def holder(git: Git, blob: str, under: str, *others: str) -> tuple[str, str] | None:
    """The path and the oldest commit of a branch, of `HEAD` or of the commits `others` that gave a file at or under the path `under` the bytes of
    `blob`; None where no commit did, as for bytes that the working tree alone holds."""
    tips = {head_commit(git), *git.refs("refs/heads/").values(), *git.refs("refs/remotes/").values(), *others} - {None}
    out = git.check("log", *sorted(tips), "--full-history", "--diff-merges=separate", "--root", "--raw", "--no-renames",
                    "--no-abbrev", "-z", "--format=%x01%H", f"--find-object={blob}", "--",
                    *_literal([under])).stdout if tips else b""
    for token in reversed(out.split(b"\x01")[1:]):
        for record in parse_raw(token.partition(b"\0")[2]):
            if record.new_blob == blob:
                return record.path, token[:token.index(b"\0")].decode("ascii")
    return None


def blobs_at(git: Git, commit: str, paths: Iterable[str]) -> dict[str, str]:
    """The blob that `commit` holds at each of `paths`, one it holds no file at left out."""
    held = git.object_ids([f"{commit}:{path}" for path in dict.fromkeys(paths)])
    return {question.split(":", 1)[1]: found[0] for question, found in held.items() if found is not None and found[1] == "blob"}


def versions_before(git: Git, commit: str, path: str, blob: Callable[[str], str | None],
                    reads: Callable[[str, str], bool]) -> dict[str, str]:
    """The newest version of the file at `path` in the history of `commit`, itself included, that `reads`, by its `blob`, with a
    commit that holds it: a history is read as if a version that a reader fails on were not there
    (ADR-40.2.5). None where no version reads, or where no file stood there before. A merge can have two, one
    of each side that changed the file, the first parent's first: none says alone what the merge held."""
    # The full history: a merge that kept one side's version that fails has a parent that git would leave out of it.
    listed = [line.split() for line in git.check("rev-list", "--full-history", "--parents", commit, "--", path).lines]
    above = {each: parents for each, *parents in listed}

    def reached(starts: Iterable[str], through: Callable[[str], bool]) -> list[str]:
        """Each commit met from `starts`, the nearest first, the parents asked of those `through` alone."""
        met, ahead = dict.fromkeys(starts), deque(starts)
        while ahead:
            each = ahead.popleft()
            for parent in above.get(each, ()) if through(each) else ():
                if parent not in met:
                    met[parent] = None
                    ahead.append(parent)
        return list(met)

    held = cache(blob)

    def fails(each: str) -> bool:
        return (found := held(each)) is not None and not reads(each, found)
    ends = [each for each in reached([line[0] for line in listed[:1]], fails) if not fails(each)]
    older = set(reached([parent for each in ends for parent in above.get(each, ())], lambda _: True)) if len(ends) > 1 else set()
    out: dict[str, str] = {}
    for each in ends:
        if each not in older and (found := held(each)) is not None:
            out.setdefault(found, each)
    return out


def head_commit(git: Git) -> str | None:
    return git.resolve("HEAD")


def merge_heads(git: Git) -> tuple[str, ...]:
    """The commits `MERGE_HEAD` names while a merge is in progress (one, or several for an octopus merge), read at
    `git rev-parse --git-path MERGE_HEAD`, the linked worktree's own; none when no merge is in progress."""
    return git.merge_heads()


def _literal(prefixes: list[str]) -> list[str]:
    """`prefixes` as literal pathspecs, matched as `by_prefix` matches them (a `*`, `?` or `[` of a path is no
    wildcard)."""
    return [Pathspec(f":(literal){prefix}") for prefix in prefixes]


def open_tree(git: Git, label: str, default_commit: str, overlay: dict[str, bytes] | None = None,
              proposed: str | None = None) -> Tree:
    """The judged tree a `--tree` value names: `default` (the desired-state coordinate), `worktree` (with the
    editor buffers of `overlay`, `proposed` among them), `staged`, or a revision."""
    if overlay and label != WORKTREE:
        raise fail("E-CLI-USAGE", "--tree", "editor buffers overlay the working tree only",
                   "--tree worktree with buffers", f"--tree {label} with {quantity(len(overlay), 'buffer', 'buffers')}",
                   "judge the working tree, or send no buffer")
    if label == DEFAULT:
        return _judged(CommitTree(git, DEFAULT, default_commit))
    if label == WORKTREE:
        return WorktreeTree(git, WORKTREE, head_commit(git), overlay, proposed)
    if label == STAGED:
        return IndexTree(git, STAGED, head_commit(git))
    commit = git.revision(label)
    if commit is None:
        raise fail("E-CLI-USAGE", "--tree", "the judged tree names no commit",
                   "default, worktree, staged or a revision of this clone", f'"{label}"',
                   "pass --tree default, worktree, staged or an existing revision")
    return _judged(CommitTree(git, label, commit))


def _judged(tree: Tree) -> Tree:
    tree.older = None
    return tree


def has_grafts(git: Git) -> bool:
    return bool(git.view().grafted())


def shallow_commits(git: Git) -> frozenset[str]:
    """The commits whose parents this clone's `shallow` file hides, as the request's object view holds it."""
    return git.view().cut()


def holds_start(git: Git, start: str | None) -> bool:
    """Whether this clone holds the horizon `start`: a shallow clone cut above it does not. False where none is declared."""
    return start is not None and git.has_commit(start)


def history_cut(git: Git, tip: str | None, start: str | None) -> str | None:
    """Why the history from `tip` down to the horizon `start` may stop short (ADR-6.2): `grafts` or `shallow`, None when
    it is whole. Only the commits of `git rev-list <tip> ^<start>` count, or of `git rev-list <tip>` with no horizon
    (`beyond_horizon`): one a graft names, one listed in `.git/shallow`; and a declared horizon must be held. With no tip, it
    is the clone's whole history that must be whole (`has_grafts`, `Git.is_shallow`). A replace ref cuts nothing (ADR-5.2). A
    clone fetched down to the horizon is whole, and so is one where the Ledgers' refs alone are cut."""
    whole = "grafts" if has_grafts(git) else ("shallow" if git.is_shallow() else None)
    if whole is None or tip is None or start is not None and not holds_start(git, start):
        return whole
    walked = beyond_horizon(git, tip, start)
    if walked & git.view().grafted().keys():
        return "grafts"
    return "shallow" if walked & shallow_commits(git) else None


def beyond_horizon(git: Git, tip: str, start: str | None) -> set[str]:
    """The commits of `git rev-list <tip> ^<start>`: every commit a read from `tip` down to the horizon may reach, or down to
    the first commit with no horizon."""
    return set(git.check("rev-list", tip, *((f"^{start}",) if start is not None else ())).text.split())


def shallow_short_of(git: Git, tip: str | None, start: str | None) -> bool:
    """Whether this clone's shallow boundary cuts the history from `tip` down to the horizon `start` (ADR-6.2): any
    shallow clone with no horizon or no tip, or whose horizon it does not hold; else whether a commit `.git/shallow`
    lists is one of `beyond_horizon`. A clone fetched down to the horizon is not short."""
    if not git.is_shallow():
        return False
    if tip is None or not holds_start(git, start):
        return True
    return bool(beyond_horizon(git, tip, start) & shallow_commits(git))


def symlink(git: Git, path: str) -> bool:
    return clonefiles.is_link(Path(git.worktree) / path)
