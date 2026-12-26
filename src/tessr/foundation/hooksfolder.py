"""The folder that git runs this clone's hooks from, `core.hooksPath` or the git directory's own, and its refusal where the
account cannot make, read or write it."""

from __future__ import annotations

import errno
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import clonefiles
from .errors import fail
from .gitio import Git
from .runtime import said

REFUSED = frozenset({errno.ENOENT, errno.ENOTDIR, errno.EEXIST, errno.EACCES, errno.EPERM, errno.EROFS, errno.ELOOP,
                     errno.ENAMETOOLONG, errno.EINVAL, errno.EISDIR})
"""What the OS answers of a folder that is not there, not a folder, or not this account's to use, and of a folder at a
hook's name; `EINVAL` is Python's word for each error of Windows that has no other, an unreachable share's among them."""


def hook_path(git: Git, hook: str) -> Path:
    """Where git runs `hook` from in this clone: under `git rev-parse --git-path hooks`."""
    folder = Path(git.check("rev-parse", "--git-path", "hooks").text.strip())
    return (folder if folder.is_absolute() else git.worktree / folder) / hook


def shown(worktree: Path, path: Path) -> str:
    return path.relative_to(worktree).as_posix() if path.is_relative_to(worktree) else path.as_posix()


@contextmanager
def refusing(worktree: Path, folder: Path) -> Iterator[None]:
    """What the OS refuses of `folder`, the hooks', or of a file in it, for a cause that its owner or `core.hooksPath` can
    change (`REFUSED`), as `E-CONVERGE-PATH`; any other failure is raised as it is."""
    try:
        yield
    except OSError as refusal:
        if refusal.errno not in REFUSED:
            raise
        raise fail("E-CONVERGE-PATH", shown(worktree, folder), "the folder that git runs this clone's hooks from cannot be "
                   "made, read or written", "a folder that this account can make, read and write",
                   f"{shown(worktree, Path(refusal.filename or folder))}: {said(refusal)}",
                   "make this folder one that this account can write, or name another in core.hooksPath; to see what "
                   "names it: git config --show-origin core.hooksPath") from refusal


def makeable(folder: Path) -> None:
    """Post: `folder` is there, or the nearest thing above it that is there is a folder that this account may write in;
    else the `OSError` that making it would meet. It makes nothing."""
    above = next((at for at in (folder, *folder.parents) if clonefiles.stands(at)), None)
    if above is None:
        raise _met(errno.ENOENT, folder)
    if not clonefiles.is_folder(above):
        raise _met(errno.ENOTDIR, above)
    if above != folder:
        writable(above)


def replaceable(hook: Path) -> None:
    """Post: no folder stands at `hook`; else the `OSError` that writing the hook there would meet."""
    if clonefiles.is_folder(hook) and not clonefiles.is_link(hook):
        raise _met(errno.EISDIR, hook)


def writable(folder: Path) -> None:
    """Post: this account may add and remove a file of `folder`; else the `OSError` that it would meet."""
    if not os.access(folder, os.W_OK | os.X_OK):
        raise _met(errno.EACCES, folder)


def _met(cause: int, path: Path) -> OSError:
    return OSError(cause, os.strerror(cause), str(path))
