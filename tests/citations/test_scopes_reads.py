"""AC-429, AC-430 and AC-437's reads (ADR-33.2.5, ADR-33.2.9, ADR-33.2.11): `brief`, `resolve` and the MCP door answer a
foreign Address or name from its scope's store; a local clone setting opens a foreign node's file, and judges nothing.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

from support.lsp import Session, uri_path
from support.mcp import Mcp, declare_mcp
from support.scopes import CITING, ENGINE, NUMBER, TERM, landed, names_fixture, scopes_fixture, spelled
from support.world import write_lf
from support.view import ok


def fetched(world):
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    return scopes


def test_ac429_resolve_answers_a_foreign_address_from_the_store_with_its_scope_and_line(world):
    scopes = fetched(world)
    found = ok(world.tessr(scopes.priv, "resolve", spelled("pub::@-1.2"), "--json"), "resolve").json()
    tip = world.git(scopes.pub_remote, "rev-parse", "HEAD")
    assert (found["scope"], found["path"], found["address"]) == ("pub", spelled("docs/adr/@-1.md"), spelled("@-1.2"))
    assert found["lines"] == [3, 5] and found["scope_stamp"].startswith(f"scope pub at {tip[:12]}, ledgers "), found
    text = ok(world.tessr(scopes.priv, "resolve", spelled("pub::@-1.2")), "resolve text")
    assert f"scope pub at {tip[:12]}" in text.out, text.out


def test_ac429_brief_gives_the_foreign_text_its_cites_and_as_citers_this_repositorys_alone(world):
    scopes = fetched(world)
    found = ok(world.tessr(scopes.priv, "brief", spelled("pub::@-1"), "--json"), "brief").json()
    assert found["scope"] == "pub" and "Engine" in found["node"]["text"], found
    citers = [(item["path"], item["line"]) for group in found["cited_by"] for item in group["citers"]]
    assert citers and all(path == CITING for path, _ in citers), citers
    assert [group["address"] for group in found["cited_by"]] == [spelled("pub::@-1"), spelled("pub::@-1.2")]


def test_ac429_an_unknown_foreign_address_and_an_unfetched_scope_are_refused(world):
    """The unfetched scope's refusal is the first judgement's, read through the service, which a door that never
    fetches answers: the command line's `resolve`, of any tree, fetches the scope once before it answers (RUL-187)."""
    scopes = scopes_fixture(world)
    with pytest.raises(TesseraError) as refused:
        Service(scopes.priv).resolve(spelled("pub::@-1"), "staged")
    (unfetched,) = refused.value.diagnostics
    assert unfetched.code == "E-SCOPE-UNFETCHED" and "tessr system fetch" in unfetched.next, unfetched
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    for verb in ("resolve", "brief"):
        unknown = world.tessr(scopes.priv, verb, spelled("pub::@-9"), "--json").error()
        assert unknown["code"] == "E-RESOLVE-UNKNOWN" and "scope pub" in unknown["message"], (verb, unknown)


def test_ac429_the_hint_lists_a_foreign_address(world):
    scopes = fetched(world)
    found = ok(world.tessr(scopes.priv, "system", "hint", "-", "--json", stdin=spelled("read pub::@-1 now").encode()),
               "hint").json()
    addresses = [item["address"] for item in found["items"]]
    assert spelled("pub::@-1") in addresses and spelled("@-1") not in addresses, found


def test_a_read_of_a_scope_no_table_declares_names_the_declaration_then_the_fetch(world):
    # refs: ADR-33.2.9
    scopes = scopes_fixture(world)
    error = world.tessr(scopes.priv, "resolve", spelled("nope::@-1"), "--json").error()
    assert (error["code"], error["next"]) == (
        "E-CITE-SCOPE", "to read nope, declare [scopes.nope] with its url in .tessera/registries.toml on the default "
        "branch, then fetch it: tessr system fetch"), error


