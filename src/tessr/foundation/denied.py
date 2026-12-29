"""What another account left in the way of the caller's `tessr` (ADR-3.2.2, "Another account"): an engine of its own, files
under `tessera/`, folders that its git made in the git directory, and files that the system denies. Each answer needs no
right but the caller's, and none loses a commit, a branch, a stash or a number.

An account looks in a git directory of its own alone. Root is denied nothing, and Windows has other rules: neither looks."""
from __future__ import annotations

import os
import re
import stat
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from . import clonefiles
from .environment import expanded, may
from .errors import TesseraError, fail, file_in_next, operand
from .opened import UNREACHABLE, account, is_root, make_folder
from .runtime import remove

if TYPE_CHECKING:
    from .gitio import Git

ENDED = "run the command again once that engine has ended, by default 10 minutes after its last request"
AGAIN = "then run the command again"
MARK = "left"
"""The file of the shared `tessera/` that names the copy that took the place of a clone with no remote."""
_ALONE = ("HEAD", "config", "packed-refs", "index", "logs/refs/stash")
"""What only the clone holds, beside its refs."""
_IN_PLACE = ("FETCH_HEAD", "COMMIT_EDITMSG")
_OBJECTS = re.compile(r"[0-9a-f]{2}|pack|info")
_VIEWS = re.compile(r"/(view|\.view\.[0-9]+)(/|$)")
"""A folder of views, which an engine moves aside where it cannot delete it."""
_OPENED = ("engine.log", "engine.lock", "clone-id.lock")
"""What a client and its engine open for writing, never replaced."""
_COPIED = re.compile(r"(.+)\.([0-9]+)\.new")


def looks() -> bool:
    return hasattr(os, "geteuid") and not is_root()


def _own(path: Path | str) -> bool:
    try:
        return os.stat(path).st_uid == os.geteuid()
    except OSError:
        return False


def shared(git_dir: Path) -> Path:
    """The git directory that the worktrees of `git_dir`'s repository share."""
    try:
        told = clonefiles.text(git_dir / "commondir", "surrogateescape").rstrip("\n")
    except OSError:
        return git_dir
    return Path(os.path.realpath(git_dir / told))


def foreign(path: Path | str, way: int = os.R_OK) -> tuple[str, int] | None:
    """The folder or the file on the way to `path`, or `path`, that the caller may not use as `way` says and that belongs to
    another account, with that account; None where there is none. A folder on the way must let the caller pass."""
    whole = Path(os.path.abspath(path))
    for at in (*reversed(whole.parents), whole):
        try:
            found = os.lstat(at)
        except OSError:
            return None
        if stat.S_ISLNK(found.st_mode):
            continue
        need = os.X_OK if at != whole else way | (os.X_OK if stat.S_ISDIR(found.st_mode) else 0)
        if not may(at, need):
            return None if found.st_uid == os.geteuid() else (str(at), found.st_uid)
    return None


# -- under tessera/ ----------------------------------------------------------------------------------------------------

def engine(runtime: Path, owner: int) -> TesseraError:
    """The refusal of a command where an engine of the account `owner` serves the clone whose `tessera/` is `runtime`."""
    return fail(UNREACHABLE, str(runtime / "engine.json"), "an engine of another account serves this clone",
                "an engine of your own account, or none", f"an engine of {account(owner)}", _in_another(runtime) or ENDED)


def forget_engine(endpoint: Path) -> None:
    """An engine that has just taken the lock deletes the `engine.json` that an ended engine of another account's left, so
    that none reads it as that engine's own."""
    try:
        if hasattr(os, "geteuid") and os.lstat(endpoint).st_uid != os.geteuid() and not endpoint.is_dir():
            remove(endpoint)
    except OSError:
        return


def _in_another(runtime: Path) -> str | None:
    """What the caller does where the git directory of `runtime` is another account's; None where it is its own."""
    owner = os.stat(runtime.parent).st_uid
    if owner == os.geteuid():
        return None
    return "work in a clone of your own" if owner == 0 else f"run it as {account(owner)}"


def under(runtime: Path, refused: OSError) -> TesseraError | None:
    """The refusal of a command that the system `refused` a file or a folder of `runtime`, a `tessera/`, where it is
    another account's; None for any other failure."""
    if not looks() or not isinstance(refused, PermissionError) or refused.filename is None:
        return None
    path = Path(os.path.abspath(os.fsdecode(refused.filename)))
    if path != runtime and runtime not in path.parents:
        return None
    found = foreign(path, os.R_OK | os.W_OK) or foreign(path.parent, os.W_OK) or foreign(runtime.parent, os.W_OK)
    return None if found is None else aside(runtime, *found)


