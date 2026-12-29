"""The way to a knowledge folder, its files and its cache (ADR-40.2.9), walked one name at a time from open
folders, so that what is judged is what is read. The walk follows links itself and keeps each one that it met: whose it is,
and whether it stands in a git working tree. Both rules on knowledge folders are judged here, from what one walk met.

For root a folder of another account, one that root's `safe.directory` names, is read as a clone of that account is
(`opened.lent`), and what it writes in a cache is named from the folders that it holds (`opened.hold`).

Where the system opens no folder (Windows), the walk names each step by its path, and nobody's owner is asked."""

from __future__ import annotations

import errno
import os
import re
import stat
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from . import opened, runtime
from .errors import Diagnostic, TesseraError, file_in_next, in_next, unrepeated, visible
from .opened import ROOT, UNREACHABLE, Misplaced, link_text

GIT = ".git"
LINKS = 40
"""The links followed on one way before it is taken for a ring, as Linux takes it."""
DESCRIPTORS = os.name != "nt"
"""Whether the system names a file from an open folder, and tells an owner by a number."""
_FOLDER = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
_ABOVE = getattr(os, "O_PATH", 0) | _FOLDER
"""A folder that this account may pass through and not list: Linux opens it so. Elsewhere it is named by its path from the
last that may be listed (`Folder.below`)."""
_FILE = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
_UNWAITED = _FILE | getattr(os, "O_NONBLOCK", 0)
"""Opens a file and waits for no pipe's writer."""
_OF_A_PROCESS = re.compile(r"/dev/fd|/proc/[0-9]+/fd")
"""The folder of what a process holds open. A name there is what a shell opened, whatever its text says (Linux)."""
TEXT, FILE, FOLDER = "text", "file", "folder"
"""What a link stands in the place of: a text that a person writes, a file that another repository made, a folder."""
TRUST_BYTES = 1 << 20
SIGNATURE_BYTES = 1 << 16
KNOWLEDGE_BYTES = 1 << 30
"""The most that root reads of a trust file, of a signature and of a Knowledge base file, which another account put in a
folder found above the current one: far above what each holds."""


class Folder:
    """An open folder: its `path`, with no link in it; `fd`, its descriptor, closed with it, and `below`, its path from there,
    empty for the open folder itself; its `owner`, read once it was open; and `trees`, each folder that holds a `.git`, from
    the root down to this one."""

    def __init__(self, path: str, fd: int | None, below: str, trees: tuple[str, ...]):
        self.path, self.fd, self.below, self.trees = path, fd, below, trees
        self.owner = (os.fstat(fd) if fd is not None and not below else self._stat("")).st_uid

    def close(self, close: Callable[[int], None] = os.close) -> None:
        """`close` is bound here: the interpreter ends a module's names before the last folders."""
        if self.fd is not None:
            close(self.fd)
            self.fd = None

    __del__ = close

    def at(self, name: str) -> str:
        """`name` in this folder, from `fd`."""
        return os.path.join(self.below, name) if name else self.below

    def _stat(self, name: str) -> os.stat_result:
        try:
            return os.stat(self.at(name), dir_fd=self.fd, follow_symlinks=False)
        except OSError as refusal:
            raise _of(refusal, os.path.join(self.path, name) if name else self.path) from None

    def stat(self, name: str) -> os.stat_result | None:
        """What stands at `name`, a link not followed; None where nothing does."""
        try:
            return self._stat(name)
        except (FileNotFoundError, NotADirectoryError):
            return None

    def enter(self, name: str) -> "Folder":
        """The folder `name`, no link followed; `..`, the one above."""
        up = name == os.pardir
        path = os.path.dirname(self.path) if up else os.path.join(self.path, name)
        trees = tuple(tree for tree in self.trees if tree != self.path) if up else self.trees
        entered = _opened(path, self.at(name), self.fd, trees)
        return entered if up else entered.judged()

    def judged(self) -> "Folder":
        """This folder, itself among its `trees` where a `.git` stands in it (`_holds_git`)."""
        if _holds_git(self.at(""), self.fd):
            self.trees = (*self.trees, self.path)
        return self


