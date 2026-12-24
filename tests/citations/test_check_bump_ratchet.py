"""AC-593, the bump's clauses: a build reading schema 15 judges the bump of a default branch at schema 14 (AC-119's
bump, the `schema` line alone changed to 15, staged on a default branch that declares its identity baseline at its tip)
by its own configuration, under the ratchet of AC-592.

- With no cap under `enforce = "new"`, the bump passes, and `tessr check --tree default --json` lists the same findings,
  by code and location, before it lands (judged by the build before, the parent of the commit that sets the schema
  constant to 15, the one build that reads the default branch then) and after it lands (judged by this build).
- Over AC-592's history P and B, then C growing `NOTE-1` from 600 to 650 bytes, the bump is refused `E-SHAPE-BYTES` at
  `NOTE-1`, naming 400, 600 and 650, exit 1; once a commit of schema 14 shrinking `NOTE-1` back to 600 bytes lands, the
  same bump passes.

The numbers are the criterion's, written out. Each commit of the default branch at 14 is made by git alone: this build
reads 15 only. Every size is `support.capped.count`, the contract's."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.before import build_before, package_at
from support.capped import TITLE_COLUMN, count, lines_of, names
from support.ratchetbump import (CAPS, NEW, NOTE_1, NOTE_2, NO_CAPS, ONE, TWO, at_identity, commit, errors_of, history,
                                 located, staged_bump)
from support.view import ok

AT_TITLE = f"{NOTE_1}:1:{TITLE_COLUMN}"
GROWN = ONE.replace("p p", "p p" + "g" * 50, 1)
"""NOTE-1 at C: 50 bytes more in its preamble's one line, no section and no line count changed."""


# -- The bump with no cap under "new" ---------------------------------------------------------------------------------

@pytest.mark.reads_repository
def test_ac593_with_no_cap_under_new_the_bump_passes_and_the_default_tree_lists_the_same_findings(world, tmp_path):
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    repo = history(world, "uncapped", NO_CAPS, {NOTE_1: "# NOTE-1 — One\n\nOld.\n", NOTE_2: TWO})
    at_identity(world, repo, NO_CAPS)
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert judged.code in (0, 1) and "errors" in judged.json(), f"the build before judges schema 14: {judged.out}"
    old = located(judged)

    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), f"the bump with no cap under new passes: {bumped.out}"
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert located(landed) == old, f"before the bump {old}, after it {landed.out}"


@pytest.mark.reads_repository
def test_an_entry_no_trace_of_which_is_at_the_baseline_is_refused_the_same_before_and_after_the_bump(world, tmp_path):
    # refs: AC-593
    """The two kinds of Entry the criterion lets through beside each other: two that stand where they stood, and one
    adopted after B, of which the baseline holds no number, no text and no place."""
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    repo = history(world, "with-a-new-one", NO_CAPS, {NOTE_1: "# One\n\nOld.\n", NOTE_2: TWO})
    third = "docs/notes/NOTE-3-three.md"
    commit(world, repo, {third: "# Three\n\nNew.\n\n## Context\n\nHere.\n"}, "a third note")
    ok(world.tessr(repo, "adopt", third, env=before), "adopt by the build before")
    at_identity(world, repo, NO_CAPS)
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert located(judged) == [("E-SHAPE-FIELD", f"{third}:1:3")], judged.out
    staged_bump(world, repo)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert located(landed) == located(judged), landed.out


OWNER_ALONE = """
[registries.notes.shape]
enforce = "new"

[[registries.notes.shape.fields]]
name = "Owner"
"""


