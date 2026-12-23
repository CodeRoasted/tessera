"""A committed Citation of a section of a draft, when the draft's sections shift before its number is granted.
ADR-34.2.11.1 accepts that such a Citation is retargeted with no finding."""

from __future__ import annotations

import pytest

from support.world import write_lf


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a draft's section keeps no identity before its grant, so a Citation of its item ends on another item and the "
    "check is green"))
def test_a_committed_citation_of_a_drafts_item_that_moved_is_refused_or_follows_it_through_the_grant(world):
    clone = world.clone(world.seeded_remote(), "clone")
    world.git(clone, "switch", "-q", "-c", "work")
    minted = world.tessr(clone, "mint", "dec", "Cache reads", "--provisional")
    assert minted.code == 0, minted.err
    draft, path = minted.out.split("\t")[:2]
    title = (clone / path).read_text("utf-8").rstrip("\n")
    write_lf(clone / path, f"{title}\n\n## Rules\n\n- Expire after an hour.\n")
    write_lf(clone / "notes.md", f"The expiry is {draft}.rules.1 there.\n")
    world.commit_all(clone, "a draft, and a citation of its first rule")
    write_lf(clone / path, f"{title}\n\n## Rules\n\n- Never cache a password.\n- Expire after an hour.\n")
    moved = world.tessr(clone, "check")
    world.tessr(clone, "sync")
    world.commit_all(clone, "the number is granted")
    landed = world.tessr(clone, "check", "--tree", "HEAD")
    cited = (clone / "notes.md").read_text("utf-8")
    assert moved.code != 0 or landed.code != 0 or ".rules.2 " in cited, f"every check is green and it reads: {cited}"
