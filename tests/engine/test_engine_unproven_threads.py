"""Connections that never prove the key cost the account no thread each (ADR-3.2: the engine defends its availability
against them, its process limit included), whether their head is unfinished or whole: a whole head with no proof, whose
body never comes, is refused without a thread waiting for that body."""

from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path

import pytest

from support.landed import landed_repo, ran

FLOOD = 60
SPARE_THREADS = 4
"""How many threads above those before the flood AC-245 admits."""
WATCHED_SECONDS = 2.0


@pytest.mark.skipif(sys.platform != "linux", reason="counts the engine's threads in /proc, which Linux alone has")
@pytest.mark.parametrize("end", [pytest.param("", id="head unfinished"), pytest.param("\r\n", id="head whole")])
def test_connections_without_a_proof_hold_no_thread_each(world, end):
    # refs: ADR-3.2, AC-245
    repo = landed_repo(world)
    ran(world.tessr(repo, "status"))
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_bytes())
    tasks = Path(f"/proc/{endpoint['pid']}/task")
    head = f"POST /v1/status HTTP/1.1\r\nHost: 127.0.0.1:{endpoint['port']}\r\nContent-Length: 10\r\n{end}"
    before = most = len(list(tasks.iterdir()))
    held = []
    try:
        for _ in range(FLOOD):
            held.append(socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=5))
            held[-1].sendall(head.encode("ascii"))
        until = time.monotonic() + WATCHED_SECONDS
        while time.monotonic() < until:
            most = max(most, len(list(tasks.iterdir())))
            time.sleep(0.05)
    finally:
        for connection in held:
            connection.close()
    assert most <= before + SPARE_THREADS, f"{FLOOD} connections with no proof: {before} threads became {most}"
