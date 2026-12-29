"""AC-587 (ADR-3.4, *A judgement that derives records is progress too*): a request whose judgement writes Derived-index
records the index did not hold receives `102 Processing` at most every 10 s, and a judgement that writes none sends
nothing and is lost at the answer bound.

What is told is read first in the test's process: the index tells a record it did not hold, and nothing else
(`index.deriving`); the pulse sends at most every `INTERIM_SECONDS`, a record written before then when it falls due, and
nothing once closed (`scopes.Pulse`); the engine's worker tells the request a side effect serves, then each request
waiting behind it on the queue. Then over the socket, on the criterion's fixture: a bare remote whose `docs/dec` holds
40 Markdown entries, each citing the next, adopted, and a fresh clone of it whose Derived index is empty. Its engine is
started with `TESSR_MINT_RETRY_SECONDS` set to `0`, so the answer bound it names is 30 s (AC-238), and with a
`sitecustomize` that holds, for a stated time of the wall clock, each write of a record whose file did not stand at its
path before it: the criterion's own definition, read independently of the engine's. It can instead stall once at the
first rewrite of a `walks` record, once the index's `put` of it has returned, so that an engine that counted the rewrite
as progress would have told it before the stall. That case's remote holds one more commit, made before the clone, that
moves `docs/dec/DEC-1.md` to `docs/dec/DEC-1-moved.md`: a check follows that row by a history walk, which a tree whose
files all stand at their locators never takes. Checked cold, the clone is then given a commit that changes no file, so
the next check's walk advances from the tip its record holds and writes the record again under its key: an engine
writes a `walks` record only when its walk advanced, never at a restart alone. Every request reaches the engine through a relaying proxy
(`support.interjecting`), which records each status line that came through and when. The `sitecustomize` also records,
on the engine's own clock, when each request's pulse was made, the instant the engine took for each interim answer it
sent, and when the pulse was closed: the spacing the criterion bounds is read there, where the engine decides it, never
from the delivery's timing. Their holds and stalls read the wall clock, so those tests run serially (`slow`)."""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import support.world
from support.appending import APPEND
from support.interjecting import Interjecting
from support.serving import local_clone, run_engine, stop_engine
from support.world import SRC, WAIT_SECONDS, clone_of, path_first, write_sitecustomize
from tessr.citations import scopes
from tessr.engine.engine import Engine, Progress
from tessr.engine.service import Service
from tessr.registries.index import DerivedIndex, deriving

