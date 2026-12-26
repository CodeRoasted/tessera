"""One step of one file's write fails inside a real command: the file holds its old bytes or all of its new ones, no
temporary file stays, and the refusal names the file. A full disk is a limit; any other error of the disk is a defect.

The step is a function of the `os` module that a `sitecustomize` replaces for one file and its temporary file alone, so
every case runs on every OS and fills no disk."""

from __future__ import annotations

import errno
import json
import os
import re
import stat
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from support.appending import APPEND
from support.failingwrites import WHOLE
from support.world import (SRC, Result, World, local_repo_with, padded_storage, path_first, write_lf,
                           write_sitecustomize)

REGISTRIES = padded_storage("""\
schema = 15

[project]
name = "steps"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.log]
prefix = "LOG"
title = "Log"
counter_start = 1

[registries.log.storage]
kind = "file"
path = "docs/log.md"

[registries.log.rows]
on = "heading"
level = 2

[global]
key = "words"
files = ["docs/words.md"]
prefix = "WORD"
title = "Words"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
""", "docs/dec", 3)
WORDS = "".join(f"Line {number} of the user's own words, which no command may lose.\n" for number in range(620))
LOG = f"# Log\n\n{WORDS}"
NAMES = f"# Words\n\n{WORDS}\n| Name | Aliases |\n|---|---|\n"

FAULT_ENV = "TESSR_TEST_WRITE_FAULT"
FAULT_SHIM = APPEND + WHOLE + """
import errno as _errno, fnmatch as _fnmatch, json as _json, os as _os

_open, _write, _fsync, _close, _replace = _os.open, _os.write, _os.fsync, _os.close, _os.replace
_ours, _halved = set(), set()


def _armed():
    try:
        with open(_os.environ["TESSR_TEST_WRITE_FAULT"], encoding="utf-8") as held:
            return _json.load(held)
    except (KeyError, FileNotFoundError):
        return None


def _named(fault, path):
    folder, name = _os.path.split(_os.fspath(path).replace(_os.sep, "/"))
    wanted_folder, _, wanted = fault["file"].rpartition("/")
    return folder.endswith(wanted_folder) and (_fnmatch.fnmatchcase(name, wanted)
                                               or _fnmatch.fnmatchcase(name, f".{wanted}.*.tmp"))


def _refuse(fault):
    _append(_os.environ["TESSR_TEST_WRITE_FAULT"] + ".hits", fault["step"] + "\\n")
    if fault["error"] is not None:
        code = getattr(_errno, fault["error"])
        raise OSError(code, _os.strerror(code))


def _opened(path, flags, *rest, **options):
    fd = _open(path, flags, *rest, **options)
    _ours.discard(fd)
    _halved.discard(fd)
    fault = _armed()
    if fault is not None and flags & (_os.O_WRONLY | _os.O_RDWR) and _named(fault, _whole(path, options.get("dir_fd"))):
        _ours.add(fd)
    return fd


def _written(fd, data):
    fault = _armed() if fd in _ours else None
    if fault is None or fault["step"] not in ("write", "half", "short"):
        return _write(fd, data)
    if fault["step"] == "write":
        _refuse(fault)
    if fd in _halved:
        if fault["step"] == "half":
            _refuse(fault)
        return _write(fd, data)
    _halved.add(fd)
    if fault["step"] == "short":
        _refuse(fault)
    return _write(fd, bytes(data[:len(data) // 2]))


def _synced(fd):
    fault = _armed() if fd in _ours else None
    if fault is not None and fault["step"] == "fsync":
        _refuse(fault)
    return _fsync(fd)


def _closed(fd):
    _ours.discard(fd)
    return _close(fd)


def _replaced(source, target, **options):
    fault = _armed()
    if fault is not None and fault["step"] == "replace" and _named(fault, _whole(target, options.get("dst_dir_fd"))):
        _refuse(fault)
    return _replace(source, target, **options)


_os.open, _os.write, _os.fsync, _os.close, _os.replace = _opened, _written, _synced, _closed, _replaced
"""


