"""A mint retry budget larger than any wait (ADR-3.2): a value the engine cannot wait is no
number of seconds it can keep, so it is refused before an engine starts, never cut to a smaller one in silence. The
clone serves its next command once the variable is unset."""

from __future__ import annotations

import sys

from support.landed import engine_ended_by_its_pid, landed_repo, ran
from support.world import run_bounded


def test_a_huge_mint_retry_budget_never_breaks_the_commands_after_it(world):
    # refs: ADR-3.2, AC-183
    repo = landed_repo(world)
    ran(world.tessr(repo, "system", "engine", "stop"))

    def status(**env: str):
        return run_bounded([sys.executable, "-m", "tessr", "status"], cwd=repo, env={**world.env, **env},
                           capture_output=True)

    with engine_ended_by_its_pid(repo):
        given = status(TESSR_MINT_RETRY_SECONDS="9999999999")
        after = status()
    assert after.returncode == 0, f"the variable unset, tessr status exits {after.returncode}:\n{after.stderr.decode()}"
    assert given.returncode == 1 and b"error[E-CONFIG-ENV]" in given.stderr, given.stderr.decode()
