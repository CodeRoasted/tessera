"""Remotes a foreign scope is fetched from over a network transport, on 127.0.0.1 (ADR-33.2.3's fetch bounds, AC-428):
`git daemon` serving a directory of bare repositories; `Throttle`, a TCP proxy in front of it that streams what the
server sends a few bytes at a time, and can fall silent once; `Silent`, a listener that answers nothing; `Refusing`, one
that closes each connection. Each is ended by `close`, its threads and processes with it.

A scope's URL is an https or ssh URL or an absolute local path (ADR-33.2.3), never `git://`: each is reached at
`ssh://127.0.0.1:<port>/<name>` through `bridged`, a test `ssh` that connects to that port and speaks `git daemon`'s
request over it, so the bytes git receives cross the listener's TCP connection, throttled or withheld, as a remote's
would."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from support.world import write_lf

ACCEPT_SECONDS = 0.1
"""How often a listener's thread looks whether it was closed."""
BRIDGE = """import os, socket, sys, threading
args, port, words, at = sys.argv[1:], 22, [], 0
while at < len(args):
    if args[at] in ("-p", "-o"):
        port = int(args[at + 1]) if args[at] == "-p" else port
        at += 2
    elif args[at].startswith("-"):
        at += 1
    else:
        words.append(args[at])
        at += 1
host, (service, _, path) = words[0].rpartition("@")[2], words[-1].partition(" ")
protocol = os.environ.get("GIT_PROTOCOL", "")
request = (service + " " + path.strip("'") + "\\0host=" + host + "\\0"
           + ("\\0" + protocol + "\\0" if protocol else "")).encode()
connection = socket.create_connection((host, port))
connection.sendall(b"%04x" % (len(request) + 4) + request)
state = threading.Lock()
asked, ended, closed = [False], [False], [False]


def close_when_answered():
    with state:
        if ended[0] and not asked[0] and not closed[0]:
            closed[0] = True
            try:
                connection.shutdown(socket.SHUT_WR)
            except OSError:
                pass


def up():
    while data := os.read(0, 65536):
        with state:
            asked[0] = True
        connection.sendall(data)
    with state:
        ended[0] = True
    close_when_answered()


threading.Thread(target=up, daemon=True).start()
pending = b""
while True:
    try:
        data = connection.recv(65536)
    except ConnectionResetError:
        if closed[0]:
            break
        raise
    if not data:
        break
    os.write(1, data)
    pending += data
    while len(pending) >= 4:
        size = int(pending[:4], 16)
        if size > 2 and len(pending) < size:
            break
        pending = pending[max(size, 4):]
        if size == 0:
            with state:
                asked[0] = False
            close_when_answered()
"""
"""The test `ssh`: `-p <port> <host> "<service> '<path>'"` as git starts it for an ssh URL, as OpenSSH reads it
(`GIT_SSH_VARIANT=ssh`); it sends `git daemon`'s request for `<path>`, with `GIT_PROTOCOL`'s version when git asks for
one, then carries git's standard input up and the connection's bytes down until it ends.

git closes its standard input as soon as its last request is written, before the answer comes. sshd passes that end to
`git upload-pack`'s input pipe and still delivers every byte the command writes before it exits. Here the command's
input and output are one TCP connection to `git daemon`, and on Windows a socket its process still holds when it exits
is reset, which discards what the connection had not yet delivered (a pack cut at 946 502 of its 1 MiB behind
`Throttle`, Windows 11, Git 2.55, 2026-12-13). So the bridge carries git's end of input up only once the server has
answered everything git sent: the stream down is read as pkt-lines, and a flush-pkt after git's last bytes is the end
of that answer. A reset from the server once that end was carried up is the connection's end, as sshd reports the command's
exit; one before it fails the bridge, as a connection lost would."""


