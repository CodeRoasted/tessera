"""The attribution pool after a batch failed with tasks still waiting."""

from __future__ import annotations

import threading
import time

import pytest

from support.world import WAIT_SECONDS, within
from tessr.citations.identity import BlamePool


def test_the_pool_serves_the_next_batch_after_one_failed_with_a_task_waiting():
    """One worker, three tasks: the first fails, the second holds the worker until the third is withdrawn. The batch
    leaves the line, so the worker lives and the next request is answered; a batch left there with nothing to run ends
    every worker that takes it, and no attribution is ever answered again."""
    pool = BlamePool()
    pool.size(1)
    submitted, tick = threading.Event(), threading.Event()

    def fails() -> None:
        assert submitted.wait(WAIT_SECONDS)
        raise ValueError("the first task failed")

    def holds() -> None:
        deadline = time.monotonic() + WAIT_SECONDS
        while first in pool._line and first.waiting:
            assert not tick.wait(0.001) and time.monotonic() < deadline, "the third task was never withdrawn"

    try:
        first = pool.submit([fails, holds, lambda: "never"])
        submitted.set()
        with pytest.raises(ValueError, match="the first task failed"):
            first.results()
        assert within(lambda: pool.run([lambda: "answered"]), "answer of the pool", 10) == ["answered"]
    finally:
        pool.end()
