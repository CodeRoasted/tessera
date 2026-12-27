"""The measure that judges a reader linear (`support.linear`), judged itself: a quadratic reader fails, and what falls in one
read alone, or a collection of what the test process held before, makes no linear reader fail."""

from __future__ import annotations

import gc
import time
from collections.abc import Callable

import pytest

from support import linear as measuring
from support.linear import FIRST_SECONDS, HERE_SECONDS, MOST, assert_linear, growth, seconds_of, used_here

ROUND = 400
"""The bytes that a planted reader takes in one step."""


def busy(steps: float) -> int:
    held = 0
    for number in range(int(steps)):
        held += number & 7
    return held


def linear(data: bytes) -> int:
    return sum(busy(ROUND) for _ in range(len(data) // ROUND + 1))


def quadratic(data: bytes) -> int:
    return busy((len(data) / 40) ** 2 / 4)


def text(size: int) -> bytes:
    return b"a" * size


def judge(read: Callable[[bytes], object]) -> None:
    assert_linear(used_here(read), text, 40_000, HERE_SECONDS)


def test_a_linear_reader_passes_and_a_quadratic_one_fails():
    judge(linear)
    with pytest.raises(AssertionError, match="times as long"):
        judge(quadratic)
    assert growth(lambda count: lambda: linear(b"a" * count), 40_000) < MOST
    assert growth(lambda count: lambda: quadratic(b"a" * count), 4_000) > MOST


def test_the_floor_of_the_measure_is_three_steps_of_this_system_s_clock_or_more():
    steps, last = [], time.process_time()
    while len(steps) < 5:
        if (now := time.process_time()) != last:
            steps.append(now - last)
            last = now
    assert 3 * min(steps) <= HERE_SECONDS, steps


class Stepping:
    """A processor clock that goes on by whole ticks, as Windows' does, `now` being what it stands for."""

    def __init__(self, now: float):
        self.now = now

    def process_time(self) -> float:
        return self.now * 64 // 1 / 64


@pytest.mark.parametrize("milliseconds", [2, 5, 10, 20, 40, 80, 200, 800])
def test_a_clock_that_steps_hides_no_quadratic_reader(monkeypatch, milliseconds):
    """Of any constant, `milliseconds` for a text of 40 KB, from any place between two steps, at the floor of Windows."""
    def verdict(power: int, phase: int) -> bool:
        clock = Stepping(phase / 16 / 64)
        monkeypatch.setattr(measuring, "time", clock)

        def read(data: bytes) -> None:
            clock.now += milliseconds / 1000 * (len(data) / 40_000) ** power

        try:
            assert_linear(used_here(read), text, 40_000, FIRST_SECONDS)
        except AssertionError:
            return False
        return True

    assert [(verdict(1, phase), verdict(2, phase)) for phase in range(16)] == [(True, False)] * 16


@pytest.mark.parametrize("at", range(4, 12))
def test_what_falls_in_one_read_alone_makes_no_linear_reader_fail(at):
    """Whichever read it is: three of an empty text come first."""
    calls = []

    def read(data: bytes) -> int:
        calls.append(len(data))
        if len(calls) == at:
            until = time.process_time() + 20 * FIRST_SECONDS
            while time.process_time() < until:
                pass
        return linear(data)

    judge(read)


def test_a_collection_in_a_read_goes_over_what_the_read_made_alone():
    held = [{"a": [number], "b": (number, str(number))} for number in range(600_000)]
    began = time.process_time()
    gc.collect()
    whole = time.process_time() - began
    assert seconds_of(gc.collect) < whole / 4, whole
    assert gc.get_freeze_count() == 0 and len(held) == 600_000


def test_a_reader_whose_own_objects_grow_the_collections_is_still_judged():
    """A collection for each step, over all that the reader made so far, which is quadratic."""
    def read(data: bytes) -> None:
        made = []
        for _ in range(len(data) // 200 + 1):
            made.append([[number] for number in range(200)])
            gc.collect()

    with pytest.raises(AssertionError, match="times as long"):
        judge(read)
