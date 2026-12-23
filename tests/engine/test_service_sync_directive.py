"""`tessr sync` grants a draft and rewrites the Citations of its Provisional id, but leaves the line a directive names
byte for byte (ADR-7.2), in a tracked file and in one git does not track yet."""

from __future__ import annotations

import pytest

from support.landed import land, landed_repo, ran, write

CITING = "notes.md"
DIRECTIVE = "tessr:" + "ignore"


@pytest.mark.parametrize("tracked", [pytest.param(True, id="tracked"), pytest.param(False, id="untracked")])
def test_sync_leaves_the_line_a_directive_names(world, tracked):
    # refs: ADR-7.2
    repo = landed_repo(world)
    draft = ran(world.tessr(repo, "mint", "dec", "Three", "--provisional", "--json")).json()["id"]
    kept = f"Quoted, {draft}. <!-- {DIRECTIVE} an example -->\n"
    write(repo, {CITING: f"Cited, {draft}.\n{kept}"})
    if tracked:
        land(world, repo)
    ran(world.tessr(repo, "sync"))
    assert (repo / CITING).read_text("utf-8") == f"Cited, DEC-3.\n{kept}"