def aside(runtime: Path, path: str, owner: int) -> TesseraError:
    """The way out of what the account `owner` left at `path`, in `runtime`: what the caller can read, copied, then put in
    its place."""
    return fail(UNREACHABLE, path, "a file or a folder of another account is in the way", "one that your account may open "
                "and write", f"{path}, which belongs to {account(owner)}",
                _in_another(runtime) or f"once no tessr engine of {account(owner)} runs, by default 10 minutes after its last "
                f"request, put a copy of your own in its place, {AGAIN}: {_swapped(runtime)}")


def _swapped(runtime: Path) -> str:
    at = _free(runtime.parent, [runtime.name])
    try:
        held = sorted(os.listdir(runtime))
    except OSError:
        held = []
    names = [operand(f"tessera/{name}") for name in held if unread(runtime / name) is None]
    copied = f"cp -RP {' '.join(names)} tessera.{at}.new && " if names else ""
    return (f"( cd {operand(str(runtime.parent))} && mkdir tessera.{at}.new && {copied}mv tessera tessera.{at} && "
            f"mv tessera.{at}.new tessera )")


def before_start(runtime: Path) -> None:
    """An engine of the caller's could not work where a folder below `runtime`, or its log or a lock, is another account's
    and may not be written: the client is refused before it starts one."""
    if not looks():
        return
    at = len(str(runtime))
    for path in (runtime, *(entry.path for entry in _entries(runtime) if entry.name in _OPENED),
                 *(path for path in _folders(runtime) if not _VIEWS.search(path[at:]))):
        found = None if may(path, os.R_OK | os.W_OK) else foreign(path, os.R_OK | os.W_OK)
        if found is not None:
            raise aside(runtime, *found)


# -- elsewhere in the git directory ------------------------------------------------------------------------------------

def _entries(folder: Path | str) -> list[os.DirEntry]:
    try:
        with os.scandir(folder) as listed:
            return list(listed)
    except OSError:
        return []


def _folders(folder: Path | str) -> Iterator[str]:
    """Each folder below `folder`, one that may not be listed among them."""
    for entry in _entries(folder):
        if entry.is_dir(follow_symlinks=False):
            yield entry.path
            yield from _folders(entry.path)


def _files(folder: Path | str) -> Iterator[str]:
    for entry in _entries(folder):
        if entry.is_dir(follow_symlinks=False):
            yield from _files(entry.path)
        elif not entry.is_symlink():
            yield entry.path


def _free(folder: Path, names: list[str]) -> int:
    """The first number that is free beside each of `names`."""
    at = 1
    while any(os.path.lexists(folder / f"{name}.{at}{end}") for name in names for end in ("", ".new")):
        at += 1
    return at


def killed(folder: Path, names: list[str]) -> TesseraError | None:
    """A line that copied one of `names` in `folder` was killed between its two moves: the whole copy stands, and no
    `<name>` does."""
    at = str(folder)
    held: dict[str, set[str]] = {}
    for name in names:
        above, _, last = f"{at}/{name}".rpartition("/")
        if above not in held:
            held[above] = {entry.name for entry in _entries(above)}
        if last in held[above]:
            continue
        copies = [int(found[2]) for beside in held[above]
                  if (found := _COPIED.fullmatch(beside)) and found[1] == last and f"{last}.{found[2]}" in held[above]]
        if copies:
            place = folder / name
            whole = f"{place}.{max(copies)}.new"
            return fail("E-GIT", str(place), "a line that moves what is in the way was stopped between its two moves",
                        "the folder, or the file", f"none, and its whole copy at {whole}",
                        f"end the copy that was stopped between its two moves, {AGAIN}: mv {operand(whole)} {operand(str(place))}")
    return None


def halfway(git_dir: Path) -> None:
    """Refuse a command that writes where a line was killed (`killed`), before anything is written."""
    if not looks():
        return
    common = shared(git_dir)
    if not _own(common):
        return
    copied = {found[1] for entry in _entries(common / "objects") if (found := _COPIED.fullmatch(entry.name))}
    trees = [str(tree.relative_to(common)) for tree in _trees(common)]
    refused = killed(common, ["refs", "logs", *_IN_PLACE, *(f"objects/{name}" for name in sorted(copied)),
                              *(f"{tree}/{name}" for tree in trees for name in ("logs", *_IN_PLACE))])
    if refused is not None:
        raise refused


