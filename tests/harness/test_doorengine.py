"""Proof of support.doorengine's fake engine: its server starts with no lookup of a name, as the engine's does."""

from __future__ import annotations

import socket
from http.server import BaseHTTPRequestHandler

from support.doorengine import RecordingServer


def test_the_fake_engine_s_server_binds_with_no_name_lookup_of_its_address(monkeypatch):
    """`HTTPServer.server_bind` names a server by `socket.getfqdn` of its address, a reverse lookup of 127.0.0.1 that
    took 35.02 s on a hosted macOS 26 runner (2026-12-06), so each test starting the fake engine there waited it out
    (`tests/doors/test_hint.py`'s three, 37 s to 38 s each against 1.1 s to 1.6 s on Linux). A lookup here fails."""
    looked_up = []

    def no_lookup(name=""):
        looked_up.append(name)
        raise AssertionError(f"the fake engine's server looked up a name for {name!r}")

    monkeypatch.setattr(socket, "getfqdn", no_lookup)
    server = RecordingServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    try:
        assert (server.server_name, server.server_port) == server.server_address[:2], (
            server.server_name, server.server_port, server.server_address)
    finally:
        server.server_close()
    assert looked_up == []
