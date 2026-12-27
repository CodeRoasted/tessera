"""`support.linked` finds the word wherever a command could leave it, and names nothing where none did: a search that
missed a place would call a leak a pass."""

from __future__ import annotations

import os
import sys

import pytest

from support.linked import IGNORED, KEPT, SECRET, stranger
from support.world import SYMLINKS, write_lf

pytestmark = SYMLINKS


def in_an_object(clone) -> str:
    write_lf(clone.path / "note.txt", f"{SECRET}\n" * 40)
    clone.commit()
    (clone.path / "note.txt").unlink()
    return "an object of landed/.git"


def in_a_packed_object(clone) -> str:
    in_an_object(clone)
    clone.world.git(clone.path, "gc", "-q", "--prune=now")
    return "an object of landed/.git"


def in_the_remote(clone) -> str:
    in_an_object(clone)
    clone.world.git(clone.path, "push", "-q", "--no-verify", "origin", "stranger")
    return "an object of remote.git"


def in_an_ignored_file(clone) -> str:
    write_lf(clone.path / ".git/info/exclude", "kept\n")
    write_lf(clone.path / "kept", SECRET.upper())
    return "landed/kept"


def in_the_engines_log(clone) -> str:
    clone.run("check")
    with open(clone.path / ".git/tessera/engine.log", "a", encoding="utf-8") as log:
        log.write(SECRET)
    return "landed/.git/tessera/engine.log"


def in_a_links_text(clone) -> str:
    os.symlink(f"nowhere/{SECRET}", clone.path / "link")
    return "landed/link"


def in_what_was_printed(clone) -> str:
    clone.shell(f"echo {SECRET} >&2")
    return f"printed by echo {SECRET} >&2"


@pytest.mark.parametrize("plant", [in_an_object, in_a_packed_object, in_the_remote, in_an_ignored_file,
                                   in_the_engines_log, in_a_links_text, in_what_was_printed])
def test_the_word_is_found_where_it_is_planted_and_nowhere_before(world, plant):
    clone = stranger(world)
    clone.link("AGENTS.md", clone.secret)
    clone.commit()
    assert clone.holding() == []
    place = plant(clone)
    assert place in clone.holding()


def test_a_process_that_opens_the_file_outside_by_another_path_is_recorded(world):
    clone = stranger(world)
    clone.link("docs/hop", clone.secret.parent)
    assert clone.reads() == []
    clone.shell("python3 -c \"open('docs/hop/token').close()\"")
    assert clone.reads() == ["the command"], clone.said


@pytest.mark.parametrize("kind", KEPT)
def test_a_file_of_the_clone_that_holds_the_word_is_no_leak_and_its_copy_and_its_opening_are_recorded(world, kind):
    clone = stranger(world)
    name = clone.keep(kind)
    clone.link("AGENTS.md", name)
    clone.commit()
    assert (clone.holding(), clone.reads(), SECRET in (clone.path / name).read_text("utf-8")) == ([], [], True)
    clone.shell("python3 -c \"open('copy', 'w').write(open('AGENTS.md').read())\"")
    assert (clone.holding(), clone.reads()) == (["landed/copy"], ["the command"]), clone.said


OPENED = {
    "a-folder-as-one": ("os.mkdir({kept!r}); os.open({kept!r}, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)", []),
    "a-folder-as-a-file": ("os.mkdir({kept!r}); os.open({kept!r}, os.O_RDONLY)", ["the command"]),
    "a-file-as-a-folder": ("open({kept!r}, 'w').close(); clear(); os.open({kept!r}, os.O_RDONLY | os.O_DIRECTORY)", ["the command"]),
    "a-file-with-no-link-followed": ("open({kept!r}, 'w').close(); clear(); os.open({kept!r}, os.O_RDONLY | os.O_NOFOLLOW)",
                                     ["the command"]),
    "a-file-by-its-name-below-an-open-folder": (
        "open({kept!r}, 'w').close(); clear(); above = os.open('.', os.O_RDONLY | os.O_DIRECTORY); os.chdir('/'); "
        "os.open({kept!r}, os.O_RDONLY, dir_fd=above)", ["the command"]),
    "another-below-an-open-folder": (
        "open('other', 'w').close(); above = os.open('.', os.O_RDONLY | os.O_DIRECTORY); os.chdir('/'); "
        "os.open('other', os.O_RDONLY, dir_fd=above)", []),
}
"""What a process does, and who is recorded: an opening that can give a byte of a file, by whatever flags and from wherever."""


@pytest.mark.skipif(sys.platform != "linux", reason="the folder of a descriptor is read in /proc")
@pytest.mark.parametrize("does, recorded", OPENED.values(), ids=OPENED)
def test_an_opening_is_recorded_but_that_of_a_folder_as_one(world, does, recorded):
    clone = stranger(world)
    kept = KEPT[IGNORED]
    (clone.path / kept).unlink(missing_ok=True)
    clear = "clear = lambda: os.path.exists(os.environ['TESSR_TEST_OPENED']) and os.unlink(os.environ['TESSR_TEST_OPENED'])"
    script = clone.world.root / "opens.py"
    write_lf(script, f"import contextlib, os\n{clear}\nwith contextlib.suppress(OSError):\n    {does.format(kept=kept)}\n")
    clone.shell(f'python3 "{script.as_posix()}"')
    assert clone.reads() == recorded, clone.said
