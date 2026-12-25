"""The commit and the landing a `next:` prints, each written in one place (ADR-26.2.19, ADR-26.2.24.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .errors import operand
from .gitio import Git

AGAIN = "and run it again"
"""The words of a landing before the command that printed it."""
NAMED_DOCUMENTS = 10
"""The most documents of one folder that a commit always names one by one (ADR-26.2.19)."""
MARKDOWN = ".md"
WAITING = {"MERGE_HEAD": "merge", "CHERRY_PICK_HEAD": "cherry-pick"}
"""What waits for its commit, by the file of a git directory that says so."""
_PATHSPEC_SPECIAL = frozenset("*?[\\")


def land(what: str, remote: str, branch: str, then: str = "", said: str = AGAIN, fetches: bool = False) -> str:
    """The landing of `what` on the default branch `branch`, a step in words from another branch, then the command line
    `then`, after `said`. With a remote the landing is made there, so `then` opens with the fetch that brings it
    (ADR-26.2.24.2), unless it reads the default branch only once it has fetched it itself (`fetches`)."""
    landing = f"land {what} on {operand(branch)} {'(merge or pull request)' if remote else '(merge or cherry-pick)'}"
    return f"{landing}, {said}: {then if fetches else after_fetch(remote, then)}" if then else landing


def after_fetch(remote: str, then: str) -> str:
    """`then` after the fetch of `remote`, which brings a landing made there; `then` alone in Local mode."""
    return f"git fetch {operand(remote)} && {then}" if remote else then


@dataclass(frozen=True)
class Changes:
    """What git reports of the working tree: the paths whose index entry differs from `HEAD`'s (`staged`), every path
    untracked or changed, those included (`changed`), each path the index holds renamed, with its name in `HEAD`
    (`renamed`), those neither the index nor the working tree holds any more, which `git add` refuses (`gone`), those the
    index alone holds, which `git add` takes out of it so that no commit by paths knows them (`dropped`), and the
    merge or the cherry-pick that waits for its commit, during which git refuses a commit by paths (`waits`)."""

    staged: frozenset[str]
    changed: frozenset[str]
    renamed: Mapping[str, str]
    gone: frozenset[str] = frozenset()
    dropped: frozenset[str] = frozenset()
    waits: str = ""


def changes(git: Git) -> Changes:
    records = iter(git.check("status", "--porcelain=v1", "-z", "--untracked-files=all", "--renames").stdout.split(b"\0"))
    staged: set[str] = set()
    changed: set[str] = set()
    renamed: dict[str, str] = {}
    gone: set[str] = set()
    dropped: set[str] = set()
    untracked: set[str] = set()
    for record in records:
        if not record:
            continue
        index, path = record[:1], record[3:].decode("utf-8", "surrogateescape")
        names = [path]
        if b"R" in record[:2] or b"C" in record[:2]:
            source = next(records).decode("utf-8", "surrogateescape")
            if b"R" in record[:2]:
                names.append(source)
            if index == b"R":
                renamed[path] = source
                gone.add(source)
        changed.update(names)
        if index == b"D":
            gone.add(path)
        if index in (b"A", b"R", b"C") and record[1:2] == b"D":
            dropped.add(path)
        if index == b"?":
            untracked.add(path)
        elif index not in b" !":
            staged.update(names)
    waits = next((what for name, what in WAITING.items() if (git.git_dir() / name).exists()), "")
    return Changes(frozenset(staged), frozenset(changed), renamed, frozenset(gone - untracked), frozenset(dropped), waits)


@dataclass(frozen=True)
class Files:
    """What a commit brings beside the files its command line always names: the pathspecs that name them, the files
    those name, and the names in `HEAD` of those renamed."""

    named: tuple[str, ...] = ()
    paths: frozenset[str] = frozenset()
    gone: tuple[str, ...] = ()


def commit(message: str, paths: Iterable[str], index: Changes, files: Files = Files(), held: Files = Files()) -> str:
    """`git add` of `paths`, each one file, and of `files`, then their commit under `message`, with `held`, the files
    the command staged itself. A path that is gone takes no `git add`. Where `index` holds a change to any other path,
    the commit names its own, so that what was staged for something else stays staged; with none that git still knows,
    the `git add` leaves nothing to commit. While a merge or a cherry-pick
    waits for its commit, the line is the `git add` alone, empty with nothing to add: that commit takes the files
    (ADR-26.2.19, ADR-26.2.24.2)."""
    paths = list(dict.fromkeys(paths))
    added = [*(literal(path) for path in paths if path not in index.gone), *files.named]
    staging = _add(added)
    if index.waits:
        return staging
    line = f"{staging} && {commit_staged(message)}" if staging else commit_staged(message)
    if index.staged <= {*paths, *files.paths, *files.gone, *held.paths, *held.gone}:
        return line
    gone = [literal(path) for path in (*(path for path in paths if path in index.gone), *files.gone, *held.gone)]
    dropped = {literal(path) for path in index.dropped}
    known = [name for name in dict.fromkeys([*added, *held.named, *gone]) if name not in dropped]
    return f"{line} -- {' '.join(map(operand, known))}" if known else staging


def finish_first(index: Changes, again: str) -> str:
    """The line of a commit that the merge or the cherry-pick under way cannot hold, since it lands alone: that one's
    own commit first, then `again`, the command that printed the line (ADR-26.2.24.2)."""
    return f"finish the {index.waits} under way first, then run it again: {again}"


def put_back(paths: Iterable[str]) -> str:
    """The restore of `paths`, each one file of `HEAD`, in the index and the working tree: the undo of what a command
    wrote there, and of nothing else (ADR-26.2.24.2)."""
    return _add([literal(path) for path in paths], "git restore --staged --worktree --")


def put_back_from(index: str, worktree: str, staged: Iterable[str], standing: Iterable[str]) -> list[str]:
    """`put_back` for files that held an edit not committed: `staged` as the tree `index` holds them, then `standing`,
    those the working tree held, as the tree `worktree` does."""
    return [line for line in (_add(map(literal, staged), f"git restore --source={index} --staged --"),
                              _add(map(literal, standing), f"git restore --source={worktree} --worktree --")) if line]


def commit_staged(message: str) -> str:
    """The commit of the whole index, the answer to a commit that was refused: what its reader staged for it."""
    return f"git commit -m {operand(message)}"


def stage(paths: Iterable[str], ignored: bool = False) -> str:
    """The `git add` of `paths`, each one file, `ignored` where a `.gitignore` file names them; empty for none."""
    return _add([literal(path) for path in paths], "git add -f" if ignored else "git add")


def _add(named: Iterable[str], verb: str = "git add") -> str:
    words = [operand(name) for name in named]
    return " ".join([verb, *words]) if words else ""


def grouped(paths: Iterable[str], folders: Iterable[str], index: Changes) -> list[str]:
    """The pathspecs that name `paths`: each by its own, but for more than `NAMED_DOCUMENTS` markdown files of one of
    `folders`, `""` for the repository root, the folder's pattern less every other file `index` shows changed there,
    where that takes fewer operands (ADR-26.2.19)."""
    paths = list(dict.fromkeys(paths))
    others = sorted(index.changed - set(paths), key=lambda path: path.encode("utf-8", "surrogateescape"))
    held: dict[str, list[str]] = {}
    deepest = sorted(set(folders), key=len, reverse=True)
    for path in paths:
        folder = next((folder for folder in deepest if _under(path, folder)), None)
        if folder is not None and path.endswith(MARKDOWN):
            held.setdefault(folder, []).append(path)
    patterns: dict[str, list[str]] = {}
    for folder, documents in held.items():
        pattern = folder_documents(folder, [path for path in others if path.endswith(MARKDOWN) and _under(path, folder)])
        if len(documents) > NAMED_DOCUMENTS and pattern is not None and len(pattern) < len(documents):
            patterns.update({path: pattern for path in documents})
    return list(dict.fromkeys(name for path in paths for name in patterns.get(path, [literal(path)])))


def naming(paths: Iterable[str], folders: Iterable[str], index: Changes) -> Files:
    """What a commit of `paths` names, `grouped` by `folders`, those that are gone each by its own name."""
    paths = list(dict.fromkeys(paths))
    return Files(tuple(grouped([path for path in paths if path not in index.gone], folders, index)), frozenset(paths),
                 tuple(path for path in paths if path in index.gone))


def _under(path: str, folder: str) -> bool:
    return folder == "" or path.startswith(f"{folder}/")


def literal(path: str) -> str:
    """The pathspec of the one file `path`, which git reads neither as a pattern nor as an option."""
    return f":(literal){path}" if path.startswith((":", "-")) or _PATHSPEC_SPECIAL.intersection(path) else path


def folder_documents(folder: str, others: Iterable[str]) -> list[str] | None:
    """The pathspecs of every markdown file below `folder`, `""` for the repository root, less the files `others`; None
    where the folder's name is not its own pathspec (`literal`)."""
    if folder and literal(folder) != folder:
        return None
    excluded = [f":(exclude,literal){path}" if literal(path) != path else f":(exclude){path}" for path in others]
    return [f"{folder}/*.md" if folder else "*.md", *excluded]
