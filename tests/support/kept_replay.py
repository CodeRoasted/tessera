"""The answers of an engine whose every read is kept, then given again to another engine with the disk and git out of
reach (AC-601, *Nothing else decides an answer*).

The reads are kept where they leave the process, never where the engine makes them: the calls of Python that open a
file, list a folder or ask what a path is, and a `git` first on `PATH` that stands before the real one. So a read past
the engine's own record is kept here too, and is then refused if the record's own reads do not explain the answer.

`kept_and_replayed` runs both engines, each in a process of its own (`python -m support.kept_replay`). A read that the first
did not make is not given to the second: it is told, by name."""

from __future__ import annotations

import errno
import io
import json
import os
import pickle
import shutil
import stat as stat_module
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from support.kept import WATCH_ENV, Kept, Question
from support.kept_git import KEEPS, MODE_ENV, REAL_GIT_ENV, REPLAYS, TAPE_ENV
from support.world import SRC, World, run_bounded, write_lf

DAYS = 40 * 86_400
"""How much later the second engine runs."""


# -- the disk -------------------------------------------------------------------------------------------------------

class _Entry:
    """One name of a listed folder, as `os.scandir` gives it."""

    def __init__(self, folder: str, name: str):
        self.name, self.path = name, os.path.join(folder, name)

    def __fspath__(self) -> str:
        return self.path

    def stat(self, *, follow_symlinks: bool = True) -> os.stat_result:
        return os.stat(self.path, follow_symlinks=follow_symlinks)

    def _is(self, test: Callable[[int], bool], follow_symlinks: bool) -> bool:
        try:
            return test(self.stat(follow_symlinks=follow_symlinks).st_mode)
        except FileNotFoundError:
            return False

    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        return self._is(stat_module.S_ISDIR, follow_symlinks)

    def is_file(self, *, follow_symlinks: bool = True) -> bool:
        return self._is(stat_module.S_ISREG, follow_symlinks)

    def is_symlink(self) -> bool:
        return self._is(stat_module.S_ISLNK, False)



class _Listing(list):
    def __enter__(self) -> _Listing:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def close(self) -> None:
        pass


