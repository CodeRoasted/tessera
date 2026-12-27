"""The files that Tessera names itself (ADR-39.2.1): its configuration, its ignore list, its Moves file, the
attributes files, and those that `tessr setup agents` manages. Their names come from this product, neither from git's list
of the tree nor from the person who types the command, so whoever writes a branch can put a link at one, and what the
link's end holds would be shown, or committed, as the clone's own.

Here alone is it decided whether such a file may be read or written: `_end` follows the links of the folders on its path,
and refuses (`LeadsOut`) an end outside the working tree or in a git directory, whatever stands there and whether
anything does; and a link in the place of the file itself, wherever that leads (`_follows`). A file is then opened at the
end so found, never through a link of its folders again, and its last name is not followed there. Before a byte of it is
read, the system is asked where the open file stands, or, where it does not say, the path is judged again.

For root a link in the place of a folder leads out too, wherever it leads (ADR-3.2.2): `_end` refuses the first link on
the path and looks at nothing that it names. The file is then read and written from the folders that root opened
(`clonefiles`, `runtime`), which refuse a link put there since."""

from __future__ import annotations

import io
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from . import clonefiles
from .clonefiles import LINK_MET, UNFOLLOWED
from .errors import Diagnostic, file_in_next, operand, visible
from .opened import Linked, Misplaced, is_root, make_folder, repair
from .runtime import remove as _removed, rewrite as _rewritten, rewrite_text, write_atomic, write_new

GIT = ".git"
FOLDER = ".tessera/"
"""The folder whose files are Tessera's own, whatever their names."""
LINKS = 40
"""The links followed on one path before it is taken for a ring, as Linux takes it."""
NAMED = (f"{FOLDER}registries.toml", f"{FOLDER}ignore.toml", f"{FOLDER}moves", f"{FOLDER}.gitattributes", f"{FOLDER}kb/trust.toml")
"""The files of that folder that Tessera reads by name."""


class LeadsOut(Misplaced):
    """The refusal of a file whose path ends outside the clone, or in its git directory, and of a link in the place of the
    file: `E-ENGINE-UNREACHABLE`."""


def _identity(path: str) -> tuple[int, int] | None:
    """What tells the file or folder at `path` from every other, None where the system gives none: two spellings of one
    folder, on a disk that ignores case, are one folder."""
    try:
        found = os.stat(path)
    except (OSError, ValueError):
        return None
    return (found.st_dev, found.st_ino) if found.st_ino else None


def _git_directory(folder: str) -> bool:
    """Whether `folder` is a git directory, by its name or by what git itself asks of one: its `HEAD`, and its refs or the
    folder that it shares them with. So one of any name is, however git was told of it: `GIT_DIR`, a `.git` file, a bare
    repository."""
    return os.path.basename(folder).casefold() == GIT or os.path.lexists(os.path.join(folder, "HEAD")) and (
        os.path.isdir(os.path.join(folder, "refs")) or os.path.isfile(os.path.join(folder, "commondir")))


def _within(end: str, root: str) -> bool:
    """Whether `end`, a path with no link left in it, lies in the working tree `root` and in no git directory, one of a
    repository inside it included."""
    top = _identity(root)
    while end != root:
        found = _identity(end)
        if found is not None and found == top:
            break
        above = os.path.dirname(end)
        if _git_directory(end) or above == end:
            return False
        end = above
    return True


def _follows(path: str) -> bool:
    """Whether a link in the place of the file `path` is followed inside the clone: never for a file that Tessera names
    itself, since the link of a branch can name an ignored secret there (ADR-39.2.2); only for its folder,
    where git lists that as one link, and for the others that it holds."""
    return f"{path}/".startswith(FOLDER) and path not in NAMED


def _folder(root: str, folder: str) -> tuple[str, bool]:
    """Where the folder `folder` of the working tree `root` ends, its links followed, and whether it ends in the clone."""
    plain = os.path.join(root, *folder.split("/")) if folder else root
    end = os.path.realpath(plain)
    return end, end == plain or _within(end, root)


