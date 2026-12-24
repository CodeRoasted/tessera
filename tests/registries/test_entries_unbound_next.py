"""The file that the `next:` of `E-ENTRY-UNBOUND` names after `tessr relink` (AC-30): the one candidate that can be the
Entry, and none where no file or two can be it, since a relink gives the number to that file for good. And what an
Entry whose file is deleted reads as (ADR-5.2): unbound, and moved nowhere."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.world import World, local_repo_with, write_lf

SPEC = """\
schema = 15

[project]
name = "unbound"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n}-{title}.md"
"""
HERE = "docs/spec/"
TWO, THREE = f"{HERE}SPEC-2-two.md", f"{HERE}SPEC-3-three.md"
PLACEHOLDER = "<its file>"
CASES = {
    "no candidate": ((), PLACEHOLDER),
    "a name that states another number": (("SPEC-9-nine.md",), PLACEHOLDER),
    "a name that states the number": (("SPEC-3-third.md",), f"{HERE}SPEC-3-third.md"),
    "a name that states none": (("third.md",), f"{HERE}third.md"),
    "one that states the number and one that states none": (("SPEC-3-third.md", "third.md"), PLACEHOLDER),
    "two that state none": (("one.md", "other.md"), PLACEHOLDER),
}


def specified(world: World) -> Path:
    files = {f"{HERE}SPEC-1-one.md": "# One\n\nFirst.\n", TWO: "# Two\n\nSecond.\n", THREE: "# Three\n\nThird.\n"}
    return local_repo_with(world, files, SPEC)


def named(world: World, repo: Path, entry: str) -> list[str]:
    """What stands after `tessr relink <entry>` in the `next:` of the `E-ENTRY-UNBOUND` of `entry`."""
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    [error] = [error for error in judged.json()["errors"] if error["code"] == "E-ENTRY-UNBOUND"
               and entry in error["message"]]
    assert "None" not in error["next"] + error["message"], error
    return re.findall(rf"tessr relink {entry} (<its file>|[^ ;,]+)", error["next"])


@pytest.mark.parametrize("case", list(CASES))
def test_the_next_names_a_file_only_where_one_candidate_can_be_the_entry(world, case):
    # refs: AC-30
    repo = specified(world)
    files, expected = CASES[case]
    world.git(repo, "rm", "-q", THREE)
    for name in files:
        write_lf(repo / HERE / name, f"# {name}\n\nAnother text, which git reads as no move.\n")
    world.git(repo, "add", "-A")
    assert named(world, repo, "SPEC-3") == [expected]


def test_beside_two_unbound_entries_a_name_that_states_none_is_offered_to_neither(world):
    # refs: AC-30
    repo = specified(world)
    world.git(repo, "rm", "-q", TWO, THREE)
    write_lf(repo / HERE / "third.md", "# Third\n\nAnother text.\n")
    world.git(repo, "add", "-A")
    assert (named(world, repo, "SPEC-2"), named(world, repo, "SPEC-3")) == ([PLACEHOLDER], [PLACEHOLDER])


@pytest.mark.parametrize("staged", [False, True], ids=["deleted", "deleted-and-staged"])
def test_a_deleted_file_is_never_reported_as_a_move(world, staged):
    # refs: ADR-5.2
    repo = specified(world)
    if staged:
        world.git(repo, "rm", "-q", THREE)
    else:
        (repo / THREE).unlink()
    judged = world.tessr(repo, "check", "--json")
    [error] = judged.json()["errors"]
    assert (error["code"], error["location"]) == ("E-ENTRY-UNBOUND", THREE), judged.out
    assert "None" not in judged.out and "moved to" not in judged.out, judged.out
    assert f"tessr relink SPEC-3 {PLACEHOLDER}" in error["next"], error
