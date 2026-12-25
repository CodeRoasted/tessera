"""What a test damages in an object store, one object or one pack at a time (ADR-29.2.5), and how many fetches an answer
then takes."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from support.lacking import ended
from support.world import SRC, WAIT_SECONDS, World, run_bounded, deletable


def rewritten(path: Path, data: bytes) -> None:
    deletable(path).unlink()
    path.write_bytes(data)


def the_pack(repo: Path) -> Path:
    (pack,) = (repo / ".git/objects/pack").glob("*.pack")
    return pack


def one_pack(world: World, repo: Path) -> Path:
    """Every object of `repo` in one pack, each whole there, so that a damage touches the object it stands in alone."""
    world.git(repo, "repack", "-q", "-a", "-d", "-F", "--window=0")
    for path in (repo / ".git/objects").glob("[0-9a-f][0-9a-f]/*"):
        deletable(path).unlink()
    return the_pack(repo)


def object_damaged(world: World, repo: Path, pack: Path, oid: str) -> None:
    """The middle of what `pack` holds of the object `oid` changed."""
    listed = run_bounded(["git", "show-index"], cwd=repo, env=world.env, input=pack.with_suffix(".idx").read_bytes(),
                         capture_output=True, check=True).stdout.decode()
    starts = {row.split()[1]: int(row.split()[0]) for row in listed.splitlines()}
    data = pack.read_bytes()
    end = min([start for start in starts.values() if start > starts[oid]], default=len(data) - 20)
    middle = (starts[oid] + end) // 2
    rewritten(pack, data[:middle] + bytes(byte ^ 0xFF for byte in data[middle:middle + 4]) + data[middle + 4:])


def is_whole(world: World, repo: Path) -> None:
    done = run_bounded(["git", "fsck"], cwd=repo, env=world.env, capture_output=True)
    words = (done.stdout + done.stderr).decode("utf-8", "replace")
    assert done.returncode == 0 and not re.search("missing|broken|error", words), words[-600:]


def alone(world: World, repo: Path, promised: bool = True) -> dict[str, Path]:
    """Every object of `repo`, each in a pack of its own, one that a promisor remote gave where it is `promised`; the pack
    of each. So many packs would have git gather them after a fetch, in a `git gc` of its own that reads the damaged one:
    a partial clone is told not to."""
    if promised:
        world.git(repo, "config", "gc.auto", "0")
    while True:  # a tree that is lacking hides what lies below it
        listed = [line.split()[0] for line in
                  world.git(repo, "rev-list", "--objects", "--missing=print", "--all").splitlines()]
        lacked = [oid[1:] for oid in listed if oid.startswith("?")]
        if not lacked:
            break
        for oid in lacked:
            world.git(repo, "cat-file", "-e", oid)
    aside = world.root / "alone"
    aside.mkdir()
    named = {}
    for oid in listed:
        done = run_bounded(["git", "pack-objects", "-q", str(aside / "pack")], cwd=repo, env=world.env,
                           input=f"{oid}\n".encode(), capture_output=True, check=True)
        named[oid] = f"pack-{done.stdout.decode().strip()}"
        if promised:
            (aside / f"{named[oid]}.promisor").write_bytes(b"")
    store = repo / ".git/objects/pack"
    for path in [*store.iterdir(), *(repo / ".git/objects").glob("??/*")]:
        deletable(path).unlink()
    for path in aside.iterdir():
        shutil.copyfile(path, store / path.name)
    return {oid: store / f"{name}.pack" for oid, name in named.items()}


def spoilt_end(pack: Path) -> None:
    """The last bytes of the one object of `pack` changed."""
    data = pack.read_bytes()
    deletable(pack).unlink()
    pack.write_bytes(data[:-26] + bytes(byte ^ 0xFF for byte in data[-26:-22]) + data[-22:])


def spoilt_start(pack: Path) -> None:
    """The type of the one object of `pack` made one that git does not know: git calls the object missing."""
    data = pack.read_bytes()
    deletable(pack).unlink()
    pack.write_bytes(data[:12] + bytes([data[12] & 0x8F]) + data[13:])


def fetches(trace: Path) -> int:
    """How many `git fetch` the traced commands started, git's own children included."""
    return trace.read_text("utf-8", "replace").count("built-in: git fetch") if trace.exists() else 0


def of_git(trace: Path) -> list[str]:
    """The fetches that git started of its own accord, for an object that it lacked: Tessera's own name the option."""
    return [line for line in trace.read_text("utf-8", "replace").splitlines()
            if "built-in: git fetch" in line and "--no-auto-maintenance" not in line] if trace.exists() else []


def asked(world: World, repo: Path, *argv: str, json: bool = True) -> tuple[tuple[int, str], int]:
    """What `tessr` answers, in JSON or in words, and how many fetches it took. It is ended at the twentieth: git 2.34.1
    fetches an object of a damaged pack without end."""
    trace = world.root / "trace.txt"
    deletable(trace).unlink(missing_ok=True)
    env = {**world.env, "GIT_TRACE": str(trace), "PYTHONPATH": str(SRC)}
    said = tempfile.TemporaryFile()  # a pipe that nobody reads fills, and holds the command
    running = subprocess.Popen([sys.executable, "-P", "-m", "tessr", *argv, *(["--json"] if json else [])],
                               cwd=repo, env=env, stdout=said,
                               stderr=subprocess.DEVNULL if json else subprocess.STDOUT, start_new_session=os.name != "nt")
    by = time.monotonic() + WAIT_SECONDS
    try:
        while running.poll() is None and fetches(trace) < 20 and time.monotonic() < by:
            time.sleep(0.05)
        answered = running.poll()
    finally:
        if running.poll() is None:
            if os.name == "nt":
                running.kill()
            else:
                os.killpg(running.pid, signal.SIGKILL)
    running.wait(timeout=WAIT_SECONDS)
    said.seek(0)
    out = said.read().decode("utf-8", "replace")
    said.close()
    ended(world, repo)
    return (-1 if answered is None else answered, out), fetches(trace)
