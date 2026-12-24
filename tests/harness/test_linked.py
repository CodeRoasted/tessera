"""`support.linked` finds the word wherever a command could leave it, and names nothing where none did: a search that
missed a place would call a leak a pass."""

from __future__ import annotations

import os

import pytest

from support.linked import SECRET, stranger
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
