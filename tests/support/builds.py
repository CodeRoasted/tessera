"""Builds of the package side by side, and what a door of each loads: the engine, LSP and MCP tests share them."""

from __future__ import annotations

import json
import subprocess
import sys
import sysconfig
import time
import tomllib
from pathlib import Path

from support.world import REPO, package_copy, run_bounded, venv_executable, write_lf
from tessr.foundation.lock import held

DEAL_MODULES = ["tessr.foundation.deal", *(f"tessr.foundation.deal.{name}" for name in (
    "_cached_property", "_colors", "_exceptions", "_runtime", "_runtime._contracts", "_runtime._decorators",
    "_runtime._dispatch", "_runtime._has_patcher", "_runtime._inherit", "_runtime._invariant", "_runtime._validators",
    "_source", "_state", "_types"))]
"""What a contract loads, on `visible` in each process."""
CLI_MODULES = sorted(["tessr", "tessr.doors", "tessr.doors.cli", "tessr.foundation", "tessr.foundation.clonefiles",
               "tessr.foundation.environment", "tessr.foundation.errors", "tessr.foundation.gitio",
               "tessr.foundation.opened", "tessr.foundation.runtime", "tessr.foundation.wire", *DEAL_MODULES])
"""What importing the CLI loads, and all that `tessr --version`, `tessr help` and a refused command line load."""
HELP_MODULES = sorted([*CLI_MODULES, "tessr.doors.manual", "tessr.foundation.words"])
"""What a command's help loads: the CLI's modules and the manual it reads its examples from; no Unicode table."""
CLIENT_MODULES = sorted([*CLI_MODULES, "tessr.doors.client", "tessr.foundation.cloneowner", "tessr.foundation.denied",
                         "tessr.foundation.lock", "tessr.foundation.settings", "tessr.kb", "tessr.kb.kbfolder"])
"""What a CLI command that reaches the engine loads: the CLI's modules and its client's, the knowledge folder's locator
among them, since outside a clone the client starts the folder's engine (ADR-30.2.7)."""
DOOR_MODULES = sorted([*CLIENT_MODULES, "tessr.doors.doorlog", "tessr.foundation.logstamp", "tessr.foundation.numbers"])
"""What a served door loads besides itself: the CLI's modules, the doors' log (UGD-5) and the reader of digits, which
imports nothing of the package."""


MODULES_PROBE = ("import contextlib, io, sys\n"
                 "from tessr.doors.cli import main\n"
                 "told = io.StringIO()\n"
                 "with contextlib.redirect_stdout(told), contextlib.redirect_stderr(told):\n"
                 "    try:\n"
                 "        code = main(sys.argv[1:])\n"
                 "    except SystemExit as exit:\n"
                 "        code = exit.code\n"
                 "print(code, repr(told.getvalue()))\n"
                 "print(' '.join(sorted(sys.modules)))\n")
"""`tessr <argv>` run in this process by the CLI's `main` (a help exits through `SystemExit`), then its exit and
output on one line, and every module the process loaded on the next."""


def loaded_modules(argv: list[str], cwd: Path, env: dict[str, str],
                   python: str = sys.executable) -> tuple[str, list[str], list[str]]:
    """The exit and output of `tessr <argv>` run in `cwd` by `python` (`MODULES_PROBE`), the `tessr` modules its
    process loaded, and every other module it loaded."""
    proc = subprocess.run([python, "-c", MODULES_PROBE, *argv], cwd=cwd, env=env, capture_output=True,
                          encoding="utf-8", timeout=60)
    assert proc.returncode == 0, f"the probe of tessr {' '.join(argv)} by {python} failed: {proc.stderr}"
    lines = proc.stdout.splitlines()
    assert len(lines) == 2, f"the probe of tessr {' '.join(argv)} printed {proc.stdout!r}, error stream {proc.stderr!r}"
    told, modules = lines
    names = modules.split()
    return told, [name for name in names if name.split(".")[0] == "tessr"], names


def built_wheel(root: Path, source: Path = REPO) -> Path:
    """A wheel of `source`, by default the tree under test, built into `root`."""
    built = run_bounded([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--disable-pip-version-check",
                         "-w", str(root), str(source)], capture_output=True, encoding="utf-8")
    assert built.returncode == 0, f"pip wheel exited {built.returncode}:\n{built.stdout}\n{built.stderr}"
    return next(root.glob("tessr-*.whl"))


