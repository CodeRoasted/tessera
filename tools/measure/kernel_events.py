"""Tries, on this computer, what models/kept-answer takes for granted of the kernel's file events (ADR-15.2.3).

    python3 tools/measure/kernel_events.py [--dir DIR] [--writes N]

The method of ADR-15 rests on one promise: when a program's write has returned, its event is already in the queue of
whoever watches the file. Another process makes each change and says when its last system call has returned; this one
then reads the queue once, without waiting. An event that is not there by then is `missed`.

One line a case: the changes made, and how many each watch missed. `folder` is a watch of the folder, `own` one of
the file itself. The last column says whether the case came out as ADR-15 states it; the exit code is 1 when one did
not. `DIR` picks the file system tried (default: the temporary directory). Linux only. The mount needs root, and is
left out without it.
"""

from __future__ import annotations

import argparse
import ctypes
import mmap
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

MODIFY, ATTRIB, CLOSE_WRITE = 0x2, 0x4, 0x8
MOVED_FROM, MOVED_TO, CREATE, DELETE, DELETE_SELF, MOVE_SELF = 0x40, 0x80, 0x100, 0x200, 0x400, 0x800
OVERFLOW = 0x4000
WATCHED = MODIFY | ATTRIB | CLOSE_WRITE | MOVED_FROM | MOVED_TO | CREATE | DELETE | DELETE_SELF | MOVE_SELF
HEAD = struct.Struct("iIII")
LIMIT = Path("/proc/sys/fs/inotify/max_queued_events")

_libc = ctypes.CDLL(None, use_errno=True)


class Queue:
    """One inotify queue."""

    def __init__(self) -> None:
        self.fd = _libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1")

    def watch(self, path: Path) -> int:
        wd = _libc.inotify_add_watch(self.fd, os.fsencode(path), WATCHED)
        if wd < 0:
            raise OSError(ctypes.get_errno(), f"inotify_add_watch {path}")
        return wd

    def read(self) -> list[tuple[int, int]]:
        """Every event in the queue now, `(watch, mask)`; no wait."""
        found = []
        while True:
            try:
                data = os.read(self.fd, 1 << 20)
            except BlockingIOError:
                return found
            at = 0
            while at < len(data):
                wd, mask, _, length = HEAD.unpack_from(data, at)
                found.append((wd, mask))
                at += HEAD.size + length


