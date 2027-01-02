"""A repository that an earlier build cleared, installed again at an older start by a commit that no check judged."""

from __future__ import annotations

from support import oldrecords
from support.cleared import reinstalled_at_an_older_start
from support.view import ok


def test_an_older_start_that_landed_after_an_old_clear_gives_no_number_again(world):
    # refs: AC-130, ADR-6.2
    """ADR-26.2.24.3 beside it: the plan of the adoption answers as the adoption does."""
    repo, _, _ = reinstalled_at_an_older_start(world, lost=2)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "installed again at the older start")
    witness = oldrecords.records(world, repo)
    assert list(witness) == [oldrecords.CLEARED], "the premise: the witness alone counts DEC"
    counted = world.ledger_file(repo, oldrecords.CLEARED, "counters").split("\t")[:2]
    assert counted == ["DEC", "3"], counted
    ok(world.tessr(repo, "adopt", "docs/dec", "--plan"), "the plan")
    ok(world.tessr(repo, "adopt", "docs/dec"), "the adoption")
    assert ok(world.tessr(repo, "mint", "dec", "Another", "--json"), "mint").json()["id"] == "DEC-4"
    assert oldrecords.records(world, repo) == witness