BOUND = 30.0
"""The answer bound of an engine started at a retry budget of 0 s: twice the sum of 0 s and 15 s (AC-238)."""
INTERIM_SECONDS = 10.0
"""At most how often the engine sends a request an interim answer (ADR-3.4)."""
HOLD = 0.5
"""How long each write of a new record is held in the held cases (the criterion's 0.5 s): the fixture's check writes
160 new records, so it lasts past the bound."""
STALL = 40.0
"""The single hold placed before the first record in the stalled case (the criterion's 40 s): past the bound."""
LOST_MARGIN = 15.0
"""How long past the bound a client lost at it may take to exit: its start, and the engine's spawn, before the wait."""
FILES = 40
"""The fixture's Markdown entries, each citing the next (the criterion's 40)."""
HELD = "TESSR_TEST_RECORD_"
"""The prefix of the variables that tell the engine how to hold its new records."""
SHIM = APPEND + f"""
import os as _held_os, sys as _held_sys
if "tessr.engine.engine" in _held_sys.orig_argv and _held_os.environ.get("{HELD}MARKS"):
    import threading as _held_threading, time as _held_time
    from tessr.registries import index as _held_index

    _held_write = _held_index._write
    _held_lock = _held_threading.Lock()
    _held_count = [0]
    _held_rewrites = [0]
    _held_writing = _held_threading.local()

    def _held(path, data):
        if path.suffix == ".json" and path.parent.is_dir() and not _held_os.path.lexists(path):
            with _held_lock:
                _held_count[0] += 1
                count = _held_count[0]
            seconds = float(_held_os.environ.get("{HELD}HOLD_SECONDS", "0"))
            if count == 1:
                seconds += float(_held_os.environ.get("{HELD}STALL_SECONDS", "0"))
            _held_time.sleep(seconds)
            marks = _held_os.environ["{HELD}MARKS"]
            with open(_held_os.path.join(marks, f"record-{{count}}"), "w") as mark:
                mark.write(repr(_held_time.monotonic()))
            return _held_write(path, data)
        if path.parent.name == "walks" and _held_os.path.lexists(path):
            _held_writing.over = True
        return _held_write(path, data)

    _held_index._write = _held
    _held_put = _held_index.DerivedIndex.put

    def _held_rewrite(self, kind, key, value, decoded=None):
        _held_writing.over = False
        _held_put(self, kind, key, value, decoded)
        if _held_writing.over:
            with _held_lock:
                _held_rewrites[0] += 1
                first = _held_rewrites[0] == 1
            if first:
                with open(_held_os.path.join(_held_os.environ["{HELD}MARKS"], "walks-rewrite"), "w") as mark:
                    mark.write(repr(_held_time.monotonic()))
                _held_time.sleep(float(_held_os.environ.get("{HELD}REWRITE_STALL_SECONDS", "0")))

    _held_index.DerivedIndex.put = _held_rewrite
    from tessr.citations import scopes as _held_scopes

    _held_made = _held_scopes.Pulse.__init__
    _held_closed = _held_scopes.Pulse.close
    _held_pulses = [0]

    def _held_tell(pulse, event, at):
        with _held_lock:
            _append(_held_os.environ["{HELD}TOLD"], f"{{pulse._held_number}} {{pulse._held_path}} {{event}} {{at!r}}\\n")

    def _held_pulse(self, send):
        _held_made(self, send)
        with _held_lock:
            _held_pulses[0] += 1
            self._held_number = _held_pulses[0]
        self._held_path = send.__self__.path

        def _held_send():
            _held_tell(self, "sent", self.sent)
            send()

        self.send = _held_send
        _held_tell(self, "made", self.sent)

    def _held_close(self):
        _held_closed(self)
        _held_tell(self, "closed", _held_time.monotonic())

    _held_scopes.Pulse.__init__ = _held_pulse
    _held_scopes.Pulse.close = _held_close
"""


# -- what is told, in the test's process -------------------------------------------------------------------------------


def test_ac587_the_index_tells_a_record_it_did_not_hold_and_nothing_else(tmp_path):
    index = DerivedIndex(tmp_path, cache_bytes=1 << 20)
    told: list[str] = []
    with deriving(lambda: told.append("record")):
        index.put("nodes", {"bytes": "a"}, {"root": 1})
        assert told == ["record"], f"the first record of a kind, its directory made by the write: {told}"
        index.put("nodes", {"bytes": "b"}, {"root": 2})
        assert told == ["record"] * 2, f"a second record the index did not hold: {told}"
        index.put("nodes", {"bytes": "a"}, {"root": 1})
        index.put("nodes", {"bytes": "a"}, {"root": 3})
        assert told == ["record"] * 2, f"a put that finds its record held tells nothing, whatever it writes: {told}"
        index.reading().put("nodes", {"bytes": "c"}, {"root": 4})
        assert told == ["record"] * 2, f"a view that writes nothing tells nothing: {told}"
    index.put("nodes", {"bytes": "d"}, {"root": 5})
    assert told == ["record"] * 2, f"a record written outside a request tells nobody: {told}"


def no_sooner(earlier: float, later: float, seconds: float) -> bool:
    """Whether the instant `later` of the engine's clock is `seconds` or more after `earlier`, compared as the pulse
    compares them (`scopes.Pulse._look`: due when `sent + INTERIM_SECONDS - now <= 0`), by a sum, never a difference.
    The two disagree on a clock that counts milliseconds, as Python 3.12's monotonic clock does on Windows
    (GetTickCount64): 1029.062 - 1019.062 is 9.999999999999886 in binary, while 1019.062 + 10.0 <= 1029.062 holds."""
    return later >= earlier + seconds


