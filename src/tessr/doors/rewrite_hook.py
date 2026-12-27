"""What a hook asks of git alone before it asks the engine anything (ADR-26.2.18): which old tips the rebase or the amend
had, and whether anything the identity of a cited section reads differs between them and `HEAD`; whether git has just
staged a squash; and, before a commit, which commits the branch went back from, as `git reset HEAD~3` leaves them
(`left_tips`).

The proof of a step back is a step of the reflog of `HEAD`, from a commit to one of its ancestors, that a branch's own
reflog holds too, read by its ids alone (`_steps_back`). The reflogs and the commits are read from the files git keeps
(`_Files`, `_Commits`), and git is asked only for what no file gives, so that a commit starts no process for it. What
cannot be read is an answer too (`Left.unread`): it never ends the hook."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from itertools import count
from pathlib import Path
from typing import Any, TypeVar

from ..foundation import clonefiles
from ..foundation.errors import TesseraError, cause_of, fail
from ..foundation.gitio import SQUASHED, Git, Pathspec, StoredCommits, read_message, serve
from ..foundation.opened import is_root
from ..foundation.wire import REGISTRIES_FILE

COMMAND = "tessr system post-rewrite"
REBASE = "rebase"
UNDERWAY = ("rebase-merge", "rebase-apply")
"""The folders git keeps while a rebase is in progress: the hook runs again when it ends."""


T = TypeVar("T")


def visiting(git: Git, question: Callable[[Git], T]) -> T:
    """What `question` answers of the clone, its objects read by one reader in a view that is gone afterwards: a hook holds
    no engine's lock, so it writes no view in the clone (ADR-29.2.5)."""
    with git.visited() as visited:
        return serve(lambda: question(visited))


def no_commit(word: str) -> TesseraError:
    return fail("E-CLI-USAGE", COMMAND, "git gives this hook one line per rewritten commit, and none came: what the "
                "rebase or the amend moved is not checked", '"<old commit> <new commit>" lines on standard input',
                "nothing", "tessr check --was ORIG_HEAD" if word == REBASE else
                "have the tool that runs this hook pass its standard input to the command")


def old_tips(git: Git, word: str, given: bytes) -> list[str]:
    """The tips the work had: for a rebase the one git kept (`_kept`) where its history holds every old commit that
    `given`, the hook's standard input, lists, else the heads of that list. With no list, or one cut before it names an old
    commit, git's own record alone, and `E-CLI-USAGE` where it has none. None when nothing was rewritten, or when the amend is a step of a rebase still in
    progress."""
    underway = [folder for name in UNDERWAY if clonefiles.is_folder(folder := git.git_dir() / name)]
    if word != REBASE and underway:
        return []
    pairs = [line.split()[:2] for line in given.decode("ascii", "replace").splitlines() if line.strip()]
    old = [pair[0] for pair in pairs if _ID.fullmatch(pair[0]) and pair[1:] != pair[:1]]
    whole = all(len(pair) == 2 and all(map(_ID.fullmatch, pair)) for pair in pairs)
    if not pairs or not old and not whole:
        found = _kept(git, underway[0]) if word == REBASE and underway else _amended(git) if word != REBASE else None
        if found is None:
            raise no_commit(word)
        return [found]
    if not old or word != REBASE:
        return git.heads(old)
    for tip in filter(None, (*(_kept(git, folder) for folder in underway), _commit_at(git, "ORIG_HEAD"))):
        if git.heads([tip, *old]) == [tip]:
            return [tip]
    return git.heads(old)


def _kept(git: Git, folder: Path) -> str | None:
    """The tip the branch had, as git keeps it in `folder` while a rebase runs."""
    kept = (clonefiles.held(folder / "orig-head") or b"").decode("ascii", "replace").strip()
    return git.revision(kept) if _ID.fullmatch(kept) else None


def _commit_at(git: Git, name: str) -> str | None:
    """The commit at `name`, `ORIG_HEAD` or a place of a reflog, None where git names none or the clone lacks it."""
    read = git.run("rev-parse", "--verify", "--quiet", name)
    commit = read.text.strip()
    return git.revision(commit) if read.returncode == 0 and _ID.fullmatch(commit) else None


def _amended(git: Git) -> str | None:
    """The commit an amend replaced, from the reflog of `HEAD`: the entry before the last, where it has the parents of
    `HEAD`, as an amended commit has."""
    head, before = git.resolve("HEAD"), _commit_at(git, "HEAD@{1}")
    if head is None or before is None:
        return None
    now, then = git.objects([head, before])
    return before if git.parents(now) == git.parents(then) else None


