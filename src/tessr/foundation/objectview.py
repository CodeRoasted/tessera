"""The object view (ADR-29.2.5): a git directory of Tessera's own, through which git answers about a repository's
objects and finds no setting, ref or attribute of it. It lies under the repository's git directory, at
`tessera/view/<digest>/`, the digest of its files, so other bytes in `shallow` or `info/grafts` make another view and a
view never changes. A view belongs to one object store: the clone's, or that of a Scope."""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from .errors import fail
from .gitio import read_private
from .runtime import remove, remove_tree, rename, unwritten, write_atomic

FOLDER = ("tessera", "view")
"""Where a repository's views lie, under its git directory."""
SHALLOW = "shallow"
GRAFTS = "info/grafts"
_KEPT = ("GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_TRACE")
_HEAD = b"ref: refs/heads/none\n"
_CONFIG = """[core]
\trepositoryformatversion = 1
\tbare = true
\tlongPaths = true
\tattributesFile = /dev/null
[extensions]
\tobjectFormat = {object_format}
"""


class Store(NamedTuple):
    """An object store and where its repository keeps what its view is made from."""

    git_dir: Path
    objects: Path
    shallow: Path
    grafts: Path
    object_format: str


class View(NamedTuple):
    """One object view: its directory, its digest, and the repository's `shallow` and `info/grafts` as it copies them,
    None for a file the repository does not hold."""

    path: Path
    digest: str
    shallow: bytes | None
    grafts: bytes | None


def _files(object_format: str, shallow: bytes | None, grafts: bytes | None) -> dict[str, bytes]:
    """Every file of a view, by its path in it."""
    files = {"HEAD": _HEAD, "config": _CONFIG.format(object_format=object_format).encode("ascii")}
    if shallow is not None:
        files[SHALLOW] = shallow
    if grafts is not None:
        files[GRAFTS] = grafts
    return files


def _digest(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(f"{name} {len(files[name])}\n".encode("ascii") + files[name])
    return digest.hexdigest()


def _write(path: Path, files: dict[str, bytes]) -> None:
    """The view written beside `path`, then renamed into place; one written there meanwhile is kept. Post: the view is at
    `path`, whole; or `Unwritten`, and nothing of it is left."""
    made = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
    try:
        try:
            for directory in (made, made / "refs"):
                directory.mkdir()
            for name, data in files.items():
                (made / name).parent.mkdir(exist_ok=True)
                write_atomic(made / name, data, sync=False)
            rename(made, path)
        except BaseException:
            if made.is_dir():
                remove_tree(made)
            raise
    except OSError as refusal:
        if not path.is_dir():
            raise unwritten(path, refusal) from refusal


def current(store: Store) -> View:
    """The view of `store` as its repository's `shallow` and `info/grafts` stand, written at its first use. The engine
    deletes at its start every view it finds (`clear`), so one that is there is its own."""
    shallow, grafts = read_private(store.shallow), read_private(store.grafts)
    files = _files(store.object_format, shallow, grafts)
    digest = _digest(files)
    folder = store.git_dir.joinpath(*FOLDER)
    view = View(folder / digest, digest, shallow, grafts)
    if view.path.is_dir():
        return view
    try:
        for parent in (folder.parent, folder):
            parent.mkdir(exist_ok=True)
    except FileNotFoundError as exc:
        raise fail("E-GIT", str(store.git_dir), "the git directory of this repository is gone",
                   "a git directory", "nothing", "run the command inside the clone, where it is now") from exc
    _write(view.path, files)
    return view


def clear(git_dir: Path) -> None:
    """Delete every view of the repository at `git_dir`, for the engine at its start, which holds the clone's lock."""
    folder = git_dir.joinpath(*FOLDER)
    if folder.is_symlink() or folder.is_file():
        remove(folder)
    elif folder.is_dir():
        remove_tree(folder)


def environment(inherited: Mapping[str, str], view: View, objects: str) -> dict[str, str]:
    """What git starts in to read `objects` through `view`: `inherited` less every variable whose name starts with
    `GIT_`, save the one that says only where other objects are and those of git's trace (`_KEPT`)."""
    env = {name: value for name, value in inherited.items()
           if not name.upper().startswith("GIT_") or name.upper().startswith(_KEPT)}
    env.update(LC_ALL="C", GIT_DIR=str(view.path), GIT_OBJECT_DIRECTORY=objects, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1")
    return env
