"""The measure that judges a reader linear (`support.linear`), judged itself: a quadratic reader fails, and what falls in one
read alone, a collection of what the test process held before, or memory that costs more past some length makes no linear
reader fail."""

from __future__ import annotations

import gc
import time
from collections.abc import Callable

import pytest

from support import growth
from support import linear as measuring
from support.growth import TIMES
from support.linear import HERE_SECONDS, assert_read_linear, seconds_of

ROUND = 400
"""The bytes that a planted reader takes in one step."""
JUDGED = 40_000
TOLD = "times as long|s of processor time"
"""What says that a reader is quadratic: a growth past the limit, or a read past `CAP_SECONDS` on a slow machine."""


def busy(steps: float) -> int:
    held = 0
    for number in range(int(steps)):
        held += number & 7
    return held


def linear(data: bytes) -> int:
    return sum(busy(ROUND) for _ in range(len(data) // ROUND + 1))


def quadratic(data: bytes) -> int:
    return busy((len(data) / 40) ** 2 / 4)


def text(size: int) -> str:
    return "a" * size


def judge(read: Callable[[bytes], object]) -> None:
    assert_read_linear(read, text, judged=JUDGED)


def test_a_linear_reader_passes_and_a_quadratic_one_fails():
    judge(linear)
    with pytest.raises(AssertionError, match=TOLD):
        judge(quadratic)


def test_the_floor_of_the_measure_is_six_steps_of_this_system_s_clock_or_more():
    steps, last = [], time.process_time()
    while len(steps) < 5:
        if (now := time.process_time()) != last:
            steps.append(now - last)
            last = now
    assert 6 * min(steps) <= HERE_SECONDS, steps


class Stepping:
    """A processor clock that goes on by whole ticks, as Windows' does, `now` being what it stands for."""

    def __init__(self, now: float):
        self.now = now

    def process_time(self) -> float:
        return self.now * 64 // 1 / 64


FIXED = 20e-6
"""What a read takes whatever its text."""


def verdict(monkeypatch, cost: Callable[[int], float], phase: int = 0) -> bool:
    """Whether a reader passes that takes `FIXED` seconds and `cost` of its text's length, by a clock that steps, begun
    `phase` sixteenths of a step after one."""
    clock = Stepping(phase / 16 / 64)
    monkeypatch.setattr(measuring, "time", clock)
    monkeypatch.setattr(growth, "time", clock)

    def read(data: bytes) -> None:
        clock.now += FIXED + cost(len(data))

    try:
        judge(read)
    except AssertionError:
        return False
    return True


@pytest.mark.parametrize("milliseconds", [2, 5, 10, 20, 40, 80, 200, 800])
def test_a_clock_that_steps_hides_no_quadratic_reader(monkeypatch, milliseconds):
    """Of any constant, `milliseconds` for a text of 40 KB, from any place between two steps."""
    linear, quadratic = ([verdict(monkeypatch, lambda size: milliseconds / 1000 * (size / 40_000) ** power, phase)
                          for phase in range(16)] for power in (1, 2))
    assert (linear, quadratic) == ([True] * 16, [False] * 16)


@pytest.mark.parametrize("step", [10_000, 40_000, 160_000, 640_000])
@pytest.mark.parametrize("milliseconds", [2, 13, 40, 200])
def test_a_byte_that_costs_more_past_some_length_makes_no_linear_reader_fail(monkeypatch, milliseconds, step):
    """Memory that long texts pay for: 3.6 times as much was seen on hosted macOS, and 12 times as long for four times the
    bytes on Linux."""
    def cost(times: float) -> Callable[[int], float]:
        return lambda size: milliseconds / 1000 * size / 40_000 * (times if size > step else 1)

    assert verdict(monkeypatch, cost(3.6))
    if milliseconds == 2 and step < 640_000:  # quick enough for a longer text to be asked, which pays throughout
        assert verdict(monkeypatch, cost(5))


@pytest.mark.parametrize("which", [1, 2])
def test_what_falls_in_one_read_alone_makes_no_linear_reader_fail(which):
    """In whichever read it is: the first or the second of each length that the judge reads."""
    reads: list[int] = []

    def planted(size: int | None) -> Callable[[bytes], int]:
        def read(data: bytes) -> int:
            reads.append(len(data) // ROUND)
            if reads[-1] == size and reads.count(size) == which:
                until = time.process_time() + 10 * HERE_SECONDS
                while time.process_time() < until:
                    pass
            return linear(data)
        return read

    judge(planted(None))
    lengths = sorted(size for size in set(reads) if reads.count(size) >= which)
    assert len(lengths) >= 3 and lengths[-1] >= TIMES * lengths[1], lengths
    for size in lengths:
        reads.clear()
        judge(planted(size))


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

    with pytest.raises(AssertionError, match=TOLD):
        judge(read)
