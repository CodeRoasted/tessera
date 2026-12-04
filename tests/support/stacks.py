"""Every thread's stack, written where the run's reader finds it: into the run's output while a test runs past a bound,
and into a failing test's report. A failure the suite could not reproduce then carries its cause when it recurs: the
thread a test waits on, and what it is waiting for.

The bound is the `thread_stacks_seconds` ini option, `BOUND_SECONDS` unless the command line sets it (`-o`); a test
whose healthy run is longer, such as AC-475's series of hosted mints, states its own with a `thread_stacks_seconds`
mark, which wins over the option. Each time a test (its setup, call and teardown) has run that many more seconds, a
watcher thread writes a header naming the test and the seconds it has run, then every thread's stack, in one write to
the run's standard error: a hang that never ends still writes its stacks before a job's own limit kills it, and one
write keeps a dump whole beside another xdist worker's in a file (a pipe keeps only writes of up to its atomic size,
4 KiB on Linux, whole). A test's waits that end on a timeout fail it: that failure's report carries every thread's
stack at the instant of the failure, the waited-on thread still where it hung.

The watcher is a Python thread: it writes while a hung thread waits in a blocking call (a socket, a lock, a join, a
child process), which releases the interpreter's lock; a C extension that held that lock forever would silence it.
The bound reads no clock that an assertion depends on: it only decides when the stacks are written."""

from __future__ import annotations

import faulthandler
import os
import sys
import tempfile
import threading
from collections.abc import Generator

import pytest

BOUND_OPTION = "thread_stacks_seconds"
BOUND_SECONDS = 600
"""Above the longest healthy test, 322 s for AC-8's under load 12 to 16 on 8 cores (2026-11-04, `--durations`), so a
green run writes no stacks; under the tests job's 45 min limit, so a hang writes them before the job is killed. A
wait that ends on a timeout needs no bound: its failure's report carries the stacks."""

WATCHER_NAME = "thread-stacks watcher"
"""The watcher's thread name, as it appears in the stacks it writes."""

WATCHER_END_SECONDS = 60
"""How long a test's end waits for its watcher, which ends at once unless it is writing a dump: a bound on a defect."""

FAILURE_SECTION = "every thread's stack at the {when} failure"
"""The report section a failing phase carries, `when` its phase (setup, call or teardown)."""

OUTPUT = pytest.StashKey[int]()
"""The run's standard error, a duplicate of `sys.stderr`'s descriptor taken at configuration, before any test, while
pytest's capture is suspended and `sys.stderr` is the stream the process was given: while a test runs, pytest's
capture holds descriptor 2 itself. Under xdist it is the worker's, which the controller's inherits. It is read from
`sys.stderr`, not taken as descriptor 2: on Windows an xdist worker's descriptor 2 is the null device, execnet having
moved the inherited stream to a descriptor of its own, which only `sys.stderr` names (execnet's `init_popen_io`)."""


def every_stack() -> str:
    """Every thread's stack, most recent call first, as `faulthandler` writes them: it needs a file descriptor."""
    with tempfile.TemporaryFile() as dump:
        faulthandler.dump_traceback(file=dump, all_threads=True)
        dump.seek(0)
        return dump.read().decode("utf-8", "replace")


def _watch(nodeid: str, bound: int, ended: threading.Event, out: int) -> None:
    ran = 0
    while not ended.wait(bound):
        ran += bound
        os.write(out, f"\n=== {nodeid} has run {ran} s, past the {bound} s bound; still running, "
                      f"every thread's stack:\n{every_stack()}\n".encode("utf-8"))


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addini(BOUND_OPTION, "Seconds a test runs before every thread's stack is written to the run's standard "
                                "error, and again each time as many more pass", type="int", default=BOUND_SECONDS)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", f"{BOUND_OPTION}(seconds): this test's bound, in place of the "
                                       f"`{BOUND_OPTION}` option, for a test whose healthy run is longer")
    config.stash[OUTPUT] = os.dup(sys.stderr.fileno())


def pytest_unconfigure(config: pytest.Config) -> None:
    """Closes the duplicate `pytest_configure` took: none when another plugin's configuration failed before it ran,
    since pytest still unconfigures every plugin then."""
    output = config.stash.get(OUTPUT, None)
    if output is not None:
        os.close(output)


def bound_of(item: pytest.Item) -> int:
    """The test's bound: its `thread_stacks_seconds` mark's, else the option's."""
    marked = item.get_closest_marker(BOUND_OPTION)
    return int(marked.args[0]) if marked else item.config.getini(BOUND_OPTION)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item: pytest.Item) -> Generator[None, object, object]:
    ended = threading.Event()
    watcher = threading.Thread(target=_watch, name=WATCHER_NAME, daemon=True,
                               args=(item.nodeid, bound_of(item), ended, item.config.stash[OUTPUT]))
    watcher.start()
    try:
        return (yield)
    finally:
        ended.set()
        watcher.join(timeout=WATCHER_END_SECONDS)
        assert not watcher.is_alive(), (
            f"the {WATCHER_NAME} of {item.nodeid} still ran {WATCHER_END_SECONDS} s after the test ended")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Generator[None, pytest.TestReport,
                                                                                         pytest.TestReport]:
    report = yield
    if report.failed:
        report.sections.append((FAILURE_SECTION.format(when=report.when), every_stack()))
    return report
