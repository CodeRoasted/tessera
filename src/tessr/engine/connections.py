"""The engine's defence of its availability against unproven connections (ADR-3, AC-245): every open connection
in the order it was accepted, at most N of them, each unadmitted one under one deadline and one size for its whole
head, the oldest unadmitted one giving way to a new connection when N are open, and the one line a minute counting
every unadmitted connection closed. A connection's head is read by the serving thread, which watches many connections
at once, and the connection gets a thread of its own only once its head is whole: so a flood that never finishes its
heads costs the engine no thread (with a thread per accepted connection, a 2 000-connection flood held 900 threads
and grew the engine by about 35 MiB, measured 2026-11-05, Linux under WSL2)."""

from __future__ import annotations

import io
import os
import re
import selectors
import socket
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import quantity
from ..citations.identity import cpus

if os.name != "nt":
    import resource

HEAD_DEADLINE_SECONDS = 5.0
"""An unadmitted connection whose head (request line and headers) is not whole this long after its acceptance is closed
unanswered."""
HEAD_BYTES = 8192
"""An unadmitted connection whose head exceeds this many bytes, from its first byte to the blank line that ends it, is
closed before its credential is read."""
OWN_DESCRIPTORS = 64
"""The descriptors the engine needs for itself: its lock, log, standard streams, listening socket, index and
configuration files, `cat-file` processes."""
DESCRIPTORS_PER_WORKER = 8
"""The descriptors one worker of the attribution pool needs: one git with its pipes."""
LEAST_CONNECTIONS = 16
"""N's floor: the engine serves at least this many connections at once."""
BUDGET_CEILING = 1024
"""The most descriptors the engine budgets: its budget where no per-process limit
bounds sockets (Windows), where the open-file limit is infinite, and where it is any finite number above this one. The
engine's own count, not a limit it sets: its process keeps the limit its user set, and so does every git it starts."""
LINE_SECONDS = 60.0
"""At most one engine log line per this many seconds counts the unadmitted connections closed."""

DEADLINE = "past the head deadline"
OVERSIZE = "over the head size"
GIVEN_WAY = "given way"
GONE = "gone before their refusal"
STOP = "at the stop"
REASONS = (DEADLINE, OVERSIZE, GIVEN_WAY, GONE, STOP)
ONE_CLOSED = {DEADLINE: DEADLINE, OVERSIZE: OVERSIZE, GIVEN_WAY: GIVEN_WAY, GONE: "gone before its refusal", STOP: STOP}
"""Each reason as the count line writes it for one connection (AC-281); `REASONS` are the words for any other count."""


@dataclass(frozen=True)
class Capacity:
    """N, the connections served at once, and what it is read from: the descriptor budget, the attribution workers w
    and the CPUs available to the engine c."""

    connections: int
    budget: int
    workers: int
    cpus: int


