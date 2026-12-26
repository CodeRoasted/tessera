"""A path that the engine hands git names the one file of that name, whatever character it holds."""

from __future__ import annotations

import pytest

from support.world import write_lf
from tessr.foundation.gitio import Git

NAMED, BESIDE = "docs/[ab]/note.md", "docs/a/note.md"
"""A path that git reads as a pattern where nothing says that it is none, and a file that the pattern matches."""


@pytest.fixture
def git(world) -> Git:
    """A clone whose first commit holds `NAMED`, and whose last changes `BESIDE` alone; both then edited."""
    repo = world.repo("named")
    for path, message in ((NAMED, "The named file"), (BESIDE, "The file beside")):
        (repo / path).parent.mkdir(parents=True)
        write_lf(repo / path, "One.\n")
        world.git(repo, "--literal-pathspecs", "add", "--", path)
        world.git(repo, "commit", "-q", "-m", message)
    for path in (NAMED, BESIDE):
        write_lf(repo / path, "Two.\n")
    return Git(repo)


@pytest.mark.parametrize("path", [NAMED, f":(literal){NAMED}"], ids=["raw", "magic"])
def test_a_path_that_reads_as_a_pattern_names_one_file(git, path):
    # refs: ADR-26.2.24.2
    assert git.check("log", "--format=%s", git.resolve("HEAD"), "--", path).text.strip() == "The named file"
    assert git.check("ls-files", "-z", "--", path).stdout == f"{NAMED}\0".encode()
    assert git.check("status", "--porcelain=v1", "-z", "--", path).stdout == f" M {NAMED}\0".encode()
    git.check("add", "--", path)
    assert git.check("status", "--porcelain=v1", "-z").stdout.split(b"\0")[:2] == [
        f"M  {NAMED}".encode(), f" M {BESIDE}".encode()]
