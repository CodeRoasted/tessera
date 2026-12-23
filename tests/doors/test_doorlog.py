"""AC-271: a door served from a terminal says what it is, Ctrl-C stops it quietly, and every session leaves a log a
person can read (UGD-5, "An editor starts it, not a person"; UGD-6, "An agent starts it, not a person").

Each case runs for both doors, `tessr system lsp` and `tessr system mcp --client claude-code`, as real processes: the terminal
notice, the interrupt, the exit status and the bytes of three streams and a file are what the process shows, and only
the process can show them. Standard input is a pseudo-terminal (`terminal=True`) or a pipe; standard output and
standard error are pipes, read on threads of their own.

Determinism. Nothing reads a clock to decide a pass but the spec's own bounds: a door on a terminal is still running
2 s after its three lines, a door on an open pipe is silent for its first 2 s, and an interrupt ends a door within 2 s.
An interrupt is sent only once the door has shown it serves (its three lines on a terminal, or its answer to
`initialize`), never while Python is still importing it. The rule that a request answered in 1 000 ms or more is
logged makes the presence of a `request` line depend on the machine's speed: a test that reads a session's lines sets
aside a `request` line that itself says 1 000 ms or more (`slow`), unless it judges that request's refusal, and the
threshold is proved in this process with each duration given rather than measured
(`test_ac271_the_quiet_rule_logs_an_answered_request_from_1000_ms`). Every other wait is bounded by `WAIT_SECONDS`, a
bound on a defect, never a condition of a pass."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from support.appending import APPEND
from support.mcp import CLIENT, declare_mcp
from support.world import COMMAND_SECONDS, INTERPRETER, INTERPRETER_ENV, WAIT_SECONDS, World, joined, local_repo_with, within
from tessr.doors import doorlog
from tessr.doors.doorlog import ANSWERED, REFUSED, DoorLog

POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="no pseudo-terminal and no SIGINT to send on Windows")
MODE_BITS = pytest.mark.skipif(os.name != "nt" and os.geteuid() == 0 and sys.platform != "linux",
                               reason="root writes whatever the mode bits say, and only Linux lets it give that up")
BOUND = ("-m", "tessr") if os.name == "nt" or os.geteuid() != 0 else ("-c", """import ctypes, os, sys
PR_CAPBSET_DROP, CAP_DAC_OVERRIDE = 24, 1
def held():
    with open("/proc/self/status") as status:
        effective = next(line.split()[1] for line in status if line.startswith("CapEff:"))
    return int(effective, 16) >> CAP_DAC_OVERRIDE & 1
if ctypes.CDLL(None, use_errno=True).prctl(PR_CAPBSET_DROP, CAP_DAC_OVERRIDE, 0, 0, 0) != 0 and held():
    sys.exit(f"CAP_DAC_OVERRIDE not dropped: {os.strerror(ctypes.get_errno())}")
os.execv(sys.executable, [sys.executable, "-m", "tessr", *sys.argv[1:]])
""")
"""The interpreter's arguments that launch a door the mode bits bind. Root writes in a read-only directory by the
capability `CAP_DAC_OVERRIDE` alone: under root, the process gives it up, then becomes the door, its pid kept. A root that may not give it up and does not
hold it, as in a container that drops every capability, is bound already."""
DOORS = ("lsp", "mcp")
LAUNCH = {"lsp": ("system", "lsp"), "mcp": ("system", "mcp", "--client", CLIENT)}
"""Each door as an editor or an agent's host launches it."""
ESC = b"\x1b"
ROTATE_AT = 1_048_576
"""1 MiB: no log, and no `.1` generation, ever holds more (UGD-5, "Where the log is")."""
PREFILLED = 1_048_500
"""What AC-271 puts in a log before the session that takes it past `ROTATE_AT`."""
SPEC_BOUND_SECONDS = 2.0
"""AC-271's own bound: a door is still running, or still silent, this long after it showed it serves, and an
interrupt ends it within it."""
STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z"
LINE = re.compile(rf"(?P<stamp>{STAMP}) tessr (?P<door>lsp|mcp) (?P<pid>[0-9]+): (?P<event>[^\n]*)\n")
"""One log line: the UTC time to the millisecond, a space, `tessr <door> `, the pid, `: `, the event, LF."""
DURATION = re.compile(r", (?P<ms>[0-9]+) ms$")
ONE_REGISTRY = """\
schema = 15

[project]
name = "doors"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
ENTRY = "docs/dec/DEC-1.md"
ENTRY_ID_AT = (0, 3)
"""Inside `DEC-1` on the entry's heading: an LSP rename there is refused `E-LSP-RENAME` (AC-84)."""
UNKNOWN = "DEC-9"
"""A number the Registry never granted: a `resolve` of it is refused `E-RESOLVE-UNKNOWN`."""
POLL_SECONDS = 0.01
"""How often a thread's wait channel is read while the test waits for it to sleep on a lock."""
REQUESTS = 200
"""Each concurrent door's session: this many requests answered with a refusal."""
SESSION_LINES = {"lsp": ["start", "client", "folder", "exit"], "mcp": ["start", "client", "exit"]}
"""The lines of the session a test client sends (AC-271), in order, and of every session's frame."""
SESSION = {"start", "client", "folder", "exit"}
NOT_ERRORS = {"start", "client", "folder", "engine", "request", "check", "exit"}
"""The first words of every event but an error (UGD-5, "What it records")."""


def _built(world: World, name: str) -> Path:
    repo = local_repo_with(world, {ENTRY: "# DEC-1 — First\n\nOne decision.\n", "README.md": "See DEC-1.\n"},
                           registries=ONE_REGISTRY, name=name, adopt=("docs/dec",))
    declare_mcp(world, repo, max_calls_per_minute=10 * REQUESTS)
    return repo


@pytest.fixture
def clone(world: World) -> Path:
    """A clone of a repository with one Registry declared, `DEC-1` granted and the `[mcp]` table admitting
    `claude-code` (its rate limit above the concurrent sessions' calls); no door has run in it and no engine runs."""
    return world.from_template("repo", "door-log", _built)


def git_dir(world: World, repo: Path) -> str:
    """`<git dir>`: what `git rev-parse --absolute-git-dir` prints, written with `/`."""
    return world.git(repo, "rev-parse", "--absolute-git-dir").replace("\\", "/")


def log_of(world: World, repo: Path, door: str) -> Path:
    return Path(git_dir(world, repo)) / "tessera" / f"{door}.log"


NOTICES = {"lsp": ("tessr system lsp: the language server an editor starts. It is waiting for an editor's\n"
                    "LSP messages on standard input: there is nothing to type. Ctrl-C stops it.\n"),
           "mcp": ("tessr system mcp: the MCP door an agent starts. It is waiting for an agent's MCP\n"
                   "messages on standard input: there is nothing to type. Ctrl-C stops it.\n")}
