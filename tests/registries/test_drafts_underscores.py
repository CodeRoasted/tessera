"""`tessr sync` and `tessr draft stop` give a draft its number wherever its Provisional id stands between underscores
that markdown shows as emphasis, as between asterisks, so that no dead id is left behind (ADR-7.2, ADR-2.2)."""

from __future__ import annotations

import re

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.underscores import SPELLINGS, assert_everywhere, everywhere, write_everywhere
from support.view import ok
from support.world import write_lf

SECOND = "\nBeside ~{0}~, in ~~the text of {0}~~.\n"


@pytest.mark.parametrize("command", [("sync",), ("draft", "stop")], ids=["sync", "draft-stop"])
def test_a_provisional_id_between_underscores_takes_its_number(world, command):
    # refs: ADR-2.2, ADR-7.2, AC-draft-32c1f8-8
    clone = world.clone(world.seeded_remote(DRAFTS_REGISTRIES, FILES), "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    world.git(clone, "checkout", "-q", "-b", "work")
    if command != ("sync",):
        ok(world.tessr(clone, "draft", "start"), "draft start")
    minted = [ok(world.tessr(clone, "mint", key, title, "--provisional", "--json"), "mint").json()
              for key, title in (("adr", "Cache reads"), ("adr", "Batch writes"), ("tasks", "Sweep"))]
    first, second, chore = (item["id"] for item in minted)
    # A draft's own file is rewritten apart from the files that cite it.
    draft = clone / minted[1]["path"]
    own = draft.read_text("utf-8")
    write_lf(draft, own + SPELLINGS["star"](SECOND.format(first)) + SPELLINGS["score"](SECOND.format(first)))
    write_everywhere(clone, first)
    for folder, spell in SPELLINGS.items():
        write_lf(clone / f"docs/{folder}/chore.md", spell(everywhere(chore)))
    world.commit_all(clone, "three drafts and what cites them")
    world.git(clone, "push", "-q", "origin", "work")
    ok(world.tessr(clone, *command), " ".join(command))
    assert_everywhere(clone, first, "DEC-1")
    for folder, spell in SPELLINGS.items():
        assert (clone / f"docs/{folder}/chore.md").read_text("utf-8") == spell(everywhere("CHORE-1"))
    final = (clone / "docs/adr/DEC-2.md").read_text("utf-8")
    assert final == (own.replace(second, "DEC-2") + SPELLINGS["star"](SECOND.format("DEC-1"))
                     + SPELLINGS["score"](SECOND.format("DEC-1")))
    dead = re.compile(r"_(?:DEC|CHORE)-draft-[0-9a-f]{6}-[0-9]+_")
    left = {path for path in world.git(clone, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
            if (clone / path).is_file() and dead.search((clone / path).read_text("utf-8"))}
    assert left == {"docs/nowhere.md"}
