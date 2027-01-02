"""A record that a clone made in Local mode is deleted only once the remote is seen to hold it (ADR-13.2, *Publishing the
floors and the witness that Local mode wrote*): a floor ref of the remote that holds no floor holds nothing of it."""
from __future__ import annotations

from support.ledgerlanded import CLEARED, FLOOR, ended, given_a_remote, local, mint, write_lf
from support.question import answered
from support.view import ok


def test_a_floor_made_in_local_mode_outlives_a_floor_of_the_remote_that_does_not_read(world):
    # refs: AC-621
    repo = local(world, "first", "One", "Two")
    ended(world, repo, "a purge")
    mine = world.git(repo, "rev-parse", FLOOR)
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    world.git(repo, "push", "-q", "origin", f"HEAD:{FLOOR}")
    refused = world.tessr(repo, "setup", "converge")
    assert refused.code == 1 and f"{FLOOR}: the floor ref does not hold a floor commit" in refused.err, refused.err
    assert world.git(repo, "for-each-ref", "--format=%(objectname)", FLOOR) == mine, "the one record of DOC-2 is deleted"
    world.git(remote, "update-ref", "-d", FLOOR)
    ok(answered(world, repo, "setup", "converge"), "the publication, and the word")
    assert mint(world, repo, "Three") == ["DOC-3"]


def test_a_witness_made_in_local_mode_outlives_a_ref_of_the_remote_that_is_no_witness(world):
    # refs: AC-621
    repo = local(world, "first", "One", "Two")
    ended(world, repo, "a clear")
    mine = world.git(repo, "rev-parse", CLEARED)
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    world.git(repo, "push", "-q", "origin", f"HEAD:{CLEARED}")
    answered(world, repo, "setup", "converge")
    held = {world.git(repo, "for-each-ref", "--format=%(objectname)", CLEARED), world.remote_refs(remote).get(CLEARED)}
    assert mine in held, "the one record of DOC-2 is deleted"
    given = world.tessr(repo, "mint", "adr", "Three")
    assert "DOC-2" not in given.out, given.out


def test_a_witness_whose_commit_this_clone_lacks_stops_no_publication(world):
    # refs: AC-621
    """The remote's witness is of a history that this clone does not hold."""
    elsewhere = local(world, "elsewhere", "One", "Two", "Three")
    ended(world, elsewhere, "a clear")
    write_lf(elsewhere / "docs/other.md", "# Another history\n")
    repo = local(world, "first", "One", "Two")
    ended(world, repo, "a clear")
    remote = world.bare("shared.git", started=False)
    given_a_remote(world, repo, remote)
    world.git(elsewhere, "push", "-q", str(remote), f"{CLEARED}:{CLEARED}")
    theirs = world.git(remote, "rev-parse", CLEARED)
    read = world.git(remote, "cat-file", "-p", f"{CLEARED}:counters").split("\t")[2]
    assert world.git(repo, "cat-file", "-t", read, check=False) == "", "the premise: the clone lacks the commit it read"
    said = answered(world, repo, "setup", "converge")
    assert said.code in (0, 1) and "E-GIT" not in said.err + said.out, said.err + said.out
    counters = world.git(remote, "cat-file", "-p", f"{CLEARED}:counters")
    assert counters.startswith("DOC\t3\t") and world.git(remote, "merge-base", theirs, CLEARED) == theirs, counters
