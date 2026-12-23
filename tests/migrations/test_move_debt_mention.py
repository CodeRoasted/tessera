"""`tessr registry move` rewrites each debt entry and each `exclude` or `history` pattern that names a file it renames
(ADR-8.2), so it never lists that line among those it did not rewrite."""

from __future__ import annotations

import tomllib

import pytest

from support.landed import DEC, HEAD, TWO, config, landed_repo, ran

CITING = {"docs/dec/DEC-1.md": "# One\n\nText.\n", TWO: "# Two\n\nSee DEC-80.\n"}


@pytest.mark.parametrize("key", ["debt", "history", "exclude"])
def test_a_line_the_move_rewrote_is_not_listed_as_left(world, key):
    # refs: ADR-8.2, AC-131
    repo = landed_repo(world, HEAD + f'\n[citations]\n{key} = ["{TWO}"]\n' + DEC, CITING)
    moved = ran(world.tessr(repo, "registry", "move", "dec", "--path", "docs/choices", "--json")).json()
    assert tomllib.loads(config(repo).read_text("utf-8"))["citations"][key] == ["docs/choices/DEC-2.md"]
    assert moved["mentions"] == [], f"a line the move rewrote is listed as not rewritten: {moved['mentions']}"
