"""A file this account may not read (mode 0) refuses the whole answer that needs it: `E-GIT`, exit 2, located at the
file (ADR-8.2), or, for a file of `.tessera/`, `E-CONFIG-SOURCE`, exit 1. An answer that does not need it is given."""

from __future__ import annotations

import pytest

from support.odd import CLOSABLE, CONFIG, MOVES, closed, noted, odd_repo, one_error, said

pytestmark = CLOSABLE

DOCUMENT, NOTES = "docs/dec/DEC-2.md", "notes.md"
REFUSED = [(DOCUMENT, argv) for argv in (("brief", "DEC-1"), ("brief", "DEC-2"), ("find", "dec", "x"),
                                         ("resolve", "DEC-2"), ("check",), ("fix", "--plan"))] + \
    [(NOTES, argv) for argv in (("check",), ("brief", "DEC-1"), ("find", "dec", "x"))]
ANSWERED = [(path, argv) for path in (DOCUMENT, NOTES)
            for argv in (("resolve", "DEC-1"), ("check", "--tree", "staged"))]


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


@pytest.mark.parametrize("path, argv", **named(REFUSED))
def test_a_file_that_cannot_be_read_refuses_the_answer_that_needs_it(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    _, refused, told = around(world, odd_repo(world), path, argv)
    error = one_error(refused)
    wanted = {"code": "E-GIT", "location": path, "message": "the file cannot be read",
              "expected": "a file this account can read", "found": "Permission denied",
              "next": f"let this account read {path}, then run the command again"}
    assert error["code"] == "E-GIT", f"{error['code']}: {error['found'][-200:]}"
    assert {key: error.get(key) for key in wanted} == wanted
    assert refused.code == 2 and set(refused.json()) <= {"error", "exit", "coordinate", "engine_version"}, \
        (refused.code, refused.out)
    assert (told.code, told.out, told.err.strip()) == (2, "", said(wanted))


@pytest.mark.parametrize("path, argv", **named(ANSWERED))
def test_green_control_an_answer_that_does_not_need_the_closed_file_is_given(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: what a refusal at the first closed file, needed or not, would break."""
    before, answered, _ = around(world, odd_repo(world), path, argv)
    assert (answered.code, answered.out) == (0, before.out), answered.out + answered.err


@pytest.mark.parametrize("path", [CONFIG, MOVES])
@pytest.mark.parametrize("argv", [("check",), ("brief", "DEC-1"), ("resolve", "DEC-1")], ids=" ".join)
def test_a_closed_file_of_tessera_s_own_is_an_unreadable_configuration(world, path, argv):
    # refs: AC-draft-bd6c7f-1
    repo = noted(world, "# No move.\n", MOVES)
    _, refused, told = around(world, repo, path, argv)
    error = one_error(refused)
    assert (refused.code, error["code"], error["location"], error["found"]) == \
        (1, "E-CONFIG-SOURCE", path, "Permission denied"), error
    assert path in error["next"], error
    assert (told.code, told.out, told.err.strip()) == (1, "", said(error))
