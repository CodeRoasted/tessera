"""The object view (ADR-29.2.5): a git directory of Tessera's own, through which git answers about a repository's
objects and finds no setting, ref or attribute of it. It lies under the repository's git directory, at
`tessera/view/<digest>/`, the digest of its files, so other bytes in `shallow` or `info/grafts` make another view and a
view never changes. A view belongs to one object store: the clone's, or that of a Scope."""

from __future__ import annotations

import base64
import filecmp
import hashlib
import os
import re
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from .errors import fail
from .gitio import ALTERNATES_ENV, ELSEWHERE, read_private
from .runtime import extended, move, remove, remove_tree, rename, unwritten, write_atomic

FOLDER = ("tessera", "view")
"""Where a repository's views lie, under its git directory."""
SHALLOW = "shallow"
GRAFTS = "info/grafts"
_NAMED = 5
"""How many bytes of its digest name a view, in 8 characters. Git for Windows reads a repository's `config` before it takes
a path of 260 characters, so the path of a view adds as few as it can to its store's."""
_KEPT = (ALTERNATES_ENV, "GIT_TRACE", "GIT_ALLOC_LIMIT")
_HEAD = b"ref: refs/heads/none\n"
_PACKS = "objects/pack"
TEMPORARY = "tmp_"
"""What the name of a file that git's own upkeep deletes starts with, in a folder of packs."""
_CONFIG = """[core]
\trepositoryformatversion = 1
\tbare = true
\tlongPaths = true
\tattributesFile = /dev/null
\tcommitGraph = false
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
    """One object view: its directory, the folder above it that git starts in, its digest, and the repository's `shallow` and `info/grafts` as it copies them,
    None for a file the repository does not hold."""

    path: Path
    within: Path
    digest: str
    shallow: bytes | None
    grafts: bytes | None

    def cut(self) -> frozenset[str]:
        """The commits whose parents `shallow` hides. Git reads an id in capitals as the same id, here and in `grafted`."""
        return frozenset((self.shallow or b"").decode("ascii", "replace").lower().split())

    def grafted(self) -> dict[str, list[str]]:
        """The parents that each line of `info/grafts` gives its commit."""
        lines = (self.grafts or b"").decode("ascii", "replace").lower().splitlines()
        return {named[0]: named[1:] for line in lines if not line.startswith("#") and (named := line.split())}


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


def _name_of(digest: str) -> str:
    return base64.b32encode(bytes.fromhex(digest)[:_NAMED]).decode("ascii").lower()


def _write(path: Path, files: dict[str, bytes]) -> None:
    """The view written beside `path`, then renamed into place; one written there meanwhile is kept. Post: the view is at
    `path`, whole; or `Unwritten`, and nothing of it is left."""
    made = _apart(path.parent, path.name)
    try:
        try:
            _lay(made, files)
            rename(made, extended(path))
        except BaseException:
            if made.is_dir():
                remove_tree(made)
            raise
    except OSError as refusal:
        if not extended(path).is_dir():
            raise unwritten(path, refusal) from refusal


def _apart(folder: Path, name: str) -> Path:
    """A folder in `folder` that this thread alone makes, as this process writes it (`extended`)."""
    return extended(folder) / f".{name}.{os.getpid()}.{threading.get_ident()}"


def _lay(made: Path, files: dict[str, bytes]) -> None:
    """A git directory with no ref, made at `made` of `files`."""
    for directory in (made, made / "refs"):
        directory.mkdir()
    for name, data in files.items():
        (made / name).parent.mkdir(exist_ok=True)
        write_atomic(made / name, data, sync=False)


def current(store: Store, folder: Path | None = None) -> View:
    """The view, in `folder` or among the repository's own, of `store` as its repository's `shallow` and `info/grafts`
    stand, written at its first use. The engine deletes at its start every view it finds (`clear`), so one that is there is its own."""
    shallow, grafts = read_private(store.shallow), read_private(store.grafts)
    files = _files(store.object_format, shallow, grafts)
    digest = _digest(files)
    within, folder = (store.git_dir, store.git_dir.joinpath(*FOLDER)) if folder is None else (folder, folder)
    view = View(folder / _name_of(digest), within, digest, shallow, grafts)
    if extended(view.path).is_dir():
        return view
    try:
        for parent in (folder.parent, folder):
            extended(parent).mkdir(exist_ok=True)
    except FileNotFoundError as exc:
        raise fail("E-GIT", str(store.git_dir), "the git directory of this repository is gone",
                   "a git directory", "nothing", "run the command inside the clone, where it is now") from exc
    _write(view.path, files)
    return view


def name(view: View, head: str | None, refs: Mapping[str, str]) -> None:
    """The commit `head` and the ids of `refs`, by full name, given to `view`, one that a single question is asked in: every
    other view names none."""
    if head is not None:
        write_atomic(extended(view.path / "HEAD"), f"{head}\n".encode("ascii"), sync=False)
    write_atomic(extended(view.path / "packed-refs"), "".join(f"{oid} {ref}\n" for ref, oid in refs.items())
                 .encode("utf-8", "surrogateescape"), sync=False)


def clear(git_dir: Path) -> None:
    """Delete every view of the repository at `git_dir`, for the engine at its start, which holds the clone's lock."""
    folder = extended(git_dir.joinpath(*FOLDER))
    if folder.is_symlink() or folder.is_file():
        remove(folder)
    elif folder.is_dir():
        remove_tree(folder)


