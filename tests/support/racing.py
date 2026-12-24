"""A command raced by its remote: the test's git, first on the PATH of the engine the command starts, moves the remote's
refs at a chosen moment of the run."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from support.appending import APPEND
from support.world import Result, command_shim, path_first

RACE = APPEND + '''"""The test's git: every git it is given runs as its child. The steps of STEPS run once, at the first git it is given
that is AT and names REF: before it, after it, or between its refspecs of the ledgers and the others."""
import json, os, subprocess, sys

REAL, LOG, GUARD, REMOTE = {real!r}, {log!r}, {guard!r}, {remote!r}
AT, WHEN, STEPS = {at!r}, {when!r}, {steps!r}


def act():
    open(GUARD, "w").close()
    for step in STEPS:
        subprocess.run([REAL, "-C", REMOTE, *step], check=True, capture_output=True)


args = sys.argv[1:]
rest = list(args)
while rest and rest[0].startswith("-"):
    if rest.pop(0) in ("-C", "-c"):
        rest.pop(0)
command = rest[0] if rest else None
if command in ("fetch", "push", "ls-remote"):
    _append(LOG, json.dumps(rest) + "\\n")
now = command == AT and not os.path.exists(GUARD) and any("refs/tessera/alloc/" in arg for arg in rest)
if not now:
    sys.exit(subprocess.run([REAL, *args]).returncode)
if WHEN == "between":
    specs = [arg for arg in rest if ":refs/" in arg]
    kept = [arg for arg in args if arg not in specs]
    ledgers = [arg for arg in specs if "refs/heads/" not in arg]
    code = subprocess.run([REAL, *kept, *ledgers]).returncode
    act()
    others = [arg for arg in specs if "refs/heads/" in arg]
    sys.exit(code or (subprocess.run([REAL, *kept, *others]).returncode if others else 0))
if WHEN == "before":
    act()
code = subprocess.run([REAL, *args]).returncode
if WHEN == "after":
    act()
sys.exit(code)
'''


@dataclass
class Raced:
    result: Result
    network: list[list[str]]
    acted: bool

    def count(self, command: str) -> int:
        return sum(argv[0] == command for argv in self.network)


def raced(world, repo: Path, remote: Path, *argv: str, at: str = "fetch", when: str = "before",
          steps: list[list[str]] | None = None) -> Raced:
    """`tessr <argv>` in `repo`, its engine started for it under the test's git, `steps` run in `remote` at that
    moment, and each git that reached the remote."""
    world.tessr(repo, "system", "engine", "stop")
    shims, log, guard = (world.root / f"{repo.name}-race{end}" for end in ("", ".log", ".guard"))
    command_shim(shims, "git", RACE.format(real=shutil.which("git"), log=str(log), guard=str(guard), remote=str(remote),
                                           at=at, when=when, steps=steps or []))
    result = world.tessr(repo, *argv, env={"PATH": path_first(shims, world.env["PATH"])})
    world.tessr(repo, "system", "engine", "stop")
    network = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    return Raced(result, network, guard.exists())
