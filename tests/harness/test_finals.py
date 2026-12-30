"""Proof of `support.finals.FinalAnswers`: the engine's interim answers are read and the final one given, however many come
and in however many pieces, and an answer with none before it is given as it is."""

from __future__ import annotations

import socket
import threading

import pytest

from support.finals import FinalAnswers
from support.world import WAIT_SECONDS

INTERIM = b"HTTP/1.1 102 Processing\r\nX-Tessera-Proof: 00\r\n\r\n"
FINAL = b"HTTP/1.1 422 Unprocessable Entity\r\nContent-Length: 2\r\n\r\n{}"


@pytest.mark.parametrize("before", [b"", INTERIM, INTERIM * 3, b"HTTP/1.1 100 Continue\r\n\r\n" + INTERIM],
                         ids=["none", "one", "three", "one after a go-ahead"])
@pytest.mark.parametrize("piece", [1, 4096], ids=["a byte at a time", "at once"])
def test_the_final_answer_is_given_after_the_interim_ones(before, piece):
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(WAIT_SECONDS)

    def serve() -> None:
        taken, _ = listener.accept()
        with taken:
            taken.settimeout(WAIT_SECONDS)
            asked = b""
            while not asked.endswith(b"\r\n\r\n"):
                asked += taken.recv(4096)
            answer = before + FINAL
            for at in range(0, len(answer), piece):
                taken.sendall(answer[at:at + piece])

    serving = threading.Thread(target=serve)
    serving.start()
    connection = FinalAnswers("127.0.0.1", listener.getsockname()[1], timeout=WAIT_SECONDS)
    try:
        connection.request("GET", "/v1/status")
        response = connection.getresponse()
        assert (response.status, response.read()) == (422, b"{}")
    finally:
        connection.close()
        serving.join(WAIT_SECONDS)
        listener.close()
