"""`--preflight PLAN`: of the collected tests, run those that carry a mark of `support.reads` and those that PLAN
names, in PLAN's order, and the marked tests it does not know after them; `--preflight-part K/N`: only the K-th of N
parts of them, so N machines share one preflight. PLAN is JSON that tools/suite.py writes: `named`, the test functions
in by name, `order`, the place of each known one, first to last, and `seconds`, what each takes. The mark selects by
itself, so a new test that reads the repository joins with no list to edit.

A part is cut by cost, whole functions at a time (`support.shards.spread`), so it depends on the plan and the collection
alone. The tests of a file that shares one costly build (`support.order.WHOLE_FILES`, `SHARED`) go to one part and,
under pytest-xdist's `--dist loadgroup`, to one worker, which builds it once. The tests marked `slow` go to one part
too, and are charged as `ALONE` times their seconds, since the runner does nothing else meanwhile."""

from __future__ import annotations

import collections
import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from support.order import WHOLE_FILES, Item
from support.reads import MARK, SCRIPTS_MARK
from support.shards import parsed, spread

OPTION = "--preflight"
PART = "--preflight-part"
SHARED = ("tests/system/test_dogfood.py",)
"""The files, beside `WHOLE_FILES`, whose tests share a build: a clone of this repository with its ledgers."""
LATER = ("tests/system/test_validator.py", "tests/system/test_validator_attack.py")
"""The files whose tests, marked or changed, run in their part alone: each plays whole workflows of the validator for up to
minutes, over 50 minutes of one worker together, and they would take more than the preflight's whole time."""
SLOW = "slow"
ALONE = 5
"""The workers that a hosted runner has, which a serial test leaves idle, and one for the collection of its own run."""
UNKNOWN = 2
"""The seconds of a test that the plan does not know: the mean of a test, about."""


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(OPTION, metavar="PLAN", default=None, type=Path,
                     help="run the tests that read this repository, by their marks, and those PLAN names, in its order")
    parser.addoption(PART, metavar="K/N", default=(1, 1), type=parsed,
                     help="run only the K-th (1 to N) of N parts of the preflight")


def function(nodeid: str) -> str:
    return nodeid.partition("[")[0]


def group(nodeid: str) -> str | None:
    """The file of a test whose file goes whole to one worker, else None."""
    path = nodeid.partition("::")[0]
    return path if path in WHOLE_FILES or path in SHARED else None


def planned(items: Sequence[Item], taken: set[str], order: Sequence[str], seconds: Mapping[str, float],
            slow: set[str], part: tuple[int, int]) -> list[Item]:
    """The items of the functions `taken`, in `order`, then as collected: those of `part`, none of a file of `LATER`."""
    ranks = {test: rank for rank, test in enumerate(order)}
    kept = [item for item in items if function(item.nodeid) in taken and item.nodeid.partition("::")[0] not in LATER]

    def unit(item: Item) -> str:
        return SLOW if function(item.nodeid) in slow else group(item.nodeid) or function(item.nodeid)

    costs: dict[str, float] = collections.defaultdict(float)
    for test, item in {function(item.nodeid): item for item in kept}.items():
        costs[unit(item)] += seconds.get(test, UNKNOWN) * (ALONE if test in slow else 1)
    where = spread(list(costs.items()), part[1])
    return sorted((item for item in kept if where[unit(item)] == part[0] - 1),
                  key=lambda item: ranks.get(function(item.nodeid), len(ranks)))


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """First, so a `-m` selection cuts the part afterwards and pytest-xdist reads the groups given here."""
    path = config.getoption(OPTION)
    if path is None:
        return
    plan = json.loads(path.read_text("utf-8"))
    holding = {mark: {function(item.nodeid) for item in items if item.get_closest_marker(mark)}
               for mark in (MARK, SCRIPTS_MARK, SLOW)}
    kept = planned(items, holding[MARK] | holding[SCRIPTS_MARK] | set(plan["named"]), plan["order"], plan["seconds"],
                   holding[SLOW], config.getoption(PART))
    held = {id(item) for item in kept}
    config.hook.pytest_deselected(items=[item for item in items if id(item) not in held])
    items[:] = kept
    for item in items:
        if name := group(item.nodeid):
            item.add_marker(pytest.mark.xdist_group(name.rpartition("/")[2]))
