"""The suite's one fixture, `world`: a sandbox of `support.world.World`, its engines stopped after each test, whose git
configuration the test's own process reads while it runs; the session's sandbox of the process (`sandboxed_process`),
so no git the suite runs reads its launcher's git configuration, outside the one fetch that needs its credentials
(`launcher_environment`); the session's refusal, before its first test, when a process of it would import another
tree's `tessr` (`pytest_sessionstart`); the session's check that no engine of a test clone outlives it
(`no_engine_left`), and that none of its tests left a thread alive or a descriptor open (`nothing_left_open`); the
processes that fork the tests' commands (`processes_forked`), and the tests that have none (`started_for_real`); the hook
that cuts the selection's slice under `--shard` (`support.shards`) and spreads the longest tests across pytest-xdist's
workers; and `support.stacks`'s hooks, which write every thread's stack when a test runs past a bound or fails."""

from __future__ import annotations

import gc
import os
import sys
import threading
from pathlib import Path

import pytest

from support import forks
from support.order import dealt
from support.stacks import (pytest_addoption, pytest_configure, pytest_runtest_makereport,  # noqa: F401 -- pytest finds a hook by its name in conftest
                            pytest_runtest_protocol, pytest_unconfigure)
from support.leaks import descriptors_under, threads_started_since
from support.world import (COMMAND, ENGINE, SRC, WAIT_SECONDS, World, end_knowledge_engine, engines_left, foreign_tessr,
                           knowledge_engines_left, run_bounded)
from tessr.citations import identity, scanpool

REAL_STARTS_ENV = "TESSERA_TESTS_REAL_STARTS"
"""Set to anything, every process is started for real: the nightly run, and a failure that a fork may have caused."""
pytest_plugins = ["support.reads", "support.shards", "support.unprinted", "support.preflight", "support.limit"]
"""The audit of what a test reads of this repository (`support.reads`): a test that reads it unmarked fails. The
`--shard` option (`support.shards`), `--preflight`, the selection that runs first (`support.preflight`), and `--limit`,
the time a run may take (`support.limit`). No report shows a command's environment (`support.unprinted`)."""


@pytest.hookimpl(tryfirst=True)
def pytest_sessionstart(session: pytest.Session) -> None:
    """Before the first test, in the controller and in each pytest-xdist worker: the session refuses when this process,
    or a process it starts, would import a `tessr` other than the tree under test's (`support.world.foreign_tessr`), so
    no verdict is ever a different tree's."""
    found = foreign_tessr()
    if found:
        pytest.exit(f"the suite tests the tree at {SRC}, but {'; and '.join(found)}: refused before the first test",
                    returncode=pytest.ExitCode.USAGE_ERROR)


@pytest.fixture(scope="session")
def launcher_environment() -> dict[str, str]:
    """The environment that launched this process, as it was before `sandboxed_process` replaced it. Read for what only
    the launcher has: the credentials of a fetch from the network origin (`support.world.fetch_origin_ledgers`) and a
    tool's download cache; never for a git call whose answer a verdict reads."""
    return dict(os.environ)


@pytest.fixture(scope="session", autouse=True)
def sandboxed_process(launcher_environment: dict[str, str], tmp_path_factory: pytest.TempPathFactory):
    """Before any other fixture of the session, in each process that runs tests (each pytest-xdist worker), this
    process's environment as git reads it is a world's (`World.sandbox_this_process`), until the session ends: a git
    the process runs, or spawns with its environment, reads that world's `HOME` and global configuration alone, and no
    `GIT_` variable or `XDG_CONFIG_HOME` of the launcher's (a developer's `core.excludesFile`, a CI job's
    `GIT_CONFIG_COUNT` header). A test's `world` then makes it that world's own while the test runs."""
    with pytest.MonkeyPatch.context() as patch:
        World(tmp_path_factory.mktemp("process")).sandbox_this_process(patch)
        yield


@pytest.fixture(scope="session", autouse=True)
def no_engine_left(sandboxed_process, tmp_path_factory: pytest.TempPathFactory):
    """Once the session's last test is torn down, no engine serves a clone under its base temporary directory (one per
    pytest-xdist worker), where every clone of the suite lives: one still serving fails the session's last test, after
    `tessr system engine stop` is asked of each, so the check leaves none either."""
    yield
    left = engines_left(tmp_path_factory.getbasetemp())
    for clone in left:
        run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, capture_output=True,
                    env={**os.environ, "PYTHONPATH": str(SRC)})
    folders = knowledge_engines_left(tmp_path_factory.getbasetemp())
    for runtime in folders:
        end_knowledge_engine(runtime)
    assert not left and not folders, (
        f"{len(left)} engines of test clones and {len(folders)} of knowledge folders outlived the session: "
        f"{[str(clone) for clone in left]} {[str(runtime) for runtime in folders]}")


