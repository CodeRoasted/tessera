"""An export that withholds an Entry shows no document in reStructuredText or AsciiDoc: their links are not read, so
one could name what is withheld."""

from __future__ import annotations

import pytest

from support.formats import MD, jep, land, landed, peps, rst, write
from support.view import ok

VIEW = 'schema = 1\n\n[views.public]\ninclude = {include}\nexclude = {exclude}\ndangling = "allow"\n'
NEXT = "show every Entry, or leave that Registry out of the view"


@pytest.fixture
def held(world):
    _, clone = landed(world, jep() + peps() + peps(MD).replace("peps", "notes").replace("PEP", "NOTE"),
                      {"jep/1/README.adoc": "= One\n", "peps/pep-0001.rst": rst("One"), "notes/pep-0001.md": "# One\n",
                       "notes/pep-0002.md": "# Two\n"})
    ok(world.tessr(clone, "system", "identity"), "the fingerprint an export names")
    return clone


def export(world, clone, include: str, exclude: str = "[]"):
    write(clone, {"views.toml": VIEW.format(include=include, exclude=exclude)})
    land(world, clone, "a view")
    return world.tessr(clone, "kb", "export", "public")


@pytest.mark.parametrize("shown, key", [('["jep", "notes"]', "jep"), ('["peps", "notes"]', "peps")])
def test_a_view_that_withholds_an_entry_and_shows_such_a_document_is_refused(world, held, shown, key):
    # refs: AC-draft-198223-5
    refused = export(world, held, shown, '["NOTE-2"]')
    lines = refused.err.splitlines()
    assert refused.code == 1 and lines[0].startswith("tessr: error[E-KB-RESIDUE]: "), refused.out + refused.err
    assert key in lines[0].split(": ")[2], lines[0]
    assert any(line == f"  next: {NEXT}" for line in lines), refused.err
    assert not list(held.glob("*.kb.zip")), "a refused export wrote a file"


def test_each_way_out_that_the_next_names_exports(world, held):
    # refs: AC-draft-198223-5
    ok(export(world, held, '["notes"]', '["NOTE-2"]'), "the Registry left out of the view")
    ok(export(world, held, '["*"]'), "every Entry shown")
    text = ok(world.tessr(held, "kb", "text", "public.kb.zip"), "kb text").out
    assert "= One" in text and "One\n===" in text, text
