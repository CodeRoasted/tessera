"""ADR-13.2 and ADR-5.2: a reset in a clone where a replace ref over the tip of the default branch hides from plain git what it
declares: it judges by what the tip holds, and releases nothing that is live. Every remote is a local bare repository."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.ledgerlanded import CONFIG, REGISTRIES, configured, intact, write_lf
from support.recovery import diff_state, git_state
from support.view import ok

TABLE = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
RESET = ("ledger", "reset", "adr", "--plan", "--json")


def table_hidden(repo: Path) -> None:
    write_lf(repo / CONFIG, configured(repo, TABLE, "")[CONFIG])


def configuration_hidden(repo: Path) -> None:
    (repo / CONFIG).unlink()


def documents_hidden(repo: Path) -> None:
    for path in (repo / "docs/adr").glob("*.md"):
        path.unlink()


HIDES = [table_hidden, configuration_hidden, documents_hidden]


def replaced_tip(world, repo: Path, hide) -> None:
    """The tip of `main` reads as a commit on the same parent whose tree is the tip's after `hide`."""
    tip = world.git(repo, "rev-parse", "origin/main")
    hide(repo)
    world.git(repo, "add", "-A")
    tree = world.git(repo, "write-tree")
    world.git(repo, "reset", "-q", "--hard", tip)
    assert tree != world.git(repo, "rev-parse", f"{tip}^{{tree}}"), "the premise: something is hidden"
    world.git(repo, "replace", tip, world.git(repo, "commit-tree", tree, "-p", f"{tip}^", "-m", "hides"))
    assert world.git(repo, "rev-parse", "origin/main^{tree}") == tree, "the premise: plain git reads it"


@pytest.mark.parametrize("hide", HIDES, ids=lambda hide: hide.__name__)
def test_a_reset_plans_what_it_planned_before_the_tip_was_replaced(world, hide):
    # refs: ADR-5.2, ADR-13.2
    remote, a = intact(world)
    plain = ok(world.tessr(a, *RESET), "reset")
    replaced_tip(world, a, hide)
    ok(world.tessr(a, "system", "engine", "stop"), "a cold engine: a warm one keeps what it read of the tip")
    held = git_state(world, a, remote)
    after = world.tessr(a, *RESET)
    assert (after.code, after.out, after.err) == (plain.code, plain.out, plain.err)
    changed = [line for line in diff_state(held, git_state(world, a, remote)) if not line.startswith("runtime: ")]
    assert not changed, f"a plan wrote: {changed}"
