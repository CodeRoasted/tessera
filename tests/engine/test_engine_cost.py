"""An answer tells what it cost, the cost told is the true one, and telling it costs nothing (AC-608); the
engine's state then says that nothing proved the answer (AC-602).

The engine runs in this process, so a test can delay it at a chosen point and count what it reads. It keeps no state
(`KEEPS_NOTHING`): every question builds afresh and waits for no refresh, whatever a later build can keep.

The engine's time holds all the work it does for a request, its admission included, from the moment it has the
request's head to the first byte of the answer, and none of its waits for the client: neither for the body, nor for the
next request on a connection kept open.

No test bounds how long anything takes. A cost told is held between two times that the test measures on the same
machine: a delay the engine went through, which it cannot be under, and what the client waited, the time it kept the
engine waiting left out, which it cannot pass. Both hold at any load, but where the client holds a body back: the
engine may still be at work when the hold begins, so half the hold is allowed for that work, and a cost that counts the
wait counts all of it."""

from __future__ import annotations

import http.client
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

import tessr
from support import kbimport
from support.brief import brief_repo
from support.cost import KEEPS_NOTHING, cost, one_line
from support.kb import Exporter, public
from support.mcp import CLIENT, declare_mcp
from support.serving import answering, asked_of, credential, run_engine, serve_in_thread, stop_engine, stop_served
from support.world import WAIT_SECONDS, joined
from tessr import API_VERSION, product_version
from tessr.engine.engine import Engine, Progress
from tessr.engine.kbservice import KnowledgeService
from tessr.foundation.gitio import SCRATCH_PREFIX
from tessr.foundation.wire import (BUILD_HEADER, CLIENT_HEADER, DOOR_HEADER, HINT_DOOR, MCP_DOOR, build_digest,
                                   canonical_json)

DELAY_SECONDS = 0.3
HOLD_SECONDS = 2 * DELAY_SECONDS
"""How long a client that keeps the engine waiting does so."""
TOLD_TO_MS = 0.1
"""How far a cost may be from the true one by its rounding alone."""
FIND = ("/v1/find", {"words": ["engine"], "tree": "worktree"})
BRIEF = ("/v1/brief", {"term": "DEC-1", "tree": "worktree"})
HINT = ("/v1/hint", {"text": "what does DEC-1 say?", "tree": "worktree"})
QUESTIONS = {
    "find": (*FIND, None), "brief": (*BRIEF, None), "hint": (*HINT, None), "hint by the hook": (*HINT, HINT_DOOR),
    "find by MCP": (*FIND, MCP_DOOR), "brief by MCP": (*BRIEF, MCP_DOOR), "hint by MCP": (*HINT, MCP_DOOR)}
"""The three reads, each through every door that asks it: its path, its body and its door, none for a command."""
READS = {"find": FIND, "brief": BRIEF, "hint": HINT}
OTHER_READS = (("GET", "/v1/status", {}), ("POST", "/v1/resolve", {"address": "DEC-1", "tree": "worktree"}),
               ("POST", "/v1/check", {"tree": "worktree"}))
"""Reads that no kept state answers: they are no question."""
MINT = {"registry": "dec", "title": "A cost told", "plan": False}
"""A mint, which writes; with `plan` true, a read."""


PACKAGE = os.path.dirname(os.path.abspath(tessr.__file__))


def _what(event: str, args: tuple[Any, ...]) -> str | None:
    """What an event names: a process's command line, or a path, a scratch folder's random end left out so that two runs
    name it alike. None for a descriptor opened as a file, and for a path of the installed package, whose files every
    request's admission looks at before the request is served (ADR-3.3.15)."""
    if event == "subprocess.Popen":
        named = args[1] if isinstance(args[1], str) else " ".join(map(os.fsdecode, args[1]))
    elif isinstance(args[0], (str, bytes, os.PathLike)):
        named = os.fsdecode(args[0])
        if os.path.abspath(named).startswith(PACKAGE):
            return None
    else:
        return None
    return re.sub(rf"({re.escape(SCRATCH_PREFIX)})\w+", r"\1", named)


