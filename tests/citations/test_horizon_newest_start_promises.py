"""AC-354: after a clear, a clone's Ledger heads may record an older horizon than the witness it fetched, or a newer one
than the view it holds of an earlier clear's witness; the newest of them judges the reinstall, so no deleted number
opens again."""

from __future__ import annotations

import pytest

from support.recovery import raw_commit
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION


@pytest.mark.parametrize("newer", ["witness", "head"])
def test_a_reinstall_at_the_older_of_two_recorded_horizons_is_refused_by_the_newer_one(world, newer):
    # refs: AC-354
    remote = world.bare()
    clone = world.repo("a")
    starts = []
    for text in ("One", "Two"):
        write_lf(clone / "README.md", f"# {text}\n")
        starts.append(world.commit_all(clone, text).strip())
    world.git(clone, "remote", "add", "origin", str(remote))
    world.git(clone, "push", "-q", "-u", "origin", "main")
    world.git(clone, "remote", "set-head", "origin", "main")
    old, new = starts
    recorded = {"head": old, "witness": old, newer: new}
    head = raw_commit(world, clone, {"start": f"{recorded['head']}\n"}, "a Ledger head this clone fetched")
    witness = raw_commit(world, clone, {"cleared": f"refs/tessera/alloc/adr\t{head}\n",
                                        "start": f"{recorded['witness']}\n"}, "the witness it fetched")
    world.git(clone, "update-ref", "refs/tessera/fetched/origin/adr", head)
    world.git(clone, "update-ref", "refs/tessera/fetched-cleared/origin", witness)
    world.write_config(clone, f"""\
schema = {SCHEMA_VERSION}

[project]
name = "again"

[horizon]
start = "{old}"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
""")
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code != 0, judged.out + judged.err
    found = {error["code"]: error["found"] for error in judged.json().get("errors", [])}
    assert found.get("E-CHECK-START") == f"{old[:12]}, which does not descend from the horizon {new[:12]}", judged.out
