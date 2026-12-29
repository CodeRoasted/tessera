"""The engine log's time stamp: every line the engine process writes to its standard output or standard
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
import traceback
from datetime import datetime, timezone
from typing import Any, TextIO

UNTOLD = "its text is not written here, since it can hold a value of a command's environment"


def stamp(moment: datetime) -> str:
    """`moment`, an aware time, as the log writes it: UTC, to the millisecond, `Z` (ISO 8601)."""
    utc = moment.astimezone(timezone.utc)
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"


def trace(failure: BaseException) -> str:
    """The traceback of `failure` as a log keeps it (ADR-3.2.2, *Secrets*): each exception of its chain by its type and
    the lines of code it went through, never by its text, which can quote git or a variable."""
    chain: list[tuple[BaseException, str]] = []
    seen: set[int] = set()
    found: BaseException | None = failure
    link = ""
    while found is not None and id(found) not in seen:
        seen.add(id(found))
        chain.append((found, link))
        if found.__cause__ is not None:
            found, link = found.__cause__, "\nThe above exception was the direct cause of the following exception:\n\n"
        elif not found.__suppress_context__:
            found, link = found.__context__, "\nDuring handling of the above exception, another exception occurred:\n\n"
        else:
            found = None
    return "".join(f"Traceback (most recent call last):\n{''.join(traceback.format_tb(each.__traceback__))}"
                   f"{type(each).__module__}.{type(each).__qualname__}: {UNTOLD}\n{after}"
                   for each, after in reversed(chain))


def trace_without_text() -> None:
    """Have this process write each failure that nothing catches as `trace` says, whichever thread meets it."""
    def written(failure: BaseException | None) -> None:
        if failure is not None:
            sys.stderr.write(trace(failure))

    def in_thread(args: Any) -> None:
        if args.exc_type is not SystemExit:
            written(args.exc_value)

    sys.excepthook = lambda kind, failure, frames: written(failure)
    threading.excepthook = in_thread
    sys.unraisablehook = lambda args: written(args.exc_value)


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
