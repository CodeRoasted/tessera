"""Two callers of one clone whose environments differ (ADR-3.2.2): a base environment that nothing of the machine
reaches, the changes the criterion's table names, and a command run as its caller alone runs it.

An environment here is whole, never an overlay: `World.tessr` lays variables over the world's, so it can add one and
never take one away. Every value that looks like a secret is made up."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from support.hint import unhurried_hint
from support.view import ok
from support.world import INTERPRETER, index_root, run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "environment"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[mcp]
clients = ["claude-code"]
"""
DOCUMENT = "docs/dec/DEC-2.md"
"""The untracked document the changes hide: the Entry file of a number granted, which cites one never allocated. So
`check` refuses it, `find` and the Prompt hint name it, and `brief` and `resolve` read it."""
ACCENTED = "docs/dec/DEC-2-é.md"
"""The document of the locale rows, whose name holds an accent. Its Entry was granted under another name, which `check`
says too: one finding more, the same in every environment."""
UNKNOWN = "DEC-999"
COMMANDS: dict[str, tuple[str, ...]] = {
    "check": ("check",),
    "check --tree staged": ("check", "--tree", "staged"),
    "find": ("find", "dec", "zebra"),
    "brief": ("brief", "DEC-2"),
    "resolve": ("resolve", "DEC-2"),
    "hint": ("system", "hint", "--hook", "claude-code"),
}
"""The commands asked in each environment, by the name a failure gives them."""
READS = ("check", "find", "brief", "resolve", "hint")
"""The commands every row asks."""
PROMPT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-2 say of the zebra?"}).encode()


@dataclass(frozen=True)
class Said:
    """What a command gave: its exit code and the bytes of its two streams, never decoded, since a caller's locale
    may be what differs."""

    code: int
    out: bytes
    err: bytes

    def __str__(self) -> str:
        return f"exit {self.code}\n{self.out.decode('utf-8', 'replace')}{self.err.decode('utf-8', 'replace')}"


def base(world) -> dict[str, str]:
    """The environment the changes are made to: the world's, whose git reads a user's file by `HOME` and a system's
    by `GIT_CONFIG_SYSTEM`, an empty one, so that each of the five ways to name a configuration is free to change."""
    environment = {**world.env, **unhurried_hint(world), "TESSR_ENGINE_IDLE_SECONDS": "3600",
                   "GIT_CONFIG_SYSTEM": os.devnull, "TMPDIR": str(made(world.root / "tmp"))}
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        del environment[name]
    return environment


def made(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def script(path: Path, text: str) -> Path:
    """An executable shell script at `path`."""
    made(path.parent)
    write_lf(path, "#!/bin/sh\n" + text)
    path.chmod(0o755)
    return path


def real_git(world) -> str:
    found = shutil.which("git", path=world.env["PATH"])
    assert found is not None, "no git on the world's PATH"
    return found


def run(world, clone: Path, environment: dict[str, str], *argv: str, stdin: bytes = b"") -> Said:
    """`tessr <argv>` with `environment` and nothing else, in `clone`, or in the folder its `PWD` names, as a shell
    sets it: the caller's working tree, where that is another than the clone's."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=environment.get("PWD", clone), env=environment,
                       capture_output=True, input=stdin)
    return Said(done.returncode, done.stdout, done.stderr)


def asked(world, clone: Path, environment: dict[str, str], command: str) -> Said:
    """One of `COMMANDS`, run in `environment`."""
    return run(world, clone, environment, *COMMANDS[command], stdin=PROMPT if command == "hint" else b"")


def stopped(world, clone: Path) -> None:
    """The clone's engine stopped and its Derived index deleted: what a command's own answer starts from. The stop
    runs in the world's environment, which no change reaches."""
    done = world.tessr(clone, "system", "engine", "stop")
    assert done.code == 0, f"tessr system engine stop: {done}"
    shutil.rmtree(index_root(clone), ignore_errors=True)


def started(world, clone: Path, environment: dict[str, str]) -> int:
    """A fresh engine started by a command of `environment`; its pid."""
    stopped(world, clone)
    first = run(world, clone, environment, "status")
    assert first.code == 0, f"tessr status, starting the engine: {first}"
    return engine_pid(clone)


def engine_pid(clone: Path) -> int:
    return json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]


