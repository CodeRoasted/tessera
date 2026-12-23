"""What a purge leaves for a colleague whose clone has not fetched since: their view of the Default branch still declares
the Registry that was withdrawn, and the remote holds its floor in place of its Ledger."""

from __future__ import annotations

import re

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf

PLANS = """
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""


def run(world, clone, *argv):
    done = world.tessr(clone, *argv)
    assert done.code == 0, f"tessr {' '.join(argv)}: {done.err}"
    return done.out


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a mint in a clone that has not fetched the withdrawal converges the purged registry, and its next: line says to "
    "renumber a retired document where a fetch is all it takes"))
def test_a_mint_elsewhere_in_a_clone_that_has_not_fetched_a_purge_passes_or_is_told_to_fetch(world):
    remote = world.seeded_remote(EXAMPLE_REGISTRIES + PLANS)
    ours, theirs = world.clone(remote, "ours"), world.clone(remote, "theirs")
    run(world, ours, "mint", "plan", "Old plan")
    world.commit_all(ours, "PLN-1")
    world.git(ours, "push", "-q", "origin", "main")
    world.git(theirs, "pull", "-q")
    run(world, theirs, "status")
    run(world, ours, "retire", "PLN-1", "--force", "--now", "--reason", "Over")
    configuration = ours / ".tessera/registries.toml"
    write_lf(configuration, configuration.read_text("utf-8").replace(PLANS, ""))
    world.commit_all(ours, "Withdraw the plans")
    world.git(ours, "push", "-q", "origin", "main")
    world.git(ours, "fetch", "-q")
    digest = re.search(r"^digest (\w+)", run(world, ours, "ledger", "purge", "plan", "--plan"), re.M)[1]
    run(world, ours, "ledger", "purge", "plan", "--confirm", "plan", "--digest", digest)
    minted = world.tessr(theirs, "mint", "dec", "Something else")
    assert minted.code == 0 or "fetch" in minted.err, minted.err
