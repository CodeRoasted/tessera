"""The `next:` that repairs an object store git cannot read (ADR-29.2.5): what is damaged, looked for in the clone's own
store, and the commands that repair it. Loaded by a failure alone. The engine runs none of them, and no line takes away
what git cannot make again."""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from . import clonefiles, ownfiles
from .errors import TesseraError, operand
from .objectview import alternate, named_from
from .opened import stream
from .runtime import read_bytes
from .wire import REGISTRIES_FILE
from .words import page

if TYPE_CHECKING:
    from .gitio import Git

PACK_GUIDE = "docs/user-guide-depth/020-errors-by-code.md#5-a-damaged-pack-get-out-what-git-can-still-read"
"""UGD-20.5: what a person does where no line repairs a damaged pack."""
NAMED_PACK = re.compile(r"\bpack-([0-9a-f]{64}|[0-9a-f]{40})\.[a-z]+")
"""A file of a pack in git's words."""
PACK_FILE = re.compile(r"(pack-(?:[0-9a-f]{64}|[0-9a-f]{40}))\.(pack|idx)")
ID = re.compile(r"[0-9a-f]{64}|[0-9a-f]{40}")
LISTINGS = ("multi-pack-index", "multi-pack-index.d")
"""The multi-pack-index and the folder of a chain of them, which git can write again."""
UNGRAPHED = "-c core.commitGraph=false"
UNMAINTAINED = "--no-auto-maintenance"
"""On every fetch that a line prints into the clone's own objects (ADR-29.2.5): the
`git gc --auto` that a fetch can start deletes the packs of a store that it reads from a repository with no ref to them."""
FIRST = (".pack", ".idx", ".promisor")
"""The files of a pack, in the order that a line names them; any other follows."""
LEADING = ("GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_OBJECT_DIRECTORY",
           "GIT_QUARANTINE_PATH", "GIT_REFERENCE_BACKEND", "GIT_WORK_TREE")
"""The variables that lead a git of a line to another repository (ADR-29.2.5)."""


class Unset(NamedTuple):
    """What a line that makes a repository, moves a file or writes a ref says where the reader's shell can hold a
    variable of `LEADING`: `first`, before every command, and `last`, after them all. Both are empty where none is set."""

    first: str
    last: str

    @classmethod
    def of(cls, variables: Mapping[str, str]) -> Unset:
        """Of `variables`, those of the command that is refused, whose shell runs the line."""
        names = [name for name in LEADING if name in variables]
        if not names:
            return cls("", "")
        if "GIT_DIR" in variables:
            names.append("GIT_DIR")
        return cls(f"unset {' '.join(sorted(names))} && ", "; in fish, set -e stands for unset")


def at_git_dir(git_dir: Path, top: Path | None = None) -> str:
    """The options that lead a git to `git_dir`, whatever folder the shell is in: once a line has unset the variables,
    git would look for a repository there. It starts in `top`, from which a relative URL counts, else in `git_dir`."""
    folder, named = named_from(git_dir if top is None else top, git_dir)
    return f"-C {operand(str(folder))} --git-dir={operand(named)} "


class Packs(NamedTuple):
    """The damaged packs of a store: those whose index alone is damaged, and the others, by name."""

    unindexed: list[str]
    damaged: list[str]


class Places:
    """How a line writes the paths of a clone: in its main working tree, from its top, where the line first goes; in a
    linked worktree, or where the git directory lies elsewhere, in full."""

    def __init__(self, git: Git):
        self.top = Path(os.path.abspath(git.worktree))
        self.git_dir = git.shared_dir()
        self.unset = Unset.of(git.environment.variables)
        self.within = self.git_dir == self.top / ".git"

    def written(self, name: str) -> str:
        return f".git/{name}" if self.within else str(self.git_dir / name)

    def path(self, name: str) -> str:
        return operand(self.written(name))

    def listings(self) -> list[str]:
        """The names of the multi-pack-index files that the store has."""
        return [name for name in LISTINGS if clonefiles.stands(self.git_dir / "objects/pack" / name)]

    def line(self, *commands: str) -> str:
        """`commands` as one line, each run once the one before it succeeded; a multi-pack-index is moved first."""
        first = [f"cd {operand(str(self.top))}"] if self.within else []
        moves = [into_new(self.path(f"objects/pack/{name}"), self.path(free(self.git_dir, name))) for name in self.listings()]
        return " && ".join([*first, *moves, *commands])

    def folder(self) -> str:
        """The first of `repair`, `repair-2` and so on that does not exist or is empty, here and in the store, where the
        line writes the new pack under the same name: git cannot move a pack to another disk."""
        number = 1
        while True:
            name = "repair" if number == 1 else f"repair-{number}"
            if all(not clonefiles.stands(path) or clonefiles.is_folder(path) and not clonefiles.names(path)
                   for path in (self.git_dir / name, self.git_dir / "objects" / name)):
                return name
            number += 1

    def half_moved(self) -> str | None:
        """The folder of a repair that was stopped between its two moves: the store has no folder `pack`, the old packs
        lie in this one and the new one still waits in the store's folder of that name."""
        if clonefiles.stands(self.git_dir / "objects/pack"):
            return None
        return next((name for name in sorted(clonefiles.names(self.git_dir)) if name.startswith("repair")
                     and clonefiles.is_folder(self.git_dir / name / "pack")
                     and clonefiles.is_folder(self.git_dir / "objects" / name)), None)