def workers(budget: int, count: int) -> int:
    """w, the attribution pool's workers: one per CPU available, `count`, but no
    more than `budget` leaves once the engine's own descriptors and N's floor are kept, and at least one:
    min(c, max(1, (budget - 64 - 16) // 8))."""
    return min(count, max(1, (budget - OWN_DESCRIPTORS - LEAST_CONNECTIONS) // DESCRIPTORS_PER_WORKER))


def capacity() -> Capacity:
    """N and w read once at start: the budget is the soft `RLIMIT_NOFILE` on
    Linux and macOS or `BUDGET_CEILING`, whichever is less (`BUDGET_CEILING` on Windows, and for an infinite limit); w
    is `workers` of the budget and the CPUs available; N is the budget less `OWN_DESCRIPTORS` and
    `DESCRIPTORS_PER_WORKER` per worker, at least `LEAST_CONNECTIONS`."""
    budget = BUDGET_CEILING
    if os.name != "nt":
        soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
        if soft != resource.RLIM_INFINITY:
            budget = min(soft, BUDGET_CEILING)
    count = cpus()
    pool = workers(budget, count)
    return Capacity(max(LEAST_CONNECTIONS, budget - OWN_DESCRIPTORS - DESCRIPTORS_PER_WORKER * pool), budget, pool, count)


class NoRoomYet(OSError):
    """The connection that gave way has not ended yet: nothing is accepted this time (`Connections.make_room`)."""


@dataclass(eq=False)
class Connection:
    """One open connection: its socket and peer address, when it was accepted, the bytes its head reader read, whether
    a request on it was admitted, and why the engine closed it, if it did."""

    sock: socket.socket
    accepted: float
    address: Any = None
    read: bytearray = field(default_factory=bytearray)
    heard: float = 0.0
    """When its last bytes were read from the socket, on `time.perf_counter`'s clock."""
    waited: float = 0.0
    """The seconds its request handler spent in reads of the socket, waiting for the client."""
    admitted: bool = False
    closed: str | None = None
    kept: bool = False
    """The connection a stop was answered on: closed only once the engine has let its lock go (`_Server.let_go`), so
    the client that asked learns of the release from the connection's end, not from a poll."""
    watcher: Any = None
    """The selector reading its head (`HeadReaders` or a `_Reader`) while one does, told when the engine closes the
    connection (`Connections._close`): Windows' `select` never reports a socket its own side shut down, so the watcher
    learns of the close from this call, on every OS, and ends the connection, its place freed."""


GIVE_WAY_SECONDS = 1.0
"""How long the engine waits for a connection that gave way to end, its descriptor and thread freed, before its serving
loop comes back to it."""


class Connections:
    """Every open connection in the order it was accepted, and the count of unadmitted ones the engine closed, written
    as one line at most every `LINE_SECONDS`. A connection is open, and holds its place among the N, until its socket
    is closed (`release`): by its head reader, or by its thread once its head was whole. Accepting runs on the serving
    thread; admitting, releasing and a peer gone on the thread reading the connection; the deadline and the line on the
    watch thread (`watch`); all under one lock, which `release` may take again on the thread holding it (`make_room`)."""

    def __init__(self, limit: Capacity):
        self.limit = limit
        self._lock = threading.Condition()
        self._open: dict[socket.socket, Connection] = {}
        self._closed = dict.fromkeys(REASONS, 0)
        self._written = -LINE_SECONDS
        self.stopping = False

    def __len__(self) -> int:
        with self._lock:
            return len(self._open)

    def make_room(self, end_here: Callable[[Connection], bool]) -> None:
        """Before the engine accepts a connection: when N are open, the unadmitted connection accepted earliest is
        closed and gives way. `end_here` ends it at once, its place freed, when the serving thread is reading its head;
        otherwise its place is awaited, freed once the head reader or the thread holding it has ended it. Not freed
        within `GIVE_WAY_SECONDS`, `NoRoomYet` is raised and nothing is accepted this time: the serving loop comes back
        while the connection waits in the backlog. So the engine never opens N + 1 connections to make room; when none of
        the N is unadmitted, there is no room to make, and the connection accepted is closed (`accept`)."""
        with self._lock:
            if len(self._open) < self.limit.connections:
                return
            oldest = next((held for held in self._open.values() if not held.admitted and held.closed is None), None)
            if oldest is not None:
                self._close(oldest, GIVEN_WAY)
                if end_here(oldest):
                    return
            elif not any(held.closed is not None for held in self._open.values()):
                return
            if not self._lock.wait_for(lambda: len(self._open) < self.limit.connections, GIVE_WAY_SECONDS):
                raise NoRoomYet("a connection that gave way still holds its place")

    def accept(self, sock: socket.socket) -> Connection | None:
        """The new connection's record, or None when N are open still (none of them unadmitted, `make_room`): it is then
        closed unanswered."""
        with self._lock:
            if len(self._open) >= self.limit.connections:
                return None
            connection = Connection(sock, time.monotonic())
            self._open[sock] = connection
            return connection

    def of(self, sock: socket.socket) -> Connection:
        """The record of `sock` as `accept` made it; one of its own for a socket no `accept` recorded."""
        with self._lock:
            found = self._open.get(sock)
        return found if found is not None else Connection(sock, time.monotonic())

    def admit(self, connection: Connection) -> bool:
        """`connection`'s request passed the `Host` check and the credential: it is admitted, unless the engine closed
        it already (False)."""
        with self._lock:
            if connection.closed is not None:
                return False
            connection.admitted = True
            return True

    def refuse(self, connection: Connection) -> bool:
        """`connection`'s request did not pass: True when it is to be refused as before, False when the stop has
        begun and it is closed unanswered instead, counted at the stop."""
        with self._lock:
            if not self.stopping or connection.admitted or connection.closed is not None:
                return connection.closed is None
            self._close(connection, STOP)
            return False

    def release(self, connection: Connection) -> None:
        """`connection`'s thread ended: its place among the N is free."""
        with self._lock:
            self._open.pop(connection.sock, None)
            self._lock.notify_all()

    def gone(self, connection: Connection) -> None:
        """An unadmitted connection's peer left before its refusal was written, unless the engine closed it first."""
        with self._lock:
            if connection.closed is None:
                connection.closed = GONE
                self._closed[GONE] += 1

    def oversize(self, connection: Connection) -> None:
        with self._lock:
            if connection.closed is None:
                self._close(connection, OVERSIZE)

    def stop(self) -> None:
        """The stop begins: every unadmitted connection is closed, and one accepted later is closed once its head is
        read or its deadline passes (`refuse`)."""
        with self._lock:
            self.stopping = True
            for held in [held for held in self._open.values() if not held.admitted and held.closed is None]:
                self._close(held, STOP)

    def watch(self) -> None:
        """Close every unadmitted connection past its head deadline, then write the count line when one is due."""
        now = time.monotonic()
        with self._lock:
            for held in [held for held in self._open.values() if not held.admitted and held.closed is None
                         and now - held.accepted >= HEAD_DEADLINE_SECONDS]:
                self._close(held, DEADLINE)
            total = sum(self._closed.values())
            if total == 0 or now - self._written < LINE_SECONDS:
                return
            counts, self._closed, self._written = self._closed, dict.fromkeys(REASONS, 0), now
        detail = ", ".join(quantity(counts[reason], ONE_CLOSED[reason], reason) for reason in REASONS)
        print(f"tessr engine {os.getpid()}: "
              f"{quantity(total, 'unadmitted connection', 'unadmitted connections')} closed in the last "
              f"{LINE_SECONDS:.0f} s ({detail})", file=sys.stderr, flush=True)

    def _close(self, connection: Connection, reason: str) -> None:
        """Close `connection` unanswered, counted under `reason`: its socket is shut down, so its thread's next read or
        write ends at once, and the selector reading its head, if one does, is told (`Connection.watcher`); either
        ends it and frees its place (`release`)."""
        connection.closed = reason
        self._closed[reason] += 1
        try:
            connection.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        watcher = connection.watcher
        if watcher is not None:
            watcher.closed(connection)


if hasattr(selectors, "PollSelector"):
    WATCHING = selectors.PollSelector
    """The selector of the serving thread and of every head reader: `poll`, which holds no descriptor and watches any
    number of sockets, as the standard library's own server loop uses it."""
    WATCHED = None
else:
    WATCHING = selectors.SelectSelector
    WATCHED = 500
    """Where `poll` is missing (Windows), `select` watches at most 512 sockets (`FD_SETSIZE`): a selector there
    watches at most 500 unadmitted connections, beside its wake socket and, on the serving thread, the listening
    socket."""
HEAD_END = re.compile(rb"\n\r?\n")
"""The blank line that ends a head, as the request handler reads it: a line of `\\r\\n` or of `\\n` alone."""
WAITING = "waiting"
MORE = "more"
WHOLE = "whole"
OVER = "over"
ENDED = "ended"


WAKE = "wake"
"""The data of the serving thread's wake socket in its selector, beside the listening socket's None and each watched
connection's record."""


class HeadReaders:
    """The heads of unadmitted connections, read with no thread for any of them, on the serving thread: its
    selector watches the listening socket, a wake socket (`wake`) and the connections whose head is not whole yet
    (`wait`). The accept loop
    reads all a connection sent before its accept (`read`), so it closes at once a connection its peer already ended,
    and never accepts ahead of such closures. Where a selector watches at most `WATCHED` connections, those past it are
    watched by head readers of their own, each a thread (`_Reader`); elsewhere there are none, and the defence costs no
    descriptor and no thread.

    A connection whose head is whole, within `HEAD_BYTES`, is handed to `serve`, which gives it its own thread; one whose
    head exceeds `HEAD_BYTES` is closed, counted over the head size; one whose peer ends it first is closed, counted
    gone before its refusal; one the engine closed (its head deadline, giving way, the stop) is closed as counted then.
    Each frees its place among the N (`Connections.release`)."""

    def __init__(self, connections: Connections, serve: Callable[[Connection], None], listening: socket.socket):
        self._connections = connections
        self._serve = serve
        self._selector = WATCHING()
        self._selector.register(listening, selectors.EVENT_READ)
        self._woken, self._wake = socket.socketpair()
        self._woken.setblocking(False)
        self._wake.setblocking(False)
        self._selector.register(self._woken, selectors.EVENT_READ, WAKE)
        self._wake_lock = threading.Lock()
        self._closed = False
        self._watched = 0
        # The connections the engine closed while this selector watched them, ended at the next wake (`closed`).
        self._closing: deque[Connection] = deque()
        beyond = 0 if WATCHED is None else max(0, connections.limit.connections - WATCHED)
        self._readers = [_Reader(self) for _ in range(-(-beyond // WATCHED) if beyond else 0)]
        for reader in self._readers:
            reader.thread.start()

    def __len__(self) -> int:
        """The head readers beside the serving thread."""
        return len(self._readers)

    def wait(self) -> bool:
        """On the serving thread, once a watched socket is ready or `wake` was called: what the watched connections sent
        read, and whether a connection waits to be accepted."""
        accepting = False
        for key, _ in self._selector.select():
            if key.data is None:
                accepting = True
            elif key.data is WAKE:
                _drain(self._woken)
                self._end_closed()
            elif key.data.watcher is self and (state := self.received(key.data)) not in (WAITING, MORE):
                self._unwatch(key.data)
                self.settle(key.data, state)
        return accepting

    def closed(self, connection: Connection) -> None:
        """From any thread, the engine having closed `connection` while this selector watched it: it is ended at the
        serving thread's next wake (`_end_closed`)."""
        self._closing.append(connection)
        self.wake()

    def _end_closed(self) -> None:
        """On the serving thread: every connection the engine closed while this selector watched it, ended, its place
        freed; one this selector no longer watches was ended already, or handed to its thread."""
        while self._closing:
            connection = self._closing.popleft()
            if connection.watcher is self:
                self._unwatch(connection)
                self.end(connection)

    def _unwatch(self, connection: Connection) -> None:
        self._selector.unregister(connection.sock)
        self._watched -= 1
        connection.watcher = None

    def wake(self) -> None:
        """From any thread: the serving thread's `wait` returns at once, or as soon as it is next called; nothing once
        `close` has run, as when a stop wakes a loop that a connection woke first, which saw the stop and returned."""
        with self._wake_lock:
            if not self._closed:
                _wake(self._wake)

    def read(self, connection: Connection) -> None:
        """On the serving thread, once `connection` is accepted: what it sent so far read; its head not whole yet, it is
        watched by the serving thread, or, past `WATCHED`, by the head reader watching the fewest, which, since at most
        N are open, watches fewer than `WATCHED`."""
        connection.sock.setblocking(False)
        while (state := self.received(connection)) == MORE:
            pass
        if state != WAITING:
            self.settle(connection, state)
        elif WATCHED is None or self._watched < WATCHED:
            self._selector.register(connection.sock, selectors.EVENT_READ, connection)
            self._watched += 1
            if _watched_by(self, connection):
                self._unwatch(connection)
                self.end(connection)
        else:
            min(self._readers, key=len).add(connection)

    def end_here(self, connection: Connection) -> bool:
        """On the serving thread: `connection`, watched by it, ended at once, its place freed (`Connections.make_room`);
        False when another thread holds it."""
        if connection.watcher is not self:
            return False
        self._unwatch(connection)
        self.end(connection)
        return True

    def received(self, connection: Connection) -> str:
        """`connection`'s next bytes read, and what they make of it: nothing to read yet (`WAITING`), its head not whole
        yet (`MORE`), `WHOLE` within `HEAD_BYTES`, `OVER` them, or `ENDED` by its peer or by an error of the read."""
        try:
            chunk = connection.sock.recv(HEAD_BYTES + 1 - len(connection.read))
        except (BlockingIOError, InterruptedError):
            return WAITING
        except OSError:
            return ENDED
        if not chunk:
            return ENDED
        connection.heard = time.perf_counter()
        connection.read += chunk
        whole = HEAD_END.search(connection.read)
        if whole is None:
            return MORE if len(connection.read) <= HEAD_BYTES else OVER
        return WHOLE if whole.end() <= HEAD_BYTES else OVER

    def settle(self, connection: Connection, state: str) -> None:
        """A connection no longer waiting for its head: its whole head handed to `serve`; else closed, counted over the
        head size or gone before its refusal (neither when the engine closed it first, counted then)."""
        if state == WHOLE:
            connection.sock.setblocking(True)
            self._serve(connection)
            return
        if state == OVER:
            self._connections.oversize(connection)
        else:
            self._connections.gone(connection)
        self.end(connection)

    def end(self, connection: Connection) -> None:
        """`connection` closed unanswered, its place among the N freed."""
        connection.sock.close()
        self._connections.release(connection)

    def close(self) -> None:
        """Every head reader ended, every connection whose head is still read closed unanswered and its place freed."""
        for reader in self._readers:
            reader.close()
        for key in list(self._selector.get_map().values()):
            self._selector.unregister(key.fileobj)
            if isinstance(key.data, Connection):
                self.end(key.data)
        self._selector.close()
        with self._wake_lock:
            self._closed = True
            self._woken.close()
            self._wake.close()


def _watched_by(watcher: Any, connection: Connection) -> bool:
    """On the thread of `watcher`, once it has registered `connection`: the connection marked as watched by it, and
    whether the engine closed it before the mark, when no watcher was there to be told (`Connections._close`): it is
    then to be ended at once. A close after the mark tells the watcher."""
    connection.watcher = watcher
    return connection.closed is not None


def _wake(wake: socket.socket) -> None:
    """One byte on a wake socket; when its buffer is full, its reader has wakes pending already."""
    try:
        wake.send(b"\0")
    except (BlockingIOError, InterruptedError):
        pass


def _drain(woken: socket.socket) -> None:
    """A wake socket's pending bytes read, so its next wait blocks until the next wake."""
    try:
        while woken.recv(4096):
            pass
    except (BlockingIOError, InterruptedError):
        pass


class _Reader:
    """One head reader beside the serving thread, where a selector watches at most `WATCHED` connections: a selector over
    its connections and a wake socket, on which `add` and `close`, called from the serving thread, say there is work
    for it."""

    def __init__(self, readers: HeadReaders):
        self._readers = readers
        self._selector = WATCHING()
        self._woken, self._wake = socket.socketpair()
        self._woken.setblocking(False)
        self._wake.setblocking(False)
        self._selector.register(self._woken, selectors.EVENT_READ)
        self._added: deque[Connection] = deque()
        # The connections the engine closed while this reader watched them, ended at its next wake (`closed`).
        self._closed: deque[Connection] = deque()
        self._lock = threading.Lock()
        self._watched = 0
        self._closing = False
        self.thread = threading.Thread(target=self._run, name="tessr-head-reader", daemon=True)

    def __len__(self) -> int:
        with self._lock:
            return self._watched

    def add(self, connection: Connection) -> None:
        self._count(1)
        self._added.append(connection)
        _wake(self._wake)

    def closed(self, connection: Connection) -> None:
        """From any thread, the engine having closed `connection` while this reader watched it: it is ended at the
        reader's next wake (`_woke`); nothing once the reader has ended, which ended every connection it watched."""
        self._closed.append(connection)
        with self._lock:
            if not self._closing:
                _wake(self._wake)

    def close(self) -> None:
        with self._lock:
            self._closing = True
            _wake(self._wake)
        self.thread.join()
        self._selector.close()
        self._woken.close()
        self._wake.close()

    def _count(self, change: int) -> None:
        with self._lock:
            self._watched += change

    def _run(self) -> None:
        while True:
            for key, _ in self._selector.select():
                if key.data is None:
                    self._woke()
                elif key.data.watcher is self and (state := self._readers.received(key.data)) not in (WAITING, MORE):
                    self._unwatch(key.data)
                    self._readers.settle(key.data, state)
            if self._closing:
                while self._added:
                    self._ended(self._added.popleft())
                for key in list(self._selector.get_map().values()):
                    if key.data is not None:
                        self._unwatch(key.data)
                        self._readers.end(key.data)
                return

    def _woke(self) -> None:
        """The wake socket drained, every connection added since watched, then every one the engine closed while this
        reader watched it ended, its place freed; one it no longer watches was ended already, or handed to its
        thread."""
        _drain(self._woken)
        while self._added:
            connection = self._added.popleft()
            self._selector.register(connection.sock, selectors.EVENT_READ, connection)
            if _watched_by(self, connection):
                self._unwatch(connection)
                self._readers.end(connection)
        while self._closed:
            connection = self._closed.popleft()
            if connection.watcher is self:
                self._unwatch(connection)
                self._readers.end(connection)

    def _unwatch(self, connection: Connection) -> None:
        self._selector.unregister(connection.sock)
        self._count(-1)
        connection.watcher = None

    def _ended(self, connection: Connection) -> None:
        self._count(-1)
        self._readers.end(connection)


class Prefixed(io.RawIOBase):
    """A connection's bytes as its request handler reads them: first those read before it was given its thread, then
    the socket's, each read of which is timed on the connection's record (`heard`, `waited`)."""

    def __init__(self, connection: Connection):
        self._left = memoryview(bytes(connection.read))
        self._connection = connection
        self._socket = connection.sock.makefile("rb", buffering=0)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int | None:
        if self._left:
            count = min(len(buffer), len(self._left))
            buffer[:count] = self._left[:count]
            self._left = self._left[count:]
            return count
        asked = time.perf_counter()
        count = self._socket.readinto(buffer)
        self._connection.heard = time.perf_counter()
        self._connection.waited += self._connection.heard - asked
        return count

    def close(self) -> None:
        self._socket.close()
        super().close()
