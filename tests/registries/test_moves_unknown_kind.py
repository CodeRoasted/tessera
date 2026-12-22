"""The `next:` of `E-MOVES-LINE`: a line of a kind this version does not know may be a record a later version wrote, so
it says to upgrade and never to edit or delete the line, however the kind is spelled; a malformed line of a known kind
keeps the edit, and so does a git conflict marker."""

from __future__ import annotations

import pytest

from support.ratchet import NOTE_1, ONE, REGISTRIES, errors_of
from support.world import local_repo_with, write_lf
from tessr.registries import moves

UPGRADE = "upgrade tessr: the line may come from a later version"
EDIT = "edit or delete the line in .tessera/moves"


@pytest.mark.parametrize("line", [b"transfer\tDEC-2\tDEC-3", b"split-entry\tDEC-2", b"sealed", b"relink2\tDEC-2", b"re_link\tDEC-2",
                                  b"Transfer\tDEC-2", b"drafting\r", b"relink DEC-2 docs/x.md", b"\tDEC-2", b"\xff\tDEC-2"])
def test_a_line_of_an_unknown_kind_says_to_upgrade(line):
    assert [(error.code, error.next) for error in moves.parse(line + b"\n").errors()] == [
        ("E-MOVES-LINE", UPGRADE)]


@pytest.mark.parametrize("line", [b"relink\tDEC-2", b"retire\tDEC-1\tx", b"drafting\tDEC-1", b"<<<<<<< HEAD",
                                  b"||||||| 1a2b3c4", b"=======", b"=======\r", b">>>>>>> theirs"])
def test_a_malformed_line_of_a_known_kind_or_a_conflict_marker_says_to_edit_it(line):
    assert [(error.code, error.next) for error in moves.parse(line + b"\n").errors()] == [("E-MOVES-LINE", EDIT)]


def test_check_says_to_upgrade_at_the_line_of_an_unknown_kind(world):
    repo = local_repo_with(world, {NOTE_1: ONE}, registries=REGISTRIES, name="later")
    write_lf(repo / ".tessera/moves", "transfer\tNOTE-1\tNOTE-2\n")
    refused = world.tessr(repo, "check", "--json")
    assert (refused.code, [(error["code"], error["location"], error["next"]) for error in errors_of(refused)]) == (
        1, [("E-MOVES-LINE", ".tessera/moves:1:1", UPGRADE)]), refused.out
