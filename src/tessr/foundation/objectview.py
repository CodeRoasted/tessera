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
from .runtime import read_bytes, remove, remove_tree, rename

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


_WRITTEN: set[Path] = set()
"""The views this process wrote, or found equal to what it would have written."""
_MAKING = threading.Lock()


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


def _cut(path: Path) -> bytes | None:
    return read_bytes(path) if path.is_file() else None


def _holds(path: Path, files: dict[str, bytes]) -> bool:
    """Whether `path` is a view of exactly `files`, with `refs/` empty and no link in it."""
    held, folders = set(), set()
    for directory, below, names in os.walk(path):
        for name, found in [*((name, folders) for name in below), *((name, held) for name in names)]:
            item = Path(directory) / name
            if item.is_symlink():
                return False
            found.add(item.relative_to(path).as_posix())
    return (not path.is_symlink() and held == set(files) and "refs" in folders
            and all(read_bytes(path / name) == data for name, data in files.items()))


def _write(path: Path, files: dict[str, bytes]) -> None:
    """The view written beside `path`, then renamed into place; one another process put there meanwhile is kept."""
    made = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
    if made.exists():
        remove_tree(made)
    for directory in (made, made / "refs"):
        directory.mkdir()
    for name, data in files.items():
        (made / name).parent.mkdir(exist_ok=True)
        (made / name).write_bytes(data)
    try:
        rename(made, path)
    except OSError:
        remove_tree(made)
        if not _holds(path, files):
            raise


def current(store: Store) -> View:
    """The view of `store` as its repository's `shallow` and `info/grafts` stand, written at its first use in this
    process, which trusts none it finds: one that is not exactly what it would write is replaced."""
    shallow, grafts = _cut(store.shallow), _cut(store.grafts)
    files = _files(store.object_format, shallow, grafts)
    digest = _digest(files)
    folder = store.git_dir.joinpath(*FOLDER)
    view = View(folder / digest, digest, shallow, grafts)
    if view.path in _WRITTEN and view.path.is_dir():
        return view
    with _MAKING:
        if not _holds(view.path, files):
            try:
                for parent in (folder.parent, folder):
                    parent.mkdir(exist_ok=True)
            except FileNotFoundError as exc:
                raise fail("E-GIT", str(store.git_dir), "the git directory of this repository is gone",
                           "a git directory", "nothing", "run the command inside the clone, where it is now") from exc
            if view.path.is_symlink() or view.path.is_file():
                remove(view.path)
            elif view.path.is_dir():
                remove_tree(view.path)
            _write(view.path, files)
        _WRITTEN.add(view.path)
    return view


def clear(git_dir: Path) -> None:
    """Delete every view of the repository at `git_dir`, for the engine at its start, which holds the clone's lock."""
    folder = git_dir.joinpath(*FOLDER)
    with _MAKING:
        _WRITTEN.difference_update([path for path in _WRITTEN if path.parent == folder])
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
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return env
