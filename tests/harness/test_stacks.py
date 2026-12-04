"""Proof of support.stacks: a test that runs past the bound writes every thread's stack into the run's output while it
still runs, the hung thread's frame among them, and a failing test's report carries every thread's stack at the
failure. Each runs a pytest of its own over a file of deliberate tests, with the suite's hooks (`-p support.stacks`) and
a bound of one second, serially, on one pytest-xdist worker, as the suite runs, and serially with standard error moved
off descriptor 2, as an xdist worker on Windows has it. A test's own `thread_stacks_seconds` mark is its bound in place
of the option, and a run whose configuration failed before the hooks' own ends on that failure alone.

Determinism: no assertion depends on how long anything takes. The deliberately hung thread waits on a connection this
test holds, and is released only once its frame has been read from the run's standard error; the bound decides only
when that happens. The inner test's own receive timeout ends a run whose stacks never come, so a broken instrument
fails this test instead of hanging it. Every wait on the inner run (its connection, its next line, the end of its
error stream) is bounded by one deadline, `COMMAND_SECONDS` after its start: each waits on the progress of a whole
pytest run, its start, collection or end, which is a command's length and no event of `WAIT_SECONDS`."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support import stacks
from support.world import COMMAND_SECONDS, REPO, WAIT_SECONDS, WINDOWS_ENVIRONMENT, within, write_lf

DELIBERATE = '''\
import os
import socket
import threading

import pytest


def the_hung_frame(port):
    with socket.create_connection(("127.0.0.1", port), timeout=60) as connection:
        assert connection.recv(1) == b""


def test_hangs_until_released():
    hung = threading.Thread(target=the_hung_frame, args=(int(os.environ["RELEASE_PORT"]),))
    hung.start()
    hung.join()


def the_blocked_frame(released):
    released.wait()


@pytest.fixture
def blocked():
    released = threading.Event()
    thread = threading.Thread(target=the_blocked_frame, args=(released,))
    thread.start()
    yield
    released.set()
    thread.join()


def test_fails_while_a_thread_waits(blocked):
    assert False, "failed on purpose"
'''

HEADER = "=== test_deliberate.py::test_hangs_until_released has run "

STDERR_OFF_DESCRIPTOR_2 = """\
import os
import sys

import pytest

sys.stderr = os.fdopen(os.dup(2), "w", 1)
null = os.open(os.devnull, os.O_WRONLY)
os.dup2(null, 2)
os.close(null)
sys.exit(pytest.main(sys.argv[1:]))
"""
"""A pytest run whose standard error is `sys.stderr` alone, its descriptor 2 the null device: how execnet starts an
xdist worker on Windows (`init_popen_io`), here on any OS."""


@pytest.mark.parametrize("launch, workers", [(["-m", "pytest"], []), (["-m", "pytest"], ["-n", "1"]),
                                             (["-c", STDERR_OFF_DESCRIPTOR_2], [])],
                         ids=["serial", "xdist", "stderr-off-descriptor-2"])
def test_a_test_past_the_bound_writes_the_hung_frame_and_a_failure_carries_every_stack(tmp_path: Path, launch,
                                                                                         workers):
    write_lf(tmp_path / "pytest.ini", "[pytest]\n")
    write_lf(tmp_path / "test_deliberate.py", DELIBERATE)
    report = tmp_path / "report.txt"
    deadline = time.monotonic() + COMMAND_SECONDS

    def left() -> float:
        """What remains of the inner run's bound: a bound on a defect, never a condition of a pass."""
        return max(deadline - time.monotonic(), 0.0)

    with socket.create_server(("127.0.0.1", 0)) as listener, report.open("wb") as out:
        env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO / "tests"), "LANG": "C.UTF-8", "PYTHONUTF8": "1",
               "RELEASE_PORT": str(listener.getsockname()[1]),
               **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
        proc = subprocess.Popen([sys.executable, *launch, "-p", "support.stacks", "-p", "no:cacheprovider",
                                 "-o", f"{stacks.BOUND_OPTION}=1", *workers, "test_deliberate.py"],
                                cwd=tmp_path, env=env, stdout=out, stderr=subprocess.PIPE)
        try:
            listener.settimeout(left())
            connection, _ = listener.accept()
            written = [b""]
            while b" in the_hung_frame" not in written[-1]:
                written.append(within(proc.stderr.readline, "line of the run's error stream", left()))
                assert written[-1], f"the run ended without the hung frame: {b''.join(written)!r}"
            connection.close()
            written.append(within(proc.stderr.read, "end of the run's error stream", left()))
            assert proc.wait(timeout=WAIT_SECONDS) == 1
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=WAIT_SECONDS)
            proc.stderr.close()
    while_hung = b"".join(written).decode("utf-8")
    assert f"\n{HEADER}1 s, past the 1 s bound; still running, every thread's stack:\n" in while_hung, while_hung
    output = report.read_text("utf-8")
    assert "1 failed, 1 passed" in output, output
    section = output.partition(f" {stacks.FAILURE_SECTION.format(when='call')} ")[2]
    assert " in the_blocked_frame\n" in section, output