"""The two fixed lines each door writes on a terminal before its log line, written out from AC-291: the notice names
the command as typed (ADR-26.2.10). UGD-5 and UGD-6 give these blocks once the documentation pass rewrites them."""


def notice(door: str) -> bytes:
    """The two fixed lines `door` writes on a terminal (`NOTICES`), as bytes."""
    return NOTICES[door].encode("utf-8")


class Stream:
    """Every byte one pipe of the door delivers until it closes, read on a thread of its own so that the door never
    blocks on a full pipe."""

    def __init__(self, pipe):
        self.pipe = pipe
        self.data = b""
        self.changed = threading.Condition()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self) -> None:
        while True:
            chunk = self.pipe.read1(65536)
            with self.changed:
                if not chunk:
                    self.changed.notify_all()
                    return
                self.data += chunk
                self.changed.notify_all()

    def wait_for(self, holds, awaited: str) -> bytes:
        with self.changed:
            assert self.changed.wait_for(lambda: holds(self.data) or not self.thread.is_alive(), WAIT_SECONDS), \
                f"no {awaited} within {WAIT_SECONDS:g} s; read so far: {self.data!r}"
            assert holds(self.data), f"the stream ended before {awaited}; read: {self.data!r}"
            return self.data

    def ended(self) -> bytes:
        self.thread.join(WAIT_SECONDS)
        assert not self.thread.is_alive(), f"the pipe was still open {WAIT_SECONDS:g} s after the door ended"
        return self.data


def frames(data: bytes) -> list[dict]:
    """The LSP messages framed in `data`, as far as whole frames go."""
    messages = []
    while b"\r\n\r\n" in data:
        header, rest = data.split(b"\r\n\r\n", 1)
        length = int(header.split(b"Content-Length: ")[1].split(b"\r\n")[0])
        if len(rest) < length:
            break
        messages.append(json.loads(rest[:length]))
        data = rest[length:]
    return messages


def lines_of_json(data: bytes) -> list[dict]:
    """The MCP messages in `data`, one per whole line."""
    return [json.loads(line) for line in data.split(b"\n")[:-1] if line.strip()]


class Door:
    """One door process in `cwd`: launched as `argv` (by default as its editor or host launches it) by the interpreter's
    `launcher` arguments (by default `-m tessr`), its standard input a pseudo-terminal (`terminal`) or a pipe, its
    standard output and standard error pipes."""

    def __init__(self, world: World, cwd: Path, door: str, argv: tuple[str, ...] | None = None,
                 terminal: bool = False, env: dict[str, str] | None = None, launcher: tuple[str, ...] = ("-m", "tessr")):
        self.door = door
        if cwd not in world.clones:
            world.clones.append(cwd)
        self.keyboard: int | None = None
        if terminal:
            self.keyboard, typed = os.openpty()
            stdin = typed
        else:
            stdin = subprocess.PIPE
        self.proc = subprocess.Popen([INTERPRETER, *launcher, *(argv or LAUNCH[door])], cwd=cwd,
                                     env={**world.env, **INTERPRETER_ENV, **(env or {})}, stdin=stdin, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE)
        if terminal:
            os.close(typed)
        self.out = Stream(self.proc.stdout)
        self.err = Stream(self.proc.stderr)
        self.next_id = 0

    def __enter__(self) -> Door:
        return self

    def __exit__(self, *raised) -> None:
        """A door a failed assertion left: killed, its pipes drained and closed."""
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(WAIT_SECONDS)
        self._close()

    def _close(self) -> None:
        for pipe in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if pipe is not None and not pipe.closed:
                pipe.close()
        if self.keyboard is not None:
            os.close(self.keyboard)
            self.keyboard = None

    def send(self, message: dict) -> None:
        body = json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8")
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body if self.door == "lsp" else body + b"\n")
        self.proc.stdin.flush()

    def messages(self, data: bytes) -> list[dict]:
        return frames(data) if self.door == "lsp" else lines_of_json(data)

    def post(self, method: str, params) -> int:
        self.next_id += 1
        self.send({"id": self.next_id, "method": method, "params": params})
        return self.next_id

    def reply(self, ident: int) -> dict:
        try:
            data = self.out.wait_for(lambda data: any(message.get("id") == ident for message in self.messages(data)),
                                     f"the reply to request {ident}")
        except AssertionError as missing:
            raise AssertionError(f"{missing}; exit {self.proc.poll()}; standard error: {self.err.data!r}") from None
        return next(message for message in self.messages(data) if message.get("id") == ident)

    def call(self, method: str, params) -> dict:
        return self.reply(self.post(method, params))

    def initialize(self, repo: Path, name: str = "probe") -> dict:
        """The handshake, `clientInfo` named `name`: for `lsp`, with one workspace folder, `repo`."""
        info = {"name": name, "version": "1.0"}
        if self.door == "lsp":
            answer = self.call("initialize", {"processId": None, "rootUri": repo.as_uri(), "capabilities": {},
                                              "clientInfo": info,
                                              "workspaceFolders": [{"uri": repo.as_uri(), "name": repo.name}]})
            self.send({"method": "initialized", "params": {}})
        else:
            answer = self.call("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": info})
            self.send({"method": "notifications/initialized", "params": {}})
        return answer

    def refused_request(self, repo: Path) -> int:
        """One request Tessera's rules refuse, posted: an LSP rename of an Entry id, a tool call of a number never
        granted."""
        if self.door == "lsp":
            line, character = ENTRY_ID_AT
            return self.post("textDocument/rename", {"textDocument": {"uri": (repo / ENTRY).as_uri()},
                                                     "position": {"line": line, "character": character},
                                                     "newName": "DEC-2"})
        return self.post("tools/call", {"name": "resolve", "arguments": {"address": UNKNOWN}})

    def end(self) -> tuple[int, bytes, bytes]:
        """The session ended as its client ends it (`shutdown` then `exit` for `lsp`, the end of input for `mcp`), the
        door's exit awaited."""
        if self.door == "lsp":
            self.call("shutdown", None)
            self.send({"method": "exit", "params": None})
        return self.finish()

    def finish(self) -> tuple[int, bytes, bytes]:
        if self.proc.stdin is not None and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            code = self.proc.wait(COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"tessr {self.door} had not exited {COMMAND_SECONDS} s after its input ended") \
                from None
        out, err = self.out.ended(), self.err.ended()
        self._close()
        assert ESC not in err, f"an escape byte on standard error: {err!r}"
        return code, out, err

    def still_running(self, what: str) -> None:
        try:
            code = self.proc.wait(SPEC_BOUND_SECONDS)
        except subprocess.TimeoutExpired:
            return
        raise AssertionError(f"tessr {self.door} exited {code} within {SPEC_BOUND_SECONDS:g} s {what}; standard "
                             f"error: {self.err.ended()!r}")

    def interrupt(self) -> tuple[int, bytes, bytes]:
        """SIGINT sent, and the door's end awaited for `SPEC_BOUND_SECONDS` at most: the bound AC-271 sets."""
        self.proc.send_signal(signal.SIGINT)
        try:
            self.proc.wait(SPEC_BOUND_SECONDS)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"tessr {self.door} had not ended {SPEC_BOUND_SECONDS:g} s after SIGINT") from None
        return self.finish()


