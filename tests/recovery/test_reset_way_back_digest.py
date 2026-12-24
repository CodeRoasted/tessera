"""The way back that a purge's plan and a clear's plan print is outside their digest (AC-draft-ec0212-1): the digest is
that of the plan without it, so that a reworded line changes no digest a person confirms."""

from __future__ import annotations

import pytest

from support.installed import CONFIGURATION, edit, land, ok
from support.landed import HEAD, landed_repo
from tessr.recovery.reset import digest_of

TABLE = '\n[registries.{0}]\nprefix = "{1}"\ntitle = "{0}"\ncounter_start = 1\n\n[registries.{0}.storage]\n' \
        'kind = "directory"\npath = "docs/{0}"\n'
ADR, JOB = TABLE.format("adr", "DEC"), TABLE.format("job", "JOB")
ADDED = {"engine_version", "coordinate", "configuration"}
"""What the service adds to every answer after the plan is made."""


@pytest.mark.parametrize(("button", "outside"), [
    pytest.param(("setup", "clear"), {"digest", "returns", "waiting", "until"}, id="clear"),
    pytest.param(("ledger", "purge", "adr"), {"digest", "undo"}, id="purge")])
def test_the_way_back_is_outside_the_plans_digest(world, button, outside):
    # refs: AC-draft-ec0212-1, ADR-34.2.6
    repo = landed_repo(world, HEAD + ADR + JOB, {"README.md": "# It\n"})
    ok(world, repo, "mint", "adr", "One")
    land(world, repo, "One")
    if button[0] == "setup":
        first = ok(world, repo, *button, "--plan", "--json").json()
        ok(world, repo, *button, "--confirm", first["project"], "--digest", first["digest"])
    else:
        edit(repo / CONFIGURATION, ADR, "")
    land(world, repo, "adr is no longer declared")
    plan = ok(world, repo, *button, "--plan", "--json").json()
    assert plan.get("undo") or plan.get("returns"), plan
    body = {key: value for key, value in plan.items() if key not in outside | ADDED}
    assert digest_of(body) == plan["digest"], sorted(plan)
