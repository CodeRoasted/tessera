"""AC-245: an unproven connection neither holds the engine's stop nor denies its doors (the engine defends its
availability against unproven connections; ADR-3). No flooding connection here ever proves the key.
AC-251's engine, under a soft open-file limit of 1 048 576, budgets 1 024 descriptors and holds AC-245's flood under its
N, while every git it starts keeps that limit.

The trickle, the head size and the flood run against a real engine process started as its client starts it, its output
appended to the clone's engine log (`support.limited`), and the flood's engine under 1 024 descriptors, as AC-245
states; what the engine holds is read from `/proc`. A connection accepted when N are open, all admitted, runs against an
engine served on a thread of the test (`support.serving`) whose N is made 2, so that two held requests fill it."""

from __future__ import annotations

import errno
import re
import selectors
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from support.limited import (limited_engine, log_lines, proc_resident_kib, proc_sockets, proc_threads)
from support.serving import STUB_CLONE, SelfShutdownUnreported, credential, local_clone, serve_in_thread
from support.world import COMMAND_SECONDS, finished
from tessr.doors.client import Client, Lost, NotSent
from tessr.engine import connections as connections_module
from tessr.foundation.wire import ENDPOINTS
from tessr.engine import service as service_module
from tessr.engine.connections import HEAD_BYTES, Capacity

linux = pytest.mark.skipif(sys.platform != "linux", reason="the open-file limit and /proc are Linux's here (AC-245)")

HEAD_DEADLINE = 5.0
MARGIN = 1.5
"""How far past the head deadline a connection may still be open: the engine's watch runs every 0.1 s, and a loaded
machine schedules it late."""
FLOOD = 2000
TRICKLE_SECONDS = 2.0
STATUS_ATTEMPTS = 20
STATUS_SECONDS = 2.0
RESIDENT_GROWTH_KIB = 32 * 1024
SERVING = re.compile(r"tessr engine \d+: serving at most (\d+) connections? \(descriptor budget (\d+), "
                     r"(\d+) workers? for (\d+) CPUs?\)")


def _status(world, repo: Path) -> tuple[subprocess.CompletedProcess, float]:
    began = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "tessr", "status", "--json"], cwd=repo, env=world.env,
                          capture_output=True, encoding="utf-8", timeout=120)
    return done, time.monotonic() - began


def _stop_seconds(world, repo: Path) -> float:
    began = time.monotonic()
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, (stopped.out, stopped.err)
    return time.monotonic() - began


def _closed_after(connection: socket.socket, since: float, trickle: bool) -> tuple[float, bytes]:
    """When the engine closed `connection`, and what it wrote first: a trickling peer sends one header byte every
    `TRICKLE_SECONDS` meanwhile."""
    connection.setblocking(False)
    received = b""
    next_byte = since + TRICKLE_SECONDS
    deadline = since + HEAD_DEADLINE + 10
    while time.monotonic() < deadline:
        if trickle and time.monotonic() >= next_byte:
            try:
                connection.send(b"X")
            except OSError:
                return time.monotonic(), received
            next_byte += TRICKLE_SECONDS
        try:
            chunk = connection.recv(4096)
        except BlockingIOError:
            time.sleep(0.02)
            continue
        except OSError:
            return time.monotonic(), received
        if not chunk:
            return time.monotonic(), received
        received += chunk
    raise AssertionError(f"the engine still holds the connection {deadline - since:.0f} s after it was made")


@linux
def test_ac245_a_trickling_connection_neither_delays_the_stop_nor_outlives_its_head_deadline(world):
    repo = local_clone(world)
    assert world.tessr(repo, "status").code == 0
    alone = _stop_seconds(world, repo)
    engine, endpoint = limited_engine(world, repo, 1024)
    try:
        trickling = socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=5)
        made = time.monotonic()
        trickling.sendall(b"GET /v1/status HTTP/1.1\r\n")
        closed: list[tuple[float, bytes]] = []
        watcher = threading.Thread(target=lambda: closed.append(_closed_after(trickling, made, True)), daemon=True)
        watcher.start()
        time.sleep(1.0)
        stop = _stop_seconds(world, repo)
        watcher.join(timeout=HEAD_DEADLINE + 15)
        engine.wait(timeout=30)
    finally:
        if engine.poll() is None:
            engine.terminate()
            engine.wait(timeout=30)
    assert stop <= alone + HEAD_DEADLINE, (
        f"tessr system engine stop took {stop:.2f} s with a trickling connection open, {alone:.2f} s without one")
    assert closed, "the trickling connection was never closed"
    at, written = closed[0]
    assert written == b"", f"the engine answered an unadmitted connection: {written!r}"
    assert at - made <= HEAD_DEADLINE + MARGIN, f"the trickling connection was closed {at - made:.2f} s after it was made"


