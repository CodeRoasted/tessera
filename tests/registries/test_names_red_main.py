"""A default branch where files changed names and then changed them back, each landing with no check (ADR-5.2)."""

from __future__ import annotations

import pytest

from support.exchanged import (ACTS, Names, numbers, own)


@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_a_landing_put_back_with_no_line_offers_nobody_anothers_document(world, act):
    # refs: AC-draft-90a03e-1, ADR-5.2
    names = Names(world, numbers=numbers(act))
    names.on_main(lambda: names.renamed(ACTS[act]))
    names.on_main(lambda: names.renamed([(to, name) for name, to in reversed(ACTS[act])]))
    assert names.wrong_offers("default") == []
    assert (names.errors("default"), names.ends(5, 6, tree="default")) == ([], own(_5="old", _6="other"))
