"""AC-281, the engine log's half (UG-21.3, UG-19.4): every count in a line of the engine log takes its noun, and the verb
that noun governs, in the singular when it is 1 and in the plural otherwise. Each line is driven at 1 and at 2: the
limits' thread count, the accepting-again line, the count line of shortages, the unadmitted closures, and the start
line's workers and CPUs. The clock is the test's own (`time.monotonic` replaced); no wall clock decides a line."""

from __future__ import annotations

import os
import socket
import sys

import pytest

from support.identity import fixture
from support.limited import limited_engine, log_lines
from tessr.engine import connections, limits
from tessr.engine.limits import DESCRIPTORS, Refusal, Shortages

linux = pytest.mark.skipif(sys.platform != "linux", reason="the CPU affinity is Linux's here")
EMFILE = Refusal(DESCRIPTORS, "[Errno 24] Too many open files", "EMFILE")


def logged(capsys) -> list[str]:
    return capsys.readouterr().err.splitlines()


@pytest.fixture
def clock(monkeypatch):
    now = [5000.0]
    monkeypatch.setattr(limits.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(connections.time, "monotonic", lambda: now[0])
    return now


@pytest.mark.parametrize("count, words", [(1, "1 thread"), (2, "2 threads")])
def test_ac281_the_limits_name_their_threads(monkeypatch, count, words):
    """After the open-file limit, or alone on Windows, where no open-file limit is read."""
    monkeypatch.setattr(limits.threading, "active_count", lambda: count)
    named = limits.limits()
    assert named == words if os.name == "nt" else named.startswith("open-file limit ") and named.endswith(f"; {words}"), \
        named


@pytest.mark.parametrize("count, words", [(1, ", 1 connection refused meanwhile"),
                                          (2, ", 2 connections refused meanwhile")])
def test_ac281_the_accepting_again_line(clock, capsys, count, words):
    shortages = Shortages(0.1)
    capsys.readouterr()
    for _ in range(count):
        shortages.refused(EMFILE, "accept")
    clock[0] += 1
    shortages.succeeded("accept")
    lines = logged(capsys)
    assert len(lines) == 2 and lines[1].endswith(words), lines


@pytest.mark.parametrize("count, words", [
    (1, " 1 more shortage in the last 60 s, 1 connection refused in them (out of descriptors)"),
    (2, " 2 more shortages in the last 60 s, 2 connections refused in them (out of descriptors)")])
def test_ac281_the_count_line_of_shortages(clock, capsys, count, words):
    """The first shortage writes its own two lines; `count` more, each of one refusal, begin within the minute after
    and are counted, then written by the watch 60 s after the accepting-again line."""
    shortages = Shortages(0.1)
    shortages.refused(EMFILE, "accept")
    shortages.succeeded("accept")
    capsys.readouterr()
    written = clock[0]
    for _ in range(count):
        clock[0] += 1
        shortages.refused(EMFILE, "accept")
        shortages.succeeded("accept")
    clock[0] = written + 60
    shortages.watch()
    lines = logged(capsys)
    assert len(lines) == 1 and lines[0] == f"tessr engine {os.getpid()}:{words}", lines


@pytest.mark.parametrize("count, words", [
    (1, "1 unadmitted connection closed in the last 60 s (0 past the head deadline, 0 over the head size, 0 given way, "
        "1 gone before its refusal, 0 at the stop)"),
    (2, "2 unadmitted connections closed in the last 60 s (0 past the head deadline, 0 over the head size, 0 given way, "
        "2 gone before their refusal, 0 at the stop)")])
def test_ac281_the_unadmitted_closures(clock, capsys, count, words):
    """The total and each reason's count agree with their words; `gone before its refusal` for one connection is the
    wording of 36338626, which the contract leaves to the code (AC-281 names no reason)."""
    held = connections.Connections(connections.Capacity(16, 1024, 1, 1))
    capsys.readouterr()
    for _ in range(count):
        with socket.socket() as sock:
            held.gone(connections.Connection(sock, clock[0]))
    held.watch()
    assert logged(capsys) == [f"tessr engine {os.getpid()}: {words}"]


@linux
@pytest.mark.parametrize("count, words", [(1, ", 1 worker for 1 CPU)"), (2, ", 2 workers for 2 CPUs)")])
def test_ac281_the_start_line_names_its_workers_and_cpus(world, count, words):
    available = sorted(os.sched_getaffinity(0))
    if len(available) < count:
        pytest.skip(f"this machine gives the tests {len(available)} CPU, the case restricts the engine to {count}")
    repo = fixture(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    engine, _ = limited_engine(world, repo, None, set(available[:count]))
    try:
        [start] = [line for line in log_lines(repo) if line.startswith(f"tessr engine {engine.pid}: serving at most")]
        assert start.endswith(words), start
    finally:
        engine.terminate()
        engine.wait(timeout=30)
