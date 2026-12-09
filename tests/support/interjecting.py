"""A proxy in front of the clone's real engine, named by `engine.json` in the engine's place (UG-21.1), that relays every
connection to the engine byte for byte, its `Host` header naming the engine's port as the engine requires, and, with `interjected`, writes before each status line the engine sends
interim answers it never sent: `102 Processing`, each carrying the engine's proof for the request's nonce, as the engine
writes its own (ADR-3.4, ADR-33.2.3). It proves that a door takes an interim answer it did not ask for, wherever it comes,
as the engine may send one. Without `interjected` it relays alone, and records when each interim answer the engine sent
came through (`interims`) and when each final status line did (`finals`).

`close` restores `engine.json` as the engine wrote it and ends every connection; an error the proxy met fails the test
there, with its traceback. No thread of the proxy waits on the kernel to end it: each read and each accept looks every
`LOOK_SECONDS` whether the proxy was closed. On macOS a relay whose write half to the engine was shut already (its
client had hung up) met `ENOTCONN` from `close`'s `shutdown`, and neither that nor closing the socket woke its read of
the engine, which slept on past the test (macOS 26, arm64, 2026-12-09)."""

from __future__ import annotations

import json
import select
import socket
import threading
import time
import traceback
from pathlib import Path

from support.world import clone_of, write_endpoint
from tessr.foundation.wire import GIT_DIR_HEADER, NONCE_HEADER, PROOF_HEADER, engine_proof

PROCESSING = b"HTTP/1.1 102 Processing\r\n"
SECONDS = 600.0
"""How long the proxy waits on one read of a connection before it fails it: past any wait of the slow criteria."""
LOOK_SECONDS = 0.1
"""How often a thread of the proxy waiting on a read or an accept looks whether the proxy was closed."""


def _header(head: bytes, name: str) -> str | None:
    for line in head.split(b"\r\n")[1:]:
        key, _, value = line.decode("latin-1").partition(":")
        if key.strip().lower() == name.lower():
            return value.strip()
    return None


