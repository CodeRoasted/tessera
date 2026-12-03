"""An engine's last instant (UG-21.1, a side effect's body waits for the engine's go-ahead; a stop answers what it
accepted; the stale-client amendment; UG-20.1 `E-ENGINE-LOST`; UG-19.1; AC-240): the engine gives the go-ahead (`100
Continue`) on no connection it accepts once its stop has drained; a side effect sent while its engine ends, its
connection closed after the drain or reset in the listening socket's queue, is answered by the engine that replaces it,
served once; and each stop writes one line to the engine log naming its cause.

The ending engine is the real one, `serve` on a thread of the test (`support.serving`), held at a named point of its
stop: in `server.shutdown`, which the stop calls once it has drained, so the engine still accepts and answers nothing;
or in `server_close`, once it accepts no more, so a connection waits in its listening socket's queue until the close
resets it. The test learns that a connection reached the held engine from the engine itself (a connection it did not
count, or its listening socket readable), never from a pause. The stop is asked by a client of another build, as a
client older than AC-234 asks it. The engine that replaces it is the one the client under test starts, a process."""

from __future__ import annotations

import json
import os
import re
import select
import socket
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from support.builds import engine_stopped
from support.leaks import threads_started_since
from support.serving import Served, credential, local_clone, serve_in_thread, stop_served
from support.world import FORMS_REGISTRIES, clone_of, write_lf
from tessr import API_VERSION
from tessr.citations import identity
from tessr.foundation.wire import BUILD_HEADER, build_digest

OLD_BUILD = "ab" * 32
"""The build a client older than AC-234 sends: not this package's."""
HOLD_SECONDS = 60.0
"""How long the held engine waits for the test; past it the test fails on what it awaited."""
REQUEST_SECONDS = 90.0
"""How long the request under test may take, the replacing engine's start included."""
POLICY = "\n[policy]\nadopt_on_commit = true\n"
CANDIDATES = ("docs/dec/first.md", "docs/dec/second.md")


def _head(path: str, served: Served, build: str, extra: str = "", length: int = 0) -> bytes:
    proof = "".join(f"{name}: {value}\r\n" for name, value in credential(served.engine.key, served.engine.clone, "POST", path).items())
    return (f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{served.engine.port}\r\n{proof}"
            f"X-Tessera-API: {API_VERSION}\r\n{BUILD_HEADER}: {build}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {length}\r\n{extra}\r\n").encode("ascii")


def _until(sock: socket.socket, end: bytes) -> bytes:
    data = b""
    while end not in data:
        chunk = sock.recv(65536)
        if not chunk:
            break
        data += chunk
    return data


def _to_close(sock: socket.socket) -> bytes:
    data = b""
    try:
        while chunk := sock.recv(65536):
            data += chunk
    except ConnectionResetError:
        pass
    return data


def _ask_stop(served: Served, build: str) -> None:
    """`shutdown` sent as a client of `build` sends it, in one step; its answer read whole, to its `Content-Length`: the
    engine ends the connection only once it has released its lock, which a held stop has not."""
    with socket.create_connection(("127.0.0.1", served.engine.port), timeout=HOLD_SECONDS) as sock:
        sock.sendall(_head("/v1/shutdown", served, build, "Connection: close\r\n"))
        head = _until(sock, b"\r\n\r\n")
        header, _, body = head.partition(b"\r\n\r\n")
        length = int(re.search(rb"(?im)^content-length:\s*(\d+)\r?$", header)[1])
        while len(body) < length:
            chunk = sock.recv(65536)
            assert chunk, f"the stop's answer ended after {header + body!r}"
            body += chunk
    assert header.startswith(b"HTTP/1.1 200 "), f"the stop was answered {header + body!r}"


