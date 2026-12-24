"""AC-244: an engine out of descriptors, threads or processes pauses its accepts, refuses with the limit, and logs a
vanished peer in one line (`E-ENGINE-EXHAUSTED`).

The accept loop is measured on a real engine process started as its client starts it, its output appended to the
clone's engine log, under an open-file limit its connections spend before it reaches N: the engine serves at most N
connections, never fewer than 16 (its defence of its availability), so only a limit below 16 plus its own
descriptors (5 when idle, measured at this commit) lets connections spend its descriptors. The refusals after the accept are
injected into an engine served on a thread of the test (`support.serving`), at each of the three resources, and asked
by the real client (`tessr` in a process of its own), which checks the engine's proof."""

from __future__ import annotations

import errno
import json
import os
import re
import selectors
import socket
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from support.limited import limited_engine, log_lines, proc_cpu_seconds
from support.serving import asked_of, credential, local_clone, serve_in_thread
from support.world import WAIT_SECONDS
from tessr.doors.client import Client
from tessr.engine import engine as engine_module
from tessr.engine import service as service_module
from tessr.foundation import gitio

OPEN_FILES = 18
"""The engine's open-file limit, soft and hard: N is 16, its floor, and its own 5 descriptors leave 13 for connections,
so held connections spend the limit before N is reached."""
HELD = 40
"""Connections held open against the limit, each trickling one byte a second so the engine never times it out."""
HOLD_SECONDS = 3.0
"""How long the CPU time of the engine is measured while the connections hold its descriptors."""


@pytest.mark.skipif(sys.platform != "linux", reason="the open-file limit and /proc are Linux's here (AC-244)")
def test_ac244_out_of_descriptors_the_engine_pauses_its_accepts_and_says_so_once(world):
    repo = local_clone(world)
    engine, endpoint = limited_engine(world, repo, OPEN_FILES)
    try:
        _held_against_the_limit(world, repo, engine, endpoint)
    finally:
        engine.terminate()
        engine.wait(timeout=30)


def _held_against_the_limit(world, repo: Path, engine: subprocess.Popen, endpoint: dict) -> None:
    """`HELD` connections spend the engine's descriptors for `HOLD_SECONDS` while `tessr status` is asked; then they
    close, and the engine accepts again."""
    held: list[socket.socket] = []
    trickling = threading.Event()
    status: list[subprocess.CompletedProcess] = []
    asking = threading.Thread(target=lambda: status.append(subprocess.run(
        [sys.executable, "-m", "tessr", "status", "--json"], cwd=repo, env=world.env, capture_output=True,
        encoding="utf-8", timeout=120)), daemon=True)
    try:
        for _ in range(HELD):
            held.append(socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=5))

        def trickle() -> None:
            while not trickling.wait(1.0):
                for connection in held:
                    try:
                        connection.send(b"G")
                    except OSError:
                        pass

        threading.Thread(target=trickle, daemon=True).start()
        time.sleep(1.0)
        asking.start()
        before = proc_cpu_seconds(engine.pid)
        time.sleep(HOLD_SECONDS)
        spent = proc_cpu_seconds(engine.pid) - before
        out = [line for line in log_lines(repo) if ": out of " in line]
        assert spent < 0.05 * HOLD_SECONDS, (
            f"the engine spent {spent:.2f} s of CPU in {HOLD_SECONDS:.0f} s out of descriptors: its accept loop spins")
        assert len(out) == 1, f"the log holds {len(out)} lines saying the engine is out: {out}"
        assert re.fullmatch(rf"tessr engine {engine.pid}: out of descriptors \(EMFILE; open-file limit {OPEN_FILES}, "
                            rf"hard {OPEN_FILES}; \d+ threads?\); accepting again every 100 ms", out[0]), out[0]
    finally:
        trickling.set()
        for connection in held:
            connection.close()
    asking.join(timeout=120)
    assert status, "tessr status did not end within 120 s"
    answered = status[0]
    if answered.returncode != 0:
        code = json.loads(answered.stdout)["error"]["code"]
        assert code in ("E-ENGINE-UNREACHABLE", "E-ENGINE-LOST", "E-ENGINE-EXHAUSTED"), answered.stdout
    assert "E-ENGINE-INTERNAL" not in answered.stdout + answered.stderr, answered.stdout
    deadline = time.monotonic() + 15
    while not any(": accepting again after " in line for line in log_lines(repo)):
        assert time.monotonic() < deadline, f"no line says the engine accepts again: {log_lines(repo)}"
        time.sleep(0.1)
    lines = log_lines(repo)
    assert len([line for line in lines if ": out of " in line]) == 1, lines
    again = [line for line in lines if ": accepting again after " in line]
    assert len(again) == 1 and re.fullmatch(rf"tessr engine {engine.pid}: accepting again after \d+\.\d s, \d+ "
                                            r"connections? refused meanwhile", again[0]), again
    assert not any("Traceback" in line for line in lines), "\n".join(lines)


