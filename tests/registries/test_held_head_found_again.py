"""A held Ledger head that a grant must see, or must not obey, where one engine has already searched, or where the head took
back the number that it gave (ADR-2.2, *A Ledger head that git holds is on record too*)."""

from __future__ import annotations

import re

import pytest

from support.held import drafting, files, four, mint, notice, number, said, three, validated
from support.installed import CONFIGURATION, edit, land, ok
from support.world import write_lf


# -- one search is kept until the clone, or a store it borrows from, gains an object -----------------------------------

@pytest.mark.parametrize("packed", [False, True], ids=["loose", "packed"])
@pytest.mark.parametrize("borrows", ["absolute", "relative", "through another"])
def test_a_head_that_only_a_borrowed_store_gained_since_the_search_is_passed_over(world, borrows, packed):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    lender, gains = world.root / "lender.git", world.root / "gains.git"
    for store in (lender, gains):
        world.git(world.root, "clone", "-q", "--bare", held.remote.as_uri(), str(store))
    line = {"absolute": f"{gains.as_posix()}/objects", "relative": "../../../gains.git/objects",
            "through another": f"{lender.as_posix()}/objects"}[borrows]
    write_lf(lender / "objects/info/alternates", "../../gains.git/objects\n")
    write_lf(held.b / ".git/objects/info/alternates", f"{line}\n")
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    assert "DEC-4" in ok(world, held.b, "adopt", "docs/adr/loose.md", "--plan").out, "the search of this engine"
    four(held)
    s = held.head()
    world.git(gains, "fetch", "-q", held.remote.as_uri(), f"{held.ref}:refs/kept/s")
    if packed:
        world.git(gains, "gc", "-q")
    held.set_to(held.base)
    assert world.git(held.b, "cat-file", "-t", s) == "commit", "the premise: git reads S through what B borrows"
    planned, done = ok(world, held.b, "adopt", "docs/adr/loose.md", "--plan"), mint(held)
    assert "DEC-5" in planned.out, planned.out
    assert (number(done), said(done)) == ("DEC-5", [notice(s, "DEC-4")]), done.err


# -- a draft whose number the head gave, and then took back --------------------------------------------------------------

def test_a_draft_takes_a_new_number_where_the_head_that_gave_its_first_one_records_its_removal(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-16.2
    held = three(world, granted=True)
    edit(held.a / CONFIGURATION, "\n[registries.adr.storage]", 'lifetime = "temporary"\n\n[registries.adr.storage]')
    land(world, held.a, "The decisions are temporary")
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "origin", "work")

    def given_and_removed(at) -> None:
        validated(at, at.a)
        world.git(at.a, "add", "-A")
        world.git(at.a, "commit", "-q", "--no-verify", "-m", "The draft is validated")
        world.git(at.a, "switch", "-q", "main")
        world.git(at.a, "merge", "-q", "--no-ff", "-m", "It lands", "work")
        world.git(at.a, "push", "-q", "origin", "main")
        world.git(at.a, "rm", "-q", "docs/adr/DEC-4.md")
        land(world, at.a, "It is removed")
        assert "recorded removal DEC-4" in ok(world, at.a, "sync").out

    held.lost(given_and_removed)
    world.git(held.b, "pull", "-q", "--ff-only", "origin", "main")
    refused = mint(held)
    line = re.search(r'\[registries\.adr\.reused\] (4 = "\w+")', refused.err)
    assert line, refused.err
    with (held.b / CONFIGURATION).open("a", encoding="utf-8", newline="\n") as text:
        text.write(f"\n[registries.adr.reused]\n{line[1]}\n")
    land(world, held.b, "DEC-4 is declared as the refusal says")
    world.git(held.b, "switch", "-q", "work")
    validated(held, held.b)
    assert files(held.b) == ["DEC-5"]
