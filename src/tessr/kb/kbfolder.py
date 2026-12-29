"""The knowledge folder (ADR-30.2.7): where it is, which files of it are imported, and where its engine keeps what it
writes. The folder itself is never written; it may be a read-only mount.

The engine serves the folder `--kb <dir>` names on the command first, wherever it starts, inside a clone too. Outside a
clone it serves, in this order: the folder `TESSR_KB_DIR` names, else the clone found below the working directory
(ADR-37.2.3, the caller's), else `.tessera/kb/` in the working directory or its nearest ancestor that holds one.

A folder is read from where `opened` opened it, judged by `foundation.walk` (ADR-40.2.9), which a command
that reaches no knowledge folder never loads."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import TYPE_CHECKING

from ..foundation import clonefiles, runtime
from ..foundation.errors import fail

if TYPE_CHECKING:
    from ..foundation.walk import Folder, Way

ENV = "TESSR_KB_DIR"
DEFAULT = ".tessera/kb"
"""The knowledge folder a directory holds when no option and no variable names one."""
TRUST_FILE = "trust.toml"
SUFFIX = ".kb.zip"
ID_DIGITS = 16
ASKED: dict[Path, tuple[Path, Path | None]] = {}
"""What each knowledge folder that this process read was asked for as, by its resolved path: the path to it, and the folder
that it was found in, None for one that a person named. A call judges that way again, never the end that it had."""


def named(environ: dict[str, str]) -> Path | None:
    """The folder `TESSR_KB_DIR` names; None when it names none."""
    chosen = environ.get(ENV)
    return Path(chosen) if chosen else None


def _found(holder: Path) -> Way | None:
    from ..foundation import walk

    return walk.found(str(holder), *DEFAULT.split("/"), read_of)


def read_of(folder: Path) -> list[Path]:
    """The files that an engine reads of `folder`: its trust file, and each Knowledge base file with its signature."""
    from .verify import signature_path  # here: it reads this module

    return [folder / TRUST_FILE, *(each for name in clonefiles.names(folder) if name.endswith(SUFFIX)
                                   for each in (folder / name, signature_path(folder / name)))]


def holder(cwd: Path) -> Path | None:
    """`cwd` or its nearest ancestor at whose `.tessera/kb` something stands, judged (`walk.found`); None when none is."""
    for directory in (cwd, *cwd.parents):
        try:
            os.lstat(directory / DEFAULT.split("/")[0])
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            pass  # `found` refuses it, in the system's words
        if _found(directory) is not None:
            return directory
    return None


def entered(folder: Path, holder: Path | None = None) -> Folder:
    """`opened`, refused where no folder stands there."""
    found = opened(folder, holder)
    if found is None:
        raise fail("E-CLI-USAGE", str(folder), "the knowledge folder is no directory", "a directory holding "
                   "*.kb.zip files and their trust.toml", str(folder),
                   f"name the knowledge folder with --kb <dir> or {ENV}")
    return found


def opened(folder: Path, holder: Path | None = None) -> Folder | None:
    """The knowledge folder `folder` open, None where none stands there; refused where a link of a git working tree is on the
    way to it or in the place of its trust file. `holder`: the folder that it was found in and nobody named, which must
    still lead to it, and whose owner is then judged."""
    from ..foundation import walk

    if holder is not None:
        way = _found(holder)
        if way is None or way.path != resolved(folder) and walk.DESCRIPTORS:
            return None
    else:
        try:
            way = walk.walk(folder)
        except OSError:
            return None
        walk.refuse_links(way, walk.FOLDER)
    if way.folder is not None:
        try:
            walk.inside(way.folder, TRUST_FILE, walk.TEXT)
        except OSError:
            pass  # a folder closed to this account: its reader says so
    return way.folder


def resolved(folder: Path | Folder) -> str:
    """The folder's path, every link resolved: what names it in its engine's proofs and in its cache's id. An open one has
    its own: resolved again, the path could lead to another folder by now."""
    if not isinstance(folder, Path):
        if folder.fd is not None:
            return folder.path
        folder = Path(folder.path)
    return Path(os.path.realpath(folder)).as_posix()


def cache_root(environ: dict[str, str]) -> Path:
    """The user's cache directory: `%LOCALAPPDATA%` on Windows, else `$XDG_CACHE_HOME`, else `~/.cache`."""
    if os.name == "nt" and environ.get("LOCALAPPDATA"):
        return Path(environ["LOCALAPPDATA"])
    if environ.get("XDG_CACHE_HOME"):
        return Path(environ["XDG_CACHE_HOME"])
    return Path(os.path.expanduser("~")) / ".cache"


def told_tree() -> str | None:
    """`walk.git_tree`, where git was asked already."""
    from ..foundation import walk

    return walk.git_tree() if runtime.TREE else None


def cache_dir(folder: Path | Folder, environ: dict[str, str]) -> Path:
    """Where the engine of `folder` keeps its `engine.json` and its import cache: `tessera/kb/<id>/` under the user's
    cache directory, `<id>` the first 16 hexadecimal digits of the SHA-256 of the folder's resolved path. A command to which
    git gives a working tree with no `.git` has an engine of its own: another's judged the links by no tree."""
    named = "\0".join(filter(None, (resolved(folder), told_tree())))
    identity = hashlib.sha256(named.encode("utf-8", "surrogateescape")).hexdigest()[:ID_DIGITS]
    return cache_root(environ) / "tessera" / "kb" / identity


def opened_cache(folder: Path | Folder, environ: dict[str, str]) -> Folder | None:
    """`cache_dir` open, for the client and the engine that write there: judged, and made where it is not there. None on
    Windows."""
    if os.name == "nt":
        return None
    from ..foundation import walk

    root = cache_root(environ)
    return walk.enter_cache(str(root), cache_dir(folder, environ).relative_to(root).parts)


def names(folder: Folder) -> list[str]:
    """The name of every `*.kb.zip` of the open folder, not below it, in the order of their bytes, whatever stands there."""
    from ..foundation import walk

    return sorted((name for name in walk.names(folder) if name.endswith(SUFFIX)), key=os.fsencode)


def file(folder: Folder, name: str) -> bytes | None:
    """The bytes of the Knowledge base file `name` of the open folder; None where no file stands there."""
    from ..foundation import walk

    way = walk.inside(folder, name, walk.FILE)
    return walk.read(way) if way.found is not None and stat.S_ISREG(way.found.st_mode) else None


def signature(folder: Folder, name: str) -> bytes | None:
    """The bytes of the signature beside the file `name`; None where nothing stands there."""
    from ..foundation import walk
    from .verify import beside

    return beside(Path(name), lambda sig: walk.read(walk.inside(folder, sig.name, walk.FILE), walk.SIGNATURE_BYTES))