def test_a_read_of_a_name_the_scope_does_not_hold_names_the_fetch_then_another_name(world):
    # refs: ADR-33.2.11
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    error = world.tessr(scopes.priv, "resolve", "pub::Ledgr", "--json").error()
    assert (error["code"], error["next"]) == (
        "E-RESOLVE-UNKNOWN", f"if \"Ledgr\" was declared in pub after this clone's fetch at "
        f"{world.git(scopes.pub, 'rev-parse', 'HEAD')[:12]}: tessr system fetch; if it was not: ask for a name or an "
        "address of pub"), error


def test_ac437_brief_and_resolve_take_a_foreign_name_and_brief_lists_a_foreign_name_cited(world):
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    brief = ok(world.tessr(scopes.priv, "brief", "pub::Desired State", "--json"), "brief name").json()
    assert brief["scope"] == "pub" and brief["resolved"]["address"].startswith("TERM-"), brief["resolved"]
    resolved = ok(world.tessr(scopes.priv, "resolve", "pub::desired state", "--json"), "resolve name").json()
    assert resolved["scope"] == "pub" and resolved["path"] == "docs/lexicon.md", resolved


def located(clone, column: int) -> dict:
    """`/v1/locate` at line 3, `column`, of the citing file, as the language server asks it."""
    return Service(clone).locate({"path": CITING, "line": 3, "character": column})


def test_ac430_the_clone_setting_opens_the_foreign_file_and_without_it_hover_alone(world):
    scopes = fetched(world)
    bare = located(scopes.priv, 20)
    assert bare["address"] == spelled("pub::@-1.2") and bare["card"] is not None and bare["definition"] is None, bare
    world.git(scopes.priv, "config", "tessera.scope.pub.clone", str(scopes.pub))
    opened = located(scopes.priv, 20)
    assert opened["definition"] == {"path": str(scopes.pub / spelled("docs/adr/@-1.md")), "line": 3,
                                    "character": 0}, opened


def test_ac430_an_unlanded_section_is_said_in_found_and_nothing_else_changes(world):
    scopes = fetched(world)
    path = scopes.pub / spelled("docs/adr/@-1.md")
    path.write_bytes(path.read_bytes() + b"\n## 3. Third\n\nNot pushed.\n")
    write = scopes.priv / "docs/more.md"
    write.write_bytes(spelled("# More\n\nSee pub::@-1.3.\n").encode())
    world.git(scopes.priv, "add", "docs/more.md")
    tracked = world.git(scopes.priv, "ls-files", "-s")
    without = world.tessr(scopes.priv, "check", "--tree", "staged", "--json").json()
    world.git(scopes.priv, "config", "tessera.scope.pub.clone", str(scopes.pub))
    with_it = world.tessr(scopes.priv, "check", "--tree", "staged", "--json").json()
    (error,) = [error for error in with_it["errors"] if error["location"].startswith("docs/more.md")]
    assert "working tree, not at the fetched tip" in error["found"] and "tessr system fetch" in error["next"], error
    others = [error for error in with_it["errors"] if not error["location"].startswith("docs/more.md")]
    assert others == [error for error in without["errors"] if not error["location"].startswith("docs/more.md")]
    assert with_it["coordinate"] == without["coordinate"] and with_it["scopes"]["pub"]["tip"] == \
        without["scopes"]["pub"]["tip"]
    assert world.git(scopes.priv, "ls-files", "-s") == tracked and not (scopes.priv / ".tessera/local.toml").exists()


def hover_lines(session: Session) -> list[str]:
    """The lines of the hover card on `pub::@-1.2`, line 3 of the citing file, as the language server writes it."""
    found = session.request("textDocument/hover", session.at(CITING, 2, 20))
    assert found is not None, "no hover card on a foreign Address that resolves"
    return found["contents"]["value"].split("\n")


def references(session: Session, include: bool) -> list[tuple[Path, int, int]]:
    """The references of `pub::@-1.2` from its Citation, each as its file, its 0-based line and start character."""
    found = session.request("textDocument/references", {**session.at(CITING, 2, 20),
                                                        "context": {"includeDeclaration": include}})
    return [(uri_path(item["uri"]), item["range"]["start"]["line"], item["range"]["start"]["character"])
            for item in found or []]


