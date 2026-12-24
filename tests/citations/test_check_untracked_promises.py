"""AC-314: an untracked candidate that `citations.debt` lists is judged and counted, and its findings are debt, never
errors: a file kept as older material does not stop the work before its first `git add`."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "owed"

[citations]
debt = ["docs/dec/DEC-2.md"]

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""


def test_the_findings_of_an_untracked_file_that_debt_lists_are_debt_and_no_error(world):
    # refs: AC-314
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — Use git\n"}, registries=REGISTRIES, name="owed")
    minted = world.tessr(repo, "mint", "dec", "Older", "--json")
    assert minted.code == 0 and minted.json()["path"] == "docs/dec/DEC-2.md", minted.out
    write_lf(repo / "docs/dec/DEC-2.md", "# DEC-2 — Older\n\nSee DEC-11.\n")
    checked = world.tessr(repo, "check", "--json")
    answer = checked.json()
    assert (checked.code, answer["errors"], answer["untracked_judged"]) == (0, [], ["docs/dec/DEC-2.md"]), checked.out
    assert [(item["code"], item["location"]) for item in answer["debt"]] == [
        ("E-CITE-UNKNOWN", "docs/dec/DEC-2.md:3:5")], checked.out
    counted = world.tessr(repo, "check").out.splitlines()[0]
    assert "(1 untracked file checked)" in counted, counted
