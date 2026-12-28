"""This repository's agent files are what `tessr setup agents` writes. That `tessr check` passes on its documents, and
that they keep the rules of `ci/own_documents.py`, is the verdict of the `tessera` job, on each pull request and each
push to the Default branch (AC-17).
The agent files are read in a clone of the commit under test, its default branch too, with the origin's ledgers
fetched, which needs the network, as the allocator does. The default branch is the one the commit under test lands as
(`landed_default_branch`): a drafting branch lands only once its draft is validated, so the clone validates it first,
and a commit the origin's default branch already holds landed as it is."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import COMMAND_SECONDS, REPO, clone_under_test, fetch_origin_ledgers, run_bounded

ORIGIN_TIP = "refs/dogfood/origin-tip"
"""Where the clone holds the origin's default branch, fetched with its ledgers in one fetch (`fetch_origin_ledgers`)."""
DRAFT_STOP_SECONDS = 900
"""The harness's wait: 129 s of processor time for the set-up here, 233 to 441 s on GitHub beside three neighbours (2026-12-28)."""


def git(*args: str, cwd: Path = REPO) -> str:
    proc = run_bounded(["git", *args], cwd=cwd, capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, f"git {' '.join(args)} in {cwd}: exit {proc.returncode}: {proc.stderr}"
    return proc.stdout


@pytest.fixture(scope="module")
def clone(tmp_path_factory, launcher_environment):
    """A clone of the commit under test (`clone_under_test`) with the origin's ledgers fetched once, over the network as
    the allocator itself reads them, its default branch the one that commit lands as (`landed_default_branch`); its
    engine is stopped afterwards, and so it is when the setup fails once the clone exists: an engine left running
    fails, as the session's leak, a test of the same worker that has nothing to do with it."""
    path = tmp_path_factory.mktemp("dogfood") / "tessr"
    try:
        clone_under_test(path)
        fetch_origin_ledgers(path, launcher_environment, ORIGIN_TIP)
        landed_default_branch(path, ORIGIN_TIP)
        yield path
    finally:
        if path.exists():
            tessr(path, "system", "engine", "stop")


def tessr(cwd: Path, *argv: str, seconds: float = COMMAND_SECONDS) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    return run_bounded([sys.executable, "-m", "tessr", *argv], seconds, cwd=cwd, env=env, capture_output=True,
                       encoding="utf-8")


def as_default_branch(clone: Path) -> None:
    """The clone's `HEAD`, on its default branch, made the remote's default branch too: the remote-tracking branch the
    default tree reads, and the branch of the remote `fetch_origin_ledgers` serves, so a fetch the clone makes moves
    neither back."""
    remote = tomllib.loads(git("show", "HEAD:.tessera/registries.toml", cwd=clone))["allocator"]["remote"]
    branch = git("branch", "--show-current", cwd=clone).strip()
    git("update-ref", f"refs/remotes/{remote}/{branch}", "HEAD", cwd=clone)
    git("push", "-q", remote, f"+HEAD:refs/heads/{branch}", cwd=clone)


def landed_default_branch(clone: Path, tip: str) -> None:
    """The clone's default branch made the tree the commit under test lands as. A tree drafts as `tessr status` says it
    (ADR-34.2.11.7): by the line `drafting` of its `.tessera/moves`, or by `policy.draft = "all"` on the Default branch,
    which writes no line (ADR-34.2.11.4). A drafting commit lands only once its draft is validated (UGD-3): `tessr draft
    stop` is run in the clone, against the remote `fetch_origin_ledgers` serves beside it, never the network origin,
    and what it writes is committed, as its `next:` line says, on the default branch. A commit `tip`, the origin's
    default branch, already holds has landed as it is, validated or not: its draft is never validated here, so a
    Provisional id that reached the default branch stays the `E-CITE-PROVISIONAL` it is. A tree that does not draft
    lands as it is."""
    status = tessr(clone, "status", "--json")
    assert status.returncode == 0, f"tessr status: exit {status.returncode}:\n{status.stdout}{status.stderr}"
    if not json.loads(status.stdout)["drafting"]["on"]:
        return
    held = run_bounded(["git", "merge-base", "--is-ancestor", "HEAD", tip], cwd=clone, capture_output=True)
    assert held.returncode in (0, 1), f"git merge-base --is-ancestor HEAD {tip}: exit {held.returncode}: {held.stderr}"
    if held.returncode == 0:
        return
    stopped = tessr(clone, "draft", "stop", seconds=DRAFT_STOP_SECONDS)
    assert stopped.returncode == 0, \
        f"the validation of the draft: exit {stopped.returncode}:\n{stopped.stdout}{stopped.stderr}"
    git("add", "-A", cwd=clone)
    if git("status", "--porcelain", cwd=clone):
        git("-c", "user.name=Validated", "-c", "user.email=validated@example.invalid", "commit", "-q", "-m",
            "Validate the draft", cwd=clone)
    as_default_branch(clone)


@pytest.mark.reads_repository
def test_the_committed_agent_files_are_what_setup_agents_generates(clone):
    """This repository runs its own agent output: `tessr setup agents` on the default branch rewrites no file and
    adds none (the instruction block, the skills, the Claude Code plugin), finds the `[mcp]` table the default branch
    declares listing Claude Code, and so names no commit. A generator change that is not regenerated here, or a hand
    edit inside a generated file, is red."""
    try:
        result = tessr(clone, "setup", "agents", "--json")
        assert result.returncode == 0, f"setup agents: exit {result.returncode}: {result.stdout}{result.stderr}"
        drift = git("status", "--porcelain", "--untracked-files=all", cwd=clone)
        diff = git("diff", "--stat", cwd=clone)
        assert drift == "", f"setup agents changed the default branch's agent files:\n{drift}{diff}\n{result.stdout}"
        answer = json.loads(result.stdout)
        wrote = [item["path"] for item in answer["files"] if item["changed"]]
        assert wrote == [], f"setup agents reports writes on a tree it left unchanged: {wrote}"
        assert (answer["mcp"], answer["next"]) == ("declared", None), \
            f"the default branch's [mcp] table does not list claude-code: {answer['mcp']}, next {answer['next']}"
    finally:
        git("checkout", "-q", "--", ".", cwd=clone)
        git("clean", "-q", "-fd", cwd=clone)
