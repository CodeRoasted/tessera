"""A field of addresses holds the addresses a registry's cite policy reads, their numbers padded or not (ADR-21.2,
ADR-7.2)."""

from __future__ import annotations

import pytest

from support.installed import configured, decision, findings, installed, land


@pytest.mark.parametrize("value", ["DEC-1", "DEC-001", "DEC-001, DEC-2", "DEC-1, DEC-02"])
def test_a_field_of_addresses_takes_an_id_with_leading_zeros(world, value):
    # refs: ADR-21.2, ADR-7.2
    repo, _ = installed(world)
    configured(repo, '\n[[registries.adr.shape.fields]]\nname = "After"\nvalue = "addresses"\nrequired = false\n')
    land(world, repo, "A field of addresses")
    for title in ("One", "Two"):
        decision(world, repo, title)
    decision(world, repo, "Three", f"**After:** {value}")
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == [], judged.json()["errors"]
