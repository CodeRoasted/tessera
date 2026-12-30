"""The client's waits are the engine's to name (AC-238): an
engine writes its answer bound to `engine.json` as `answer_seconds`, twice the sum of its mint retry budget and 15 s;
once connected, a client waits at most that bound for each operation of its socket, then fails `E-ENGINE-LOST` and sends nothing again; a replacement waits for the old engine's mint and is not counted
against the start deadline; `tessr system engine stop` reports a stop only once the engine lock is released. An engine that
keeps its lock is reported by the step that finds the lock's holder, never by the pid `engine.json` names (the step that
finds the lock's holder; no
refusal names a pid; AC-242).

Where the clock decides, each wait is bounded both ways against an instant the test records before the event it
bounds (a request's start, an answer's first byte), so a wait that is too short fails as surely as one that is too
long. The bounds are the contract's own seconds, made small only through what the contract offers: a fake engine whose
`engine.json` names a small `answer_seconds` (`support.scripted`). The engine's own bound is read, not waited for: the timeout the client gives its socket, and the bound the real engine writes. The 15 s a stop
waits for the lock is the contract's and is waited for once, after an answered stop; after the answer's loss and after
the bound, what is proven is the instant the wait starts from and what `found` says, so the client's own constant
`LOCK_WAIT_SECONDS` is made 2 s there. The cases run on separate pytest-xdist workers."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from http.client import HTTPConnection
from pathlib import Path
from typing import Any

import pytest

from support.scripted import BODY, CUT, SILENT, WHOLE, Paced, Scripted
from support.serving import bringing, credential, local_clone, serve_in_thread
from tessr import API_VERSION, product_version
from tessr.doors import cli
from tessr.doors import client as client_module
from tessr.doors.client import Client
from tessr.engine import engine as engine_module
from tessr.foundation.settings import RETRY_ENV
from tessr.engine.engine import Engine
from tessr.foundation.errors import TesseraError
from tessr.foundation.runtime import lock_holder_step
from tessr.foundation.wire import BUILD_HEADER, build_digest

SMALL_BOUND = 2
"""The `answer_seconds` a fake engine names, so a wait for it lasts 2 s of the wall clock."""
TICK = time.get_clock_info("monotonic").resolution
"""What a difference of two instants may lack: Windows' clock counts by 15.6 ms, so a wait of 2 s was read as 2.000 s,
and as less."""
MARGIN_SECONDS = 3.0
"""How far past its bound a wait may end: the client's own work after the bound. Well below the 15 s start deadline, so
a wait the start deadline ends instead of the bound fails."""
LOCK_SECONDS = 15
"""How long a stop waits for the engine lock after the shutdown's answer, its loss, or the bound."""
SHORT_LOCK_SECONDS = 2
"""The lock wait the client is given where the case proves where the wait starts, not how long it lasts."""
STALE_PID = os.getpid()
"""The pid the fake engine's `engine.json` names: a live process that is not an engine, the test's own, as a stale
file's pid the operating system has since given to another program; no refusal may name it (AC-242)."""
OTHER_BUILD_OF_A_FAKE = "0" * 64
"""The build a fake engine names when the client must find it of another build and replace it."""
MINT = ("POST", "/v1/mint", {"registry": "dec", "title": "Waited", "provisional": False})
STATUS = ("GET", "/v1/status", None)


def _names_the_lock_step_and_no_pid(error: dict[str, Any], repo: Path) -> None:
    """`error`'s `next` is the step that finds the holder of `repo`'s engine lock on this OS, the lock path written with
    `/`, and holds no number outside that path, so neither the stale pid nor any other (AC-242)."""
    lock = repo / ".git/tessera/engine.lock"
    hint = error.get("next", "")
    assert hint == lock_holder_step(lock), (
        f"{error.get('code')}'s next is not the step that finds the lock's holder: {hint!r}")
    assert "\\" not in hint, f"a path in next is written with \\: {hint!r}"
    numbers = re.findall(r"\d+", hint.replace(lock.as_posix(), ""))
    assert not numbers, f"{error.get('code')}'s next names {numbers} (the stale pid is {STALE_PID}): {hint!r}"


