"""Proof of support.limit: a run that reaches its `--limit` ends red with the name and the seconds of the test that
ran, whether that test waits in its call, in its setup, or swallows the failure, and starts no other test; under
pytest-xdist, the test of each worker is named; a run under its limit is untouched. Each case runs pytest on a small file of its own."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time

import pytest

from support.world import REPO, write_lf

PLUGINS = """
import sys
sys.path.insert(0, {tests!r})
from support.stacks import pytest_addoption, pytest_configure, pytest_unconfigure
pytest_plugins = ["support.limit"]
"""


def run(tmp_path, body: str, *args: str) -> tuple[int, str, str, float]:
    write_lf(tmp_path / "conftest.py", PLUGINS.format(tests=str(REPO / "tests")))
    write_lf(tmp_path / "test_it.py", f"import subprocess, time, pytest\n\n{body}")
    began = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args, "test_it.py"],
                          cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    return done.returncode, done.stdout, done.stderr, time.monotonic() - began


WAITS = "time.sleep(60)" if sys.platform == "win32" else "subprocess.run(['sleep', '60'])"
"""Windows ends no wait for a child process: `test_a_wait_that_nothing_ends_is_named_at_once`."""
AFTER = "\n\ndef test_after():\n    pass\n"


@pytest.mark.parametrize("body", [
    f"def test_long():\n    {WAITS}{AFTER}",
    f"@pytest.fixture\ndef slow():\n    {WAITS}\n\n\ndef test_long(slow):\n    pass{AFTER}",
], ids=["call", "setup"])
def test_the_test_that_fills_the_run_fails_by_its_name_and_no_other_starts(tmp_path, body):
    code, out, err, took = run(tmp_path, body, "--limit", "2")
    assert code == 1 and took < 50, out + err
    said = "test_it.py::test_long still ran when the run reached its limit of 2 s: it had taken 2 s, and the tests before it 0 s"
    assert said in out and said in err, out + err
    assert "next: this test alone fills the run: split it in cases" in out, out
    assert "passed" not in out, out


def test_a_run_of_too_many_tests_says_so(tmp_path):
    body = f"def test_before():\n    time.sleep(2)\n\n\ndef test_long():\n    {WAITS}\n"
    code, out, err, _ = run(tmp_path, body, "--limit", "3")
    assert code == 1 and "next: the run holds too many tests" in out, out + err


def test_a_test_that_swallows_its_failure_is_named_and_the_run_stops(tmp_path):
    body = f"def test_long():\n    try:\n        time.sleep(60)\n    except BaseException:\n        pass{AFTER}"
    code, out, err, took = run(tmp_path, body, "--limit", "2")
    assert code != 0 and took < 50 and "test_it.py::test_long still ran" in err, out + err
    assert "1 passed" in out, "the test after it ran"


def test_a_wait_that_nothing_ends_is_named_at_once_and_fails_once_it_ends(tmp_path):
    """The way of Windows, read on every system: the words come from another thread, whatever the test waits for."""
    body = ("import signal, support.limit\nsupport.limit.signal = type('Bare', (), {name: getattr(signal, name) for name in "
            "('SIGINT', 'signal', 'raise_signal')})\n\n\n"
            "def test_long():\n    subprocess.run([sys.executable, '-c', 'import time; time.sleep(8)'])\n"
            f"    print('its wait is over')\n    time.sleep(1)\n{AFTER}")
    code, out, err, took = run(tmp_path, f"import sys\n{body}", "--limit", "2")
    assert code == 1 and 8 <= took < 50 and "1 failed" in out and "passed" not in out, out + err
    assert "test_it.py::test_long still ran when the run reached its limit of 2 s: it had taken 2 s" in err, out + err


def test_a_run_under_its_limit_is_untouched(tmp_path):
    code, out, err, _ = run(tmp_path, "def test_short():\n    pass\n", "--limit", "60")
    assert code == 0 and "1 passed" in out and "limit" not in out + err, out + err


def test_in_a_parallel_run_the_test_of_each_worker_is_named_and_the_run_stops(tmp_path):
    body = f"@pytest.mark.parametrize('n', range(4))\ndef test_long(n):\n    {WAITS}\n"
    code, out, err, took = run(tmp_path, body, "--limit", "2", "-n", "2", "--dist", "worksteal")
    assert code != 0 and took < 50, out + err
    named = set(re.findall(r"^(test_it\.py::test_long\[\d\]) still ran when the run reached its limit of 2 s", out, re.M))
    assert len(named) == 2 and "2 failed in" in out, "one test of each worker, and no other started: " + out
    assert all(f"=== {name} still ran" in err for name in named), err


def test_a_parallel_run_under_its_limit_is_untouched(tmp_path):
    code, out, err, _ = run(tmp_path, "def test_short():\n    pass\n", "--limit", "60", "-n", "2")
    assert code == 0 and "1 passed" in out and "limit" not in out + err, out + err