class Step(NamedTuple):
    name: str
    error: str | None

    def __str__(self) -> str:
        return f"{self.name}-{self.error}"


SHORT = Step("short", None)
FAILING = [Step("half", "ENOSPC"), Step("write", "ENOSPC"), Step("write", "EIO"), Step("fsync", "EIO"),
           Step("replace", "EIO")]
NO_ROOM = ["ENOSPC", *(["EDQUOT"] if hasattr(errno, "EDQUOT") else [])]


class Clone:
    """A clone whose commands, and the engine they start, meet the armed fault."""

    def __init__(self, world: World, path: Path, shim: Path):
        self.world = world
        self.path = path
        self.fault = path.parent / f"{path.name}.fault"
        self.env = {"PYTHONPATH": path_first(shim, str(SRC)), FAULT_ENV: str(self.fault)}

    def tessr(self, *argv: str) -> Result:
        return self.world.tessr(self.path, *argv, "--json", env=self.env)

    def ready(self, *argv: str) -> dict:
        done = self.tessr(*argv)
        assert done.code == 0, (argv, done.out, done.err)
        return done.json()

    def stop(self) -> None:
        self.world.tessr(self.path, "system", "engine", "stop", env=self.env)

    def arm(self, file: str, step: Step) -> None:
        write_lf(self.fault, json.dumps({"file": file, "step": step.name, "error": step.error}))

    def disarm(self) -> int:
        """The fault taken away; how many times it was met."""
        self.fault.unlink()
        hits = self.fault.with_name(f"{self.fault.name}.hits")
        if not hits.exists():
            return 0
        met = len(hits.read_text("utf-8").splitlines())
        hits.unlink()
        return met

    def files(self) -> dict[str, bytes]:
        """The working tree, byte for byte, the clone's own six digits and its folder's name alike in
        every clone."""
        name = self.path.name.encode()
        return {re.sub("draft-[0-9a-f]{6}", "draft-clone", path.relative_to(self.path).as_posix()):
                re.sub(b"draft-[0-9a-f]{6}", b"draft-clone", path.read_bytes()).replace(name, b"clone")
                for path in sorted(self.path.rglob("*"))
                if path.is_file() and ".git" not in path.relative_to(self.path).parts}

    def temporaries(self) -> list[str]:
        """What a write left behind, git's directory included."""
        return [path.relative_to(self.path).as_posix() for path in self.path.rglob("*.tmp")]


@pytest.fixture
def shim(tmp_path) -> Path:
    write_sitecustomize(tmp_path / "write-shim", FAULT_SHIM)
    return tmp_path / "write-shim"


@pytest.fixture
def clone(world, shim) -> Callable[..., Clone]:
    def made(name: str = "repo", configured: bool = True) -> Clone:
        if not configured:
            path = world.repo(name)
            (path / "docs/adr").mkdir(parents=True)
            (path / "docs/adr/0001-use-sqlite.md").write_bytes(b"# 1. Use SQLite\n\nText.\n")
            world.commit_all(path, "documents")
            return Clone(world, path, shim)
        path = local_repo_with(world, {"docs/dec/DEC-001.md": "# DEC-1 — First\n\nText.\n", "docs/log.md": LOG,
                                       "docs/words.md": NAMES, "notes.md": f"# Notes\n\n{WORDS}"},
                               REGISTRIES, name, adopt=("docs/dec",))
        (path / "notes.md").write_bytes(f"# Notes\n\nSee DEC-001, an edit no commit holds.\n\n{WORDS}".encode("utf-8"))
        world.tessr(path, "system", "engine", "stop")
        return Clone(world, path, shim)

    return made


def drafting(clone: Clone) -> None:
    clone.world.git(clone.path, "switch", "-qc", "work")
    clone.ready("draft", "start")


class Command(NamedTuple):
    argv: tuple[str, ...]
    file: str
    before: Callable[[Clone], None] | None = None
    granted: str | None = None
    configured: bool = True