@linux
def test_ac245_a_trickling_connection_is_closed_unanswered_at_its_head_deadline_whatever_it_still_sends(world):
    repo = local_clone(world)
    engine, endpoint = limited_engine(world, repo, 1024)
    try:
        trickling = socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=5)
        made = time.monotonic()
        trickling.sendall(b"GET /v1/status HTTP/1.1\r\n")
        at, written = _closed_after(trickling, made, True)
    finally:
        engine.terminate()
        engine.wait(timeout=30)
    assert written == b"", f"the engine answered an unadmitted connection: {written!r}"
    assert HEAD_DEADLINE <= at - made <= HEAD_DEADLINE + MARGIN, (
        f"the trickling connection was closed {at - made:.2f} s after it was made, not at its {HEAD_DEADLINE:.0f} s "
        "head deadline")


@linux
def test_ac245_a_head_over_8192_bytes_is_closed_before_its_credential_is_read(world):
    repo = local_clone(world)
    engine, endpoint = limited_engine(world, repo, 1024)
    try:
        fat = socket.create_connection(("127.0.0.1", endpoint["port"]), timeout=5)
        made = time.monotonic()
        fat.sendall(b"GET /v1/status HTTP/1.1\r\n" + b"X-Padding: " + b"a" * HEAD_BYTES + b"\r\n")
        at, written = _closed_after(fat, made, False)
    finally:
        engine.terminate()
        engine.wait(timeout=30)
    assert written == b"", f"the engine answered a head over {HEAD_BYTES} bytes: {written!r}"
    assert at - made < HEAD_DEADLINE - MARGIN, (
        f"a head over {HEAD_BYTES} bytes was closed {at - made:.2f} s after it was sent: near its {HEAD_DEADLINE:.0f} s "
        "head deadline, not on its size")


class _Flood:
    """`FLOOD` connections trickling their heads, each one closed replaced at once, on one thread, as the flooder of the
    connection-flood audit opens them: every connect non-blocking, all of them in flight at once, so the flood outruns
    the engine's accepts and fills its accept queue (a backlog of 128 dropped 26 366 SYNs in 75 s under 2 000 connects
    in flight, measured 2026-11-05, Linux under WSL2). A connection whose connect is still in flight is
    watched for writing; once connected it sends its request line, then one header byte every `TRICKLE_SECONDS`."""

    HEAD = b"GET /v1/status HTTP/1.1\r\n"

    def __init__(self, port: int):
        self.port = port
        self.selector = selectors.DefaultSelector()
        self.stopped = threading.Event()
        self.replaced = 0
        self.connect_failed = 0
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _open(self) -> None:
        connection = socket.socket()
        connection.setblocking(False)
        failed = connection.connect_ex(("127.0.0.1", self.port))
        if failed not in (0, errno.EINPROGRESS):
            connection.close()
            self.connect_failed += 1
            return
        self.selector.register(connection, selectors.EVENT_WRITE, None)

    def _close(self, connection: socket.socket) -> None:
        self.selector.unregister(connection)
        connection.close()

    def _replace(self, connection: socket.socket) -> None:
        self._close(connection)
        self.replaced += 1

    def _run(self) -> None:
        while not self.stopped.is_set():
            for _ in range(FLOOD - len(self.selector.get_map())):
                self._open()
            for key, events in self.selector.select(timeout=0.1):
                connection = key.fileobj
                if key.data is None:
                    if connection.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
                        self._replace(connection)
                        continue
                    try:
                        connection.send(self.HEAD)
                    except OSError:
                        self._replace(connection)
                        continue
                    self.selector.modify(connection, selectors.EVENT_READ, time.monotonic() + TRICKLE_SECONDS)
                    continue
                try:
                    data = connection.recv(4096)
                except OSError:
                    data = b""
                if not data:
                    self._replace(connection)
            now = time.monotonic()
            for key in list(self.selector.get_map().values()):
                if key.data is not None and key.data <= now:
                    try:
                        key.fileobj.send(b"X")
                        self.selector.modify(key.fileobj, selectors.EVENT_READ, now + TRICKLE_SECONDS)
                    except OSError:
                        self._replace(key.fileobj)

    def stop(self) -> None:
        self.stopped.set()
        self.thread.join(timeout=30)
        for key in list(self.selector.get_map().values()):
            self._close(key.fileobj)


