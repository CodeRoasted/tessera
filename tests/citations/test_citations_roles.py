"""A role that a Registry declares (`cite_roles`) is a Citation of the Entry of its number, in `.rst` files alone, on
one line. The spellings are those of python/peps, whose documents write the role 3 708 times."""

from __future__ import annotations

import pytest

from support.formats import MD, RST, citers, findings, land, landed, located, peps, rst, write
from support.lsp import Session, uri_path
from support.view import ok
from support.world import write_lf

ROLES = 'cite_roles = ["pep"]\n'
FILES = {f"peps/pep-{n:04}.rst": rst(f"Title {n}") for n in (1, 8, 484)}
SPELLINGS = (":pep:`8`", ":pep:`0008`", ":PEP:`8`", ":pep:`the guide <8>`", ":pep:`8#naming`",
             ":pep:`names <8#naming>`")
SIX = "".join(f"See {role} here.\n" for role in SPELLINGS)


def cited(world, files: dict[str, str] | None = None, keys: str = ROLES, **more):
    return landed(world, peps(keys=keys, **more), {**FILES, **(files or {})})


@pytest.mark.parametrize("policy", ["", 'cite_policy = "strict"\n'], ids=["relaxed", "strict"])
def test_each_spelling_of_the_role_cites_the_entry_of_its_number(world, policy):
    # refs: AC-draft-198223-6
    _, clone = cited(world, {"a.rst": SIX}, ROLES + policy)
    assert citers(world, clone, "PEP-8") == [("a.rst", line) for line in range(1, 7)]
    assert findings(world, clone) == []


def test_a_markdown_registry_may_declare_a_role(world):
    # refs: AC-draft-198223-6
    """The key reads the files that cite, not those cited (ADR-draft-198223-1.2.4)."""
    _, clone = landed(world, peps(MD, keys=ROLES), {"peps/pep-0008.md": "# Eight\n", "a.rst": SIX})
    assert citers(world, clone, "PEP-8") == [("a.rst", line) for line in range(1, 7)]


def test_a_role_that_names_no_entry_is_unknown_at_its_first_character(world):
    # refs: AC-draft-198223-6
    _, clone = cited(world)
    write(clone, {"a.rst": "See :pep:`9` and :pep:`the next <9>`.\n"})
    errors = findings(world, clone)
    assert located(errors) == [("E-CITE-UNKNOWN", "a.rst:1:18"), ("E-CITE-UNKNOWN", "a.rst:1:5")], errors
    for error, token in zip(sorted(errors, key=lambda item: -len(item["location"])),
                            (":pep:`the next <9>`", ":pep:`9`")):
        told = error["message"] + error["found"]
        assert token in told and "PEP-9" in told, error


NOTHING = (":pep:`0`", ":pep:`000`", ":pep:`N`", ":rfc:`8`", "x:pep:`8`", "7:pep:`8`", "_:pep:`8`", "::pep:`8`",
           "\\:pep:`8`", "pep:`8`", ":pep: `8`", ":pep:\n`8`", ":pep:`the\nguide <8>`", ":peps:`8`", ":pep:`8.1`",
           ":pep:`-8`")


def test_what_is_no_role_of_the_registry_cites_nothing_and_no_finding_names_it(world):
    # refs: AC-draft-198223-6
    _, clone = cited(world, {"a.rst": "".join(f"See {text} here.\n\n" for text in NOTHING)})
    assert findings(world, clone) == []
    assert citers(world, clone, "PEP-8") == []


@pytest.mark.parametrize("before", ["(", "-", "\"", ">", "\u2014"])
def test_punctuation_before_the_role_does_not_hide_it(world, before):
    # refs: AC-draft-198223-6
    _, clone = cited(world, {"a.rst": f"See {before}:pep:`8`.\n"})
    assert citers(world, clone, "PEP-8") == [("a.rst", 1)]


def test_the_same_text_outside_an_rst_file_cites_nothing(world):
    # refs: AC-draft-198223-6
    others = {f"a{ending}": SIX + "See :pep:`9`.\n" for ending in (".md", ".py", ".adoc", ".txt")}
    _, clone = cited(world, {**others, "b.rst": "See :pep:`8`.\n"})
    assert findings(world, clone) == []
    assert citers(world, clone, "PEP-8") == [("b.rst", 1)], "the .rst file alone cites"


def test_a_role_of_a_retired_entry_gives_the_finding_of_its_dashed_token(world):
    # refs: AC-draft-198223-6
    _, clone = cited(world)
    ok(world.tessr(clone, "retire", "PEP-8", "--by", "PEP-484", "--now"), "retire")
    write(clone, {"a.rst": "PEP-8 stands.\n:pep:`8` stands.\n"})
    dashed, role = ([error for error in findings(world, clone) if error["location"] == f"a.rst:{line}:1"]
                    for line in (1, 2))
    assert [error["code"] for error in role] == [error["code"] for error in dashed], (dashed, role)
    assert citers(world, clone, "PEP-8") == [("a.rst", 1), ("a.rst", 2)]


