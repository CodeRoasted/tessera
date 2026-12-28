"""Three accounts of one machine and the knowledge folders each owns (ADR-40.2.9): root, `user` and `other`, two
numbers that no name and no file of the system knows. A process started under a number is of that account for the kernel
and for `tessr`, so a test makes no account, and writes nothing outside the folder it makes.

A test needs root for that. It has it on GitHub's hosted runners, by `sudo -n`, and in the user namespace of
`support/namespace.py`, whose root has no right on the machine's files. Anywhere else it skips and says why, so that no test
acts with the rights of a desk's own root."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.kbfolders import FILE, TRUST, Files
from support.world import WAIT_SECONDS, package_copy, run_bounded, write_lf

ROOT = 0
PYTHON = os.path.realpath(sys._base_executable)
"""The interpreter of every process here: this one's own can be a virtual environment's, closed to another account, and
`tessr` depends on no package."""
LAUNCH = """import json, os, sys
with open(sys.argv[1], encoding="utf-8", errors="surrogateescape") as file:
    spec = json.load(file)
os.umask(0o022)
os.chdir(spec["cwd"])
if os.geteuid() != spec["uid"] or os.getgid() != spec["uid"]:
    os.setgroups([])
    os.setgid(spec["uid"])
    os.setuid(spec["uid"])
os.execvpe(spec["argv"][0], spec["argv"], spec["env"])
"""
"""A program that becomes the account, in the environment and the folder that a file names, then runs its command. It
enters the folder as root: one below a folder closed to the account is a case."""
SWEEP = """import os, signal, subprocess, sys, time
root, me = sys.argv[1], {os.getpid(), os.getppid()}
for _ in range(200):
    lines = subprocess.run(["ps", "-axww", "-o", "pid=,command="], capture_output=True, text=True, errors="replace").stdout
    found = [int(line.split()[0]) for line in lines.splitlines() if root in line and "SWEEP" not in line]
    for pid in (left := [pid for pid in found if pid not in me]):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if not left:
        break
    time.sleep(0.02)
"""
TREE = """import json, os, sys
out = {}
for folder, folders, files in os.walk(sys.argv[1]):
    for name in [*folders, *files]:
        path = os.path.join(folder, name)
        stat = os.lstat(path)
        file = not os.path.isdir(path) or os.path.islink(path)
        out[path] = (stat.st_mode, stat.st_uid, stat.st_size if file else 0, stat.st_mtime_ns if file else 0)
