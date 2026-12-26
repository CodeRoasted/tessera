"""A git operation that its reader has begun in a scene's clone and not ended: each state that git leaves behind, the
name a printed line gives it, and what its reader types to end it. The operation brings `BROUGHT` and changes `PARTLY`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from support.printed import PARTLY, Scene
from support.world import write_lf

BROUGHT, SECOND = "docs/brought.md", "docs/second.md"
SQUASHED = "Squashed commit of the following:\n"
MARKERS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "SQUASH_MSG", "sequencer", "rebase-merge", "rebase-apply")


@dataclass(frozen=True)
class Operation:
    """`word`, the operation in a printed line; `begin`, which leaves it under way; `ends`, its reader's command once
    each conflict is resolved; `open`, whether a conflict still stands."""

    word: str
    begin: Callable[[Scene], None]
    ends: str
    open: bool = False


def _git(at: Scene, *words: str, check: bool = True) -> str:
    return at.world.git(at.repo, *words, check=check)


def _wrote(at: Scene, message: str, files: dict[str, str]) -> None:
    for path, text in files.items():
        write_lf(at.repo / path, text)
    _git(at, "add", "--", *files)
    _git(at, "commit", "-q", "-m", message)


def _two_sides(at: Scene, conflict: bool = True) -> None:
    """The branch `other`, of two commits, and one commit made here, which contradict each other where `conflict`."""
    _git(at, "switch", "-q", "-c", "other")
    _wrote(at, "other", {BROUGHT: "# Brought\n", **({PARTLY: "other\n"} if conflict else {})})
    _wrote(at, "second", {SECOND: "# Second\n"})
    _git(at, "switch", "-q", at.branch)
    _wrote(at, "here", {PARTLY: "here\n"})


def resolve(at: Scene) -> None:
    write_lf(at.repo / PARTLY, "both\n")
    write_lf(at.repo / BROUGHT, "# Brought\n")
    _git(at, "add", "--", PARTLY, BROUGHT)


def _merge(at: Scene) -> None:
    _two_sides(at)
    _git(at, "merge", "-q", "--no-ff", "other", check=False)


def _merged(at: Scene) -> None:
    _merge(at)
    resolve(at)


def _cherry_pick(at: Scene) -> None:
    _two_sides(at)
    _git(at, "cherry-pick", "other~1", check=False)


def _cherry_picks(at: Scene) -> None:
    _two_sides(at)
    _git(at, "cherry-pick", f"{at.base}..other", check=False)
    resolve(at)


def _cherry_picks_between(at: Scene) -> None:
    """The first pick committed by hand, the second still to come: only `sequencer` says so."""
    _cherry_picks(at)
    _git(at, "commit", "-q", "--no-edit")


def _revert(at: Scene) -> None:
    _wrote(at, "here", {BROUGHT: "# Brought\n", PARTLY: "here\n"})
    _git(at, "revert", "--no-commit", "HEAD")


def _revert_conflict(at: Scene) -> None:
    _wrote(at, "here", {PARTLY: "here\n"})
    _wrote(at, "later", {PARTLY: "later\n"})
    _git(at, "revert", "--no-edit", "HEAD~1", check=False)


def _squash(at: Scene) -> None:
    _two_sides(at, conflict=False)
    _git(at, "merge", "-q", "--squash", "other")


def _squash_kept(at: Scene) -> None:
    """Its author kept the lines that the squash moved (ADR-6.2): git's text waits in `MERGE_MSG` alone."""
    _squash(at)
    folder = at.repo / _git(at, "rev-parse", "--git-dir")
    (folder / "SQUASH_MSG").replace(folder / "MERGE_MSG")


def _rebase(at: Scene) -> None:
    _two_sides(at)
    _git(at, "rebase", "-q", "other", check=False)


def _rebase_edit(at: Scene) -> None:
    _two_sides(at)
    ran = at.run('GIT_SEQUENCE_EDITOR="perl -pi -e s/^pick/edit/" git rebase -q -i HEAD~1')
    assert ran.returncode == 0, at.story()


def _am(at: Scene) -> None:
    _two_sides(at)
    patch = at.tmp_path / "other.patch"
    patch.write_bytes((_git(at, "format-patch", "-1", "--stdout", "other~1") + "\n").encode("utf-8"))
    _git(at, "am", "-q", str(patch), check=False)
    resolve(at)


def _stash(at: Scene) -> None:
    write_lf(at.repo / PARTLY, "stashed\n")
    _git(at, "stash", "-q")
    _wrote(at, "here", {PARTLY: "here\n"})
    _git(at, "stash", "pop", "-q", check=False)


CONTINUE = "GIT_EDITOR=true git {} --continue"
OPERATIONS = {
    "merge": Operation("merge", _merged, "git commit --no-edit"),
    "merge-conflict": Operation("merge", _merge, "git commit --no-edit", True),
    "cherry-pick": Operation("cherry-pick", _cherry_pick, "git commit --no-edit", True),
    "cherry-picks": Operation("cherry-pick", _cherry_picks, CONTINUE.format("cherry-pick")),
    "cherry-picks-between": Operation("cherry-pick", _cherry_picks_between, CONTINUE.format("cherry-pick")),
    "revert": Operation("revert", _revert, CONTINUE.format("revert")),
    "revert-conflict": Operation("revert", _revert_conflict, CONTINUE.format("revert"), True),
    "squash": Operation("squash merge", _squash, "git commit --no-edit"),
    "squash-kept": Operation("squash merge", _squash_kept, "git commit --no-edit"),
    "rebase-conflict": Operation("rebase", _rebase, CONTINUE.format("rebase"), True),
    "rebase-edit": Operation("rebase", _rebase_edit, CONTINUE.format("rebase")),
    "am": Operation("git am", _am, CONTINUE.format("am")),
    "stash-conflict": Operation("conflict", _stash, 'git commit -q -m "What was stashed" && git stash drop -q', True),
}


def under_way(at: Scene) -> list[str]:
    """What git's own directory holds of an operation, and each path in conflict."""
    folder = at.repo / _git(at, "rev-parse", "--git-dir")
    prepared = folder / "MERGE_MSG"
    kept = prepared.exists() and prepared.read_text("utf-8").startswith(SQUASHED)
    return [name for name in MARKERS if (folder / name).exists()] + ["MERGE_MSG"] * kept + _git(at, "ls-files", "--unmerged").splitlines()


def begin(at: Scene, how: str) -> None:
    """The operation `how` under way in `at`, from the top of its working tree."""
    stood, at.at = at.at, at.repo
    OPERATIONS[how].begin(at)
    at.at = stood
    assert under_way(at), "the premise: an operation is under way\n" + at.story()


def end(at: Scene, how: str) -> None:
    """The operation `how` ended as its reader ends it: each conflict resolved, what a printed command wrote set aside
    where git refuses to go on over it, git's own command for the rest."""
    operation = OPERATIONS[how]
    if operation.open:
        resolve(at)
    aside = _git(at, "diff", "--name-only").splitlines() if operation.word == "rebase" else []
    if aside:
        _git(at, "stash", "push", "-q", "--", *aside)
    stood, at.at = at.at, at.repo
    ended = at.run(operation.ends)
    at.at = stood
    assert ended.returncode == 0 and under_way(at) == [], "the operation cannot be ended\n" + at.story()
    if aside:
        _git(at, "stash", "pop", "-q")