def events(data: bytes, door: str, pids: set[int]) -> list[tuple[int, str]]:
    """Each line of a log, as (pid, event): every line whole, in the shape of AC-271, of `door`, one of `pids`, and
    free of any escape byte."""
    assert ESC not in data, f"an escape byte in the log: {data!r}"
    text = data.decode("utf-8")
    assert text == "" or text.endswith("\n"), f"the log does not end with a whole line: {text[-200:]!r}"
    read = []
    for line in text.splitlines(keepends=True):
        found = LINE.fullmatch(line)
        assert found, f"a log line not in the shape `<UTC time> tessr {door} <pid>: <event>`: {line!r}"
        assert found["door"] == door and int(found["pid"]) in pids, (line, door, pids)
        read.append((int(found["pid"]), found["event"]))
    return read


def slow(event: str) -> bool:
    """A `request` line the quiet rule writes for any request answered in 1 000 ms or more: which requests that is
    depends on the machine, so a test sets it aside unless it judges that request."""
    found = DURATION.search(event)
    return event.startswith("request ") and found is not None and int(found["ms"]) >= 1000


def kinds(read: list[tuple[int, str]], judged: tuple[str, ...] = ()) -> list[str]:
    """The event word of each line, a slow `request` line of a method outside `judged` set aside."""
    return [event.split(" ", 1)[0] for _, event in read
            if not (slow(event) and not event.startswith(tuple(f"request {method}" for method in judged)))]


def probe_session(world: World, repo: Path, door: str, name: str = "probe",
                  launcher: tuple[str, ...] = ("-m", "tessr")) -> tuple[int, bytes, bytes, int]:
    """The session a test client sends (AC-271): for `lsp`, `initialize` with `clientInfo` named `name` and one
    workspace folder, `repo`, then `shutdown` and `exit`; for `mcp`, `initialize` with that `clientInfo`, then the end
    of input. Its exit status, standard output, standard error and pid."""
    with Door(world, repo, door, launcher=launcher) as served:
        answered = served.initialize(repo, name)
        assert "result" in answered, answered
        code, out, err = served.end()
        return code, out, err, served.proc.pid


def filler(door: str, size: int, mark: str) -> bytes:
    """Whole log lines of `door`, `size` bytes in all, each naming `mark`: what earlier sessions left. Each line is
    100 bytes long but the last, which takes the remainder."""
    head = f"2026-01-01T00:00:00.000Z tessr {door} 1: filler {mark} "
    count = size // 100
    assert count >= 1, size
    lengths = [100] * (count - 1) + [100 + size - 100 * count]
    return b"".join((head + "x" * (length - len(head) - 1) + "\n").encode("utf-8") for length in lengths)


# -- on a terminal ----------------------------------------------------------------------------------------------

@POSIX_ONLY
@pytest.mark.parametrize("door", DOORS)
def test_ac271_on_a_terminal_the_door_writes_three_lines_to_standard_error_and_keeps_serving(world, clone, door):
    """Three lines on standard error before it reads anything (the guide's two, then the log's path), nothing on
    standard output, still running 2 s later; an interrupt then ends it with 130, standard error still those three
    lines."""
    expected = notice(door) + f"log: {git_dir(world, clone)}/tessera/{door}.log\n".encode("utf-8")
    with Door(world, clone, door, terminal=True) as served:
        served.err.wait_for(lambda data: data.count(b"\n") >= 3, "three lines on standard error")
        served.still_running("after its three lines, with nothing typed")
        assert (served.err.data, served.out.data) == (expected, b""), (served.err.data, served.out.data)
        code, out, err = served.interrupt()
    assert (code, out, err) == (130, b"", expected), (code, out, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {served.proc.pid})
    assert kinds(read)[0] == "start" and "stdin a terminal" in read[0][1], read
    assert re.match(r"exit 130\b", read[-1][1]), read


@POSIX_ONLY
@pytest.mark.parametrize("door", DOORS)
def test_ac271_with_a_pipe_that_stays_open_the_door_is_silent(world, clone, door):
    """Standard input a pipe that stays open: nothing on standard error and nothing on standard output in the first
    2 s; the door then serves as an editor's or an agent's would be served."""
    with Door(world, clone, door) as served:
        served.still_running("with its input open")
        assert (served.out.data, served.err.data) == (b"", b""), (served.out.data, served.err.data)
        assert "result" in served.initialize(clone), served.out.data
        code, _, err = served.end()
    assert (code, err) == (0, b""), (code, err)


# -- a session's log --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_piped_session_logs_its_start_client_folder_and_exit(world, clone, door):
    code, _, err, pid = probe_session(world, clone, door)
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {pid})
    assert kinds(read) == SESSION_LINES[door], read
    lines = {event.split(" ", 1)[0]: event for _, event in read if not slow(event)}
    assert "stdin a pipe" in lines["start"], lines["start"]
    assert '"probe"' in lines["client"], lines["client"]
    if door == "mcp":
        assert CLIENT in lines["client"] and "admitted" in lines["client"], lines["client"]
    else:
        folder = json.dumps(clone.as_posix())  # a path in a message is written with `/` on every OS
        assert lines["folder"].startswith(f"folder {folder}: served"), (lines["folder"], folder)
    assert re.match(r"exit 0\b", lines["exit"]), lines["exit"]


@POSIX_ONLY
@MODE_BITS
@pytest.mark.parametrize("door", DOORS)
def test_ac271_standard_output_is_the_same_bytes_with_the_logs_directory_unwritable(world, clone, door):
    """The same session twice in one clone: first with `<git dir>/tessera/` made unwritable and no log in it, so no log
    can be opened, then writable. Standard output is the protocol's alone: the same bytes. Unwritable, the door says
    so once on standard error, naming the log, and serves with exit 0. The engine, whose runtime is that directory
    too, is started before it is made unwritable, so that the `mcp` door's admission is answered in both sessions.
    POSIX: a directory's mode bits are what make it unwritable."""
    runtime = log_of(world, clone, door).parent
    assert world.tessr(clone, "status").code == 0, "the engine, started while its runtime directory is writable"
    assert not log_of(world, clone, door).exists()
    runtime.chmod(0o555)
    try:
        refused = probe_session(world, clone, door, launcher=BOUND)
    finally:
        runtime.chmod(0o755)
    assert not log_of(world, clone, door).exists(), "a log was written in an unwritable directory"
    logged = probe_session(world, clone, door)
    assert (refused[0], logged[0], logged[2]) == (0, 0, b""), (refused, logged)
    assert refused[1] == logged[1], (refused[1], logged[1])
    assert refused[2].count(b"\n") == 1 and str(log_of(world, clone, door)).encode() in refused[2], refused[2]


