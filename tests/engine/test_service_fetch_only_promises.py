"""AC-288: `tessr system fetch` only fetches, a declared registry with no Ledger yet included: it creates none."""

from __future__ import annotations


def test_a_fetch_of_a_registry_that_has_no_ledger_creates_none_and_no_file(world):
    # refs: AC-288
    remote = world.seeded_remote()
    clone = world.clone(remote, "c")
    before = world.git(clone, "status", "--porcelain", "--ignored"), world.git(clone, "for-each-ref", "refs/heads")
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    assert world.remote_refs(remote) == {}, "the fetch created a Ledger"
    assert (world.git(clone, "status", "--porcelain", "--ignored"),
            world.git(clone, "for-each-ref", "refs/heads")) == before
    assert not (clone / "docs").exists(), "the fetch made a registry's folder"
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.remote_refs(remote) != {}, "there was a Ledger to create"
