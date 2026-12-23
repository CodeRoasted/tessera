"""AC-227's clauses that are the engine's request alone: what `POST /v1/text-links` reads of a
text and which `tree` it reads it in, sent in process to a `Service` over AC-223's fixture (`support.refused`).

The agreement of a text's links with the editor's semantic tokens, on every kind, is proved beside those tokens'
fixture in `tests/doors/test_lsp.py` (`test_ac227_...`), since it compares the two answers; the MCP door's refusal of
the route in `tests/doors/test_mcp.py` (AC-100). Nothing here reads a clock, spawns an engine or draws at random."""

from __future__ import annotations

import pytest

from support.refused import CITES_TEXT, refused_repo
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError


def links(service: Service, text: str, units: str = "utf-16") -> list[tuple[str, str, int, int]]:
    """The text's links as (address, kind, start, end), in the order answered."""
    answer = service.text_links({"text": text, "tree": "worktree", "units": units})
    return [(link["address"], link["kind"], link["start"], link["end"]) for link in answer["links"]]


def test_ac227_an_address_with_no_class_has_no_link(world):
    """The fixture's line of addresses: a citation of an unbound entry (`DEC-4`, its file deleted) and of a section of
    an entry whose document holds a form error (`SPEC-1.4`) have no token in their file, so no link. Sent as a text
    with one address that opens after them, that one is a link, and so is the Provisional id, which no draft of the
    working tree states, refused (AC-69, RUL-153)."""
    service = Service(refused_repo(world))
    allowed = CITES_TEXT.split("\n")[7]
    assert allowed == "Allowed: DEC-draft-abc123-1, unbound DEC-4, form error SPEC-1.4.", allowed
    text = allowed + " Opens DEC-1."
    draft = text.index("DEC-draft-abc123-1")
    assert links(service, text) == [("DEC-draft-abc123-1", "refused", draft, draft + 18),
                                    ("DEC-1", "opens", text.index("DEC-1"), text.index("DEC-1") + 5)]


def test_ac227_markdown_code_is_read_as_prose(world):
    """A code span and a fenced block are prose to the engine, since a terminal draws a code span without its
    backticks: the addresses between backticks are links, of the kind they would have outside them."""
    service = Service(refused_repo(world))
    text = "A span `DEC-1`, two ``DEC-3``.\n```\nDEC-2 in a fence\n```\nProse DEC-1."
    prose = text.index("Prose")
    written = [("DEC-1", "opens", 0), ("DEC-3", "opens", 0), ("DEC-2", "retired", 0), ("DEC-1", "opens", prose)]
    assert links(service, text) == [(address, kind, text.index(address, at), text.index(address, at) + len(address))
                                    for address, kind, at in written]


def test_ac227_only_the_first_32768_bytes_of_a_text_are_read(world):
    # refs: AC-227
    """The bound is a text link's own, written here as a number: the hint's, which it once shared, is lifted (AC-204). It is in UTF-8 bytes, not characters: the padding is `é`, two bytes and one UTF-16 code unit each, so a
    text whose address ends at byte 32 768 holds 16 388 characters. The address ending on the bound is a link; one byte
    more of padding puts its end past the bound, and it has none; the offsets answered are UTF-16 code units."""
    service = Service(refused_repo(world))
    within = "é" * 16380 + "xy DEC-1"
    assert len(within.encode("utf-8")) == 32768 and len(within) == 16388, len(within.encode("utf-8"))
    assert links(service, within) == [("DEC-1", "opens", 16383, 16388)]
    assert links(service, within + " DEC-3") == [("DEC-1", "opens", 16383, 16388)], "an address past the bound"
    past = "é" * 16380 + "xyz DEC-1"
    assert len(past.encode("utf-8")) == 32769
    assert links(service, past) == [], "an address whose last byte is past the bound has no link"


def test_ac227_a_tree_other_than_worktree_is_refused_e_cli_usage(world):
    """`check`'s other trees (`HEAD`, `index`), a branch, and an empty name, each refused in the same service that
    answers the working tree's links: the refusal is the tree's, not the text's."""
    service = Service(refused_repo(world))
    assert links(service, "Opens DEC-1.") == [("DEC-1", "opens", 6, 11)]
    for tree in ("HEAD", "index", "main", ""):
        with pytest.raises(TesseraError) as refused:
            service.text_links({"text": "Opens DEC-1.", "tree": tree, "units": "utf-16"})
        assert [(diagnostic.code, diagnostic.location) for diagnostic in refused.value.diagnostics] == \
            [("E-CLI-USAGE", "tree")], (tree, str(refused.value))