class Hold:
    """The served engine held at `at` of its stop until `release` is set: `drained`, in `server.shutdown`, which the stop
    calls once nothing is left to answer; `queued`, in `server_close`, until its listening socket holds a connection in
    its queue. `reached` is set once the engine is held; `uncounted` once it accepts a connection it does not count."""

    def __init__(self, at: str):
        self.at = at
        self.reached = threading.Event()
        self.release = threading.Event()
        self.uncounted = threading.Event()
        self.waiting: list[bool] = []

    def handler(self, base: type, engine: Any) -> type:
        hold = self

        class Watched(base):
            def setup(self) -> None:
                super().setup()
                if not self.counted:
                    hold.uncounted.set()

        return Watched

    def install(self, served: Served) -> None:
        server = served.engine.server
        if self.at == "drained":
            shutdown = server.shutdown

            def held_shutdown() -> None:
                self.reached.set()
                self.release.wait(HOLD_SECONDS)
                shutdown()

            server.shutdown = held_shutdown
            return
        close = server.server_close

        def held_close() -> None:
            self.reached.set()
            readable, _, _ = select.select([server.socket], [], [], HOLD_SECONDS)
            self.waiting.append(bool(readable))
            close()

        server.server_close = held_close


def _served(world, monkeypatch, repo: Path, hold: Hold) -> Served:
    served = serve_in_thread(world, monkeypatch, repo, handler=hold.handler)
    hold.install(served)
    return served


# -- no go-ahead after the drain (UG-21.1) ----------------------------------------------------------------------------

def test_ac240_the_engine_gives_no_go_ahead_on_a_connection_it_accepts_after_its_drain(world, monkeypatch):
    """Before the stop, a side effect's headers asking for the go-ahead are given it, so the engine gives one at all;
    once the stop has drained, a connection the engine accepts is given none."""
    repo = local_clone(world)
    hold = Hold("drained")
    served = _served(world, monkeypatch, repo, hold)
    with socket.create_connection(("127.0.0.1", served.engine.port), timeout=HOLD_SECONDS) as sock:
        sock.sendall(_head("/v1/undeclared", served, build_digest(), "Expect: 100-continue\r\n", 2))
        before = _until(sock, b"\r\n\r\n")
        sock.sendall(b"{}")
    assert before.startswith(b"HTTP/1.1 100 Continue\r\n"), f"before the stop the engine answered {before!r}"
    _ask_stop(served, OLD_BUILD)
    try:
        assert hold.reached.wait(HOLD_SECONDS), "the stop never drained"
        with socket.create_connection(("127.0.0.1", served.engine.port), timeout=HOLD_SECONDS) as sock:
            sock.sendall(_head("/v1/mint", served, build_digest(), "Expect: 100-continue\r\n", 2))
            after = _to_close(sock)
        assert hold.uncounted.is_set(), "the connection was not one the drained engine accepted"
    finally:
        hold.release.set()
    assert b"100 Continue" not in after, (
        f"the drained engine answered a connection it will not serve {after!r}; the go-ahead is given only on a "
        "connection the stop waits for (UG-21.1)")


REFUSED = ("credential", "build", "stopping")
"""What the engine refuses a side effect's headers for before its go-ahead: a wrong proof of its key, another build, its
stop."""


def _held_into_the_stop(served: Served) -> socket.socket:
    """A connection the engine counts, its request's headers sent in one step and its body not, so the engine waits for
    the body and the stop waits for the connection; returned once the engine counts it."""
    sock = socket.create_connection(("127.0.0.1", served.engine.port), timeout=HOLD_SECONDS)
    sock.sendall(_head("/v1/undeclared", served, build_digest(), "", 2))
    deadline = time.monotonic() + HOLD_SECONDS
    while served.engine.in_flight < 1:
        assert time.monotonic() < deadline, "the engine never counted the held connection"
        time.sleep(0.01)
    return sock


