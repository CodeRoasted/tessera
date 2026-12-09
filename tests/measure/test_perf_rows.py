"""The row harness's scorer: the nearest-rank 95th percentile, a row's verdict against ADR-3.2's 2 s budget (warm rows
only; a cold row is published as measured; a timed-out row is incomplete), and the before/after table. The harness is
a measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import importlib.util

import pytest

from support.world import REPO

SCRIPT = REPO / "tools" / "measure" / "perf_rows.py"


def load_script():
    spec = importlib.util.spec_from_file_location("perf_rows", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


perf_rows = load_script()


def row(timings, exits=None, errors=0, timed_out=None):
    exits = exits or [0] * len(timings)
    return {"ms": timings, "runs": [{"run": k, "exit": code, "errors": errors} for k, code in enumerate(exits)],
            "timed_out": timed_out}


def result(label, rows, head="a" * 40):
    return {"label": label, "head": head, "load_before": "1.00", "load_after": "2.00", "rows": rows}


@pytest.mark.reads_repository
@pytest.mark.parametrize("samples, expected", [
    ([5.0], 5.0),
    ([float(k) for k in range(1, 21)], 19.0),
    ([float(k) for k in range(20, 0, -1)], 19.0),
    ([1.0, 2.0, 3.0, 4.0, 5.0], 5.0),
    ([float(k) for k in range(1, 11)], 10.0),
    ([float(k) for k in range(1, 101)], 95.0),
])
def test_p95_is_the_nearest_rank(samples, expected):
    assert perf_rows.p95(samples) == expected, f"p95 of {samples} is {perf_rows.p95(samples)}, expected {expected}"


@pytest.mark.reads_repository
def test_p95_of_no_sample_refuses():
    with pytest.raises(ValueError):
        perf_rows.p95([])


@pytest.mark.reads_repository
@pytest.mark.parametrize("name, timings, timed_out, verdict", [
    ("W", [1000.0] * 19 + [2500.0], None, "within"),
    ("W", [1000.0] * 18 + [2500.0] * 2, None, "over"),
    ("V", [2000.0] * 20, None, "within"),
    ("P", [2000.1] * 20, None, "over"),
    ("D", [2000.0] * 20, None, "within"),
    ("D", [1000.0] * 18 + [2000.1] * 2, None, "over"),
    ("D", [], {"run": 0, "after_s": 1800.0}, "incomplete"),
    ("D", [100.0], {"run": 1, "after_s": 1800.0}, "incomplete"),
    ("I", [12000.0] * 5, None, "measured"),
    ("I", [], {"run": 0, "after_s": 1800.0}, "incomplete"),
    ("C", [600000.0] * 2, None, "measured"),
    ("C", [], {"run": 0, "after_s": 1800.0}, "incomplete"),
])
def test_summary_verdict(name, timings, timed_out, verdict):
    found = perf_rows.summary(name, row(timings, timed_out=timed_out))
    assert found["verdict"] == verdict, f"{name} {timings[:3]}... timed out {timed_out}: {found}"


@pytest.mark.reads_repository
def test_summary_figures():
    found = perf_rows.summary("W", row([300.0, 100.0, 200.0], exits=[0, 1, 0], errors=2))
    assert (found["runs"], found["median_ms"], found["p95_ms"], found["exits"], found["errors"]) == \
        (3, 200.0, 300.0, [0, 1], [2]), found


@pytest.mark.reads_repository
def test_table_before_and_after():
    before = result("before", {"W": row([2100.0] * 20), "I": row([4000.0] * 5)})
    after = result("after", {"W": row([1050.0] * 20), "I": row([1000.0] * 5), "D": row([500.0] * 20)}, head="b" * 40)
    lines = perf_rows.table(before, after).splitlines()
    assert lines[0] == "# before at aaaaaaaaaaaa, load 1.00 -> 2.00" and lines[1].startswith("# after at bbbbbbbbbbbb")
    body = lines[4:]
    assert body == [
        "| W | 2100 | 2100 | 20 | 0 | 0 | over | 1050 | 1050 | 20 | 0 | 0 | within | 0.50 | 0.50 |",
        "| I | 4000 | 4000 | 5 | 0 | 0 | measured | 1000 | 1000 | 5 | 0 | 0 | measured | 0.25 | 0.25 |",
        "| D | - | - | - | - | - | - | 500 | 500 | 20 | 0 | 0 | within | - | - |",
    ], "\n".join(body)


@pytest.mark.reads_repository
def test_table_of_one_file():
    lines = perf_rows.table(result("only", {"V": row([600.0] * 20)})).splitlines()
    assert lines[-1] == "| V | 600 | 600 | 20 | 0 | 0 | within |", lines
