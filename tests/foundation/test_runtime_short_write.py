"""A write the operating system takes only in part, as a nearly full disk does: `os.write` returns fewer bytes than it
was given and raises nothing. A command that rewrites a file must then leave the file whole: the bytes it had, or all
the bytes it was to have.

The engine meets it through a `sitecustomize` whose `os.write` takes half of the bytes, once, on the first write to a
file whose name holds `CUT_ENV`'s text, and leaves the file `MARK_ENV` names once the cut is made: a test that sees no
mark raises `RuntimeError`, as any step of its set-up that fails (`arranging`), never the failure expected. The same results were read with no shim, the clone on a file system of a few KB
free (2026-12-23): `tools/measure/team_search.py`'s `disk` fault."""

from __future__ import annotations

import os

import pytest

from support.arranging import arranging
from support.world import SRC, path_first, write_lf, write_sitecustomize

CUT_ENV = "TESSR_TEST_CUT"
MARK_ENV = "TESSR_TEST_CUT_MADE"
SHORT_WRITE = f'''
import os, sys
if "tessr.engine.engine" in sys.orig_argv and os.environ.get("{CUT_ENV}"):
    _write, _open, _left, _names = os.write, os.open, [1], {{}}
    def _opened(path, flags, *rest, **options):
        fd = _open(path, flags, *rest, **options)
        _names[fd] = os.path.basename(os.fspath(path))
        return fd
    def _short(fd, data):
        if _left[0] and os.environ["{CUT_ENV}"] in _names.get(fd, ""):
            _left[0] = 0
            _taken = _write(fd, bytes(data)[:len(data) // 2])
            os.close(_open(os.environ["{MARK_ENV}"], os.O_WRONLY | os.O_CREAT))
            return _taken
        return _write(fd, data)
    os.open, os.write = _opened, _short
'''
PROSE = "".join(f"Line {number} of the team's notes.\n" for number in range(200))
REASON = "`write_atomic` and `_write_new` ignore the count `os.write` returns, so a short write leaves a cut file"


cut_file = pytest.mark.xfail(strict=True, raises=AssertionError, reason=REASON)


def cut_short(world, clone, name: str, *argv: str):
    """`tessr <argv>` in `clone`, its engine's first write to a file named like `name` cut short, seen to be so."""
    shim, mark = world.root / "short-write", world.root / "cut-made"
    with arranging(f"cutting a write to {name}"):
        world.tessr(clone, "system", "engine", "stop")
        write_sitecustomize(shim, SHORT_WRITE)
        done = world.tessr(clone, *argv, env={"PYTHONPATH": path_first(shim, str(SRC)), CUT_ENV: name,
                                              MARK_ENV: str(mark)})
        assert mark.exists(), f"no write was cut: tessr {argv[0]} exited {done.code}, {done.out}{done.err}"
    return done


def drafted(world):
    """A clone on a branch, its one draft cited by `notes.md`; the draft's file."""
    with arranging("the set-up"):
        clone = world.clone(world.seeded_remote(), "clone")
        world.git(clone, "switch", "-q", "-c", "work")
        minted = world.tessr(clone, "mint", "dec", "Cache reads", "--provisional")
        assert minted.code == 0, minted.err
        draft, path = minted.out.split("\t")[:2]
        write_lf(clone / path, (clone / path).read_text("utf-8") + "\n" + PROSE)
        write_lf(clone / "notes.md", f"As {draft} says.\n" + PROSE)
        world.commit_all(clone, "a draft")
    return clone, clone / path


@cut_file
def test_a_document_whose_citation_sync_rewrites_stays_whole_when_a_write_is_cut_short(world):
    clone, _ = drafted(world)
    synced = cut_short(world, clone, "notes.md", "sync")
    assert (clone / "notes.md").read_text("utf-8").endswith(PROSE), (
        f"notes.md was cut to {os.path.getsize(clone / 'notes.md')} bytes; sync exited {synced.code}")


@cut_file
def test_a_draft_sync_grants_keeps_its_text_when_a_write_is_cut_short(world):
    clone, draft = drafted(world)
    synced = cut_short(world, clone, "DEC-1", "sync")
    kept = [path for path in draft.parent.iterdir() if path.read_text("utf-8").endswith(PROSE)]
    assert kept, f"no file holds the draft's text: {sorted(os.listdir(draft.parent))}; sync exited {synced.code}"


@cut_file
def test_a_retirement_reported_as_drafted_stands_in_the_moves_file_when_a_write_is_cut_short(world):
    with arranging("the set-up"):
        clone = world.clone(world.seeded_remote(), "clone")
        minted = world.tessr(clone, "mint", "dec", "Cache reads")
        assert minted.code == 0, minted.err
        world.commit_all(clone, "DEC-1")
        world.git(clone, "push", "-q", "origin", "main")
    retired = cut_short(world, clone, "moves", "retire", "DEC-1", "--force", "--reason", "Over")
    line = "retire\tDEC-1\t0\t\tOver\n"
    assert retired.code != 0 or line in (clone / ".tessera/moves").read_text("utf-8"), (
        f"exit 0 and the line is not there: {(clone / '.tessera/moves').read_text('utf-8')!r}")
