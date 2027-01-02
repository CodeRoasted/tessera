"""A text that a Ledger recorded and that no commit holds: the title that it hides is told where that title alone could say
whose a document is (ADR-29.2.5, ADR-5.2)."""

from __future__ import annotations

from pathlib import Path

from support.installed import installed, land, ok
from support.stale import cloned
from support.world import Result, World, write_lf

UNREAD = ("tessr: notice[unread]: DEC-1: a text that its ledger recorded is not in this clone, so its title was not "
          "compared")
RECORDED = "# Depot\n\nThe text that the relink recorded, and no commit holds.\n"


def staged(world: World, repo: Path) -> Result:
    return world.tessr(repo, "check", "--tree", "staged")


def notices(result: Result) -> list[str]:
    return [line for line in result.err.splitlines() if "notice[unread]" in line]


def exchanged(world: World, repo: Path) -> None:
    """The two pages change names, each with its title and with no other line of its own."""
    write_lf(repo / "docs/adr/other.md", "# Depot\n\nWritten anew, of sun and moon.\n")
    write_lf(repo / "docs/adr/third.md", "# Queue\n\nAll other words, of sea and land.\n")
    world.git(repo, "add", "-A")


def test_a_recorded_text_that_the_clone_lacks_is_told_where_its_title_alone_could_decide(world):
    # refs: AC-638, ADR-29.2.5, ADR-5.2
    """`DEC-1` was given under the title `Cache`, then recorded at a new name under `Depot`, in the author's clone alone: its
    first commit holds other words below that title. Another clone is told what it could not compare, and with the text its
    answer is the author's."""
    author, remote = installed(world, "author")
    for name, title in (("old", "Cache"), ("other", "Queue")):
        write_lf(author / f"docs/adr/{name}.md", f"# {title}\n\nThe first words of {title.lower()}.\n")
        ok(world, author, "adopt", f"docs/adr/{name}.md")
    (author / "docs/adr/old.md").unlink()
    write_lf(author / "docs/adr/third.md", RECORDED)
    ok(world, author, "relink", "DEC-1", "docs/adr/third.md", "--now")
    write_lf(author / "docs/adr/third.md", "# Depot\n\nThe words that land, edited since.\n")
    land(world, author, "Two pages")
    other = cloned(world, remote, "other")
    untouched = staged(world, other)
    assert (untouched.code, notices(untouched)) == (0, []), "nothing is asked of the title: it is not told"
    for repo in (author, other):
        exchanged(world, repo)
    wanted = staged(world, author)
    assert wanted.code == 1 and "tessr relink DEC-1 docs/adr/other.md" in wanted.err and notices(wanted) == [], wanted
    found = staged(world, other)
    assert "tessr relink DEC-1 docs/adr/other.md" not in found.err, "the premise: the title decides, and nothing else"
    assert (found.code, notices(found)) == (1, [UNREAD]), found.err
    write_lf(other / ".git/recorded", RECORDED)
    world.git(other, "hash-object", "-w", ".git/recorded")
    assert staged(world, other) == wanted
