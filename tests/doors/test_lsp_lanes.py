"""AC-226: editor requests never wait behind terminal links (UGD-5, order and cancellation, terminal links;
ADR-25.2.2); AC-230: preview spans never delay a gesture (the Markdown preview), the third lane.

Every test serves `tessr system lsp`'s `Server.run` in this process, on a thread, over the AC-78 fixture clone and its real
engine. Its input is an OS pipe the test writes a batch of frames to in one `os.write`; its output is recorded at each
`write` call the server makes (`Written`), so that "answered in one write of the server" is read where it happens, not
inferred from how the bytes reached a reader. Its engine calls go through `Gate`: the door's real client, every call
recorded as it starts and returns, and a call the test chooses held before it is sent, until the test releases it. In
process because holding a call and recording a write need the door's own objects; the subprocess door is AC-83's
(tests/doors/test_lsp.py), whose replay AC-226 keeps unchanged.

Determinism. Nothing reads a clock and nothing is timed: the budgets are published by tools/measure/warm_graph_budget.py
(`terminal`, and AC-230's preview rows), not asserted. The proof that the server has read a message is the answer to a
later request the reader answers itself (`Door.witness`: a hover and its `$/cancelRequest` in one write; after
`shutdown`, any request), since the reader reads its input in order. A wait is on an event, with a timeout that fails
the test and asserts no duration. The one freedom left is when a woken worker thread runs; every assertion here holds
for each schedule, because each one reads a state a held call pins (a lane cannot start while the call it waits on is
held)."""

from __future__ import annotations

import json
import os
import queue
import threading
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest

from support.brief import brief_repo, text
from support.refused import CITES, CITES_TEXT, refused_repo
from support.world import write_lf
from tessr.doors import lsp
from tessr.doors.client import Client, find_worktree
from tessr.doors.lsp import (INVALID_REQUEST, PREVIEW_SPANS, REQUEST_CANCELLED, SERVER_CANCELLED, TERMINAL_LINKS,
                             Server, frame)
from tessr.foundation.wire import canonical_json

TIMEOUT = 60
"""Seconds a wait on an event may take before the test fails: a safety net, never a measured duration."""

ATOMIC_WRITE = 512
"""POSIX's smallest `PIPE_BUF`: a pipe write of at most this many bytes reaches the reader whole, so the server reads it
in one burst (`Frames.burst`). Every write a test needs read as one burst stays under it."""

WITNESS_AT = ("README.md", 0, 0)
"""The witness hover's position: it is cancelled in the write that sends it, so it never reaches the engine."""


def at(repo: Path, rel: str, line: int, character: int) -> dict:
    """A position's params, its line 0-based as the protocol counts."""
    return {"textDocument": {"uri": (repo / rel).as_uri()}, "position": {"line": line, "character": character}}


# -- the door, in process --------------------------------------------------------------------------------------------

def call_key(path: str, body: dict) -> tuple:
    """What names an engine call in a test: its endpoint and what it reads (a position, a document, a line); a
    `/v1/citations` call also by whether it asks the definitions, so a preview's call (`spanned`) is told from the
    semantic tokens' of the same document."""
    if path == "/v1/complete" and "card" in body:
        return path, body["path"], "card", body["card"]
    if path in ("/v1/locate", "/v1/citers", "/v1/complete", "/v1/rename"):
        return path, body["path"], body["line"], body["character"]
    if path == "/v1/citations":
        return path, body["path"], body.get("definitions") is True
    if path == "/v1/text-links":
        return path, body["text"]
    return (path,)


def editor_call(key: tuple) -> bool:
    """Whether an engine call is an editor request's: neither a terminal line's nor a preview's (`spanned`)."""
    return key[0] != "/v1/text-links" and not (key[0] == "/v1/citations" and key[2])


class Hold:
    """One engine call the test holds: `started` is set once the call is entered and waits, `released` lets it go. The
    wait has no timeout: the `doors` fixture releases every hold at teardown, and a failure raised on a lane's worker
    ends the process (`Server._lane_loop`)."""

    def __init__(self, key: tuple):
        self.key = key
        self.taken = False
        self.started = threading.Event()
        self.released = threading.Event()

    def wait_started(self) -> None:
        assert self.started.wait(TIMEOUT), f"the held call {self.key} never started"

    def release(self) -> None:
        self.released.set()