def _link(worktree: Path, path: str) -> str | None:
    """Root's: the first link on `path`, a folder on the way or its own name; None where it has none."""
    parts = path.split("/")
    return next((at for at in ("/".join(parts[:count]) for count in range(1, len(parts) + 1))
                 if clonefiles.is_link(os.path.join(worktree, at))), None)


def _place(worktree: Path, path: str) -> tuple[str, str, bool]:
    """The working tree with no link in its path, where `path`, relative to it with `/`, stands, the links of its folders
    followed, and its own where `_follows` says so, and whether it may be read and written there. For root, `path` as it is,
    and whether no link is on it."""
    if is_root():
        return str(worktree), os.path.join(worktree, path), _link(worktree, path) is None
    root = os.path.realpath(worktree)
    if _follows(path):
        return root, *_folder(root, path)
    folder, _, name = path.rpartition("/")
    above, inside = _folder(root, folder)
    end = os.path.join(above, name)
    return root, end, inside and not _git_directory(end) and not os.path.islink(end)


def _opened(fd: int) -> str | None:
    """Where the open file `fd` stands, as the system says it; None where it does not say (any but Linux)."""
    try:
        return os.readlink(f"/proc/self/fd/{fd}").removesuffix(" (deleted)")
    except OSError:
        return None


def _refusal(worktree: Path, path: str) -> LeadsOut:
    """Names `path`, the first link on it that leads out, or else its own, and the text of that link, which the tree itself
    holds. The end of a chain of links is not shown: a link outside the clone is the machine's own. Root is told whole paths."""
    if is_root():
        link = _link(worktree, path) or path
    else:
        parts, root = path.split("/"), os.path.realpath(worktree)
        link = next((at for at in ("/".join(parts[:count]) for count in range(1, len(parts)))
                     if os.path.islink(os.path.join(worktree, at)) and not _folder(root, at)[1]), path)
    try:
        leads = f"a link to {visible(clonefiles.target(os.path.join(worktree, link)))}"
    except (OSError, Misplaced):
        leads = "a link"
    own = link == path and f"{path}/" != FOLDER
    if is_root():
        path, link = os.path.join(worktree, path), os.path.join(worktree, link)
    if own:
        name = file_in_next(path)
        return LeadsOut(Diagnostic(
            "E-ENGINE-UNREACHABLE", path, "this file is a link, and tessr reads and writes no file of its own through one",
            "a file, not a link", f"{path} is {leads}",
            f"if you made this link, put the text in {name} itself, then run the command again (another name may be a link to "
            f"{name}); if someone else's change brought the link, remove it, and copy nothing from where it leads"))
    return LeadsOut(Diagnostic(
        "E-ENGINE-UNREACHABLE", path, "a link leads this file out of the clone or into its git directory, so tessr neither reads nor writes it"
        if not is_root() else "a link stands on the way to this file, and root's tessr follows none",
        "a file inside the working tree and outside its git directory", f"{path} is reached through {link}, {leads}",
        repair(f"make {operand(link)} a folder of the clone, not a link, then run the command again")))


def _end(worktree: Path, path: str) -> Path:
    """Where the file `path` stands, inside the clone; else `LeadsOut`."""
    _, end, inside = _place(worktree, path)
    if not inside:
        raise clonefiles.refused(_refusal(worktree, path)) if is_root() else _refusal(worktree, path)
    return Path(end)


def leads_out(worktree: Path, path: str) -> bool:
    """Whether `path` would be refused, for a caller that says so itself or goes on without the file."""
    return not _place(worktree, path)[2]


def allow(worktree: Path, *paths: str) -> None:
    """Refuse a command before it changes anything, where one of the files `paths`, which it will read or write, leads out
    or is a link."""
    for path in paths:
        _end(worktree, path)