def _holds_git(folder: str | Path, fd: int | None = None) -> bool:
    """Whether a `.git` stands in `folder`, a folder or a file, whether git opens it or not. One that the system does not tell
    of counts."""
    try:
        os.stat(os.path.join(folder, GIT), dir_fd=fd, follow_symlinks=False)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        pass
    return True


def _of(refusal: OSError, path: str) -> OSError:
    """`refusal`, met at a name below an open folder, as that of the whole `path`."""
    return OSError(refusal.errno, refusal.strerror, path)


def _opened(path: str, name: str, above: int | None, trees: tuple[str, ...]) -> Folder:
    if not DESCRIPTORS:
        return Folder(path, None, path, trees)
    for flags in dict.fromkeys((_FOLDER, _ABOVE)):
        try:
            return Folder(path, os.open(name, flags, dir_fd=above), "", trees)
        except PermissionError:
            continue
        except OSError as refusal:
            raise _of(refusal, path) from None
    return Folder(path, None if above is None else os.dup(above), name, trees)


class Link(NamedTuple):
    """A link met on a way: `folder`, the one it stands in; `last`, whether the way ended with it."""

    path: str
    text: str
    owner: int
    folder: Folder
    last: bool


class Way(NamedTuple):
    """Where a path leads: the links met, in order; `at`, the last folder on the way; and the names left from there: none
    where the way ends at that folder, one where `found` is what stands at it, else the names that nothing stands at."""

    asked: str
    links: tuple[Link, ...]
    at: Folder
    left: tuple[str, ...]
    found: os.stat_result | None

    @property
    def folder(self) -> Folder | None:
        return None if self.left else self.at

    @property
    def stands(self) -> bool:
        return not self.left or self.found is not None

    @property
    def path(self) -> str:
        return os.path.join(self.at.path, *self.left)


def walk(path: str | os.PathLike[str], start: Folder | None = None) -> Way:
    """The way `path` leads, from `start`, or else from the root, or from the current folder where it is relative; what a process
    holds open, no folder, is the end of one. Raises the system's `OSError`, at the whole path, where it does not say what
    stands at a name on it, its `way` the one walked so far."""
    try:
        named = b"\0" not in os.fsencode(path)
    except UnicodeEncodeError:
        named = False
    if not named:
        raise OSError(errno.EINVAL, "no path of this system", os.fspath(path))
    if start is None and os.name != "nt" and not os.path.isabs(path):
        start = _here()
    if start is None:
        whole = Path(os.path.abspath(path) if os.name == "nt" else path)
        at, parts, asked = _top(whole.anchor), list(whole.parts[1:]), str(whole)
    else:
        at, parts, asked = start, list(Path(path).parts), str(Path(start.path, path))
    links: list[Link] = []
    try:
        while parts:
            name = parts.pop(0)
            if name == os.pardir:
                at = at.enter(name) if os.path.dirname(at.path) != at.path else at
                continue
            found = at.stat(name)
            if found is None:
                return Way(asked, tuple(links), at, (name, *parts), None)
            if stat.S_ISLNK(found.st_mode):
                if not parts and _OF_A_PROCESS.fullmatch(at.path):
                    held = os.stat(at.at(name), dir_fd=at.fd)
                    if not stat.S_ISDIR(held.st_mode):
                        return Way(asked, tuple(links), at, (name,), held)
                try:
                    text = link_text(at.at(name), at.fd)
                except OSError as refusal:
                    raise _of(refusal, os.path.join(at.path, name)) from None
                links.append(Link(os.path.join(at.path, name), text, found.st_uid, at, not parts))
                if len(links) > LINKS:
                    return Way(asked, tuple(links), at, (name, *parts), None)
                to = Path(text)
                if to.anchor:
                    to = Path(os.path.join(at.path, text))
                    at = _top(to.anchor)
                parts = [*(to.parts[1:] if to.anchor else to.parts), *parts]
            elif stat.S_ISDIR(found.st_mode):
                at = at.enter(name)
            else:
                return Way(asked, tuple(links), at, (name, *parts), None if parts else found)
    except OSError as refusal:
        refusal.way = Way(asked, tuple(links), at, (name, *parts), None)
        raise
    return Way(asked, tuple(links), at, (), None)


