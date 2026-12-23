"""The engine's side of the native command (ADR-3.2.1.1): which program it serves, and the frames of a command line it is
asked and of the bytes it answers.

The program sends its command line as it was given it, NUL after each part: the terminals it prints on, the folder it
found its clone in, then each word after `tessr`, or the hook's event whole. It is answered the exit code and the length
of standard output on one line, then the bytes of standard output and of standard error. Any status but 200 means that
the program hands the command to its Python."""

from __future__ import annotations

import os
import stat
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol
from urllib.parse import unquote_to_bytes

from ..foundation.runtime import stated
from ..foundation.wire import PACKAGE, PROGRAM_SCRIPT

Ask = Callable[[str, str, dict[str, Any]], tuple[int, dict[str, Any]]]
"""A request of the program's own path served by the engine: its status and its payload."""


def framed(code: int, out: bytes, err: bytes) -> bytes:
    """The bytes a program is answered."""
    return b"%d %d\n" % (code, len(out)) + out + err


class Reads(Protocol):
    """What the doors answer a command line with, inside the engine: the exit code and the bytes of standard output and
    of standard error; None where the program's Python must."""

    def read(self, line: list[bytes], terminals: int, clone: object, ask: Ask) -> tuple[int, bytes, bytes] | None: ...

    def hook(self, event: bytes, ask: Ask) -> tuple[int, bytes, bytes] | None: ...


@dataclass(frozen=True)
class Question:
    """A program's request body, read: `terminals`, bits of `wire.OUT_IS_TERMINAL` and the two after it, `folder`, and what follows them."""

    terminals: int
    folder: bytes
    rest: bytes

    @classmethod
    def read(cls, raw: bytes) -> Question | None:
        terminals, first, after = raw.partition(b"\0")
        folder, second, rest = after.partition(b"\0")
        if not (first and second and len(terminals) == 1 and terminals.isdigit()):
            return None
        return cls(int(terminals), folder, rest)

    @property
    def words(self) -> list[bytes]:
        """The words after `tessr`, each ended by a NUL."""
        return self.rest.split(b"\0")[:-1]


class ServedProgram:
    """The one native command the engine serves (ADR-3.2.1.1): the program whose own Python last named the engine's
    package. It is kept with what its Python had just read to get here: the script beside the program, which holds that
    Python's path, and the files by which git tells the clone of a folder (`_repository`). When one of them has changed,
    the next command is Python's, and names the program again."""

    def __init__(self, git_dir: str | None) -> None:
        self.lock = threading.Lock()
        self.package = os.fsencode(PACKAGE)
        self.git_dir = git_dir
        self.common_dir = None if git_dir is None else _common_dir(git_dir)
        self.kept: tuple[bytes, tuple[object, ...]] | None = None

    def admits(self, program: str | None, package: str | None) -> bool:
        """Whether a request that names `program` and `package`, each a header's value or None, is served. A Python
        names its package, is always served, and settles which program is served next; a program names none."""
        if program is None:
            return True
        path = unquote_to_bytes(program)
        with self.lock:
            if package is None:
                return self.kept is not None and self.kept == (path, self._witness(path))
            if unquote_to_bytes(package) == self.package:
                witness = self._witness(path)
                self.kept = None if witness is None else (path, witness)
            elif self.kept is not None and self.kept[0] == path:
                self.kept = None
            return True

    @property
    def clone(self) -> object:
        """What git last read of the clone's configuration for the program served."""
        kept = self.kept
        return None if kept is None else kept[1]

    def _witness(self, program: bytes) -> tuple[object, ...] | None:
        script = stated(os.path.join(os.path.dirname(program), os.fsencode(PROGRAM_SCRIPT)))
        if script is None or self.git_dir is None or self.common_dir is None:
            return None
        return (script, *_repository(self.git_dir, self.common_dir))


def _repository(git_dir: str, common: str) -> tuple[object, ...]:
    """What git reads to say which working tree a folder lies in: the clone's configuration and the working tree's own,
    and whether the parts that make a directory a repository are there. A checkout rewrites `HEAD` and changes nothing
    here."""
    return (stated(f"{common}/config"), stated(f"{git_dir}/config.worktree"), _is_file(f"{git_dir}/HEAD"),
            os.path.isdir(f"{common}/objects"), os.path.isdir(f"{common}/refs"))


def _common_dir(git_dir: str) -> str:
    """The clone's directory that a linked working tree's `git_dir` shares, `git_dir` itself in the main one."""
    try:
        named = Path(git_dir, "commondir").read_bytes()
    except OSError:
        return git_dir
    return os.path.join(git_dir, os.fsdecode(named.rstrip(b"\r\n")))


def _is_file(path: str) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (OSError, ValueError):
        return False