def test_the_suite_runs_these_hooks_under_the_stated_bound(pytestconfig):
    """The suite's conftest registers the hooks the runs above load with `-p`, and nothing overrides the bound."""
    hook = pytestconfig.pluginmanager.hook
    for name, function in (("pytest_runtest_protocol", stacks.pytest_runtest_protocol),
                           ("pytest_runtest_makereport", stacks.pytest_runtest_makereport)):
        assert function in [impl.function for impl in getattr(hook, name).get_hookimpls()], name
    assert pytestconfig.getini(stacks.BOUND_OPTION) == stacks.BOUND_SECONDS


MARKED = '''\
import os
import socket
import threading

import pytest


def the_hung_frame(port):
    with socket.create_connection(("127.0.0.1", port), timeout=60) as connection:
        assert connection.recv(1) == b""


@pytest.mark.thread_stacks_seconds(1)
def test_hangs_under_its_own_bound():
    hung = threading.Thread(target=the_hung_frame, args=(int(os.environ["RELEASE_PORT"]),))
    hung.start()
    hung.join()
'''


def test_a_test_s_own_mark_is_its_bound_in_place_of_the_option(tmp_path: Path):
    """A test marked `thread_stacks_seconds(1)` in a run whose option is 3600 s writes its hung frame under the 1 s
    bound: the mark wins over the option, as AC-475's hosted test needs, whose healthy run is past the suite's bound.
    The inner test's own receive timeout ends a run whose stacks never come, so a mark the hooks ignore fails this
    test instead of hanging it."""
    write_lf(tmp_path / "pytest.ini", "[pytest]\n")
    write_lf(tmp_path / "test_marked.py", MARKED)
    deadline = time.monotonic() + COMMAND_SECONDS

    def left() -> float:
        """What remains of the inner run's bound: a bound on a defect, never a condition of a pass."""
        return max(deadline - time.monotonic(), 0.0)

    with socket.create_server(("127.0.0.1", 0)) as listener:
        env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO / "tests"), "LANG": "C.UTF-8", "PYTHONUTF8": "1",
               "RELEASE_PORT": str(listener.getsockname()[1]),
               **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
        proc = subprocess.Popen([sys.executable, "-m", "pytest", "-p", "support.stacks", "-p", "no:cacheprovider",
                                 "-o", f"{stacks.BOUND_OPTION}=3600", "test_marked.py"],
                                cwd=tmp_path, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            listener.settimeout(left())
            connection, _ = listener.accept()
            written = [b""]
            while b" in the_hung_frame" not in written[-1]:
                written.append(within(proc.stderr.readline, "line of the run's error stream", left()))
                assert written[-1], f"the run ended without the hung frame: {b''.join(written)!r}"
            connection.close()
            out = within(proc.stdout.read, "end of the run's output", left())
            assert proc.wait(timeout=WAIT_SECONDS) == 0, out
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=WAIT_SECONDS)
            proc.stdout.close()
            proc.stderr.close()
    while_hung = b"".join(written).decode("utf-8")
    header = "=== test_marked.py::test_hangs_under_its_own_bound has run 1 s, past the 1 s bound; still running"
    assert f"\n{header}" in while_hung, while_hung


FAILING_CONFIGURE = '''\
import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    raise RuntimeError("this configuration failed on purpose")
'''


def test_a_run_whose_configuration_failed_before_the_hooks_ends_on_that_failure_alone(tmp_path: Path):
    """When another plugin's `pytest_configure` fails before `support.stacks`'s runs, pytest still unconfigures every
    plugin: the run reports the first failure, and `support.stacks` adds no `KeyError` of its own for the descriptor it
    never took."""
    write_lf(tmp_path / "pytest.ini", "[pytest]\n")
    write_lf(tmp_path / "failing_configure.py", FAILING_CONFIGURE)
    write_lf(tmp_path / "test_nothing.py", "def test_nothing():\n    pass\n")
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(tmp_path), str(REPO / "tests")]),
           "LANG": "C.UTF-8", "PYTHONUTF8": "1",
           **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
    ran = subprocess.run([sys.executable, "-m", "pytest", "-p", "support.stacks", "-p", "failing_configure",
                          "-p", "no:cacheprovider", "test_nothing.py"],
                         cwd=tmp_path, env=env, capture_output=True, encoding="utf-8", timeout=COMMAND_SECONDS)
    told = ran.stdout + ran.stderr
    assert ran.returncode != 0 and "this configuration failed on purpose" in told, told
    assert "KeyError" not in told, told
