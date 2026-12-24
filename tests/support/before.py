"""The build before a schema (AC-593): the parent of the first commit of this repository's history that sets the
schema constant to that number, laid out as a runnable package, and the configuration schema file it shipped. Read
out of `src/` in the repository's history, which no landing changes, so the tests that use it carry no mark
(`reads.of_past_sources`)."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from support.reads import of_past_sources
from support.world import REPO, run_bounded

CONFIG = "src/tessr/config/config.py"


def _git(*argv: str, absent: bool = False) -> bytes:
    """git's output in this repository; with `absent`, empty where git answers that the object does not exist."""
    with of_past_sources():
        done = run_bounded(["git", *argv], cwd=REPO, capture_output=True)
    if absent and done.returncode != 0:
        return b""
    assert done.returncode == 0, f"git {' '.join(argv)}: {done.stderr.decode('utf-8', 'replace')}"
    return done.stdout


def setting_commit(number: int) -> str | None:
    """The oldest commit of `HEAD`'s history whose `config.py` holds `SCHEMA_VERSION = <number>` and whose parent's does
    not: the commit that sets the schema constant to `number`. None when no commit does."""
    line = f"SCHEMA_VERSION = {number}"
    for commit in _git("log", "--format=%H", "--reverse", "-S", line, "--", CONFIG).decode().split():
        holds = line in _git("show", f"{commit}:{CONFIG}", absent=True).decode("utf-8").splitlines()
        parent = _git("rev-parse", "--verify", "--quiet", f"{commit}^", absent=True).decode().strip()
        held = parent and line in _git("show", f"{parent}:{CONFIG}", absent=True).decode("utf-8").splitlines()
        if holds and not held:
            return commit
    return None


def build_before(number: int) -> str:
    """The parent of `setting_commit(number)`; the test fails, naming the number, when no commit sets it."""
    commit = setting_commit(number)
    assert commit is not None, f"no commit of this history sets the schema constant to {number}: no build reads it"
    parent = _git("rev-parse", "--verify", "--quiet", f"{commit}^", absent=True).decode().strip()
    assert parent, f"{commit}, which sets the schema constant to {number}, has no parent: there is no build before it"
    return parent


def package_at(commit: str, root: Path) -> Path:
    """`commit`'s `src/` and `pyproject.toml` written under `root`: the directory to put on `PYTHONPATH`."""
    with tarfile.open(fileobj=io.BytesIO(_git("archive", "--format=tar", commit, "src", "pyproject.toml"))) as tar:
        tar.extractall(root, filter="data")
    return root / "src"


def schema_file_at(commit: str, number: int) -> dict:
    """The configuration schema file of `number` that `commit` ships."""
    return json.loads(_git("show", f"{commit}:src/tessr/config/schema/tessera-config-{number}.json"))
