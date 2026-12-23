"""The driver of the wide tests: folders or files split into parts of about a minute, run in the lanes, counted together,
each failure run again alone and then on origin/main.

    python3 suite.py <commit> [--parts N] [--seconds S] [--main REV] [path...]

The paths default to tests/citations tests/config tests/registries. A part holds whole runs of neighbouring tests of one
file, by the times of an earlier run (`times.json`, kept beside this script; a test never timed counts for the mean).
Each build is a clone of its own under the trials, with the release tags and whole history that some tests read."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as xml
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lab import HERE, SOURCE, TRIALS, full, quiet

TIMES = HERE / "times.json"
PYTHON = "/home/user/venv/bin/python3"
PATHS = ["tests/citations", "tests/config", "tests/registries"]
GUESS = 3.0
"""Seconds of a test never timed: 46 minutes on 4 cores for some 3 500 tests."""


def clone(commit: str) -> Path:
    """A clone checked out at `commit`; it takes what the shared clone lacks, tags and older history, from GitHub."""
    path = TRIALS / "suite" / commit[:12]
    if not (path / ".ready").exists():
        shutil.rmtree(path, ignore_errors=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        quiet("git", "clone", "-q", "--no-checkout", f"file://{SOURCE}", str(path))
        quiet("git", "fetch", "-q", "origin", "+refs/remotes/origin/*:refs/remotes/source/*", cwd=path)
        quiet("git", "remote", "set-url", "origin", quiet("git", "remote", "get-url", "origin", cwd=SOURCE), cwd=path)
        shallow = quiet("git", "rev-parse", "--is-shallow-repository", cwd=path) == "true"
        done = subprocess.run(["git", "fetch", "-q", "--tags", *(["--unshallow"] if shallow else []), "origin"], cwd=path,
                              capture_output=True, encoding="utf-8")
        if done.returncode:
            print(f"NOTE: no whole history nor tags from the remote, tests that read them may fail: {done.stderr[:200]}")
        quiet("git", "checkout", "-q", "--detach", commit, cwd=path)
        (path / ".git/info/exclude").open("a").write(".ready\n")
        (path / ".ready").touch()
    return path


def env() -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": "src", "PYTHONDONTWRITEBYTECODE": "1"}


def collect(tree: Path, paths: list[str]) -> list[str]:
    done = subprocess.run([PYTHON, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *paths], cwd=tree,
                          env=env(), capture_output=True, encoding="utf-8")
    found = [line for line in done.stdout.splitlines() if "::" in line and not line.startswith(("ERROR", " "))]
    if done.returncode:
        raise SystemExit(f"the tests do not collect, exit {done.returncode}:\n{done.stdout[-1500:]}{done.stderr[-500:]}")
    return found


def split(nodes: list[str], times: dict[str, float], parts: int | None, seconds: float) -> list[list[str]]:
    cost = [times.get(node, GUESS) for node in nodes]
    target = max(sum(cost) / parts if parts else seconds, max(cost))
    out, now, load = [], [], 0.0
    for node, one in zip(nodes, cost):
        if now and load + one > target:
            out.append(now)
            now, load = [], 0.0
        now.append(node)
        load += one
    return out + [now] if now else out


def run(tree: Path, nodes: list[str], tag: str) -> dict[str, tuple[str, float, str]]:
    """Each node's outcome, its time and the head of its failure, from one lane. A part that ended with no report, as
    one cut at the lane's 15 minutes, gives `lost` for each."""
    with tempfile.TemporaryDirectory() as scratch:
        listed, report = Path(scratch) / "nodes", Path(scratch) / "report.xml"
        listed.write_text("\n".join(nodes))
        done = subprocess.run(["/home/user/lab/slot", "part", PYTHON, "-m", "pytest", "-q", "--tb=short", "-p",
                               "no:cacheprovider", "--basetemp", f"{scratch}/tmp", "-o", "junit_family=xunit1",
                               f"--junitxml={report}", f"@{listed}"], cwd=tree, env=env(), capture_output=True,
                              encoding="utf-8")
        log = TRIALS / "suite" / f"{tree.name}-{tag}.log"
        log.write_text(done.stdout + done.stderr)
        out = {node: ("lost", 0.0, f"exit {done.returncode}, see {log}") for node in nodes}
        if not report.exists():
            return out
        by_name: dict[str, tuple] = {}
        for case in xml.parse(report).getroot().iter("testcase"):
            bad = case.find("failure") if case.find("failure") is not None else case.find("error")
            skip = case.find("skipped")
            kind = "failed" if bad is not None else "passed"
            if skip is not None:
                kind = "xfailed" if skip.get("type") == "pytest.xfail" else "skipped"
            head = (bad.get("message") or "").splitlines()[:1] if bad is not None else []
            name = f"{case.get('file')}::{case.get('name')}"
            old = by_name.get(name)
            if old is None or kind == "failed":
                by_name[name] = (kind, float(case.get("time") or 0), head[0][:300] if head else "")
        for node in nodes:
            plain = re.sub(r"^([^:]+)::.*?([^:\[]+(?:\[.*\])?)$", r"\1::\2", node)
            found = by_name.get(node) or by_name.get(plain)
            if found:
                out[node] = found
        return out


