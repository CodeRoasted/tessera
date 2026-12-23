"""Two registries in one folder, or one inside the other: each adopts, mints, drafts and reports its own files, and
one path has one Registry whatever the order of the keys. Red until rule S3 reads paths, and, for nested storages,
which it accepts already, until a file belongs to the deepest one."""

from __future__ import annotations

import re

import pytest

from support.folders import (HEAD, Project, located, nexts, ok, project, registry, shown, text, unplanned)

RULES = {"documentation/SA1000.md": text("A space"), "documentation/SA1001.md": text("A comma"),
         "documentation/SX1101.md": text("A prefix")}
NEXT_SA, NEXT_SX = "documentation/SA1002.md", "documentation/SX1102.md"
ORDERS = pytest.mark.parametrize("sa, sx", [("rules", "alternative"), ("alternative", "rules")],
                                 ids=["rules-is-SA", "rules-is-SX"])
"""The two registries with their keys exchanged, so that key order decides nothing."""


def shared(world, sa: str, sx: str) -> Project:
    """`documentation`, held by two registries: `sa` numbers `SA{n:04}.md`, `sx` numbers `SX{n:04}.md`."""
    made = project(world, HEAD + registry(sa, "SA", "documentation", "SA{n:04}.md")
                   + registry(sx, "SX", "documentation", "SX{n:04}.md"), RULES)
    made.init()
    return made


@ORDERS
def test_each_registry_adopts_its_own_files_of_one_folder(world, sa, sx):
    # refs: AC-draft-7a1c9d-13
    made = shared(world, sa, sx)
    assert (sorted(made.rows(sa)), sorted(made.rows(sx))) == ([1000, 1001], [1101])
    ok(made.tessr("check"))
    made.write({NEXT_SA: text("A brace"), NEXT_SX: text("A tab")})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and sorted(located(judged)) == [
        ("E-ENTRY-UNREGISTERED", NEXT_SA), ("E-ENTRY-UNREGISTERED", NEXT_SX)], shown(judged)
    lines = nexts(judged)
    assert sorted(lines) == [f"tessr adopt {NEXT_SA} --plan", f"tessr adopt {NEXT_SX} --plan"], shown(judged)
    for line in lines:
        ok(made.paste(unplanned(line)))
    assert (made.rows(sa)[1002], made.rows(sx)[1102]) == (("active", "SA1002.md"), ("active", "SX1102.md"))


@ORDERS
def test_the_adoption_of_the_folder_serves_both_registries(world, sa, sx):
    # refs: AC-draft-7a1c9d-13
    made = shared(world, sa, sx)
    made.write({NEXT_SA: text("A brace"), NEXT_SX: text("A tab")})
    adopted = ok(made.tessr("adopt", "documentation"))
    for entry, path in (("SA-1002", NEXT_SA), ("SX-1102", NEXT_SX)):
        assert f"{entry}\t{path}" in adopted.out, shown(adopted)
    ok(made.tessr("check"))


@ORDERS
def test_a_draft_and_a_draft_line_belong_to_the_registry_of_their_prefix(world, sa, sx):
    # refs: AC-draft-7a1c9d-13
    made = shared(world, sa, sx)
    draft = ok(made.tessr("mint", sx, "Tabs", "--provisional", "--json")).json()
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert located(judged) == [("E-CITE-PROVISIONAL", draft["path"])], f"the other Registry reports it: {shown(judged)}"
    synced = ok(made.tessr("sync"))
    assert "SX-1102 documentation/SX1102.md" in synced.out, shown(synced)
    assert made.counter(sa) == 1001
    made.land()
    made.git("switch", "-q", "-c", "work")
    ok(made.tessr("draft", "start"))
    made.write({"documentation/SX1104.md": text("Four")})
    ok(made.tessr("adopt", "documentation/SX1104.md"))
    moves = (made.clone / ".tessera/moves").read_text("utf-8").splitlines()
    assert [line for line in moves if line.startswith("draft") and "documentation/SX1104.md" in line], moves
    made.commit("draft an adoption")
    planned = ok(made.tessr("draft", "stop", "--plan"))
    assert re.search(r"\bSX-1104\b", planned.out) and "SA-1104" not in planned.out, shown(planned)


def test_a_file_that_one_registry_holds_gets_no_notice_from_the_other(world):
    # refs: AC-draft-7a1c9d-13
    made = project(world, HEAD + registry("outer", "ADT", "docs", "adr-{n}-{title}.md")
                   + registry("inner", "NTE", "docs", "{n:04}-{title}.md"),
                   {"docs/adr-1-one.md": text("One"), "docs/0001-first.md": text("First")})
    made.init()
    made.write({"docs/0002-two.md": text("Two")})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", "docs/0002-two.md")], shown(judged)
    assert "registry inner" in judged.err and "registry outer" not in judged.err, shown(judged)
    for argv in (("check", "--tree", "staged"), ("check",), ("status",), ("adopt", "docs", "--plan"),
                 ("setup", "detect", "outer", "--plan")):
        answer = made.tessr(*argv)
        assert "adr-2-two.md" not in answer.out + answer.err, f"{argv}: {shown(answer)}"
    adopted = ok(made.tessr("adopt", "docs/0002-two.md"))
    assert "NTE-2\tdocs/0002-two.md" in adopted.out, shown(adopted)


def test_a_file_of_a_nested_storage_is_adopted_by_the_deepest_one(world):
    # refs: AC-draft-7a1c9d-13
    """The two storages are accepted today, and today the outer one, first in key order, takes the file."""
    made = project(world, HEAD + registry("aouter", "AA", "docs", "{n}-{title}.md")
                   + registry("binner", "BB", "docs/sub", "{n}-{title}.md"),
                   {"docs/1-a.md": text("A"), "docs/sub/1-s.md": text("S")})
    made.init()
    made.write({"docs/sub/2-s.md": text("Second")})
    adopted = ok(made.tessr("adopt", "docs/sub/2-s.md"))
    assert "BB-2\tdocs/sub/2-s.md" in adopted.out, shown(adopted)
    assert (sorted(made.rows("aouter")), sorted(made.rows("binner"))) == ([1], [1, 2])


def test_a_draft_of_one_registry_is_no_candidate_of_another(world):
    # refs: AC-draft-7a1c9d-13
    """`{title}-{n}.md` would read the number 1 in `SA-draft-<clone>-1.md`."""
    made = project(world, HEAD + registry("drafts-too", "DT", "documentation", "{title}-{n}.md")
                   + registry("rules", "SA", "documentation", "SA{n:04}.md"),
                   {"documentation/SA1000.md": text("A space"), "documentation/page-7.md": text("Page")})
    made.init()
    draft = ok(made.tessr("mint", "rules", "Tabs", "--provisional", "--json")).json()["path"]
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert located(judged) == [("E-CITE-PROVISIONAL", draft)], shown(judged)
    assert draft not in made.tessr("adopt", "documentation", "--plan").out
    synced = ok(made.tessr("sync"))
    assert "SA-1001 documentation/SA1001.md" in synced.out and sorted(made.rows("drafts-too")) == [7], shown(synced)
