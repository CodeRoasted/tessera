"""The plan of a purge that raises a floor lists every reset ref it will delete."""

from __future__ import annotations

from tessr.foundation.gitio import Git
from tessr.recovery.purge import Purge
from tessr.registries.ledger import Floor


def test_the_reset_refs_a_raise_deletes_stand_in_its_plan_and_in_its_digest(world):
    purge = Purge.__new__(Purge)
    purge.git = Git(world.repo("raise"))
    floors = {"PLN": Floor("b" * 40, "PLN", 4, (("plan", "c" * 40, 4, "d" * 40),))}
    resets = [{"ref": "refs/tessera/reset/plan/1", "commit": "e" * 40, "counter": 3}]
    digests = set()
    for listed in (resets, []):
        body = {"floors": [], "raises": None, "granted": None, "resets": [], "ledger": None}
        plan = purge._raise("plan", "refs/tessera/alloc/plan", body, floors, listed,
                            {"ledger": "a" * 40, "counter": 9}, "d" * 40)
        assert (plan.json["resets"], plan.json["granted"]) == (listed, True), plan.json
        digests.add(plan.json["digest"])
    assert len(digests) == 2, "a plan that deletes a ref and one that deletes none have one digest"