print(json.dumps(out))
"""


def on_github() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def in_the_namespace() -> bool:
    """This process is root of a namespace that maps other accounts too, in which `/` is read-only."""
    if sys.platform != "linux" or os.geteuid() != ROOT or not os.statvfs("/").f_flag & os.ST_RDONLY:
        return False
    maps = [[int(word) for word in line.split()] for line in Path("/proc/self/uid_map").read_text("ascii").splitlines()]
    return maps[0][1] != ROOT and sum(length for _, _, length in maps) > max(nameless(2))


def without_privilege() -> str | None:
    """Why this process cannot act as several accounts; None where it can. It asks `sudo` on GitHub alone."""
    if in_the_namespace():
        return None
    if not on_github():
        return ("this test acts as root and as two other accounts: run it on GitHub, or by "
                "`python3 tests/support/namespace.py python3 -m pytest <file>`")
    if os.geteuid() == ROOT:
        return None
    if shutil.which("sudo") is None or run_bounded(["sudo", "-n", "true"], capture_output=True).returncode:
        return "this runner gives no root: `sudo -n true` fails"
    return None


def nameless(count: int) -> list[int]:
    """`count` account numbers that no name has."""
    import pwd  # here: Windows has none, and it collects this file before it skips

    named = {entry.pw_uid for entry in pwd.getpwall()}
    return [number for number in range(61_300, 61_400) if number not in named][:count]


@dataclass(frozen=True)
class Said:
    """What a command gave: its exit code and its two streams."""

    code: int
    out: str
    err: str

    def __str__(self) -> str:
        return f"exit {self.code}\n{self.out}{self.err}"


class Accounts:
    """Root and the two accounts, one build of `tessr` that each may read, and `shared`, root's folder that every account
    may write in, as `/tmp` is."""

    def __init__(self, world, files: Files):
        if sys.platform not in ("linux", "darwin"):
            pytest.skip(f"whose a knowledge folder is, is judged on Linux and macOS, not on {sys.platform}")
        reason = without_privilege()
        if reason is not None:
            (pytest.fail if on_github() else pytest.skip)(reason)
        self.world, self.files, self.runs = world, files, 0
        self.user, self.other = nameless(2)
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="tessr-kb-accounts-",
                                                           dir="/tmp" if sys.platform == "darwin" else None)))
        """On macOS, `TMPDIR` lies in a folder that its own account alone may enter."""
        self.root.chmod(0o755)
        self.package = package_copy(self.root / "package")
        self.as_root("chmod", "-R", "a+rX", str(self.root))
        for uid in (ROOT, self.user, self.other):
            for name in ("home", "tmp"):
                self.folder(self.root / f"{name}-{uid}", uid)
        self.shared = self.folder(self.root / "t", ROOT, 0o1777)

    # -- processes ---------------------------------------------------------------------------------------------------

    def environment(self, uid: int, **changed: str | None) -> dict[str, str]:
        """The whole environment of a command of `uid`'s, `changed` laid over it, None taking a name away."""
        out = {"PATH": self.world.env["PATH"], "HOME": str(self.root / f"home-{uid}"), "TMPDIR": str(self.root / f"tmp-{uid}"),
               "PYTHONPATH": str(self.package), "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C.UTF-8",
               "GIT_CONFIG_NOSYSTEM": "1", "TESSR_ENGINE_IDLE_SECONDS": "600"}
        return {name: value for name, value in {**out, **changed}.items() if value is not None}

    def run(self, uid: int, *argv: str, cwd: Path | None = None, env: dict[str, str] | None = None, stdin: bytes = b"",
            seconds: float = 2 * WAIT_SECONDS, wrapped: tuple[str, ...] = ()) -> Said:
        """`argv` run by `uid`; `wrapped` is a command of root's that starts the one it is given."""
        self.runs += 1
        spec = Path(self.world.root) / "launches" / f"{self.runs}.json"
        spec.parent.mkdir(exist_ok=True)
        write_lf(spec, json.dumps({"uid": uid, "cwd": str(cwd or self.root), "argv": list(argv),
                                   "env": self.environment(uid) if env is None else env}))
        become = [] if os.geteuid() == ROOT else ["sudo", "-n"]
        proc = subprocess.Popen([*become, *wrapped, PYTHON, "-I", "-c", LAUNCH, str(spec)], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(stdin, timeout=seconds)
        except subprocess.TimeoutExpired:
            self.script_as_root(SWEEP, str(self.root))
            proc.communicate(timeout=WAIT_SECONDS)
            raise AssertionError(f"{' '.join(argv)} as {uid} has not ended within {seconds:g} s") from None
        return Said(proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))

    def ok(self, uid: int, *argv: str, **options) -> str:
        said = self.run(uid, *argv, **options)
        assert said.code == 0, f"{' '.join(argv)} as {uid}: {said}"
        return said.out.strip()

    def as_root(self, *argv: str) -> str:
        """A step of the test itself, in which no `tessr` runs."""
        return self.ok(ROOT, *argv, cwd=Path("/"), env={"PATH": self.world.env["PATH"], "HOME": str(self.root)})

    def script_as_root(self, source: str, *argv: str) -> str:
        return self.as_root(PYTHON, "-I", "-c", source, *argv)

    def command(self, *argv: str) -> tuple[str, ...]:
        """`tessr <argv>`, its interpreter given an option that names this folder, by which `end` finds it."""
        return PYTHON, "-X", f"accounts={self.root}", "-m", "tessr", *argv

    def tessr(self, uid: int, cwd: Path, *argv: str, **options) -> Said:
        return self.run(uid, *self.command(*argv), cwd=cwd, **options)

    def mapped(self, number: int, cwd: Path, *argv: str, env: dict[str, str] | None = None) -> Said:
        """`tessr <argv>` of `user`'s in a user namespace that maps this account alone, to `number`. Its own `/proc` is
        mounted first: that of `support/namespace.py` is read-only, and a map is written there."""
        if sys.platform != "linux":
            pytest.skip("a user namespace is Linux's alone")
        inside = ("unshare", "--user", f"--map-user={number}", f"--map-group={number}")
        wrapped = ("unshare", "--mount", "sh", "-c", 'mount -t proc proc /proc && exec "$@"', "sh")
        tried = self.run(self.user, *inside, "true", wrapped=wrapped)
        if tried.code != 0:
            pytest.skip(f"this kernel gives an account no user namespace: {tried.err.strip()}")
        return self.run(self.user, *inside, *self.command(*argv), cwd=cwd, env=env, wrapped=wrapped)

    def engines(self) -> list[int]:
        """The pid of each engine that serves a folder of this test's, by its command line."""
        lines = run_bounded(["ps", "-axww", "-o", "pid=,command="], capture_output=True, encoding="utf-8",
                            errors="replace").stdout.splitlines()
        return [int(line.split()[0]) for line in lines if "tessr.engine.engine" in line and str(self.root) in line]

    def sweep(self) -> None:
        self.script_as_root(SWEEP, str(self.root))

    def end(self) -> None:
        """Every process whose command names the folder killed, then the folder deleted."""
        self.sweep()
        self.as_root("rm", "-rf", str(self.root))

    # -- folders -----------------------------------------------------------------------------------------------------

    def tree(self, folder: Path) -> dict[str, list]:
        """Each path below `folder`: its mode, its owner and, for a file, its size and its time of change."""
        return json.loads(self.script_as_root(TREE, str(folder)))

    def folder(self, path: Path, uid: int, mode: int = 0o755) -> Path:
        self.as_root("mkdir", "-p", str(path))
        self.as_root("chown", f"{uid}:{uid}", str(path))
        self.as_root("chmod", f"{mode:o}", str(path))
        return path

    def link(self, path: Path, to: Path, uid: int) -> Path:
        self.as_root("ln", "-s", str(to), str(path))
        self.as_root("chown", "-h", f"{uid}:{uid}", str(path))
        return path

    def filled(self, path: Path, word: str, uid: int, files: int | None = None) -> Path:
        """A knowledge folder at `path`, of `uid`'s, that serves the file of `word`; what it holds is of `files`, `uid` by
        default."""
        made = self.files.put(Path(self.world.root) / "made" / word, word)
        self.folder(path, uid)
        for name in (FILE, TRUST):
            self.as_root("cp", str(made / name), str(path / name))
            self.as_root("chown", str(uid if files is None else files), str(path / name))
            self.as_root("chmod", "644", str(path / name))
        return path

    def held(self, above: Path, word: str, uid: int, tessera: int | None = None, files: int | None = None) -> Path:
        """The `.tessera/kb/` of `above`: `kb/` of `uid`'s, `.tessera/` of `tessera`'s, the same by default."""
        self.folder(above / ".tessera", uid if tessera is None else tessera)
        return self.filled(above / ".tessera/kb", word, uid, files)

    def written(self, word: str) -> list[str]:
        """Each file of the test's folder that holds `word` as it is: a cache or a log. The knowledge files hold it packed."""
        said = self.run(ROOT, "grep", "-rlaF", word, str(self.root), env={"PATH": self.world.env["PATH"]})
        assert said.code in (0, 1), said
        return said.out.splitlines()
