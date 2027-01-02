"""AC-466 (ADR-7.2): every finding on a Citation whose number is padded with zeros names the token as written and the
Address it reads, whatever the finding."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landed import FILES, ONE, config, land, landed_repo, ran
from support.world import write_lf

CITING = "notes.md"
def told(world, repo) -> list[tuple[str, str]]:
    """The code of each finding on `CITING` in the staged tree, and what it says: its message and its `found`."""
    world.git(repo, "add", "-A")
    return [(error["code"], f"{error['message']}; found {error['found']}")
            for error in world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
            if error["location"].startswith(CITING)]


def names_both(world, repo, code: str, written: str, address: str) -> None:
    found = told(world, repo)
    assert [name for name, _ in found] == [code], found
    text = found[0][1]
    assert written in text and address in text.replace(written, ""), f"{written} and {address} in: {text}"


def as_landed(world, repo) -> None:
    pass


def section_moved(world, repo) -> None:
    write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 3. Second"))


def section_replaced(world, repo) -> None:
    write_lf(repo / ONE, FILES[ONE].replace("## 2. Second", "## 2. Fresh").replace("Text two", "Other text"))


def section_removed(world, repo) -> None:
    write_lf(repo / ONE, FILES[ONE].split("## 2. Second")[0])


def cited_from_decisions_alone(world, repo) -> None:
    write_lf(config(repo), config(repo).read_text("utf-8") + '\n[registries.dec.shape]\ncited_from = ["dec"]\n')
    land(world, repo)


def granted_on_a_branch(world, repo) -> None:
    other = world.clone(Path(world.git(repo, "remote", "get-url", "origin")), "other")
    assert ran(world.tessr(other, "mint", "dec", "Three", "--json")).json()["id"] == "DEC-3"
    ran(world.tessr(repo, "system", "fetch"))


@pytest.mark.parametrize("change, code, written, address", [
    pytest.param(as_landed, "E-CITE-UNKNOWN", "DEC-0088", "DEC-88", id="never granted"),
    pytest.param(as_landed, "E-CITE-SECTION", "DEC-001.9", "DEC-1.9", id="no such section"),
    pytest.param(section_moved, "E-CITE-STALE", "DEC-001.2", "DEC-1.2", id="moved section"),
    pytest.param(section_replaced, "E-CITE-IDENTITY", "DEC-001.2", "DEC-1.2", id="replaced section"),
    pytest.param(section_removed, "E-CITE-IDENTITY", "DEC-001.2", "DEC-1.2", id="removed section"),
    pytest.param(cited_from_decisions_alone, "E-CITE-FROM", "DEC-001", "DEC-1", id="cited from elsewhere"),
    pytest.param(granted_on_a_branch, "E-CITE-PENDING", "DEC-003", "DEC-3", id="not landed")])
def test_a_finding_on_a_padded_citation_names_the_token_as_written(world, change, code, written, address):
    # refs: AC-466, ADR-7.2
    repo = landed_repo(world)
    land(world, repo, {CITING: f"See {written}.\n"})
    change(world, repo)
    names_both(world, repo, code, written, address)