@linux
def test_ac245_a_flood_of_2000_trickling_connections_leaves_status_answered_within_2_s(world):
    import resource  # here: Windows has no resource module, and this module's other tests run there

    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard != resource.RLIM_INFINITY and hard < FLOOD + 256:
        pytest.skip(f"this account's hard open-file limit, {hard}, cannot hold {FLOOD} connections")
    resource.setrlimit(resource.RLIMIT_NOFILE, (FLOOD + 256 if hard == resource.RLIM_INFINITY else min(hard, 4096),
                                                hard))
    repo = local_clone(world)
    engine, endpoint = limited_engine(world, repo, 1024)
    flood = _Flood(endpoint["port"])
    samples: list[tuple[int, int, int]] = []
    sampling = threading.Event()
    try:
        [serving] = [found for line in log_lines(repo) if (found := SERVING.fullmatch(line))]
        limit, budget = int(serving[1]), int(serving[2])
        assert budget == 1024 and limit == max(16, 1024 - 64 - 8 * int(serving[3])), serving[0]
        _status(world, repo)
        own_threads = proc_threads(engine.pid)
        own_sockets = proc_sockets(engine.pid)
        resident = proc_resident_kib(engine.pid)

        def sample() -> None:
            while not sampling.wait(0.2):
                try:
                    samples.append((proc_sockets(engine.pid) - own_sockets, proc_threads(engine.pid),
                                    proc_resident_kib(engine.pid)))
                except (FileNotFoundError, ProcessLookupError):
                    return

        threading.Thread(target=sample, daemon=True).start()
        flood.thread.start()
        flooding = time.monotonic()
        time.sleep(3.0)
        answers = []
        for _ in range(STATUS_ATTEMPTS):
            answers.append(_status(world, repo))
            time.sleep(1.0)
        assert flood.thread.is_alive(), "the flood ended before the attempts did"
        flood.stop()
        flooded = time.monotonic() - flooding
        sampling.set()
        log = log_lines(repo)
        stopped = _stop_seconds(world, repo)
        engine.wait(timeout=30)
    finally:
        sampling.set()
        flood.stopped.set()
        if engine.poll() is None:
            engine.terminate()
            engine.wait(timeout=30)
    late = [(done.returncode, round(seconds, 2)) for done, seconds in answers
            if done.returncode != 0 or seconds > STATUS_SECONDS]
    assert not late, (f"tessr status during the flood, (exit, seconds) of each late or failed attempt: {late}; the "
                      f"engine closed {flood.replaced} of the flood's connections, {flood.connect_failed} of its "
                      "connects failed")
    assert flood.replaced > 0, "the engine closed none of the flood's connections: the flood proves nothing"
    held = max(sample[0] for sample in samples)
    threads = max(sample[1] for sample in samples)
    grown = max(sample[2] for sample in samples) - resident
    assert held <= limit, f"the engine held {held} connections, above its N of {limit}"
    assert threads <= own_threads + 4, (
        f"the engine ran {threads} threads during the flood, more than 4 above the {own_threads} it ran before it")
    assert grown <= RESIDENT_GROWTH_KIB, f"the engine's resident memory grew {grown} KiB during the flood"
    counted = [line for line in log if re.search(r": \d+ unadmitted connections? closed in the last ", line)]
    assert len(counted) <= 1 + int(flooded // 60), (
        f"{len(counted)} count lines in a flood of {flooded:.0f} s, more than one a minute: {counted}")
    assert not any("Traceback" in line for line in log), "\n".join(log)
    assert stopped < HEAD_DEADLINE, f"the stop after the flood took {stopped:.2f} s"


