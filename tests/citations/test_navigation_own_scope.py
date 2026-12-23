"""An Address written with this repository's own scope, in a terminal line and in a file: a local Citation (ADR-33.2)
that every reader takes from the one table (ADR-7.2)."""

from __future__ import annotations

from support.landed import DEC, HEAD, landed_repo, write
from support.lsp import Session, semantic_tokens

SCOPE = "here"
LINE = f"see {SCOPE}::DEC-1 and DEC-1"
CITING = "notes.md"


def test_a_terminal_line_links_the_own_scope_address_the_editor_links(world):
    # refs: ADR-7.2, ADR-33.2, AC-227
    repo = landed_repo(world, HEAD.replace('name = "landed"', f'name = "landed"\nscope = "{SCOPE}"') + DEC)
    write(repo, {CITING: LINE + "\n"})
    world.git(repo, "add", "-A")
    session = Session(world, repo)
    try:
        session.open(CITING)
        tokens = [(start, start + length) for _, start, length, _ in semantic_tokens(session, CITING)]
        links = session.request("tessr/terminalLinks", {"text": LINE, "cwd": repo.as_uri()})["links"]
    finally:
        session.close()
    assert len(tokens) == 2, f"the editor reads both addresses: {tokens}"
    assert [(link["start"], link["end"]) for link in links] == tokens, links