class _Watcher:
    """This process's one audit hook, which cannot be removed: it counts the processes started, the files opened and
    the folders listed while `counted` is set, those of the package aside, and calls `met`, once, when a process is about to start."""

    def __init__(self) -> None:
        self.counted: Counter[tuple[str, str]] | None = None
        self.met: Callable[[], None] | None = None

    def hook(self, event: str, args: tuple[Any, ...]) -> None:
        if event not in ("subprocess.Popen", "open", "os.listdir", "os.scandir"):
            return
        if self.counted is not None and (what := _what(event, args)) is not None:
            self.counted[(event, what)] += 1
        if event == "subprocess.Popen" and self.met is not None:
            met, self.met = self.met, None
            met()


_WATCHER = _Watcher()
sys.addaudithook(_WATCHER.hook)


@contextmanager
def at_the_first_process(act: Callable[[], None]) -> Iterator[None]:
    """`act` called on the engine's thread that starts its next process, before it starts: a point inside the build of
    an answer, which every fresh build passes since it asks git what the clone holds."""
    _WATCHER.met = act
    try:
        yield
        assert _WATCHER.met is None, "the engine started no process, so nothing was delayed"
    finally:
        _WATCHER.met = None


@contextmanager
def counting() -> Iterator[Counter[tuple[str, str]]]:
    counted: Counter[tuple[str, str]] = Counter()
    _WATCHER.counted = counted
    try:
        yield counted
    finally:
        _WATCHER.counted = None


class Answer:
    """One answer: its status, its bytes, its `Server-Timing`, and the milliseconds from just before its request was
    sent until its head was read, those the client held the body back left out but for the half that `HOLD_SECONDS`
    allows the engine's work: they hold the engine's own whole."""

    def __init__(self, status: int, raw: bytes, timing: str | None, waited: float):
        self.status, self.raw, self.timing, self.waited = status, raw, timing, waited


class Connection:
    """One connection to the engine `served`, kept open between requests."""

    def __init__(self, engine: Any):
        self.engine = engine
        self.http = http.client.HTTPConnection("127.0.0.1", engine.port, timeout=WAIT_SECONDS)

    def ask(self, method: str, path: str, body: dict[str, Any], door: str | None = None, hold: float = 0.0,
            two_steps: bool = False, until: threading.Event | None = None,
            replaced: dict[str, str] | None = None) -> Answer:
        """`method` `path` asked with `body`, whose bytes are sent `hold` seconds after the request's head, or, in
        `two_steps`, after the go-ahead that the client of every door waits for (ADR-3.3.1); given `until`, once it is
        set. `replaced` names the headers sent with another value than a client's."""
        sent = json.dumps(asked_of(self.engine, method, path, body)).encode("utf-8")
        headers = {**credential(self.engine.key, self.engine.clone, method, path), "X-Tessera-API": str(API_VERSION),
                   BUILD_HEADER: build_digest(), "Content-Type": "application/json", "Content-Length": str(len(sent)),
                   **({DOOR_HEADER: door} if door else {}), **({CLIENT_HEADER: CLIENT} if door == MCP_DOOR else {}),
                   **({"Expect": "100-continue"} if two_steps else {})}
        headers |= replaced or {}
        self.http.putrequest(method, path, skip_host="Host" in headers)
        for name, value in headers.items():
            self.http.putheader(name, value)
        start = time.perf_counter()
        self.http.endheaders()
        if two_steps:
            self._go_ahead()
        assert until is None or until.wait(WAIT_SECONDS), "the engine never reached the point the body waits for"
        held = 0.0
        if hold:
            holding = time.perf_counter()
            time.sleep(hold)
            held = time.perf_counter() - holding
        self.http.send(sent)
        response = self.http.getresponse()
        waited = (time.perf_counter() - start - held / 2) * 1000
        return Answer(response.status, response.read(), response.getheader("Server-Timing"), waited)

    def _go_ahead(self) -> None:
        """The engine's `100 Continue` read whole, and nothing after it."""
        head = b""
        while not head.endswith(b"\r\n\r\n"):
            byte = self.http.sock.recv(1)
            assert byte, f"the engine closed the connection instead of its go-ahead: {head!r}"
            head += byte
        assert head.split(b" ", 2)[1] == b"100", head

    def close(self) -> None:
        self.http.close()


