"""What a hook asks of git alone before it asks the engine anything (ADR-26.2.18): which old tips the rebase or the amend
had, and whether anything the identity of a cited section reads differs between them and `HEAD`; whether git has just
staged a squash; and, before a commit, which commits the branch went back from, as `git reset HEAD~3` leaves them
(`left_tips`).

The proof of a step back is a step of the reflog of `HEAD`, from a commit to one of its ancestors, that a branch's own
reflog holds too, read by its ids alone. Git gives it; it is asked only where the files git keeps cannot rule such a
step out (`_can_have_left`), so that a commit after no reset starts no process for it."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..foundation.errors import TesseraError, fail
from ..foundation.gitio import SQUASHED, Git, StoredCommits
from ..foundation.wire import REGISTRIES_FILE

COMMAND = "tessr system post-rewrite"
REBASE = "rebase"
UNDERWAY = ("rebase-merge", "rebase-apply")
"""The folders git keeps while a rebase is in progress: the hook runs again when it ends."""


def no_commit(word: str) -> TesseraError:
    return fail("E-CLI-USAGE", COMMAND, "git gives this hook one line per rewritten commit, and none came: what the "
                "rebase or the amend moved is not checked", '"<old commit> <new commit>" lines on standard input',
                "nothing", "tessr check --was ORIG_HEAD" if word == REBASE else
                "have the tool that runs this hook pass its standard input to the command")


def old_tips(git: Git, word: str, given: bytes) -> list[str]:
    """The tips the work had: for a rebase the one git kept (`_kept`) where its history holds every old commit that
    `given`, the hook's standard input, lists, else the heads of that list. With no list, git's own record alone, and
    `E-CLI-USAGE` where it has none. None when nothing was rewritten, or when the amend is a step of a rebase still in
    progress."""
    underway = [folder for name in UNDERWAY if (folder := git.git_dir() / name).is_dir()]
    if word != REBASE and underway:
        return []
    pairs = [line.split()[:2] for line in given.decode("ascii", "replace").splitlines() if line.strip()]
    if not pairs:
        found = _kept(git, underway[0]) if word == REBASE and underway else _amended(git) if word != REBASE else None
        if found is None:
            raise no_commit(word)
        return [found]
    old = [pair[0] for pair in pairs if pair[0] != pair[-1]]
    if not old or word != REBASE:
        return git.heads(old)
    for tip in filter(None, (*(_kept(git, folder) for folder in underway), git.resolve("ORIG_HEAD"))):
        if git.heads([tip, *old]) == [tip]:
            return [tip]
    return git.heads(old)


def _kept(git: Git, folder: Path) -> str | None:
    """The tip the branch had, as git keeps it in `folder` while a rebase runs."""
    path = folder / "orig-head"
    return git.resolve(path.read_text("ascii", "replace").strip()) if path.is_file() else None


def _amended(git: Git) -> str | None:
    """The commit an amend replaced, from the reflog of `HEAD`: the entry before the last, where it has the parents of
    `HEAD`, as an amended commit has."""
    read = git.run("log", "--no-walk=unsorted", "--format=%H %P", "HEAD", "HEAD@{1}", "--")
    commits = [line.split() for line in read.lines] if read.returncode == 0 else []
    return commits[1][0] if len(commits) == 2 and commits[0][1:] == commits[1][1:] else None


def holds_squash(git: Git) -> bool:
    """Whether git runs the `post-merge` hook for a squash it has just staged (ADR-26.2.18): `SQUASH_MSG` opens with git's
    line for one, no merge is in progress, as one is while the hook runs for a merge commit, and `HEAD` did not move, as
    it does in a fast-forward."""
    folder = git.git_dir()
    message = folder / "SQUASH_MSG"
    if not message.is_file() or (folder / "MERGE_HEAD").is_file():
        return False
    if message.read_bytes().split(b"\n", 1)[0] != SQUASHED:
        return False
    read = git.run("rev-parse", "HEAD", "ORIG_HEAD")
    return read.returncode == 0 and len(set(read.lines)) == 1


def judged_tips(git: Git, tips: list[str]) -> list[str]:
    """Those of `tips` for which `HEAD` can hold a moved Citation: that share its history, and between which and `HEAD`
    a commit of either side changes the configuration or a Registry's storage. None where `HEAD` holds no configuration;
    each one left where git alone cannot tell: a configuration this door cannot read, a shallow clone."""
    held = git.run("cat-file", "blob", f"HEAD:{REGISTRIES_FILE}")
    if held.returncode != 0:
        return []
    paths = _judged_paths(held.stdout)
    if git.is_shallow():
        return tips
    shared = [tip for tip in tips if git.shares_history(tip, "HEAD")]
    if paths is None:
        return shared
    return [tip for tip in shared
            if git.check("rev-list", "-1", "--full-history", "-m", f"{tip}...HEAD", "--", *paths).text.strip()]


def brings_text(git: Git, tips: list[str]) -> bool:
    """Whether the work of one of `tips` changes a text file, which a Citation can stand in, against where it left
    `HEAD`'s history; never where `HEAD` holds no configuration."""
    if git.run("cat-file", "-e", f"HEAD:{REGISTRIES_FILE}").returncode != 0:
        return False
    return any(line and not line.startswith("-\t-\t") for tip in tips if git.shares_history(tip, "HEAD")
               for line in git.check("diff", "--numstat", "--no-renames", f"HEAD...{tip}").lines)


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
    return [f":(top,literal){path}" for path in (REGISTRIES_FILE.rsplit("/", 1)[0], *stored)]


