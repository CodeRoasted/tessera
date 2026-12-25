"""A folder of hooks that cannot be made, read or written is refused by its path, its cause and what to do, before any
file is written where it can be known before."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.linked import outcome, stranger
from support.world import write_lf

DECLARED = """
[registries.more]
prefix = "MORE"
title = "More"
counter_start = 1

[registries.more.storage]
kind = "directory"
path = "docs/more"
"""
NEXT = "git config --show-origin core.hooksPath"


def refused(result, folder: str, cause: str) -> bool:
    return (result.code == 1 and f"error[E-CONVERGE-PATH]: {folder}: " in result.err and cause in result.err
            and NEXT in result.err and "Traceback" not in result.err)


def written(world, repo) -> dict[str, bytes | str]:
    """Every file of the clone that is no copy of Tessera's or of git's objects, and every ref."""
    kept = {path.relative_to(repo).as_posix(): path.read_bytes() for path in repo.rglob("*") if path.is_file()}
    return {**{name: text for name, text in kept.items() if not name.startswith((".git/tessera/", ".git/objects/", ".git/index"))},
            "refs": world.git(repo, "for-each-ref")}


@pytest.mark.parametrize("command", [("setup", "hooks"), ("init",)])
def test_a_folder_below_a_file_is_refused_before_anything_is_written(world, command):
    """In a clone nobody set up, where each command has something to write: the same run writes once the folder is named
    otherwise."""
    clone = stranger(world)
    clone.commit()
    world.git(clone.path, "push", "-q", "origin", "HEAD:main")
    fresh = world.clone(Path(world.git(clone.path, "remote", "get-url", "origin")), "fresh")
    config = fresh / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + DECLARED)
    write_lf(fresh / "plain.md", "# Plain\n")
    world.git(fresh, "config", "core.hooksPath", "plain.md/hooks")
    before = written(world, fresh)
    result = world.tessr(fresh, *command)
    assert refused(result, "plain.md/hooks", "plain.md: "), outcome(result)
    assert written(world, fresh) == before
    world.git(fresh, "config", "core.hooksPath", ".git/hooks")
    again = world.tessr(fresh, *command)
    now = written(world, fresh)
    assert again.code == 0 and {name for name in now if now[name] != before.get(name)} >= {".git/hooks/pre-commit", ".git/config"}, outcome(again)
    assert command != ("init",) or (fresh / "docs/more").is_dir(), "the premise: init has a folder to make"


@pytest.mark.skipif(sys.platform != "win32", reason="drives and shares are Windows's")
@pytest.mark.parametrize("folder", ["Q:/hooks", "//server.invalid/share/hooks"])
def test_a_folder_on_an_absent_drive_or_an_unreachable_share_is_refused(world, folder):
    clone = stranger(world)
    world.git(clone.path, "config", "core.hooksPath", folder)
    result = clone.run("setup", "hooks")
    assert refused(result, folder, "found "), outcome(result)


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account enters every folder")
@pytest.mark.parametrize("mode", [0o000, 0o500])
@pytest.mark.parametrize("made", [False, True], ids=["to make in it", "there"])
def test_a_folder_that_the_account_may_not_read_or_write_is_refused(world, mode, made):
    clone = stranger(world)
    shut = clone.path.parent / "shut"
    shut.mkdir()
    folder = shut if made else shut / "hooks"
    world.git(clone.path, "config", "core.hooksPath", str(folder))
    shut.chmod(mode)
    try:
        result = clone.run("setup", "hooks")
        assert refused(result, folder.as_posix(), "(EACCES)"), outcome(result)
    finally:
        shut.chmod(0o755)
    again = clone.run("setup", "hooks")
    assert again.code == 0 and (folder / "pre-commit").is_file(), outcome(again)


UNREAD = pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account reads every file")


@UNREAD
@pytest.mark.parametrize("word", [("mint", "dec", "A second"), ("setup", "agents")])
def test_a_command_that_wrote_exits_0_beside_a_hook_that_the_account_cannot_read(world, word):
    # refs: AC-303
    clone = stranger(world)
    assert clone.run("setup", "hooks").code == 0
    hook = clone.path / ".git/hooks/pre-commit"
    (hook.parent / "post-rewrite").unlink()  # as an earlier build left the clone: the hook is read to say so
    hook.chmod(0)
    result = clone.run(*word)
    assert (result.code, result.err) == (0, ""), outcome(result)
    assert result.out, "the premise: it did its work"


@UNREAD
@pytest.mark.parametrize("closed", ["folder", "folder to write in", "hook"])
def test_a_clear_is_refused_before_it_writes_where_the_hooks_are_closed_to_the_account(world, closed):
    # refs: AC-354
    clone = stranger(world)
    clone.commit()
    folder = clone.path.parent / "shut"
    world.git(clone.path, "config", "core.hooksPath", str(folder))
    assert clone.run("setup", "hooks").code == 0
    digest = clone.run("setup", "clear", "--plan").out.split("\ndigest ")[1].split()[0]
    before = written(world, clone.path)
    place, mode = (folder / "pre-commit", 0) if closed == "hook" else (folder, 0 if closed == "folder" else 0o500)
    place.chmod(mode)
    try:
        for asked in (("--plan",), ("--confirm", clone.path.name, "--digest", digest)):
            result = clone.run("setup", "clear", *asked)
            assert refused(result, folder.as_posix(), "(EACCES)"), outcome(result)
        assert written(world, clone.path) == before
    finally:
        place.chmod(0o755)
    again = clone.run("setup", "clear", "--confirm", clone.path.name, "--digest", digest)
    assert again.code == 0 and not list(folder.iterdir()), outcome(again)


HOOKS = ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite")


@UNREAD
@pytest.mark.parametrize("closed", HOOKS[1:])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="setup hooks writes each hook before it reads the next one")
def test_setup_hooks_writes_none_where_the_account_cannot_read_one(world, closed):
    # refs: AC-320
    clone = stranger(world)
    folder = clone.path / ".git/hooks"
    for hook in HOOKS:
        (folder / hook).unlink(missing_ok=True)
    write_lf(folder / closed, "#!/bin/sh\nexit 0\n")
    (folder / closed).chmod(0)
    result = clone.run("setup", "hooks")
    assert refused(result, ".git/hooks", f"{closed}: Permission denied (EACCES)"), outcome(result)
    assert [hook for hook in HOOKS if (folder / hook).exists()] == [closed], "hooks written before the refusal"


@pytest.mark.parametrize("name", HOOKS)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a folder at the name of a hook ends in a traceback")
def test_a_folder_that_has_the_name_of_a_hook_is_no_defect_of_tessera(world, name):
    # refs: AC-320
    clone = stranger(world)
    hook = clone.path / ".git/hooks" / name
    hook.unlink(missing_ok=True)
    hook.mkdir()
    result = clone.run("setup", "hooks")
    assert "Traceback" not in result.err and "E-ENGINE-INTERNAL" not in result.err, outcome(result)
    assert hook.is_dir(), "it is the account's own"
