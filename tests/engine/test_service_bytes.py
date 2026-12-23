"""A repository whose tracked names or texts are not UTF-8, which git holds and Linux allows: the commands that read them
answer, and none ends on `E-ENGINE-INTERNAL` or with no engine."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.world import local_repo_with, run_bounded

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="this filesystem may refuse a name that is not UTF-8")
LATIN = b"caf\xe9"


def told(world, repo: Path, *argv: str) -> tuple[int, str, str]:
    """`tessr <argv>` in `repo`, its streams read whatever bytes they hold."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, capture_output=True)
    return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")


def written(repo: Path, name: bytes, data: bytes) -> None:
    with open(os.path.join(os.fsencode(repo), name), "wb") as file:
        file.write(data)


@pytest.mark.parametrize("argv", [("init", "--plan"), ("init", "--defaults")], ids=" ".join)
def test_a_first_configuration_is_drafted_beside_a_file_whose_name_is_not_utf8(world, argv):
    # refs: ADR-26.2.26.1
    repo = world.repo("drafted")
    (repo / "docs/dec").mkdir(parents=True)
    written(repo, b"docs/dec/0001-one.md", b"# One\n")
    written(repo, LATIN + b".png", b"image")
    world.commit_all(repo, "a decision and an image")
    code, out, err = told(world, repo, *argv)
    assert (code, "E-ENGINE" in err) == (0, False), f"exit {code}\n{out}{err[-400:]}"


def test_check_prints_its_verdict_over_a_finding_in_a_file_whose_name_is_not_utf8(world):
    # refs: ADR-26.2.13
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, adopt=("docs/dec",))
    written(repo, LATIN + b".md", b"See DEC-77.\n")
    world.commit_all(repo, "a citing file")
    code, out, err = told(world, repo, "check")
    assert out.splitlines()[:1] == ["1 finding in 1 file"], f"exit {code}\n{out}{err[-400:]}"
    assert code == 1 and "E-CITE-UNKNOWN" in err, f"exit {code}\n{err}"


@pytest.mark.parametrize("name", ["llms.txt", "AGENTS.md", "CLAUDE.md"])
@pytest.mark.parametrize("argv", [("status",), ("setup", "agents", "--plan")], ids=" ".join)
def test_an_agent_file_that_is_not_utf8_stops_no_command(world, name, argv):
    # refs: ADR-26.2.4
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, adopt=("docs/dec",))
    written(repo, name.encode(), LATIN + b"\n")
    world.commit_all(repo, "a project's own file")
    code, out, err = told(world, repo, *argv)
    assert "E-ENGINE-INTERNAL" not in err and code != 2, f"exit {code}\n{out}{err[-400:]}"