def _trees(common: Path) -> list[Path]:
    """The folder of each linked worktree in the git directory."""
    return [Path(entry.path) for entry in _entries(common / "worktrees") if entry.is_dir(follow_symlinks=False)]


def _places(common: Path) -> list[tuple[str, str, int]]:
    """Each place of another account's that git must write and the caller may not, by its path from `common`, with the
    first path found there and its owner."""
    found: list[tuple[str, str, int]] = []

    def denied(place: str, path: str) -> bool:
        if os.access(path, os.W_OK) or (at := foreign(path, os.W_OK)) is None:
            return False
        found.append((place, *at))
        return True

    objects = common / "objects"
    if not denied("objects", str(objects)):
        for entry in sorted(_entries(objects), key=lambda entry: entry.name):
            if _OBJECTS.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False):
                for path in _tops(entry.path):
                    denied(os.path.relpath(path, common), path)
    if (common / "refs").is_dir():
        any(denied("refs", path) for path in (str(common / "refs"), *_folders(common / "refs")))
    for tree in (common, *_trees(common)):
        logs = tree / "logs"
        place = os.path.relpath(logs, common)
        if logs.is_dir():
            any(denied(place, path) for path in (str(logs), *_folders(logs), *_files(logs)))
        for name in _IN_PLACE:
            if (tree / name).is_file():
                denied(os.path.relpath(tree / name, common), str(tree / name))
    return found


def _tops(folder: str) -> Iterator[str]:
    """`folder` where the caller may not write in it, else each topmost such folder below it."""
    if not may(folder, os.W_OK):
        yield folder
        return
    for entry in _entries(folder):
        if entry.is_dir(follow_symlinks=False):
            yield from _tops(entry.path)


def unread(path: Path | str) -> tuple[str, int] | None:
    """The first file or folder at `path` or below it that the caller may not read, with its owner."""
    try:
        found = os.lstat(path)
    except OSError:
        return None
    if stat.S_ISLNK(found.st_mode):
        return None
    folder = stat.S_ISDIR(found.st_mode)
    if not may(path, os.R_OK | (os.X_OK if folder else 0)):
        return str(path), found.st_uid
    if not folder:
        return None
    return next((held for entry in _entries(path) if (held := unread(entry.path)) is not None), None)


def readable(git: Git) -> None:
    """Refuse a command where the caller may not read what git needs of the clone's own: git leaves out a ref that it may
    not open, and says nothing. Pre: the request runs in the clone of `git`."""
    if not looks():
        return
    git_dir = git.git_dir()
    common = shared(git_dir)
    if not _own(common):
        return
    for name in _ALONE:
        path = (git_dir if name in ("HEAD", "index") else common) / name
        if not may(path, os.R_OK) and (at := foreign(path)) is not None:
            raise _alone(*at)
    for path in _refs(str(common / "refs")):
        at = foreign(path)
        if at is not None:
            raise _alone(*at) if _only_here(git, common, at[0]) else last_answer(git, *at)


def _refs(folder: str) -> Iterator[str]:
    """Each file and folder of `folder`, a folder of refs, that the caller may not read."""
    try:
        with os.scandir(folder) as listed:
            entries = list(listed)
    except PermissionError:
        yield folder
        return
    except OSError:
        return
    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            yield from _refs(entry.path)
        elif not may(entry.path, os.R_OK):
            yield entry.path


def _only_here(git: Git, common: Path, path: str) -> bool:
    """Whether the ref, or the folder of refs, at `path` is on no remote."""
    name = os.path.relpath(path, common) + "/"
    if name.startswith("refs/remotes/"):
        return False
    return not (name.startswith("refs/tessera/") and not _local(git))


def _alone(path: str, owner: int) -> TesseraError:
    who = account(owner)
    return fail("E-GIT", path, "the system denies a file that git needs", "a file that your account can read",
                f"{path}, which belongs to {who}", f"commit nothing here, nor in a copy: {file_in_next(path)} holds what only this "
                f"clone has, and only {who} can read it. Once your account can read it, run the command again")


def nowhere(git_dir: Path) -> TesseraError | None:
    """Why git finds no repository at `git_dir`, where its own files say it: a folder that a killed line has not put back,
    or a file that the caller may not read."""
    common = shared(git_dir)
    if not looks() or not _own(common):
        return None
    refused = killed(common, ["refs", "logs"])
    if refused is not None:
        return refused
    for path in (git_dir / "HEAD", common / "config", common / "packed-refs"):
        if (at := foreign(path)) is not None:
            return _alone(*at)
    return None


