"""What a red button must not do while it runs: lose a write that lands between its own read of the refs and its push,
or let git repack the clone during a plan."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from support.world import run_bounded, write_lf
from tessr.engine.service import Service
from tessr.foundation.gitio import Completed
from tessr.recovery import purge as purging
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
PLAN = """
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""
ADR = "refs/tessera/alloc/adr"
PLN = "refs/tessera/alloc/plan"
FLOOR = "refs/tessera/floor/PLN"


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


def withdrawn(world) -> tuple[Path, Path]:
    """A remote whose registry `plan` granted `PLN-1`, retired since, and is no longer declared; and the clone that did
    it, its engine stopped."""
    remote, a, _ = two_clones(world, CONFIG + PLAN)
    first = minted(world, a, "plan", "First")
    ok(world.tessr(a, "retire", "--now", first, "--force", "--json"))
    world.write_config(a, CONFIG)
    world.commit_all(a, "withdraw plan")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    ok(world.tessr(a, "setup", "converge"))
    ok(world.tessr(a, "system", "engine", "stop"))
    return remote, a


def test_a_ledger_that_moves_after_the_purges_last_read_and_before_its_push_is_not_deleted(world):
    # refs: AC-130
    remote, a = withdrawn(world)
    head = world.remote_refs(remote)[PLN]
    tree = world.git(remote, "rev-parse", f"{head}^{{tree}}")
    later = run_bounded(["git", "commit-tree", tree, "-p", head, "-m", "a later write"], cwd=remote, env=world.env,
                        check=True, capture_output=True).stdout.decode().strip()
    service = Service(a)

    class Overtaken(purging.Purge):
        def push(self, plan, floors):
            world.git(remote, "update-ref", PLN, later, head)
            return super().push(plan, floors)

    service.purger = lambda state: Overtaken(service.git, service.runtime, state)
    digest = service.purge({"registry": "plan"}, True)["digest"]
    with pytest.raises(Exception) as raised:
        service.purge({"registry": "plan", "confirm": "plan", "digest": digest}, False)
    assert raised.value.diagnostics[0].code == "E-PURGE-MOVED", raised.value
    refs = world.remote_refs(remote)
    assert refs[PLN] == later and FLOOR not in refs, refs


def test_a_purge_whose_push_reports_success_and_changed_no_ref_is_refused(world):
    # refs: AC-130
    remote, a = withdrawn(world)
    before = world.remote_refs(remote)

    class Unmoved(purging.Purge):
        def push(self, plan, floors):
            return Completed(0, b"Done\n", b"")

    service = Service(a)
    service.purger = lambda state: Unmoved(service.git, service.runtime, state)
    digest = service.purge({"registry": "plan"}, True)["digest"]
    with pytest.raises(Exception) as raised:
        service.purge({"registry": "plan", "confirm": "plan", "digest": digest}, False)
    assert raised.value.diagnostics[0].code == "E-ALLOC-REMOTE", raised.value
    assert world.remote_refs(remote) == before


@pytest.mark.skipif(os.name == "nt", reason="the update hook is a shell script")
def test_a_purge_whose_floor_the_remote_refuses_deletes_no_ledger(world):
    # refs: AC-130
    """The remote refuses the floor's ref alone, so a push that is not one transaction would delete the ledger and
    leave no record of the numbers it granted."""
    remote, a = withdrawn(world)
    hook = remote / "hooks/update"
    write_lf(hook, '#!/bin/sh\ncase "$1" in refs/tessera/floor/*) exit 1;; esac\nexit 0\n')
    hook.chmod(0o755)
    before = world.remote_refs(remote)
    digest = ok(world.tessr(a, "ledger", "purge", "plan", "--plan", "--json")).json()["digest"]
    refused = world.tessr(a, "ledger", "purge", "plan", "--confirm", "plan", "--digest", digest, "--json")
    assert refused.code != 0 and world.remote_refs(remote) == before, (refused.out, before)
    assert "nothing landed" in refused.error()["message"], refused.out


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


@pytest.mark.parametrize("button", ["reset", "purge"])
def test_a_red_buttons_plan_lets_git_repack_nothing(world, button):
    # refs: AC-104, AC-130
    _, a, b = two_clones(world, CONFIG + PLAN)
    ok(world.tessr(b, "setup", "converge"))
    first = minted(world, b, "plan", "First")
    minted(world, b, "adr", "First")
    if button == "purge":
        ok(world.tessr(b, "retire", "--now", first, "--force", "--json"))
        world.write_config(b, CONFIG)
        world.commit_all(b, "withdraw plan")
        world.git(b, "push", "-q", "origin", "HEAD:main")
        world.git(a, "pull", "-q", "--ff-only", "origin", "main")
    ok(world.tessr(a, "status"))
    repack_due(world, a)
    packs = sorted(path.name for path in (a / ".git/objects/pack").iterdir())
    ok(world.tessr(a, "ledger", button, "plan" if button == "purge" else "adr", "--plan"))
    assert sorted(path.name for path in (a / ".git/objects/pack").iterdir()) == packs, "git repacked during the plan"
    assert not (a / ".git/packed-refs").exists() or "refs/tessera/" not in (a / ".git/packed-refs").read_text("utf-8")
