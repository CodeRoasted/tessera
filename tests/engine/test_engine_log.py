"""Every line of the engine log starts with the UTC time it was written: `YYYY-MM-DDTHH:MM:SS.mmmZ` and one
space, a traceback's lines included, so a stop, a refusal or a failure can be placed against a client's failure or
another log. The engine runs as its client starts it, its output appended to `$GIT_DIR/tessera/engine.log`."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from support.builds import engine_stopped
from support.serving import local_clone
from support.world import WAIT_SECONDS, path_first, write_sitecustomize
from tessr.doors.client import Client

STAMPED = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z) (.*)")
"""A line of the engine log: its UTC time to the millisecond, one space, what the engine wrote."""


def _now_to_the_millisecond() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def _stamped_lines(log: Path, since: datetime, until: datetime) -> list[str]:
    """Every line of `log`, each asserted to start with a stamp no earlier than `since` and no later than `until`;
    what the engine wrote on each, the stamp removed."""
    text = log.read_text("utf-8", errors="replace")
    assert text.endswith("\n"), f"the engine log does not end with a whole line:\n{text}"
    written = []
    for number, line in enumerate(text.split("\n")[:-1], start=1):
        matched = STAMPED.fullmatch(line)
        assert matched, f"line {number} of the engine log does not start with its UTC time and a space: {line!r}\n{text}"
        at = datetime.strptime(matched.group(1), "%Y-%m-%dT%H:%M:%S.%f%z")
        assert since <= at <= until, (
            f"line {number} is stamped {matched.group(1)}, outside the {since.isoformat()} to {until.isoformat()} "
            f"the test ran: {line!r}")
        written.append(matched.group(2))
    return written


def test_every_line_of_the_engine_log_after_a_start_a_request_and_a_stop_starts_with_its_utc_time(world):
    repo = local_clone(world)
    since = _now_to_the_millisecond()
    served = world.tessr(repo, "status")
    assert served.code == 0, served.err
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    until = datetime.now(timezone.utc)
    assert engine_stopped(repo), "the engine still holds its lock after tessr system engine stop"
    written = _stamped_lines(repo / ".git/tessera/engine.log", since, until)
    stop = re.compile(r"tessr engine \d+: stopping, asked by a client of build ([0-9a-f]{64}); this engine is of "
                      r"build \1, the package on disk of build \1")
    stops = [line for line in written if "stopping" in line]
    assert len(stops) == 1 and stop.fullmatch(stops[0]), (
        f"the log holds no one stop line with no time beside its stamp (UG-21.3): {stops}")


def test_each_line_of_a_traceback_in_the_engine_log_starts_with_its_utc_time(world):
    """An engine that fails at its start (its `--repo` a directory that is no git clone) writes its traceback to the
    log; each of its lines is a line of the log, and stamped."""
    repo = local_clone(world)
    log = repo / ".git/tessera/engine.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    elsewhere = world.root / "no-clone"
    elsewhere.mkdir()
    since = _now_to_the_millisecond()
    with open(log, "ab") as appended:
        engine = subprocess.run([sys.executable, "-m", "tessr.engine.engine", "--repo", str(elsewhere)], cwd=elsewhere,
                                env=world.env, stdin=subprocess.DEVNULL, stdout=appended, stderr=appended, timeout=60)
    until = datetime.now(timezone.utc)
    assert engine.returncode == 1, f"the engine exited {engine.returncode}:\n{log.read_text('utf-8', 'replace')}"
    written = _stamped_lines(log, since, until)
    assert written[0] == "Traceback (most recent call last):" and \
        any(line.startswith("tessr.foundation.errors.TesseraError: ") for line in written), (
        f"the log holds no whole traceback of the start's failure: {written}")
    assert len(written) > 2, f"the traceback is one line: {written}"


OVERLAP_ENV = "TESSR_TEST_OVERLAPPING_STARTS"
OVERLAPPING_STARTS = """
import os, sys, time
_marks = os.environ.get("TESSR_TEST_OVERLAPPING_STARTS")
if _marks and "tessr.engine.engine" in sys.orig_argv:
    os.close(os.open(os.path.join(_marks, f"{os.getpid()}.started"), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    _bound = time.monotonic() + 60
    while sum(name.endswith(".started") for name in os.listdir(_marks)) < 2 and time.monotonic() < _bound:
        time.sleep(0.01)
    sys.stderr.write(f"start {os.getpid()} reports\\n")
    sys.stderr.flush()
    os.close(os.open(os.path.join(_marks, f"{os.getpid()}.reported"), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    os._exit(1)
"""
"""A `sitecustomize` under which an engine, before its module is imported, records its start in `OVERLAP_ENV`'s
directory, holds its one line of report until two starts are recorded, writes it to its standard error, the engine log
its client opened for it, records that it wrote, and exits. Every other process starts as it would."""


def test_each_start_reaches_the_engine_log_when_two_starts_overlap(world, monkeypatch):
    """Two engines the client starts one after the other (`Client._start`), the first silent until the second is
    started, so the log is opened for both before either writes, as a start that takes longer than the client's wait
    before the next makes it: each one's report is in the log. Hosted windows-2025 run 50361453360 (part 6,
    2026-12-18): AC-183's log held 6 start failures of 7, whole, the seventh lost where another landed."""
    repo = local_clone(world)
    shim = world.root / "overlapping-starts"
    write_sitecustomize(shim, OVERLAPPING_STARTS)
    marks = world.root / "starts"
    marks.mkdir()
    monkeypatch.setenv("PYTHONPATH", path_first(shim, os.environ["PYTHONPATH"]))
    monkeypatch.setenv(OVERLAP_ENV, str(marks))
    client = Client(repo)
    client._start()
    client._start()
    deadline = time.monotonic() + WAIT_SECONDS
    while len(list(marks.glob("*.reported"))) < 2:
        assert time.monotonic() < deadline, f"the two engines had not both reported within {WAIT_SECONDS:g} s: " \
                                            f"{sorted(path.name for path in marks.iterdir())}"
        time.sleep(0.01)
    started = sorted(path.stem for path in marks.glob("*.started"))
    log = (repo / ".git/tessera/engine.log").read_text("utf-8", "replace")
    lost = [pid for pid in started if f"start {pid} reports\n" not in log]
    assert len(started) == 2 and lost == [], f"starts {started}, the reports of {lost} not in the engine log:\n{log}"
