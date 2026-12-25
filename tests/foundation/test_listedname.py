"""A name that the disk takes for a file is that file's, under the name git lists; on a disk that holds two files there,
they are two. The disk of the test says which it is: Linux tells every spelling apart, macOS and Windows do not."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.landedrepo import landed
from support.world import write_lf
from tessr.foundation.gitio import Git
from tessr.foundation.listedname import listed_name

NFC, NFD = "docs/dec/caf\u00e9.md", "docs/dec/cafe\u0301.md"
SPELLED = [(NFC, NFD), (NFD, NFC), ("docs/dec/plain.md", "docs/dec/PLAIN.md"), ("docs/d\u00e9c/a.md", "docs/de\u0301c/a.md"),
           ("docs/d\u00e9c/a.md", "docs/de\u0301c")]
each_spelling = pytest.mark.parametrize("written, typed", SPELLED, ids=["composed", "decomposed", "case", "folder", "a folder"])


def repository(world, name: str, written: str) -> Path:
    repo = world.root / name
    world.git(world.root, "init", "-q", str(repo))
    (repo / written).parent.mkdir(parents=True)
    write_lf(repo / written, "# One\n")
    return repo


def listing(world, repo: Path) -> set[str]:
    return set(filter(None, world.git(repo, "ls-files", "-z", "-co", "--exclude-standard").split("\0")))


@each_spelling
@pytest.mark.parametrize("tracked", [False, True], ids=["new", "tracked"])
def test_a_name_of_one_file_is_the_one_git_lists(world, written, typed, tracked):
    repo = repository(world, "one", written)
    if tracked:
        world.git(repo, "add", "-A")
    (named,) = listing(world, repo)
    found = listed_name(Git(repo), typed)
    if os.path.lexists(repo / typed):
        assert found == "/".join(named.split("/")[:typed.count("/") + 1])
    else:
        assert found == typed
    assert listed_name(Git(repo), written) == named


@each_spelling
def test_two_files_stay_two(world, written, typed):
    repo = repository(world, "two", written)
    if os.path.lexists(repo / typed) or not typed.endswith(".md"):
        pytest.skip("this disk holds one file under both names")
    (repo / typed).parent.mkdir(parents=True, exist_ok=True)
    os.link(repo / written, repo / typed)
    world.git(repo, "add", written)
    assert (listed_name(Git(repo), typed), listed_name(Git(repo), written)) == (typed, written)


def test_the_clone_s_own_folder_is_taken_in_each_spelling_that_the_disk_takes(world):
    repo = landed(world)
    write_lf(repo / "docs/dec/new.md", "# New\n")
    typed = repo.with_name(repo.name.upper()) / "docs/dec/new.md"
    result = world.tessr(repo, "adopt", str(typed), "--plan")
    if os.path.lexists(typed):
        assert result.code == 0 and "\tdocs/dec/new.md\n" in result.out, result
    else:
        assert result.code == 1 and "error[E-ADOPT-" in result.err, result


@pytest.mark.parametrize("command", ["adopt", "check", "fix"])
def test_a_command_takes_each_spelling_that_the_disk_takes(world, command):
    repo = landed(world)
    write_lf(repo / NFD, "# Caf\u00e9\n" + ("\nSee DEC-99.\n" if command == "check" else ""))
    spellings = [name for name in (NFC, NFD) if os.path.lexists(repo / name)]
    argv = {"adopt": ("adopt", "{}", "--plan"), "check": ("check", "--path", "{}"), "fix": ("fix", "{}", "--plan")}[command]
    said = [world.tessr(repo, *(word.format(name) for word in argv)) for name in spellings]
    for one, name in zip(said, spellings, strict=True):
        one.out = one.out.replace(f"next: tessr adopt {name}", "next: tessr adopt <the name typed>")
    assert all((one.code, one.out, one.err) == (said[0].code, said[0].out, said[0].err) for one in said), said
    assert "E-ADOPT-OUTSIDE" not in said[0].err and "E-CLI-USAGE" not in said[0].err, said[0]
    if command != "fix":
        assert "caf" in said[0].out + said[0].err, said[0]
