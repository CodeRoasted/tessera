"""What the User guide promises of a Citation and no criterion states: an id whose prefix no Registry declares is
ordinary text (UG-8.1)."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, local_repo_with, write_lf

DEFAULT_FORM = FORMS_REGISTRIES[:FORMS_REGISTRIES.index("[registries.spec]")]
DEC_1 = "# DEC-1 — Queue\n\n## Decision\n\nJobs wait in a table.\n\n## Reasons\n\nOne store is enough.\n"


def decided(world):
    """A Local-mode repository whose DEC-1 `notes.md` cites by its section "Decision"."""
    return local_repo_with(world, {"docs/dec/DEC-1.md": DEC_1, "notes.md": "# Notes\n\nSee DEC-1.decision.\n"},
                           registries=DEFAULT_FORM, adopt=("docs/dec",))


def test_an_id_whose_prefix_no_registry_declares_is_ordinary_text_in_prose_and_in_code(world):
    """`DCE-12`, typed for `DEC-12`, is refused nowhere and cites nothing; `DEC-12` beside it is refused, so the lines
    are read."""
    repo = decided(world)
    write_lf(repo / "typo.md", "# Typo\n\nAs DCE-12 says, and DCE-1.decision.\n")
    write_lf(repo / "typo.py", "LIMIT = 3  # DCE-12\n")
    world.git(repo, "add", ".")
    passed = world.tessr(repo, "check", "--tree", "staged")
    assert passed.code == 0, passed.out + passed.err
    write_lf(repo / "typo.py", "LIMIT = 3  # DCE-12 and DEC-12\n")
    world.git(repo, "add", ".")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert [(error["code"], error["location"]) for error in refused["errors"]] == [
        ("E-CITE-UNKNOWN", "typo.py:1:25")], refused["errors"]
