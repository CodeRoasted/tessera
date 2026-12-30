"""Proof of support.shards: the N slices `--shard` cuts from one selection are disjoint and together are the selection,
each in collection order; a test's slice does not depend on the order of the collection, and adding a test outside
`LONGEST` moves no other; the longest tests and the files of `WHOLE_FILES` are dealt evenly by
their recorded seconds, each such file in one slice; the slow tests are dealt whole by theirs, a new one with no
edit, and every slow part is a part of the workflow; a malformed `K/N` is refused. Determinism: pure
functions of the item list."""

from __future__ import annotations

import argparse
import json
import re
from types import SimpleNamespace

import pytest

from support.actions import loaded
from support.expressions import filled
from support.order import LONGEST, SLOWEST, WHOLE_FILES
from support.shards import cut, costly, parsed, slice_of, slow_slices
from support.world import REPO


def items(names: list[str]) -> list[SimpleNamespace]:
    return [SimpleNamespace(nodeid=name) for name in names]


COLLECTED = [f"tests/a/test_{n}.py::test_{n}[{n % 3}]" for n in range(1000)]
COLLECTED[10:10] = [*reversed(LONGEST), f"{list(LONGEST)[5]}[other]"]
COLLECTED[500:500] = [f"{path}::test_{n}[{n}]" for path in WHOLE_FILES for n in range(5)]


@pytest.mark.parametrize("count", [1, 2, 4, 6, 8, 14])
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


@pytest.mark.parametrize("count", [2, 8])
def test_a_slice_depends_on_no_order_and_a_new_test_moves_no_other(count):
    slices = slice_of(items(COLLECTED), count)
    assert slice_of(items(COLLECTED[::-1]), count) == slices
    grown = slice_of(items([*COLLECTED, "tests/b/test_new.py::test_new"]), count)
    assert {name: grown[name] for name in COLLECTED} == slices


@pytest.mark.parametrize("count", [2, 4, 5, 8, 14])
def test_the_costly_are_dealt_evenly_by_their_seconds(count):
    slices = slice_of(items(COLLECTED), count)
    held = [0] * count
    for name, cost in costly(items(COLLECTED)):
        held[slices[name if "::" in name else f"{name}::test_0[0]"]] += cost
    assert max(held) - min(held) <= max([*LONGEST.values(), *WHOLE_FILES.values()]), held


@pytest.mark.parametrize("count", [1, 2, 5, 8])
def test_a_whole_file_lies_in_one_slice(count):
    slices = slice_of(items(COLLECTED), count)
    for path in WHOLE_FILES:
        assert len({slices[name] for name in COLLECTED if name.startswith(path + "::")}) == 1, path


def test_no_longest_test_is_of_a_whole_file():
    assert not [name for name in LONGEST if name.partition("::")[0] in WHOLE_FILES]


@pytest.mark.parametrize("value", ["0/3", "4/3", "3", "1/0", "a/b", "-1/2", "1/2/3", " 1/2"])
def test_a_malformed_shard_is_refused(value):
    with pytest.raises(argparse.ArgumentTypeError):
        parsed(value)


def test_a_well_formed_shard_is_read():
    assert parsed("1/1") == (1, 1) and parsed("6/6") == (6, 6) and parsed("10/12") == (10, 12)


NEW = [f"tests/a/test_new.py::test_new[{n}]" for n in range(30)]


@pytest.mark.parametrize("count", [2, 4])
@pytest.mark.parametrize("new", [[], NEW], ids=["measured", "with-30-new"])
def test_the_slow_tests_are_dealt_whole_by_their_seconds(count, new):
    names = [*SLOWEST, *new]
    seen, held, mean = [], [], sum(SLOWEST.values()) // len(SLOWEST)
    for index in range(1, count + 1):
        kept, _ = cut(items(names), (index, count), slow=True)
        seen += [item.nodeid for item in kept]
        held.append(sum(SLOWEST.get(item.nodeid, mean) for item in kept))
    assert sorted(seen) == sorted(names)
    assert max(held) - min(held) <= max(mean, min(SLOWEST.values())), held
    assert slow_slices(items(names[::-1]), count) == slow_slices(items(names), count)


@pytest.mark.reads_repository
@pytest.mark.parametrize("leg, job", [("tests", "part"), ("tests-windows", "windows-part"), ("tests-macos", "macos-part")])
def test_the_workflow_runs_every_part_and_each_ends_before_its_job(leg, job):
    import yaml
    workflow = yaml.safe_load((REPO / f".github/workflows/{leg}.yml").read_text("utf-8"))
    env, part = workflow["env"], workflow["jobs"][job]
    parts = [json.loads(each) for each in re.findall(r"'(\[.*?\])'", part["strategy"]["matrix"]["part"])]
    slow = [f"slow-{n}" for n in range(1, int(env["SLOW_SHARDS"]) + 1)]
    assert parts == [slow, [*(str(n) for n in range(1, int(env["SHARDS"]) + 1)), *slow]], parts
    held = [name for name, each in workflow["jobs"].items() if {"SHARDS", "SLOW_SHARDS"} & set(each.get("env", {}))]
    assert not held, f"{held} count the parts apart from the workflow's own SHARDS and SLOW_SHARDS"
    assert int(env["PART_SECONDS"]) <= part["timeout-minutes"] * 60 - 600, "the words come before the job's limit"


@pytest.mark.reads_repository
@pytest.mark.parametrize("event, starts, real", [("schedule", None, True), ("workflow_dispatch", "real", True),
                                                 ("workflow_dispatch", "forked", False), ("pull_request", None, False),
                                                 ("push", None, False)])
def test_the_nightly_run_starts_every_process_for_real_and_a_pull_request_does_not(event, starts, real):
    """What a forked process hides (CONTRIBUTING.md) is seen each night: the harness reads the variable, whose empty
    text says no."""
    workflow = loaded((REPO / ".github/workflows/tests.yml").read_text("utf-8"))
    inputs = {} if starts is None else {"starts": starts}
    for name in ("TESSERA_TESTS_REAL_STARTS", "TESSERA_TESTS_EVERY_CASE"):
        said = filled(workflow["env"][name], {"github": {"event_name": event}, "inputs": inputs})
        assert said == ("1" if real else ""), name
        assert not any(name in str(job) for job in workflow["jobs"].values()), f"a job sets {name} anew"
