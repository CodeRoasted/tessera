"""On Windows a connection to the engine's loopback port that nothing listens on is refused at once, as on POSIX
(`tessr.doors.client.refused_at_once`): the client's socket sends no SYN again after a refusal, where Windows by default
sends it twice more and reports the refusal about 2 s after the attempt (2.03 s on each of three attempts on a Windows
11 desk, 2026-12-05).

The setting's result is ignored in the product, so that a Windows that refuses it connects as before. A wrong code or
a wrong parameter would therefore bring the 2 s back in silence; this test reads both: the call's own result on a
fresh socket, and the time a refusal takes through the client's connection."""

from __future__ import annotations

import os
import socket
import time

import pytest

from tessr.doors import client

pytestmark = pytest.mark.skipif(os.name != "nt", reason="the SYN retransmissions on a refusal are Windows's")

REFUSED_WITHIN_SECONDS = 0.5
"""The bound on a refusal through the client's connection: a quarter of Windows' default 2 s, which three refusals of
0.2 ms each stayed far under on the desk, and which a refusal after two SYNs sent again cannot meet. The least of
`ATTEMPTS` is read: the machine's load only adds to one, and a SYN sent again is late at each."""
ATTEMPTS = 3


def test_the_client_socket_accepts_the_setting_that_sends_no_syn_again():
    import ctypes  # Windows only, as the product loads it

    sock = socket.socket()
    try:
        client.refused_at_once(sock)
        result = client._WSA_IOCTL[0](sock.fileno())
        error = ctypes.WinDLL("ws2_32").WSAGetLastError() if result != 0 else 0
    finally:
        sock.close()
    assert result == 0, (f"WSAIoctl refused SIO_TCP_INITIAL_RTO ({client._SIO_TCP_INITIAL_RTO:#x}) with the parameters "
                         f"{client._NO_SYN_RETRANSMISSIONS.hex()}: result {result}, WSAGetLastError {error}")


def test_a_connection_to_a_loopback_port_nothing_listens_on_is_refused_within_the_bound():
    """The port is held by a socket bound to it that does not listen, as an engine's port is between its lock and its
    listener, so nothing else takes it during the test."""
    holder = socket.socket()
    holder.bind((client.ENGINE_HOST, 0))
    port = holder.getsockname()[1]
    took = []
    try:
        for _ in range(ATTEMPTS):
            connection = client._Connection(port, timeout=10)
            started = time.perf_counter()
            with pytest.raises(ConnectionRefusedError):
                connection.connect()
            took.append(time.perf_counter() - started)
            connection.close()
    finally:
        holder.close()
    assert min(took) < REFUSED_WITHIN_SECONDS, (
        f"refusals took {', '.join(f'{seconds:.3f}' for seconds in took)} s to port {port}, beyond "
        f"{REFUSED_WITHIN_SECONDS} s: the SYN was sent again, so SIO_TCP_INITIAL_RTO did not take effect")