COMMANDS = {
    "fix": Command(("fix",), "notes.md"),
    "mint-row": Command(("mint", "log", "Hello"), "docs/log.md", granted="LOG-1"),
    "mint-file": Command(("mint", "dec", "Second"), "docs/dec/DEC-002.md", granted="DEC-2"),
    "mint-name": Command(("mint", "words", "Ledger"), "docs/words.md", granted="WORD-1"),
    "draft-file": Command(("mint", "dec", "Second", "--provisional"), "docs/dec/DEC-draft-*.md"),
    "draft-row": Command(("mint", "log", "Hello", "--provisional"), "docs/log.md"),
    "move": Command(("registry", "move", "dec", "--path", "docs/decisions"), ".tessera/registries.toml"),
    "retire": Command(("retire", "DEC-1", "--force"), ".tessera/moves", drafting),
    "init": Command(("init", "--defaults"), ".tessera/registries.toml", configured=False),
}


def held(clone: Clone, pattern: str) -> dict[str, bytes]:
    """The files at `pattern`, each with its bytes: the one a command was refused, or none where it made none."""
    return {path.relative_to(clone.path).as_posix(): path.read_bytes() for path in clone.path.glob(pattern)}


@pytest.mark.parametrize("name", COMMANDS)
def test_a_write_taken_in_two_pieces_changes_nothing_of_what_a_command_does(clone, name):
    command = COMMANDS[name]
    outcomes = []
    for side in ("cut-side", "whole-side"):
        one = clone(side, command.configured)
        if command.before is not None:
            command.before(one)
        before = one.files()
        if side == "cut-side":
            one.arm(command.file, SHORT)
        done = one.tessr(*command.argv)
        if side == "cut-side":
            assert one.disarm() >= 1, "the command never wrote the file through the step"
        assert one.files() != before, "the command wrote nothing"
        assert one.temporaries() == []
        outcomes.append((done.code, one.files()))
        one.stop()
    assert outcomes[0][0] == outcomes[1][0] == 0, outcomes
    cut, whole = outcomes[0][1], outcomes[1][1]
    differing = [path for path in {**cut, **whole} if cut.get(path) != whole.get(path)]
    assert differing == []


@pytest.mark.parametrize("step", FAILING, ids=str)
@pytest.mark.parametrize("name", COMMANDS)
def test_a_step_that_fails_leaves_the_file_as_it_was_and_is_told(clone, name, step):
    command = COMMANDS[name]
    one = clone(configured=command.configured)
    if command.before is not None:
        command.before(one)
    before = held(one, command.file)
    one.arm(command.file, step)
    done = one.tessr(*command.argv)
    assert one.disarm() == 1, f"met once, since a command refused is not sent again: {done}"
    assert done.code != 0, done.out
    assert held(one, command.file) == before
    assert one.temporaries() == []
    error = done.json()["error"]
    found = error["found"]
    if command.granted is not None:
        assert command.granted in error["message"] and command.file in error["message"], error
        assert f"({step.error})" in found, error
    elif step.error == "ENOSPC":
        path = re.match(r"(.+?): ", found)[1]
        assert Path(path).match(command.file), error
        assert (done.code, error["code"], error["location"]) == (2, "E-ENGINE-EXHAUSTED", "engine"), error
        assert error["message"] == "the disk has no room for a file the request writes", error
        assert "(ENOSPC), while " in found, error
        assert error["next"] == (f"free space on the disk that holds {path}, then read the state before sending it "
                                 "again: tessr status && git status"), error
    else:
        assert error["code"] == "E-ENGINE-INTERNAL", error
        assert re.search(command.file.replace(".", r"\.").replace("*", "[^/]*"), found.replace("\\\\", "/")), error


