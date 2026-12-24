"""No citing line that a rewritten work left wrong passes in silence, and none that is right is refused by the rule (ADR-6.2,
AC-draft-0b0003-1): random histories whose lines carry what their author meant (support/meant.py), through each way git
writes a work again, the hooks run by git. What the contract states as a limit is counted under its name; anything else
fails. A pull request plays a few histories of each operation, the slow part many."""

from __future__ import annotations

from collections import Counter

import pytest

from support.meant import FILES, OPERATIONS, History, Skipped, Twins, play
from support.rewritten import desk

QUICK, MANY = range(2, 5), range(100, 125)
SEEDS = [pytest.param(QUICK, id="quick"), pytest.param(MANY, id="many", marks=pytest.mark.slow)]
NEIGHBOUR = "limit: blame names the commit of a line alike"
ROW_OF_MAIN = "limit: a row alike of the default branch, the two sides holding as many, or the work bringing none"
EVERY_CHECK = "a repair that every check gives, told or not: rows alike"


def answered(here, *argv: str) -> dict:
    result = here.tessr("check", *argv, "--json")
    payload = result.json()
    assert "errors" in payload, f"check {' '.join(argv)} judged nothing: {result.out}{result.err}"
    return payload


def by_place(payload: dict) -> dict[str, tuple[str, str]]:
    return {error["location"]: (error["code"], error["expected"]) for error in payload["errors"]}


def judged(twins: Twins, history: History) -> Counter:
    """Every citing line of the history's tree, under the name of what was said of it; what no name covers fails."""
    here, seen = twins.here, Counter()
    lines = twins.lines()
    told = answered(here, "--tree", history.tree, *history.told)
    plain = answered(here, "--tree", history.tree, *(("--was", "main") if history.tree == "staged" else ()))
    found, green = by_place(told), by_place(plain)
    beside = told.get("rewritten", {})
    under = {(item["path"], number) for item in beside.get("alike", ()) for number in item["lines"]}
    defended = {item["location"] for item in beside.get("right", ())}
    for line in lines:
        finding, before = found.get(line.place), green.get(line.place)
        if line.right == line.address:
            if finding is None:
                assert before is None or line.place in defended, \
                    f"{history.operation}: {line} is right, check refuses it, {before}, and nothing says that it is right"
                seen["right"] += 1
                continue
            if finding == before or line.reworded:
                seen["right, and a question that every check asks" if finding == before else "right, its item reworded"] += 1
                continue
            what = "right, and refused by the rule"
        elif finding is not None:
            if finding[0] != "E-CITE-STALE" or line.right is None or finding[1] == line.right:
                seen["wrong, and refused"] += 1
                continue
            if finding == before:
                seen[EVERY_CHECK] += 1
                continue
            what = f"wrong, and repaired to {finding[1]}, wrong too"
        elif (line.path, line.line) in under:
            seen["wrong, and under a notice"] += 1
            continue
        else:
            what = "wrong, and nothing is said"
        if twins.credited_to_main(line, history.tree) and twins.rows_as_many(line, history.tree):
            seen[ROW_OF_MAIN] += 1
            continue
        alone_in_its_shape = line.path == FILES["said"]
        assert not alone_in_its_shape and twins.neighbour_credited(line.path), \
            f"{history.operation}: {line}: {what}; told {finding}, plain {before}, old {history.old}"
        seen[NEIGHBOUR] += 1
    return seen


def hook_agrees(twins: Twins, history: History) -> None:
    """The hook names the tip the branch had, and says what the told check finds and the plain one does not."""
    here = twins.here
    told, plain = (answered(here, "--tree", history.tree, *argv)["errors"] for argv in (
        history.told, ("--was", "main") if history.tree == "staged" else ()))
    known = {(error["code"], error["location"], error["next"]) for error in plain}
    due = {error["location"] for error in told if (error["code"], error["location"], error["next"]) not in known}
    printed = {line.split("]: ", 1)[1].split(": ", 1)[0] for line in history.printed if "error[" in line}
    assert printed == due, f"{history.operation}: the hook names {sorted(printed)}, the check {sorted(due)}: {history.printed}"
    word = {"amend": "amend", "squash": "squash", "two-squashes": "squash"}.get(history.operation, "rebase")
    for line in history.printed:
        if f"which your {word} of " in line:
            assert f"your {word} of {history.old[:12]} " in line, f"{history.operation}: not the old tip {history.old}: {line}"


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("seeds", SEEDS)
def test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused(world, seeds, operation):
    # refs: AC-draft-0b0003-1, AC-draft-0b0003-2, ADR-6.2
    twins, seen, wrongs = Twins(desk(world)), Counter(), []
    for seed in seeds:
        try:
            history = play(twins, seed, operation)
            seen += judged(twins, history)
            hook_agrees(twins, history)
            seen["histories"] += 1
        except Skipped:
            seen["skipped"] += 1
        except AssertionError as failed:
            wrongs.append(f"seed {seed}: {failed}")
    print(operation, dict(seen))
    assert not wrongs, "\n".join(wrongs)
    assert seen["histories"], f"git stopped at every history: {seen}"
    if len(seeds) > len(QUICK):
        assert seen["histories"] >= 6 and seen["wrong, and refused"] >= 5, f"the histories prove too little: {seen}"