def _name(at: str, root: str) -> str | None:
    """The name in the working tree `root` of `at`, a path with no link left in it: empty for the root itself; None
    outside."""
    top, parts = _identity(root), []
    while at != root:
        found = _identity(at)
        if found is not None and found == top:
            break
        above, part = os.path.split(at)
        if above == at:
            return None
        parts.append(part)
        at = above
    return "/".join(reversed(parts))


def _stored(root: str, name: str, store: tuple[int, int] | None) -> bool:
    """Whether `name`, a path of the working tree `root` with no link in it, is the git directory `store` or lies in it."""
    parts = name.split("/")
    return parts[0].casefold() == GIT or store is not None and any(
        _identity(os.path.join(root, *parts[:count])) == store for count in range(1, len(parts) + 1))


def below(worktree: Path, git_dir: Path, path: Path) -> list[str]:
    """The name in the working tree of `path`, an absolute path that the account or its git configuration spells, such as a
    hook's, when a branch can hold what stands there; none in the git directory `git_dir` or elsewhere, which only the
    account names. The path is walked as the system walks it, so `..`, and a link on the way to the clone, count for what
    they name. A link of the tree itself keeps its name, for `_end` to judge; one that leaves the tree before a `..` is the
    name answered. The account's own link, outside the tree or in the git directory, is followed one step at a time, so that a
    link of the tree that it leads to is met. Root's follows none, so it takes the path as it is spelled."""
    if is_root():
        return [path.relative_to(worktree).as_posix()] if path.is_relative_to(worktree) and not path.is_relative_to(git_dir) else []
    root, store = os.path.realpath(worktree), _identity(str(git_dir))
    at, name, linked, stored, parts = path.anchor, None, False, False, list(path.parts[1:])
    if path.is_relative_to(root):
        at, name, parts = root, "", list(path.relative_to(root).parts)
    followed = 0
    while parts:
        part = parts.pop(0)
        if part == os.pardir:
            end = os.path.realpath(at)
            if name and not stored and not _within(end, root):
                return [name]
            at, linked = os.path.dirname(end), False
            name = _name(at, root)
            stored = bool(name) and _stored(root, name, store)
            continue
        above, at = at, os.path.join(at, part)
        if (name is None or stored) and os.path.islink(at):
            followed += 1
            if followed > LINKS:
                return []
            to = Path(os.readlink(at))
            at, parts = above, [*to.parts, *parts]
            if to.anchor:
                at, name, linked, stored, parts = to.anchor, None, False, False, parts[1:]
            continue
        if name is None:
            at = os.path.realpath(at)
            name = _name(at, root)
            continue
        name = f"{name}/{part}" if name else part
        linked = linked or os.path.islink(at)
        stored = stored or name.casefold() == GIT or not linked and store is not None and _identity(at) == store
    return [name] if name and not stored else []


def is_file(worktree: Path, path: str) -> bool:
    if is_root():
        return held(worktree, path) is not None
    return clonefiles.leads_to_file(_end(worktree, path))