class Served:
    """The engine of a clone, served in this process, asked over a new connection each time."""

    def __init__(self, repo: Path, engine: Any):
        self.repo, self.engine = repo, engine

    def ask(self, method: str, path: str, body: dict[str, Any], door: str | None = None) -> Answer:
        connection = Connection(self.engine)
        try:
            return connection.ask(method, path, body, door)
        finally:
            connection.close()

    def question(self, name: str) -> Answer:
        path, body, door = QUESTIONS[name]
        answer = self.ask("POST", path, body, door)
        assert answer.status == 200, (name, answer.status, answer.raw)
        return answer

    def state(self) -> dict[str, Any]:
        answer = self.ask("GET", "/v1/engine", {})
        assert answer.status == 200, answer.raw
        return json.loads(answer.raw)


@pytest.fixture
def served(world, monkeypatch) -> Iterator[Served]:
    """The engine of a clone that declares the MCP door, keeping no state, no question asked of it yet."""
    repo = brief_repo(world)
    declare_mcp(world, repo)
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    for name, value in KEEPS_NOTHING.items():
        monkeypatch.setenv(name, value)
    serving = serve_in_thread(world, monkeypatch, repo)
    yield Served(repo, serving.engine)
    stop_served(repo, serving.thread)


# -- the cost told --------------------------------------------------------------------------------------------------

def test_each_answer_of_the_three_reads_tells_its_cost_through_every_door(served):
    # refs: AC-608
    """The engine's time is within what the client waited, and an engine that keeps nothing waited for no refresh."""
    for name in QUESTIONS:
        answer = served.question(name)
        told = cost(answer.timing)
        assert 0 < told.engine <= answer.waited + TOLD_TO_MS, (name, answer.timing, answer.waited)
        assert (told.refresh, told.refreshes) == (0, 0), (name, answer.timing)


def test_a_refused_question_tells_its_cost_too(served):
    # refs: AC-608
    """A refusal is an answer: the caller waited for it as long."""
    answer = served.ask("POST", "/v1/brief", {"term": "DEC-99", "tree": "worktree"})
    assert answer.status == 422, (answer.status, answer.raw)
    assert 0 < cost(answer.timing).engine <= answer.waited + TOLD_TO_MS, (answer.timing, answer.waited)


@pytest.mark.parametrize("method,path,body", [
    *OTHER_READS, ("POST", "/v1/brief", {**BRIEF[1], "tree": "default"}), ("POST", "/v1/mint", {**MINT, "plan": True})],
    ids=["status", "resolve", "check", "a brief of a commit", "a mint's plan"])
def test_a_read_that_is_no_question_tells_the_engines_time_and_no_refresh(served, method, path, body):
    # refs: AC-608
    answer = served.ask(method, path, body)
    assert answer.status == 200, (answer.status, answer.raw)
    assert answer.timing is not None and re.fullmatch(r"engine;dur=\d+\.\d+", answer.timing), answer.timing


@pytest.mark.parametrize("path,body,status", [
    ("/v1/mint", MINT, 200), ("/v1/mint", {**MINT, "registry": "absent"}, 422), ("/v1/converge", {"plan": False}, 200)],
    ids=["a mint", "a mint refused", "a convergence"])
