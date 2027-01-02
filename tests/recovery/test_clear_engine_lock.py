"""`tessr setup clear` beside another command: the clear stops the clone's engine, then deletes the folder that holds the
engine lock. The deletion is held here, so the other command runs between the two; no clock decides it. The models take
the lock file's life for granted (`models/engine-succession`, *What it takes for granted*)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import pytest

from support.world import WAIT_SECONDS, alive

HELD = """import os, sys, time
import tessr.foundation.runtime as runtime
delete = runtime.remove_tree
def held(path):
    open({stopped!r}, "w").close()
    while not os.path.exists({let_go!r}):
        time.sleep(0.02)
    delete(path)
runtime.remove_tree = held
runtime.is_terminal = lambda stream: True
from tessr.doors.cli import main
sys.exit(main(sys.argv[1:]))
"""


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses to delete the lock file that an engine holds open")
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="setup clear deletes the engine lock's folder once the "
                   "engine has stopped, though another command may have started the next engine meanwhile")
def test_one_engine_runs_on_a_clone_after_a_clear_that_another_command_ran_beside(world):
    clone = world.clone(world.seeded_remote(), "clone")
    world.tessr(clone, "mint", "rulings", "First")
    world.git(clone, "rm", "-q", "-r", ".tessera")
    world.git(clone, "commit", "-q", "-m", "Clear Tessera")
    world.git(clone, "push", "-q", "origin", "main")
    planned = world.tessr(clone, "setup", "clear", "--plan")
    if ".git/tessera/" not in planned.out:
        raise RuntimeError(f"this clear deletes no runtime state: {planned.out}{planned.err}")
    stopped, let_go = world.root / "stopped", world.root / "let-go"
    clear = subprocess.Popen(
        [sys.executable, "-c", HELD.format(stopped=str(stopped), let_go=str(let_go)), "setup", "clear"],
        cwd=clone, env=world.env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    clear.stdin.write(b"y\n")
    clear.stdin.close()
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while not stopped.exists():
            if clear.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"the clear did not reach its deletion: {clear.poll()}")
            time.sleep(0.02)
        engines = []
        for _ in range(2):
            world.tessr(clone, "status")
            engines.append(json.loads((clone / ".git/tessera/engine.json").read_bytes())["pid"])
            let_go.touch()
            if clear.wait(WAIT_SECONDS) != 0:
                raise RuntimeError("the clear failed")
    finally:
        let_go.touch()
        clear.wait(WAIT_SECONDS)
    running = {pid for pid in engines if alive(pid)}
    assert len(running) == 1, f"{len(running)} engines run on one clone"