def _in_thread(call, seconds: float) -> tuple[Any, float]:
    """`call()` on a daemon thread, joined at most `seconds`: what it returned or raised, and the `time.monotonic()`
    instant it ended. A call still running then fails the test, so a client that waits with no bound fails rather than
    hangs; the fake's `stop` then ends its wait."""
    ended: list[tuple[Any, float]] = []

    def run() -> None:
        try:
            outcome = call()
        except Exception as exc:  # what the call raised is the outcome under test
            outcome = exc
        ended.append((outcome, time.monotonic()))

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout=seconds)
    assert ended, f"the client still waits {seconds:.0f} s after its request began"
    return ended[0]


# -- the answer bound: named by the engine, read by the client --------------------------------------

@pytest.mark.parametrize("budget, bound", [(None, 90), ("1", 32)], ids=("default-budget", "budget-1-s"))
def test_ac238_the_engine_names_its_answer_bound_in_its_endpoint_file(world, monkeypatch, budget, bound):
    """Twice the sum of the mint retry budget the engine was started with and 15 s: 90 s at the 30 s default."""
    if budget is None:
        monkeypatch.delenv(RETRY_ENV, raising=False)
    else:
        monkeypatch.setenv(RETRY_ENV, budget)
    repo = local_clone(world)
    serve_in_thread(world, monkeypatch, repo)
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint.get("answer_seconds") == bound, (
        f"engine.json names answer_seconds {endpoint.get('answer_seconds')!r}; at a retry budget of "
        f"{budget or '30 (the default)'} s it is {bound}: {endpoint}")


def _socket_timeouts(monkeypatch) -> list[float | None]:
    """Every timeout this thread gives a socket (`socket.settimeout`, which `http.client` calls once the connection
    opens with the timeout it was given): what each operation of the socket may wait."""
    import socket

    original = socket.socket.settimeout
    caller = threading.get_ident()
    given: list[float | None] = []

    def recorded(self, value):
        if threading.get_ident() == caller:
            given.append(value)
        return original(self, value)

    monkeypatch.setattr(socket.socket, "settimeout", recorded)
    return given


@pytest.mark.parametrize("budget, named, waited", [(None, 7, 7), ("1", 100, 100), ("500", 7, 1030)])
def test_ac238_the_client_waits_the_larger_of_its_engine_s_bound_and_its_own_budget_s(world, monkeypatch, budget, named, waited):
    """The engine names its bound, and a client whose own environment names a larger budget waits by that one: twice the sum
    of the budget and 15 s (ADR-3.3.4). A client that names none waits the engine's, however short."""
    monkeypatch.delenv(RETRY_ENV, raising=False)
    if budget is not None:
        monkeypatch.setenv(RETRY_ENV, budget)
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [WHOLE], answer_seconds=named)
    given = _socket_timeouts(monkeypatch)
    try:
        answer = Client(repo).request(*STATUS, start=False)
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}), answer
    assert given and all(value == waited for value in given), (
        f"the client gave its socket the timeouts {given}; the engine names answer_seconds {named} and the client the "
        f"budget {budget}, so each operation waits at most {waited} s")


@pytest.mark.parametrize("request_", [MINT, STATUS], ids=("mint", "status"))
def test_ac238_an_engine_that_accepts_and_never_answers_fails_at_the_bound_and_is_not_sent_again(world, request_):
    """The second connection would be answered at once, so a client that sent the request again would return an answer
    instead of failing: no instant decides whether a second sending is seen."""
    method, path, body = request_
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [SILENT, WHOLE], answer_seconds=SMALL_BOUND)
    client = Client(repo)
    began: list[float] = []

    def send():
        began.append(time.monotonic())
        return client.request(method, path, body, start=False)

    try:
        outcome, ended = _in_thread(send, SMALL_BOUND + MARGIN_SECONDS)
    finally:
        engine.stop()
    waited = ended - began[0]
    assert isinstance(outcome, TesseraError), (
        f"{method} {path}: {outcome!r} after {waited:.3f} s; requests seen {engine.paths}")
    diagnostic = outcome.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-LOST", path), outcome.to_json()
    assert outcome.exit_code == 2, f"E-ENGINE-LOST exits {outcome.exit_code}, expected 2"
    assert waited >= SMALL_BOUND - TICK, f"the client failed {waited:.3f} s after its request, before the {SMALL_BOUND} s bound"
    assert f"no answer within {SMALL_BOUND} seconds" in diagnostic.found, diagnostic.found
    assert engine.paths == [path], f"{method} {path} was sent {len(engine.paths)} times: {engine.paths}"
    stop = diagnostic.next.find("tessr system engine stop")
    assert stop >= 0, f"next names tessr system engine stop first: {diagnostic.next!r}"
    if path == "/v1/mint":
        listed, status = diagnostic.next.find("tessr status dec"), diagnostic.next.find("git status")
        assert stop < listed and stop < status, (
            f"next names tessr system engine stop before tessr status dec and git status: {diagnostic.next!r}")


