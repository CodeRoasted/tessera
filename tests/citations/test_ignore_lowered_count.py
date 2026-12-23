"""A branch that lowers an ignored finding's count is judged with its own, lower count (ADR-11.2)."""

from __future__ import annotations

from support.installed import findings, installed, land
from support.world import write_lf

LIST = ('schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "page.md"\naddress = "DEC-41"\ncount = {count}\n'
        'reason = "The former numbering, quoted."\n')


def test_a_count_a_branch_lowers_ignores_no_more_than_it_says(world):
    # refs: AC-122, ADR-11.2
    repo, _ = installed(world)
    write_lf(repo / "page.md", "It was DEC-41.\n\nThen DEC-41 again.\n")
    write_lf(repo / ".tessera/ignore.toml", LIST.format(count=2))
    land(world, repo, "Two quotations, ignored")
    world.git(repo, "checkout", "-q", "-b", "fewer")
    write_lf(repo / ".tessera/ignore.toml", LIST.format(count=1))
    write_lf(repo / "other.md", "Another change.\n")
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == [("E-CITE-UNKNOWN", "page.md")], judged.out
