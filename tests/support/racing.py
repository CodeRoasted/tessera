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
that is AT and names REF: before it, after it, or between its refspecs of the ledgers and the others. Where LIES, a push
that the remote refused is told as GitHub tells it: the Ledger as `[new reference]`. Where KILLS, the engine that ran the
git of the steps is killed once that git has ended."""
import json, os, signal, subprocess, sys

REAL, LOG, GUARD, REMOTE = {real!r}, {log!r}, {guard!r}, {remote!r}
AT, WHEN, STEPS, LIES, KILLS = {at!r}, {when!r}, {steps!r}, {lies!r}, {kills!r}


def act():
    open(GUARD, "w").close()
    for step in STEPS:
        subprocess.run([REAL, "-C", REMOTE, *step], check=True, capture_output=True)


def real(argv):
    if not LIES or command != "push":
        return subprocess.run([REAL, *argv]).returncode
    ran = subprocess.run([REAL, *argv], stdout=subprocess.PIPE)
    lines = ran.stdout.decode().splitlines(keepends=True)
    told = [line for line in lines if line.startswith("!\\t") and ":refs/tessera/alloc/" in line] if ran.returncode else []
    sys.stdout.write("".join("*\\t" + line.split("\\t")[1] + "\\t[new reference]\\n" if line in told else line for line in lines))
    return ran.returncode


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
    sys.exit(real(args))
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
code = real(args)
if WHEN == "after":
    act()
if KILLS:
    os.kill(os.getppid(), signal.SIGKILL)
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
          steps: list[list[str]] | None = None, lies: bool = False, kills: bool = False) -> Raced:
    """`tessr <argv>` in `repo`, its engine started for it under the test's git, `steps` run in `remote` at that
    moment, and each git that reached the remote. `lies`: the report of a refused push is wrong as GitHub's is. `kills`: the
    engine does not survive the git of the steps (POSIX)."""
    world.tessr(repo, "system", "engine", "stop")
    shims, log, guard = (world.root / f"{repo.name}-race{end}" for end in ("", ".log", ".guard"))
    command_shim(shims, "git", RACE.format(real=shutil.which("git"), log=str(log), guard=str(guard), remote=str(remote),
                                           at=at, when=when, steps=steps or [], lies=lies, kills=kills))
    result = world.tessr(repo, *argv, env={"PATH": path_first(shims, world.env["PATH"])})
    world.tessr(repo, "system", "engine", "stop")
    network = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    return Raced(result, network, guard.exists())
