"""Lists the commands that a test ran, that were refused, and whose result the test never looked at: a pytest plugin.

usage: PYTHONPATH=tools/measure:tests SUITE_REFUSED_OUT=FILE python3 -m pytest -p suite_refused ... TESTS

A command that is refused does nothing, so a test that says "it wrote nothing" or "both answers are equal" passes over
it and proves nothing of the command. For each `world.tessr(...)` that ended with an exit code other than 0, and whose
code, output and error the test read none of, or whose output alone it compared, it writes one JSON object: the test,
the line that ran it, the command, its exit code, what was read of it, and the first line it said.

A pass can be stopped and started again: a test that has ended is named in FILE.met, and a later run with the same FILE
leaves it out.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from support import world as harness

ran: list[dict] = []
OUT = os.environ.get("SUITE_REFUSED_OUT", "suite_refused.jsonl")


class Watched(harness.Result):
    """A result that remembers which of its parts were read."""

    def __getattribute__(self, name: str):
        if name in ("code", "out", "err", "json", "error", "drafted"):
            object.__getattribute__(self, "seen").add(name)
        return object.__getattribute__(self, name)


plain = harness.World.tessr


def tessr(self, cwd, *argv, **options):
    result = plain(self, cwd, *argv, **options)
    code, out, err = result.code, result.out, result.err
    watched = object.__new__(Watched)
    seen: set[str] = set()
    object.__setattr__(watched, "seen", seen)
    for name, value in vars(result).items():
        object.__setattr__(watched, name, value)
    frame = sys._getframe(1)
    if code != 0:
        ran.append({"line": f"{frame.f_code.co_filename.rpartition('/tests/')[2]}:{frame.f_lineno}",
                    "argv": " ".join(map(str, argv)), "exit": code, "seen": seen,
                    "said": (err or out).strip().splitlines()[:1]})
    return watched


harness.World.tessr = tessr


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    ran.clear()
    yield
    with open(OUT, "a", encoding="utf-8") as out:
        for one in ran:
            if not one["seen"] - {"out"}:
                out.write(json.dumps({"test": item.nodeid, **one, "seen": sorted(one["seen"])}) + "\n")
    ran.clear()


def pytest_collection_modifyitems(config, items: list) -> None:
    met_file = Path(f"{OUT}.met")
    met = set(met_file.read_text("utf-8").splitlines()) if met_file.exists() else set()
    gone = [item for item in items if item.nodeid in met]
    if gone:
        config.hook.pytest_deselected(items=gone)
        items[:] = [item for item in items if item.nodeid not in met]


def pytest_runtest_logfinish(nodeid: str) -> None:
    with open(f"{OUT}.met", "a", encoding="utf-8") as out:
        out.write(nodeid + "\n")
