"""Which clones root's `tessr` serves (ADR-3.2.2, "Another account"): one of root's, or one that root's own
`safe.directory` names, whose owner then chooses programs that run with root's rights. It reads the owners itself, from
the folders that it opened, since a git of an old release checks none."""
from __future__ import annotations

import os
import re
import shlex
import stat
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NamedTuple

from . import environment as environments
from . import opened
from .errors import TesseraError, fail, visible
from .gitio import Git, remembered
from .opened import ROOT, UNREACHABLE, Folder, account, account_words, is_root

SETTING = "safe.directory"
_SERVED = "a clone that root owns, or one that root's own git configuration trusts"
_STORES = "/tessera/scopes/"
"""What the path of a Scope's store holds."""
_KNOWLEDGE = "a knowledge folder that root owns, or one that root's own git configuration trusts"
LEAVE_SUDO = "run it from your own account's shell, without sudo; if this is a shell that sudo opened, leave it first"
_NEEDED = ("open", "mkdir", "rename", "rmdir", "stat", "unlink")
_OF_THE_CLONE = frozenset({"local", "worktree"})


class Place(NamedTuple):
    """A folder that holds a `.git`, and the git directory that it leads to."""

    top: Path
    git_dir: Path


def refuse_sudo(variables: Mapping[str, str]) -> None:
    """Root's command under `sudo` is refused before it starts a git or writes a file: with `SUDO_UID`, a git of root's
    trusts the clones of that account."""
    if is_root() and variables.get("SUDO_UID", "0") != "0":
        raise fail(UNREACHABLE, "SUDO_UID", "git, which trusts the account that ran sudo, would run with root's rights each "
                   "program that the clone's owner names", "a command run without sudo", "a command run by sudo", LEAVE_SUDO)


def refuse_unchecked(variables: Mapping[str, str]) -> None:
    """Root's command is refused where the git of its `PATH` does not check who owns a clone (`ownercheck`)."""
    if is_root():
        from . import ownercheck  # root's alone

        ownercheck.require(variables)


def _python() -> None:
    lacking = [name for name in _NEEDED if getattr(os, name) not in os.supports_dir_fd]
    lacking += [] if hasattr(os, "O_NOFOLLOW") else ["O_NOFOLLOW"]
    if lacking:
        raise fail(UNREACHABLE, "python", "this Python cannot name a file from an open folder",
                   "a Python whose os.supports_dir_fd holds " + ", ".join(_NEEDED), "none for " + ", ".join(lacking),
                   "run it as an account that is not root")


def trusting() -> list[str]:
    """The values of root's own `safe.directory` that count, those after the last empty one: git reads the setting, in `/`, and
    what a clone holds of it counts for nothing."""
    done = Git(Path("/")).run("config", "--show-scope", "--type=path", "-z", "--get-all", SETTING)
    if done.returncode not in (0, 1):
        raise fail("E-GIT", "git config", "git cannot read the setting safe.directory", "its values, or none",
                   f"exit status {done.returncode}: {done.stderr.decode('utf-8', 'replace').strip()}",
                   f"repair root's git configuration: git config --show-origin --get-all {SETTING}")
    fields = [os.fsdecode(field) for field in done.stdout.split(b"\0")[:-1]]
    found: list[str] = []
    for scope, value in zip(fields[::2], fields[1::2]):
        if scope not in _OF_THE_CLONE:
            found = [*found, value] if value else []
    return found


def named(place: str) -> bool:
    """Whether root's own `safe.directory` names the folder `place`, by the forms of the newest git."""
    here = os.path.realpath(place)
    return any(_names(value, here) for value in trusting())


def _names(value: str, place: str) -> bool:
    if value in ("*", "."):
        return True
    if not value.startswith("/"):
        return False
    if value.endswith("/*"):
        return place.startswith(os.path.realpath(value[:-2] or "/").rstrip("/") + "/")
    return os.path.realpath(value) == place


