"""The `next:` that repairs an object store git cannot read (ADR-29.2.5): what is damaged, looked for in the clone's own
store, and the commands that repair it. Loaded by a failure alone. The engine runs none of them, and no line takes away
what git cannot make again."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from . import clonefiles, ownfiles
from .errors import TesseraError, operand
from .gitio import read_private
from .objectview import alternate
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
        self.within = self.git_dir == self.top / ".git"

    def written(self, name: str) -> str:
        return f".git/{name}" if self.within else str(self.git_dir / name)

    def path(self, name: str) -> str:
        return operand(self.written(name))

    def line(self, *commands: str) -> str:
        """`commands` as one line, each run once the one before it succeeded; a multi-pack-index is moved first."""
        first = [f"cd {operand(str(self.top))}"] if self.within else []
        moves = [f"mv {self.path(f'objects/pack/{name}')} {self.path(free(self.git_dir, name))}" for name in LISTINGS
                 if clonefiles.stands(self.git_dir / "objects/pack" / name)]
        return " && ".join([*first, *moves, *commands])

    def from_top(self) -> str:
        """The option of a fetch through a repository made in the git directory, run from anywhere: a relative URL of the
        clone's remote counts from the top of its working tree (ADR-29.2.5)."""
        return f"-C {operand(str(self.top))}"

    def folder(self) -> str:
        """The first of `repair`, `repair-2` and so on that does not exist or is empty."""
        number = 1
        while True:
            name = "repair" if number == 1 else f"repair-{number}"
            path = self.git_dir / name
            if not clonefiles.stands(path) or clonefiles.is_folder(path) and not clonefiles.names(path):
                return name
            number += 1

    def half_moved(self) -> str | None:
        """The folder of a repair that was stopped between its two moves: the store has no folder `pack`, the old packs
        lie in this one and the new ones still wait there."""
        if clonefiles.stands(self.git_dir / "objects/pack"):
            return None
        return next((path.name for path in (self.git_dir / name for name in sorted(clonefiles.names(self.git_dir)))
                     if path.name.startswith("repair") and clonefiles.is_folder(path / "pack") and clonefiles.is_folder(path / "objects/pack")), None)


def aside(git: Git, path: Path, name: str) -> str:
    """The command that moves `path` out of git's way, into the shared git directory, where what it holds is kept."""
    kept = git.shared_dir()
    return f"mv {operand(str(path))} {operand(str(kept / free(kept, name)))}"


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
    places = Places(git)
    stopped = places.half_moved()
    if stopped is not None:
        packs = operand(str(places.git_dir / stopped / "objects/pack"))
        return f"end the repair that was stopped before its last move: mv {packs} {operand(str(places.git_dir / 'objects'))}/"
    named = NAMED_PACK.search(said)
    packs = damaged_packs(git, places.git_dir / "objects/pack", None if named is None else f"pack-{named.group(1)}",
                          named is None and not lacked)
    if packs.unindexed:
        return index_line(places, packs.unindexed[0])
    if packs.damaged:
        return pack_line(git, places, packs.damaged[0])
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
    line = places.line(f"mkdir -p {folder}", f"GIT_OBJECT_DIRECTORY={folder} git index-pack {pack}")
    return f"write the index of a pack again: {line}"


