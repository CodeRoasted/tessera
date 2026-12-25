"""A clone git cut short (`git clone --depth`), read by `tessr`, then made whole by `git fetch --unshallow`: every
answer is a whole clone's. And a whole clone cut by `git fetch --depth`: every answer is a clone's that was always cut.
Git's own commands throughout, on `support.hiding`'s fixture."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.hiding import REFUSED, hiding_fixture, whole_clone
from support.world import World

CHECK = ("check", "--tree", "default")
FIND = ("find", "spec", "body", "--tree", "default")
BRIEF = ("brief", "SPEC-1", "--tree", "default")
STATUS = ("status", "global")


def answers(world: World, repo: Path) -> dict[str, tuple[int, object]]:
    """What `check`, `find` and `brief` answer in `repo`: the exit code and the whole JSON."""
    found = {}
    for command in (CHECK, FIND, BRIEF):
        result = world.tessr(repo, *command, "--json")
        found[command[0]] = (result.code, result.json())
    return found


def refused(answer: tuple[int, dict]) -> set[tuple[str, str]]:
    return {(error["code"], error["location"]) for error in answer[1].get("errors", [])}


def end_engine(world: World, repo: Path) -> None:
    world.tessr(repo, "system", "engine", "stop")


def same(found: dict, wanted: dict, when: str) -> None:
    missed = refused(wanted["check"]) - refused(found["check"])
    assert not missed, f"check, {when}, passes {sorted(missed)}"
    for command, answer in wanted.items():
        assert found[command] == answer, f"{command}, {when}"


@pytest.mark.parametrize("depth, command, engine", [
    pytest.param(1, BRIEF, "ended", id="1 deep-brief"),
    pytest.param(1, FIND, "ended", id="1 deep-find"),
    pytest.param(2, STATUS, "ended", id="2 deep-status"),
    pytest.param(1, FIND, "left running", id="1 deep-find-same engine"),
    pytest.param(2, BRIEF, "left running", id="2 deep-brief-same engine")])
def test_a_clone_made_whole_answers_as_one_that_always_was(world, depth, command, engine):
    # refs: AC-draft-81b0f7-1
    source = hiding_fixture(world)
    wanted = answers(world, whole_clone(world, source, "whole"))
    assert set(REFUSED) <= refused(wanted["check"]), wanted["check"]
    repo = whole_clone(world, source, "cut", depth)
    read = world.tessr(repo, *command)
    assert read.code == 0, f"{command} in a shallow clone: {read.out}{read.err}"
    if engine == "ended":
        end_engine(world, repo)
    world.git(repo, "fetch", "-q", "--unshallow")
    same(answers(world, repo), wanted, f"after {command[0]} read the clone {depth} deep and git made it whole")


@pytest.mark.parametrize("engine", ["ended", "left running"])
def test_a_whole_clone_cut_short_answers_as_one_that_always_was(world, engine):
    # refs: AC-draft-81b0f7-1
    source = hiding_fixture(world)
    wanted = answers(world, whole_clone(world, source, "cut", 1))
    assert "E-CHECK-SHALLOW" in {code for code, _ in refused(wanted["check"])}, wanted["check"]
    repo = whole_clone(world, source, "whole")
    assert set(REFUSED) <= refused(answers(world, repo)["check"])
    if engine == "ended":
        end_engine(world, repo)
    world.git(repo, "fetch", "-q", "--depth", "1")
    assert (repo / ".git/shallow").exists(), "git fetch --depth cut nothing"
    same(answers(world, repo), wanted, "after git cut the whole clone short")
