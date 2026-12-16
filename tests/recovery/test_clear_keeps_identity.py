"""The repository's fingerprint (ADR-30.2.1) names the repository, not its numbering: `tessr ledger reset`, `tessr
ledger purge` and both runs of `tessr setup clear` keep `refs/tessera/identity` where it lives, on the remote or, in
Local mode, in the clone."""

from __future__ import annotations

from support.recovery import cleared
from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

IDENTITY = "refs/tessera/identity"
CLEARED = "refs/tessera/cleared"
HEAD = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "kept"\n'
REGISTRY = """
[registries.{key}]
prefix = "{prefix}"
title = "{key}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""
DECISIONS, NOTES = REGISTRY.format(key="decisions", prefix="DEC"), REGISTRY.format(key="notes", prefix="NOTE")


def remote_world(world):
    """A remote whose `main` declares `decisions` and `notes`, a clone that converged and minted one of each, pushed,
    and the fingerprint it made."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + DECISIONS + NOTES)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    for key in ("decisions", "notes"):
        ok(world.tessr(clone, "mint", key, "One"), f"mint {key}")
    world.commit_all(clone, "a decision and a note")
    world.git(clone, "push", "-q", "origin", "main")
    made = ok(world.tessr(clone, "system", "identity"), "system identity").out.strip()
    assert world.remote_refs(remote, IDENTITY) == {IDENTITY: made}
    return remote, clone, made


def test_ac568_a_reset_and_a_purge_keep_the_fingerprint(world):
    remote, clone, made = remote_world(world)
    reset = ok(world.tessr(clone, "ledger", "reset", "decisions", "--floor", "5", "--plan", "--json"), "plan").json()
    ok(world.tessr(clone, "ledger", "reset", "decisions", "--floor", "5", "--confirm", "decisions", "--digest",
                   reset["digest"]), "reset")
    assert world.remote_refs(remote, IDENTITY) == {IDENTITY: made}, "the reset moved the fingerprint"
    world.write_config(clone, HEAD + NOTES)
    world.commit_all(clone, "withdraw decisions")
    world.git(clone, "push", "-q", "origin", "main")
    plan = ok(world.tessr(clone, "ledger", "purge", "decisions", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(clone, "ledger", "purge", "decisions", "--confirm", "decisions", "--digest", plan["digest"]), "purge")
    assert "refs/tessera/alloc/decisions" not in world.remote_refs(remote), "the purge deleted no Ledger"
    assert world.remote_refs(remote, IDENTITY) == {IDENTITY: made}, "the purge moved the fingerprint"
    assert ok(world.tessr(clone, "system", "identity"), "identity after both").out.strip() == made


def test_ac568_the_clear_of_every_ledger_keeps_the_fingerprint_on_the_remote(world):
    remote, clone, made = remote_world(world)
    cleared(world, clone, remote)
    assert world.remote_refs(remote) == {IDENTITY: made, CLEARED: world.remote_refs(remote)[CLEARED]}, \
        world.remote_refs(remote)


def test_adr30_2_1_the_clear_keeps_the_fingerprint_in_a_local_mode_clone(world):
    repo = world.repo("local")
    (repo / "docs/decisions").mkdir(parents=True)
    write_lf(repo / "docs/decisions/DEC-1.md", "# DEC-1 — One\n")
    world.write_config(repo, HEAD + DECISIONS, "")
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    made = ok(world.tessr(repo, "system", "identity"), "system identity").out.strip()
    assert world.git(repo, "rev-parse", IDENTITY) == made
    plan, _ = cleared(world, repo, None)
    assert IDENTITY not in [item["ref"] for item in plan["refs"]], plan["refs"]
    refs = world.remote_refs(repo)
    assert refs == {IDENTITY: made, CLEARED: refs[CLEARED]}, refs
