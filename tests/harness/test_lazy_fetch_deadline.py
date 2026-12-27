"""Proof of the harness's deadline of a lazy fetch and of a session's fetch (`support.world.LAZY_FETCH_ENV`): an engine of
a test's world, spawned by `tessr` or served on a thread of the test's process, gives each the harness's `WAIT_SECONDS`,
and one of a test marked `lazy_fetch_deadline` the product's `LAZY_FETCH_SECONDS` and `SESSION_FETCH_SECONDS`.
The spawned engine's lazy fetch deadline is read where its run reads it, the engine module's global at the moment a
`check` asks for its lazy fetch, through a `sitecustomize` that logs it; its session's fetch deadline shows in what a
first read answers while the remote holds the fetch past the product's 5 s. No assertion reads a clock."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from support.appending import APPEND
from support.lazy import citing, stale_pair
from support.mcp import Mcp
from support.serving import serve_in_thread
from support.unfetched import never_fetched, published
from support.view import ok
from support.world import SRC, WAIT_SECONDS, path_first, write_lf, write_sitecustomize
from tessr.engine import engine as engine_module
from tessr.engine import service as service_module

PRODUCT_SECONDS = service_module.LAZY_FETCH_SECONDS
PRODUCT_SESSION_SECONDS = service_module.SESSION_FETCH_SECONDS
"""The product's deadlines, as this process, which no harness `sitecustomize` runs in, imports them."""

SEEN_SHIM = APPEND + '''
if "tessr.engine.engine" in _sys.orig_argv and _os.environ.get("TESSR_TEST_LAZY_SEEN"):
    import tessr.engine.service as _seen_service

    _seen_paused = _seen_service.Service.lazy_fetch_paused

    def _seen(self):
        _append(_os.environ["TESSR_TEST_LAZY_SEEN"], repr(_sys.modules["__main__"].LAZY_FETCH_SECONDS) + "\\n")
        return _seen_paused(self)

    _seen_service.Service.lazy_fetch_paused = _seen
'''
"""Appended to the harness's head (`write_sitecustomize`): an engine logs, each time a run asks for its lazy fetch
(`lazy_fetch_paused`, the first call of the request's `refresh`), the deadline its own module will count it by."""


def spawned_deadlines(world, tmp: Path) -> list[float]:
    """The deadline of every lazy fetch a spawned engine was asked for, during one `tessr check` whose first judgement
    meets a number above the clone's view."""
    _, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so the check's run starts the logging one")
    folder = tmp / "seen-bin"
    write_sitecustomize(folder, SEEN_SHIM)
    log = tmp / "seen.log"
    write_lf(log, "")
    world.tessr(clone, "check", env={"PYTHONPATH": path_first(folder, str(SRC)), "TESSR_TEST_LAZY_SEEN": str(log)})
    return [float(line) for line in log.read_text("utf-8").splitlines()]


def test_a_spawned_engine_gives_the_lazy_fetch_the_harness_s_wait(world, tmp_path):
    assert spawned_deadlines(world, tmp_path) == [WAIT_SECONDS]


@pytest.mark.lazy_fetch_deadline
def test_a_spawned_engine_of_a_deadline_test_keeps_the_product_s_5_s(world, tmp_path):
    assert PRODUCT_SECONDS == 5.0, "the product's deadline moved: AC-287's tests and this one name 5 s"
    assert spawned_deadlines(world, tmp_path) == [PRODUCT_SECONDS]


HELD_SECONDS = PRODUCT_SESSION_SECONDS + 1
UPLOAD_PACK = """import subprocess, sys, time
time.sleep({seconds})
sys.exit(subprocess.call(["git", "upload-pack", *sys.argv[1:]]))
"""


def first_read(world) -> dict:
    """What the MCP door says to the first read of a fresh clone whose remote holds each fetch past the product's 5 s."""
    clone = never_fetched(world, published(world))
    script = world.root / "upload-pack.py"
    write_lf(script, UPLOAD_PACK.format(seconds=HELD_SECONDS))
    world.git(clone, "config", "remote.origin.uploadpack", f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"')
    door = Mcp(world, clone)
    said = door.tool("cites", {"address": "DOC-1"})
    assert door.close() == 0
    return said


def test_a_spawned_engine_gives_the_session_s_fetch_the_harness_s_wait(world):
    said = first_read(world)
    assert not said.get("isError"), said


@pytest.mark.lazy_fetch_deadline
def test_a_spawned_engine_of_a_deadline_test_keeps_the_product_s_5_s_for_the_session_s_fetch(world):
    assert PRODUCT_SESSION_SECONDS == 5.0, "the product's deadline moved: AC-560's test and this one name 5 s"
    said = first_read(world)
    assert said.get("isError") and "E-CHECK-LEDGER" in said["content"][0]["text"], said


def test_an_engine_served_in_this_process_gives_the_lazy_fetch_the_harness_s_wait(world, monkeypatch):
    _, _, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so this process's serves the clone")
    serve_in_thread(world, monkeypatch, clone)
    assert (engine_module.LAZY_FETCH_SECONDS, service_module.SESSION_FETCH_SECONDS) == (WAIT_SECONDS, WAIT_SECONDS)


@pytest.mark.lazy_fetch_deadline
def test_an_engine_served_in_this_process_for_a_deadline_test_keeps_the_product_s_5_s(world, monkeypatch):
    _, _, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so this process's serves the clone")
    serve_in_thread(world, monkeypatch, clone)
    assert (engine_module.LAZY_FETCH_SECONDS, service_module.SESSION_FETCH_SECONDS) == (PRODUCT_SECONDS, PRODUCT_SESSION_SECONDS)
