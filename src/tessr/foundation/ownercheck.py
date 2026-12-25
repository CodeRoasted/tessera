"""Whether the git that root's command would run checks who owns a clone (ADR-3.2.2): root is refused where it does not, or
where no clear answer comes. The answer is kept in this process's memory alone."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from . import environment as environments
from . import gitio
from .errors import TesseraError, fail, one_line

SECONDS = 5.0
"""What `git --version` has to end, and what the trial has."""
_OTHER = 65534
_WHOLE = {(2, 34): 4, (2, 35): 4, (2, 36): 2}
"""The first release of each line that has the whole check; every one has it from `_WHOLE_SINCE`."""
_WHOLE_SINCE = (2, 37, 1)
_VERSION = re.compile(r"git version (\S+)")
_RELEASE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
_ALONE = {"LC_ALL": "C", "LANGUAGE": "", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_SYSTEM": os.devnull,
          "GIT_CONFIG_GLOBAL": os.devnull}
"""No setting but the clone's, in words that `OWNER_SETTING` is looked for in."""


class Program(NamedTuple):
    """A program as it stood when it was asked: another one in its place is another key."""

    path: str
    device: int
    inode: int
    size: int
    modified: int
    changed: int

    @classmethod
    def at(cls, path: str) -> "Program":
        real = os.path.realpath(path)
        found = os.stat(real)
        return cls(real, found.st_dev, found.st_ino, found.st_size, found.st_mtime_ns, found.st_ctime_ns)


class Ended(NamedTuple):
    code: int
    out: str
    err: str


class Untried(Exception):
    """Why no clear answer came."""


_CHECKS: set[Program] = set()
"""The programs that have the whole check. One that has not is asked again: what kept its trial from an answer can end."""


def require(variables: Mapping[str, str]) -> None:
    """Refuses root's command, whose environment is `variables`, unless the git of its `PATH` has the whole check. It starts no
    git in the clone, and reads nothing there."""
    path = variables.get("PATH")
    git = gitio.git_program(path)
    try:
        program = Program.at(git)
        if program in _CHECKS:
            return
        _judge(git, variables)
    except FileNotFoundError as gone:
        gitio.forget_git(path, git)
        raise gitio.unrunnable(f"{git}: {gone}") from gone
    _CHECKS.add(program)


def _judge(git: str, variables: Mapping[str, str]) -> None:
    named = "git of an unknown version"
    env = {name: value for name, value in variables.items() if name != "SUDO_UID" and not name.startswith("GIT_")} | _ALONE
    try:
        told = _VERSION.match(_ended([git, "--version"], "/", env, SECONDS).out)
        if told is not None:
            named = f"git {told[1]}"
            if has_whole_check(told[1]):
                return
        opens = _opens(git, env)
    except Untried as why:
        raise _refusal(git, "tessr cannot tell whether this git checks who owns a clone, and without that check somebody "
                       "else's program could run with root's rights", f"{named}, which could not be tried: {why}") from None
    if opens:
        raise _refusal(git, "this git does not check who owns a clone, so somebody else's program could run with root's rights",
                       f"{named}, which opened another account's clone")


def has_whole_check(version: str) -> bool:
    """Whether `version` alone proves the check. False proves nothing: a distributor can have added it."""
    told = _RELEASE.match(version)
    if told is None:
        return False
    major, minor, patch = int(told[1]), int(told[2]), int(told[3] or 0)
    return (major, minor, patch) >= _WHOLE_SINCE or patch >= _WHOLE.get((major, minor), patch + 1)


def _refusal(git: str, message: str, found: str) -> TesseraError:
    return fail("E-GIT-VERSION", git, message,
                "a git that refuses a clone of another account, as 2.34.4, 2.35.4, 2.36.2, 2.37.1 and later do", found,
                "if git can be updated here: update it, then run the command again; if another account owns the clone: run the "
                "command as that account")


def _opens(git: str, env: dict[str, str]) -> bool:
    """Whether `git` opens a clone whose working tree another account owns, or one whose git directory it owns."""
    until = time.monotonic() + SECONDS
    try:
        scratch = tempfile.mkdtemp(prefix=gitio.SCRATCH_PREFIX, dir=environments.temporary_folder())
    except OSError as refusal:
        raise Untried(f"tessr can make no folder for the trial: {refusal.strerror}") from None
    try:
        unclear = None
        for clone in _clones(Path(scratch)):
            done = _ended([git, "rev-parse", "--git-dir"], str(clone), env, until - time.monotonic())
            if done.code == 0:
                return True
            if done.code != 128 or os.fsdecode(gitio.OWNER_SETTING) not in done.err:
                unclear = unclear or f"it ended with exit status {done.code}: {one_line(done.err) or 'no word'}"
        if unclear is not None:
            raise Untried(unclear)
        return False
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _clones(scratch: Path) -> list[Path]:
    trees = [scratch / "tree", scratch / "git-dir"]
    try:
        for tree in trees:
            for folder in ("objects", "refs"):
                (tree / ".git" / folder).mkdir(parents=True)
            (tree / ".git/HEAD").write_bytes(b"ref: refs/heads/main\n")
            (tree / ".git/config").write_bytes(b"[core]\n\trepositoryformatversion = 0\n")
    except OSError as refusal:
        raise Untried(f"tessr can write no clone for the trial: {refusal.strerror}") from None
    try:
        for given in (trees[0], trees[1] / ".git"):
            os.chown(given, _OTHER, _OTHER)
    except OSError as refusal:
        raise Untried(f"root may not give a folder to another account here: {refusal.strerror}") from None
    return trees


def _ended(argv: list[str], folder: str, env: dict[str, str], seconds: float) -> Ended:
    """What `argv` answered in `folder`, with every process it started ended where it does not end in time."""
    try:
        proc = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, start_new_session=True)
    except FileNotFoundError:
        raise
    except OSError as refusal:
        raise gitio.SpawnRefused(refusal) from refusal
    with proc:
        try:
            out, err = proc.communicate(timeout=max(seconds, 0))
        except subprocess.TimeoutExpired:
            gitio._end_tree(proc)
            raise Untried(f"it did not end within {SECONDS:g} s") from None
        except BaseException:
            gitio._end_tree(proc)
            raise
    return Ended(proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))
