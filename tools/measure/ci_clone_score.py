#!/usr/bin/env python3
"""Gate G7: score the CI clone timings printed by .github/workflows/ci-clone.yml.

Usage: python3 tools/measure/ci_clone_score.py <run log> [--json <path>]

The run log is `gh run view <run id> --log` saved to a file. A line is read when its step printed "G7 " first,
right after the log's timestamp; the runner's echo of a step's script also carries "G7 ", never first. `G7 env`
(the runner), `G7 size` (each subject's last checkout) and one `G7 subject=` line per timed run, written
by tools/measure/ci_clone_measure.sh. Durations are microseconds in the log and milliseconds here. The
median of an even count is the mean of the two middle values; the maximum is the largest value. A run
whose step was not measured carries `none` and is left out of that step's statistics, never counted as 0.
"""

import argparse
import json
import re
import statistics
import sys

DURATIONS = ("checkout_us", "boundary_us", "fetch_us", "check_us", "stop_us")
PRINTED = re.compile(r"\t\d{4}-\d\d-\d\dT[\d:.]+Z G7 (.*)$")


def fields(text):
    return dict(item.split("=", 1) for item in text.split())


def read(lines):
    env, sizes, runs = {}, {}, {}
    for line in lines:
        printed = PRINTED.search(line.rstrip("\n"))
        if printed is None:
            continue
        payload = printed.group(1).strip()
        if payload.startswith("env "):
            env = fields(payload[len("env "):])
        elif payload.startswith("size "):
            size = fields(payload[len("size "):])
            sizes[size.pop("subject")] = size
        elif payload.startswith("subject="):
            run = fields(payload)
            runs.setdefault(run["subject"], []).append(run)
    return env, sizes, runs


def score(runs):
    result = {}
    for subject, rows in sorted(runs.items()):
        numbers = [int(row["run"]) for row in rows]
        if numbers != list(range(1, len(rows) + 1)):
            sys.exit(f"{subject}: runs {numbers}, expected 1..{len(rows)} in order")
        summary = {"runs": len(rows)}
        for key in DURATIONS:
            values = [int(row[key]) / 1000 for row in rows if row[key] != "none"]
            name = key.removesuffix("_us") + "_ms"
            summary[name] = {"values": values}
            if values:
                summary[name]["median"] = round(statistics.median(values), 3)
                summary[name]["max"] = max(values)
        for key in ("default_ref", "fetch_exit", "check_exit", "ledgers", "head"):
            summary[key] = sorted({row[key] for row in rows})
        result[subject] = summary
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log")
    parser.add_argument("--json")
    arguments = parser.parse_args()
    with open(arguments.log, encoding="utf-8") as handle:
        env, sizes, runs = read(handle)
    if not runs:
        sys.exit(f"{arguments.log}: no G7 run line")
    report = {"env": env, "sizes": sizes, "subjects": score(runs)}
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if arguments.json:
        with open(arguments.json, "w", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
