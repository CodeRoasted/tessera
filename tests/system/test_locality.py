"""AC-15 locality, approximated: the configured remote is a local bare repository, so every connect()
system call made by tessr, its engine and the git processes they spawn is traced with strace, and the
only network connections allowed are the CLI's to the engine on 127.0.0.1. A networked remote's host
filter is not exercised here."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tomllib

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf

CONNECT = re.compile(r"connect\(\d+, \{sa_family=(AF_\w+)(.*?)\}, \d+\)")


@pytest.mark.skipif(sys.platform != "linux", reason="the trace is Linux's strace; the strace Git for Windows ships "
                                                    "traces MSYS processes, not a native process's connect()")
@pytest.mark.skipif(shutil.which("strace") is None, reason="strace is not installed")
def test_ac15_only_loopback_engine_connections(world, tmp_path):
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    tessr = f"{sys.executable} -m tessr"
    word = " ".join(f"--new-ledger {key}" for key in tomllib.loads(EXAMPLE_REGISTRIES)["registries"])
    script = tmp_path / "flow.sh"
    write_lf(script, "\n".join([
        "set -e",
        f"cd {clone}",
        f"{tessr} setup converge {word}",
        f"{tessr} mint dec One",
        f"{tessr} mint wip Two",
        f"{tessr} status --json",
        f"{tessr} setup validate",
        f"{tessr} sync",
        f"{tessr} system engine stop",
    ]) + "\n")
    trace = tmp_path / "trace.txt"
    proc = subprocess.run(["strace", "-f", "-qq", "-e", "trace=connect", "-o", str(trace), "bash", str(script)],
                          env=world.env, capture_output=True, encoding="utf-8", timeout=300)
    assert proc.returncode == 0, proc.stderr
    families = {}
    inet = []
    unix = set()
    for match in CONNECT.finditer(trace.read_text("utf-8")):
        families.setdefault(match.group(1), 0)
        families[match.group(1)] += 1
        if match.group(1) in ("AF_INET", "AF_INET6"):
            inet.append(match.group(2))
        elif match.group(1) == "AF_UNIX":
            unix.add(match.group(2).strip(", "))
    print(f"\nAC15 connect() calls by family: {families}; local sockets: {sorted(unix)}")
    assert inet, "the trace saw no engine connection at all: the trace is not observing the CLI"
    outside = [addr for addr in inet if 'inet_addr("127.0.0.1")' not in addr]
    assert outside == [], f"connections outside loopback: {outside}"
