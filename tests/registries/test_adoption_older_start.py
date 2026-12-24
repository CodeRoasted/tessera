"""A plan of `tessr adopt` under a configuration whose horizon is older than the one a clear recorded."""

from __future__ import annotations

import pytest

from support.cleared import reinstalled_at_an_older_start
from support.premises import premises


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="the plan simulates the first grant without the start of "
                   "the clear's witness, so it exits 0 and its next: names a command that refuses E-CONVERGE-START")
def test_the_plan_of_an_adoption_refuses_the_older_start_its_apply_refuses(world):
    """A plan refuses what its command refuses (ADR-26.2.24.3). The cause is `Service._simulated_first`
    (src/tessr/engine/service.py:7216), which computes a missing Ledger's first commit and never reads the witness, as
    `converge.plan` does (src/tessr/registries/converge.py:870)."""
    with premises():
        repo, _, _ = reinstalled_at_an_older_start(world)
        applied = world.tessr(repo, "adopt", "docs/dec", "--json")
        assert (applied.code, applied.error()["code"]) == (1, "E-CONVERGE-START"), applied.out + applied.err
    planned = world.tessr(repo, "adopt", "docs/dec", "--plan", "--json")
    assert planned.code == 1 and planned.error()["code"] == "E-CONVERGE-START", planned.out + planned.err
