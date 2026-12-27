"""What several processes of one run read and one of them builds: a fixture whose build costs seconds is built once a
run, whichever of the run's workers asks for it first."""

from __future__ import annotations

import json
import os
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from support.kbrepos import SECONDS
from support.world import write_lf


def once(factory: pytest.TempPathFactory, name: str, build: Callable[[Path], Any]) -> Any:
    """What `build` of a new directory answers, a JSON value: built by the first process of the run that asks for `name`,
    read by the others. A build that fails, or is not done within `SECONDS`, fails each of them."""
    base = factory.getbasetemp()
    held = (base.parent if "PYTEST_XDIST_WORKER" in os.environ else base) / f"once-{name}"
    done, failed = held / "answer.json", held / "failed.txt"
    try:
        held.mkdir()
    except FileExistsError:
        until = time.monotonic() + SECONDS
        while not done.exists():
            assert not failed.exists(), f"{name} was not built:\n{failed.read_text('utf-8')}"
            assert time.monotonic() < until, f"{name} is not built after {SECONDS} s"
            time.sleep(0.05)
        return json.loads(done.read_bytes())
    try:
        answer = json.dumps(build(factory.mktemp(name)), ensure_ascii=False)
    except BaseException:
        write_lf(failed, traceback.format_exc())
        raise
    write_lf(held / "writing", answer)
    (held / "writing").rename(done)
    return json.loads(answer)
