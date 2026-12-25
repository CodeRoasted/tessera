"""`tessr registry move` rewrites no Citation (ADR-13): an id between underscores that markdown shows as emphasis keeps its bytes, as one
between asterisks does, beside a link whose destination follows the files (ADR-7.2)."""

from __future__ import annotations

from support.move import guide_repo
from support.underscores import SPELLINGS, everywhere, write_both
from support.view import ok

LINK = "\n[~GD-2.naming~](../registries/user-guide-002-forms.md) and ~[GD-2](../registries/user-guide-002-forms.md)~\n"


def test_move_keeps_an_id_between_underscores_and_moves_the_link_round_it(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = guide_repo(world, "repo")
    text = everywhere("GD-2.naming")
    write_both(repo, {"everywhere": text + LINK})
    world.commit_all(repo, "documents that cite")
    ok(world.tessr(repo, "registry", "move", "guide", "--path", "docs/guide"), "registry move")
    for folder, spell in SPELLINGS.items():
        assert (repo / f"docs/{folder}/everywhere.md").read_text("utf-8") == spell(
            text + LINK.replace("../registries/", "../guide/"))
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "check", "--tree", "staged"), "check")
