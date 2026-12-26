"""A path that the engine hands git names the one file of that name, whatever character it holds."""

from __future__ import annotations

import os

import pytest

from support.world import write_lf
from tessr.foundation.gitio import Git

ODD = pytest.mark.skipif(os.name == "nt", reason="Windows refuses the name")
NAMES = [pytest.param("docs/[ab]/note.md", "docs/a/note.md", id="brackets"),
         pytest.param("docs/*.md", "docs/a.md", marks=ODD, id="a star"),
         pytest.param("docs/?.md", "docs/a.md", marks=ODD, id="a question mark"),
         pytest.param("docs/a\\[b].md", "docs/a[b].md", marks=ODD, id="a backslash"),
         pytest.param(":(glob)*.md", "a.md", id="git's own magic", marks=[ODD, pytest.mark.xfail(
             strict=True, reason="a raw path that starts as git's magic is read as magic: a defect that is not repaired")])]
"""A path that git reads as a pattern where nothing says that it is none, and a file that the pattern matches."""


@pytest.mark.parametrize("written", ["{}", ":(literal){}"], ids=["raw", "magic"])
@pytest.mark.parametrize("name, beside", NAMES)
def test_a_path_that_reads_as_a_pattern_names_one_file(world, name, beside, written):
    # refs: ADR-26.2.24.2
    """The first commit holds the file named, the last changes the one beside it alone; both are then edited."""
    path = written.format(name)
    if written != "{}" and name.startswith(":("):
        pytest.skip("written with its magic, it is the case of any other name")
    repo = world.repo("named")
    for each, message in ((name, "The named file"), (beside, "The file beside")):
        (repo / each).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / each, "One.\n")
        world.git(repo, "--literal-pathspecs", "add", "--", each)
        world.git(repo, "commit", "-q", "-m", message)
    for each in (name, beside):
        write_lf(repo / each, "Two.\n")
    git = Git(repo)
    assert git.check("log", "--format=%s", git.resolve("HEAD"), "--", path).text.strip() == "The named file"
    assert git.check("ls-files", "-z", "--", path).stdout == f"{name}\0".encode()
    assert git.check("status", "--porcelain=v1", "-z", "--", path).stdout == f" M {name}\0".encode()
    git.check("add", "--", path)
    assert set(git.check("status", "--porcelain=v1", "-z").stdout.split(b"\0")) == {
        f"M  {name}".encode(), f" M {beside}".encode(), b""}