def test_the_answer_of_a_command_that_writes_tells_no_cost(served, path, body, status):
    # refs: AC-608
    answer = served.ask("POST", path, body)
    assert answer.status == status, (answer.status, answer.raw)
    assert answer.timing is None, answer.timing


@contextmanager
def refusing(engine: Any, cause: str | None) -> Iterator[None]:
    """`engine` made to refuse each request at the last step of its admission, for the cause named; as before at the
    end, the stop that a changed package asks for left out, so the engine is stopped as any other is. The engine asks
    for it once it has answered, so it is waited for."""
    current = engine.on_disk.current
    asked = threading.Event()

    def stopping() -> str:
        engine.stopping = True
        return current()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(engine, "stopping", engine.stopping)
        if cause == "package changed":
            patch.setattr(engine, "stop_outdated", lambda *_: asked.set())
            patch.setattr(engine.on_disk, "current", lambda: "0" * 64)
        elif cause == "stopping":
            patch.setattr(engine.on_disk, "current", stopping)
        yield
        assert cause != "package changed" or asked.wait(WAIT_SECONDS), "the changed package asked for no stop"


def test_the_answer_of_a_path_the_engine_does_not_serve_tells_no_cost(served):
    # refs: AC-608
    answer = served.ask("POST", "/v1/absent", {})
    assert answer.status >= 400 and answer.timing is None, (answer.status, answer.raw, answer.timing)


@pytest.mark.parametrize("replaced,cause,status", [
    ({"Host": "elsewhere:1"}, None, 403), ({"Authorization": "none"}, None, 403), ({BUILD_HEADER: "0" * 64}, None, 409),
    ({}, "package changed", 409), ({}, "stopping", 503)],
    ids=["another host", "no credential", "another build", "the package changed on disk", "the engine stopping"])
def test_a_question_refused_before_the_engine_serves_it_tells_no_cost(served, replaced, cause, status):
    # refs: AC-608
    """The same question on the same connection, served, then refused: the first tells its cost, the second none, not
    even the first one's."""
    connection = Connection(served.engine)
    try:
        path, body, _ = QUESTIONS["find"]
        cost(connection.ask("POST", path, body).timing)
        with refusing(served.engine, cause):
            refused = connection.ask("POST", path, body, replaced=replaced)
    finally:
        connection.close()
    assert refused.status == status and "error" in json.loads(refused.raw), (refused.status, refused.raw)
    assert refused.timing is None, refused.timing


@pytest.mark.parametrize("name", QUESTIONS)
def test_a_delay_inside_the_engine_shows_in_the_time_it_tells(served, name):
    # refs: AC-608
    """The engine is held `DELAY_SECONDS` where it starts its first process for the question: the time told holds the
    delay, the time of refreshes does not, and the client waited no less than the engine tells."""
    held: list[float] = []

    def delay() -> None:
        start = time.perf_counter()
        time.sleep(DELAY_SECONDS)
        held.append((time.perf_counter() - start) * 1000)

    with at_the_first_process(delay):
        answer = served.question(name)
    told = cost(answer.timing)
    assert held[0] - TOLD_TO_MS <= told.engine <= answer.waited + TOLD_TO_MS, (answer.timing, held, answer.waited)
    assert (told.refresh, told.refreshes) == (0, 0), answer.timing


def test_the_time_told_holds_the_writing_of_the_answer_as_bytes(served, monkeypatch):
    # refs: AC-608
    """The time runs to the first byte written, so it holds the answer's encoding: here the answer carries a value whose
    encoding takes `DELAY_SECONDS`."""
    class Slow(dict):
        def items(self):
            time.sleep(DELAY_SECONDS)
            return super().items()

    service = answering(served.engine)
    find = service.find
    monkeypatch.setattr(service, "find", lambda *args, **options: {
        **find(*args, **options), "slow": Slow(value=1)})
    answer = served.question("find")
    assert json.loads(answer.raw)["slow"] == {"value": 1}, "the slow value was not encoded"
    told = cost(answer.timing).engine
    assert DELAY_SECONDS * 1000 - TOLD_TO_MS <= told <= answer.waited + TOLD_TO_MS, (answer.timing, answer.waited)


