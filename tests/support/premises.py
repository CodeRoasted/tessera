"""A step that sets a scene or drives it, whose own failure is never the failure a strict expected failure waits for."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest


@contextmanager
def premises() -> Iterator[None]:
    """An `AssertionError` raised inside, as the harness raises for a refused git call or a command that never ends, ends
    the test in `pytest.fail`, which `xfail(raises=AssertionError)` does not expect."""
    try:
        yield
    except AssertionError as broken:
        pytest.fail(f"a premise broke: {broken}")
