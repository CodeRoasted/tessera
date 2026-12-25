"""A clone whose git log and whose Tessera files are days old. git writes the time of the day in its log, so the log is
rewritten as git would have written it then; a `tessr` run then is told another time of the day, its engine included."""

from __future__ import annotations

from pathlib import Path

from support.world import SRC, World, path_first, write_sitecustomize

DAY = 24 * 60 * 60

SHIFTED = """
import datetime as _datetime, sys as _sys, time as _time
_time.time = lambda _was=_time.time: _was() + ({seconds})
_time.time_ns = lambda _was=_time.time_ns: _was() + ({seconds}) * 1_000_000_000
_real = _datetime.datetime
class _Shifted(_real):
    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(_time.time(), tz)
    @classmethod
    def utcnow(cls):
        return cls.now(_datetime.timezone.utc).replace(tzinfo=None)
_datetime.datetime = _Shifted
for _module in [one for name, one in list(_sys.modules.items()) if name.startswith("tessr")]:
    if getattr(_module, "datetime", None) is _real:
        _module.datetime = _Shifted
"""


def as_if(world: World, seconds: int) -> dict[str, str]:
    """The environment of a `tessr`, and of the engine it starts, whose clock is `seconds` off."""
    shim = world.root / f"clock{seconds}"
    write_sitecustomize(shim, SHIFTED.format(seconds=seconds))
    return {"PYTHONPATH": path_first(shim, str(SRC))}


def expired(world: World, repo: Path, ref: str, days: int) -> str:
    """The log of `ref` made `days` older, then expired by git at the ages its manual gives, 90 days and 30 for an
    entry that the tip does not lead to; what is left of it. They are passed, since a git may have others for its own: 2.56.1
    drops every entry after 30 days."""
    path = repo / ".git/logs" / ref
    lines = []
    for line in path.read_bytes().splitlines(keepends=True):
        head, tab, words = line.partition(b"\t")
        who, at, zone = head.rstrip(b"\n").rsplit(b" ", 2)
        lines.append(b" ".join((who, str(int(at) - days * DAY).encode("ascii"), zone)) + (tab + words if tab else b"\n"))
    path.write_bytes(b"".join(lines))
    world.git(repo, "reflog", "expire", "--expire=90.days", "--expire-unreachable=30.days", ref)
    return path.read_text("utf-8")
