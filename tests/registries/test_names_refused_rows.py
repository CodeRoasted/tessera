"""A row of the names' file that holds a refused name keeps that one finding: nothing asks to adopt its other names, and
a name refused for its form is not also refused for being written twice."""

from __future__ import annotations

from support.names import findings, names_fixture
from support.world import write_lf


def test_a_row_with_a_malformed_alias_is_one_finding_and_its_primary_name_is_not_asked_for(world):
    repo = names_fixture(world)
    names = repo / "docs/names.md"
    line = names.read_text("utf-8").count("\n") + 1
    write_lf(names, names.read_text("utf-8") + "| Valve | V@lve | a gate |\n| Tap | V@lve | another |\n")
    world.git(repo, "add", "docs/names.md")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (1, [("E-NAME-SHAPE", f"docs/names.md:{line}:11"),
                                                   ("E-NAME-SHAPE", f"docs/names.md:{line + 1}:9")]), staged.out
