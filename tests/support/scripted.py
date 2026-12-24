"""A scripted fake of the clone's engine: it holds the clone's engine lock, names its port in `engine.json`, and
answers connection `n` with the bytes `script[n]` names, then closes it; no clock decides what it answers. `SILENT` in
the script keeps that connection open, unanswered, until the fake stops: an engine that accepts and never answers.

A request that asks for the go-ahead (`Expect: 100-continue`, every request with a body but `shutdown`) is
given it, as the engine gives it on every connection it counts, before its body is read and its script entry written: a
script entry is then what follows the go-ahead; `ahead`, the interim answers written before every go-ahead, without
the engine's proof when `ahead_proved` is False. A `Paced`
entry is written in parts over time, interim answers and a final one. A `Before` entry is what an engine does to the request's headers
instead, the go-ahead never given: it closes the connection, resets it, holds it, or answers a final status, and reads
no body.

The fake holds the key its `engine.json` names, as the engine does (the client authenticates its engine): the
go-ahead and every status line it writes carry the engine's proof for the request's nonce (`X-Tessera-Proof`, inserted
after the status line of a script entry that has one), so a script entry is what the engine writes past its proof.

An error the fake meets fails the test that met it, with its traceback, when the test stops it (`Scripted.stop`): a
fake whose serving thread died would leave every later connection unanswered, which is an engine that never answers,
one of the faults these tests provoke, and its test would pass on a broken fake. A client that hangs up on purpose is
named where the test provokes it (`hang_ups`), and the fake ends that connection quietly."""

from __future__ import annotations

import json
import os
import socket
import struct
import threading
import time
import traceback
from collections.abc import Iterable
from pathlib import Path

from support.unprinted import Received
from support.world import clone_of, write_endpoint
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.wire import NONCE_HEADER, PROOF_HEADER, STOPPING_MESSAGE, canonical_json, engine_proof, git_dir_header

CUT = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 254\r\n\r\n"
"""An answer's headers promising 254 bytes, and none of them: `IncompleteRead(0 bytes read, 254 more expected)`."""
BODY = b'{"answered": true}'
WHOLE = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " + str(len(BODY)).encode("ascii")
         + b"\r\nConnection: close\r\n\r\n" + BODY)
STOPPING_BODY = canonical_json({"error": {"code": "E-ENGINE-UNREACHABLE", "location": "engine", "message": STOPPING_MESSAGE,
                                          "expected": "a serving engine", "found": "an engine shutting down",
                                          "next": "run the command again, which starts a new engine"}, "exit": 2})
STOPPING = (b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\nContent-Length: "
            + str(len(STOPPING_BODY)).encode("ascii") + b"\r\nConnection: close\r\n\r\n" + STOPPING_BODY)
"""The refusal `the engine is stopping`, written whole: the one answer that says its request was not served."""
SILENT = None
"""A script entry: the connection's request is read and recorded, and no byte of an answer is written."""
GO_AHEAD_LINE = b"HTTP/1.1 100 Continue\r\n"
"""The go-ahead's status line, which its proof follows (`proved`)."""
GO_AHEAD = GO_AHEAD_LINE + b"\r\n"
"""The engine's go-ahead: the interim answer after which a client sends a request's body, the engine's proof
inserted after its status line (`proved`)."""
KEY = "6b" * 32
"""The key every fake's `engine.json` names: a fake proves it as the engine proves its own."""


def proved(answer: bytes, nonce: str | None, clone: tuple[str, str]) -> bytes:
    """`answer` with the engine's proof for `nonce` and `clone`, the faked clone's id and `$GIT_DIR` (`clone_of`), after
    its status line, as the engine writes it; an answer cut within its status line, or a request that named
    no nonce, is written as it is."""
    status_line, crlf, rest = answer.partition(b"\r\n")
    if not crlf or nonce is None:
        return answer
    return status_line + crlf + f"{PROOF_HEADER}: {engine_proof(KEY, nonce, clone[0], git_dir_header(clone[1]))}\r\n".encode("ascii") + rest


class Before:
    """A script entry for what the engine does to a request's headers instead of the go-ahead, its body never
    read: `close` the connection, `reset` it, hold it `silent` until the fake stops, or answer `final`, the bytes of a
    final status, then read to the client's close what it sends, which `Scripted.bodies` records."""

    def __init__(self, how: str, final: bytes = b""):
        assert how in ("close", "reset", "silent", "final"), how
        self.how = how
        self.final = final


