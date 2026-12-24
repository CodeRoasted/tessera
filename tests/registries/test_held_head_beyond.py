"""The notice of a number passed over names all that its line would join: a head that records the lost `DEC-4` may record
a mistaken `DEC-9000` too, and `--include` joins both. Each of the three ways out that its `next:` gives is followed to the
next mint of every clone (ADR-2.2, *Passed over, never refused*)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.held import (Held, claimed, four, given, joining_some, mint, notice, number, passed, said, three)
from support.installed import ok
from support.paste import grammar_defects, paste_defects, printed_nexts
from support.recovery import shell
from support.stale import RESET, cloned

logs = pytest.mark.parametrize("granted", [True, False], ids=["B gave a number", "B never gave one"])


def runs(*pairs: tuple[str, str]) -> list[dict[str, str]]:
    return [{"first": first, "last": last} for first, last in pairs]


def four_then(*numbers: int):
    def give(held: Held) -> None:
        four(held)
        for one in numbers:
            claimed(one)(held)
    return give


@logs
def test_the_notice_and_its_line_name_the_greater_number_of_the_head(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost(four_then(9000))
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-5", [notice(s, "DEC-4", beyond="DEC-9000")]), done.err
    [line] = [one for one in printed_nexts(done.err) if "ledger reset" in one]
    assert line == joining_some(s) and paste_defects(line) == [] == grammar_defects(line, None), line


@logs
def test_the_notice_of_several_numbers_names_the_greater_one_too(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)

    def give(at: Held) -> None:
        given("DEC-4", "DEC-5", "DEC-6")(at)
        claimed(9000)(at)

    s = held.lost(give)
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-7", [notice(s, "DEC-4", "DEC-6", beyond="DEC-9000")]), done.err


@pytest.mark.parametrize("more, beyond", [
    ((9000,), [("DEC-9000", "DEC-9000")]),
    ((7, 9000, 9001), [("DEC-7", "DEC-7"), ("DEC-9000", "DEC-9001")]),
], ids=["one", "two runs"])
def test_the_json_lists_the_runs_of_greater_numbers(world, more, beyond):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    s = held.lost(four_then(*more))
    answer = ok(world, held.b, "mint", "adr", "Of B", "--json").json()
    assert answer["passed_over"] == [{**passed(s, "DEC-4"), "beyond": runs(*beyond)}], answer


def test_a_greater_number_is_named_first_as_beyond_then_passed_over_when_it_is_reached(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    s = held.lost(four_then(6))
    first, second = (ok(world, held.b, "mint", "adr", title, "--json").json() for title in ("One more", "Another"))
    assert (first["id"], first["passed_over"]) == ("DEC-5", [{**passed(s, "DEC-4"), "beyond": runs(("DEC-6", "DEC-6"))}])
    assert (second["id"], second["passed_over"]) == ("DEC-7", [passed(s, "DEC-6")]), "S records nothing above DEC-6"


# -- the three ways out -----------------------------------------------------------------------------------------------

ROUTES = re.compile("if the ledger lost them all, its owner joins them: (?P<all>.+); if some were taken back on purpose, its owner "
                    "joins the last commit before those, which this lists: (?P<some>.+); if all were, (?P<none>.+)")


def told(held: Held) -> dict[str, str]:
    """What the line that B's mint prints says to do in each of its three cases."""
    done = mint(held)
    assert number(done) == "DEC-5"
    [line] = [one for one in printed_nexts(done.err) if "ledger reset" in one]
    routes = ROUTES.fullmatch(line)
    assert routes, f"the line does not tell the three cases: {line}"
    return routes.groupdict()


def confirmed(held: Held, *options: str) -> dict:
    """The owner's reset with `options`, its plan read, then applied in B; the plan."""
    plan = ok(held.world, held.b, *RESET, *options, "--plan", "--json").json()
    ok(held.world, held.b, *RESET, *options, "--confirm", "adr", "--digest", plan["digest"])
    return plan


def next_of(held: Held, repo: Path) -> str:
    """The number `repo` is given next, or the code of its refusal."""
    done = mint(held, repo, "The next")
    if done.code == 0:
        return number(done)
    return re.search(r"error\[(E-[A-Z-]+)\]", done.err)[1]


def everywhere(held: Held) -> list[str]:
    """The next number of B, of a fresh clone and of A, whose mark is `S`, in this order."""
    return [next_of(held, repo) for repo in (held.b, cloned(held.world, held.remote, "fresh"), held.a)]


def test_all_were_lost_the_reset_as_printed_keeps_them_and_every_clone_goes_on(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True)
    s = held.lost(four_then(9000))
    command = told(held)["all"]
    assert "DEC-9000" in shell(world, held.b, command).stdout
    plan = confirmed(held, "--include", s)
    assert plan["kept"] == [f"DEC-{one}" for one in (1, 2, 3, 4, 5, 9000)], plan
    assert everywhere(held) == ["DEC-9001", "DEC-9002", "DEC-9003"]


def test_some_were_taken_back_the_commit_that_the_line_lists_is_joined_without_the_mistake(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    """A read `S`, whose mistake is taken back for good: it is refused, and needs a fresh clone, as the contract says."""
    held = three(world, granted=True)
    held.lost(four_then(9000))
    listed = [line.split(" ", 1) for line in shell(world, held.b, told(held)["some"]).stdout.splitlines()]
    assert listed[0][1].startswith("Adopt 1 in ") and listed[1][1].startswith("Mint DEC-4"), listed
    plan = confirmed(held, "--include", listed[1][0], "--unknown", "released")
    assert plan["kept"] == [f"DEC-{one}" for one in range(1, 6)] and "DEC-9000" not in str(plan["released"]), plan
    assert everywhere(held) == ["DEC-6", "DEC-7", "E-ALLOC-REGRESSION"]


def test_all_were_taken_back_and_nothing_is_run_the_numbers_go_on(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    held.lost(four_then(9000))
    assert told(held)["none"] == "nothing is left to do"
    assert everywhere(held) == ["DEC-6", "DEC-7", "E-ALLOC-REGRESSION"]
