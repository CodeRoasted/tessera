"""A real, small file system for a test that fills it: a `tmpfs` of a chosen size, mounted in a user and mount namespace
of its own, so no privilege is asked and the machine's own disk is never filled. The kernel then answers a write as it
does on any full disk: what fits is stored and counted, the next is `ENOSPC`."""

from __future__ import annotations

import errno
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from support.world import WAIT_SECONDS, Result, World, remove_tree, run_bounded, within

BLOCK = 4096


def mounts() -> bool:
    """Whether this machine lets an unprivileged process mount a file system in a namespace of its own."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        return run_bounded(["unshare", "-Urm", "sh", "-c", "mount -t tmpfs none /mnt"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


class SmallDisk:
    """The file system, mounted at `at` for the processes `run` starts alone; `seen` is where this process reads it."""

    def __init__(self, world: World, at: Path, holder: int):
        self.world = world
        self.at = at
        self.seen = Path(f"/proc/{holder}/root{at}")
        self._enter = ["nsenter", "-t", str(holder), "-U", "-m", "--preserve-credentials"]

    @property
    def tree(self) -> Path:
        """The working tree on the small file system, as this process reads it."""
        return self.seen / "tree"

    def hold(self, repo: Path, whole: bool = False) -> None:
        """The files of `repo`'s working tree copied to the small file system, its git directory left on the machine's,
        so what fills up is the disk of the documents alone; with `whole`, the clone copied, its git directory too."""
        run_bounded(["cp", "-a", str(repo), str(self.tree)], check=True)
        if whole:
            return
        remove_tree(self.tree / ".git")
        (self.tree / ".git").write_text(f"gitdir: {repo / '.git'}\n", "utf-8")

    def run(self, *argv: str) -> subprocess.CompletedProcess:
        return run_bounded([*self._enter, "sh", "-c", 'cd "$0" && exec "$@"', str(self.at / "tree"), *argv],
                           env=self.world._recording(self.world.env), capture_output=True)

    def git(self, *args: str) -> str:
        done = self.run("git", *args)
        assert done.returncode == 0, (args, done.stderr)
        return done.stdout.decode("utf-8")

    def tessr(self, *argv: str) -> Result:
        done = self.run(sys.executable, "-m", "tessr", *argv)
        return Result(done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8"))

    def leave(self, free: int) -> None:
        """Fill the file system but for `free` bytes, whole blocks: to its last block, then that much given back."""
        with open(self.seen / "ballast", "wb", buffering=0) as ballast:
            try:
                while True:
                    ballast.write(b"\0" * BLOCK)
            except OSError as full:
                assert full.errno == errno.ENOSPC, full
            ballast.truncate(ballast.tell() - free)

    def empty(self) -> None:
        (self.seen / "ballast").unlink()


@contextmanager
def small_disk(world: World, size: int) -> Iterator[SmallDisk]:
    at = world.root / "disk"
    at.mkdir()
    holder = subprocess.Popen(["unshare", "-Urm", "sh", "-c", 'mount -t tmpfs -o size="$1" none "$0" && echo up && cat',
                               str(at), str(size)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert within(holder.stdout.readline, "the small file system's mount") == b"up\n"
        disk = SmallDisk(world, at, holder.pid)
        try:
            yield disk
        finally:
            disk.tessr("system", "engine", "stop")
    finally:
        holder.stdin.close()
        within(holder.wait, "the end of the small file system's holder", WAIT_SECONDS)
        holder.stdout.close()