CHURN = 200
"""The idle connections of AC-244's churning flood, each one the engine closes replaced at once."""
CHURN_SECONDS = 120.0
CHURN_STATUS = 6
STAMPED = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3})Z (.*)")
OUT = re.compile(r"tessr engine \d+: out of descriptors \(EMFILE; open-file limit 18, hard 18; \d+ threads?\); "
                 r"accepting again every 100 ms")
AGAIN = re.compile(r"tessr engine \d+: accepting again after \d+\.\d s, \d+ connections? refused meanwhile")
SHORTAGES = re.compile(r"tessr engine \d+: (\d+) more shortages? in the last \d+ s, (\d+) connections? refused in them "
                       r"\(out of [a-z, ]+\)")


class _IdleFlood:
    """`CHURN` connections that never send a byte, each one the engine closes replaced at once, on one thread, every
    connect sent without waiting for an earlier one to be accepted."""

    def __init__(self, port: int):
        self.port = port
        self.selector = selectors.DefaultSelector()
        self.stopped = threading.Event()
        self.replaced = 0
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self.stopped.is_set():
            for _ in range(CHURN - len(self.selector.get_map())):
                connection = socket.socket()
                connection.setblocking(False)
                if connection.connect_ex(("127.0.0.1", self.port)) not in (0, errno.EINPROGRESS):
                    connection.close()
                    continue
                self.selector.register(connection, selectors.EVENT_READ)
            for key, _ in self.selector.select(timeout=0.1):
                try:
                    ended = key.fileobj.recv(4096) == b""
                except OSError:
                    ended = True
                if ended:
                    self.selector.unregister(key.fileobj)
                    key.fileobj.close()
                    self.replaced += 1

    def stop(self) -> None:
        self.stopped.set()
        self.thread.join(timeout=30)
        for key in list(self.selector.get_map().values()):
            key.fileobj.close()


def _stamped(repo: Path) -> list[tuple[datetime, str]]:
    """The engine log's lines with the instant each was written."""
    lines = []
    for line in (repo / ".git/tessera/engine.log").read_text("utf-8", "replace").splitlines():
        found = STAMPED.fullmatch(line)
        if found:
            lines.append((datetime.fromisoformat(found[1]), found[2]))
    return lines