def holds_squash(git: Git) -> bool:
    """Whether git runs the `post-merge` hook for a squash it has just staged (ADR-26.2.18): `SQUASH_MSG` opens with git's
    line for one, no merge is in progress, as one is while the hook runs for a merge commit, and `HEAD` did not move, as
    it does in a fast-forward."""
    folder = git.git_dir()
    if clonefiles.is_file(folder / "MERGE_HEAD"):
        return False
    if (read_message(folder / "SQUASH_MSG") or b"").split(b"\n", 1)[0] != SQUASHED:
        return False
    read = git.run("rev-parse", "HEAD", "ORIG_HEAD")
    return read.returncode == 0 and len(set(read.lines)) == 1


def judged_tips(git: Git, tips: list[str]) -> list[str]:
    """Those of `tips` for which `HEAD` can hold a moved Citation: that share its history, and between which and `HEAD`
    a commit of either side changes the configuration or a Registry's storage. None where `HEAD` holds no configuration;
    each one left where git alone cannot tell: a configuration this door cannot read, a shallow clone."""
    head = git.resolve("HEAD")
    held = None if head is None else git.read_paths([f"{head}:{REGISTRIES_FILE}"])[f"{head}:{REGISTRIES_FILE}"]
    if held is None:
        return []
    paths = _judged_paths(held)
    if git.is_shallow():
        return tips
    shared = [tip for tip in tips if git.shares_history(tip, head)]
    if paths is None:
        return shared
    return [tip for tip in shared
            if git.check("rev-list", "-1", "--full-history", "-m", f"{tip}...{head}", "--", *paths).text.strip()]


def brings_text(git: Git, tips: list[str]) -> bool:
    """Whether the work of one of `tips` changes a text file, which a Citation can stand in, against where it left
    `HEAD`'s history; never where `HEAD` holds no configuration."""
    head = git.resolve("HEAD")
    if head is None or git.read_paths([f"{head}:{REGISTRIES_FILE}"])[f"{head}:{REGISTRIES_FILE}"] is None:
        return False
    return any(line and not line.startswith("-\t-\t") for tip in tips if (fork := git.merge_base(head, tip)) is not None
               for line in git.check("diff-tree", "-r", "--numstat", "--no-renames", fork, tip).lines)


def _judged_paths(configuration: bytes) -> list[str] | None:
    """`.tessera/` and each Registry's storage, as literal pathspecs from the root; None when the configuration does not
    say where they are."""
    try:
        registries = tomllib.loads(configuration.decode("utf-8")).get("registries", {})
        stored = [registry["storage"]["path"] for registry in registries.values()]
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, AttributeError, KeyError, TypeError):
        return None
    if not all(isinstance(path, str) and path for path in stored):
        return None
    return [Pathspec(f":(top,literal){path}") for path in (REGISTRIES_FILE.rsplit("/", 1)[0], *stored)]


# -- the commits a branch went back from ---------------------------------------------------------------------------

APART = (*UNDERWAY, "MERGE_HEAD", "SQUASH_MSG", "CHERRY_PICK_HEAD", "REVERT_HEAD")
"""What stands in the git directory while a commit is no work of the author's alone: nothing is then told."""
BRANCHES = "refs/heads/"
_STEP = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) ([0-9a-f]{40}|[0-9a-f]{64}) ")

_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

Step = tuple[str, str]
"""One entry of a reflog: the commit it left, then the commit it names."""


@dataclass(frozen=True)
class Left:
    """The commits the branch checked out went back from and that `HEAD` does not hold, none an ancestor of another, the
    last one left first; and `unread`, what stopped the reading (`unread_left`), None where nothing did."""

    tips: list[str]
    unread: dict[str, Any] | None = None


def unread_left(cause: str, was: str | None) -> dict[str, Any]:
    """What stopped the reading of the commits a `git reset` left, and the last of them, None where it is not known."""
    return {"cause": cause, "was": was}


def left_tips(git: Git, folder: Path) -> Left:
    """`folder`, the git directory of this worktree, which the door has read: git is asked nothing for it."""
    try:
        return _left(git, folder)
    except Exception as exc:  # whatever fails here, the commit goes on, and is told so (ADR-26.2.18)
        return Left([], unread_left(cause_of(exc, git.worktree), None))