class Gate:
    """The door's engine client of one clone, wrapping the real one. Every call but diagnostics' `/v1/check` (which the
    debounce sends on its own thread whenever a buffer changes) is recorded in `log` as it starts and as it returns, and
    each `/v1/check` is counted in `checks`; the first call of a key the test holds waits, before it is sent, until
    released."""

    def __init__(self, real: Client):
        self.real = real
        self.runtime = real.runtime
        self.lock = threading.Lock()
        self.log: list[tuple[str, tuple]] = []
        self.holds: list[Hold] = []
        self.checks = 0

    @property
    def engines_started(self) -> int:
        """The real client's engines started, which the door's log reads."""
        return self.real.engines_started

    @property
    def answered_by(self) -> int | None:
        """The pid of the engine that answered the real client last, which the door's log reads."""
        return self.real.answered_by

    def hold(self, key: tuple) -> Hold:
        held = Hold(key)
        with self.lock:
            self.holds.append(held)
        return held

    def held_now(self) -> list[tuple]:
        """The keys of the calls held at this instant: entered and not released."""
        with self.lock:
            return [held.key for held in self.holds if held.started.is_set() and not held.released.is_set()]

    def request(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        if path == "/v1/check":
            with self.lock:
                self.checks += 1
            return self.real.request(method, path, body)
        key = call_key(path, body)
        with self.lock:
            self.log.append(("start", key))
            held = next((held for held in self.holds if held.key == key and not held.taken), None)
            if held is not None:
                held.taken = True
        if held is not None:
            held.started.set()
            assert held.released.wait(TIMEOUT), f"the test never released the held call {key}"
        try:
            return self.real.request(method, path, body)
        finally:
            with self.lock:
                self.log.append(("return", key))

    def starts(self) -> list[tuple]:
        """The keys of the engine calls started so far, in the order they started."""
        with self.lock:
            return [key for kind, key in self.log if kind == "start"]

    def release_all(self) -> None:
        with self.lock:
            for held in self.holds:
                held.release()


class Written:
    """The server's standard output: each `write` call kept whole, in order, and every message it carries filed by the
    index of the write that carried it."""

    def __init__(self) -> None:
        self.ready = threading.Condition()
        self.writes: list[bytes] = []
        self.messages: list[tuple[int, dict, bytes]] = []

    def write(self, data: bytes) -> int:
        with self.ready:
            index = len(self.writes)
            self.writes.append(bytes(data))
            rest = bytes(data)
            while rest:
                header, rest = rest.split(b"\r\n\r\n", 1)
                length = int(header.split(b"Content-Length: ")[1])
                body, rest = rest[:length], rest[length:]
                self.messages.append((index, json.loads(body), body))
            self.ready.notify_all()
        return len(data)

    def flush(self) -> None:
        pass

    def responses(self) -> list[tuple[int, dict, bytes]]:
        with self.ready:
            return [found for found in self.messages if "id" in found[1]]


def answer_bytes(message: dict) -> bytes:
    """A response as the server wrote it, its id left out: the bytes two sessions can compare."""
    return canonical_json({key: value for key, value in message.items() if key != "id"})


class Door:
    """`Server.run` on a thread over the fixture clone, initialized on its folder and on each of `others` (more served
    clones, each a folder of the window), offering `encodings` (`general.positionEncodings`); each clone's client is
    its own `Gate`, the fixture clone's `gate`."""

    def __init__(self, repo: Path, others: tuple[Path, ...] = (), encodings: list[str] | None = None):
        self.repo = repo
        self.folders = (repo, *others)
        self.clone = find_worktree(repo)
        read_end, write_end = os.pipe()
        self.input = os.fdopen(write_end, "wb", buffering=0)
        self.output = Written()
        self.server = Server(os.fdopen(read_end, "rb"), self.output, repo)
        self.gates = {clone: Gate(Client(clone)) for clone in [self.clone, *map(find_worktree, others)]}
        self.gate = self.gates[self.clone]
        self.server.clients.update(self.gates)
        self.code: queue.Queue[int] = queue.Queue()
        self.thread = threading.Thread(target=lambda: self.code.put(self.server.run()), daemon=True)
        self.thread.start()
        self.next_id = 0
        self.sent: list[int] = []
        self.writes = 0
        self.closed = False
        self.returned: int | None = None
        self.encodings = encodings

    def initialize(self) -> None:
        """`initialize` and `initialized`, offering the door's encodings; the server's capabilities kept. Apart from
        the constructor, so the `doors` fixture holds the door, whose `run` already serves, before it can fail."""
        capabilities = {} if self.encodings is None else {"general": {"positionEncodings": self.encodings}}
        ident, initialize = self.message("initialize", {
            "processId": None, "rootUri": self.repo.as_uri(), "capabilities": capabilities,
            "workspaceFolders": [{"uri": folder.as_uri(), "name": folder.name} for folder in self.folders]})
        self.send(initialize, {"jsonrpc": "2.0", "method": "initialized", "params": {}})
        assert "result" in self.answer(ident), "initialize failed"
        self.capabilities = self.answer(ident)["result"]["capabilities"]

    # -- writing ---------------------------------------------------------------------------------------------

    def message(self, method: str, params) -> tuple[int, dict]:
        self.next_id += 1
        self.sent.append(self.next_id)
        return self.next_id, {"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}

    @staticmethod
    def notification(method: str, params: dict) -> dict:
        return {"jsonrpc": "2.0", "method": method, "params": params}

    def cancel(self, ident) -> dict:
        return self.notification("$/cancelRequest", {"id": ident})

    def send(self, *messages: dict) -> None:
        """Every message in one write of the test."""
        data = b"".join(frame(message) for message in messages)
        self.writes += 1
        written = os.write(self.input.fileno(), data)
        assert written == len(data), f"a short write: {written} of {len(data)} bytes"

    def send_whole(self, *messages: dict) -> None:
        """Every message in one write the server reads in one burst (`ATOMIC_WRITE`)."""
        size = sum(len(frame(message)) for message in messages)
        assert size <= ATOMIC_WRITE, f"{size} bytes may reach the server in two reads"
        self.send(*messages)

    def request(self, method: str, params) -> int:
        ident, message = self.message(method, params)
        self.send(message)
        return ident

    def at(self, rel: str, line: int, character: int) -> dict:
        return at(self.repo, rel, line, character)

    def terminal(self, line: str, cwd: str | None = None) -> dict:
        """`tessr/terminalLinks`'s params: a line, and the terminal's directory, the clone's root unless named."""
        return {"text": line, "cwd": self.repo.as_uri() if cwd is None else cwd}

    def held(self, key: tuple, method: str, params) -> tuple[int, Hold]:
        """A request whose engine call is held, once that call has started."""
        held = self.gate.hold(key)
        ident = self.request(method, params)
        held.wait_started()
        return ident, held

    def release_all(self) -> None:
        for gate in self.gates.values():
            gate.release_all()

    def witness(self) -> int:
        """Proof that every message written before it has been read: a hover and its `$/cancelRequest` in one write,
        which the reader cancels before any lane is woken and answers RequestCancelled itself. Only while an editor call
        is held: a free editor worker could start the hover between its read and its cancellation's."""
        assert any(editor_call(key) for key in self.gate.held_now()), "a witness needs a held editor call"
        ident, hover = self.message("textDocument/hover", self.at(*WITNESS_AT))
        self.send_whole(hover, self.cancel(ident))
        assert self.error(ident) == REQUEST_CANCELLED, "the witness was not answered by the reader"
        return ident

    # -- reading ---------------------------------------------------------------------------------------------

    def answer(self, ident) -> dict:
        with self.output.ready:
            assert self.output.ready.wait_for(lambda: self.answered(ident), TIMEOUT), f"request {ident} unanswered"
        return self.response(ident)[1]

    def answered(self, ident) -> bool:
        return any(message.get("id") == ident for _, message, _ in self.output.messages)

    def response(self, ident) -> tuple[int, dict]:
        """The write index and the message of the one response to `ident`, which must already be written."""
        found = [(index, message) for index, message, _ in self.output.responses() if message["id"] == ident]
        assert len(found) == 1, f"request {ident} answered {len(found)} times: {found}"
        return found[0]

    def result(self, ident):
        found = self.answer(ident)
        assert "error" not in found, f"request {ident} failed: {found['error']}"
        return found["result"]

    def error(self, ident) -> int:
        found = self.answer(ident)
        assert "error" in found, f"request {ident} answered {found}"
        return found["error"]["code"]

    def transcript(self) -> dict[int, bytes]:
        return {message["id"]: answer_bytes(message) for _, message, _ in self.output.responses()}

    # -- the end ---------------------------------------------------------------------------------------------

    def close(self) -> int:
        """`shutdown` and `exit`, every held call released; then one response per request written (UGD-5, order and
        cancellation: no request is answered twice, none is left unanswered), and `run`'s return code."""
        if not self.closed:
            self.closed = True
            self.release_all()
            if self.thread.is_alive():
                ident, shutdown = self.message("shutdown", None)
                self.send(shutdown, self.notification("exit", {}))
                assert self.answer(ident).get("result", "error") is None, "shutdown failed"
            self.thread.join(TIMEOUT)
            assert not self.thread.is_alive(), "run did not return after exit"
            self.input.close()
            counts = [message["id"] for _, message, _ in self.output.responses()]
            twice = sorted({ident for ident in counts if counts.count(ident) > 1})
            assert not twice, f"answered more than once: {twice}"
            assert sorted(counts) == sorted(self.sent), f"unanswered: {sorted(set(self.sent) - set(counts))}"
            self.returned = self.code.get(timeout=TIMEOUT)
        return self.returned


@pytest.fixture
def doors(world, monkeypatch) -> Iterator[Callable[[Path], Door]]:
    """Opens in-process doors and closes each at teardown, before the world stops the engines: one whose `initialize`
    failed too, and every one even when another's close fails. `run` returns once every thread of its door has ended,
    so no call of a door reaches an engine after its test. An engine its client may start gets the world's idle bound,
    as the subprocess door's does, and the tree under test's package as every process the session starts does
    (`support.world.TREE_UNDER_TEST`); their git reads the world's configuration under `world` itself."""
    monkeypatch.setenv("TESSR_ENGINE_IDLE_SECONDS", world.env["TESSR_ENGINE_IDLE_SECONDS"])
    opened: list[Door] = []

    def open_door(repo: Path, **options) -> Door:
        door = Door(repo, **options)
        opened.append(door)
        door.initialize()
        return door

    def closed(door: Door) -> None:
        assert door.close() == 0

    yield open_door
    for door in opened:
        door.release_all()
    with ExitStack() as closing:
        for door in reversed(opened):
            closing.callback(closed, door)


@pytest.fixture
def repo(world) -> Path:
    return brief_repo(world)


# -- the fixture's requests ------------------------------------------------------------------------------------------

LINE = "4d1c0de Bind DEC-1 to LEX-3"
"""A terminal line of `git log --oneline`, two addresses."""
LINES = ["a1b2c3d Close DEC-1", "b2c3d4e See LEX-3", "c3d4e5f DEC-2.d4 then DEC-1", "d4e5f6a NOTE-1 is ready"]
"""Distinct terminal lines, so that each engine call names its request."""


def located(path: str, line: int, character: int) -> tuple:
    """The key of a hover's or a definition's engine call at a 0-based line."""
    return "/v1/locate", path, line + 1, character


def linked(line: str) -> tuple:
    return "/v1/text-links", line


def alone(repo: Path, doors: Callable[[Path], Door], steps: list[tuple[str, object]]) -> list[bytes]:
    """The answers of a session that sends one message at a time and waits for each request's answer: a step is a
    (method, params) request, or a ("notify", (method, params)) notification."""
    door = doors(repo)
    found = []
    for method, params in steps:
        if method == "notify":
            door.send(door.notification(*params))
            continue
        ident = door.request(method, params)
        found.append(answer_bytes(door.answer(ident)))
    door.close()
    return found


def links_of(door: Door, ident: int) -> list[dict]:
    found = door.result(ident)
    assert set(found) == {"links"}, found
    return found["links"]


# -- the scenarios, each replayed by the determinism test ------------------------------------------------------------

HOVER = ("README.md", 2, 26)
"""A hover on `LEX-3` (README.md, 0-based line 2)."""
DEFINITIONS = [("README.md", 2, 25), ("docs/lexicon.md", 10, 85), ("docs/lexicon.md", 10, 106)]
"""Definitions at `LEX-3`, `DEC-2.d4` and `DEC-1`: three citations, three engine calls a test tells apart."""
OPENED = text("README.md")
EDITED = OPENED.replace("LEX-3", "DEC-1")
"""README.md's buffer with the citation at `HOVER` changed to another address of the same length."""


def readme(repo: Path) -> dict:
    return {"textDocument": {"uri": (repo / "README.md").as_uri()}}


def opened(repo: Path, content: str) -> dict:
    return {"textDocument": {"uri": (repo / "README.md").as_uri(), "languageId": "markdown", "version": 1,
                             "text": content}}


def edited(repo: Path) -> dict:
    return {"textDocument": {"uri": (repo / "README.md").as_uri(), "version": 2},
            "contentChanges": [{"text": EDITED}]}


def two_lanes(door: Door) -> dict[str, int]:
    """With a terminal request held, a hover, a definition and semantic tokens sent after it are answered before it is
    released."""
    terminal, held = door.held(linked(LINE), TERMINAL_LINKS, door.terminal(LINE))
    asked = {"hover": door.request("textDocument/hover", door.at(*HOVER)),
             "definition": door.request("textDocument/definition", door.at(*DEFINITIONS[2])),
             "tokens": door.request("textDocument/semanticTokens/full", readme(door.repo))}
    for ident in asked.values():
        door.answer(ident)
    assert not door.answered(terminal), "the terminal request was answered while its engine call was held"
    assert door.gate.held_now() == [linked(LINE)], door.gate.held_now()
    held.release()
    assert links_of(door, terminal), "the terminal line's links"
    return {**asked, "terminal": terminal}


def editor_first(door: Door) -> dict[str, int]:
    """An editor request held, a second queued behind it, a terminal request sent after both: the terminal request
    makes no engine call until the first is released and the second's call has returned, then makes it with no further
    message written."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    second = door.request("textDocument/definition", door.at(*DEFINITIONS[0]))
    terminal = door.request(TERMINAL_LINKS, door.terminal(LINE))
    door.witness()
    assert door.gate.starts() == [located(*HOVER)], f"a call started while an editor request ran: {door.gate.log}"
    writes = door.writes
    held.release()
    assert links_of(door, terminal), "the terminal line's links"
    assert door.writes == writes, "a message was written before the terminal request was answered"
    assert door.gate.starts() == [located(*HOVER), located(*DEFINITIONS[0]), linked(LINE)], door.gate.log
    log = door.gate.log
    assert log.index(("start", linked(LINE))) > log.index(("return", located(*DEFINITIONS[0]))), log
    door.result(first)
    door.result(second)
    return {"first": first, "second": second, "terminal": terminal}


def cancelled_before_start(door: Door) -> dict[str, int]:
    """An editor request queued behind a held one, then its cancellation: RequestCancelled, no engine call. The same on
    the terminal lane."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    queued = door.request("textDocument/definition", door.at(*DEFINITIONS[0]))
    door.send(door.cancel(queued))
    assert door.error(queued) == REQUEST_CANCELLED
    held.release()
    door.result(first)
    terminal, held = door.held(linked(LINES[0]), TERMINAL_LINKS, door.terminal(LINES[0]))
    behind = door.request(TERMINAL_LINKS, door.terminal(LINES[1]))
    door.send(door.cancel(behind))
    assert door.error(behind) == REQUEST_CANCELLED
    held.release()
    assert links_of(door, terminal)
    assert door.gate.starts() == [located(*HOVER), linked(LINES[0])], door.gate.log
    return {"first": first, "queued": queued, "terminal": terminal, "behind": behind}


def cancelled_in_one_write(door: Door) -> dict[str, int]:
    """Two editor requests queued behind a held one, both cancelled by one write of the test: both answered
    RequestCancelled in one write of the server, which carries nothing else."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    queued = [door.request("textDocument/definition", door.at(*where)) for where in DEFINITIONS[:2]]
    door.send_whole(*[door.cancel(ident) for ident in queued])
    assert [door.error(ident) for ident in queued] == [REQUEST_CANCELLED] * 2
    writes = {door.response(ident)[0] for ident in queued}
    assert len(writes) == 1, f"the cancellations were answered in the server's writes {sorted(writes)}"
    carried = [message.get("id") for index, message, _ in door.output.messages if index in writes]
    assert carried == queued, f"that write carried {carried}"
    held.release()
    door.result(first)
    assert door.gate.starts() == [located(*HOVER)], door.gate.log
    return {"first": first, "queued": queued[0], "also": queued[1]}


def cancelled_while_running(door: Door) -> dict[str, int]:
    """A held request whose cancellation is read before its release: RequestCancelled once released, after exactly one
    engine call."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    door.send(door.cancel(first))
    door.witness()
    assert not door.answered(first), "a running request was answered before its engine call returned"
    held.release()
    assert door.error(first) == REQUEST_CANCELLED
    assert door.gate.log == [("start", located(*HOVER)), ("return", located(*HOVER))], door.gate.log
    return {"first": first}


def ctrl_sweep(door: Door) -> dict[str, int]:
    """Three definitions, each but the last followed by its own cancellation, the first held: the first two answered
    RequestCancelled, the third its location; the engine calls are the first's and the third's."""
    first, held = door.held(located(*DEFINITIONS[0]), "textDocument/definition", door.at(*DEFINITIONS[0]))
    door.send(door.cancel(first))
    second = door.request("textDocument/definition", door.at(*DEFINITIONS[1]))
    door.send(door.cancel(second))
    third = door.request("textDocument/definition", door.at(*DEFINITIONS[2]))
    assert door.error(second) == REQUEST_CANCELLED
    held.release()
    assert door.error(first) == REQUEST_CANCELLED
    assert door.result(third) is not None, "the third definition's location"
    assert door.gate.starts() == [located(*DEFINITIONS[0]), located(*DEFINITIONS[2])], door.gate.log
    return {"first": first, "second": second, "third": third}


def newest_line(door: Door) -> dict[str, int]:
    """With a terminal request held, two more sent with no cancellation: the first of them ServerCancelled with no
    engine call, the second its links."""
    first, held = door.held(linked(LINES[0]), TERMINAL_LINKS, door.terminal(LINES[0]))
    replaced = door.request(TERMINAL_LINKS, door.terminal(LINES[1]))
    newest = door.request(TERMINAL_LINKS, door.terminal(LINES[2]))
    assert door.error(replaced) == SERVER_CANCELLED
    held.release()
    assert links_of(door, first) and links_of(door, newest)
    assert door.gate.starts() == [linked(LINES[0]), linked(LINES[2])], door.gate.log
    return {"first": first, "replaced": replaced, "newest": newest}


def buffers_as_read(door: Door) -> dict[str, int]:
    """A hover queued behind a held request, then a `didChange` that changes the citation at its position: the hover
    reads the buffer as it stood when the hover was read."""
    door.send(door.notification("textDocument/didOpen", opened(door.repo, OPENED)))
    first, held = door.held(located(*DEFINITIONS[2]), "textDocument/definition", door.at(*DEFINITIONS[2]))
    hover = door.request("textDocument/hover", door.at(*HOVER))
    door.send(door.notification("textDocument/didChange", edited(door.repo)))
    held.release()
    door.result(first)
    door.answer(hover)
    return {"first": first, "hover": hover}


def folders_as_read(door: Door) -> dict[str, int]:
    """A terminal request queued behind a held editor request, then the clone's folder removed from the window: the
    terminal request reads the folders as they stood when it was read; one read after the removal is silent."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    terminal = door.request(TERMINAL_LINKS, door.terminal(LINE))
    door.send(door.notification("workspace/didChangeWorkspaceFolders", {"event": {
        "added": [], "removed": [{"uri": door.repo.as_uri(), "name": door.repo.name}]}}))
    held.release()
    door.result(first)
    assert links_of(door, terminal), "the links of the folders as they stood when it was read"
    after = door.request(TERMINAL_LINKS, door.terminal(LINES[0]))
    assert links_of(door, after) == [], "a terminal read after the folder left the window"
    assert door.gate.starts() == [located(*HOVER), linked(LINE)], door.gate.log
    return {"first": first, "terminal": terminal, "after": after}


def cancel_writes_nothing(door: Door) -> dict[str, int]:
    """A `$/cancelRequest` of a request answered by its worker, of one answered RequestCancelled, and of an id never
    sent writes nothing: the next response written is the witness's."""
    done = door.request("textDocument/definition", door.at(*DEFINITIONS[1]))
    door.result(done)
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    cancelled = door.request("textDocument/definition", door.at(*DEFINITIONS[0]))
    door.send(door.cancel(cancelled))
    assert door.error(cancelled) == REQUEST_CANCELLED
    before = len(door.output.responses())
    door.send(door.cancel(done), door.cancel(cancelled), door.cancel(4242), door.cancel("never-sent"))
    witness = door.witness()
    assert [message["id"] for _, message, _ in door.output.responses()[before:]] == [witness]
    held.release()
    door.result(first)
    return {"done": done, "first": first, "cancelled": cancelled}


def shutdown_last(door: Door) -> dict[str, int]:
    """`shutdown` sent while an editor request is held, a second and a terminal request queued: answered after every
    request read before it; `exit` returns only once all are written."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    second = door.request("textDocument/definition", door.at(*DEFINITIONS[0]))
    terminal = door.request(TERMINAL_LINKS, door.terminal(LINE))
    shutdown = door.request("shutdown", None)
    late = door.request("textDocument/hover", door.at(*HOVER))
    assert door.error(late) == INVALID_REQUEST, "a request after shutdown is refused by the reader"
    assert not any(door.answered(ident) for ident in (first, second, terminal, shutdown)), door.output.responses()
    door.send(door.notification("exit", {}))
    assert door.thread.is_alive(), "run returned while a request read before exit was unanswered"
    held.release()
    door.thread.join(TIMEOUT)
    assert not door.thread.is_alive(), "run did not return once every request was written"
    order = [message["id"] for _, message, _ in door.output.responses()]
    assert order[-5:] == [late, first, second, terminal, shutdown], order
    assert door.answer(shutdown) == {"jsonrpc": "2.0", "id": shutdown, "result": None}
    return {"first": first, "second": second, "terminal": terminal, "shutdown": shutdown}


def replayed(doors, scenario: Callable[[Door], dict[str, int]], door: Door, asked: dict[str, int]) -> None:
    """AC-226's and AC-230's replay, inside the case's own test: `door`, which ran `scenario` and was asked `asked`, is
    closed, and the scenario runs again on a fresh door over the same folders; each transcript holds every request its
    run asked, and the two are the same bytes."""
    door.close()
    again = doors(door.repo, others=door.folders[1:])
    asked_again = scenario(again)
    again.close()
    for ran, ids in ((door, asked), (again, asked_again)):
        assert set(ids.values()) <= set(ran.transcript()), ids
    assert door.transcript() == again.transcript(), f"{scenario.__name__} replayed answered other bytes"


# -- the tests -------------------------------------------------------------------------------------------------------

def test_ac226_two_lanes_editor_requests_answer_while_a_terminal_request_is_held(repo, doors):
    door = doors(repo)
    asked = two_lanes(door)
    one_at_a_time = alone(repo, doors, [("textDocument/hover", at(repo, *HOVER)),
                                        ("textDocument/definition", at(repo, *DEFINITIONS[2])),
                                        ("textDocument/semanticTokens/full", readme(repo)),
                                        (TERMINAL_LINKS, {"text": LINE, "cwd": repo.as_uri()})])
    transcript = door.transcript()
    assert [transcript[asked[name]] for name in ("hover", "definition", "tokens", "terminal")] == one_at_a_time
    replayed(doors, two_lanes, door, asked)


def test_ac226_the_editor_lane_first_a_terminal_request_starts_only_once_the_editor_lane_is_idle(repo, doors):
    door = doors(repo)
    asked = editor_first(door)
    one_at_a_time = alone(repo, doors, [("textDocument/hover", at(repo, *HOVER)),
                                        ("textDocument/definition", at(repo, *DEFINITIONS[0])),
                                        (TERMINAL_LINKS, {"text": LINE, "cwd": repo.as_uri()})])
    transcript = door.transcript()
    assert [transcript[asked[name]] for name in ("first", "second", "terminal")] == one_at_a_time
    replayed(doors, editor_first, door, asked)


def test_ac226_cancelled_before_it_starts_on_either_lane(repo, doors):
    door = doors(repo)
    replayed(doors, cancelled_before_start, door, cancelled_before_start(door))


def test_ac226_cancellations_one_write_carries_are_answered_in_one_write(repo, doors):
    door = doors(repo)
    replayed(doors, cancelled_in_one_write, door, cancelled_in_one_write(door))


def test_ac226_cancelled_while_it_runs(repo, doors):
    door = doors(repo)
    replayed(doors, cancelled_while_running, door, cancelled_while_running(door))


def test_ac226_a_ctrl_sweep(repo, doors):
    door = doors(repo)
    asked = ctrl_sweep(door)
    assert door.transcript()[asked["third"]] == alone(repo, doors, [("textDocument/definition",
                                                                      at(repo, *DEFINITIONS[2]))])[0]
    replayed(doors, ctrl_sweep, door, asked)


def test_ac226_the_newest_terminal_line(repo, doors):
    door = doors(repo)
    asked = newest_line(door)
    transcript = door.transcript()
    assert [transcript[asked["first"]], transcript[asked["newest"]]] == alone(repo, doors, [
        (TERMINAL_LINKS, {"text": LINES[0], "cwd": repo.as_uri()}),
        (TERMINAL_LINKS, {"text": LINES[2], "cwd": repo.as_uri()})])
    replayed(doors, newest_line, door, asked)


def test_ac226_a_request_reads_the_buffers_as_they_stood_when_it_was_read(repo, doors):
    door = doors(repo)
    asked = buffers_as_read(door)
    before = alone(repo, doors, [("notify", ("textDocument/didOpen", opened(repo, OPENED))),
                                 ("textDocument/hover", at(repo, *HOVER))])
    after = alone(repo, doors, [("notify", ("textDocument/didOpen", opened(repo, EDITED))),
                                ("textDocument/hover", at(repo, *HOVER))])
    assert before != after, "the edit does not change the hover: the case proves nothing"
    assert [door.transcript()[asked["hover"]]] == before
    replayed(doors, buffers_as_read, door, asked)


def test_ac226_a_terminal_request_reads_the_folders_as_they_stood_when_it_was_read(repo, doors):
    door = doors(repo)
    asked = folders_as_read(door)
    assert [door.transcript()[asked["terminal"]]] == alone(repo, doors, [
        (TERMINAL_LINKS, {"text": LINE, "cwd": repo.as_uri()})])
    replayed(doors, folders_as_read, door, asked)


def test_ac226_a_cancellation_of_an_answered_or_unknown_request_writes_nothing(repo, doors):
    door = doors(repo)
    replayed(doors, cancel_writes_nothing, door, cancel_writes_nothing(door))


def test_ac226_shutdown_is_answered_after_every_request_read_before_it(repo, doors):
    door = doors(repo)
    asked = shutdown_last(door)
    assert door.close() == 0
    replayed(doors, shutdown_last, door, asked)


def test_a_check_due_at_shutdown_is_never_sent_and_run_returns_once_its_threads_have_ended(repo, doors, monkeypatch):
    """A buffer change schedules diagnostics' `check`, and `shutdown` and `exit` follow it in the same write: once `run`
    returns, every thread it started has ended, the check it scheduled was never sent, and none can be, so the door
    starts no engine after it closes. The debounce is set past the test's every wait, so the check is still due when
    `shutdown` is read on every schedule; the clone still marked dirty once `run` returns shows it was scheduled."""
    monkeypatch.setattr(lsp, "DEBOUNCE_SECONDS", 10 * TIMEOUT)
    before = set(threading.enumerate())
    door = doors(repo)
    ident, shutdown = door.message("shutdown", None)
    door.send(did_open(repo, "README.md", (repo / "README.md").read_text(encoding="utf-8")), shutdown,
              door.notification("exit", {}))
    door.thread.join(TIMEOUT)
    assert not door.thread.is_alive(), "run did not return after exit"
    assert door.answer(ident).get("result", "error") is None, "shutdown failed"
    alive = sorted(thread.name for thread in set(threading.enumerate()) - before - {door.thread})
    assert not alive, f"threads the door started alive once run returned: {alive}"
    assert door.server.dirty == {door.clone}, f"no check was scheduled: the case proves nothing ({door.server.dirty})"
    assert door.gate.checks == 0, f"{door.gate.checks} checks sent by a door that was shutting down"


# -- terminal links: the terminal's directory --------------------------------------------------------------------------

def test_ac226_terminal_links_read_the_clone_of_the_cwd_file_uri_and_open_where_definition_does(repo, doors):
    """ADR-25.2.6: `cwd` is the terminal directory's `file:` URI, at the clone's root or below it; each link opens where
    `textDocument/definition` opens on a citation of its address, its offsets in UTF-16 code units of the line."""
    door = doors(repo)
    root = links_of(door, door.request(TERMINAL_LINKS, door.terminal(LINE)))
    below = links_of(door, door.request(TERMINAL_LINKS, door.terminal(LINE, (repo / "docs" / "dec").as_uri())))
    assert root == below, (root, below)
    dec_1 = door.result(door.request("textDocument/definition", door.at(*DEFINITIONS[2])))
    lex_3 = door.result(door.request("textDocument/definition", door.at(*DEFINITIONS[0])))
    assert [(link["start"], link["end"], link["location"]) for link in root] == [
        (LINE.index("DEC-1"), LINE.index("DEC-1") + 5, dec_1), (LINE.index("LEX-3"), LINE.index("LEX-3") + 5, lex_3)]
    assert [link["tooltip"].split(" · ")[0] for link in root] == ["DEC-1", "LEX-3"], root


@pytest.mark.skipif(os.name != "nt", reason="a drive letter exists on Windows only")
@pytest.mark.parametrize("spelling", ["vscode", "literal"])
def test_ac226_a_drive_letter_cwd_is_converted_as_a_document_uri_is(repo, doors, spelling):
    """AC-188's two spellings, `file:///c%3A/<path>` (VS Code) and `file:///C:/<path>`, name the terminal's
    directory."""
    door = doors(repo)
    drive, rest = repo.as_uri()[len("file:///"):].split(":", 1)
    cwd = f"file:///{drive.lower()}%3A{rest}" if spelling == "vscode" else f"file:///{drive.upper()}:{rest}"
    expected = links_of(door, door.request(TERMINAL_LINKS, door.terminal(LINE)))
    assert links_of(door, door.request(TERMINAL_LINKS, door.terminal(LINE, cwd))) == expected


def _plain_repository(world, repo: Path) -> str:
    return world.repo("plain").as_uri()


def _no_repository(world, repo: Path) -> str:
    loose = world.root / "loose"
    loose.mkdir()
    return loose.as_uri()


def _unserved_clone(world, repo: Path) -> str:
    return brief_repo(world, name="unserved").as_uri()


def _another_scheme(world, repo: Path) -> str:
    return "vscode-remote://ssh-remote+host" + repo.as_uri()[len("file://"):]


def _relative(world, repo: Path) -> str:
    return "file:docs"


@pytest.mark.parametrize("cwd", [_plain_repository, _no_repository, _unserved_clone, _another_scheme, _relative],
                         ids=["git-repository-without-tessera", "no-repository", "tessera-clone-outside-the-window",
                              "another-scheme", "relative-path"])
def test_ac226_terminal_links_outside_a_served_clone_are_silent_and_contact_no_engine(world, repo, doors, cwd):
    door = doors(repo)
    assert links_of(door, door.request(TERMINAL_LINKS, door.terminal(LINE, cwd(world, repo)))) == []
    assert door.gate.log == [], "the served clone's engine was called"
    assert list(door.server.clients) == [door.clone], f"a client was made for {list(door.server.clients)}"
    shown = [message for _, message, _ in door.output.messages if message.get("method") == "window/showMessage"]
    assert shown == [], shown


# -- AC-230: the preview lane ------------------------------------------------------------------------------------------

A, B, C = "README.md", "docs/lexicon.md", "docs/dec/DEC-1.md"
"""AC-230's documents A, B and C of the fixture clone: three preview requests whose engine calls a test tells apart."""
B_OPENED, B_EDITED = "# Lexicon\n\nSee LEX-3.\n", "# Lexicon\n\nSee DEC-1.\n"
"""Document B's buffer as opened and once changed: short, so a change is one write the server reads in one burst."""


def document(repo: Path, rel: str) -> dict:
    """A request's params naming a document only (`tessr/previewSpans`, semantic tokens)."""
    return {"textDocument": {"uri": (repo / rel).as_uri()}}


def spanned(rel: str) -> tuple:
    """The key of a preview request's engine call: `/v1/citations` of the document, with its definitions."""
    return "/v1/citations", rel, True


def spans_of(door: Door, ident: int, empty: bool = False) -> dict:
    """A preview request's spans: a version and ranges, some unless `empty` may be."""
    found = door.result(ident)
    assert found is not None and set(found) == {"version", "ranges"} and (empty or found["ranges"]), found
    return found


def did_open(repo: Path, rel: str, content: str, version: int = 1) -> dict:
    return Door.notification("textDocument/didOpen", {"textDocument": {
        "uri": (repo / rel).as_uri(), "languageId": "markdown", "version": version, "text": content}})


def did_change(repo: Path, rel: str, content: str, version: int) -> dict:
    return Door.notification("textDocument/didChange", {
        "textDocument": {"uri": (repo / rel).as_uri(), "version": version}, "contentChanges": [{"text": content}]})


def did_close(repo: Path, rel: str) -> dict:
    return Door.notification("textDocument/didClose", {"textDocument": {"uri": (repo / rel).as_uri()}})


def preview_own_lane(door: Door) -> dict[str, int]:
    """With a preview request held, a hover, a definition, semantic tokens and a terminal line sent after it are
    answered before it is released."""
    preview, held = door.held(spanned(C), PREVIEW_SPANS, document(door.repo, C))
    asked = {"hover": door.request("textDocument/hover", door.at(*HOVER)),
             "definition": door.request("textDocument/definition", door.at(*DEFINITIONS[2])),
             "tokens": door.request("textDocument/semanticTokens/full", document(door.repo, A)),
             "terminal": door.request(TERMINAL_LINKS, door.terminal(LINE))}
    for ident in asked.values():
        door.answer(ident)
    assert not door.answered(preview), "the preview request was answered while its engine call was held"
    assert door.gate.held_now() == [spanned(C)], door.gate.held_now()
    held.release()
    spans_of(door, preview)
    return {**asked, "preview": preview}


def preview_last(door: Door) -> dict[str, int]:
    """An editor request held, a terminal line queued behind it, a preview request sent after both: the preview makes
    no engine call until the editor request is released and the terminal line's call has returned, then makes it with
    no further message written, and answers its spans."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    terminal = door.request(TERMINAL_LINKS, door.terminal(LINE))
    preview = door.request(PREVIEW_SPANS, document(door.repo, A))
    door.witness()
    assert door.gate.starts() == [located(*HOVER)], f"a call started while an editor request ran: {door.gate.log}"
    writes = door.writes
    held.release()
    spans_of(door, preview)
    assert door.writes == writes, "a message was written before the preview request was answered"
    assert door.gate.starts() == [located(*HOVER), linked(LINE), spanned(A)], door.gate.log
    log = door.gate.log
    assert log.index(("start", spanned(A))) > log.index(("return", linked(LINE))), log
    door.result(first)
    links_of(door, terminal)
    return {"first": first, "terminal": terminal, "preview": preview}


def preview_behind_running_terminal(door: Door) -> dict[str, int]:
    """A terminal line held while it runs, an editor request held beside it, a preview request sent after both: the
    editor request, once released and idle, leaves the preview waiting while the terminal line runs; the preview makes
    its engine call only once the terminal line's has returned. The editor lane, once idle, is the one that would
    start the preview if the preview ignored a running terminal line."""
    terminal, held_line = door.held(linked(LINES[0]), TERMINAL_LINKS, door.terminal(LINES[0]))
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    preview = door.request(PREVIEW_SPANS, document(door.repo, A))
    door.witness()
    held.release()
    door.result(first)
    assert not door.answered(preview), "the preview was answered while the terminal line's call was held"
    held_line.release()
    links_of(door, terminal)
    spans_of(door, preview)
    log = door.gate.log
    assert door.gate.starts() == [linked(LINES[0]), located(*HOVER), spanned(A)], log
    assert log.index(("start", spanned(A))) > log.index(("return", linked(LINES[0]))), log
    return {"terminal": terminal, "first": first, "preview": preview}


def preview_newest(door: Door) -> dict[str, int]:
    """With a preview request held, two of document A, then one of document B, sent with no cancellation: the first
    of A ServerCancelled with no engine call, the second of A and the one of B their spans."""
    first, held = door.held(spanned(C), PREVIEW_SPANS, document(door.repo, C))
    replaced = door.request(PREVIEW_SPANS, document(door.repo, A))
    newest = door.request(PREVIEW_SPANS, document(door.repo, A))
    other = door.request(PREVIEW_SPANS, document(door.repo, B))
    assert door.error(replaced) == SERVER_CANCELLED
    held.release()
    for ident in (first, newest, other):
        spans_of(door, ident)
    assert door.gate.starts() == [spanned(C), spanned(A), spanned(B)], door.gate.log
    return {"first": first, "replaced": replaced, "newest": newest, "other": other}


def _buffer_changed(door: Door, before: list[dict], change: dict, cancels: bool) -> dict[str, int]:
    """`before` sent, a preview request of A queued behind a held editor request, then `change` in one write the
    server reads in one burst: when `cancels`, the preview is answered ServerCancelled with no engine call, while the
    editor request is still held, in a write that carries that answer alone, the reader's write that ends the burst;
    else, the witness read with it unanswered, its spans once released."""
    for notification in before:
        door.send(notification)
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    preview = door.request(PREVIEW_SPANS, document(door.repo, A))
    door.send_whole(change)
    if cancels:
        assert door.error(preview) == SERVER_CANCELLED
        index = door.response(preview)[0]
        carried = [message.get("id") for written, message, _ in door.output.messages if written == index]
        assert carried == [preview], f"that write carried {carried}"
        assert door.gate.held_now() == [located(*HOVER)], door.gate.held_now()
    else:
        door.witness()
        assert not door.answered(preview), door.response(preview)
    held.release()
    door.result(first)
    if not cancels:
        spans_of(door, preview)
    assert door.gate.starts() == [located(*HOVER)] + ([] if cancels else [spanned(A)]), door.gate.log
    return {"first": first, "preview": preview}


def changed_b(door: Door) -> dict[str, int]:
    """A `didChange` of B, of the same clone: the waiting preview of A is answered ServerCancelled."""
    return _buffer_changed(door, [did_open(door.repo, B, B_OPENED)], did_change(door.repo, B, B_EDITED, 2), True)


def opened_b(door: Door) -> dict[str, int]:
    """A `didOpen` of B: the same."""
    return _buffer_changed(door, [], did_open(door.repo, B, B_EDITED), True)


def closed_b(door: Door) -> dict[str, int]:
    """A `didClose` of B: the same."""
    return _buffer_changed(door, [did_open(door.repo, B, B_EDITED)], did_close(door.repo, B), True)


def changed_elsewhere(door: Door) -> dict[str, int]:
    """A `didChange` of a document of another served clone: the waiting preview of A is answered its spans."""
    other = door.folders[1]
    return _buffer_changed(door, [did_open(other, B, B_OPENED)], did_change(other, B, B_EDITED, 2), False)


def preview_cancelled(door: Door) -> dict[str, int]:
    """A waiting preview request cancelled: RequestCancelled, no engine call. A held one whose cancellation is read
    (an editor call held beside it, for the witness), once released: RequestCancelled after exactly one engine call."""
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    waiting = door.request(PREVIEW_SPANS, document(door.repo, A))
    door.send(door.cancel(waiting))
    assert door.error(waiting) == REQUEST_CANCELLED
    held.release()
    door.result(first)
    running, held = door.held(spanned(B), PREVIEW_SPANS, document(door.repo, B))
    pinned, pin = door.held(located(*DEFINITIONS[2]), "textDocument/definition", door.at(*DEFINITIONS[2]))
    door.send(door.cancel(running))
    door.witness()
    assert not door.answered(running), "a running preview request was answered before its engine call returned"
    held.release()
    assert door.error(running) == REQUEST_CANCELLED
    pin.release()
    door.result(pinned)
    assert [entry for entry in door.gate.log if entry[1] == spanned(B)] == [("start", spanned(B)),
                                                                            ("return", spanned(B))], door.gate.log
    assert spanned(A) not in door.gate.starts(), door.gate.log
    return {"first": first, "waiting": waiting, "running": running, "pinned": pinned}


def preview_shutdown_last(door: Door) -> dict[str, int]:
    """`shutdown` sent while a preview request and an editor request are held, a terminal line and a second preview
    request queued: a preview request after it is refused by the reader; `shutdown` is answered after every request
    read before it, and `exit` returns only once all are written."""
    preview, held_preview = door.held(spanned(C), PREVIEW_SPANS, document(door.repo, C))
    first, held = door.held(located(*HOVER), "textDocument/hover", door.at(*HOVER))
    terminal = door.request(TERMINAL_LINKS, door.terminal(LINE))
    queued = door.request(PREVIEW_SPANS, document(door.repo, A))
    shutdown = door.request("shutdown", None)
    late = door.request(PREVIEW_SPANS, document(door.repo, B))
    assert door.error(late) == INVALID_REQUEST, "a request after shutdown is refused by the reader"
    assert not any(door.answered(ident) for ident in (preview, first, terminal, queued, shutdown)), \
        door.output.responses()
    door.send(door.notification("exit", {}))
    held.release()
    door.result(first)
    links_of(door, terminal)
    assert door.thread.is_alive() and not door.answered(shutdown), "shutdown answered while a preview was held"
    held_preview.release()
    door.thread.join(TIMEOUT)
    assert not door.thread.is_alive(), "run did not return once every request was written"
    order = [message["id"] for _, message, _ in door.output.responses()]
    assert order[-6] == late and set(order[-5:-3]) == {first, terminal} and order[-3:] == [preview, queued, shutdown], \
        order
    assert door.answer(shutdown) == {"jsonrpc": "2.0", "id": shutdown, "result": None}
    spans_of(door, preview)
    spans_of(door, queued)
    return {"preview": preview, "first": first, "terminal": terminal, "queued": queued, "shutdown": shutdown}


@pytest.fixture
def other(world) -> Path:
    """A second served clone of the window, for a buffer change of another clone."""
    return brief_repo(world, name="other")


def test_ac230_its_own_lane_gestures_answer_while_a_preview_request_is_held(repo, doors):
    door = doors(repo)
    asked = preview_own_lane(door)
    one_at_a_time = alone(repo, doors, [("textDocument/hover", at(repo, *HOVER)),
                                        ("textDocument/definition", at(repo, *DEFINITIONS[2])),
                                        ("textDocument/semanticTokens/full", document(repo, A)),
                                        (TERMINAL_LINKS, {"text": LINE, "cwd": repo.as_uri()}),
                                        (PREVIEW_SPANS, document(repo, C))])
    transcript = door.transcript()
    assert [transcript[asked[name]] for name in ("hover", "definition", "tokens", "terminal", "preview")] == \
        one_at_a_time
    replayed(doors, preview_own_lane, door, asked)


def test_ac230_last_a_preview_request_starts_only_once_the_editor_and_terminal_lanes_are_idle(repo, doors):
    door = doors(repo)
    asked = preview_last(door)
    assert door.transcript()[asked["preview"]] == alone(repo, doors, [(PREVIEW_SPANS, document(repo, A))])[0]
    replayed(doors, preview_last, door, asked)


def test_ac230_last_a_preview_request_never_starts_while_a_terminal_request_runs(repo, doors):
    door = doors(repo)
    asked = preview_behind_running_terminal(door)
    assert door.transcript()[asked["preview"]] == alone(repo, doors, [(PREVIEW_SPANS, document(repo, A))])[0]
    replayed(doors, preview_behind_running_terminal, door, asked)


def test_ac230_the_newest_preview_request_per_document(repo, doors):
    door = doors(repo)
    asked = preview_newest(door)
    transcript = door.transcript()
    assert [transcript[asked[name]] for name in ("first", "newest", "other")] == alone(repo, doors, [
        (PREVIEW_SPANS, document(repo, rel)) for rel in (C, A, B)])
    replayed(doors, preview_newest, door, asked)


@pytest.mark.parametrize("scenario", [changed_b, opened_b, closed_b], ids=["didChange", "didOpen", "didClose"])
def test_ac230_a_buffer_change_of_its_clone_answers_a_waiting_preview_request_server_cancelled(repo, doors, scenario):
    door = doors(repo)
    replayed(doors, scenario, door, scenario(door))


def test_ac230_a_buffer_change_of_another_served_clone_leaves_a_waiting_preview_request_its_spans(repo, other, doors):
    door = doors(repo, others=(other,))
    asked = changed_elsewhere(door)
    assert door.transcript()[asked["preview"]] == alone(repo, doors, [(PREVIEW_SPANS, document(repo, A))])[0]
    replayed(doors, changed_elsewhere, door, asked)


def test_ac230_cancelled_waiting_or_running(repo, doors):
    door = doors(repo)
    replayed(doors, preview_cancelled, door, preview_cancelled(door))


def test_ac230_shutdown_is_answered_after_every_preview_request_read_before_it(repo, doors):
    door = doors(repo)
    asked = preview_shutdown_last(door)
    assert door.close() == 0
    replayed(doors, preview_shutdown_last, door, asked)


# -- AC-230: the answer ------------------------------------------------------------------------------------------------

FACE = "\U0001F600"
"""An astral character: one UTF-32 code unit, two UTF-16 code units."""
FLAGS = {"declaration": "declaration", "retired": "deprecated", "refused": "refused"}
"""A preview range's flag, by the legend's modifier its semantic token carries."""
FACED = CITES_TEXT.replace("Opens DEC-1", f"Opens {FACE} DEC-1")
"""`docs/cites.md` with an astral character before a citation on its line."""


def utf16(line: str, column: int) -> int:
    """A UTF-32 column of `line` in UTF-16 code units."""
    return len(line[:column].encode("utf-16-le")) // 2


def answer_case(door: Door, rel: str, content: str, version: int | None, asked: dict[str, int]) -> list[dict]:
    """The document's semantic tokens, its preview spans and the definition at each span's start, asked one after the
    other: the spans are `version` and the tokens' ranges, in their order, in UTF-16 code units of `content`'s lines,
    each flagged where its token's modifiers say, and carrying the definition exactly where the definition answers
    one, byte-identical."""
    legend = door.capabilities["semanticTokensProvider"]["legend"]["tokenModifiers"]
    case = f"{rel} {version}"
    asked[f"tokens {case}"] = door.request("textDocument/semanticTokens/full", document(door.repo, rel))
    asked[f"spans {case}"] = door.request(PREVIEW_SPANS, document(door.repo, rel))
    data = door.result(asked[f"tokens {case}"])["data"]
    found = spans_of(door, asked[f"spans {case}"], empty=True)
    assert found["version"] == version, found["version"]
    lines = content.split("\n")
    line = start = 0
    expected = []
    for index in range(0, len(data), 5):
        delta_line, delta_start, length, _, modifiers = data[index:index + 5]
        line, start = line + delta_line, (start + delta_start if delta_line == 0 else delta_start)
        span = {"line": line, "start": utf16(lines[line], start), "end": utf16(lines[line], start + length),
                **{flag: True for flag, modifier in FLAGS.items() if modifiers & (1 << legend.index(modifier))}}
        asked[f"definition {case} {line}:{start}"] = ident = door.request(
            "textDocument/definition", {**document(door.repo, rel), "position": {"line": line, "character": start}})
        definition = door.result(ident)
        if definition is not None:
            span["definition"] = definition
        expected.append(span)
    assert len(found["ranges"]) == len(expected), (found["ranges"], expected)
    for got, wanted in zip(found["ranges"], expected):
        assert canonical_json(got) == canonical_json(wanted), (case, got, wanted)
    return expected


def preview_answer(door: Door) -> dict[str, int]:
    """On every markdown file of AC-223's fixture with no buffer open, then on `docs/cites.md` opened with an astral
    character before a citation, changed, and closed."""
    assert door.capabilities["positionEncoding"] == "utf-32", door.capabilities
    asked: dict[str, int] = {}
    files = sorted(path.relative_to(door.repo).as_posix() for path in door.repo.rglob("*.md")
                   if ".git" not in path.parts)
    assert CITES in files, files
    seen: list[dict] = []
    for rel in files:
        seen += answer_case(door, rel, (door.repo / rel).read_bytes().decode("utf-8"), None, asked)
    for carried in (*FLAGS, "definition"):
        assert any(carried in span for span in seen), f"no span carries {carried}: the case proves nothing of it"
    door.send(did_open(door.repo, CITES, FACED, 4))
    faced = answer_case(door, CITES, FACED, 4, asked)
    shifted = [span for span in faced if span["line"] == 2]
    assert shifted and all("definition" in span for span in shifted), "the astral character stands before no opening"
    assert shifted[0]["start"] == len("Opens ") + 3, shifted
    edited = FACED.replace("Padded DEC-007.", f"Padded {FACE} DEC-007.")
    door.send(did_change(door.repo, CITES, edited, 7))
    answer_case(door, CITES, edited, 7, asked)
    door.send(did_close(door.repo, CITES))
    answer_case(door, CITES, CITES_TEXT, None, asked)
    return asked


def test_ac230_the_answer_is_the_semantic_tokens_ranges_in_utf_16_with_each_opening_citations_definition(world, doors):
    repo = refused_repo(world)
    door = doors(repo, encodings=["utf-32"])
    preview_answer(door)
    door.close()
    replayed = doors(repo, encodings=["utf-32"])
    preview_answer(replayed)
    replayed.close()
    assert door.transcript() == replayed.transcript(), "the case replayed answered other bytes"


def test_ac230_a_document_outside_every_served_clone_answers_null_and_contacts_no_engine(world, repo, doors):
    door = doors(repo)
    unserved = brief_repo(world, name="unserved")
    loose = world.root / "loose"
    loose.mkdir()
    write_lf(loose / "notes.md", "See LEX-3.\n")
    for uri in ((unserved / A).as_uri(), (loose / "notes.md").as_uri(), "untitled:Untitled-1"):
        assert door.result(door.request(PREVIEW_SPANS, {"textDocument": {"uri": uri}})) is None, uri
    assert door.gate.log == [], "the served clone's engine was called"
    assert list(door.server.clients) == [door.clone], f"a client was made for {list(door.server.clients)}"


# -- AC-444: a completion and its resolve on the editor lane --------------------------------------------------------

WORDS_OPENED = "# Notes\n\nPlain notes.\nThe l\n"


def word_requests(door: Door) -> dict[str, int]:
    """With a terminal request held, a completion at the end of `The l` and the resolve of its first item, sent after
    it, are answered before it is released, one engine request each."""
    from support.words import NOTES

    door.send(door.notification("textDocument/didOpen", {"textDocument": {
        "uri": (door.repo / NOTES).as_uri(), "languageId": "markdown", "version": 1, "text": WORDS_OPENED}}))
    terminal, held = door.held(linked(LINE), TERMINAL_LINKS, door.terminal(LINE))
    completion = door.request("textDocument/completion", door.at(NOTES, 3, 5))
    first = door.result(completion)["items"][0]
    resolve = door.request("completionItem/resolve", first)
    door.answer(resolve)
    assert not door.answered(terminal), "the terminal request was answered while its engine call was held"
    held.release()
    door.result(terminal)
    calls = [key for key in door.gate.starts() if key[0] == "/v1/complete"]
    assert calls == [("/v1/complete", NOTES, 4, 5), ("/v1/complete", NOTES, "card", first["label"])], calls
    return {"completion": completion, "resolve": resolve, "terminal": terminal}


def test_ac444_a_completion_and_a_resolve_answer_on_the_editor_lane_one_engine_request_each(world, doors):
    """AC-444: one engine request each; answered while a terminal request is held, each byte-identical to its answer
    in a session that sends one request at a time."""
    from support.words import NOTES, words_fixture

    repo = words_fixture(world)
    door = doors(repo)
    asked = word_requests(door)
    transcript = door.transcript()
    opened = {"textDocument": {"uri": (repo / NOTES).as_uri(), "languageId": "markdown", "version": 1,
                               "text": WORDS_OPENED}}
    first = json.loads(transcript[asked["completion"]])["result"]["items"][0]
    one_at_a_time = alone(repo, doors, [("notify", ("textDocument/didOpen", opened)),
                                        ("textDocument/completion", at(repo, NOTES, 3, 5)),
                                        ("completionItem/resolve", first)])
    assert [transcript[asked["completion"]], transcript[asked["resolve"]]] == one_at_a_time