@pytest.fixture(scope="session", autouse=True)
def nothing_left_open(sandboxed_process, tmp_path_factory: pytest.TempPathFactory):
    """Once the session's last test is torn down, in each process that ran tests: no thread started since the session's
    first test is still alive, and no descriptor is open on a file under its base temporary directory, where every
    clone's engine lock lives (`support.leaks`). Either fails the session's last test, naming each thread and each
    descriptor: a fake that unlocks its engine lock without closing it, or an engine served on a thread whose watch
    threads outlive its `serve`, is a leak every test that uses it repeats. The process's scan pool is ended first: a
    `Service` a test builds sizes it, and, as in an engine, its workers serve every later scan of the process, so it
    lives from the first test that scans to the session's end (`scanpool.POOL`)."""
    before = set(threading.enumerate())
    yield
    scanpool.POOL.end()
    threads = threads_started_since(before)
    gc.collect()  # an open folder that only a cycle still holds is closed as it is collected: no test left it open
    descriptors = descriptors_under(tmp_path_factory.getbasetemp())
    assert not threads and not descriptors, (
        f"the session's tests left {len(threads)} threads alive: {threads}; and {len(descriptors)} descriptors open "
        f"under {tmp_path_factory.getbasetemp()}: {descriptors}")


@pytest.fixture(scope="session", autouse=True)
def processes_forked(no_engine_left, tmp_path_factory: pytest.TempPathFactory):
    """The commands that a world runs, and the engines they start, are forked where a real start would begin alike
    (`support.forks`): on Linux alone, since Windows has no fork, and on macOS a process that forks and does not start
    another program may crash in the system's libraries. `TESSERA_TESTS_REAL_STARTS=1` starts each for real."""
    if not sys.platform.startswith("linux") or os.environ.get(REAL_STARTS_ENV):
        yield
        return
    env = World(tmp_path_factory.mktemp("forks")).env
    usual = {name: env[name] for name in ("PATH", "HOME", "PYTHONPATH", "LANG", "PYTHONUTF8")}
    with forks.serving([COMMAND, ENGINE], usual) as servers, pytest.MonkeyPatch.context() as patch:
        patch.setattr(forks, "SERVERS", servers)
        yield


@pytest.fixture(autouse=True)
def started_for_real(request: pytest.FixtureRequest):
    """Every process of a test marked `real_start` or `slow` is started for real: its verdict reads the start."""
    if not any(request.node.get_closest_marker(mark) for mark in ("real_start", "slow")):
        yield
        return
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(forks, "SERVERS", [])
        yield


@pytest.fixture(scope="session")
def templates(sandboxed_process, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The session's repositories built once and copied per test (`World.from_template`), one directory per process."""
    return tmp_path_factory.mktemp("templates")


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, templates: Path, request: pytest.FixtureRequest):
    """The test's world, whose git configuration this process's git reads until the test ends, as the git of every
    process the world spawns does (`World.sandbox_this_process`); through the test's own `monkeypatch`, so its undo
    order stays one, and a test that undoes it mid-test drops the world's sandbox with it. At teardown, its engines
    stopped, then this process's attribution pool ended (`identity.POOL.end`): a `Service` a test builds over one of
    its clones sizes the pool, and its workers are this process's until an engine's stop or this ends them.

    Its engines give a lazy fetch the harness's `WAIT_SECONDS`, a bound on a defect, in place of the product's 5 s
    deadline (`LAZY_FETCH_ENV`); a test marked `lazy_fetch_deadline`, one that proves that deadline, keeps the
    product's."""
    kept = request.node.get_closest_marker("lazy_fetch_deadline") is not None
    sandbox = World(tmp_path, templates, lazy_fetch_seconds=None if kept else WAIT_SECONDS)
    sandbox.sandbox_this_process(monkeypatch)
    yield sandbox
    sandbox.stop_all()
    identity.POOL.end()


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Last, so a `-m` or `-k` selection is already made: first the slice `--shard` names, if any, then, only on a
    pytest-xdist worker, the dealing of the longest tests; a serial run keeps the collection order."""
    from support import preflight, shards  # registered by `pytest_plugins` before this runs: imported here, pytest rewrites it

    shard = config.getoption(shards.OPTION)
    if shard:
        items[:], left = shards.cut(items, shard, all(item.get_closest_marker("slow") for item in items))
        if left:
            config.hook.pytest_deselected(items=left)
    workers = getattr(config, "workerinput", {}).get("workercount", 1)
    if workers > 1 and config.getoption(preflight.OPTION) is None:  # the preflight has an order of its own
        items[:] = dealt(items, workers)