# -- the bound is each byte's, the first included (the client's waits) ----------------------------------------

TRICKLE_BOUND = 4
"""The `answer_seconds` a fake engine names where an answer's bytes come apart: each gap below it, their sum past it."""
TRICKLE_GAP = 2.0
"""The seconds between two parts of a trickled answer: half the bound, so a part late by less than 2 s still comes
within it."""
TRICKLE_GAPS = 3
"""How many gaps a trickled answer holds: their sum, 6 s, passes the bound by a whole gap. Two would sum to the bound
itself, which a client's processing alone took it past, and a clock of 15.6 ms ticks (Windows' `time.monotonic`) read
as 4.000 s."""


@pytest.mark.parametrize("request_", [MINT, STATUS], ids=("mint", "status"))
def test_ac238_an_answer_that_stops_after_its_status_fails_at_the_bound_of_its_next_byte(world, request_):
    """The engine writes the answer's status and headers, naming a body it never writes, and holds the connection: the
    bound runs from that last byte, the client fails `E-ENGINE-LOST` saying so, and sends nothing again (the second
    connection would be answered at once)."""
    method, path, body = request_
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [Paced([(0.0, CUT)], hold=True), WHOLE], answer_seconds=SMALL_BOUND)
    try:
        outcome, ended = _in_thread(lambda: Client(repo).request(method, path, body, start=False),
                                    SMALL_BOUND + MARGIN_SECONDS)
    finally:
        engine.stop()
    assert isinstance(outcome, TesseraError), f"{method} {path}: {outcome!r}; requests seen {engine.paths}"
    diagnostic = outcome.diagnostics[0]
    assert (diagnostic.code, diagnostic.location) == ("E-ENGINE-LOST", path), outcome.to_json()
    assert diagnostic.found.startswith(f"status 200, then no next byte within {SMALL_BOUND} seconds"), diagnostic.found
    waited = ended - engine.answering[0]
    assert waited >= SMALL_BOUND - TICK, f"the client failed {waited:.3f} s after the status, before the {SMALL_BOUND} s bound"
    assert engine.paths == [path], f"{method} {path} was sent {len(engine.paths)} times: {engine.paths}"


def test_ac238_an_answer_whose_bytes_each_come_within_the_bound_is_read_whole_past_it(world):
    """The answer comes in `TRICKLE_GAPS` + 1 parts `TRICKLE_GAP` apart, its status first: no wait reaches the bound,
    their sum passes it by a gap, and the client reads the answer, sent once."""
    repo = world.repo("repo")
    head, _, rest = WHOLE.partition(b"\r\n\r\n")
    parts = [(0.0, head + b"\r\n\r\n" + rest[:5]), (TRICKLE_GAP, rest[5:10]), (TRICKLE_GAP, rest[10:15]),
             (TRICKLE_GAP, rest[15:])]
    engine = Scripted(repo, build_digest(), [Paced(parts)], answer_seconds=TRICKLE_BOUND)
    try:
        outcome, ended = _in_thread(lambda: Client(repo).request(*STATUS, start=False),
                                    TRICKLE_GAPS * TRICKLE_GAP + TRICKLE_BOUND + MARGIN_SECONDS)
    finally:
        engine.stop()
    assert outcome == (200, {"answered": True}), outcome
    took = ended - engine.answering[0]
    assert took > TRICKLE_BOUND, f"the answer took {took:.3f} s, within the {TRICKLE_BOUND} s bound: it proves nothing"
    assert engine.paths == ["/v1/status"], engine.paths


# -- a replacement during a mint that waits out its retry budget (the start deadline) -------------------------

