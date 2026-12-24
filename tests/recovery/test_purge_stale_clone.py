"""What a purge leaves for a colleague whose clone has not fetched since: their view of the Default branch still declares
the Registry that was withdrawn, and the remote holds its floor in place of its Ledger. A mint there, in any Registry,
converges what the clone declares. It must send its reader to `tessr system fetch`, or pass and leave the Ledger that was
purged purged.

A step before that mint that fails raises `RuntimeError` (`arranging`), never the failure expected."""

from __future__ import annotations

import re

import pytest

from support.arranging import arranging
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


PURGED = "refs/tessera/alloc/plan"


def run(world, clone, *argv):
    done = world.tessr(clone, *argv)
    assert done.code == 0, f"tessr {' '.join(argv)}: {done.err}"
    return done.out


@pytest.mark.parametrize("landed", [
    pytest.param(True, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "a mint in a clone that has not fetched the withdrawal converges the purged registry, and its next: line says "
        "to renumber a retired document where a fetch is all it takes; heph/ledger-trust repairs it: the mark goes "
        "when it lands")), id="its-document-on-main"),
    pytest.param(False, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "a mint in a clone that has not fetched the withdrawal creates the purged Ledger again on the remote and exits "
        "0; heph/ledger-trust repairs it: the mark goes when it lands")), id="no-document-on-main"),
])
def test_a_mint_in_a_clone_that_has_not_fetched_a_purge_says_to_fetch_or_leaves_the_ledger_purged(world, landed):
    with arranging("the set-up"):
        remote = world.seeded_remote(EXAMPLE_REGISTRIES + PLANS)
        ours, theirs = world.clone(remote, "ours"), world.clone(remote, "theirs")
        run(world, ours, "mint", "plan", "Old plan")
        if landed:
            world.commit_all(ours, "PLN-1")
            world.git(ours, "push", "-q", "origin", "main")
            world.git(theirs, "pull", "-q")
        else:
            (ours / "docs/plan/PLN-1.md").unlink()
        run(world, theirs, "status")
        run(world, ours, "retire", "PLN-1", "--force", "--now", "--reason", "Over")
        configuration = ours / ".tessera/registries.toml"
        write_lf(configuration, configuration.read_text("utf-8").replace(PLANS, ""))
        world.commit_all(ours, "Withdraw the plans")
        world.git(ours, "push", "-q", "origin", "main")
        world.git(ours, "fetch", "-q")
        digest = re.search(r"^digest (\w+)", run(world, ours, "ledger", "purge", "plan", "--plan"), re.M)[1]
        run(world, ours, "ledger", "purge", "plan", "--confirm", "plan", "--digest", digest)
        assert PURGED not in world.remote_refs(remote), "the purge left the Ledger on the remote"
    with arranging("the mint"):
        minted = world.tessr(theirs, "mint", "dec", "Something else")
        told_to_fetch = re.search(r"^ *next: .*tessr system fetch", minted.err, re.M)
        assert minted.code == 0 or told_to_fetch or "E-ADOPT-FLOOR" in minted.err, f"another refusal: {minted.err}"
    back = PURGED in world.remote_refs(remote)
    assert not back and (minted.code == 0 or told_to_fetch), (
        f"exit {minted.code}, the purged Ledger is {'back' if back else 'gone'}: {minted.out}{minted.err}")