def test_a_role_is_one_citation_and_its_text_is_not_read(world):
    # refs: AC-draft-198223-6
    _, clone = cited(world, {"a.rst": "See :pep:`PEP-1 <8>` and :pep:`PEP-999 <8>`.\n"})
    assert findings(world, clone) == []
    assert citers(world, clone, "PEP-1") == []
    assert {place for place in citers(world, clone, "PEP-8")} == {("a.rst", 1)}


def test_the_language_server_gives_the_whole_role_one_range(world):
    # refs: AC-draft-198223-6
    _, clone = cited(world, {"a.rst": "See :pep:`the guide <8>` here.\nSee PEP-8.\n"})
    role, dashed = {"start": {"line": 0, "character": 4}, "end": {"line": 0, "character": 24}}, (1, 6)
    session = Session(world, clone)
    try:
        for column in (4, 12, 23):
            at = session.at("a.rst", 0, column)
            hover = session.request("textDocument/hover", at)
            assert hover is not None and hover["range"] == role, (column, hover)
            same = session.at("a.rst", *dashed)
            assert hover["contents"] == session.request("textDocument/hover", same)["contents"]
            definition = session.request("textDocument/definition", at)
            assert definition == session.request("textDocument/definition", same), definition
            assert uri_path(definition["uri"]) == clone / "peps/pep-0008.rst", definition
            context = {"context": {"includeDeclaration": False}}
            references = session.request("textDocument/references", {**at, **context})
            assert references == session.request("textDocument/references", {**same, **context})
            assert role in [reference["range"] for reference in references], references
    finally:
        session.close()


def test_no_rewriter_changes_a_role_and_each_cites_the_same_entry_after_them(world):
    # refs: AC-draft-198223-6
    """A new prefix is written by `tessr fix` (UG-16.4), which `tessr registry migrate` precedes as the criterion names
    it. The last line holds a dashed token, which must change."""
    _, clone = cited(world, {"a.rst": SIX + "See PEP-8.\n"})
    ok(world.tessr(clone, "registry", "move", "peps", "--path", "docs/peps"), "move")
    assert (clone / "a.rst").read_text("utf-8") == SIX + "See PEP-8.\n"
    land(world, clone, "moved")
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('prefix = "PEP"', 'prefix = "PROPOSAL"'))
    ok(world.tessr(clone, "registry", "migrate", "peps"), "migrate")
    ok(world.tessr(clone, "fix"), "fix")
    assert (clone / "a.rst").read_text("utf-8") == SIX + "See PROPOSAL-8.\n"
    assert findings(world, clone) == []
    land(world, clone, "a new prefix")
    assert citers(world, clone, "PROPOSAL-8") == [("a.rst", line) for line in range(1, 8)]


def test_a_registry_that_declares_no_role_reads_none(world):
    # refs: AC-draft-198223-9
    _, clone = landed(world, peps(MD), {"peps/pep-0008.md": "# Eight\n", "a.rst": SIX + ":pep:`9`\n"})
    assert findings(world, clone) == [] and citers(world, clone, "PEP-8") == []


@pytest.mark.parametrize("file_name", [RST, MD])
def test_a_branch_that_adds_a_role_is_judged_with_it(world, file_name):
    # refs: AC-draft-198223-7
    path = "peps/" + file_name.replace("{n:04}", "0008")
    _, clone = landed(world, peps(file_name), {path: "Eight\n", "a.rst": "See :pep:`9`.\n"})
    assert findings(world, clone) == []
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("counter_start = 1\n", "counter_start = 1\n" + ROLES))
    assert located(findings(world, clone)) == [("E-CITE-UNKNOWN", "a.rst:1:5")]


def test_a_branch_that_removes_a_role_is_judged_with_it_until_the_removal_lands(world):
    # refs: AC-draft-198223-7
    _, clone = cited(world)
    world.git(clone, "checkout", "-q", "-b", "work")
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(ROLES, ""))
    assert findings(world, clone) == [], "the removal alone passes"
    write(clone, {"a.rst": "See :pep:`9`.\n"})
    assert ("E-CITE-UNKNOWN", "a.rst:1:5") in located(findings(world, clone)), "a dead role beside the removal"
    (clone / "a.rst").unlink()
    land(world, clone, "the removal, alone")
    world.git(clone, "fetch", "-q", "origin")
    write(clone, {"a.rst": "See :pep:`9`.\n"})
    assert findings(world, clone) == []
