"""A shape changed on a branch (ADR-8.2): AC-160's shape clause. The judged tree's shape judges it, so the branch that adds
a requirement is red on the branch, never on the default branch after the merge, and one that loosens is told."""

from __future__ import annotations

from pathlib import Path

import pytest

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


TIGHTENINGS = [
    pytest.param(SHAPE.replace('headings = "open"\n', "") + '\n[[registries.notes.shape.sections]]\ntitle = "Notes"\n',
                 ("E-SHAPE-SECTION", f"{NOTE_1}:1:3"), id="a-required-section-added-under-open-headings"),
    pytest.param(SHAPE.replace('title = "Context"\nrequired = false\n', 'title = "Context"\n'),
                 ("E-SHAPE-SECTION", f"{NOTE_1}:1:3"), id="a-sections-required-raised"),
    pytest.param(SHAPE.replace("max_lines = 40\n", "max_lines = 2\n"), ("E-SHAPE-LINES", f"{NOTE_1}:1:3"),
                 id="max-lines-lowered"),
    pytest.param(SHAPE.replace('cited_from = ["notes", "unregistered"]', 'cited_from = ["notes"]'),
                 ("E-CITE-FROM", "README.md:3:5"), id="cited-from-a-subset"),
    pytest.param(SHAPE.replace('headings = "open"', 'headings = "closed"'), ("E-SHAPE-SECTION", f"{NOTE_1}:5:4"),
                 id="headings-closed"),
]


@pytest.mark.parametrize("shape,finding", TIGHTENINGS)
def test_ac160_each_tightening_alone_is_read_from_the_tree(world, shape, finding):
    repo = shaped_repo(world, "alone")
    write_lf(repo / NOTE_1, NOTE_TEXT + "\n## Aside\n\nMore.\n")
    write_lf(repo / "README.md", "# Readme\n\nSee NOTE-1.\n")
    world.commit_all(repo, "an aside and a readme")
    stage_config(world, repo, REGISTRIES + shape)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, located(staged)) == (1, [finding]), staged.out
    assert staged.json()["configuration"]["tightened"] == ["registries.notes.shape"], staged.out


CLOSED = SHAPE.replace('headings = "open"', 'headings = "closed"')

NOT_TIGHTENINGS = [
    pytest.param(SHAPE, OWNER_REQUIRED.replace('[[registries.notes.shape.fields]]\nname = "Size"\nvalue = "enum"\n'
                                        'values = ["S", "M", "L"]\nrequired = false\n', ""), id="a-field-removed"),
    pytest.param(SHAPE, OWNER_REQUIRED.replace('name = "Size"\nvalue = "enum"\nvalues = ["S", "M", "L"]\n',
                                        'name = "Size"\nvalue = "date"\n'), id="a-fields-value-changed"),
    pytest.param(SHAPE, OWNER_REQUIRED.replace('values = ["S", "M", "L"]', 'values = ["S", "M", "L", "XL"]'),
                 id="an-enum-widened"),
    pytest.param(CLOSED, OWNER_REQUIRED.replace('headings = "open"', 'headings = "closed"')
                 + '\n[[registries.notes.shape.sections]]\ntitle = "Notes"\nrequired = false\n',
                 id="a-section-added-under-closed-headings"),
    pytest.param(SHAPE, OWNER_REQUIRED.replace('title = "Context"', 'title = "Background"'),
                 id="a-sections-title-reworded"),
]


@pytest.mark.parametrize("base,shape", NOT_TIGHTENINGS)
def test_ac160_a_shape_edit_that_loosens_anything_is_judged_by_the_default_branch(world, base, shape):
    """Each edit stages `Owner` made required beside it: the whole shape is the default branch's, so NOTE-1, which holds
    no `Owner` line, passes on the branch."""
    repo = shaped_repo(world, "mixed", base)
    stage_config(world, repo, REGISTRIES + shape)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, errors_of(staged)) == (0, []), staged.out
    assert "tightened" not in staged.json()["configuration"], staged.out
    assert "held_shapes" not in staged.json(), f"on the default branch no notice is printed: {staged.out}"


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


HELD = "tessr: notice[shape]: this change edits registries.notes.shape; read from the default branch until it lands, " \
       "then it refuses NOTE-1"


def held_lines(out: str) -> list[str]:
    return [line for line in out.splitlines() if "notice[shape]" in line]


def test_ac160_a_held_shape_edit_is_named_on_a_branch_by_check_and_the_hook_and_nowhere_else(world):
    """`Owner` made required beside a field removed, staged on the branch `edit`: read from the default branch, it
    passes, and `check --tree staged` and the commit hook name NOTE-1 as the entry it refuses once it lands; the
    working tree, the default branch's tree, a commit and the default branch itself print no such line."""
    repo = shaped_repo(world, "held")
    world.git(repo, "checkout", "-q", "-b", "edit")
    stage_config(world, repo, REGISTRIES + NOT_TIGHTENINGS[0].values[1])
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, held_lines(staged.out)) == (0, [HELD]), staged.out + staged.err
    as_json = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert as_json.json()["held_shapes"] == [{"registry": "notes", "refuses": ["NOTE-1"]}], as_json.out
    hooked = world.tessr(repo, "system", "pre-commit")
    assert (hooked.code, held_lines(hooked.out)) == (0, [HELD]), hooked.out + hooked.err
    for tree in ("worktree", "default"):
        other = world.tessr(repo, "check", "--tree", tree)
        assert held_lines(other.out) == [], f"--tree {tree}: {other.out}"
    status = world.tessr(repo, "status")
    assert held_lines(status.out) == [], f"status prints no check notice: {status.out}"
    sha = world.commit_all(repo, "the held edit")
    committed = world.tessr(repo, "check", "--tree", sha)
    assert held_lines(committed.out) == [], committed.out
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "checkout", "-q", "edit", "--", ".tessera")
    world.git(repo, "add", "-A")
    on_main = world.tessr(repo, "check", "--tree", "staged")
    assert (on_main.code, held_lines(on_main.out)) == (0, []), on_main.out
