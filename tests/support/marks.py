"""The High-water marks of a clone whose remote is behind a gate, and a hold at each step on their file (ADR-2.2)."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from support.appending import APPEND
from support.environment import CALLER, REGISTRIES, Gate, Said, left_running, patient, real_git, run, script
from support.view import ok
from support.world import FETCH_LEDGERS, WAIT_SECONDS, path_first, write_lf

LOCKED_SECONDS = 3.0
"""How long the walk waits for a command that a held one may rightly stop: the holder of the lock is what is held."""
RULINGS = """
[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rul"
"""
HELD_MARKS = APPEND + """
import os as _os, sys as _sys, threading as _threading, time as _time
if "tessr.engine.engine" in _sys.orig_argv:
    _one, _own = _threading.Lock(), _threading.local()

    def _at_the_marks(event, args):
        if event not in ("open", "os.rename") or getattr(_own, "busy", False):
            return
        name = args[0] if event == "open" else args[1]
        if not isinstance(name, (str, bytes, _os.PathLike)) or "high-water" not in _os.path.basename(_os.fsdecode(name)):
            return
        if event == "os.rename" and _os.path.basename(_os.fsdecode(name)) == "high-water.json":
            _own.busy = True
            try:
                with _one, open(args[0], encoding="utf-8") as _new:
                    _append({root!r} + "/versions", _new.read().replace("\\n", " ") + "\\n")
            finally:
                _own.busy = False
        with _one:
            try:
                with open({root!r} + "/left") as _file:
                    _left = int(_file.read()) - 1
            except FileNotFoundError:
                return
            if _left:
                with open({root!r} + "/left", "w") as _file:
                    _file.write(str(_left))
                return
            _os.unlink({root!r} + "/left")
        with open({root!r} + "/held.new", "w") as _file:
            _file.write(event + " " + _os.path.basename(_os.fsdecode(name)))
        _os.replace({root!r} + "/held.new", {root!r} + "/held")
        while _os.path.exists({root!r} + "/held"):
            _time.sleep(0.01)

    _sys.addaudithook(_at_the_marks)
"""
"""An engine whose thread waits as it opens or renames a file of the marks, the nth time from when `Steps` is armed. It
notes each text that takes the place of the High-water file."""


class Steps:
    """A hold at the nth step that one command takes: a file of the marks that its engine opens or renames, or a git that
    the caller `git` starts, one that `asked` is in where given. Armed for one step, it holds one, and every other command
    goes on."""

    def __init__(self, world, git: str = "", asked: str = ""):
        self.root = world.root / "steps"
        self.root.mkdir()
        here = self.root.as_posix()
        self.shim = "" if git else HELD_MARKS.format(root=here)
        self.path = script(self.root / "bin/git", f"""if [ "${CALLER}" = "{git}" ] && [ -f "{here}/left" ] && case "$*" in *"{asked}"*) :;; *) false;; esac; then
    left=$(($(cat "{here}/left") - 1))
    if [ $left -gt 0 ]; then echo $left > "{here}/left"
    else rm "{here}/left"; echo "git $*" > "{here}/held.new"; mv "{here}/held.new" "{here}/held"
        while [ -f "{here}/held" ]; do sleep 0.02; done
    fi
fi
exec "{real_git(world)}" "$@"
""").parent if git else None

    def arm(self, step: int = 1) -> None:
        write_lf(self.root / "left", str(step))

    def reached(self, proc) -> str | None:
        """What the command waits at; None where it ended before its nth step."""
        until = time.monotonic() + WAIT_SECONDS
        while not (self.root / "held").exists():
            assert time.monotonic() < until, "the command neither ended nor reached its step"
            if proc.poll() is not None and not (self.root / "held").exists():
                (self.root / "left").unlink(missing_ok=True)
                return None
            time.sleep(0.01)
        return (self.root / "held").read_text("utf-8")

    def moved_back(self) -> list[str]:
        """Each mark that a text of the file, once in place, held behind the text before it, or no longer held."""
        texts = [json.loads(line) for line in (self.root / "versions").read_text("utf-8").splitlines()]
        return [f"{key}: {mark['counter']}, then {after.get(key)}" for before, after in zip(texts, texts[1:])
                for key, mark in before.items() if after.get(key, {"counter": -1})["counter"] < mark["counter"]]

    def let_go(self) -> None:
        (self.root / "held").unlink(missing_ok=True)

    def end(self) -> None:
        (self.root / "left").unlink(missing_ok=True)
        self.let_go()


class Marks:
    """A clone whose remote is behind the gate, its engine started and its marks at the remote's heads, and another clone
    that mints: `lands`. No document cites a number that a fetch could bring, so no read of this clone needs one."""

    def __init__(self, world, steps: Steps | None = None):
        self.world, self.gate = world, Gate(world)
        self.remote = world.seeded_remote(REGISTRIES + RULINGS)
        self.other = world.clone(self.remote, "other")
        for registry in ("dec", "rul"):
            ok(world.tessr(self.other, "mint", registry, "First"), f"mint {registry}")
        write_lf(self.other / "docs/notes.md", "# Notes\n\nSee DEC-1.\n")
        world.commit_all(self.other, "the first entries")
        world.git(self.other, "push", "-q", "origin", "main")
        self.clone = self.gate.behind(world, world.clone(self.remote, "clone"))
        here = patient(world, shim=steps.shim if steps else "")
        if steps is not None and steps.path is not None:
            here["PATH"] = path_first(steps.path, here["PATH"])
        self.first, self.reader = self.gate.caller(here, "first"), self.gate.caller(here, "reader")
        said = self.read("system", "fetch")
        assert said.code == 0 and self.marks() == self.heads(), f"the premise: the marks at the heads: {said}"

    def read(self, *argv: str) -> Said:
        return run(self.world, self.clone, self.reader, *argv)

    def runs(self, *argv: str):
        """The command whose fetch, or whose step, the test holds."""
        return left_running(self.world, self.clone, self.first, *argv)

    def unknown(self) -> None:
        """The clone cites a number that no Ledger holds, so its `check` fetches them, and refuses that Citation alone."""
        write_lf(self.clone / "docs/notes.md", "# Notes\n\nSee DEC-999.\n")

    def heads(self) -> dict[str, str]:
        """The head of each Ledger on the remote, by key."""
        listed = self.world.git(self.remote, "for-each-ref", "--format=%(refname:lstrip=3) %(objectname)", "refs/tessera/alloc")
        return dict(line.split() for line in listed.splitlines())

    def marks(self) -> dict[str, str]:
        """The marks on the disk, by key: the file is whole each time that it is read."""
        held = json.loads((self.clone / ".git/tessera/high-water.json").read_text("utf-8"))
        return {key: mark["ledger"] for key, mark in held.items()}

    def lands(self, registry: str = "dec", brought: bool = True) -> str:
        """Another clone mints, and git itself brings its Ledger into this one, unless it is not `brought`. The new head."""
        ok(self.world.tessr(self.other, "mint", registry, f"Landed {time.monotonic_ns()}"), "mint in the other clone")
        if brought:
            self.world.git(self.clone, "fetch", "-q", "--no-tags", str(self.remote), *FETCH_LEDGERS)
        return self.heads()[registry]

    def copy(self, name: str = "earlier") -> Path:
        """The remote as it stands, which answers for it later."""
        return Path(shutil.copytree(self.remote, self.world.root / f"{name}.git"))

    def descends(self, head: str, mark: str) -> bool:
        return self.world.git(self.remote, "merge-base", mark, head) == mark
