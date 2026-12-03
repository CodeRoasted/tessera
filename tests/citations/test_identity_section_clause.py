"""AC-384 (ADR-6.2, RUL-167.2): `E-CITE-SECTION` says the section did not exist where the line was written only when the
line's own commit held none, and a step a merge makes names the merge.

A Citation's meaning is read in its introducing commit's own tree first; a line not yet committed says so in place of
the clause; during a merge, a step of the judged tree that the merge makes is `your merge of <MERGE_HEAD sha12>`, never
`your change`."""

from __future__ import annotations

from pathlib import Path

from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "section-clause"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
ONE = "# DEC-1 — One\n\n## 1. Context\n\nBody.\n\n## 2. Decision\n\nWe decide.\n"
TWO = "# DEC-2 — Two\n\n## 1. Context\n\nBody.\n"


def forked(world, cited: str = "DEC-1.2") -> tuple[Path, str]:
    """AC-384's fixture: `main` holds DEC-1 with a section 2; `feat`, forked from it, adds to DEC-2 a line citing
    `cited`; `main` then removes the section. Returns the repository, on `feat`, and `main`'s tip."""
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": ONE, "docs/adr/DEC-2.md": TWO}, REGISTRIES, adopt=("docs/adr",))
    world.git(repo, "switch", "-q", "-c", "feat")
    write_lf(repo / "docs/adr/DEC-2.md", TWO + f"\nSee {cited}.\n")
    world.commit_all(repo, "cite DEC-1")
    world.git(repo, "switch", "-q", "main")
    write_lf(repo / "docs/adr/DEC-1.md", ONE.split("\n## 2.")[0])
    main = world.commit_all(repo, "remove section 2")
    world.git(repo, "switch", "-q", "feat")
    return repo, main


def cited(world, repo: Path, address: str) -> dict:
    (found,) = [error for error in world.tessr(repo, "check", "--json").json()["errors"] if error["found"] == address
                or address in error["message"]]
    return found


def test_ac384_during_a_merge_the_step_is_your_merge(world):
    repo, main = forked(world)
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    found = cited(world, repo, "DEC-1.2")
    assert found["code"] == "E-CITE-IDENTITY", found
    assert f"your merge of {main[:12]}" in found["message"] and "your change" not in found["message"], found


def test_ac384_after_the_merge_commit_the_step_is_the_commit(world):
    repo, _ = forked(world)
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "main")
    merge = world.git(repo, "rev-parse", "HEAD")
    found = cited(world, repo, "DEC-1.2")
    assert found["code"] == "E-CITE-IDENTITY", found
    assert f"commit {merge[:12]} (Test)" in found["message"], found


def test_ac384_a_section_the_line_never_saw_keeps_the_clause(world):
    repo, _ = forked(world, "DEC-1.9")
    found = cited(world, repo, "DEC-1.9")
    assert found["code"] == "E-CITE-SECTION" and "and did not where the line was written" in found["message"], found


def test_ac384_an_uncommitted_line_says_so(world):
    repo, _ = forked(world)
    write_lf(repo / "docs/adr/DEC-2.md", TWO + "\nSee DEC-1.9.\n")
    found = cited(world, repo, "DEC-1.9")
    assert found["code"] == "E-CITE-SECTION", found
    assert "and the line is not committed yet" in found["message"], found
    assert "where the line was written" not in found["message"], found
