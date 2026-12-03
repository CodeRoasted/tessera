"""The engine log's stamp (UG-19.1): `Stamped` starts every line with the time its first piece was written and one
space, whatever pieces the line is written in."""

from __future__ import annotations

import io
import re
from datetime import datetime, timedelta, timezone

import pytest

from tessr.foundation.logstamp import Stamped, stamp

STAMP = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z "


def test_a_stamp_is_utc_to_the_millisecond_with_z():
    paris = timezone(timedelta(hours=1))
    assert stamp(datetime(2026, 11, 5, 15, 3, 7, 123999, tzinfo=paris)) == "2026-11-05T14:03:07.123Z"


@pytest.mark.parametrize("pieces, lines", [
    (["one line\n"], ["one line"]),
    (["two\nlines\n"], ["two", "lines"]),
    (["in ", "three ", "pieces\n"], ["in three pieces"]),
    (["\n"], [""]),
    (["a carriage\rreturn is text\n"], ["a carriage\rreturn is text"]),
    (["Traceback (most recent call last):\n  File \"x\", line 1\n", "ValueError: no\n"],
     ["Traceback (most recent call last):", "  File \"x\", line 1", "ValueError: no"]),
], ids=("one-line", "two-lines", "pieces", "empty-line", "carriage-return", "traceback"))
def test_every_line_is_stamped_once_whatever_its_pieces(pieces, lines):
    target = io.StringIO()
    stamped = Stamped(target)
    for piece in pieces:
        assert stamped.write(piece) == len(piece), f"write({piece!r}) does not count what it was given"
    written = target.getvalue()
    expected = "".join(f"{STAMP}{re.escape(line)}\n" for line in lines)
    assert re.fullmatch(expected, written), f"{pieces!r} were written as {written!r}, not one stamp per line"


def test_a_line_left_open_is_stamped_once_when_it_ends():
    target = io.StringIO()
    stamped = Stamped(target)
    stamped.write("open")
    stamped.write("")
    stamped.write(" then closed\nnext")
    assert re.fullmatch(f"{STAMP}open then closed\n{STAMP}next", target.getvalue()), repr(target.getvalue())


def test_each_line_of_a_stamped_standard_stream_ends_in_lf_whatever_the_os_s_line_end(monkeypatch):
    """A standard stream opened as Windows opens it, translating each LF to CRLF, writes LF once stamped (AC-236): the
    engine log's lines end in LF on every OS."""
    from tessr.foundation import logstamp

    raw = io.BytesIO()
    monkeypatch.setattr(logstamp.sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\r\n"))
    monkeypatch.setattr(logstamp.sys, "stderr", io.TextIOWrapper(raw, encoding="utf-8", newline="\r\n"))
    logstamp.stamp_standard_streams()
    print("tessr engine: another engine already serves this clone", file=logstamp.sys.stderr)
    written = raw.getvalue()
    assert written.endswith(b" tessr engine: another engine already serves this clone\n") and b"\r" not in written, \
        written