def aside(git: Git, path: Path, name: str) -> str:
    """The commands that move `path` out of git's way, into the shared git directory, where what it holds is kept."""
    kept = git.shared_dir()
    return into_new(operand(str(path)), operand(str(kept / free(kept, name))))


def into_new(path: str, folder: str) -> str:
    """The commands that move `path` into `folder`, which they make, both written as operands: `mkdir`, with no `-p`,
    stops a line pasted again before its move takes the place of what the first one kept (ADR-29.2.5)."""
    return f"mkdir {folder} && mv {path} {folder}/"


def free(folder: Path, name: str) -> str:
    """`<name>.aside`, with a number after it where that name is taken in `folder`: no move takes the place of a file
    that an earlier one kept, and two names can be written alike."""
    kept, number = f"{name}.aside", 1
    while clonefiles.stands(folder / kept):
        number += 1
        kept = f"{name}.aside-{number}"
    return kept


def store_line(git: Git, said: str, lacked: list[str]) -> str:
    """The `next:` for the clone's object store, from what git `said` of its failure and the id in `lacked`, if any, that
    the store lacks."""
    promisors = git.promisors()
    if promisors and lacked and NAMED_PACK.search(said) is None:
        remote = promisors[0]
        return ("this clone is partial: bring what it left out, and leave nothing out again: "
                f"git fetch --refetch --no-filter {operand(remote)} && "
                f"git config --unset {operand(f'remote.{remote}.partialclonefilter')}")
    places = Places(git)
    stopped = places.half_moved()
    if stopped is not None:
        store, unset = places.git_dir / "objects", places.unset
        return (f"end the repair that was stopped before its last move: {unset.first}"
                f"mv {operand(str(store / stopped))} {operand(str(store / 'pack'))}{unset.last}")
    named = NAMED_PACK.search(said)
    packs = damaged_packs(git, places.git_dir / "objects/pack", None if named is None else f"pack-{named.group(1)}",
                          named is None and not lacked)
    if packs.unindexed:
        return index_line(places, packs.unindexed[0])
    if packs.damaged:
        return pack_line(git, places, packs.damaged)
    return object_line(git, places, lacked)


# -- the packs -----------------------------------------------------------------------------------------------------

def damaged_packs(git: Git, folder: Path, named: str | None, read: bool) -> Packs:
    """The damaged packs among those of `folder` and the one that git `named`, which can be another store's: one of its
    two files is there without the other, or its index ends with a checksum that is not that of its bytes. The index
    alone is damaged where the pack ends with its own checksum. To `read` is to compare each pack's own checksum too:
    git can stop at a damaged object without a word."""
    files: dict[str, set[str]] = {}
    for listed in sorted(clonefiles.names(folder)):
        if (found := PACK_FILE.fullmatch(listed)) is not None:
            files.setdefault(found.group(1), set()).add(found.group(2))
    algorithm = git.object_format()
    unindexed, damaged = [], []
    for name, held in files.items():
        if "pack" not in held:
            damaged.append(name)
        elif "idx" not in held or not whole(folder / f"{name}.idx", algorithm):
            (unindexed if whole(folder / f"{name}.pack", algorithm) else damaged).append(name)
        elif read and not whole(folder / f"{name}.pack", algorithm):
            damaged.append(name)
    if named is not None and named not in unindexed and named not in damaged:
        damaged.insert(0, named)
    return Packs(unindexed, damaged)


