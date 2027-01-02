"""A document put over another's and then put back, one of two equal texts deleted, and a blank relinked by hand (AC-28)."""

from __future__ import annotations

import pytest

from support.exchanged import (Names, at,
                               document, new_text, own, relink)

BACK = f"git mv {at('other')} {at('old')}"
UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
STUB = "# Title\n\nWhat was decided, and why.\n"


def checkout(*paths: str, main: str = "main") -> str:
    return f"git checkout {main} -- {' '.join(paths)}"


MAIN = own(_5="old", _6="other")


# -- a document put over another's -----------------------------------------------------------------------------------


def put_over(world, commits: int = 1, **options) -> Names:
    """`git mv -f old.md other.md`, in one commit or as a deletion and then a rename."""
    names = Names(world, **options)
    if commits == 2:
        names.git("rm", "-q", at("other"))
        names.commit("other.md deleted")
    names.git("mv", "-f", at("old"), at("other"))
    names.commit("old.md put at other.md")
    return names


@pytest.mark.parametrize("route", ["restored", "retired"])
def test_the_name_put_back_leaves_the_other_entry_its_file_or_its_successor(world, route):
    # refs: AC-28
    names = put_over(world)
    names.run(BACK)
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNBOUND, at("other"))
    if route == "restored":
        assert checkout(at("other")) in error["next"]
        names.run(checkout(at("other")))
        assert names.ends(5, 6) == MAIN
    else:
        assert "tessr retire DEC-6 --by <its successor>" in error["next"]
        names.run("tessr retire DEC-6 --by DEC-5")
        assert names.service.resolve("DEC-6", "staged")["state"] == "retired"
        assert names.ends(5) == own(_5="old")
    assert names.errors() == []


def test_one_of_two_equal_texts_deleted_keeps_its_restore_from_main(world):
    # refs: AC-28
    names = Names(world, texts={"old": STUB, "other": STUB})
    names.git("rm", "-q", at("other"))
    [error] = names.errors()
    assert error["location"] == at("other") and checkout(at("other")) in error["next"], error


# -- another Entry's document is never offered -----------------------------------------------------------------------


def test_a_blank_copied_again_is_accepted_for_an_entry_with_no_file_when_typed(world):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts={"old": STUB, "other": document(6), "last": document(7)},
                  extra={"docs/templates/decision.md": STUB})
    names.holds({"old": new_text("Filled in"), "third": STUB, "last": None})
    assert set(names.lines()) == {(UNBOUND, at("last")), (UNREGISTERED, at("third"))}
    names.run(relink(7, "third"))
    assert names.errors() == []
    assert names.ends(7) == {"DEC-7": (at("third"), "Title")}