def bridged(world) -> None:
    """`world.env` reaching an ssh URL through the test `ssh` (`BRIDGE`), for every git started in it from now on: an
    engine started before keeps its environment, so its caller stops it first."""
    script = world.root / "ssh-bridge.py"
    if not script.exists():
        write_lf(script, BRIDGE)
    world.env["GIT_SSH_COMMAND"] = f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"'
    world.env["GIT_SSH_VARIANT"] = "ssh"


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Daemon:
    """`git daemon` exporting every repository under `root`, each reached at `ssh://127.0.0.1:<port>/<name>` through the
    test `ssh` (`bridged`): on POSIX in a session
    of its own, which `close` ends whole; on Windows, where git starts `git-daemon.exe` as a child and a session does not
    exist, as a process tree, which `close` ends whole by `taskkill /T`."""

    def __init__(self, root: Path, env: dict[str, str]):
        self.port = free_port()
        self.proc = subprocess.Popen(["git", "daemon", "--reuseaddr", "--export-all", f"--base-path={root}",
                                      f"--port={self.port}", "--listen=127.0.0.1", str(root)], env=env, cwd=root,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     start_new_session=True)
        deadline = time.monotonic() + 30
        while True:
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=1).close()
                return
            except OSError:
                if time.monotonic() > deadline or self.proc.poll() is not None:
                    self.close()
                    raise AssertionError(f"git daemon did not listen on port {self.port} within 30 s") from None
                time.sleep(0.05)

    def url(self, name: str, port: int | None = None) -> str:
        return f"ssh://127.0.0.1:{port or self.port}/{name}"

    def close(self) -> None:
        """`git daemon` ended with the `git-daemon` it started and every connection it serves: on POSIX its session,
        which it leads; on Windows its process tree, by `taskkill /T /F` while `git` lives (a `git-daemon.exe` whose
        parent is gone is no longer found as its child, so a `git` that died leaves nothing `close` can name). A session
        whose processes all exited is refused as `gitio._end_tree` reads it: `ESRCH`, or on macOS `EPERM`."""
        if os.name == "nt" and self.proc.poll() is None:
            ended = subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=30)
            assert ended.returncode == 0, f"taskkill could not end git daemon's tree {self.proc.pid}: {ended!r}"
        elif os.name != "nt":
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        self.proc.wait(timeout=30)


class _Listener:
    """A TCP listener on 127.0.0.1 whose thread serves each connection with `serve` until `close`."""

    def __init__(self, serve):
        self.serve = serve
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(8)
        self.server.settimeout(ACCEPT_SECONDS)
        self.port = self.server.getsockname()[1]
        self.connections = 0
        self.stopped = threading.Event()
        self.threads: list[threading.Thread] = []
        self.sockets: list[socket.socket] = []
        self._start(self._accept)

    def _start(self, target, *args) -> None:
        thread = threading.Thread(target=target, args=args, daemon=True)
        self.threads.append(thread)
        thread.start()

    def _accept(self) -> None:
        while not self.stopped.is_set():
            try:
                conn, _ = self.server.accept()
            except socket.timeout:
                continue
            self.connections += 1
            self.sockets.append(conn)
            self.serve(conn)

    def close(self) -> None:
        self.stopped.set()
        for thread in self.threads:
            thread.join(timeout=30)
        assert not any(thread.is_alive() for thread in self.threads), "a listener's thread did not end"
        for conn in self.sockets:
            conn.close()
        self.server.close()


class Silent(_Listener):
    """A listener that holds each connection open and never sends a byte: a remote that does not answer."""

    def __init__(self):
        super().__init__(lambda conn: None)

    def url(self, scheme: str = "ssh") -> str:
        return f"{scheme}://127.0.0.1:{self.port}/pub.git"


class Refusing(_Listener):
    """A listener that closes each connection at once: a remote that refuses every fetch."""

    def __init__(self):
        super().__init__(lambda conn: conn.close())

    def url(self, scheme: str = "ssh") -> str:
        return f"{scheme}://127.0.0.1:{self.port}/pub.git"


