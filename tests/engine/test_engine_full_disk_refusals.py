"""A full disk is a limit, never a defect (ADR-3.2): a write the disk has no room for is refused `E-ENGINE-EXHAUSTED`,
naming the file, and any other failure of a write stays `E-ENGINE-INTERNAL`, naming it too. No number is granted here:
a write that fails after a grant has refusals of its own: test_drafts_sync_stopped.py,
test_allocator_mint_unwritten.py."""

from __future__ import annotations

import errno
import os
import time

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.failingwrites import CREATE, PUBLISH, WINDOWS, WRITE, files, temporary
from support.pairs import pairs
from support.world import removed, write_lf
from tessr.doors.client import Client

COMMANDS = {
    "fix": (("fix",), "one.md"),
    "retire": (("retire", "DEC-1", "--force", "--reason", "Over"), ".tessera/moves"),
    "draft": (("mint", "adr", "Cache reads", "--provisional"), "docs/adr/DEC-draft-"),
    "move": (("registry", "move", "adr", "--path", "docs/decisions"), ".tessera/registries.toml"),
}
"""Each command, and the file it finds no room for: its path, or for a draft how its path begins."""
on_windows = pytest.mark.skipif(os.name != "nt", reason="an error number of Windows alone")
each_command = pytest.mark.parametrize("command", COMMANDS)
STALE = ("one.md", "two.md")
SAID = {"EDQUOT": errno.errorcode[errno.EDQUOT]}
"""The name Python gives that error, `WSAEDQUOT` on Windows, where no file's write raises it."""


def prepare(world, clone) -> None:
    """`DEC-1` granted, a draft synced to `DEC-2`, and two files that still cite the draft's Provisional id, landed."""
    assert world.tessr(clone, "mint", "adr", "First").code == 0
    world.git(clone, "checkout", "-q", "-b", "work")
    minted = world.tessr(clone, "mint", "adr", "Second", "--provisional")
    assert world.tessr(clone, "sync").code == 0
    for path in STALE:
        write_lf(clone / path, f"As {minted.out.split(chr(9))[0]} says.\n")
    world.commit_all(clone, "two decisions, two stale Citations")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    world.git(clone, "fetch", "-q", "origin")


@pytest.fixture
def copy(world):
    return pairs(world, "full-disk", DRAFTS_REGISTRIES, FILES, prepare)


def refused(copy, command: str, fault: str):
    """The error of `command` where each write of its file raises `fault`, and that file's path."""
    (argv, path), pair = COMMANDS[command], copy()
    pair.faults.arm(pair.clone, fault, WRITE, name=path.rsplit("/", 1)[-1])
    before = files(pair.clone)
    result = pair.run(*argv, "--json")
    assert pair.faults.fired(), pair.faults.steps()
    written = [step for step in pair.faults.steps() if step[0] == WRITE]
    assert len(written) == 1, f"the request was sent again: {written}"
    if command == "draft":
        path += f"{pair.state('clone-id').decode('ascii')[:6]}-2.md"
    if command != "move":  # a registry's files are moved before its configuration is written
        assert files(pair.clone) == before
    assert result.code == 2, result.out
    return result.error(), path


@pytest.mark.parametrize("command,fault", [*((command, "ENOSPC") for command in COMMANDS),
                                           ("fix", "EDQUOT"),
                                           *(pytest.param("fix", fault, marks=on_windows) for fault in WINDOWS)])
def test_a_write_with_no_room_is_refused_as_a_limit_and_names_its_file(copy, command, fault):
    # refs: AC-632
    error, path = refused(copy, command, fault)
    assert (error["code"], error["location"]) == ("E-ENGINE-EXHAUSTED", "engine"), error
    assert error["message"] == "the disk has no room for a file the request writes"
    assert error["expected"] == "room for the whole file"
    assert error["found"].startswith(f"{path}: ") and f"({SAID.get(fault, fault)}), while " in error["found"], error["found"]
    assert error["next"] == (f"free space on the disk that holds {path}, then read the state before sending it again: "
                             "tessr status && git status")


@each_command
def test_a_write_that_fails_for_another_reason_stays_a_failure_and_names_its_file(copy, command):
    # refs: AC-632
    error, path = refused(copy, command, "EIO")
    assert error["code"] == "E-ENGINE-INTERNAL", error
    assert path in error["found"].replace("\\\\", "/") and os.strerror(errno.EIO) in error["found"], error["found"]


