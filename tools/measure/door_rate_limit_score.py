#!/usr/bin/env python3
"""Gate G9's scorer: the most door tool calls of each recorded session in any 60 s and any 10 s window, and the default
of `mcp.max_calls_per_minute` they propose.

Usage: python3 tools/measure/door_rate_limit_score.py <call log>... [--json <path>]

Each argument is a call log the door wrote (`TESSR_MCP_CALL_LOG`, one JSON line per served `tools/list` and
`tools/call`). A session is one door process, the log lines sharing one `session` id, whichever file holds them. A
window is half-open on the door's monotonic clock: the calls whose `t_ns` lie in [t, t + W), the count the rate limit
of UGD-6 S2 compares with its limit, so only `tools/call` lines count; `tools/list` lines are reported apart. A
session counts toward the gate when it served at least 20 tool calls; the gate needs at least 10 such sessions. The
default is twice the largest 60 s count of a counted session, rounded up to a multiple of 10; above 6 000 the
range is revisited before the build.
"""

import argparse
import json
import math
import sys
from pathlib import Path

NS_PER_SECOND = 1_000_000_000
WINDOWS_SECONDS = (60, 10)
MIN_CALLS = 20
MIN_SESSIONS = 10
DEFAULT_FACTOR = 2
DEFAULT_STEP = 10
RANGE_MAX = 6000
FIELDS = {"t_ns", "session", "era", "kind", "tool", "outcome", "bytes"}


def most_in_window(times, width_ns):
    """The most timestamps of the sorted `times` in any half-open window of `width_ns`."""
    best, start = 0, 0
    for end, moment in enumerate(times):
        while moment - times[start] >= width_ns:
            start += 1
        best = max(best, end - start + 1)
    return best


def read_logs(paths):
    sessions = {}
    for path in paths:
        for number, line in enumerate(path.read_bytes().splitlines(), 1):
            record = json.loads(line)
            if set(record) != FIELDS or record["kind"] not in ("call", "list"):
                sys.exit(f"{path}:{number}: not a call-log line: fields {sorted(record)}, kind {record.get('kind')!r}")
            sessions.setdefault(record["session"], []).append(record)
    return sessions


def score_session(records):
    calls = sorted(record["t_ns"] for record in records if record["kind"] == "call")
    lists = sum(1 for record in records if record["kind"] == "list")
    tools, outcomes = {}, {}
    for record in records:
        if record["kind"] == "call":
            tools[str(record["tool"])] = tools.get(str(record["tool"]), 0) + 1
            outcomes[record["outcome"]] = outcomes.get(record["outcome"], 0) + 1
    span = (calls[-1] - calls[0]) / NS_PER_SECOND if calls else 0.0
    result = {"calls": len(calls), "lists": lists, "eras": sorted({str(record["era"]) for record in records}),
              "span_seconds": round(span, 3), "tools": tools, "outcomes": outcomes,
              "reply_bytes": sum(record["bytes"] or 0 for record in records),
              "counted": len(calls) >= MIN_CALLS}
    for seconds in WINDOWS_SECONDS:
        result[f"max_{seconds}s"] = most_in_window(calls, seconds * NS_PER_SECOND)
    return result


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return {"count": len(ordered), "min": ordered[0], "median": ordered[(len(ordered) - 1) // 2],
            "max": ordered[-1]}


def score(paths):
    sessions = {session: score_session(records) for session, records in sorted(read_logs(paths).items())}
    counted = {session: value for session, value in sessions.items() if value["counted"]}
    largest = max((value["max_60s"] for value in counted.values()), default=None)
    default = None if largest is None else math.ceil(DEFAULT_FACTOR * largest / DEFAULT_STEP) * DEFAULT_STEP
    return {"gate": "G9", "logs": [str(path) for path in paths], "sessions": sessions,
            "counted_sessions": len(counted), "min_calls": MIN_CALLS, "min_sessions": MIN_SESSIONS,
            "enough_sessions": len(counted) >= MIN_SESSIONS,
            "max_60s_distribution": distribution([value["max_60s"] for value in counted.values()]),
            "max_10s_distribution": distribution([value["max_10s"] for value in counted.values()]),
            "largest_max_60s": largest, "proposed_default": default,
            "range_revisited": default is not None and default > RANGE_MAX}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("logs", type=Path, nargs="+")
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    text = json.dumps(score(args.logs), indent=2, sort_keys=True)
    if args.json is not None:
        args.json.write_text(text + "\n", "utf-8")
    print(text)


if __name__ == "__main__":
    main()
