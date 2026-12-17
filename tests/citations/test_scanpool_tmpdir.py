"""The scan pool under a temporary directory too long for the forkserver's socket (CPython gh-132124, before 3.14): an
engine started with such a `TMPDIR` scans and answers as under a short one, its forkserver's runtime directory made in
`/tmp`, mode 0700, named by the engine's process id; once the engine stops, nothing of it is left in `/tmp`. Linux
only, where the pool starts by forkserver."""

from __future__ import annotations

import json
import shutil
import stat
import sys
import time
from pathlib import Path

import pytest

from support.brief import brief_repo
from support.world import WAIT_SECONDS
from tessr.citations import scanpool
from tessr.registries.index import INDEX_DIR

pytestmark = pytest.mark.skipif(sys.platform != "linux" or sys.version_info >= (3, 14),
                                reason="the forkserver's fallback is Linux's, before Python 3.14")


def left_in_tmp(pid: int) -> list[Path]:
    return sorted(Path(scanpool.SHORT_BASE).glob(f"tessr-scan-{pid}-*"))


def test_an_engine_under_a_tmpdir_too_long_for_the_socket_scans_and_leaves_nothing_in_tmp(world, tmp_path):
    repo = brief_repo(world, "long-tmpdir")
    short = world.tessr(repo, "check", "--json")
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    shutil.rmtree(repo / ".git/tessera" / INDEX_DIR, ignore_errors=True)
    long = tmp_path / ("t" * (scanpool.SOCKET_PATH_BYTES - len(str(tmp_path))))
    long.mkdir()
    assert len(str(long)) + scanpool.SOCKET_BELOW_BYTES > scanpool.SOCKET_PATH_BYTES, len(str(long))
    checked = world.tessr(repo, "check", "--json", env={"TMPDIR": str(long)})
    assert "E-ENGINE-INTERNAL" not in checked.err, checked.err
    assert (checked.code, checked.out) == (short.code, short.out), (
        f"the check under a TMPDIR of {len(str(long))} bytes differs from the one under the world's:\n"
        f"exit {checked.code}\n{checked.out[:2000]}{checked.err[:2000]}")
    pid = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    made = left_in_tmp(pid)
    assert len(made) == 1, f"the engine {pid} made {made} in {scanpool.SHORT_BASE}"
    assert stat.S_IMODE(made[0].stat().st_mode) == 0o700, oct(made[0].stat().st_mode)
    assert world.tessr(repo, "system", "engine", "stop", env={"TMPDIR": str(long)}).code == 0
    deadline = time.monotonic() + WAIT_SECONDS
    while Path(f"/proc/{pid}").exists():
        assert time.monotonic() < deadline, f"the engine {pid} still runs {WAIT_SECONDS:.0f} s after its stop"
        time.sleep(0.05)
    assert left_in_tmp(pid) == [], f"the stopped engine {pid} left {left_in_tmp(pid)} in {scanpool.SHORT_BASE}"
