"""AC-draft-afeeb4-4 (ADR-33.2.3, ADR-33.2.9, ADR-33.2.11): every reader of a Scope's store takes it as never fetched
while the store was fetched from a URL the table no longer names. `check` is in `test_scopes_source.py`; here are the
commit hook, `tessr fix`, the reads of the command line, the doors, a foreign name, the hint, the editor and the
export of a Knowledge base.

`priv` first reads `pub` at its store, through the engine that then lives across the change; its table then names
`DOWN`, where nothing answers, so no reader is helped by a fetch another made."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.hint import hook_printed
from support.kb import unzipped
from support.lsp import REFUSED_MODIFIER, Session, semantic_tokens
from support.mcp import engine_post
from support.scopes import CITING, TERM, spelled
from support.scopesources import (CONFIG, DOWN, MIRROR, OTHER, PUB, TOKENS, land, offline, point, sources_fixture,
                                  stores_of, tip_of)
from support.view import ok
from support.world import run_bounded, write_lf

OWN = spelled("docs/adr/@-1.md")
MORE = "docs/more.md"


@pytest.fixture
def sources(world):
    return sources_fixture(world)


def written(world, clone: Path, rel: str, text: str) -> None:
    write_lf(clone / rel, spelled(text))
    world.git(clone, "add", rel)


def own_cites(world, sources) -> None:
    """`priv`'s own `@-1` cites `pub` by an Address and by a name, landed."""
    write_lf(sources.priv / OWN, spelled("# @-1 — Own\n\nIt cites pub::@-1.2 and pub::Ledger.\n"))
    land(world, sources.priv, "priv's own decision cites pub")


def code_of(result) -> str:
    """The code of a refused `--json` answer; `answered` for one that is none."""
    answer = json.loads(result.out)
    return answer["error"]["code"] if "error" in answer else "answered"


# -- the hook and the rewriters ----------------------------------------------------------------------------------------------

def test_the_commit_hook_passes_what_only_the_old_store_refuses(world, sources):
    # refs: AC-draft-afeeb4-4
    def commit(message: str):
        return run_bounded(["git", "commit", "-q", "-m", message], cwd=sources.priv, env=world.env,
                           capture_output=True, encoding="utf-8")

    written(world, sources.priv, MORE, "# More\n\nSee pub::@-9.\n")
    refused = commit("refused at pub's tip")
    assert refused.returncode != 0 and "E-CITE-UNKNOWN" in refused.stdout + refused.stderr, refused
    world.git(sources.priv, "rm", "-q", "--cached", MORE)
    (sources.priv / MORE).unlink()
    point(world, sources.priv, DOWN)
    written(world, sources.priv, MORE, "# More\n\nSee pub::@-9.\n")
    passed = commit("nobody can judge it")
    assert passed.returncode == 0, passed.stdout + passed.stderr


STALE = "# More\n\nSee pub::@-3.1 and pub::Old name.\n"
"""A section `pub`'s Moves file moved, and a name its Ledger retired: a rewrite of each source."""


@pytest.mark.parametrize("argv", [("fix",), ("fix", MORE)], ids=["the tree", "one file"])
def test_fix_writes_no_rewrite_that_the_old_store_gives(world, sources, argv):
    # refs: AC-draft-afeeb4-4
    written(world, sources.priv, MORE, STALE)
    planned = world.tessr(sources.priv, *argv, "--plan", "--json").json()["fix_plan"]["diff"]
    assert spelled("pub::@-3.2 and pub::New name") in planned, planned
    write_lf(sources.priv / MORE, "# More\n")
    point(world, sources.priv, DOWN)
    written(world, sources.priv, MORE, STALE)
    assert world.tessr(sources.priv, *argv, "--plan", "--json").json()["fix_plan"]["diff"] == ""
    world.tessr(sources.priv, *argv)
    assert (sources.priv / MORE).read_text("utf-8") == spelled(STALE)
    found = world.tessr(sources.priv, "check", "--fetched", "--json").json()
    assert found["errors"] == [], found["errors"]


