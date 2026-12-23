"""A Citation written with this repository's own scope is a local one (ADR-33.2): each rewriter changes its Address
and leaves the scope as written (ADR-7.2)."""

from __future__ import annotations

import pytest

from support.landed import DEC, FILES, HEAD, ONE, config, land, landed_repo, ran
from support.world import write_lf

CITING = "notes.md"
SCOPE = "here"


@pytest.mark.parametrize("rewrite", [pytest.param(("fix",), id="fix"), pytest.param(("sync",), id="sync")])
@pytest.mark.parametrize("change, expected", [
    pytest.param("section", f"See {SCOPE}::DEC-1.3 and DEC-1.3.\n", id="a moved section"),
    pytest.param("prefix", f"See {SCOPE}::CHOICE-1.2 and CHOICE-1.2.\n", id="a new prefix")])
def test_a_rewriter_keeps_the_own_scope_of_a_citation(world, rewrite, change, expected):
    # refs: ADR-7.2, ADR-33.2
    repo = landed_repo(world, HEAD.replace('name = "landed"', f'name = "landed"\nscope = "{SCOPE}"') + DEC)
    land(world, repo, {CITING: f"See {SCOPE}::DEC-1.2 and DEC-1.2.\n"})
    if change == "section":
        write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 3. Second"))
    else:
        write_lf(config(repo), config(repo).read_text("utf-8").replace('prefix = "DEC"', 'prefix = "CHOICE"'))
    ran(world.tessr(repo, *rewrite))
    assert (repo / CITING).read_text("utf-8") == expected
