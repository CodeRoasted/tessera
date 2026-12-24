"""A command on a full disk: exit 0 only with every byte written, else a refusal that names the file, says what happened
and what was already done, and leaves every file as it was."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

from support.smalldisk import BLOCK, mounts, small_disk
from support.world import Result, local_repo_with, padded_storage, run_bounded, write_lf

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
WIP = """\
schema = 15

[project]
name = "full"

[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
{form}
"""
TABLES = {"id": ("ID | Work", "WIP-1 | Hello", 'column = "ID"\nkey = "id"\ntitle_column = "Work"'),
          "text": ("Work | State", "Hello | ", 'column = "Work"\nkey = "text"')}
"""By the key of a table's rows: its columns, the row a mint of "Hello" writes, and its form in the configuration."""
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
    return error


def no_room(error: dict[str, str], path: str, verb: str) -> bool:
    """The refusal of a disk with no room for `path`, met while `verb` ran: word for word."""
    return error == {
        **error, "code": "E-ENGINE-EXHAUSTED", "location": "engine",
        "message": "the disk has no room for a file the request writes", "expected": "room for the whole file",
        "found": f"{path}: {NO_ROOM}, while {verb} ran (its effect may be partial)",
        "next": f"free space on the disk that holds {path}, then read the state before sending it again: tessr status && "
                "git status"}


@on_a_small_disk
@pytest.mark.parametrize("blocks", range(0, 9))
def test_fix_leaves_a_document_whole_whatever_room_is_left(disk, blocks):
    before = files(disk.tree)
    disk.leave(blocks * BLOCK)
    error = refusal(disk.tessr("fix", "--json"))
    after = files(disk.tree)
    assert after["notes.md"] == before["notes.md"] and after.keys() == before.keys(), after
    path = "notes.md" if blocks else "a.md"
    assert no_room(error, path, "fix"), error
    disk.empty()
    done = disk.tessr("fix", "--json")
    assert done.code == 0 and (disk.tree / "notes.md").read_text("utf-8") == STALE.replace("DEC-001", "DEC-1"), done.out


@on_a_small_disk
def test_a_disk_mounted_read_only_is_named(disk):
    before = files(disk.tree)
    done = disk.run("mount", "-o", "remount,bind,ro", str(disk.at))
    assert done.returncode == 0, done.stderr
    error = refusal(disk.tessr("fix", "--json"))
    assert error["code"] == "E-ENGINE-INTERNAL", error
    assert "Read-only file system" in error["found"] and f"{disk.at}/tree/a.md'" in error["found"], error
    assert files(disk.tree) == before


@on_a_small_disk
def test_a_mint_into_a_file_registry_keeps_the_file_and_says_what_is_granted(disk):
    before = files(disk.tree)
    disk.leave(5 * BLOCK)
    error = refusal(disk.tessr("mint", "log", "Hello", "--json"))
    assert files(disk.tree) == before
    assert (error["location"], error["found"]) == ("docs/log.md", NO_ROOM), error
    assert error["message"] == "LOG-1 is granted, and docs/log.md could not be written", error
    assert error["expected"] == 'in docs/log.md, the row "## LOG-1 — Hello"', error
    assert error["next"] == "fix the cause, then write the row expected above in docs/log.md by hand", error


@on_a_small_disk
@pytest.mark.parametrize("key", TABLES)
def test_a_mint_into_a_table_keeps_the_file_and_gives_the_row_to_write(world, key):
    columns, cells, form = TABLES[key]
    table = f"# Work\n\n| {columns} |\n|---|---|\n\n{WORDS}"
    built = local_repo_with(world, {"docs/wip.md": table}, WIP.format(form=form))
    world.tessr(built, "system", "engine", "stop")
    with small_disk(world, DISK) as disk:
        disk.hold(built)
        before = files(disk.tree)
        disk.leave(5 * BLOCK)
        error = refusal(disk.tessr("mint", "wip", "Hello", "--json"))
        assert files(disk.tree) == before
        assert (error["location"], error["found"]) == ("docs/wip.md", NO_ROOM), error
        assert error["message"] == "WIP-1 is granted, and docs/wip.md could not be written", error
        assert error["expected"] == f'in docs/wip.md, the row "| {cells} |"', error
        assert error["next"] == "fix the cause, then write the row expected above in docs/wip.md by hand", error


@on_a_small_disk
def test_a_mint_whose_entry_does_not_fit_leaves_no_file_and_its_next_finishes_it(disk):
    before = files(disk.tree)
    disk.leave(0)
    error = refusal(disk.tessr("mint", "dec", "Second", "--json"))
    assert files(disk.tree) == before
    path = "docs/dec/DEC-002.md"
    assert error["message"] == f"DEC-2 is granted, and {path} could not be written" and error["found"] == NO_ROOM, error
    assert error["next"] == f"fix the cause, then write {path} by hand with the first line expected above", error
    line = re.fullmatch(f'a file at {path} whose first line is "(.+)"', error["expected"])[1]
    disk.empty()
    write_lf(disk.tree / path, f"{line}\n")
    disk.git("add", path)
    judged = disk.tessr("check", "--json")
    assert [found for found in judged.json()["errors"] if "DEC-2" in json.dumps(found)] == [], judged.out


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
    assert no_room(error, ".tessera/registries.toml", "move"), error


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
    assert path in error["message"] and NO_ROOM in error["found"] and error["next"].endswith(": tessr draft stop --plan"), error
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
    assert no_room(error, ".tessera/moves", "retire"), error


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
    assert "File too large" in error["found"] and (path or draft) in json.dumps(error), error
