"""A deletion of Tessera's own scratch never decides an answer (`runtime.discard`), and nothing else can be given to it."""

from __future__ import annotations

import errno
import os
import shutil
from pathlib import Path

import pytest

from support.catfile import decisions, plumbing
from support.world import SRC, path_first, write_sitecustomize
from tessr.foundation import deal, gitio, objectview, runtime
from tessr.foundation.gitio import Git
from tessr.foundation.runtime import Scratch, discard, temporary_name


@pytest.fixture
def held(monkeypatch) -> list[str]:
    """Every deletion is refused, as Windows refuses what another process holds, and the wait for it costs no time."""
    refused: list[str] = []

    def delete(path, *args, ignore_errors=False, **kwargs):
        refused.append(str(path))
        if not ignore_errors:
            raise PermissionError(errno.EACCES, "held by another process", str(path))

    monkeypatch.setattr(os, "unlink", delete)
    monkeypatch.setattr(shutil, "rmtree", delete)
    monkeypatch.setattr(runtime, "RETRY_SECONDS", 0)
    return refused


@pytest.mark.parametrize("wait", [True, False])
@pytest.mark.parametrize("folder", [True, False])
def test_scratch_that_stays_held_is_left_and_told_to_the_log(tmp_path, monkeypatch, held, folder, wait):
    path = temporary_name(tmp_path / "record.json")
    path.mkdir() if folder else path.write_bytes(b"")
    told: list[str] = []
    monkeypatch.setattr(runtime, "LEFT_TOLD", [told.append])
    discard(Scratch(path), wait)
    assert held and len(told) == 1 and str(path) in told[0], (held, told)


def test_a_log_that_cannot_be_written_is_no_refusal_either(tmp_path, monkeypatch, held):
    path = temporary_name(tmp_path / "record.json")
    path.write_bytes(b"")

    def full(line: str) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(runtime, "LEFT_TOLD", [full])
    discard(Scratch(path))
    assert held


@pytest.mark.parametrize("name", ["engine.json", "engine.lock", "pub.git", "pub.git.unread", "shallow.lock", "doors.json",
                                  "decision.md", "view", "index", "v1.2.3", ".mailmap", "HEAD",
                                  "pack-ab.promisor", "high-water.json", "PRUNED", ".notes.tmp.md", "tessr-notes"])
def test_what_a_command_promises_to_delete_is_no_scratch(tmp_path, name):
    with pytest.raises(deal.ContractError):
        Scratch(tmp_path / name)


def test_an_object_that_another_writer_stored_first_is_stored_while_the_spare_copy_stays_held(world, monkeypatch):
    git = Git(world.from_template("clone", "ac306-decisions", decisions))
    real = os.replace

    def taken(source, target, **kwargs):
        if Path(target).parent.parent.name != "objects":
            return real(source, target, **kwargs)
        shutil.copyfile(source, target)
        raise PermissionError(errno.EACCES, "a read-only file stands there", str(target))

    oid = git.object_oid("blob", b"hello")
    with monkeypatch.context() as patched:
        patched.setattr(runtime, "RETRY_SECONDS", 0)
        patched.setattr(os, "replace", taken)
        patched.setattr(os, "unlink", lambda path, **_: (_ for _ in ()).throw(PermissionError(errno.EACCES, "held", str(path))))
        assert git.write_object("blob", b"hello") == oid
    assert git.objects([oid])[0][2] == b"hello"


def test_each_lacking_object_is_read_while_the_folder_of_the_fetch_before_it_stays_held(world, held):
    """A partial clone: each of two files is fetched once it is read, by one thread, whose folders have one name."""
    full = world.root / "full"
    world.git(world.root, "init", "-q", str(full))
    for name in ("a", "b"):
        (full / name).write_bytes(name.encode() * 9)
    world.commit_all(full, "two files")
    for setting in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        world.git(full, "config", setting, "true")
    world.git(world.root, "clone", "-q", "--no-checkout", "--filter=blob:none", full.as_uri(), "partial")
    partial = world.root / "partial"
    commit = plumbing(world, partial, "rev-parse", "HEAD")
    for name in ("a", "b"):
        (found,) = gitio.serve(lambda: Git(partial).objects([f"{commit}:{name}"]))
        assert found[2] == name.encode() * 9
    assert any(Path(path).name.startswith(".fetch.") for path in held), held


def test_a_view_that_can_neither_be_deleted_nor_put_aside_is_refused_aloud(tmp_path, monkeypatch, held):
    """A view half deleted would be read as whole: one without its `grafts` gives another history."""
    view = tmp_path.joinpath(*objectview.FOLDER, "one")
    view.mkdir(parents=True)

    def refused(source, target, **kwargs):
        raise PermissionError(errno.EACCES, "held by another process", str(source))

    monkeypatch.setattr(os, "replace", refused)
    with pytest.raises(PermissionError):
        objectview.clear(tmp_path)


SWEEP_SHIM = """import os

_unlink = os.unlink


def _held(path, *args, **kwargs):
    if os.path.basename(path) == ".left.tmp":
        raise PermissionError(13, "held by another process", str(path))
    return _unlink(path, *args, **kwargs)


os.unlink = _held
"""


def test_an_engine_starts_while_a_temporary_file_of_an_ended_one_stays_held(world, tmp_path):
    clone = world.from_template("clone", "ac306-decisions", decisions)
    plain = world.tessr(clone, "check")
    world.tessr(clone, "system", "engine", "stop")
    (root,) = [path for path in (clone / ".git/tessera/index").iterdir() if path.is_dir()]
    kind = next(path for path in root.iterdir() if path.is_dir())
    others = [root / ".a.tmp", root / ".z.tmp", kind / ".a.tmp"]
    for path in (root / ".left.tmp", kind / ".left.tmp", *others):
        path.write_bytes(b"")
    write_sitecustomize(tmp_path / "held", SWEEP_SHIM)
    found = world.tessr(clone, "check", env={"PYTHONPATH": path_first(tmp_path / "held", str(SRC))})
    assert (found.code, found.out) == (plain.code, plain.out), found
    assert ".left.tmp" in (clone / ".git/tessera/engine.log").read_text("utf-8")
    assert not [path for path in others if path.exists()], "one held file leaves the others unswept"
