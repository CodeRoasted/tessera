"""What one side effect has done so far, kept for a refusal that comes after it (ADR-3.2.2)."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace

from .. import quantity
from . import runtime
from .errors import TesseraError

LANDED = "; already landed: "


def listed(landed: dict[str, list[str]]) -> str:
    """Each Ledger of `landed`, in key order, with what it was given."""
    return "; ".join(f"{key} ({', '.join(landed[key])})" if landed[key] else key
                     for key in sorted(landed, key=lambda key: key.encode("utf-8", "surrogateescape")))


@dataclass
class Acted:
    """`landed`, what each Ledger that a push or a local write moved was given, by key; `written`, the files of `worktree`
    that it wrote, each once, `/` between the parts, none of `git_dir`."""

    worktree: str
    git_dir: str
    landed: dict[str, list[str]] = field(default_factory=dict)
    written: dict[str, None] = field(default_factory=dict)

    def wrote(self, path: str | os.PathLike[str]) -> None:
        """The whole file `path` is in its place."""
        folder, name = os.path.split(os.path.abspath(path))
        full = os.path.join(os.path.realpath(folder), name)
        if _below(full, self.worktree) and not _below(full, self.git_dir):
            self.written[os.path.relpath(full, self.worktree).replace(os.sep, "/")] = None

    def told(self, refused: TesseraError) -> TesseraError:
        """`refused`, its every message ending with what was done (ADR-2.2, rule 2); unchanged where nothing was, or where a
        push of several ledgers already named what landed."""
        if any(LANDED in diagnostic.message for diagnostic in refused.diagnostics):
            return refused
        tail = LANDED + listed(self.landed) if self.landed else "; already written: " + (
            next(iter(self.written)) if len(self.written) == 1 else quantity(len(self.written), "file", "files")
        ) if self.written else ""
        if not tail:
            return refused
        said = [replace(diagnostic, message=diagnostic.message + tail) for diagnostic in refused.diagnostics]
        return TesseraError(said if refused.is_list else said[0], refused.extra, refused.listing)


_ACT: ContextVar[Acted | None] = ContextVar("tessr_acted", default=None)


@contextmanager
def acting(worktree: str | os.PathLike[str], git_dir: str | os.PathLike[str]) -> Iterator[Acted]:
    """The side effect that this thread runs in `worktree`, from its first write to its answer."""
    act = Acted(os.path.realpath(worktree), os.path.realpath(git_dir))
    token, writing = _ACT.set(act), runtime.ON_WRITE.set(act.wrote)
    try:
        yield act
    finally:
        runtime.ON_WRITE.reset(writing)
        _ACT.reset(token)


def land(key: str, given: Sequence[str] = ()) -> None:
    act = _ACT.get()
    if act is not None:
        held = act.landed.setdefault(key, [])
        held.extend(item for item in given if item not in held)


def _below(path: str, folder: str) -> bool:
    try:
        return os.path.commonpath((path, folder)) == folder
    except ValueError:  # two drives
        return False