# -- the commits a branch went back from ---------------------------------------------------------------------------

APART = (*UNDERWAY, "MERGE_HEAD", "SQUASH_MSG", "CHERRY_PICK_HEAD", "REVERT_HEAD")
"""What stands in the git directory while a commit is no work of the author's alone: nothing is then told."""
BRANCHES = "refs/heads/"
_STEP = re.compile(rb"([0-9a-f]{40}|[0-9a-f]{64}) ([0-9a-f]{40}|[0-9a-f]{64}) ")

Step = tuple[str, str]
"""One entry of a reflog: the commit it left, then the commit it names."""


def left_tips(git: Git) -> list[str]:
    """The heads of the commits the branch checked out went back from and that `HEAD` does not hold."""
    folder = git.git_dir()
    if any((folder / name).exists() for name in APART):
        return []
    files = _Files.of(folder)
    if files.branch is None or not files.reftable and not _can_have_left(files):
        return []
    git = git.history()
    left = _left(git, _branch(git) if files.reftable else BRANCHES + files.branch)
    return git.heads([tip for tip in left if not git.is_ancestor(tip, "HEAD")]) if left else []


# -- the proof, by git -------------------------------------------------------------------------------------------

def _branch(git: Git) -> str | None:
    read = git.run("symbolic-ref", "--quiet", "HEAD")
    return read.text.strip() if read.returncode == 0 else None


def _left(git: Git, branch: str | None) -> list[str]:
    """Each commit that the reflog of `HEAD`, read from its last entry back, went back from. A step is passed over where
    it changes nothing, adds one commit or replaces the last one; any other step but one that goes back ends the
    reading."""
    if branch is None:
        return []
    read = git.run("log", "-g", "--format=%H %P", "HEAD", "--")
    entries = [line.split() for line in read.lines] if read.returncode == 0 else []
    logs: dict[str, set[Step]] = {}

    def holds(name: str, step: Step) -> bool:
        if name not in logs:
            listed = git.run("log", "-g", "--format=%H", name, "--")
            ids = listed.lines if listed.returncode == 0 else []
            logs[name] = set(zip(ids[1:], ids))
        return step in logs[name]

    tips: list[str] = []
    for (new, *parents), (old, *replaced) in zip(entries, entries[1:]):
        if new == old or _passed(old, parents, replaced):
            continue
        if not git.is_ancestor(new, old):
            break
        if not holds(branch, (old, new)) and not any(holds(name, (old, new)) for name in git.check(
                "for-each-ref", "--format=%(refname)", "--points-at", new, BRANCHES).lines):
            break
        tips.append(old)
    return tips


def _passed(old: str, parents: list[str], replaced: list[str]) -> bool:
    """Whether a step from `old`, a commit of the parents `replaced`, to one of `parents` adds one commit or replaces
    the last."""
    return parents[:1] == [old] or parents == replaced


# -- what the files rule out -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Files:
    """The files of a clone the reading needs: `folder`, the worktree's own git directory, `common`, the clone's, and
    `branch`, the one checked out, None on a detached `HEAD`. A clone whose refs are a `reftable` keeps none of them."""

    folder: Path
    common: Path
    branch: str | None
    reftable: bool

    @staticmethod
    def of(folder: Path) -> "_Files":
        beside = folder / "commondir"
        common = folder / beside.read_text("utf-8").strip() if beside.is_file() else folder
        if (common / "reftable").is_dir():
            return _Files(folder, common, "", True)
        head = (folder / "HEAD").read_text("utf-8", "surrogateescape").strip()
        opened = f"ref: {BRANCHES}"
        return _Files(folder, common, head[len(opened):] if head.startswith(opened) else None, False)

    def steps(self, name: str) -> list[Step]:
        """The entries of the reflog of `name`, the last first; none where the clone keeps none."""
        path = (self.folder if name == "HEAD" else self.common) / "logs" / name
        lines = path.read_bytes().split(b"\n") if path.is_file() else []
        return [(found.group(1).decode("ascii"), found.group(2).decode("ascii")) for line in reversed(lines)
                if (found := _STEP.match(line))]

    def branches_at(self, commit: str) -> Iterator[str]:
        """The branches that may point at `commit`: each whose file names it, and each the packed refs give it."""
        root = self.common / "refs" / "heads"
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.read_bytes().strip() == commit.encode("ascii"):
                yield BRANCHES + path.relative_to(root).as_posix()
        packed = self.common / "packed-refs"
        for line in packed.read_text("utf-8", "surrogateescape").splitlines() if packed.is_file() else ():
            oid, _, name = line.partition(" ")
            if oid == commit and name.startswith(BRANCHES):
                yield name


def _can_have_left(files: _Files) -> bool:
    """Whether a step back can stand in the reflog of `HEAD`, by the files alone: a step that a branch's reflog holds, and
    that can go back to an ancestor. Where a commit cannot be read so, git is asked."""
    commits = StoredCommits(files.common)
    own = set(files.steps(BRANCHES + files.branch))
    for old, new in files.steps("HEAD"):
        if new == old:
            continue
        if set(old) == {"0"}:
            return False
        parents = commits.parents(new)
        if parents is not None and (parents[:1] == [old] or parents == commits.parents(old)):
            continue
        if not commits.may_hold(old, new):
            return False
        if (old, new) in own or any((old, new) in files.steps(name) for name in files.branches_at(new)):
            return True
        if parents is not None and commits.parents(old) is not None:
            return False
    return False