def test_ac587_the_spacing_is_compared_as_the_pulse_compares_it():
    """The pulse a Windows leg recorded for a cold check (run 49648876419), whose last interim answer the engine sent
    exactly 10 s after the one before, on its clock: no sooner than 10 s, which a difference read as sooner; and the
    same pulse with that answer sent a millisecond earlier, which is sooner."""
    made, sent = 949.0, [959.015, 969.031, 979.031, 989.046, 999.062, 1009.062, 1019.062, 1029.062]
    heads = [(b"100", 0.0), *((b"102", 10.0 * k) for k in range(1, len(sent) + 1)), (b"200", 80.5)]
    interims(heads, Told(made, sent, 1029.546), "the cold check of run 49648876419")
    with pytest.raises(AssertionError, match="sooner than 10 s"):
        interims(heads, Told(made, [*sent[:-1], 1029.061], 1029.546), "the last interim answer a millisecond sooner")


def test_ac587_the_pulse_sends_a_record_when_it_falls_due_never_sooner_and_nothing_once_closed(monkeypatch):
    interval = 0.5
    monkeypatch.setattr(scopes, "INTERIM_SECONDS", interval)
    sent: list[float] = []
    arrived = threading.Event()

    def send() -> None:
        """The instant the pulse took for this answer, the one its next is spaced from."""
        sent.append(pulse.sent)
        arrived.set()

    made = time.monotonic()
    pulse = scopes.Pulse(send)
    pulse.derived()
    assert arrived.wait(WAIT_SECONDS), "a record written before the interim answer was due was never sent"
    assert no_sooner(made, sent[0], interval), (
        f"sent {sent[0] - made:.3f} s after the pulse was made, sooner than {interval} s")
    arrived.clear()
    pulse.derived()
    pulse.derived()
    assert arrived.wait(WAIT_SECONDS), "a record written after an interim answer was never sent"
    assert len(sent) == 2 and no_sooner(sent[0], sent[1], interval), (
        f"two interim answers {sent[1] - sent[0]:.3f} s apart")
    time.sleep(2 * interval)
    assert len(sent) == 2, f"no record since the last interim answer, yet {len(sent) - 2} more were sent"
    pulse.derived()
    assert len(sent) == 3, "a record written once the interim answer was due was not sent at once"
    pulse.derived()
    pulse.close()
    time.sleep(2 * interval)
    assert len(sent) == 3, "a record told before the request's operation returned was sent after it had"
    pulse.derived()
    assert len(sent) == 3, "a closed pulse sent an interim answer"


def test_ac587_the_pulse_sends_a_record_at_once_when_the_interim_answer_is_due(monkeypatch):
    monkeypatch.setattr(scopes, "INTERIM_SECONDS", 0.0)
    sent: list[str] = []
    pulse = scopes.Pulse(lambda: sent.append("interim"))
    pulse.derived()
    assert sent == ["interim"], f"a record written once the interim answer is due: {sent}"
    pulse.close()


class Queued:
    """An engine of a local clone, run in the test's process with its worker held behind a gate, so the test fills its
    queue first; `told`, the name of each request sent an interim answer, in order."""

    def __init__(self, world):
        repo = local_clone(world)
        world.tessr(repo, "system", "engine", "stop")
        self.service = Service(repo)
        self.engine = Engine(self.service, "6c" * 32, clone_of(repo), idle_seconds=60.0)
        self.told: list[str] = []
        self.gate = threading.Event()
        self.serving = run_engine(self.engine)
        self.put(lambda: self.gate.wait(timeout=WAIT_SECONDS) and {}, "gate")

    def put(self, item, name: str) -> Future:
        future: Future = Future()
        self.engine.queue.put((item, future, Progress(name, scopes.Pulse(lambda: self.told.append(name)))))
        return future

    def close(self) -> None:
        self.gate.set()
        stop_engine(self.engine, self.serving)


