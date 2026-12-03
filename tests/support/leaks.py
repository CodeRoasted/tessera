"""What a session's tests left running in the process that ran them: the threads started since a point that are still
alive, and the descriptors still open on a file under a directory. `tests/conftest.py` reads both once the session's
last test is torn down (`nothing_left_open`), so a fake that never closes its engine lock's descriptor, or an engine
served on a thread of the test whose watch threads outlive its `serve`, fails the session by name."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from support.stacks import WATCHER_NAME

DESCRIPTORS = Path("/proc/self/fd")
"""The process's open descriptors, each a link to what it is open on: Linux's, where the suite's landing and CI run. Where
it does not exist (Windows, macOS) no descriptor is read and `descriptors_under` finds none."""


def threads_started_since(before: set[threading.Thread]) -> list[str]:
    """The name of every thread alive now that was not in `before`, in name order: a thread named for its target
    (`Thread-7 (idle_watch)`) is named so. The thread that asks is not counted, nor `support.stacks`'s watcher of the
    test being torn down, which its own hook joins once the teardown returns."""
    here = threading.current_thread()
    return sorted(thread.name for thread in threading.enumerate()
                  if thread not in before and thread is not here and thread.name != WATCHER_NAME)


def descriptors_under(root: Path) -> list[str]:
    """Every descriptor of this process open on a file under `root`, as `<descriptor> -> <path>`, in descriptor order."""
    if not DESCRIPTORS.is_dir():
        return []
    root = root.resolve()
    found = []
    for name in sorted(os.listdir(DESCRIPTORS), key=int):
        try:
            target = Path(os.readlink(DESCRIPTORS / name))
        except FileNotFoundError:
            continue  # the descriptor `listdir` itself held, closed by the time it is read
        if target.is_relative_to(root):
            found.append(f"{name} -> {target}")
    return found
