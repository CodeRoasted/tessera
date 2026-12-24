"""AC-456: a landed line that the Ledger contradicts keeps every other line of its Registry from being recorded."""

from __future__ import annotations

from support.drafted import drafted_fixture
from support.view import ok
from support.world import write_lf


def test_sync_records_no_line_of_a_registry_while_the_ledger_contradicts_another(world):
    # refs: AC-456
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "retire", "DEC-4", "--by", "DEC-1", "--now"), "retire DEC-4 by DEC-1")
    write_lf(a / ".tessera/moves", "retire\tDEC-3\t0\nretire\tDEC-4\t0\tDEC-5\n")
    world.commit_all(a, "a line the Ledger contradicts, beside one that applies")
    world.git(a, "push", "-q", "origin", "main")
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/decisions")
    synced = ok(world.tessr(a, "sync", "--json"), "sync").json()
    assert (synced["acts"], [item["code"] for item in synced["refused"]]) == ([], ["E-DRAFT-CONFLICT"]), synced
    assert world.git(remote, "rev-parse", "refs/tessera/alloc/decisions") == head
    assert (a / ".tessera/moves").read_text("utf-8") == "retire\tDEC-3\t0\nretire\tDEC-4\t0\tDEC-5\n"
