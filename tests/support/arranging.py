"""The set-up of a test that is a strict expected failure: a step of it that fails must never read as the failure
expected, which is an `AssertionError`."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def arranging(what: str) -> Iterator[None]:
    """An assertion that fails inside, one of the harness's own included, is raised as a `RuntimeError`: `what`
    failed."""
    try:
        yield
    except AssertionError as error:
        raise RuntimeError(f"{what} failed: {error}") from error