@pytest.mark.reads_repository
def test_an_unchanged_document_adopted_under_a_new_number_is_refused_before_the_bump_and_passes_on_it(world, tmp_path):
    # refs: AC-593, AC-draft-26e73e-2
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    text = "# One\n\nOld.\n"
    repo = history(world, "renumbered", OWNER_ALONE, {NOTE_1: text, NOTE_2: TWO})
    ninth = "docs/notes/NOTE-9-one.md"
    commit(world, repo, {ninth: text}, "the text of NOTE-1 under another number")
    ok(world.tessr(repo, "adopt", ninth, env=before), "adopt by the build before")
    at_identity(world, repo, OWNER_ALONE)
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert located(judged) == [("E-SHAPE-FIELD", f"{ninth}:1:3")], judged.out
    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), bumped.out
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out


README = "README.md"
DEBT = NO_CAPS + f"""
[citations]
debt = ["{README}"]
"""
OWED = [("E-CITE-UNKNOWN", f"{README}:3:5"), ("E-LINK-TARGET", f"{README}:3:17")]
"""The findings of the debt file: a number no Entry has, then a link to a file that does not exist."""


def listed(result) -> dict[str, list[tuple[str, str]]]:
    """Every finding of a check, by code and location: those that refuse, and those of its debt files."""
    return {"errors": located(result),
            "debt": sorted((item["code"], item["location"]) for item in result.json()["debt"])}


@pytest.mark.reads_repository
def test_ac593_a_default_branch_that_holds_debt_lists_the_same_findings_before_and_after_the_bump(world, tmp_path):
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    repo = history(world, "owing", DEBT, {NOTE_1: "# NOTE-1 — One\n\nOld.\n", NOTE_2: TWO,
                                          README: "# Readme\n\nSee NOTE-99 and [it](missing.md).\n"})
    at_identity(world, repo, DEBT)
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert listed(judged) == {"errors": [], "debt": OWED}, judged.out

    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), bumped.out
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert listed(landed) == listed(judged), landed.out


# -- The bump over an old Entry that grew -----------------------------------------------------------------------------

def grown_history(world, name: str) -> Path:
    """AC-592's P and B at schema 14, then C growing NOTE-1 from 600 to 650 bytes, then the identity baseline at C."""
    assert (count(ONE), len(lines_of(ONE)), count(GROWN), len(lines_of(GROWN))) == (600, 30, 650, 30)
    repo = history(world, name, CAPS, {NOTE_1: ONE, NOTE_2: TWO})
    commit(world, repo, {NOTE_1: GROWN}, "C: NOTE-1 grown from 600 to 650 bytes")
    at_identity(world, repo, CAPS)
    return repo


def test_ac593_the_bump_over_an_old_entry_that_grew_is_refused_at_its_title_naming_400_600_and_650(world):
    repo = grown_history(world, "grown")
    refused = staged_bump(world, repo)
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", AT_TITLE)]), refused.out
    error = errors_of(refused)[0]
    assert names(error, "max_bytes", 400, 600, 650), error


def test_ac593_once_a_commit_of_schema_14_shrinks_the_entry_back_to_600_bytes_the_same_bump_passes(world):
    repo = grown_history(world, "shrunk")
    commit(world, repo, {NOTE_1: ONE}, "NOTE-1 shrunk back to 600 bytes, at schema 14")
    at_identity(world, repo, CAPS)
    passed = staged_bump(world, repo)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out


@pytest.mark.reads_repository
@pytest.mark.parametrize("size", [601, 650])
def test_ac592_ac593_the_build_before_passes_the_commit_that_grows_an_old_entry_over_the_cap(world, tmp_path, size):
    """NOTE-1 grown from 600 bytes at schema 14: by one byte, which this build refuses under schema 15, and to C's 650."""
    grown = ONE.replace("p p", "p p" + "g" * (size - 600), 1)
    assert count(grown) == size
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    repo = history(world, "grown-before", CAPS, {NOTE_1: ONE, NOTE_2: TWO})
    sha = commit(world, repo, {NOTE_1: grown}, f"NOTE-1 grown to {size} bytes")
    judged = world.tessr(repo, "check", "--tree", sha, "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert (judged.code, errors_of(judged)) == (0, []), judged.out
