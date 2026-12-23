"""AC-107: `tessr ledger reset --unknown released` releases every number up to the floor that has no row, number 1
included, so no number a lost history may have granted is ever granted again. AC-273: where the remote lost the Ledger of
the Global registry and this clone holds its head, the reset's empty plan prints the push that restores it."""

from __future__ import annotations

import json

from support.restore import REMOTE_LEXICON, names_fixture
from support.view import ok
from support.world import write_lf

LOST = "1234567890abcdef1234567890abcdef12345678"


def test_ac107_a_history_lost_whole_releases_every_number_from_1_to_the_floor(world):
    # refs: AC-107
    clone = world.clone(world.seeded_remote(), "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine")
    write_lf(clone / ".git/tessera/high-water.json", json.dumps({"dec": {"counter": 3, "ledger": LOST}}))
    reset = ("ledger", "reset", "dec", "--unknown", "released")
    plan = ok(world.tessr(clone, *reset, "--plan", "--json"), "plan").json()
    assert [item["number"] for item in plan["released"]] == [1, 2, 3], plan
    ok(world.tessr(clone, *reset, "--confirm", "dec", "--digest", plan["digest"]), "reset")
    entries = world.ledger_file(clone, "refs/tessera/alloc/dec", "entries") or \
        world.ledger_file(clone, "refs/tessera/fetched/origin/dec", "entries")
    assert entries == "1\treleased\t\t\n2\treleased\t\t\n3\treleased\t\t\n"


def test_ac273_the_plan_of_a_global_ledger_the_remote_lost_prints_the_push_that_restores_it(world):
    # refs: AC-273
    remote, a = names_fixture(world)
    head = world.git(remote, "rev-parse", REMOTE_LEXICON)
    world.git(remote, "update-ref", "-d", REMOTE_LEXICON)
    refused = world.tessr(a, "mint", "lexicon", "Portal", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-ALLOC-REGRESSION", refused.out
    plan = ok(world.tessr(a, "ledger", "reset", "lexicon", "--plan", "--json"), "plan").json()
    assert plan["empty"] and plan["next"] == [refused.error()["next"]], (plan["next"], refused.error()["next"])
    assert f"git push origin {head}:{REMOTE_LEXICON}" in plan["next"][0], plan["next"]