def writable(git: Git) -> None:
    """Refuse a command that writes in the git directory where another account's folders or files are in git's way there,
    before it takes a number: git would fail for one id and not for another."""
    if not looks():
        return
    common = shared(git.git_dir())
    if not _own(common):
        return
    halfway(common)
    places = _places(common)
    if not places:
        return
    names = [place for place, _, _ in places]
    for name in names:
        if (at := unread(common / name)) is not None:
            raise last_answer(git, *at)
    n = _free(common, names)
    _, path, owner = places[0]
    raise fail("E-GIT", path, "another account's folder or file is in git's way", "one that your account may write",
               f"{path}, which belongs to {account(owner)}",
               f"while no other git or tessr runs in this clone, put a copy of your own in their place, {AGAIN}: "
               f"( cd {operand(str(common))} && for p in "
               f"{' '.join(operand(name) for name in names)}; do [ ! -e \"$p.{n}.new\" ] && cp -RP \"$p\" \"$p.{n}.new\" && "
               f"mv \"$p\" \"$p.{n}\" && mv \"$p.{n}.new\" \"$p\" || exit 1; done )")


def before_ledger(git: Git, local: bool) -> None:
    """What stops a command that writes a Ledger, before it takes a number: looked at once in a request. `local`: the Ledgers
    are in this clone alone."""
    from .gitio import remembered

    remembered(("another account's places", str(git.worktree)), lambda: writable(git) or True)
    if local:
        left(git)


def folders(git: Git, paths: list[Path]) -> None:
    """Refuse a command that will write the files `paths` of the working tree where the folder of one is another account's
    and may not be written, before it takes a number."""
    if not looks() or not _own(shared(git.git_dir())):
        return
    for path in paths:
        near = path.parent
        while not os.path.lexists(near):
            near = near.parent
        if not may(near, os.W_OK) and (at := foreign(near, os.R_OK | os.W_OK)) is not None:
            raise last_answer(git, *at)


def objects(git: Git, folder: Path, lacked: list[str]) -> TesseraError | None:
    """The refusal where an object that git cannot read, `lacked`, lies in a file that the system denies: its own, or a
    pack of the store `folder`, of which git may say only that the object is missing."""
    if not looks() or not _own(shared(git.git_dir())):
        return None
    loose = [folder / oid[:2] / oid[2:] for oid in lacked]
    packs = [Path(entry.path) for entry in _entries(folder / "pack") if entry.name.endswith((".pack", ".idx"))]
    for path in (*loose, folder / "pack", *packs):
        if not may(path, os.R_OK) and (at := foreign(path)) is not None:
            return last_answer(git, *at)
    return None


# -- a copy of the whole clone -----------------------------------------------------------------------------------------

def _local(git: Git) -> bool:
    """Whether the clone's Ledgers are in it alone, or its mode cannot be read."""
    from . import toml  # a refusal's alone

    from . import ownfiles
    from .wire import REGISTRIES_FILE

    if not git.remotes():
        return True
    try:
        held = toml.loads(ownfiles.text(git.worktree, REGISTRIES_FILE) or "")
        return not held["allocator"]["remote"]
    except (OSError, ValueError, KeyError, TypeError, TesseraError):
        return True


def _told(git: Git, *argv: str, at: Path | None = None) -> str:
    from .gitio import Git as Asked

    return os.fsdecode((git if at is None else Asked(at)).run(*argv).stdout).strip("\n")


def _worktrees(git: Git, common: Path) -> list[tuple[Path, Path]]:
    """Each linked worktree whose folder exists, with its folder in the git directory."""
    found = []
    for own in sorted(_trees(common)):
        try:
            told = Path((own / "gitdir").read_text("utf-8", "surrogateescape").rstrip("\n"))
        except OSError:
            continue
        link = Path(os.path.normpath(own / told))
        if link.is_file():
            found.append((link.parent, own))
    return found


def _whole(git: Git, common: Path, path: str) -> tuple[Path, Path | None]:
    """The folder to copy where `path` is denied, and the clone's main working tree, None where it has none there: the
    folder that holds the git directory, the outermost repository's, or the linked worktree that `path` lies in."""
    tree = Path(os.path.realpath(git.worktree))
    main = common.parent if common.name == ".git" else None
    if main is None and (common / "config").is_file():
        kept = _told(git, "config", "--file", str(common / "config"), "--type=path", "--get", "core.worktree")
        main = Path(os.path.realpath(common / kept)) if kept else None
    if common not in Path(path).parents and tree != main and tree in (Path(path), *Path(path).parents):
        return tree, main
    outer = main
    while outer is not None and (above := _told(git, "rev-parse", "--show-superproject-working-tree", at=outer)):
        outer = Path(above)
    if outer is not None and (outer == main and common.name == ".git" or common.is_relative_to(outer)):
        return outer, main
    return common, main