def untrusted(place: str, found: str, owner: int, message: str | None = None, served: str = _SERVED,
              owned: str | None = None) -> TesseraError:
    """The refusal of the clone, the Scope's store or the knowledge folder `place`, whose folder `found` belongs to `owner`. A
    container can have no name for that account, so its number is said to be one."""
    thing, owned = ("store", "store of the scope") if _STORES in place else ("clone", owned or "clone")
    why = f"root would run any program that this {thing}'s git configuration names, and another account owns the {owned}"
    return fail(UNREACHABLE, place, message or why, served,
                f"{visible(found)}, which belongs to {account(owner)}", f"run it as the account that owns the {owned} "
                f"({account_words(owner)}); in a container or a CI job, start the job as that user")


_TRUSTED_BY = re.compile(re.escape(SETTING) + r" ([^\r\n]+)")
"""The folder that git's words give root's `safe.directory`, quoted for a shell."""


def refused_by_git(folder: str, said: str, at: str) -> TesseraError | None:
    """The refusal of the repository whose owner git refused in the words `said`, by a git that started in `folder`: the clone,
    or the remote `at`, on this machine, which root named by another path than git's own. None where they name no folder here
    that another account owns."""
    own = {folder, os.path.realpath(folder), *opened.CLONE.folders}
    for told in _TRUSTED_BY.findall(said):
        try:
            place = shlex.split(told)[0]
            if place in own or place.removesuffix("/.git") in own:
                return disowned(folder)
            owner = os.lstat(place).st_uid if os.path.isabs(place) else ROOT
        except (ValueError, IndexError, OSError):  # words that are no path, or a path that is not here
            continue
        if owner != ROOT:
            from . import remoteowner  # a refusal's alone, and it imports this module

            return remoteowner.refused(at or place, place)
    return None


def disowned(place: str) -> TesseraError:
    """The refusal of the folder `place`, whose owner a git of root's has just refused: its owner by now can be root."""
    try:
        owner = os.lstat(place).st_uid
    except OSError:
        owner = ROOT
    if owner != ROOT:
        return untrusted(place, place, owner)
    return fail(UNREACHABLE, place, "git refused this clone because another account owns it, or owned it a moment ago",
                _SERVED, place,
                "run it as an account that is not root")


def _refuse_colon(folders: list[Folder]) -> None:
    """Root's command is refused where the path of a folder of the clone holds a `:`, which separates the folders above which
    git looks for none (`GIT_CEILING_DIRECTORIES`): from an empty store, it would go up to another clone."""
    held = next((folder.path for folder in folders if ":" in folder.path), None)
    if held is None:
        return
    owner = next((folder.owner for folder in folders if folder.owner != ROOT), ROOT)
    raise fail(UNREACHABLE, held, "root's command keeps git below the clone with a list of folders that a : separates",
               "a path that holds no :", held,
               'move the clone to a path that holds no ":", then run the command again' if owner == ROOT
               else f"run it as {account(owner)}")


def enter(worktree: Path, git_dir: Path) -> None:
    """Root's process opens the clone: its working tree, its git directory and the one that a linked worktree shares, each
    root's or named by `safe.directory`. From here on it writes there alone (`opened`). Pre: neither path holds a link,
    as git gives them. Any other account's process opens nothing."""
    if not is_root():
        return
    _python()
    tree = opened.open_folder(str(worktree), gives=True)
    own = opened.open_folder(str(git_dir))
    folders = [tree, own, *_shared(own)]
    _allowed(str(worktree), [(folder.path, folder.owner) for folder in folders] + _git_file(tree))
    _refuse_colon(folders)
    opened.hold(folders, own.owner)


_QUOTED = ("packed-refs", "shallow", "info/grafts", "objects/info/alternates")
"""The files of a git directory whose text git's words quote where it cannot read them, `commondir` beside them (`_shared`)."""
_BORROWED = 5
"""How many stores, each borrowed by the one before, git reads one after another."""


def refuse_quoted(git_dir: Path) -> None:
    """Root's command is refused where a link stands at a file of the git directory `git_dir` whose text git quotes, or one that
    the clone's account may not read; and so for the list of stores of each store that it borrows from. Called before a git
    that reads them."""
    own = opened.open_folder(os.path.realpath(git_dir))
    for folder in (own, *_shared(own)):
        for name in _QUOTED:
            told = _read_quoted(folder, name)
            if name == _QUOTED[-1]:
                _refuse_borrowed(f"{folder.path}/objects", told, own, _BORROWED)


