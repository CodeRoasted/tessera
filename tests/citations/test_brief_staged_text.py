"""The last text of an Entry whose file the working tree lost: the staged text, before the committed one (ADR-10.2)."""

from __future__ import annotations

from support.world import local_repo_with, write_lf

NOTES = "docs/dec/notes.md"


def test_the_brief_of_a_retired_entry_deleted_from_the_disk_prints_the_text_the_index_holds(world):
    repo = local_repo_with(world, {NOTES: "# Notes\n\nThe committed text.\n"}, adopt=(NOTES,))
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "withdrawn").code == 0
    write_lf(repo / NOTES, "# Notes\n\nThe staged text.\n")
    world.git(repo, "add", NOTES)
    (repo / NOTES).unlink()
    shown = world.tessr(repo, "brief", "DEC-1")
    assert shown.code == 0 and "The staged text." in shown.out and "The committed text." not in shown.out, \
        shown.out + shown.err
