"""A file this account may not read (mode 0) refuses the whole answer that needs it: `E-GIT`, exit 2, located at the
file (ADR-8.2), or, for a file of `.tessera/`, `E-CONFIG-SOURCE`, exit 1. An answer that does not need it is given."""

from __future__ import annotations

import pytest

from support.odd import CLOSABLE, CONFIG, MOVES, closed, noted, odd_repo, one_error, said
from support.world import write_lf

pytestmark = CLOSABLE

DOCUMENT, NOTES = "docs/dec/DEC-2.md", "notes.md"
STAGED = ("check", "--tree", "staged")
NO_MOVE = "# No move.\n"
REFUSED = [(DOCUMENT, argv) for argv in (("brief", "DEC-1"), ("brief", "DEC-2"), ("find", "dec", "x"),
                                         ("resolve", "DEC-2"), ("check",), ("fix", "--plan"))] + \
    [(NOTES, argv) for argv in (("check",), ("brief", "DEC-1"), ("find", "dec", "x"))]
ANSWERED = [(path, argv) for path in (DOCUMENT, NOTES)
            for argv in (("resolve", "DEC-1"), STAGED)]
UNREADABLE = [(path, argv) for path in (CONFIG, MOVES)
              for argv in (("check",), ("brief", "DEC-1"), ("resolve", "DEC-1"), ("find", "dec", "x"),
                           ("fix", "--plan"))] + [(CONFIG, STAGED)]


def named(cases: list) -> dict:
    return {"argvalues": cases, "ids": [f"{path} closed, {' '.join(argv)}" for path, argv in cases]}


def around(world, repo, path: str, argv: tuple[str, ...]):
    """`argv` in both forms while `path` is closed, between two equal answers of the same engine: the refusal is no
    lasting state, and the engine that answered from the open file answers from no memory of it."""
    before = world.tessr(repo, *argv, "--json")
    assert before.code == 0, before.out + before.err
    with closed(repo / path):
        answered, told = world.tessr(repo, *argv, "--json"), world.tessr(repo, *argv)
    after = world.tessr(repo, *argv, "--json")
    assert (after.code, after.out) == (0, before.out), after.out + after.err
    return before, answered, told


def refused_whole(path: str, code: str, exit_code: int, refused, told) -> None:
    """Both forms are one error, `code` at `path`, its every word compared, and hold no part of an answer: the JSON
    object no other field, the text form nothing on standard output."""
    error = one_error(refused)
    wanted = {"code": code, "location": path, "message": "the file cannot be read",
              "expected": "a file this account can read", "found": "Permission denied",
              "next": f"let this account read {path}, then run the command again"}
    assert error["code"] == code, f"{error['code']}: {error['found'][-200:]}"
    assert {key: error.get(key) for key in wanted} == wanted
    assert refused.code == exit_code and set(refused.json()) <= {"error", "exit", "coordinate", "engine_version"}, \
        (refused.code, refused.out)
    assert (told.code, told.out, told.err.strip()) == (exit_code, "", said(wanted))


@pytest.mark.parametrize("path, argv", **named(REFUSED))
def test_a_file_that_cannot_be_read_refuses_the_answer_that_needs_it(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    _, refused, told = around(world, odd_repo(world), path, argv)
    refused_whole(path, "E-GIT", 2, refused, told)


@pytest.mark.parametrize("path, argv", **named(ANSWERED))
def test_green_control_an_answer_that_does_not_need_the_closed_file_is_given(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: what a refusal at the first closed file, needed or not, would break."""
    before, answered, _ = around(world, odd_repo(world), path, argv)
    assert (answered.code, answered.out) == (0, before.out), answered.out + answered.err


@pytest.mark.parametrize("path, argv", **named(UNREADABLE))
def test_a_closed_file_of_tessera_s_own_is_an_unreadable_configuration(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    _, refused, told = around(world, noted(world, NO_MOVE, MOVES), path, argv)
    refused_whole(path, "E-CONFIG-SOURCE", 1, refused, told)


def test_green_control_the_staged_tree_is_judged_while_the_moves_on_the_disk_is_closed(world):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: the staged `moves` is the one judged, so the closed one refuses nothing."""
    before, answered, _ = around(world, noted(world, NO_MOVE, MOVES), MOVES, STAGED)
    assert (answered.code, answered.out) == (0, before.out), answered.out + answered.err


def test_green_control_the_staged_moves_is_judged_while_the_one_on_the_disk_is_closed(world):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: what an answer that passes over a closed `moves` would break."""
    repo = noted(world, NO_MOVE, MOVES)
    write_lf(repo / MOVES, "no such kind\n")
    world.git(repo, "add", MOVES)
    opened = world.tessr(repo, *STAGED, "--json")
    with closed(repo / MOVES):
        judged = world.tessr(repo, *STAGED, "--json")
    errors = [(error["code"], error["location"]) for error in judged.json()["errors"]]
    assert (judged.code, errors) == (1, [("E-MOVES-LINE", f"{MOVES}:1:1")]), judged.out
    assert (opened.code, opened.out) == (1, judged.out), opened.out + opened.err
