"""`--shard K/N`: run the K-th of N disjoint slices of the selected tests, so N machines share one run (the tests
workflow's parallel half). Each test's slice is decided by its node id and the selection alone, so the N slices of one
selection are disjoint and together are the selection, on any machine and in any order. The longest tests of
`support.order.LONGEST` are dealt one slice each in turn, longest first, so no slice runs two of them while another
runs none; every other test goes to the slice its node id's sha256 names, which adding or removing another test never
changes.

The slice is cut after a `-m` or `-k` selection and before the tests are dealt to pytest-xdist's workers
(tests/conftest.py's `pytest_collection_modifyitems`); the tests left out are reported as deselected."""

from __future__ import annotations

import argparse
import hashlib
import re
from collections.abc import Sequence

import pytest

from support.order import LONGEST, Item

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


def slice_of(items: Sequence[Item], count: int) -> dict[str, int]:
    """Each item's slice, 0 to `count` - 1, by node id."""
    ranks = {name: position for position, name in enumerate(LONGEST)}

    def rank(item: Item) -> int | None:
        return ranks.get(item.nodeid.partition("[")[0])

    longest = sorted((item for item in items if rank(item) is not None), key=lambda item: (rank(item), item.nodeid))
    slices = {item.nodeid: position % count for position, item in enumerate(longest)}
    for item in items:
        if item.nodeid not in slices:
            slices[item.nodeid] = int.from_bytes(hashlib.sha256(item.nodeid.encode()).digest()[:8], "big") % count
    return slices


def cut(items: Sequence[Item], shard: tuple[int, int]) -> tuple[list[Item], list[Item]]:
    """`items` split into those of the slice `shard` names, (K, N), and the others, each in collection order."""
    index, count = shard
    slices = slice_of(items, count)
    kept = [item for item in items if slices[item.nodeid] == index - 1]
    return kept, [item for item in items if slices[item.nodeid] != index - 1]
