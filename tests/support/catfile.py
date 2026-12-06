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

from support.world import SRC, World, command_shim, path_first, run_bounded, write_lf

RELAY = r'''import fcntl
import json
import os
import subprocess
import sys
import threading
import time

LOG = os.environ["TESSR_TEST_GIT_LOG"]
REAL = os.environ["TESSR_TEST_REAL_GIT"]
INJECTED = b"fatal: injected\n"


def append(name, record):
    """One whole line appended (O_APPEND, one write)."""
    fd = os.open(os.path.join(LOG, name), os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, (json.dumps(record) + "\n").encode("utf-8"))
    finally:
        os.close(fd)


pid = os.getpid()
lock = os.open(os.path.join(LOG, "live", str(pid)), os.O_RDWR | os.O_CREAT, 0o600)
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
argv = sys.argv[1:]
append("calls.jsonl", {"pid": pid, "ppid": os.getppid(), "argv": argv})
inherit = {"pass_fds": (lock,)}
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
if mode == "exit":
    said()
    sys.exit(1)
if mode == "hang":
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"], **inherit)
    time.sleep(3600)
sys.exit(code)
'''
"""The `git` shim's source, POSIX only (it locks with `fcntl.flock`, which a child's inherited descriptor holds too; it
imports no tessr, so each git process it wraps costs one interpreter start, not a package import): every process logged to `calls.jsonl` and locked at `live/<pid>`; a `git cat-file --batch`
relayed, each line written to it appended to `batch-<pid>.in`, its answers altered as `case.json` says: `die` (the
first `k` answers relayed, then `fatal: injected` on its standard error and exit 128), `die-once` (`die`, in the first
`git cat-file --batch` started once the case was set, and every later one relayed unaltered), `halfway` (`fatal: injected`,
then the first object's bytes cut in half, then exit 128), `header` (`fatal: injected`, then a first header out of
protocol, then exit 128), `exit` (every answer relayed, then `fatal: injected` and exit 1 once its input is closed) and
`hang` (every answer relayed, then no exit, a process of its own started)."""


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

    def case(self, mode: str | None, k: int = 0) -> None:
        """What every `git cat-file --batch` started from now on does (None: relay unaltered)."""
        path = self.log / "case.json"
        (self.log / "claimed").unlink(missing_ok=True)
        if mode is None:
            path.unlink(missing_ok=True)
        else:
            write_lf(path, json.dumps({"mode": mode, "k": k}))

    def clear(self) -> None:
        (self.log / "calls.jsonl").unlink(missing_ok=True)
        for asked in self.log.glob("batch-*.in"):
            asked.unlink()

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

    def running(self, calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The calls whose process, or a process it started, still runs: its lock is held."""
        return [call for call in calls if held(self.log / "live" / str(call["pid"]))]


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


def commit_of(world: World, files: dict[bytes, bytes]) -> tuple[Path, str]:
    """A repository whose one commit holds `files` (name -> bytes), names any byte but NUL and `/`, built by git's
    plumbing so that no file system is asked to hold the names."""
    repo = world.repo("names")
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
