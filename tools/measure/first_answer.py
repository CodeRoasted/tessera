"""The MCP door's first answer in a fresh clone (ADR-3.2's first-answer budget): its time and where it goes.

Run with nothing else to do on the machine:

    python3 tools/measure/first_answer.py [--runs 5] [--src SRC] [--url URL] [--commit COMMIT] [--address ADR-12]

Each run makes a fresh `git clone` over the network of `--url` (default: public tessera on github.com), its `main`
set to `--commit` (default `feae07a`), in a temporary directory with an XDG cache of its own, as a cloud session's
clone is. It starts `tessr system mcp --client claude-code` there, the `tessr` of `--src` (default: this checkout's
`src`), sends `initialize` and then at once `tools/call brief` of `--address`, then the same `brief` again (warm),
then ends the door's input and stops the engine. Every time is the wall clock, from the door process's spawn.

Beside the client's times, the engine records on the same clock, through a `sitecustomize` loaded by the engine
process alone, the span of the session's Ledger fetch (`Service.session_fetch`), each citation table it builds
(`citation_table`, wherever it is called from) and the scan pool's size as each table starts (`scanpool.POOL`). A row per run, then the median and the range of each column:

- `initialize`: spawn to the `initialize` reply;
- `fetch`: the session fetch's own duration;
- `scan`: the time inside citation tables before the first `brief` answered, their spans merged;
- `rest`: the first `brief`'s reply less the later of the `initialize` reply, the fetch's end and the scan's end:
  what the answer waited for once both were done;
- `first`: spawn to the first `brief`'s reply, the figure the budget bounds;
- `warm`: the second `brief`, from its request to its reply;
- `workers`.

The first `brief` must answer without `isError`; a run whose answer refused stops the instrument, naming it. One refusal
is no defect: ADR-22.2.5 bounds the session's fetch, and the read that waits for it, by one deadline counted from its
queuing, and refuses the read when it passes. The engine records that deadline and the span of git's own fetch, so the
instrument tells that refusal (`FetchSpent`: the machine or the remote was too slow to be measured) from every other."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://github.com/CodeRoasted/tessera.git"
COMMIT = "feae07a"
ADDRESS = "ADR-12"
COLUMNS = ("initialize", "fetch", "scan", "rest", "first", "warm", "workers")
HOOK = r'''
import json, os, sys, threading, time
_trace = os.environ.get("TESSR_FIRST_ANSWER_TRACE")
if _trace and "tessr.engine.engine" in sys.orig_argv:
    _lock = threading.Lock()

    def _log(row):
        with _lock, open(_trace, "a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")

    import importlib
    import tessr.engine.engine  # noqa: F401, every module the engine serves with, loaded before any is wrapped
    from tessr.citations import citations as _citations
    from tessr.engine import service as _service

    def _spanned(name, original):
        def spanned(*args, **kwargs):
            start = time.time()
            try:
                return original(*args, **kwargs)
            finally:
                _log((name, start, time.time()))
        return spanned

    from tessr.citations import scanpool as _scanpool

    _table = _citations.citation_table
    _spanned_table = _spanned("table", _table)

    def _wrapped(*args, **kwargs):
        _log(("workers", float(_scanpool.POOL.workers), 0.0))
        return _spanned_table(*args, **kwargs)

    for _module in list(sys.modules.values()):
        if getattr(_module, "citation_table", None) is _table:
            _module.citation_table = _wrapped
    _service.Service.session_fetch = _spanned("fetch", _service.Service.session_fetch)
    from tessr.foundation import gitio as _gitio
    _gitio.Git.run_within = _spanned("git fetch", _gitio.Git.run_within)
    _asked = _service.Service.session_asked

    def _asking(self):
        answer = _asked(self)
        if answer[1]:
            wall = time.time()  # read first: a thread held between the two clocks gives an earlier deadline, never later
            _log(("deadline", wall + self._session_deadline - time.monotonic(), 0.0))
        return answer
    _service.Service.session_asked = _asking
'''
CLOCK_STEP = 0.05
"""How far two readings of one instant may stand apart, in seconds: three steps of Windows' 15.6 ms clock. It is
allowed for in comparing instants already recorded, and lengthens no wait."""


class FetchSpent(SystemExit):
    """The first `brief` refused once the session's fetch had passed its own deadline, as ADR-22.2.5 has it: nothing was
    measured, and nothing is wrong."""


def fetch_spent(rows: list[list], refused: float) -> bool:
    """Whether a first `brief` refused at `refused` was refused because the session's fetch passed its deadline, by the
    engine's trace: the fetch was queued, the refusal came no sooner than its deadline, and it had not ended before it.
    False for a fetch that ended in time, failed or not, and for a wait that ended early."""
    deadlines = [start for name, start, _ in rows if name == "deadline"]
    if not deadlines:
        return False
    passed = max(deadlines) - CLOCK_STEP
    return refused >= passed and all(end >= passed for name, _, end in rows if name == "fetch")


def spans(rows: list[list], since: float) -> str:
    """The deadline, the session's fetch and git's own fetch inside it, in seconds from `since`, for a refusal's text."""
    told = [f"{name} {start - since:.2f}" + (f" to {end - since:.2f}" if name != "deadline" else "")
            for name, start, end in rows if name in ("deadline", "fetch", "git fetch")]
    return "; ".join(told) or "no fetch queued"