START_SECONDS = 5.0
"""The start deadline for this case, made shorter than its 15 s so the case is short. It still leaves an engine of the
client's build time to start, and it is what the old engine's mint outlasts."""
OTHER_BUILD = "0" * 64


def _long_mint(shutdown_queued: threading.Event, minting: threading.Event) -> type:
    """The engine, whose mint is served only once a `shutdown` is queued behind it and `START_SECONDS` plus 1 s have
    passed since, as a mint that waits out its retry budget: the client that sent the shutdown waits longer than its
    start deadline for the answer."""

    class LongMint(Engine):
        def submit(self, job, progress):
            if isinstance(job, engine_module.Stop):
                shutdown_queued.set()
            return super().submit(job, progress)

        def _mint_group(self, group):
            minting.set()
            if shutdown_queued.wait(timeout=60):
                threading.Event().wait(START_SECONDS + 1)
            super()._mint_group(group)

    return LongMint


def _mint_of_the_old_build(port: int, key: str, clone: tuple[str, str], repo: Path,
                           answers: list[tuple[int, dict[str, Any]]]) -> None:
    """A client of the old engine's build minting: its request carries that build."""
    conn = HTTPConnection("127.0.0.1", port, timeout=120)
    try:
        conn.request("POST", "/v1/mint",
                     body=json.dumps(bringing(repo, {"registry": "dec", "title": "Long", "plan": False})).encode("utf-8"),
                     headers={**credential(key, clone, "POST", "/v1/mint"), "X-Tessera-API": str(API_VERSION),
                              "X-Tessera-Engine": product_version(), BUILD_HEADER: OTHER_BUILD,
                              "Content-Type": "application/json"})
        response = conn.getresponse()
        answers.append((response.status, json.loads(response.read())))
    finally:
        conn.close()


def test_ac238_a_replacement_during_a_long_mint_waits_for_it_and_is_answered_by_its_own_build(world, monkeypatch):
    monkeypatch.setattr(client_module, "START_TIMEOUT_SECONDS", START_SECONDS)
    repo = local_clone(world)
    shutdown_queued, minting = threading.Event(), threading.Event()
    served = serve_in_thread(world, monkeypatch, repo, _long_mint(shutdown_queued, minting))
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.err
    # An engine of another build whose package on disk is still its own, so it serves that build's mint (ADR-3.3.15).
    served.engine.build = served.engine.on_disk.build = OTHER_BUILD
    minted: list[tuple[int, dict[str, Any]]] = []
    sender = threading.Thread(target=_mint_of_the_old_build, args=(served.engine.port, served.engine.key, served.engine.clone, repo, minted),
                              daemon=True)
    sender.start()
    assert minting.wait(timeout=60), "the old engine never began the mint"
    began = time.monotonic()
    try:
        answer = Client(repo).request(*STATUS)
    except TesseraError as exc:
        raise AssertionError(f"the replacement failed {time.monotonic() - began:.1f} s after it began, while the old "
                             f"engine served a long mint: {exc.to_json()}") from exc
    waited = time.monotonic() - began
    sender.join(timeout=60)
    assert waited > START_SECONDS, (
        f"the replacement took {waited:.1f} s, within the {START_SECONDS:.0f} s start deadline: the mint did not "
        "outlast it, so the case proves nothing")
    status, payload = answer
    assert status == 200 and "error" not in payload, (status, payload)
    endpoint = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    assert endpoint["build"] == build_digest() and endpoint["pid"] != os.getpid(), endpoint
    assert minted and minted[0][0] == 200, f"the old engine's mint was answered {minted}"
    entries = [line for line in (world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or "").splitlines()
               if line]
    assert len(entries) == 1, f"the ledger grants {len(entries)} numbers to one mint: {entries}"


# -- tessr system engine stop reports a stop only once the lock is released (E-ENGINE-STOP) -------------------

def _engine_stop(monkeypatch, capsys, repo: Path, seconds: float) -> tuple[int | Exception, dict[str, Any], float]:
    """`tessr system engine stop --json` in `repo`, the CLI's own entry point on a thread: its exit code (or what escaped it),
    its JSON, and the instant it returned."""
    monkeypatch.chdir(repo)
    capsys.readouterr()
    outcome, ended = _in_thread(lambda: cli.main(["system", "engine", "stop", "--json"]), seconds)
    out = capsys.readouterr().out
    return outcome, (json.loads(out) if out.strip() else {}), ended


