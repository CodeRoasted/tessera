"""`tessr registry move` of a Registry with no Entry stages its path alone: a dead link of the new folder was judged where it
stands before the move (site-links C7, section 2.4; `studies/adoption/designs/site-links-contract.md`, not minted)."""

from __future__ import annotations

from pathlib import Path

from support.sites import CONFIG, check, configuration, debt_of, found, nexts, ok, project, refused, shown, table
from support.world import World

NEW = "new/adr"
FILES = {f"{NEW}/0001-a.md": "# A\n\nSee [b](0002-b.md).\n", f"{NEW}/0002-b.md": "# B\n\nText.\n",
         f"{NEW}/0003-c.md": "# C\n\nSee [gone](gone.md).\n"}
DEAD = ("E-LINK-TARGET", f"{NEW}/0003-c.md:3:5")


def empty_registry(world: World, debt: list[str] | None) -> Path:
    """`adr` declared at `docs/adr`, holding no Entry, and three records in `new/adr`."""
    text = configuration(debt=debt).replace('path = "docs/adr"\n', 'path = "docs/adr"\nfile_name = "{n:04}-{title}.md"\n')
    return project(world, text, FILES)


def moved(world: World, repo: Path) -> None:
    before = table(repo)
    result = ok(world.tessr(repo, "registry", "move", "adr", "--path", NEW))
    before["registries"]["adr"]["storage"]["path"] = NEW
    assert table(repo) == before, f"the path alone changes:\n{shown(result)}"
    assert "check_links" not in result.out and nexts(result.err) == [], shown(result)
    assert world.git(repo, "diff", "--cached", "--name-only") == CONFIG


def test_a_file_listed_as_debt_stays_listed_and_the_commit_passes(world):
    """site-links C7."""
    listed = [f"{NEW}/0003-c.md"]
    repo = empty_registry(world, listed)
    assert found(check(world, repo, "default")) == []
    moved(world, repo)
    assert debt_of(repo) == listed
    world.git(repo, "commit", "-q", "-m", "the registry moved")


def test_a_file_not_listed_is_refused_before_the_move_and_after_it(world):
    """site-links C7: the move brings no finding, and hides none."""
    repo = empty_registry(world, None)
    assert found(check(world, repo, "default")) == [DEAD]
    moved(world, repo)
    assert DEAD in found(check(world, repo)) and DEAD in refused(world, repo)
