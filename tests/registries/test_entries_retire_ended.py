"""`tessr retire --by` of a successor that a `retire` line of the Moves file ends (AC-210): entries of one tree never
retire each other in a circle, the refusal names the two ways on, and once the line is deleted the command runs."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landed import FILES, land, landed_repo, ran
from support.world import World

MOVES = ".tessera/moves"
THREE = {**FILES, "docs/dec/DEC-3.md": "# Three\n\nNo section.\n"}
IN_A_TREE = ("alone", "committed", "landed")
"""Where the line that ends the successor stands: the working tree alone, a commit, the default branch."""


def ended(world: World, repo: Path, where: str) -> None:
    if where == "committed":
        world.commit_all(repo, "a retirement")
    if where == "landed":
        land(world, repo)


def refused(world: World, repo: Path, *argv: str) -> dict:
    """The one error of `tessr retire <argv>`, refused with the Moves file byte-unchanged."""
    before = (repo / MOVES).read_bytes()
    result = world.tessr(repo, "retire", *argv, "--json")
    assert (repo / MOVES).read_bytes() == before, "a refused retire changed the Moves file"
    assert result.code == 1, f"tessr retire {' '.join(argv)} is accepted:\n{result.out}"
    error = result.error()
    assert error["code"] == "E-RETIRE-BY", error
    return error


def following(successor: str) -> str:
    return (f"if {successor} was replaced: name the entry that replaced it; if {successor} stays: delete its retire "
            f"line from {MOVES}")


@pytest.mark.parametrize("where", IN_A_TREE)
def test_the_refusal_names_both_ways_on_and_runs_once_the_line_is_deleted(world, where):
    # refs: AC-210, ADR-5.2
    repo = landed_repo(world, files=THREE)
    ran(world.tessr(repo, "retire", "DEC-1", "--by", "DEC-2"))
    ended(world, repo, where)
    for plan in ((), ("--plan",)):
        assert refused(world, repo, "DEC-2", "--by", "DEC-1", *plan)["next"] == following("DEC-1")
    text = (repo / MOVES).read_text("utf-8")
    kept = [line for line in text.splitlines(keepends=True) if not line.startswith("retire\tDEC-1\t")]
    assert len(kept) == len(text.splitlines()) - 1, text
    if kept:
        (repo / MOVES).write_bytes("".join(kept).encode())
    else:
        (repo / MOVES).unlink()
    ended(world, repo, where)
    ran(world.tessr(repo, "retire", "DEC-2", "--by", "DEC-1"))
    assert "retire\tDEC-2\t0\tDEC-1" in (repo / MOVES).read_text("utf-8").splitlines()
    assert ran(world.tessr(repo, "resolve", "DEC-1", "--json")).json()["state"] == "bound"


def test_three_entries_never_retire_each_other_in_a_circle(world):
    # refs: AC-210, ADR-5.2
    repo = landed_repo(world, files=THREE)
    ran(world.tessr(repo, "retire", "DEC-1", "--by", "DEC-2"))
    ran(world.tessr(repo, "retire", "DEC-2", "--by", "DEC-3"))
    assert refused(world, repo, "DEC-3", "--by", "DEC-1")["next"] == following("DEC-1")
