"""`--limit SECONDS`: the time a run may take, less than its job's own limit, so that the run ends red in words where the
job would be cancelled in silence (the parts of the three tests workflows). When it is reached, the test that runs
fails, by its name, with the seconds it took and those the tests before it took, and the run ends. Under pytest-xdist
each worker keeps the limit for itself, so the test that each one runs is named, with the seconds of that worker.
The words are written to the run's standard error at once, then given as the test's failure: a test that swallows the
failure, or whose teardown hangs, has still been named. SIGALRM interrupts a blocking call of the main thread, a wait
for a child process included. Windows has no such signal: there a thread writes the words, then raises SIGINT for the main
thread, which ends a sleep or running Python but not a wait for a child process, so that test fails once its wait ends.
"""

from __future__ import annotations

import contextlib
import os
import signal
import threading
import time
from collections.abc import Generator, Iterator

import pytest

from support.stacks import OUTPUT

OPTION = "--limit"
AGAIN_SECONDS = 60
"""A test that swallowed its failure is failed again after as long."""


class Limit:
    def __init__(self, session: pytest.Session, seconds: float):
        self.session, self.seconds = session, seconds
        self.began = self.since = time.monotonic()
        self.nodeid = self.said = ""
        self.over = threading.Event()
        self.stoppable = False
        """Whether a failure raised now is the test's own: in its setup or its call."""

    def words(self) -> str:
        now = time.monotonic()
        if not self.nodeid:
            return f"the run reached its limit of {self.seconds:.0f} s between two tests"
        own, before = now - self.since, self.since - self.began
        after = ("this test alone fills the run: split it in cases, or make it search less" if own > before else
                 "the run holds too many tests: divide them over one more part (SHARDS, or SLOW_SHARDS for the slow ones)")
        return (f"{self.nodeid} still ran when the run reached its limit of {self.seconds:.0f} s: it had taken "
                f"{own:.0f} s, and the tests before it {before:.0f} s\n  next: {after}")

    def say(self) -> None:
        self.said = self.words()
        self.session.shouldfail = self.said.partition("\n")[0]
        os.write(self.session.config.stash[OUTPUT], f"\n=== {self.said}\n".encode("utf-8"))

    def stop(self, *_: object) -> None:
        if self.stoppable:
            pytest.fail(self.said, pytrace=False)

    def reached(self, *_: object) -> None:
        self.say()
        self.stop()

    def watch(self) -> None:
        """The thread that stands for SIGALRM on Windows. `raise_signal`, unlike `interrupt_main`, wakes a `time.sleep`."""
        wait = self.seconds
        while not self.over.wait(wait):
            self.say()
            signal.raise_signal(signal.SIGINT)
            wait = AGAIN_SECONDS

    @contextlib.contextmanager
    def alarm(self) -> Iterator[None]:
        """The main thread stopped in `seconds`, and again each `AGAIN_SECONDS`."""
        if hasattr(signal, "setitimer"):
            before = signal.signal(signal.SIGALRM, self.reached)
            signal.setitimer(signal.ITIMER_REAL, self.seconds, AGAIN_SECONDS)
            try:
                yield
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                signal.signal(signal.SIGALRM, before)
            return
        before = signal.signal(signal.SIGINT, self.stop)
        thread = threading.Thread(target=self.watch, name="limit", daemon=True)
        thread.start()
        try:
            yield
        finally:
            self.over.set()
            thread.join(AGAIN_SECONDS)
            signal.signal(signal.SIGINT, before)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtestloop(self) -> Generator[None, object, object]:
        self.began = time.monotonic()
        with self.alarm():
            return (yield)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item: pytest.Item) -> Generator[None, object, object]:
        self.nodeid, self.since = item.nodeid, time.monotonic()
        try:
            return (yield)
        finally:
            self.nodeid = ""

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_setup(self) -> Generator[None, object, object]:
        return (yield from self.stopped())

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self) -> Generator[None, object, object]:
        return (yield from self.stopped())

    def stopped(self) -> Generator[None, object, object]:
        self.stoppable = True
        try:
            return (yield)
        finally:
            self.stoppable = False


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(OPTION, metavar="SECONDS", type=float, default=None,
                     help="fail the test that runs when the run has taken SECONDS, by its name, and stop there")


def pytest_sessionstart(session: pytest.Session) -> None:
    seconds = session.config.getoption(OPTION)
    if seconds is None or session.config.getoption("dist", "no") != "no":  # pytest-xdist's controller runs no test
        return
    session.config.pluginmanager.register(Limit(session, seconds))