def installed_from(wheel: Path, venv: Path) -> Path:
    """A virtual environment at `venv` with tessr installed from `wheel` alone (no dependency, no index), and its
    `tessr` package directory. Its `tessr` reads no source tree, so a run of it is given an environment with no
    `PYTHONPATH`."""
    run_bounded([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    installed = run_bounded([sys.executable, "-m", "pip", "--python", str(venv_executable(venv, "python")), "install",
                             "--quiet", "--no-deps", "--no-index", "--disable-pip-version-check", str(wheel)],
                            capture_output=True, encoding="utf-8")
    assert installed.returncode == 0, f"pip install exited {installed.returncode}:\n{installed.stderr}"
    package = Path(sysconfig.get_path("purelib", "venv", vars={"base": str(venv), "platbase": str(venv)})) / "tessr"
    assert (package / "__init__.py").is_file(), f"installing {wheel.name} put no tessr package at {package}"
    return package


def build_environments(world) -> dict[str, dict[str, str]]:
    """Copies of the package: `a`; `b`, one byte different in a file outside `foundation/` (the digest covers the
    whole package, ADR-19); `deaf`, whose engine ignores shutdown."""
    out = {}
    packages = {}
    for name in ("a", "b", "deaf"):
        source = package_copy(world.root / "builds" / name)
        packages[name] = source / "tessr"
        out[name] = {"PYTHONPATH": str(source)}
    cli = packages["b"] / "doors/cli.py"
    cli.write_bytes(cli.read_bytes() + b"\n")
    engine = packages["deaf"] / "engine/engine.py"
    source = engine.read_text("utf-8")
    asked = '    ("POST", SHUTDOWN_PATH): lambda engine, body, door, build: engine._asked_stop(build),\n'
    assert asked in source, f"the shutdown handler of {engine} is not the one this copy deafens"
    deaf = '    ("POST", SHUTDOWN_PATH): lambda engine, body, door, build: lambda: {},\n'
    write_lf(engine, source.replace(asked, deaf))
    return out


def version_bumped(world, name: str, version: str) -> dict[str, str]:
    """Another install of the package under test, its files byte for byte the tree's and its `pyproject.toml` stating
    `version` (ADR-3.2: the version lives outside the package directory): the environment that runs it."""
    root = world.root / "builds" / name
    source = package_copy(root)
    project = root / "pyproject.toml"
    text = project.read_text("utf-8")
    current = tomllib.loads(text)["project"]["version"]
    stated = f'version = "{current}"\n'
    assert text.count(stated) == 1, f"{project} states its version otherwise than {stated!r}"
    write_lf(project, text.replace(stated, f'version = "{version}"\n'))
    return {"PYTHONPATH": str(source)}


def build_of(world, env: dict[str, str]) -> str:
    probe = "from tessr.foundation.wire import build_digest; print(build_digest())"
    return run_bounded([sys.executable, "-c", probe], env={**world.env, **env}, capture_output=True, encoding="utf-8",
                       check=True).stdout.strip()


class Copy:
    """The doors' and the engine's package, a copy of the sources on the world's `PYTHONPATH`, so a test edits no
    source: `own` is its build before an edit, `edited` after the last one. Every `tessr` the world runs, and every
    engine it starts, runs the copy."""

    def __init__(self, world, monkeypatch):
        self.world = world
        self.package = package_copy(world.root / "build") / "tessr"
        monkeypatch.setitem(world.env, "PYTHONPATH", str(self.package.parent))
        self.own = build_of(world, {})
        self.edited: str | None = None

    def edit(self, relative: str = "doors/cli.py") -> None:
        """The package's file at `relative` rewritten with one byte more: a build other than every earlier one."""
        path = self.package / relative
        path.write_bytes(path.read_bytes() + b"\n")
        self._built()

    def rewrite(self, relative: str) -> None:
        """The package's file at `relative` rewritten with other bytes of the same length, its last one a space for a
        line end, or the reverse: a build other than the earlier one that a witness of the files' sizes alone would
        miss."""
        path = self.package / relative
        data = path.read_bytes()
        path.write_bytes(data[:-1] + (b" " if data.endswith(b"\n") else b"\n"))
        self._built()

    def bump_version(self) -> None:
        """The version the copy's `pyproject.toml` states raised, every file of the package directory unchanged
        (ADR-3.2: the version lives outside it)."""
        project = self.package.parents[1] / "pyproject.toml"
        text = project.read_text("utf-8")
        current = tomllib.loads(text)["project"]["version"]
        stated = f'version = "{current}"\n'
        assert text.count(stated) == 1, f"{project} states its version otherwise than {stated!r}"
        write_lf(project, text.replace(stated, f'version = "{current}.post1"\n'))
        self._built()

    def _built(self) -> None:
        self.edited = build_of(self.world, {})
        assert self.edited != self.own, f"the edit left the copy of build {self.own}"


def engine_serving(clone: Path) -> bool:
    """Whether an engine serves `clone` now, read as the client reads it: its engine lock held (ADR-3.2)."""
    return held(clone / ".git/tessera/engine.lock")


STOP_ALLOWANCE_SECONDS = 10
"""How long an engine that is stopping is given to release its lock."""


def engine_stopped(clone: Path) -> bool:
    """Whether no engine serves `clone`: true the moment its engine lock is free, false once an engine has held it for
    `STOP_ALLOWANCE_SECONDS`."""
    deadline = time.monotonic() + STOP_ALLOWANCE_SECONDS
    while engine_serving(clone):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


def engine_ended(clone: Path, pid: int) -> bool:
    """Whether the engine `pid` serves `clone` no more, within `STOP_ALLOWANCE_SECONDS`: no engine does, or another took its
    place, as one does where a request of the old client's starts it from the new package."""
    deadline = time.monotonic() + STOP_ALLOWANCE_SECONDS
    while engine_serving(clone):
        try:
            if json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"] != pid:
                return True
        except FileNotFoundError:
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


def engine_left_serving(clone: Path, pid: int) -> bool:
    """Whether the engine `pid` serves `clone` and has taken no stop: its engine lock held, its `engine.json` naming
    it, and the engine log holding no line of its stop. An engine writes that line before it answers the `shutdown`
    that asks for the stop and before it releases its lock, so a stop asked by a command that has returned is read
    here at once, with no wait for the lock."""
    runtime = clone / ".git/tessera"
    if not engine_serving(clone) or json.loads((runtime / "engine.json").read_text("utf-8"))["pid"] != pid:
        return False
    log = runtime / "engine.log"
    lines = log.read_text("utf-8", "replace").splitlines() if log.exists() else []
    return not any(f"tessr engine {pid}: " in line and "stopping" in line for line in lines)


CURRENT_PROOFS = ('f"tessera client\\n{nonce}\\n{clone_id}\\n{git_dir}\\n{method}\\n{path}"',
                  'f"tessera engine\\n{nonce}\\n{clone_id}\\n{git_dir}"')
EARLIER_PROOFS = ('f"tessera client\\n{nonce}\\n{method}\\n{path}"', 'f"tessera engine\\n{nonce}"')


def earlier_build(world, reuse: bool = False) -> dict[str, str]:
    """The environment of a copy of the package whose proofs take the form of the build before the clone binding
    (ADR-3.2, the upgrade): `tessera client` LF `<nonce>` LF `<method>` LF `<path>` and `tessera engine` LF `<nonce>`,
    the clone id and `$GIT_DIR` carried by neither. Its engine proves nothing to a client proof of this build, as that
    build's engine proves nothing to it; it is another build, its digest another. `reuse`: the copy an earlier call
    made, unchanged, so a command of the same build reaches the engine it started."""
    root = world.root / "builds" / "earlier"
    target = root / "src" / "tessr"
    if reuse:
        assert target.is_dir(), f"no earlier build at {target} to reuse"
        return {"PYTHONPATH": str(target.parent)}
    package_copy(root)
    wire = target / "foundation/wire.py"
    source = wire.read_text("utf-8")
    for current, earlier in zip(CURRENT_PROOFS, EARLIER_PROOFS, strict=True):
        assert source.count(current) == 1, f"{wire} computes no proof as {current}: the copy would not be the earlier"
        source = source.replace(current, earlier)
    write_lf(wire, source)
    return {"PYTHONPATH": str(target.parent)}