def _top(anchor: str) -> Folder:
    return _opened(anchor, anchor, None, ()).judged()


def _here() -> Folder:
    """The current folder, opened as itself: this account can be shut out of one above it, which counts for a tree then."""
    try:
        path = Path(os.getcwd())
    except PermissionError as refusal:
        raise runtime.untold(refusal) from None
    return _opened(str(path), os.curdir, None, tuple(str(folder) for folder in (*reversed(path.parents), path) if _holds_git(folder)))


# -- links in a git working tree -----------------------------------------------------------------------------------


def git_tree() -> str | None:
    """The working tree that git gives as this command is run (`GIT_DIR`, `GIT_WORK_TREE`, `core.worktree`), where no `.git`
    stands at its top, which `Folder.trees` would hold. A door that finds its clone has asked git already (`runtime.TREE`);
    else it is asked once, at the first link that no `.git` stands above."""
    if not runtime.TREE:
        try:
            runtime.TREE.append(_given_by_git())
        except TesseraError:  # this machine has no git, which gives no tree then
            runtime.TREE.append(None)
    top = runtime.TREE[0]
    return None if top is None or os.path.lexists(os.path.join(top, GIT)) else top


def _given_by_git() -> str | None:
    if opened.is_root():
        from . import cloneowner  # root's alone

        told = cloneowner.given(runtime.current_folder())
        return None if told is None else str(told[0])
    from .gitio import Git

    top = Git(Path(os.curdir)).run("rev-parse", "--show-toplevel")
    return top.lines[0] if top.returncode == 0 and top.lines else None


def _tree_of(folder: Folder) -> str | None:
    """The git working tree that `folder` is in, the innermost that a `.git` tells, or the one that git gives."""
    if folder.trees:
        return folder.trees[-1]
    top = git_tree()
    try:
        return None if top is None else next(
            (str(above) for above in (Path(folder.path), *Path(folder.path).parents) if os.path.samefile(above, top)), None)
    except OSError:
        return top  # the system does not tell: it counts, as in `Folder.judged`


def _named(path: str, tree: str) -> str:
    """`path` as its working tree names it, or whole outside it, with each `..` that it was given."""
    return path.removeprefix(os.path.join(tree, "")).replace(os.sep, "/")


def unlink_folder(link: str) -> str:
    """The `next:` of a folder that is a link."""
    return f"make {in_next(link, 'the folder named above')} a folder of the clone, not a link, then run the command again"


def unlink_file(name: str, ours: str = "") -> str:
    """The `next:` of a file that is a link, `name` as a `next:` writes it; `ours`, what who made the link does, by default for a
    text."""
    ours = ours or f"put the text in {name} itself, then run the command again (another name may be a link to {name})"
    return (f"if you made this link, {ours}; if someone else's change brought the link, remove it, and copy nothing from "
            "where it leads")


def refuse_links(way: Way, what: str) -> None:
    """Refused where a link met on the way stands in a git working tree, wherever it leads; `what` the way is of."""
    link, tree = next(((link, tree) for link in way.links if (tree := _tree_of(link.folder)) is not None), (None, None))
    if link is None:
        return
    name, leads = _named(link.path, tree), f"a link to {visible(link.text)}"
    shown, asked = visible(name), visible(_named(way.asked, tree))
    found = f"{shown} is {leads}" if shown == asked else f"{asked} is reached through {shown}, {leads}"
    if what == FOLDER or not link.last:
        raise Misplaced(Diagnostic(
            UNREACHABLE, asked, "a link of a git working tree stands on the way, and tessr reads no knowledge base through one",
            "a path with no link of the working tree", found, unlink_folder(name)))
    kept = file_in_next(name)
    raise Misplaced(Diagnostic(
        UNREACHABLE, asked, "this file is a link of a git working tree, and tessr reads no knowledge file through one",
        "a file, not a link", found, unlink_file(kept, "" if what == TEXT else f"copy the file itself to {kept}")))


