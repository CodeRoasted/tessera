"""AC-520's interim answers: a Ledger write that goes on after a lost attempt tells every client it serves or holds on
the engine's queue, `102 Processing` at most every 10 s, and a write that wins first time, or whose push hangs, sends
none.

Who is told is read first in the test's process, on an engine whose queue the test fills and whose write the test
stands in for (`Engine.lost`, with no wait between two interim answers). Then over the socket: clones `a` and `b` of
one bare remote. `a`'s engine is started with `TESSR_MINT_RETRY_SECONDS` set to `0`, so the
answer bound it names is 30 s, and with a `sitecustomize` (`held`) that holds each of its pushes for a stated
time of the wall clock, `b` minting during the hold before a stated number of them, so each such push loses. Every
request reaches `a`'s engine through a relaying proxy (`support.interjecting`), which records when each status line
came through. Their verdicts read the wall clock, so those tests run serially (`slow`)."""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future
from pathlib import Path

import pytest

from support.interjecting import Interjecting
from support.serving import local_clone, run_engine, stop_engine
from support.world import SRC, WAIT_SECONDS, clone_of, joined, path_first, write_sitecustomize
from tessr.citations import scopes
from tessr.engine.engine import Engine, Progress
from tessr.engine.service import MintRequest, Service

BOUND = 30.0
"""The answer bound of an engine started at a retry budget of 0 s: twice the sum of 0 s and 15 s."""
INTERIM_SECONDS = 10.0
"""At most how often the engine sends a request an interim answer (ADR-3.3.4)."""
JITTER = 0.25
"""What the delivery of two status lines through 127.0.0.1 may move their gap by, in seconds."""
HOLD = 5.0
"""How long the test holds each push of `a`'s engine in the contended series: eight attempts take 40 s, past the
bound."""
HELD = "TESSR_TEST_HELD_"
"""The prefix of the variables that tell `a`'s engine how to hold its pushes; a rival's mint is run without them."""
SHIM = f"""
import os as _held_os, sys as _held_sys
if "tessr.engine.engine" in _held_sys.orig_argv and _held_os.environ.get("{HELD}SECONDS"):
    import subprocess as _held_subprocess, time as _held_time
    from tessr.registries import allocator as _held_allocator

    _held_push = _held_allocator.Allocator.push
    _held_count = [0]
    _held_environment = {{name: value for name, value in _held_os.environ.items() if not name.startswith("{HELD}")}}

    def _held(self, writes):
        _held_count[0] += 1
        count = _held_count[0]
        began = _held_time.monotonic()
        marks = _held_os.environ["{HELD}MARKS"]
        open(_held_os.path.join(marks, f"push-{{count}}"), "w").close()
        hang = _held_os.environ.get("{HELD}HANG_UNTIL")
        while hang and not _held_os.path.exists(hang):
            _held_time.sleep(0.1)
        if count <= int(_held_os.environ.get("{HELD}RIVALS", "0")):
            _held_subprocess.run([_held_sys.executable, "-m", "tessr", "mint", "dec", f"b {{count}}"],
                                 cwd=_held_os.environ["{HELD}RIVAL"], env=_held_environment, check=True,
                                 stdin=_held_subprocess.DEVNULL, stdout=_held_subprocess.DEVNULL,
                                 stderr=_held_subprocess.DEVNULL)
        _held_time.sleep(max(0.0, float(_held_os.environ["{HELD}SECONDS"]) - (_held_time.monotonic() - began)))
        return _held_push(self, writes)

    _held_allocator.Allocator.push = _held
"""


# -- who is told, in the test's process --------------------------------------------------------------------------------


class Queued:
    """An engine of a local clone, run in the test's process with its worker held behind a gate, so the test fills its
    queue first; `told`, the name of each request sent an interim answer, in order."""

    def __init__(self, world):
        repo = local_clone(world)
        world.tessr(repo, "system", "engine", "stop")
        self.service = Service(repo)
        self.engine = Engine(self.service, "6b" * 32, clone_of(repo), idle_seconds=60.0)
        self.told: list[str] = []
        self.serving = run_engine(self.engine)
        self.hold()

    def hold(self) -> None:
        """An operation that no client waits on, under way until `gate` is set, so that what is queued next waits behind it."""
        self.gate, begun = threading.Event(), threading.Event()
        self.put(lambda gate=self.gate: begun.set() or gate.wait(timeout=WAIT_SECONDS) and {}, "gate", pulse=False)
        assert begun.wait(WAIT_SECONDS), "the worker never began the gate"

    def put(self, item, name: str, pulse: bool = True) -> Future:
        """`item` queued, its request named `name`; with no `pulse`, as a request no client waits on (a lazy fetch)."""
        future: Future = Future()
        sent = scopes.Pulse(lambda: self.told.append(name)) if pulse else None
        self.engine.queue.put((item, future, Progress(name, sent)))
        return future

    def lost_twice(self) -> dict:
        """What a write stands in for: two attempts that lost and went on."""
        self.service.lost()
        self.service.lost()
        return {}

    def close(self) -> None:
        self.gate.set()
        stop_engine(self.engine, self.serving)