def _read_quoted(folder: Folder, name: str) -> bytes:
    try:
        with opened.spot_below(folder, f"{folder.path.rstrip('/')}/{name}") as at, opened.stream_at(at) as file:
            return file.read()
    except (FileNotFoundError, NotADirectoryError):
        return b""


def _refuse_borrowed(objects: str, told: bytes, clone: Folder, depth: int) -> None:
    """The same for each store that `told`, the list of `objects`, names, as far as git follows them."""
    for line in told.split(b"\n") if depth else ():
        if not line or line.startswith(b"#"):
            continue
        path = os.path.realpath(os.path.join(objects, os.fsdecode(line).strip('"')))
        try:
            store = opened.open_folder(path)
        except OSError:  # nothing there, which git passes over
            continue
        store.owner, store.group = clone.owner, clone.group
        _refuse_borrowed(path, _read_quoted(store, "info/alternates"), clone, depth - 1)


def open_tree(worktree: str) -> Folder | None:
    """The working tree of one command, open as `enter` opens it: root's, or named by `safe.directory`."""
    if not is_root():
        return None
    tree = opened.open_folder(worktree, gives=True)
    _allowed(worktree, [(tree.path, tree.owner), *_git_file(tree)])
    return tree


def _shared(own: Folder) -> list[Folder]:
    try:
        with opened.spot_below(own, f"{own.path}/commondir") as at, opened.stream_at(at) as file:
            told = os.fsdecode(file.read()).rstrip("\n")
    except FileNotFoundError:
        return []
    return [opened.open_folder(os.path.realpath(os.path.join(own.path, told)))]


def _git_file(tree: Folder) -> list[tuple[str, int]]:
    """The file `.git` of a linked worktree or a submodule, and its owner: git checks that one too."""
    try:
        found = os.stat(".git", dir_fd=tree.fd, follow_symlinks=False)
    except FileNotFoundError:
        return []
    return [(f"{tree.path}/.git", found.st_uid)]


def _allowed(place: str, owners: list[tuple[str, int]]) -> None:
    others = [(path, owner) for path, owner in owners if owner != ROOT]
    if others and not named(place):
        raise untrusted(place, *others[0])


def enter_cache(root: Path) -> str:
    """Root's process opens the cache folder `root` of a knowledge folder, whose engine writes below it; its path, with no
    link in it. It must be root's own, or, where it is not there, the nearest folder above it that is."""
    _python()
    whole = os.path.realpath(root)
    near = whole
    while not os.path.lexists(near):
        near = os.path.dirname(near)
    above = opened.open_folder(near, own=True)
    if above.owner != ROOT:
        raise opened.foreign_cache(near, above.owner)
    opened.hold([above], ROOT)
    return whole


def enter_knowledge(holder: Path, folder: str, files: Callable[[Path], list[Path]]) -> None:
    """Root's process may read the knowledge folder `folder` of `holder`, which it found and nobody named (ADR-3.2.2): `holder`
    and each folder below it are root's, a link among them and what it leads to included, and it is then read by its path; or
    `safe.directory` names `holder`, and the folder is held open, each of `files` of it a file that its owner may read. Any
    other is refused before a file is opened."""
    if not is_root():
        return
    _python()
    at, owners = str(holder), [_owned(str(holder))]
    for part in folder.split("/"):
        at = f"{at.rstrip('/')}/{part}"
        owners += [(at, os.lstat(at).st_uid), _owned(at)]
    other = next(((path, owner) for path, owner in owners if owner != ROOT), None)
    if other is None:
        return
    refuse_unchecked(environments.current().variables)
    if not named(str(holder)):
        raise untrusted(str(holder / folder), *other, message="a file there could stop root's command or fill "
                        "its memory, and another account owns the knowledge folder",
                        served=_KNOWLEDGE, owned="folder")
    top = opened.open_folder(os.path.realpath(holder))
    with opened.spot_below(top, f"{top.path.rstrip('/')}/{folder}/.") as spot:
        kept = Folder(os.path.dirname(spot.path), os.dup(spot.folder))
    kept.owner = other[1]
    kept.group = os.stat(other[0]).st_gid
    before = opened.CLONE.owner
    opened.hold([kept], other[1])
    opened.CLONE.lent = kept.path
    opened.refuse_misplaced(files(Path(kept.path)))
    opened.hold([], before)