def test_ac430_without_the_setting_the_hover_names_it_and_references_need_none(world):
    """The hover card's last line names the setting while the clone has none, and leaves once it is set, in one session
    of the language server; references list `priv`'s one Citation of `pub::@-1.2` either way, and, with the setting
    and the declaration asked, its heading in `pub`'s clone first."""
    scopes = fetched(world)
    session = Session(world, scopes.priv)
    opening = "Open in a clone of pub: `git config tessera.scope.pub.clone <path>`"
    bare = hover_lines(session)
    assert bare[-1] == opening and bare.count(opening) == 1, "\n".join(bare)
    assert session.request("textDocument/definition", session.at(CITING, 2, 20)) is None
    citation = (scopes.priv / CITING, 2, len(spelled("See pub::@-1, ")))
    for include in (False, True):
        assert references(session, include) == [citation], (include, references(session, include))
    unknown = session.call("textDocument/references", {
        **session.at(CITING, 2, len(spelled("See pub::@-1, pub::@-1.2, "))), "context": {"includeDeclaration": True}})
    assert "error" not in unknown and unknown.get("result", "absent") is None, \
        f"pub::@-9 resolves nowhere in pub, so it answers no references, as a local one does: {unknown}"
    unknown = Service(scopes.priv).citers({"path": CITING, "line": 3, "character": 32}, False)
    assert unknown == {"address": None, "declaration": None, "citers": []}, \
        f"the engine answers nothing, and refuses nothing, on a foreign Address that resolves nowhere: {unknown}"
    world.git(scopes.priv, "config", "tessera.scope.pub.clone", str(scopes.pub))
    opened = hover_lines(session)
    assert opening not in opened and not any(line.startswith("Open in a clone of") for line in opened), \
        "\n".join(opened)
    assert opened == bare[:-2], f"the card changed beyond its last line:\n{chr(10).join(opened)}"
    assert references(session, False) == [citation], references(session, False)
    assert references(session, True) == [(scopes.pub / spelled("docs/adr/@-1.md"), 2, 0), citation], \
        references(session, True)
    session.close()


# -- AC-429, ADR-33.2.9 and ADR-33.2.10: no answer presents a foreign Citation as a local one ----------------------

def neighboured(world):
    """The scopes fixture where `pub`'s `@-1` cites `pub`'s `@-3`, which a file of `pub` cites too; and where `priv`'s
    own `@-1` cites `pub::@-1` and `priv`'s `@-2` and `docs/more.md` cite `pub::@-3` alone: two citations of a neighbour
    of `pub::@-1` outside its brief in `priv`, one in `pub`. Fetched."""
    scopes = scopes_fixture(world)
    ok(world.tessr(scopes.pub, "mint", "adr", "Third"), "mint in pub")
    landed(world, scopes.pub, {"docs/adr/@-1.md": ENGINE + "\nIt rests on @-3.\n", "docs/adr/@-3.md": "# @-3 — Third\n",
                               "docs/pub-notes.md": "# Pub notes\n\nSee @-3.\n"}, "pub: a third decision")
    ok(world.tessr(scopes.priv, "mint", "adr", "Other"), "mint in priv")
    own = spelled("docs/adr/@-1.md")
    text = (scopes.priv / own).read_text("utf-8")
    landed(world, scopes.priv, {"docs/adr/@-1.md": text + "\nIt cites pub::@-1 and pub::@-1.2.\n",
                                "docs/adr/@-2.md": "# @-2 — Other\n\nSee pub::@-3.\n",
                                "docs/more.md": "# More\n\nSee pub::@-3.\n"}, "priv cites pub")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    return scopes