@pytest.fixture
def queued(world, monkeypatch):
    monkeypatch.setattr(scopes, "INTERIM_SECONDS", 0.0)
    made = Queued(world)
    yield made
    made.close()


def test_ac587_a_side_effect_tells_the_request_it_serves_of_its_new_records_and_each_request_behind_it(queued):
    def derives() -> dict:
        queued.service.index.put("nodes", {"bytes": "first"}, {"root": 1})
        queued.service.index.put("nodes", {"bytes": "first"}, {"root": 1})
        queued.service.index.put("nodes", {"bytes": "second"}, {"root": 2})
        return {}

    write = queued.put(derives, "write")
    behind = queued.put(lambda: {}, "behind")
    queued.gate.set()
    write.result(timeout=WAIT_SECONDS)
    behind.result(timeout=WAIT_SECONDS)
    assert queued.told == ["write", "behind"] + ["write", "behind"] * 2 + ["behind"], (
        "the gate that ended tells both, each new record tells the request whose side effect wrote it, then the request "
        "waiting behind it on the queue, a record the index held tells nobody, and the write that ended tells the one "
        f"behind: {queued.told}")


# -- over the socket --------------------------------------------------------------------------------------------------


def chained(world) -> Path:
    """The criterion's fixture: a bare remote whose `docs/dec` holds `FILES` entries, `DEC-k` citing `DEC-(k+1)` and
    the last the first, each granted its number by an adoption."""
    files = {f"docs/dec/DEC-{k}.md": f"# DEC-{k} — Decision {k}\n\nIt follows DEC-{k % FILES + 1}.\n"
             for k in range(1, FILES + 1)}
    remote = world.seeded_remote(extra=files)
    world.record_default(world.root / "seed", remote)
    adopted = world.tessr(world.root / "seed", "adopt", "docs/dec")
    assert adopted.code == 0, f"the adoption: exit {adopted.code}\n{adopted.out}{adopted.err}"
    world.tessr(world.root / "seed", "system", "engine", "stop")
    return remote


def records(clone: Path) -> list[Path]:
    """Every record of the clone's Derived index, of whatever build."""
    return sorted((clone / ".git/tessera/index").glob("*/*/*.json"))


def held(world, clone: Path, name: str, hold: float = 0.0, stall: float = 0.0, rewrite_stall: float = 0.0,
         warm: bool = False) -> tuple[dict[str, str], Path, Path]:
    """The environment under which `clone`'s engine, started here, serves at a retry budget of 0 s and holds each write
    of a record its index did not hold `hold` seconds of the wall clock, the first `stall` seconds more, and stalls
    `rewrite_stall` seconds after the first rewrite of a `walks` record; the directory where each such write leaves
    a mark, `record-<n>` or `walks-rewrite`, holding the engine's `time.monotonic()` when it was left; and the file
    where the engine tells each request's pulse (`told`). Started by `tessr status`, which writes no record: the index
    is as it was before, empty unless `warm`."""
    shim = world.root / f"{name}-shim"
    write_sitecustomize(shim, SHIM)
    marks = world.root / f"{name}-marks"
    marks.mkdir()
    pulses = world.root / f"{name}-told"
    environment = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_MINT_RETRY_SECONDS": "0",
                   f"{HELD}HOLD_SECONDS": str(hold), f"{HELD}STALL_SECONDS": str(stall),
                   f"{HELD}REWRITE_STALL_SECONDS": str(rewrite_stall), f"{HELD}MARKS": str(marks),
                   f"{HELD}TOLD": str(pulses)}
    before = records(clone)
    assert bool(before) == warm, f"the index before the engine starts: {len(before)} records, warm being {warm}"
    started = world.tessr(clone, "status", env=environment)
    assert started.code == 0, f"the engine did not start: {started.out}{started.err}"
    endpoint = json.loads((clone / ".git/tessera/engine.json").read_text(encoding="utf-8"))
    assert endpoint["answer_seconds"] == BOUND, (
        f"the engine names the bound {endpoint['answer_seconds']} s, not {BOUND:g} s")
    assert records(clone) == before, f"the engine's start changed the index: {len(records(clone))} records"
    return environment, marks, pulses