class Paced:
    """A script entry written in parts once the request's body is read: each `(seconds, answer)` written `seconds` after
    the part before, an interim answer or a final one, each with the engine's proof after its status line unless
    `proved` is False; `hold`, the connection then kept open, unanswered, until the fake stops."""

    def __init__(self, parts: list[tuple[float, bytes]], hold: bool = False, proved: bool = True):
        self.parts = parts
        self.hold = hold
        self.proved = proved


CLOSE_BEFORE = Before("close")
RESET_BEFORE = Before("reset")
SILENT_BEFORE = Before("silent")


CONNECTION_SECONDS = 30.0
"""How long a fake waits on one read or write of a connection it is answering: for a request's headers, its body,
the client's close after a final status, or the client to take an answer. A client that stalls past it fails its
test on the fake's timeout, recorded in `errors` with the wait that ran out, not by hanging the fake."""


STOP_SECONDS = 2 * CONNECTION_SECONDS
"""How long a fake's `stop` waits for its serving thread to end: past the longest wait it may be in, its test fails."""


def close_listener(listener: socket.socket, serving: threading.Thread) -> None:
    """A fake's listener closed and its serving thread ended. Closing alone does not end an `accept` another thread is
    blocked in on Linux: the socket keeps its port and keeps listening, and the next connection to that port, made by
    any later test of the process or any process of the machine, is taken by a fake whose test is over. `shutdown`
    wakes that `accept` (Windows refuses `shutdown` on a listener, and there `close` wakes it)."""
    try:
        listener.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass  # Windows: a listening socket is not connected; its close below wakes the accept
    listener.close()
    serving.join(STOP_SECONDS)
    assert not serving.is_alive(), f"the fake's serving thread still runs {STOP_SECONDS:g} s after its stop"


