"""ADR-33.2.3, ADR-3.3.4 (AC-426, AC-428): a scope's fetch runs beside the serial queue, under its store's lock, one
fetch of a scope at a time; a lazy fetch that finds the lock held does not wait and leaves the store as it stands; a
fetch with no total bound tells its request of the bytes it receives, and the request's interim answer is sent at most
every `INTERIM_SECONDS` and only when bytes arrived since the last (`Pulse`). Each rule read on a clock the test moves,
or on a lock the test holds."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from support.scopes import scopes_fixture
from tessr.citations import scopes as foreign
from tessr.foundation.gitio import Git


class Clock:
    """`time` as `scopes` reads it, its monotonic clock moved by the test alone."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch) -> Clock:
    moved = Clock()
    monkeypatch.setattr(foreign, "time", moved)
    return moved


def pulsed(clock: Clock) -> tuple[foreign.Pulse, list[float]]:
    sent: list[float] = []
    return foreign.Pulse(lambda: sent.append(clock.now)), sent


def test_no_interim_answer_without_bytes_however_long_the_wait(clock):
    pulse, sent = pulsed(clock)
    for _ in range(10):
        clock.now += foreign.INTERIM_SECONDS
        pulse.tick()
    assert sent == [], "an interim answer with no byte received: a hung fetch would look alive"


def test_the_first_interim_answer_is_due_ten_seconds_after_the_go_ahead(clock):
    began = clock.now
    pulse, sent = pulsed(clock)
    pulse.received()
    clock.now += foreign.INTERIM_SECONDS - 0.1
    pulse.tick()
    assert sent == [], "an interim answer sooner than INTERIM_SECONDS after the go-ahead"
    clock.now += 0.1
    pulse.tick()
    assert sent == [began + foreign.INTERIM_SECONDS], sent


def test_interim_answers_come_at_most_every_ten_seconds_and_only_after_bytes(clock):
    """Bytes at every look of a 0.5 s watch for 30 s: one interim answer each 10 s, the last at the last bytes. Then
    bytes stop: none more."""
    pulse, sent = pulsed(clock)
    for _ in range(60):
        clock.now += 0.5
        pulse.received()
        pulse.tick()
    gaps = [later - earlier for earlier, later in zip(sent, sent[1:])]
    assert len(sent) == 3 and all(gap >= foreign.INTERIM_SECONDS for gap in gaps), (sent, gaps)
    for _ in range(100):
        clock.now += 0.5
        pulse.tick()
    assert len(sent) == 3, "an interim answer after the bytes stopped"


def test_bytes_after_a_quiet_spell_are_told_at_the_next_look(clock):
    pulse, sent = pulsed(clock)
    clock.now += 3 * foreign.INTERIM_SECONDS
    pulse.tick()
    pulse.received()
    pulse.tick()
    assert sent == [clock.now], "bytes arrived more than INTERIM_SECONDS after the last answer: told at once"


def test_a_watch_records_each_byte_in_the_store_s_slot_and_tells_the_pulse(clock, tmp_path):
    packet, pack = tmp_path / "packet", tmp_path / "pack"
    slot = foreign.Slot()
    pulse, sent = pulsed(clock)
    watch = foreign.Watch(packet, pack, None, slot, pulse)
    packet.write_bytes(b"packet:  fetch< version 2\n")
    clock.now += 1
    assert watch() is None and slot.received == clock.now and pulse.fresh
    clock.now += foreign.INTERIM_SECONDS
    pack.write_bytes(b"x")
    assert watch() is None and sent == [clock.now], sent
    clock.now += foreign.INTERIM_SECONDS
    assert watch() is None and len(sent) == 1, "a look with no new byte sends nothing"


def store_tip(store: Path) -> str | None:
    tip = foreign.store_git(store).resolve(foreign.TIP_REF)
    return tip


class HeldLock:
    """A scope's lock while another fetch holds it: it refuses one that does not wait, and fails one that would."""

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        assert not blocking, f"a lazy fetch waits for a held lock (timeout {timeout:g})"
        return False


def test_a_lazy_fetch_that_finds_its_scope_s_lock_held_does_not_wait_and_moves_nothing(world, monkeypatch):
    scopes = scopes_fixture(world)
    git = Git(scopes.priv)
    store = foreign.store(git, "pub")
    with monkeypatch.context() as patched:
        patched.setattr(foreign.slot(store), "lock", HeldLock())
        assert foreign.fetch(git, "pub", scopes.pub_remote.as_posix(), lazy=True) is None
        assert foreign.fetch_all(git, {"pub": scopes.pub_remote.as_posix()}, lazy=True) == []
    assert not (store / "HEAD").exists(), "a lazy fetch that found the lock held wrote the store"
    assert not foreign.beside(git, "pub", foreign.FAILED).exists(), "nor recorded a failure"
    fetched = foreign.fetch(git, "pub", scopes.pub_remote.as_posix(), lazy=True)
    assert fetched is not None and fetched.error is None and store_tip(store) is not None, fetched


def test_a_fetch_with_no_total_bound_waits_for_the_lock_and_tells_its_pulse_of_the_holder_s_bytes(world, monkeypatch):
    monkeypatch.setattr(foreign, "LOCK_LOOK_SECONDS", 0.05)
    monkeypatch.setattr(foreign, "INTERIM_SECONDS", 0.0)
    scopes = scopes_fixture(world)
    git = Git(scopes.priv)
    store = foreign.store(git, "pub")
    held = foreign.slot(store)
    sent: list[int] = []
    pulse = foreign.Pulse(lambda: sent.append(1))
    answers: list[foreign.Fetch | None] = []
    assert held.lock.acquire(timeout=5), "the store's lock is free before the test takes it"
    waiting = threading.Thread(target=lambda: answers.append(
        foreign.fetch(git, "pub", scopes.pub_remote.as_posix(), pulse=pulse)))
    waiting.start()
    try:
        waiting.join(0.5)
        assert waiting.is_alive() and not answers, "a fetch of system fetch or sync did not wait for the lock"
        assert sent == [], "an interim answer while the holder received nothing"
        held.received = time.monotonic()
        deadline = time.monotonic() + 10
        while not sent and time.monotonic() < deadline:
            time.sleep(0.05)
        assert sent, "the holder's bytes were not told to the waiting request's pulse"
    finally:
        held.lock.release()
        waiting.join(60)
    assert answers and answers[0] is not None and answers[0].error is None, answers
    assert store_tip(store) is not None, "the fetch ran once the lock was released"
