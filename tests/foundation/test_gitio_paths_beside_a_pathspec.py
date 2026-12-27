"""A path given to git beside a pathspec that Tessera wrote names its one file, and the pathspec keeps its magic."""

from __future__ import annotations

import os

import pytest

from support.world import write_lf
from tessr.foundation.gitio import Git, Pathspec

NAMED = ["-x.md", "docs/[ab]/note.md"] + [
    pytest.param(name, marks=pytest.mark.skipif(os.name == "nt", reason="Windows refuses a colon in a file's name"))
    for name in (":!a.md", ":^a.md", ":/a.md", ":(exclude)a.md")]


@pytest.mark.parametrize("name", NAMED)
@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-a-pattern"])
def test_each_path_names_its_file_and_a_pathspec_its_pattern(world, name, beside):
    # refs: ADR-26.2.24.2
    repo = world.repo("named")
    for path in (name, "a.md", "docs/a/note.md", "kept/one.txt", "kept/two.md"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, "One.\n")
    world.git(repo, "--literal-pathspecs", "add", "-A")
    world.git(repo, "commit", "-q", "-m", "files")
    for path in (name, "a.md", "docs/a/note.md", "kept/one.txt", "kept/two.md"):
        write_lf(repo / path, "Two.\n")
    asked = [name, *([Pathspec(":(glob)kept/*.txt")] if beside else [])]
    found = {name, *(["kept/one.txt"] if beside else [])}
    git = Git(repo)
    for argv in (("ls-files", "-z"), ("diff", "--name-only", "-z"), ("diff", "--name-only", "-z", "HEAD")):
        listed = git.check(*argv, "--", *asked).stdout.decode("utf-8").split("\0")
        assert {path for path in listed if path} == found, argv