@pytest.fixture
def slow_admission(served, monkeypatch) -> tuple[list[float], threading.Event]:
    """The engine held `DELAY_SECONDS` in each request's admission, where it looks at its package's files (ADR-3.3.15);
    the milliseconds of each hold, and an event set as the first begins."""
    held: list[float] = []
    entered = threading.Event()
    current = served.engine.on_disk.current

    def slow() -> str:
        start = time.perf_counter()
        entered.set()
        time.sleep(DELAY_SECONDS)
        found = current()
        held.append((time.perf_counter() - start) * 1000)
        return found

    monkeypatch.setattr(served.engine.on_disk, "current", slow)
    return held, entered


@pytest.mark.parametrize("two_steps", [True, False], ids=["body after the go-ahead", "body during the admission"])
def test_the_time_told_holds_the_admission_and_no_wait_for_the_client(served, slow_admission, two_steps):
    # refs: AC-608
    """Work done before the body is asked for is the engine's: the time told holds it. A client that then holds its
    body back for longer than the admission took is not told its own wait, and one whose body comes while the engine
    is at work made it wait for nothing."""
    held, entered = slow_admission
    connection = Connection(served.engine)
    try:
        path, body, _ = QUESTIONS["find"]
        answer = connection.ask("POST", path, body, hold=HOLD_SECONDS if two_steps else 0.0, two_steps=two_steps,
                                until=None if two_steps else entered)
    finally:
        connection.close()
    assert answer.status == 200 and len(held) == 1, (answer.status, answer.raw, held)
    told = cost(answer.timing).engine
    assert held[0] - TOLD_TO_MS <= told <= answer.waited + TOLD_TO_MS, (answer.timing, held, answer.waited)


def test_the_time_told_holds_no_wait_for_its_own_request(served):
    # refs: AC-608
    """A client that keeps its connection open, idles, then holds the body of its next request back is told neither
    wait: both are its own."""
    connection = Connection(served.engine)
    try:
        path, body, _ = QUESTIONS["find"]
        cost(connection.ask("POST", path, body).timing)
        time.sleep(HOLD_SECONDS)
        answer = connection.ask("POST", path, body, hold=HOLD_SECONDS)
    finally:
        connection.close()
    assert cost(answer.timing).engine <= answer.waited + TOLD_TO_MS, (answer.timing, answer.waited)


def test_two_questions_at_once_are_each_told_their_own_cost(served):
    # refs: AC-608
    """A question held inside the engine while another is asked and answered: the first is told its whole wait."""
    entered, release = threading.Event(), threading.Event()
    held: list[float] = []

    def hold() -> None:
        start = time.perf_counter()
        entered.set()
        release.wait(WAIT_SECONDS)
        held.append((time.perf_counter() - start) * 1000)

    slow: list[Answer] = []
    asking = threading.Thread(target=lambda: slow.append(served.question("find")))
    with at_the_first_process(hold):
        asking.start()
        try:
            assert entered.wait(WAIT_SECONDS), "the first question never reached the engine"
            time.sleep(DELAY_SECONDS)
            quick = served.question("find")
        finally:
            release.set()
            joined(asking, "the question held in the engine")
    assert cost(quick.timing).engine <= quick.waited + TOLD_TO_MS, (quick.timing, quick.waited)
    assert held[0] - TOLD_TO_MS <= cost(slow[0].timing).engine <= slow[0].waited + TOLD_TO_MS, (
        slow[0].timing, held, slow[0].waited)


