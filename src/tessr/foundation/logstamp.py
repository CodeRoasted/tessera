"""The engine log's time stamp (UG-19.1): every line the engine process writes to its standard output or standard
error, which its client appends to `$GIT_DIR/tessera/engine.log`, starts with the UTC time it was written,
`YYYY-MM-DDTHH:MM:SS.mmmZ` and one space. A line written in several pieces is stamped once, when its first piece is
written; each line of a traceback is a line, so each is stamped. The engine installs the stamp as the first statement
it runs (`tessr.engine.engine`), so a failure of its own imports is stamped too; what the interpreter writes before
that, a failure to start Python itself, is not. This module imports nothing of `tessr`, so a broken package does not
keep it from loading. The doors' logs (`tessr.doors.doorlog`, UGD-5) write the same stamp, so it lives in the
foundation, which every process may import."""

from __future__ import annotations

import sys
import threading
from datetime import datetime, timezone
from typing import Any, TextIO


def stamp(moment: datetime) -> str:
    """`moment`, an aware time, as the log writes it: UTC, to the millisecond, `Z` (ISO 8601)."""
    utc = moment.astimezone(timezone.utc)
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"


class Stamped:
    """A text stream whose every line starts with the time its first piece was written (`stamp`) and one space. Only
    `\\n` ends a line: a carriage return inside one is text. Writes from several threads are serialised, so a stamp
    never lands inside another thread's piece; every other attribute is the wrapped stream's."""

    def __init__(self, stream: TextIO):
        self._stream = stream
        self._lock = threading.Lock()
        self._at_line_start = True

    def write(self, text: str) -> int:
        with self._lock:
            prefix = f"{stamp(datetime.now(timezone.utc))} "
            pieces = text.split("\n")
            out: list[str] = []
            for index, piece in enumerate(pieces):
                ended = index < len(pieces) - 1
                if self._at_line_start and (piece or ended):
                    out.append(prefix)
                    self._at_line_start = False
                out.append(piece)
                if ended:
                    out.append("\n")
                    self._at_line_start = True
            self._stream.write("".join(out))
        return len(text)

    def flush(self) -> None:
        self._stream.flush()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


def stamp_standard_streams() -> None:
    """Stamp every line this process writes to `sys.stdout` and `sys.stderr`, each flushed at its end of line, so the
    two streams' lines reach the log in the order they were written, each ended by LF on every OS: a text stream on
    Windows would end it CRLF."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        stream.reconfigure(line_buffering=True, newline="\n")
        setattr(sys, name, Stamped(stream))