def held_records(marks: Path) -> list[float]:
    """The engine's instant of each new record held, in the order they were written (`record-<n>`)."""
    return [float((marks / f"record-{n}").read_text(encoding="utf-8"))
            for n in range(1, len(list(marks.glob("record-*"))) + 1)]


@dataclass
class Told:
    """One request's pulse, on the engine's clock: `made`, the instant it took when the pulse was made, once the
    request's go-ahead was written; `sent`, the instant it took for each interim answer it sent; `closed`, when its
    operation had returned."""

    made: float
    sent: list[float] = field(default_factory=list)
    closed: float | None = None


def told(pulses: Path, path: str) -> list[Told]:
    """The pulse of each request to `path` the engine served, in the order they were made."""
    by_number: dict[int, Told] = {}
    for line in pulses.read_text(encoding="utf-8").splitlines():
        number, served, event, at = line.split(" ")
        if served != path:
            continue
        if event == "made":
            by_number[int(number)] = Told(float(at))
        elif event == "sent":
            by_number[int(number)].sent.append(float(at))
        else:
            by_number[int(number)].closed = float(at)
    return [by_number[number] for number in sorted(by_number)]


def answered(proxy: Interjecting, path: bytes) -> list[list[tuple[bytes, float]]]:
    """The status lines of each request to `path` the proxy relayed, in the order the requests came."""
    return [proxy.heads[index] for index, line in enumerate(proxy.requests) if line.split(b" ")[1] == path]


def interims(heads: list[tuple[bytes, float]], pulse: Told, what: str) -> None:
    """`heads`, as the client received them, and `pulse`, the same request on the engine's clock, checked against the
    criterion: the go-ahead, at least one interim answer, then the final status, none after it, as many interim answers
    as the engine sent; no silence of the bound between the go-ahead, two of them, or the last and the final answer;
    and, where the engine decided them, the first no sooner than 10 s after the pulse was made, once the go-ahead was
    written, and no two less than 10 s apart. Read there, the spacing is exact: the delivery of two status lines through
    127.0.0.1 moves their gap by a time no runner bounds."""
    codes = [code for code, _ in heads]
    assert codes[:1] == [b"100"] and codes[-1:] == [b"200"] and set(codes[1:-1]) <= {b"102"}, (
        f"{what}: the go-ahead, interim answers, then 200 and nothing after it; came {codes}")
    instants = [at for _, at in heads]
    assert len(codes) > 2, (
        f"{what}: no interim answer, though it was answered {instants[-1] - instants[0]:.1f} s after its go-ahead")
    assert len(codes) - 2 == len(pulse.sent), (
        f"{what}: the client received {len(codes) - 2} interim answers, the engine sent {len(pulse.sent)}")
    silences = [later - earlier for earlier, later in zip(instants, instants[1:])]
    assert max(silences) < BOUND, f"{what}: a silence of {max(silences):.1f} s, the bound being {BOUND:g} s: {silences}"
    decided = [pulse.made, *pulse.sent]
    assert all(no_sooner(earlier, later, INTERIM_SECONDS) for earlier, later in zip(decided, decided[1:])), (
        f"{what}: on the engine's clock, from the pulse's making, interim answers "
        f"{[later - earlier for earlier, later in zip(decided, decided[1:])]} s apart, sooner than "
        f"{INTERIM_SECONDS:g} s")


