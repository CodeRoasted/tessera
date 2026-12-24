"""AC-131 (ADR-8.2): `tessr registry move` rewrites each `debt`, `history` and `exclude` entry that names a file it
renames, and `mentions` never lists what it rewrites; it does list the line of an old path it leaves, in a comment of
that very line or of its own."""

from __future__ import annotations

import tomllib

import pytest

from support.landed import DEC, HEAD, TWO, config, landed_repo, ran

CITING = {"docs/dec/DEC-1.md": "# One\n\nText.\n", TWO: "# Two\n\nSee DEC-80.\n"}
NEW = "docs/choices/DEC-2.md"
COMMENTS = {"none": ("", "", None), "at the end of the line": ("", f"  # {TWO}, kept", "key"),
            "on a line of its own": (f"# {TWO}, kept\n", "", "comment")}
"""What stands above the key's line, what ends it, and the line `mentions` lists."""


@pytest.mark.parametrize("comment", COMMENTS)
@pytest.mark.parametrize("key", ["debt", "history", "exclude"])
def test_mentions_lists_an_old_path_the_move_leaves_and_never_one_it_rewrites(world, key, comment):
    # refs: AC-131, ADR-8.2
    above, after, listed = COMMENTS[comment]
    registries = HEAD + f'\n[citations]\n{above}{key} = ["{TWO}"]{after}\n' + DEC
    repo = landed_repo(world, registries, CITING)
    before = config(repo).read_text("utf-8")
    lines = before.splitlines()
    at = {None: [], "key": [lines.index(f'{key} = ["{TWO}"]{after}') + 1],
          "comment": [lines.index(above.rstrip("\n")) + 1] if above else []}[listed]
    expected = [{"path": ".tessera/registries.toml", "line": line} for line in at]
    argv = ("registry", "move", "dec", "--path", "docs/choices")
    planned = ran(world.tessr(repo, *argv, "--plan", "--json")).json()
    assert config(repo).read_text("utf-8") == before, "the plan wrote the configuration"
    moved = ran(world.tessr(repo, *argv, "--json")).json()
    text = config(repo).read_text("utf-8")
    assert tomllib.loads(text)["citations"][key] == [NEW], text
    assert text.count(TWO) == len(at), f"the comment is left as it was:\n{text}"
    assert (planned["mentions"], moved["mentions"]) == (expected, expected)
