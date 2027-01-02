"""In a partial clone, a command that only reads tells a damaged object as damaged, and git is asked to fetch nothing for it
(AC-638, ADR-29.2.5). `check` is refused there, in `test_check_partial_clone.py`."""

from __future__ import annotations

import json

from support.damage import alone, asked, of_git, rewritten, spoilt_end
from support.filtered import clone_of_git, team
from support.lacking import WAY_OUT, ended


def test_no_fetch_is_started_for_an_object_in_a_damaged_pack(world):
    # refs: AC-638, ADR-29.2.5
    """A document, then of the tree of `HEAD`, which `status` has git itself read in the clone. Git 2.34.1 would fetch
    either again without end."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none")
    packs = alone(world, repo)
    for lost, argv in (("origin/main:docs/adr/DEC-1.md", ("brief", "DEC-1", "--tree", "default")), ("HEAD^{tree}", ("status",))):
        pack = packs[world.git(repo, "rev-parse", lost)]
        whole = pack.read_bytes()
        ended(world, repo)
        spoilt_end(pack)
        (code, out), _ = asked(world, repo, *argv)
        found = json.loads(out)["error"] if code == 2 else {}
        assert found.get("code") == "E-GIT" and WAY_OUT.fullmatch(found["next"]), (lost, out[:400])
        assert of_git(world.root / "trace.txt") == [], lost
        rewritten(pack, whole)
