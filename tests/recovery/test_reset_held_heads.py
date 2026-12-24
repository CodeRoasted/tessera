"""Two clones whose git holds the same Ledger heads print one plan of a reset, and one digest (AC-104): however each came by
them, git's log of the view or its objects alone, and in whatever order (ADR-2.2, ADR-13.2)."""

from __future__ import annotations

from pathlib import Path

from support.held import Held, claimed, numbers, three
from support.installed import ok
from support.stale import RESET, cloned


def twins(world) -> tuple[Held, Path, str, str]:
    """B, and `twin`, which git gave the same heads and whose mark stands with B's: B's git keeps a log of its view from
    the start, `twin`'s never. The two heads that the remote's Ledger lost, `DEC-9000` and `DEC-4` to `DEC-5`."""
    held = three(world, granted=False)
    twin = cloned(world, held.remote, "twin")
    ok(world, twin, "setup", "hooks")
    world.git(held.b, "config", "core.logAllRefUpdates", "always")
    c = cloned(world, held.remote, "c")

    def both() -> None:
        for repo in (held.b, twin):
            held.fetched(repo=repo)

    claimed(9000)(held)
    wrong = held.head()
    both()
    held.set_to(held.base)
    both()
    assert numbers(held, 2, c) == ["DEC-4", "DEC-5"]
    good = held.head()
    both()
    held.set_to(held.base)
    both()
    logged = [world.git(repo, "log", "-g", "--format=%H", held.view, check=False) for repo in (held.b, twin)]
    assert wrong in logged[0] and wrong not in logged[1], "the premise: one log names the head and the other does not"
    return held, twin, wrong, good


def test_two_clones_that_hold_the_same_heads_print_one_plan_and_one_digest(world):
    # refs: AC-104, AC-draft-592518-1, ADR-13.2
    held, twin, wrong, good = twins(world)
    for options in (("--unknown", "released"), ("--include", good, "--unknown", "released"),
                    ("--include", wrong, "--include", good)):
        texts = [ok(world, repo, *RESET, *options, "--plan").out for repo in (held.b, twin)]
        plans = [ok(world, repo, *RESET, *options, "--plan", "--json").json() for repo in (held.b, twin)]
        assert texts[0] == texts[1], options
        for plan in plans:
            plan.pop("coordinate")
        assert plans[0] == plans[1] and plans[0]["digest"] in texts[0], (options, plans)


def test_two_clones_that_hold_the_same_heads_are_asked_one_question_and_one_that_holds_none_is_asked_nothing(world):
    # refs: AC-104, AC-draft-592518-1, ADR-2.2
    held, twin, wrong, good = twins(world)
    asked = [world.tessr(repo, *RESET, "--plan") for repo in (held.b, twin)]
    assert [one.code for one in asked] == [1, 1] and asked[0].err == asked[1].err, asked[0].err + asked[1].err
    assert wrong[:12] in asked[0].err and good[:12] in asked[0].err, asked[0].err
    ok(world, cloned(world, held.remote, "fresh"), *RESET, "--plan")
