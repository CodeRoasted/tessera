"""A command on a full disk: exit 0 only with every byte written, else a refusal that names the file, says what happened
and what was already done, and leaves every file as it was."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

from support.serving import serve_in_thread
from support.smalldisk import BLOCK, mounts, small_disk
from support.world import Result, local_repo_with, padded_storage, run_bounded
from tessr.doors.client import Client
from tessr.foundation.runtime import Runtime, unwritten

on_a_small_disk = pytest.mark.skipif(not mounts(), reason="this machine mounts no file system without a privilege")
limits_a_file = pytest.mark.skipif(os.name == "nt", reason="Windows sets no limit on a file's size")

REGISTRIES = padded_storage("""\
schema = 15

[project]
name = "full"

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
""", "docs/dec", 3)
WORDS = "".join(f"Line {number} of the user's own words, which no command may lose.\n" for number in range(600))
STALE = f"# Notes\n\nSee DEC-001.\n\n{WORDS}"
LOG = f"# Log\n\n{WORDS}"
DISK = 1024 * 1024


NO_ROOM = "No space left on device (ENOSPC)"


@pytest.fixture
def repo(world) -> Path:
    built = local_repo_with(world, {"docs/dec/DEC-001.md": "# DEC-1 — First\n\nText.\n", "docs/log.md": LOG,
                                    "src/keep.txt": "kept\n"}, REGISTRIES, adopt=("docs/dec",))
    (built / "a.md").write_bytes(b"See DEC-001.\n")
    (built / "notes.md").write_bytes(STALE.encode("utf-8"))
    world.git(built, "add", "a.md", "notes.md")
    world.tessr(built, "system", "engine", "stop")
    return built


@pytest.fixture
def disk(world, repo):
    with small_disk(world, DISK) as held:
        held.hold(repo)
        yield held


def files(tree: Path) -> dict[str, str]:
    return {path.relative_to(tree).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(tree.rglob("*")) if path.is_file() and ".git" not in path.relative_to(tree).parts}


def refusal(done: Result) -> dict[str, str]:
    assert done.code != 0, f"exit 0: {done.out}"
    error = json.loads(done.out)["error"]
    assert error["code"] != "E-ENGINE-INTERNAL", error
    return error


@on_a_small_disk
@pytest.mark.parametrize("blocks", range(0, 9))
def test_fix_leaves_a_document_whole_whatever_room_is_left(disk, blocks):
    before = files(disk.tree)
    disk.leave(blocks * BLOCK)
    error = refusal(disk.tessr("fix", "--json"))
    after = files(disk.tree)
    assert after["notes.md"] == before["notes.md"] and after.keys() == before.keys(), after
    assert NO_ROOM in error["found"], error
    if blocks:
        assert error["location"] == "notes.md" and "already written: a.md" in error["found"], error
    disk.empty()
    done = disk.tessr("fix", "--json")
    assert done.code == 0 and (disk.tree / "notes.md").read_text("utf-8") == STALE.replace("DEC-001", "DEC-1"), done.out


@on_a_small_disk
def test_a_disk_mounted_read_only_is_named(disk):
    before = files(disk.tree)
    done = disk.run("mount", "-o", "remount,bind,ro", str(disk.at))
    assert done.returncode == 0, done.stderr
    error = refusal(disk.tessr("fix", "--json"))
    assert error["location"] == "a.md" and "Read-only file system (EROFS)" in error["found"], error
    assert files(disk.tree) == before


@on_a_small_disk
def test_a_mint_into_a_file_registry_keeps_the_file_and_says_what_is_granted(disk):
    before = files(disk.tree)
    disk.leave(5 * BLOCK)
    error = refusal(disk.tessr("mint", "log", "Hello", "--json"))
    assert files(disk.tree) == before
    assert error["location"] == "docs/log.md" and NO_ROOM in error["found"], error
    assert "LOG-1 is granted" in error["message"] and "write it in docs/log.md" in error["next"], error


@on_a_small_disk
def test_a_mint_whose_entry_does_not_fit_leaves_no_file_and_its_next_finishes_it(disk):
    before = files(disk.tree)
    disk.leave(0)
    error = refusal(disk.tessr("mint", "dec", "Second", "--json"))
    assert files(disk.tree) == before
    assert "DEC-2 is granted" in error["message"], error
    path = re.search(r"write it in (\S+) under its title, (.+?); if you do not", error["next"])
    disk.empty()
    (disk.tree / path[1]).write_text(f"# DEC-2 — {json.loads(path[2])}\n", "utf-8")
    disk.git("add", path[1])
    judged = disk.tessr("check", "--json")
    assert [found for found in judged.json()["errors"] if "DEC-2" in json.dumps(found)] == [], judged.out


@on_a_small_disk
def test_a_mint_whose_entry_does_not_fit_can_be_ended_as_its_next_says(disk):
    disk.leave(0)
    error = refusal(disk.tessr("mint", "dec", "Second", "--json"))
    disk.empty()
    done = disk.tessr(*error["next"].rsplit(": tessr ", 1)[1].split())
    assert done.code == 0, (done.out, done.err)


@on_a_small_disk
def test_a_registry_move_leaves_the_configuration_whole(disk, world, repo):
    config = disk.tree / ".tessera/registries.toml"
    config.write_bytes(config.read_bytes() + b"# a comment of the user's\n" * 800)
    disk.git("add", "-A")
    disk.git("commit", "-qm", "long configuration")
    held = config.read_bytes()
    disk.leave(3 * BLOCK)
    error = refusal(disk.tessr("registry", "move", "dec", "--path", "docs/decisions", "--json"))
    assert config.read_bytes() == held
    assert error["location"] == ".tessera/registries.toml", error
    assert "already written: docs/decisions/DEC-001.md" in error["found"], error


@on_a_small_disk
def test_a_batch_that_fits_in_part_names_every_number_it_granted(disk):
    disk.leave(BLOCK)
    done = disk.tessr("mint", "dec", "Second", "--also", "Third", "--also", "Fourth", "--json")
    assert done.code != 0
    told = json.loads(done.out)["error"]
    assert [error["location"] for error in told] == ["docs/dec/DEC-003.md", "docs/dec/DEC-004.md"], told
    assert "granted and written: DEC-2 in docs/dec/DEC-002.md" in told[-1]["found"], told
    assert (disk.tree / "docs/dec/DEC-002.md").read_text("utf-8").startswith("# DEC-2 — Second\n")


def drafted(disk) -> tuple[str, bytes]:
    done = disk.tessr("mint", "dec", "Long", "--provisional", "--json")
    assert done.code == 0, (done.out, done.err)
    path = done.json()["path"]
    draft = disk.tree / path
    draft.write_bytes(draft.read_bytes() + WORDS.encode("utf-8"))
    return path, draft.read_bytes()


@on_a_small_disk
@pytest.mark.parametrize("blocks", [0, 1, 5, 8])
def test_a_sync_never_loses_a_draft_and_the_next_one_finishes_it(disk, blocks):
    path, text = drafted(disk)
    before = files(disk.tree)
    disk.leave(blocks * BLOCK)
    error = refusal(disk.tessr("sync", "--json"))
    assert files(disk.tree) == before
    assert path in error["message"] and "stay granted" in error["message"] and NO_ROOM in error["found"], error
    disk.empty()
    assert error["next"].endswith(": tessr sync"), error
    done = disk.tessr("sync", "--json")
    assert done.code == 0, done.out
    assert not (disk.tree / path).exists()
    assert (disk.tree / "docs/dec/DEC-002.md").read_bytes().split(b"\n", 1)[1] == text.split(b"\n", 1)[1]


@on_a_small_disk
def test_a_validation_never_loses_a_draft_and_is_finished_as_its_next_says(disk):
    assert disk.tessr("fix").code == 0
    disk.git("add", "-A")
    disk.git("commit", "-qm", "notes")
    disk.git("switch", "-qc", "work")
    assert disk.tessr("draft", "start").code == 0
    path, text = drafted(disk)
    disk.git("add", "-A")
    disk.git("commit", "-qm", "a draft")
    plan = disk.tessr("draft", "stop", "--plan", "--json").json()["sync"]
    before = files(disk.tree)
    disk.leave(5 * BLOCK)
    error = refusal(disk.tessr("draft", "stop", "--digest", plan["digest"], "--json"))
    assert files(disk.tree) == before
    assert path in error["message"] and NO_ROOM in error["found"] and error["next"].endswith(": tessr sync"), error
    disk.empty()
    again = disk.tessr("sync", "--json").json()
    assert "tessr draft stop --digest" in again["next"], again
    done = disk.tessr(*again["next"].rsplit(": tessr ", 1)[1].split())
    assert done.code == 0, (done.out, done.err)
    assert (disk.tree / "docs/dec/DEC-002.md").read_bytes().split(b"\n", 1)[1] == text.split(b"\n", 1)[1]


@on_a_small_disk
def test_a_retirement_drafted_with_no_room_leaves_the_moves_file_as_it_was(disk):
    disk.git("switch", "-qc", "work")
    assert disk.tessr("draft", "start").code == 0
    before = files(disk.tree)
    disk.leave(0)
    error = refusal(disk.tessr("retire", "DEC-1", "--force", "--json"))
    assert files(disk.tree) == before
    assert error["location"] == ".tessera/moves", error


@on_a_small_disk
@pytest.mark.parametrize("blocks", range(0, 32, 3))
def test_a_clone_whole_on_the_full_disk_loses_no_byte_of_a_draft(world, repo, blocks):
    """The clone's own files fill the same disk: whichever write is refused, git's or tessr's, the draft's text is whole
    in one file, and exit 0 says it is under its number."""
    with small_disk(world, 4 * DISK) as disk:
        disk.hold(repo, whole=True)
        path, text = drafted(disk)
        disk.leave(blocks * BLOCK)
        done = disk.tessr("sync", "--json")
        body = text.split(b"\n", 1)[1]
        final = disk.tree / "docs/dec/DEC-002.md"
        held = [file for file in (disk.tree / path, final) if file.exists()]
        assert held and all(file.read_bytes().split(b"\n", 1)[1] == body for file in held), (done, held)
        assert (done.code == 0) == (held == [final]), (done, held)
        disk.empty()
        again = disk.tessr("sync", "--json")
        assert again.code == 0 and final.read_bytes().split(b"\n", 1)[1] == body, (done, again)


def test_a_number_granted_before_a_file_of_the_clone_is_refused_is_told(world, repo, monkeypatch):
    """The mark of the ledger just written is refused, the write that follows the grant: the disk is stood for by the
    refusal itself, since no room can be left for every write but that one."""
    serve_in_thread(world, monkeypatch, repo)
    real = Runtime.set_high_water

    def full(self, registry: str, ledger: str, counter: int) -> None:
        if counter == 2:
            raise unwritten(self.high_water_path, OSError(errno.ENOSPC, os.strerror(errno.ENOSPC)))
        real(self, registry, ledger, counter)

    monkeypatch.setattr(Runtime, "set_high_water", full)
    _, answered = Client(repo).request("POST", "/v1/mint", {"registry": "dec", "title": "Second", "provisional": False,
                                                                   "plan": False})
    error = answered["error"]
    assert error["location"] == ".git/tessera/high-water.json" and "already in the ledger: DEC-2" in error["found"], error


LIMITED = "import resource, runpy, sys; resource.setrlimit(resource.RLIMIT_FSIZE, (20480, resource.RLIM_INFINITY)); " \
          "sys.argv = ['tessr', *sys.argv[1:]]; runpy.run_module('tessr', run_name='__main__', alter_sys=True)"
"""`tessr` under a limit of 20,480 bytes on a file's size, which the engine it starts inherits: it stands for a full disk
on a POSIX machine that mounts none, since the kernel cuts a write at the limit, then refuses the next (`EFBIG`)."""


@limits_a_file
@pytest.mark.parametrize("argv, path", [(("fix",), "notes.md"), (("mint", "log", "Hello"), "docs/log.md"),
                                        (("sync",), None)])
def test_a_write_the_kernel_cuts_short_loses_nothing(world, repo, argv, path):
    draft = None
    if argv == ("sync",):
        draft = world.tessr(repo, "mint", "dec", "Long", "--provisional", "--json").json()["path"]
        with open(repo / draft, "ab") as more:
            more.write(WORDS.encode("utf-8"))
        world.tessr(repo, "system", "engine", "stop")
    before = files(repo)
    ran = run_bounded([sys.executable, "-c", LIMITED, *argv, "--json"], cwd=repo, env=world._recording(world.env),
                      capture_output=True)
    world.tessr(repo, "system", "engine", "stop")
    error = refusal(Result(ran.returncode, ran.stdout.decode("utf-8"), ran.stderr.decode("utf-8")))
    after = files(repo)
    assert after[path or draft] == before[path or draft] and after.keys() == before.keys(), after
    assert "File too large (EFBIG)" in error["found"] and (path or draft) in json.dumps(error), error
