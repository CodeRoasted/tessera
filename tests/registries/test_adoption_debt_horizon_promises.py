"""AC-391's horizon clause: with the horizon declared at commit 3, a file that became debt at commit 2 is debt since
commit 3, since no read of Tessera looks behind the horizon (AC-352)."""

from __future__ import annotations

import pytest

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "adoption"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\nThe first note.\n", "a.md": "See NOTE-9.\n"}
CONFIG = ".tessera/registries.toml"


def debt_behind_the_horizon(world) -> tuple[str, dict]:
    """The horizon, moved to a commit after the one that listed `a.md` as debt, and `status`'s item of that file."""
    clone = world.clone(world.seeded_remote(REGISTRIES, FILES), "horizon")
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / CONFIG, (clone / CONFIG).read_text("utf-8") + '\n[citations]\ndebt = ["a.md"]\n')
    world.commit_all(clone, "a.md is debt")
    write_lf(clone / "README.md", "# Adoption\n")
    horizon = world.commit_all(clone, "a commit after it").strip()
    world.git(clone, "push", "-q", "origin", "main")
    moved = world.tessr(clone, "setup", "horizon", horizon)
    assert moved.code == 0, moved.out + moved.err
    world.commit_all(clone, "move the horizon")
    world.git(clone, "push", "-q", "origin", "main")
    status = world.tessr(clone, "status", "--json")
    assert status.code == 0, status.out + status.err
    item, = status.json()["debt"]["by_file"]
    assert (item["path"], item["findings"], item["at_adoption"]) == ("a.md", 1, 1), item
    return horizon, item


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="status names the commit behind the horizon that first "
                   "listed the file, not the horizon: check.debt_adoptions reads the history to its root")
def test_a_file_that_became_debt_behind_the_horizon_is_debt_since_the_horizon(world):
    # refs: AC-391
    try:
        horizon, item = debt_behind_the_horizon(world)
    except AssertionError as failed:
        raise RuntimeError("the set-up failed: this is not the failure the mark expects") from failed
    assert item["adopted"] == horizon, f"the horizon is {horizon}: {item}"
