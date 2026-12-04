"""AC-475: a mint in daily use against a hosted remote takes at most 2.5 s at the median, in a clone that holds the
Ledger's head, measured with the setup the User guide recommends, the plain-HTTPS figure reported beside it.

It runs only where `TESSR_HOSTED_REMOTE` names the HTTPS URL of an empty repository on a hosted git service, made for
the test, that this machine's git pushes to through its credential helper: every git and `tessr` process runs with
the environment that launched the suite (`launcher_environment`), never the suite's sandbox of this process, so the
credential helper is the user's. It skips, saying why, when the variable is unset, when `git ls-remote` of the remote
does not answer within 10 s or exits non-zero (naming the exit and git's last line), when the median of five TCP
connections to the remote's host exceeds 50 ms, and when git is older than 2.46, which `http.proactiveAuth` needs. It
deletes nothing on the hosted service. A run that skipped measured nothing: the figure of record is the lines a run
printed.

A healthy run takes about 11 minutes, 80 pauses of 5 s and 82 mints, past the suite's bound for writing every thread's
stack (`support.stacks`): the test states its own bound, `STACKS_SECONDS`."""

from __future__ import annotations

import math
import os
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from support.world import SRC, run_bounded

HOSTED = "TESSR_HOSTED_REMOTE"
SERIES = 40
PAUSE_SECONDS = 5.0
BUDGET_MS = 2500.0
NEAR_MS = 50.0
ANSWER_SECONDS = 10.0
PROACTIVE = (2, 46)
"""The first git that reads `http.proactiveAuth`."""
MINT_HEALTHY_SECONDS = 10
"""Four times the budget: a mint that runs longer is a defect, worth every thread's stack."""
STACKS_SECONDS = (2 + 2 * SERIES) * (int(PAUSE_SECONDS) + MINT_HEALTHY_SECONDS)
"""Past the longest healthy run, 82 mints each after its pause, so a passing run writes no stacks, while a hung one
still writes them (`support.stacks`)."""


def nearest_rank(ordered: list[float], fraction: float) -> float:
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def connect_ms(host: str, port: int) -> float:
    started = time.monotonic()
    with socket.create_connection((host, port), timeout=ANSWER_SECONDS):
        return (time.monotonic() - started) * 1000


def git_version(env: dict[str, str], cwd: Path) -> tuple[str, tuple[int, int]]:
    text = run_bounded(["git", "--version"], cwd=cwd, env=env, capture_output=True, encoding="utf-8",
                          check=True).stdout.strip()
    major, minor = (int(part) for part in text.split()[2].split(".")[:2])
    return text, (major, minor)


@pytest.mark.thread_stacks_seconds(STACKS_SECONDS)
def test_ac475_a_mint_against_a_hosted_remote_takes_at_most_2_5_s_at_the_median(tmp_path, launcher_environment):
    url = os.environ.get(HOSTED)
    if not url:
        pytest.skip(f"{HOSTED} is unset: there is no hosted remote to measure against")
    env = {**launcher_environment,
           "PYTHONPATH": os.pathsep.join([str(SRC), *filter(None, [launcher_environment.get("PYTHONPATH")])])}
    try:
        listed = subprocess.run(["git", "ls-remote", url], cwd=tmp_path, env=env, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=ANSWER_SECONDS)
    except subprocess.TimeoutExpired:
        pytest.skip(f"{url} does not answer git ls-remote within {ANSWER_SECONDS:g} s")
    if listed.returncode:
        told = listed.stderr.strip().splitlines()
        pytest.skip(f"git ls-remote {url} exited {listed.returncode}" + (f": {told[-1]}" if told else ""))
    parts = urlsplit(url)
    assert parts.scheme == "https" and parts.hostname, f"{HOSTED} names an HTTPS URL, found {url}"
    tcp = statistics.median(connect_ms(parts.hostname, parts.port or 443) for _ in range(5))
    if tcp > NEAR_MS:
        pytest.skip(f"the median of five TCP connections to {parts.hostname} is {tcp:.0f} ms, above {NEAR_MS:g} ms: "
                    "the budget is stated for a host at that distance or nearer")
    version, number = git_version(env, tmp_path)
    if number < PROACTIVE:
        pytest.skip(f"{version} is older than git 2.46, which http.proactiveAuth needs: the setup the budget is "
                    "stated for")
    clone = tmp_path / "clone"

    def run(*argv: str, cwd: Path = clone) -> subprocess.CompletedProcess:
        ran = run_bounded(list(argv), cwd=cwd, env=env, capture_output=True, encoding="utf-8")
        assert ran.returncode == 0, f"{' '.join(argv)}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"
        return ran

    def tessr(*argv: str) -> subprocess.CompletedProcess:
        return run(sys.executable, "-m", "tessr", *argv)

    run("git", "clone", "-q", url, str(clone), cwd=tmp_path)
    try:
        (clone / "docs/adr").mkdir(parents=True)
        tessr("init", "--defaults")
        run("git", "add", "-A")
        run("git", "commit", "-q", "--no-verify", "-m", "Declare Tessera registries")
        run("git", "push", "-q", "origin", "HEAD:main")
        run("git", "remote", "set-head", "origin", "--auto")
        tessr("status")
        for n in (1, 2):
            tessr("mint", "adr", f"discarded {n}")
        figures = {}
        for setup, proactive in (("http.proactiveAuth basic", True), ("plain HTTPS", False)):
            if proactive:
                run("git", "config", "http.proactiveAuth", "basic")
            else:
                run("git", "config", "--unset", "http.proactiveAuth")
            timed = []
            for n in range(SERIES):
                time.sleep(PAUSE_SECONDS)
                started = time.monotonic()
                tessr("mint", "adr", f"{setup} {n + 1}")
                timed.append((time.monotonic() - started) * 1000)
            ordered = sorted(timed)
            figures[setup] = nearest_rank(ordered, 0.5)
            print(f"\nAC-475 {setup}: {len(ordered)} mints, median {nearest_rank(ordered, 0.5):.0f} ms, "
                  f"p90 {nearest_rank(ordered, 0.9):.0f} ms, min {ordered[0]:.0f} ms, max {ordered[-1]:.0f} ms; "
                  f"{version}; TCP to {parts.hostname} {tcp:.0f} ms (median of 5)")
    finally:
        run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, env=env,
                       capture_output=True)
    assert figures["http.proactiveAuth basic"] <= BUDGET_MS, \
        f"the median mint took {figures['http.proactiveAuth basic']:.0f} ms, above the budget of {BUDGET_MS:.0f} ms"
