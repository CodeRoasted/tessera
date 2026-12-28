"""How the processor time of a work grows with its input, told apart from the machine's load.

The inputs are 1 and `TIMES` long. A work in proportion to its input takes about 16 times as long, one that goes over the
whole input for each of its parts 256 times, and `LIMIT` stands four times from each. The processor time of one same work
doubles on a hosted runner whose other workers share its core, so a factor of 4, whose limit stands twice from each, is
passed by the load alone (8.6 times, hosted Windows, run 51951170609)."""

from __future__ import annotations

import contextlib
import ctypes
import functools
import time
from collections.abc import Callable

TIMES = 16
LIMIT = 64
ROUNDS = 3
SPELL_SECONDS = 0.25
TRIM_THRESHOLD, MMAP_MAX = -1, -4
"""The names of glibc's `mallopt` for the free memory it holds at most, and for how many large pieces it maps apart, which go
back to the system once freed."""


@functools.cache
def keep_memory() -> None:
    """Make glibc keep what this process frees, for as long as it lives. Else a work past some length has its memory given
    back and brought in again at each run, page by page, and that alone makes a linear reader's byte cost 2.6 times as much
    from there on. Nothing on a system whose allocator has no such setting."""
    with contextlib.suppress(AttributeError, OSError, TypeError):
        mallopt = ctypes.CDLL(None).mallopt
        mallopt(MMAP_MAX, 0)
        mallopt(TRIM_THRESHOLD, 1 << 30)


def spell(work: Callable[[], object], seconds: float = SPELL_SECONDS) -> float:
    """The processor time of a run of `work`, over a spell of at least `seconds`: Windows counts that time by ticks of
    15.6 ms, so one short run may read as none."""
    began, runs = time.process_time(), 0
    while (spent := time.process_time() - began) < seconds:
        work()
        runs += 1
    return spent / runs


def in_proportion(short: Callable[[], object], long: Callable[[], object]) -> None:
    """Assert that `long`, the work of `short` on an input `TIMES` as long, takes less than `LIMIT` times its time: the
    least of `ROUNDS` spells of each, taken in turn, since a load only adds to a spell."""
    keep_memory()
    spells = [(spell(short), spell(long)) for _ in range(ROUNDS)]
    least, most = map(min, zip(*spells))
    assert most < LIMIT * least, f"{TIMES} times the input took {most / least:.1f} times as long: {spells}"