# -- what telling it costs ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", READS)
def test_telling_the_cost_starts_no_process_opens_no_file_and_leaves_the_answer_and_the_log_alone(
        served, name, capsys):
    # refs: AC-608
    """The same question, answered over HTTP with its cost told, then dispatched in the engine with nothing told: the
    same processes, files and folders, counted, and the same answer. The log gains no line."""
    path, body = READS[name]
    for _ in range(2):
        served.question(name)  # what the first questions leave for the next ones is not the cost of telling
    capsys.readouterr()
    with counting() as told:
        answer = served.question(name)
    logged = capsys.readouterr().err
    cost(answer.timing)
    with counting() as untold:
        sent = asked_of(served.engine, "POST", path, dict(body))
        with served.engine.asked_by("POST", path, sent):
            payload = served.engine.dispatch("POST", path, sent, Progress("probe"), None, None)
    assert sum(untold.values()) > 0, "nothing was counted"
    assert told == untold, (told - untold, untold - told)
    assert answer.raw == canonical_json({**payload, "engine_version": product_version()})
    assert logged == "", "the engine wrote to its log, the standard error of the process that serves it"


def test_the_engines_state_is_told_from_memory(served):
    """`GET /v1/engine` with its proof and its parts starts no process, opens no file and lists no folder."""
    served.question("find")
    served.state()
    with counting() as counted:
        state = served.state()
    assert {"kept", "in_python"} <= set(state), sorted(state)
    assert not counted, counted


# -- what proved the answer -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", QUESTIONS)
def test_the_state_names_the_proof_of_the_last_question_and_none_before_the_first(served, name):
    """Null until one of the three reads is asked, whichever door asks it, any other read left out; then `none`, with
    its reason, since this engine keeps nothing."""
    for method, path, body in OTHER_READS:
        other = served.ask(method, path, body)
        assert other.status == 200, (path, other.raw)
    assert served.state().get("kept") == {"proof": None, "why": None}
    served.question(name)
    kept = served.state()["kept"]
    assert set(kept) == {"proof", "why"} and kept["proof"] == "none", kept
    one_line(kept["why"])


# -- a knowledge folder ---------------------------------------------------------------------------------------------

FOLDER_READS = {"find": ("/v1/find", {"words": ["engine"]}), "brief": ("/v1/brief", {"term": "ADR-1"}),
                "hint": ("/v1/hint", {"text": "what does ADR-1 say?"})}


@pytest.fixture
def folder_served(tmp_path, monkeypatch, capsys) -> Iterator[Served]:
    """The engine of a knowledge folder that holds one trusted file, served in this process, no question asked yet."""
    (tmp_path / "out").mkdir()
    run = Exporter(tmp_path / "out", monkeypatch, capsys).run(public("remove"), "public")
    assert run.code == 0, run.err
    folder = kbimport.folder(tmp_path / "kb", [run.file], kbimport.trust(trusted=(run.file.name,)))
    service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / "cache"), "HOME": str(tmp_path)})
    service.load()
    engine = Engine(service, "6b" * 32, (service.runtime.clone_id(), service.runtime.git_dir), idle_seconds=60.0)
    serving = run_engine(engine)
    yield Served(folder, engine)
    stop_engine(engine, serving)


@pytest.mark.parametrize("name", FOLDER_READS)
def test_the_three_reads_of_a_knowledge_folder_are_questions(folder_served, name):
    # refs: AC-608
    """A folder's engine that answered a `find`, a `brief` or a hint does not say that nothing was asked: its state
    names the proof and its reason, and the answer tells its refreshes, none, as a clone's does."""
    other = folder_served.ask("GET", "/v1/status", {})
    assert other.status == 200, other.raw
    assert folder_served.state()["kept"] == {"proof": None, "why": None}
    answer = folder_served.ask("POST", *FOLDER_READS[name])
    assert answer.status == 200, answer.raw
    kept = folder_served.state()["kept"]
    assert kept["proof"] == "none", kept
    one_line(kept["why"])
    told = cost(answer.timing)
    assert (told.refresh, told.refreshes) == (0, 0), answer.timing
