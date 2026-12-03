"""The moves file's `released` lines (UG-18.2, UG-8.4): two lines giving one released id different ids are
`E-MOVES-CONFLICT` at both lines and neither is followed; an identical line counts once; lines of different released
ids never conflict. A property of the parser alone, read from bytes: no repository, no clock."""

from __future__ import annotations

from tessr.registries import moves


def conflicts(data: bytes) -> list[tuple[str, str, str]]:
    return [(error.code, error.location, error.found) for error in moves.parse(data).errors()]


def test_two_released_lines_with_one_id_and_different_targets_conflict_at_both_lines_and_neither_is_followed():
    parsed = moves.parse(b"released\tDEC-2\tDEC-3\nreleased\tDEC-2\tDEC-1\n")
    assert conflicts(b"released\tDEC-2\tDEC-3\nreleased\tDEC-2\tDEC-1\n") == [
        ("E-MOVES-CONFLICT", ".tessera/moves:1:1", "DEC-3 here, another at line 2"),
        ("E-MOVES-CONFLICT", ".tessera/moves:2:1", "DEC-1 here, another at line 1")]
    assert parsed.released == {}, parsed.released


def test_an_identical_released_line_counts_once():
    parsed = moves.parse(b"released\tDEC-2\tDEC-3\nreleased\tDEC-2\tDEC-3\n")
    assert (parsed.errors(), parsed.released) == ([], {"DEC-2": "DEC-3"})


def test_released_lines_of_different_ids_never_conflict_and_a_conflict_leaves_the_others_followed():
    parsed = moves.parse(b"released\tDEC-2\tDEC-3\nreleased\tDEC-4\tDEC-3\nreleased\tDEC-5\tDEC-6\n"
                         b"released\tDEC-5\tDEC-7\n")
    assert [error.location for error in parsed.errors()] == [".tessera/moves:3:1", ".tessera/moves:4:1"]
    assert parsed.released == {"DEC-2": "DEC-3", "DEC-4": "DEC-3"}, parsed.released
