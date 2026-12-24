"""The Ledger is gone and its owner types a `--floor` that is not above every number the plan reads: nothing is written, and
the `next:` names the number to pass, so that no line leads back to where the owner came from (ADR-13.2, AC-627)."""

from __future__ import annotations

import re

import pytest

from support.held import Held, claimed, numbers, three
from support.installed import ok
from support.paste import grammar_defects, paste_defects, printed_nexts
from support.recovery import shell
from support.stale import RESET, cloned, confirmed


def without_ledger(world, *also: str) -> tuple[Held, str, str]:
    """The Ledger gone, its last head a lost `DEC-9000`, `S`; with `also`, another lost head, which gave those numbers."""
    held = three(world, granted=True)
    s, other = held.lost(claimed(9000)), ""
    if also:
        assert numbers(held, len(also), cloned(world, held.remote, "c")) == list(also)
        held.fetched()
        other = held.head()
    held.set_to(None)
    held.fetched("--prune")
    return held, s, other


def raised(options: str) -> str:
    return (f"raise --floor above 9000, the greatest number this plan reads: tessr ledger reset adr {options} --floor <a "
            "number above 9000> --plan")


@pytest.mark.parametrize("floor", ["6", "9000"], ids=["below", "equal"])
def test_a_floor_not_above_every_number_read_writes_no_ledger(world, floor):
    # refs: AC-627, ADR-13.2
    held, s, _ = without_ledger(world)
    options = ("--include", s, "--floor", floor)
    plan = ok(world, held.b, *RESET, *options, "--plan")
    assert "nothing to reset: applying this plan is refused" in plan.out, plan.out
    digest = ok(world, held.b, *RESET, *options, "--plan", "--json").json()["digest"]
    refused = confirmed(world, held.b, digest, *options)
    assert refused.code == 1 and refused.error()["code"] == "E-RESET-CONFIRM", refused.out + refused.err
    assert held.head() is None


@pytest.mark.parametrize("floor", ["6", "9000"], ids=["below", "equal"])
def test_the_plan_and_the_apply_name_the_number_to_pass(world, floor):
    # refs: AC-627, ADR-13.2
    held, s, _ = without_ledger(world)
    options = ("--include", s, "--floor", floor)
    plan = ok(world, held.b, *RESET, *options, "--plan", "--json").json()
    refused = confirmed(world, held.b, plan["digest"], *options)
    line = raised(f"--include {s}")
    assert plan["next"] == [line] and refused.error()["next"] == line, (plan["next"], refused.error()["next"])
    assert paste_defects(line) == [] == grammar_defects(line, None), line


def test_the_line_keeps_every_option_typed(world):
    # refs: AC-627, ADR-13.2
    held, s, _ = without_ledger(world, "DEC-4", "DEC-5")
    [line] = ok(world, held.b, *RESET, "--include", s, "--unknown", "released", "--floor", "6", "--plan", "--json").json()["next"]
    assert line in (raised(f"--include {s} --unknown released"), raised(f"--unknown released --include {s}")), line


def test_from_the_refused_convergence_each_line_followed_leads_to_a_mint(world):
    # refs: AC-627, AC-draft-592518-1, ADR-2.2, ADR-13.2
    """The owner lost both heads, types a floor too low at first, and then the one that the line asks for."""
    held, s, other = without_ledger(world, "DEC-4", "DEC-5")
    [line] = printed_nexts(world.tessr(held.b, "setup", "converge").err)
    lost = re.match(r"if the ledger lost them: (tessr .+?); if they were taken back", line)[1]
    assert f"--include {s}" in lost and f"--include {other}" in lost, line
    low = re.sub(r"<a number above [^>]+>", "6", lost)
    refused = shell(world, held.b, low).stdout
    again = re.search(r"raise --floor above (\d+), [^:]+: (tessr .+)$", refused, re.M)
    assert again, f"no line names the number to pass:\n{refused}"
    above, command = again.groups()
    high = re.sub(r"<a number above [^>]+>", str(int(above) + 1), command)
    [digest] = re.findall(r"^digest:? ([0-9a-f]{16})$", shell(world, held.b, high).stdout, re.M)
    shell(world, held.b, high.replace("--plan", f"--confirm adr --digest {digest}"))
    assert numbers(held, 1, cloned(world, held.remote, "fresh")) == ["DEC-9002"]
    assert numbers(held, 1) == ["DEC-9003"]
