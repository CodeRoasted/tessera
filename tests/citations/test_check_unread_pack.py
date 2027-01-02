"""A pack that is half stored, or that the account may not read, is never remembered as one with no object (AC-638)."""

from __future__ import annotations

import os

import pytest

from support.damage import one_pack
from support.hiding import hiding_fixture, whole_clone
from support.lacking import CHECKS, ask, egit, forgotten, wrong


@pytest.mark.skipif(os.name == "nt" or os.name == "posix" and os.geteuid() == 0, reason="this account reads a file whatever its mode")
def test_a_pack_that_the_account_may_not_read_is_refused_and_read_again_once_it_may(world):
    # refs: AC-638
    """Its bytes are whole: once it can be read, the answers are the wanted ones."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    for path in (pack, pack.with_suffix(".idx")):
        path.chmod(0)
        found = ask(world, repo, CHECKS)
        path.chmod(0o444)
        assert any(egit(answer) for answer in found.values()) and wrong(found, wanted) == [], found
        forgotten(world, repo)
        assert ask(world, repo, CHECKS) == wanted
