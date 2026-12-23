"""Editor sessions the language server answers wrongly or does not survive, each found by `tests/doors/fuzz_lsp.py` or a
probe beside it and each red on the tree it was written against."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support import lsp
from support.brief import brief_repo, by_name_alone
from support.lsp import Session
from support.world import SYMLINKS, write_lf

CITES = "See DEC-2 and DEC-99.\n"
"""One Citation that opens, `DEC-2` at 0:4, and one `check` refuses, `DEC-99` at 0:14."""


def opened(session: Session, document: Path, text: str) -> str:
    uri = document.as_uri()
    session.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "markdown", "version": 1,
                                                              "text": text}})
    return uri


def card(session: Session, uri: str, character: int = 5) -> str | None:
    found = session.request("textDocument/hover", {"textDocument": {"uri": uri},
                                                   "position": {"line": 0, "character": character}})
    return None if found is None else found["contents"]["value"].split("\n")[0]


def refused_ids(world, repo: Path) -> list[str]:
    return [error["found"] for error in world.tessr(repo, "check", "--json").json()["errors"]]


def test_a_document_asked_about_before_its_folder_exists_is_served_once_the_folder_exists(world):
    """UGD-5.3.7: the server answers for the documents of a Tessera clone. An editor restores the tab of a file only the
    branch `topic` holds, in a folder only that branch holds, and points at it; the person then switches to `topic`. The
    server kept "no clone" for the folder, and stays silent about every file of it until it is restarted, while
    `tessr check` refuses `DEC-99` there and a server started now shows it."""
    repo = by_name_alone(world, brief_repo(world))
    document = repo / "guides/x.md"
    world.git(repo, "switch", "-q", "-c", "topic")
    document.parent.mkdir()
    write_lf(document, CITES)
    world.commit_all(repo, "a guide")
    world.git(repo, "switch", "-q", "main")
    assert not document.parent.exists()
    session = Session(world, repo)
    assert card(session, document.as_uri()) is None, "the file is not on this branch"
    world.git(repo, "switch", "-q", "topic")
    assert refused_ids(world, repo) == ["DEC-99"]
    uri = opened(session, document, CITES)
    fresh = Session(world, repo)
    assert card(fresh, opened(fresh, document, CITES)) == "**DEC-2** · Ledger per registry"
    fresh.close()
    assert card(session, uri) == "**DEC-2** · Ledger per registry", "the older server is silent about the file"
    session.close()


def test_a_new_file_in_a_new_folder_is_served_once_saved(world):
    """UGD-5.1: "A file that was never saved is ignored until it is saved". Its folder is made by the save, as an editor
    given a new path does; the file saved and tracked is still ignored, for the server's whole life."""
    repo = by_name_alone(world, brief_repo(world))
    document = repo / "docs/new/x.md"
    session = Session(world, repo)
    uri = opened(session, document, CITES)
    assert card(session, uri) is None, "never saved"
    document.parent.mkdir()
    write_lf(document, CITES)
    world.git(repo, "add", "docs/new/x.md")
    session.notify("textDocument/didSave", {"textDocument": {"uri": uri}})
    assert refused_ids(world, repo) == ["DEC-99"]
    assert card(session, uri) == "**DEC-2** · Ledger per registry", "saved, tracked, and still ignored"
    session.close()


@SYMLINKS
def test_a_clone_opened_through_a_symbolic_link_is_served(world):
    """UG-5.2: "open the root of your clone as the folder". The folder opened is a symbolic link to the clone, where
    every `tessr` command answers; the server logs the folder as served and answers `null` for each of its documents."""
    repo = by_name_alone(world, brief_repo(world))
    link = repo.parent / "link"
    link.symlink_to(repo, target_is_directory=True)
    assert world.tessr(link, "resolve", "DEC-2").code == 0
    session = Session(world, link)
    uri = opened(session, link / "README.md", CITES)
    assert card(session, uri) == "**DEC-2** · Ledger per registry"
    session.close()


def test_a_buffer_holding_half_of_a_surrogate_pair_fails_no_engine(world):
    """UGD-5.2.3 and ADR-25: a read never ends in an internal error. A JavaScript editor's string may hold one half of a
    pair, which its JSON writes `\\ud83d`, valid JSON. While that buffer is open, no document of the clone has a card and
    the editor shows `E-ENGINE-INTERNAL` with a traceback."""
    repo = by_name_alone(world, brief_repo(world))
    session = Session(world, repo)
    opened(session, repo / "README.md", "Half \ud83d of a pair.\n")
    other = opened(session, repo / "docs/note.md", CITES)
    write_lf(repo / "docs/note.md", CITES)
    world.git(repo, "add", "docs/note.md")
    found = card(session, other)
    told = [body for body in session.transcript if b"E-ENGINE-INTERNAL" in body]
    assert not told, json.loads(told[0])["params"]["message"][:300]
    assert found == "**DEC-2** · Ledger per registry"
    session.close()


@pytest.mark.parametrize("message", [
    {"id": 90, "method": "textDocument/hover", "params": {}},
    {"id": 90, "method": "textDocument/hover", "params": [1]},
    {"id": 90, "method": "textDocument/hover", "params": {"textDocument": {"uri": "file://[x/a.md"},
                                                            "position": {"line": 0, "character": 0}}},
    {"id": 90, "method": "textDocument/hover", "params": {"textDocument": {"uri": "file:///a%00b/a.md"},
                                                            "position": {"line": 0, "character": 0}}},
    {"id": [90], "method": "textDocument/hover", "params": {}},
    {"method": "textDocument/didOpen", "params": {}},
], ids=["no-document", "params-a-list", "uri-no-parse", "uri-nul", "id-a-list", "open-no-document"])
def test_a_message_with_wrong_parameters_does_not_end_the_server(world, message):
    """UGD-5.2.2 calls the exit `an exception the server did not expect` "a defect of the server"; `tessr.brief` and
    `tessr/terminalLinks` refuse wrong parameters and serve on (ADR-25). Any other method given wrong ones ends the server
    with a traceback, and the window has no diagnostics from then on."""
    lsp_timeout, lsp.TIMEOUT = lsp.TIMEOUT, 15
    try:
        session = Session(world, by_name_alone(world, brief_repo(world)))
        session.send(message)
        assert card(session, (session.repo / "docs/lexicon.md").as_uri()) is None
        session.close()
    finally:
        lsp.TIMEOUT = lsp_timeout


def test_a_deeply_nested_message_does_not_end_the_server(world):
    """UGD-5.2.3: a message the server cannot read "is answered with an error (`-32700` or `-32600`) … and the server
    serves on". One nested past the JSON reader's depth raises `RecursionError`, which ends the server."""
    session = Session(world, by_name_alone(world, brief_repo(world)))
    body = b"[" * 200_000 + b"]" * 200_000
    session.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    session.proc.stdin.flush()
    answer = session.next_message("the refusal of a message nested too deep")
    assert answer["id"] is None and answer["error"]["code"] in (-32700, -32600), answer
    session.close()