@pytest.mark.skipif(sys.platform != "linux", reason="the open-file limit and /proc are Linux's here (AC-244)")
def test_ac244_a_churning_flood_at_the_limit_writes_one_line_about_its_shortage_a_minute(world, monkeypatch):
    """AC-244 as amended 2026-11-05: under an open-file limit of 18, `CHURN` connections that never finish their heads,
    replaced at once, for 2 minutes. The engine's idle period is made longer than the flood, which no admitted request
    may interrupt for a minute. The rate of `E-ENGINE-EXHAUSTED` among the status attempts is printed, not gated. It waits on the real clock but keeps
    no core busy (1.1 s of CPU over its 120 s, measured 2026-11-20), and the delay the load of other tests can add to
    the engine's lines, a scheduling delay, is far inside the 60 s its verdict reads, so it runs in the parallel half."""
    monkeypatch.setitem(world.env, "TESSR_ENGINE_IDLE_SECONDS", str(10 * CHURN_SECONDS))
    repo = local_clone(world)
    engine, endpoint = limited_engine(world, repo, OPEN_FILES)
    flood = _IdleFlood(endpoint["port"])
    asked: list[subprocess.CompletedProcess] = []

    def ask(at: float) -> None:
        time.sleep(at)
        asked.append(subprocess.run([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo, env=world.env,
                                    capture_output=True, encoding="utf-8", timeout=CHURN_SECONDS + 60))

    askers = [threading.Thread(target=ask, args=(5 + k * (CHURN_SECONDS - 10) / CHURN_STATUS,), daemon=True)
              for k in range(CHURN_STATUS)]
    before = len(_stamped(repo))
    try:
        flood.thread.start()
        began = datetime.now(timezone.utc).replace(tzinfo=None)
        for asker in askers:
            asker.start()
        time.sleep(CHURN_SECONDS)
        flood.stop()
        for asker in askers:
            asker.join(timeout=60)
    finally:
        flood.stopped.set()
        engine.terminate()
        engine.wait(timeout=30)
    lines = _stamped(repo)[before:]
    written = [f"{at.time()} {line}" for at, line in lines]
    assert flood.replaced > 0, "the engine closed none of the flood's connections: the flood proves nothing"
    assert not any("Traceback" in line for _, line in lines), "\n".join(written)
    about = [(at, line) for at, line in lines if OUT.fullmatch(line) or AGAIN.fullmatch(line)
             or SHORTAGES.fullmatch(line)]
    first = [(at, line) for at, line in about if (at - began).total_seconds() < 60]
    assert len(first) == 2 and OUT.fullmatch(first[0][1]) and AGAIN.fullmatch(first[1][1]), (
        "in the flood's first 60 s, one out-of line and its accepting-again line:\n" + "\n".join(written))
    later = about[2:]
    assert later and all(SHORTAGES.fullmatch(line) for _, line in later), (
        "every later line about the shortage counts the shortages since the one before:\n" + "\n".join(written))
    assert all(int(SHORTAGES.fullmatch(line)[1]) > 0 for _, line in later), "\n".join(written)
    for (earlier, line), (at, next_line) in zip(about, about[1:]):
        if OUT.fullmatch(line) and AGAIN.fullmatch(next_line):
            continue
        assert (at - earlier).total_seconds() >= 60, (
            f"two lines about a shortage {(at - earlier).total_seconds():.1f} s apart:\n" + "\n".join(written))
    for at, _ in lines:
        window = [later_at for later_at, _ in lines if 0 <= (later_at - at).total_seconds() < 60]
        assert len(window) <= 3, f"{len(window)} lines within 60 s from {at.time()}:\n" + "\n".join(written)
    assert len(asked) == CHURN_STATUS, f"{len(asked)} of {CHURN_STATUS} status attempts ended"
    codes = []
    for answered in asked:
        assert "E-ENGINE-INTERNAL" not in answered.stdout + answered.stderr, answered.stdout
        if answered.returncode == 0:
            codes.append("exit 0")
            continue
        code = json.loads(answered.stdout)["error"]["code"]
        assert code in ("E-ENGINE-EXHAUSTED", "E-ENGINE-UNREACHABLE", "E-ENGINE-LOST"), answered.stdout
        codes.append(code)
    print(f"AC-244 churning flood: {codes.count('E-ENGINE-EXHAUSTED')} of {CHURN_STATUS} status attempts answered "
          f"E-ENGINE-EXHAUSTED; all: {codes}")


def _refused(kind: str):
    """The OS refusal of one resource, as the engine meets it."""
    if kind == "descriptor":
        return OSError(errno.EMFILE, os.strerror(errno.EMFILE))
    if kind == "thread":
        return RuntimeError("can't start new thread")
    return BlockingIOError(errno.EAGAIN, os.strerror(errno.EAGAIN))


NAMES = {"descriptor": ("EMFILE", "descriptors"), "thread": ("can't start new thread", "threads"),
         "git process": ("EAGAIN", "processes")}


def _expected_next(resend: bool) -> str:
    """ADR-26.2.24.7's rows 22 and 23, as ruled on 2026-12-02, byte for byte."""
    return {("nt", True): "if a process you started holds the engine's connections: end it, then send the request "
                          "again; if none does: stop the engine, then send the request again: tessr system engine stop",
            ("nt", False): "if a process you started holds the engine's connections: end it; if none does: tessr "
                           "system engine stop; then read the state before sending it again: tessr status && git status",
            ("posix", True): "if a process you started holds the engine's connections: end it, then send the request "
                             "again; if none does: raise the shell's limits with ulimit -n and ulimit -u, stop the "
                             "engine so its next start inherits them, then send the request again: tessr system engine "
                             "stop",
            ("posix", False): "if a process you started holds the engine's connections: end it; if none does: raise "
                              "the shell's limits with ulimit -n and ulimit -u, then stop the engine so its next start "
                              "inherits them: tessr system engine stop; then read the state before sending it again: "
                              "tessr status && git status"}[("nt" if os.name == "nt" else "posix", resend)]


@pytest.mark.parametrize("kind", ["descriptor", "thread", "git process"])
def test_ac244_a_read_refused_a_resource_after_its_admission_is_exhausted_never_internal(world, monkeypatch, kind):
    """`tessr status`, admitted by the key's proof, then refused a descriptor, a thread or a git process: answered
    `E-ENGINE-EXHAUSTED` with the engine's proof (the client checks it), exit 2, never sent again."""
    repo = local_clone(world)
    serve_in_thread(world, monkeypatch, repo)
    calls: list[str] = []
    real = gitio.subprocess.Popen

    def refuse_git(argv, *args, **kwargs):
        if argv and argv[0] == gitio.git_program(os.environ.get("PATH")):
            calls.append("git")
            raise _refused(kind)
        return real(argv, *args, **kwargs)

    def refuse(self, refresh=None):
        calls.append("status")
        raise _refused(kind)

    with monkeypatch.context() as patch:
        if kind == "git process":
            patch.setattr(gitio.subprocess, "Popen", refuse_git)
        else:
            patch.setattr(service_module.Service, "status", refuse)
        asked = world.tessr(repo, "status", "--json")
    assert asked.code == 2, (asked.code, asked.out, asked.err)
    error = asked.error()
    name, resource = NAMES[kind]
    assert error["code"] == "E-ENGINE-EXHAUSTED", error
    assert error["message"] == "the engine has no free descriptor, thread or process to serve the request", error
    assert error["expected"] == "a free descriptor, thread and process", error
    assert f"({name}), in a read, which changed nothing; out of {resource}; " in error["found"], error["found"]
    assert os.name == "nt" or "open-file limit" in error["found"], error["found"]
    assert "Traceback" not in error["found"], error["found"]
    assert error["next"] == _expected_next(True), error["next"]
    if kind == "git process":
        assert calls, "no git process was asked for"
    else:
        assert calls == ["status"], f"the client sent the refused request {len(calls)} times"


def test_ac244_a_mint_refused_while_it_ran_says_to_read_the_state_first_and_is_not_sent_again(world, monkeypatch):
    repo = local_clone(world)
    serve_in_thread(world, monkeypatch, repo)
    calls: list[int] = []

    def refuse(self, requests):
        calls.append(len(requests))
        raise _refused("descriptor")

    with monkeypatch.context() as patch:
        patch.setattr(service_module.Service, "mint", refuse)
        minted = world.tessr(repo, "mint", "dec", "Refused", "--json")
    assert minted.code == 2, (minted.code, minted.out, minted.err)
    error = minted.error()
    assert error["code"] == "E-ENGINE-EXHAUSTED", error
    assert "(EMFILE), while mint ran (its effect may be partial); out of descriptors; " in error["found"], error
    assert error["next"] == _expected_next(False), error["next"]
    assert calls == [1], f"the client sent the refused mint {len(calls)} times"


def _reset_on_close(connection: socket.socket) -> None:
    """Close with a reset (`SO_LINGER` 0), so the engine's next write to the connection fails."""
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    connection.close()


def test_ac244_a_client_gone_before_its_admitted_answer_leaves_one_line_and_no_traceback(world, monkeypatch, capsys):
    repo = local_clone(world)
    answering = threading.Event()

    def slow(self, refresh=None):
        answering.set()
        time.sleep(0.5)
        return {}

    engine = serve_in_thread(world, monkeypatch, repo).engine
    monkeypatch.setattr(service_module.Service, "status", slow)
    capsys.readouterr()
    connection = socket.create_connection(("127.0.0.1", engine.port), timeout=10)
    body = json.dumps(asked_of(engine, "GET", "/v1/status")).encode("utf-8")
    head = {"Host": f"127.0.0.1:{engine.port}", **credential(engine.key, engine.clone, "GET", "/v1/status"), "X-Tessera-API": "1",
            "X-Tessera-Build": engine.build, "Content-Length": str(len(body))}
    connection.sendall(("GET /v1/status HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in head.items())
                        + "\r\n").encode("ascii") + body)
    assert answering.wait(10), "the engine never began to answer"
    _reset_on_close(connection)
    deadline = time.monotonic() + 10
    written = ""
    while "a client closed its connection" not in written:
        assert time.monotonic() < deadline, f"no line names the client gone: {written!r}"
        time.sleep(0.05)
        written += capsys.readouterr().err
    lines = [line for line in written.splitlines() if "a client closed its connection" in line]
    assert len(lines) == 1 and re.fullmatch(
        rf"tessr engine {os.getpid()}: a client closed its connection before the 200 answer to GET /v1/status was "
        rf"written \(({'|'.join(GONE_NAMES)})\)", lines[0]), lines
    assert "Traceback" not in written, written


def test_ac244_a_thousand_unadmitted_clients_gone_before_their_refusal_leave_at_most_one_line(
        world, monkeypatch, capsys):
    """The lines are counted once the engine has served the whole flood, whatever the machine's load: a request with
    the credential, sent after the flood, is accepted after every flood connection (the accept queue is first in, first
    out), and once it is answered and no connection is open, every flood connection's thread has ended. The flood and
    its serving may then span more than a minute, which allows a line for each minute begun."""
    repo = local_clone(world)
    engine = serve_in_thread(world, monkeypatch, repo).engine
    connections = engine.server.RequestHandlerClass.connections
    capsys.readouterr()
    began = time.monotonic()
    for _ in range(1000):
        connection = socket.create_connection(("127.0.0.1", engine.port), timeout=10)
        connection.sendall(f"GET /v1/status HTTP/1.1\r\nHost: 127.0.0.1:{engine.port}\r\n\r\n".encode("ascii"))
        _reset_on_close(connection)
    status, _ = Client(repo).request("GET", "/v1/status", start=False)
    assert status == 200, f"the request sent after the flood was answered {status}"
    served_by = time.monotonic() + WAIT_SECONDS
    while len(connections) and time.monotonic() < served_by:
        time.sleep(0.05)
    assert len(connections) == 0, f"{len(connections)} connections still open {WAIT_SECONDS:g} s after the flood"
    served = time.monotonic() - began
    written = capsys.readouterr().err
    lines = [line for line in written.splitlines() if re.search(r": \d+ unadmitted connections? closed in the last ", line)]
    assert 1 <= len(lines) <= 1 + int(served // 60), f"{len(lines)} lines for a flood served in {served:.1f} s: {lines}"
    assert re.fullmatch(rf"tessr engine {os.getpid()}: {agreeing('unadmitted connection', 'unadmitted connections')} "
                        rf"closed in the last 60 s \(\d+ past the head deadline, \d+ over the head size, \d+ given way, "
                        rf"{agreeing('gone before its refusal', 'gone before their refusal')}, \d+ at the stop\)",
                        lines[0]), lines[0]
    assert "Traceback" not in written, written


def agreeing(one: str, many: str) -> str:
    """A pattern for a count and its words in agreement (AC-281): `1 <one>`, or any other count and `<many>`."""
    return rf"(?:1 {re.escape(one)}|(?:0|[2-9]|[1-9]\d+) {re.escape(many)})"


CUTS = ["reset", "wait", "short"]
"""How an admitted request's body ends before its `Content-Length`: a reset,
the per-byte wait passing, a close short of the length."""
RESET_NAME = errno.errorcode[errno.ECONNRESET]
"""A reset as the engine names it, the error's own name on this OS: `ECONNRESET`, `WSAECONNRESET` on Windows."""
GONE_NAMES = sorted({RESET_NAME, errno.errorcode[errno.EPIPE], errno.errorcode[errno.ECONNABORTED]})
"""The names a write to a client already gone fails with, each the error's own on this OS: a reset, a broken pipe, and on
Windows an abort (`WSAECONNABORTED`)."""
CUT_ERRORS = {"reset": RESET_NAME, "wait": "TimeoutError", "short": "EOF"}


@pytest.mark.parametrize("cut", CUTS)
def test_ac244_a_body_not_read_whole_is_not_served_and_leaves_one_line(world, monkeypatch, capsys, cut):
    repo = local_clone(world)
    monkeypatch.setattr(engine_module, "PEER_WAIT_SECONDS", 0.5)
    engine = serve_in_thread(world, monkeypatch, repo).engine
    alloc = world.git(repo, "for-each-ref", "refs/tessera/alloc/")
    capsys.readouterr()
    body = json.dumps(asked_of(engine, "POST", "/v1/mint", {"registry": "dec", "title": "cut", "provisional": False})
                      ).encode("utf-8")
    connection = socket.create_connection(("127.0.0.1", engine.port), timeout=10)
    head = {"Host": f"127.0.0.1:{engine.port}", **credential(engine.key, engine.clone, "POST", "/v1/mint"), "X-Tessera-API": "1",
            "X-Tessera-Build": engine.build, "Content-Type": "application/json", "Content-Length": str(len(body)),
            "Expect": "100-continue"}
    connection.sendall(("POST /v1/mint HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in head.items())
                        + "\r\n").encode("ascii"))
    answered = b""
    while b"\r\n\r\n" not in answered:
        answered += connection.recv(4096)
    assert answered.startswith(b"HTTP/1.1 100"), f"expected the go-ahead, found {answered!r}"
    connection.sendall(body[:len(body) // 2])
    if cut == "reset":
        time.sleep(0.2)
        _reset_on_close(connection)
    elif cut == "short":
        connection.shutdown(socket.SHUT_WR)
    expected = (rf"tessr engine {os.getpid()}: the body of a request to POST /v1/mint was not read whole "
                rf"\({CUT_ERRORS[cut]}\); it was not served")
    deadline = time.monotonic() + 10
    written = ""
    while "was not read whole" not in written:
        assert time.monotonic() < deadline, f"{cut}: no line names the body not read whole: {written!r}"
        time.sleep(0.05)
        written += capsys.readouterr().err
    if cut != "reset":
        rest = connection.recv(4096)
        assert rest == b"", f"{cut}: the request was answered, not closed unanswered: {rest!r}"
        connection.close()
    time.sleep(0.2)
    written += capsys.readouterr().err
    lines = [line for line in written.splitlines() if "was not read whole" in line]
    assert len(lines) == 1 and re.fullmatch(expected, lines[0]), f"{cut}: expected one line {expected!r}: {lines}"
    assert "Traceback" not in written, f"{cut}: {written}"
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/") == alloc, f"{cut}: the cut mint granted a number"


def test_ac244_an_infinite_open_file_limit_gives_the_1024_budget(monkeypatch):
    from tessr.engine import connections
    if os.name == "nt":
        pytest.skip("Windows has no open-file limit: its budget is 1 024 already (UG-21.1)")
    import resource
    monkeypatch.setattr(resource, "getrlimit", lambda which: (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
    assert connections.capacity().budget == 1024


def test_ac244_count_lines_are_60_s_apart_and_count_every_closure_since_the_last(monkeypatch, capsys):
    """The watch runs every 0.1 s in the engine; here a clock under the test's control moves 0.5 s a step, and one
    unadmitted connection is closed every third step."""
    from tessr.engine import connections
    now = [1000.0]
    monkeypatch.setattr(connections.time, "monotonic", lambda: now[0])
    held = connections.Connections(connections.Capacity(16, 1024, 1, 1))
    since = 0
    lines: list[tuple[float, int, int]] = []
    capsys.readouterr()
    for step in range(600):
        now[0] += 0.5
        if step % 3 == 0:
            with socket.socket() as sock:
                held.gone(connections.Connection(sock, now[0]))
            since += 1
        held.watch()
        for line in capsys.readouterr().err.splitlines():
            counted = int(re.match(r"tessr engine \d+: (\d+) unadmitted connections? closed", line).group(1))
            lines.append((now[0], counted, since))
            since = 0
    assert len(lines) >= 4, lines
    gaps = [later[0] - earlier[0] for earlier, later in zip(lines, lines[1:])]
    assert all(gap >= 60 for gap in gaps), f"two count lines less than 60 s apart: {gaps}"
    assert all(counted == closures for _, counted, closures in lines), \
        f"a line that does not count every closure since the one before (time, counted, closures): {lines}"


def test_ac244_a_shortage_every_5_s_writes_one_line_about_it_a_minute_and_counts_every_one(monkeypatch, capsys):
    """One line about a shortage a minute: on a clock under the test's control, moving 0.1 s a step as the
    engine's watch does, a shortage begins every 5 s for 3 minutes, alternately at the accept and at a thread's start,
    each with 1 to 3 refusals and ending 1 s after it began. The lines are 60 s apart but an accepting-again line after
    its own out-of line, and their counts add up to the shortages and refusals driven, none lost, none counted
    twice."""
    from tessr.engine.limits import DESCRIPTORS, THREADS, Refusal, Shortages
    now = [5000.0]
    monkeypatch.setattr(engine_module.limits.time, "monotonic", lambda: now[0])
    shortages = Shortages(0.1)
    refusals = {"accept": Refusal(DESCRIPTORS, "[Errno 24] Too many open files", "EMFILE"),
                "thread": Refusal(THREADS, "can't start new thread", "can't start new thread")}
    driven = refused = 0
    lines: list[tuple[float, str]] = []
    capsys.readouterr()
    for step in range(1800 + 700):
        now[0] = round(now[0] + 0.1, 1)
        tick = step % 50
        if step < 1800:
            at = "accept" if (step // 50) % 2 == 0 else "thread"
            if tick == 0:
                driven += 1
            if tick < (step // 50) % 3 + 1:
                shortages.refused(refusals[at], at)
                refused += 1
            if tick == 10:
                shortages.succeeded(at)
        shortages.watch()
        for line in capsys.readouterr().err.splitlines():
            lines.append((now[0], line))
    shown = "\n".join(f"{at:.1f} {line}" for at, line in lines)
    assert driven == 36, driven
    again = re.compile(r"tessr engine \d+: accepting again after \d+\.\d s, (\d+) connections? refused meanwhile")
    out = re.compile(r"tessr engine \d+: out of (descriptors|threads) \(.*\); accepting again every 100 ms")
    counted = re.compile(r"tessr engine \d+: (\d+) more shortages? in the last (\d+) s, (\d+) connections? refused in "
                         r"them \(out of (descriptors, threads|descriptors|threads)\)")
    assert all(again.fullmatch(line) or out.fullmatch(line) or counted.fullmatch(line) for _, line in lines), shown
    for (earlier, line), (at, next_line) in zip(lines, lines[1:]):
        if out.fullmatch(line) and again.fullmatch(next_line):
            continue
        assert at - earlier >= 60, f"two lines about a shortage {at - earlier:.1f} s apart:\n{shown}"
    pairs = sum(1 for _, line in lines if out.fullmatch(line))
    assert pairs == sum(1 for _, line in lines if again.fullmatch(line)), shown
    shortages_written = pairs + sum(int(counted.fullmatch(line)[1]) for _, line in lines if counted.fullmatch(line))
    refused_written = (sum(int(again.fullmatch(line)[1]) for _, line in lines if again.fullmatch(line))
                       + sum(int(counted.fullmatch(line)[3]) for _, line in lines if counted.fullmatch(line)))
    assert (shortages_written, refused_written) == (driven, refused), (
        f"the lines count {shortages_written} shortages and {refused_written} refusals, {driven} and {refused} were "
        f"driven:\n{shown}")
    assert pairs == 1 and sum(1 for _, line in lines if counted.fullmatch(line)) == 3, shown
