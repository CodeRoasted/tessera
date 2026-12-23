"""What the readers of a Ledger's history take from an epoch that descends from another Registry's Ledger (ADR-34.2.5):
nothing of the other's. Here the Registry's own acts stand before the wrong push, so its history and the other's stand
side by side behind the epoch, and a reader that tells them apart by the number alone meets both."""

from __future__ import annotations

import pytest

from support.installed import configured, decision, installed, land, ok
from support.world import World
from test_reset_wrong_ref import ALLOC, NOTES, reset, wrongly_pushed


@pytest.mark.parametrize("reason", ["mine", None], ids=["a reason of its own", "no reason"])
def test_an_entry_retired_before_the_wrong_push_keeps_its_own_act(world: World, reason):
    # refs: AC-draft-63bdd2-2, ADR-34.2.5
    author, remote = installed(world)
    configured(author, NOTES)
    land(world, author, "Declare the notes")
    ok(world, author, "init")
    decision(world, author, "One")
    ok(world, author, "mint", "notes", "First")
    land(world, author, "A decision and a note")
    ok(world, author, "retire", "NOTE-1", "--now", "--force", *(("--reason", reason) if reason else ()))
    ok(world, author, "retire", "DEC-1", "--now", "--force", "--reason", "obsolete")
    wrongly_pushed(world, author, "notes", world.remote_refs(remote)[f"{ALLOC}adr"])
    reset(world, author, "notes")
    ok(world, author, "check")
    fresh = world.clone(remote, "fresh")
    ok(world, fresh, "system", "fetch")
    for clone in (author, fresh):
        shown = ok(world, clone, "resolve", "NOTE-1", "--json").json()
        assert shown["reason"] == (reason or ""), f"NOTE-1 shows the reason of DEC-1: {shown}"
        assert ok(world, clone, "resolve", "DEC-1", "--json").json()["reason"] == "obsolete"
        plan = ok(world, clone, "ledger", "restore", "NOTE-1", "--plan", "--json").json()
        assert "DEC-1" not in str(plan), plan