def _left(git: Git, folder: Path) -> Left:
    if any(clonefiles.exists(folder / name) for name in APART):
        return Left([])
    common = git.shared_dir() if is_root() else _common(folder)
    logs = _Reftable(git) if clonefiles.is_folder(common / "reftable") else _Files(folder, common)
    branch = logs.branch()
    if branch is None:
        return Left([])
    commits = _Commits(git, StoredCommits(common))
    tips, lost = _steps_back(logs, branch, commits)
    try:
        heads = _heads(tips, logs.head(branch) if tips else None, commits)
    except (TesseraError, OSError) as exc:
        return Left([], unread_left(cause_of(exc, git.worktree), tips[0]))
    return Left(heads, None if lost is None else unread_left(lost.cause, (heads or [lost.commit])[0]))


def _heads(tips: list[str], head: str | None, commits: "_Commits") -> list[str]:
    """Those of `tips` that neither `head` nor another of them holds, as their dates let it be seen: a tip too many adds a
    notice."""
    found: list[str] = []
    for tip in tips:
        if tip != head and tip not in found and not (head is not None and commits.holds(head, tip, dated=True)):
            found.append(tip)
    return [tip for tip in found if not any(other != tip and commits.holds(other, tip, dated=True) for other in found)]


def _common(folder: Path) -> Path:
    """The git directory that the worktrees of a clone share, from the one of a worktree. Root asks git,
    which checks who owns it."""
    beside = folder / "commondir"
    return folder / beside.read_text("utf-8").strip() if beside.is_file() else folder


def _steps_back(logs: "_Files | _Reftable", branch: str, commits: "_Commits") -> tuple[list[str], "_Lost | None"]:
    """Each commit that the reflog of `HEAD`, read from its last entry back, went back from, the last one first, and the
    one that cannot be read at which the reading ended. A step is passed over where it changes nothing, adds one
    commit or replaces the last one; any other step but one that goes back ends the reading. The commits before the one left
    are read last, since that alone can read a whole history: not for a step that goes forward, as a pull does, nor for one
    that no branch's own reflog holds, as a switch."""
    listed = logs.steps(branch)  # a file is read here, and one that cannot be read is said whatever `HEAD` did
    known: dict[str, set[Step]] = {}

    def on_a_branch(step: Step) -> bool:
        if branch not in known:
            known[branch] = set(listed)
        for name in (branch, *logs.branches_at(step[1])) if step not in known[branch] else (branch,):
            if name not in known:
                known[name] = set(logs.steps(name))
            if step in known[name]:
                return True
        return False

    tips: list[str] = []
    for old, new in logs.steps("HEAD"):
        if new == old:
            continue
        if not old.strip("0"):
            break
        try:
            if commits.adds(old, new):
                continue
            if commits.forward(old, new) or not on_a_branch((old, new)) or not commits.back(old, new):
                break
        except _Lost as lost:
            return tips, lost if on_a_branch((old, new)) else None
        tips.append(old)
    return tips, None


class _Lost(Exception):
    """A commit that a reflog names and that cannot be read, and why."""

    def __init__(self, commit: str, cause: str):
        super().__init__(cause)
        self.commit, self.cause = commit, cause


class _Commits:
    """The commits of the clone, from its files, git asked for each one that no file gives (`visiting`)."""

    def __init__(self, git: Git, stored: StoredCommits):
        self.git, self.stored = git, stored
        self._asked: dict[str, list[str]] = {}

    def adds(self, old: str, new: str) -> bool:
        """Whether the step from `old` to `new` added one commit or replaced the last one. Raises `_Lost`, of `old` rather
        than of `new` where neither can be read."""
        try:
            after = self.parents(new)
        except _Lost:
            self.parents(old)
            raise
        return after[:1] == [old] or after == self.parents(old)

    def forward(self, old: str, new: str) -> bool:
        """Whether the clone's files show that `new` holds `old`; where they do not, `back` says no all the same."""
        return self.stored.holds(new, old, dated=True) is True

    def back(self, old: str, new: str) -> bool:
        """Whether the step went to an ancestor of `old`, which no date denies."""
        try:
            return self.holds(old, new)
        except (TesseraError, OSError) as exc:
            raise _Lost(old, cause_of(exc, self.git.worktree)) from exc

    def parents(self, commit: str) -> list[str]:
        """The parents of `commit`; `_Lost` where it cannot be read."""
        try:
            return self._parents(commit)
        except (TesseraError, OSError) as exc:
            raise _Lost(commit, cause_of(exc, self.git.worktree)) from exc

    def _parents(self, commit: str) -> list[str]:
        found = self.stored.parents(commit)
        if found is not None:
            return found
        if commit not in self._asked:
            self._asked[commit] = visiting(self.git, lambda git: self._read(git, commit))
        return self._asked[commit]

    @staticmethod
    def _read(git: Git, commit: str) -> list[str]:
        if git.revision(commit) is None:
            raise _Lost(commit, f"commit {commit[:12]}: not in this clone")
        return git.parents(git.objects([commit])[0])

    def holds(self, commit: str, ancestor: str, dated: bool = False) -> bool:
        found = self.stored.holds(commit, ancestor, dated)
        return visiting(self.git, lambda git: git.is_ancestor(ancestor, commit)) if found is None else found