def test_ac245_a_connection_accepted_when_n_admitted_are_open_is_closed_and_its_request_sent_again(
        world, monkeypatch):
    """N made 2: two `status` requests held inside the engine fill it, admitted; a third connection is closed unanswered,
    and its client sends its request again within the start deadline, answered once one held request is."""
    monkeypatch.setattr(service_module, "capacity", lambda: Capacity(2, 2, 1, 1))
    refused: list[float] = []
    accept = connections_module.Connections.accept

    def recording(self, sock):
        found = accept(self, sock)
        if found is None:
            refused.append(time.monotonic())
        return found

    monkeypatch.setattr(connections_module.Connections, "accept", recording)
    repo = local_clone(world)
    serve_in_thread(world, monkeypatch, repo)
    release = threading.Event()
    holding = threading.Semaphore(0)
    real = service_module.Service.status

    def held(self, refresh=None):
        holding.release()
        assert release.wait(30), "the held requests were never released"
        return real(self, refresh)

    with monkeypatch.context() as patch:
        patch.setattr(service_module.Service, "status", held)
        holders = [threading.Thread(target=lambda: Client(repo).request("GET", "/v1/status", None), daemon=True)
                   for _ in range(2)]
        for holder in holders:
            holder.start()
        assert holding.acquire(timeout=30) and holding.acquire(timeout=30), "the two requests never reached the engine"
        answered: list[tuple[int, dict]] = []
        third = threading.Thread(target=lambda: answered.append(Client(repo).request("GET", "/v1/kinds", None)),
                                 daemon=True)
        third.start()
        deadline = time.monotonic() + 10
        while not refused:
            assert time.monotonic() < deadline, "no connection was closed while N admitted ones were open"
            time.sleep(0.02)
        release.set()
        third.join(timeout=15)
        for holder in holders:
            holder.join(timeout=15)
    assert answered and answered[0][0] == 200, f"the third request was not answered once N had room: {answered}"


def _engine_closed(connection: socket.socket, within: float) -> bool:
    """Whether the engine closed `connection` unanswered within `within` seconds."""
    connection.settimeout(within)
    try:
        return connection.recv(4096) == b""
    except socket.timeout:
        return False
    except OSError:
        return True


@pytest.mark.parametrize("selector", [connections_module.WATCHING, SelfShutdownUnreported],
                         ids=["native", "self-shutdown-unreported"])
def test_ac245_past_what_one_selector_watches_head_readers_of_their_own_read_heads_give_way_and_close_at_the_deadline(
        world, monkeypatch, selector):
    """Where `select` caps the sockets one selector watches (Windows), the unadmitted connections past `WATCHED` are
    watched by head readers of their own: here the cap is made 4 and N 16, so three head readers watch twelve. A head
    sent in two parts through one of them is answered; the oldest unadmitted connection, held by one of them, gives way
    to a new connection when N are open; and every one of them is closed unanswered at its head deadline, its place
    among the N freed, whether the serving thread or a head reader watched it. Each case
    runs with the OS's own selector and with one that, as Windows' `select`, never reports a socket the engine shut
    down."""
    monkeypatch.setattr(connections_module, "WATCHED", 4)
    monkeypatch.setattr(connections_module, "WATCHING", selector)
    monkeypatch.setattr(service_module, "capacity", lambda: Capacity(16, 1024, 1, 1))
    repo = local_clone(world)
    engine = serve_in_thread(world, monkeypatch, repo).engine
    readers = engine.server.readers
    assert len(readers) == 3, f"{len(readers)} head readers beside the serving thread for N 16 and 4 a selector"
    port = engine.port

    def trickling() -> socket.socket:
        connection = socket.create_connection(("127.0.0.1", port), timeout=5)
        connection.sendall(b"GET /v1/status HTTP/1.1\r\n")
        return connection

    first = [trickling() for _ in range(4)]
    time.sleep(0.5)
    held = [trickling() for _ in range(10)]
    time.sleep(0.5)
    split = socket.create_connection(("127.0.0.1", port), timeout=10)
    split.sendall(b"GET /v1/status HTTP/1.1\r\n")
    time.sleep(0.5)
    head = {"Host": f"127.0.0.1:{port}", **credential(engine.key, engine.clone, "GET", "/v1/status"), "X-Tessera-API": "1",
            "X-Tessera-Build": engine.build, "Connection": "close"}
    split.sendall("".join(f"{name}: {value}\r\n" for name, value in head.items()).encode("ascii") + b"\r\n")
    answered = b""
    while chunk := split.recv(65536):
        answered += chunk
    split.close()
    assert answered.startswith(b"HTTP/1.1 200 "), f"a head sent in two parts to a head reader: {answered[:200]!r}"
    for connection in first:
        connection.close()
    time.sleep(0.5)
    newer = [trickling() for _ in range(7)]
    assert _engine_closed(held[0], 2.0), "the oldest unadmitted connection, held by a head reader, did not give way"
    began = time.monotonic()
    rest = held[1:] + newer
    late = [index for index, connection in enumerate(rest)
            if not _engine_closed(connection, max(began + HEAD_DEADLINE + MARGIN - time.monotonic(), 0.01))]
    places = engine.server.RequestHandlerClass.connections
    freed_by = time.monotonic() + MARGIN
    while len(places) and time.monotonic() < freed_by:
        time.sleep(0.02)
    open_places = len(places)
    for connection in held + newer:
        connection.close()
    assert not late, f"connections still open {HEAD_DEADLINE + MARGIN:.1f} s after the oldest gave way: {late}"
    assert open_places == 0, f"{open_places} places among the N still held once every connection was closed unanswered"


