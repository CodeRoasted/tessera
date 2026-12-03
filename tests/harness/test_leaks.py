"""Proof of the session's leak check (`nothing_left_open` in tests/conftest.py, `support.leaks`): a session whose test
leaves a thread alive, or a descriptor open on a clone's engine lock, fails, the check naming the thread and the
descriptor; a session whose test closes and joins what it opened passes. Each case runs a pytest of its own, with the
suite's conftest (`-p conftest`), over one probe: the leaking ones are deliberately leaking copies of what the check was
written against, a fake that unlocks its engine lock without closing it and a watch thread no one ends.

Determinism: the leaking thread waits on an event no one sets and the leaking descriptor is never closed, so each is
still there when the check reads it, whatever the machine's speed; no clock, no network, no randomness. The inner run's
temporary directories live under this test's own (`--basetemp`), so it never prunes the outer run's."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from support.leaks import DESCRIPTORS
from support.world import REPO, SRC, WINDOWS_ENVIRONMENT, write_lf

PROBE = '''\
import os
import threading

from tessr.foundation.lock import open_lock, try_lock, unlock

NEVER = threading.Event()


def watch_connections():
    NEVER.wait()


def test_probe(tmp_path):
    lock = tmp_path / "repo/.git/tessera/engine.lock"
    lock.parent.mkdir(parents=True)
    fd = open_lock(lock)
    assert try_lock(fd)
    watch = threading.Thread(target=watch_connections, daemon=True)
    watch.start()
    unlock(fd)
    if {closes}:
        os.close(fd)
    if {joins}:
        NEVER.set()
        watch.join()
'''


def session(tmp_path: Path, closes: bool, joins: bool) -> subprocess.CompletedProcess:
    run = tmp_path / "run"
    run.mkdir()
    write_lf(run / "pytest.ini", "[pytest]\n")
    write_lf(run / "test_probe.py", PROBE.format(closes=closes, joins=joins))
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(REPO / "tests"), str(SRC)]),
           "LANG": "C.UTF-8", "PYTHONUTF8": "1", "HOME": str(tmp_path / "home"), "GIT_TERMINAL_PROMPT": "0",
           **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", "-p", "no:cacheprovider", "-n", "0",
                           f"--basetemp={tmp_path / 'basetemp'}", "test_probe.py"],
                          cwd=run, env=env, capture_output=True, encoding="utf-8", timeout=300)


def test_a_session_that_closes_and_joins_what_it_opened_passes(tmp_path: Path):
    proc = session(tmp_path, closes=True, joins=True)
    assert proc.returncode == 0 and "1 passed" in proc.stdout, f"exit {proc.returncode}\n{proc.stdout}{proc.stderr}"


def test_a_thread_left_alive_fails_the_session_by_name(tmp_path: Path):
    proc = session(tmp_path, closes=True, joins=False)
    assert proc.returncode == 1, f"exit {proc.returncode}\n{proc.stdout}{proc.stderr}"
    assert re.search(r"left 1 threads alive: \['Thread-\d+ \(watch_connections\)'\]", proc.stdout), proc.stdout
    assert "and 0 descriptors open" in proc.stdout, proc.stdout


@pytest.mark.skipif(not DESCRIPTORS.is_dir(), reason="the process's descriptors are read from Linux's /proc/self/fd")
def test_a_descriptor_left_open_on_an_engine_lock_fails_the_session_by_path(tmp_path: Path):
    proc = session(tmp_path, closes=False, joins=True)
    assert proc.returncode == 1, f"exit {proc.returncode}\n{proc.stdout}{proc.stderr}"
    assert "left 0 threads alive: []; and 1 descriptors open" in proc.stdout, proc.stdout
    assert "test_probe0/repo/.git/tessera/engine.lock']" in proc.stdout, proc.stdout