def test_a_fix_with_room_for_one_file_of_two_leaves_each_whole_and_finishes_once_there_is_room(copy):
    # refs: AC-632
    control = copy()
    control.faults.arm(control.clone, name=STALE)
    assert control.run("fix").code == 0
    first, second = [path.rsplit("/", 1)[-1] for step, path in control.faults.steps() if step == PUBLISH]
    fixed = files(control.clone)
    control.end()
    pair = copy()
    before = files(pair.clone)
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name=second)
    stopped = pair.run("fix", "--json")
    assert pair.faults.fired()
    assert files(pair.clone) == {**before, first: fixed[first]}
    assert stopped.code == 2 and stopped.error()["code"] == "E-ENGINE-EXHAUSTED", stopped.out
    pair.faults.disarm()
    assert pair.run("fix").code == 0 and files(pair.clone) == fixed


@pytest.mark.parametrize("error", ["ENOSPC", "EIO"])
def test_a_read_whose_index_records_cannot_be_written_answers_as_without_a_failure(copy, error):
    # refs: AC-632
    pair, wrong = copy(), []
    index = pair.clone / ".git/tessera/index"

    def cold(*argv: str):
        assert pair.run("system", "engine", "stop").code == 0
        removed(index)
        return pair.run(*argv)

    for argv in (("check",), ("status",), ("brief", "DEC-1")):
        pair.faults.disarm()
        expected = cold(*argv)
        assert files(index), f"{argv} writes no index record"
        pair.faults.arm(index, error, WRITE, PUBLISH)
        got = cold(*argv)
        assert pair.faults.fired(), pair.faults.steps()
        if got != expected:
            wrong.append(f"{argv}: {got} for {expected}")
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("held", [True, False], ids=["holds-its-files", "holds-none"])
def test_a_command_whose_engine_has_no_room_to_start_says_so_at_once(copy, held):
    # refs: AC-632
    """Every file under `.git/tessera/` is refused its room, in the client and in the engine: `clone-id`, the lock, the
    log and `engine.json` among them, those the clone does not hold yet."""
    pair = without_engine(copy, () if held else ENGINE_FILES)
    pair.faults.arm(pair.clone / ".git/tessera", "ENOSPC", CREATE, WRITE)
    refused, took = timed(pair, "status", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    assert refused.code == 2 and refused.error()["code"] == "E-ENGINE-EXHAUSTED", refused.out
    error = refused.error()
    path = error["found"].split(": ", 1)[0]
    folder = (pair.clone / ".git/tessera").as_posix()
    assert path.startswith((".git/tessera/", f"{folder}/")) and not temporary(path), error
    assert "(ENOSPC)" in error["found"] and \
        error["found"].endswith("before the request was sent, which changed nothing"), error
    assert error["next"] == f"free space on the disk that holds {path}, then send the request again"
    assert took < 5, f"{took:.1f} s"
    assert not Client(pair.clone).engine_running() and pair.state("engine.json") is None
    pair.faults.disarm()
    assert pair.run("status").code == 0


def test_a_command_that_cannot_write_the_clone_id_says_so_at_once(copy):
    # refs: AC-632
    pair = without_engine(copy, ("clone-id",))
    pair.faults.arm(pair.clone, "EIO", WRITE, name="clone-id")
    refused, took = timed(pair, "status", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    assert refused.code == 2 and "Traceback" not in refused.out + refused.err, refused
    error = refused.error()
    assert (error["code"], error["location"]) == ("E-ENGINE-UNREACHABLE", ".git/tessera/clone-id"), error
    assert os.strerror(errno.EIO) in error["found"], error
    assert error["next"] == "repair the disk that holds .git/tessera/clone-id, then run the command again"
    assert took < 5, f"{took:.1f} s"
    pair.faults.disarm()
    assert pair.run("status").code == 0


ENGINE_FILES = ("clone-id", "engine.lock", "engine.log")


def without_engine(copy, absent: tuple[str, ...]):
    """A copy that ran a command, its engine stopped, the files `absent` of its own state deleted."""
    pair = copy()
    assert pair.run("status").code == 0 and pair.run("system", "engine", "stop").code == 0
    assert all(pair.state(name) is not None for name in ENGINE_FILES)
    for name in absent:
        (pair.clone / ".git/tessera" / name).unlink()
    return pair


def timed(pair, *argv: str):
    """The command's result, and the seconds it took."""
    began = time.monotonic()
    result = pair.run(*argv)
    return result, time.monotonic() - began
