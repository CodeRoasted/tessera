"""A cold validation's length and its longest silence (ADR-3.2, ADR-3.3.4): how long `tessr draft stop --digest` takes
in a fresh clone of a repository of Tessera's size on a branch holding three drafts, its Derived index deleted, and the
longest time its client waits with no answer, the time before the first interim answer or between two of them.

Run with nothing else to do on the machine:

    python3 tools/measure/validation_silence.py [--runs 5] [--src SRC] [--url URL] [--commit COMMIT]
                                                [--registry adr] [--cpus N]

Each run mirrors `--url` (default: public tessera on github.com) over the network into a bare repository of the run's
own, then clones that one, so the validation's ledger writes land in the run's directory, never on the network. In the
clone, its `main` set to `--commit` (default `feae07a`), it starts a draft on the branch `work`, mints three entries of
`--registry` and commits them, then asks `tessr draft stop --plan` for the digest, stops the engine and deletes the
Derived index, and times `tessr draft stop --digest`. With `--cpus N`, the engine of the timed validation runs on the
first N CPUs available (Linux), its scan pool sized by them.

The engine records on the wall clock, through a `sitecustomize` loaded by the engine process alone, each interim answer
it writes (`102 Processing`). A row per run, then the median and the range of each column:

- `total`: the client's spawn to its exit;
- `silence`: the longest of the spawn to the first interim answer, any two interim answers, and the last to the exit;
- `interims`: the interim answers written;
- `granted`: the numbers the validation granted, which must be three."""

from __future__ import annotations

import argparse
import json
import os
import re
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
REGISTRY = "adr"
DRAFTS = 3
COLUMNS = ("total", "silence", "interims", "granted")
HOOK = r'''
import json, os, sys, threading, time
_trace = os.environ.get("TESSR_VALIDATION_TRACE")
if _trace and "tessr.engine.engine" in sys.orig_argv:
    import http.server

    _lock = threading.Lock()
    _sent = http.server.BaseHTTPRequestHandler.send_response_only

    def send_response_only(self, code, message=None):
        if int(code) == 102:
            with _lock, open(_trace, "a", encoding="utf-8") as out:
                out.write(json.dumps(["interim", time.time(), self.path]) + "\n")
        return _sent(self, code, message)

    http.server.BaseHTTPRequestHandler.send_response_only = send_response_only
'''


def tessr(clone: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tessr", *args], cwd=clone, env=env, capture_output=True, text=True)


def checked(done: subprocess.CompletedProcess, what: str) -> subprocess.CompletedProcess:
    if done.returncode != 0:
        raise SystemExit(f"{what}: exit {done.returncode}\n{done.stdout}{done.stderr}")
    return done


def longest_silence(spawned: float, interims: list[float], ended: float) -> float:
    """The longest wait with no answer: before the first interim, between two, and after the last."""
    marks = [spawned, *sorted(interims), ended]
    return max(later - earlier for earlier, later in zip(marks, marks[1:]))


def run(src: Path, url: str, commit: str, registry: str, cpus: int | None, scratch: Path) -> dict:
    bare, clone = scratch / "remote.git", scratch / "clone"
    checked(subprocess.run(["git", "clone", "-q", "--mirror", url, str(bare)], capture_output=True, text=True),
            "the clone of the remote")
    checked(subprocess.run(["git", "clone", "-q", str(bare), str(clone)], capture_output=True, text=True), "the clone")
    checked(subprocess.run(["git", "-C", str(clone), "checkout", "-q", "-B", "work", commit], capture_output=True,
                           text=True), "the checkout")
    for name, value in (("user.name", "Validation measurement"), ("user.email", "measure@example.invalid")):
        subprocess.run(["git", "-C", str(clone), "config", name, value], check=True)
    hook = scratch / "hook"
    hook.mkdir()
    (hook / "sitecustomize.py").write_text(HOOK, encoding="utf-8")
    trace = scratch / "trace"
    env = {**os.environ, "XDG_CACHE_HOME": str(scratch / "cache"), "TESSR_VALIDATION_TRACE": str(trace),
           "PYTHONPATH": os.pathsep.join([str(hook), str(src)])}
    checked(tessr(clone, env, "draft", "start"), "tessr draft start")
    subprocess.run(["git", "-C", str(clone), "commit", "-qam", "Draft every act"], capture_output=True, check=False)
    for number in range(DRAFTS):
        minted = checked(tessr(clone, env, "mint", registry, f"Measured draft {number}", "--json"), "tessr mint")
        entry = clone / json.loads(minted.stdout)["path"]
        entry.write_text(re.sub(r"^(## .*)$", r"\1\n\nWritten for the measurement.", entry.read_text("utf-8"),
                                flags=re.MULTILINE), encoding="utf-8")
    subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(clone), "commit", "-qm", "Three drafts"], check=True)
    plan = checked(tessr(clone, env, "draft", "stop", "--plan", "--json"), "tessr draft stop --plan")
    digest = json.loads(plan.stdout)["sync"]["digest"]
    tessr(clone, env, "system", "engine", "stop")
    shutil.rmtree(clone / ".git/tessera/index", ignore_errors=True)
    trace.unlink(missing_ok=True)
    started = None
    if cpus is not None:
        chosen = sorted(os.sched_getaffinity(0))[:cpus]
        started = subprocess.Popen([sys.executable, "-m", "tessr", "status"], cwd=clone, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   preexec_fn=lambda: os.sched_setaffinity(0, chosen))
        started.wait(120)
    spawned = time.time()
    stopped = tessr(clone, env, "draft", "stop", "--digest", digest, "--json")
    ended = time.time()
    tessr(clone, env, "system", "engine", "stop")
    checked(stopped, "tessr draft stop --digest")
    interims = [at for name, at, path in (json.loads(line) for line in trace.read_text("utf-8").splitlines())
                if name == "interim" and path.startswith("/v1/draft/stop")] if trace.exists() else []
    granted = len(json.loads(stopped.stdout)["sync"]["mappings"])
    return {"total": ended - spawned, "silence": longest_silence(spawned, interims, ended),
            "interims": len(interims), "granted": granted}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--src", type=Path, default=ROOT / "src")
    parser.add_argument("--url", default=URL)
    parser.add_argument("--commit", default=COMMIT)
    parser.add_argument("--registry", default=REGISTRY)
    parser.add_argument("--cpus", type=int, default=None)
    args = parser.parse_args()
    results = []
    for number in range(1, args.runs + 1):
        scratch = Path(tempfile.mkdtemp(prefix="tessr-validation-"))
        try:
            row = run(args.src.resolve(), args.url, args.commit, args.registry, args.cpus, scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        results.append(row)
        print(f"run {number}: " + ", ".join(f"{key} {row[key]:.3f}" if isinstance(row[key], float)
                                             else f"{key} {row[key]}" for key in COLUMNS), flush=True)
        if row["granted"] != DRAFTS:
            raise SystemExit(f"run {number} granted {row['granted']} numbers, not {DRAFTS}")
    for key in COLUMNS:
        values = [row[key] for row in results]
        print(f"{key}: median {statistics.median(values):.3f}, {min(values):.3f} to {max(values):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