def main() -> int:
    ask = argparse.ArgumentParser()
    ask.add_argument("commit")
    ask.add_argument("--parts", type=int)
    ask.add_argument("--seconds", type=float, default=50)
    ask.add_argument("--main", default="origin/main")
    ask.add_argument("paths", nargs="*")
    said = ask.parse_args()
    commit, begun = full(said.commit), time.monotonic()
    tree = clone(commit)
    times = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    nodes = collect(tree, said.paths or PATHS)
    parts = split(nodes, times, said.parts, said.seconds)
    print(f"{commit[:12]}: {len(nodes)} tests in {len(parts)} parts", flush=True)
    outcomes: dict[str, tuple[str, float, str]] = {}
    with ThreadPoolExecutor(len(parts)) as pool:
        for found in pool.map(lambda pair: run(tree, pair[1], f"part{pair[0]}"), enumerate(parts)):
            outcomes |= found
    TIMES.write_text(json.dumps({**times, **{n: round(v[1], 2) for n, v in outcomes.items() if v[0] == "passed"}}, indent=0))
    counts: dict[str, int] = {}
    for kind, _, _ in outcomes.values():
        counts[kind] = counts.get(kind, 0) + 1
    print("merged: " + ", ".join(f"{n} {kind}" for kind, n in sorted(counts.items()))
          + f"; {len(outcomes)} of {len(nodes)} tests accounted for; {time.monotonic() - begun:.0f} s", flush=True)
    red = [node for node, (kind, _, _) in outcomes.items() if kind in ("failed", "lost")]
    if not red:
        return int(len(outcomes) != len(nodes))
    alone: dict = {}
    with ThreadPoolExecutor(8) as pool:
        for found in pool.map(lambda pair: run(tree, [pair[1]], f"alone{pair[0]}"), enumerate(red)):
            alone |= found
    base = full(said.main)
    there = clone(base)
    files = sorted({node.split("::")[0] for node in red if (there / node.split("::")[0]).exists()})
    known = set(collect(there, files)) if files else set()
    shared = [node for node in red if node in known]
    before: dict = {}
    with ThreadPoolExecutor(8) as pool:
        for found in pool.map(lambda pair: run(there, [pair[1]], f"main{pair[0]}"), enumerate(shared)):
            before |= found
    fresh = 0
    for node in red:
        there_kind = before[node][0] if node in before else "not a test there"
        new = alone[node][0] != "passed" and there_kind != "failed"
        fresh += new
        print(f"{'RED HERE' if new else 'red'} {node}\n    in its part: {outcomes[node][0]}; alone: {alone[node][0]}; "
              f"on {said.main} {base[:12]}: {there_kind}\n    {alone[node][2] or outcomes[node][2]}")
    print(f"{len(red)} red, {fresh} of them red alone and not failing on {said.main}; {time.monotonic() - begun:.0f} s")
    return 1


if __name__ == "__main__":
    sys.exit(main())
