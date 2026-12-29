"""A door's engine as a test controls it (ADR-22, ADR-31.2.7): an engine of this build whose start is held until the
test releases it, and a fake engine that answers every request with one payload, at once or once released. The prompt
hint's door and the shell's completion callback read an engine within a deadline and never wait for a start; these are
the engines that prove it, whatever the machine's load."""

from __future__ import annotations

import os
import select
import socket
import socketserver
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from support.scripted import KEY
from support.unprinted import Received
from support.world import SRC, WAIT_SECONDS, clone_of, path_first, write_endpoint, write_sitecustomize
from tessr.doors.client import START_TIMEOUT_SECONDS, Client
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.runtime import Runtime
from tessr.foundation.wire import GIT_DIR_HEADER, NONCE_HEADER, PROOF_HEADER, build_digest, canonical_json, engine_proof

RELEASED_ENV = "TESSR_TEST_ENGINE_RELEASED"
HELD_ENGINE = """import os, sys, time
if "tessr.engine.engine" in sys.orig_argv:
    until = time.monotonic() + {seconds!r}
    while not os.path.exists(os.environ["{released}"]) and time.monotonic() < until:
        time.sleep(0.01)
"""
"""A `sitecustomize` that holds an engine process, before it runs, until the file `RELEASED_ENV` names exists, or for
`WAIT_SECONDS` at most, so an engine a failed test never releases still starts and ends on its idle period. A door
process runs it too and is not held."""

def held_engine(shim: Path, released: Path) -> dict[str, str]:
    """The environment under which an engine the door starts is held before it runs until `released` exists."""
    shim.mkdir(parents=True, exist_ok=True)
    write_sitecustomize(shim, HELD_ENGINE.format(seconds=WAIT_SECONDS, released=RELEASED_ENV))
    return {"PYTHONPATH": path_first(shim, str(SRC)), RELEASED_ENV: str(released)}


def runtime(repo: Path) -> Runtime:
    return Runtime(repo / ".git")


def engine_running(repo: Path) -> bool:
    return Client(repo).engine_running()


def wait_for_engine(repo: Path) -> float:
    start = time.monotonic()
    while not (engine_running(repo) and runtime(repo).endpoint_path.exists()):
        assert time.monotonic() - start < START_TIMEOUT_SECONDS, "no engine within the start timeout"
        time.sleep(0.05)
    return time.monotonic() - start


class RecordingServer(ThreadingHTTPServer):
    """A server whose request threads are joined on close, each one's error recorded instead of printed: a traceback
    printed from a request thread reaches the suite's output after its test has passed, and fails no test."""

    daemon_threads = False

    def __init__(self, *args):
        super().__init__(*args)
        self.errors: list[BaseException] = []

    def handle_error(self, request, client_address) -> None:
        self.errors.append(sys.exc_info()[1])

    def server_bind(self) -> None:
        """The bind with no lookup of a name, as the engine's (`_Server.server_bind`, `tessr.engine.engine`): the
        `socket.getfqdn` of 127.0.0.1 that `HTTPServer.server_bind` runs took 35.02 s on a hosted macOS 26 runner
        (2026-12-06), which each test starting this server waited out."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


PEER_LEFT = ConnectionAbortedError if os.name == "nt" else BrokenPipeError
"""What writing an answer to a client that closed its connection raises: EPIPE on POSIX; on Windows the stack aborts
the connection, WSAECONNABORTED (observed on Windows 11, CPython 3.12.10, 2026-12-01)."""


class FakeEngine:
    """An engine of this build as the door sees it: the lock held by this process, `engine.json` naming a server that
    answers every request with `status` and `payload`, proving the key it names; `asked` holds each request's
    body as it read it. `held`, each answer waits until `release` is set (for `WAIT_SECONDS` at most).

    `hangup` is the one error the server is expected to meet: the door hanging up before a late answer, which the
    answer's write finds as a broken pipe. Any other error, or that one when it is not expected or never met, fails
    the test on exit."""

    def __init__(self, repo: Path, status: int, payload: dict, held: bool = False, hangup: bool = False):
        reply = canonical_json(payload)
        clone = clone_of(repo)
        self.hangup = hangup
        self.asked: list[bytes] = []
        self.release = threading.Event()
        asked, release = self.asked, self.release

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format, *args):
                return

            def handle_expect_100(self):
                """The go-ahead with the engine's proof of the key."""
                self.send_response_only(100)
                self.send_header(PROOF_HEADER, engine_proof(KEY, self.headers[NONCE_HEADER], clone[0], self.headers[GIT_DIR_HEADER]))
                self.end_headers()
                return True

            def _peer_left(self) -> bool:
                """Whether the door closed its connection: its end of input is ready to read. A write to it does not
                say so on every system: on macOS the answer's writes to a door gone succeed (hosted macOS 26 runner,
                2026-12-06), where Linux raises EPIPE and Windows WSAECONNABORTED."""
                ready, _, _ = select.select([self.connection], [], [], 0)
                try:
                    return bool(ready) and self.connection.recv(1, socket.MSG_PEEK) == b""
                except ConnectionResetError:
                    return True

            def do_POST(self):
                asked.append(Received(self.rfile.read(int(self.headers.get("Content-Length") or 0))))
                if held:
                    release.wait(WAIT_SECONDS)
                    if self._peer_left():
                        raise PEER_LEFT(f"the door hung up before its answer was written ({sys.platform})")
                self.send_response(status)
                self.send_header(PROOF_HEADER, engine_proof(KEY, self.headers[NONCE_HEADER], clone[0], self.headers[GIT_DIR_HEADER]))
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

        self.runtime = runtime(repo)
        self.server = RecordingServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.lock = open_lock(self.runtime.lock_path)

    def __enter__(self) -> "FakeEngine":
        assert try_lock(self.lock), "an engine already holds the clone's lock"
        self.thread.start()
        write_endpoint(self.runtime.endpoint_path, canonical_json(
            {"pid": os.getpid(), "port": self.server.server_address[1], "key": KEY, "api": 1,
             "engine_version": "test", "build": build_digest(), "answer_seconds": 90.0}).decode("utf-8"))
        return self

    def __exit__(self, kind, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.runtime.endpoint_path.unlink()
        unlock(self.lock)
        os.close(self.lock)
        if kind is None:
            met = [type(error) for error in self.server.errors]
            expected = [PEER_LEFT] if self.hangup else []
            assert met == expected, f"the fake engine met {met}, expected {expected}:\n" + "".join(
                "".join(traceback.format_exception(error)) for error in self.server.errors)