@pytest.mark.parametrize("refused", REFUSED)
def test_ac240_a_side_effect_refused_before_its_go_ahead_gets_its_final_status_and_no_go_ahead(world, monkeypatch, refused):
    """The engine checks a side effect's credential, its build and its own stop before it gives the go-ahead: refused, the
    request gets its final status alone, and the connection closes, since its body is not sent (UG-21.1, a final status
    instead of the go-ahead is the answer, and no body is sent)."""
    repo = local_clone(world)
    served = serve_in_thread(world, monkeypatch, repo)
    held = None
    if refused == "stopping":
        held = _held_into_the_stop(served)
        _ask_stop(served, OLD_BUILD)
    head = _head("/v1/mint", served, OLD_BUILD if refused == "build" else build_digest(), "Expect: 100-continue\r\n", 2)
    if refused == "credential":
        head = re.sub(rb"Authorization: Tessera [0-9a-f]{64}", b"Authorization: Tessera " + b"0" * 64, head)
    try:
        with socket.create_connection(("127.0.0.1", served.engine.port), timeout=HOLD_SECONDS) as sock:
            sock.sendall(head)
            answer = _to_close(sock)
    finally:
        if held is not None:
            held.sendall(b"{}")
            _to_close(held)
            held.close()
    status = {"credential": b"403", "build": b"409", "stopping": b"503"}[refused]
    assert answer.startswith(b"HTTP/1.1 " + status + b" "), (
        f"refused ({refused}) before its go-ahead, the side effect was answered {answer!r}; the go-ahead is given only "
        "once the credential, the build and the engine's stop are checked (UG-21.1)")
    assert b"\r\nConnection: close\r\n" in answer.partition(b"\r\n\r\n")[0] + b"\r\n", (
        f"the final status given instead of the go-ahead keeps its connection alive: {answer!r}")


# -- a side effect sent while its engine ends is answered by the next one (UG-21.1) ------------------------------------

def _rows(world, repo: Path) -> list[list[str]]:
    entries = world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or ""
    return [line.split("\t") for line in entries.splitlines() if line]


REQUESTS = {
    "adopt-staged": ("system", "pre-commit"),
    "mint": ("mint", "dec", "Once", "--json"),
}
"""The pre-commit hook, whose first step is the staged adoption, by hand with the index the hook names, and a mint of
the package's build."""


@pytest.mark.parametrize("at", ["drained", "queued"])
@pytest.mark.parametrize("request_", sorted(REQUESTS))
def test_ac240_a_side_effect_sent_while_its_engine_ends_is_answered_by_the_engine_that_replaces_it(world, monkeypatch,
                                                                                            request_, at):
    """The engine is stopped by a client of another build; the side effect reaches it after the drain, where it is
    closed unanswered, or in its listening socket's queue, which its close resets: the failures of the pre-commit
    `adopt` on 2026-11-04 at 21:06 and 21:09. The client sends it again; the engine it starts answers, exit 0, and the
    ledger records each candidate, or the mint, once."""
    repo = world.repo("repo")
    world.write_config(repo, FORMS_REGISTRIES + POLICY, remote="")
    world.commit_all(repo, "configuration with adopt_on_commit")
    hold = Hold(at)
    served = _served(world, monkeypatch, repo, hold)
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.err
    for path in CANDIDATES:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, f"# {Path(path).stem}\n")
    world.git(repo, "add", *CANDIDATES)
    before = _rows(world, repo)
    _ask_stop(served, OLD_BUILD)
    finished: list[Any] = []
    try:
        assert hold.reached.wait(HOLD_SECONDS), f"the stop never reached {at}"
        sender = threading.Thread(target=lambda: finished.append(world.tessr(
            repo, *REQUESTS[request_], env={"GIT_INDEX_FILE": str(repo / ".git/index")})), daemon=True)
        sender.start()
        if at == "drained":
            assert hold.uncounted.wait(HOLD_SECONDS), f"{request_} never reached the drained engine"
    finally:
        hold.release.set()
    served.thread.join(timeout=HOLD_SECONDS)
    sender.join(timeout=REQUEST_SECONDS)
    if at == "queued":
        assert hold.waiting == [True], f"{request_} never waited in the closing engine's queue: {hold.waiting}"
    assert finished, f"{request_} still runs {REQUEST_SECONDS:.0f} s after its engine was held"
    result = finished[0]
    assert result.code == 0, (
        f"{request_} sent while its engine ends ({at}) exited {result.code}: {result.out.strip()} {result.err.strip()}; "
        "a side effect lost before the go-ahead was not served, and is sent again (UG-21.1)")
    assert served.returned == [0], f"the ending engine's serve returned {served.returned}"
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint["pid"] != os.getpid() and endpoint["build"] == build_digest(), (
        f"no engine of this build replaced the ended one: {endpoint}")
    added = [row for row in _rows(world, repo) if row not in before]
    if request_ == "mint":
        assert len(added) == 1, f"the ledger granted {len(added)} numbers to one mint: {added}"
        assert result.json()["id"] == f"DEC-{added[0][0]}", (result.out, added)
    else:
        locators = sorted(row[2] for row in added)
        assert locators == sorted(Path(path).name for path in CANDIDATES), (
            f"each candidate adopted once: the ledger added {added}")


