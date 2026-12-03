"""`tessr system lsp` survives an engine failure, and a door whose package changed on disk after it started is stale
(AC-234): it stops and starts no engine, shows `E-CLIENT-STALE` once and exits, and the MCP door stays up.

Every test drives the door's process over stdio, as the editor or the agent does: whether the process keeps serving
or exits, and with which status, only the process can show. A failing read answers nothing and shows its failure once (UG-5.1,
RUL-130); the next read, once the engine serves again, answers. The faults are made by the test, never by timing:
a fake engine that holds the engine lock and answers by a script, or the lock held with no engine behind it. A door
facing a fault answers once its start deadline (and, for an engine of another build, its wait for that engine's lock)
has passed, whatever their length: the door runs with both `SHORT_WAIT` seconds long (`shortened_client_waits`), and
AC-183's tests and test_client_waits.py prove the real ones."""

from __future__ import annotations

import json
import os
import time
import socket
import struct
import threading
import traceback
from pathlib import Path

import pytest

from support.brief import brief_repo
from support.builds import build_of, engine_left_serving, engine_serving, engine_stopped
from support.lsp import TIMEOUT, Session, citations_of
from support.mcp import MODERN, Mcp, declare_mcp
from support.scripted import GO_AHEAD, KEY, close_listener, proved
from support.world import clone_of, package_copy, shortened_client_waits, within, write_endpoint
from tessr.foundation.lock import open_lock, try_lock, unlock

HEADERS = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 254\r\n\r\n"
"""A response that promises 254 bytes and sends none: the `IncompleteRead(0 bytes read, 254 more expected)` of the
log of 2026-11-02."""


class FakeEngine:
    """Holds the clone's engine lock, so the client reads an engine as running (ADR-3.2), and answers every
    connection by `mode`: `truncated` sends `HEADERS` and closes, `reset` closes with a TCP reset once the request is
    read. With `build` None, no `engine.json` is written: the lock is held and no engine answers. It holds the key its
    `engine.json` names and proves it as the engine does, on the go-ahead a request asks for and on `HEADERS` (UG-21.1),
    so each fault is the engine's own.

    Each fault is one the fake does, closing or resetting its own connection: no test hangs up on the fake, so it
    expects no error. One it meets all the same is recorded with its traceback, its serving goes on, and `stop` fails
    the test with it: a fake that died silently would leave every later connection unanswered, the very fault under
    test, and its test passing on a fake that broke."""

    def __init__(self, repo: Path, mode: str, build: str | None):
        self.mode = mode
        self.clone = clone_of(repo)
        self.endpoint = repo / ".git/tessera/engine.json"
        self.endpoint.parent.mkdir(parents=True, exist_ok=True)
        self.lock_fd = open_lock(repo / ".git/tessera/engine.lock")
        if not try_lock(self.lock_fd):
            os.close(self.lock_fd)
            raise AssertionError("an engine already serves the fixture clone")
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(64)
        self.stopped = False
        self.errors: list[BaseException] = []
        self.serving = threading.Thread(target=self._serve, daemon=True)
        self.serving.start()
        if build is not None:
            write_endpoint(self.endpoint, json.dumps({"pid": 0, "port": self.listener.getsockname()[1], "key": KEY,
                                                "api": 1, "engine_version": "fake", "build": build,
                                                "answer_seconds": 90.0}))

    def _serve(self) -> None:
        """Every connection answered by `mode` until `stop`; an error of an `accept` before `stop`, or of an answer, is
        recorded in `errors`."""
        while True:
            try:
                conn, _ = self.listener.accept()
            except OSError as error:
                if not self.stopped:
                    self.errors.append(error)
                return
            try:
                with conn:
                    self._answer(conn)
            except Exception as error:
                self.errors.append(error)

    def _answer(self, conn: socket.socket) -> None:
        request = b""
        while b"\r\n\r\n" not in request:
            chunk = conn.recv(65536)
            if not chunk:
                break
            request += chunk
        head, _, body = request.partition(b"\r\n\r\n")
        lines = head.split(b"\r\n")
        length = next((int(line.split(b":")[1]) for line in lines
                       if line.lower().startswith(b"content-length:")), 0)
        nonce = next((line.split(b":", 1)[1].strip().decode("ascii") for line in lines
                      if line.lower().startswith(b"x-tessera-nonce:")), None)
        if any(line.lower().replace(b" ", b"") == b"expect:100-continue" for line in lines):
            conn.sendall(proved(GO_AHEAD, nonce, self.clone))
        while len(body) < length:
            chunk = conn.recv(65536)
            if not chunk:
                break
            body += chunk
        if self.mode == "truncated":
            conn.sendall(proved(HEADERS, nonce, self.clone))
        else:
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))

    def stop(self) -> None:
        """The fake gone: its endpoint removed, its listener closed, the lock released; an error it met fails the test,
        with its traceback."""
        if self.stopped:
            return
        self.stopped = True
        self.endpoint.unlink(missing_ok=True)
        close_listener(self.listener, self.serving)
        unlock(self.lock_fd)
        os.close(self.lock_fd)
        assert not self.errors, "the fake engine met errors of its own:\n" + "".join(
            "".join(traceback.format_exception(error)) for error in self.errors)


