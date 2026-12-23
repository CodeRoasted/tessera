"""The Global registry's own Ledger once a reset released every number it could not account for (ADR-34.2.4): no name is
bound, and no row names a document. It is still the Global registry's (ADR-1.2, *A key keeps its kind*)."""

from __future__ import annotations

from support.installed import installed, ok, with_names
from support.world import World


def test_a_global_registry_whose_reset_released_every_number_keeps_its_key(world: World):
    # refs: AC-draft-63bdd2-3, ADR-1.2, ADR-34.2.4
    author, _ = installed(world)
    with_names(world, author)
    options = ("--floor", "3", "--unknown", "released")
    plan = ok(world, author, "ledger", "reset", "lexicon", *options, "--plan", "--json").json()
    ok(world, author, "ledger", "reset", "lexicon", *options, "--confirm", "lexicon", "--digest", plan["digest"])
    codes = [error["code"] for error in world.tessr(author, "check", "--json").json()["errors"]]
    assert "E-CONVERGE-REMOVED" not in codes, codes
    assert ok(world, author, "mint", "adr", "One", "--json").json()["id"] == "DEC-1"
    assert ok(world, author, "mint", "lexicon", "Gate", "--json").json()["number"] == 4
