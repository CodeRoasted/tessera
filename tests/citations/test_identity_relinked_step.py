"""ADR-6.2: an Entry whose document moved and was rewritten in one commit, relinked in the working tree afterwards. Its
section's Citation is judged across that step before the `relink` line is committed as it is after."""

from __future__ import annotations

from support.landed import land, ran
from support.prefixes import ONE, PLAN, REWRITTEN, commit, prefixed, verdicts


def test_a_relink_not_yet_committed_hides_no_replaced_section(world):
    # refs: ADR-6.2, ADR-5.2, AC-draft-afeeb4-5
    """`check` was green while the line stood uncommitted, and refused the same tree once committed."""
    repo = prefixed(world, "See DEC-1.2 here.\n")
    world.git(repo, "rm", "-q", ONE)
    land(world, repo, {"docs/dec/one.md": REWRITTEN}, "Move and rewrite")
    ran(world.tessr(repo, "relink", "DEC-1", "docs/dec/one.md"))
    here = verdicts(world, repo)
    commit(world, repo)
    assert verdicts(world, repo, "--tree", "HEAD") == [("E-CITE-IDENTITY", f"{PLAN}:1:5", ())]
    assert here == [("E-CITE-IDENTITY", f"{PLAN}:1:5", ())]
