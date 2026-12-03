"""Proof of support.world's bounded waits: `run_bounded` and `finished`, the bound on every process a test runs and waits
for, `joined` on a thread, and `within` on a read with no timeout of its own. A wait still waiting when its bound runs
out fails the test with a message naming what it waited for, and a process is killed. Determinism: each waits on a pipe
whose write end, or an event that, the test holds unwritten or unset until the bound has run out, so the wait cannot end
before the bound, however short.

Then the scan that keeps them in use: no test file (tests/, its support included) waits with no bound, read from each
file's syntax tree; and each form the scan refuses, planted in a source of its own, is found, and its bounded form is
not."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import threading

import pytest

import support.world as support_world
from support.world import REPO, WAIT_SECONDS, finished, joined, run_bounded, within


def test_a_process_still_running_at_the_bound_fails_the_test_naming_it(tmp_path, monkeypatch):
    monkeypatch.setattr(support_world, "COMMAND_SECONDS", 0.2)
    argv = [sys.executable, "-c", "import sys; sys.stdin.read()"]
    held, written = os.pipe()
    try:
        with pytest.raises(AssertionError) as failed:
            run_bounded(argv, cwd=tmp_path, stdin=held, capture_output=True)
    finally:
        os.close(held)
        os.close(written)
    told = str(failed.value)
    assert told.startswith(f"{' '.join(argv)} in {tmp_path} had not exited 0.2 s after it started"), told


def test_a_process_that_exits_within_the_bound_is_answered_as_subprocess_run_answers_it(tmp_path):
    done = run_bounded([sys.executable, "-c", "print('out')"], cwd=tmp_path, capture_output=True, encoding="utf-8")
    assert (done.returncode, done.stdout) == (0, "out\n")


def test_a_child_still_running_at_the_bound_is_killed_and_fails_the_test_naming_it(tmp_path, monkeypatch):
    monkeypatch.setattr(support_world, "COMMAND_SECONDS", 0.2)
    held, written = os.pipe()
    try:
        child = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=held,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with pytest.raises(AssertionError) as failed:
            finished(child, "the reading child")
    finally:
        os.close(held)
        os.close(written)
    assert str(failed.value).startswith("the reading child had not exited 0.2 s after the test began to wait for it"), \
        str(failed.value)
    assert child.returncode is not None, "the child still runs after its bound"


def test_a_thread_still_running_at_the_bound_fails_the_test_naming_it():
    release = threading.Event()
    thread = threading.Thread(target=release.wait, daemon=True)
    thread.start()
    try:
        with pytest.raises(AssertionError) as failed:
            joined(thread, "the waiting thread", 0.2)
    finally:
        release.set()
        thread.join(timeout=WAIT_SECONDS)
    assert str(failed.value) == "the waiting thread still ran 0.2 s after the test began to wait for it", str(failed.value)


def test_a_read_not_returned_at_the_bound_fails_the_test_naming_it_and_one_that_raises_raises():
    held, written = os.pipe()
    reading = os.fdopen(held, "rb")
    try:
        with pytest.raises(AssertionError) as failed:
            within(reading.readline, "line from the pipe", 0.2)
    finally:
        os.close(written)
    assert str(failed.value) == "no line from the pipe within 0.2 s", str(failed.value)
    assert within(reading.readline, "end of the pipe") == b""
    reading.close()
    with pytest.raises(ValueError):
        within(reading.readline, "line from a closed file")


# -- every wait in a test file is bounded ------------------------------------------------------------------------------

PROCESS_CALLS = {"run", "call", "check_call", "check_output"}
"""The `subprocess` functions that wait for the process they start."""
WAITS = {"join", "wait", "communicate", "get", "acquire"}
"""Calls that block until another thread or process acts, unbounded when given no timeout: `Thread.join`,
`Event.wait`, `Barrier.wait`, `Popen.wait`, `Popen.communicate`, `Queue.get`, `Lock.acquire`. Each one's first positional
argument is its timeout, except `communicate`'s, its input; a string's `join` always takes one, and is never matched."""
PIPE_READS = {"read", "readline", "readlines"}
"""A child's `stdout` or `stderr` read in place: it ends only when every holder of the pipe's write end closes it."""


def unbounded_waits(source: str) -> list[tuple[int, str]]:
    """The line and text of every wait in `source` with no bound: a `subprocess` run with no `timeout`, a wait of
    `WAITS` with neither a timeout argument nor `timeout=`, a `wait_for` with no timeout, and a read of a child's pipe
    in place (`within` reads one with a bound)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        name, owner, keywords = node.func.attr, node.func.value, {keyword.arg for keyword in node.keywords}
        if "timeout" in keywords:
            continue
        unbounded = ((name in PROCESS_CALLS and isinstance(owner, ast.Name) and owner.id == "subprocess")
                     or (name in WAITS and not (node.args and name != "communicate"))
                     or (name == "wait_for" and len(node.args) < 2)
                     or (name in PIPE_READS and isinstance(owner, ast.Attribute) and owner.attr in ("stdout", "stderr")))
        if unbounded:
            found.append((node.lineno, ast.unparse(node)))
    return found


def test_every_wait_in_the_test_files_has_a_bound():
    found = [f"{path.relative_to(REPO).as_posix()}:{line}: {text}" for path in sorted((REPO / "tests").rglob("*.py"))
             for line, text in unbounded_waits(path.read_text("utf-8"))]
    assert found == [], "waits with no bound, each of which hangs the suite instead of failing it:\n" + "\n".join(found)


PLANTED = [
    ("subprocess.run(['git', 'status'], check=True)", "subprocess.run(['git', 'status'], check=True, timeout=60)"),
    ("thread.join()", "thread.join(timeout=60)"),
    ("released.wait()", "released.wait(60)"),
    ("proc.communicate(b'input')", "proc.communicate(b'input', timeout=60)"),
    ("incoming.get()", "incoming.get(timeout=60)"),
    ("lock.acquire()", "lock.acquire(timeout=60)"),
    ("ready.wait_for(lambda: done)", "ready.wait_for(lambda: done, 60)"),
    ("proc.stderr.read()", "within(proc.stderr.read, 'error stream')"),
    ("proc.stdout.readline()", "within(proc.stdout.readline, 'line')"),
]


@pytest.mark.parametrize("unbounded, bounded", PLANTED, ids=[pair[0].split("(")[0] for pair in PLANTED])
def test_the_scan_finds_each_unbounded_wait_and_passes_its_bounded_form(unbounded, bounded):
    assert [line for line, _ in unbounded_waits(f"x = 1\n{unbounded}\n")] == [2], unbounded
    assert unbounded_waits(f"{bounded}\n") == [], bounded
    assert unbounded_waits("', '.join(names)\n") == []
