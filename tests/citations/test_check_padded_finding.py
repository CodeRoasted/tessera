"""AC-466 (ADR-7.2): every finding on a Citation whose number is padded with zeros names the token as written and the
Address it reads, whatever the finding; where two ledgers own the former prefix it is written in, too."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landed import DEC, FILES, HEAD, ONE, config, land, landed_repo, ran
from support.scratch import scratch_ledgers, transplanted
from support.world import write_lf

CITING = "notes.md"
OTHER = DEC.replace("registries.dec", "registries.old").replace("docs/dec", "docs/old")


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


def prefix_changed(world, repo) -> None:
    write_lf(config(repo), config(repo).read_text("utf-8").replace('prefix = "DEC"', 'prefix = "CHOICE"'))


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
    pytest.param(prefix_changed, "E-CITE-STALE", "DEC-001.2", "DEC-1.2", id="former prefix"),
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


@pytest.mark.parametrize("declared", ["both", "one"])
def test_a_former_prefix_two_ledgers_own_names_the_token_as_written(world, declared):
    # refs: AC-466, ADR-7.2, ADR-1.2
    """The two ledgers each granted `DEC-1` under `DEC`, in a repository of its own; the fixture's configuration
    declares the first under `CHOICE` and, for `both`, the second under `OLD`."""
    ledgers = {key: scratch_ledgers(world, key, HEAD + form, (("mint", key, "One"),))
               for key, form in (("dec", DEC), ("old", OTHER))}
    second = OTHER.replace('prefix = "DEC"', 'prefix = "OLD"') if declared == "both" else ""
    files = {ONE: FILES[ONE], CITING: "See DEC-001.2.\n"}
    if declared == "both":
        files["docs/old/OLD-1.md"] = FILES[ONE]
    _, repo = transplanted(world, files, HEAD + DEC.replace('prefix = "DEC"', 'prefix = "CHOICE"') + second, ledgers)
    names_both(world, repo, "E-CITE-STALE", "DEC-001.2", "DEC-1.2")
