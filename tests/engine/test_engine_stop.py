"""An engine that stops at once and says when it serves (UG-21.1): its serving loop waits on its sockets and a wake
socket, never on a timeout, so the stop ends it as soon as the stop is answered; the connection the stop was answered
on ends only once the engine lock is released, which is what the client that asked waits on; and an engine started
with `--ready` writes one byte to that descriptor once it serves, or ends it unwritten when it cannot serve.

Nothing here reads a clock to decide a pass: each property is an order the engine fixes (the lock released before the
connection ends, `engine.json` written before the byte) or a value it was called with (the selector's timeout). A
broken order fails at the bound each wait is given, never by a measured latency."""

from __future__ import annotations

import json
import os
import select
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from support.serving import credential, local_clone, serve_in_thread, stop_served
from support.world import COMMAND_SECONDS
from tessr import API_VERSION
from tessr.engine import connections as connections_module
from tessr.foundation.lock import held, open_lock, try_lock, unlock
from tessr.foundation.wire import BUILD_HEADER, build_digest

POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="the client gives a starting engine a pipe on POSIX alone")
WAIT_SECONDS = 60.0
"""How long the test waits for the engine to answer, end a connection or tell its descriptor; past it the test
fails naming what it awaited."""


def _shutdown_bytes(port: int, key: str, clone: tuple[str, str]) -> bytes:
    """`POST /v1/shutdown` as a client of this build sends it: in one step, its body `{}`, with its credential."""
    headers = {"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", "Content-Length": "2",
               "X-Tessera-API": str(API_VERSION), BUILD_HEADER: build_digest(),
               **credential(key, clone, "POST", "/v1/shutdown")}
    return ("POST /v1/shutdown HTTP/1.1\r\n" + "".join(f"{name}: {value}\r\n" for name, value in headers.items())
            + "\r\n{}").encode("ascii")


def _read_until_end(sock: socket.socket, lock: Path) -> tuple[bytes, bool]:
    """Everything `sock` receives until its peer ends it, and whether a live process held the engine lock at that end."""
    received = b""
    while True:
        ready, _, _ = select.select([sock], [], [], WAIT_SECONDS)
        assert ready, f"the connection neither sent nor ended within {WAIT_SECONDS:g} s; received so far {received!r}"
        chunk = sock.recv(65536)
        if not chunk:
            return received, held(lock)
        received += chunk


def test_the_connection_a_stop_was_answered_on_ends_only_once_the_engine_lock_is_released(world, monkeypatch):
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    engine = served.engine
    lock = repo / ".git/tessera/engine.lock"
    with socket.create_connection(("127.0.0.1", engine.port), timeout=WAIT_SECONDS) as sock:
        sock.sendall(_shutdown_bytes(engine.port, engine.key, engine.clone))
        received, locked_at_end = _read_until_end(sock, lock)
    head, _, body = received.partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    length = [line.split(b":", 1)[1].strip() for line in lines if line.lower().startswith(b"content-length:")]
    assert lines[0] == b"HTTP/1.1 200 OK" and length == [str(len(body)).encode()], f"the stop was answered {received!r}"
    assert "error" not in json.loads(body), f"the stop was answered {received!r}"
    assert not locked_at_end, "the stop's connection ended while the engine still held its lock"
    served.thread.join(WAIT_SECONDS)
    assert not served.thread.is_alive() and served.returned == [0], f"serve returned {served.returned}"


def test_the_serving_loop_waits_on_its_sockets_with_no_timeout(world, monkeypatch):
    """The serving thread's selector is never given a timeout, a request and the stop included: the stop wakes it
    (`HeadReaders.wake`), where a timeout would have it look again on a poll."""
    timeouts: list[float | None] = []

    class Recorded(connections_module.WATCHING):
        def select(self, timeout=None):
            timeouts.append(timeout)
            return super().select(timeout)

    monkeypatch.setattr(connections_module, "WATCHING", Recorded)
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    status = world.tessr(repo, "status")
    assert status.code == 0, status.err
    stop_served(repo, served.thread, WAIT_SECONDS)
    assert timeouts and set(timeouts) == {None}, f"the serving loop's selector was given timeouts {timeouts}"


