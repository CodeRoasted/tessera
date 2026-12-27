"""The name git lists a file under, for the spelling an account typed: a disk may hold one file under several names."""

from __future__ import annotations

import itertools
import os
import string
import unicodedata
from pathlib import Path

from .gitio import Git, Pathspec

_OTHER_CASE = str.maketrans({letter: letter.swapcase() for letter in string.ascii_letters})


def listed_name(git: Git, path: str) -> str:
    """The name git lists the file or folder `path` of the working tree under: `path` itself, unless the disk holds one
    entry under it and under another name that git lists. macOS takes a letter and its accent typed apart for the letter
    that git lists (`core.precomposeUnicode`), and macOS and Windows take another case. A name the index holds comes
    before one it does not. Where the disk tells such names apart, git is not asked."""
    root, parts = Path(git.worktree), path.split("/")
    others = {path.translate(_OTHER_CASE), *(unicodedata.normalize(form, path) for form in ("NFC", "NFD"))} - {path}
    if ".." in parts or not any(os.path.lexists(root / other) for other in others):
        return path
    plain = "/".join(itertools.takewhile(str.isascii, parts))
    listed = git.check("ls-files", "-z", "-t", "--cached", "--others", "--exclude-standard", "--",
                       *([Pathspec(f":(literal,icase){plain}")] if plain else [])).stdout.decode("utf-8", "surrogateescape")
    names: dict[str, bool] = {}
    for record in filter(None, listed.split("\0")):
        name = "/".join(record[2:].split("/")[:len(parts)])
        names[name] = names.get(name, False) or record[0] != "?"
    same = [name for name in names if name == path or _one_entry(root, path, name)]
    return min(same, key=lambda name: (not names[name], name != path, name), default=path)


def from_top(worktree: Path, typed: str) -> str:
    """`typed`, a path of the command line, from `worktree`, by the system's separator; `ValueError` where it is on another
    drive of Windows. The folder that the account stands in counts for the one it is, by whatever name it was reached:
    Windows gives it as it was entered, by a link or a short name, where git gives the top with neither. A link that `typed`
    itself names is not followed, so that what judges the path meets it."""
    full, top = os.path.abspath(typed), worktree
    if not os.path.isabs(typed) and not os.path.splitdrive(typed)[0]:
        stood = os.path.commonpath((full, os.getcwd()))
        full, top = str(Path(os.path.realpath(stood), os.path.relpath(full, stood))), Path(os.path.realpath(worktree))
    relative = os.path.relpath(full, top)
    return (spelled_below(top, full) or relative) if Path(relative).parts[:1] == (os.pardir,) else relative


def spelled_below(worktree: Path, path: str) -> str | None:
    """`path`, an absolute path, from `worktree`, where one of its folders is that working tree in another spelling that
    the disk takes for it; else None. A link to the working tree is another folder."""
    above = Path(*Path(path).parts[:len(worktree.parts)])
    return os.path.relpath(path, above) if _one_folder(above, worktree) else None


def _one_folder(spelled: Path, worktree: Path) -> bool:
    """Whether each folder on the way to `spelled`, itself the last, is the one on the way to `worktree`, no link followed."""
    try:
        return all(_one_named(one, other) for one, other in
                   zip((spelled, *spelled.parents), (worktree, *worktree.parents), strict=True))
    except (OSError, ValueError):
        return False


def _one_named(one: Path, other: Path) -> bool:
    """Whether `one` and `other` are one folder under names that a disk may hold for it: they fold alike, or, on Windows, the
    disk numbers the folder and gives that number for both, as for `RUNNER~1` and `runneradmin`."""
    found = os.lstat(one)
    return os.path.samestat(found, os.lstat(other)) and (
        _folded(one.name) == _folded(other.name) or os.name == "nt" and found.st_ino != 0)


def _folded(name: str) -> str:
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def _one_entry(root: Path, path: str, other: str) -> bool:
    """Whether the disk holds one entry under both names, folder by folder: two links to one file are two entries."""
    if _folded(path) != _folded(other):
        return False
    folder = root
    try:
        for part, named in zip(path.split("/"), other.split("/"), strict=True):
            if part != named and not (
                    os.path.samestat(os.lstat(folder / part), os.lstat(folder / named))
                    and sum(_folded(entry) == _folded(named) for entry in os.listdir(folder)) == 1):
                return False
            folder /= named
    except (OSError, ValueError):
        return False
    return True
