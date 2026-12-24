"""The language server over a configuration that is a link, wherever it leads: it shows the refusal, and nothing of the
target."""

from __future__ import annotations

import json

import pytest

from support.landedrepo import CONFIG, FIRST
from support.linked import IGNORED, TARGETS, stranger, way_out
from support.lsp import Session
from support.world import SYMLINKS

pytestmark = SYMLINKS


@pytest.mark.parametrize("kind", [*TARGETS, IGNORED])
def test_the_language_server_shows_the_refusal_and_no_text_of_the_target(world, kind):
    # refs: AC-draft-32c1f8-12, AC-draft-5a18af-1
    clone = stranger(world)
    if kind == IGNORED:
        clone.keep(kind)
    clone.link(CONFIG, clone.target(kind))
    clone.commit()
    session = Session(world, clone.path)
    session.open(FIRST)
    session.request("textDocument/hover", session.at(FIRST, 0, 1))
    first = session.next_message("what the server says of the configuration")
    while not ("diagnostics" in first.get("params", {}) or first.get("method") == "window/showMessage"):
        first = session.next_message("what the server says of the configuration")
    session.close()
    clone.said.append(f"the server: {b''.join(session.transcript).decode()}{session.errors.whole().decode()}")
    assert (clone.holding(), clone.reads()) == ([], []), first
    said = json.dumps(first)
    assert "E-ENGINE-UNREACHABLE" in said, said
    assert way_out(CONFIG) in said, said