class AtMostSix(selectors.DefaultSelector):
    """A selector that refuses to wait on more than six sockets, as Windows' `select` refuses more than 512: with
    `WATCHED` made 4, a head reader fits (its wake socket and four connections), and so does the serving thread (its
    listening socket, its wake socket and four)."""

    def select(self, timeout=None):
        if len(self.get_map()) > 6:
            raise ValueError("too many file descriptors in select()")
        return super().select(timeout)


def test_ac245_a_connection_opened_in_the_place_of_a_closed_one_is_read_by_a_head_reader_with_room(world, monkeypatch):
    # refs: AC-245
    """Three head readers watch four connections each. Once those of two of them have left, eight new connections fill
    the two, never the full one, so the end of each new head is read and its request answered."""
    monkeypatch.setattr(connections_module, "WATCHED", 4)
    monkeypatch.setattr(connections_module, "WATCHING", AtMostSix)
    monkeypatch.setattr(service_module, "capacity", lambda: Capacity(16, 1024, 1, 1))
    engine = serve_in_thread(world, monkeypatch, local_clone(world)).engine
    assert len(engine.server.readers) == 3, "the fixture's engine runs three head readers"

    def opened() -> socket.socket:
        connection = socket.create_connection(("127.0.0.1", engine.port), timeout=5)
        connection.sendall(b"GET /v1/status HTTP/1.1\r\n")
        time.sleep(0.03)
        return connection

    held = [opened() for _ in range(16)]
    for index, connection in enumerate(held[4:]):
        if index % 3 != 1:
            connection.close()
    time.sleep(0.3)
    newer = [opened() for _ in range(8)]
    head = {"Host": f"127.0.0.1:{engine.port}", **credential(engine.key, engine.clone, "GET", "/v1/status"),
            "X-Tessera-API": "1", "X-Tessera-Build": engine.build, "Connection": "close"}
    ending = "".join(f"{name}: {value}\r\n" for name, value in head.items()).encode("ascii") + b"\r\n"
    unanswered = []
    for index, connection in enumerate(newer):
        connection.sendall(ending)
        try:
            if not connection.recv(12).startswith(b"HTTP/1.1 200"):
                unanswered.append(index)
        except OSError:
            unanswered.append(index)
    for connection in held + newer:
        connection.close()
    assert not unanswered, f"new connections whose request was never answered: {unanswered}"


DOORS = {
    "cli and lsp": {},
    "hint": {"X-Tessera-Door": "hint"},
    "mcp": {"X-Tessera-Door": "mcp", "X-Tessera-Client": "c" * 64},
}
"""The headers each door's client adds (`Client(..., headers)`): none for the CLI and the LSP door, the door's for the
prompt hint, the door's and the longest launch name (64 characters, UGD-6 S1) for the MCP door."""


def _routed() -> list[tuple[str, str]]:
    """Every method and path the engine serves: the rows of the endpoint table (`wire.ENDPOINTS`), as the lost-answer
    tests read them."""
    return sorted((row.method, row.path) for row in ENDPOINTS)


def _head_sent(door: dict[str, str], method: str, path: str) -> bytes:
    """The head the client sends for `method` `path` with `door`'s headers: read by a listener that answers nothing."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    heads: list[bytes] = []

    def read() -> None:
        connection, _ = listener.accept()
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = connection.recv(65536)
            if not chunk:
                break
            data += chunk
        heads.append(data.split(b"\r\n\r\n", 1)[0] + b"\r\n\r\n")
        connection.close()

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    client = Client.__new__(Client)
    client.headers = dict(door)
    client._clone = STUB_CLONE
    endpoint = {"port": listener.getsockname()[1], "key": "6b" * 32, "answer_seconds": 5}
    try:
        client._send(endpoint, method, path, {} if method == "POST" else None)
    except (Lost, NotSent):
        pass
    reader.join(timeout=10)
    listener.close()
    assert heads, f"no head was read for {method} {path}"
    return heads[0]


@pytest.mark.parametrize("door", sorted(DOORS))
def test_ac245_every_head_a_client_of_this_build_sends_is_under_1024_bytes(door):
    routed = _routed()
    assert ("GET", "/v1/status") in routed and ("POST", "/v1/mint") in routed, routed
    sizes = {f"{method} {path}": len(_head_sent(DOORS[door], method, path)) for method, path in routed}
    longest = max(sizes, key=sizes.get)
    assert sizes[longest] < 1024, f"the {door} door's head for {longest} is {sizes[longest]} bytes"


MILLION = 1048576
"""AC-251's soft open-file limit: the default, soft and hard, under WSL2 where N was found to be 1 048 448."""
GIT_SAMPLE_SECONDS = 0.005


