"""An argument that is no UTF-8 text is refused as the argument it is, never as an engine that does not answer
(ADR-3.2)."""

from __future__ import annotations

import os

import pytest

from support.installed import installed
from support.world import shortened_client_waits


@pytest.mark.skipif(os.name == "nt", reason="an argument is text on Windows")
@pytest.mark.parametrize("command", ["brief", "resolve"])
def test_an_argument_that_is_no_text_is_refused_and_no_engine_is_called_down(world, command):
    # refs: ADR-3.2
    repo, _ = installed(world)
    refused = world.tessr(repo, command, os.fsdecode(b"\xff"), "--json",
                          env=shortened_client_waits(world.root / "short-waits", 2.0))
    assert refused.code != 0, refused.out
    assert "E-ENGINE-" not in refused.out + refused.err, f"the engine is alive: {refused.out}{refused.err}"
