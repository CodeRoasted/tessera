"""Proof of `support.interjecting.Interjecting.close`: every thread of the proxy ends at its close, a relay reading an
engine that never answers included, after its client hung up, when shutting a socket down wakes no thread blocked
reading it. That is what macOS did to AC-520's hung mint on 2026-12-09: the relay's `shutdown` met `ENOTCONN`, its
write half to the engine shut already, and neither that nor closing the socket ended its read, which outlived the test.
Here `shutdown` is made to wake nothing, so a proxy that relies on it to end its relays fails on Linux too.

Determinism: the engine is a listener that takes the relayed request and never answers, and the client hangs up once
the engine has the whole request, so the relay is reading the engine when `close` runs; no assertion reads a clock.
`close`'s own bound (30 s per thread) is what fails a proxy that never ends its relay."""

from __future__ import annotations

import json
import socket
import subprocess

from support.interjecting import Interjecting
from support.world import COMMAND_SECONDS, WAIT_SECONDS, write_endpoint

REQUEST = b"POST /v1/mint HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 0\r\n\r\n"


def test_close_ends_a_relay_reading_a_silent_engine_when_shutdown_wakes_no_reader(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=COMMAND_SECONDS)
    engine = socket.socket()
    engine.bind(("127.0.0.1", 0))
    engine.listen(1)
    engine.settimeout(WAIT_SECONDS)
    endpoint = repo / ".git/tessera/engine.json"
    endpoint.parent.mkdir(parents=True)
    write_endpoint(endpoint, json.dumps({"pid": 0, "port": engine.getsockname()[1], "key": "00" * 32}))
    monkeypatch.setattr(socket.socket, "shutdown", lambda self, how: None)
    proxy = Interjecting(repo)
    served = None
    try:
        with socket.create_connection(("127.0.0.1", proxy.port), timeout=WAIT_SECONDS) as client:
            client.sendall(REQUEST)
            served, _ = engine.accept()
            served.settimeout(WAIT_SECONDS)
            relayed = b""
            while not relayed.endswith(b"\r\n\r\n"):
                relayed += served.recv(65536)
        proxy.close()
    finally:
        engine.close()
        if served is not None:
            served.close()
    assert proxy.requests == [b"POST /v1/mint HTTP/1.1"], proxy.requests
