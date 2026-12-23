"""What convergence says and refuses at two edges (AC-282, AC-461): a Global registry taking a prefix another Ledger
records is refused at `global.prefix`, and a reinstall after a clear names the witness its counter comes from even when
that counter is 1. Every remote is a local bare repository."""

from __future__ import annotations

from support.view import ok
from support.world import write_lf

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[global]
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""
OLD = """
[registries.old]
prefix = "OLD"
title = "Old"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/old"
"""
NAMES = "# Names\n\n| Name |\n|---|\n"


def push(world, repo, message: str) -> None:
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "main")


def test_ac282_the_global_registry_taking_a_withdrawn_registrys_prefix_is_refused_at_global_prefix(world):
    # refs: AC-282
    remote = world.seeded_remote(REGISTRIES + OLD, {"docs/names.md": NAMES, "docs/old/OLD-1.md": "# OLD-1 — Old\n"})
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "retire", "OLD-1", "--force", "--now"), "retire OLD-1")
    (clone / "docs/old/OLD-1.md").unlink()
    world.write_config(clone, REGISTRIES)
    push(world, clone, "withdraw old")
    ok(world.tessr(clone, "setup", "converge"), "the withdrawal converges")
    before = world.remote_refs(remote)
    world.write_config(clone, REGISTRIES.replace('prefix = "WORD"', 'prefix = "OLD"'))
    world.git(clone, "add", ".tessera/registries.toml")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert staged.code == 1 and ("E-CONVERGE-PREFIX", "global.prefix") in [
        (error["code"], error["location"]) for error in staged.json()["errors"]], staged.out
    push(world, clone, "the global registry takes OLD")
    refused = world.tessr(clone, "setup", "converge", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"]) == (1, "E-CONVERGE-PREFIX", "global.prefix"), refused.out
    assert world.remote_refs(remote) == before, "a refused convergence wrote a ref"


def test_ac461_a_reinstall_names_the_witness_its_counter_of_one_comes_from(world):
    # refs: AC-461
    config = REGISTRIES[:REGISTRIES.index("[global]")] + REGISTRIES[REGISTRIES.index("[registries.adr]"):]
    remote = world.seeded_remote(config, {"docs/readme.md": "# Acme\n"})
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    minted = ok(world.tessr(clone, "mint", "adr", "One", "--json"), "mint DOC-1, never committed").json()
    (clone / minted["path"]).unlink()
    installed = (clone / ".tessera/registries.toml").read_text("utf-8")
    for step in ("the run that removes the files", "the run that deletes the ledgers"):
        plan = ok(world.tessr(clone, "setup", "clear", "--plan", "--json"), step).json()
        ok(world.tessr(clone, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), step)
        if world.git(clone, "status", "--porcelain"):
            push(world, clone, step)
    (clone / ".tessera").mkdir(exist_ok=True)
    write_lf(clone / ".tessera/registries.toml", installed)
    push(world, clone, "reinstall")
    converged = ok(world.tessr(clone, "setup", "converge"), "the reinstall converges").out
    assert "created ledger adr refs/tessera/alloc/adr, counter 1 from refs/tessera/cleared" in converged.splitlines(), \
        converged
    assert ok(world.tessr(clone, "mint", "adr", "Two", "--json"), "mint").json()["id"] == "DOC-2"
