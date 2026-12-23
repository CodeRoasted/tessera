"""The engine's port is open to this machine alone (ADR-3.2: HTTP on `127.0.0.1`), read from the kernel's own table of
listening sockets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from support.landed import landed_repo, ran

LISTENING = "0A"
LOOPBACK = "0100007F"


def listening_on(port: int) -> list[str]:
    """The local address of each socket listening on `port`, IPv4 and IPv6, as the kernel writes it."""
    found = []
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        if not Path(table).exists():
            continue
        for line in Path(table).read_text("ascii").splitlines()[1:]:
            local, _, state = line.split()[1:4]
            address, _, at = local.partition(":")
            if state == LISTENING and int(at, 16) == port:
                found.append(address)
    return found


@pytest.mark.skipif(sys.platform != "linux", reason="reads /proc/net/tcp, which Linux alone has")
def test_the_engine_listens_on_the_loopback_address_alone(world):
    # refs: ADR-3.2
    repo = landed_repo(world)
    ran(world.tessr(repo, "status"))
    port = json.loads((repo / ".git/tessera/engine.json").read_bytes())["port"]
    assert listening_on(port) == [LOOPBACK]