@pytest.fixture
def queued(world, monkeypatch):
    monkeypatch.setattr(scopes, "INTERIM_SECONDS", 0.0)
    made = Queued(world)
    yield made
    made.close()


def test_ac520_a_lost_attempt_tells_the_request_it_serves_and_each_request_waiting_behind_it(queued):
    write = queued.put(queued.lost_twice, "write")
    behind = queued.put(lambda: {}, "behind")
    queued.put(lambda: {}, "lazy fetch", pulse=False)
    queued.gate.set()
    write.result(timeout=WAIT_SECONDS)
    behind.result(timeout=WAIT_SECONDS)
    assert queued.told == ["write", "behind"] + ["write", "behind"] * 2 + ["behind"], (
        "the gate that ended tells both, each lost attempt tells the request it serves, then each request waiting behind "
        f"it, and the write that ended tells the one behind: {queued.told}")
    queued.told.clear()
    queued.service.lost()
    assert queued.told == [], f"a lost attempt with no side effect running tells nobody: {queued.told}"


def test_ac520_a_lost_attempt_tells_every_mint_of_the_group_it_serves(queued, monkeypatch):
    def mint(requests):
        queued.lost_twice()
        return [{"id": request.title} for request in requests]

    monkeypatch.setattr(queued.service, "mint", mint)
    grouped = [queued.put(MintRequest("dec", name, False), name) for name in ("one", "two")]
    behind = queued.put(lambda: {}, "behind")
    queued.gate.set()
    for future in (*grouped, behind):
        future.result(timeout=WAIT_SECONDS)
    assert queued.told == ["one", "two", "behind"] + ["one", "two", "behind"] * 2 + ["behind"], (
        "the gate that ended tells all three, each lost attempt tells every mint of the group, then the request behind it, "
        f"and the group that ended, however many it holds, tells the one behind once: {queued.told}")
    queued.told.clear()
    queued.hold()
    last = queued.put(MintRequest("dec", "last", False), "last")
    queued.gate.set()
    last.result(timeout=WAIT_SECONDS)
    assert queued.told == ["last"] + ["last"] * 2, f"a group the worker served last: {queued.told}"
    queued.told.clear()
    queued.service.lost()
    assert queued.told == [], f"a lost attempt with no side effect running tells nobody: {queued.told}"


# -- over the socket --------------------------------------------------------------------------------------------------


def held(world, seconds: float, rivals: int = 0, hang: Path | None = None) -> tuple[Path, Path, dict[str, str]]:
    """Clones `a` and `b` of one bare remote, and the environment under which `a`'s engine, started here, serves at a
    retry budget of 0 s and holds each push `seconds` of the wall clock, `b` minting during the hold of its first
    `rivals` pushes; with `hang`, each push waits first for that file to exist. Each push of `a`'s marks its start
    with a file `push-<n>` in `a`'s marks directory, `world.root / "marks"`."""
    remote = world.seeded_remote()
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    for clone in (a, b):
        assert world.tessr(clone, "setup", "converge").code == 0
        world.tessr(clone, "system", "engine", "stop")
    shim = world.root / "held-shim"
    write_sitecustomize(shim, SHIM)
    marks = world.root / "marks"
    marks.mkdir()
    environment = {"PYTHONPATH": path_first(shim, str(SRC)),
                   "TESSR_MINT_RETRY_SECONDS": "0", f"{HELD}SECONDS": str(seconds), f"{HELD}RIVALS": str(rivals),
                   f"{HELD}RIVAL": str(b), f"{HELD}MARKS": str(marks)}
    if hang is not None:
        environment[f"{HELD}HANG_UNTIL"] = str(hang)
    started = world.tessr(a, "status", env=environment)
    assert started.code == 0, f"a's engine did not start: {started.out}{started.err}"
    return a, b, environment


def mints(proxy: Interjecting) -> list[list[tuple[bytes, float]]]:
    """The status lines of each mint request the proxy relayed, in the order the requests came."""
    return [proxy.heads[index] for index, line in enumerate(proxy.requests) if line.split(b" ")[1] == b"/v1/mint"]