def whole(path: Path, algorithm: str) -> bool:
    """Whether `path`, a pack or its index, ends with the checksum of the bytes before it. A file that the system does
    not let this account read is not called damaged."""
    digest = hashlib.new(algorithm)
    try:
        with stream(path) as file:
            left = os.fstat(file.fileno()).st_size - digest.digest_size
            if left <= 0:
                return False
            while left:
                read = file.read(min(left, 1 << 20))
                if not read:
                    return False
                digest.update(read)
                left -= len(read)
            return file.read() == digest.digest()
    except (OSError, TesseraError):
        return True


def index_line(places: Places, name: str) -> str:
    """The index of a whole pack written again: the empty folder keeps git from comparing each object with the one that
    the damaged index leads to."""
    folder = places.path(places.folder())
    pack = places.path(f"objects/pack/{name}.pack")
    unset = places.unset if places.listings() else Unset("", "")
    leads = at_git_dir(places.git_dir) if unset.first and not places.within else ""
    line = places.line(f"mkdir -p {folder}", f"GIT_OBJECT_DIRECTORY={folder} git {leads}index-pack {pack}")
    return f"write the index of a pack again: {unset.first}{line}{unset.last}"


def pack_line(git: Git, places: Places, damaged: list[str]) -> str:
    """The history taken again from a remote, with every object of the clone's own packs; in a partial clone, the first
    of the `damaged` packs moved aside where all that it holds came from the remote, which gives it again. Post: a line
    that moves the packs away has first written each object that git finds in them, or has stopped."""
    guide, unset = page(PACK_GUIDE), places.unset
    name_of_folder = places.folder()
    packs = places.git_dir / "objects/pack"
    promisors = git.promisors()
    if promisors is None:
        return f"follow {guide}"
    if promisors:
        name = damaged[0]
        held = {Path(listed).suffix: listed for listed in sorted(clonefiles.names(packs)) if listed.startswith(f"{name}.")}
        if ".promisor" not in held:
            return f"follow {guide}"
        files = " ".join(places.path(f"objects/pack/{held[suffix]}")
                         for suffix in sorted(held, key=lambda one: (FIRST.index(one) if one in FIRST else len(FIRST), one)))
        kept = places.path(f"{name_of_folder}/pack")
        line = places.line(f"mkdir -p {kept}", f"mv {files} {kept}/")
        return git.kept_from_promisors() or f"move the damaged pack aside, which git fetches again: {unset.first}{line}{unset.last}"
    remote = bringing(git)
    source = "<repository>" if remote is None else operand(remote)
    folder = places.path(name_of_folder)
    form = "" if git.object_format() == "sha1" else f"--object-format={git.object_format()} "
    configuration = operand(str(places.git_dir / "config"))
    fetched = operand(alternate(places.written(f"{name_of_folder}/objects")))
    unlisted = [name for name in damaged if clonefiles.stands(packs / f"{name}.pack")
                and not (clonefiles.stands(packs / f"{name}.idx") and whole(packs / f"{name}.idx", git.object_format()))]
    hiding = [*(name for name in sorted(clonefiles.names(packs)) if name.startswith("pack-") and name.endswith(".keep")),
              *(f"{name}.idx" for name in unlisted if clonefiles.stands(packs / f"{name}.idx"))]
    made = f"objects/{name_of_folder}"
    apart, leads = ((f"--git-dir={folder} ", "") if places.within else
                    (at_git_dir(places.git_dir / name_of_folder, places.top), at_git_dir(places.git_dir)))
    line = places.line(
        f"git init -q --bare {form}{folder}",
        f"git {apart}-c include.path={configuration} fetch -q {source} '+refs/*:refs/all/*'",
        *(f"mv {places.path(f'objects/pack/{name}')} {folder}/" for name in hiding),
        f"mkdir -p {places.path(made)}",
        f"GIT_ALTERNATE_OBJECT_DIRECTORIES={fetched} git {leads}{UNGRAPHED} pack-objects --all --keep-unreachable "
        f"{places.path(f'{made}/pack')} < /dev/null",
        f"mv {places.path('objects/pack')} {folder}/",
        f"mv {places.path(made)} {places.path('objects/pack')}")
    lost = "".join(f"; no list of what {name} held is left: to look in it, follow {guide}" for name in unlisted)
    none = ("" if remote is not None else "; <repository> is the path or URL of a repository that holds this history; where "
            f"there is none, follow {guide}")
    return (f"while no other git runs in this clone, take again what is damaged: {unset.first}{line}; "
            f"{places.path(f'{name_of_folder}/pack')} keeps the damaged pack; where the line stops at pack-objects, "
            f"follow {guide}{lost}{unset.last}{none}")


