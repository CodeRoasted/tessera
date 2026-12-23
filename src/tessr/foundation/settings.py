"""The engine's numeric settings (ADR-3.2, AC-183): each read from the environment, which an engine inherits from the
client that starts it, so the client checks them before it starts an engine and the engine again before it takes its
lock. A value that is not one of its kind, `bogus`, `inf` and `nan` included, is refused `E-CONFIG-ENV`, located at
the variable's name."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Mapping

from .errors import fail

IDLE_ENV = "TESSR_ENGINE_IDLE_SECONDS"
DEFAULT_IDLE_SECONDS = 600.0
RETRY_ENV = "TESSR_MINT_RETRY_SECONDS"
DEFAULT_RETRY_SECONDS = 30.0
RECORD_CACHE_ENV = "TESSR_RECORD_CACHE_BYTES"
RECORD_CACHE_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True)
class Settings:
    """The engine's settings as read: its idle period, its mint retry budget, and its record cache's budget."""

    idle_seconds: float
    retry_seconds: float
    cache_bytes: int


def _seconds(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _bytes(text: str) -> int | None:
    try:
        return int(text)
    except ValueError:
        return None


_READ: tuple[tuple[str, str, float | int, Callable[[str], float | int | None], Callable[[float | int], bool]], ...] = (
    (IDLE_ENV, "a number of seconds greater than 0", DEFAULT_IDLE_SECONDS, _seconds, lambda value: value > 0),
    (RETRY_ENV, "a number of seconds, 0 or more", DEFAULT_RETRY_SECONDS, _seconds, lambda value: value >= 0),
    (RECORD_CACHE_ENV, "a whole number of bytes, 0 or more", RECORD_CACHE_BYTES, _bytes, lambda value: value >= 0),
)
"""Each setting: its variable, its kind as a refusal names it, its default, how its text is read, and what of the
value read is admitted."""


def _shown(default: float | int) -> str:
    """A default as a refusal's `next` names it: seconds without a trailing `.0`, bytes as a whole number."""
    return f"{default:g}" if isinstance(default, float) else str(default)


def engine_settings(environ: Mapping[str, str]) -> Settings:
    """The engine's settings `environ` holds, each absent one at its default; the first value that is not of its kind
    refused `E-CONFIG-ENV`, `next` naming the variable, its kind and its default."""
    values = []
    for variable, kind, default, read, admitted in _READ:
        text = environ.get(variable)
        if text is None:
            values.append(default)
            continue
        value = read(text)
        if value is None or not admitted(value):
            raise fail("E-CONFIG-ENV", variable, "a setting the engine reads holds no value of its kind", kind, text,
                       f"set {variable} to {kind}, or unset it for the default ({_shown(default)})")
        values.append(value)
    return Settings(*values)


ANSWER_MARGIN_SECONDS = 15.0
"""What one operation is given beyond the mint retry budget in the answer bound (ADR-3.3.4): two cycles of
the machine and the Entry's write. A Ledger write that retries past them sends interim answers (`Engine.lost`), so
the margin never stands for a count of attempts."""


def answer_seconds(retry_seconds: float) -> float:
    """The answer bound the engine names in `engine.json`: twice the sum of its mint retry budget and
    `ANSWER_MARGIN_SECONDS`, the longest silence a client waits through (ADR-3.3.4). A side effect behind one operation
    that waits out the budget is answered within it; a Ledger write that goes on past the budget, until its eighth
    lost attempt (ADR-2.2, *The bound*), resets the wait of every client it serves or holds on the queue with each
    interim answer (`Engine.lost`), so the bound holds the 10 s between two of them and the attempts in flight, never
    the whole write."""
    return 2 * (retry_seconds + ANSWER_MARGIN_SECONDS)


def mint_retry_seconds(environ: Mapping[str, str]) -> float:
    """The mint retry budget alone, as `engine_settings` reads it: a command's own, whatever its engine was started
    with (ADR-3.2.2)."""
    return engine_settings({name: environ[name] for name in ("TESSR_MINT_RETRY_SECONDS",) if name in environ}
                           ).retry_seconds
