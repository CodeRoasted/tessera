"""`--limit SECONDS`: the time a run may take, less than its job's own limit, so that the run ends red in words where the
job would be cancelled in silence (the parts of .github/workflows/tests.yml). When it is reached, the test that runs
fails, by its name, with the seconds it took and those the tests before it took, and the run ends. Under pytest-xdist
each worker keeps the limit for itself, so the test that each one runs is named, with the seconds of that worker.
The words are written to the run's standard error at once, then given as the test's failure: a test that swallows the
failure, or whose teardown hangs, has still been named. SIGALRM interrupts a blocking call of the main thread, a wait
for a child process included; Windows has no such signal, and the option is refused there."""

from __future__ import annotations

import os
import signal
import time
from collections.abc import Generator

import pytest

from support.stacks import OUTPUT

OPTION = "--limit"
AGAIN_SECONDS = 60
"""A test that swallowed its failure is failed again after as long."""


class Limit:
    def __init__(self, session: pytest.Session, seconds: float):
        self.session, self.seconds = session, seconds
        self.began = self.since = time.monotonic()
        self.nodeid = ""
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

    def reached(self, *_: object) -> None:
        words = self.words()
        self.session.shouldfail = words.partition("\n")[0]
        os.write(self.session.config.stash[OUTPUT], f"\n=== {words}\n".encode("utf-8"))
        if self.stoppable:
            pytest.fail(words, pytrace=False)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtestloop(self) -> Generator[None, object, object]:
        self.began = time.monotonic()
        before = signal.signal(signal.SIGALRM, self.reached)
        signal.setitimer(signal.ITIMER_REAL, self.seconds, AGAIN_SECONDS)
        try:
            return (yield)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, before)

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
    if not hasattr(signal, "setitimer"):
        raise pytest.UsageError(f"{OPTION} needs a system with SIGALRM")
    session.config.pluginmanager.register(Limit(session, seconds))
