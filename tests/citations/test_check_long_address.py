"""A Citation written whole to a section whose Address is cut at 255 characters: the finding says that, and gives the
Address to write."""

from __future__ import annotations

import pytest

from support.oddfiles import FILES, NOTES, ONE, committed, odd_repo

LONG, CUT = "a" * 300, "a" * 255


@pytest.mark.parametrize("below", ["", ".b"], ids=["the-heading", "a-section-below"])
def test_a_citation_of_the_whole_slug_is_told_the_address_that_is_cut(world, below):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    repo = odd_repo(world)
    committed(world, repo, {ONE: FILES[ONE] + f"\n## {LONG}\n\n### b\n\nText.\n"})
    committed(world, repo, {NOTES: f"See DEC-1.{LONG}{below}.\n"})
    judged = world.tessr(repo, "check", "--json")
    [error] = judged.json()["errors"]
    assert (judged.code, error["code"], error["location"]) == (1, "E-CITE-SECTION", f"{NOTES}:1:5"), error
    assert "where the line was written" not in error["message"] and "255" in error["message"], error
    offered = f"DEC-1.{CUT}{below}"
    assert offered in [word.strip("`,;:.()") for word in f"{error['next']} {error['expected']}".split()], error
