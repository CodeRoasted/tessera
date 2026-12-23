"""A write the operating system takes only in part, as a nearly full disk does: `os.write` returns fewer bytes than it
was given and raises nothing. A command that rewrites a file must then leave the file whole: the bytes it had, or all
the bytes it was to have.

The engine meets it through a `sitecustomize` whose `os.write` takes half of the bytes, once, on the first write to a
file whose name holds `CUT_ENV`'s text. The same results were read with no shim, the clone on a file system of a few KB
free (2026-12-23): `tools/measure/team_search.py`'s `disk` fault."""

from __future__ import annotations

import os

import pytest

from support.world import SRC, path_first, write_lf, write_sitecustomize

CUT_ENV = "TESSR_TEST_CUT"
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
            return _write(fd, bytes(data)[:len(data) // 2])
        return _write(fd, data)
    os.open, os.write = _opened, _short
'''
PROSE = "".join(f"Line {number} of the team's notes.\n" for number in range(200))
REASON = "`write_atomic` and `_write_new` ignore the count `os.write` returns, so a short write leaves a cut file"


@pytest.fixture
def cutting(world):
    """The environment whose engine's first write to a file named like `name` is cut short."""
    write_sitecustomize(world.root / "short-write", SHORT_WRITE)

    def environment(name: str) -> dict[str, str]:
        return {"PYTHONPATH": path_first(world.root / "short-write", str(SRC)), CUT_ENV: name}
    return environment


def drafted(world):
    """A clone on a branch, its one draft cited by `notes.md`; the draft's file."""
    clone = world.clone(world.seeded_remote(), "clone")
    world.git(clone, "switch", "-q", "-c", "work")
    minted = world.tessr(clone, "mint", "dec", "Cache reads", "--provisional")
    assert minted.code == 0, minted.err
    draft, path = minted.out.split("\t")[:2]
    write_lf(clone / path, (clone / path).read_text("utf-8") + "\n" + PROSE)
    write_lf(clone / "notes.md", f"As {draft} says.\n" + PROSE)
    world.commit_all(clone, "a draft")
    world.tessr(clone, "system", "engine", "stop")
    return clone, clone / path


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=REASON)
def test_a_document_whose_citation_sync_rewrites_stays_whole_when_a_write_is_cut_short(world, cutting):
    clone, _ = drafted(world)
    synced = world.tessr(clone, "sync", env=cutting("notes.md"))
    assert (clone / "notes.md").read_text("utf-8").endswith(PROSE), (
        f"notes.md was cut to {os.path.getsize(clone / 'notes.md')} bytes; sync exited {synced.code}")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=REASON)
def test_a_draft_sync_grants_keeps_its_text_when_a_write_is_cut_short(world, cutting):
    clone, draft = drafted(world)
    synced = world.tessr(clone, "sync", env=cutting("DEC-1"))
    kept = [path for path in draft.parent.iterdir() if path.read_text("utf-8").endswith(PROSE)]
    assert kept, f"no file holds the draft's text: {sorted(os.listdir(draft.parent))}; sync exited {synced.code}"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=REASON)
def test_a_retirement_reported_as_drafted_stands_in_the_moves_file_when_a_write_is_cut_short(world, cutting):
    clone = world.clone(world.seeded_remote(), "clone")
    assert world.tessr(clone, "mint", "dec", "Cache reads").code == 0
    world.commit_all(clone, "DEC-1")
    world.git(clone, "push", "-q", "origin", "main")
    world.tessr(clone, "system", "engine", "stop")
    retired = world.tessr(clone, "retire", "DEC-1", "--force", "--reason", "Over", env=cutting("moves"))
    line = "retire\tDEC-1\t0\t\tOver\n"
    assert retired.code != 0 or line in (clone / ".tessera/moves").read_text("utf-8"), (
        f"exit 0 and the line is not there: {(clone / '.tessera/moves').read_text('utf-8')!r}")