class Interjecting:
    """The proxy for the engine serving `repo`: `interjected`, the interim answers it writes before each status line the
    engine sends, the go-ahead included; `requests`, each request line relayed; `interims` and `finals`, the
    `time.monotonic()` instants an interim answer of the engine's and a final status line came through, by request;
    `heads`, by request, each status line's code and the instant it came through, the go-ahead included."""

    def __init__(self, repo: Path, interjected: int = 0):
        self.endpoint_path = repo / ".git/tessera/engine.json"
        self.original = self.endpoint_path.read_bytes()
        endpoint = json.loads(self.original)
        self.key, self.upstream = endpoint["key"], endpoint["port"]
        self.clone_id = clone_of(repo)[0]
        self.interjected = interjected
        self.requests: list[bytes] = []
        self.interims: list[list[float]] = []
        self.finals: list[float] = []
        self.heads: list[list[tuple[bytes, float]]] = []
        self.written = 0
        self.errors: list[BaseException] = []
        self.stopped = False
        self.sockets: list[socket.socket] = []
        self.threads: list[threading.Thread] = []
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(16)
        self.listener.settimeout(LOOK_SECONDS)
        self.port = self.listener.getsockname()[1]
        self._start(self._accept)
        write_endpoint(self.endpoint_path, json.dumps({**endpoint, "port": self.port}))

    def _start(self, target, *args) -> None:
        thread = threading.Thread(target=target, args=args, daemon=True)
        self.threads.append(thread)
        thread.start()

    def _accept(self) -> None:
        while not self.stopped:
            try:
                client, _ = self.listener.accept()
            except TimeoutError:
                continue
            except OSError as error:
                if not self.stopped:
                    self.errors.append(error)
                return
            client.settimeout(SECONDS)
            self.sockets.append(client)
            self._start(self._relay, client)

    def _read(self, sock: socket.socket) -> bytes:
        """The next bytes `sock` gives, b"" at its end or once the proxy is closed; nothing for `SECONDS` fails."""
        deadline = time.monotonic() + SECONDS
        while not self.stopped:
            if select.select([sock], [], [], LOOK_SECONDS)[0]:
                return sock.recv(65536)
            if time.monotonic() > deadline:
                raise TimeoutError(f"nothing read for {SECONDS:g} s")
        return b""

    def _head(self, sock: socket.socket, held: bytearray) -> bytes | None:
        """The next head from `sock`, a status or request line and its headers to the blank line, `held` keeping what
        was read past it; None at the connection's end, or the proxy's, before one is whole."""
        while b"\r\n\r\n" not in held:
            chunk = self._read(sock)
            if not chunk:
                return None
            held += chunk
        end = held.index(b"\r\n\r\n") + 4
        head = bytes(held[:end])
        del held[:end]
        return head

    def _relay(self, client: socket.socket) -> None:
        try:
            held = bytearray()
            request = self._head(client, held)
            if request is None:
                return
            self.requests.append(request.split(b"\r\n", 1)[0])
            index = len(self.requests) - 1
            self.interims.append([])
            self.heads.append([])
            nonce, git_dir = _header(request, NONCE_HEADER), _header(request, GIT_DIR_HEADER)
            proof = engine_proof(self.key, nonce, self.clone_id, git_dir) if nonce and git_dir else None
            engine = socket.create_connection(("127.0.0.1", self.upstream), timeout=SECONDS)
            self.sockets.append(engine)
            engine.sendall(request.replace(f"Host: 127.0.0.1:{self.port}\r\n".encode("ascii"),
                                           f"Host: 127.0.0.1:{self.upstream}\r\n".encode("ascii")) + bytes(held))
            self._start(self._up, client, engine)
            self._down(engine, client, proof, index)
        except Exception as error:
            if not self.stopped:
                self.errors.append(error)

    def _up(self, client: socket.socket, engine: socket.socket) -> None:
        """The client's bytes relayed; at its end, the engine's connection ended for writing, so it closes its own."""
        try:
            while data := self._read(client):
                engine.sendall(data)
            engine.shutdown(socket.SHUT_WR)
        except OSError:
            return

    def _down(self, engine: socket.socket, client: socket.socket, proof: str | None, index: int) -> None:
        """The engine's heads relayed one by one, interim answers written before each; the final answer's body, and
        anything after it, relayed as it comes."""
        held = bytearray()
        try:
            while (head := self._head(engine, held)) is not None:
                for _ in range(self.interjected):
                    client.sendall(PROCESSING + (f"{PROOF_HEADER}: {proof}\r\n".encode("ascii") if proof else b"")
                                   + b"\r\n")
                    self.written += 1
                code = head.split(b" ", 2)[1]
                self.heads[index].append((code, time.monotonic()))
                if code == b"102":
                    self.interims[index].append(time.monotonic())
                elif code != b"100":
                    self.finals.append(time.monotonic())
                client.sendall(head)
                if code[:1] != b"1":
                    client.sendall(bytes(held))
                    while data := self._read(engine):
                        client.sendall(data)
                    break
        except OSError:
            pass
        finally:
            for sock in (client, engine):
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def close(self) -> None:
        """`engine.json` as the engine wrote it, every connection ended; an error the proxy met fails the test. Each
        connection is shut down, which ends a write blocked on it, and each thread reading ends at its next look
        (`LOOK_SECONDS`); the sockets are closed once no thread uses one."""
        self.stopped = True
        write_endpoint(self.endpoint_path, self.original.decode("utf-8"))
        for sock in self.sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # its write half was shut already: macOS answers ENOTCONN; the look ends its reader
        for thread in self.threads:
            thread.join(30)
        assert not any(thread.is_alive() for thread in self.threads), "a thread of the proxy still runs"
        self.listener.close()
        for sock in self.sockets:
            sock.close()
        assert not self.errors, "the proxy met errors of its own:\n" + "".join(
            "".join(traceback.format_exception(error)) for error in self.errors)
