"""A `git` first on an engine's PATH that logs every git process the engine starts (ADR-29, AC-306 to AC-309): its
arguments, its parent, and for a `git cat-file --batch` every line written to it; that holds a lock on a file of its
own for as long as it or any process it started runs, the liveness truth of a process the engine started; and that,
for `git cat-file --batch`, relays to the real git and alters its answers as the case file says (AC-307)."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from tessr.foundation.lock import held
from tessr.foundation.runtime import remove

from support.appending import APPEND
from support.scene import scene
from support.world import SRC, WAIT_SECONDS, World, command_shim, path_first, run_bounded, write_lf

RELAY = APPEND + r'''import json
import os
import subprocess
import sys
import threading
import time

LOG = os.environ["TESSR_TEST_GIT_LOG"]
REAL = os.environ["TESSR_TEST_REAL_GIT"]
INJECTED = b"fatal: injected\n"

if os.name == "nt":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    class Entry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                    ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("ppid", wintypes.DWORD), ("priority", ctypes.c_long), ("flags", wintypes.DWORD),
                    ("exe", ctypes.c_char * 260)]

    kernel32.Process32First.argtypes = kernel32.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    HOLD = ("import msvcrt, os, sys, time\n"
            "fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT | os.O_BINARY, 0o600)\n"
            "os.lseek(fd, 1 << 30, os.SEEK_SET)\n"
            "msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)\n"
            "time.sleep(3600)\n")

    def lock_own(path):
        """The lock `tessr.foundation.lock.held` reads on Windows: the byte at offset 2**30, let go with the process."""
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_BINARY, 0o600)
        os.lseek(fd, 1 << 30, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return fd

    def processes():
        """Every process's parent and program file name, as the system's process snapshot names them."""
        snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)
        table = {}
        try:
            entry = Entry(size=ctypes.sizeof(Entry))
            found = kernel32.Process32First(snapshot, ctypes.byref(entry))
            while found:
                table[entry.pid] = (entry.ppid, entry.exe.decode("mbcs").lower())
                found = kernel32.Process32Next(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        return table

    # Run by its `git.exe`, a launcher that starts the interpreter its first line names and waits for it, the relay is
    # known by the launcher's pid, the process its caller started; between the two, a virtual environment's
    # `python.exe` starts the base interpreter, one more process. The launcher is the nearest ancestor run from a
    # file of this program's name.
    pid, ppid = os.getpid(), os.getppid()
    if sys.argv[0].lower().endswith(".exe"):
        table, name, seen = processes(), os.path.basename(sys.argv[0]).lower(), set()
        while ppid in table and ppid not in seen and table[ppid][1] != name:
            seen.add(ppid)
            ppid = table[ppid][0]
        if ppid not in table or ppid in seen:
            raise OSError(f"no ancestor of process {pid} runs {name}")
        pid, ppid = ppid, table[ppid][0]
else:
    import fcntl

    def lock_own(path):
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd

    pid, ppid = os.getpid(), os.getppid()


def append(name, record):
    """One whole line appended, in one write."""
    _append(os.path.join(LOG, name), json.dumps(record) + "\n")


lock = lock_own(os.path.join(LOG, "live", str(pid)))
argv = sys.argv[1:]
started_in = {name: value for name, value in os.environ.items() if name.upper().startswith("GIT_")}
append("calls.jsonl", {"pid": pid, "ppid": ppid, "argv": argv, "cwd": os.getcwd(), "env": started_in})
lent = os.environ.get("TESSR_TEST_LENT")
for named in ("GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES") if lent else ():
    for entry in os.environ.get(named, "").split(os.pathsep):
        if not os.path.isdir(entry) or os.path.basename(entry) == "objects":
            continue
        copy = os.path.join(lent, "".join(char if char.isalnum() else "_" for char in entry))
        for folder in [name for name in os.listdir(entry) if len(name) == 2 or name == "pack"]:
            os.makedirs(os.path.join(copy, folder), exist_ok=True)
            for name in os.listdir(os.path.join(entry, folder)):
                with open(os.path.join(entry, folder, name), "rb") as held:
                    data = held.read()
                beside = os.path.join(copy, folder, f"{name}.{pid}")
                with open(beside, "wb") as made:
                    made.write(data)
                try:
                    os.replace(beside, os.path.join(copy, folder, name))
                except PermissionError:  # Windows: another relay puts the same object there now, one name and one content
                    if not os.path.exists(os.path.join(copy, folder, name)):
                        raise
                    os.unlink(beside)
inherit = {"pass_fds": (lock,)} if os.name != "nt" else {}
if not ("cat-file" in argv and "--batch" in argv):
    sys.exit(subprocess.run([REAL, *argv], **inherit).returncode)

case_file = os.path.join(LOG, "case.json")
case = json.load(open(case_file, encoding="utf-8")) if os.path.exists(case_file) else {}
mode, k = case.get("mode"), case.get("k", 0)
if mode == "die-once":
    try:
        os.close(os.open(os.path.join(LOG, "claimed"), os.O_WRONLY | os.O_CREAT | os.O_EXCL))
        mode = "die"
    except FileExistsError:
        mode = None
only, turn = case.get("only"), 0
while only is not None:
    turn += 1
    try:
        os.close(os.open(os.path.join(LOG, f"turn-{turn}"), os.O_WRONLY | os.O_CREAT | os.O_EXCL))
        break
    except FileExistsError:
        pass
if turn and turn != only:
    mode = None
child = subprocess.Popen([REAL, *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE, **inherit)
asked = open(os.path.join(LOG, f"batch-{pid}.in"), "ab")


def feed():
    for line in sys.stdin.buffer:
        asked.write(line)
        asked.flush()
        try:
            child.stdin.write(line)
            child.stdin.flush()
        except (BrokenPipeError, OSError):
            break
    else:
        append("closed.jsonl", {"pid": pid, "at": time.time()})
    try:
        child.stdin.close()
    except OSError:
        pass


def said():
    sys.stderr.buffer.write(INJECTED)
    sys.stderr.flush()


def fail(code):
    said()
    child.kill()
    child.wait()
    os._exit(code)


threading.Thread(target=feed, daemon=True).start()
out = sys.stdout.buffer
answered = 0
while True:
    if mode == "die" and answered == k:
        fail(128)
    header = child.stdout.readline()
    if not header:
        break
    body = b""
    if not header.rstrip(b"\n").endswith((b" missing", b" ambiguous")):
        body = child.stdout.read(int(header.split()[-1]) + 1)
    if mode == "halfway" and len(body) > 1:
        said()
        out.write(header + body[:len(body) // 2])
        out.flush()
        fail(128)
    if mode == "header" and answered == 0:
        said()
        out.write(b"tessr-injected-header\n")
        out.flush()
        fail(128)
    out.write(header + body)
    out.flush()
    answered += 1
code = child.wait()
if mode == "late":
    time.sleep(1.0)
if mode == "exit":
    said()
    sys.exit(1)
if mode == "exit-late":
    time.sleep(2.0)
    said()
    sys.exit(1)
if mode == "hang":
    if os.name == "nt":
        subprocess.Popen([sys.executable, "-c", HOLD, os.path.join(LOG, "live", f"{pid}.child")])
    else:
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"], **inherit)
    time.sleep(3600)
sys.exit(code)
'''
"""The `git` shim's source (it imports no tessr, so each git process it wraps costs one interpreter start, not a package
import): every process logged to `calls.jsonl` and locked at `live/<pid>`, by `tessr.foundation.lock`'s lock, so that
`held` reads it. On POSIX the lock is an `fcntl.flock`, which every process the relay starts holds too, by the descriptor
it inherits. On Windows a byte-range lock is let go with the process that took it, whatever handles its children
inherit: the relay waits for every process it starts but `hang`'s, which takes a lock of its own at `live/<pid>.child`;
and a process is known by its launcher's pid (`command_shim`), the process its caller started. A `git cat-file --batch`
relayed, each line written to it appended to `batch-<pid>.in`, its answers altered as `case.json` says: `die` (the
first `k` answers relayed, then `fatal: injected` on its standard error and exit 128), `die-once` (`die`, in the first
`git cat-file --batch` started once the case was set, and every later one relayed unaltered), `halfway` (`fatal: injected`,
then the first object's bytes cut in half, then exit 128), `header` (`fatal: injected`, then a first header out of
protocol, then exit 128), `exit` (every answer relayed, then `fatal: injected` and exit 1 once its input is closed),
`late` (every answer relayed, then exit 0 a second after its input is closed and its git has exited), `exit-late` (every
answer relayed, then `fatal: injected` and exit 1 two seconds after its input is closed and its git has exited) and
`hang` (every answer relayed, then no exit, a process of its own started). The time a relay's input was closed, read
to its end, is appended to `closed.jsonl` (`GitLog.closed`). Where the variable `TESSR_TEST_LENT` names a directory,
each object directory a process is given besides a store's own is copied there when the process starts, under its path
with every character but letters and digits written `_` (`support.objectview`)."""


class GitLog:
    """The shim's directory and log, for the engine `env` starts in a clone."""

    def __init__(self, root: Path):
        self.bin = root / "git-bin"
        self.log = root / "git-log"
        (self.log / "live").mkdir(parents=True)
        command_shim(self.bin, "git", RELAY)
        real = shutil.which("git")
        assert real is not None, "no git on PATH"
        self.env = {"PATH": path_first(self.bin, os.environ["PATH"]), "TESSR_TEST_GIT_LOG": str(self.log),
                    "TESSR_TEST_REAL_GIT": real, "PYTHONPATH": str(SRC)}
        self.last_mint = 0.0
        """How long the last mint took, in seconds, as its caller saw it."""

    def case(self, mode: str | None, k: int = 0, only: int | None = None) -> None:
        """What every `git cat-file --batch` started from now on does (None: relay unaltered), or the one that starts
        `only`-th alone, the others relayed unaltered."""
        path = self.log / "case.json"
        (self.log / "claimed").unlink(missing_ok=True)
        for turn in self.log.glob("turn-*"):
            turn.unlink()
        if mode is None:
            path.unlink(missing_ok=True)
        else:
            write_lf(path, json.dumps({"mode": mode, "k": k, "only": only}))

    def clear(self) -> None:
        """The logs emptied: each deletion retried as the product's own (`runtime.remove`), once the relay has let its lock
        go, since on Windows one just ended with its tree (a reader ended late, ADR-29.2.2) can hold its `batch-<pid>.in`
        a while longer."""
        (self.log / "calls.jsonl").unlink(missing_ok=True)
        (self.log / "closed.jsonl").unlink(missing_ok=True)
        for asked in self.log.glob("batch-*.in"):
            by = time.monotonic() + WAIT_SECONDS
            while held(self.log / "live" / asked.stem.removeprefix("batch-")) and time.monotonic() < by:
                time.sleep(0.05)
            remove(asked)

    def calls(self, parent: int) -> list[dict[str, Any]]:
        """The git processes `parent` started since `clear`, in the order they started."""
        path = self.log / "calls.jsonl"
        lines = path.read_text("utf-8").splitlines() if path.exists() else []
        return [call for call in map(json.loads, lines) if call["ppid"] == parent]

    def calls_all(self) -> list[dict[str, Any]]:
        """Every git process the log holds since `clear`, whoever started it."""
        path = self.log / "calls.jsonl"
        return [json.loads(line) for line in path.read_text("utf-8").splitlines()] if path.exists() else []

    def asked(self, pid: int) -> list[bytes]:
        """Each line written to the `git cat-file --batch` of `pid`, its line feed included."""
        path = self.log / f"batch-{pid}.in"
        return path.read_bytes().splitlines(keepends=True) if path.exists() else []

    def closed(self, pid: int) -> float | None:
        """The time (`time.time`) the input of the `git cat-file --batch` of `pid` was closed, read to its end, since
        `clear`; None when it was not."""
        path = self.log / "closed.jsonl"
        lines = path.read_text("utf-8").splitlines() if path.exists() else []
        return next((record["at"] for record in map(json.loads, lines) if record["pid"] == pid), None)

    def running(self, calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The calls whose process, or a process it started, still runs: its lock, or its child's, is held."""
        live = self.log / "live"
        return [call for call in calls
                if any(held(path) for path in (live / str(call["pid"]), live / f"{call['pid']}.child") if path.exists())]


def log_this_process(world: World, monkeypatch, root: Path) -> GitLog:
    """This process's git is the shim's, for every `Git` built from now on, its log under `root`."""
    world.sandbox_this_process(monkeypatch)
    gitlog = GitLog(root)
    for name, value in gitlog.env.items():
        monkeypatch.setenv(name, value)
    return gitlog


def batches_of_this_process(gitlog: GitLog) -> list[dict[str, Any]]:
    """The `git cat-file --batch` processes this process started since `gitlog.clear`."""
    return [call for call in gitlog.calls(os.getpid()) if is_batch(call)]


def plumbing(world: World, repo: Path, *args: str, data: bytes = b"") -> str:
    proc = run_bounded(["git", *args], cwd=repo, env=world.env, input=data, capture_output=True)
    assert proc.returncode == 0, f"git {' '.join(args)}: {proc.stderr!r}"
    return proc.stdout.decode("utf-8").strip()


def git_dir_of(call: dict) -> Path:
    """The git directory that a call of the log was given: its `GIT_DIR`, from the folder that `-C` names."""
    argv = call["argv"]
    started = argv[1] if argv[:1] == ["-C"] else ""
    return Path(os.path.realpath(Path(call["cwd"], started, call["env"].get("GIT_DIR", ".git"))))


def commit_of(world: World, files: dict[bytes, bytes], name: str = "names") -> tuple[Path, str]:
    """A repository whose one commit holds `files` (name -> bytes), names any byte but NUL and `/`, built by git's
    plumbing so that no file system is asked to hold the names."""
    repo = world.repo(name)
    entries = b"".join(b"100644 blob " + plumbing(world, repo, "hash-object", "-w", "--stdin", data=data).encode("ascii")
                       + b"\t" + name + b"\0" for name, data in sorted(files.items()))
    tree = plumbing(world, repo, "mktree", "-z", data=entries)
    return repo, plumbing(world, repo, "commit-tree", tree, "-m", "names")


PREFIX = "ADR"
FIRST = f"docs/adr/{PREFIX}-1.md"
"""The fixture's first minted entry's file, its number the fixture's own: the path is built from its parts, so this
repository's `check` reads no citation of its own Registry in it."""


def engine_pid(clone: Path) -> int:
    return json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]