def stamp_aside(text: str) -> dict:
    """`tessr check --json`'s answer with `fetched`, how its stamp's Ledgers were read, left out: a check that fetched
    them says so, and the one after it, which did not, says nothing."""
    answer = json.loads(text)
    answer.pop("fetched", None)
    return answer


def copied(world, remote: Path, clone: Path, name: str) -> Path:
    """A copy of `clone` and of its remote, the copy's remote the remote's copy, its Derived index deleted: the same
    draft, granted by a Ledger of its own."""
    shutil.copytree(remote, world.root / f"{name}.git", symlinks=True)
    shutil.copytree(clone, world.root / name, symlinks=True)
    copy = world.root / name
    world.git(copy, "remote", "set-url", "origin", str(world.root / f"{name}.git"))
    shutil.rmtree(copy / ".git/tessera/index")
    world.git(copy, "update-index", "-q", "--refresh", check=False)
    return copy


@pytest.mark.slow
def test_ac587_a_cold_check_whose_new_records_are_held_tells_its_client_and_answers_as_with_no_hold(world):
    remote = chained(world)
    plain = world.clone(remote, "plain")
    unheld, _, _ = held(world, plain, "plain")
    baseline = world.tessr(plain, "check", "--json", env=unheld)
    assert baseline.code == 0, f"the check with no hold: exit {baseline.code}\n{baseline.out}{baseline.err}"
    clone = world.clone(remote, "held")
    environment, marks, pulses = held(world, clone, "held", hold=HOLD)
    proxy = Interjecting(clone)
    try:
        sent = time.monotonic()
        checked = world.tessr(clone, "check", "--json", env=environment)
        took = time.monotonic() - sent
        again = world.tessr(clone, "check", "--json", env=environment)
    finally:
        proxy.close()
    assert checked.code == 0 and "E-ENGINE-LOST" not in checked.out + checked.err, (
        f"after {took:.1f} s: exit {checked.code}\n{checked.out}{checked.err}")
    count = len(held_records(marks))
    assert count * HOLD > BOUND, f"{count} new records held {HOLD:g} s each: no longer than the bound, a vacuous case"
    assert took > BOUND, (
        f"the check was answered {took:.1f} s after it was sent, within the bound: a vacuous case")
    assert checked.out == baseline.out, (
        f"the held check's answer differs from the check with no hold:\n{checked.out}\n---\n{baseline.out}")
    first, second = answered(proxy, b"/v1/check")
    (first_told, _) = told(pulses, "/v1/check")
    interims(first, first_told, f"the cold check, {count} records held {HOLD:g} s each")
    assert len(held_records(marks)) == count, "the second check wrote a record the index did not hold"
    assert again.code == 0 and stamp_aside(again.out) == stamp_aside(baseline.out), (
        f"the second check: exit {again.code}\n{again.out}{again.err}")
    assert [code for code, _ in second] == [b"100", b"200"], (
        f"the second check, nothing changed, received {[code for code, _ in second]}")