@pytest.mark.parametrize("refusal", NO_ROOM)
def test_a_fix_refused_at_its_second_file_leaves_the_first_rewritten_and_is_finished_by_the_next(clone, refusal):
    one = clone()
    (one.path / "a.md").write_bytes(b"See DEC-001.\n")
    one.world.git(one.path, "add", "a.md")
    second = (one.path / "notes.md").read_bytes()
    one.arm("notes.md", Step("half", refusal))
    done = one.tessr("fix")
    one.disarm()
    assert (done.code, done.json()["error"]["code"]) == (2, "E-ENGINE-EXHAUSTED"), done.out
    assert f"({errno.errorcode[getattr(errno, refusal)]})" in done.json()["error"]["found"], done.out
    assert (one.path / "a.md").read_bytes() == b"See DEC-1.\n"
    assert (one.path / "notes.md").read_bytes() == second
    one.ready("fix")
    assert (one.path / "notes.md").read_bytes() == second.replace(b"DEC-001", b"DEC-1")


@pytest.mark.parametrize("step", [SHORT, *FAILING], ids=str)
@pytest.mark.parametrize("file", ["provisional.json", "high-water.json", "clone-id"])
def test_the_clones_own_state_is_whole_after_a_step_that_failed(clone, file, step):
    one = clone()
    state = one.path / ".git/tessera"
    argv = ("mint", "log", "Hello") if file == "high-water.json" else ("mint", "dec", "Second", "--provisional")
    ids = [one.ready("mint", "dec", "Zeroth", "--provisional")["id"]]
    if file == "clone-id":
        one.stop()
        (state / file).unlink()
    before = (state / file).read_bytes() if (state / file).exists() else None
    one.arm(f"tessera/{file}", step)
    done = one.tessr(*argv)
    assert one.disarm() >= 1, f"no write of {file} met the step: {done.out}"
    after = (state / file).read_bytes() if (state / file).exists() else None
    if step == SHORT:
        assert done.code == 0, done.out
        assert after != before
        if file != "high-water.json":
            ids.append(done.json()["id"])
    else:
        assert done.code != 0, done.out
        assert after == before
    assert one.temporaries() == []
    if file.endswith(".json"):
        json.loads((state / file).read_bytes())
    ids += [one.ready("mint", "dec", title, "--provisional")["id"] for title in ("Third", "Fourth")]
    assert len(set(ids)) == len(ids), ids


def test_a_door_that_cannot_write_the_clones_id_says_that_nothing_was_sent(clone):
    """The engine serves already and the id is gone, so the door draws it, before any request."""
    one = clone()
    one.ready("status")
    path = one.path / ".git/tessera/clone-id"
    drawn = path.read_bytes()
    path.unlink()
    one.arm("tessera/clone-id", Step("half", "ENOSPC"))
    done = one.tessr("mint", "dec", "Second")
    assert one.disarm() == 1
    error = done.json()["error"]
    assert (done.code, error["code"]) == (2, "E-ENGINE-EXHAUSTED"), error
    assert re.search(r"/clone-id: .*\(ENOSPC\), before the request was sent, which changed nothing$", error["found"]), error
    assert error["next"].endswith("clone-id, then send the request again"), error
    assert not path.exists()
    path.write_bytes(drawn)
    assert one.ready("mint", "dec", "Second")["id"] == "DEC-2"


@pytest.mark.skipif(os.name == "nt", reason="Windows opens the endpoint's file by CreateFileW, which no os step sees")
@pytest.mark.parametrize("step", [SHORT, *FAILING], ids=str)
def test_an_engine_whose_endpoint_could_not_be_written_leaves_none_and_the_next_command_is_served(clone, step):
    one = clone()
    endpoint = one.path / ".git/tessera/engine.json"
    assert not endpoint.exists()
    one.arm("tessera/engine.json", step)
    started = one.world.tessr(one.path, "status", "--json", env=one.env)
    met = one.disarm()
    assert met >= 1
    if step == SHORT:
        assert started.code == 0, started.out
    else:
        assert started.code != 0, started.out
        assert not endpoint.exists()
    assert one.temporaries() == []
    one.ready("status")


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such mode")
@pytest.mark.parametrize("mode", [0o600, 0o755, 0o444])
def test_a_rewritten_document_keeps_its_mode(clone, mode):
    one = clone()
    notes = one.path / "notes.md"
    notes.chmod(mode)
    one.ready("fix")
    assert b"See DEC-1," in notes.read_bytes()
    assert stat.S_IMODE(notes.stat().st_mode) == mode