# -- each stop names its cause in the engine log (UG-21.3) ------------------------------------------------------------

STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z "
"""The UTC time every line of the engine log starts with, and its space (UG-19.1): the stop line's only time."""
STOPS = ("asked-by-another-build", "asked-by-engine-stop", "idle")


def _stop_lines(repo: Path, pid: int) -> list[str]:
    """Every line of the engine log naming engine `pid` stopping, whole, its stamp included."""
    log = repo / ".git/tessera/engine.log"
    text = log.read_text("utf-8", errors="replace") if log.exists() else ""
    return [line for line in text.split("\n") if f"tessr engine {pid}: stopping" in line]


@pytest.mark.parametrize("cause", STOPS)
def test_ac240_each_stop_writes_one_line_naming_its_cause(world, cause):
    """A stop asked by a client of another build names that build, the engine's, and the package's on disk; one asked by
    `tessr system engine stop` names the asker's own; an idle exit names the idle period."""
    repo = local_clone(world)
    idle = {"TESSR_ENGINE_IDLE_SECONDS": "1"} if cause == "idle" else {}
    started = world.tessr(repo, "status", env=idle)
    assert started.code == 0, started.err
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    pid, build = endpoint["pid"], build_digest()
    if cause == "asked-by-another-build":
        with socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=HOLD_SECONDS) as sock:
            proof = "".join(f"{name}: {value}\r\n" for name, value in
                            credential(endpoint["key"], clone_of(repo), "POST", "/v1/shutdown").items())
            sock.sendall((f"POST /v1/shutdown HTTP/1.1\r\nHost: 127.0.0.1:{endpoint['port']}\r\n{proof}"
                          f"X-Tessera-API: {API_VERSION}\r\n{BUILD_HEADER}: {OLD_BUILD}\r\n"
                          "Content-Length: 0\r\nConnection: close\r\n\r\n").encode("ascii"))
            assert _to_close(sock).startswith(b"HTTP/1.1 200 ")
        asker = OLD_BUILD
    elif cause == "asked-by-engine-stop":
        stopped = world.tessr(repo, "system", "engine", "stop")
        assert stopped.code == 0, stopped.err
        asker = build
    assert engine_stopped(repo), f"the engine {pid} still holds its lock ({cause})"
    lines = _stop_lines(repo, pid)
    if cause == "idle":
        pattern = rf"{STAMP}tessr engine {pid}: stopping, idle for (\d+) seconds"
    else:
        pattern = (rf"{STAMP}tessr engine {pid}: stopping, asked by a client of build {asker}; this engine is of "
                   rf"build {build}, the package on disk of build {build}")
    assert len(lines) == 1, (
        f"the engine log holds {len(lines)} stop lines of engine {pid} ({cause}): {lines}; each stop writes one naming "
        "its cause (UG-21.3)")
    matched = re.fullmatch(pattern, lines[0])
    assert matched, (f"the stop line {lines[0]!r} is not the log's stamp then the cause, with no other time, as "
                     f"{pattern!r} (UG-21.3)")
    if cause == "idle":
        assert int(matched[1]) >= 1, lines[0]


def test_every_thread_serve_started_has_ended_when_it_returns(world, monkeypatch):
    """An engine served on a thread of the test, a worker of its attribution pool started, stopped by `tessr system engine
    stop`: once `serve` has returned, no thread it started is alive, its serial worker, its stop, its idle watch, its
    connection watch and its pool's worker included, so an engine in a process that goes on leaves nothing running
    behind it."""
    repo = local_clone(world)
    before = set(threading.enumerate())
    served = serve_in_thread(world, monkeypatch, repo)
    assert identity.POOL.run([threading.current_thread]) != [threading.current_thread()], "no pool worker ran the task"
    stop_served(repo, served.thread, HOLD_SECONDS)
    assert served.returned == [0], f"serve returned {served.returned} {HOLD_SECONDS:.0f} s after the stop was answered"
    left = threads_started_since(before)
    assert not left, f"serve returned with {len(left)} threads it started still alive: {left}"