@dataclass(frozen=True)
class _Files:
    """The refs and the reflogs of a clone that keeps them as files: `folder`, the worktree's own git directory, and
    `common`, the clone's."""

    folder: Path
    common: Path

    def branch(self) -> str | None:
        """The branch checked out, None on a detached `HEAD`."""
        head = clonefiles.text(self.folder / "HEAD", "surrogateescape").strip()
        opened = f"ref: {BRANCHES}"
        return BRANCHES + head[len(opened):] if head.startswith(opened) else None

    def head(self, branch: str) -> str | None:
        """The commit `branch` is at."""
        held = clonefiles.held(self.common / branch)
        if held is not None:
            return held.decode("ascii", "replace").strip()
        return next((oid for oid, name in self._packed() if name == branch), None)

    def steps(self, name: str) -> list[Step]:
        """The entries of the reflog of `name`, the last first; none where the clone keeps none."""
        path = (self.folder if name == "HEAD" else self.common) / "logs" / name
        try:
            lines = clonefiles.content(path).split(b"\n")
        except (FileNotFoundError, NotADirectoryError):
            return []
        except OSError:
            if clonefiles.is_folder(path):
                return []
            raise
        return [(found.group(1).decode("ascii"), found.group(2).decode("ascii")) for line in reversed(lines)
                if (found := _STEP.match(line))]

    def branches_at(self, commit: str) -> Iterator[str]:
        """The branches that may point at `commit`: each whose file names it, and each the packed refs give it."""
        root = self.common / "refs" / "heads"
        for path in sorted(Path(below, name) for below, _, names in clonefiles.walk(root) for name in names):
            if (clonefiles.held(path) or b"").strip() == commit.encode("ascii"):
                yield BRANCHES + path.relative_to(root).as_posix()
        for oid, name in self._packed():
            if oid == commit and name.startswith(BRANCHES):
                yield name

    def _packed(self) -> Iterator[tuple[str, str]]:
        packed = clonefiles.held(self.common / "packed-refs") or b""
        for line in packed.decode("utf-8", "surrogateescape").split("\n"):
            oid, _, name = line.partition(" ")
            yield oid, name


@dataclass(frozen=True)
class _Reftable:
    """The refs and the reflogs of a clone that keeps them in a `reftable`, which git alone reads."""

    git: Git
    READ = 500
    """How many entries of a reflog one process is asked for."""

    def branch(self) -> str | None:
        name = self.git.run("symbolic-ref", "--quiet", "HEAD").name
        return name if name.startswith(BRANCHES) else None

    def head(self, branch: str) -> str | None:
        read = self.git.run("rev-parse", "--verify", "--quiet", branch)
        return read.text.strip() if read.returncode == 0 else None

    def steps(self, name: str) -> Iterable[Step]:
        """The entries of the reflog of `name`, the last first. Each id is asked by its place: `git log -g` ends with no
        word at a commit the clone lacks. Git ends at the first place the reflog does not hold."""
        after: str | None = None
        for first in count(0, self.READ):
            read = self.git.run("rev-parse", *(f"{name}@{{{at}}}" for at in range(first, first + self.READ)))
            ids = [line for line in read.lines if _ID.fullmatch(line)]
            if not ids and first == 0 and self.git.run("reflog", "exists", name).returncode == 0:
                self.git.check("rev-parse", f"{name}@{{0}}")
            for before in ids:
                if after is not None:
                    yield before, after
                after = before
            if len(ids) < self.READ:
                return

    def branches_at(self, commit: str) -> list[str]:
        return [name for name, at in self.git.refs(BRANCHES).items() if at == commit]
