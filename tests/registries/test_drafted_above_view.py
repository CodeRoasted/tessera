"""A drafted act whose id, or whose successor's, is above the clone's view of the Ledger (ADR-34.2.9, AC-456): the
number may have been granted since the last fetch, so `tessr check` fetches once and judges again, and says that a
number was never allocated only of what it has just read. A finding that says otherwise makes a user delete a good
line."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.drafted import MOVES, drafted_fixture
from support.installed import run_line
from support.recording_git import recorded, recording
from support.restore import land
from support.view import ok
from support.world import World, local_repo_with, write_lf

LINE = f"{MOVES}:1:1"
ABOVE = {"retired": "retire\tDEC-6\t0", "successor": "retire\tDEC-3\t0\tDEC-6"}
"""A line whose id, and one whose successor, is the number that the other clone granted."""
NEVER = {"retired": "retire\tDEC-99\t0", "restored": "restore\tDEC-99\t1", "successor": "retire\tDEC-3\t0\tDEC-99"}
FETCH_NEXT = "tessr system fetch && tessr check --fetched"


def written(repo: Path, line: str) -> None:
    write_lf(repo / MOVES, line + "\n")


def errors(world: World, repo: Path, **options) -> list[dict]:
    result = world.tessr(repo, "check", "--json", **options)
    answer = json.loads(result.out)
    assert "errors" in answer, f"check judged nothing, exit {result.code}: {result.out}{result.err}"
    return answer["errors"]


def behind(world: World) -> tuple[Path, Path]:
    """Two clones of AC-453's repository: `author`, which granted DEC-6 and landed it, and `stale`, which has the commit
    by a pull of `main` alone, and whose last fetch of the ledgers stands before that grant."""
    remote, author = drafted_fixture(world)
    stale = world.clone(remote, "stale")
    ok(world.tessr(stale, "system", "fetch"), "fetch in the stale clone")
    minted = ok(world.tessr(author, "mint", "decisions", "Six", "--json"), "mint").json()
    assert minted["id"] == "DEC-6", minted
    land(world, author, "The sixth decision")
    world.git(stale, "pull", "-q", "origin", "main")
    counter = world.git(stale, "show", "refs/tessera/fetched/origin/decisions:counter")
    assert counter == "5", f"the pull fetched the Ledger, so this test proves nothing: {counter}"
    return author, stale


@pytest.mark.parametrize("case", list(ABOVE))
def test_a_number_granted_since_the_last_fetch_is_fetched_once_and_is_no_finding(world, case):
    # refs: AC-456, ADR-34.2.9, ADR-26.2.8
    _, stale = behind(world)
    written(stale, ABOVE[case])
    ok(world.tessr(stale, "system", "engine", "stop"), "stop the engine")
    environment, log = recording(world)
    assert errors(world, stale, env=environment) == []
    ledgers = [argv for argv in recorded(log) if "fetch" in argv and any("refs/tessera/alloc" in word for word in argv)]
    assert len(ledgers) == 1, ledgers


def silent(world: World, repo: Path, line: str, number: str) -> str:
    """`line` judged while the remote does not answer: the finding says that `number` is above the view, and nothing of
    whether it was allocated. Its `next:`, the remote answering again."""
    written(repo, line)
    url = world.git(repo, "remote", "get-url", "origin")
    world.git(repo, "remote", "set-url", "origin", str(world.root / "missing.git"))
    [error] = errors(world, repo)
    world.git(repo, "remote", "set-url", "origin", url)
    assert (error["code"], error["location"]) == ("E-DRAFT-CONFLICT", LINE), error
    assert f"{number} is above this clone's view of the decisions ledger" in error["message"], error
    assert "never allocated" not in json.dumps(error) and "never granted" not in json.dumps(error), error
    assert error["next"] == FETCH_NEXT, error
    return error["next"]


@pytest.mark.parametrize("case", list(ABOVE))
def test_where_the_remote_does_not_answer_the_number_is_said_to_be_above_the_view(world, case):
    # refs: AC-456, ADR-34.2.9
    _, stale = behind(world)
    ran = run_line(world, stale, silent(world, stale, ABOVE[case], "DEC-6"))
    assert ran.returncode == 0, ran.stdout + ran.stderr


@pytest.mark.parametrize("case", list(NEVER))
def test_the_next_of_a_number_above_the_view_ends_on_the_words_never_allocated(world, case):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    ran = run_line(world, clone, silent(world, clone, NEVER[case], "DEC-99"))
    assert ran.returncode == 1 and "error[E-DRAFT-CONFLICT]" in ran.stderr, ran.stdout + ran.stderr
    assert "DEC-99 was never allocated" in ran.stderr and "above this clone's view" not in ran.stderr, ran.stderr


@pytest.mark.parametrize("case", list(NEVER))
def test_a_number_never_granted_is_said_so_once_the_ledgers_are_fetched(world, case):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    written(clone, NEVER[case])
    [error] = errors(world, clone)
    assert (error["code"], error["location"]) == ("E-DRAFT-CONFLICT", LINE), error
    assert "DEC-99 was never allocated" in error["message"], error


@pytest.mark.parametrize("line", ["retire\tFOO-1\t0", "restore\tFOO-1\t1"], ids=["retired", "restored"])
def test_a_line_whose_id_is_of_no_declared_registry_is_no_moves_line(world, line):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    written(clone, line)
    assert [(error["code"], error["location"]) for error in errors(world, clone)] == [("E-MOVES-LINE", LINE)]


@pytest.mark.parametrize("case", list(NEVER))
def test_in_local_mode_a_number_never_granted_is_said_so_with_no_fetch(world, case):
    # refs: AC-456, ADR-34.2.9
    repo = local_repo_with(world, {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n" for n in range(1, 4)}, LOCAL)
    written(repo, NEVER[case])
    [error] = errors(world, repo)
    assert (error["code"], error["location"]) == ("E-DRAFT-CONFLICT", LINE), error
    assert "DEC-99 was never allocated" in error["message"], error


LOCAL = """\
schema = 15

[project]
name = "local"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""


# -- the message gives the fact that holds ------------------------------------------------------------------------------

def test_the_message_of_a_contradicted_line_gives_the_act_recorded_at_its_generation(world):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    ok(world.tessr(clone, "retire", "DEC-4", "--by", "DEC-1", "--now"), "retire DEC-4 by DEC-1")
    written(clone, "retire\tDEC-4\t0\tDEC-5")
    [error] = errors(world, clone)
    assert error["code"] == "E-DRAFT-CONFLICT" and "DEC-1" in error["message"], error


def test_the_message_of_a_line_of_a_later_generation_gives_the_one_the_entry_is_at(world):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    written(clone, "retire\tDEC-4\t7")
    [error] = errors(world, clone)
    assert error["code"] == "E-DRAFT-CONFLICT" and "generation 0" in error["message"], error


def test_the_message_of_a_line_whose_successor_was_retired_says_so(world):
    # refs: AC-456, ADR-34.2.9
    _, clone = drafted_fixture(world)
    ok(world.tessr(clone, "retire", "DEC-5", "--force", "--now"), "retire DEC-5")
    written(clone, "retire\tDEC-4\t0\tDEC-5")
    [error] = errors(world, clone)
    assert error["code"] == "E-DRAFT-CONFLICT", error
    assert "DEC-5" in error["message"] and "retired" in error["message"], error