def _engine_told(repo: Path, world) -> tuple[subprocess.Popen, int]:
    """The engine of `repo` started as the client starts it, `--ready` naming the write end of a pipe; the read end."""
    read_end, write_end = os.pipe()
    try:
        with open(repo / "engine-test.log", "ab") as log:
            proc = subprocess.Popen([sys.executable, "-m", "tessr.engine.engine", "--repo", str(repo),
                                     "--ready", str(write_end)], pass_fds=(write_end,), cwd=repo, env=world.env,
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    finally:
        os.close(write_end)
    if repo not in world.clones:
        world.clones.append(repo)
    return proc, read_end


def _told(read_end: int) -> bytes:
    ready, _, _ = select.select([read_end], [], [], WAIT_SECONDS)
    assert ready, f"the engine neither wrote nor ended its ready descriptor within {WAIT_SECONDS:g} s"
    return os.read(read_end, 16)


@POSIX_ONLY
def test_an_engine_started_with_ready_writes_one_byte_once_it_serves_then_ends_the_descriptor(world):
    repo = local_clone(world)
    proc, read_end = _engine_told(repo, world)
    try:
        told = _told(read_end)
        endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
        locked = held(repo / ".git/tessera/engine.lock")
        after = _told(read_end)
    finally:
        os.close(read_end)
    assert told == b"\0", f"the engine told {told!r} on its ready descriptor"
    assert endpoint["pid"] == proc.pid and locked, f"told before it served: engine.json {endpoint}, lock held {locked}"
    assert after == b"", f"the engine wrote {after!r} after its one byte"
    status = world.tessr(repo, "status")
    assert status.code == 0, status.err
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    assert proc.wait(COMMAND_SECONDS) == 0


@POSIX_ONLY
def test_an_engine_that_cannot_serve_ends_its_ready_descriptor_unwritten(world):
    repo = local_clone(world)
    (repo / ".git/tessera").mkdir(exist_ok=True)
    fd = open_lock(repo / ".git/tessera/engine.lock")
    try:
        assert try_lock(fd), "the test could not take the engine lock of a clone with no engine"
        proc, read_end = _engine_told(repo, world)
        try:
            told = _told(read_end)
        finally:
            os.close(read_end)
        code = proc.wait(COMMAND_SECONDS)
    finally:
        unlock(fd)
        os.close(fd)
    assert (told, code) == (b"", 1), f"an engine refused its lock told {told!r} and exited {code}"


def test_a_stop_whose_wake_comes_after_the_loop_already_closed_raises_nothing_on_the_stopping_thread(
        world, monkeypatch):
    """The live interleaving, made rather than waited for: the stop sets its flag, then, before its wake, a connection
    wakes the serving loop, which sees the flag, returns, and closes its head readers (`server_close`); only then does
    the stop's wake run. It writes nothing and raises nothing on the stopping thread, the stop is answered and `serve`
    returns 0. Under load the loop may return before that connection is made, woken by the stop's own connection
    ending, and the connection is then refused or reset: the order the case needs, the close before the wake, holds
    either way."""
    raised: list[BaseException] = []
    monkeypatch.setattr(threading, "excepthook", lambda hooked: raised.append(hooked.exc_value))
    original = connections_module.HeadReaders.wake
    late: list[bool] = []

    def wake_after_close(readers):
        if threading.current_thread() is not served.thread and not late:
            late.append(True)
            try:
                socket.create_connection(("127.0.0.1", served.engine.port), timeout=WAIT_SECONDS).close()
            except (ConnectionRefusedError, ConnectionResetError):
                pass  # the loop, woken by the stop's own connection ending, returned and closed its listener first
            deadline = time.monotonic() + WAIT_SECONDS
            while readers._woken.fileno() != -1:
                assert time.monotonic() < deadline, "the serving loop did not close its head readers"
                time.sleep(0.001)
        original(readers)

    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    monkeypatch.setattr(connections_module.HeadReaders, "wake", wake_after_close)
    stop_served(repo, served.thread, WAIT_SECONDS)
    assert served.returned == [0], f"serve returned {served.returned}"
    assert late, "the stop's wake was never made after the loop's own"
    assert raised == [], f"the stopping thread raised {raised!r}"


@pytest.mark.skipif(os.name != "nt", reason="the stop waits for the engine's process on Windows alone (AC-192)")
def test_ac192_a_stop_of_an_engine_served_in_a_process_that_runs_on_fails_engine_stop(world, monkeypatch):
    """AC-192, E-ENGINE-STOP's second form, as ADR-3.3.14 shapes its test: `tessr system engine stop` against an engine
    served on a thread of the test's process. The engine answers the stop, its thread ends and its lock is released,
    and the process `engine.json` names, the test's own, runs on: exit 2, located at the engine log, its `found` saying
    so, its `next` the step that finds the log's holder, naming no pid."""
    import re

    from tessr.foundation.runtime import log_holder_step

    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    stopped = world.tessr(repo, "system", "engine", "stop", "--json")
    served.thread.join(WAIT_SECONDS)
    log = repo / ".git/tessera/engine.log"
    error = stopped.error()
    assert (stopped.code, error["code"], error["location"]) == (2, "E-ENGINE-STOP", log.as_posix()), stopped.out
    assert error["found"].endswith("the engine released its lock and its process still runs 15 seconds later"), error
    assert error["next"] == log_holder_step(log), error["next"]
    assert not re.findall(r"\d+", error["next"].replace(log.as_posix(), "")), error["next"]
    assert not served.thread.is_alive() and served.returned == [0], f"serve returned {served.returned}"
    assert not held(repo / ".git/tessera/engine.lock"), "the engine's lock is released"
