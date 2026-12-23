"""A record that a clone made in Local mode is deleted only once the remote is seen to hold it (ADR-13.2, *Publishing the
floors and the witness that Local mode wrote*): a floor ref of the remote that holds no floor holds nothing of it."""
from __future__ import annotations

import re

from registries.test_ledger_landed import CONFIG, REGISTRIES, land, mint, write_lf
from registries.test_ledger_published_once import CLEARED, FLOOR, ended, given_a_remote, local
from support.question import answered
from support.view import ok


def test_a_floor_made_in_local_mode_outlives_a_floor_of_the_remote_that_does_not_read(world):
    # refs: AC-draft-32b49e-1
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
    # refs: AC-draft-32b49e-1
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


def test_a_witness_that_the_horizon_freed_stands_for_no_floor(world):
    # refs: AC-draft-32b49e-1
    """The remote's witness records 3, and the Horizon frees those numbers. In Local mode DOC-1 and DOC-2 are then given and
    purged: that floor is in force, and the witness is not."""
    remote = world.seeded_remote(REGISTRIES)
    a = world.clone(remote, "a")
    assert mint(world, a, "One", "Two", "Three") == ["DOC-1", "DOC-2", "DOC-3"]
    for path in (a / "docs/adr").glob("*.md"):
        path.unlink()
    said = ""
    for _ in range(2):
        plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "clear plan").json()
        said = ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear").out
        if world.git(a, "status", "--porcelain"):
            land(world, a, "Clear Tessera")
    world.write_config(a, REGISTRIES)
    land(world, a, "Tessera again")
    ok(world.tessr(a, *re.search(r"tessr (setup horizon [0-9a-f]{40})", said)[1].split()), "the horizon")
    land(world, a, "the numbers start again")
    shared = (a / CONFIG).read_text("utf-8")
    alone = shared.replace('remote = "origin"', 'remote = ""').replace("[project]\n", '[project]\ndefault_branch = "main"\n', 1)
    write_lf(a / CONFIG, alone)
    world.commit_all(a, "Local mode")
    ok(answered(world, a, "setup", "converge"), "the first local ledgers")
    assert mint(world, a, "Four", "Five") == ["DOC-1", "DOC-2"], "the premise: the Horizon freed them"
    for path in (a / "docs/adr").glob("*.md"):
        path.unlink()
    write_lf(a / CONFIG, alone[:alone.index("[registries.adr]")] + alone[alone.index("[registries.notes]"):])
    world.commit_all(a, "adr is removed")
    plan = ok(world.tessr(a, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    write_lf(a / CONFIG, shared)
    land(world, a, "the remote again")
    ok(answered(world, a, "setup", "converge"), "the publication, and the word")
    assert FLOOR in world.remote_refs(remote), "the floor at 2 is published, or it is lost"
    assert mint(world, a, "Six") == ["DOC-3"]


def test_a_witness_whose_commit_this_clone_lacks_stops_no_publication(world):
    # refs: AC-draft-32b49e-1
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
