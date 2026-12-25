"""The knowledge folder (ADR-30.2.7): where it is, which files of it are imported, and where its engine keeps what it
writes. The folder itself is never written; it may be a read-only mount.

The engine serves the folder `--kb <dir>` names on the command first, wherever it starts, inside a clone too. Outside a
clone it serves, in this order: the folder `TESSR_KB_DIR` names, else the clone found below the working directory
(ADR-37.2.3, the caller's), else `.tessera/kb/` in the working directory or its nearest ancestor that holds one."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable
from pathlib import Path

from ..foundation import clonefiles, cloneowner
from ..foundation.opened import is_root, lent

ENV = "TESSR_KB_DIR"
DEFAULT = ".tessera/kb"
"""The knowledge folder a directory holds when no option and no variable names one."""
TRUST_FILE = "trust.toml"
SUFFIX = ".kb.zip"
ID_DIGITS = 16


def named(environ: dict[str, str]) -> Path | None:
    """The folder `TESSR_KB_DIR` names; None when it names none."""
    chosen = environ.get(ENV)
    return Path(chosen) if chosen else None


def held(cwd: Path, allow: Callable[[Path], None]) -> Path | None:
    """`.tessera/kb/` in `cwd` or its nearest ancestor that holds one; None when none does. Each is given to `allow`, which
    may refuse it, before anything asks whether a folder stands there."""
    for directory in (cwd, *cwd.parents):
        allow(directory / DEFAULT)
        if os.path.isdir(directory / DEFAULT):
            enter(directory)
            return directory / DEFAULT
    return None


def enter(holder: Path) -> None:
    """The knowledge folder that `holder` holds, found and not named: root reads it once it trusts it (ADR-3.2.2)."""
    def read(folder: Path) -> list[Path]:
        from .verify import signature_path  # here: it reads this module

        return [folder / TRUST_FILE, *(each for entry in files(folder) for each in (entry, signature_path(entry)))]

    cloneowner.enter_knowledge(holder, DEFAULT, read)


def resolved(folder: Path) -> str:
    """The folder's path, every link resolved: what names it in its engine's proofs and in its cache's id."""
    return Path(os.path.realpath(folder)).as_posix()


def cache_root(environ: dict[str, str]) -> Path:
    """The user's cache directory: `%LOCALAPPDATA%` on Windows, else `$XDG_CACHE_HOME`, else `~/.cache`."""
    if os.name == "nt" and environ.get("LOCALAPPDATA"):
        return Path(environ["LOCALAPPDATA"])
    if environ.get("XDG_CACHE_HOME"):
        return Path(environ["XDG_CACHE_HOME"])
    return Path(os.path.expanduser("~")) / ".cache"


def cache_dir(folder: Path, environ: dict[str, str]) -> Path:
    """Where the engine of `folder` keeps its `engine.json` and its import cache: `tessera/kb/<id>/` under the user's
    cache directory, `<id>` the first 16 hexadecimal digits of the SHA-256 of the folder's resolved path."""
    identity = hashlib.sha256(resolved(folder).encode("utf-8", "surrogateescape")).hexdigest()[:ID_DIGITS]
    return cache_root(environ) / "tessera" / "kb" / identity


def opened_cache(folder: Path, environ: dict[str, str]) -> Path:
    """`cache_dir`, for the client and the engine that write there: root's process opens it first (ADR-3.2.2)."""
    whole = cache_dir(folder, environ)
    return Path(os.path.realpath(cloneowner.enter_cache(cache_root(environ)))) / whole.relative_to(cache_root(environ)) if is_root() else whole


def files(folder: Path) -> list[Path]:
    """Every `*.kb.zip` of the folder, not below it, in the order of their names' bytes."""
    found = [folder / name for name in clonefiles.names(folder) if name.endswith(SUFFIX)] if lent(folder) else \
        [entry for entry in folder.iterdir() if entry.name.endswith(SUFFIX) and os.path.isfile(entry)]
    return sorted(found, key=lambda entry: entry.name.encode("utf-8", "surrogateescape"))