# -- whose a folder is ---------------------------------------------------------------------------------------------


def account(uid: int) -> str:
    """The name of the account `uid`, its number where it has none."""
    import pwd  # a refusal's alone, and Windows has none

    try:
        return visible(pwd.getpwuid(uid).pw_name)
    except KeyError:
        return str(uid)


def _left_out(uid: int) -> bool:
    """Whether `uid` is the number that Linux gives for every account that a user namespace leaves out."""
    if not hasattr(os, "O_PATH"):
        return False
    try:
        if uid != int(Path("/proc/sys/kernel/overflowuid").read_bytes()):
            return False
        return sum(int(line.split()[2]) for line in Path("/proc/self/uid_map").read_bytes().splitlines()) < 2 ** 32 - 1
    except (OSError, ValueError, IndexError):
        return uid == 65534


def _ours(uid: int) -> bool:
    """The account's own or root's."""
    return uid == ROOT or uid == os.geteuid() and not _left_out(uid)


def _cached(uid: int) -> bool:
    """`_ours`, for a cache: an account shown as the number of those left out has its own served."""
    return uid in (ROOT, os.geteuid())


def _met(way: Way) -> list[tuple[str, int]]:
    """What the links of `way` lead through, in order: the folder that each stands in, and the link; each with its owner."""
    return [(place, owner) for link in way.links for place, owner in ((link.folder.path, link.folder.owner), (link.path, link.owner))]


def _ended(way: Way) -> list[tuple[str, int]]:
    return [(way.at.path, way.at.owner)] if not way.left else []


def _foreign(name: str, way: Way, passes: Callable[[int], bool], ends: Callable[[int], bool]) -> str | None:
    """What of `way`, the one to `name`, belongs to neither of those that pass, as a refusal's `found` says it: a link, the
    folder that one stands in, or the folder at the end, which `ends` judges; None where all pass."""
    met, end = _met(way), _ended(way)
    first = next(((place, owner) for place, owner in met if not passes(owner)), None) or \
        next(((place, owner) for place, owner in end if not ends(owner)), None)
    if first is None:
        return None
    belongs = f"{visible(first[0])}, which belongs to {account(first[1])}"
    if not way.links:
        return belongs
    link = way.links[0]
    if not link.last or first == met[0]:
        return f"{visible(name)}, which leads through {belongs}"
    if first == met[1]:  # the link itself: then what it leads to
        after = next((each for each in met[2:] if not passes(each[1])), None) or next(iter(end), None)
        belongs = visible(way.path) if after is None else f"{visible(after[0])}, which belongs to {account(after[1])}"
    return f"{visible(name)}, a link of {account(link.owner)} to {belongs}"


def found(holder: str, folder: str, name: str, files: Callable[[Path], list[Path]]) -> Way | None:
    """The way to the knowledge folder `name` of the folder `folder` of `holder`, which nobody named, judged; None where the
    search goes up: nothing stands at it. Refused where one of the three is another account's, or a link on the way stands
    in a git working tree. It can lead to no folder, which the caller refuses. For root, another account's is served where
    root's `safe.directory` names `holder`, `files` being those of it that are read (ADR-3.2.2)."""
    try:
        top = walk(holder)
        middle = walk(folder, top.at)
        last = walk(name, middle.at) if middle.folder is not None else None
    except OSError as refusal:
        if not DESCRIPTORS:  # nobody's owner is asked there yet (AC-662)
            return None
        raise _closed(refusal, holder) from None
    stands = last is not None and (last.stands or bool(last.links))
    if not stands and not middle.links:
        return None
    if DESCRIPTORS:
        place = os.path.join(holder, folder)
        ways = ((holder, top), (place, middle), *([(os.path.join(place, name), last)] if stands else []))
        if opened.is_root():
            other = next(((at, owner) for _, way in ways for at, owner in (*_met(way), *_ended(way)) if owner != ROOT), None)
            if other is not None:
                return _lent(holder, f"{folder}/{name}", *other, files)
        for at, way in ways:
            foreign = _foreign(at, way, _ours, _ours)
            if foreign is not None:
                raise Misplaced(Diagnostic(
                    UNREACHABLE, visible(at), "tessr reads a knowledge folder that nobody named only where it is yours or root's",
                    "a knowledge folder that you or root own, with the folders that hold it, or one that you name", foreign + _holding(holder, at),
                    _outside(holder, ", and ") + "leave it to a person to name this knowledge folder in TESSR_KB_DIR"))
    if not stands:
        return None
    whole = Way(os.path.join(holder, folder, name), (*top.links, *middle.links, *last.links), last.at, last.left, last.found)
    refuse_links(whole, FOLDER)
    return whole


