"""The commit and the landing a `next:` prints, each written in one place (ADR-26.2.19, ADR-26.2.24.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .errors import branch_in_next, operand
from .gitio import Git

AGAIN = "and run it again"
"""The words of a landing before the command that printed it."""
_PATHSPEC_SPECIAL = frozenset("*?[\\")


def land(what: str, remote: str, branch: str, then: str = "", said: str = AGAIN, fetches: bool = False) -> str:
    """The landing of `what` on the default branch `branch`, a step in words from another branch, then the command line
    `then`, after `said`. With a remote the landing is made there, so `then` opens with the fetch that brings it
    (ADR-26.2.24.2), unless it reads the default branch only once it has fetched it itself (`fetches`)."""
    landing = f"land {what} on {branch_in_next(branch, operand)} {'(merge or pull request)' if remote else '(merge or cherry-pick)'}"
    return f"{landing}, {said}: {then if fetches else after_fetch(remote, then)}" if then else landing


def after_fetch(remote: str, then: str) -> str:
    """`then` after the fetch of `remote`, which brings a landing made there; `then` alone in Local mode."""
    return f"git fetch {operand(remote)} && {then}" if remote else then


@dataclass(frozen=True)
class Changes:
    """What git reports of the working tree: the paths whose index entry differs from `HEAD`'s (`staged`), every path
    untracked or changed, those included (`changed`), and each path the index holds renamed, with its name in `HEAD`
    (`renamed`)."""

    staged: frozenset[str]
    changed: frozenset[str]
    renamed: Mapping[str, str]


def changes(git: Git) -> Changes:
    records = iter(git.check("status", "--porcelain=v1", "-z", "--untracked-files=all", "--renames").stdout.split(b"\0"))
    staged: set[str] = set()
    changed: set[str] = set()
    renamed: dict[str, str] = {}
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
        changed.update(names)
        if index not in b" ?!":
            staged.update(names)
    return Changes(frozenset(staged), frozenset(changed), renamed)


@dataclass(frozen=True)
class Files:
    """What a commit brings beside the files its command line always names: the pathspecs that name them in `git add`,
    the files those name, and the names in `HEAD` of those renamed."""

    named: tuple[str, ...] = ()
    paths: frozenset[str] = frozenset()
    gone: tuple[str, ...] = ()


def commit(message: str, paths: Iterable[str], files: Files = Files(), index: Changes | None = None) -> str:
    """`git add` of `paths`, each one file, and of `files`, then their commit under `message`. Where `index` holds a
    change to any other path, the commit names its own, so that what was staged for something else stays staged
    (ADR-26.2.19)."""
    paths = list(paths)
    named = [*map(literal, paths), *files.named]
    line = f"git add {' '.join(map(operand, named))} && git commit -m {operand(message)}"
    if index is None or index.staged <= {*paths, *files.paths, *files.gone}:
        return line
    return f"{line} -- {' '.join(map(operand, [*named, *map(literal, files.gone)]))}"


def literal(path: str) -> str:
    """The pathspec of the one file `path`, which git reads neither as a pattern nor as an option."""
    return f":(literal){path}" if path.startswith((":", "-")) or _PATHSPEC_SPECIAL.intersection(path) else path


def named_file(path: str) -> str:
    """The one file `path` as an operand of a git command that takes pathspecs."""
    return operand(literal(path))


def folder_documents(folder: str, others: Iterable[str]) -> list[str] | None:
    """The pathspecs of every markdown file below `folder`, `""` for the repository root, less the files `others`; None
    where the folder's name is not its own pathspec (`literal`)."""
    if folder and literal(folder) != folder:
        return None
    excluded = [f":(exclude,literal){path}" if literal(path) != path else f":(exclude){path}" for path in others]
    return [f"{folder}/*.md" if folder else "*.md", *excluded]
