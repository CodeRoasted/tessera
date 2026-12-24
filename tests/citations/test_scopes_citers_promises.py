"""AC-429 where the foreign repository cites its own Entry too: a brief's citers are this repository's Citations alone."""

from __future__ import annotations

from support.scopes import CITING, landed, scopes_fixture, spelled
from support.view import ok


def test_a_foreign_brief_lists_no_citer_of_the_foreign_repository(world):
    # refs: AC-429
    scopes = scopes_fixture(world)
    landed(world, scopes.pub, {"docs/own.md": "# Own\n\nSee @-1.\n"}, "pub cites its own decision")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = ok(world.tessr(scopes.priv, "brief", spelled("pub::@-1"), "--json"), "brief").json()
    assert {item["path"] for group in found["cited_by"] for item in group["citers"]} == {CITING}, found["cited_by"]