def _owned(path: str) -> tuple[str, int]:
    """The folder that `path` leads to, and its owner."""
    return os.path.realpath(path), os.stat(path).st_uid


def store(path: Path) -> None:
    """The Scope's store at `path`, where it is there, is root's or one that `safe.directory` names."""
    if not is_root():
        return
    try:
        with opened.spot(path) as at:
            found = at.stat()
    except FileNotFoundError:
        return
    if found is not None and stat.S_ISDIR(found.st_mode) and found.st_uid != ROOT:
        remembered(("trusted store", str(path), found.st_ino), lambda: _allowed(str(path), [(str(path), found.st_uid)]) or True)


def nearest(folder: Path) -> Place | None:
    """The nearest folder, from `folder` up, that holds a `.git`, and the git directory it leads to."""
    for top in (folder, *folder.parents):
        held = top / ".git"
        if not os.path.lexists(held):
            continue
        try:
            told = "" if held.is_dir() else _git_dir_told(held)
        except OSError:
            told = ""
        return Place(top, Path(os.path.realpath(top / told if told else held)))
    return None


def _git_dir_told(link: Path) -> str:
    """What the file `.git` of a linked worktree or a submodule says, in a folder that no one has opened yet: a regular file
    alone is read, since a named pipe there would hold the command."""
    with open(os.open(link, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as file:
        return os.fsdecode(file.read(1 << 16)).partition("gitdir:")[2].strip() if stat.S_ISREG(os.fstat(file.fileno()).st_mode) else ""


def found(cwd: Path, checked: bool = False) -> tuple[Path, Path] | None:
    """The working tree that root's command runs in and its git directory, as git finds them itself, open (`enter`). None
    where git finds none, or one that root is not served in, which `unfound` then says.
    `checked`: this run has asked already whether its git checks owners."""
    variables = environments.current().variables
    refuse_sudo(variables)
    if not checked:
        refuse_unchecked(variables)
    _python()
    tree = asked_from(cwd, variables)
    placed = "GIT_DIR" in variables or "GIT_WORK_TREE" in variables
    near = nearest(tree)
    if placed and not _tied(cwd, tree, near, variables):
        raise fail(UNREACHABLE, str(tree), "GIT_DIR or GIT_WORK_TREE ties a working tree to another git directory than the "
                   "one that git finds from it", "the git directory of the working tree", "another one, or none",
                   "run it in the clone's working tree, with GIT_DIR and GIT_WORK_TREE unset")
    done = Git(tree, finding=True).run("rev-parse", "--show-toplevel", "--absolute-git-dir")
    lines = done.lines if done.returncode == 0 else []
    if len(lines) != 2:
        return None
    try:
        enter(Path(lines[0]), Path(lines[1]))
    except TesseraError as refusal:
        if refusal.diagnostics[0].code == UNREACHABLE:
            return None
        raise
    return Path(lines[0]), Path(lines[1])


def asked_from(cwd: Path, variables: Mapping[str, str]) -> Path:
    return Path(os.path.realpath(os.path.join(cwd, variables.get("GIT_WORK_TREE") or ".")))


def _tied(cwd: Path, tree: Path, near: Place | None, variables: Mapping[str, str]) -> bool:
    if near is None or near.top != tree:
        return False
    if "GIT_DIR" in variables:
        told = Path(os.path.realpath(os.path.join(cwd, variables["GIT_DIR"])))
    else:
        here = nearest(Path(os.path.realpath(cwd)))
        told = None if here is None else here.git_dir
    return told == near.git_dir


def unfound(cwd: Path) -> TesseraError | None:
    """Why root's command finds no clone from `cwd`: one is there, which another account owns, or which git itself refuses though
    a form of `safe.directory` that it does not know names it."""
    if not is_root():
        return None
    place = nearest(asked_from(cwd, environments.current().variables))
    if place is None:
        return None
    try:
        enter(*place)
    except TesseraError as refusal:
        return refusal
    except OSError:
        return None
    for path in (place.top, place.top / ".git", place.git_dir):
        if (owner := os.lstat(path).st_uid) != ROOT:
            return untrusted(str(place.top), str(path), owner)
    return None