def held(worktree: Path, path: str) -> bytes | None:
    """The bytes of the file `path`; None where no file stands there."""
    end = _end(worktree, path)
    if is_root():
        return clonefiles.held(end, lambda: _refusal(worktree, path))
    if not clonefiles.leads_to_file(end):
        return None
    try:
        fd = os.open(end, UNFOLLOWED)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as refusal:
        if refusal.errno in LINK_MET:  # a link put there since `_end` looked
            raise _refusal(worktree, path) from None
        raise
    with open(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        opened = _opened(fd)
        if opened is None:
            _end(worktree, path)
        elif opened != str(end) and not _within(opened, os.path.realpath(worktree)):
            raise _refusal(worktree, path)  # a folder on the way that became a link since `_end` looked
        return file.read()


def configured(worktree: Path, git_dir: Path, path: Path) -> bytes | None:
    """The bytes of the file at `path`, as `below` takes it: `held` where a branch can hold it, else as the account's own
    links lead; None where no file stands there."""
    for name in below(worktree, git_dir, path):
        return held(worktree, name)
    return clonefiles.content(path) if clonefiles.leads_to_file(path) else None


def text(worktree: Path, path: str) -> str | None:
    """`held`, as Python reads a text: UTF-8, each line ending as LF."""
    data = held(worktree, path)
    return None if data is None else io.TextIOWrapper(io.BytesIO(data), "utf-8").read()


def _spot(worktree: Path, path: str) -> Path:
    """Where `path` is written, replaced or deleted: its own name, in the folder it is in, that folder's links followed. A link
    at that name is replaced, never followed (ADR-3)."""
    end = _end(worktree, path)
    if is_root():
        return end
    folder, _, name = path.rpartition("/")
    above, inside = _folder(os.path.realpath(worktree), folder)
    if not inside:
        raise _refusal(worktree, path)
    return Path(above) / name


def _ready(worktree: Path, path: str) -> Path:
    """`_spot`, its folder made where it is not there."""
    spot = _spot(worktree, path)
    make_folder(spot.parent)
    return spot


@contextmanager
def _refusing(worktree: Path, path: str) -> Iterator[None]:
    """A link put in the place of the file since `_end` looked is refused in the words of every account (ADR-39.2.2)."""
    try:
        yield
    except Linked:
        raise _refusal(worktree, path) from None


def write(worktree: Path, path: str, data: bytes, before: bytes | None) -> None:
    """The file `path` holding `data`, its folders made where they are not there. `before`: what this command read there,
    None where it found no file (`runtime.write_atomic`)."""
    with _refusing(worktree, path):
        write_atomic(_ready(worktree, path), data, before=before)


def rewrite(worktree: Path, path: str, before: bytes | None, after: bytes) -> None:
    """`write`, which keeps the mode of the file that it replaces."""
    spot = _ready(worktree, path)
    with _refusing(worktree, path):
        write_atomic(spot, after) if before is None else _rewritten(spot, before, after)


def revise(worktree: Path, path: str, before: str | None, after: str) -> None:
    """`write` for a file whose text, `before`, was read as `text` reads it."""
    spot = _ready(worktree, path)
    raw = held(worktree, path) if is_root() else None
    with _refusing(worktree, path):
        write_atomic(spot, after.encode("utf-8")) if before is None else rewrite_text(spot, before, after, raw)


def create(worktree: Path, path: str, data: bytes) -> bool:
    """`write_new` at `path`: False, and nothing written, where something stands there."""
    made = write_new(_spot(worktree, path), data)
    if made:
        return made


def remove(worktree: Path, path: str) -> None:
    _removed(_spot(worktree, path))


def through(worktree: Path, path: str) -> list[str]:
    """`path` and the one path of the working tree that its own link names, by that link's text; none where no link stands
    there, or where the text goes through another link. For root, `path` and what its own link names, by that link's text alone."""
    if is_root():
        return _named(worktree, path)
    root = os.path.realpath(worktree)
    at = os.path.join(root, *path.split("/"))
    try:
        named = os.path.join(os.path.dirname(at), os.readlink(at))
    except OSError:  # no link
        return []
    end = os.path.normpath(named)
    if not end.startswith(root + os.sep) or os.path.realpath(os.path.dirname(named)) != os.path.dirname(end):
        return []
    return [path, Path(end).relative_to(root).as_posix()]


def _named(worktree: Path, path: str) -> list[str]:
    if _link(worktree, path) != path:
        return []
    try:
        text = clonefiles.target(os.path.join(worktree, path))
    except (OSError, Misplaced):  # no link any more
        return []
    named = os.path.relpath(os.path.normpath(os.path.join(worktree, os.path.dirname(path), text)), worktree)
    return [path] if named.startswith(os.pardir) else [path, named]