@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_client_name_holding_a_line_feed_is_one_line_written_as_a_json_string(world, clone, door):
    name = "probe\nforged 2026-01-01T00:00:00.000Z line"
    code, _, err, pid = probe_session(world, clone, door, name=name)
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {pid})
    clients = [event for _, event in read if event.startswith("client ")]
    assert len(clients) == 1 and json.dumps(name) in clients[0], clients


# -- the quiet rule ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_request_answered_without_a_refusal_adds_no_line_unless_it_took_1000_ms(world, clone, door):
    """A hover of a citation, a tool call of a granted number: answered, so logged only when the line says it took
    1 000 ms or more, which a loaded machine may make it; the threshold itself is proved with its durations given
    (`test_ac271_the_quiet_rule_logs_an_answered_request_from_1000_ms`)."""
    assert world.tessr(clone, "status").code == 0, "the engine, started before the session"
    with Door(world, clone, door) as served:
        served.initialize(clone)
        if door == "lsp":
            method = "textDocument/hover"
            answer = served.call(method, {"textDocument": {"uri": (clone / "README.md").as_uri()},
                                          "position": {"line": 0, "character": 5}})
            assert "DEC-1" in json.dumps(answer.get("result")), answer
        else:
            method = "tools/call"
            answer = served.call(method, {"name": "resolve", "arguments": {"address": "DEC-1"}})
            assert not answer["result"].get("isError"), answer
        code, _, err = served.end()
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {served.proc.pid})
    assert [event for _, event in read if event.startswith(f"request {method}") and not slow(event)] == [], read
    assert [kind for kind in kinds(read) if kind not in SESSION | {"engine"}] == [], read


def test_the_log_names_the_engine_once_however_many_requests_it_answers(world, clone):
    # refs: AC-271
    """A request answered with no refusal adds no line: of three hovers one engine answers, only the first names it."""
    assert world.tessr(clone, "status").code == 0, "the engine, started before the session"
    with Door(world, clone, "lsp") as served:
        served.initialize(clone)
        for _ in range(3):
            answer = served.call("textDocument/hover", {"textDocument": {"uri": (clone / "README.md").as_uri()},
                                                        "position": {"line": 0, "character": 5}})
            assert "DEC-1" in json.dumps(answer.get("result")), answer
        code, _, err = served.end()
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, "lsp").read_bytes(), "lsp", {served.proc.pid})
    assert kinds(read).count("engine") == 1, read


@pytest.mark.parametrize("door", DOORS)
def test_ac271_the_quiet_rule_logs_an_answered_request_from_1000_ms(world, clone, door, monkeypatch):
    """The threshold, with each duration given rather than measured: a request answered in 999.9 ms writes no line,
    one answered in 1 000 ms writes one, and a refused one writes one however fast. In this process, on the door's
    own log of `clone`: the doors hand it each request's outcome and duration."""
    world.sandbox_this_process(monkeypatch)
    log, _ = DoorLog.opened(door, clone, terminal=False)
    path = log_of(world, clone, door)
    try:
        log.request(lambda: "textDocument/hover a.md:1:1", ANSWERED, None, 0.9999)
        assert not path.exists() or path.read_bytes() == b"", path.read_bytes()
        log.request(lambda: "textDocument/hover a.md:1:1", ANSWERED, None, 1.0)
        log.request(lambda: "tools/call resolve", REFUSED, "E-RESOLVE-UNKNOWN", 0.0)
    finally:
        os.close(log.lock_fd)
    read = events(path.read_bytes(), door, {os.getpid()})
    assert [event for _, event in read] == ["request textDocument/hover a.md:1:1: answered, 1000 ms",
                                            "request tools/call resolve: refused E-RESOLVE-UNKNOWN, 0 ms"], read


@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_refused_request_adds_one_request_line_naming_its_code_and_nothing_on_standard_error(world, clone,
                                                                                                    door):
    method, code_ = ("textDocument/rename", "E-LSP-RENAME") if door == "lsp" else ("tools/call", "E-RESOLVE-UNKNOWN")
    with Door(world, clone, door) as served:
        served.initialize(clone)
        answer = served.reply(served.refused_request(clone))
        refusal = json.dumps(answer)
        assert code_ in refusal, answer
        code, _, err = served.end()
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {served.proc.pid})
    judged = [event for _, event in read if event.startswith(f"request {method}")]
    assert len(judged) == 1 and code_ in judged[0] and "refused" in judged[0], read
    assert kinds(read, (method,)).count("request") == 1, read


def test_ac271_a_refused_lsp_request_at_a_documents_first_character_is_logged_at_1_1(world, clone):
    """Line and column count from 1 in the log, as an editor's status bar does: a rename refused at the LSP position
    (0, 0) of the entry is logged `<path>:1:1`."""
    with Door(world, clone, "lsp") as served:
        served.initialize(clone)
        answer = served.call("textDocument/rename", {"textDocument": {"uri": (clone / ENTRY).as_uri()},
                                                     "position": {"line": 0, "character": 0}, "newName": "DEC-2"})
        assert "error" in answer, answer
        code, _, err = served.end()
    assert (code, err) == (0, b""), (code, err)
    read = events(log_of(world, clone, "lsp").read_bytes(), "lsp", {served.proc.pid})
    renames = [event for _, event in read if event.startswith("request textDocument/rename")]
    assert len(renames) == 1 and f" {ENTRY}:1:1: refused " in renames[0], renames


@POSIX_ONLY
@MODE_BITS
@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_log_that_fails_mid_session_is_told_once_and_written_no_more(world, clone, door):
    """The log made read-only once the session serves: the next line it would take is told on standard error, once,
    ending `, from now on`, and only once that is told is the log made writable again; the door serves the rest of
    the session, and the log gains no line, its exit line included. POSIX: a file's mode bits are what make it unwritable."""
    log = log_of(world, clone, door)
    with Door(world, clone, door, launcher=BOUND) as served:
        served.initialize(clone)
        served.reply(served.refused_request(clone))
        before = within(lambda: logged(log, b": request "), "the refusal before the failure, logged")
        log.chmod(0o444)
        try:
            for _ in range(2):
                served.reply(served.refused_request(clone))
            served.err.wait_for(lambda data: b"\n" in data, "the log's failure, told")
        finally:
            log.chmod(0o644)
        served.reply(served.refused_request(clone))
        code, _, err = served.end()
    assert code == 0, (code, err)
    assert log.read_bytes() == before, "a line was written after the log failed"
    told = err.decode("utf-8")
    assert told.count("\n") == 1 and told.endswith("), from now on\n"), told
    assert f"log: none, {log.as_posix()} cannot be written (" in told, told


