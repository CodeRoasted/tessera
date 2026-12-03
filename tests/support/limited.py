"""A real engine process under an open-file limit or on a set of CPUs, started as its client starts it
(`Client._start`), its output appended to the clone's engine log, and what `/proc` says of it: CPU time, threads,
resident memory and the connections it holds. Linux only (AC-244, AC-245, AC-249, AC-250)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z "
"""The UTC time every line of the engine log starts with (UG-19.1)."""
START_SECONDS = 30.0


def limited_engine(world, repo: Path, open_files: int | None, cpus: set[int] | None = None,
                   env: dict[str, str] | None = None) -> tuple[subprocess.Popen, dict]:
    """The clone's engine started under an open-file limit of `open_files`, soft and hard, when given, and restricted
    to the CPUs `cpus` (`taskset`'s call, `sched_setaffinity`), when given, its environment the world's with `env`
    over it; its endpoint once written."""
    import resource

    def limit() -> None:
        if open_files is not None:
            resource.setrlimit(resource.RLIMIT_NOFILE, (open_files, open_files))
        if cpus is not None:
            os.sched_setaffinity(0, cpus)

    log = repo / ".git/tessera/engine.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as appended:
        engine = subprocess.Popen([sys.executable, "-m", "tessr.engine.engine", "--repo", str(repo)], cwd=repo,
                                  env={**world.env, **(env or {})}, stdin=subprocess.DEVNULL, stdout=appended,
                                  stderr=appended,
                                  preexec_fn=limit)
    endpoint = repo / ".git/tessera/engine.json"
    deadline = time.monotonic() + START_SECONDS
    while True:
        try:
            found = json.loads(endpoint.read_text("utf-8"))
            if found.get("pid") == engine.pid:
                return engine, found
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        assert engine.poll() is None, f"the engine exited {engine.returncode}:\n{log.read_text('utf-8', 'replace')}"
        assert time.monotonic() < deadline, f"the limited engine wrote no endpoint file within {START_SECONDS:.0f} s"
        time.sleep(0.05)


def log_lines(repo: Path) -> list[str]:
    """The engine log's lines, each without its stamp."""
    text = (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
    return [re.sub(f"^{STAMP}", "", line) for line in text.splitlines()]


def proc_cpu_seconds(pid: int) -> float:
    """The process's user and system CPU time so far."""
    fields = Path(f"/proc/{pid}/stat").read_text("ascii").rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def proc_status(pid: int) -> dict[str, str]:
    """`/proc/<pid>/status`, field by field."""
    lines = Path(f"/proc/{pid}/status").read_text("ascii").splitlines()
    return {name: value.strip() for name, _, value in (line.partition(":") for line in lines)}


def proc_threads(pid: int) -> int:
    return int(proc_status(pid)["Threads"])


def proc_resident_kib(pid: int) -> int:
    return int(proc_status(pid)["VmRSS"].split()[0])


def proc_sockets(pid: int) -> int:
    """The sockets the process holds open, its listening socket among them: those listed by two listings of its
    descriptors in a row. One listing reads each descriptor at its own instant, so while the process closes sockets and
    opens others, a descriptor read late may name a socket opened after one read early was closed, both counted though
    never open together. A socket named by both listings was open from its first reading to its second, so at the
    instant between the two listings: they were all open together."""
    return len(_socket_inodes(pid) & _socket_inodes(pid))


def _socket_inodes(pid: int) -> set[str]:
    found = set()
    for fd in os.listdir(f"/proc/{pid}/fd"):
        try:
            target = os.readlink(f"/proc/{pid}/fd/{fd}")
        except FileNotFoundError:
            continue
        if target.startswith("socket:"):
            found.add(target)
    return found
