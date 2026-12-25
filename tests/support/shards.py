"""`--shard K/N`: run the K-th of N disjoint slices of the selected tests, so N machines share one run (the tests
workflow's parallel half). Each test's slice is decided by its node id and the selection alone, so the N slices of one
selection are disjoint and together are the selection, on any machine and in any order. The longest tests of
`support.order.LONGEST` and the files of `support.order.WHOLE_FILES` are dealt by their recorded seconds, the costliest
first, each to the slice that holds the least so far; such a file goes whole to its slice, so its shared fixture is
built in one part of the run and not in all; every other test goes to the slice its node id's sha256 names. Adding or
removing a test that `LONGEST` does not name moves no other.

A selection of slow tests alone (`-m slow`) is dealt whole by its seconds (`support.order.SLOWEST`), since a few tests of
minutes would fall unevenly by their node ids.

The slice is cut after a `-m` or `-k` selection and before the tests are dealt to pytest-xdist's workers
(tests/conftest.py's `pytest_collection_modifyitems`); the tests left out are reported as deselected."""

from __future__ import annotations

import argparse
import hashlib
import re
from collections.abc import Sequence

import pytest

from support.order import LONGEST, SLOWEST, WHOLE_FILES, Item, listed

OPTION = "--shard"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(OPTION, metavar="K/N", default=None, type=parsed,
                     help="run only the K-th (1 to N) of N disjoint slices of the selected tests")


def parsed(value: str) -> tuple[int, int]:
    """`K/N` as (K, N), 1 <= K <= N; anything else refuses the command line."""
    found = re.fullmatch(r"([1-9][0-9]*)/([1-9][0-9]*)", value)
    if not found or int(found[1]) > int(found[2]):
        raise argparse.ArgumentTypeError(f"K/N with 1 <= K <= N, not {value!r}")
    return int(found[1]), int(found[2])


def spread(costs: Sequence[tuple[str, int]], count: int) -> dict[str, int]:
    """Each name's slice, 0 to `count` - 1: the costliest first, each to the slice that holds the least so far."""
    held, where = [0] * count, {}
    for name, cost in sorted(costs, key=lambda each: (-each[1], each[0])):
        where[name] = held.index(min(held))
        held[where[name]] += cost
    return where


def costly(items: Sequence[Item]) -> list[tuple[str, int]]:
    """What is dealt by its cost: every file of `WHOLE_FILES` and every test of `LONGEST` among `items`."""
    longest = [(item.nodeid, LONGEST[name]) for item in items if (name := listed(item.nodeid))]
    return [*WHOLE_FILES.items(), *longest]


def slice_of(items: Sequence[Item], count: int) -> dict[str, int]:
    """Each item's slice, 0 to `count` - 1, by node id."""
    dealt = spread(costly(items), count)
    slices = {}
    for item in items:
        path = item.nodeid.partition("::")[0]
        named = dealt.get(path, dealt.get(item.nodeid))
        slices[item.nodeid] = named if named is not None else (
            int.from_bytes(hashlib.sha256(item.nodeid.encode()).digest()[:8], "big") % count)
    return slices


def slow_slices(items: Sequence[Item], count: int) -> dict[str, int]:
    """Each slow item's slice, 0 to `count` - 1, by its seconds; an item `SLOWEST` does not name counts as their mean."""
    mean = sum(SLOWEST.values()) // len(SLOWEST)
    named = {item.nodeid: listed(item.nodeid, SLOWEST) for item in items}
    return spread([(nodeid, SLOWEST[name] if name else mean) for nodeid, name in named.items()], count)


def cut(items: Sequence[Item], shard: tuple[int, int], slow: bool = False) -> tuple[list[Item], list[Item]]:
    """`items` split into those of the slice `shard` names, (K, N), and the others, each in collection order;
    `slow` when every item is marked so."""
    index, count = shard
    slices = (slow_slices if slow else slice_of)(items, count)
    kept = [item for item in items if slices[item.nodeid] == index - 1]
    return kept, [item for item in items if slices[item.nodeid] != index - 1]
