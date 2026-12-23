"""A link to a directory lands while the Judged tree tracks a file below it, and no longer (ADR-8.2): the commit that
deletes the last one is refused, by the full check and by `--changed`, which the commit hook runs."""

from __future__ import annotations

import pytest

from support.landed import findings, land, landed_repo, ran

CITING = "notes.md"


@pytest.mark.parametrize("scope", [pytest.param((), id="full"), pytest.param(("--changed",), id="changed")])
def test_a_link_to_a_directory_dies_with_its_last_tracked_file(world, scope):
    # refs: ADR-8.2
    repo = landed_repo(world)
    land(world, repo, {CITING: "[the plans](plans)\n", "plans/deep/one.txt": "1\n", "plans/two.txt": "2\n"})
    world.git(repo, "rm", "-q", "plans/two.txt")
    ran(world.tessr(repo, "check", "--tree", "staged", *scope))
    world.git(repo, "rm", "-q", "plans/deep/one.txt")
    (repo / "plans").mkdir(exist_ok=True)
    judged = world.tessr(repo, "check", "--tree", "staged", *scope, "--json")
    assert findings(judged) == [("E-LINK-TARGET", f"{CITING}:1:1")], judged.out