@pytest.mark.parametrize("door", DOORS)
def test_ac271_an_engine_failure_puts_the_same_bytes_in_the_log_and_on_standard_error(world, clone, door):
    """No engine can start (its log path a directory: the client's start fails at once): the session's first
    request that needs one adds `error` lines to the log, and standard error is those lines, byte for byte, and
    nothing else. For `lsp` that request is a hover of a citation; for `mcp`, `initialize` itself, whose admission is
    the engine's: whether the door then answers it is the door's resilience
    (tests/doors/test_lsp_engine_failures.py), not this criterion's."""
    engine_log = clone / ".git/tessera/engine.log"
    engine_log.parent.mkdir(parents=True, exist_ok=True)
    engine_log.mkdir()
    with Door(world, clone, door) as served:
        if door == "lsp":
            assert "result" in served.initialize(clone), served.out.data
            served.call("textDocument/hover", {"textDocument": {"uri": (clone / "README.md").as_uri()},
                                               "position": {"line": 0, "character": 5}})
            served.end()
        else:
            served.post("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                       "clientInfo": {"name": "probe", "version": "1.0"}})
            served.finish()
    data = log_of(world, clone, door).read_bytes()
    read = events(data, door, {served.proc.pid})
    told = served.err.data.decode("utf-8").splitlines(keepends=True)
    assert told and LINE.fullmatch(told[0])["event"].startswith("error "), f"no error on standard error: {told}"
    left = list(told)
    for line, (_, event) in zip(data.decode("utf-8").splitlines(keepends=True), read):
        if left and line == left[0]:
            left.pop(0)
        else:
            assert event.split(" ", 1)[0] in NOT_ERRORS, f"a line of the log not on standard error: {line!r}"
    assert left == [], f"lines on standard error the log does not hold, in its order: {left}"


# -- a message the door cannot read ------------------------------------------------------------------------------

def test_ac271_lsp_sent_a_header_block_with_no_content_length_exits_1_naming_the_lost_framing(world, clone):
    """Once serving, a header block with no `Content-Length`: one `error the input lost its framing` line, in the log
    and on standard error alike and alone there, no traceback, exit 1, and the log's last line its exit."""
    with Door(world, clone, "lsp") as served:
        assert "result" in served.initialize(clone), served.out.data
        served.proc.stdin.write(b"Content-Type: application/vscode-jsonrpc; charset=utf-8\r\n\r\n{}")
        served.proc.stdin.flush()
        code, _, err = served.finish()
    assert code == 1 and b"Traceback" not in err, (code, err)
    data = log_of(world, clone, "lsp").read_bytes()
    read = events(data, "lsp", {served.proc.pid})
    lost = [line for line, (_, event) in zip(data.decode("utf-8").splitlines(keepends=True), read)
            if event.startswith("error the input lost its framing")]
    assert len(lost) == 1 and err == lost[0].encode("utf-8"), (err, read)
    assert read[-1][1].startswith("exit 1, the input lost its framing"), read


@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_message_that_is_no_json_is_answered_32700_and_the_next_is_served(world, clone, door):
    """A body framed as LSP frames it, or a line of the MCP door's input, that is no JSON: answered `-32700` with
    `id` null, one error line naming a message the door cannot read, and the next request answered as usual."""
    with Door(world, clone, door) as served:
        assert "result" in served.initialize(clone), served.out.data
        body = b"{not json"
        served.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body if door == "lsp" else body + b"\n")
        served.proc.stdin.flush()
        data = served.out.wait_for(lambda data: any("id" in message and message["id"] is None
                                                    for message in served.messages(data)), "the answer with id null")
        unread = [message for message in served.messages(data) if "id" in message and message["id"] is None]
        assert len(unread) == 1 and unread[0]["error"]["code"] == -32700, unread
        after = served.call("shutdown" if door == "lsp" else "tools/list", None if door == "lsp" else {})
        assert "result" in after, after
        if door == "lsp":
            served.send({"method": "exit", "params": None})
        code, _, err = served.finish()
    assert code == 0, (code, err)
    reader = "server" if door == "lsp" else "door"
    data = log_of(world, clone, door).read_bytes()
    read = events(data, door, {served.proc.pid})
    unreadable = [line for line, (_, event) in zip(data.decode("utf-8").splitlines(keepends=True), read)
                  if event.startswith(f"error a message the {reader} cannot read")]
    assert len(unreadable) == 1, read
    assert err == unreadable[0].encode("utf-8"), (err, unreadable)


# -- an interrupt -----------------------------------------------------------------------------------------------

@POSIX_ONLY
@pytest.mark.parametrize("door", DOORS)
def test_ac271_an_interrupt_exits_130_with_no_traceback_and_logs_exit_130(world, clone, door):
    """SIGINT once the door has answered `initialize`, so it is serving: exit 130 within 2 s, nothing on standard
    error, a `Traceback` least of all, and the log's last line `exit 130`. Ctrl-C in a Windows console is not sent
    here: no console is attached to a test's process."""
    with Door(world, clone, door) as served:
        assert "result" in served.initialize(clone), served.out.data
        code, _, err = served.interrupt()
    assert (code, err) == (130, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {served.proc.pid})
    assert [event for _, event in read if "exit 130" in event] == [read[-1][1]], read
    assert re.match(r"exit 130\b", read[-1][1]), read