def shown_before(session: Session, ident: int) -> list[str]:
    """Every `window/showMessage` the door wrote before its answer to request `ident`."""
    shown = []
    for body in session.transcript:
        message = json.loads(body)
        if message.get("id") == ident and "method" not in message:
            return shown
        if message.get("method") == "window/showMessage":
            shown.append(message["params"]["message"])
    raise AssertionError(f"no answer to request {ident} in the transcript")


def hover(session: Session, repo: Path) -> tuple[dict, list[str]]:
    path, line, column, _ = citations_of(repo)[0]
    response = session.call("textDocument/hover", session.at(path, line, column + 1))
    return response, shown_before(session, session.next_id)


SHORT_WAIT = 1.0
"""The door's start deadline and lock wait in a fault test, in seconds: what each fault waits out instead of 15."""

FAULTS = {
    # The engine answers its request's headers and drops the connection before the body: a lost answer, retried
    # within the start deadline (UG-21.1).
    "truncated-answer": ("truncated", "same", "E-ENGINE-UNREACHABLE"),
    # The incident's own path: an engine of another build is sent `shutdown` (`Client._replace`) and drops the
    # connection before the body of its answer; it keeps its lock, so it is the engine that does not stop (UG-21.1).
    "truncated-shutdown": ("truncated", "other", "E-ENGINE-VERSION"),
    # The engine resets the connection.
    "reset": ("reset", "same", "E-ENGINE-UNREACHABLE"),
    # The lock is held and no engine answers: every start refuses ("another engine already serves this clone").
    "unreachable": ("truncated", None, "E-ENGINE-UNREACHABLE"),
}


