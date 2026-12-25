"""Refs under refs/tessera/alloc/* that are not the ledger of a declared registry: a stray
ref is judged only where it matters, and never fails the other registries."""

from __future__ import annotations

import re

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf


def plant_stray(world, remote, ref: str) -> str:
    """Point `ref` on the remote at a commit that is not a Tessera ledger commit."""
    scratch = world.repo("scratch")
    write_lf(scratch / "README.md", "an unrelated commit\n")
    world.commit_all(scratch, "unrelated")
    world.git(scratch, "push", "-q", str(remote), f"HEAD:{ref}")
    return world.git(scratch, "rev-parse", "HEAD")


@pytest.mark.parametrize("ref", ["refs/tessera/alloc/stray", "refs/tessera/alloc/nested/stray"])
def test_undeclared_non_ledger_ref_fails_no_registry(world, ref):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    stray = plant_stray(world, remote, ref)
    minted = world.tessr(clone, "mint", "dec", "First", "--json")
    assert minted.code == 0, f"a stray undeclared ref must not refuse another registry's mint: {minted.out}"
    assert minted.json()["id"] == "DEC-1"
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    status = world.tessr(clone, "status", "--json")
    assert status.code == 0, status.out
    undeclared = status.json()["undeclared"]
    key = ref.removeprefix("refs/tessera/alloc/")
    assert undeclared == [{"registry": key, "ref": ref, "ledger": stray, "counter": None, "is_ledger": False,
                          "status": None, "prefixes": [], "next": None}], undeclared
    assert world.remote_refs(remote)[ref] == stray, "a stray ref is never touched"


def test_declared_non_ledger_ref_refuses_only_its_registry(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    ref = "refs/tessera/alloc/wip"
    stray = plant_stray(world, remote, ref)
    minted = world.tessr(clone, "mint", "dec", "First", "--json")
    assert minted.code == 0, f"a stray ref on wip must not refuse a mint on dec: {minted.out}"
    refused = world.tessr(clone, "mint", "wip", "Item", "--json")
    assert refused.code == 1, refused.out
    error = refused.error()
    assert error["location"] == ref, f"the refusal must name the stray ref, found location {error['location']}"
    assert stray in error["found"], error
    assert error["code"] == "E-ALLOC-REGRESSION", error
    assert world.remote_refs(remote)[ref] == stray, "a refused mint never rewrites the stray ref"
    human = world.tessr(clone, "mint", "wip", "Item")
    assert f"error[E-ALLOC-REGRESSION]: {ref}: " in human.err, human.err


def test_undeclared_ledger_past_initial_value_still_refused(world):
    # refs: AC-129, ADR-1.2
    """The stray-ref tolerance does not weaken the rule: a Registry declared, given a number, then dropped is refused."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "mint", "wip", "Item").code == 0
    world.write_config(clone, re.sub(r"(?ms)^\[registries\.wip\].*?(?=^\[registries\.acceptance\])", "", EXAMPLE_REGISTRIES))
    world.git(clone, "add", ".tessera")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "wip is no longer declared")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    for repo in (clone, world.clone(remote, "other")):
        result = world.tessr(repo, "setup", "converge", "--json")
        assert result.code == 1, result.out
        assert result.error()["code"] == "E-CONVERGE-REMOVED"
        assert result.error()["location"] == "refs/tessera/alloc/wip"
