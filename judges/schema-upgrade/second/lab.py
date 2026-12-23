"""What the judge's instruments share: a build installed for a role, a clone that role works in, and the `next:` lines.

A commit of Tessera's source repository becomes a wheel, built once and kept under `cache/`. A role is one person or
one CI: its own home, its own environment, first the published release, later the wheel installed over it, at the same
path, so a hook the release installed finds the upgraded `tessr`."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/user/tessera")
TRIALS = Path("/home/user/lab/trials/verdict4")
RELEASE = "tessr==0.1.0.dev6"
CONFIG = ".tessera/registries.toml"
OLD = 14


def quiet(*argv: str, cwd: Path | None = None, env: dict | None = None) -> str:
    done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(f"{argv}: exit {done.returncode}\n{done.stdout}{done.stderr}")
    return done.stdout.strip()


def full(commit: str) -> str:
    return quiet("git", "rev-parse", f"{commit}^{{commit}}", cwd=SOURCE)


def wheel(commit: str) -> Path:
    """The wheel of `commit`, or of a source tree when `commit` is a folder's path."""
    tree = Path(commit)
    folder = tree.is_dir()
    if folder:
        digest = hashlib.sha256()
        for path in sorted(p for p in (tree / "src").rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            digest.update(str(path.relative_to(tree)).encode() + b"\0" + path.read_bytes())
        name = "tree-" + digest.hexdigest()[:16]
    else:
        name = full(commit)
    out = HERE / "cache" / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        found = list(out.glob("*.whl"))
        if found:
            return found[0]
        source = out / "source"
        shutil.rmtree(source, ignore_errors=True)
        source.mkdir()
        if folder:
            shutil.copytree(tree, source, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "__pycache__", "tests"))
        else:
            archive = subprocess.Popen(["git", "archive", name], cwd=SOURCE, stdout=subprocess.PIPE)
            subprocess.run(["tar", "x", "-C", str(source)], stdin=archive.stdout, check=True)
        quiet("uv", "build", "-q", "--wheel", "--out-dir", str(out), str(source))
        shutil.rmtree(source)
        return next(out.glob("*.whl"))


class Done:
    def __init__(self, code: int, out: str, err: str):
        self.code, self.out, self.err = code, out, err
        self.text = out + err

    @property
    def nexts(self) -> list[str]:
        return re.findall(r"^\s*next: (.*)$", self.text, re.M)

    @property
    def codes(self) -> list[str]:
        return re.findall(r"error\[(E-[A-Z-]+)\]", self.text)

    def located(self) -> list[tuple[str, str]]:
        """Each error's code with its own `next:`, in the order printed."""
        return re.findall(r"error\[(E-[A-Z-]+)\].*\n(?:  did you mean:.*\n(?: {8,}.*\n)*)*\s*next: (.*)", self.text)


class Role:
    def __init__(self, name: str, root: Path, log):
        self.name, self.log = name, log
        self.home, self.venv = root / "home" / name, root / "env" / name
        self.home.mkdir(parents=True)
        (self.home / ".gitconfig").write_text(
            f"[user]\n\tname = {name}\n\temail = {name}@example.invalid\n[init]\n\tdefaultBranch = main\n"
            "[advice]\n\tdetachedHead = false\n[protocol \"file\"]\n\tallow = always\n")
        self.env = {"HOME": str(self.home), "PATH": f"{self.venv}/bin:/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true",
                    "TMPDIR": os.environ.get("TMPDIR", "/tmp")}
        quiet("uv", "venv", "-q", "--python", "3.13", str(self.venv))
        self.install(RELEASE)

    def install(self, what: str) -> None:
        env = {**os.environ, "VIRTUAL_ENV": str(self.venv)}
        quiet("uv", "pip", "install", "-q", "--prerelease", "allow", "--reinstall", what, env=env)
        self.log(f"--- {self.name} installs {Path(what).name}: "
                 + quiet(str(self.venv / "bin/tessr"), "--version", env=self.env))

    @property
    def schema(self) -> int:
        """The schema the installed build reads."""
        files = list(self.venv.glob("lib/*/site-packages/tessr/config/schema/tessera-config-*.json"))
        assert len(files) == 1, files
        return int(files[0].stem.rsplit("-", 1)[1])


class Clone:
    def __init__(self, role: Role, path: Path, log):
        self.role, self.path, self.log = role, path, log
        self.bumping = False
        """Whether a bump of this clone is under way: a line that asks for it again is answered already."""

    def sh(self, command: str, ok: tuple[int, ...] | None = None, show: bool = True) -> Done:
        begun = time.monotonic()
        done = subprocess.run(["bash", "-c", command], cwd=self.path, env=self.role.env, capture_output=True,
                              encoding="utf-8", timeout=180, stdin=subprocess.DEVNULL)
        out = Done(done.returncode, done.stdout, done.stderr)
        if show:
            self.log(f"[{self.role.name}] $ {command}   -> exit {out.code} ({time.monotonic() - begun:.2f} s)")
            if out.text.strip():
                self.log("\n".join("    " + line for line in out.text.rstrip().splitlines()[:60]))
        if ok is not None and out.code not in ok:
            raise SetupFailed(f"{command}: exit {out.code}\n{out.text}")
        return out

    def git(self, *argv: str) -> str:
        return self.sh("git " + shlex.join(argv), ok=(0,), show=False).out.strip()

    def must(self, command: str) -> Done:
        return self.sh(command, ok=(0,))

    def read(self, rel: str) -> str:
        return (self.path / rel).read_text("utf-8")

    def write(self, rel: str, text: str) -> None:
        (self.path / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.path / rel).write_bytes(text.encode())

    def edit(self, rel: str, old: str, new: str) -> None:
        text = self.read(rel)
        assert text.count(old) >= 1, f"{rel} holds no {old!r}:\n{text}"
        self.write(rel, text.replace(old, new, 1))
        self.log(f"[{self.role.name}] edits {rel}: {old!r} -> {new!r}")

    def branch(self) -> str:
        return self.git("branch", "--show-current")

    def state(self) -> str:
        """A digest of what a step may change: HEAD, the index, the tree and every ref."""
        parts = self.sh("git rev-parse HEAD; git status --porcelain; git diff HEAD | sha256sum; "
                        "git for-each-ref --format='%(refname) %(objectname)' | grep -v snapshot; "
                        "git ls-files -o --exclude-standard | xargs -r -d '\\n' sha256sum", show=False).out
        return hashlib.sha256(parts.encode()).hexdigest()

    def shared(self) -> str:
        """What a command that waits for the landing must leave as it was: tracked files and the Ledgers, here and on
        the remote."""
        remote = self.sh("git remote", show=False).out.strip()
        ls = f"git ls-remote {remote} 'refs/tessera/*' 'refs/heads/*';" if remote else ""
        return self.sh(f"git status --porcelain; git diff HEAD | sha256sum; {ls} "
                       "git for-each-ref --format='%(refname) %(objectname)' refs/tessera refs/heads "
                       "| grep -v refs/tessera/fetched", show=False).out

    def check(self, *argv: str) -> dict:
        done = self.sh("tessr check --json " + shlex.join(argv), show=False)
        return json.loads(done.out or done.err)


class SetupFailed(Exception):
    """A step the release itself must pass, before the upgrade, did not."""