def own(world, clone: Path, environment: dict[str, str], command: str) -> Said:
    """The own answer of `command` in `environment`: what it gives just after a stop, the Derived index deleted."""
    stopped(world, clone)
    return asked(world, clone, environment, command)


def environment_repo(world, document: str = DOCUMENT) -> Path:
    """A clone of a bare remote whose Registry `dec` holds `DEC-1`, committed, and `DEC-2`, granted, its Entry file
    `document` untracked and citing `UNKNOWN`. The remote is then taken as fetched: no command has a reason to ask it
    again, save for `UNKNOWN`, which no Ledger holds."""
    remote = world.seeded_remote(REGISTRIES)
    clone = world.clone(remote, "clone")
    for title in ("First", "Second"):
        ok(world.tessr(clone, "mint", "dec", title), f"mint {title}")
    minted = sorted((clone / "docs/dec").iterdir())
    assert len(minted) == 2, minted
    minted[1].unlink()
    write_lf(minted[0], "# DEC-1 — First\n\nThe first decision.\n")
    world.commit_all(clone, "the first decision")
    world.git(clone, "push", "-q", "origin", "main")
    write_lf(clone / document, f"# DEC-2 — Second\n\nThe zebra follows {UNKNOWN}.\n")
    return clone


def disagreements(world, clone: Path, first: dict[str, str], second: dict[str, str], owned: dict[str, tuple[Said, Said]],
                  names: tuple[str, str]) -> list[str]:
    """Each answer that is not its command's own, in one engine started by a command of `second`: every command
    of `owned` is asked in `first`, in `second`, and in `first` again, no file changed between. The engine must be one
    throughout. `owned` holds, by command, its own answers in `first` and in `second`; `names` names the two."""
    pid = started(world, clone, second)
    out = []
    for command, answers in owned.items():
        for at in (0, 1, 0):
            said = asked(world, clone, (first, second)[at], command)
            if said != answers[at]:
                out.append(f"--- {command}, asked {names[at]} of an engine started {names[1]}:\n{said}"
                           f"... where its own answer is:\n{answers[at]}")
    assert engine_pid(clone) == pid, "one engine answers every environment (its pid changed)"
    return out


def owned_by(world, clone: Path, first: dict[str, str], second: dict[str, str], commands: tuple[str, ...],
             differ: tuple[str, ...]) -> dict[str, tuple[Said, Said]]:
    """The own answers of each command in the two environments, and the premise: each command of `differ` has two."""
    owned = {command: (own(world, clone, first, command), own(world, clone, second, command)) for command in commands}
    same = [command for command in differ if owned[command][0] == owned[command][1]]
    assert not same, (f"the row no longer shows its change: {same} have one own answer in both environments:\n"
                      + "\n".join(str(owned[command][0]) for command in same))
    return owned


def judged_row(world, clone: Path, without: dict[str, str], change: dict[str, str], differ: tuple[str, ...],
               commands: tuple[str, ...] = READS) -> None:
    """One row of the table: each command's own answers without the change and with it, the commands of `differ` each
    having two; then both directions, each in one engine."""
    owned = owned_by(world, clone, without, change, commands, differ)
    wrong = disagreements(world, clone, without, change, owned, ("without the change", "with it"))
    reverse = {command: (answers[1], answers[0]) for command, answers in owned.items()}
    wrong += disagreements(world, clone, change, without, reverse, ("with the change", "without it"))
    told(wrong)


def told(wrong: list[str]) -> None:
    assert not wrong, f"{len(wrong)} answers are not their own command's:\n" + "\n".join(wrong)


def ignoring(world, name: str = "ignored") -> Path:
    """A git ignore file that hides the untracked document."""
    path = world.root / name
    write_lf(path, "DEC-2*.md\n")
    return path


def ignoring_config(world, directory: Path, name: str) -> Path:
    """A git configuration file at `directory/name` that hides the document, and names the user the world's does."""
    path = made(directory) / name
    user = (world.root / "home/.gitconfig").read_text("utf-8")
    write_lf(path, f"{user}[core]\n\texcludesFile = {ignoring(world).as_posix()}\n")
    return path


def popen(clone: Path, environment: dict[str, str], *argv: str) -> subprocess.Popen:
    """`tessr <argv>` in `clone`, started and left running."""
    return subprocess.Popen([INTERPRETER, "-m", "tessr", *argv], cwd=clone, env=environment,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
