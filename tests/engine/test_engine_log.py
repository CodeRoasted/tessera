"""Every line of the engine log starts with the UTC time it was written (UG-19.1): `YYYY-MM-DDTHH:MM:SS.mmmZ` and one
space, a traceback's lines included, so a stop, a refusal or a failure can be placed against a client's failure or
another log. The engine runs as its client starts it, its output appended to `$GIT_DIR/tessera/engine.log`."""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from support.builds import engine_stopped
from support.serving import local_clone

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