STOPS = {
    "answered": (WHOLE, None, "the stop was answered", LOCK_SECONDS),
    "answer-lost": (CUT, None, "status 200, then the connection closed before the answer's last byte",
                    SHORT_LOCK_SECONDS),
    "no-answer-within-the-bound": (SILENT, SMALL_BOUND, f"no answer within {SMALL_BOUND} seconds", SHORT_LOCK_SECONDS),
}
"""The stop's answer, its loss, or none within the bound: the script of the shutdown's one connection, the bound the
fake names (None: the fake's own), what `found` says of the answer, and the lock wait the client is given (the contract's own once)."""


@pytest.mark.parametrize("case", sorted(STOPS))
def test_ac238_engine_stop_whose_engine_keeps_its_lock_fails_engine_stop(world, monkeypatch, capsys, case):
    script, bound, how, lock = STOPS[case]
    if lock != LOCK_SECONDS:
        monkeypatch.setattr(client_module, "LOCK_WAIT_SECONDS", lock)
    assert client_module.LOCK_WAIT_SECONDS == lock, (
        f"the client waits {client_module.LOCK_WAIT_SECONDS} s for the lock; the contract's wait is {LOCK_SECONDS} s")
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [script], pid=STALE_PID, **({} if bound is None else {"answer_seconds": bound}))
    began = time.monotonic()
    try:
        outcome, printed, ended = _engine_stop(monkeypatch, capsys, repo, (bound or 0) + lock + MARGIN_SECONDS)
        still_held = engine.locked
    finally:
        engine.stop()
    assert still_held, "the fake released its lock"
    assert engine.paths == ["/v1/shutdown"], f"one shutdown sent: {engine.paths}"
    error = printed.get("error") or {}
    assert (outcome, error.get("code")) == (2, "E-ENGINE-STOP"), (
        f"tessr system engine stop exited {outcome!r} printing {printed} while the engine still held its lock")
    # The client's wait for the lock starts at the answer, at its loss, or at the bound: never before the instant the
    # fake began to answer, nor before the request began plus the bound.
    since = engine.answering[0] if engine.answering else began + (bound or 0)
    assert ended - since >= lock, (
        f"E-ENGINE-STOP {ended - since:.3f} s after the {case.replace('-', ' ')}, before the {lock} s wait")
    assert f"the engine still holds its lock {lock} seconds later" in error["found"], error["found"]
    assert how in error["found"], f"found does not say {how!r}: {error['found']!r}"
    _names_the_lock_step_and_no_pid(error, repo)
    assert printed.get("exit") == 2, printed


def test_a_client_whose_engine_of_another_build_keeps_its_lock_names_the_lock_step_not_its_pid(world, monkeypatch):
    """AC-242: an engine of another build, whose `engine.json` names a live process that is not an engine, is sent
    `shutdown`, answers it and keeps its lock: the client fails `E-ENGINE-VERSION` after its lock wait, `next` the step
    that finds the lock's holder and no pid."""
    monkeypatch.setattr(client_module, "LOCK_WAIT_SECONDS", SHORT_LOCK_SECONDS)
    repo = world.repo("repo")
    engine = Scripted(repo, OTHER_BUILD_OF_A_FAKE, [WHOLE], pid=STALE_PID)
    try:
        outcome, _ = _in_thread(lambda: Client(repo).request(*STATUS), SHORT_LOCK_SECONDS + 2 * MARGIN_SECONDS)
        still_held = engine.locked
    finally:
        engine.stop()
    assert still_held, "the fake released its lock"
    assert engine.paths == ["/v1/shutdown"], f"one shutdown sent, then nothing: {engine.paths}"
    assert isinstance(outcome, TesseraError), f"the client did not fail while the engine kept its lock: {outcome!r}"
    error = outcome.to_json()
    assert error["code"] == "E-ENGINE-VERSION", error
    _names_the_lock_step_and_no_pid(error, repo)


# -- a glance's deadline is one instant (ADR-31.2.7, AC-363, AC-433) ---------------------------------------------------

INSTANT_SECONDS = 1.0
"""The deadline a glance is given in these cases: the completion callback's and the hook door's."""
DRIP_GAP = 0.4
"""The seconds between two bytes of a dripped answer: each well within the answer bound, their sum far past the
deadline."""