INTERRUPTED_IN_A_WAIT = APPEND + """\
import inspect, os, queue, signal, sys, threading
site, again, marker = sys.argv[1], sys.argv[2] == "again", sys.argv[3]
from tessr.doors import cli
from tessr.doors.doorlog import DoorLog

WAIT = threading.Condition.wait.__code__
lines, first = inspect.getsourcelines(threading.Condition.wait)
RELEASED = first + next(at for at, line in enumerate(lines) if "= self._release_save()" in line) + 1
WAITER = {"input": queue.Queue.get.__code__, "start": threading.Thread.start.__code__}[site]
OPENED, EXITED = DoorLog.opened.__func__.__code__, DoorLog.exited.__code__
STDLIB = (threading.__file__, queue.__file__)
armed = sent = resent = False
released = threading.Event()

def waiting_in(frame):
    # Where the door waits: its innermost frame outside the standard library's locks, when `WAITER` is on the way.
    found = None
    while frame is not None:
        found = found or (frame.f_code is WAITER)
        if found and frame.f_code.co_filename not in STDLIB:
            return f"{os.path.basename(frame.f_code.co_filename)}:{frame.f_lineno} {frame.f_code.co_name}"
        frame = frame.f_back
    return None

def trace(frame, event, arg):
    global armed, sent, resent
    if event == "call" and frame.f_code is OPENED:
        armed = True
    if armed and not sent and event == "line" and frame.f_code is WAIT and frame.f_lineno == RELEASED:
        at = waiting_in(frame)
        if at is not None:
            sent = True
            with open(marker, "w", encoding="utf-8") as written:
                written.write(f"{threading.current_thread().name} in {at}")
            released.set()
            os.kill(os.getpid(), signal.SIGINT)
    if again and sent and not resent and event == "call" and frame.f_code is EXITED:
        resent = True
        _append(marker, f", again as {threading.current_thread().name} writes the exit line")
        os.kill(os.getpid(), signal.SIGINT)
    return trace

if site == "start":
    bootstrap = threading.Thread._bootstrap

    def held(thread):
        if armed:
            released.wait()
        bootstrap(thread)

    threading.Thread._bootstrap = held
threading.settrace(trace)
sys.settrace(trace)
sys.exit(cli.main(sys.argv[4:]))
"""
"""A door's process that sends itself SIGINT at one instant, forced rather than raced: the first time, once the door
has opened its log, that one of its threads stands in `threading.Condition.wait` on the line after the wait let its lock
go (`_release_save`), the line before the `try` that takes it back, inside the wait named by `site`: `input`, a
`queue.Queue.get` (the MCP door's wait for its next message); `start`, a `threading.Thread.start`, the started thread
held until the signal is sent so that the starting thread does wait for it. Written to `marker` first: the thread that
stood there and the door's own line it waited from. With `again`, a second SIGINT once the door has begun to write its
`exit` line (`DoorLog.exited`), as a person's second Ctrl-C lands while the first one ends the door."""
INTERRUPTED_WAITS = [("lsp", "start"), ("mcp", "start"), ("mcp", "input")]


