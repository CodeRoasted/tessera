"""What the kept state costs on this repository (AC-604): the memory of an engine that keeps one, against that of an
engine that keeps none and is given the same run, and its processor time when nobody asks.

The engine is a process of its own, started by a command in a clone of the commit under test, whose Ledgers are the ones
this clone last fetched. Slow: each save is followed by a question that refreshes the state of the whole repository."""

from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path

import pytest

from support.kept import BOUND_ENV, WATCH_ENV
from support.limited import proc_cpu_seconds, proc_status
from support.view import ok
from support.world import REPO

pytestmark = [pytest.mark.slow, pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="the figures are read in Linux's /proc")]

SAVES = 200
RESIDENT, HIGHEST = 256, 512
"""The MiB that the kept state may add to an engine's resident memory at rest, and to its highest."""
FETCHED = "refs/tessera/fetched/origin"
QUESTIONS = (("find", "--every-registry", "engine"), ("brief", "ADR-15", "--short"), ("system", "hint", "the engine and ADR-15"))


@pytest.fixture
def repository(world) -> Path:
    if not world.git(REPO, "for-each-ref", FETCHED):
        pytest.skip("this clone holds no Ledger that it fetched")
    path = world.root / "tessera"
    world.git(world.root, "clone", "-q", str(REPO), str(path))
    world.clones.append(path)
    world.git(path, "fetch", "-q", "origin", f"+{FETCHED}/*:{FETCHED}/*")
    world.git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
    world.git(path, "remote", "set-head", "origin", "main")
    return path


def engine_of(world, path: Path, env: dict[str, str]) -> tuple[int, str]:
    told = ok(world.tessr(path, "system", "engine", "status", "--json", env=env), "status").json()
    return told["pid"], told["kept"]["proof"]


def memory_after_the_run(world, path: Path, bound: dict[str, str]) -> tuple[str, int, int]:
    """The proof of the last question, and the MiB resident and highest of the engine at rest after the run."""
    env = {WATCH_ENV: "0", **bound}
    for question in QUESTIONS:
        ok(world.tessr(path, *question, env=env), question[0])
    documents = itertools.cycle(sorted(path.glob("docs/adr/*.md")))
    for number in range(SAVES):
        document = next(documents)
        document.write_bytes(document.read_bytes().rstrip(b"\n") + b" word\n")
        ok(world.tessr(path, *QUESTIONS[number % 3], env=env), "a question after a save")
    pid, proof = engine_of(world, path, env)
    time.sleep(5)
    held = proc_status(pid)
    world.tessr(path, "system", "engine", "stop", env=env)
    world.git(path, "checkout", "-q", "--", ".")
    return proof, *(int(held[name].split()[0]) // 1024 for name in ("VmRSS", "VmHWM"))


def test_the_kept_state_adds_no_more_memory_than_its_bound(world, repository):
    # refs: AC-604
    proof, resident, highest = memory_after_the_run(world, repository, {})
    assert proof == "reread", "the engine keeps no state of this repository"
    alone, plain, plain_highest = memory_after_the_run(world, repository, {BOUND_ENV: "0"})
    assert alone == "none"
    assert resident - plain <= RESIDENT and highest - plain_highest <= HIGHEST, (
        f"resident {resident} MiB, {plain} in an engine that keeps none; highest {highest} MiB, {plain_highest}")


def test_an_engine_that_nobody_asks_uses_no_processor_time(world, repository):
    # refs: AC-604
    """With no write and no question for 5 minutes, less than 0.5 s."""
    env = {WATCH_ENV: "0", "TESSR_ENGINE_IDLE_SECONDS": "600"}
    for question in QUESTIONS * 2:
        ok(world.tessr(repository, *question, env=env), question[0])
    pid, proof = engine_of(world, repository, env)
    assert proof == "reread", "the engine keeps no state of this repository"
    time.sleep(10)  # the work that a question leaves to the engine's background
    began = proc_cpu_seconds(pid)
    time.sleep(300)
    assert proc_cpu_seconds(pid) - began < 0.5
