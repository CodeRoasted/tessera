"""A `tessr registry move` that the system stops half-way, or whose files are not all plain ones: every file is where it
was, or named with where it is; the refusal is the system's and no defect of Tessera's; and git's record of each file goes
with it."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.landedrepo import write
from support.leading import DEC, changed, held, landing_place
from support.linked import Clone, outcome
from support.world import SYMLINKS, Result, World, write_sitecustomize

NEW, THIRD = "docs/new", f"{DEC}/DEC-003-third.md"
MOVE = ("registry", "move", "dec", "--path", NEW)
PICTURE, DEEP = f"{DEC}/picture.bin", f"{DEC}/deep/note.txt"
FILES = {THIRD: "# Third\n", PICTURE: b"\0\1", DEEP: "Deep.\n"}
CLOSED = pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="no mode closes a folder to this account")


def tree(clone: Clone) -> dict[str, object]:
    return held(clone.path / "docs")


def files(found: dict[str, object]) -> dict[str, object]:
    return {name: what for name, what in found.items() if what is not True}


def status(clone: Clone) -> str:
    return clone.world.git(clone.path, "status", "--porcelain", "-uall")


def refusal(result: Result) -> dict:
    """The one error of `result`, which is no defect of Tessera's."""
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    assert (result.code != 0, error["code"] != "E-ENGINE-INTERNAL", "report" in error["next"]) == (True, True, False), error
    return error


# -- a refusal of the system -------------------------------------------------------------------------------------------

def a_closed_target(clone: Clone) -> Path:
    (clone.path / NEW).mkdir()
    return clone.path / NEW


def a_closed_source(clone: Clone) -> Path:
    return (clone.path / DEEP).parent


@CLOSED
@pytest.mark.parametrize("folder", [a_closed_target, a_closed_source])
def test_a_folder_closed_to_the_account_stops_the_move_with_the_words_of_the_system(world, folder):
    clone = landing_place(world, FILES)
    closed = folder(clone)
    before = files(tree(clone)), status(clone)
    closed.chmod(0o555)
    try:
        ran = clone.run(*MOVE, "--json")
    finally:
        closed.chmod(0o755)
    assert (files(tree(clone)), status(clone)) == before, outcome(ran)
    assert "Permission denied" in refusal(ran)["found"], outcome(ran)


def test_a_file_in_the_place_of_a_folder_of_the_target_stops_the_move_before_any_file(world):
    clone = landing_place(world, FILES)
    write(clone.path, {f"{NEW}/deep": "A file.\n"})
    before = tree(clone), status(clone)
    ran = clone.run(*MOVE, "--json")
    assert (tree(clone), status(clone)) == before, outcome(ran)
    assert f"{NEW}/deep" in str(refusal(ran)), outcome(ran)


def test_a_document_that_a_sparse_checkout_leaves_out_stops_the_move_before_any_file(world):
    clone = landing_place(world, FILES)
    world.git(clone.path, "sparse-checkout", "set", "--no-cone", "/*", f"!/{DEC}/deep/")
    assert not (clone.path / DEEP).exists()
    before = tree(clone), status(clone)
    ran = clone.run(*MOVE, "--json")
    assert (tree(clone), status(clone)) == before, outcome(ran)
    assert DEEP in str(refusal(ran)), outcome(ran)


# -- a step that fails --------------------------------------------------------------------------------------------------

STEPS = """
import os as _os
_seen = {{}}
def _step(real):
    def step(source, target, **options):
        name = _os.path.basename(_os.fsdecode(target))
        _seen[name] = _seen.get(name, 0) + 1
        if (name, _seen[name]) in {refused!r}:
            raise OSError(5, "Input/output error", target)
        if (name, _seen[name]) == ({trigger!r}, 1) and {appears!r}:
            with open({appears!r}, "xb") as file:
                file.write(b"Another program's text.\\n")
        return real(source, target, **options)
    return step
_os.replace, _os.rename = _step(_os.replace), _step(_os.rename)
"""
"""A `sitecustomize` that refuses the n-th rename to a name, for each `(name, n)` of `refused`, and puts another program's
file at `appears` just before the first rename to `trigger`."""


def stopping(clone: Clone, *refused: tuple[str, int], trigger: str = "", appears: Path | None = None) -> None:
    clone.run("system", "engine", "stop")
    write_sitecustomize(clone.world.root / "engine-starts-shim", STEPS.format(
        refused=refused, trigger=trigger, appears=str(appears) if appears is not None else ""))


FIRST, SECOND, LAST = "DEC-001-first.md", "DEC-002-second.md", "picture.bin"


def test_a_step_that_fails_puts_every_file_back_and_leaves_no_folder(world):
    clone = landing_place(world, FILES)
    before = tree(clone), status(clone)
    stopping(clone, (LAST, 1))
    ran = clone.run(*MOVE, "--json")
    assert changed(files(before[0]), files(tree(clone))) == [], outcome(ran)
    assert (changed(before[0], tree(clone)), status(clone)) == ([], before[1]), outcome(ran)
    assert "Input/output error" in refusal(ran)["found"], outcome(ran)