@pytest.mark.parametrize("fault", list(FAULTS))
def test_the_lsp_door_keeps_serving_after_an_engine_failure(world, fault):
    mode, build, code = FAULTS[fault]
    repo = brief_repo(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    own = build_of(world, {})
    fake = FakeEngine(repo, mode, {"same": own, "other": "0" * 64, None: None}[build])
    try:
        session = Session(world, repo, env=shortened_client_waits(world.root / "deadline", SHORT_WAIT))
        failed, shown = hover(session, repo)
        assert session.proc.poll() is None, (
            f"tessr system lsp exited on {fault}: {within(session.proc.stderr.read, 'error stream of tessr system lsp').decode()}")
        assert failed.get("result", "absent") is None and "error" not in failed, \
            f"a failed read answers nothing (UG-5.1): {failed}"
        assert len(shown) == 1 and code in shown[0], \
            f"a failed read shows its failure, {code}, once (RUL-130): {shown}"
    finally:
        fake.stop()
    assert world.tessr(repo, "status").code == 0, "no engine serves the clone once the fake is gone"
    served, shown = hover(session, repo)
    assert served.get("result") is not None, f"the door does not serve once the engine does: {served}"
    session.close()


class Copy:
    """The door's package, a copy of the sources on the world's `PYTHONPATH`, so a test edits no source: `own` is its
    build before `edit`, `edited` after."""

    def __init__(self, world, monkeypatch):
        self.world = world
        self.package = package_copy(world.root / "build") / "tessr"
        monkeypatch.setitem(world.env, "PYTHONPATH", str(self.package.parent))
        self.own = build_of(world, {})
        self.edited: str | None = None

    def edit(self) -> None:
        cli = self.package / "doors/cli.py"
        cli.write_bytes(cli.read_bytes() + b"\n")
        self.edited = build_of(self.world, {})
        assert self.edited != self.own


def start_edited_engine(world, repo: Path, copy: Copy) -> int:
    """An engine of the edited copy, started by `tessr` (a CLI of that build, which replaces an engine of another),
    and its pid."""
    assert world.tessr(repo, "status").code == 0
    assert engine_serving(repo)
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint["build"] == copy.edited, endpoint
    return endpoint["pid"]


def assert_stale_exit(session: Session, repo: Path, copy: Copy) -> None:
    """The read answers `null`, `E-CLIENT-STALE` is shown once, `expected` the door's build and `found` the copy's,
    no `E-ENGINE-UNREACHABLE` is shown, and the door exits with status 2."""
    answered, _ = hover(session, repo)
    assert answered.get("result", "absent") is None and "error" not in answered, \
        f"a stale door's read answers nothing (UG-5.1): {answered}"
    code = session.proc.wait(timeout=TIMEOUT)
    while session.incoming.get(timeout=TIMEOUT) is not None:
        pass
    stderr = within(session.proc.stderr.read, "error stream of tessr system lsp").decode()
    for stream in (session.proc.stdin, session.proc.stdout, session.proc.stderr):
        stream.close()
    shown = [json.loads(body)["params"]["message"] for body in session.transcript
             if json.loads(body).get("method") == "window/showMessage"]
    stale = [message for message in shown if "E-CLIENT-STALE" in message]
    assert len(stale) == 1, f"a stale door shows E-CLIENT-STALE once: {shown}"
    assert f"build {copy.own}" in stale[0] and f"build {copy.edited}" in stale[0], \
        f"expected the door's build {copy.own}, found the copy's {copy.edited}: {stale[0]}"
    assert not any("E-ENGINE-UNREACHABLE" in message for message in shown), \
        f"a stale door stopped or started engines until its start deadline: {shown}"
    assert code == 2, f"a stale door exits with status 2, exited {code}: {stderr}"


def test_ac234_a_stale_lsp_door_starts_no_engine_shows_its_failure_once_and_exits_2(world, monkeypatch):
    """The cause of 2026-11-02: a door's build is the code it imported, while an engine it starts,
    `python -m tessr.engine.engine`, is of the package on disk. Once the package changed under a running door, an
    engine it started was of another build: it stopped it, started another, and so on to `E-ENGINE-UNREACHABLE`
    "after 8 engine starts". A stale door starts none, shows why once and exits, for its editor to start the
    current one."""
    copy = Copy(world, monkeypatch)
    repo = brief_repo(world)
    session = Session(world, repo)
    first, shown = hover(session, repo)
    assert first.get("result") is not None and not shown, (first, shown)
    copy.edit()
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    assert engine_stopped(repo), "the engine of the door's build did not stop"
    assert_stale_exit(session, repo, copy)
    assert engine_stopped(repo), "a stale door started an engine"


def test_ac234_a_stale_lsp_door_leaves_an_engine_of_the_current_build_serving(world, monkeypatch):
    copy = Copy(world, monkeypatch)
    repo = brief_repo(world)
    session = Session(world, repo)
    first, shown = hover(session, repo)
    assert first.get("result") is not None and not shown, (first, shown)
    copy.edit()
    pid = start_edited_engine(world, repo, copy)
    assert_stale_exit(session, repo, copy)
    assert engine_left_serving(repo, pid), \
        f"a stale door stopped the engine of the current build (pid {pid})"


def blocked_on_stdin(proc) -> None:
    """Wait until a thread of the door blocks reading its standard input, an empty pipe, the one pipe a door reads:
    it has started and read no message. Linux's `wchan` names the kernel function a thread sleeps in (`pipe_read`,
    `anon_pipe_read`)."""
    deadline = time.monotonic() + TIMEOUT
    tasks = Path(f"/proc/{proc.pid}/task")
    while True:
        channels = [(task / "wchan").read_text("utf-8") for task in tasks.iterdir()]
        if any("pipe" in channel for channel in channels):
            return
        assert proc.poll() is None and time.monotonic() < deadline, \
            f"the door never waited for its first message: {channels}"
        time.sleep(0.01)


LINUX_WAIT_CHANNEL = pytest.mark.skipif(not os.path.exists("/proc/self/wchan"),
                                        reason="a thread's wait channel is read from Linux's /proc")


@LINUX_WAIT_CHANNEL
def test_ac234_a_door_takes_its_build_when_it_starts(world, monkeypatch):
    """The copy is edited once the door waits for its first message, no engine running: the door's build is the one it
    started with, not the copy's at its first request."""
    copy = Copy(world, monkeypatch)
    repo = brief_repo(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0

    def edit_once_started(proc) -> None:
        blocked_on_stdin(proc)
        copy.edit()

    session = Session(world, repo, started=edit_once_started)
    assert_stale_exit(session, repo, copy)
    assert engine_stopped(repo), "a stale door started an engine"


@LINUX_WAIT_CHANNEL
def test_ac234_a_stale_mcp_door_answers_every_tool_call_e_client_stale_and_stays_up(world, monkeypatch):
    """A modern host sends no handshake: the copy is edited once the door waits for its first message, the tool
    call, so the door's build is the one it started with (the MCP door takes its build at start too)."""
    copy = Copy(world, monkeypatch)
    repo = brief_repo(world)
    declare_mcp(world, repo)
    door = Mcp(world, repo, era=MODERN)
    blocked_on_stdin(door.proc)
    copy.edit()
    pid = start_edited_engine(world, repo, copy)
    for _ in range(2):
        result = door.tool("resolve", {"address": "DEC-1"})
        text = result["content"][0]["text"]
        assert result.get("isError") is True and "E-CLIENT-STALE" in text, result
        assert f"build {copy.own}" in text and f"build {copy.edited}" in text, text
        assert door.proc.poll() is None, "a stale MCP door exited"
    assert engine_left_serving(repo, pid), \
        f"a stale MCP door stopped the engine of the current build (pid {pid})"
    assert door.close() == 0


def test_an_mcp_door_whose_engine_cannot_start_answers_initialize_with_its_refusal(world):
    """The engine's start fails at once (its log path a directory, as `engine_cannot_start` of test_lsp.py makes it):
    the handshake's admission, the engine's, fails, and the door answers `initialize` with that failure as a Tessera
    refusal, then exits 1 as a refused handshake does (UGD-6), as the LSP door answers its own reads `null` and
    stays up (`test_the_lsp_door_keeps_serving_after_an_engine_failure`). Measured on 2026-11-10: the door wrote no
    answer and exited 1 on an `IsADirectoryError` the engine's client let out of its start."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    engine_log = repo / ".git/tessera/engine.log"
    engine_log.parent.mkdir(parents=True, exist_ok=True)
    engine_log.mkdir()
    door = Mcp(world, repo)
    assert "error" in door.initialized, door.initialized
    assert door.initialized["error"]["data"]["error"]["code"].startswith("E-"), door.initialized
    assert door.close() == 1
