"""An id written after the repository's own Scope is a local Citation, judged as the bare id is."""

from __future__ import annotations

import pytest

from support.landed import REGISTRIES, errors, landed, write

OWN = "landed" + "::"
"""Joined here, so that no line of this file is itself a Citation of a foreign Scope."""


@pytest.mark.parametrize("token, code", [("DEC-001", "E-CITE-PADDED"), ("DEC-0099.7", "E-CITE-WIDTH"),
                                         ("DEC-draft-abcdef-1", "E-CITE-PROVISIONAL")])
def test_an_id_after_the_repositorys_own_scope_is_judged_as_the_bare_id(world, token, code):
    # refs: ADR-33.2.2, ADR-7.2
    repo = landed(world, registries=REGISTRIES.replace('prefix = "DEC"\n', 'prefix = "DEC"\ncite_policy = "strict"\n'))
    found = []
    for written in (token, OWN + token):
        write(repo, {"plan.md": f"See {written}.\n"})
        world.git(repo, "add", "-A")
        found.append([code for code, _ in errors(world, repo, "--tree", "staged")])
    assert found == [[code], [code]]