def pack_line(git: Git, places: Places, name: str) -> str:
    """The history taken again from a remote, with what git can still read of the clone's own; in a partial clone, the
    damaged pack moved aside where all that it holds came from the remote, which gives it again."""
    guide = page(PACK_GUIDE)
    name_of_folder = places.folder()
    if git.promisors():
        folder = places.git_dir / "objects/pack"
        held = {Path(listed).suffix: listed for listed in sorted(clonefiles.names(folder)) if listed.startswith(f"{name}.")}
        if ".promisor" not in held:
            return f"follow {guide}"
        files = " ".join(places.path(f"objects/pack/{held[suffix]}")
                         for suffix in sorted(held, key=lambda one: (FIRST.index(one) if one in FIRST else len(FIRST), one)))
        kept = places.path(f"{name_of_folder}/pack")
        line = places.line(f"mkdir -p {kept}", f"mv {files} {kept}/")
        return f"move the damaged pack aside, which git fetches again: {line}"
    remote = bringing(git)
    source = "<repository>" if remote is None else operand(remote)
    folder = places.path(name_of_folder)
    form = "" if git.object_format() == "sha1" else f"--object-format={git.object_format()} "
    configuration = operand(str(places.git_dir / "config"))
    both = (f"GIT_OBJECT_DIRECTORY={places.path(f'{name_of_folder}/objects')} "
            f"GIT_ALTERNATE_OBJECT_DIRECTORIES={operand(alternate(places.written('objects')))}")
    stands = "" if places.within else f"{places.from_top()} "
    line = places.line(
        f"git init -q --bare {form}{folder}",
        f"git {stands}--git-dir={folder} -c include.path={configuration} fetch -q {source} '+refs/*:refs/all/*'",
        *(f"{both} git update-ref refs/repair/{oid} {oid}" for oid in merging(places.git_dir)),
        f"{both} git {UNGRAPHED} repack -a",
        f"mv {places.path('objects/pack')} {folder}/",
        f"mv {places.path(f'{name_of_folder}/objects/pack')} {places.path('objects')}/")
    none = ("" if remote is not None else "; <repository> is the path or URL of a repository that holds this history; where "
            f"there is none, follow {guide}")
    return (f"while no other git runs in this clone, take again what is damaged: {line}; {places.path(f'{name_of_folder}/pack')}"
            f" keeps the damaged pack; where the line stops at the repack, follow {guide}{none}")


def merging(git_dir: Path) -> list[str]:
    """The commits that a merge in progress names, in the clone or in a linked worktree: `MERGE_HEAD` alone can keep one,
    and `git repack` does not read it."""
    found: list[str] = []
    linked = git_dir / "worktrees"
    for tree in (git_dir, *(linked / name for name in sorted(clonefiles.names(linked)))):
        found += (read_private(tree / "MERGE_HEAD") or b"").decode("ascii", "replace").split()
    return [oid for oid in dict.fromkeys(found) if ID.fullmatch(oid)]


# -- one object ----------------------------------------------------------------------------------------------------

def object_line(git: Git, places: Places, lacked: list[str]) -> str:
    """The object in `lacked` fetched, or, where git names none, each that `git fsck` lists; first, what keeps git from
    reading or writing it moved aside."""
    folder = places.git_dir / "objects"
    moves = [aside(git, folder / "pack" / name, name) for name in LISTINGS if clonefiles.stands(folder / "pack" / name)]
    if lacked:
        stands = git.objects_dir() / lacked[0][:2] / lacked[0][2:]
        if clonefiles.stands(stands):
            moves.append(aside(git, stands, lacked[0]))
    first = "".join(f"{move} && " for move in moves)
    why = "move aside what can keep git from reading its objects, then " if moves else ""
    remote = bringing(git)
    source = "<repository>" if remote is None else operand(remote)
    fetch = f"git {UNGRAPHED} -c fetch.negotiationAlgorithm=noop fetch --no-tags --no-write-fetch-head {UNMAINTAINED} {source}"
    if refs_lack(git, places.git_dir):
        apart = operand(str(places.git_dir / "no-refs"))
        form = "" if git.object_format() == "sha1" else f"--object-format={git.object_format()} "
        fetch = (f"git init -q --bare {form}{apart} && GIT_OBJECT_DIRECTORY={operand(str(folder))} git {places.from_top()} "
                 f"--git-dir={apart} -c include.path={operand(str(places.git_dir / 'config'))} fetch -q --no-tags "
                 f"{UNMAINTAINED} {source}")
    other = ("<repository> the path or URL of a repository that holds the object" if remote is None else
             f"where {remote} does not hold the object, put in its place the path or URL of a repository that does")
    if lacked:
        return f"{why}fetch the object: {first}{fetch} {lacked[0]}; {other}"
    return f"{why}list the objects that are missing: {first}git fsck; then fetch each: {fetch} <id>; {other}"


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
    for name in (*git.promisors(), _allocator_remote(git), "origin", *remotes):
        if name in remotes:
            return name
    return None


def _allocator_remote(git: Git) -> str | None:
    import tomllib

    try:
        allocator = tomllib.loads(ownfiles.text(git.worktree, REGISTRIES_FILE) or "").get("allocator")
    except (OSError, ValueError, TesseraError):
        return None
    return allocator.get("remote") if isinstance(allocator, dict) else None
