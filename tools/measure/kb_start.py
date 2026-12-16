"""The start of an engine over a knowledge folder (AC-581's budget, ADR-30.2.7): how long its import takes to the first
answer, and how long the MCP door's handshake takes, each with no cache and from the cache.

usage: python3 tools/measure/kb_start.py FOLDER [--runs 5] [--address ADDRESS]

Run with the interpreter and the `PYTHONPATH` of the tree measured (`PYTHONPATH=<tree>/src`). FOLDER is a knowledge
folder: its `*.kb.zip` files, their signatures and its `trust.toml`. The engine's cache stands in a temporary
directory of the instrument's own (`XDG_CACHE_HOME`), never the user's; a run with no cache deletes its `import.cache`
first. Rows, each run in a process of its own, `--runs` times, the arms interleaved, no cache then from the cache:

- `import`: the time from the engine's knowledge service being made to its first answer, `status`, outside the
  interpreter's start and the package's import, then one `brief` of ADDRESS, in this process's child;
- `initialize`: `tessr system mcp --kb FOLDER` started with no engine running, a `ping` answered first so that the
  door's own start is outside the time, then the time from writing `initialize` to reading its answer; then a `brief`
  of ADDRESS, timed, which waits for the import when it has not ended.

Each row prints its median, minimum and maximum in seconds, with the runs in order; the one-minute load average is
printed before the first run and after the last. A run whose answer is a refusal, or whose import does not say it
read, or did not read, its cache as the arm says, stops the instrument, naming it."""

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

IMPORT = """
import json, sys, time
from pathlib import Path
from tessr.engine.kbservice import KnowledgeService
started = time.perf_counter()
service = KnowledgeService(Path(sys.argv[1]))
service.load()
service.status()
first = time.perf_counter() - started
brief = service.brief(sys.argv[2], None, short=True)
print(json.dumps({"seconds": first, "cache_hit": service.cache_hit, "parts": len(brief["knowledge_base"]["parts"])}))
"""
"""One start of the knowledge service, in a process of its own: its first answer timed after the package's import."""
HANDSHAKE = "2025-11-25"


def load_average() -> str:
    return f"{os.getloadavg()[0]:.2f}" if hasattr(os, "getloadavg") else "unknown"


class Instrument:
    def __init__(self, folder: Path, address: str):
        self.folder = folder.resolve()
        self.address = address
        self.cache = Path(tempfile.mkdtemp(prefix="kb-start-"))
        self.env = {**os.environ, "XDG_CACHE_HOME": str(self.cache)}
        self.env.pop("TESSR_KB_DIR", None)

    def stop_engine(self) -> None:
        subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=self.cache,
                       env={**self.env, "TESSR_KB_DIR": str(self.folder)}, capture_output=True, timeout=120)

    def forget(self) -> None:
        for held in (self.cache / "tessera" / "kb").glob("*/import.cache"):
            held.unlink()

    def imported(self, cold: bool) -> float:
        if cold:
            self.forget()
        done = subprocess.run([sys.executable, "-c", IMPORT, str(self.folder), self.address], env=self.env,
                              capture_output=True, encoding="utf-8", timeout=600)
        if done.returncode != 0:
            raise SystemExit(f"the import row exited {done.returncode}:\n{done.stderr}")
        found = json.loads(done.stdout)
        if found["cache_hit"] == cold:
            raise SystemExit(f"the import row {'read' if cold else 'did not read'} its cache: {found}")
        return found["seconds"]

    def handshake(self, cold: bool) -> tuple[float, float]:
        self.stop_engine()
        if cold:
            self.forget()
        door = subprocess.Popen([sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code", "--kb",
                                 str(self.folder)], cwd=self.cache, env=self.env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

        def ask(message: dict) -> tuple[float, dict]:
            started = time.perf_counter()
            door.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            door.stdin.flush()
            line = door.stdout.readline()
            elapsed = time.perf_counter() - started
            if not line:
                raise SystemExit(f"the door ended its output, awaited: {message['method']}")
            return elapsed, json.loads(line)

        try:
            ask({"id": 0, "method": "ping"})
            initialize, answer = ask({"id": 1, "method": "initialize", "params": {
                "protocolVersion": HANDSHAKE, "capabilities": {}, "clientInfo": {"name": "kb-start", "version": "0"}}})
            if "error" in answer:
                raise SystemExit(f"initialize was refused: {answer}")
            door.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
            brief, answer = ask({"id": 2, "method": "tools/call",
                                 "params": {"name": "brief", "arguments": {"address": self.address}}})
            if "error" in answer or answer["result"].get("isError"):
                raise SystemExit(f"brief {self.address} was refused: {answer}")
        finally:
            door.stdin.close()
            door.wait(timeout=120)
            self.stop_engine()
        return initialize, brief

    def close(self) -> None:
        self.stop_engine()
        shutil.rmtree(self.cache, ignore_errors=True)


def row(name: str, values: list[float]) -> str:
    return (f"{name:<28} median {statistics.median(values):.3f} s, min {min(values):.3f} s, "
            f"max {max(values):.3f} s; runs {', '.join(f'{value:.3f}' for value in values)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--address", required=True, help="an address of a part the folder serves, for brief")
    options = parser.parse_args()
    instrument = Instrument(options.folder, options.address)
    rows: dict[str, list[float]] = {name: [] for name in (
        "import, no cache", "import, from the cache", "initialize, no cache", "brief after it, no cache",
        "initialize, from the cache", "brief after it, from the cache")}
    print(f"folder {instrument.folder}; python {sys.version.split()[0]}; cpus {os.cpu_count()}; "
          f"load {load_average()}")
    try:
        for _ in range(options.runs):
            rows["import, no cache"].append(instrument.imported(cold=True))
            rows["import, from the cache"].append(instrument.imported(cold=False))
            for cold, arm in ((True, "no cache"), (False, "from the cache")):
                initialize, brief = instrument.handshake(cold)
                rows[f"initialize, {arm}"].append(initialize)
                rows[f"brief after it, {arm}"].append(brief)
    finally:
        instrument.close()
    for name, values in rows.items():
        print(row(name, values))
    print(f"load {load_average()}")


if __name__ == "__main__":
    main()
