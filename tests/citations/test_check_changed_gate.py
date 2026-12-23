"""The commit hook refuses what the commit itself breaks, wherever the finding is located (`check --changed`)."""

from __future__ import annotations

import pytest

from support.landed import (CONFIG, FIRST, MOVES, REGISTRIES, commit, configure, directory, document, errors, landed,
                            unhooked, write)

IGNORE = ".tessera/ignore.toml"


def test_the_hook_refuses_the_deletion_of_a_document_an_earlier_commit_moved(world):
    # refs: ADR-8.2
    repo = landed(world)
    world.git(repo, "switch", "-q", "-c", "topic")
    world.git(repo, "mv", FIRST, "docs/dec/DEC-001-uno.md")
    moved = commit(world, repo, "Rename the document")
    assert moved.returncode == 0, moved.stdout
    world.git(repo, "rm", "-q", "docs/dec/DEC-001-uno.md")
    assert [code for code, _ in errors(world, repo, "--tree", "staged")] == ["E-ENTRY-UNBOUND"]
    done = commit(world, repo, "Delete it")
    assert done.returncode != 0 and "E-ENTRY-UNBOUND" in done.stdout, done.stdout


def test_the_hook_refuses_a_new_citation_of_an_entry_whose_file_is_gone(world):
    # refs: ADR-8.2, AC-74
    repo = landed(world)
    world.git(repo, "rm", "-q", FIRST)
    unhooked(world, repo, "Delete the document past the hook")
    write(repo, {"plan.md": "See DEC-1.\n"})
    done = commit(world, repo, "Cite it")
    assert done.returncode != 0 and "E-ENTRY-UNBOUND" in done.stdout, done.stdout


def confirmed(world, repo) -> None:
    """Section 2 retitled and rewritten, the break of its Citation confirmed, both landed."""
    write(repo, {FIRST: document(("One", "Text one."), ("Zwei", "Edited."))})
    assert world.tessr(repo, "fix", "confirm", "DEC-1.2").code == 0
    unhooked(world, repo, "Rename section 2", push=True)


def nothing(world, repo) -> None:
    """The landed tree as it is."""


CHANGES = {
    "a prefix": (nothing, lambda repo: configure(repo, 'prefix = "DEC"', 'prefix = "LAW"')),
    "a storage path": (nothing, lambda repo: configure(repo, 'path = "docs/dec"', 'path = "records"')),
    "a file-name template": (nothing, lambda repo: configure(repo, "{n:03}", "{n:04}")),
    "a new registry": (nothing, lambda repo: write(repo, {
        CONFIG: (repo / CONFIG).read_text("utf-8") + directory("note", "NOTE", "docs/note")})),
    "an ignore item removed": (nothing, lambda repo: (repo / IGNORE).unlink()),
    "a confirm line removed": (confirmed, lambda repo: (repo / MOVES).unlink()),
}


@pytest.mark.parametrize("change", CHANGES)
def test_the_hook_refuses_a_configuration_change_that_breaks_untouched_files(world, change):
    # refs: ADR-8.2, ADR-26.2, AC-282
    """The tree holds no finding, the change alone gives it some, and it touches none of the files they are in."""
    prepare, edit = CHANGES[change]
    repo = landed(world, {
        "plan.md": "See DEC-1.2.\n", "quoted.md": "See DEC-1.9.\n", "docs/note/NOTE-1.md": "# A note\n",
        "notes.md": "See NOTE-7.\n",
        IGNORE: 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-SECTION"\npath = "quoted.md"\naddress = "DEC-1.9"\n'
                'count = 1\nreason = "a quotation"\n'}, REGISTRIES)
    prepare(world, repo)
    assert errors(world, repo, "--tree", "HEAD") == [], "the tree is clean before the change"
    edit(repo)
    world.git(repo, "add", "-A")
    broken = errors(world, repo, "--tree", "staged")
    assert broken, "the full check refuses the change"
    done = commit(world, repo, f"Change {change}")
    assert done.returncode != 0, f"the hook passed what the full check refuses: {broken}"
