"""A move of a Registry's files rewrites no link written in a `.rst` or `.adoc` file, and says so; a document of these
formats that moves with an edit of one of its links is no proven move, since no link of it is read."""

from __future__ import annotations

from support.formats import MD, findings, jep, landed, located, peps, registry, rst, write
from support.view import ok

LINK = "link:../200/README.adoc[the list]"
SAID = "links written in .adoc or .rst files are not rewritten"
FILES = {"jep/1/README.adoc": f"= One\n\n{LINK}\n", "jep/200/README.adoc": "= Two hundred\n",
         "peps/pep-0001.rst": rst("One", "\n`two hundred <../jep/200/README.adoc>`_\n"),
         "docs/index.md": "[the list](../jep/200/README.adoc)\n"}


def test_a_registry_move_leaves_the_links_of_both_formats_and_rewrites_those_of_markdown(world):
    # refs: AC-draft-198223-5
    _, clone = landed(world, jep() + peps(), FILES)
    plan = ok(world.tessr(clone, "registry", "move", "jep", "--path", "records", "--plan"), "plan")
    assert SAID in plan.out.splitlines(), plan.out
    done = ok(world.tessr(clone, "registry", "move", "jep", "--path", "records"), "move")
    assert SAID in done.out.splitlines(), done.out
    assert (clone / "records/1/README.adoc").read_text("utf-8") == FILES["jep/1/README.adoc"]
    assert (clone / "peps/pep-0001.rst").read_text("utf-8") == FILES["peps/pep-0001.rst"]
    assert (clone / "docs/index.md").read_text("utf-8") == "[the list](../records/200/README.adoc)\n"
    assert findings(world, clone) == []


def test_a_move_of_markdown_files_alone_prints_no_such_line(world):
    # refs: AC-draft-198223-5
    _, clone = landed(world, peps(MD), {"peps/pep-0001.md": "# One\n"})
    done = ok(world.tessr(clone, "registry", "move", "peps", "--path", "records"), "move")
    assert "not rewritten" not in done.out, done.out


def test_a_renamed_folder_gives_no_finding_for_the_link_to_it(world):
    # refs: AC-draft-198223-5
    _, clone = landed(world, registry("jep", "JEP", "{n}/{title}.adoc"),
                      {"jep/1/one.adoc": "= One\n\nlink:../200/two.adoc[x]\n", "jep/200/two.adoc": "= Two\n"})
    world.git(clone, "mv", "jep/200/two.adoc", "jep/200/list.adoc")
    assert findings(world, clone) == []


def test_a_document_that_moves_with_an_edited_link_is_unbound(world):
    # refs: AC-draft-198223-5
    """The link is one that the Markdown reader reads, `[x](…)`: a build that masks the destinations of any document
    would follow the move."""
    text = "= One\n\nThe list and its history, at length enough to be known again.\n\n[x]({})\n"
    _, clone = landed(world, registry("jep", "JEP", "{n}/{title}.adoc"), {"jep/1/one.adoc": text.format("../a.txt")})
    world.git(clone, "rm", "-q", "jep/1/one.adoc")
    write(clone, {"jep/1/moved.adoc": text.format("../b.txt")})
    assert ("E-ENTRY-UNBOUND", "jep/1/one.adoc") in located(findings(world, clone))
