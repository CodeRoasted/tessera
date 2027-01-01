"""What a hook asks of git alone before it asks the engine anything (ADR-26.2.18): which old tips the rebase or the amend
had, and whether anything the identity of a cited section reads differs between them and `HEAD`; and whether git has just
staged a squash."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from ..foundation import clonefiles, toml
from ..foundation.errors import TesseraError, fail
from ..foundation.gitio import SQUASHED, Git, Pathspec, read_message, serve
from ..foundation.wire import REGISTRIES_FILE

COMMAND = "tessr system post-rewrite"
REBASE = "rebase"
UNDERWAY = ("rebase-merge", "rebase-apply")
"""The folders git keeps while a rebase is in progress: the hook runs again when it ends."""
_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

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
        registries = toml.loads(configuration.decode("utf-8")).get("registries", {})
        stored = [registry["storage"]["path"] for registry in registries.values()]
    except (UnicodeDecodeError, toml.TOMLDecodeError, AttributeError, KeyError, TypeError):
        return None
    if not all(isinstance(path, str) and path for path in stored):
        return None
    return [Pathspec(f":(top,literal){path}") for path in (REGISTRIES_FILE.rsplit("/", 1)[0], *stored)]
