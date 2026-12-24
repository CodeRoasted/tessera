"""Which Ledger commits that git holds in the clone count, where one witness alone tells it. One does that the clone's mark
leads to, though it shares no grant with the Ledger. Two count for nothing: a grant of the clone's own that the remote
refused, met by a later search of the objects, and a head whose end a purge recorded, met by a reset of the Ledger that was
started again and joined to what it was (ADR-2.2, *A Ledger head that git holds is on record too*)."""

from __future__ import annotations

import pytest

from support.held import Held, claimed, given, mint, notice, number, said, three, withdraw
from support.installed import installed, land, ok
from support.stale import RESET, applied, cloned
from support.world import write_lf


@pytest.mark.parametrize("granted", [True, False], ids=["B gave a number", "B never gave one"])
def test_a_refused_grant_of_this_clone_counts_for_nothing_when_the_objects_are_searched_again(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    hook = held.remote / "hooks/pre-receive"
    hook.parent.mkdir(exist_ok=True)
    write_lf(hook, "#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    refused = mint(held)
    assert refused.code != 0 and held.head() == held.base, refused.out + refused.err
    hook.unlink()
    (held.b / ".git/tessera/held.json").unlink()
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-4", []), "nobody was given the number that the remote refused"


def purged_then_joined(held: Held) -> None:
    """`adr` withdrawn, purged at `DEC-5` and declared again, its new Ledger joined to `DEC-3`, the head before `S`."""
    world, owner = held.world, cloned(held.world, held.remote, "owner")
    assert [number(mint(held, owner, title)) for title in ("Other", "Another")] == ["DEC-4", "DEC-5"]
    world.git(owner, "clean", "-qfd", "docs")
    world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    land(world, owner, "No decision is left")
    withdraw(owner)
    land(world, owner, "adr is withdrawn")
    plan = ok(world, owner, "ledger", "purge", "adr", "--plan", "--json").json()
    ok(world, owner, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"])
    world.git(owner, "revert", "--no-edit", "HEAD")
    world.git(owner, "push", "-q", "origin", "main")
    ok(world, owner, "setup", "converge")
    applied(world, owner, "--include", held.base, "--floor", "6")


def test_a_reset_asks_nothing_about_a_head_that_a_purge_ended(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True, notes=True)
    held.lost()
    purged_then_joined(held)
    held.world.git(held.b, "pull", "-q", "--ff-only", "origin", "main")
    held.fetched("--prune")
    held.holds()
    asked = world.tessr(held.b, *RESET, "--plan")
    assert asked.code == 0, "the purge recorded DEC-5, and the head of DEC-4 ended with it: " + asked.err


def test_a_reset_asks_about_a_head_that_the_mark_alone_leads_to(world):
    # refs: AC-draft-592518-1, ADR-2.2
    a, remote = installed(world, "a")
    b, c = cloned(world, remote, "b"), cloned(world, remote, "c")
    ok(world, b, "setup", "hooks")
    held = Held(world, remote, a, b, "")
    held.base = held.head()
    s = held.lost(given("DEC-1", "DEC-2"))
    assert number(mint(held, c, "Of C")) == "DEC-1", "the premise: C holds no S, and the Ledger goes on from its start"
    asked = world.tessr(b, *RESET, "--plan")
    assert asked.code == 1 and "error[E-RESET-HISTORY]" in asked.err, asked.out + asked.err
    assert f"DEC-2 in {s}" in asked.err, "S descends from B's mark, the Ledger's first commit, and shares no grant with C's"


def test_two_heads_that_gave_consecutive_numbers_are_each_named(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    first = held.lost()
    held.a = cloned(world, held.remote, "c")
    second = held.lost(claimed(5))
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-6", [notice(first, "DEC-4"), notice(second, "DEC-5")]), done.err


def test_a_head_whose_history_is_broken_hides_no_other(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    held.lost(claimed(5))
    held.a = cloned(world, held.remote, "c")
    broken = held.lost(given("DEC-4", "DEC-5"))
    before = world.git(held.b, "rev-parse", f"{broken}^")
    lost = held.b / ".git/objects" / before[:2] / before[2:]
    lost.chmod(0o644)
    lost.unlink()
    assert [number(mint(held, title=title)) for title in ("One more", "Another")] == ["DEC-4", "DEC-6"], \
        "the whole head still records DEC-5"