def test_ac429_a_foreign_brief_lists_its_cites_with_their_scope_and_counts_priv_s_citers_beyond(world):
    scopes = neighboured(world)
    found = ok(world.tessr(scopes.priv, "brief", spelled("pub::@-1"), "--json"), "brief").json()
    assert [(item["address"], item["registry"], item["scope"], item["title"]) for item in found["cites"]] == [
        (spelled("pub::@-3"), "pub::adr", "pub", "Third")], found["cites"]
    holders = sorted((item["address"] or "", item["registry"] or "") for group in found["cited_by"]
                     for item in group["citers"])
    assert holders == [("", ""), ("", ""), (spelled("@-1"), "adr"), (spelled("@-1"), "adr")], holders
    assert found["coverage"]["beyond"]["citers"] == 2, (
        "priv's @-2 and docs/more.md cite pub::@-3, a neighbour, outside the brief; pub's own citer is not counted: "
        f"{found['coverage']}")
    short = ok(world.tessr(scopes.priv, "brief", spelled("pub::@-1"), "--short", "--json"), "short").json()
    assert short["cites"]["counts"] == [{"registry": "pub::adr", "count": 1}], short["cites"]
    assert spelled("tessr brief pub::@-1 --list cites") in short["list"], short["list"]


def cites_of(world, clone, address: str) -> list[tuple]:
    found = ok(world.tessr(clone, "brief", address, "--json"), f"brief {address}").json()
    return [(item["address"], item["scope"] if "scope" in item else None, item["registry"], item["title"],
             item["code"]) for item in found["cites"]]


def test_adr33_a_local_node_s_cites_list_its_foreign_citations_with_their_scope(world):
    scopes = neighboured(world)
    own = scopes.priv / spelled("docs/adr/@-1.md")
    write_lf(own, own.read_text("utf-8") + spelled("\nThen pub::@-9, @-2, pub::@-1 again and nope::@-1.\n"))
    assert cites_of(world, scopes.priv, spelled("@-1")) == [
        (spelled("pub::@-1"), "pub", "pub::adr", "Engine", None),
        (spelled("pub::@-1.2"), "pub", "pub::adr", "Second", None),
        (spelled("pub::@-9"), "pub", None, None, "E-RESOLVE-UNKNOWN"),
        (spelled("@-2"), None, "adr", "Other", None),
        (spelled("nope::@-1"), "nope", None, None, "E-CITE-SCOPE")]
    short = ok(world.tessr(scopes.priv, "brief", spelled("@-1"), "--short", "--json"), "short").json()
    assert short["cites"]["counts"] == [{"registry": "adr", "count": 1}, {"registry": "pub::adr", "count": 2},
                                        {"registry": None, "count": 2}], short["cites"]


def test_adr33_before_a_fetch_a_local_node_s_foreign_cites_are_unfetched(world):
    scopes = scopes_fixture(world)
    own = scopes.priv / spelled("docs/adr/@-1.md")
    write_lf(own, own.read_text("utf-8") + spelled("\nIt cites pub::@-1.\n"))
    world.git(scopes.priv, "add", "-A")
    found = ok(world.tessr(scopes.priv, "brief", spelled("@-1"), "--tree", "staged", "--json"), "brief").json()
    assert [(item["address"], item["scope"], item["code"]) for item in found["cites"]] == [
        (spelled("pub::@-1"), "pub", "E-SCOPE-UNFETCHED")], "the staged tree fetches nothing: " + str(found["cites"])


def test_adr33_a_local_node_cites_a_foreign_name_with_its_scope(world):
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    own = scopes.priv / spelled("docs/adr/@-1.md")
    write_lf(own, own.read_text("utf-8") + "\nRead pub::desired state and pub::Ledgr.\n")
    assert cites_of(world, scopes.priv, spelled("@-1")) == [
        (f"pub::{TERM}-{NUMBER['Desired state']}", "pub", "pub::lexicon", "Desired state", None),
        ("pub::Ledgr", "pub", None, None, "E-RESOLVE-UNKNOWN")]