def test_an_index_that_git_cannot_write_puts_every_file_back(world):
    clone = landing_place(world, FILES)
    before = tree(clone), status(clone)
    lock = clone.path / ".git/index.lock"
    lock.write_bytes(b"")
    ran = clone.run(*MOVE, "--json")
    lock.unlink()
    assert (changed(before[0], tree(clone)), status(clone)) == ([], before[1]), outcome(ran)
    assert "index.lock" in str(refusal(ran)), outcome(ran)


def test_a_file_that_cannot_be_put_back_is_named_with_where_it_is(world):
    clone = landing_place(world, FILES)
    before = files(tree(clone))
    stopping(clone, (LAST, 1), (FIRST, 2))
    ran = clone.run(*MOVE, "--json")
    assert changed(before, files(tree(clone))) == [f"dec/{FIRST}", f"new/{FIRST}"], outcome(ran)
    said = str(refusal(ran))
    assert (f"{NEW}/{FIRST}" in said, SECOND in said) == (True, False), said


def test_a_file_that_appears_at_the_target_meanwhile_is_never_replaced(world):
    clone = landing_place(world, FILES)
    appears = clone.path / NEW / SECOND
    before = files(tree(clone))
    stopping(clone, trigger=FIRST, appears=appears)
    ran = clone.run(*MOVE, "--json")
    assert appears.read_bytes() == b"Another program's text.\n", outcome(ran)
    assert changed(before, files(tree(clone))) == [f"new/{SECOND}"], outcome(ran)
    assert f"{NEW}/{SECOND}" in str(refusal(ran)), outcome(ran)


# -- what git records of a file ----------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such mode")
def test_a_file_that_runs_still_runs_once_moved(world):
    clone = landing_place(world, FILES)
    (clone.path / PICTURE).chmod(0o755)
    clone.commit()
    ran = clone.run(*MOVE)
    assert ran.code == 0, outcome(ran)
    assert world.git(clone.path, "ls-files", "-s", f"{NEW}/picture.bin").startswith("100755 "), outcome(ran)
    assert ((clone.path / NEW / "picture.bin").stat().st_mode & 0o777, world.git(clone.path, "diff", "--name-only")) == \
        (0o755, "")


@SYMLINKS
def test_a_link_beside_the_documents_is_moved_as_the_link_it_is(world):
    clone = landing_place(world, FILES)
    clone.link(f"{DEC}/again.txt", "picture.bin")
    clone.commit()
    ran = clone.run(*MOVE)
    assert (ran.code, os.readlink(clone.path / NEW / "again.txt")) == (0, "picture.bin"), outcome(ran)
    assert world.git(clone.path, "ls-files", "-s", f"{NEW}/again.txt").startswith("120000 ")


def with_a_submodule(world: World) -> Clone:
    clone = landing_place(world, FILES)
    other = world.repo("other")
    write(other, {"a.txt": "A\n"})
    world.commit_all(other, "a file")
    world.git(clone.path, "submodule", "add", "-q", str(other), f"{DEC}/module")
    clone.commit()
    return clone


def test_a_submodule_beside_the_documents_is_moved_as_git_moves_one(world):
    clone = with_a_submodule(world)
    was = world.git(clone.path, "rev-parse", f"HEAD:{DEC}/module")
    ran = clone.run(*MOVE)
    assert ran.code == 0, outcome(ran)
    assert world.git(clone.path, "config", "-f", ".gitmodules", "--get-regexp", r"\.path$").split()[-1] == f"{NEW}/module"
    assert world.git(clone.path, "ls-files", "-s", f"{NEW}/module").split()[:2] == ["160000", was]
    assert f" {was} {NEW}/module" in " " + world.git(clone.path, "submodule", "status"), outcome(ran)
    assert world.git(clone.path / NEW / "module", "rev-parse", "HEAD") == was
    assert world.git(clone.path, "diff", "--name-only") == ""


@pytest.mark.parametrize("flag, letter", [("--assume-unchanged", "h"), ("--skip-worktree", "S")])
def test_a_file_that_git_is_told_not_to_look_at_keeps_that_or_stops_the_move(world, flag, letter):
    clone = landing_place(world, FILES)
    world.git(clone.path, "update-index", flag, PICTURE)
    (clone.path / PICTURE).write_bytes(b"edited on purpose\n")
    before = tree(clone), status(clone)
    ran = clone.run(*MOVE, "--json")
    if ran.code != 0:
        assert (tree(clone), status(clone), PICTURE in str(refusal(ran))) == (*before, True), outcome(ran)
        return
    assert (clone.path / NEW / "picture.bin").read_bytes() == b"edited on purpose\n"
    assert world.git(clone.path, "ls-files", "-v", f"{NEW}/picture.bin") == f"{letter} {NEW}/picture.bin", status(clone)
