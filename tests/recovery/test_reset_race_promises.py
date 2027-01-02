"""What a reset must not do while it runs: lose a write that lands between its own read of the refs and its push,
or let git repack the clone during a plan."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from support.world import run_bounded
from tessr.engine.service import Service
from tessr.recovery import reset as resetting

CONFIG = """\
schema = 15

[project]
name = "race"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
ADR = "refs/tessera/alloc/adr"


def ok(result):
    assert result.code == 0, f"exit {result.code}\n{result.out}{result.err}"
    return result


def minted(world, clone: Path, registry: str, title: str) -> str:
    return ok(world.tessr(clone, "mint", registry, title, "--json")).json()["id"]


def two_clones(world, config: str) -> tuple[Path, Path, Path]:
    remote = world.seeded_remote(config, {})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"))
    return remote, a, world.clone(remote, "b")


def test_a_mint_that_lands_after_the_resets_last_read_and_before_its_push_is_kept(world):
    # refs: AC-105
    remote, a, b = two_clones(world, CONFIG)
    minted(world, a, "adr", "First")
    ok(world.tessr(a, "system", "engine", "stop"))
    service = Service(a)

    class Overtaken(resetting.Reset):
        def push(self, commit, old, alloc, created):
            assert minted(world, b, "adr", "Overtaking") == "ADR-2"
            return super().push(commit, old, alloc, created)

    service.resetter = lambda state: Overtaken(service.git, service.runtime, state, service.index,
                                               lambda: service._view(state))
    body = {"registry": "adr", "floor": 50}
    digest = service.reset(body, True)["digest"]
    with pytest.raises(Exception) as raised:
        service.reset({**body, "confirm": "adr", "digest": digest}, False)
    assert raised.value.diagnostics[0].code == "E-RESET-MOVED", raised.value
    refs = world.remote_refs(remote)
    assert world.git(remote, "log", "-1", "--format=%s", ADR) == "Mint ADR-2", refs
    assert [name for name in refs if name.startswith("refs/tessera/reset/")] == [], refs


def repack_due(world, clone: Path) -> None:
    """The clone as git's automatic maintenance repacks it at the next fetch, in the foreground: `gc.auto` 1 counts the
    loose objects of `objects/17` alone, so two blobs are written there."""
    world.git(clone, "config", "gc.auto", "1")
    world.git(clone, "config", "gc.autoDetach", "false")
    wanted, number = 2, 0
    while wanted:
        number += 1
        data = f"loose {number}\n".encode()
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().startswith("17"):
            run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=clone, env=world.env, check=True, input=data,
                        capture_output=True)
            wanted -= 1


def test_a_resets_plan_lets_git_repack_nothing(world):
    # refs: AC-104
    _, a, b = two_clones(world, CONFIG)
    ok(world.tessr(b, "setup", "converge"))
    minted(world, b, "adr", "First")
    ok(world.tessr(a, "status"))
    repack_due(world, a)
    packs = sorted(path.name for path in (a / ".git/objects/pack").iterdir())
    ok(world.tessr(a, "ledger", "reset", "adr", "--plan"))
    assert sorted(path.name for path in (a / ".git/objects/pack").iterdir()) == packs, "git repacked during the plan"
    assert not (a / ".git/packed-refs").exists() or "refs/tessera/" not in (a / ".git/packed-refs").read_text("utf-8")
