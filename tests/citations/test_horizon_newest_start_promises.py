"""AC-354, ADR-6.2: where the default branch declares no configuration, the start that the clone's Ledger heads record judges
an installation, whatever an earlier build's clear recorded as its own."""

from __future__ import annotations

from support.recovery import raw_commit
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION


def test_a_reinstall_at_an_older_start_than_a_ledger_records_is_refused_beside_an_old_clears_witness(world):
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
    head = raw_commit(world, clone, {"start": f"{new}\n"}, "a Ledger head this clone fetched")
    witness = raw_commit(world, clone, {"cleared": f"refs/tessera/alloc/adr\t{head}\n", "start": f"{old}\n"},
                         "the witness it fetched")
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
