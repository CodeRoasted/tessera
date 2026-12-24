"""AC-246: a reset name the remote holds at an earlier commit of the very history a publish sends is no other
history: the publish succeeds and names nothing."""

from __future__ import annotations

REGISTRIES = """\
schema = 15

[project]
name = "ancestor"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
LEDGER = "refs/tessera/alloc/dec"
FIVE = "refs/tessera/reset/dec/5"


def test_a_publish_beside_a_reset_name_at_an_earlier_commit_of_its_own_ledger_succeeds(world):
    # refs: AC-246
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "the configuration")
    assert world.tessr(repo, "setup", "converge").code == 0
    earlier = world.git(repo, "rev-parse", LEDGER)
    assert world.tessr(repo, "mint", "dec", "First").code == 0
    head = world.git(repo, "rev-parse", LEDGER)
    assert head != earlier
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "declare the remote")
    world.git(repo, "push", "-q", "origin", "main", f"{earlier}:{FIVE}")
    world.record_default(repo, remote)
    published = world.tessr(repo, "setup", "converge", "--json")
    assert published.code == 0, published.out
    refs = world.remote_refs(remote)
    assert (refs[LEDGER], refs[FIVE]) == (head, earlier)
