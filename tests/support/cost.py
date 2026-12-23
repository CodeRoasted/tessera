"""What an answer tells of its cost, and an engine of its proof and its native parts, read by their form: the
`Server-Timing` header (AC-draft-e40477-1), the line `kept` of `tessr system engine status` (AC-draft-feeced-2) and its
line `native` (AC-draft-feeced-5). A reason changes with the build and the machine, so none is written here."""

from __future__ import annotations

import re
from dataclasses import dataclass

PARTS = ("command", "search", "hint")
"""The native parts, in the order the line `native` gives them."""
UNASKED = "nothing asked yet"
"""The line `kept` of an engine that no `find`, `brief` or hint has reached."""
KEEPS_NOTHING = {"TESSR_KEPT_STATE_BYTES": "0"}
"""The environment of an engine that keeps no state, whatever the build can keep: it waits for no refresh."""

_TIMING = re.compile(r"engine;dur=(?P<engine>\d+\.\d+), ?refresh;dur=(?P<refresh>\d+(?:\.\d+)?);desc=\"(?P<count>\d+)\"")


@dataclass(frozen=True)
class Cost:
    """An answer's cost: the engine's milliseconds, those it waited for refreshes, and how many it waited for."""

    engine: float
    refresh: float
    refreshes: int


def cost(header: str | None) -> Cost:
    """The cost `header` states, an answer's `Server-Timing`. The engine's milliseconds are written with decimals,
    since the target they are read against is 1 ms."""
    assert header is not None, "the answer holds no Server-Timing header"
    stated = _TIMING.fullmatch(header)
    assert stated, f"Server-Timing is not engine;dur=<ms>, refresh;dur=<ms>;desc=\"<n>\": {header!r}"
    return Cost(float(stated["engine"]), float(stated["refresh"]), int(stated["count"]))


def one_line(reason: object) -> str:
    """`reason`, a reason as a status line holds it: some text, on one line."""
    assert isinstance(reason, str) and reason.strip() == reason != "" and reason.isprintable(), f"no reason: {reason!r}"
    return reason


def native_text(in_python: dict[str, str]) -> str:
    """The value of the line `native` for the reasons `in_python` gives: the native parts in order, or `none`, then each
    part that runs in Python with its reason."""
    assert set(in_python) <= set(PARTS), f"in_python names a part that does not exist: {in_python}"
    native = ", ".join(part for part in PARTS if part not in in_python) or "none"
    python = ", ".join(f"{part} ({one_line(in_python[part])})" for part in PARTS if part in in_python)
    return f"{native}; in Python: {python}" if python else native
