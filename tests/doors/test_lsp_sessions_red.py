"""Editor sessions the language server answers wrongly or does not survive, each found by `tests/doors/fuzz_lsp.py` or a
probe beside it and each red on the tree it was written against."""

from __future__ import annotations

import json
import time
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


@pytest.mark.parametrize("nested", ["> " * 1000 + "x DEC-99\n", "".join("  " * depth + "- x\n" for depth in range(600))],
                         ids=["block-quotes", "list-items"])
def test_a_deeply_nested_document_is_judged_or_refused_never_an_internal_error(world, nested):
    """UG-5.1: the errors `tessr check` would report arrive as diagnostics. In a document nested deep enough, the
    judgement ends in `RecursionError`, answered `E-ENGINE-INTERNAL`: `tessr check` exits 2, and the editor shows no
    diagnostic of any file of the clone while that buffer is open."""
    repo = by_name_alone(world, brief_repo(world))
    write_lf(repo / "README.md", CITES + "\n" + nested)
    checked = world.tessr(repo, "check", "--json")
    assert b"E-ENGINE-INTERNAL" not in checked.out.encode(), checked.out[:300]
    assert "DEC-99" in refused_ids(world, repo)


def test_a_long_line_of_names_and_citations_is_answered_within_ten_seconds(world):
    """A line that writes a declared name and two Citations 10 000 times, 360 kB, as a generated one-line file may:
    `naming._Lines.blocked_span` reads every Citation of the line for each name of it, so the first hover waits about
    21 s on the machine this was written on, 5 s at half the length, and over 60 s at twice."""
    repo = by_name_alone(world, brief_repo(world))
    session = Session(world, repo)
    assert card(session, (repo / "README.md").as_uri()) is None, "the engine is warm"
    uri = opened(session, repo / "README.md", "See DEC-2 and DEC-99 by the Ledger. " * 10_000 + "\n")
    began = time.monotonic()
    assert card(session, uri) == "**DEC-2** · Ledger per registry"
    waited = time.monotonic() - began
    session.close()
    assert waited < 10, f"the hover waited {waited:.1f} s"


def test_a_moved_entry_edited_in_a_buffer_reads_as_check_reads_it_saved(world):
    """UGD-5.1: "An open buffer's unsaved text is judged in place of the file on disk". `DEC-2`'s file is moved below its
    Registry's folder and the move staged, then an edit is typed and not saved: `check` on that text refuses
    `E-ENTRY-UNBOUND`, moved and edited in one step (UGD-9), and `DEC-2` resolves nowhere, while the editor shows no
    error and `DEC-2` opens, until the save turns it all red. With the move not staged, the editor says what `check`
    says. Shrunk from seed 69 of `fuzz_lsp.py`."""
    repo = by_name_alone(world, brief_repo(world))
    moved = repo / "docs/dec/old/DEC-2.md"
    moved.parent.mkdir()
    world.git(repo, "mv", "docs/dec/DEC-2.md", "docs/dec/old/DEC-2.md")
    typed = moved.read_text("utf-8").replace("## Context\n", "One more line.\n\n## Context\n")
    session = Session(world, repo)
    uri = opened(session, repo / "README.md", (repo / "README.md").read_text("utf-8") + "\nSee DEC-2.\n")
    opened(session, moved, typed)
    line = (repo / "README.md").read_text("utf-8").count("\n") + 1
    at = {"textDocument": {"uri": uri}, "position": {"line": line, "character": 5}}
    shown = session.request("textDocument/definition", at)
    write_lf(moved, typed)
    codes = [error["code"] for error in world.tessr(repo, "check", "--json").json()["errors"]]
    assert "E-ENTRY-UNBOUND" in codes, codes
    assert world.tessr(repo, "resolve", "DEC-2").code != 0
    session.notify("textDocument/didSave", {"textDocument": {"uri": uri}})
    assert session.request("textDocument/definition", at) is None, "the saved text reads as check reads it"
    assert shown is None, f"the same text unsaved opens {shown}"
    session.close()