class Throttle(_Listener):
    """A proxy in front of `upstream` (a port on 127.0.0.1): what the client sends goes up at once; what the server
    sends comes down `chunk` bytes per `every` seconds, and, with `pause`, falls silent for `pause` seconds once
    `pause_after` bytes of one connection have come down. `paused` holds the instant (`time.monotonic()`) each pause
    began, in the order they began; `downs`, each connection's bytes coming down, as `(instant, connection, what,
    bytes)`, `what` being `received` from the server or `sent` to the client, for a failure to say which side fell
    silent (`silences`). With `answered`, each connection after that many is held open and given no byte."""

    def __init__(self, upstream: int, chunk: int, every: float, pause_after: int | None = None, pause: float = 0.0,
                 answered: int | None = None):
        self.answered = answered
        self.upstream, self.chunk, self.every = upstream, chunk, every
        self.pause_after, self.pause = pause_after, pause
        self.paused: list[float] = []
        self.downs: list[tuple[float, int, str, int]] = []
        super().__init__(self._proxied)

    def _proxied(self, conn: socket.socket) -> None:
        if self.answered is not None and self.connections > self.answered:
            return
        up = socket.create_connection(("127.0.0.1", self.upstream))
        self.sockets.append(up)
        for sock in (conn, up):
            sock.settimeout(ACCEPT_SECONDS)
        self._start(self._up, conn, up)
        self._start(self._down, up, conn, self.connections)

    def silences(self) -> str:
        """Each connection's longest wait for the server's next bytes and longest wait between two sends to the client,
        with when each began, in seconds from the first byte down, and how many bytes came down: which side of the
        proxy fell silent, and for how long."""
        if not self.downs:
            return "the throttle carried no byte down"
        origin = self.downs[0][0]
        told = []
        for connection in sorted({down[1] for down in self.downs}):
            said = [f"connection {connection}"]
            for what in ("received", "sent"):
                at = [(instant, size) for instant, number, kind, size in self.downs
                      if number == connection and kind == what]
                gaps = [(later[0] - earlier[0], earlier[0]) for earlier, later in zip(at, at[1:])]
                longest = max(gaps, default=(0.0, at[0][0] if at else origin))
                said.append(f"{what} {sum(size for _, size in at)} bytes in {len(at)} pieces, longest silence "
                            f"{longest[0]:.1f} s from {longest[1] - origin:.1f} s")
            told.append(", ".join(said))
        return "; ".join(told) + f"; pauses began at {[round(instant - origin, 1) for instant in self.paused]} s"

    def _received(self, sock: socket.socket, size: int) -> bytes | None:
        """The next bytes `sock` gives, b"" at its end, None once the proxy is closed."""
        while not self.stopped.is_set():
            try:
                return sock.recv(size)
            except socket.timeout:
                continue
            except OSError:
                return b""
        return None

    def _up(self, client: socket.socket, server: socket.socket) -> None:
        """What the client sends, carried up at once; its end of sending, carried up too, so a server that waits for the
        client's next command, as `git upload-pack` does once it has answered, sees it end."""
        while data := self._received(client, 65536):
            try:
                server.sendall(data)
            except OSError:
                return
        try:
            server.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    def _down(self, server: socket.socket, client: socket.socket, connection: int) -> None:
        """Each chunk sent at its due instant, `every` seconds after the one before it was due: a wait that overshoots,
        or a send that takes time, shortens the next wait instead of lengthening the transfer, so n chunks take n times
        `every` on any machine. A wait of 0.195 s overshoots by 46 ms on macOS 26 (arm64), which made a 50 s transfer
        reach 60 s at 247 of its 256 chunks. The pause moves every due instant after it by its length."""
        sent, paused = 0, False
        due = time.monotonic()
        while data := self._received(server, self.chunk):
            self.downs.append((time.monotonic(), connection, "received", len(data)))
            if self.pause_after is not None and sent >= self.pause_after and not paused:
                paused = True
                self.paused.append(time.monotonic())
                if self.stopped.wait(self.pause):
                    return
                due = time.monotonic()
            try:
                client.sendall(data)
            except OSError:
                return
            self.downs.append((time.monotonic(), connection, "sent", len(data)))
            sent += len(data)
            due += self.every
            if self.stopped.wait(max(0.0, due - time.monotonic())):
                return
        try:
            client.shutdown(socket.SHUT_WR)
        except OSError:
            pass
