"""A finding on a Citation whose number is padded with zeros names the token as written and the Address it reads
(ADR-7.2), whatever the finding."""

from __future__ import annotations

import pytest

from support.landed import FILES, ONE, config, land, landed_repo
from support.world import write_lf

CITING = "notes.md"


def told(world, repo, code: str) -> str:
    errors = [error for error in world.tessr(repo, "check", "--json").json()["errors"]
              if error["location"].startswith(CITING)]
    assert [error["code"] for error in errors] == [code], errors
    return f"{errors[0]['message']}; found {errors[0]['found']}"


def prefix_changed(world, repo) -> None:
    write_lf(config(repo), config(repo).read_text("utf-8").replace('prefix = "DEC"', 'prefix = "CHOICE"'))


def section_moved(world, repo) -> None:
    write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 3. Second"))


def section_replaced(world, repo) -> None:
    write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 2. Fresh").replace("Text two", "Other text"))


@pytest.mark.parametrize("change, code", [
    pytest.param(prefix_changed, "E-CITE-STALE", id="former prefix"),
    pytest.param(section_moved, "E-CITE-STALE", id="moved section"),
    pytest.param(section_replaced, "E-CITE-IDENTITY", id="replaced section")])
def test_a_finding_on_a_padded_citation_names_the_token_as_written(world, change, code):
    # refs: ADR-7.2, AC-466
    repo = landed_repo(world)
    land(world, repo, {CITING: "See DEC-001.2.\n"})
    change(world, repo)
    text = told(world, repo, code)
    assert "DEC-001.2" in text and "DEC-1.2" in text, text