def _dripped() -> list[tuple[float, bytes]]:
    """`WHOLE`, its status line and headers at once, its proof after them, then its body one byte every `DRIP_GAP`
    seconds: an engine that is slow and not silent."""
    head, _, body = WHOLE.partition(b"\r\n\r\n")
    return [(0.0, head + b"\r\n\r\n")] + [(DRIP_GAP, body[n:n + 1]) for n in range(len(body))]


@pytest.mark.parametrize("request_", [STATUS, MINT], ids=("one step", "after the go-ahead"))
def test_ac363_a_glance_waits_past_its_deadline_on_no_byte_of_a_dripped_answer(world, request_):
    """The answer comes one byte every 0.4 s, each byte within the answer bound, after the go-ahead for a request with a
    body: the glance answers None once its instant has passed, while bytes are still to come, never extended by a byte
    received before it."""
    method, path, body = request_
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [Paced(_dripped())], answer_seconds=TRICKLE_BOUND, hang_ups=(0,))
    try:
        started = time.monotonic()
        outcome, ended = _in_thread(lambda: Client(repo).glance(method, path, body, started + INSTANT_SECONDS),
                                    len(BODY) * DRIP_GAP + MARGIN_SECONDS)
        still = len(BODY) * DRIP_GAP - (ended - started)
    finally:
        engine.stop()
    assert outcome is None, outcome
    assert ended - started >= INSTANT_SECONDS - 0.05, f"the glance gave up {ended - started:.3f} s in"
    assert still > 2 * DRIP_GAP, f"the glance ended {ended - started:.3f} s in, with {still:.3f} s of bytes to come"
    assert engine.paths == [path], engine.paths


def test_ac433_the_hook_door_exits_with_nothing_printed_while_a_dripped_answer_is_still_coming(world):
    """The Prompt hint's door reads through the same glance: against an engine that gives its go-ahead and drips its
    answer, it exits 0 with empty standard output and standard error while bytes are still to come (ADR-31.2.7)."""
    repo = world.repo("repo")
    engine = Scripted(repo, build_digest(), [Paced(_dripped())], answer_seconds=TRICKLE_BOUND, hang_ups=(0,))
    hook = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "What does ADR-3 say?"}).encode("utf-8")
    try:
        started = time.monotonic()
        result = world.tessr(repo, "system", "hint", "--hook", "claude-code", stdin=hook)
        still = len(BODY) * DRIP_GAP - (time.monotonic() - started)
    finally:
        engine.stop()
    assert (result.code, result.out, result.err) == (0, "", ""), result
    assert engine.paths == ["/v1/hint"] and engine.expects == [True], (engine.paths, engine.expects)
    assert still > 2 * DRIP_GAP, f"the door ended with {still:.3f} s of bytes to come"


def test_ac203_at_a_clone_the_hook_door_says_a_dripped_answer_did_not_come_in_time(world):
    """AC-203 as amended (ADR-22.2.4): at a Tessera clone, the same dripped answer makes the door exit 0, with nothing
    on standard error, while bytes are still to come, its standard output the absent answer of an engine that did not
    answer by the deadline."""
    repo = world.repo("repo")
    world.write_config(repo)
    engine = Scripted(repo, build_digest(), [Paced(_dripped())], answer_seconds=TRICKLE_BOUND, hang_ups=(0,))
    hook = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "What does ADR-3 say?"}).encode("utf-8")
    try:
        started = time.monotonic()
        result = world.tessr(repo, "system", "hint", "--hook", "claude-code", stdin=hook)
        still = len(BODY) * DRIP_GAP - (time.monotonic() - started)
    finally:
        engine.stop()
    assert (result.code, result.err) == (0, ""), result
    assert json.loads(result.out) == {
        "systemMessage": "tessr: no hint, engine too slow",
        "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": (
            "tessr system hint: no hint for this prompt: tessr's engine did not answer within 1 000 ms. Ask the MCP "
            "door's hint tool for it, which has no deadline.")}}, result.out
    assert engine.paths == ["/v1/hint"] and engine.expects == [True], (engine.paths, engine.expects)
    assert still > 2 * DRIP_GAP, f"the door ended with {still:.3f} s of bytes to come"
