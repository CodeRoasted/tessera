"""`tessr sync --plan` on a tree whose prefix change has not landed (ADR-2.2): the plan lists every Citation `tessr sync`
then rewrites."""

from __future__ import annotations

import pytest

from support.landed import config, landed_repo, ran
from support.world import write_lf


@pytest.mark.parametrize("draft", [pytest.param(False, id="no draft"), pytest.param(True, id="a draft beside it")])
def test_the_plan_lists_every_citation_the_sync_rewrites(world, draft):
    # refs: ADR-2.2
    repo = landed_repo(world, files={"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n",
                                     "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nSee DEC-1.\n"})
    world.git(repo, "checkout", "-q", "-b", "prefix")
    if draft:
        ran(world.tessr(repo, "mint", "dec", "Three", "--provisional"))
    write_lf(config(repo), config(repo).read_text("utf-8").replace('prefix = "DEC"', 'prefix = "CHOICE"'))
    world.commit_all(repo, "the prefix changes")
    planned = ran(world.tessr(repo, "sync", "--plan")).out
    ran(world.tessr(repo, "sync"))
    rewritten = [line for line in world.git(repo, "diff", "--unified=0", "--", "docs/dec/DEC-2.md").splitlines()
                 if line.startswith("+See")]
    assert rewritten == ["+See CHOICE-1."], "the sync rewrote no Citation, so this test proves nothing of its plan"
    assert "docs/dec/DEC-2.md:3:5" in planned, f"the plan is silent on a Citation the sync rewrote:\n{planned}"
