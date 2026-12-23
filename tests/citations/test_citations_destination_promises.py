"""A link's destination is no Citation, so the command that rewrites Citations leaves it as it is written."""

from __future__ import annotations

from support.world import EXAMPLE_REGISTRIES, local_repo_with, write_lf

ENTRY = "# DEC-1 — One\n\n## Kept\n\nThe text of the section.\n"
NOTE = "See DEC-1.kept, and [the page](https://docs.example/DEC-1.kept).\n"


def test_fix_rewrites_the_citation_of_a_renamed_section_and_not_the_destination_that_spells_it(world):
    # refs: AC-175
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": ENTRY, "docs/note.md": NOTE}, EXAMPLE_REGISTRIES, name="dest")
    write_lf(repo / "docs/dec/DEC-1.md", ENTRY.replace("## Kept", "## Held"))
    world.commit_all(repo, "the section Kept is retitled Held")
    fixed = world.tessr(repo, "fix", "--json")
    assert fixed.code == 0, fixed.out
    assert (repo / "docs/note.md").read_text("utf-8") == NOTE.replace("See DEC-1.kept", "See DEC-1.held"), fixed.out
