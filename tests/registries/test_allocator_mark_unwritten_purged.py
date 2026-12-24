"""A batch that pushes first over a purge it never fetched, while the High-water mark cannot be written (ADR-2.2): each
number its Ledger commit gave is told, those the purge had recorded apart, and none of them is given again."""

from __future__ import annotations

from support.failingwrites import WRITE, FailingWrites
from support.racing import raced
from test_ledger_landed_undone import undone


def test_a_batch_over_an_unseen_purge_names_each_number_it_gave_while_the_mark_cannot_be_written(world):
    # refs: AC-draft-fd2ea1-5, AC-draft-32b49e-1
    """`idle` pushes first at counter 4, beside a floor at 6: its commit gives 5, 6 and 7, of which 7 alone stands."""
    remote, idle = undone(world, "a purge", ("One", "Two", "Three", "Four"), ("Five", "Six"))
    faults = FailingWrites(world)
    world.env.update(faults.env)
    faults.arm(idle, "ENOSPC", WRITE, name="high-water.json", after_push=True)
    ran = raced(world, idle, remote, "mint", "adr", "A", "--also", "B", "--also", "C", "--json")
    assert faults.fired() and "push" in str(ran.network[0]), f"the premise: this mint pushes first: {ran.network}"
    faults.disarm()
    refused = ran.result.error()
    refused = refused[0] if isinstance(refused, list) else refused
    assert (ran.result.code, refused["code"]) == (1, "E-ALLOC-MARK"), ran.result.out
    stands, taken = refused["message"].split("DOC-7 landed with no file written")
    assert "DOC-" not in stands and "DOC-5, DOC-6 landed, not yours" in taken, refused["message"]
    assert not [path for path in (idle / "docs/adr").glob("*.md") if int(path.name[:3]) > 4]
    fetched = world.tessr(idle, "system", "fetch")
    assert fetched.code == 0, fetched.err
    assert world.tessr(idle, "mint", "adr", "Next", "--json").json()["id"] == "DOC-8"
