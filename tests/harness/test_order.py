"""Proof of support.order: `dealt` deals the longest tests (`LONGEST`) across pytest-xdist's workers without dropping or
adding one, and every name `LONGEST` holds is a test that exists. Determinism: pure functions of the item list."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from support.order import LONGEST, WHOLE_FILES, dealt, listed
from support.world import REPO


def items(names: list[str]) -> list[SimpleNamespace]:
    return [SimpleNamespace(nodeid=name) for name in names]


COLLECTED = [f"tests/a/test_{n}.py::test_{n}" for n in range(1000)]
COLLECTED[10:10] = [*reversed(LONGEST), f"{list(LONGEST)[5]}[other]"]


@pytest.mark.parametrize("workers", [2, 3, 8])
def test_dealt_is_the_same_items_each_worker_slice_opens_with_its_share(workers):
    original = items(COLLECTED)
    ordered = dealt(original, workers)
    assert sorted(item.nodeid for item in ordered) == sorted(COLLECTED)
    assert dealt(list(reversed(original)), workers) != [] and dealt(original, workers) == ordered
    position, pending = 0, len(COLLECTED)
    named = [name for name in (item.nodeid for item in sorted(
        [item for item in original if listed(item.nodeid)],
        key=lambda item: list(LONGEST).index(listed(item.nodeid))))]
    for worker in range(workers):
        size = pending // (workers - worker)
        pending -= size
        share = named[worker::workers]
        assert [item.nodeid for item in ordered[position:position + len(share)]] == share
        position += size
    others = [item.nodeid for item in ordered if not listed(item.nodeid)]
    assert others == [name for name in COLLECTED if not listed(name)]


def test_dealt_survives_a_selection_smaller_than_the_list():
    assert sorted(item.nodeid for item in dealt(items(list(LONGEST)[:3]), 8)) == sorted(list(LONGEST)[:3])


def test_a_case_longest_names_leaves_its_test_s_other_cases_unlisted():
    case = next(name for name in LONGEST if "[" in name)
    assert listed(case) == case
    assert listed(case.partition("[")[0] + "[other]") is None


def test_every_name_in_longest_is_a_test_that_exists():
    for name in LONGEST:
        path, _, function = name.partition("[")[0].partition("::")
        assert f"def {function}(" in (REPO / path).read_text("utf-8"), name


def test_every_name_in_whole_files_is_a_file_that_exists():
    assert [name for name in WHOLE_FILES if not (REPO / name).is_file()] == []
