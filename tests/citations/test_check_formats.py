"""A document outside Markdown is read as text, whole: no section, no link, no name and no literal block, and `tessr`
says so. Each document here holds what a Markdown reader would misread, and its twin, the same bytes in a Markdown
Registry of the same clone, proves that it would."""

from __future__ import annotations

import pytest

from support.formats import (ADOC, GLOBAL, HEAD, MD, NAMES, NAMES_HEADER, RST, brief, citers, findings, jep, land,
                             landed, peps, registry, write)
from support.view import ok

JEP_1 = """= {p}-1: One

1. a
2. b

== Context

# Notes

* An item near the Gate.

word
----
{p}-200
----

link:../200/README.adoc[x]
link:../999/README.adoc[y]
[z](gone.md)
"""
PEP_1 = "Purpose\n=======\n\nContext\n-------\n\n1. a\n2. b\n"
IGNORE = "tessr:" + "ignore-next-line an example"
"""The directive, spelled apart: written whole, it would be one of this file's own."""
LIMIT = "read as text: titles and ids; no section, link or literal block"
TWINS = registry("mpeps", "MPEP", MD) + registry("mjep", "MJEP", "{n}/README.md")
FILES = {"jep/1/README.adoc": JEP_1.format(p="JEP"), "jep/200/README.adoc": "= JEP-200: Two hundred\n",
         "peps/pep-0001.rst": PEP_1, NAMES: NAMES_HEADER}
TWIN_FILES = {"mjep/1/README.md": JEP_1.format(p="MJEP").replace("[z](gone.md)\n", ""),
              "mjep/200/README.md": "# Two hundred\n", "mpeps/pep-0001.md": PEP_1}


@pytest.fixture
def held(world):
    """Both Registries, their twins and the declared name `Gate`, landed."""
    _, clone = landed(world, jep() + peps() + TWINS + GLOBAL, {**FILES, **TWIN_FILES})
    ok(world.tessr(clone, "mint", "global", "Gate"), "mint Gate")
    land(world, clone, "the name Gate")
    return clone


def test_check_finds_nothing_and_brief_prints_the_document_whole(world, held):
    # refs: AC-draft-198223-5
    assert findings(world, held) == []
    for address, path, cited in (("JEP-1", "jep/1/README.adoc", ["JEP-200"]), ("PEP-1", "peps/pep-0001.rst", [])):
        answer = brief(world, held, address)
        assert answer["node"]["text"] == FILES[path], answer["node"]
        assert [node["address"] for node in answer["cites"]] == cited, answer["cites"]
    assert brief(world, held, "JEP-1")["node"]["title"] == "JEP-1: One"
    assert citers(world, held, "JEP-200") == [("jep/1/README.adoc", 14)], "the listing block's token, and no link"
    assert [path for path, _ in citers(world, held, "WORD-1")] == ["mjep/1/README.md"], "the twin alone cites the name"


@pytest.mark.parametrize("address, twin, ending", [
    ("JEP-1.context", None, ".adoc"), ("JEP-1.word", "MJEP-1.word", ".adoc"), ("JEP-1.1", "MJEP-1.1", ".adoc"),
    ("PEP-1.context", "MPEP-1.context", ".rst"), ("PEP-1.context.1", "MPEP-1.context.1", ".rst")])
def test_no_section_of_either_format_has_an_address(world, held, address, twin, ending):
    # refs: AC-draft-198223-5
    if twin is not None:
        ok(world.tessr(held, "resolve", twin), "the twin's section resolves")
    write(held, {"docs/c.md": f"See {address}.\n"})
    [error] = findings(world, held)
    assert (error["code"], error["location"]) == ("E-CITE-SECTION", "docs/c.md:1:5"), error
    assert f"no section of a {ending} document is read" in error["message"], error
    assert world.tessr(held, "resolve", address).code == 1


def test_an_unknown_id_in_a_listing_block_is_refused_and_a_directive_takes_it_out(world, held):
    # refs: AC-draft-198223-5
    listing = FILES["jep/1/README.adoc"].replace("----\nJEP-200\n----", "----\nJEP-999\n----")
    write(held, {"jep/1/README.adoc": listing, "a.txt": "JEP-999\n"})
    errors = {error["location"]: error for error in findings(world, held)}
    assert {place: error["code"] for place, error in errors.items()} == {
        "jep/1/README.adoc:14:1": "E-CITE-UNKNOWN", "a.txt:1:1": "E-CITE-UNKNOWN"}, errors
    assert errors["jep/1/README.adoc:14:1"]["next"] == errors["a.txt:1:1"]["next"]
    assert "tessr:ignore" not in errors["jep/1/README.adoc:14:1"]["next"], "RUL-206: no exemption is named"
    (held / "a.txt").unlink()
    write(held, {"jep/1/README.adoc": listing.replace("JEP-999", f"// {IGNORE}\nJEP-999"),
                 "peps/pep-0001.rst": f"{PEP_1}\n.. {IGNORE}\n``PEP-999``\n"})
    assert findings(world, held) == []


@pytest.mark.parametrize("ending, line", [(".rst", "``{}``"), (".rst", "    {}"), (".rst", ".. {}"), (".adoc", "`{}`"),
                                          (".adoc", "// {}")])
def test_a_token_in_code_or_in_a_comment_is_a_citation(world, held, ending, line):
    # refs: AC-draft-198223-5
    path = {".rst": "peps/pep-0001.rst", ".adoc": "jep/1/README.adoc"}[ending]
    write(held, {path: f"{FILES[path]}\n{line.format('JEP-200')}\n"})
    assert (path, FILES[path].count("\n") + 2) in citers(world, held, "JEP-200")


@pytest.mark.parametrize("file_name", [RST, ADOC])
@pytest.mark.parametrize("table", ['\n[registries.peps.document]\nkind = "markdown"\n\n'
                                   '[[registries.peps.document.labels]]\non = "heading"\nshape = "number"\n'
                                   'syntax = "{label} "\n',
                                   '\n[registries.peps.shape]\ncited_from = ["peps"]\n'], ids=["document", "shape"])
def test_a_form_or_a_shape_on_such_a_registry_is_refused(world, file_name, table):
    # refs: AC-draft-198223-5
    remote = world.seeded_remote(HEAD + peps(MD), {"peps/pep-0001.md": "# One\n"})
    clone = world.clone(remote, "clone")
    world.write_config(clone, HEAD + peps(MD) + table)
    ok(world.tessr(clone, "setup", "validate", "--worktree"), "the table is valid on a Markdown Registry")
    world.write_config(clone, HEAD + peps(file_name) + table)
    refused = world.tessr(clone, "setup", "validate", "--worktree")
    assert refused.code == 1 and "error[E-CONFIG-SEMANTIC]" in refused.err and "registries.peps" in refused.err, \
        refused.out + refused.err


def test_status_prints_the_limit_for_each_such_registry_and_no_other(world, held):
    # refs: AC-draft-198223-5
    for key, said in (("peps", True), ("jep", True), ("mpeps", False), ("mjep", False)):
        shown = ok(world.tessr(held, "status", key), f"status {key}").out
        assert (LIMIT in shown) is said, f"status {key}:\n{shown}"