def told(heads: list[tuple[bytes, float]], what: str, first_loss: float) -> list[float]:
    """The instants of `heads`' interim answers, each checked against AC-520: none before the first lost attempt
    ended, at `first_loss` at the earliest; no two less than 10 s apart; and no silence of the bound between the
    go-ahead, two of them, or the last and the final answer."""
    codes = [code for code, _ in heads]
    assert codes[:1] == [b"100"] and codes[-1:] == [b"200"] and set(codes[1:-1]) <= {b"102"}, (
        f"{what}: the go-ahead, interim answers, then 200; came {codes}")
    instants = [at for _, at in heads]
    interims = instants[1:-1]
    assert interims, f"{what}: no interim answer, though it waited {instants[-1] - instants[0]:.1f} s on lost attempts"
    assert interims[0] >= first_loss - JITTER, (
        f"{what}: an interim answer {first_loss - interims[0]:.1f} s before the first attempt ended lost")
    gaps = [later - earlier for earlier, later in zip(interims, interims[1:])]
    assert all(gap >= INTERIM_SECONDS - JITTER for gap in gaps), f"{what}: interim answers closer than 10 s: {gaps}"
    silences = [later - earlier for earlier, later in zip(instants, instants[1:])]
    assert max(silences) < BOUND, f"{what}: a silence of {max(silences):.1f} s, the bound being {BOUND:g} s: {silences}"
    return interims


@pytest.mark.slow
def test_ac520_a_mint_that_retries_past_the_bound_is_answered_and_tells_the_mint_queued_behind_it(world):
    a, b, environment = held(world, HOLD, rivals=7)
    marks = world.root / "marks"
    proxy = Interjecting(a)
    second: dict[str, object] = {}

    def queued() -> None:
        deadline = time.monotonic() + WAIT_SECONDS
        while not (marks / "push-1").exists():
            assert time.monotonic() < deadline, "a's first push never began"
            time.sleep(0.05)
        second["result"] = world.tessr(a, "mint", "dec", "queued", "--json", env=environment)

    behind = threading.Thread(target=queued)
    try:
        behind.start()
        sent = time.monotonic()
        first = world.tessr(a, "mint", "dec", "retrying", "--json", env=environment)
        took = time.monotonic() - sent
        joined(behind, "the second mint", seconds=WAIT_SECONDS + 2 * BOUND)
    finally:
        proxy.close()
    assert first.code == 0 and "E-ENGINE-LOST" not in first.out + first.err, (
        f"after {took:.1f} s: exit {first.code}\n{first.out}{first.err}")
    assert first.json()["number"] == 8, f"a is granted the number after b's seventh: {first.out}"
    assert took >= 8 * HOLD > BOUND, f"the mint was answered {took:.1f} s after it was sent, within the bound"
    result = second["result"]
    assert result.code == 0, f"the queued mint: exit {result.code}\n{result.out}{result.err}"
    assert result.json()["number"] == 9, f"the queued mint is granted its own number: {result.out}"
    retrying, behind_it = mints(proxy)
    first_loss = retrying[0][1] + HOLD
    told(retrying, "the mint that retries", first_loss)
    told(behind_it, "the mint queued behind it", first_loss)


@pytest.mark.slow
def test_ac520_a_mint_that_wins_its_first_attempt_receives_no_interim_answer(world):
    a, _, environment = held(world, INTERIM_SECONDS + 2.0)
    proxy = Interjecting(a)
    try:
        sent = time.monotonic()
        minted = world.tessr(a, "mint", "dec", "first time", "--json", env=environment)
        took = time.monotonic() - sent
    finally:
        proxy.close()
    assert minted.code == 0, f"exit {minted.code}\n{minted.out}{minted.err}"
    (heads,) = mints(proxy)
    assert [code for code, _ in heads] == [b"100", b"200"], (
        f"a mint that won its one attempt of {took:.1f} s received {[code for code, _ in heads]}")


@pytest.mark.slow
def test_ac520_a_mint_whose_push_never_ends_receives_no_interim_answer_and_is_lost(world):
    release = world.root / "release"
    a, _, environment = held(world, 0.0, hang=release)
    proxy = Interjecting(a)
    try:
        sent = time.monotonic()
        lost = world.tessr(a, "mint", "dec", "hung", "--json", env=environment)
        took = time.monotonic() - sent
    finally:
        release.touch()
        proxy.close()
    assert (lost.code, lost.json()["error"]["code"]) == (2, "E-ENGINE-LOST"), (
        f"after {took:.1f} s: exit {lost.code}\n{lost.out}{lost.err}")
    assert took >= BOUND, f"the client gave up after {took:.1f} s, before the bound of {BOUND:g} s"
    (heads,) = mints(proxy)
    assert b"102" not in [code for code, _ in heads], f"a hung push sent interim answers: {heads}"