def interrupted_in_a_wait(world: World, clone: Path, door: str, site: str, again: bool, marker: Path) -> None:
    """One door process over an input left open, sent SIGINT at the instant `INTERRUPTED_IN_A_WAIT` forces, and again
    with `again`: exit 130, nothing on standard error, its log's `exit 130` its one exit line and its last."""
    if clone not in world.clones:
        world.clones.append(clone)
    proc = subprocess.Popen([INTERPRETER, "-c", INTERRUPTED_IN_A_WAIT, site, "again" if again else "once", str(marker),
                             *LAUNCH[door]], cwd=clone, env={**world.env, **INTERPRETER_ENV}, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    errors = Stream(proc.stderr)
    try:
        code = proc.wait(WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(WAIT_SECONDS)
        raise AssertionError(f"tessr {door} still ran {WAIT_SECONDS:g} s after its launch; SIGINT "
                             + (f"sent from {marker.read_text('utf-8')}" if marker.exists() else "never sent")) from None
    finally:
        proc.stdin.close()
    err = errors.ended()
    proc.stderr.close()
    assert marker.exists(), f"tessr {door} ended (exit {code}) and never waited in a {site} wait: {err[-2000:]!r}"
    sent = marker.read_text("utf-8")
    assert (code, err) == (130, b""), f"SIGINT from {sent}: exit {code}, standard error {err[-2000:]!r}"
    read = events(log_of(world, clone, door).read_bytes(), door, {proc.pid})
    assert [event for _, event in read if event.startswith("exit ")] == [read[-1][1]], (sent, read)
    assert re.match(r"exit 130\b", read[-1][1]), (sent, read)
    assert not again or sent.endswith("writes the exit line"), f"no second SIGINT was sent: SIGINT from {sent}"


@POSIX_ONLY
@pytest.mark.parametrize("door, site", INTERRUPTED_WAITS,
                         ids=["lsp-starting-a-thread", "mcp-starting-a-thread", "mcp-waiting-for-its-input"])
def test_ac271_an_interrupt_once_a_wait_has_let_its_lock_go_exits_130(world, clone, door, site, tmp_path):
    """SIGINT sent at the instant a `Condition.wait` has released its lock and not yet entered the `try` that takes it
    back (`INTERRUPTED_IN_A_WAIT`): the door exits 130 with nothing on standard error and `exit 130` its log's last
    line. An exception raised there, as Python's default handler raises `KeyboardInterrupt` in the main thread, leaves
    the lock released, and the `with` that took it then fails `RuntimeError: release unlocked lock`: the door logged
    that traceback and exited 1."""
    interrupted_in_a_wait(world, clone, door, site, False, tmp_path / "sent")


@POSIX_ONLY
@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_second_interrupt_while_the_first_ends_the_door_exits_130(world, clone, door, tmp_path):
    """A second SIGINT once the first has the door writing its `exit` line, under the lock that line is written under:
    the door still exits 130, its one `exit` line written. A handler that ended the door itself, run there a second time
    nested in the first on the main thread, waits for a lock its own thread holds, and the door never ends."""
    interrupted_in_a_wait(world, clone, door, "start", True, tmp_path / "sent")


ASLEEP_ON_ANOTHER_THREAD = """\
import signal, sys, threading
from tessr.doors import cli
signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
bootstrap = threading.Thread._bootstrap

def unmasked(thread):
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})
    bootstrap(thread)

threading.Thread._bootstrap = unmasked
sys.exit(cli.main(sys.argv[1:]))
"""
"""A door's process whose main thread blocks SIGINT and every other thread takes it: the OS then runs the signal's
handler on another thread, and the main thread, asleep, is never interrupted by it. The state a SIGINT sent to the
door reaches at random when it lands on the main thread after Python last looked for a signal and before the main
thread blocks: the handler has run, and the main thread sleeps on."""


def all_asleep(pid: int) -> bool:
    """Whether every thread of `pid` sleeps (Linux's `/proc/<pid>/task/<tid>/stat`, state `S`): none runs, so none
    waits for the interpreter's lock, and the main thread sleeps in its own wait."""
    states = []
    for task in Path(f"/proc/{pid}/task").iterdir():
        try:
            states.append(task.joinpath("stat").read_text("utf-8").rpartition(")")[2].split()[0])
        except (FileNotFoundError, ProcessLookupError):
            continue
    return bool(states) and all(state == "S" for state in states)


@POSIX_ONLY
@pytest.mark.skipif(not os.path.isdir("/proc/self/task"), reason="whether a thread sleeps is read from Linux's /proc")
@pytest.mark.parametrize("door", DOORS)
def test_ac271_an_interrupt_handled_while_the_main_thread_sleeps_ends_the_door_within_2_s(world, clone, door):
    """SIGINT once the door serves and every one of its threads sleeps, its handler run on a thread other than the
    sleeping main thread (`ASLEEP_ON_ANOTHER_THREAD`): the door still ends within AC-271's 2 s, exit 130, nothing on
    standard error, its log's `exit 130` its last line. A main thread that learns of an interrupt only by being
    interrupted in its wait, or by running Python code, sleeps on and the door never ends: on a loaded machine, a
    signal that landed just before the main thread blocked did that to one door in tens."""
    with Door(world, clone, door, launcher=("-c", ASLEEP_ON_ANOTHER_THREAD)) as served:
        assert "result" in served.initialize(clone), served.out.data
        began = time.monotonic()
        while not all_asleep(served.proc.pid):
            assert time.monotonic() - began < WAIT_SECONDS, f"tessr {door} never slept within {WAIT_SECONDS:g} s"
            threading.Event().wait(POLL_SECONDS)
        code, _, err = served.interrupt()
    assert (code, err) == (130, b""), (code, err)
    read = events(log_of(world, clone, door).read_bytes(), door, {served.proc.pid})
    assert [event for _, event in read if event.startswith("exit ")] == [read[-1][1]], read
    assert re.match(r"exit 130\b", read[-1][1]), read


# -- the bound --------------------------------------------------------------------------------------------------

def rotated(world: World, repo: Path, door: str) -> tuple[bytes, bytes]:
    """The two generations of the log, `.1` then the log; no other generation is there."""
    log = log_of(world, repo, door)
    older = log.with_name(f"{door}.log.1")
    generations = sorted(path.name for path in log.parent.iterdir() if re.fullmatch(rf"{door}\.log(\.[0-9]+)?",
                                                                                     path.name))
    assert generations == [f"{door}.log", f"{door}.log.1"], generations
    return older.read_bytes(), log.read_bytes()


def assert_renamed_before_the_line_that_crossed(older: bytes, current: bytes) -> None:
    """`.1` holds at most 1 MiB and the line that starts the new log would have taken it past: the rename came before
    that line, neither earlier nor later; the new log starts with a whole line."""
    assert len(older) <= ROTATE_AT and len(current) <= ROTATE_AT, (len(older), len(current))
    first = current.split(b"\n", 1)[0] + b"\n"
    assert LINE.fullmatch(first.decode("utf-8")), first
    assert len(older) + len(first) > ROTATE_AT, (len(older), first)


@pytest.mark.parametrize("door", DOORS)
def test_ac271_past_one_mib_the_log_is_renamed_whole_and_a_second_rename_replaces_the_first(world, clone, door):
    """Three sessions: into a log of 1 048 500 bytes, the criterion's; then the log filled again to 1 048 500 bytes, a
    second rename replacing `.1`; then filled so that only the session's last line, its exit, would take it past
    1 MiB (the first session's lines measured), so that a rename one line early or late shows."""
    log = log_of(world, clone, door)
    log.parent.mkdir(parents=True, exist_ok=True)
    earlier = filler(door, PREFILLED, "first")
    log.write_bytes(earlier)
    code, _, err, pid = probe_session(world, clone, door)
    assert (code, err) == (0, b""), (code, err)
    older, current = rotated(world, clone, door)
    assert older.startswith(earlier), "the .1 generation holds the earlier lines"
    assert_renamed_before_the_line_that_crossed(older, current)
    session = events(older[len(earlier):] + current, door, {pid})
    assert kinds(session)[0] == "start" and re.match(r"exit 0\b", session[-1][1]), session

    log.write_bytes(current + filler(door, PREFILLED - len(current), "second"))
    code, _, err, second = probe_session(world, clone, door)
    assert (code, err) == (0, b""), (code, err)
    replaced, now = rotated(world, clone, door)
    assert replaced.startswith(current) and b"filler first" not in replaced, "the second rename replaced .1"
    assert_renamed_before_the_line_that_crossed(replaced, now)
    events(replaced + now, door, {1, pid, second})

    lines = [line for line in (older[len(earlier):] + current).decode("utf-8").splitlines(keepends=True)
             if not slow(LINE.fullmatch(line)["event"])]
    whole, last = sum(len(line.encode("utf-8")) for line in lines), len(lines[-1].encode("utf-8"))
    before_exit = filler(door, ROTATE_AT - (whole - last) - last // 2, "third")
    log.write_bytes(before_exit)
    code, _, err, third = probe_session(world, clone, door)
    assert (code, err) == (0, b""), (code, err)
    older, current = rotated(world, clone, door)
    assert older.startswith(before_exit), "the third rename moved the log as it stood before the session"
    assert_renamed_before_the_line_that_crossed(older, current)
    assert kinds(events(current, door, {third})) == ["exit"], \
        f"the session's lines but its exit fit under the bound, so its exit line alone starts the log: {current!r}"


@pytest.mark.parametrize("door", DOORS)
def test_ac271_two_doors_serving_one_clone_leave_whole_lines_across_a_rename(world, clone, door):
    """Two doors of one kind, each serving a session of `REQUESTS` refused requests at once, into a log 20 000 bytes
    short of its bound, so that one of them renames it while the other writes: every line whole, of one of the two
    pids, each door's refusals all logged, and neither generation past 1 MiB. Each reply is awaited in turn, so the
    wait's bound is the time from one reply to the next: a door that stopped answering fails it, and a platform whose
    git costs more per process (Windows) answers the whole queue later than one wait, and does not."""
    method = "textDocument/rename" if door == "lsp" else "tools/call"
    log = log_of(world, clone, door)
    log.parent.mkdir(parents=True, exist_ok=True)
    earlier = filler(door, ROTATE_AT - 20_000, "earlier")
    log.write_bytes(earlier)
    assert world.tessr(clone, "status").code == 0, "the engine both doors share, started"
    doors = [Door(world, clone, door) for _ in range(2)]
    ended: dict[int, tuple[int, bytes, bytes]] = {}

    def serve(served: Door) -> None:
        served.initialize(clone)
        idents = [served.refused_request(clone) for _ in range(REQUESTS)]
        for ident in idents:
            served.reply(ident)
        ended[served.proc.pid] = served.end()

    threads = [threading.Thread(target=serve, args=(served,), daemon=True) for served in doors]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(COMMAND_SECONDS)
        assert len(ended) == 2, f"a door had not ended its session {COMMAND_SECONDS} s after it started"
    finally:
        for served in doors:
            served.__exit__(None, None, None)
    pids = set(ended)
    assert all((code, err) == (0, b"") for code, _, err in ended.values()), ended
    older, current = rotated(world, clone, door)
    assert older.startswith(earlier), "the .1 generation holds the earlier lines"
    assert_renamed_before_the_line_that_crossed(older, current)
    read = events(older[len(earlier):] + current, door, pids)
    for pid in pids:
        refused = [event for at, event in read if at == pid and event.startswith(f"request {method}")]
        assert len(refused) == REQUESTS and all("refused" in event for event in refused), (pid, len(refused))
        session = [event.split(" ", 1)[0] for at, event in read if at == pid and event.split(" ", 1)[0] in SESSION]
        assert session == SESSION_LINES[door], (pid, read)


LINUX_WAIT_CHANNEL = pytest.mark.skipif(not os.path.exists("/proc/self/wchan"),
                                        reason="a thread's wait channel is read from Linux's /proc")


@LINUX_WAIT_CHANNEL
def test_ac271_a_door_that_renames_the_log_holds_off_every_other_doors_line_until_it_has_written(world, clone,
                                                                                                monkeypatch):
    """The schedule the concurrent sessions above may or may not meet, made: two logs of one clone, as two door
    processes open it, in this process; the log 50 bytes short of its bound, so that each one's line would take it
    past. A's append is held inside its rename, then B appends: B waits (its thread sleeps on the lock) until A has
    renamed and written. So `.1` is the earlier lines alone and the log is A's line, then B's. A B that ran past the
    rename would leave its own line in a `.1` that A's rename then replaced, the earlier lines lost."""
    world.sandbox_this_process(monkeypatch)
    log = log_of(world, clone, "lsp")
    log.parent.mkdir(parents=True, exist_ok=True)
    earlier = filler("lsp", ROTATE_AT - 50, "earlier")
    log.write_bytes(earlier)
    first, _ = DoorLog.opened("lsp", clone, terminal=False)
    second, _ = DoorLog.opened("lsp", clone, terminal=False)
    renaming, go, tids = threading.Event(), threading.Event(), {}
    renamed = doorlog.rename

    def held_rename(source, target) -> None:
        if threading.current_thread().name == "A":
            renaming.set()
            assert go.wait(WAIT_SECONDS), "the test never let A rename"
        renamed(source, target)

    def write(door_log: DoorLog, name: str) -> None:
        tids[name] = threading.get_native_id()
        door_log.event(f"request {name}: refused E-LSP-RENAME, 1 ms")

    monkeypatch.setattr(doorlog, "rename", held_rename)
    a = threading.Thread(target=write, args=(first, "A"), name="A", daemon=True)
    b = threading.Thread(target=write, args=(second, "B"), name="B", daemon=True)
    try:
        a.start()
        assert renaming.wait(WAIT_SECONDS), "A never reached its rename"
        b.start()
        within(lambda: waiting_on_a_lock_or_done(b, tids), "B asleep on the log's lock, or done")
        go.set()
        joined(a, "A's append")
        joined(b, "B's append")
    finally:
        go.set()
        os.close(first.lock_fd)
        os.close(second.lock_fd)
    older, current = rotated(world, clone, "lsp")
    assert older == earlier, "the .1 generation holds the earlier lines, and only them"
    assert [event for _, event in events(current, "lsp", {os.getpid()})] == [
        "request A: refused E-LSP-RENAME, 1 ms", "request B: refused E-LSP-RENAME, 1 ms"], current


def logged(log: Path, holds: bytes) -> bytes:
    """The log's bytes once they hold `holds`, read every `POLL_SECONDS`: a door writes a request's line after it has
    sent the answer."""
    while holds not in log.read_bytes():
        threading.Event().wait(POLL_SECONDS)
    return log.read_bytes()


def waiting_on_a_lock_or_done(thread: threading.Thread, tids: dict[str, int]) -> bool:
    """Polls until `thread` has ended or sleeps on a file lock (Linux's `wchan`: `locks_lock_inode_wait`); each poll
    `POLL_SECONDS` apart."""
    while True:
        if not thread.is_alive():
            return True
        if thread.name in tids:
            try:
                channel = Path(f"/proc/self/task/{tids[thread.name]}/wchan").read_text("utf-8")
            except FileNotFoundError:
                channel = ""
            if "lock" in channel:
                return True
        threading.Event().wait(POLL_SECONDS)


# -- a log that cannot be, and no log -----------------------------------------------------------------------------

@POSIX_ONLY
@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_log_path_that_is_a_directory_is_said_on_a_terminal(world, clone, door):
    log = log_of(world, clone, door)
    log.mkdir(parents=True)
    with Door(world, clone, door, terminal=True) as served:
        served.err.wait_for(lambda data: data.count(b"\n") >= 3, "three lines on standard error")
        served.still_running("after its three lines, with nothing typed")
        code, out, err = served.interrupt()
    assert (code, out) == (130, b""), (code, out, err)
    lines = err.decode("utf-8").split("\n")
    assert (err.startswith(notice(door)) and len(lines) == 4 and lines[3] == ""), err
    assert lines[2].startswith(f"log: none, {log.as_posix()} cannot be written (") and lines[2].endswith(")"), \
        lines[2]


@pytest.mark.parametrize("door", DOORS)
def test_ac271_a_log_path_that_is_a_directory_is_one_line_on_standard_error_through_a_pipe(world, clone, door):
    log = log_of(world, clone, door)
    log.mkdir(parents=True)
    code, _, err, _ = probe_session(world, clone, door)
    assert code == 0 and err.count(b"\n") == 1 and err.endswith(b"\n"), (code, err)
    assert log.as_posix().encode("utf-8") in err, err
    assert log.is_dir() and not any(log.iterdir()), "the door wrote nothing in place of its log"


@POSIX_ONLY
def test_ac271_lsp_started_in_no_git_working_tree_says_it_has_no_log_and_writes_none(world):
    nowhere = world.root / "nowhere"
    nowhere.mkdir()
    assert world.git(nowhere, "rev-parse", "--is-inside-work-tree", check=False) == "", "the directory is in a tree"
    with Door(world, nowhere, "lsp", terminal=True) as served:
        served.err.wait_for(lambda data: data.count(b"\n") >= 3, "three lines on standard error")
        served.still_running("after its three lines, with nothing typed")
        code, out, err = served.interrupt()
    expected = notice("lsp") + f"log: none, {nowhere.resolve().as_posix()} is in no git working tree\n".encode()
    assert (code, out, err) == (130, b"", expected), (code, out, err)
    assert sorted(world.root.rglob("lsp.log*")) == [], sorted(world.root.rglob("lsp.log*"))


def test_ac271_mcp_with_no_client_is_refused_and_the_refusal_is_logged(world, clone):
    with Door(world, clone, "mcp", argv=("system", "mcp")) as served:
        code, out, err = served.finish()
    assert (code, out) == (1, b""), (code, out, err)
    assert b"E-MCP-LAUNCH" in err, err
    read = events(log_of(world, clone, "mcp").read_bytes(), "mcp", {served.proc.pid})
    assert re.match(r"exit 1\b", read[-1][1]), read
    at = max(index for index, (_, event) in enumerate(read) if event.startswith("error "))
    assert "E-MCP-LAUNCH" in read[at][1], read
    assert all(event.startswith("  ") for _, event in read[at + 1:-1]), read
