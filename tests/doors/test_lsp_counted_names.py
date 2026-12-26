"""The editor at a number of the Global registry, in a clone that lacks its Ledger: it says that it cannot tell which name the
number is, and leads nowhere. `WORD-1` is the count of `Keel`, whose number is another's."""

from __future__ import annotations

import pytest

from support import countednames as names
from support.lsp import Session
from support.unfetched import cut_off, ok, or_start, then_brief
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


def telling(world, place: str):
    """A clone that counts and that nothing refuses: in a fork, once a fetch answered."""
    me = names.numbered(world, place)
    if place == "fork":
        ok(world.tessr(me, "system", "fetch"))
    return me


COUNTING = pytest.mark.parametrize("place", ["fork", "local", "unlanded"])


def brief(session: Session, *arguments) -> dict:
    return session.call("workspace/executeCommand", {"command": "tessr.brief", "arguments": list(arguments)})


@COUNTING
def test_the_editor_s_brief_of_a_number_says_that_it_is_a_count(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    session = Session(world, telling(world, place))
    uri = session.open("n.md")
    texts = [brief(session, *asked)["result"] for asked in (
        ({"address": "WORD-1"},), (uri, {"line": 0, "character": 6}))]
    session.close()
    [notice] = names.noticed(names.COUNTED, names.UNLANDED if place == "unlanded" else names.EXPLAIN)
    assert [text.count(notice) for text in texts] == [1, 1], texts


@COUNTING
def test_the_card_of_an_item_and_the_preview_name_no_name_for_a_number(world, place):
    # refs: AC-draft-636865-1, ADR-23.2.6
    me = telling(world, place)
    session = Session(world, me)
    uri = session.open("n.md")
    item = session.request("completionItem/resolve", {"label": "WORD-1", "data": {"uri": uri, "label": "WORD-1"}})
    spans = session.request("tessr/previewSpans", {"textDocument": {"uri": uri}})["ranges"]
    links = session.request("tessr/terminalLinks", {"cwd": me.as_uri(), "text": "See WORD-1 there."})["links"]
    session.close()
    card = item["documentation"]["value"]
    assert UNSAID in card and "Keel" not in card, card
    assert ([span["line"] for span in spans if "definition" in span], links) == ([4], []), (spans, links)


@pytest.mark.parametrize("state", ["reordered", "pulled"])
def test_the_way_out_printed_for_a_name_ends_at_that_name(world, state):
    # refs: AC-draft-636865-1, ADR-22.2.5, ADR-23.2.6
    """`Keel`, whose number is `WORD-2`, stands in the first row; `pulled` lost the row of `Vault`."""
    me = names.clone_of(world, state)
    url = cut_off(world, me)
    session = Session(world, me)
    uri = session.open("docs/adr/REC-1.md")
    refused = brief(session, uri, {"line": 2, "character": 5})["error"]["message"]
    session.close()
    following = refused.rstrip("\n").rpartition("next: ")[2]
    assert following == or_start(then_brief("Keel")), refused
    world.git(me, "remote", "set-url", "origin", url)
    fetch, _, asked = following.removeprefix("with a network: ").partition(";")[0].partition(" && ")
    ok(world.tessr(me, *fetch.split()[1:]))
    node = ok(world.tessr(me, *asked.split()[1:], "--json")).json()["node"]
    assert (node["address"], node["title"]) == ("WORD-2", "Keel"), node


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
