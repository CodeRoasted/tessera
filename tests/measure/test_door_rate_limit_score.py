"""G9: the scorer's window counter and its default rule. A window is half-open on the door's monotonic
clock, [t, t + W), the count UGD-6 S2's limit compares with; the default is twice the largest 60 s count of a
counted session, rounded up to a multiple of 10. The scorer is a measurement script, not a module of the package,
so it is loaded from its path."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from support.world import REPO, write_lf

SCORER = REPO / "tools" / "measure" / "door_rate_limit_score.py"
SECOND = 1_000_000_000


def load_scorer():
    spec = importlib.util.spec_from_file_location("door_rate_limit_score", SCORER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


door_rate_limit_score = load_scorer()

WINDOW_CASES = [
    ("no call", [], 10, 0),
    ("one call", [0], 10, 1),
    ("two calls exactly one width apart fall in two windows", [0, 10 * SECOND], 10, 1),
    ("two calls one nanosecond short of a width share a window", [0, 10 * SECOND - 1], 10, 2),
    ("simultaneous calls all count", [5 * SECOND] * 3, 10, 3),
    ("the densest window is not the first", [second * SECOND for second in (0, 20, 21, 22, 23, 40)], 10, 4),
    ("a window slides past its first call", [second * SECOND for second in (0, 11, 12, 15, 18, 20)], 10, 5),
    ("a width wider than the span holds every call", [second * SECOND for second in (0, 1, 2, 59)], 60, 4),
]


@pytest.mark.reads_repository
@pytest.mark.parametrize("label, times, width, expected", WINDOW_CASES, ids=[case[0] for case in WINDOW_CASES])
def test_g9_the_window_counter_is_half_open(label, times, width, expected):
    found = door_rate_limit_score.most_in_window(times, width * SECOND)
    assert found == expected, f"{label}: most calls of {times} (ns) in a [t, t + {width} s) window: " \
                              f"{found}, expected {expected}"


def write_log(path: Path, sessions: dict[str, list[tuple[str, int]]]) -> Path:
    lines = []
    for session, records in sessions.items():
        for kind, seconds in records:
            lines.append(json.dumps({"t_ns": seconds * SECOND, "session": session, "era": "modern", "kind": kind,
                                     "tool": None if kind == "list" else "brief", "outcome": "ok", "bytes": 100},
                                    sort_keys=True))
    write_lf(path, "\n".join(lines) + "\n")
    return path


@pytest.mark.reads_repository
def test_g9_the_default_doubles_the_largest_counted_minute_and_rounds_up(tmp_path):
    burst = [("list", 0)] * 40 + [("call", 0)] * 23 + [("call", 61)] * 2
    steady = [("call", second * 5) for second in range(30)]
    short = [("call", 0)] * 19
    log = write_log(tmp_path / "calls.jsonl", {"burst": burst, "steady": steady, "short": short})
    result = door_rate_limit_score.score([log])
    burst_score, steady_score = result["sessions"]["burst"], result["sessions"]["steady"]
    assert (burst_score["calls"], burst_score["lists"], burst_score["max_60s"]) == (25, 40, 23), \
        f"tools/list lines are reported apart and never counted: {burst_score}"
    assert (steady_score["max_60s"], steady_score["max_10s"]) == (12, 2), steady_score
    assert result["sessions"]["short"]["counted"] is False, "a session under 20 calls counts toward the gate"
    assert result["counted_sessions"] == 2 and result["enough_sessions"] is False, result
    assert (result["largest_max_60s"], result["proposed_default"]) == (23, 50), \
        f"2 x 23 = 46 rounds up to 50; found {result['largest_max_60s']} -> {result['proposed_default']}"
    assert result["range_revisited"] is False, result