def is_batch(call: dict[str, Any]) -> bool:
    return "cat-file" in call["argv"] and "--batch" in call["argv"]


def decisions(world: World, name: str) -> Path:
    """AC-306's fixture: `tessr init --preset decisions` in a clone of a bare `origin` whose HEAD names `main`, the
    configuration pushed, `ADR-1` and `ADR-2` minted and pushed; and the second clone of that `origin` at `name`, its
    Ledgers fetched, returned."""
    origin = world.bare("origin.git")
    first = world.root / "first"
    world.git(world.root, "clone", "-q", str(origin), str(first))
    world.git(first, "commit", "-q", "--allow-empty", "-m", "root")
    world.git(first, "push", "-q", "origin", "main")
    world.record_default(first, origin)
    for argv in (("init", "--defaults", "--preset", "decisions"), ("mint", "adr", "First"), ("mint", "adr", "Second")):
        result = world.tessr(first, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        world.commit_all(first, " ".join(argv))
        world.git(first, "push", "-q", "origin", "main")
    clone = world.clone(origin, name)
    result = world.tessr(clone, "sync")
    assert result.code == 0, f"tessr sync: exit {result.code}\n{result.out}{result.err}"
    assert (clone / FIRST).is_file(), sorted(path.name for path in (clone / "docs").rglob("*"))
    return clone


def decisions_clone(world: World) -> Path:
    """The clone of `decisions`, with a remote of its own: a number that one test takes is free in the next."""
    return scene(world, "decisions", lambda builder: (decisions(builder, "clone"), builder.root / "origin.git"))[0]


def edit_staged(world: World, clone: Path) -> None:
    """One line appended to the first ADR's file (`FIRST`) and staged (AC-306), the index's stat data then refreshed, as a clone
    that was not copied holds it: the file's time set ten seconds back first, so the index does not hold it racily
    clean, and every file's stat data read again after a copy (`World.from_template`) gave each a new inode. A stale
    entry would make `git diff-files` name it, and each request hash it."""
    path = clone / FIRST
    write_lf(path, path.read_text("utf-8") + "One more line.\n")
    past = time.time() - 10
    os.utime(path, (past, past))
    world.git(clone, "add", "--", FIRST)
    world.git(clone, "update-index", "-q", "--refresh")