def _git_limits(pid: int) -> dict[int, int]:
    """The soft open-file limit of each git process that is a child of `pid` now, read from `/proc/<pid>/limits`."""
    found = {}
    for task in Path(f"/proc/{pid}/task").iterdir():
        try:
            children = (task / "children").read_text("ascii").split()
        except (FileNotFoundError, ProcessLookupError):
            continue
        for child in children:
            try:
                program = Path(f"/proc/{child}/cmdline").read_bytes().split(b"\0")[0]
                limits = Path(f"/proc/{child}/limits").read_text("ascii")
            except (FileNotFoundError, ProcessLookupError):
                continue
            if Path(program.decode("utf-8", "replace")).name != "git":
                continue
            [soft] = [line.split()[3] for line in limits.splitlines() if line.startswith("Max open files")]
            found[int(child)] = int(soft)
    return found


@linux
def test_ac251_an_engine_under_a_million_descriptors_budgets_1024_its_git_keeps_the_limit_and_a_flood_stays_under_n(
        world):
    import resource  # here: Windows has no resource module, and this module's other tests run there

    from support.identity import fixture

    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard != resource.RLIM_INFINITY and hard < MILLION:
        pytest.skip(f"this account's hard open-file limit, {hard}, cannot start an engine under {MILLION}")
    resource.setrlimit(resource.RLIMIT_NOFILE, (max(soft, FLOOD + 256), hard))
    repo = fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    engine, endpoint = limited_engine(world, repo, MILLION)
    flood = _Flood(endpoint["port"])
    gits: dict[int, int] = {}
    held: list[int] = []
    try:
        [serving] = [found for line in log_lines(repo) if (found := SERVING.fullmatch(line))
                     and line.startswith(f"tessr engine {engine.pid}:")]
        limit, budget, workers = int(serving[1]), int(serving[2]), int(serving[3])
        check = subprocess.Popen([sys.executable, "-m", "tessr", "check", "--tree", "HEAD"], cwd=repo, env=world.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        sampled_until = time.monotonic() + COMMAND_SECONDS
        while check.poll() is None and time.monotonic() < sampled_until:
            gits.update(_git_limits(engine.pid))
            time.sleep(GIT_SAMPLE_SECONDS)
        _, out, err = finished(check, "tessr check --tree HEAD")
        gits.update(_git_limits(engine.pid))
        own_sockets = proc_sockets(engine.pid)
        flood.thread.start()
        ends = time.monotonic() + HEAD_DEADLINE + 3.0
        while time.monotonic() < ends:
            held.append(proc_sockets(engine.pid) - own_sockets)
            time.sleep(0.2)
        assert flood.thread.is_alive(), "the flood ended before the samples did"
        flood.stop()
    finally:
        flood.stopped.set()
        engine.terminate()
        engine.wait(timeout=30)
    assert (budget, limit) == (1024, max(16, 1024 - 64 - 8 * workers)), (
        f"{serving[0]}: under a soft limit of {MILLION}, the budget 1024 and N {max(16, 1024 - 64 - 8 * workers)} "
        f"for {workers} workers expected")
    assert check.returncode in (0, 1) and b"E-ENGINE" not in out + err, (check.returncode, out, err)
    assert gits, "no git process of the engine was seen during a cold check --tree HEAD"
    assert set(gits.values()) == {MILLION}, (
        f"the soft open-file limits of the engine's git processes {gits}, the user's {MILLION} expected for each")
    assert flood.replaced > 0, "the engine closed none of the flood's connections: the flood proves nothing"
    assert max(held) <= limit, f"the engine held {max(held)} connections during the flood, above its N of {limit}"
