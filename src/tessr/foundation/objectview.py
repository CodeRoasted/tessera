"""The object view (ADR-29.2.5): a git directory of Tessera's own, through which git answers about a repository's
objects and finds no setting, ref or attribute of it. It lies under the repository's git directory, at
`tessera/view/<digest>/`, the digest of its files, so other bytes in `shallow` or `info/grafts` make another view and a
view never changes. A view belongs to one object store: the clone's, or that of a Scope."""

from __future__ import annotations

import hashlib
import os
import stat
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from . import clonefiles
from .errors import fail
from .gitio import read_private
from .opened import is_root, make_folder, spot
from .runtime import remove, remove_tree, rename, write_fresh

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


def write(path: Path, files: dict[str, bytes], folders: tuple[str, ...] = ("refs",)) -> None:
    """The view, or the empty store, written beside `path`, then renamed into place; one written there meanwhile is kept."""
    made = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
    if is_root():
        remove_tree(made, quiet=True)
    for directory in (made, *(made / name for name in folders)):
        make_folder(directory, parents=False)
    for name, data in files.items():
        make_folder((made / name).parent, parents=False)
        write_fresh(made / name, data)
    try:
        rename(made, path)
    except OSError:
        remove_tree(made)
        if not clonefiles.is_folder(path):
            raise


def current(store: Store) -> View:
    """The view of `store` as its repository's `shallow` and `info/grafts` stand, written at its first use. The engine
    deletes at its start every view it finds (`clear`), so one that is there is its own."""
    shallow, grafts = read_private(store.shallow), read_private(store.grafts)
    files = _files(store.object_format, shallow, grafts)
    digest = _digest(files)
    folder = store.git_dir.joinpath(*FOLDER)
    view = View(folder / digest, digest, shallow, grafts)
    if _is_there(view.path):
        return view
    try:
        for parent in (folder.parent, folder):
            make_folder(parent, parents=False)
    except FileNotFoundError as exc:
        raise fail("E-GIT", str(store.git_dir), "the git directory of this repository is gone",
                   "a git directory", "nothing", "run the command inside the clone, where it is now") from exc
    write(view.path, files)
    return view


def _is_there(path: Path) -> bool:
    """Whether the view at `path` is written. Root uses one of its own alone: another account's is deleted."""
    if not is_root():
        return path.is_dir()
    try:
        with spot(path) as at:
            found = at.stat()
    except FileNotFoundError:
        return False
    if found is None or stat.S_ISDIR(found.st_mode) and found.st_uid == 0:
        return found is not None
    remove_tree(path) if stat.S_ISDIR(found.st_mode) else remove(path)
    return False


def clear(git_dir: Path) -> None:
    """Delete every view of the repository at `git_dir`, for the engine at its start, which holds the clone's lock."""
    folder = git_dir.joinpath(*FOLDER)
    if clonefiles.is_link(folder) or clonefiles.is_file(folder):
        remove(folder)
    elif clonefiles.is_folder(folder):
        try:
            remove_tree(folder)
        except PermissionError:  # a view of root's, which its owner alone can empty: moved aside, and read by nobody
            at = 1
            while clonefiles.stands(aside := folder.with_name(f".{folder.name}.{at}")):
                at += 1
            rename(folder, aside)


def environment(inherited: Mapping[str, str], view: View, objects: str) -> dict[str, str]:
    """What git starts in to read `objects` through `view`: `inherited` less every variable whose name starts with
    `GIT_`, save the one that says only where other objects are and those of git's trace (`_KEPT`)."""
    env = {name: value for name, value in inherited.items()
           if not name.upper().startswith("GIT_") or name.upper().startswith(_KEPT)}
    env.update(LC_ALL="C", GIT_DIR=str(view.path), GIT_OBJECT_DIRECTORY=objects, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return env
