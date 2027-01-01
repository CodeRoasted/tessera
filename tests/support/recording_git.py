"""A recording `git` (AC-561, AC-562): a program named `git` first on `PATH` that appends its argument list to a file,
one JSON array per line, then runs the real git with the same arguments. Tessera starts PATH's git for every remote
subcommand, and on POSIX for every subcommand (ADR-29.2.3), so the file holds every git a command and the engine it
starts ran. Only `tessr` runs given `recording_env` are recorded; the test's own `world.git` calls are not.

On Windows Tessera starts only a `git.exe` from PATH, never a `.cmd` or `.bat`, which `CreateProcess` would hand to
`cmd.exe` (`gitio.on_path`), so the recording git is a real `git.exe`: the console launcher pip's scripts are made with
(distlib's `ScriptMaker`), running the recorder under this interpreter. A `git.cmd` would be passed over, and record
nothing. There the recorder runs the real git as its child and exits with its code, since `os.execv` on Windows starts a
new process and returns at once."""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

from support.appending import APPEND
from support.world import one_start, run_bounded, write_lf

SHIM = APPEND + """import json, os, subprocess, sys
_append({log!r}, json.dumps(sys.argv[1:]) + "\\n")
if os.name == "nt":
    sys.exit(subprocess.run([{real!r}, *sys.argv[1:]]).returncode)
os.execv({real!r}, [{real!r}, *sys.argv[1:]])
"""
REPOSITORY_SUBCOMMANDS = ("fetch", "push", "ls-remote")
END_OF_OPTIONS = "--end-of-options"


def recording(world, name: str = "recording") -> tuple[dict[str, str], Path]:
    """The environment that puts the recording `git` first on `PATH`, and the file it records to."""
    real = shutil.which("git", path=world.env.get("PATH", os.environ.get("PATH")))
    assert real is not None, "no git on the test's PATH"
    directory = world.root / name
    directory.mkdir()
    log = directory / "argv.jsonl"
    if os.name == "nt":
        from distlib.scripts import ScriptMaker

        source = directory / "source"
        source.mkdir()
        write_lf(source / "git.py", "#!python\n" + SHIM.format(log=str(log), real=real))
        maker = ScriptMaker(str(source), str(directory), add_launchers=True)
        maker.variants = {""}
        made = maker.make("git.py")
        assert made == [str(directory / "git.exe")], made
    else:
        program = directory / "git"
        write_lf(program, f"#!{sys.executable}\n" + SHIM.format(log=str(log), real=real))
        program.chmod(0o755)
    return {"PATH": f"{directory}{os.pathsep}{world.env.get('PATH', os.environ.get('PATH', ''))}"}, log


def counting(world, name: str = "recording", engine: str = "") -> tuple[dict[str, str], Path]:
    """`recording`, for a test that counts every git: the command starts one engine (`one_start`), and no engine of an
    earlier command, whose git is not recorded, is left to serve it: one that a slow machine started a second time still
    starts once `tessr system engine stop` has answered, and then takes the lock. `engine`: what else each process runs
    (`one_start`)."""
    world.stop_all()
    env, log = recording(world, name)
    return {**env, **one_start(world.root / name / "one-start", engine)}, log


def told(argv: list[str]) -> str:
    """What a git was asked, the options git takes before its subcommand left out; the whole of a call with none."""
    at = subcommand_at(argv)
    return " ".join(argv[at:] if at is not None else argv)[:100]


def recorded(log: Path) -> list[list[str]]:
    """Every argument list the recording `git` was given, in order."""
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []


def subcommand_at(argv: list[str]) -> int | None:
    """The index of the git subcommand in `argv`: past `-C <dir>`, `-c <key=value>` and every other global option; None
    for a git run with options alone, as the engine on Windows asks `git --exec-path` (ADR-29.2.3)."""
    at = 0
    while at < len(argv):
        if argv[at] in ("-C", "-c"):
            at += 2
        elif argv[at].startswith("-"):
            at += 1
        else:
            return at
    return None


def remote_commands(log: Path) -> list[list[str]]:
    """Each recorded `fetch`, `push` and `ls-remote`, from its subcommand on."""
    out = []
    for argv in recorded(log):
        at = subcommand_at(argv)
        if at is not None and argv[at] in REPOSITORY_SUBCOMMANDS:
            out.append(argv[at:])
    return out


def holding(log: Path, value: str) -> list[list[str]]:
    """Each recorded argument list one of whose arguments holds `value`."""
    return [argv for argv in recorded(log) if any(value in arg for arg in argv)]


def marked(command: list[str], operand: str) -> str | None:
    """Why `command`, a recorded `fetch`, `push` or `ls-remote` from its subcommand on, does not mark the end of its
    options before `operand`: None when `--end-of-options` stands immediately before it, every argument between the
    subcommand and the marker is an option, and no argument after `operand` begins with `-`."""
    if END_OF_OPTIONS not in command:
        return f"no {END_OF_OPTIONS} in {command}"
    at = command.index(END_OF_OPTIONS)
    if at + 1 >= len(command) or command[at + 1] != operand:
        return f"{END_OF_OPTIONS} is not immediately before {operand!r} in {command}"
    if not all(arg.startswith("-") for arg in command[1:at]):
        return f"an argument before {END_OF_OPTIONS} is no option in {command}"
    if any(arg.startswith("-") for arg in command[at + 2:]):
        return f"an argument after {operand!r} begins with - in {command}"
    return None


def by_git(here, name: str = "recording") -> Path:
    """Every git the hooks and the engine of `here` run from now on, recorded in the file returned. The engine is started
    here, by a command that `one_start` holds to one start: a hook's `tessr` is not held to it."""
    env, log = counting(here.world, name)
    programs = here.world.root / f"{name}-programs"
    programs.mkdir()
    real = Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True).stdout.strip())
    for program in real.iterdir():
        if program.name != "git":
            (programs / program.name).symlink_to(program)
    shutil.copy(here.world.root / name / "git", programs / "git")
    here.world.env.update(env)
    here.env["GIT_EXEC_PATH"] = str(programs)
    assert here.tessr("status").code == 0
    return log


def subcommands(log: Path) -> Counter:
    """The git processes recorded, by subcommand; git's own upkeep aside, which it runs or not by its own count."""
    found = [argv[at] for argv in recorded(log) if (at := subcommand_at(argv)) is not None]
    return Counter(name for name in found if name not in ("maintenance", "gc"))
