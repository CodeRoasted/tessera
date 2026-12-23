"""`check --changed` where the change brings a finding located in a file it does not touch (ADR-8.2, AC-74, ADR-11.4): a
line of the Moves file or an item of the ignore list taken back, a declaration, a relocation whose files stay, a path
that collides with an Entry's, the file of an Entry moved by an earlier commit removed. Each test starts from a `HEAD`
the full check passes and stages one path; `--changed` and the commit hook must refuse what the full check refuses, as
they do for a form change and a tightening."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "statements"

[registries.adr]
prefix = "REC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
PLANS = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"
"""
README, REC_1 = "README.md", "docs/adr/REC-1.md"
CONFIGURATION, MOVES, IGNORE = ".tessera/registries.toml", ".tessera/moves", ".tessera/ignore.toml"
ITEM = 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "README.md"\naddress = "REC-9"\nreason = "Quoted."\n'


def judged(world, repo: Path, *argv: str) -> tuple[int, list[tuple[str, str]]]:
    """The exit code of `check --tree staged`, and the code and file of each of its errors."""
    result = world.tessr(repo, "check", "--tree", "staged", *argv, "--json")
    return result.code, [(error["code"], error["location"].split(":")[0]) for error in result.json()["errors"]]


def assert_the_change_is_refused(world, repo: Path, path: str, refused: list[tuple[str, str]]) -> None:
    """`path` is the one staged path, the full check refuses with `refused`, and so do `--changed` and the hook."""
    assert world.git(repo, "diff", "--cached", "--name-only") == path
    assert judged(world, repo) == (1, refused), "the full check"
    hook = world.tessr(repo, "system", "pre-commit")
    assert (judged(world, repo, "--changed"), hook.code) == ((1, refused), 1), \
        f"--changed or the commit hook passes a staged tree the full check refuses for {refused}, which the staged " \
        f"change to {path} alone brings: {hook.out}{hook.err}"


def relinked(world) -> tuple[Path, list[tuple[str, str]]]:
    """REC-1 moved and edited in one step, bound to its new file by a `relink` line."""
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\nFirst.\n"}, registries=REGISTRIES)
    (repo / REC_1).unlink()
    write_lf(repo / "docs/adr/one.md", "# One\n\nRewritten from end to end.\n")
    assert world.tessr(repo, "relink", "REC-1", "docs/adr/one.md").code == 0
    return repo, [("E-ENTRY-UNBOUND", REC_1), ("E-ENTRY-UNREGISTERED", "docs/adr/one.md")]


def confirmed(world) -> tuple[Path, list[tuple[str, str]]]:
    """The section REC-1.1, cited by the README, retitled and rewritten, its identity stated by a `confirm` line."""
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\n## 1. First\n\nText.\n", README: "See REC-1.1.\n"},
                           registries=REGISTRIES)
    write_lf(repo / REC_1, "# REC-1 — One\n\n## 1. Other\n\nAnother subject.\n")
    assert world.tessr(repo, "fix", "confirm", "REC-1.1").code == 0
    return repo, [("E-CITE-IDENTITY", README)]


@pytest.mark.parametrize("stated", [relinked, confirmed])
def test_a_moves_line_taken_back_is_refused_under_changed(world, stated):
    repo, refused = stated(world)
    world.commit_all(repo, "the edit and the line that states it")
    assert judged(world, repo) == (0, []), "HEAD must be clean before the line is taken back"
    (repo / MOVES).unlink()
    world.git(repo, "add", "-A")
    assert_the_change_is_refused(world, repo, MOVES, refused)


@pytest.mark.parametrize("text,before,after", [("See REC-9.\n", ITEM, "schema = 1\n"),
                                               ("See REC-9.\n\nAnd REC-9.\n", ITEM + "count = 2\n", ITEM)],
                         ids=["item-removed", "count-lowered"])
def test_an_ignore_item_taken_back_is_refused_under_changed(world, text, before, after):
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\nFirst.\n", README: text,
                                   IGNORE: before}, registries=REGISTRIES)
    assert judged(world, repo) == (0, []), "HEAD must be clean before the item is taken back"
    write_lf(repo / IGNORE, after)
    world.git(repo, "add", "-A")
    full = judged(world, repo)[1]
    assert full and set(full) == {("E-CITE-UNKNOWN", README)}, full
    assert_the_change_is_refused(world, repo, IGNORE, full)


@pytest.mark.parametrize("after,code", [(REGISTRIES.replace('"REC"', '"DEC"'), "E-CITE-STALE"),
                                        (REGISTRIES + PLANS, "E-CITE-UNKNOWN")],
                         ids=["prefix-changed", "registry-declared"])
def test_a_declaration_that_refuses_an_unchanged_file_is_refused_under_changed(world, after, code):
    repo = local_repo_with(world, {REC_1: "# One\n\nFirst.\n", README: "See REC-1 and PLAN-4.\n"},
                           registries=REGISTRIES, adopt=("docs/adr",))
    assert judged(world, repo) == (0, []), "HEAD must be clean before the declaration"
    world.write_config(repo, after, remote="")
    world.git(repo, "add", "-A")
    assert_the_change_is_refused(world, repo, CONFIGURATION, [(code, README)])


def test_a_relocation_whose_files_stay_is_refused_under_changed(world):
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\nFirst.\n"}, registries=REGISTRIES)
    assert judged(world, repo) == (0, []), "HEAD must be clean before the relocation"
    world.write_config(repo, REGISTRIES.replace("docs/adr", "docs/records"), remote="")
    world.git(repo, "add", "-A")
    assert_the_change_is_refused(world, repo, CONFIGURATION, [("E-ENTRY-UNBOUND", "docs/records/REC-1.md")])


def test_a_path_that_collides_with_an_unchanged_entry_is_refused_under_changed(world):
    """The added file is no candidate of the Registry, by its suffix, so the finding is located at the Entry alone."""
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\nFirst.\n"}, registries=REGISTRIES)
    assert judged(world, repo) == (0, []), "HEAD must be clean before the file is added"
    added = "docs/adr/REC-1.MD"
    blob = world.git(repo, "hash-object", "-w", REC_1)
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{added}")
    assert_the_change_is_refused(world, repo, added, [("E-FORM-PORTABLE", REC_1)])


def test_a_removed_file_whose_entry_moved_there_is_refused_under_changed(world):
    """The finding is located at the path the Ledger records, which an earlier commit already left."""
    repo = local_repo_with(world, {REC_1: "# REC-1 — One\n\nFirst.\n"}, registries=REGISTRIES)
    moved = "docs/adr/one.md"
    world.git(repo, "mv", REC_1, moved)
    world.git(repo, "commit", "-q", "-m", "an exact move, followed")
    assert judged(world, repo) == (0, []), "HEAD must be clean before the file is removed"
    world.git(repo, "rm", "-q", moved)
    assert_the_change_is_refused(world, repo, moved, [("E-ENTRY-UNBOUND", REC_1)])