def environment(inherited: Mapping[str, str], view: View, objects: str, top: Path) -> dict[str, str]:
    """What git starts in, in the folder `view.within`, to read `objects` through `view`: `inherited` less every variable
    whose name starts with `GIT_`, save the one that says only where other objects are, counted from `top`, those of
    git's trace, and the limit of its memory (`_KEPT`)."""
    env = {name: value for name, value in inherited.items()
           if not name.upper().startswith("GIT_") or name.upper().startswith(_KEPT)}
    env.update(LC_ALL="C", GIT_DIR=str(view.path.relative_to(view.within)), GIT_OBJECT_DIRECTORY=objects, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1")
    if ALTERNATES_ENV in env:
        env[ALTERNATES_ENV] = _counted(env[ALTERNATES_ENV], os.path.abspath(top))
    return env


def named_from(folder: Path, path: Path) -> tuple[Path, str]:
    """`folder`, and the name of the repository at `path` for a git that starts there: git for Windows refuses a `GIT_DIR`
    of more than 220 characters, so a relative one, or in full where that is shorter. `folder` is given free of links
    where the name leaves it, since `..` goes up from where a link leads."""
    if path.is_relative_to(folder):
        return folder, str(path.relative_to(folder))
    real = Path(os.path.realpath(folder))
    try:
        name = os.path.relpath(os.path.realpath(path), real)
    except ValueError:  # another drive of Windows
        return folder, str(path)
    return (real, name) if len(name) < len(str(path)) else (folder, str(path))


# -- a fetch apart (ADR-29.2.5) ------------------------------------------------------------------------------------

@contextmanager
def fetching(store: Store, view: View) -> Iterator[Path]:
    """An empty repository beside `view`, cut where it is, for one `git fetch` of objects that `store` lacks: nothing
    damaged is in its reach. It is gone when the block ends; an engine that starts deletes one that was left."""
    made = _apart(view.path.parent, "fetch")
    try:
        try:
            _lay(made, _files(store.object_format, view.shallow, None))
            (made / _PACKS).mkdir(parents=True)
        except OSError as refusal:
            raise unwritten(view.path.parent / made.name, refusal) from refusal
        yield view.path.parent / made.name
    finally:
        if made.is_dir():
            remove_tree(made)


def fetch_environment(inherited: Mapping[str, str], named: str) -> dict[str, str]:
    """What a `git fetch` into the repository `named` starts in: `inherited`, with its login, and no way to another."""
    return {**{name: value for name, value in inherited.items() if name.upper() not in ELSEWHERE}, "GIT_DIR": named}


def take(made: Path, objects: Path, object_format: str) -> None:
    """The packs fetched into `made` moved into the store `objects`, each index last, so that git never finds half a
    pack there. No file of the store is replaced: a pack whose name is taken goes by the checksum at its own end, and one
    that an earlier move left without its index is completed."""
    made, objects = extended(made), extended(objects)
    digest_bytes = hashlib.new(object_format).digest_size
    for pack in sorted((made / _PACKS).glob("pack-*.pack")):
        name = pack.stem
        if _taken(objects, name, pack):
            with open(pack, "rb") as file:
                file.seek(-digest_bytes, os.SEEK_END)
                name = f"pack-{file.read().hex()}"
            if _taken(objects, name, pack):
                continue
        for file in sorted(pack.parent.glob(f"{pack.stem}.*"), key=lambda path: path.suffix == ".idx"):
            target = objects / "pack" / f"{name}{file.suffix}"
            if not os.path.lexists(target):
                move(file, target, TEMPORARY)


def _taken(objects: Path, name: str, pack: Path) -> bool:
    """Whether the store holds a pack `name` that is not the first half of `pack`: the same bytes, and no index."""
    held = objects / "pack" / f"{name}.pack"
    if os.path.lexists(held.with_suffix(".idx")):
        return True
    return os.path.lexists(held) and not (held.is_file() and filecmp.cmp(held, pack, shallow=False))


def alternate(path: str) -> str:
    """`path` as one entry of `GIT_ALTERNATE_OBJECT_DIRECTORIES`: in double quotes where it holds the separator."""
    if os.pathsep not in path and not path.startswith('"'):
        return path
    return f'"{_escaped(path)}"'


def _escaped(path: str) -> str:
    return path.replace("\\", "\\\\").replace('"', '\\"')


_ENTRY = re.compile(rf'("(?:[^"\\]|\\.)*"(?={re.escape(os.pathsep)}|\Z)|[^{re.escape(os.pathsep)}]*)({re.escape(os.pathsep)}|\Z)')
"""One entry of `GIT_ALTERNATE_OBJECT_DIRECTORIES`, in double quotes or not, and the separator after it."""


def _counted(entries: str, top: str) -> str:
    """The folders of `entries`, as `GIT_ALTERNATE_OBJECT_DIRECTORIES` holds them, each relative one counted from `top`,
    where git counts it when it starts there. An entry that starts with `#` is a comment to git."""
    def counted(found: re.Match[str]) -> str:
        entry, end = found.groups()
        if not entry or entry.startswith("#"):
            return entry + end
        if entry.startswith('"') and entry.endswith('"') and len(entry) > 1:
            return f'"{os.path.join(_escaped(top), entry[1:-1])}"{end}'
        return alternate(os.path.join(top, entry)) + end if not os.path.isabs(entry) else entry + end
    return _ENTRY.sub(counted, entries)
