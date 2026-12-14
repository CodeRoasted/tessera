"""The MCP door's latency per protocol era (UGD-6), on the AC-78 fixture.

Run from the repository root, with nothing else to do on the machine:

    python3 tools/measure/door_latency.py [--runs 20] [--settle 90] > door-latency.json

The fixture is the one the door's tests use (`tests/support/brief.py`'s `brief_repo`, its `[mcp]` table declaring the client
`claude-code`), committed in a sandbox under a temporary directory; its engine is started before any timing, so
every figure is with the engine already running. Building the fixture spawns a few hundred short processes, so the
script then waits `--settle` seconds (default 90) before the first timing and records the load average there and
after the last. Rows, each `--runs` timed samples:

- per era (`legacy`: the `initialize` handshake asking `2025-06-18`; `modern`: `2026-07-28`, the per-request
  `_meta` on every request), one `tessr system mcp` process, one discarded warm-up call per verb, then `--runs` calls of
  each verb in turn: `resolve` of `DEC-2`, `citers` of `LEX-3`, `brief` of `Ledger` (its `address`, a declared name),
  `check` of the working tree. A call's time is the host's wall clock from writing the request line to reading its
  reply line. Every call is checked against the tool's input schema before the fixture is built, and the instrument
  stops, naming each call refused, when one fails it;
- the start per era, a new process per sample: legacy, spawn to the `initialize` reply and spawn to the reply of
  the first `tools/call` (`resolve` of `DEC-2`); modern, spawn to the `server/discover` reply and spawn to the
  reply of the first `tools/call`;
- the admission alone: `tessr.doors.mcp.Server._admit` at the current revision, what a modern call runs before its
  tool's endpoint (a new engine client and one `POST /v1/door/admit`), called in this process on one door object.

Every sample is one JSON number of milliseconds; each row prints its samples, median and maximum."""

from __future__ import annotations

import argparse
import io
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from support.world import World
from support.brief import brief_repo
from support.mcp import CLIENT, LEGACY, MODERN, Mcp, declare_mcp

VERBS = [("resolve", {"address": "DEC-2"}), ("citers", {"address": "LEX-3"}), ("brief", {"address": "Ledger"}),
         ("check", {})]
FIRST_CALL = ("resolve", {"address": "DEC-2"})
LEGACY_ASKED = "2025-06-18"


def schema_refusals() -> list[str]:
    """Each call of `VERBS` and `FIRST_CALL` whose arguments the tool's input schema refuses (`_schema_failure`, the
    door's own check), as the refusal's line: the instrument times no call before every one passes."""
    from tessr.doors.mcp import _schema_failure

    refused = []
    for name, arguments in (*VERBS, FIRST_CALL):
        failure = _schema_failure(name, arguments)
        if failure is not None:
            refused.append(f"{name} {json.dumps(arguments)}: {failure}")
    return refused


def summary(samples: list[float]) -> dict:
    return {"ms": samples, "median_ms": round(statistics.median(samples), 1), "max_ms": max(samples)}


def elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000.0, 1)


def timed_call(session: Mcp, name: str, arguments: dict) -> float:
    start = time.perf_counter()
    result = session.tool(name, arguments)
    took = elapsed_ms(start)
    if result.get("isError"):
        sys.exit(f"{session.era} {name} {arguments}: {result['content'][0]['text']}")
    return took


def calls(world: World, repo: Path, era: str, runs: int) -> dict:
    session = Mcp(world, repo, era=era, asked=LEGACY_ASKED)
    if era == MODERN:
        session.call("server/discover", {})
    for name, arguments in VERBS:
        timed_call(session, name, arguments)
    rows = {name: [] for name, _ in VERBS}
    for _ in range(runs):
        for name, arguments in VERBS:
            rows[name].append(timed_call(session, name, arguments))
    if session.close() != 0:
        sys.exit(f"{era}: the door exited non-zero")
    return {name: summary(samples) for name, samples in rows.items()}


def start(world: World, repo: Path, era: str, runs: int) -> dict:
    first, called = [], []
    for _ in range(runs):
        begun = time.perf_counter()
        session = Mcp(world, repo, era=era, asked=LEGACY_ASKED)
        if era == MODERN:
            session.call("server/discover", {})
        elif "result" not in session.initialized:
            sys.exit(f"initialize refused: {session.initialized}")
        first.append(elapsed_ms(begun))
        session.tool(*FIRST_CALL)
        called.append(elapsed_ms(begun))
        if session.close() != 0:
            sys.exit(f"{era} start: the door exited non-zero")
    opened = "initialize" if era == LEGACY else "server/discover"
    return {f"spawn_to_{opened}": summary(first), "spawn_to_first_tools_call": summary(called)}


def admission(world: World, repo: Path, runs: int) -> dict:
    """`runs` admissions as a modern call runs them before its tool's endpoint (`Server._admit` at the current
    revision: a new engine client and one `POST /v1/door/admit`), on one door object built in this process, after
    one discarded."""
    from tessr.doors.mcp import CURRENT_REVISION, Server

    for key, value in world.env.items():
        os.environ[key] = value
    os.environ.pop("GIT_INDEX_FILE", None)
    door = Server(io.BytesIO(), io.BytesIO(), repo, CLIENT)
    door._admit(CURRENT_REVISION, None)
    samples = []
    for _ in range(runs):
        begun = time.perf_counter()
        door._admit(CURRENT_REVISION, None)
        samples.append(elapsed_ms(begun))
    return summary(samples)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--settle", type=int, default=90)
    args = parser.parse_args()
    refused = schema_refusals()
    if refused:
        sys.exit("a call the tool's schema refuses, no row timed:\n" + "\n".join(refused))
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    with tempfile.TemporaryDirectory() as scratch:
        world = World(Path(scratch))
        try:
            repo = brief_repo(world)
            declare_mcp(world, repo)
            if world.tessr(repo, "status").code != 0:
                sys.exit("the fixture's engine did not start")
            time.sleep(args.settle)
            report = {"head": head, "runs": args.runs, "load_before": os.getloadavg(),
                      "calls": {era: calls(world, repo, era, args.runs) for era in (LEGACY, MODERN)},
                      "start": {era: start(world, repo, era, args.runs) for era in (LEGACY, MODERN)},
                      "admission": admission(world, repo, args.runs), "load_after": os.getloadavg()}
        finally:
            world.stop_all()
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