# -- the reads of the command line ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("verb", ["resolve", "brief"])
def test_a_read_of_the_scope_is_refused_unfetched(world, sources, verb):
    # refs: AC-draft-afeeb4-4, ADR-33.2.9
    """An Address, a section and a name; of the working tree, which may fetch, and of the staged tree, which may not."""
    wanted = [spelled("pub::@-1"), spelled("pub::@-1.2"), "pub::Ledger"]
    assert [code_of(world.tessr(sources.priv, verb, argument, "--json")) for argument in wanted] == ["answered"] * 3
    point(world, sources.priv, DOWN)
    for tree in ((), ("--tree", "staged")):
        assert [code_of(world.tessr(sources.priv, verb, argument, *tree, "--json")) for argument in wanted] == \
            ["E-SCOPE-UNFETCHED"] * 3, (verb, tree)


def test_a_local_brief_lists_its_foreign_cites_unfetched(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.9
    def cites() -> list[tuple]:
        found = ok(world.tessr(sources.priv, "brief", spelled("@-1"), "--json"), "brief").json()
        return [(item["scope"], item["title"], item["code"], item["verdict"]) for item in found["cites"]]

    own_cites(world, sources)
    assert cites() == [("pub", "Second", None, "verified"), ("pub", "Ledger", None, "verified")]
    point(world, sources.priv, DOWN)
    assert cites() == [("pub", None, "E-SCOPE-UNFETCHED", "unverified")] * 2


def test_a_foreign_name_and_a_name_s_number_are_unverified(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.11
    """At the old store: verified, retired, unknown, and a number, `E-CITE-NAME-NUMBER`. A name of a scope never fetched
    ends at its head."""
    text = f"# More\n\nSee pub::Ledger, pub::Old name, pub::Ledgr and pub::{TERM}-1.\n"

    def judged() -> tuple[list[str], list[str]]:
        found = world.tessr(sources.priv, "check", "--tree", "staged", "--fetched", "--json").json()
        return ([error["code"] for error in found["errors"] if error["location"].startswith(MORE)],
                [item["token"] for item in found["unverified"] if item["location"].startswith(MORE)])

    written(world, sources.priv, MORE, text)
    assert judged() == (["E-CITE-NAME-RETIRED", "E-CITE-UNKNOWN", "E-CITE-NAME-NUMBER"], [])
    write_lf(sources.priv / MORE, "# More\n")
    point(world, sources.priv, DOWN)
    written(world, sources.priv, MORE, text)
    assert judged() == ([], ["pub::Ledger", "pub::Old", "pub::Ledgr", f"pub::{TERM}-1"])


def test_a_bare_name_is_offered_from_no_store_of_another_url(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.11
    def offered() -> bool:
        found = world.tessr(sources.priv, "brief", "Ledger")
        assert found.code == 1 and "E-BRIEF-TERM" in found.err, found.err
        return "tessr brief pub::Ledger" in found.err

    assert offered()
    point(world, sources.priv, DOWN)
    assert not offered()


# -- the doors -------------------------------------------------------------------------------------------------------------------

def test_the_mcp_door_answers_nothing_of_the_old_store(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.9
    """Each read of the door that takes a foreign Address, then `cites` of a local node, which describes what it cites."""
    def answered() -> dict[str, str]:
        out = {}
        for path in ("/v1/resolve", "/v1/brief", "/v1/cites", "/v1/citers"):
            _, data = engine_post(world, sources.priv, "POST", path, {"address": TOKENS[0], "argument": TOKENS[0],
                                                                      "term": TOKENS[0]})
            answer = json.loads(data)
            out[path] = answer["error"]["code"] if "error" in answer else answer["scope"]
        _, data = engine_post(world, sources.priv, "POST", "/v1/cites", {"address": spelled("@-1")})
        out["a local node"] = ", ".join(str(item["title"]) for item in json.loads(data)["cites"])
        return out

    own_cites(world, sources)
    ok(world.tessr(sources.priv, "status"), "status, starting the engine")
    reads = ("/v1/resolve", "/v1/brief", "/v1/cites", "/v1/citers")
    assert answered() == {**dict.fromkeys(reads, "pub"), "a local node": "Second, Ledger"}
    point(world, sources.priv, DOWN)
    assert answered() == {**dict.fromkeys(reads, "E-SCOPE-UNFETCHED"), "a local node": "None, None"}


def test_the_hint_names_nothing_of_the_old_store(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-33.2.9
    prompt = spelled("What does pub::@-1.2 say?")
    assert spelled("pub::@-1.2") in hook_printed(world, sources.priv, prompt)
    point(world, sources.priv, DOWN)
    assert spelled("tessr brief pub::@-1.2") not in hook_printed(world, sources.priv, prompt)


# -- the editor ------------------------------------------------------------------------------------------------------------------

def files_of(directory: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in directory.rglob("*") if path.is_file()}


def reported(session: Session, before: dict[Path, bytes], after: dict[Path, bytes]) -> None:
    """The paths created, changed and deleted between two readings, told to the server as an editor tells them."""
    session.notify("workspace/didChangeWatchedFiles", {"changes": [
        {"uri": path.as_uri(), "type": 1 if path not in before else 3 if path not in after else 2}
        for path in sorted({*before, *after}) if before.get(path) != after.get(path)]})


def test_one_editor_session_follows_the_url_and_the_fetch_of_a_mirror(world, sources):
    # refs: AC-draft-afeeb4-4, ADR-25.2.6.1, ADR-25.2.10
    """The token of `pub`'s wrong id carries `refused`, and a foreign Address its card and its citers, at the store; none
    once the table names a mirror; again once `tessr system fetch`, outside the session, fetched it. That fetch moves
    no ref, so the record of its URL is all that tells the server and the kept graph of it."""
    clone, wrong = sources.priv, (2, (sources.priv / CITING).read_text("utf-8").split("\n")[2].index(TOKENS[2]))

    def shown(session: Session) -> tuple[list[tuple[int, int]], bool, int]:
        refused = [(line, column) for line, column, _, modifiers in semantic_tokens(session, CITING)
                   if modifiers == REFUSED_MODIFIER]
        at = session.at(CITING, 2, len(spelled("See pub::@-1, pub")))
        references = session.request("textDocument/references", {**at, "context": {"includeDeclaration": False}})
        return refused, session.request("textDocument/hover", at) is not None, len(references or [])

    ok(world.tessr(clone, "status"), "status, starting the engine")
    session = Session(world, clone)
    try:
        uri = session.open(CITING)
        assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
        assert shown(session) == ([wrong], True, 1)
        point(world, clone, MIRROR)
        assert shown(session) == ([], False, 0), "answered from the store of the old URL"
        session.notify("workspace/didChangeWatchedFiles", {"changes": [{"uri": (clone / CONFIG).as_uri(), "type": 2}]})
        assert session.diagnostics(uri) == [], "a finding of the old store stands"
        before = files_of(stores_of(world, clone))
        ok(world.tessr(clone, "system", "fetch"), "the mirror fetched outside the session")
        assert shown(session) == ([wrong], True, 1), "answered as before the fetch"
        reported(session, before, files_of(stores_of(world, clone)))
        assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
    finally:
        session.close()


# -- the Knowledge base ------------------------------------------------------------------------------------------------------------

POLICY = """schema = 1

[views.whole]
include = ["adr"]
open = []
dangling = "mark"
"""


@pytest.mark.parametrize("historic", [False, True], ids=["cited", "cited in history alone"])
def test_the_export_writes_the_scope_as_never_fetched(world, sources, historic):
    # refs: AC-draft-afeeb4-4, ADR-30.2.1
    """`check` judges no Citation in history, so the export reads that scope's store by itself."""
    def exported(name: str) -> dict:
        commit = world.git(sources.priv, "rev-parse", "HEAD")
        file, policy = world.root / f"{name}.kb.zip", world.root / "views.toml"
        write_lf(policy, POLICY)
        ok(world.tessr(sources.priv, "kb", "export", "whole", "--policy", str(policy), "--tree", commit, "--out",
                       str(file)), "kb export")
        manifest = json.loads(unzipped(file.read_bytes())["manifest.json"])
        return manifest["stamp"]["scopes"]["pub"] if "stamp" in manifest else manifest["scopes"]["pub"]

    write_lf(sources.priv / CITING, "# Notes\n")
    if historic:
        text = (sources.priv / CONFIG).read_text("utf-8")
        assert "[citations]" not in text, text
        write_lf(sources.priv / CONFIG, text + f'\n[citations]\nhistory = ["{OWN}"]\n')
    own_cites(world, sources)
    first = exported("first")
    assert first["tip"] == tip_of(world, sources.remote(PUB)) and first["identity"], first
    point(world, sources.priv, DOWN)
    assert set(exported("second").values()) == {None}
    point(world, sources.priv, OTHER)
    ok(world.tessr(sources.priv, "system", "fetch"), "fetch")
    assert exported("third")["tip"] == tip_of(world, sources.remote(OTHER)) or offline(world, sources.priv)