@pytest.mark.slow
def test_ac587_a_cold_draft_stop_whose_new_records_are_held_tells_its_client_and_the_mint_behind_it(world):
    remote = chained(world)
    drafter = world.clone(remote, "drafter")
    world.git(drafter, "switch", "-q", "-c", "work")
    started = world.tessr(drafter, "draft", "start")
    assert started.code == 0, f"tessr draft start: exit {started.code}\n{started.out}{started.err}"
    world.commit_all(drafter, "Draft every act")
    minted = world.tessr(drafter, "mint", "dec", "Drafted decision", "--json")
    assert minted.code == 0, f"the drafted mint: exit {minted.code}\n{minted.out}{minted.err}"
    world.commit_all(drafter, "the drafted entry")
    world.tessr(drafter, "system", "engine", "stop")
    plain, clone = copied(world, remote, drafter, "plain"), copied(world, remote, drafter, "held")
    unheld, _, _ = held(world, plain, "plain")
    baseline = world.tessr(plain, "draft", "stop", "--json", env=unheld)
    assert baseline.code == 0, f"the draft stop with no hold: exit {baseline.code}\n{baseline.out}{baseline.err}"
    environment, marks, pulses = held(world, clone, "held", hold=HOLD)
    proxy = Interjecting(clone)
    mint: dict = {}
    answered_stop = threading.Event()

    def minting() -> None:
        while not any(code == b"102" for heads in answered(proxy, b"/v1/draft/stop") for code, _ in heads):
            if answered_stop.wait(0.05):
                return
        mint["sent"] = time.monotonic()
        mint["result"] = world.tessr(clone, "mint", "dec", "Minted behind the validation", "--json", env=environment)
        mint["took"] = time.monotonic() - mint["sent"]

    behind = threading.Thread(target=minting)
    try:
        sent = time.monotonic()
        behind.start()
        stopped = world.tessr(clone, "draft", "stop", "--json", env=environment)
        took = time.monotonic() - sent
        answered_stop.set()
        behind.join(timeout=BOUND + support.world.COMMAND_SECONDS)
    finally:
        proxy.close()
    assert stopped.code == 0 and "E-ENGINE-LOST" not in stopped.out + stopped.err, (
        f"after {took:.1f} s: exit {stopped.code}\n{stopped.out}{stopped.err}")
    assert not behind.is_alive(), "the mint sent behind the draft stop had not ended once the draft stop had"
    assert "result" in mint, "the draft stop's client received no interim answer: no mint was sent behind it"
    minted = mint["result"]
    assert minted.code == 0 and "E-ENGINE-LOST" not in minted.out + minted.err, (
        f"the mint sent {mint['sent'] - sent:.1f} s into the draft stop, after {mint['took']:.1f} s: exit "
        f"{minted.code}\n{minted.out}{minted.err}")
    written = held_records(marks)
    count = len(written)
    assert count * HOLD > BOUND, f"{count} new records held {HOLD:g} s each: no longer than the bound, a vacuous case"
    assert took > BOUND, (
        f"the draft stop was answered {took:.1f} s after it was sent, within the bound: a vacuous case")
    (stop_told,) = told(pulses, "/v1/draft/stop")
    (mint_told,) = told(pulses, "/v1/mint")
    granted, unheld_granted = stopped.json(), baseline.json()
    assert granted["sync"]["mappings"], f"the draft stop granted nothing: {stopped.out}"
    assert [granted["sync"]["mappings"], granted["written"], granted["deleted"]] == [
        unheld_granted["sync"]["mappings"], unheld_granted["written"], unheld_granted["deleted"]], (
        f"the held draft stop granted otherwise than the one with no hold:\n{stopped.out}\n---\n{baseline.out}")
    created = f"?? {minted.json()['path']}"
    changed = world.git(clone, "status", "--porcelain", "-uall").splitlines()
    assert created in changed and [line for line in changed if line != created] == world.git(
        plain, "status", "--porcelain", "-uall").splitlines(), (
        f"the held draft stop and the mint behind it wrote other files than the draft stop with no hold and the "
        f"mint's entry, {created}: {changed}")
    for path in world.git(plain, "status", "--porcelain", "-uall").splitlines():
        name = path[3:]
        assert (clone / name).exists() == (plain / name).exists() and (
            not (plain / name).exists() or (clone / name).read_bytes() == (plain / name).read_bytes()), (
            f"{name} differs between the held draft stop and the one with no hold")
    (heads,) = answered(proxy, b"/v1/draft/stop")
    interims(heads, stop_told, f"the cold draft stop, {count} records held {HOLD:g} s each")
    assert re.fullmatch(r"DEC-draft-[0-9a-f]+-[0-9]+", minted.json()["id"]), (
        f"the mint, judged when its turn came in a tree whose line `drafting` is committed, wrote no Provisional id: "
        f"{minted.out}")
    again = world.tessr(clone, "draft", "stop", "--json", env=environment)
    assert again.code == 0 and [mapping["provisional"] for mapping in again.json()["sync"]["mappings"]] == [
        minted.json()["id"]], f"the draft stop run again did not grant the mint's id alone: {again.out}{again.err}"
    (waited,) = answered(proxy, b"/v1/mint")
    assert mint_told.closed > max(written) and mint["took"] > BOUND, (
        f"on the engine's clock, the mint's operation returned {mint_told.closed - max(written):+.1f} s from the last "
        f"record held ahead of it, and its client was answered after {mint['took']:.1f} s: it did not wait past the "
        f"bound behind the validation, a vacuous case")
    interims(waited, mint_told, f"the mint sent {mint['sent'] - sent:.1f} s into the draft stop")


