"""The findings `tessr fix` offers rewrites for, read as AC-368 leaves them: `tessr check --json` lists the findings,
and `tessr fix --plan --json`'s `fix_plan.rewrites` the rewrites each offers, keyed by location and code; fix's own
answer holds no finding (ADR-26.2.5)."""

from __future__ import annotations

from pathlib import Path


def offered(world, repo: Path, field: str = "errors") -> list[dict]:
    """The working tree's findings under `field` of `tessr check --json` (`errors`, or `unfinished`), in its order, each
    with the `rewrites` `fix_plan.rewrites` lists for its location and code, `[]` when it lists none; every item of
    `fix_plan.rewrites` names one finding of `check`'s, `errors` or `unfinished`."""
    judged = world.tessr(repo, "check", "--json").json()
    plan = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    listed = {(item["location"], item["code"]): item["rewrites"] for item in plan["rewrites"]}
    assert len(listed) == len(plan["rewrites"]), f"two items of fix_plan.rewrites name one finding: {plan['rewrites']}"
    known = {(error["location"], error["code"]) for key in ("errors", "unfinished") for error in judged.get(key, [])}
    assert set(listed) <= known, f"fix_plan.rewrites names a finding check does not list: {set(listed) - known}"
    return [{**error, "rewrites": listed.get((error["location"], error["code"]), [])}
            for error in judged.get(field, [])]