# -- one object ----------------------------------------------------------------------------------------------------

def object_line(git: Git, places: Places, lacked: list[str]) -> str:
    """The object in `lacked` fetched, or, where git names none, each that `git fsck` lists; first, what keeps git from
    reading or writing it moved aside."""
    folder = places.git_dir / "objects"
    moves = [aside(git, folder / "pack" / name, name) for name in places.listings()]
    if lacked:
        stands = git.objects_dir() / lacked[0][:2] / lacked[0][2:]
        if clonefiles.stands(stands):
            moves.append(aside(git, stands, lacked[0]))
    first = "".join(f"{move} && " for move in moves)
    unset = first_unset = places.unset if moves else Unset("", "")
    leads = at_git_dir(places.git_dir) if unset.first else ""
    goes = at_git_dir(places.git_dir, places.top) if leads else ""
    why = "move aside what can keep git from reading its objects, then " if moves else ""
    remote = bringing(git)
    source = "<repository>" if remote is None else operand(remote)
    fetch = (f"git {goes}{UNGRAPHED} -c fetch.negotiationAlgorithm=noop fetch --no-tags --no-write-fetch-head "
             f"{UNMAINTAINED} {source}")
    if refs_lack(git, places.git_dir):
        unset, apart = places.unset, places.git_dir / "no-refs"
        form = "" if git.object_format() == "sha1" else f"--object-format={git.object_format()} "
        fetch = (f"git init -q --bare {form}{operand(str(apart))} && GIT_OBJECT_DIRECTORY={operand(str(folder))} "
                 f"git {at_git_dir(apart, places.top)}-c include.path={operand(str(places.git_dir / 'config'))} fetch -q --no-tags "
                 f"{UNMAINTAINED} {source}")
    other = ("<repository> the path or URL of a repository that holds the object" if remote is None else
             f"where {remote} does not hold the object, put in its place the path or URL of a repository that does")
    if lacked:
        return f"{why}fetch the object: {unset.first}{first}{fetch} {lacked[0]}; {other}{unset.last}"
    return (f"{why}list the objects that are missing: {first_unset.first}{first}git {leads}fsck; "
            f"then fetch each: {unset.first}{fetch} <id>; {other}{unset.last}")


def refs_lack(git: Git, git_dir: Path) -> bool:
    """Whether a ref, or the detached `HEAD` of a worktree, names an object that the store lacks: a fetch into the clone
    then exits 1, though the object has come."""
    listed = git._run(("for-each-ref", "--format=%(objectname)"), None).text.split()
    linked = git_dir / "worktrees"
    trees = [linked / name for name in clonefiles.names(linked)]
    for head in (git_dir / "HEAD", *(tree / "HEAD" for tree in trees)):
        try:
            listed.append(read_bytes(head).decode("ascii", "replace").strip())
        except OSError:
            continue
    named = sorted({oid for oid in listed if ID.fullmatch(oid)})
    asked = "".join(f"{oid}\n" for oid in named).encode("ascii")
    done = git._run(("-c", "core.multiPackIndex=false", "cat-file", "--batch-check"), asked)
    return any(line.endswith(" missing") for line in done.text.splitlines())


# -- the remote ----------------------------------------------------------------------------------------------------

def bringing(git: Git) -> str | None:
    """The remote an object that this clone lacks is fetched from: its promisor remote, else the one that the
    configuration names, else `origin`, else the first it has; None when it has none."""
    remotes = git._remotes()
    for name in (*(git.promisors() or ()), _allocator_remote(git), "origin", *remotes):
        if name in remotes:
            return name
    return None


def _allocator_remote(git: Git) -> str | None:
    from . import toml

    try:
        allocator = toml.loads(ownfiles.text(git.worktree, REGISTRIES_FILE) or "").get("allocator")
    except (OSError, ValueError, TesseraError):
        return None
    return allocator.get("remote") if isinstance(allocator, dict) else None
