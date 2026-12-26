"""The editor at a number of the Global registry, in a clone that lacks its Ledger: it says that it cannot tell which name the
number is, and leads nowhere. `WORD-1` is the count of `Keel`, whose number is another's."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.lsp import Session
from support.unfetched import ok
from support.world import write_lf

UNSAID = "this clone holds no ledger of words, so it cannot say which name this number is"
WORDS = "write the words you mean: a name is never cited by a number"


def read(session: Session, method: str, column: int, **more):
    return session.request(f"textDocument/{method}", {**session.at("n.md", 0, column), **more})


@pytest.mark.parametrize("place", ["offline", "fork", "local", "unlanded"])
def test_the_editor_names_no_name_for_a_number_that_only_counts(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    session = Session(world, names.numbered(world, place))
    uri = session.open("n.md")
    card = read(session, "hover", 6)["contents"]["value"]
    leads = [read(session, "definition", 6), read(session, "references", 6, context={"includeDeclaration": True})]
    completed = read(session, "completion", len("See WORD-"))["items"]
    while not (shown := session.diagnostics(uri)):
        pass
    session.close()
    assert card.splitlines()[0] == "**WORD-1**" and UNSAID in card and "Keel" not in card, card
    assert [lead for lead in leads if lead] == [] == completed, (leads, completed)
    messages = [item["message"] for item in shown if item["code"] == "E-CITE-NAME-NUMBER"]
    assert len(messages) == 2 and all(text.endswith(f"next: {WORDS}") and "Keel" not in text for text in messages), shown


def test_with_the_ledger_the_editor_names_the_name_of_a_number(world):
    # refs: ADR-23.2.10
    me = names.clone_of(world, "pulled")
    ok(world.tessr(me, "system", "fetch"))
    write_lf(me / "n.md", "See WORD-2 there.\n")
    world.git(me, "add", "n.md")
    session = Session(world, me)
    session.open("n.md")
    card, lead = read(session, "hover", 6)["contents"]["value"], read(session, "definition", 6)
    session.close()
    assert card.splitlines()[0] == "**WORD-2** · Keel" and UNSAID not in card and lead is not None, (card, lead)
