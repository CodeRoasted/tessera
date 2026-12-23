"""A Registry whose numbers are given with no Ledger, and a fork's (AC-draft-a47165-13): it is judged all the same, no
answer reads the absence as a lost Ledger, its first recording creates it, and what a fork records binds the fork
alone. Nothing here reads a clock or the network."""

from __future__ import annotations

import pytest

from support.given import PLAIN, Given, findings, given, passes, ran, refused, told

AT = "text/4033-x.md"
SELF = "# Itself\n\nThe document that landed first with this number.\n"
UNRECORDED = "E-ENTRY-UNRECORDED"


def one_at_the_registry(answer) -> None:
    [finding] = findings(answer)
    assert answer.code == 1 and finding.code == UNRECORDED and "rfcs" in finding.message, told(answer)
    assert "E-ALLOC-ABSENT" not in told(answer)


def test_ac_draft_a47165_13_a_registry_with_no_ledger_is_judged(world):
    fixture = given(world, converge=False)
    fixture.land({AT: SELF})
    answer = fixture.check_merge(fixture.branch("pr", {"text/4034-y.md": PLAIN}))
    passes(answer)
    assert "E-ALLOC-ABSENT" not in told(answer)
    one_at_the_registry(fixture.check_main())
    for argv in (("status",), ("sync", "--plan"), ("brief", "RFC-1"), ("adopt", AT, "--plan")):
        assert "E-ALLOC-ABSENT" not in told(fixture.tessr(fixture.b, *argv)), argv
    assert fixture.shared() == {}


@pytest.mark.parametrize("command", [("init",), ("sync",), ("adopt", "--landed")], ids=["init", "sync", "landed"])
def test_ac_draft_a47165_13_the_first_recording_creates_the_ledger(world, command):
    fixture = given(world, converge=False)
    fixture.land({AT: SELF})
    answer = ran(fixture.tessr(fixture.on_main(fixture.a), *command), " ".join(command))
    assert "E-ALLOC-ABSENT" not in told(answer)
    assert sorted(fixture.rows()) == [1, 2, 4030, 4033]
    passes(fixture.check_main(), notices=0)


def forked(fixture) -> Given:
    """A fork made by `git clone --bare`, which holds the branches and no ref of Tessera's, and its clones."""
    world = fixture.world
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(fixture.remote), str(fork))
    assert world.remote_refs(fork) == {}
    return Given(world, fork, *(world.clone(fork, f"fork-{name}") for name in ("host", "A", "B")), "fork-")


@pytest.mark.parametrize("converged", [False, True], ids=["upstream-without", "upstream-with-a-ledger"])
def test_ac_draft_a47165_13_a_forks_check_answers_and_its_mint_is_refused(world, converged):
    fork = forked(given(world, converge=converged))
    fork.land({AT: SELF})
    passes(fork.check_merge(fork.branch("pr", {"text/4034-y.md": PLAIN})))
    one_at_the_registry(fork.check_main())
    answer = fork.tessr(fork.a, "mint", "rfcs", "Fork doc")
    assert answer.code == 1 and [item.code for item in findings(answer)] == ["E-MINT-GIVEN"], told(answer)
    assert fork.shared() == {}


@pytest.mark.parametrize("held", [True, False], ids=["held-upstream", "free-upstream"])
def test_ac_draft_a47165_13_what_a_fork_records_grants_nothing_upstream(world, held):
    fixture = given(world)
    fork = forked(fixture)
    fork.land({"text/4033-fork.md": PLAIN})
    fork.record()
    assert fork.rows()[4033][1] == "4033-fork.md"
    if held:
        fixture.land({AT: SELF})
        fixture.record()
    world.git(fixture.remote, "fetch", "-q", str(fork.remote), "refs/heads/main:refs/heads/theirs")
    answer = fixture.check_merge("theirs")
    if held:
        [finding] = refused(answer, ("E-ENTRY-TAKEN", "text/4033-fork.md"))
        assert AT in finding.message, finding
        return
    passes(answer, notices=1)
    fixture.merge("theirs")
    fixture.record()
    assert fixture.rows()[4033][1] == "4033-fork.md"
