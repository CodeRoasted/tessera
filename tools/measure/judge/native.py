"""The compiled part of a build, against its own Python path.

A build may ship compiled programs or modules for some commands, with the same answers from Python where none loads.
Nothing here is told by the build, so no name, setting or notice of its own is trusted:

- its compiled files are every ELF file of its installation (`compiled_files`);
- its `variants` are copies of that installation with those files changed: all taken out, as on a machine for which none
  was built; each taken out alone; each module cut to its first 100 bytes, and each replaced by one that needs a library
  the machine lacks, so that it does not load. A program taken out is replaced by the Python entry point its package
  declares. A program is never cut: with nothing to start, nothing can fall back;
- `unused` says which compiled file answered nothing, read from the kernel: the files a process holds mapped, and its
  notice (inotify) of each program started and of each Python started from the installation."""

from __future__ import annotations

import ctypes
import os
import shutil
import struct
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from side import Box, Instrument

IN_OPEN = 0x20
EVENT = struct.Struct("iIII")
ENTRY = "from tessr.doors.cli import main"
CUT_BYTES = 100


def compiled_files(binaries: Path) -> list[Path]:
    """Every ELF file under the virtual environment of `binaries`, pip's own and links left out."""
    found = []
    for path in sorted(binaries.parent.rglob("*")):
        if path.is_file() and not path.is_symlink() and "pip" not in path.parts:
            with path.open("rb") as held:
                if held.read(4) == b"\x7fELF":
                    found.append(path)
    return found


def is_program(path: Path) -> bool:
    """Whether a compiled file is a program: it stands in `bin`, or it names a loader."""
    return path.parent.name == "bin" or b"/ld-linux" in path.read_bytes()[:4096]


def copied(binaries: Path, target: Path) -> Path:
    """The virtual environment of `binaries` copied to `target`, its scripts started by its own Python: its `bin`."""
    venv = binaries.parent
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(venv, target, symlinks=True)
    for script in (target / "bin").iterdir():
        if script.is_file() and not script.is_symlink():
            data = script.read_bytes()
            if data.startswith(b"#!"):
                script.write_bytes(data.replace(str(venv).encode(), str(target).encode()))
    return target / "bin"


def _gone(file: Path) -> None:
    file.unlink()
    if file.parent.name == "bin" and file.name == "tessr":
        file.write_text(f"#!{file.parent}/python\nimport sys\n{ENTRY}\nsys.exit(main())\n", "utf-8")
        file.chmod(0o755)


def _cut(file: Path) -> None:
    file.write_bytes(file.read_bytes()[:CUT_BYTES])


def _unlinked(file: Path) -> None:
    """`file` replaced by a module linked to a library that is nowhere."""
    beside = file.parent / "judge-build"
    beside.mkdir()
    try:
        (beside / "a.c").write_text("int judge_absent(void) { return 1; }\n")
        (beside / "b.c").write_text("int judge_absent(void); int judge_present(void) { return judge_absent(); }\n")
        for argv in (["-o", "libjudgeabsent.so", "a.c"], ["-o", "made.so", "b.c", "-L.", "-Wl,--no-as-needed", "-ljudgeabsent"]):
            subprocess.run(["cc", "-shared", "-fPIC", *argv], cwd=beside, check=True, capture_output=True)
        shutil.copyfile(beside / "made.so", file)
    finally:
        shutil.rmtree(beside)


@dataclass
class Variant:
    name: str
    make: Callable[[], Path]
    """The variant's `bin` directory, made when asked for."""
    whole: bool
    """Whether every set is asked of it, or the sets of the compiled part's own inputs alone."""


def variants(binaries: Path, files: list[Path], where: Path) -> list[Variant]:
    venv = binaries.parent

    def changed(name: str, change: Callable[[Path], None], chosen: list[Path]) -> Callable[[], Path]:
        def make() -> Path:
            plain = copied(binaries, venv.with_name(f"{venv.name}-{name.replace(' ', '-').replace('/', '-')}"))
            for file in chosen:
                change(plain.parent / file.relative_to(venv))
            return plain
        return make

    out = [Variant("installed", lambda: binaries, True), Variant("python", changed("python", _gone, files), True)]
    modules = [file for file in files if not is_program(file)]
    for file in files if len(files) > 1 else []:
        out.append(Variant(f"without {file.name}", changed(f"without {file.name}", _gone, [file]), False))
    if modules:
        out += [Variant("cut", changed("cut", _cut, modules), False),
                Variant("unlinked", changed("unlinked", _unlinked, modules), False)]
    return out


def mapped(pids: list[int], file: Path) -> bool:
    """Whether a process of `pids` holds `file` mapped, or runs it."""
    for pid in pids:
        try:
            held = Path(f"/proc/{pid}/maps").read_text("utf-8", "replace")
        except OSError:
            continue
        if str(file) in held:
            return True
    return False


class Watch:
    """The compiled programs and the Pythons started from one installation, counted as they happen."""

    def __init__(self, binaries: Path):
        self.files = compiled_files(binaries)
        self.programs = [file for file in self.files if is_program(file)]
        self.modules = [file for file in self.files if not is_program(file)]
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.descriptor = self.libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.descriptor < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1")
        self.python = self._added(binaries.parent / "pyvenv.cfg")
        self.compiled = {self._added(file) for file in self.programs}

    def _added(self, path: Path) -> int:
        watched = self.libc.inotify_add_watch(self.descriptor, os.fsencode(path), IN_OPEN)
        if watched < 0:
            raise OSError(ctypes.get_errno(), f"inotify_add_watch {path}")
        return watched

    def taken(self) -> tuple[int, int]:
        """The compiled programs opened and the Pythons started since the last call."""
        opened = started = 0
        while True:
            try:
                data = os.read(self.descriptor, 65536)
            except BlockingIOError:
                return opened, started
            at = 0
            while at < len(data):
                watched, _mask, _cookie, length = EVENT.unpack_from(data, at)
                at += EVENT.size + length
                opened += watched in self.compiled
                started += watched == self.python

    def close(self) -> None:
        os.close(self.descriptor)


def unused(box: Box, repo: Path, reads: dict[str, Callable[[], Any]]) -> list[str]:
    """What fell back to Python with no word of it: each program that starts Python for one of `reads` on a warm engine,
    and each module no engine holds once every one was asked. `box` runs a copy of the build that nothing else runs."""
    watch = Watch(box.binaries)
    faults = []
    try:
        for ask in reads.values():
            ask()
        time.sleep(1)
        for name, ask in reads.items():
            watch.taken()
            ask()
            opened, started = watch.taken()
            if watch.programs and (not opened or started):
                faults.append(f"{name}: {opened} compiled programs opened, Python started {started} times")
        pid = box.engine(repo)
        if watch.modules and pid is None:
            raise Instrument("no engine is there to read")
        from bench import processes
        faults += [f"{file.name}: no engine holds it" for file in watch.modules if not mapped(processes(pid), file)]
    finally:
        watch.close()
    return faults
