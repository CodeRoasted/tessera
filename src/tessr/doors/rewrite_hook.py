"""What `tessr system post-rewrite` asks of git alone before it asks the engine anything (ADR-26.2.18): which old tips
the rebase or the amend had, and whether anything the identity of a cited section reads differs between them and
`HEAD`."""

from __future__ import annotations

import tomllib
from pathlib import Path

from ..foundation.errors import TesseraError, fail
from ..foundation.gitio import SQUASHED, Git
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
