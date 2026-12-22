"""What the oracle and the benchmark share: a build installed as a user installs it, a sandbox of its own, a repository
of `fixtures/` placed in it, and one command of the client a user runs, timed from its spawn to its exit.

A build is a revision of this repository or a directory that holds its `pyproject.toml`; `pip` installs it, compiled,
in a virtual environment of its own. A sandbox has its own home, cache and temporary directories, so that whatever a
build writes for a user stands under one directory. Nothing here imports the build."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIXTURES = HERE / "fixtures"
BASELINE = "eea690a6782744992a7707991891a66e10c8a7de"
"""The commit whose answers and times are the contract's."""
COMMAND_SECONDS = 600
RUNTIME = ("engine.json", "engine.lock", "engine.log", "clone-id", "clone-id.lock", "index")
"""What an engine leaves in `$GIT_DIR/tessera/`, taken out of a template: a build under test finds no store."""
GIT_DATE = "2026-12-22T12:00:00Z"


class Instrument(Exception):
    """The judge itself could not work: no verdict on a build."""


def lab(named: Path | None) -> Path:
    """The judge's directory, outside every clone: installed builds, templates, runs."""
    chosen = (named or Path(os.path.expanduser("~")) / ".cache/tessera-judge").resolve()
    chosen.mkdir(parents=True, exist_ok=True)
    return chosen


def must(argv: Sequence[str], **options: Any) -> str:
    done = subprocess.run(argv, capture_output=True, **options)
    if done.returncode != 0:
        raise Instrument(f"{' '.join(map(str, argv))}: exit {done.returncode}\n"
                         + (done.stdout + done.stderr).decode("utf-8", "replace")[-4000:])
    return done.stdout.decode("utf-8", "replace")


def install(where: Path, build: str) -> Path:
    """`build` installed in a virtual environment under `where`: its `bin` directory. The baseline's is kept."""
    tree = Path(build)
    if (tree / "pyproject.toml").is_file():
        venv = where / "venvs" / f"tree-{os.getpid()}-{hashlib.sha256(str(tree.resolve()).encode()).hexdigest()[:8]}"
        source = tree.resolve()
    else:
        commit = must(["git", "-C", str(ROOT), "rev-parse", "--verify", f"{build}^{{commit}}"]).strip()
        venv = where / "venvs" / commit
        source = where / "sources" / commit
        if (venv / "installed").exists():
            return venv / "bin"
        shutil.rmtree(source, ignore_errors=True)
        source.mkdir(parents=True)
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", commit], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(source)], input=archive, check=True)
    shutil.rmtree(venv, ignore_errors=True)
    must([sys.executable, "-m", "venv", str(venv)])
    must([str(venv / "bin/pip"), "install", "-q", "--disable-pip-version-check", str(source)])
    (venv / "installed").touch()
    return venv / "bin"


@dataclass
class Ran:
    exit: int
    out: bytes
    err: bytes
    seconds: float
    pid: int
    late: bool = False
    """Whether time alone kept the answer back, a hint's or its hook's."""
    size: int = 0
    """The bytes of the message a hint was asked of."""

    def digest(self, root: Path) -> str:
        """The digest of the exit code and both streams, the sandbox's own path out of them."""
        here = str(root).encode()
        return hashlib.sha256(b"%d\0" % self.exit + self.out.replace(here, b"<ROOT>") + b"\0"
                              + self.err.replace(here, b"<ROOT>")).hexdigest()


