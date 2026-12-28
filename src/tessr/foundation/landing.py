"""The commit and the landing a `next:` prints, each written in one place (ADR-26.2.19, ADR-26.2.24.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from . import clonefiles
from .errors import branch_in_next, operand
from .gitio import SQUASHED, Git, Pathspec, read_message

AGAIN = "and run it again"
"""The words of a landing before the command that printed it."""
NAMED_DOCUMENTS = 10
"""The most documents of one folder that a commit always names one by one (ADR-26.2.19)."""
MARKDOWN = ".md"
HEADS = {"MERGE_HEAD": "merge", "CHERRY_PICK_HEAD": "cherry-pick", "REVERT_HEAD": "revert"}
"""The operation under way, by the file of a git directory that names its commit."""
UNMERGED = frozenset({b"DD", b"AU", b"UD", b"UA", b"DU", b"AA", b"UU"})
"""How `git status` shows a path in conflict."""
_PATHSPEC_SPECIAL = frozenset("*?[\\")


def land(what: str, remote: str, branch: str, then: str = "", said: str = AGAIN, fetches: bool = False) -> str:
    """The landing of `what` on the default branch `branch`, a step in words from another branch, then the command line
    `then`, after `said`. With a remote the landing is made there, so `then` opens with the fetch that brings it
    (ADR-26.2.24.2), unless it reads the default branch only once it has fetched it itself (`fetches`)."""
    landing = f"land {what} on {branch_in_next(branch)} {'(merge or pull request)' if remote else '(merge or cherry-pick)'}"
    return f"{landing}, {said}: {then if fetches else after_fetch(remote, then)}" if then else landing


def after_fetch(remote: str, then: str) -> str:
    """`then` after the fetch of `remote`, which brings a landing made there; `then` alone in Local mode."""
    return f"git fetch {operand(remote)} && {then}" if remote else then


@dataclass(frozen=True)
class Changes:
    """What git reports of the working tree: the paths whose index entry differs from `HEAD`'s (`staged`), every path
    untracked or changed, those included (`changed`), each path the index holds renamed, with its name in `HEAD`
    (`renamed`), those neither the index nor the working tree holds any more, which `git add` refuses (`gone`), those the
    index alone holds, which `git add` takes out of it so that no commit by paths knows them (`dropped`), and the git
    operation under way, empty for none (`operation`)."""

    staged: frozenset[str]
    changed: frozenset[str]
    renamed: Mapping[str, str]
    gone: frozenset[str] = frozenset()
    dropped: frozenset[str] = frozenset()
    operation: str = ""


def changes(git: Git) -> Changes:
    records = iter(git.check("status", "--porcelain=v1", "-z", "--untracked-files=all", "--renames").stdout.split(b"\0"))
    staged: set[str] = set()
    changed: set[str] = set()
    renamed: dict[str, str] = {}
    gone: set[str] = set()
    dropped: set[str] = set()
    untracked: set[str] = set()
    conflict = False
    for record in records:
        if not record:
            continue
        index, path = record[:1], record[3:].decode("utf-8", "surrogateescape")
        names = [path]
        conflict = conflict or record[:2] in UNMERGED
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
    return Changes(frozenset(staged), frozenset(changed), renamed, frozenset(gone - untracked), frozenset(dropped),
                   under_way(git, bool(staged), conflict))


def under_way(git: Git, staged: bool, conflict: bool = False) -> str:
    """The git operation that its reader has not finished, whose commit is not ours to enter (ADR-26.2.24.2), empty for
    none: the first that the clone's git directory shows, a squash merge only while something is `staged`, since git
    leaves its message behind, its text under the name `MERGE_MSG` where its author keeps its lines (ADR-6.2); else
    `conflict`, where the index holds a path in conflict."""
    home = git.git_dir()
    if clonefiles.exists(home / "rebase-merge"):
        return "rebase"
    if clonefiles.exists(home / "rebase-apply"):
        return "git am" if clonefiles.exists(home / "rebase-apply/applying") else "rebase"
    for name, operation in HEADS.items():
        if clonefiles.exists(home / name):
            return operation
    try:
        listed = clonefiles.content(home / "sequencer/todo")
    except OSError:
        listed = b""
    if listed.startswith((b"pick", b"revert")):
        return "cherry-pick" if listed.startswith(b"pick") else "revert"
    if staged and (clonefiles.exists(home / "SQUASH_MSG")
                   or (read_message(home / "MERGE_MSG") or b"").split(b"\n", 1)[0] == SQUASHED):
        return "squash merge"
    return "conflict" if conflict else ""


@dataclass(frozen=True)
class Files:
    """What a commit brings beside the files its command line always names: the pathspecs that name them, the files
    those name, and the names in `HEAD` of those renamed."""

    named: tuple[str, ...] = ()
    paths: frozenset[str] = frozenset()
    gone: tuple[str, ...] = ()


def commit(message: str, paths: Iterable[str], index: Changes, files: Files = Files(), held: Files = Files()) -> str:
    """`git add` of `paths`, each one file, and of `files`, then their commit under `message`, with `held`, the files
    the command staged itself. A path that is gone takes no `git add`. The commit always names its files, so that what is
    staged for something else stays staged, before the line is printed or after (ADR-26.2.24.2); with none that git still
    knows, the `git add` leaves nothing to commit (ADR-26.2.19). A git operation under way ends first (`after_operation`),
    so that a path the index lost is no longer in `HEAD`, and one it holds alone is."""
    paths = list(dict.fromkeys(paths))
    added = [*(literal(path) for path in paths if path not in index.gone), *files.named]
    staging = f"git add {_operands(added)}" if added else ""
    line = f"{staging} && {commit_staged(message)}" if staging else commit_staged(message)
    gone = [literal(path) for path in (*(path for path in paths if path in index.gone), *files.gone, *held.gone)]
    lost = {literal(path) for path in (index.gone if index.operation else index.dropped)} - {*held.named}
    known = [name for name in dict.fromkeys([*added, *held.named, *gone]) if name not in lost]
    return f"{line} -- {_operands(known)}" if known else staging


def after_operation(index: Changes, line: str) -> str:
    """`line`, whole, whose commit no git operation under way may take (ADR-26.2.24.2): that operation first, in words,
    since each ends by a command of its own; `line` as it is with none."""
    return f"{finish(index.operation)}; then: {line}" if index.operation else line


def finish(operation: str) -> str:
    return f"finish the {operation} first"


def free(git: Git, path: str, beyond: frozenset[str] | None = None) -> bool:
    """Whether `git checkout <commit> -- <path>` would write over no work (ADR-26.2.24.2): nothing stands at `path` in the
    working tree, an ignored file and a file in the place of one of its folders included, and the index holds there no
    version that `HEAD` does not. `beyond`: every path of such a version (`beyond_head`), where a caller asks of many."""
    place = git.worktree / path
    for folder in list(place.relative_to(git.worktree).parents)[:-1]:
        above = git.worktree / folder
        if clonefiles.stands(above) and (clonefiles.is_link(above) or not clonefiles.is_folder(above)):
            return False
    return not clonefiles.stands(place) and not (uncommitted(git, path) if beyond is None else path in beyond)


def uncommitted(git: Git, path: str) -> bool:
    """Whether the index holds at `path` a version that `HEAD` does not."""
    shown = git.run("diff-index", "--cached", "--name-status", "--no-renames", "-z", "HEAD", "--", literal(path))
    return shown.returncode != 0 or any(status != b"D" for status in shown.stdout.split(b"\0")[:-1:2])


def beyond_head(git: Git) -> frozenset[str] | None:
    """Every path at which the index holds a version that `HEAD` does not, told by one git process; None where git tells
    none, as before a first commit."""
    shown = git.run("diff-index", "--cached", "--name-status", "--no-renames", "-z", "HEAD")
    if shown.returncode != 0:
        return None
    fields = shown.stdout.split(b"\0")
    return frozenset(path.decode("utf-8", "surrogateescape") for status, path in zip(fields[::2], fields[1::2]) if status != b"D")


def undone(paths: Iterable[str], tree: str, commit: str) -> str:
    """The undo of a command that wrote `paths`, each one file, and staged them on `commit`, the index then `tree`: the
    change in reverse, which git refuses whole over a later edit of the same lines or one not staged
    (ADR-26.2.24.2). The refresh keeps git from refusing a file whose date alone changed."""
    return (f"git update-index -q --refresh && git diff-tree -p --binary --no-ext-diff {tree} {commit} -- "
            f"{_operands(map(literal, paths))} | git apply --index --whitespace=nowarn")


def unmarked(marked: Mapping[str, Iterable[str]]) -> str:
    """The commands that take the marks that hide a change from git off the files of `marked`, by the option of
    `git update-index` that takes each off: one command for each, since git reads one of the two options alone."""
    return " && ".join(f"git update-index {option} -- {_operands(paths)}" for option, paths in marked.items())


def commit_staged(message: str) -> str:
    """The commit of the whole index: printed alone only while the index holds nothing else than what its line is about,
    and no git operation is under way (ADR-26.2.24.2)."""
    return f"git commit -m {operand(message)}"


def stage(paths: Iterable[str], ignored: bool = False) -> str:
    """The `git add` of `paths`, each one file, `ignored` where a `.gitignore` file names them; empty for none."""
    named = _operands(map(literal, paths))
    if not named:
        return ""
    return f"git add -f {named}" if ignored else f"git add {named}"


def _operands(named: Iterable[str]) -> str:
    return " ".join(operand(name) for name in named)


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
    return Pathspec(f":(literal){path}") if path.startswith((":", "-")) or _PATHSPEC_SPECIAL.intersection(path) else path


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
