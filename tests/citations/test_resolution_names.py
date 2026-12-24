"""How a read of a name ends: a chain of successors that closes on itself, which only a Ledger written by hand holds,
and a name declared on a branch this one has not merged."""

from __future__ import annotations

from types import SimpleNamespace

from support.names import GLOBAL_REGISTRIES, NAMES, NAMES_HEADER, NAMES_REGISTRIES
from support.world import local_repo_with
from tessr.citations.resolution import superseded_by
from tessr.registries.entries import RETIRED


def test_two_names_that_succeed_each_other_end_the_chain_at_the_first_one_met_again():
    names = SimpleNamespace(prefix="NAME", key="names")
    rows = {number: SimpleNamespace(names=[SimpleNamespace(name=f"Name {number}")]) for number in (1, 2)}
    judgement = SimpleNamespace(entries={1: RETIRED, 2: RETIRED}, row_of=rows.get)
    reads: list[int] = []

    def successors(_registry) -> dict[int, str]:
        reads.append(1)
        assert len(reads) < 10, "the chain is followed for ever"
        return {1: "NAME-2", 2: "NAME-1"}

    hops = superseded_by(SimpleNamespace(registries={}, names=names), None, None, None, successors, names, 1,
                         lambda: judgement)
    assert [hop["title"] for hop in hops] == ["Name 2", "Name 1"], hops


def test_a_name_the_default_branch_declares_is_read_on_a_branch_behind_with_the_merge_that_brings_it(world):
    repo = local_repo_with(world, {NAMES: NAMES_HEADER}, NAMES_REGISTRIES + GLOBAL_REGISTRIES)
    world.git(repo, "branch", "behind")
    minted = world.tessr(repo, "mint", "global", "Gateway", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "a name")
    world.git(repo, "switch", "-q", "behind")
    refused = world.tessr(repo, "resolve", minted.json()["id"], "--json")
    assert (refused.code, refused.error()["code"], refused.error()["next"]) == (
        1, "E-RESOLVE-PENDING", "git merge main"), refused.out