def test_adr33_a_local_node_s_citers_leave_a_foreign_citation_out_and_the_graph_lists_it_with_its_scope(world):
    scopes = neighboured(world)
    local = ok(world.tessr(scopes.priv, "brief", spelled("@-1"), "--json"), "brief").json()
    assert local["cited_by"] == [], local["cited_by"]
    graph = ok(world.tessr(scopes.priv, "system", "graph", "--json"), "graph").json()
    listed = [(item["root"], item["span"], item["scope"], item["verdict"], item["to"]) for item in graph["citations"]]
    assert listed == [(spelled("@-1"), spelled("pub::@-1"), "pub", "verified", spelled("@-1")),
                      (spelled("@-1"), spelled("pub::@-1.2"), "pub", "verified", spelled("@-1.2")),
                      (spelled("@-2"), spelled("pub::@-3"), "pub", "verified", spelled("@-3"))], (
        f"priv's @-1 and @-2 cite pub alone, so the graph lists each of those Citations under scope pub: {listed}")
    assert not [node for node in graph["nodes"] if node["address"] == spelled("@-3")], "priv allocated no @-3, so a node @-3 would be pub's, which the graph never holds"


def test_ac429_the_mcp_door_answers_a_foreign_resolve_brief_cites_and_citers(world):
    scopes = neighboured(world)
    declare_mcp(world, scopes.priv)
    world.git(scopes.priv, "push", "-q", "origin", "main")
    world.git(scopes.priv, "fetch", "-q")
    door = Mcp(world, scopes.priv)
    try:
        for tool, argv in (("resolve", ("resolve", spelled("pub::@-1.2"))), ("brief", ("brief", spelled("pub::@-1")))):
            answered = door.data(tool, {"address": spelled(argv[1])})
            said = ok(world.tessr(scopes.priv, *argv, "--json"), " ".join(argv)).json()
            shared = sorted(set(said) - {"fetched"})
            assert {key: answered.get(key) for key in shared} == {key: said[key] for key in shared}, tool
            assert answered["scope"] == "pub" and answered["scope_stamp"].startswith("scope pub at "), answered
        cites = door.data("cites", {"address": spelled("pub::@-1")})
        listed = [(item["address"], item["scope"]) for item in cites["cites"]]
        assert cites["address"] == spelled("pub::@-1") and listed == [(spelled("pub::@-3"), "pub")], cites
        citers = door.data("citers", {"address": spelled("pub::@-1")})
        assert [(item["path"], item["address"], item["scope"]) for item in citers["citers"]] == [
            (spelled("docs/adr/@-1.md"), spelled("pub::@-1"), "pub"),
            (spelled("docs/adr/@-1.md"), spelled("pub::@-1.2"), "pub"),
            (CITING, spelled("pub::@-1"), "pub"), (CITING, spelled("pub::@-1.2"), "pub")], citers["citers"]
        line = (scopes.priv / CITING).read_text("utf-8").splitlines()[2]
        assert citers["citers"][2]["range"] == {"line": 3, "start": line.index("pub::"),
                                                "end": line.index("pub::") + len(spelled("pub::@-1"))}, citers
        local = door.data("citers", {"address": spelled("@-1")})
        assert local["citers"] == [], f"a foreign Citation is never a citer of the local @-1: {local['citers']}"
    finally:
        assert door.close() == 0


def test_adr33_a_foreign_node_s_own_foreign_citations_are_not_listed_as_its_scope_s(world):
    scopes = scopes_fixture(world)
    write_lf(scopes.pub / spelled("docs/adr/@-1.md"), spelled(ENGINE + "\nSee other::@-1 and @-2.\n"))
    world.git(scopes.pub, "add", "-A")
    world.git(scopes.pub, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "pub cites a scope of its own")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    found = ok(world.tessr(scopes.priv, "brief", spelled("pub::@-1"), "--json"), "brief").json()
    assert [item["address"] for item in found["cites"]] == [spelled("pub::@-2")], (
        f"other:: is pub's own scope, which priv cannot read: {found['cites']}")