def _copy_of(clone: Path) -> Path:
    folder = clone.parent if may(clone.parent, os.W_OK) else expanded("~")
    at = 1
    while os.path.lexists(folder / f"{clone.name}.{at}"):
        at += 1
    return folder / f"{clone.name}.{at}"


def last_answer(git: Git, path: str, owner: int) -> TesseraError:
    """The refusal where the caller may not read, or write in, `path`, and a copy of what is in the way is not enough: a
    copy of the whole clone, the linked worktrees tied to it, and, where the clone has no remote, the mark that takes its
    numbers away (`left`)."""
    common = shared(git.git_dir())
    if not _own(common):
        return aside(common / "tessera", path, owner)
    clone, main = _whole(git, common, path)
    copy = _copy_of(clone)

    def moved(at: Path) -> Path:
        return copy / at.relative_to(clone) if at.is_relative_to(clone) else at

    holds = common.is_relative_to(clone)
    each = [(tree, own) for tree, own in _worktrees(git, common) if holds or tree.is_relative_to(clone)]
    steps = [f"printf 'gitdir: %s\\n' {operand(str(moved(own)))} > {operand(str(moved(tree) / '.git'))}" for tree, own in each]
    if each:
        at = moved(main) if holds and main is not None else copy
        steps.append(f"git -C {operand(str(at))} worktree repair {' '.join(operand(str(moved(tree))) for tree, _ in each)}")
    if holds and _local(git):
        marked = _left(common)
        if marked is not None:
            return fail("E-GIT", path, "the system denies a file or a folder that the command needs", "one that your account "
                        "can use", f"{path}, which belongs to {account(owner)}", marked[1])
        runtime = common / "tessera"
        try:
            make_folder(runtime)
        except OSError:
            pass
        if (held := foreign(runtime, os.W_OK)) is not None:
            return aside(runtime, *held)
        steps.append(f"printf '%s\\n' {operand(str(copy))} > {operand(str(runtime / MARK))}")
    then = f"then tie to the copy what names the old clone: ( {'; '.join(steps)} ); " if steps else ""
    there = moved(Path(os.path.realpath(git.worktree)))
    return fail("E-GIT", path, "the system denies a file or a folder that the command needs", "one that your account can use",
                f"{path}, which belongs to {account(owner)}",
                f"while no other git or tessr runs in this clone, copy it whole: ( cp -RP {operand(str(clone))} "
                f"{operand(str(copy))} ); go on without each file that the copy names as one you may not read; at any other error, "
                f"delete {operand(str(copy))}, make room and copy again; {then}run the command again in {operand(str(there))}, and work no more in "
                f"{operand(str(clone))}")


def _left(common: Path) -> tuple[str, str] | None:
    """What the mark of the git directory `common` says, by its `found` and its `next`; None where there is none. It counts
    by its presence: a full disk leaves an empty one."""
    mark = common / "tessera" / MARK
    if not clonefiles.stands(mark):
        return None
    try:
        copy = clonefiles.text(mark, "surrogateescape").strip("\n")
    except OSError:
        copy = ""
    clone = common.parent if common.name == ".git" else common
    back = (f"run it there; if that copy was abandoned: delete {operand(str(mark))}, then take the worktrees back, {AGAIN}: "
            f"git -C {operand(str(clone))} worktree repair")
    if copy:
        return copy, f"if {operand(copy)} took the place of this clone: {back}"
    return f"{mark}, which names no copy", f"if a copy took the place of this clone: {back}"


def is_left(git: Git) -> bool:
    return clonefiles.stands(shared(git.git_dir()) / "tessera" / MARK)


def left(git: Git) -> None:
    """Refuse a command that would write a Ledger in a clone with no remote whose place a copy took: each of the two would
    grant the next number."""
    marked = _left(shared(git.git_dir()))
    if marked is not None:
        raise fail("E-ALLOC-ABSENT", str(shared(git.git_dir()) / "tessera" / MARK), "a copy of this clone took its place, and "
                   "grants its numbers", "a clone that no copy took the place of", *marked)