class Writer:
    """Another process, which makes one change for each line it reads and answers once the change has returned."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen([sys.executable, __file__, "--writer"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, encoding="utf-8", bufsize=1)

    def do(self, *words: str | Path) -> None:
        self.proc.stdin.write("\t".join(map(str, words)) + "\n")
        self.proc.stdin.flush()
        if self.proc.stdout.readline() != "done\n":
            raise RuntimeError(f"the writer failed at {words}")

    def end(self) -> None:
        self.proc.stdin.close()
        self.proc.wait()


def written(path: str, text: str) -> None:
    fd = os.open(path, os.O_WRONLY)
    os.pwrite(fd, text.encode(), 0)
    os.close(fd)


def replaced(path: str, text: str) -> None:
    fd = os.open(path + ".new", os.O_WRONLY | os.O_CREAT, 0o644)
    os.write(fd, text.encode())
    os.close(fd)
    os.rename(path + ".new", path)


def stored(path: str, text: str) -> None:
    """A write through a shared memory mapping: the store, then the end of the mapping, then the close."""
    fd = os.open(path, os.O_RDWR)
    with mmap.mmap(fd, 0) as memory:
        memory[:len(text)] = text.encode()
    os.close(fd)


def held_mapping(path: str, text: str) -> None:
    """The same store, the mapping kept open: `HELD` holds it until the writer ends."""
    fd = os.open(path, os.O_RDWR)
    memory = mmap.mmap(fd, 0)
    memory[:len(text)] = text.encode()
    HELD.append((fd, memory))


HELD: list[tuple[int, mmap.mmap]] = []
CHANGES: dict[str, Callable[..., None]] = {"write": written, "replace": replaced, "map": stored,
                                           "hold": held_mapping, "rename": os.rename}


def writer() -> None:
    for line in sys.stdin:
        verb, *words = line.rstrip("\n").split("\t")
        CHANGES[verb](*words)
        print("done", flush=True)


def missed(root: Path, by: Writer, verb: str, times: int, through: str = "file") -> tuple[int, int]:
    """How many of `times` changes the folder's watch missed, and the file's own; `through` is the name written."""
    folder, file = root / "folder", root / "folder/file"
    names = {"file": file, "link": root / "elsewhere"}
    queue = Queue()
    of_folder = of_file = 0
    by_folder = queue.watch(folder)
    for at in range(times):
        own = queue.watch(file)
        queue.read()
        by.do(verb, names[through], f"{at:08d}")
        if (names[through]).read_text() != f"{at:08d}":
            raise RuntimeError("the write cannot be read")
        events = queue.read()
        of_folder += not any(wd == by_folder for wd, _ in events)
        of_file += not any(wd == own for wd, _ in events)
    os.close(queue.fd)
    return of_folder, of_file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path)
    parser.add_argument("--writes", type=int, default=5000)
    parser.add_argument("--writer", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.writer:
        writer()
        return 0
    wrong = 0

    def say(case: str, found: str, right: bool) -> None:
        nonlocal wrong
        wrong += not right
        print(f"{case}: {found}: {'as stated' if right else 'NOT AS STATED'}", flush=True)

    root = Path(tempfile.mkdtemp(prefix="kernel-events-", dir=args.dir))
    by = Writer()
    try:
        (root / "folder").mkdir()
        file = root / "folder/file"
        file.write_text("-" * 8)
        os.link(file, root / "elsewhere")
        times = args.writes
        folder, own = missed(root, by, "write", times, "link")
        say(f"{times} writes through a hard link elsewhere", f"missed by folder {folder}, own {own}",
            (folder, own) == (times, 0))
        folder, own = missed(root, by, "write", times)
        say(f"{times} writes in place", f"missed by folder {folder}, own {own}", (folder, own) == (0, 0))
        folder, own = missed(root, by, "replace", times)
        say(f"{times} files renamed into place", f"missed by folder {folder}, own {own}", (folder, own) == (0, 0))
        folder, own = missed(root, by, "map", 100)
        say("100 writes through a memory mapping, closed", f"missed by folder {folder}, own {own}",
            (folder, own) == (0, 0))
        folder, own = missed(root, by, "hold", 1)
        say("1 write through a memory mapping still open", f"missed by folder {folder}, own {own}",
            (folder, own) == (1, 1))

        queue = Queue()
        watched = queue.watch(root / "folder")
        by.do("rename", root / "folder", root / "moved")
        events = queue.read()
        say("the watched folder renamed", f"its watch {'says so' if (watched, MOVE_SELF) in [(w, m & MOVE_SELF) for w, m in events] else 'is silent'}",
            any(mask & MOVE_SELF for _, mask in events))
        by.do("write", root / "moved/file", "after....")
        say("a write in it after that", f"{len(queue.read())} events under the old name's watch", True)
        by.do("rename", root / "moved", root / "folder")
        os.close(queue.fd)

        queue = Queue()
        queue.watch(root / "folder")
        (root / "above").mkdir()
        by.do("rename", root / "folder", root / "above/folder")
        queue.read()
        by.do("rename", root / "above", root / "gone")
        silent = not queue.read()
        say("the folder above the watched one renamed", f"the watch {'is silent' if silent else 'says so'}", silent)
        by.do("rename", root / "gone/folder", root / "folder")
        os.close(queue.fd)

        queue, limit = Queue(), int(LIMIT.read_text())
        queue.watch(root / "folder")
        for at in range(limit // 2 + 1000):
            os.mkdir(root / "folder/d")
            os.rmdir(root / "folder/d")
        events = queue.read()
        say(f"a queue of {limit} overfilled", f"{len(events)} events, the last {'says that some were dropped' if events[-1][1] & OVERFLOW else 'says nothing'}",
            bool(events[-1][1] & OVERFLOW))
        os.close(queue.fd)

        if os.geteuid() == 0:
            queue = Queue()
            queue.watch(root / "folder")
            (root / "other").mkdir()
            table = Path("/proc/self/mountinfo").read_text()
            mounted = subprocess.run(["mount", "--bind", str(root / "other"), str(root / "folder")],
                                     capture_output=True, check=False)
            if mounted.returncode == 0:
                silent, told = not queue.read(), Path("/proc/self/mountinfo").read_text() != table
                subprocess.run(["umount", str(root / "folder")], check=True)
                say("a folder mounted over the watched one", f"the watch {'is silent' if silent else 'says so'}, the "
                    f"mount table {'changed' if told else 'did not change'}", silent and told)
            else:
                print(f"a folder mounted over the watched one: not tried: {mounted.stderr.decode().strip()}")
            os.close(queue.fd)
    finally:
        by.end()
        shutil.rmtree(root, ignore_errors=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
