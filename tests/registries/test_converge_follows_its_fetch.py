"""`tessr setup converge` run once after a landing made on the remote, with no `git fetch` before it: it converges the
default branch that its own fetch brings, so `converged: no action` is true of the remote as that fetch read it
(ADR-26.2.24.2, AC-318). Each landing is made by another clone. The second run is the judge: it finds nothing to do, and
moves no ref that the first one left behind."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.view import ok
from support.world import write_lf

CONFIG = ".tessera/registries.toml"
NOTHING = "converged: no action"
REGISTRIES = """\
schema = 15

[project]
name = "followed"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
SPECS = """
[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
NAMES = """
[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
"""
LEXICON = "| Name | Meaning |\n|---|---|\n| Keel | The lowest part of a ship. |\n"
SPEC = {"docs/specs/SPEC-1.md": "# SPEC-1 — Berth\n"}
LANDED = {
    "a registry": (SPECS, SPEC, {"specs"}),
    "a names file": (NAMES, {"docs/lexicon.md": LEXICON}, {"lexicon"}),
    "both": (SPECS + NAMES, {**SPEC, "docs/lexicon.md": LEXICON}, {"specs", "lexicon"}),
}
ALLOC = "refs/tessera/alloc/"


def converged(world) -> tuple[Path, Path]:
    """The remote, and a clone converged and set up before anything else lands."""
    remote = world.seeded_remote(REGISTRIES, {"docs/adr/DEC-1.md": "# DEC-1 — Harbour\n"})
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    clone = world.clone(remote, "mine")
    ok(world.tessr(clone, "setup", "converge"), "the first converge")
    again = ok(world.tessr(clone, "setup", "converge"), "again")
    assert NOTHING in again.out, again.out
    return remote, clone


def land(world, remote: Path, tables: str, files: dict[str, str]) -> None:
    host = world.clone(remote, "host")
    write_lf(host / CONFIG, (host / CONFIG).read_text("utf-8") + tables)
    for path, text in files.items():
        (host / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(host / path, text)
    world.commit_all(host, "landed on the host")
    world.git(host, "push", "-q", "origin", "main")


def ledgers(world, remote: Path) -> set[str]:
    return {ref.removeprefix(ALLOC) for ref in world.remote_refs(remote, ALLOC)}


@pytest.mark.parametrize("branch", ["main", "topic"])
@pytest.mark.parametrize("landing", LANDED)
def test_one_run_starts_the_ledger_of_what_landed_on_the_remote_and_the_next_finds_nothing(world, landing, branch):
    # refs: AC-318, ADR-26.2.24.2
    tables, files, keys = LANDED[landing]
    remote, clone = converged(world)
    if branch != "main":
        world.git(clone, "switch", "-q", "-c", branch)
    land(world, remote, tables, files)
    first = ok(world.tessr(clone, "setup", "converge"), "converge after the landing")
    assert NOTHING not in first.out and ledgers(world, remote) == {"adr", *keys}, first.out + first.err
    for key in keys:
        assert f"created ledger {key} {ALLOC}{key}" in first.out, first.out
    after = world.remote_refs(remote)
    second = ok(world.tessr(clone, "setup", "converge"), "converge again")
    assert NOTHING in second.out and world.remote_refs(remote) == after, second.out + second.err


@pytest.mark.parametrize("landing", LANDED)
def test_the_plan_names_the_ledger_that_the_run_starts_and_starts_none(world, landing):
    # refs: AC-318, ADR-26.2.24.2
    tables, files, keys = LANDED[landing]
    remote, clone = converged(world)
    land(world, remote, tables, files)
    before = world.remote_refs(remote)
    planned = world.tessr(clone, "setup", "converge", "--plan")
    said = planned.out + planned.err
    assert NOTHING not in said and all(f"{ALLOC}{key}" in said for key in keys), said
    assert world.remote_refs(remote) == before, "the plan wrote"


@pytest.mark.parametrize("change", ["a document more", "a document less", "a document renamed"])
def test_what_landed_in_a_declared_registry_leaves_the_second_run_nothing(world, change):
    # refs: AC-318, ADR-26.2.24.2
    remote, clone = converged(world)
    if change == "a document more":
        land(world, remote, "", {"docs/adr/DEC-2.md": "# DEC-2 — Quay\n"})
    else:
        host = world.clone(remote, "host")
        world.git(host, *(["rm", "-q"] if change == "a document less" else ["mv"]), "docs/adr/DEC-1.md",
                  *([] if change == "a document less" else ["docs/adr/DEC-1-harbour.md"]))
        world.git(host, "commit", "-q", "-m", change)
        world.git(host, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    refs = world.remote_refs(remote)
    second = ok(world.tessr(clone, "setup", "converge"), "converge again")
    assert NOTHING in second.out and world.remote_refs(remote) == refs, second.out


def test_a_landing_that_declares_nothing_leaves_nothing_to_do(world):
    # refs: AC-318, ADR-26.2.24.2
    remote, clone = converged(world)
    land(world, remote, "", {"README.md": "# A text\n"})
    before = world.remote_refs(remote)
    assert NOTHING in ok(world.tessr(clone, "setup", "converge"), "converge").out
    assert world.remote_refs(remote) == before
