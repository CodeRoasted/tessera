"""Since when each file of `citations.debt` is debt, read from git alone, without an engine."""

from __future__ import annotations

from support.world import write_lf
from tessr.citations.check import debt_adoptions
from tessr.foundation.gitio import Git


def test_two_debt_files_of_the_same_text_moved_together_each_keep_the_day_they_became_debt(world):
    # refs: AC-391
    repo = world.repo("repo")
    (repo / ".tessera").mkdir()

    def listed(*paths: str) -> str:
        entries = ", ".join(f'"{path}"' for path in paths)
        write_lf(repo / ".tessera/registries.toml", f"schema = 15\n\n[citations]\ndebt = [{entries}]\n")
        return world.commit_all(repo, f"debt: {entries}")

    for name in ("a.md", "b.md"):
        write_lf(repo / name, "The same text.\n")
    first = listed("a.md", "b.md")
    world.git(repo, "mv", "a.md", "c.md")
    world.git(repo, "mv", "b.md", "d.md")
    moved = listed("c.md", "d.md")
    assert debt_adoptions(Git(repo), moved) == {"c.md": (first, "a.md"), "d.md": (first, "b.md")}