def _lent(holder: str, folder: str, other: str, owner: int, files: Callable[[Path], list[Path]]) -> Way:
    """The way to the knowledge folder of another account that root's `safe.directory` names (`cloneowner.lend`)."""
    from . import cloneowner  # root's alone

    kept = cloneowner.lend(holder, folder, other, owner, files)
    return Way(os.path.join(holder, folder), (), Folder(kept.path, os.dup(kept.fd), "", ()), (), None)


def _outside(holder: str, then: str) -> str:
    return "" if os.path.dirname(holder) == holder else f"run it outside {in_next(holder, 'the folder named above')}{then}"


def _holding(holder: str, place: str) -> str:
    """What `found` adds where `_outside` cannot repeat `holder`, and the location is another `place`."""
    return "" if holder == place else unrepeated(holder, "; the folder that holds it is")


def _closed(refusal: OSError, holder: str) -> Misplaced:
    place = visible(refusal.filename or holder)
    return Misplaced(Diagnostic(
        UNREACHABLE, place, "the system does not say what stands here, on the way to a knowledge folder or in it", "a path that this account may look at",
        f"{place}: {refusal.strerror}{_holding(holder, str(refusal.filename or holder))}", _outside(holder, ", or ") + "have a person open it to this account"))


# -- the cache -----------------------------------------------------------------------------------------------------


def enter_cache(root: str, below: tuple[str, ...]) -> Folder:
    """The folder `below`, a path of names, of the cache folder `root` opened, those that are not there made, and its files
    named from there for as long as it is kept (`opened.spot`). `root` belongs to the account or to root, or else the nearest folder above
    it that is there; each folder below it, to the account."""
    at, place = _kept(root, None, _cached), root
    for name in below:
        place = os.path.join(place, name)
        at = _kept(place, at, lambda uid: uid == os.geteuid())
    if opened.is_root():
        opened.hold([opened.Folder(os.path.abspath(place), os.dup(at.fd), own=True)], ROOT)
    opened.OPEN[place] = at
    return at


def _kept(place: str, above: Folder | None, ends: Callable[[int], bool]) -> Folder:
    """The folder `place` of a cache, judged, made first where it is not there: what another account made meanwhile is judged
    too."""
    asked = place if above is None else os.path.basename(place)
    way = walk(asked, above)
    if not way.stands:
        _refuse_cache(place if way.links else way.at.path, way._replace(left=()), _cached)
        made(way)
        way = walk(asked, above)
    _refuse_cache(place, way, ends)
    if way.folder is None:
        raise OSError(errno.ENOTDIR, os.strerror(errno.ENOTDIR), place)
    return way.folder


def _refuse_cache(place: str, way: Way, ends: Callable[[int], bool]) -> None:
    foreign = _foreign(place, way, _cached, ends)
    if foreign is not None and opened.is_root():
        raise opened.foreign_cache(visible(place), foreign)
    if foreign is not None:
        raise Misplaced(Diagnostic(
            UNREACHABLE, visible(place), "tessr keeps the cache of a knowledge folder only in a folder that nobody else can change",
            "a cache folder that you or root own, and in it a tessera/ of yours", foreign,
            "set XDG_CACHE_HOME to a folder of yours, then run the command again"))


