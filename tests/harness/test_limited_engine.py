"""`support.limited.limited_engine` returns an engine whose log already says what it serves: the engine writes its
endpoint file first and that line just after, and a test that read the log between the two found none."""

from __future__ import annotations

import sys
import time

import pytest

from support.limited import limited_engine, log_lines
from support.serving import local_clone
from support.world import SRC, path_first, write_sitecustomize

HELD_SECONDS = 2.0
BETWEEN_THE_TWO = """
import sys, time
if "tessr.engine.engine" in sys.orig_argv:
    import tessr.foundation.runtime as runtime
    write = runtime.write_private

    def write_private(path, data):
        write(path, data)
        if path.name == "engine.json":
            time.sleep({seconds!r})

    runtime.write_private = write_private
"""
"""A `sitecustomize` that holds an engine between its endpoint file and the line it logs next."""


@pytest.mark.skipif(sys.platform != "linux", reason="limited_engine is Linux's")
def test_a_limited_engine_is_returned_once_its_log_says_what_it_serves(world):
    repo = local_clone(world)
    shim = world.root / "between-the-two"
    write_sitecustomize(shim, BETWEEN_THE_TWO.format(seconds=HELD_SECONDS))
    began = time.monotonic()
    engine, endpoint = limited_engine(world, repo, None, env={"PYTHONPATH": path_first(shim, str(SRC))})
    try:
        said = [line for line in log_lines(repo) if line.startswith(f"tessr engine {engine.pid}: serving at most ")]
        assert len(said) == 1 and endpoint["pid"] == engine.pid, log_lines(repo)
        assert time.monotonic() - began >= HELD_SECONDS, "the premise: the engine was held between the two"
    finally:
        engine.terminate()
        engine.wait(timeout=30)