class _DiskTape:
    """Python's reads of the disk under `root`, kept or given again. A write passes, and what the engine wrote in its
    own folder during the replay is read there."""

    def __init__(self, root: Path, clone: Path, out: list[Path]):
        self.root, self.own, self.out = str(root), f"{clone}/.git/tessera/", tuple(str(path) for path in out)
        self.index = f"{self.own}index"
        self.replays = os.environ[MODE_ENV] == REPLAYS
        self.path = Path(os.environ[TAPE_ENV]) / "disk"
        self.missing: set[str] = set()
        self.real = {name: getattr(os, name) for name in ("stat", "lstat", "listdir", "scandir", "readlink", "access",
                                                           "open")}
        self.real_open = io.open
        self.kept: dict[tuple, tuple[bool, Any]] = pickle.loads(self.path.read_bytes()) if self.replays else {}

    def install(self) -> None:
        import builtins

        builtins.open = io.open = self.open
        for name in ("stat", "lstat", "listdir", "scandir", "readlink", "access"):
            setattr(os, name, getattr(self, name))
        os.open = self.low_open

    def over(self) -> None:
        if self.replays:
            self.path.with_name("missing-disk").write_text("\n".join(sorted(self.missing)), "utf-8")
        else:
            self.path.write_bytes(pickle.dumps(self.kept))

    def _place(self, path: Any) -> str | None:
        """The absolute path when it is one of the test's; None for any other, which is no input of the clone."""
        if not isinstance(path, (str, bytes, os.PathLike)):
            return None
        name = os.path.abspath(os.fsdecode(path))
        if name != self.root and not name.startswith(self.root + "/"):
            return None
        if name.startswith((*self.out, self.index)):
            return None
        if self.replays and f"{name}/".startswith(self.own):
            try:
                self.real["lstat"](name)
                return None
            except OSError:
                pass
        return name

    def _answer(self, kind: str, name: str, ask: Callable[[], Any], *more: Any) -> Any:
        key = (kind, name, *more)
        if key not in self.kept:
            if self.replays:
                self.missing.add(f"{kind} {name}")
                raise OSError(errno.EIO, "the disk is out of reach", name)
            try:
                self.kept[key] = (True, ask())
            except OSError as exc:
                self.kept[key] = (False, (exc.errno, exc.strerror))
        held, value = self.kept[key]
        if not held:
            raise OSError(*value, name)
        return value

    def open(self, file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        name = None if set(mode) & set("wax+") else self._place(file)
        if name is None:
            return self.real_open(file, mode, *args, **kwargs)

        def read() -> bytes:
            with self.real_open(name, "rb") as handle:
                return handle.read()

        data = self._answer("open", name, read)
        fd, spare = tempfile.mkstemp(prefix="replayed-")
        os.write(fd, data)
        os.close(fd)
        try:
            return self.real_open(spare, mode, *args, **kwargs)
        finally:
            os.unlink(spare)

    def low_open(self, path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        name = None if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT) else self._place(path)
        if name is None:
            return self.real["open"](path, flags, *args, **kwargs)
        with self.open(name, "rb") as handle:
            return os.dup(handle.fileno())

    def stat(self, path: Any, *, dir_fd: int | None = None, follow_symlinks: bool = True) -> os.stat_result:
        name = self._place(path) if dir_fd is None else None
        if name is None:
            return self.real["stat"](path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        return self._answer("stat", name, lambda: self.real["stat"](name, follow_symlinks=follow_symlinks),
                            follow_symlinks)

    def lstat(self, path: Any, *, dir_fd: int | None = None) -> os.stat_result:
        return self.stat(path, dir_fd=dir_fd, follow_symlinks=False)

    def access(self, path: Any, mode: int, **kwargs: Any) -> bool:
        name = self._place(path)
        if name is None:
            return self.real["access"](path, mode, **kwargs)
        return self._answer("access", name, lambda: self.real["access"](name, mode, **kwargs), mode)

    def readlink(self, path: Any, **kwargs: Any) -> Any:
        name = self._place(path)
        if name is None:
            return self.real["readlink"](path, **kwargs)
        return self._answer("readlink", name, lambda: self.real["readlink"](name))

    def listdir(self, path: Any = ".") -> list:
        name = self._place(path)
        if name is None:
            return self.real["listdir"](path)
        return list(self._answer("list", name, lambda: self.real["listdir"](name)))

    def scandir(self, path: Any = ".") -> Any:
        name = self._place(path)
        if name is None:
            return self.real["scandir"](path)
        return _Listing(_Entry(os.fsdecode(path), entry) for entry in self.listdir(name))


def _another_hour() -> None:
    real, real_ns = time.time, time.time_ns
    time.time = lambda: real() + DAYS
    time.time_ns = lambda: real_ns() + DAYS * 1_000_000_000


def _asked(root: str, clone: str, questions: str, *out: str) -> None:
    tape = _DiskTape(Path(root), Path(clone), [Path(path) for path in out])
    tape.install()
    if tape.replays:
        _another_hour()
    engine = Kept(Path(clone))
    try:
        found = engine.answers({name: tuple(question) for name, question in json.loads(questions).items()})
        proof = engine.proof()["proof"]
    finally:
        engine.stop()
        tape.over()
    print(json.dumps([proof, {name: [status, raw.decode("utf-8")] for name, (status, raw) in found.items()}]))


# -- the test's side ------------------------------------------------------------------------------------------------

def kept_and_replayed(world: World, clone: Path, questions: dict[str, Question]) -> tuple[list, list, list[str]]:
    """The proof and the answers of an engine whose reads are kept, those of one given these reads alone, and the reads that the
    second asked for and the first had not made."""
    tape, scratch, shim = (world.root / name for name in ("tape", "scratch", "tape-bin"))
    for folder in (tape, scratch, shim):
        folder.mkdir()
    tests = str(Path(__file__).parents[1])
    write_lf(shim / "git", f"#!{sys.executable} -BS\nimport sys\nsys.path.insert(0, {tests + '/support'!r})\n"
                           "from kept_git import main\nsys.exit(main(sys.argv[1:]))\n")
    (shim / "git").chmod(0o755)

    def asked(mode: str, seed: str) -> list:
        ran = run_bounded([sys.executable, "-B", "-m", "support.kept_replay", str(world.root), str(clone),
                           json.dumps(questions), str(tape), str(scratch), str(shim)], capture_output=True,
                          encoding="utf-8", cwd=scratch,
                          env={**world.env, TAPE_ENV: str(tape), MODE_ENV: mode, "TMPDIR": str(scratch),
                               REAL_GIT_ENV: shutil.which("git", path=world.env["PATH"]), "PYTHONHASHSEED": seed,
                               "PATH": f"{shim}:{world.env['PATH']}", "PYTHONPATH": f"{SRC}:{tests}",
                               WATCH_ENV: "0"})
        assert ran.returncode == 0, ran.stderr
        return json.loads(ran.stdout.splitlines()[-1])

    shutil.rmtree(clone / ".git/tessera/index", ignore_errors=True)
    first = asked(KEEPS, "1")
    clone.rename(world.root / "moved-away")
    (world.root / "home").rename(world.root / "home-moved-away")
    (clone / ".git/tessera").mkdir(parents=True)
    second = asked(REPLAYS, "2")
    missing = [path.read_text("utf-8") for path in sorted(tape.glob("missing-*"))]
    return first, second, [line for text in missing for line in text.splitlines() if line]


if __name__ == "__main__":
    _asked(*sys.argv[1:])
