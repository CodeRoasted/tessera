"""A run of `check --changed` that could not judge everything never passes (ADR-8.2, AC-74): the staged file cites
nothing, `HEAD` holds the same defect, and the full check's errors and exit code stand."""

from __future__ import annotations

import pytest

from support.caused import (CONFIGURATION, OTHER, REGISTRIES, assert_refused_alike, committed, configure, judged,
                            landed, placed, staged)
from support.check import offline
from support.world import write_lf

EDIT = {OTHER: "Nothing cited.\n"}


def test_ac74_an_absent_ledger_whose_remote_cannot_be_reached_exits_2(world):
    remote = world.seeded_remote(REGISTRIES, {"docs/adr/REC-1.md": "# REC-1 — One\n\nFirst.\n"})
    minter = world.clone(remote, "minter")
    assert world.tessr(minter, "setup", "converge").code == 0
    clone = world.clone(remote, "unfetched")
    assert world.git(clone, "for-each-ref", "refs/tessera/") == "", "the clone fetched no Ledger"
    staged(world, clone, EDIT)
    with offline(world, clone):
        errors = assert_refused_alike(world, clone, [("E-CHECK-LEDGER", "refs/tessera/alloc/adr")], code=2)
    assert len(errors) == 1, errors


def test_ac74_an_entry_whose_state_the_grafts_hide_exits_2(world):
    remote = world.seeded_remote()
    clone = world.clone(remote, "grafted")
    assert world.tessr(clone, "setup", "converge").code == 0
    for title in ("One", "Two", "Three"):
        assert world.tessr(clone, "mint", "dec", title).code == 0
    (clone / "docs/dec/DEC-3.md").unlink()
    world.commit_all(clone, "DEC-1 and DEC-2")
    world.git(clone, "push", "-q", "origin", "main")
    graft = clone / ".git/info/grafts"
    graft.parent.mkdir(exist_ok=True)
    write_lf(graft, world.git(clone, "rev-parse", "HEAD") + "\n")
    staged(world, clone, EDIT)
    assert_refused_alike(world, clone, [("E-RESOLVE-SHALLOW", "docs/dec/DEC-3.md")], code=2)


REFUSED = {
    "syntax": ("schema = 15\n[project\n", "E-CONFIG-SYNTAX"),
    "a-split-change": (REGISTRIES.replace('path = "docs/adr"', 'path = "docs/adrs"').replace(
        "[registries.adr]", '[citations]\nexclude = ["old/**"]\n\n[registries.adr]'), "E-CHECK-RELOCATE"),
}


@pytest.mark.parametrize("refused", REFUSED)
def test_ac74_a_configuration_head_holds_refused_refuses_the_next_commit(world, refused):
    """A branch whose `HEAD` holds a configuration that C1 refuses: no arm past it runs, and nothing is old."""
    text, code = REFUSED[refused]
    repo = landed(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    if refused == "syntax":
        write_lf(repo / CONFIGURATION, text)
    else:
        configure(world, repo, text)
    committed(world, repo, {}, "a refused configuration")
    at_head = judged(world, repo)[1]
    assert placed(at_head) == [(code, CONFIGURATION)], at_head
    staged(world, repo, EDIT)
    assert_refused_alike(world, repo, [(code, CONFIGURATION)])
