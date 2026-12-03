"""Proof of support.shards: the N slices `--shard` cuts from one selection are disjoint and together are the selection,
each in collection order; a test's slice does not depend on the order of the collection, and adding a test outside
`LONGEST` moves no other; the longest tests are dealt evenly; a malformed `K/N` is refused. Determinism: pure
functions of the item list."""

from __future__ import annotations

import argparse
from types import SimpleNamespace

import pytest

from support.order import LONGEST
from support.shards import cut, parsed, slice_of


def items(names: list[str]) -> list[SimpleNamespace]:
    return [SimpleNamespace(nodeid=name) for name in names]


COLLECTED = [f"tests/a/test_{n}.py::test_{n}[{n % 3}]" for n in range(1000)]
COLLECTED[10:10] = [*LONGEST[::-1], f"{LONGEST[5]}[other]"]


@pytest.mark.parametrize("count", [1, 2, 4, 6, 7])
def test_the_slices_are_disjoint_and_together_the_selection_in_its_order(count):
    original = items(COLLECTED)
    seen: list[str] = []
    for index in range(1, count + 1):
        kept, left = cut(original, (index, count))
        names = {item.nodeid for item in kept}
        assert [item.nodeid for item in kept] == [name for name in COLLECTED if name in names]
        assert sorted(item.nodeid for item in [*kept, *left]) == sorted(COLLECTED)
        assert kept or count > len(COLLECTED)
        seen += [item.nodeid for item in kept]
    assert sorted(seen) == sorted(COLLECTED)


@pytest.mark.parametrize("count", [2, 6])
def test_a_slice_depends_on_no_order_and_a_new_test_moves_no_other(count):
    slices = slice_of(items(COLLECTED), count)
    assert slice_of(items(COLLECTED[::-1]), count) == slices
    grown = slice_of(items([*COLLECTED, "tests/b/test_new.py::test_new"]), count)
    assert {name: grown[name] for name in COLLECTED} == slices


@pytest.mark.parametrize("count", [2, 4, 6])
def test_the_longest_tests_are_dealt_evenly(count):
    slices = slice_of(items(COLLECTED), count)
    longest = [name for name in COLLECTED if name.partition("[")[0] in LONGEST]
    shares = [sum(1 for name in longest if slices[name] == index) for index in range(count)]
    assert max(shares) - min(shares) <= 1, shares


@pytest.mark.parametrize("value", ["0/3", "4/3", "3", "1/0", "a/b", "-1/2", "1/2/3", " 1/2"])
def test_a_malformed_shard_is_refused(value):
    with pytest.raises(argparse.ArgumentTypeError):
        parsed(value)


def test_a_well_formed_shard_is_read():
    assert parsed("1/1") == (1, 1) and parsed("6/6") == (6, 6) and parsed("10/12") == (10, 12)
