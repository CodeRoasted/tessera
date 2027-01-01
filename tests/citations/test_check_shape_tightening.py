"""A shape changed on a branch (ADR-8.2): AC-160's shape clause. The judged tree's shape judges it, so the branch that adds
a requirement is red on the branch, never on the default branch after the merge, and one that loosens is told."""

from __future__ import annotations

from pathlib import Path

from support.asked import loosened
from support.check import stamp_block
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "tightening"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

SHAPE = """
[registries.notes.shape]
headings = "open"
max_lines = 40
cited_from = ["notes", "unregistered"]

[[registries.notes.shape.sections]]
title = "Context"
required = false
max_lines = 20

[[registries.notes.shape.fields]]
name = "Owner"
required = false

[[registries.notes.shape.fields]]
name = "Size"
value = "enum"
values = ["S", "M", "L"]
required = false
"""

NOTE_1 = "docs/notes/NOTE-1.md"
NOTE_TEXT = "# NOTE-1 — One\n\nFirst.\n"


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors_of(result)]


def named(result) -> list[str] | None:
    """What the configuration line of `result` names: the keys that the tree changes outside its Registries' declarations."""
    return result.json()["configuration"].get("changes")


def shaped_repo(world, name: str, shape: str = SHAPE) -> Path:
    """The default branch declaring `notes` with `shape`, and NOTE-1 holding no `Owner` line, all committed."""
    return local_repo_with(world, {NOTE_1: NOTE_TEXT}, registries=REGISTRIES + shape, name=name)


def stage_config(world, repo: Path, text: str) -> None:
    world.write_config(repo, text, remote="")
    world.git(repo, "add", "-A")


OWNER_REQUIRED = SHAPE.replace('name = "Owner"\nrequired = false\n', 'name = "Owner"\n')


def test_ac160_a_required_field_added_on_a_branch_is_judged_on_the_branch(world):
    repo = shaped_repo(world, "owner")
    stage_config(world, repo, REGISTRIES + OWNER_REQUIRED)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [("E-SHAPE-FIELD", f"{NOTE_1}:1:3")]), staged.out
    assert (named(staged), loosened(staged.json())) == (["registries.notes.shape"], []), staged.out
    assert "baselines" not in staged.json(), f"no registry declares enforce = \"new\": {staged.out}"
    text = world.tessr(repo, "check", "--tree", "staged", "--verbose")
    assert stamp_block(text.out).configuration == "configuration: staged (changes registries.notes.shape)", text.out
    write_lf(repo / NOTE_1, "# NOTE-1 — One\n\n**Owner:** Ana\n\nFirst.\n")
    world.git(repo, "add", "-A")
    fixed = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (fixed.code, errors_of(fixed)) == (0, []), fixed.out
    world.commit_all(repo, "Owner required, and NOTE-1's owner")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out


def test_ac160_a_red_default_branch_is_left_by_the_commit_that_drops_the_field_or_writes_it(world):
    """The default branch already red for the required `Owner` (landed outside the gate): the commit that stops requiring
    the field passes and tells it, and so does, telling nothing, the commit that writes it in NOTE-1."""
    repo = shaped_repo(world, "red")
    world.write_config(repo, REGISTRIES + OWNER_REQUIRED, remote="")
    world.commit_all(repo, "Owner required, landed outside the gate")
    stage_config(world, repo, REGISTRIES + SHAPE)
    removal = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (removal.code, located(removal), loosened(removal.json())) == (
        0, [], [("registries.notes.shape", "changed")]), removal.out
    world.git(repo, "checkout", "-q", "HEAD", "--", ".tessera")
    write_lf(repo / NOTE_1, "# NOTE-1 — One\n\n**Owner:** Ana\n\nFirst.\n")
    world.git(repo, "add", "-A")
    fixed = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (fixed.code, errors_of(fixed), loosened(fixed.json())) == (0, [], []), fixed.out