def initialize() -> dict:
    return {"jsonrpc": "2.0", "id": 0, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                       "clientInfo": {"name": "first-answer", "version": "1"}}}


def brief(number: int, address: str) -> dict:
    return {"jsonrpc": "2.0", "id": number, "method": "tools/call",
            "params": {"name": "brief", "arguments": {"address": address}}}


def merged(spans: list[tuple[float, float]], until: float) -> float:
    """The time the spans cover before `until`, overlaps counted once."""
    total, reach = 0.0, float("-inf")
    for start, end in sorted((start, min(end, until)) for start, end in spans if start < until):
        if end > reach:
            total += end - max(start, reach)
            reach = end
    return total


def run(src: Path, url: str, commit: str, address: str, scratch: Path) -> dict:
    clone = scratch / "clone"
    subprocess.run(["git", "clone", "-q", url, str(clone)], check=True)
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", "-B", "main", commit], check=True)
    hook = scratch / "hook"
    hook.mkdir()
    (hook / "sitecustomize.py").write_text(HOOK, encoding="utf-8")
    trace = scratch / "trace"
    env = {**os.environ, "XDG_CACHE_HOME": str(scratch / "cache"), "TESSR_FIRST_ANSWER_TRACE": str(trace),
           "PYTHONPATH": os.pathsep.join([str(hook), str(src)])}
    spawned = time.time()
    door = subprocess.Popen([sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code"], cwd=clone,
                            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def send(message: dict) -> None:
        door.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        door.stdin.flush()

    try:
        send(initialize())
        door.stdout.readline()
        initialized = time.time()
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(brief(1, address))
        first = json.loads(door.stdout.readline())
        answered = time.time()
        refused = bool(first.get("result", {}).get("isError") or "error" in first)
        if not refused:
            asked = time.time()
            send(brief(2, address))
            door.stdout.readline()
            warm = time.time() - asked
    finally:
        door.stdin.close()
        door.wait(60)
        subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, env=env,
                       capture_output=True)
    rows = [json.loads(line) for line in trace.read_text("utf-8").splitlines()] if trace.exists() else []
    if refused:
        said = (f"the first brief of {address} refused {answered - spawned:.2f} s after the spawn: "
                f"{json.dumps(first)[:2000]}; seconds from the spawn: {spans(rows, spawned)}")
        raise FetchSpent(said) if fetch_spent(rows, answered) else SystemExit(said)
    fetches = [(start, end) for name, start, end in rows if name == "fetch"]
    tables = [(start, end) for name, start, end in rows if name == "table"]
    workers = int(next((start for name, start, _ in rows if name == "workers"), 0))
    fetched = max((end for _, end in fetches if end <= answered), default=initialized)
    scanned = max((min(end, answered) for start, end in tables if start < answered), default=initialized)
    return {"initialize": initialized - spawned, "fetch": sum(end - start for start, end in fetches),
            "scan": merged(tables, answered), "rest": answered - max(initialized, fetched, scanned),
            "first": answered - spawned, "warm": warm, "workers": workers}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--src", type=Path, default=ROOT / "src")
    parser.add_argument("--url", default=URL)
    parser.add_argument("--commit", default=COMMIT)
    parser.add_argument("--address", default=ADDRESS)
    args = parser.parse_args()
    results = []
    for number in range(1, args.runs + 1):
        scratch = Path(tempfile.mkdtemp(prefix="tessr-first-answer-"))
        try:
            row = run(args.src.resolve(), args.url, args.commit, args.address, scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        results.append(row)
        print(f"run {number}: " + ", ".join(f"{key} {row[key]:.3f}" if key != "workers" else f"{key} {row[key]}"
                                             for key in COLUMNS), flush=True)
    for key in COLUMNS:
        values = [row[key] for row in results]
        print(f"{key}: median {statistics.median(values):.3f}, {min(values):.3f} to {max(values):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