class Scripted:
    """The clone's engine: holds its lock, names its port in `engine.json` with `build`, `pid`, `KEY` and
    `answer_seconds`, as an engine of this build writes them, and answers connection `n` with `script[n]`, then closes it; `heads` are the request lines and
    headers in the order received, `paths` their request paths, `expects` whether each asked for the go-ahead, `lengths` the `Content-Length` each named,
    `go_aheads` the connections given the go-ahead, `early` the bytes each sent past its headers before any go-ahead,
    `bodies` the body bytes each sent, and `answering` the `time.monotonic()` instant each answer began to be written (before its first
    byte, so before any client reads it). `release_after` set, the lock is released and `engine.json` removed once that
    many connections are answered, as an engine that stops.

    `hang_ups` are the requests, by their index in `paths`, whose client hangs up on purpose before the fake has read
    their body or written their answer: an `OSError` reading that body or writing that answer, a `Paced` part
    included, a timeout (`CONNECTION_SECONDS`) aside, ends the connection. Any other error, such as the `IndexError` of a script shorter
    than the requests it gets, or a wait that ran out, is recorded in `errors`, the fake goes on serving, and `stop`
    fails the test with every traceback."""

    def __init__(self, repo: Path, build: str, script: list[bytes | Before | Paced | None],
                 release_after: int | None = None, pid: int = 0, answer_seconds: float = 90.0,
                 hang_ups: Iterable[int] = (), ahead: list[bytes] = (), ahead_proved: bool = True):
        self.script = list(script)
        self.ahead = list(ahead)
        self.ahead_proved = ahead_proved
        self.release_after = release_after
        self.hang_ups = frozenset(hang_ups)
        self.errors: list[BaseException] = []
        self.stopping = False
        self.heads: list[bytes] = []
        self.paths: list[str] = []
        self.expects: list[bool] = []
        self.lengths: list[int] = []
        self.go_aheads: list[int] = []
        self.early: list[bytes] = []
        self.bodies: list[bytes] = []
        self.answering: list[float] = []
        self.held: list[socket.socket] = []
        self.pid = pid
        self.clone = clone_of(repo)
        self.endpoint = repo / ".git/tessera/engine.json"
        self.endpoint.parent.mkdir(parents=True, exist_ok=True)
        self.lock_fd = open_lock(repo / ".git/tessera/engine.lock")
        if not try_lock(self.lock_fd):
            os.close(self.lock_fd)
            raise AssertionError("an engine already serves the fixture clone")
        self.locked = True
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(16)
        self.port = self.listener.getsockname()[1]
        endpoint = {"pid": pid, "port": self.port, "key": KEY, "api": 1, "engine_version": "fake", "build": build,
                    "answer_seconds": answer_seconds}
        write_endpoint(self.endpoint, json.dumps(endpoint))
        self.serving = threading.Thread(target=self._serve, daemon=True)
        self.serving.start()

    def _serve(self) -> None:
        """Every connection answered by its script entry until `stop`; an error of an `accept` before `stop`, or of a
        connection, is recorded in `errors`."""
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError as error:
                if not self.stopping:
                    self.errors.append(error)
                return
            conn.settimeout(CONNECTION_SECONDS)
            try:
                self._answer(conn)
            except Exception as error:
                self.errors.append(error)
                conn.close()

    def _answer(self, conn: socket.socket) -> None:
        """One connection: its request read and recorded, then its script entry done."""
        request = b""
        while b"\r\n\r\n" not in request:
            chunk = conn.recv(65536)
            if not chunk:
                break
            request += chunk
        head, _, body = request.partition(b"\r\n\r\n")
        lines = head.split(b"\r\n")
        length = next((int(line.split(b":")[1]) for line in lines if line.lower().startswith(b"content-length:")), 0)
        if not head:
            conn.close()
            return
        self.heads.append(head)
        self.paths.append(head.split(b" ")[1].decode("ascii"))
        index = len(self.paths) - 1
        self.expects.append(any(line.lower().replace(b" ", b"") == b"expect:100-continue" for line in lines))
        self.lengths.append(length)
        nonce = next((line.split(b":", 1)[1].strip().decode("ascii") for line in lines
                      if line.lower().startswith(NONCE_HEADER.lower().encode("ascii") + b":")), None)
        answer = self.script[index]
        if isinstance(answer, Before):
            self._before(conn, answer, body, nonce)
            return
        if self.expects[-1]:
            self.go_aheads.append(index)
            self.early.append(Received(body))
            for interim in self.ahead:
                conn.sendall(proved(interim, nonce, self.clone) if self.ahead_proved else interim)
            conn.sendall(proved(GO_AHEAD, nonce, self.clone))
        else:
            self.early.append(b"")
        try:
            while len(body) < length:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                body += chunk
        except TimeoutError:
            raise
        except OSError:
            if index not in self.hang_ups:
                raise
            # its client hung up on purpose (`hang_ups`): the body ends there
        self.bodies.append(Received(body))
        if answer is SILENT:
            self.held.append(conn)
            return
        if isinstance(answer, Paced):
            self.answering.append(time.monotonic())
            for seconds, part in answer.parts:
                time.sleep(seconds)
                try:
                    conn.sendall(proved(part, nonce, self.clone) if answer.proved else part)
                except OSError:
                    if index not in self.hang_ups:
                        raise
                    conn.close()  # its client hung up on purpose (`hang_ups`) while the answer was still coming
                    return
            if answer.hold:
                self.held.append(conn)
            else:
                conn.close()
            return
        with conn:
            self.answering.append(time.monotonic())
            try:
                conn.sendall(proved(answer, nonce, self.clone))
            except TimeoutError:
                raise
            except OSError:
                if index not in self.hang_ups:
                    raise
                # its client hung up on purpose (`hang_ups`): the answer has no reader
        if self.release_after is not None and len(self.paths) == self.release_after:
            self.release()

    def _before(self, conn: socket.socket, answer: Before, body: bytes, nonce: str | None) -> None:
        """`answer` done to a request whose headers are read, its body never asked for; the bytes the client sent past
        its headers are recorded in `bodies` (and in `early`), to its close for a final status."""
        self.early.append(Received(body))
        if answer.how == "silent":
            self.bodies.append(Received(body))
            self.held.append(conn)
            return
        if answer.how == "reset":
            self.bodies.append(Received(body))
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            conn.close()
            return
        if answer.how == "close":
            self.bodies.append(Received(body))
            conn.close()
            return
        with conn:
            self.answering.append(time.monotonic())
            conn.sendall(proved(answer.final, nonce, self.clone))
            while chunk := conn.recv(65536):
                body += chunk
            self.bodies.append(Received(body))

    def release(self) -> None:
        if self.locked:
            self.locked = False
            self.endpoint.unlink(missing_ok=True)
            unlock(self.lock_fd)
            os.close(self.lock_fd)

    def stop(self) -> None:
        """The fake gone: its listener closed, its held connections closed, its lock released; an error it met fails
        the test, with its traceback."""
        self.stopping = True
        close_listener(self.listener, self.serving)
        for conn in self.held:
            conn.close()
        self.release()
        assert not self.errors, "the scripted fake met errors of its own:\n" + "".join(
            "".join(traceback.format_exception(error)) for error in self.errors)