def made(way: Way) -> Folder:
    """The folder that `way` leads to, each folder left on it made in the one above, open. None is made where a `..` is left:
    to the system it leads nowhere, and once the name before it was made it would climb."""
    if os.pardir in way.left:
        raise OSError(errno.ENOENT, os.strerror(errno.ENOENT), way.path)
    at = way.at
    for name in way.left:
        at = _make_folder(at, name)
    return at


def _make_folder(at: Folder, name: str) -> Folder:
    try:
        os.mkdir(at.at(name), dir_fd=at.fd)
    except FileExistsError:
        pass  # another process made it since, or no folder stands there: `enter` tells
    except OSError as refusal:
        raise _of(refusal, os.path.join(at.path, name)) from None
    return at.enter(name)


# -- the files -----------------------------------------------------------------------------------------------------


def names(folder: Folder) -> list[str]:
    """The names in `folder`, read from the open folder; refused where this account may pass through it and not list it."""
    try:
        return os.listdir(folder.path if folder.fd is None or folder.below else folder.fd)
    except OSError as refusal:
        code = errno.EACCES if refusal.errno == errno.EBADF else refusal.errno  # opened to be passed through alone
        raise _closed(OSError(code, os.strerror(code), folder.path), os.sep) from None


def read(way: Way, limit: int = KNOWLEDGE_BYTES) -> bytes:
    """The bytes of the file that `way` ends at, from the folder it stands in, and through no link put there since. What is no
    ordinary file is refused, and not waited for, but for what a shell opened. In a folder of another account that root reads
    (`opened.lent`), so is a file that its owner may not read, or of more than `limit` bytes."""
    if opened.lent(way.at.path):
        with opened.stream(way.path) as file:
            data = file.read(limit + 1)
        if len(data) > limit:
            raise OSError(errno.EFBIG, f"more than {limit} bytes", way.path)
        return data
    held = _OF_A_PROCESS.fullmatch(way.at.path) is not None
    try:
        if way.found is None:
            code = errno.ENOENT if way.left else errno.EISDIR
            raise OSError(code, os.strerror(code))
        _ordinary(way.found, held)
        if way.at.fd is None:
            return runtime.read_bytes(Path(way.path))
        flags = os.O_RDONLY | os.O_CLOEXEC if held else _UNWAITED
        with open(way.at.at(way.left[0]), "rb", opener=lambda name, _: os.open(name, flags, dir_fd=way.at.fd)) as file:
            _ordinary(os.fstat(file.fileno()), held)
            return file.read()
    except OSError as refusal:
        raise _of(refusal, way.path) from None


def _ordinary(found: os.stat_result, held: bool) -> None:
    if not held and not stat.S_ISREG(found.st_mode):
        raise OSError(errno.EINVAL, "no ordinary file")


def inside(folder: Folder, name: str, what: str) -> Way:
    """The way to the file `name` of a knowledge folder, refused through a link of a git working tree, and through any link in
    a folder of another account that root reads (`opened.lent`)."""
    if opened.lent(folder.path):
        found = folder.stat(name)
        if found is not None and stat.S_ISLNK(found.st_mode):
            raise opened.linked(os.path.join(folder.path, name), "file")
        return Way(os.path.join(folder.path, name), (), folder, (name,), found)
    way = walk(name, folder)
    refuse_links(way, what)
    return way


def given(path: str | os.PathLike[str], what: str = FILE, shell: bool = True) -> bytes:
    """The bytes of a knowledge file, a signature or a trust file that a caller gives by its path, through no link of a git
    working tree. `shell` False, for the engine: what a shell opened, the command that sent the path had, and no other."""
    way = walk(path)
    refuse_links(way, what)
    if not shell and _OF_A_PROCESS.fullmatch(way.at.path):
        raise OSError(errno.EINVAL, "what a shell opened for another process", os.fspath(path))
    return read(way)