@pytest.mark.slow
def test_ac587_a_judgement_stalled_after_rewriting_a_record_it_held_sends_nothing_and_is_lost_at_the_bound(world):
    remote = chained(world)
    seed = world.root / "seed"
    world.git(seed, "mv", "docs/dec/DEC-1.md", "docs/dec/DEC-1-moved.md")
    world.commit_all(seed, "Move DEC-1, so that a check follows its row by a history walk")
    world.git(seed, "push", "-q", "origin", "HEAD")
    clone = world.clone(remote, "rewriting")
    unheld, _, _ = held(world, clone, "cold")
    cold = world.tessr(clone, "check", "--json", env=unheld)
    assert cold.code == 0, f"the cold check: exit {cold.code}\n{cold.out}{cold.err}"
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert stopped.code == 0, f"the cold engine's stop: exit {stopped.code}\n{stopped.out}{stopped.err}"
    world.git(clone, "commit", "-q", "--allow-empty", "-m", "A commit that changes no file: the walk advances to it")
    environment, marks, _ = held(world, clone, "rewriting", rewrite_stall=STALL, warm=True)
    proxy = Interjecting(clone)
    try:
        sent = time.monotonic()
        lost = world.tessr(clone, "check", "--json", env=environment)
        took = time.monotonic() - sent
    finally:
        proxy.close()
    left = sorted(mark.name for mark in marks.iterdir())
    assert lost.code == 2 and lost.json()["error"]["code"] == "E-ENGINE-LOST", (
        f"after {took:.1f} s, the writes held being {left}: exit {lost.code}\n{lost.out[:2000]}{lost.err}")
    assert BOUND <= took < BOUND + LOST_MARGIN, (
        f"the client gave up {took:.1f} s after it sent the check, the bound being {BOUND:g} s")
    assert left == ["walks-rewrite"], (
        f"the check did not stall at a `walks` rewrite alone: {left}")
    (heads,) = answered(proxy, b"/v1/check")
    assert b"102" not in [code for code, _ in heads], (
        f"a judgement that rewrote a held record sent interim answers: {heads}")


@pytest.mark.slow
def test_ac587_a_judgement_stalled_before_its_first_record_sends_nothing_and_is_lost_at_the_bound(world):
    remote = chained(world)
    clone = world.clone(remote, "stalled")
    environment, marks, _ = held(world, clone, "stalled", stall=STALL)
    proxy = Interjecting(clone)
    try:
        sent = time.monotonic()
        lost = world.tessr(clone, "check", "--json", env=environment)
        took = time.monotonic() - sent
    finally:
        proxy.close()
    assert (lost.code, lost.json()["error"]["code"]) == (2, "E-ENGINE-LOST"), (
        f"after {took:.1f} s: exit {lost.code}\n{lost.out}{lost.err}")
    assert BOUND <= took < BOUND + LOST_MARGIN, (
        f"the client gave up {took:.1f} s after it sent the check, the bound being {BOUND:g} s")
    assert list(marks.iterdir()) == [], "a record was written within the stall, before the client was lost"
    (heads,) = answered(proxy, b"/v1/check")
    assert b"102" not in [code for code, _ in heads], f"a judgement that wrote no record sent interim answers: {heads}"
