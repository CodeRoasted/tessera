"""A name that the disk takes for a file is that file's, under the name git lists; on a disk that holds two files there,
they are two. The disk of the test says which it is: Linux tells every spelling apart, macOS and Windows do not."""

from __future__ import annotations

import os
import unicodedata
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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="spelled_below follows a link whose name differs from the clone's "
                   "by its case alone, against its own words: a link to the working tree is another folder")
def test_a_link_to_the_clone_is_another_folder_however_it_is_named(world):
    repo = landed(world)
    write_lf(repo / "docs/dec/new.md", "# New\n")
    links = [repo.with_name("beside"), repo.with_name(repo.name.upper())]
    if os.path.lexists(links[1]):
        pytest.skip("this disk holds one folder under both names")
    said = []
    for link in links:
        link.symlink_to(repo)
        result = world.tessr(repo, "adopt", str(link / "docs/dec/new.md"), "--plan")
        said.append((result.code, "E-ADOPT-OUTSIDE" in result.err))
    assert said == [(1, True), (1, True)]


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


# -- a disk that folds names, wherever the test runs --------------------------------------------------------------------

def folded(name: str) -> str:
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


@pytest.fixture
def folding(monkeypatch, tmp_path):
    """Every look at a file below the test's folder finds the entry whose name folds as the one asked, as macOS does: git
    and the files are real, the look alone (`os.lstat`) is modelled."""
    look, below = os.lstat, os.path.realpath(tmp_path) + os.sep

    def found(path) -> str:
        path = os.fspath(path)
        if not isinstance(path, str) or not path.startswith(below):
            return path
        at = below.rstrip(os.sep)
        for part in path[len(below):].split(os.sep):
            held = os.listdir(at) if os.path.isdir(at) else []
            at = os.path.join(at, part if part in held else next((one for one in held if folded(one) == folded(part)), part))
        return at

    monkeypatch.setattr(os, "lstat", lambda path, *args, **kwargs: look(found(path), *args, **kwargs))
    return Path(os.path.realpath(tmp_path))


DISK, TRACKED = ["Notes/Caf\u00e9.md", "plain.md", "kept.ign"], ["Notes/Caf\u00e9.md"]
ASKED = [("notes/cafe\u0301.MD", "Notes/Caf\u00e9.md"), ("NOTES", "Notes"), ("PLAIN.md", "plain.md"), ("KEPT.ign", "KEPT.ign"),
         ("Notes/gone.md", "Notes/gone.md"), ("notes/*.md", "notes/*.md"), ("notes/../plain.md", "notes/../plain.md"),
         ("../PLAIN.md", "../PLAIN.md"), ("Notes/plain.md", "Notes/plain.md")]


@pytest.mark.parametrize("typed, named", ASKED, ids=[
    "accent and case", "a folder", "never added", "ignored", "no such file", "a pattern", "up and down", "outside", "elsewhere"])
def test_on_a_disk_that_folds_names_a_file_is_the_one_git_lists_and_nothing_else_is_renamed(world, folding, typed, named):
    repo = folding / "one"
    world.git(folding, "init", "-q", str(repo))
    for name in DISK:
        (repo / name).parent.mkdir(exist_ok=True)
        write_lf(repo / name, f"# {name}\n")
    write_lf(repo / ".gitignore", "*.ign\n")
    world.git(repo, "add", *TRACKED)
    assert listed_name(Git(repo), typed) == named


def test_a_file_renamed_by_its_case_alone_is_the_one_the_index_holds(world, folding):
    repo = folding / "one"
    world.git(folding, "init", "-q", str(repo))
    write_lf(repo / "Plan.md", "# Plan\n")
    world.git(repo, "add", "Plan.md")
    os.rename(repo / "Plan.md", repo / "plan.md")
    assert {listed_name(Git(repo), typed) for typed in ("plan.md", "Plan.md", "PLAN.md")} == {"Plan.md"}


def test_two_names_that_the_index_holds_for_one_file_stay_as_they_are_typed(world, folding):
    """The checkout of a commit made on Linux: git lists both, and the disk holds one file."""
    repo = folding / "one"
    world.git(folding, "init", "-q", str(repo))
    write_lf(repo / "plan.md", "# Plan\n")
    blob = world.git(repo, "hash-object", "-w", str(repo / "plan.md"))
    for name in ("plan.md", "Plan.md"):
        world.git(repo, "-c", "core.ignoreCase=false", "update-index", "--add", "--cacheinfo", f"100644,{blob},{name}")
    assert [listed_name(Git(repo), typed) for typed in ("plan.md", "Plan.md")] == ["plan.md", "Plan.md"]