class Box:
    """One sandbox of one build: `root/{home,cache,tmp}` and the places in `root/work`."""

    def __init__(self, root: Path, binaries: Path):
        self.root = root
        self.binaries = binaries
        for name in ("home", "cache", "tmp", "work"):
            (root / name).mkdir(parents=True, exist_ok=True)
        (root / "home/.gitconfig").write_text(
            "[user]\n\tname = Judge\n\temail = judge@example.invalid\n[init]\n\tdefaultBranch = main\n"
            "[protocol \"file\"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n[gc]\n\tauto = 0\n"
            "[maintenance]\n\tauto = false\n", "utf-8")
        self.env = {"PATH": f"{binaries}:/usr/local/bin:/usr/bin:/bin", "HOME": str(root / "home"),
                    "XDG_CACHE_HOME": str(root / "cache"), "TMPDIR": str(root / "tmp"), "LANG": "C.UTF-8",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_DATE": GIT_DATE, "GIT_COMMITTER_DATE": GIT_DATE}
        self.served: set[Path] = set()

    def git(self, cwd: Path, *argv: str) -> str:
        return must(["git", *argv], cwd=cwd, env=self.env)

    def start(self, cwd: Path, argv: Sequence[str], env: dict[str, str] | None = None,
              piped: bool = False) -> subprocess.Popen:
        self.served.add(cwd)
        return subprocess.Popen([str(self.binaries / "tessr"), *argv], cwd=cwd, env={**self.env, **(env or {})},
                                stdin=subprocess.PIPE if piped else subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)

    def tessr(self, cwd: Path, *argv: str, env: dict[str, str] | None = None, stdin: bytes | None = None) -> Ran:
        """The client a user runs, from its spawn to its exit and the last byte it wrote."""
        begun = time.perf_counter()
        process = self.start(cwd, argv, env, stdin is not None)
        try:
            out, err = process.communicate(stdin, timeout=COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            out, err = process.communicate()
            return Ran(-1, out, err + b"\njudge: killed at its time limit\n", COMMAND_SECONDS, process.pid)
        return Ran(process.returncode, out, err, time.perf_counter() - begun, process.pid)

    def engine(self, cwd: Path) -> int | None:
        """The pid of the engine that serves `cwd`, or None."""
        try:
            pid = json.loads(self.tessr(cwd, "system", "engine", "status", "--json").out).get("pid")
        except (ValueError, AttributeError):
            return None
        return pid if isinstance(pid, int) and Path(f"/proc/{pid}").exists() else None

    def stop(self, cwd: Path) -> None:
        """No engine serves `cwd` afterwards: asked to stop, then waited for."""
        pid = self.engine(cwd)
        self.tessr(cwd, "system", "engine", "stop")
        deadline = time.monotonic() + 30
        while pid is not None and Path(f"/proc/{pid}").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        if pid is not None and Path(f"/proc/{pid}").exists():
            os.kill(pid, signal.SIGKILL)

    def close(self) -> None:
        """Every engine of the sandbox stopped, then any process its environment names ended."""
        for cwd in self.served:
            if cwd.is_dir():
                self.stop(cwd)
        mark = f"HOME={self.root / 'home'}".encode()
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit() and int(entry.name) != os.getpid():
                try:
                    if mark in (entry / "environ").read_bytes().split(b"\0"):
                        os.kill(int(entry.name), signal.SIGKILL)
                except OSError:
                    pass
        shutil.rmtree(self.root, ignore_errors=True)


class Places:
    """The repositories of one `fixtures.json`, each a template built once by the baseline build and copied for a run."""

    def __init__(self, where: Path, fixtures: Path, baseline: Path):
        self.fixtures = fixtures
        self.declared = json.loads((fixtures / "fixtures.json").read_text("utf-8"))
        marks = hashlib.sha256()
        for file in sorted(fixtures.iterdir()):
            marks.update(file.name.encode() + file.read_bytes())
        self.templates = where / "templates" / marks.hexdigest()[:16]
        self.baseline = baseline

    def template(self, name: str) -> Path:
        made = self.templates / name
        if (made / "made").exists():
            return made
        shutil.rmtree(made, ignore_errors=True)
        made.mkdir(parents=True)
        spec = self.declared[name]
        box = Box(self.templates / f"{name}-box", self.baseline)
        try:
            getattr(self, f"_{spec['mode']}")(box, made, spec)
        finally:
            box.close()
        (made / "made").touch()
        return made

    def _remote(self, box: Box, made: Path, spec: dict[str, str]) -> None:
        origin, clone = made / "o.git", made / "repo"
        box.git(made, "init", "-q", "--bare", str(origin))
        if "bundle" in spec:
            box.git(origin, "fetch", "-q", str(self.fixtures / spec["bundle"]), "+refs/*:refs/*")
        else:
            box.git(origin, "fetch", "-q", str(ROOT), f"{spec['commit']}:refs/heads/main")
            box.git(origin, "fetch", "-q", str(self.fixtures / spec["ledgers"]), "+refs/pins/*:refs/tessera/*")
        box.git(origin, "symbolic-ref", "HEAD", "refs/heads/main")
        box.git(made, "clone", "-q", str(origin), str(clone))
        # A repository with no fingerprint is given none: `system identity` would write a new one in every lab, and the
        # refs that end a sequence would then differ from the record.
        held = box.git(origin, "for-each-ref", "refs/tessera/identity").strip()
        for argv in (("system", "fetch"), *([("system", "identity")] if held else [])):
            ran = box.tessr(clone, *argv)
            if ran.exit != 0:
                raise Instrument(f"tessr {' '.join(argv)}: {ran.err.decode('utf-8', 'replace')}")
        box.stop(clone)
        self._stripped(clone)

    def _local(self, box: Box, made: Path, spec: dict[str, str]) -> None:
        clone = made / "repo"
        box.git(made, "init", "-q", str(clone))
        box.git(clone, "fetch", "-q", "--update-head-ok", str(self.fixtures / spec["bundle"]), "+refs/*:refs/*")
        box.git(clone, "reset", "-q", "--hard", "main")

    def _knowledge(self, box: Box, made: Path, spec: dict[str, str]) -> None:
        source = self.place(spec["from"], box)
        folder = made / "repo/.tessera/kb"
        folder.mkdir(parents=True)
        file = folder / f"{spec['view']}.kb.zip"
        ran = box.tessr(source, "kb", "export", spec["view"], "--out", str(file))
        digest = hashlib.sha256(file.read_bytes()).hexdigest() if file.exists() else "no file"
        if ran.exit != 0 or digest != spec["sha256"]:
            raise Instrument(f"the exported file is {digest}, not {spec['sha256']}: {ran.err.decode()}")
        for beside in folder.glob("*.manifest.json"):
            beside.unlink()
        (folder / "trust.toml").write_text(f'schema = 1\n[files."{file.name}"]\ntrusted = true\n', "utf-8")

    @staticmethod
    def _stripped(clone: Path) -> None:
        for name in RUNTIME:
            left = clone / ".git/tessera" / name
            shutil.rmtree(left) if left.is_dir() else left.unlink(missing_ok=True)

    def place(self, name: str, box: Box) -> Path:
        """A copy of the repository in `box`, its remote beside it: the directory its commands run in."""
        template = self.template(name)
        target = box.root / "work" / name
        shutil.rmtree(target, ignore_errors=True)
        must(["cp", "-a", "--reflink=auto", str(template), str(target)])
        repo = target / "repo"
        if (target / "o.git").exists():
            box.git(repo, "config", "remote.origin.url", str(target / "o.git"))
        if (repo / ".git").exists():
            box.git(repo, "status", "--porcelain")
        return repo
