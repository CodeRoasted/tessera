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
