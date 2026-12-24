"""This repository's own files, read as committed, where no step of the `tessera` job judges them: its agent files are
what `tessr setup agents` writes, the rows of its File registries stand in id order, and no row or file stands beside
the line of `.tessera/moves` that retires its Entry (RUL-209). That `tessr check` passes on them is that job's verdict,
on each pull request and each push to the Default branch (AC-17).
The agent files are read in a clone of the commit under test, its default branch too, with the origin's ledgers
fetched, which needs the network, as the allocator does. The default branch is the one the commit under test lands as
(`landed_default_branch`): a drafting branch lands only once its draft is validated, so the clone validates it first,
and a commit the origin's default branch already holds landed as it is."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import REPO, clone_under_test, fetch_origin_ledgers, run_bounded, write_lf

ORIGIN_TIP = "refs/dogfood/origin-tip"
"""Where the clone holds the origin's default branch, fetched with its ledgers in one fetch (`fetch_origin_ledgers`)."""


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


def tessr(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    return run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, env=env, capture_output=True,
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
    stopped = tessr(clone, "draft", "stop")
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


def rows_and_files(root: Path) -> dict[str, list[tuple[int, str]]]:
    """Each Registry's Entries as their File registry's heading rows or their storage's file names state them, a
    prefix's numbers and places in the order they stand."""
    found = {}
    declared = tomllib.loads((root / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    for registry in declared.values():
        prefix, storage = registry["prefix"], registry["storage"]
        path = root / storage["path"]
        if storage["kind"] == "file":
            text = path.read_text("utf-8")
            found[prefix] = [(int(number), storage["path"]) for number in
                             re.findall(rf"^#+ {prefix}-([1-9][0-9]*) — ", text, re.M)]
        else:
            named = re.compile(rf"(?:{prefix}-)?([0-9]+)-.+")
            found[prefix] = [(int(match[1]), child.relative_to(root).as_posix()) for child in sorted(path.glob("*"))
                             if (match := named.fullmatch(child.name))]
    return found


def unordered_or_retired(root: Path) -> list[str]:
    """Each row that stands after one of a higher number, and each row or file whose Entry a `retire` line of the same
    tree's Moves file ends."""
    entries = rows_and_files(root)
    out = [f"{prefix}-{later[0]} stands after {prefix}-{earlier[0]} in {later[1]}" for prefix, held in entries.items()
           for earlier, later in zip(held, held[1:]) if earlier[1] == later[1] and later[0] <= earlier[0]]
    moves = root / ".tessera/moves"
    for number, line in enumerate(moves.read_text("utf-8").split("\n") if moves.is_file() else [], 1):
        kind, *fields = line.split("\t")
        if kind == "retire":
            out += [f"{fields[0]} stands in {place}, retired by .tessera/moves:{number}" for prefix, held in entries.items()
                    for entry, place in held if fields[0] == f"{prefix}-{entry}"]
    return out


PLANTED_REGISTRIES = """\
[registries.work]
prefix = "WRK"
storage = {kind = "file", path = "work.md"}

[registries.plan]
prefix = "PLN"
storage = {kind = "directory", path = "plans"}
"""


@pytest.mark.reads_repository
def test_no_row_of_ours_is_out_of_order_and_none_stands_beside_the_line_that_retires_it(tmp_path):
    """Goes when a script of the `tessera` job refuses both: until then nothing else does, `tessr check` included. A
    tree that holds each fault is found first."""
    for folder in (".tessera", "plans"):
        (tmp_path / folder).mkdir()
    write_lf(tmp_path / ".tessera/registries.toml", PLANTED_REGISTRIES)
    write_lf(tmp_path / ".tessera/moves", "retire\tWRK-3\t-\tdone\nretire\tPLN-2\t-\tdone\nretire\tWRK-9\t-\tdone\n")
    write_lf(tmp_path / "work.md", "# Work\n\n## WRK-1 — One\n\n## WRK-3 — Three\n\n## WRK-2 — Two\n")
    write_lf(tmp_path / "plans/PLN-001-one.md", "# PLN-1 — One\n")
    write_lf(tmp_path / "plans/PLN-002-two.md", "# PLN-2 — Two\n")
    assert unordered_or_retired(tmp_path) == [
        "WRK-2 stands after WRK-3 in work.md", "WRK-3 stands in work.md, retired by .tessera/moves:1",
        "PLN-2 stands in plans/PLN-002-two.md, retired by .tessera/moves:2"]
    held = rows_and_files(REPO)
    assert len(held["AC"]) > 100 and len(held["ADR"]) > 10, {prefix: len(entries) for prefix, entries in held.items()}
    assert unordered_or_retired(REPO) == []
