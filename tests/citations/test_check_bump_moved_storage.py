"""AC-593 and ADR-21.2 where B is a commit of schema 14: an Entry bound in B's tree is old whatever the schema of B's
own configuration, so a Registry whose storage moved after B keeps its old entries through the bump, and one whose
storage moves after the bump keeps them too. No Entry is edited in either history: each file is moved, its bytes
unchanged (AC-592, "A move keeps the size").

The history is the bump's (test_check_bump_ratchet): P, the notes at schema 14, then B declaring their shape under
`enforce = "new"`, with the caps of AC-592 and with no cap."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.before import build_before, package_at
from test_check_bump_ratchet import (CAPS, CONFIG, NEW, NO_CAPS, NOTE_1, NOTE_2, ONE, TWO, at_identity, commit,
                                     errors_of, history, staged_bump)

NOTES = {NOTE_1: ONE, NOTE_2: TWO}
SHAPES = pytest.mark.parametrize("shape", [CAPS, NO_CAPS], ids=["caps", "no-cap"])


def move_storage(world, repo: Path) -> None:
    """The Registry's directory moved from `docs/notes` to `docs/records` in one commit, no byte of an Entry changed."""
    text = world.git(repo, "show", f"HEAD:{CONFIG}") + "\n"
    assert text.count('path = "docs/notes"') == 1, text
    world.git(repo, "mv", "docs/notes", "docs/records")
    commit(world, repo, {CONFIG: text.replace('path = "docs/notes"', 'path = "docs/records"')}, "the notes moved")
    assert all(world.git(repo, "show", f"HEAD:{rel.replace('notes', 'records', 1)}") == text.strip()
               for rel, text in NOTES.items())


@pytest.mark.reads_repository
@SHAPES
def test_the_bump_passes_over_old_entries_whose_storage_moved_at_schema_14(world, tmp_path, shape):
    """The build before judges the default branch with no finding, so the bump changes no verdict and passes."""
    repo = history(world, "moved-before", shape, NOTES)
    move_storage(world, repo)
    tip = world.git(repo, "rev-parse", "HEAD").strip()
    text = world.git(repo, "show", f"HEAD:{CONFIG}")
    commit(world, repo, {CONFIG: f'{text}\n\n[identity]\nbaseline = "{tip}"\n'}, "the identity baseline at the tip")
    before = {"PYTHONPATH": str(package_at(build_before(NEW), tmp_path / "before"))}
    judged = world.tessr(repo, "check", "--tree", "default", "--json", env=before)
    world.tessr(repo, "system", "engine", "stop", env=before)
    assert (judged.code, errors_of(judged)) == (0, []), f"the build before grandfathers both entries: {judged.out}"
    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), bumped.out


@SHAPES
def test_a_storage_moved_after_the_bump_keeps_the_entries_a_baseline_of_schema_14_holds(world, shape):
    repo = history(world, "moved-after", shape, NOTES)
    at_identity(world, repo, shape)
    bumped = staged_bump(world, repo)
    assert (bumped.code, errors_of(bumped)) == (0, []), bumped.out
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the schema bump")
    move_storage(world, repo)
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out
