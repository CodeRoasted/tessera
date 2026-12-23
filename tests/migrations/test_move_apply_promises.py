"""What `tessr registry move` does to work that no commit holds yet: the act, not only its plan, refuses to write over
it, since `git restore` could not give it back."""

from __future__ import annotations

from pathlib import Path

from support.move import LINKED_NEW, LINKED_TEMPLATE, linked_guide_repo
from support.world import local_repo_with, write_lf

MOVE = ("registry", "move", "guide", "--path", LINKED_NEW, "--template", LINKED_TEMPLATE)


def held(world, repo: Path) -> tuple[str, dict[str, bytes]]:
    """What git says of the working tree, and the bytes of every file outside `.git`."""
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return world.git(repo, "status", "--porcelain"), files


def test_a_move_over_an_uncommitted_edit_is_refused_and_leaves_every_byte(world):
    # refs: AC-131
    repo = linked_guide_repo(world, "edited")
    forms = repo / "docs/guide/002-forms.md"
    write_lf(forms, forms.read_text("utf-8") + "\nA paragraph no commit holds.\n")
    before = held(world, repo)
    refused = world.tessr(repo, *MOVE, "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
        1, "E-REWRITE-DIRTY", "docs/guide/002-forms.md"), refused.out
    assert held(world, repo) == before, "a refused move wrote to the working tree"


def test_a_second_move_applied_before_the_first_is_committed_is_refused_and_leaves_every_byte(world):
    # refs: AC-212
    repo = linked_guide_repo(world, "twice")
    first = world.tessr(repo, *MOVE)
    assert first.code == 0, first.err
    before = held(world, repo)
    refused = world.tessr(repo, "registry", "move", "guide", "--template", "again-{n:03}-{title}.md", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-REWRITE-DIRTY"), refused.out
    assert held(world, repo) == before, "a refused move wrote to the working tree"


SHARED_NAME = """\
schema = 15

[project]
name = "shared"

[registries.guide]
prefix = "GUIDE"
title = "Guide"
counter_start = 1

[registries.guide.storage]
kind = "directory"
path = "docs/guide"
file_name = "guide-{n:03}-{title}.md"
exclude = ["0*"]
"""


def test_a_move_that_lands_an_entry_and_another_file_on_one_path_is_refused_and_leaves_every_byte(world):
    # refs: AC-131
    repo = local_repo_with(world, {"docs/guide/guide-001-forms.md": "# Forms\n\nThe entry.\n",
                                   "docs/guide/001-forms.md": "# Forms\n\nThe file the registry leaves out.\n"},
                           SHARED_NAME, name="shared")
    before = held(world, repo)
    for plan in (("--plan",), ()):
        refused = world.tessr(repo, "registry", "move", "guide", "--path", "docs/new", "--template",
                              "{n:03}-{title}.md", *plan, "--json")
        assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
            1, "E-MIGRATE-TARGET", "docs/new/001-forms.md"), refused.out
        assert held(world, repo) == before, "a refused move wrote to the working tree"
