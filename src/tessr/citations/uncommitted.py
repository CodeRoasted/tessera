"""The text not yet committed, as a commit git blames in the object view (ADR-29.2.5): the index's tree with the judged
text of each file, a file a merge leaves unresolved kept with the first version the index holds, its parents the
commit of `HEAD` and those a merge in progress names. Its objects lie in a folder of their own, which git reads
beside the clone's store, deleted once the blames have run."""

from __future__ import annotations

import zlib
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, NamedTuple

from ..foundation.gitio import Git, scratch_directory
from ..foundation.runtime import write_atomic
from ..registries.trees import IndexTree, WorktreeTree

_FOLDER_MODE = "40000"
_WRITTEN = "judged tree <> 4102444800 +0000"
"""Who wrote the commit, and when: later than any commit of a history, as text not yet committed is."""


class Uncommitted(NamedTuple):
    """The commit of a judged tree's text, and the repository as git reads it with that commit's objects."""

    git: Git
    commit: str


class _Folder:
    """One folder of the commit's tree: its files, (mode, object id) by name, and its folders."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[str, str]] = {}
        self.folders: dict[str, _Folder] = {}
        self.oid = ""
        self.data = b""

    def put(self, path: str, mode: str, oid: str) -> None:
        """The file at `path`, in place of whatever was there, a file where it needs a folder included."""
        folder = self
        *parents, name = path.split("/")
        for parent in parents:
            folder.files.pop(parent, None)
            folder = folder.folders.setdefault(parent, _Folder())
        folder.folders.pop(name, None)
        folder.files[name] = (mode, oid)

    def seal(self, git: Git) -> None:
        """This folder's tree object and those beneath it computed, in git's order: a folder sorts as its name and
        `/`."""
        for folder in self.folders.values():
            folder.seal(git)
        entries = [(_encoded(name), mode, oid) for name, (mode, oid) in self.files.items()]
        entries += [(_encoded(name) + b"/", _FOLDER_MODE, folder.oid) for name, folder in self.folders.items()]
        self.data = b"".join(mode.lstrip("0").encode("ascii") + b" " + name.removesuffix(b"/") + b"\0" + bytes.fromhex(oid)
                             for name, mode, oid in sorted(entries))
        self.oid = git.object_oid("tree", self.data)


def _encoded(name: str) -> bytes:
    return name.encode("utf-8", "surrogateescape")


def _write(objects: Path, oid: str, kind: str, data: bytes) -> None:
    folder = objects / oid[:2]
    folder.mkdir(exist_ok=True)
    write_atomic(folder / oid[2:], zlib.compress(kind.encode("ascii") + b" %d\0" % len(data) + data, 1), sync=False)


@contextmanager
def committed(git: Git, tree: IndexTree | WorktreeTree, paths: list[str], tips: tuple[str, ...]
              ) -> Iterator[Uncommitted]:
    """The commit of `tree`, a staged or working tree over a commit, with its text of each of `paths`, on `tips`, the
    commit of `HEAD` and those that a merge in progress names; gone when the block ends."""
    root = _Folder()
    listing = tree.index_listing()
    listed = {**listing.unmerged, **listing.entries}
    for path, (mode, oid) in listed.items():
        root.put(path, mode, oid)
    texts = {}
    for path, data in tree.read_many(paths).items():
        if data is None:
            continue
        mode, held = listed.get(path, ("100644", None))
        oid = git.object_oid("blob", data)
        if oid != held:
            texts[oid] = data
        root.put(path, mode, oid)
    root.seal(git)
    parents = "".join(f"parent {parent}\n" for parent in dict.fromkeys(tips))
    commit = f"tree {root.oid}\n{parents}author {_WRITTEN}\ncommitter {_WRITTEN}\n\njudged\n".encode("ascii")
    commit_oid = git.object_oid("commit", commit)
    with scratch_directory() as scratch:
        objects = Path(scratch)
        for oid, data in texts.items():
            _write(objects, oid, "blob", data)
        folders = {root.oid: root}
        while folders:
            held = git.stored(sorted(folders))
            lacked = [folder for oid, folder in folders.items() if oid not in held]
            for folder in lacked:
                _write(objects, folder.oid, "tree", folder.data)
            folders = {below.oid: below for folder in lacked for below in folder.folders.values()}
        _write(objects, commit_oid, "commit", commit)
        yield Uncommitted(git.beside(scratch), commit_oid)
