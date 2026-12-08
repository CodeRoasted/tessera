"""The LSP door (UG-5.1): AC-83 to AC-87, AC-217, AC-220, AC-221's LSP clause, AC-222 to AC-224, AC-227's agreement of a text's links with
the semantic tokens, and AC-228's `tessr/terminalLinks`. Every test drives `tessr system lsp`
over stdio, as an editor does, against a fixture repository (a window of several folders for AC-222), and compares its
answers with the CLI's (`resolve --json`, `brief --json`, `check`)."""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import warnings
from functools import cache
from io import BytesIO
from pathlib import Path

import pytest

from support.brief import EXTENSION, REPO_FILES, adopt, brief_repo, by_name_alone, keyed_registries, keyed_repo, remote_pair, text
from support.builds import DOOR_MODULES
from support.check import offline
from support.front_matter import DEC_1, DEC_4, front_matter_repo
from support.lsp import ClaudeCodeDrift, Session, citations_of, uri_path
from support.required import absent
from support.refused import (CITES, CITES_TEXT, IGNORED_UNKNOWN, ITEMS, RECORD, RECORD_TEXT, REFUSED_FILES,
                             REFUSED_REGISTRIES, refused_repo)
from support.world import (FIXTURES, FORMS_REGISTRIES, SPEC_FORM, SRC, local_repo_with, run_bounded,
                           write_lf)
from tessr.doors import lsp
from tessr.doors.lsp import (BREAK, JOIN, SERVER_NOT_INITIALIZED, TERMINAL_LINKS, ResponseError, Server, _tooltip,
                             frame)
from tessr.foundation.errors import fail, rendered
from tessr.foundation.wire import UNANSWERED


def is_published(body: bytes) -> bool:
    return json.loads(body).get("method") == "textDocument/publishDiagnostics"


def cli_json(world, repo: Path, *argv: str) -> dict:
    result = world.tessr(repo, *argv, "--json")
    assert result.code == 0, result.out
    return result.json()


# -- AC-83 --------------------------------------------------------------------------------------------------

def test_ac83_initialize_advertises_the_door(world):
    repo = brief_repo(world)
    session = Session(world, repo)
    caps = session.capabilities
    assert caps["hoverProvider"] is True and caps["definitionProvider"] is True, caps
    assert caps["referencesProvider"] is True and caps["renameProvider"] == {"prepareProvider": True}, caps
    assert caps["completionProvider"]["triggerCharacters"] == ["-", "."], caps
    assert caps["textDocumentSync"]["openClose"] is True and caps["textDocumentSync"]["change"] == 1, caps
    assert "publishDiagnostics" in caps["experimental"]["tessrDiagnostics"], caps
    assert caps["positionEncoding"] == "utf-16", caps
    session.close()


def test_ac83_hover_definition_references_equal_the_cli(world):
    repo = brief_repo(world)
    session = Session(world, repo)
    for path, line, column, address in citations_of(repo):
        token = (repo / path).read_text("utf-8").split("\n")[line][column:column + len(address)]
        assert token == address, f"the fixture moved: {path}:{line + 1} holds {token!r} at {column}"
        resolved = cli_json(world, repo, "resolve", address)
        node = cli_json(world, repo, "brief", address)["node"]
        hover = session.request("textDocument/hover", session.at(path, line, column + 1))
        expected_range = {"start": {"line": line, "character": column},
                          "end": {"line": line, "character": column + len(address)}}
        assert hover["range"] == expected_range, (address, hover)
        card = hover["contents"]["value"]
        assert card.split("\n")[0] == f"**{address}** · {node['title']}", card
        assert card.split("\n")[2] == (f"`{resolved['registry']}` ({node['registry_title']}) · "
                                       f"{resolved['path']}:{node['lines'][0]} · {resolved['state']}"), card
        definition = session.request("textDocument/definition", session.at(path, line, column))
        assert definition == {"uri": (repo / resolved["path"]).as_uri(),
                              "range": {"start": {"line": resolved["lines"][0] - 1, "character": 0},
                                        "end": {"line": resolved["lines"][0] - 1, "character": 0}}}, definition
        references = session.request("textDocument/references", {**session.at(path, line, column),
                                                                  "context": {"includeDeclaration": False}})
        citers = [(item["path"], item["line"]) for group in cli_json(world, repo, "brief", address)["cited_by"]
                  for item in group["citers"]]
        assert [(uri_path(ref["uri"]).relative_to(repo).as_posix(), ref["range"]["start"]["line"] + 1)
                for ref in references] == sorted(citers, key=lambda item: (item[0].encode(), item[1])), references
        assert {"uri": (repo / path).as_uri(), "range": expected_range} in references, references
    session.close()


@pytest.mark.skipif(os.name != "nt", reason="a drive letter exists on Windows only")
@pytest.mark.parametrize("spelling", ["vscode", "literal"])
def test_ac188_a_drive_letter_uri_answers_hover(world, spelling):
    """AC-188: VS Code writes `file:///c%3A/<path>`, other editors `file:///C:/<path>`; both name the document."""
    repo = brief_repo(world)
    session = Session(world, repo)
    path, line, column, address = citations_of(repo)[0]
    drive, rest = (repo / path).as_uri()[len("file:///"):].split(":", 1)
    uri = f"file:///{drive.lower()}%3A{rest}" if spelling == "vscode" else f"file:///{drive.upper()}:{rest}"
    hover = session.request("textDocument/hover", {"textDocument": {"uri": uri},
                                                   "position": {"line": line, "character": column + 1}})
    assert hover is not None and hover["contents"]["value"].startswith(f"**{address}**"), (uri, hover)
    session.close()


def test_ac83_cards_carry_the_lead_paragraph_or_the_fields(world):
    repo = keyed_repo(world)
    session = Session(world, repo)
    row = session.request("textDocument/hover", session.at("README.md", 2, 27))["contents"]["value"]
    assert row == ("**LEX-3** · Ledger\n\n`lexicon` (Lexicon) · docs/lexicon.md:11 · bound\n\n"
                   "Term: Ledger  \nMeaning: The per-registry allocation history; its layout is DEC-2.d4, its writer "
                   "DEC-1.  "), row
    section = session.request("textDocument/hover", session.at("docs/lexicon.md", 10, 90))["contents"]["value"]
    assert section == ("**DEC-2.d4** · D4\n\n`dec` (Decisions) · docs/dec/DEC-2.md:7 · bound\n\n*Lead paragraph:*\n\n"
                       "Each registry keeps its own ledger ref."), section
    nothing = session.request("textDocument/hover", session.at("README.md", 0, 2))
    assert nothing is None, nothing
    session.close()


def test_ac83_references_from_a_declaration(world):
    repo = brief_repo(world)
    session = Session(world, repo)
    references = session.request("textDocument/references", {**session.at("docs/dec/DEC-2.md", 6, 3),
                                                              "context": {"includeDeclaration": True}})
    assert references == [
        {"uri": (repo / "docs/dec/DEC-2.md").as_uri(),
         "range": {"start": {"line": 6, "character": 0}, "end": {"line": 6, "character": 0}}},
        {"uri": (repo / "docs/lexicon.md").as_uri(),
         "range": {"start": {"line": 10, "character": 85}, "end": {"line": 10, "character": 93}}}], references
    session.close()


ORDERED_CITERS = {"Z.md": "# Z\n\nTwice: LEX-3, then LEX-3.\n", "a.md": "# a\n\nLEX-3.\n"}
"""Two committed files that cite `LEX-3` beside the fixture's README and NOTE-1: `Z.md` twice on one line, so the column
breaks a tie; `Z.md` and `a.md` sort `README.md`, `Z.md`, `a.md`, `docs/…` by UTF-8 bytes, and otherwise when the
case is folded."""


def test_ac83_references_are_by_path_bytes_line_and_column_after_the_node_s_own_line(world):
    """References on `LEX-3` with `includeDeclaration`: the node's own line (`docs/lexicon.md`, which sorts after
    `README.md`) first, then every citation by path (UTF-8 bytes), line, column; without it, the same citations."""
    repo = keyed_repo(world)
    for rel, content in ORDERED_CITERS.items():
        write_lf(repo / rel, content)
    world.commit_all(repo, "two more citers of LEX-3")
    session = Session(world, repo)

    def at(rel: str, line: int, column: int) -> dict:
        return {"uri": (repo / rel).as_uri(), "range": {"start": {"line": line, "character": column},
                                                        "end": {"line": line, "character": column + len("LEX-3")}}}

    citers = [at("README.md", 2, 25), at("Z.md", 2, 7), at("Z.md", 2, 19), at("a.md", 2, 0),
              at("docs/design-notes/NOTE-1.md", 3, 41)]
    declaration = {"uri": (repo / "docs/lexicon.md").as_uri(),
                   "range": {"start": {"line": 10, "character": 0}, "end": {"line": 10, "character": 0}}}
    for include, expected in ((True, [declaration, *citers]), (False, citers)):
        found = session.request("textDocument/references", {**session.at("a.md", 2, 1),
                                                             "context": {"includeDeclaration": include}})
        assert found == expected, (include, found)
    session.close()


def test_ac83_tessr_brief_of_an_address_or_name_reads_the_window_s_one_candidate_clone(world):
    """`[{"address": "Ledger"}]` answers, as text, the brief `tessr brief Ledger` prints in the window's one candidate
    clone, whichever folder holds the editor's working directory, the second clone's row reading otherwise; in a
    window of both clones it answers `null`: the server never guesses between them (ADR-25.2.1)."""
    first, second = brief_repo(world, "first"), brief_repo(world, "second")
    lexicon = second / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8").replace("allocation history", "allocation record"))
    printed = {}
    for clone in (first, second):
        shown = world.tessr(clone, "brief", "Ledger")
        assert shown.code == 0, shown.out + shown.err
        printed[clone] = shown.out
    assert printed[first] != printed[second], "the two clones' briefs must differ for the order to show"
    for folders in ([first], [second], [first, second]):
        session = Session(world, second, folders=folders)
        answer = session.request("workspace/executeCommand", {"command": "tessr.brief", "arguments": [{"address": "Ledger"}]})
        session.close()
        expected = printed[folders[0]].removesuffix("\n") if len(folders) == 1 else None
        assert answer == expected, (folders, answer)


def test_ac83_tessr_brief_at_a_position_is_the_brief_of_the_address_or_name_there(world, tmp_path):
    """`[<uri>, <position>]`: on the Address `LEX-3`, the brief `tessr brief LEX-3` prints; on the declared name
    `Ledger`, a Citation of `LEX-3`, the same brief; in a document no served clone holds, `null`."""
    repo = brief_repo(world)
    printed = {term: world.tessr(repo, "brief", term) for term in ("LEX-3",)}
    assert all(shown.code == 0 for shown in printed.values()), printed
    session = Session(world, repo)
    readme = (repo / "README.md").as_uri()

    def brief(uri: str, line: int, character: int):
        return session.request("workspace/executeCommand", {
            "command": "tessr.brief", "arguments": [uri, {"line": line, "character": character}]})

    assert brief(readme, 2, 26) + "\n" == printed["LEX-3"].out
    assert brief(readme, 2, 6) + "\n" == printed["LEX-3"].out
    outside = tmp_path / "elsewhere.md"
    write_lf(outside, "LEX-3\n")
    assert brief(outside.as_uri(), 0, 1) is None
    session.close()


def test_ac83_tessr_brief_where_no_address_and_no_name_stands_is_the_e_brief_term_refusal(world):
    """At a position of a served file with no Address and no name (a blank line, a word no row declares), and for a
    term the clone does not declare, `tessr.brief` answers the engine's `E-BRIEF-TERM` refusal as an error response
    (`-32803`); the term's refusal is the one `tessr brief <term> --json` prints, passed through."""
    repo = brief_repo(world)
    refused = world.tessr(repo, "brief", "Ledgerz", "--json")
    assert refused.code == 1, refused.out
    printed = refused.error()
    session = Session(world, repo)
    readme = (repo / "README.md").as_uri()
    for arguments in ([readme, {"line": 1, "character": 0}], [readme, {"line": 2, "character": 13}],
                      [{"address": "Ledgerz"}]):
        answer = session.call("workspace/executeCommand", {"command": "tessr.brief", "arguments": arguments})
        assert "result" not in answer and answer["error"]["code"] == -32803, (arguments, answer)
        assert answer["error"]["data"]["code"] == "E-BRIEF-TERM", (arguments, answer)
    assert answer["error"]["data"] == printed, (answer, printed)
    session.close()


def test_ac83_tessr_brief_of_an_address_or_name_with_no_clone_served_is_null(world):
    """A window whose one folder is a git repository with no `.tessera/`: the address form answers `null`."""
    plain = world.repo("plain")
    write_lf(plain / "notes.md", "The Ledger.\n")
    world.commit_all(plain, "no Tessera here")
    session = Session(world, plain)
    assert session.request("workspace/executeCommand", {"command": "tessr.brief",
                                                        "arguments": [{"address": "Ledger"}]}) is None
    session.close()


README_URI = "<the README's uri>"
"""Stands, in `OTHER_ARGUMENTS`, for the `file:` URI of the fixture's README, which a test knows only once it runs."""
OTHER_ARGUMENTS = {
    "absent": None, "none": [], "null": [None], "a-bare-string": ["Ledger"], "a-term-key": [{"term": "Ledger"}],
    "an-address-and-more": [{"address": "Ledger", "tree": "HEAD"}, 1],
    "two-addresses": [{"address": "Ledger"}, {"address": "Engine"}],
    "a-uri-and-no-position": [README_URI, "2:26"], "a-position-and-no-uri": [2, {"line": 2, "character": 26}],
    "three": [README_URI, {"line": 2, "character": 26}, None],
    "an-address-not-a-string": [{"address": 3}], "a-line-not-an-int": [README_URI, {"line": "2", "character": 26}],
    "a-bool-line": [README_URI, {"line": True, "character": 26}],
    "a-negative-line": [README_URI, {"line": -1, "character": 0}],
}
"""Arguments of `tessr.brief` that are neither `[{"address": <a>}]` nor `[<uri>, <position>]`, `[{"term": <t>}]`
among them: the command names its argument as the MCP door's `brief` tool does."""


@pytest.mark.parametrize("arguments", list(OTHER_ARGUMENTS.values()), ids=list(OTHER_ARGUMENTS))
def test_ac83_tessr_brief_with_other_arguments_is_refused_invalid_request(world, arguments):
    """Each is answered InvalidRequest (`-32600`), and the server reads on: the next `tessr.brief` is answered."""
    repo = brief_repo(world)
    session = Session(world, repo)
    readme = (repo / "README.md").as_uri()
    params = {"command": "tessr.brief"}
    if arguments is not None:
        params["arguments"] = [readme if argument == README_URI else argument for argument in arguments]
    answer = session.call("workspace/executeCommand", params)
    assert "result" not in answer and answer["error"]["code"] == -32600, answer
    assert session.request("workspace/executeCommand", {"command": "tessr.brief", "arguments": [{"address": "Ledger"}]})
    session.close()


@pytest.mark.parametrize("params", [
    {"command": "tessr.brief", "arguments": "Ledger"}, {"command": "tessr.brief", "arguments": 5},
    {"command": "tessr.brief", "arguments": {"address": "Ledger"}}, ["tessr.brief", [{"address": "Ledger"}]],
], ids=["arguments-a-string", "arguments-a-number", "arguments-an-object", "params-an-array"])
def test_ac83_tessr_brief_with_arguments_or_params_of_another_type_is_refused_invalid_request(world, params):
    """`arguments` that is no array, or `params` that is no object, is answered InvalidRequest (`-32600`), and the
    server reads on: the next `tessr.brief` is answered."""
    repo = brief_repo(world)
    session = Session(world, repo)
    answer = session.call("workspace/executeCommand", params)
    assert "result" not in answer and answer["error"]["code"] == -32600, answer
    assert session.request("workspace/executeCommand", {"command": "tessr.brief", "arguments": [{"address": "Ledger"}]})
    session.close()


def test_ac83_another_command_is_refused_method_not_found(world):
    repo = brief_repo(world)
    session = Session(world, repo)
    for command in ("tessr.other", "tessr.Brief", ""):
        answer = session.call("workspace/executeCommand", {"command": command, "arguments": [{"address": "Ledger"}]})
        assert "result" not in answer and answer["error"]["code"] == -32601, (command, answer)
    session.close()


UNREADABLE_CARD_LINE = "configuration: default branch (the working tree's .tessera/ is unreadable)"


def _break_syntax(repo: Path) -> str:
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + "\n[unterminated\n")
    return ".tessera/registries.toml"


def _break_schema(repo: Path) -> str:
    config = repo / ".tessera/registries.toml"
    before = config.read_text("utf-8")
    after = before.replace('title = "Decisions"', "title = 7")
    assert after != before, before
    write_lf(config, after)
    return ".tessera/registries.toml"


def _lenient_reads(session: Session, path: str, line: int, column: int) -> tuple:
    """Hover, definition, references (with the declaration) and completion at one citation."""
    hover = session.request("textDocument/hover", session.at(path, line, column + 1))
    definition = session.request("textDocument/definition", session.at(path, line, column))
    references = session.request("textDocument/references", {**session.at(path, line, column),
                                                              "context": {"includeDeclaration": True}})
    completion = session.request("textDocument/completion", session.at(path, line, column + len("LEX-")))
    return hover, definition, references, completion


def _published_configuration_error(world, repo: Path, session: Session, path: str, address: str, code: str,
                                   config: str) -> None:
    """Diagnostics stay `check`'s: `code` is published on the configuration file `config`, alone, or, that file
    being absent from the working tree, shown as a message (an error located in no file of the tree); the CLI's
    `resolve --tree worktree` refuses with it."""
    session.open(path)
    if (repo / config).is_file():
        published = session.diagnostics((repo / config).as_uri())
        assert [item["code"] for item in published] == [code], published
        assert published[0]["message"].startswith(f"tessr: error[{code}]: {config}"), published
    else:
        shown = session.shown()
        assert shown.startswith(f"tessr: error[{code}]: {config}: "), shown
    refused = world.tessr(repo, "resolve", address, "--tree", "worktree", "--json")
    assert refused.code != 0, refused.out
    errors = refused.error()
    assert [error["code"] for error in (errors if isinstance(errors, list) else [errors])] == [code], refused.out


@pytest.mark.parametrize("unreadable, code", [(_break_syntax, "E-CONFIG-SYNTAX"),
                                              (_break_schema, "E-CONFIG-SCHEMA")],
                         ids=["syntax", "schema"])
def test_ac83_an_unreadable_working_tree_configuration_answers_with_the_default_branch(world, unreadable, code):
    """UGD-7.1, UG-1.4: while the working tree's `.tessera/` is unreadable, hover, definition,
    references and completion answer with the default branch's configuration (located from `HEAD`'s committed
    `.tessera/` when the working tree cannot name it) and the card says so; diagnostics stay `check`'s; the
    CLI's `resolve` still refuses."""
    repo = keyed_repo(world)
    path, line, column, address = citations_of(repo)[0]
    session = Session(world, repo)
    readable = _lenient_reads(session, path, line, column)
    assert UNREADABLE_CARD_LINE not in readable[0]["contents"]["value"], readable[0]
    card = session.request("completionItem/resolve", readable[3]["items"][0])["documentation"]["value"]
    assert UNREADABLE_CARD_LINE not in card, card
    config = unreadable(repo)
    hover, definition, references, completion = _lenient_reads(session, path, line, column)
    resolved = session.request("completionItem/resolve", completion["items"][0])
    assert resolved["documentation"]["value"] == card + "\n\n" + UNREADABLE_CARD_LINE, (card, resolved)
    expected_card = readable[0]["contents"]["value"] + "\n\n" + UNREADABLE_CARD_LINE
    assert hover == {**readable[0], "contents": {"kind": "markdown", "value": expected_card}}, (readable[0], hover)
    assert definition == readable[1], (readable[1], definition)
    assert references == readable[2] and references, (readable[2], references)
    assert completion == readable[3] and completion["items"], (readable[3], completion)
    _published_configuration_error(world, repo, session, path, address, code, config)
    session.close()


def test_ac83_both_configurations_unreadable_answers_nothing(world):
    """UG-1.4: when `HEAD`'s committed `.tessera/` cannot name the default branch either, the LSP's reads
    answer nothing, though the default branch itself is intact, and only the diagnostic is published."""
    repo = brief_repo(world)
    path, line, column, address = citations_of(repo)[0]
    world.git(repo, "switch", "-q", "-c", "feature")
    config = _break_syntax(repo)
    world.commit_all(repo, "an unreadable configuration on the feature branch")
    session = Session(world, repo)
    answered = _lenient_reads(session, path, line, column)
    assert answered == (None, None, None, None), answered
    _published_configuration_error(world, repo, session, path, address, "E-CONFIG-SYNTAX", config)
    session.close()


def test_ac272_a_key_in_remote_mode_answers_with_the_default_branch_until_no_head_is_recorded(world):
    """AC-272 and AC-304, the language server: in a clone of a remote, the working tree's configuration naming
    `default_branch = "feature"`, a schema defect in remote mode: hover, definition and references answer with the
    default branch's configuration, and `E-CONFIG-SCHEMA` is published on `.tessera/registries.toml`. Once the clone
    records no HEAD for the remote, the reads answer `null`; with the key removed again, the error, located in no file
    of the tree, is shown; and no read answers an error response (`Session.request`)."""
    remote = world.seeded_remote(text(".tessera/registries.toml"), {rel: text(rel) for rel in REPO_FILES})
    a = world.clone(remote, "a")
    adopt(world, a, rows=False)
    path, line, column, _ = citations_of(a)[0]
    session = Session(world, a)
    readable = _lenient_reads(session, path, line, column)
    assert all(readable), readable
    configuration = (a / ".tessera/registries.toml").read_text("utf-8")
    assert configuration.count('name = "brief"\n') == 1 and "default_branch" not in configuration, configuration
    write_lf(a / ".tessera/registries.toml", configuration.replace('name = "brief"\n',
                                                                  'name = "brief"\ndefault_branch = "feature"\n'))
    hover, definition, references, _ = _lenient_reads(session, path, line, column)
    assert hover is not None and hover["contents"]["value"].split("\n")[0] == \
        readable[0]["contents"]["value"].split("\n")[0], (readable[0], hover)
    assert (definition, references) == readable[1:3], (readable[1:3], definition, references)
    uri = session.open(path)
    published = session.diagnostics((a / ".tessera/registries.toml").as_uri())
    assert [item["code"] for item in published] == ["E-CONFIG-SCHEMA"], published
    world.git(a, "remote", "set-head", "origin", "--delete")
    assert _lenient_reads(session, path, line, column)[:3] == (None, None, None)
    write_lf(a / ".tessera/registries.toml", configuration)
    session.change(uri, text(path), 2)
    assert session.shown().startswith("tessr: error[E-CONFIG-SOURCE]: refs/remotes/origin/HEAD: "), \
        notifications(session, "window/showMessage")
    session.close()


def own_line(session: Session, path: str, line: int, character: int) -> tuple[dict, dict, list[dict], list[dict]]:
    """Hover, definition, and references without then with the declaration, at one position."""
    at = session.at(path, line, character)
    return (session.request("textDocument/hover", at), session.request("textDocument/definition", at),
            session.request("textDocument/references", {**at, "context": {"includeDeclaration": False}}),
            session.request("textDocument/references", {**at, "context": {"includeDeclaration": True}}))


def located(repo: Path, path: str, line: int, start: int, end: int) -> dict:
    return {"uri": (repo / path).as_uri(),
            "range": {"start": {"line": line, "character": start}, "end": {"line": line, "character": end}}}


def test_ac83_a_bound_heading_answers_references_and_null_hover_and_definition(world):
    """RUL-130: on a node's own line, its definition span (the id) and the rest of the line alike, references answer
    the node, and hover and definition answer `null`: the reader is already at the node."""
    repo = brief_repo(world)
    session = Session(world, repo)
    heading = (repo / "docs/dec/DEC-2.md").read_text("utf-8").split("\n")[0]
    assert heading == "# DEC-2 — Ledger per registry", f"the fixture moved: {heading!r}"
    lexicon = located(repo, "docs/lexicon.md", 10, 85, 93)
    for column in (3, len(heading) - 3):
        hover, definition, references, declared = own_line(session, "docs/dec/DEC-2.md", 0, column)
        assert (hover, definition) == (None, None), (column, hover, definition)
        assert references == [lexicon], f"the citers of DEC-2 and of every address under it: {references}"
        assert declared == [located(repo, "docs/dec/DEC-2.md", 0, 0, 0), lexicon], declared
    assert (0, 2, 5) in definitions(session, "docs/dec/DEC-2.md"), "column 3 stands on the id's definition span"
    session.close()


def test_ac83_a_retired_heading_answers_references_and_null_hover_and_definition(world):
    """A retired entry's heading on disk declares its id (UGD-8.2), so references answer its node there; hover and
    definition answer `null` on it as on any node's own line (RUL-130), and a citation of it still opens it."""
    repo = brief_repo(world)
    retired = world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded")
    assert retired.code == 0, retired.out
    session = Session(world, repo)
    hover, definition, references, declared = own_line(session, "docs/dec/DEC-1.md", 0, 3)
    assert (hover, definition) == (None, None), (hover, definition)
    assert (0, 2, 5) in definitions(session, "docs/dec/DEC-1.md"), "column 3 stands on the id's definition span"
    cited = session.request("textDocument/hover", session.at("docs/lexicon.md", 10, 108))
    card = cited["contents"]["value"].split("\n")
    assert card[0] == "**DEC-1**" and card[2].endswith(" · retired") and card[4] == "Retired: superseded", card
    lexicon = located(repo, "docs/lexicon.md", 10, 106, 111)
    assert references == [lexicon], f"the heading is no citer of its own retired id: {references}"
    assert declared == [located(repo, "docs/dec/DEC-1.md", 0, 0, 0), lexicon], declared
    session.close()


def test_ac83_definition_of_a_retired_citation_reaches_its_tombstone(world):
    repo = brief_repo(world)
    retired = world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded")
    assert retired.code == 0, retired.out
    citation = ("docs/lexicon.md", 10, 108)
    session = Session(world, repo)
    hover = session.request("textDocument/hover", session.at(*citation))
    assert hover["contents"]["value"].split("\n")[0] == "**DEC-1**", f"the cursor is on the citation: {hover}"
    definition = session.request("textDocument/definition", session.at(*citation))
    assert definition == located(repo, "docs/dec/DEC-1.md", 0, 0, 0), \
        f"the retired file is on disk, so its heading line declares DEC-1: {definition}"
    session.close()
    (repo / "docs/dec/DEC-1.md").rename(repo / "docs/superseded-ledger.md")
    session = Session(world, repo)
    resolved = world.tessr(repo, "resolve", "DEC-1", "--tree", "worktree", "--json")
    assert resolved.json()["state"] == "retired", f"it still resolves, as retired: {resolved.out}"
    hover = session.request("textDocument/hover", session.at(*citation))
    assert hover is None, f"a citation with no location has no card (RUL-130): {hover}"
    definition = session.request("textDocument/definition", session.at(*citation))
    assert definition is None, f"a retired file moved from its recorded path is no entry, so no location: {definition}"
    session.close()
    (repo / "docs/superseded-ledger.md").unlink()
    session = Session(world, repo)
    hover = session.request("textDocument/hover", session.at(*citation))
    assert hover is None, f"a citation with no location has no card (RUL-130): {hover}"
    definition = session.request("textDocument/definition", session.at(*citation))
    assert definition is None, f"a deleted retired file declares nothing, so no location: {definition}"
    session.close()


def test_ac83_definition_of_a_retired_document_is_its_root_heading_line(world):
    repo = brief_repo(world)
    retired = world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded")
    assert retired.code == 0, retired.out
    document = repo / "docs/dec/DEC-1.md"
    write_lf(document, "Superseded; kept for its history.\n\n" + document.read_text("utf-8"))
    heading = document.read_text("utf-8").split("\n").index("# DEC-1 — One engine per clone")
    assert heading == 2, f"the fixture moved: DEC-1's root heading is on line {heading + 1}"
    session = Session(world, repo)
    definition = session.request("textDocument/definition", session.at("docs/lexicon.md", 10, 108))
    assert definition == located(repo, "docs/dec/DEC-1.md", heading, 0, 0), \
        f"text precedes the heading, so the line declaring DEC-1 is line {heading + 1}, not line 1: {definition}"
    session.close()


def test_ac83_definition_of_a_retired_table_row_is_the_row_line(world):
    repo = brief_repo(world)
    retired = world.tessr(repo, "retire", "--now", "LEX-3", "--force", "--reason", "merged into Allocator")
    assert retired.code == 0, retired.out
    lexicon = repo / "docs/lexicon.md"
    lines = lexicon.read_text("utf-8").split("\n")
    row = next(index for index, line in enumerate(lines) if "**Ledger**" in line)
    citation = ("README.md", 2, 26)
    session = Session(world, repo)
    hover = session.request("textDocument/hover", session.at(*citation))
    assert hover["contents"]["value"].split("\n")[0] == "**LEX-3**", f"the cursor is on the citation: {hover}"
    definition = session.request("textDocument/definition", session.at(*citation))
    assert definition == located(repo, "docs/lexicon.md", row, 0, 0), \
        f"the retired row is still in its file, so its line {row + 1} declares LEX-3: {definition}"
    session.close()
    write_lf(lexicon, "\n".join(lines[:row] + lines[row + 1:]))
    session = Session(world, repo)
    definition = session.request("textDocument/definition", session.at(*citation))
    assert definition is None, f"a retired row removed from its file declares nothing, so no location: {definition}"
    session.close()


def test_ac83_a_citation_on_a_node_line_wins(world):
    """On the `Ledger` row's line, the citation `DEC-2.d4` under the cursor answers all three reads; off it, the row's
    node `LEX-3` answers references, and hover and definition answer `null` (RUL-130)."""
    repo = keyed_repo(world)
    session = Session(world, repo)
    hover, definition, references, declared = own_line(session, "docs/lexicon.md", 10, 87)
    assert hover["range"] == located(repo, "docs/lexicon.md", 10, 85, 93)["range"], hover
    assert hover["contents"]["value"].split("\n")[0] == "**DEC-2.d4** · D4", hover
    assert definition == located(repo, "docs/dec/DEC-2.md", 6, 0, 0), definition
    lexicon = located(repo, "docs/lexicon.md", 10, 85, 93)
    assert references == [lexicon], f"DEC-2.d4's one citer: {references}"
    assert declared == [located(repo, "docs/dec/DEC-2.md", 6, 0, 0), lexicon], declared
    hover, definition, references, declared = own_line(session, "docs/lexicon.md", 10, 40)
    assert (hover, definition) == (None, None), f"off the citation, the row's own line: {hover}, {definition}"
    citers = [located(repo, "README.md", 2, 25, 30), located(repo, "docs/design-notes/NOTE-1.md", 3, 41, 46)]
    assert references == citers, f"off the citation, the row's node LEX-3 answers: {references}"
    assert declared == [located(repo, "docs/lexicon.md", 10, 0, 0), *citers], declared
    session.close()


def test_ac83_the_server_is_a_thin_client():
    """`tessr system lsp` holds no resolution, parsing or citation logic: importing it loads the CLI's client modules,
    the doors' log and itself, never the engine, the service, the configuration or the readers."""
    probe = "import sys, tessr.doors.lsp; print(' '.join(sorted(m for m in sys.modules if m.split('.')[0] == 'tessr')))"
    proc = subprocess.run([sys.executable, "-c", probe], env={**os.environ, "PYTHONPATH": str(SRC)},
                          capture_output=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0, proc.stderr
    expected = sorted(DOOR_MODULES + ["tessr.doors.lsp"])
    assert proc.stdout.split() == expected, f"importing tessr.doors.lsp loaded {proc.stdout.split()}, expected {expected}"


def scripted(session: Session) -> None:
    session.open("README.md", text("README.md") + "Also DEC-2.d4 and DEC-\n")
    for path, line, column, _ in citations_of(session.repo):
        session.request("textDocument/hover", session.at(path, line, column))
        session.request("textDocument/definition", session.at(path, line, column))
        session.request("textDocument/references", {**session.at(path, line, column),
                                                     "context": {"includeDeclaration": True}})
    session.request("textDocument/completion", session.at("README.md", 3, 22))
    session.request("textDocument/completion", session.at("README.md", 3, 11))
    session.request("workspace/executeCommand", {"command": "tessr.brief", "arguments": [{"address": "Ledger"}]})
    for path in REPO_FILES:
        session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": (session.repo / path).as_uri()}})


def test_ac83_every_response_is_deterministic(world):
    first, second = remote_pair(world)
    transcripts = []
    for repo in (first, first, second):
        session = Session(world, repo)
        scripted(session)
        session.close()
        transcripts.append([body.replace(repo.as_uri().encode(), b"<ROOT>") for body in session.transcript
                            if not is_published(body)])
    assert transcripts[0] == transcripts[1], "one session replayed in one clone answered different bytes"
    assert transcripts[0] == transcripts[2], "one session in two clones at two paths answered different bytes"


# -- AC-217 -------------------------------------------------------------------------------------------------

MODIFIERS = ["declaration", "deprecated", "refused"]
"""The legend's modifiers (AC-223): a token's modifiers are 1 (`declaration`), 2 (`deprecated`) or 4 (`refused`)."""
CITATION, DEFINITION, RETIRED, REFUSED = 0, 1, 2, 4


def semantic(session: Session, path: str) -> list[tuple[int, int, int, int]]:
    """`textDocument/semanticTokens/full` decoded from the protocol's five integers: (line, column, length,
    modifiers), each of type 0 (`enumMember`), modifiers 0 (a citation that opens), 1 (`declaration`, a definition
    span, AC-220), 2 (`deprecated`, a citation of a retired entry whose file or row is gone, AC-223) or 4 (`refused`,
    a citation or lookalike `check` refuses where it stands, AC-223), never two at once, by line then column, none
    empty and no two overlapping."""
    data = session.request("textDocument/semanticTokens/full",
                           {"textDocument": {"uri": (session.repo / path).as_uri()}})["data"]
    assert len(data) % 5 == 0, data
    decoded: list[tuple[int, int, int, int]] = []
    line, column = 0, 0
    for index in range(0, len(data), 5):
        line_delta, start_delta, length, kind, modifiers = data[index:index + 5]
        assert kind == 0 and modifiers in (CITATION, DEFINITION, RETIRED, REFUSED), data
        assert line_delta >= 0 and start_delta >= 0 and length > 0, data
        line += line_delta
        column = column + start_delta if line_delta == 0 else start_delta
        if decoded and decoded[-1][0] == line:
            assert column >= decoded[-1][1] + decoded[-1][2], f"two tokens overlap: {decoded[-1]} and {column}"
        decoded.append((line, column, length, modifiers))
    return decoded


def tokens(session: Session, path: str) -> list[tuple[int, int, int]]:
    """The citation tokens (modifiers 0) of `semantic`, as (line, column, length): AC-217's tokens."""
    return [(line, column, length) for line, column, length, modifiers in semantic(session, path) if modifiers == 0]


def definitions(session: Session, path: str) -> list[tuple[int, int, int]]:
    """The definition tokens (modifiers 1) of `semantic`, as (line, column, length): AC-220's tokens."""
    return [(line, column, length) for line, column, length, modifiers in semantic(session, path) if modifiers == 1]


def opens(session: Session, path: str, line: int, column: int) -> bool:
    """Whether `textDocument/definition` answers a location at a position; hover answers a card at exactly the same
    positions (AC-83: hover answers on exactly the citations that hold an AC-217 token), and neither answers an error
    response."""
    at = session.at(path, line, column)
    definition, hover = session.call("textDocument/definition", at), session.call("textDocument/hover", at)
    assert "error" not in definition and "error" not in hover, (path, line, column, definition, hover)
    assert (definition["result"] is None) == (hover["result"] is None), (path, line, column, definition, hover)
    return definition["result"] is not None


def opening(session: Session, path: str, written: list[tuple[int, int, str]]) -> list[tuple[int, int, int]]:
    """The tokens AC-217 expects of `written` citations (line, column, address): those on which the definition
    answers, each at its own range, by line then column."""
    return sorted((line, column, len(address)) for line, column, address in written
                  if opens(session, path, line, column))


def of_file(repo: Path, path: str) -> list[tuple[int, int, str]]:
    return [(line, column, address) for cited, line, column, address in citations_of(repo) if cited == path]


def test_ac217_initialize_advertises_tokens_and_no_document_link(world):
    session = Session(world, brief_repo(world))
    assert session.capabilities["semanticTokensProvider"] == {
        "legend": {"tokenTypes": ["enumMember"], "tokenModifiers": MODIFIERS}, "full": True}, session.capabilities
    assert "documentLinkProvider" not in session.capabilities, session.capabilities
    document = {"textDocument": {"uri": (session.repo / "README.md").as_uri()}}
    for method in ("textDocument/documentLink", "textDocument/semanticTokens/range",
                   "textDocument/semanticTokens/full/delta"):
        assert session.call(method, document)["error"]["code"] == -32601, method
    session.close()


def test_ac217_every_file_of_the_fixture_holds_exactly_the_citations_that_open(world):
    repo = keyed_repo(world)
    session = Session(world, repo)
    found = {path: tokens(session, path) for path in REPO_FILES}
    assert found == {path: opening(session, path, of_file(repo, path)) for path in REPO_FILES}
    assert sum(map(len, found.values())) == len(citations_of(repo)) == 4, found
    for path, line, column, address in citations_of(repo):
        written = (repo / path).read_text("utf-8").split("\n")[line][column:column + len(address)]
        assert (line, column, len(written)) in found[path] and written == address, (path, line, column, found[path])
    assert found["docs/dec/DEC-2.md"] == [], "DEC-2 cites nothing; its id is a definition token (AC-220)"
    write_lf(repo / "README.md", "# Brief fixture\n\nNothing cited.\n")
    empty = session.request("textDocument/semanticTokens/full",
                            {"textDocument": {"uri": (repo / "README.md").as_uri()}})
    assert empty == {"data": []}, empty
    session.close()


def test_ac217_tokens_and_definitions_agree_past_the_first_citation_of_a_file(world):
    """The extended fixture: citations `citations_of` does not list, in the entries themselves."""
    repo = keyed_repo(world, extended=True)
    session = Session(world, repo)
    assert EXTENSION["docs/dec/DEC-4.md"].split("\n")[2] == "Refines DEC-1."
    assert tokens(session, "docs/dec/DEC-4.md") == [(2, 8, 5)]
    assert tokens(session, "docs/dec/DEC-1.md") == [(4, 44, 5)]
    assert opens(session, "docs/dec/DEC-4.md", 2, 8) and opens(session, "docs/dec/DEC-1.md", 4, 44)
    session.close()


@pytest.mark.parametrize("retire, cited, target", [
    pytest.param("DEC-1", ("docs/lexicon.md", 10, 106, "DEC-1"), "move", id="entry-document"),
    pytest.param("LEX-3", ("README.md", 2, 25, "LEX-3"), "delete-row", id="table-row"),
])
def test_ac217_a_retired_citation_opens_until_its_declaration_is_gone_then_reads_grey(world, retire, cited, target):
    repo = keyed_repo(world)
    retired = world.tessr(repo, "retire", "--now", retire, "--force", "--reason", "superseded")
    assert retired.code == 0, retired.out
    path, line, column, address = cited
    session = Session(world, repo)
    assert (line, column, len(address)) in tokens(session, path), "its file is on disk, so the citation opens"
    assert opens(session, path, line, column)
    if target == "move":
        (repo / "docs/dec/DEC-1.md").rename(repo / "docs/superseded-ledger.md")
    else:
        lexicon = repo / "docs/lexicon.md"
        rows = lexicon.read_text("utf-8").splitlines(True)
        write_lf(lexicon, "".join(row for row in rows if "**Ledger**" not in row))
    resolved = world.tessr(repo, "resolve", address, "--tree", "worktree", "--json")
    assert resolved.json()["state"] == "retired", f"it still resolves, as retired: {resolved.out}"
    hover = session.request("textDocument/hover", session.at(path, line, column))
    assert hover is None, f"its declaration is gone, so no card (RUL-130): {hover}"
    assert not opens(session, path, line, column), "the declaration is gone, so no location"
    assert (line, column, len(address)) not in tokens(session, path), "what is coloured as a link opens"
    assert (line, column, len(address), RETIRED) in semantic(session, path), "amended: it reads grey (AC-223)"
    session.close()


def test_ac217_a_token_stands_exactly_where_the_definition_answers_in_every_address_state(world):
    """Live, retired and its sub-addresses, moved away, missing section, unbound, pending, never granted: one line.
    Amended by AC-223: every citation with no location is red (`check` refuses it), grey (its retired entry's file is
    gone) or nothing (unbound). Amended by AC-69 (RUL-153): a Provisional id no draft of the working tree states is
    refused, so red."""
    repo = brief_repo(world)
    minted = world.tessr(repo, "mint", "dec", "Unwritten")
    assert minted.out.startswith("DEC-3\t"), minted.out
    world.commit_all(repo, "minted")
    assert world.tessr(repo, "retire", "--now", "DEC-2", "--force", "--reason", "superseded").code == 0
    (repo / "docs/dec/DEC-3.md").unlink()
    line = "LEX-3 NOTE-1 DEC-1.none DEC-99 DEC-draft-abc123-2 DEC-3 DEC-3.none DEC-2 DEC-2.d4 LEX-3.none"
    write_lf(repo / "README.md", line + "\n")
    written = [(0, found.start(), found.group()) for found in re.finditer(r"\S+", line)]
    live = [(0, column, len(address)) for _, column, address in written
            if address in ("LEX-3", "NOTE-1", "DEC-2", "DEC-2.d4")]
    marked = {"DEC-1.none": REFUSED, "DEC-99": REFUSED, "DEC-draft-abc123-2": REFUSED, "LEX-3.none": REFUSED}
    session = Session(world, repo)
    assert tokens(session, "README.md") == opening(session, "README.md", written) == live
    assert semantic(session, "README.md") == sorted(
        [(*token, CITATION) for token in live]
        + [(0, column, len(address), marked[address]) for _, column, address in written if address in marked])
    (repo / "docs/dec/DEC-2.md").rename(repo / "docs/gone.md")
    assert tokens(session, "README.md") == opening(session, "README.md", written) == live[:2]
    marked.update({"DEC-2": RETIRED, "DEC-2.d4": RETIRED})
    assert semantic(session, "README.md") == sorted(
        [(*token, CITATION) for token in live[:2]]
        + [(0, column, len(address), marked[address]) for _, column, address in written if address in marked])
    session.close()


def test_ac217_a_dangling_citation_reads_red_and_keeps_its_diagnostic(world):
    """Amended by AC-223: the dangling citation has no token of modifiers 0, and one of modifiers 4 where its
    diagnostic stands."""
    repo = keyed_repo(world)
    readme = repo / "README.md"
    write_lf(readme, readme.read_text("utf-8") + "\nNever granted: DEC-99, and granted: DEC-1.\n")
    session = Session(world, repo)
    uri = session.open("README.md")
    diagnostics = session.diagnostics(uri)
    assert [(found["code"], found["range"]["start"]["line"]) for found in diagnostics] == [("E-CITE-UNKNOWN", 4)], \
        diagnostics
    assert not opens(session, "README.md", 4, 15)
    assert tokens(session, "README.md") == [(2, 25, 5), (4, 36, 5)]
    assert semantic(session, "README.md") == [(2, 25, 5, CITATION), (4, 15, 6, REFUSED), (4, 36, 5, CITATION)]
    session.close()


def test_ac217_tokens_stand_on_citations_of_a_heading_a_row_and_an_item_never_on_code_or_a_node_line(world):
    repo = keyed_repo(world)
    write_lf(repo / "README.md", "# Tokens LEX-3\n\n| Cell |\n|---|\n| DEC-1 and `DEC-1` |\n\n- item DEC-2.d4\n\n"
                                 "Inline `LEX-3` then LEX-3.\n\n```\nDEC-1\n```\n\n    DEC-2\n\n[link](LEX-3)\n")
    session = Session(world, repo)
    assert tokens(session, "README.md") == [(0, 9, 5), (4, 2, 5), (6, 7, 8), (8, 20, 5)]
    for path, line, column in (("docs/dec/DEC-1.md", 0, 3), ("docs/dec/DEC-2.md", 0, 3), ("docs/dec/DEC-2.md", 6, 3),
                               ("docs/lexicon.md", 10, 40)):
        assert not opens(session, path, line, column), f"a node's own line opens nothing (RUL-130): {path}:{line + 1}"
        declared = session.request("textDocument/references", {**session.at(path, line, column),
                                                                "context": {"includeDeclaration": True}})
        assert declared[0] == located(repo, path, line, 0, 0), f"references answer the node there: {declared}"
        assert all(found[0] != line or found[1] > column for found in tokens(session, path)), \
            f"a node's own line is no citation: {path}:{line + 1}"
    assert (0, 2, 5) in definitions(session, "docs/dec/DEC-1.md"), "a node's own line holds a definition (amended)"
    session.close()


def test_ac217_an_unsaved_buffer_holds_its_tokens_until_its_text_changes(world):
    repo = keyed_repo(world)
    saved = (repo / "README.md").read_bytes()
    session = Session(world, repo)
    assert tokens(session, "README.md") == [(2, 25, 5)]
    uri = session.open("README.md", text("README.md") + "Also DEC-1.\n")
    assert tokens(session, "README.md") == [(2, 25, 5), (3, 5, 5)], "the buffer's citation has a token before any save"
    assert opens(session, "README.md", 3, 5)
    session.change(uri, text("README.md"), 2)
    assert tokens(session, "README.md") == [(2, 25, 5)], "removing it removes the token"
    assert (repo / "README.md").read_bytes() == saved, "the door wrote the file"
    session.close()


def test_ac217_a_buffer_of_a_file_the_disk_lacks_has_no_token_until_saved(world):
    """UGD-5: no CLI run can judge a file the disk lacks, so its citations are nobody's yet."""
    repo = brief_repo(world)
    session = Session(world, repo)
    session.open("draft.md", "Cites DEC-1.\n")
    assert tokens(session, "draft.md") == []
    session.close()


LONG_LETTER = "\U00010428"  # DESERET SMALL LETTER LONG I: a letter, so a slug keeps it, and two UTF-16 code units.
FACE = "\U0001F600"


@pytest.mark.parametrize("offered, unit, per_astral", [(["utf-16"], "utf-16", 2), (["utf-32", "utf-16"], "utf-32", 1)],
                         ids=["utf-16", "utf-32"])
def test_ac217_a_token_after_an_astral_character_counts_in_the_negotiated_unit(world, offered, unit, per_astral):
    """An astral character before each of the first two tokens shifts every start; the second token holds one, so its
    length counts it, and the third token's start proves that length reached the delta."""
    slug = f"{LONG_LETTER}rra"
    files = {path: text(path) for path in REPO_FILES}
    files["docs/dec/DEC-2.md"] += f"\n## {slug}\n\nA heading outside the basic plane.\n"
    repo = local_repo_with(world, files, registries=text(".tessera/registries.toml").replace(
        'name = "brief"\n', 'name = "brief"\nslugs = "unicode"\n'))
    adopt(world, repo, rows=False)
    address = f"DEC-2.{slug}"
    session = Session(world, repo, encodings=offered)
    assert session.capabilities["positionEncoding"] == unit, session.capabilities
    readme = repo / "README.md"
    write_lf(readme, f"{FACE} LEX-3 {FACE} {address} DEC-1\n")
    first = per_astral + 1
    second = first + len("LEX-3 ") + per_astral + 1
    length = len(address) - 1 + per_astral
    assert tokens(session, "README.md") == [(0, first, 5), (0, second, length), (0, second + length + 1, 5)]
    assert opens(session, "README.md", 0, second)
    session.close()


def test_ac217_a_document_outside_the_worktree_answers_null(world):
    repo = brief_repo(world)
    outside = world.root / "outside.md"
    write_lf(outside, "Cites DEC-1.\n")
    session = Session(world, repo)
    assert session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": outside.as_uri()}}) is None
    session.close()


@pytest.mark.parametrize("unreadable", [_break_syntax, _break_schema],
                         ids=["syntax", "schema"])
def test_ac217_an_unreadable_working_tree_configuration_keeps_the_tokens(world, unreadable):
    repo = brief_repo(world)
    session = Session(world, repo)
    readable = tokens(session, "docs/lexicon.md")
    assert len(readable) == 2, readable
    unreadable(repo)
    assert tokens(session, "docs/lexicon.md") == readable
    session.close()


def test_ac217_both_configurations_unreadable_answers_null(world):
    repo = brief_repo(world)
    world.git(repo, "switch", "-q", "-c", "feature")
    _break_syntax(repo)
    world.commit_all(repo, "an unreadable configuration on the feature branch")
    session = Session(world, repo)
    answered = session.request("textDocument/semanticTokens/full",
                               {"textDocument": {"uri": (repo / "README.md").as_uri()}})
    assert answered is None, answered
    session.close()


class _OneAnswer:
    """The engine's client, reduced to one canned answer and the record of what it was asked."""

    def __init__(self, answer: dict):
        self.answer = answer
        self.requests: list[tuple[str, str, dict]] = []
        self.engines_started, self.answered_by = 0, None  # the client's record of its engine, read by the door's log

    def request(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        self.requests.append((method, path, body))
        return 200, self.answer


def door(tmp_path: Path, answer: dict) -> tuple[Server, Path, _OneAnswer]:
    """A `tessr.doors.lsp.Server` over no stream, initialized on one folder: a git working tree holding
    `.tessera/registries.toml`, so a Tessera clone it serves (UG-5.1), whose engine client is `_OneAnswer`; one buffer
    is open. Before `initialize` it answers nothing but `ServerNotInitialized`."""
    clone = tmp_path.resolve() / "clone"
    (clone / ".tessera").mkdir(parents=True)
    write_lf(clone / ".tessera/registries.toml", "")
    run_bounded(["git", "init", "-q", str(clone)], check=True, capture_output=True)
    server = Server(BytesIO(), BytesIO(), clone)
    tokens = {"textDocument": {"uri": (clone / "a.md").as_uri()}}
    with pytest.raises(ResponseError) as refused:
        server._request("textDocument/semanticTokens/full", tokens)
    assert refused.value.code == SERVER_NOT_INITIALIZED, refused.value.message
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": clone.as_uri(), "name": "clone"}]})
    assert server.folder_clones() == [clone], server.folder_clones()
    client = _OneAnswer(answer)
    server.clients[clone] = client
    server.documents[(clone / "open.md").as_uri()] = "unsaved\n"
    return server, clone, client


def test_ac217_one_engine_call_per_request_and_the_five_integers(tmp_path):
    """Engine lines count from 1: the first delta is from line 0, the next from the line before, and a start delta
    is relative only on a shared line."""
    ranges = [{"line": 3, "start": 7, "end": 12}, {"line": 3, "start": 20, "end": 28},
              {"line": 9, "start": 2, "end": 7}]
    server, clone, client = door(tmp_path, {"ranges": ranges})
    server.units = "utf-32"
    answer = server._request("textDocument/semanticTokens/full",
                             {"textDocument": {"uri": (clone / "a.md").as_uri()}})
    assert answer == {"data": [2, 7, 5, 0, 0, 0, 13, 8, 0, 0, 6, 2, 5, 0, 0]}, answer
    assert client.requests == [("POST", "/v1/citations", {"path": "a.md", "overlay": {"open.md": "unsaved\n"},
                                                          "units": "utf-32"})], client.requests


def test_ac217_an_unanswered_engine_call_is_null(tmp_path):
    server, clone, client = door(tmp_path, {UNANSWERED: True})
    assert server._request("textDocument/semanticTokens/full",
                           {"textDocument": {"uri": (clone / "a.md").as_uri()}}) is None
    assert [path for _, path, _ in client.requests] == ["/v1/citations"], "the engine was asked, and answered nothing"


# -- UG-5.2, terminal links: a terminal whose directory the editor does not know ----------------------------------

TEXT_LINKS = {"links": [{"address": "DEC-1", "kind": "opens", "start": 4, "end": 9,
                         "card": {"address": "DEC-1", "title": "First", "registry": "dec", "path": "docs/dec/DEC-1.md",
                                  "line": 1, "state": "bound"},
                         "definition": {"path": "docs/dec/DEC-1.md", "line": 1, "character": 0}}]}


def window(tmp_path: Path, folders: list[str]) -> tuple[Server, dict[str, _OneAnswer]]:
    """A `tessr.doors.lsp.Server` over no stream, initialized on these folders, each a git working tree holding
    `.tessera/registries.toml` (a Tessera clone it serves) whose engine client is a `_OneAnswer` of `TEXT_LINKS`."""
    clones = {name: tmp_path.resolve() / name for name in folders}
    for clone in clones.values():
        (clone / ".tessera").mkdir(parents=True)
        write_lf(clone / ".tessera/registries.toml", "")
        run_bounded(["git", "init", "-q", str(clone)], check=True, capture_output=True)
    server = Server(BytesIO(), BytesIO(), tmp_path.resolve())
    server._request("initialize", {"processId": None, "capabilities": {}, "workspaceFolders": [
        {"uri": clone.as_uri(), "name": name} for name, clone in clones.items()]})
    assert server.folder_clones() == list(clones.values()), server.folder_clones()
    engines = {name: _OneAnswer(TEXT_LINKS) for name in clones}
    for name, clone in clones.items():
        server.clients[clone] = engines[name]
    return server, engines


# `cwd` absent and `cwd` null are one request to the door (AC-228): a terminal whose directory the editor does not know.
NO_CWD = [pytest.param({}, id="cwd-absent"), pytest.param({"cwd": None}, id="cwd-null")]


def show(server: Server, clone: Path, name: str = "x.md") -> None:
    """A buffer of `clone` opened, so the window shows that clone (`Server.shown`)."""
    server._notification("textDocument/didOpen", {"textDocument": {
        "uri": (clone / name).as_uri(), "languageId": "markdown", "version": 1, "text": "DEC-1\n"}})


@pytest.mark.parametrize("no_cwd", NO_CWD)
def test_ac228_a_line_without_cwd_is_read_in_the_window_s_one_candidate_clone_with_nothing_open(tmp_path, no_cwd):
    """A window whose one folder is a Tessera clone, nothing open: that clone is the window's one candidate, a
    folder's own, and the line is read there (ADR-25.2.1)."""
    server, engines = window(tmp_path, ["only"])
    clone = (tmp_path / "only").resolve()
    assert server.shown_clones() == [], server.shown_clones()
    answer = server._request(TERMINAL_LINKS, {"text": "see DEC-1 now", **no_cwd})
    tooltip = "DEC-1 · \u200bFirst · \u200bdec · \u200bdocs/\u2060dec/\u2060DEC-\u20601.md:1 · \u200bbound"
    assert answer == {"links": [{"start": 4, "end": 9, "tooltip": tooltip,
                                 "location": {"uri": (clone / "docs/dec/DEC-1.md").as_uri(),
                                              "range": {"start": {"line": 0, "character": 0},
                                                        "end": {"line": 0, "character": 0}}}}]}, answer
    assert [path for _, path, _ in engines["only"].requests] == ["/v1/text-links"], engines["only"].requests


@pytest.mark.parametrize("no_cwd", NO_CWD)
def test_ac228_a_line_without_cwd_in_a_window_of_two_served_clones_has_no_link_and_contacts_no_engine(tmp_path, no_cwd):
    """Two folders, each a Tessera clone: two candidates, whatever the window shows, nothing open or one of them
    shown; the server never guesses which one the line was printed in."""
    server, engines = window(tmp_path, ["left", "right"])
    assert server._request(TERMINAL_LINKS, {"text": "see DEC-1 now", **no_cwd}) == {"links": []}, "nothing open"
    show(server, (tmp_path / "left").resolve())
    assert server.shown_clones() == [(tmp_path / "left").resolve()], server.shown_clones()
    assert server._request(TERMINAL_LINKS, {"text": "see DEC-1 now", **no_cwd}) == {"links": []}, "one of two shown"
    assert {name: engine.requests for name, engine in engines.items()} == {"left": [], "right": []}


@pytest.mark.parametrize("no_cwd", NO_CWD)
def test_ac228_a_line_without_cwd_in_a_window_serving_no_clone_has_no_link(tmp_path, no_cwd):
    plain = tmp_path.resolve() / "plain"
    run_bounded(["git", "init", "-q", str(plain)], check=True, capture_output=True)
    server = Server(BytesIO(), BytesIO(), plain)
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": plain.as_uri(), "name": "plain"}]})
    assert server.folder_clones() == [] and server.shown_clones() == [], (server.folder_clones(), server.shown_clones())
    assert server._request(TERMINAL_LINKS, {"text": "see DEC-1 now", **no_cwd}) == {"links": []}
    assert server.clients == {}, f"a client was made for {list(server.clients)}"


def test_ac228_a_tooltip_wraps_at_its_separators_and_title_words_never_inside_its_path():
    """VS Code's hover turns every space of the tooltip into a no-break space, so it would wrap at the hyphens of
    `AC-226` and of `docs/acceptance-criteria.md`; the door puts the break points at the separators and between the
    title's words, and joins the path's hyphens and slashes. Read without them, the tooltip is the card's two lines."""
    card = {"address": "AC-226", "title": "Editor requests never wait", "registry": "acceptance",
            "path": "docs/acceptance-criteria.md", "line": 2790, "state": "bound"}
    tooltip = _tooltip(card)
    plain = "AC-226 · Editor requests never wait · acceptance · docs/acceptance-criteria.md:2790 · bound"
    assert tooltip.replace(BREAK, "").replace(JOIN, "") == plain, repr(tooltip)
    fields = tooltip.split(f" · {BREAK}")
    assert fields[0] == "AC-226" and BREAK not in fields[0], repr(tooltip)
    assert fields[1] == f"Editor {BREAK}requests {BREAK}never {BREAK}wait", repr(fields[1])
    assert fields[3] == f"docs/{JOIN}acceptance-{JOIN}criteria.md:2790", repr(fields[3])
    assert fields[2:] == ["acceptance", fields[3], "bound"], repr(tooltip)


@pytest.mark.parametrize("params", [{"text": "see DEC-1 now", "cwd": 3}, {"text": "see DEC-1 now", "cwd": ["/x"]},
                                    {"cwd": "file:///x"}, {"text": None}, {"text": 7, "cwd": "file:///x"}],
                         ids=["cwd-a-number", "cwd-a-list", "no-text", "text-null", "text-a-number"])
def test_ac228_a_malformed_terminal_links_request_is_refused_invalid_request(tmp_path, params):
    server, engines = window(tmp_path, ["only"])
    with pytest.raises(ResponseError) as refused:
        server._request(TERMINAL_LINKS, params)
    assert refused.value.code == -32600, refused.value.code
    assert refused.value.message == 'tessr/terminalLinks takes {"text": string, "cwd"?: string}', refused.value.message
    assert engines["only"].requests == []


# -- AC-220 -------------------------------------------------------------------------------------------------

DEFINITION_REGISTRIES = """\
schema = 14

[project]
name = "definitions"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
""" + SPEC_FORM + """
[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.lexicon]
prefix = "LEX"
title = "Lexicon"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Term"
key = "text"

[registries.acc]
prefix = "ACC"
title = "Acceptance"
counter_start = 1

[registries.acc.storage]
kind = "file"
path = "docs/acc.md"

[registries.acc.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Title"
"""
DEFINITION_FILES = {
    "docs/dec/DEC-1.md": "# DEC-1 — One engine\n\nBody.\n\n## Context\n\nPlain.\n\n## Why DEC-1 matters\n\nText.\n\n"
                         "### Detail {#det}\n\n- {#d4} An anchored item.\n- A plain item.\n",
    "docs/dec/DEC-2.md": "# DEC-2 — To retire\n\nGone soon.\n",
    "docs/dec/DEC-3.md": "# Ledger format\n\nAn adopted title heading kept whole, so no id on it.\n",
    "docs/spec/SPEC-1.md": "# SPEC-1 — Forms\n\n## 4 Forms\n\n- D4. Ledger is per registry.\n\n"
                           "### 4.1 Naming\n\nBody.\n",
    "docs/rulings.md": "# Rulings\n\n## RUL-9 — First ruling\n\nText.\n\n## An unnumbered ruling\n\nText.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Engine | The process. |\n"
                       "| DEC-1 quorum | Keyed with a citation. |\n|  Ledger  | Spaced. |\n"
                       "| DEC-2 legacy | Keyed with a citation that stops opening. |\n"
                       "| DEC-1 DEC-3 | Two citations. |\n"
                       f"| {FACE} Face | Astral. |\n|Tight|No padding around the key cell.|\n",
    "docs/acc.md": "# Acceptance\n\n| Id | Title |\n|---|---|\n| ACC-1 | First |\n|  ACC-2  | Second |\n",
}
FOLLOWED = "docs/dec/DEC-1-engine.md"
DRAFT = "docs/dec/DEC-9.md"


def definitions_repo(world) -> Path:
    """A node of every kind AC-220 names: `DEC-1` followed (renamed and committed) with a default section, a heading
    citing it, an anchored heading and an anchored item; `DEC-2` retired, its file on disk; `DEC-3` an adopted title
    kept whole; `SPEC-1` under a declared form (heading and item labels); `RUL-9` a numbered heading row and `RUL-2`
    an unnumbered one; lexicon rows keyed by text; `ACC-1` and `ACC-2` keyed by id; `DEC-9` a staged draft."""
    repo = local_repo_with(world, DEFINITION_FILES, registries=DEFINITION_REGISTRIES,
                           adopt=("docs/dec", "docs/spec", "docs/rulings.md", "docs/lexicon.md", "docs/acc.md"))
    assert world.tessr(repo, "retire", "--now", "DEC-2", "--force", "--reason", "superseded").code == 0
    world.git(repo, "mv", "docs/dec/DEC-1.md", FOLLOWED)
    write_lf(repo / DRAFT, "# DEC-9 — A draft\n\nCites DEC-1.\n")
    world.git(repo, "add", DRAFT)
    world.commit_all(repo, "DEC-1 renamed, a draft written")
    states = world.tessr(repo, "status", "dec")
    assert states.out.splitlines()[1:4] == ['DEC-1 "One engine" · followed · docs/dec/DEC-1-engine.md:1',
                                           'DEC-2 "To retire" · retired · docs/dec/DEC-2.md:1',
                                           'DEC-3 "Ledger format" · bound · docs/dec/DEC-3.md:1'], states.out
    return repo


# Every token of every file, (line, column, length, modifiers), columns in UTF-16 code units: what AC-220 derives.
DEFINITION_TOKENS = {
    FOLLOWED: [(0, 2, 5, DEFINITION),           # the root's own id
               (8, 7, 5, CITATION),             # `## Why DEC-1 matters`: a citation between plain words
               (12, 13, 3, DEFINITION),         # `### Detail {#det}`: the anchor's value
               (14, 4, 2, DEFINITION)],         # `- {#d4} …`: an item's anchor
    "docs/dec/DEC-2.md": [(0, 2, 5, DEFINITION)],
    "docs/dec/DEC-3.md": [],
    "docs/spec/SPEC-1.md": [(0, 2, 6, DEFINITION), (2, 3, 1, DEFINITION), (4, 2, 2, DEFINITION),
                            (6, 4, 3, DEFINITION)],
    "docs/rulings.md": [(2, 3, 5, DEFINITION)],
    "docs/lexicon.md": [(4, 2, 6, DEFINITION),
                        (5, 2, 5, CITATION), (5, 8, 6, DEFINITION),
                        (6, 3, 6, DEFINITION),
                        (7, 2, 5, CITATION), (7, 8, 6, DEFINITION),
                        (8, 2, 5, CITATION), (8, 8, 5, CITATION),
                        (9, 2, 7, DEFINITION),
                        (10, 1, 5, DEFINITION)],
    "docs/acc.md": [(4, 2, 5, DEFINITION), (5, 3, 5, DEFINITION)],
    DRAFT: [(2, 6, 5, CITATION)],
}
LABELS = [(FOLLOWED, 12), (FOLLOWED, 14), ("docs/spec/SPEC-1.md", 2), ("docs/spec/SPEC-1.md", 4),
          ("docs/spec/SPEC-1.md", 6)]


def test_ac220_every_node_has_its_definition_span_and_every_citation_keeps_its_token(world):
    repo = definitions_repo(world)
    session = Session(world, repo)
    assert session.capabilities["semanticTokensProvider"] == {
        "legend": {"tokenTypes": ["enumMember"], "tokenModifiers": MODIFIERS}, "full": True}, session.capabilities
    found = {path: semantic(session, path) for path in DEFINITION_TOKENS}
    assert found == DEFINITION_TOKENS, found
    for path, spans in found.items():
        lines = (repo / path).read_text("utf-8").split("\n")
        for line, column, length, modifiers in spans:
            written = lines[line].encode("utf-16-le")[2 * column:2 * (column + length)].decode("utf-16-le")
            assert written == written.strip() and written, (path, line, written)
            if modifiers == CITATION:
                assert opens(session, path, line, column), f"a coloured citation opens: {path}:{line + 1}"
    session.close()


def test_ac220_a_label_or_anchor_span_is_the_range_prepare_rename_answers(world):
    repo = definitions_repo(world)
    session = Session(world, repo)
    for path, line in LABELS:
        prepared = session.request("textDocument/prepareRename", session.at(path, line, 0))
        start, end = prepared["range"]["start"], prepared["range"]["end"]
        assert start["line"] == end["line"] == line, prepared
        assert (line, start["character"], end["character"] - start["character"]) in definitions(session, path), \
            (path, line, prepared)
    session.close()


def test_ac220_a_retired_entry_keeps_its_span_while_its_file_stands_and_a_citation_still_splits_a_span(world):
    """`DEC-2` retired: its id is a definition while its recorded file is in the tree; moved away, it declares nothing
    and opens nowhere, so no definition token, and in the lexicon row keyed `DEC-2 legacy` the citation that stopped
    opening loses its link token and still cuts `legacy` out as the definition. Amended by AC-223: that citation now
    reads grey, modifiers 2."""
    repo = definitions_repo(world)
    session = Session(world, repo)
    assert semantic(session, "docs/lexicon.md")[4:6] == [(7, 2, 5, CITATION), (7, 8, 6, DEFINITION)]
    (repo / "docs/dec/DEC-2.md").rename(repo / "docs/gone.md")
    assert semantic(session, "docs/gone.md") == []
    assert [token for token in semantic(session, "docs/lexicon.md") if token[0] == 7] == [(7, 2, 5, RETIRED),
                                                                                          (7, 8, 6, DEFINITION)]
    session.close()


@pytest.mark.parametrize("offered, unit, per_astral", [(["utf-16"], "utf-16", 2), (["utf-32", "utf-16"], "utf-32", 1)],
                         ids=["utf-16", "utf-32"])
def test_ac220_an_unsaved_anchor_after_an_astral_character_is_a_definition_in_the_negotiated_unit(
        world, offered, unit, per_astral):
    """The buffer adds `## <face> Smile {#smile}`: the anchor's start counts the face in the unit, and its range is
    `prepareRename`'s; the lexicon key `<face> Face` counts it in its length."""
    repo = definitions_repo(world)
    session = Session(world, repo, encodings=offered)
    assert session.capabilities["positionEncoding"] == unit, session.capabilities
    saved = (repo / FOLLOWED).read_bytes()
    assert definitions(session, "docs/lexicon.md")[-2] == (9, 2, per_astral + len(" Face"))
    before = semantic(session, FOLLOWED)
    added = len(saved.decode("utf-8").split("\n")) - 1
    uri = session.open(FOLLOWED, saved.decode("utf-8") + f"\n## {FACE} Smile {{#smile}}\n")
    anchor = (added + 1, len("## ") + per_astral + len(" Smile {#"), len("smile"), DEFINITION)
    assert semantic(session, FOLLOWED) == before + [anchor], "the buffer's anchor has its span before any save"
    prepared = session.request("textDocument/prepareRename", session.at(FOLLOWED, added + 1, 0))
    assert prepared["range"] == {"start": {"line": anchor[0], "character": anchor[1]},
                                 "end": {"line": anchor[0], "character": anchor[1] + anchor[2]}}, prepared
    session.change(uri, saved.decode("utf-8"), 2)
    assert semantic(session, FOLLOWED) == before, "removing it removes the span"
    assert (repo / FOLLOWED).read_bytes() == saved, "the door wrote the file"
    session.close()


def test_ac220_a_row_removed_in_an_unsaved_buffer_takes_its_span_with_it(world):
    """The buffer drops the `Engine` row: `LEX-1` is no longer in the file, so it has no span, and every other token of
    the file moves up one line, unchanged."""
    repo = definitions_repo(world)
    session = Session(world, repo)
    rows = (repo / "docs/lexicon.md").read_text("utf-8").split("\n")
    assert rows[4] == "| Engine | The process. |", rows
    session.open("docs/lexicon.md", "\n".join(rows[:4] + rows[5:]))
    assert semantic(session, "docs/lexicon.md") == [(line - 1, column, length, modifiers) for line, column, length,
                                                    modifiers in DEFINITION_TOKENS["docs/lexicon.md"] if line != 4]
    session.close()


def test_ac220_the_door_encodes_declaration_as_modifier_one_and_computes_nothing_else(tmp_path):
    ranges = [{"line": 1, "start": 2, "end": 7, "declaration": True}, {"line": 2, "start": 2, "end": 7},
              {"line": 2, "start": 8, "end": 14, "declaration": True}]
    server, clone, client = door(tmp_path, {"ranges": ranges})
    server.units = "utf-16"
    answer = server._request("textDocument/semanticTokens/full",
                             {"textDocument": {"uri": (clone / "a.md").as_uri()}})
    assert answer == {"data": [0, 2, 5, 0, 1, 1, 2, 5, 0, 0, 0, 6, 6, 0, 1]}, answer
    assert client.requests == [("POST", "/v1/citations", {"path": "a.md", "overlay": {"open.md": "unsaved\n"},
                                                          "units": "utf-16"})], client.requests


def test_ac220_a_replayed_session_answers_the_same_bytes(world):
    repo = definitions_repo(world)
    transcripts = []
    for _ in range(2):
        session = Session(world, repo)
        for path in DEFINITION_TOKENS:
            session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": (repo / path).as_uri()}})
        session.close()
        transcripts.append([body for body in session.transcript if not is_published(body)])
    assert transcripts[0] == transcripts[1], "one session replayed answered different bytes"


# -- AC-221 -------------------------------------------------------------------------------------------------

def test_ac221_front_matter_cites_and_the_title_heading_defines(world):
    """UG-8.2 **Front matter**: the entry's id on its title heading line is its definition token (AC-220), every
    address in the front matter a citation token (AC-217), the entry's own id included (RUL-130); on the title heading
    line references answer the root, hover and definition `null` (AC-83, RUL-130)."""
    repo = front_matter_repo(world)
    session = Session(world, repo)
    path = "docs/dec/DEC-1.md"
    heading = DEC_1.split("\n")[4]
    assert heading == "# DEC-1 — One", f"the fixture moved: {heading!r}"
    defined = definitions(session, path)
    assert (4, 2, 5) in defined and not [token for token in defined if token[0] < 4], \
        f"the id on the title heading line (line 5) is the definition, nothing in the front matter is: {defined}"
    assert tokens(session, path) == [(2, 5, 6)], "SPEC-1 in the front matter is the file's one citation token"
    assert DEC_4.split("\n")[1] == "id: DEC-4", f"the fixture moved: {DEC_4!r}"
    assert tokens(session, "docs/dec/DEC-4.md") == [(1, 4, 5)], \
        "DEC-4's own id in its front matter is a citation token: an entry declares its id only on its title heading"
    assert (3, 2, 5) in definitions(session, "docs/dec/DEC-4.md"), "DEC-4's title heading line still defines it"
    cited = [located(repo, "README.md", 2, 0, 24), located(repo, "README.md", 2, 29, 43),
             located(repo, "docs/spec/SPEC-1.md", 2, 5, 10)]
    for column in (3, len(heading) - 3):
        hover, definition, references, declared = own_line(session, path, 4, column)
        assert (hover, definition) == (None, None), (column, hover, definition)
        assert references == cited, \
            f"the citers of DEC-1 and of every address under it, none in DEC-1.md itself: {references}"
        assert declared == [located(repo, path, 0, 0, 0), *cited], f"the root, which starts at line 1: {declared}"
    session.close()


# -- AC-222 -------------------------------------------------------------------------------------------------

SILENT = "Cites DEC-1 and LEX-3.\n"
"""The text of every document the server must stay silent about: in a served clone, both citations would open."""


def at_document(document: Path, line: int, character: int) -> dict:
    return {"textDocument": {"uri": document.as_uri()}, "position": {"line": line, "character": character}}


def five_reads(session: Session, document: Path, line: int, column: int) -> list:
    """Hover, definition, references with the declaration, completion after `<prefix>-`, and the document's semantic
    tokens, at the citation written at (`line`, `column`): `Session.request` fails on any error response."""
    at = at_document(document, line, column)
    return [session.request("textDocument/hover", at), session.request("textDocument/definition", at),
            session.request("textDocument/references", {**at, "context": {"includeDeclaration": True}}),
            session.request("textDocument/completion", at_document(document, line, column + len("DEC-"))),
            session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": document.as_uri()}})]


def open_document(session: Session, document: Path, text_: str, version: int = 1) -> str:
    uri = document.as_uri()
    if version == 1:
        session.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "markdown", "version": 1,
                                                                 "text": text_}})
    else:
        session.change(uri, text_, version)
    return uri


def notifications(session: Session, method: str) -> list[dict]:
    """Every notification `method` the server wrote so far, in order: the transcript, not the queue a test reads."""
    return [message["params"] for message in map(json.loads, list(session.transcript))
            if message.get("method") == method]


def git_files(repo: Path) -> list[str]:
    return sorted(path.relative_to(repo).as_posix() for path in (repo / ".git").rglob("*"))


def ac222_window(world) -> tuple[Path, Path, Path, Path, Path]:
    """AC-222's window, its four folders in order: a git repository with no `.tessera/`, a folder that is no git
    repository, Tessera clone A, and Tessera clone B (both the AC-78 fixture, at two paths) whose working tree holds a
    nested git repository with no `.tessera/`; and that nested repository. Each silent place holds `notes.md`
    (`SILENT`); A alone has minted `DEC-3`."""
    plain = world.repo("plain")
    write_lf(plain / "notes.md", SILENT)
    world.commit_all(plain, "notes")
    loose = world.root / "loose"
    loose.mkdir()
    write_lf(loose / "notes.md", SILENT)
    assert run_bounded(["git", "rev-parse", "--show-toplevel"], cwd=loose, env=world.env,
                       capture_output=True).returncode != 0, f"{loose} is inside a git working tree"
    a, b = keyed_repo(world, name="clone-a"), keyed_repo(world, name="clone-b")
    nested = b / "vendor/nested"
    nested.mkdir(parents=True)
    world.git(nested, "init", "-q")
    write_lf(nested / "notes.md", SILENT)
    minted = world.tessr(a, "mint", "dec", "Only in A")
    assert minted.out.startswith("DEC-3\t"), minted.out
    world.commit_all(a, "DEC-3 minted in A alone")
    return plain, loose, a, b, nested


IN_A = text("README.md") + "Also DEC-3.\n"
IN_B = text("README.md") + "See also DEC-2 and DEC-3.\n"


def ac222_script(session: Session, plain: Path, loose: Path, a: Path, b: Path, nested: Path) -> dict:
    """One scripted session of AC-222's window, its answers by name. The silent documents are opened first and B's
    buffer last, then B's buffer is changed once: B's second publication comes from a diagnostics pass that began
    after the pass holding every earlier buffer had ended, so nothing the silent buffers could cause is pending."""
    answers: dict = {"capabilities": session.capabilities}
    silent = [plain / "notes.md", loose / "notes.md", nested / "notes.md"]
    for document in silent:
        open_document(session, document, SILENT)
    open_document(session, a / "README.md", IN_A)
    uri_b = open_document(session, b / "README.md", IN_B)
    answers["published B"] = session.diagnostics(uri_b)
    for document in silent:
        answers[f"silent {document}"] = five_reads(session, document, 0, len("Cites ")) + [
            session.request("textDocument/prepareRename", at_document(document, 0, 6)),
            session.request("workspace/executeCommand", {
                "command": "tessr.brief", "arguments": [document.as_uri(), {"line": 0, "character": 6}]})]
    answers["A cites DEC-3"] = five_reads(session, a / "README.md", 3, len("Also "))
    answers["B cites DEC-3"] = five_reads(session, b / "README.md", 3, len("See also DEC-2 and "))
    answers["B cites DEC-2"] = session.request("textDocument/hover", at_document(b / "README.md", 3, len("See also ")))
    open_document(session, b / "README.md", IN_B, version=2)
    answers["published B again"] = session.diagnostics(uri_b)
    return answers


def test_ac222_a_window_serves_each_tessera_clone_from_its_own_engine_and_is_silent_elsewhere(world):
    plain, loose, a, b, nested = ac222_window(world)
    before = git_files(plain)
    transcripts = []
    for replay in range(2):
        session = Session(world, a, folders=[plain, loose, a, b])
        answers = ac222_script(session, plain, loose, a, b, nested)
        session.close()
        transcripts.append([body for body in session.transcript if not is_published(body)])
        assert answers["capabilities"]["workspace"] == {
            "workspaceFolders": {"supported": True, "changeNotifications": True}}, answers["capabilities"]
        for document in (plain, loose, nested):
            assert answers[f"silent {document / 'notes.md'}"] == [None] * 7, (document, answers)
        hover, definition, references, completion, tokens_a = answers["A cites DEC-3"]
        assert hover["contents"]["value"].split("\n")[0] == "**DEC-3** · Only in A", hover
        assert definition == located(a, "docs/dec/DEC-3.md", 0, 0, 0), definition
        assert references == [definition, located(a, "README.md", 3, 5, 10)], references
        assert [item["label"] for item in completion["items"]] == ["DEC-1", "DEC-2", "DEC-3"], completion
        assert tokens_a == {"data": [2, 25, 5, 0, 0, 1, 5, 5, 0, 0]}, f"A's buffer, A's entries: {tokens_a}"
        assert answers["B cites DEC-3"][:2] == [None, None], f"DEC-3 does not resolve in B: {answers}"
        assert [item["label"] for item in answers["B cites DEC-3"][3]["items"]] == ["DEC-1", "DEC-2"], answers
        assert answers["B cites DEC-3"][4] == {"data": [2, 25, 5, 0, 0, 1, 9, 5, 0, 0, 0, 10, 5, 0, 4]}, \
            f"B's buffer, B's entries: DEC-2 opens, DEC-3 reads red (AC-223): {answers['B cites DEC-3'][4]}"
        assert answers["B cites DEC-2"]["contents"]["value"].startswith("**DEC-2** · Ledger per registry"), answers
        for published in (answers["published B"], answers["published B again"]):
            assert [(item["code"], item["range"]["start"]) for item in published] == [
                ("E-CITE-UNKNOWN", {"line": 3, "character": 19})], published
        assert [params["uri"] for params in notifications(session, "textDocument/publishDiagnostics")] == [
            (b / "README.md").as_uri()] * 2, "A's buffer is clean, and nothing else is a served clone's document"
        assert notifications(session, "window/showMessage") == [], "no message, for any folder"
        assert git_files(plain) == before, f"the server wrote in {plain / '.git'} (replay {replay})"
    assert transcripts[0] == transcripts[1], "one session of one window replayed answered different bytes"


def change_folders(session: Session, added: list[Path], removed: list[Path]) -> None:
    session.notify("workspace/didChangeWorkspaceFolders", {"event": {
        "added": [{"uri": folder.as_uri(), "name": folder.name} for folder in added],
        "removed": [{"uri": folder.as_uri(), "name": folder.name} for folder in removed]}})


def card_title(session: Session, document: Path, line: int, column: int) -> str | None:
    hover = session.request("textDocument/hover", at_document(document, line, column))
    return None if hover is None else hover["contents"]["value"].split("\n")[0]


def test_ac222_the_served_clones_follow_the_folders_and_the_file_at_each_request(world):
    """A clone added by `didChangeWorkspaceFolders` is served from the next request and a removed one no longer,
    its published diagnostics cleared; a folder's clone whose `.tessera/registries.toml` appears during the session is
    served from the next request, and no longer once it is gone."""
    a, b, c = (brief_repo(world, name=name) for name in ("clone-a", "clone-b", "clone-c"))
    aside = c / "aside"
    (c / ".tessera").rename(aside)
    session = Session(world, a, folders=[a, c])
    readme_a, readme_b, readme_c = a / "README.md", b / "README.md", c / "README.md"
    assert card_title(session, readme_a, 2, 26) == "**LEX-3** · Ledger"
    assert card_title(session, readme_b, 2, 26) is None, "B is no folder of the window"
    assert card_title(session, readme_c, 2, 26) is None, "C's working tree holds no .tessera/registries.toml"
    uri_b = open_document(session, readme_b, text("README.md") + "Never granted: DEC-99.\n")
    change_folders(session, added=[b], removed=[])
    assert card_title(session, readme_b, 2, 26) == "**LEX-3** · Ledger", "B is served from the next request"
    assert sorted(item["code"] for item in session.diagnostics(uri_b)) == ["E-CITE-NAME-NUMBER", "E-CITE-UNKNOWN"], \
        "and diagnosed: the dangling address, and the Ledger's number the fixture writes beside its name (AC-432)"
    change_folders(session, added=[], removed=[a, b])
    assert session.diagnostics(uri_b) == [], "a clone no longer served keeps no diagnostic"
    assert card_title(session, readme_b, 2, 26) is None and card_title(session, readme_a, 2, 26) is None
    aside.rename(c / ".tessera")
    assert card_title(session, readme_c, 2, 26) == "**LEX-3** · Ledger", "the file is tested at each request"
    (c / ".tessera").rename(aside)
    assert card_title(session, readme_c, 2, 26) is None, "and its absence too"
    assert notifications(session, "window/showMessage") == [], notifications(session, "window/showMessage")
    session.close()


def test_ac222_a_folder_above_its_clones_serves_each_tessera_clone_below_it_from_its_own_engine(world):
    """A window of one folder that is no repository and holds the repositories side by side, as a directory of
    several clones opened whole: a document of Tessera clone A one level below it and one of Tessera clone B two levels
    below it are each answered from their own clone and diagnosed, `DEC-3`, minted in A alone, resolving from A's
    document and not from B's; a document of a git repository below it that declares nothing, and one of a Tessera
    clone outside the folder, stay silent, with no diagnostic and no message."""
    parent = world.root / "workspace"
    a = keyed_repo(world, name="workspace/clone-a")
    b = keyed_repo(world, name="workspace/group/clone-b")
    outside = keyed_repo(world, name="elsewhere")
    minted = world.tessr(a, "mint", "dec", "Only in A")
    assert minted.out.startswith("DEC-3\t"), minted.out
    world.commit_all(a, "DEC-3 minted in A alone")
    plain = world.repo("workspace/plain")
    write_lf(plain / "notes.md", SILENT)
    world.commit_all(plain, "notes")
    assert run_bounded(["git", "rev-parse", "--show-toplevel"], cwd=parent, env=world.env,
                       capture_output=True).returncode != 0, f"{parent} is inside a git working tree"
    world.clones.extend([a, b, outside])  # the engines a document below the folder starts, stopped at teardown
    session = Session(world, parent, folders=[parent])
    open_document(session, plain / "notes.md", SILENT)
    open_document(session, outside / "README.md", IN_B)
    assert five_reads(session, plain / "notes.md", 0, len("Cites ")) == [None] * 5, "a repository that declares nothing"
    assert five_reads(session, outside / "README.md", 3, len("See also DEC-2 and ")) == [None] * 5, \
        "a Tessera clone outside the window's folder"
    open_document(session, a / "README.md", IN_A)
    uri_b = open_document(session, b / "README.md", IN_B)
    assert card_title(session, a / "README.md", 3, len("Also ")) == "**DEC-3** · Only in A", "A, one level down"
    assert card_title(session, b / "README.md", 3, len("See also DEC-2 and ")) is None, "DEC-3 does not resolve in B"
    assert card_title(session, b / "README.md", 3, len("See also ")) == "**DEC-2** · Ledger per registry", \
        "B, two levels down, answered from its own clone"
    assert [(item["code"], item["range"]["start"]) for item in session.diagnostics(uri_b)] == [
        ("E-CITE-UNKNOWN", {"line": 3, "character": 19})], "B's buffer is diagnosed from B's engine"
    published = [params["uri"] for params in notifications(session, "textDocument/publishDiagnostics")]
    assert published == [uri_b], f"A's buffer is clean, and nothing outside A and B is published: {published}"
    assert notifications(session, "window/showMessage") == [], notifications(session, "window/showMessage")
    session.close()


def test_ac222_a_tessera_clone_nested_in_a_served_clone_is_answered_from_its_own_engine(world):
    """A Tessera clone that is a repository of its own inside the folder's own Tessera clone: its document is
    answered from its own engine, `DEC-3`, minted in it alone, resolving there and not in the outer clone, and the
    outer clone's diagnostics hold no finding in its files."""
    outer = keyed_repo(world, name="outer")
    nested = keyed_repo(world, name="outer/vendor/nested")
    minted = world.tessr(nested, "mint", "dec", "Only in the nested clone")
    assert minted.out.startswith("DEC-3\t"), minted.out
    world.commit_all(nested, "DEC-3 minted in the nested clone alone")
    world.clones.append(nested)  # the engine its document starts, stopped at teardown
    session = Session(world, outer)
    uri_outer = open_document(session, outer / "README.md", IN_B)
    uri_nested = open_document(session, nested / "README.md", IN_A + "Never granted: DEC-99.\n")
    assert card_title(session, nested / "README.md", 3, len("Also ")) == "**DEC-3** · Only in the nested clone"
    assert card_title(session, outer / "README.md", 3, len("See also DEC-2 and ")) is None, "DEC-3 is not the outer's"
    # One pass judges both, the clones in path order: the outer clone's publication comes first.
    assert [(item["code"], item["range"]["start"]) for item in session.diagnostics(uri_outer)] == [
        ("E-CITE-UNKNOWN", {"line": 3, "character": 19})], "the outer clone's own buffer"
    assert [item["code"] for item in session.diagnostics(uri_nested)] == ["E-CITE-UNKNOWN"], "its own engine's"
    published = {params["uri"] for params in notifications(session, "textDocument/publishDiagnostics")
                 if params["diagnostics"]}
    assert published == {uri_outer, uri_nested}, f"the outer clone holds no finding in the nested files: {published}"
    session.close()


def tessera_repo(path: Path) -> Path:
    """A git working tree at `path` holding `.tessera/registries.toml`, empty: a Tessera clone to the door."""
    (path / ".tessera").mkdir(parents=True)
    write_lf(path / ".tessera/registries.toml", "")
    run_bounded(["git", "init", "-q", str(path)], check=True, capture_output=True)
    return path


def test_ac222_a_clone_below_a_folder_is_served_and_a_read_naming_no_clone_never_reads_it(tmp_path):
    """Below a folder that is no repository, a Tessera clone is answered at each request without being listed first.
    A read that names no clone, a terminal line without a directory or `tessr.brief` of an Address, never reads a
    clone below a folder, even the only one the window shows: the server cannot know it is the only one
    (ADR-25.2.1). The clones the window shows are those holding an open buffer, then those whose diagnostics are
    still published. A repository there that declares nothing, a clone outside the folder, and a terminal in either,
    are never served."""
    root = tmp_path.resolve()
    parent = root / "workspace"
    clones = {name: tessera_repo(root / path) for name, path in
              (("a", "workspace/a"), ("b", "workspace/group/b"), ("outside", "outside"))}
    (clones["b"] / "docs").mkdir()
    plain = parent / "plain"
    run_bounded(["git", "init", "-q", str(plain)], check=True, capture_output=True)
    server = Server(BytesIO(), BytesIO(), parent)
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": parent.as_uri(), "name": "workspace"}]})
    engines = {name: _OneAnswer(TEXT_LINKS) for name in clones}
    for name, clone in clones.items():
        server.clients[clone] = engines[name]
    assert server.path_of((clones["b"] / "docs/x.md").as_uri()) == (clones["b"], "docs/x.md")
    assert server.path_of((clones["a"] / "x.md").as_uri()) == (clones["a"], "x.md")
    assert server.path_of((plain / "x.md").as_uri()) is None, "a repository that declares nothing"
    assert server.path_of((clones["outside"] / "x.md").as_uri()) is None, "a clone outside the folder"

    def links(directory: Path | None) -> list:
        params = {"text": "see DEC-1 now", **({} if directory is None else {"cwd": directory.as_uri()})}
        return server._request(TERMINAL_LINKS, params)["links"]

    def brief() -> str | None:
        return server._request("workspace/executeCommand", {"command": "tessr.brief",
                                                            "arguments": [{"address": "DEC-1"}]})

    assert [link["location"]["uri"] for link in links(clones["a"] / ".tessera")] == [
        (clones["a"] / "docs/dec/DEC-1.md").as_uri()], "a terminal in A is read in A, shown or not"
    assert links(plain) == [] and links(clones["outside"]) == [] and links(None) == []
    show(server, clones["a"])
    assert links(None) == [], "A alone is shown, and is no folder's own: a line without a directory is not guessed"
    assert brief() is None, "`tessr.brief` of an Address reads a folder's own clone, and there is none"
    assert (server.shown_clones(), server.folder_clones()) == ([clones["a"]], []), "A is shown, and no folder's own"
    show(server, clones["b"])
    assert server.shown_clones() == [clones["a"], clones["b"]], "in the order their first buffer opened"
    for name in ("a", "b"):
        server._notification("textDocument/didClose", {"textDocument": {"uri": (clones[name] / "x.md").as_uri()}})
    server.published[clones["b"]] = {"docs/x.md"}
    server.published[clones["a"]] = set()
    assert server.shown_clones() == [clones["b"]], \
        "a clone whose diagnostics are still published, until they are cleared"
    assert {name: [path for _, path, _ in engine.requests] for name, engine in engines.items()} == {
        "a": ["/v1/text-links"], "b": [], "outside": []}, "only the line read in A's directory reached an engine"


def test_ac83_brief_of_an_address_reads_the_first_folder_s_own_clone_never_a_clone_shown_below_a_folder(
        tmp_path, monkeypatch):
    """`tessr.brief` of an Address in a window whose one folder is a directory above a Tessera clone the window shows:
    `null`, and no engine is asked, since no folder's own clone is served. Once a Tessera clone is added as a folder of
    its own, the brief is read there, the first folder's own served clone, and never in the clone below the first
    folder."""
    root = tmp_path.resolve()
    below, own = tessera_repo(root / "workspace/below"), tessera_repo(root / "own")
    server = Server(BytesIO(), BytesIO(), root)
    server._request("initialize", {"processId": None, "capabilities": {}, "workspaceFolders": [
        {"uri": (root / "workspace").as_uri(), "name": "workspace"}]})
    engines = {clone: _OneAnswer({"read in": clone.name}) for clone in (below, own)}
    server.clients.update(engines)
    monkeypatch.setattr(lsp, "brief_text", lambda payload, paint, verbose: f"brief read in {payload['read in']}")
    show(server, below)

    def brief() -> str | None:
        return server._request("workspace/executeCommand", {"command": "tessr.brief",
                                                            "arguments": [{"address": "DEC-1"}]})

    assert brief() is None, "the clone the window shows lies below a folder: the server does not guess it"
    server._notification("workspace/didChangeWorkspaceFolders", {"event": {
        "added": [{"uri": own.as_uri(), "name": "own"}], "removed": []}})
    assert brief() is None, "two candidates, the folder's own clone and the one shown below a folder"
    server._notification("textDocument/didClose", {"textDocument": {"uri": (below / "x.md").as_uri()}})
    assert brief() == "brief read in own", "the one candidate, a folder's own"
    assert ([path for _, path, _ in engines[below].requests], [path for _, path, _ in engines[own].requests]) == (
        [], ["/v1/brief"]), "the brief is read in the folder's own clone alone"


def test_ac222_a_changed_path_is_its_own_clone_s_never_an_outer_clone_s(tmp_path):
    """A working-tree change (`workspace/didChangeWatchedFiles`) judges the changed path's own clone again: a write in
    the git directory, or the working tree, of a Tessera clone nested in the folder's own clone and not shown judges
    neither clone; once that nested clone is shown, a write in its working tree judges it and not the outer one; a
    write in the outer clone's working tree judges the outer one, and a change of its git directory itself does not."""
    root = tmp_path.resolve()
    outer = tessera_repo(root / "outer")
    nested = tessera_repo(outer / "vendor/nested")
    (nested / "docs").mkdir()
    server = Server(BytesIO(), BytesIO(), outer)
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": outer.as_uri(), "name": "outer"}]})
    server.git_dirs.update({outer: (outer / ".git", outer / ".git"), nested: (nested / ".git", nested / ".git")})

    def judged(path: Path) -> list[Path]:
        server.dirty.clear()
        server._files_changed([{"uri": path.as_uri(), "type": 2}])
        return sorted(server.dirty)

    assert judged(nested / ".git/tessera/door.log") == [], "the nested clone's git directory is no clone's change"
    assert judged(outer / ".git") == [], "nor is the outer clone's git directory itself, though its clone is the outer"
    assert judged(nested / "docs/x.md") == [], "the nested clone is not shown, and is not the outer clone's"
    assert judged(outer / "README.md") == [outer]
    show(server, nested, "docs/y.md")
    assert judged(nested / "docs/x.md") == [nested], "shown: its own change"
    assert judged(nested / "gone/x.md") == [nested], \
        "a deleted directory's path: its nearest existing directory's clone"
    assert judged(root / "elsewhere.md") == [], "outside every clone the window knows"


def test_ac521_in_a_git_directory_only_the_ledger_view_and_the_scope_stores_judge_again(tmp_path):
    """An event in a clone's git directory judges that clone again below `refs/tessera/`, at `packed-refs` and below
    `tessera/scopes/`, and never for the engine's and the door's own writes there, nor for another ref; in a linked
    worktree, the Ledger view is read in git's common directory and the stores in the worktree's own, so an event there
    judges the worktree, and one of the main clone's stores does not."""
    root = tmp_path.resolve()
    main = tessera_repo(root / "main")
    git = ["git", "-C", str(main), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    run_bounded([*git, "commit", "-q", "--allow-empty", "-m", "root"], check=True, capture_output=True)
    linked = root / "linked"
    run_bounded([*git, "worktree", "add", "-q", "--detach", str(linked)], check=True, capture_output=True)
    (linked / ".tessera").mkdir()
    write_lf(linked / ".tessera/registries.toml", "")
    server = Server(BytesIO(), BytesIO(), main)
    server._request("initialize", {"processId": None, "capabilities": {}, "workspaceFolders": [
        {"uri": main.as_uri(), "name": "main"}, {"uri": linked.as_uri(), "name": "linked"}]})
    own = Path(run_bounded(["git", "-C", str(linked), "rev-parse", "--absolute-git-dir"], check=True,
                           capture_output=True, encoding="utf-8").stdout.strip())
    assert server.git_dirs_of(main) == (main / ".git", main / ".git"), server.git_dirs_of(main)
    assert server.git_dirs_of(linked) == (own, main / ".git"), server.git_dirs_of(linked)

    def judged(path: Path) -> list[Path]:
        server.dirty.clear()
        server._files_changed([{"uri": path.as_uri(), "type": 2}])
        return sorted(server.dirty)

    both = sorted([main, linked])
    for moved in (".git/refs/tessera/fetched/origin/adr", ".git/refs/tessera/alloc/adr", ".git/packed-refs"):
        assert judged(main / moved) == both, f"{moved} moves the Ledger view of both clones"
    assert judged(main / ".git/tessera/scopes/pub.git/refs/tessera/tip") == [main], "the main clone's store"
    assert judged(own / "tessera/scopes/pub.git/objects/pack/x.pack") == [linked], "the linked worktree's store"
    for written in (".git/tessera/engine.json", ".git/tessera/engine.log", ".git/tessera/lsp.log",
                    ".git/tessera/high-water.json", ".git/refs/heads/main", ".git/refs/tessera", ".git/packed-refs.lock",
                    ".git/tessera/scopes", ".git/index", ".git"):
        assert judged(main / written) == [], f"{written} is no move of a Ledger view or a store"
    assert judged(own / "tessera/engine.json") == [] and judged(own / "HEAD") == [], "the worktree's own writes"
    assert judged(linked / "docs/x.md") == [linked], "the working tree still counts"


def framed(data: bytes) -> list[bytes]:
    """The bodies of the framed messages `data` holds, in order."""
    bodies = []
    while data:
        header, _, data = data.partition(b"\r\n\r\n")
        length = int(header.split(b"Content-Length: ")[1].split(b"\r\n")[0])
        bodies.append(data[:length])
        data = data[length:]
    return bodies


def test_ac521_the_git_directories_are_watched_only_with_relative_patterns(tmp_path):
    """With `relativePatternSupport`, the registration after `initialized` holds `**/*` and, per served folder clone,
    `refs/tessera/**` and `packed-refs` relative to its common git directory and `tessera/scopes/**` relative to its
    own; without it, `**/*` alone. A clone shown later, by a document opened below a folder, or a folder added, is
    registered once, on its own."""
    root = tmp_path.resolve()
    clone = tessera_repo(root / "clone")
    below = tessera_repo(root / "folder/below")

    added = tessera_repo(root / "added")

    def registrations(relative: bool, *opened: Path, dynamic: bool = True) -> list[dict]:
        out = BytesIO()
        server = Server(BytesIO(), out, root)
        watched = {"dynamicRegistration": dynamic, **({"relativePatternSupport": True} if relative else {})}
        server._request("initialize", {"processId": None, "capabilities": {"workspace": {
            "didChangeWatchedFiles": watched}}, "workspaceFolders": [
            {"uri": clone.as_uri(), "name": "clone"}, {"uri": (root / "folder").as_uri(), "name": "folder"}]})
        server._notification("initialized", {})
        for path in opened:
            show(server, path)
        server._notification("workspace/didChangeWorkspaceFolders", {"event": {
            "added": [{"uri": added.as_uri(), "name": "added"}], "removed": []}})
        return [json.loads(body)["params"]["registrations"] for body in framed(out.getvalue())]

    def relative(git_dir: Path) -> list[dict]:
        return [{"globPattern": {"baseUri": git_dir.as_uri(), "pattern": pattern}, "kind": 7}
                for pattern in ("refs/tessera/**", "packed-refs", "tessera/scopes/**")]

    assert registrations(False, below, below) == [[{"id": "workspace/didChangeWatchedFiles",
                                                    "method": "workspace/didChangeWatchedFiles",
                                                    "registerOptions": {"watchers": [{"globPattern": "**/*",
                                                                                      "kind": 7}]}}]]
    assert registrations(True, below, dynamic=False) == [], "no dynamic registration: nothing is registered"
    first, shown, folder = registrations(True, below, below)
    assert first == [{"id": "workspace/didChangeWatchedFiles", "method": "workspace/didChangeWatchedFiles",
                      "registerOptions": {"watchers": [{"globPattern": "**/*", "kind": 7},
                                                       *relative(clone / ".git")]}}], first
    assert [item["registerOptions"]["watchers"] for item in shown] == [relative(below / ".git")], shown
    assert [item["registerOptions"]["watchers"] for item in folder] == [relative(added / ".git")], folder
    assert len({item["id"] for item in [*first, *shown, *folder]}) == 3, "each registration has its own id"


def test_ac222_a_submodule_declaring_tessera_is_served_from_its_own_clone(tmp_path):
    """A Tessera clone added to the folder's own clone as a submodule is a clone of its own: its documents are
    answered from it, never from the outer clone."""
    root = tmp_path.resolve()
    source = tessera_repo(root / "source")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    run_bounded(["git", *identity, "-C", str(source), "add", "-A"], check=True, capture_output=True)
    run_bounded(["git", *identity, "-C", str(source), "commit", "-q", "-m", "declares"], check=True,
                capture_output=True)
    outer = tessera_repo(root / "outer")
    run_bounded(["git", *identity, "-c", "protocol.file.allow=always", "-C", str(outer), "submodule", "add", "-q",
                 str(source), "vendor/sub"], check=True, capture_output=True)
    sub = outer / "vendor/sub"
    server = Server(BytesIO(), BytesIO(), outer)
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": outer.as_uri(), "name": "outer"}]})
    assert server.path_of((sub / "x.md").as_uri()) == (sub, "x.md"), server.path_of((sub / "x.md").as_uri())
    assert server.path_of((outer / "x.md").as_uri()) == (outer, "x.md")


def test_ac222_a_folder_below_a_clone_s_root_serves_that_whole_clone_and_no_clone_beside_it(tmp_path):
    """A folder opened below a Tessera clone's root, its `docs/`: the folder's own clone is served, its documents
    outside the folder included, and listed among the served clones; a Tessera clone beside it, outside the folder, is
    not."""
    root = tmp_path.resolve()
    clone, beside = root / "clone", root / "beside"
    for repo in (clone, beside):
        (repo / ".tessera").mkdir(parents=True)
        write_lf(repo / ".tessera/registries.toml", "")
        run_bounded(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (clone / "docs").mkdir()
    server = Server(BytesIO(), BytesIO(), clone / "docs")
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": (clone / "docs").as_uri(), "name": "docs"}]})
    assert server.folder_clones() == [clone], server.folder_clones()
    assert server.path_of((clone / "README.md").as_uri()) == (clone, "README.md"), "outside the folder, in its clone"
    assert server.path_of((beside / "README.md").as_uri()) is None, "a clone beside the folder's own"


def test_ac222_a_configuration_error_is_shown_preceded_by_its_clone_and_the_reads_answer_as_ac83_says(world):
    """A window of two served clones in Local mode, A's working tree naming a default branch A lacks: `E-CONFIG-SOURCE`,
    located in no file of A, is shown once with A's path and a line break before it; A's reads answer with the default
    branch's configuration, the card saying so, and B's are untouched (AC-83, AC-222). In remote mode the key is
    checked against the remote's HEAD instead (AC-272)."""
    a, b = brief_repo(world, name="clone-a"), brief_repo(world, name="clone-b")
    configuration = (a / ".tessera/registries.toml").read_text("utf-8")
    assert configuration.count('default_branch = "main"') == 1, configuration
    assert configuration.endswith('[allocator]\nremote = ""\n') and world.git(a, "remote") == "", "Local mode"
    write_lf(a / ".tessera/registries.toml", configuration.replace('default_branch = "main"', 'default_branch = "trunk"'))
    session = Session(world, a, folders=[a, b])
    hover_a = session.request("textDocument/hover", at_document(a / "README.md", 2, 26))
    assert hover_a["contents"]["value"].endswith("\n\n" + UNREADABLE_CARD_LINE), hover_a
    assert all(answer is not None for answer in five_reads(session, a / "README.md", 2, 25)), "AC-83's fallback"
    hover_b = session.request("textDocument/hover", at_document(b / "README.md", 2, 26))
    assert UNREADABLE_CARD_LINE not in hover_b["contents"]["value"], hover_b
    open_document(session, a / "README.md", text("README.md"))
    shown = session.shown()
    assert shown.startswith(f"{a}\ntessr: error[E-CONFIG-SOURCE]: refs/heads/trunk: "), shown
    session.close()
    assert len(notifications(session, "window/showMessage")) == 1, notifications(session, "window/showMessage")


def test_ac222_a_branch_adding_tessera_before_it_lands_answers_null_and_publishes_the_error(world):
    """The default branch `main` holds no `.tessera/`; the checked-out branch adds it with the AC-78 fixture. The five
    reads answer `null`, never an error response, the configuration error is published on `.tessera/registries.toml`,
    and no message is shown."""
    repo = world.repo("adopting")
    write_lf(repo / "README.md", "# Before Tessera\n")
    world.commit_all(repo, "before Tessera")
    world.git(repo, "switch", "-q", "-c", "adopt-tessera")
    world.write_config(repo, text(".tessera/registries.toml"), remote="")
    for rel in REPO_FILES:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text(rel))
    world.commit_all(repo, "Tessera adopted on a branch")
    session = Session(world, repo)
    for path, line, column, _ in citations_of(repo):
        assert five_reads(session, repo / path, line, column) == [None] * 5, (path, line)
    uri = session.open("README.md")
    published = session.diagnostics((repo / ".tessera/registries.toml").as_uri())
    assert [item["code"] for item in published] == ["E-CONFIG-SOURCE"], published
    assert published[0]["message"].startswith("tessr: error[E-CONFIG-SOURCE]: .tessera/registries.toml"), published
    session.change(uri, text("README.md"), 2)
    assert [item["code"] for item in session.diagnostics((repo / ".tessera/registries.toml").as_uri())] == \
        ["E-CONFIG-SOURCE"], "a second diagnostics pass, begun after the first had ended"
    session.close()
    assert notifications(session, "window/showMessage") == [], notifications(session, "window/showMessage")


def engine_cannot_start(world, repo: Path) -> None:
    """Stop `repo`'s engine and make it unable to start: its log path is a directory, so the client's start fails
    at once, with no wait and whatever the OS or the account, and no request of anyone's can start it meanwhile."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    log = repo / ".git/tessera/engine.log"
    log.unlink(missing_ok=True)
    log.mkdir()


def engine_can_start(repo: Path) -> None:
    (repo / ".git/tessera/engine.log").rmdir()


def test_ac222_an_engine_that_cannot_start_answers_null_shown_once_until_a_read_is_answered(world):
    """A's engine cannot start, in a window of two served clones: the five reads answer `null`, and one message, A's
    path first, carries the failure; neither the next failing read nor B's answered reads send another; rename and
    `tessr.brief` answer it as an error response and show nothing; once A's engine answers a read and then fails again,
    one more message. No document is opened, so no diagnostics pass runs: every engine call is a request's."""
    a, b = brief_repo(world, name="clone-a"), brief_repo(world, name="clone-b")
    session = Session(world, a, folders=[a, b])
    readme_a, readme_b = a / "README.md", b / "README.md"
    engine_cannot_start(world, a)

    def shown() -> list[str]:
        return [params["message"] for params in notifications(session, "window/showMessage")]

    assert five_reads(session, readme_a, 2, 25) == [None] * 5
    assert len(shown()) == 1 and shown()[0].startswith(f"{a}\ntessr: error[E-ENGINE-UNREACHABLE]: "), shown()
    assert five_reads(session, readme_a, 2, 25) == [None] * 5
    assert all(answer is not None for answer in five_reads(session, readme_b, 2, 25)), "B's engine answers"
    assert len(shown()) == 1, f"one message until A answers a read: {shown()}"
    position = {"line": 2, "character": 26}
    for method, params in (("textDocument/prepareRename", at_document(readme_a, 2, 26)),
                           ("textDocument/rename", {**at_document(readme_a, 2, 26), "newName": "x"}),
                           ("workspace/executeCommand", {"command": "tessr.brief",
                                                         "arguments": [readme_a.as_uri(), position]})):
        refused = session.call(method, params)
        assert refused["error"]["data"]["code"] == "E-ENGINE-UNREACHABLE", (method, refused)
    assert len(shown()) == 1, f"rename and tessr.brief answer an error and show nothing: {shown()}"
    engine_can_start(a)
    assert card_title(session, readme_a, 2, 26) == "**LEX-3** · Ledger", "A's engine starts and answers"
    engine_cannot_start(world, a)
    assert session.request("textDocument/hover", at_document(readme_a, 2, 26)) is None
    assert len(shown()) == 2 and shown()[1] == shown()[0], f"a read was answered, so it is shown again: {shown()}"
    assert session.request("textDocument/definition", at_document(readme_a, 2, 26)) is None
    assert len(shown()) == 2, shown()
    assert session.proc.poll() is None, "the server process exited"
    session.close()


class _Scripted:
    """The engine's client, reduced to a script: each call takes the next outcome, an exception it raises or a
    (status, payload) it answers."""

    def __init__(self, tmp_path: Path, outcomes: list):
        self.outcomes = list(outcomes)
        self.runtime = type("Runtime", (), {"endpoint_path": tmp_path / "engine.json",
                                            "log_path": tmp_path / "engine.log"})()
        self.engines_started, self.answered_by = 0, None  # the client's record of its engine, read by the door's log

    def request(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def served_in_process(tmp_path: Path, outcomes: list, messages: list[dict]) -> tuple[int, list[dict], _Scripted]:
    """`Server.run` over framed `messages`, after `initialize` on one Tessera clone whose client is `_Scripted`, then
    `shutdown` and `exit`: its return code, every message it wrote but `initialize`'s answer, and the client."""
    server, clone, _ = door(tmp_path, {})
    client = _Scripted(tmp_path, outcomes)
    server.clients[clone] = client
    framed = [{"id": index, **message} for index, message in enumerate(messages, start=2)]
    stdin = b"".join(frame({"jsonrpc": "2.0", **message}) for message in [
        *framed, {"id": len(messages) + 2, "method": "shutdown"}, {"method": "exit"}])
    server.stdin, server.stdout = BytesIO(stdin), BytesIO()
    code = server.run()
    written, rest = [], server.stdout.getvalue()
    while rest:
        header, rest = rest.split(b"\r\n\r\n", 1)
        length = int(header.split(b"Content-Length: ")[1])
        written.append(json.loads(rest[:length]))
        rest = rest[length:]
    return code, written, client


FAILURES = [http.client.RemoteDisconnected("closed"), ConnectionResetError(104, "reset"),
            json.JSONDecodeError("Expecting value", "", 0), (503, {"detail": "no error key"})]
"""What the client's `request` raises or answers when it reaches no engine or cannot read an answer: an `OSError` (a
connection the engine closes before it is open, `RemoteDisconnected` being a `ConnectionResetError`), an answer that is
not JSON, and a failing status with no error. An answer lost once the connection is open is the client's own
`E-ENGINE-LOST`, never an exception of `http.client` (UG-21.1, the lost class)."""


@pytest.mark.parametrize("failure", FAILURES, ids=["remote-disconnected", "connection-reset", "unreadable-answer",
                                                    "failing-status"])
def test_ac222_any_engine_failure_answers_null_once_shown_and_never_ends_the_server(tmp_path, failure):
    """UGD-5, failures, in process and in order: a failing read answers `null` and shows the failure; the same
    failure again shows nothing; an answered read reopens the gate, so the next failure is shown; a changed failure is
    shown; rename and `tessr.brief` answer an error response and show nothing; `run` returns 0 after `exit`."""
    clone = tmp_path.resolve() / "clone"
    at = {"textDocument": {"uri": (clone / "a.md").as_uri()}, "position": {"line": 0, "character": 0}}
    changed = fail("E-CONFIG-SYNTAX", ".tessera/registries.toml", "unreadable", "TOML", "garbage", "fix it").to_json()
    code, written, client = served_in_process(tmp_path, [failure, failure, (200, {"ranges": []}), failure,
                                                         (500, {"error": changed}), failure, failure], [
        {"method": "textDocument/hover", "params": at},
        {"method": "textDocument/definition", "params": at},
        {"method": "textDocument/semanticTokens/full", "params": {"textDocument": at["textDocument"]}},
        {"method": "textDocument/references", "params": {**at, "context": {"includeDeclaration": True}}},
        {"method": "textDocument/completion", "params": at},
        {"method": "textDocument/rename", "params": {**at, "newName": "x"}},
        {"method": "workspace/executeCommand", "params": {"command": "tessr.brief",
                                                          "arguments": [at["textDocument"]["uri"], at["position"]]}}])
    assert code == 0 and client.outcomes == [], (code, client.outcomes)
    flow = [("show", message["params"]["message"].split("]")[0] + "]") if message.get("method") == "window/showMessage"
            else (message["id"], "error" if "error" in message else message["result"]) for message in written]
    unreachable = "tessr: error[E-ENGINE-UNREACHABLE]"
    assert flow == [("show", unreachable), (2, None), (3, None), (4, {"data": []}), ("show", unreachable), (5, None),
                    ("show", "tessr: error[E-CONFIG-SYNTAX]"), (6, None), (7, "error"), (8, "error"), (9, None)], flow
    refusals = [message["error"] for message in written if "error" in message]
    assert [error["data"]["code"] for error in refusals] == ["E-ENGINE-UNREACHABLE"] * 2, refusals


def test_ac222_one_failure_message_per_clone_even_when_two_clones_fail_alike(tmp_path):
    """Two served clones whose engines fail with the same error, code and location alike: each clone's failure is
    shown once, preceded by its own path; the gate is a clone's, so one clone's message never silences the other's."""
    clones = [tmp_path.resolve() / name for name in ("one", "two")]
    for clone in clones:
        (clone / ".tessera").mkdir(parents=True)
        write_lf(clone / ".tessera/registries.toml", "")
        run_bounded(["git", "init", "-q", str(clone)], check=True, capture_output=True)
    alike = fail("E-ENGINE-UNREACHABLE", ".git/tessera/engine.json", "down", "an engine", "none", "start it").to_json()
    server = Server(BytesIO(), BytesIO(), clones[0])
    server._request("initialize", {"processId": None, "capabilities": {},
                                   "workspaceFolders": [{"uri": clone.as_uri(), "name": clone.name} for clone in clones]})
    for clone in clones:
        server.clients[clone] = _Scripted(tmp_path, [(500, {"error": alike})] * 2)
    for clone in clones * 2:
        assert server._request("textDocument/hover", {"textDocument": {"uri": (clone / "a.md").as_uri()},
                                                      "position": {"line": 0, "character": 0}}) is None
    written = [json.loads(chunk.split(b"\r\n\r\n", 1)[1]) for chunk in server.stdout.getvalue().split(
        b"Content-Length: ")[1:]]
    assert [message["params"]["message"].split("\n")[0] for message in written] == [str(clone) for clone in clones], \
        written
    assert all(server.clients[clone].outcomes == [] for clone in clones)


# -- AC-223 -------------------------------------------------------------------------------------------------

def written(line: int, address: str, text_: str = CITES_TEXT, nth: int = 0) -> tuple[int, int, int]:
    """Where the `nth` occurrence of `address` is written on `line` of `text_`, as (line, column, length)."""
    row = text_.split("\n")[line]
    columns = [found.start() for found in re.finditer(re.escape(address), row)]
    return line, columns[nth], len(address)


# Every token of the files that cite, (line, column, length, modifiers); the citations with no token after them.
REFUSED_TOKENS = {
    CITES: [(*written(2, "DEC-1"), CITATION), (*written(2, "DEC-3"), CITATION),
            (*written(3, "DEC-99"), REFUSED),                 # E-CITE-UNKNOWN
            (*written(3, "DEC-5"), REFUSED),                  # E-CITE-PENDING
            (*written(3, "REL-1"), REFUSED),                  # E-CITE-RELEASED
            (*written(3, "ITEM-2"), REFUSED),                 # E-CITE-REMOVED
            (*written(4, "LEX-1.x"), REFUSED),                # E-CITE-SECTION, a row has no section
            (*written(4, "DEC-1.nowhere"), REFUSED),          # E-CITE-SECTION, routed, naming no node
            (*written(5, "DEC-1.alpha"), REFUSED),            # E-CITE-STALE, naming no node
            (*written(5, "DEC-1.x"), CITATION),               # E-CITE-STALE, still naming a node: it opens
            (*written(5, "DEC-1.gone"), REFUSED),             # E-CITE-IDENTITY, naming no node
            (*written(6, "DEC-007"), REFUSED),                # E-CITE-WIDTH, a lookalike `dec` pads to none
            (*written(6, "DEC-2"), RETIRED),
            (*written(7, "DEC-draft-abc123-1"), REFUSED)],    # E-CITE-PROVISIONAL, no draft of the tree states it
    RECORD: [(*written(2, "DEC-2", RECORD_TEXT), RETIRED)],  # a record's retired citation reads grey too
    "docs/lexicon.md": [(4, 2, 6, DEFINITION), (5, 2, 6, REFUSED), (5, 9, 6, DEFINITION)],  # the lookalike splits
}
LOOKALIKES = {(CITES, written(6, "DEC-007")[:2]), ("docs/lexicon.md", (5, 2))}
"""The zero-padded lookalikes: no citation, so what stands at them is their line's (AC-83)."""
NO_TOKEN = {
    CITES: [written(7, "DEC-4"), written(7, "SPEC-1.4"), written(8, "DEC-98")],
    RECORD: [written(2, "DEC-97", RECORD_TEXT)],
}


def markdown_files(repo: Path) -> list[str]:
    return sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*.md") if ".git" not in path.parts)


def check_located(world, repo: Path) -> tuple[dict[str, set[tuple[int, int]]], list[dict]]:
    """`check --tree worktree --json`: its citation errors (`E-CITE-*`, `E-RESOLVE-*`) located at a line and column,
    by file as 0-based (line, column), and its ignored findings."""
    judged = world.tessr(repo, "check", "--tree", "worktree", "--json").json()
    found: dict[str, set[tuple[int, int]]] = {}
    for error in judged["errors"]:
        path, *position = error["location"].split(":")
        if error["code"].startswith(("E-CITE-", "E-RESOLVE-")) and len(position) == 2:
            found.setdefault(path, set()).add((int(position[0]) - 1, int(position[1]) - 1))
    return found, judged.get("ignored") or []


def test_ac223_red_where_check_refuses_a_citation_that_opens_nothing_grey_where_a_retired_entry_file_is_gone(world):
    repo = refused_repo(world)
    session = Session(world, repo, encodings=["utf-32"])
    assert session.capabilities["semanticTokensProvider"] == {
        "legend": {"tokenTypes": ["enumMember"], "tokenModifiers": MODIFIERS}, "full": True}, session.capabilities
    found = {path: semantic(session, path) for path in markdown_files(repo)}
    assert {path: found[path] for path in REFUSED_TOKENS} == REFUSED_TOKENS, found
    located_, ignored = check_located(world, repo)
    assert [(item["code"], item["location"]) for item in ignored] == [("E-CITE-UNKNOWN", f"{CITES}:9:10")], ignored
    for path, tokens_ in found.items():
        cited = {(line, column) for line, column, _, modifiers in tokens_ if modifiers != DEFINITION}
        silent = {(line, column) for line, column, _ in NO_TOKEN.get(path, [])}
        assert located_.get(path, set()) <= cited | silent, f"{path}: check refuses where no citation stands"
        refused_ = {(line, column) for line, column, _, modifiers in tokens_ if modifiers == REFUSED}
        opening_ = {(line, column) for line, column, _, modifiers in tokens_ if modifiers == CITATION}
        assert refused_ <= located_.get(path, set()), f"{path}: red where check refuses nothing"
        assert located_.get(path, set()) - refused_ <= opening_, f"{path}: check refuses a grey or silent citation"
    assert located_[CITES] - {(line, column) for line, column, _, modifiers in REFUSED_TOKENS[CITES]
                              if modifiers == REFUSED} == {written(5, "DEC-1.x")[:2]}, located_
    for path, tokens_ in REFUSED_TOKENS.items():
        for line, column, length, modifiers in tokens_:
            if modifiers == DEFINITION:
                continue
            assert opens(session, path, line, column) == (modifiers == CITATION), (path, line, column, modifiers)
            references = session.request("textDocument/references", {**session.at(path, line, column),
                                                                      "context": {"includeDeclaration": False}})
            if (path, (line, column)) in LOOKALIKES:
                assert references == session.request("textDocument/references", {
                    **session.at(path, line, 0), "context": {"includeDeclaration": False}}), (path, line, references)
            elif modifiers == REFUSED:
                assert references is None, \
                    f"a red citation does not resolve, so no references (AC-83): {(path, line, column, references)}"
        for line, column, _ in NO_TOKEN.get(path, []):
            assert not opens(session, path, line, column), (path, line, column)
    citers = sorted((item["path"], item["line"]) for group in cli_json(world, repo, "brief", "DEC-2")["cited_by"]
                    for item in group["citers"])
    grey = session.request("textDocument/references", {**session.at(CITES, *written(6, "DEC-2")[:2]),
                                                       "context": {"includeDeclaration": False}})
    assert sorted((uri_path(ref["uri"]).relative_to(repo).as_posix(), ref["range"]["start"]["line"] + 1)
                  for ref in grey) == citers, "a grey citation resolves, retired: its references are its citers"
    session.close()


def test_ac223_an_unsaved_unallocated_id_reads_red_until_corrected_and_a_moved_file_turns_its_citations_grey(world):
    repo = refused_repo(world)
    session = Session(world, repo, encodings=["utf-32"])
    line = len(CITES_TEXT.split("\n")) - 1
    uri = session.open(CITES, CITES_TEXT + "Unsaved DEC-96.\n")
    assert [token for token in semantic(session, CITES) if token[0] == line] == [(line, 8, 6, REFUSED)]
    assert [(item["code"], item["range"]["start"]) for item in session.diagnostics(uri)
            if item["range"]["start"]["line"] == line] == [("E-CITE-UNKNOWN", {"line": line, "character": 8})], \
        "check over the same overlay refuses it where it stands"
    session.change(uri, CITES_TEXT + "Unsaved DEC-1.\n", 2)
    assert [token for token in semantic(session, CITES) if token[0] == line] == [(line, 8, 5, CITATION)]
    assert (*written(2, "DEC-3"), CITATION) in semantic(session, CITES)
    (repo / "docs/dec/DEC-3.md").rename(repo / "docs/kept-elsewhere.md")
    assert (*written(2, "DEC-3"), RETIRED) in semantic(session, CITES), "its file moved away, DEC-3 reads grey"
    session.close()


@pytest.mark.parametrize("entries, cites, red, silent", [
    pytest.param('\n[[ignore]]\ncode = "E-CITE-STALE"\npath = "docs/cites.md"\naddress = "DEC-1.alpha"\n'
                 'reason = "Kept on purpose."\n', CITES_TEXT, [], [written(5, "DEC-1.alpha")], id="routed-ignored"),
    pytest.param('\n[[ignore]]\ncode = "E-CITE-SECTION"\npath = "docs/cites.md"\naddress = "DEC-1.gone"\n'
                 'reason = "Names the wrong code."\n', CITES_TEXT, [written(5, "DEC-1.gone")], [],
                 id="code-differs"),
    pytest.param("", CITES_TEXT + "Again: DEC-98.\n", [written(9, "DEC-98", CITES_TEXT + "Again: DEC-98.\n")],
                 [written(8, "DEC-98")], id="count-in-location-order"),
    pytest.param('\n[[ignore]]\ncode = "E-CITE-WIDTH"\npath = "docs/cites.md"\naddress = "DEC-007"\n'
                 'reason = "A former numbering."\n', CITES_TEXT, [], [written(6, "DEC-007")], id="width-ignored"),
])
def test_ac223_a_refused_citation_follows_the_ignore_list_as_check_applies_it(world, entries, cites, red, silent):
    """An entry ignores a finding by code, path and address, up to its count in location order (UG-7.3): a routed
    section citation it names reads as nothing, as `check` ignores it; one whose code is not `check`'s stays red; the
    second `DEC-98` of a file whose entry counts one stays red."""
    repo = refused_repo(world, IGNORED_UNKNOWN + entries, cites)
    session = Session(world, repo, encodings=["utf-32"])
    found = semantic(session, CITES)
    located_, ignored = check_located(world, repo)
    for line, column, length in red:
        assert (line, column, length, REFUSED) in found and (line, column) in located_[CITES], (line, column, found)
    for line, column, length in silent:
        assert all(token[:2] != (line, column) for token in found), (line, column, found)
        assert f"{CITES}:{line + 1}:{column + 1}" in [item["location"] for item in ignored], ignored
    assert located_[CITES] == {token[:2] for token in found if token[3] == REFUSED} | {written(5, "DEC-1.x")[:2]}
    session.close()


def test_ac223_a_request_judges_the_identity_of_a_refused_section_citation_only_where_an_ignore_entry_names_it(
        world, monkeypatch):
    """In process, the identity of cited sections spied on: the file's refused section citations are red from their
    routing outcome, so no identity is judged, until an ignore entry names one of them by path and address; then that
    citation alone is judged, to learn its code."""
    from tessr.citations import identity
    from tessr.engine.service import Service
    judged: list[list[str]] = []
    judge = identity.CitationJudge.judge

    def spied(self, tree, table):
        judged.append([citation.address for citation in table.citations])
        return judge(self, tree, table)

    monkeypatch.setattr(identity.CitationJudge, "judge", spied)
    plain = refused_repo(world)
    answered = Service(plain).citations({"path": CITES, "units": "utf-32"})["ranges"]
    assert sum(1 for token in answered if token.get("refused")) == 10 and judged == [], judged
    line, column, length = written(6, "DEC-2")
    assert {"line": line + 1, "start": column, "end": column + length, "retired": True} in answered, answered
    named = refused_repo(world, IGNORED_UNKNOWN + '\n[[ignore]]\ncode = "E-CITE-STALE"\npath = "docs/cites.md"\n'
                         'address = "DEC-1.alpha"\nreason = "Kept on purpose."\n', name="named")
    answered = Service(named).citations({"path": CITES, "units": "utf-32"})["ranges"]
    assert sum(1 for token in answered if token.get("refused")) == 9 and judged == [["DEC-1.alpha"]], judged


def test_ac227_a_text_s_links_carry_the_kind_the_editor_s_tokens_give_the_same_file(world):
    """`/v1/text-links` classifies with the editor's routine (`navigation.classified`): sent the whole text of each
    file of AC-223's fixture that cites (an entry's own declaration is no citation of its file, while a text holding
    it cites it), its links are, by line, column and length, exactly that file's semantic tokens
    other than definition spans, `opens` where the token opens, `retired` where it is grey and `refused` where it is
    red; and a refusal the file's own place silences is refused in a text, which is no file of the tree: the ignore
    entry names `docs/cites.md` (`DEC-98`), and `docs/record.md` is a record (`DEC-97`). A link that opens carries
    `/v1/locate`'s card and definition, the others none."""
    from tessr.engine.service import Service
    repo = refused_repo(world)
    service = Service(repo)
    seen: set[str] = set()
    silenced = {CITES: [(*written(8, "DEC-98"), "refused")],
                RECORD: [(*written(2, "DEC-97", RECORD_TEXT), "refused")]}
    for path in REFUSED_TOKENS:
        text_ = (repo / path).read_text("utf-8")
        tokens_ = [(token["line"] - 1, token["start"], token["end"] - token["start"],
                    "retired" if token.get("retired") else "refused" if token.get("refused") else "opens")
                   for token in service.citations({"path": path, "units": "utf-32"})["ranges"]
                   if not token.get("declaration")]
        starts = [0] + [index + 1 for index, char in enumerate(text_) if char == "\n"]
        links = service.text_links({"text": text_, "tree": "worktree", "units": "utf-32"})["links"]
        placed = []
        for link in links:
            line = max(index for index, start in enumerate(starts) if start <= link["start"])
            placed.append((line, link["start"] - starts[line], link["end"] - link["start"], link["kind"]))
            assert text_[link["start"]:link["end"]] == link["address"], (path, link)
            if link["kind"] == "opens":
                located_ = service.locate({"path": path, "line": line + 1, "character": placed[-1][1],
                                           "units": "utf-32"})
                assert (link["card"], link["definition"]) == (located_.get("card"), located_.get("definition")), \
                    (path, link, located_)
            else:
                assert link["card"] is None and link["definition"] is None, (path, link)
        assert placed == sorted(tokens_ + silenced.get(path, [])), f"{path}: links {placed}, tokens {tokens_}"
        seen.update(kind for *_, kind in placed)
    assert seen == {"opens", "retired", "refused"}, f"every kind is exercised: {seen}"


def test_ac228_a_terminal_links_only_what_opens(tmp_path):
    """The engine's `refused` and `retired` links (a reply's struck and italic addresses) are no terminal link: they
    open nothing, and a terminal's only hover is a link's tooltip."""
    server, engines = window(tmp_path, ["only"])
    [opened] = TEXT_LINKS["links"]
    engines["only"].answer = {"links": [
        {"address": "DEC-99", "kind": "refused", "start": 0, "end": 6, "card": None, "definition": None},
        opened,
        {"address": "DEC-2", "kind": "retired", "start": 14, "end": 19, "card": None, "definition": None}]}
    answer = server._request(TERMINAL_LINKS, {"text": "DEC-99 DEC-1 + DEC-2",
                                              "cwd": (tmp_path / "only").resolve().as_uri()})
    assert [(link["start"], link["end"]) for link in answer["links"]] == [(4, 9)], answer


def test_ac223_the_door_encodes_retired_as_two_and_refused_as_four_and_computes_nothing_else(tmp_path):
    ranges = [{"line": 1, "start": 2, "end": 7, "retired": True},
              {"line": 1, "start": 8, "end": 14, "refused": True}, {"line": 2, "start": 0, "end": 5},
              {"line": 2, "start": 6, "end": 9, "declaration": True}]
    server, clone, client = door(tmp_path, {"ranges": ranges})
    server.units = "utf-16"
    answer = server._request("textDocument/semanticTokens/full",
                             {"textDocument": {"uri": (clone / "a.md").as_uri()}})
    assert answer == {"data": [0, 2, 5, 0, 2, 0, 6, 6, 0, 4, 1, 0, 5, 0, 0, 0, 6, 3, 0, 1]}, answer
    assert client.requests == [("POST", "/v1/citations", {"path": "a.md", "overlay": {"open.md": "unsaved\n"},
                                                          "units": "utf-16"})], client.requests


def test_ac223_a_replayed_session_answers_the_same_bytes(world):
    repo = refused_repo(world)
    transcripts = []
    for _ in range(2):
        session = Session(world, repo)
        for path in markdown_files(repo):
            session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": (repo / path).as_uri()}})
        session.close()
        transcripts.append([body for body in session.transcript if not is_published(body)])
    assert transcripts[0] == transcripts[1], "one session replayed answered different bytes"


def shallow_clone(world, repo: Path) -> Path:
    """`git clone --depth 1` of the fixture: shallow, and holding no ledger, which a clone does not fetch."""
    clone = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", repo.as_uri(), str(clone))
    for path in (CITES, RECORD):
        shutil.copyfile(repo / path, clone / path)
    return clone


def shallow_file(world, repo: Path) -> Path:
    """The fixture made shallow in place: its `.git/shallow` names `HEAD`'s parent, so its ledgers stay."""
    write_lf(repo / ".git/shallow", world.git(repo, "rev-parse", "HEAD~1") + "\n")
    return repo


def grafted(world, repo: Path) -> Path:
    """The fixture with a non-empty `info/grafts` that cuts `HEAD`'s parent off its history."""
    write_lf(repo / ".git/info/grafts", world.git(repo, "rev-parse", "HEAD~1") + "\n")
    return repo


@pytest.mark.parametrize("history, refusal, red", [
    pytest.param(shallow_clone, ("E-CHECK-SHALLOW", ".git/shallow"), {}, id="git-clone-depth"),
    pytest.param(shallow_file, ("E-CHECK-SHALLOW", ".git/shallow"), {}, id="written-shallow-file"),
    pytest.param(grafted, ("E-RESOLVE-SHALLOW", ".git/info/grafts"), {
        CITES: {written(3, "DEC-99")[:2], written(3, "REL-1")[:2], written(3, "ITEM-2")[:2],
                written(4, "LEX-1.x")[:2], written(6, "DEC-007")[:2], written(7, "DEC-draft-abc123-1")[:2]},
        "docs/lexicon.md": {(5, 2)}}, id="info-grafts"),
])
def test_ac223_no_citation_reads_red_where_check_locates_no_refusal_as_history_is_cut(world, history, refusal, red):
    """UG-7.1 and UG-19.2: in a shallow repository `check` refuses the run as a whole, and with `info/grafts` the
    identity of cited sections as a whole (the pending `DEC-5` reads shallow there), so `check` locates no refusal at
    those citations, and none reads red; what `check` still refuses where it stands reads red."""
    repo = history(world, refused_repo(world))
    session = Session(world, repo, encodings=["utf-32"])
    judged = world.tessr(repo, "check", "--tree", "worktree", "--json").json()
    assert (judged["errors"][0]["code"], judged["errors"][0]["location"]) == refusal, judged["errors"]
    located_, _ = check_located(world, repo)
    for path in (CITES, RECORD, "docs/lexicon.md"):
        found = semantic(session, path)
        assert {token[:2] for token in found if token[3] == REFUSED} == located_.get(path, set()) \
            == red.get(path, set()), (path, found, located_)
    session.close()


def unreadable_worktree_configuration(world) -> Path:
    """The fixture with its working tree's `.tessera/registries.toml` unparseable: `check` runs C1 alone (UGD-7.1)."""
    repo = refused_repo(world)
    write_lf(repo / ".tessera/registries.toml", "schema = = 7\n")
    return repo


def ledgers_never_fetched(world) -> Path:
    """A clone of a remote whose ledgers it never fetched: `check` runs C1 and refuses each ledger (`E-CHECK-LEDGER`),
    so no citation is judged, the id never granted included; the global registry's name and number resolve against
    its ledger's projected creation, which binds the lexicon's rows (ADR-23.2.6), grey, never red."""
    repo = unconverged(world)
    write_lf(repo / "README.md", text("README.md") + "Never granted: DEC-99. Granted: DEC-1.\n")
    return repo


def undecided_projection(world) -> Path:
    """The fixture with a registry `note` declared and committed whose ledger was never written, its initialisation
    not deciding the tree that holds `NOTE-1` (UG-7.1), and `docs/cites.md` citing `NOTE-1` and `NOTE-7`."""
    repo = refused_repo(world)
    world.write_config(repo, REFUSED_REGISTRIES.replace(
        "[citations]", '[registries.note]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
        '[registries.note.storage]\nkind = "directory"\npath = "docs/notes"\n\n[citations]'), remote="")
    (repo / "docs/notes").mkdir()
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — One\n\nBody.\n")
    world.commit_all(repo, "a registry declared, its ledger never written")
    write_lf(repo / CITES, CITES_TEXT + "Note: NOTE-1 and NOTE-7.\n")
    return repo


# What resolution still gives `docs/cites.md` where `check` stops before C4: its links and its grey citation.
UNJUDGED_CITES = [(*written(2, "DEC-1"), CITATION), (*written(2, "DEC-3"), CITATION),
                  (*written(5, "DEC-1.x"), CITATION), (*written(6, "DEC-2"), RETIRED)]


@pytest.mark.parametrize("stopped, path, stop, every", [
    pytest.param(unreadable_worktree_configuration, CITES,
                 ("E-CONFIG-SYNTAX", ".tessera/registries.toml:1:10"), UNJUDGED_CITES, id="configuration-unreadable"),
    pytest.param(ledgers_never_fetched, "README.md",
                 ("E-CHECK-LEDGER", "refs/tessera/alloc/dec"),
                 [(*written(2, "Ledger", text("README.md")), CITATION), (*written(2, "LEX-3", text("README.md")), CITATION)],
                 id="ledgers-never-fetched"),
    pytest.param(undecided_projection, CITES,
                 ("E-CHECK-LEDGER", "refs/tessera/alloc/note"), UNJUDGED_CITES, id="projection-undecided"),
])
def test_ac223_no_citation_reads_red_where_check_stops_before_judging_citations(world, stopped, path, stop, every):
    """UGD-7.1 and UG-7.1: with the working tree's configuration unreadable, a declared ledger never fetched, or an
    absent ledger whose initialisation does not decide the tree, `check --tree worktree` runs C1 alone, so it locates
    no refusal at any citation, and none reads red in any file; what resolution gives, the links and the grey
    citation, is unchanged."""
    repo = stopped(world)
    judged = world.tessr(repo, "check", "--tree", "worktree", "--json").json()
    assert judged["arms_run"] == ["C1"], judged
    assert (judged["errors"][0]["code"], judged["errors"][0]["location"]) == stop, judged["errors"]
    located_, _ = check_located(world, repo)
    assert located_ == {}, located_
    session = Session(world, repo, encodings=["utf-32"])
    assert semantic(session, path) == every, semantic(session, path)
    for markdown in markdown_files(repo):
        found = semantic(session, markdown)
        assert [token for token in found if token[3] == REFUSED] == [], (markdown, found)
    session.close()

# -- AC-224 -------------------------------------------------------------------------------------------------

UNDERLINED_TEXT = CITES_TEXT + (f"Wide {FACE} DEC-99 here.\n"
                                f"Wide sections DEC-1.{LONG_LETTER}x and DEC-1.n{LONG_LETTER} there.\n"
                                "A [link](missing/path.md) and an [anchor](dec/DEC-1.md#nope).\n")
"""`docs/cites.md` as AC-224 writes it in the working tree: AC-223's citations, then a refused citation after a
character outside the Basic Multilingual Plane, two refused section citations, the second's last segment holding one,
and a link to a path the tree lacks (`E-LINK-TARGET`) and to an anchor its target lacks (`E-LINK-ANCHOR`)."""
DUPLICATED_ITEMS = ITEMS.replace("\n\n## ITEM-2 — Second\n\nSecond.\n", "\n") + "\n## ITEM-1 — Again\n\nAgain.\n"
DUPLICATED_LEXICON = REFUSED_FILES["docs/lexicon.md"] + "| Engine | Again. |\n"
UNPORTABLE = "docs/dec/nul.md"
PUBLISHED = [CITES, UNPORTABLE, "docs/items.md", "docs/lexicon.md"]
"""The paths holding an error of `check --tree worktree --changed` over `underlined_repo`, in byte order."""
SPANS = sorted([(CITES, code) for code in ("E-CITE-UNKNOWN", "E-CITE-PENDING", "E-CITE-RELEASED", "E-CITE-REMOVED",
                                           "E-CITE-SECTION", "E-CITE-SECTION", "E-CITE-STALE", "E-CITE-STALE",
                                           "E-CITE-IDENTITY", "E-CITE-WIDTH", "E-CITE-UNKNOWN", "E-CITE-SECTION",
                                           "E-CITE-SECTION", "E-CITE-PROVISIONAL")]
               + [("docs/items.md", "E-FORM-ROWS"), ("docs/lexicon.md", "E-CITE-WIDTH")])
"""The diagnostics located where a citation or a lookalike starts: every `E-CITE-*` code `check --tree worktree`
locates (`E-CITE-PROVISIONAL` at a Provisional id no draft of the working tree states, AC-69; `E-CITE-FROM` judges a
staged or committed tree only; `E-RESOLVE-SHALLOW` is located
at a file, never at a citation), and the `E-FORM-ROWS` of a second `## ITEM-1` row, whose id the citation table holds
as a citation of `ITEM-1` that opens: the range follows the location, never the code."""
POINTS = sorted([(CITES, "E-LINK-TARGET"), (CITES, "E-LINK-ANCHOR"), (UNPORTABLE, "E-FORM-PORTABLE"),
                 ("docs/lexicon.md", "E-FORM-ROWS")])
"""The diagnostics located elsewhere: at a link, at a link's anchor, at a file (its path, no line), and at the key of
a second lexicon row keyed `Engine`, where no token starts: the same code as a span above, a point here."""


def underlined_repo(world) -> Path:
    """AC-223's fixture with, in the working tree only, `docs/cites.md` written as `UNDERLINED_TEXT`, a second row keyed
    `ITEM-1` in `docs/items.md` and a second row keyed `Engine` in the lexicon (each `E-FORM-ROWS`; the lexicon so in
    `--changed`'s scope, its zero-padded lookalike with it), and `docs/dec/nul.md`, a name Windows reserves
    (`E-FORM-PORTABLE`, located at the file)."""
    repo = refused_repo(world)
    write_lf(repo / CITES, UNDERLINED_TEXT)
    write_lf(repo / "docs/items.md", DUPLICATED_ITEMS)
    write_lf(repo / "docs/lexicon.md", DUPLICATED_LEXICON)
    write_lf(repo / UNPORTABLE, "# Nul\n\nBody.\n")
    return repo


def in_units(text_: str, column: int, unit: str) -> int:
    """A code-point column of `text_` counted in the session's unit."""
    return column if unit == "utf-32" else len(text_[:column].encode("utf-16-le")) // 2


def located_at(repo: Path, location: str, unit: str) -> tuple[str, dict]:
    """A `check` location as the path and the protocol position it names: `<path>:<line>:<col>` at that line and
    column counted in `unit`, a file (`<path>`) at line 1, column 0."""
    path, *position = location.split(":")
    if not position:
        return path, {"line": 0, "character": 0}
    line, column = int(position[0]) - 1, int(position[1]) - 1
    row = (repo / path).read_text("utf-8").split("\n")[line]
    return path, {"line": line, "character": in_units(row, column, unit)}


def token_range(found: list[tuple[int, int, int, int]], start: dict) -> dict | None:
    """The range of the citation token (modifiers 0) or refused token (4) `semanticTokens/full` answered at `start`, as
    the protocol's range; None where none starts there."""
    spans = [{"start": start, "end": {"line": line, "character": column + length}}
             for line, column, length, modifiers in found
             if (line, column) == (start["line"], start["character"]) and modifiers in (CITATION, REFUSED)]
    assert len(spans) <= 1, (start, found)
    return spans[0] if spans else None


def published_round(session: Session, repo: Path, paths: list[str]) -> dict[str, list[dict]]:
    """The diagnostics of one judgement, by path: the door publishes a judgement's paths in byte order."""
    return {path: session.diagnostics((repo / path).as_uri())
            for path in sorted(paths, key=lambda name: name.encode("utf-8"))}


@pytest.mark.parametrize("offered, unit, per_astral", [(["utf-16"], "utf-16", 2), (["utf-32", "utf-16"], "utf-32", 1)],
                         ids=["utf-16", "utf-32"])
def test_ac224_a_diagnostic_at_a_citation_underlines_its_semantic_token_and_every_other_is_a_point(
        world, offered, unit, per_astral):
    """Every diagnostic is `check`'s error at its location (an ignored finding publishes nothing); one located where a
    citation or refused token starts has exactly that token's range, compared with the token and never with an end
    the test computes, so a second way of computing the span cannot pass; every other one is zero-width at its
    location, the error located at a file at line 1, column 0."""
    repo = underlined_repo(world)
    session = Session(world, repo, encodings=offered)
    assert session.capabilities["positionEncoding"] == unit, session.capabilities
    session.open(CITES, UNDERLINED_TEXT)
    judged = world.tessr(repo, "check", "--tree", "worktree", "--changed", "--json").json()
    expected: dict[str, list[tuple[str, dict]]] = {}
    for error in judged["errors"]:
        path, start = located_at(repo, error["location"], unit)
        if (repo / path).is_file():
            expected.setdefault(path, []).append((error["code"], start))
    assert sorted(expected) == PUBLISHED, expected
    published = published_round(session, repo, PUBLISHED)
    spans, points = [], []
    for path, diagnostics in published.items():
        assert [(item["code"], item["range"]["start"]) for item in diagnostics] == expected[path], (path, diagnostics)
        assert all(item["severity"] == 1 and item["source"] == "tessr" for item in diagnostics), diagnostics
        found = semantic(session, path)
        for item in diagnostics:
            span, start = item["range"], item["range"]["start"]
            token = token_range(found, start)
            if token is not None:
                assert span == token, f"{path}: {item['code']} at {start} is not its token's range {token}: {span}"
                assert span["end"]["character"] > start["character"], (path, item)
                spans.append((path, item["code"]))
            else:
                assert span == {"start": start, "end": start}, f"{path}: {item['code']} is not zero-width: {span}"
                points.append((path, item["code"]))
    assert (sorted(spans), sorted(points)) == (SPANS, POINTS), (spans, points)
    assert published[UNPORTABLE][0]["range"] == {"start": {"line": 0, "character": 0},
                                                 "end": {"line": 0, "character": 0}}, published[UNPORTABLE]
    ignored = written(8, "DEC-98")
    assert [item["location"] for item in judged["ignored"]] == [f"{CITES}:{ignored[0] + 1}:{ignored[1] + 1}"]
    assert [item for item in published[CITES] if item["range"]["start"]["line"] == ignored[0]] == [], \
        "an ignored finding publishes nothing"
    by_line: dict[int, list[dict]] = {}
    for item in published[CITES]:
        by_line.setdefault(item["range"]["start"]["line"], []).append(item["range"])
    wide = len("Wide ") + per_astral + 1
    assert by_line[9] == [{"start": {"line": 9, "character": wide}, "end": {"line": 9, "character": wide + 6}}], \
        "after the astral character, start and end count it in the session's unit"
    _, last = by_line[10]
    assert last["end"]["character"] - last["start"]["character"] == len("DEC-1.n") + per_astral, by_line[10]
    session.close()


def test_ac224_an_unsaved_buffer_that_lengthens_a_refused_citation_lengthens_its_range(world):
    repo = refused_repo(world)
    session = Session(world, repo, encodings=["utf-32"])
    line, column, _ = written(3, "DEC-99")
    start = {"line": line, "character": column}
    uri = (repo / CITES).as_uri()
    ranges = []
    for version, address in enumerate(("DEC-999", "DEC-9999"), start=1):
        buffer = CITES_TEXT.replace("Never allocated DEC-99;", f"Never allocated {address};")
        if version == 1:
            session.open(CITES, buffer)
        else:
            session.change(uri, buffer, version)
        [item] = [item for item in session.diagnostics(uri) if item["range"]["start"] == start]
        assert item["code"] == "E-CITE-UNKNOWN", item
        assert item["range"] == token_range(semantic(session, CITES), start), item
        ranges.append(item["range"])
    assert (repo / CITES).read_text("utf-8") == CITES_TEXT, "the buffer is unsaved"
    assert ranges[1]["end"]["character"] == ranges[0]["end"]["character"] + 1 == column + len("DEC-9999"), ranges
    session.close()


def test_ac224_on_a_file_that_differs_from_head_refused_tokens_and_citation_diagnostics_stand_at_each_other(world):
    """On every file of `underlined_repo` that differs from `HEAD`, which `check --changed` judges whole, both ways: each
    token of modifiers 4 stands where a diagnostic starts, with that diagnostic's range; each diagnostic a Citation or
    a lookalike carries (every `E-CITE-*` code, AC-223) starts where a token starts, of modifiers 0 or 4."""
    repo = underlined_repo(world)
    listed = world.git(repo, "diff", "--name-only", "--no-renames", "HEAD") + "\n" + world.git(
        repo, "ls-files", "--others", "--exclude-standard")
    differ = sorted(path for path in listed.split("\n") if path and (repo / path).is_file())
    assert set(PUBLISHED) < set(differ), differ
    session = Session(world, repo)
    session.open(CITES, UNDERLINED_TEXT)
    published = published_round(session, repo, PUBLISHED)
    refused_tokens = cite_diagnostics = 0
    for path in differ:
        found = semantic(session, path)
        diagnostics = published.get(path, [])
        by_start = {(item["range"]["start"]["line"], item["range"]["start"]["character"]): item for item in diagnostics}
        for line, column, length, modifiers in found:
            if modifiers == REFUSED:
                refused_tokens += 1
                item = by_start.get((line, column))
                assert item is not None, f"{path}: a refused token at {line}:{column} stands at no diagnostic"
                assert item["range"]["end"] == {"line": line, "character": column + length}, (path, item, length)
        starts = {(line, column) for line, column, _, modifiers in found if modifiers in (CITATION, REFUSED)}
        for item in diagnostics:
            if item["code"].startswith("E-CITE-"):
                cite_diagnostics += 1
                start = (item["range"]["start"]["line"], item["range"]["start"]["character"])
                assert start in starts, f"{path}: {item['code']} at {start} stands at no token"
    assert (refused_tokens, cite_diagnostics) == (14, 15), \
        "13 refused tokens in docs/cites.md (its Provisional id, which no draft states, among them) and the lexicon's " \
        "lookalike; the same 14 diagnostics and the E-CITE-STALE " \
        f"of DEC-1.x, at a token that opens: {refused_tokens}, {cite_diagnostics}"
    session.close()


@pytest.mark.parametrize("history, spanning, unlocated, exit_", [
    pytest.param(lambda world, repo: repo, 16, ["docs/dec/DEC-4.md"], 1, id="full-history"),
    pytest.param(grafted, 9, ["docs/dec/DEC-4.md", "docs/dec/DEC-5.md"], 2, id="info-grafts"),
])
def test_ac224_v1_check_answers_ranges_one_per_error_and_check_json_carries_none(world, history, spanning, unlocated,
                                                                                  exit_):
    """`/v1/check` with `units`, over the whole working tree: one range per error in `errors` order, `{"path", "line",
    "start", "end"}`, or null for an error located in no file of the tree (the absent file of the unbound `DEC-4`; with
    `info/grafts`, that file and the pending `DEC-5`'s, where `E-RESOLVE-SHALLOW` stands for the section citations
    judged as a whole; `.git/info/grafts` itself is a file the working tree reads, so line 1, column 0); where
    `/v1/citations` gives a citation or refused token at the error's location, its range; else zero-width; `tessr
    check --json` carries no ranges."""
    from support.mcp import engine_post
    repo = history(world, underlined_repo(world))
    for unit in ("utf-16", "utf-32"):
        status, body = engine_post(world, repo, "POST", "/v1/check", {"tree": "worktree", "units": unit}, door=False)
        assert status == 200, body
        answered = json.loads(body)
        errors, ranges = answered["errors"], answered["ranges"]
        assert len(ranges) == len(errors), answered
        tokens_: dict[str, dict[tuple[int, int], int]] = {}
        spans = 0
        for error, where in zip(errors, ranges):
            if not (repo / error["location"].split(":")[0]).is_file():
                assert where is None, (error, where)
                continue
            path, start = located_at(repo, error["location"], unit)
            if path not in tokens_:
                status, body = engine_post(world, repo, "POST", "/v1/citations", {"path": path, "units": unit},
                                           door=False)
                tokens_[path] = {(token["line"], token["start"]): token["end"] for token in json.loads(body)["ranges"]
                                 if not token.get("declaration") and not token.get("retired")}
            assert where == {"path": path, "line": start["line"] + 1, "start": start["character"],
                             "end": tokens_[path].get((start["line"] + 1, start["character"]), start["character"])}, \
                (error, where)
            spans += where["end"] > where["start"]
        assert spans == spanning, (errors, ranges)
        assert [error["location"] for error, where in zip(errors, ranges) if where is None] == unlocated, ranges
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert checked.code == exit_ and "ranges" not in checked.json() and "positions" not in checked.json(), checked.out


def test_ac224_a_replayed_session_publishes_the_same_bytes(world):
    repo = underlined_repo(world)
    transcripts = []
    for _ in range(2):
        session = Session(world, repo)
        session.open(CITES, UNDERLINED_TEXT)
        published_round(session, repo, PUBLISHED)
        session.close()
        transcripts.append([body for body in session.transcript if is_published(body)])
    assert transcripts[0] == transcripts[1] and len(transcripts[0]) == len(PUBLISHED), transcripts


def test_ac224_the_door_encodes_each_range_and_computes_nothing_else(tmp_path):
    """A canned `/v1/check` answer whose ranges no text of the clone could give: the door moves each line up by one,
    copies `start` and `end` as characters, publishes per path, and shows the error whose range is null."""
    def error(code: str, location: str) -> dict:
        return {"code": code, "location": location, "message": "m", "expected": "e", "found": "f", "next": "n"}

    errors = [error("E-CITE-UNKNOWN", "a.md:4:9"), error("E-LINK-TARGET", "a.md:5:3"),
              error("E-FORM-PORTABLE", "b.md"), error("E-RESOLVE-SHALLOW", ".git/info/grafts")]
    ranges = [{"path": "a.md", "line": 4, "start": 8, "end": 41}, {"path": "a.md", "line": 5, "start": 2, "end": 2},
              {"path": "b.md", "line": 1, "start": 0, "end": 0}, None]
    server, clone, client = door(tmp_path, {"errors": errors, "ranges": ranges})
    server.units = "utf-32"
    server._publish(clone, True)
    messages = [json.loads(chunk.split(b"\r\n\r\n", 1)[1]) for chunk in server.stdout.getvalue().split(
        b"Content-Length: ")[1:]]
    published = {uri_path(message["params"]["uri"]).name: [item["range"] for item in message["params"]["diagnostics"]]
                 for message in messages if message["method"] == "textDocument/publishDiagnostics"}
    assert published == {
        "a.md": [{"start": {"line": 3, "character": 8}, "end": {"line": 3, "character": 41}},
                 {"start": {"line": 4, "character": 2}, "end": {"line": 4, "character": 2}}],
        "b.md": [{"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}]}, messages
    shown = [message["params"]["message"] for message in messages if message["method"] == "window/showMessage"]
    assert shown == ["tessr: error[E-RESOLVE-SHALLOW]: .git/info/grafts: m; expected e, found f.\n  next: n"], shown
    assert client.requests == [("POST", "/v1/check", {"tree": "worktree", "changed": True, "index_file": None,
                                                      "overlay": {"open.md": "unsaved\n"}, "units": "utf-32"})]


# -- AC-83: every red token says why ---------------------------------------------------------------------------

PULLED_SPEC = "# SPEC-1 — Spec\n\n## 4 Four\n\n### 4.1 Retention\n\nKeep body.\n\n### 4.2 Eviction\n\nEvict body.\n"
MOVED_SPEC = ("# SPEC-1 — Spec\n\n## 4 Four\n\n### 4.1 Eviction\n\nEvict body.\n\n## 5 Five\n\n"
              "### 5.1 Retention\n\nKeep body.\n")
PULLED_PLAN = "docs/plan.md"
PULLED_PLAN_TEXT = "# Plan\n\nKeep: SPEC-1.4.1. Evict: SPEC-1.4.2.\nNever allocated: SPEC-99. Quoted: SPEC-98.\n"
PULLED_IGNORE = ('schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/plan.md"\naddress = "SPEC-98"\n'
               'reason = "A quoted number."\n')


def pulled_repo(world) -> Path:
    """A clone whose `docs/plan.md`, committed and unchanged, cites `SPEC-1.4.1` and `SPEC-1.4.2`, after a `git pull`
    brings a colleague's commit that moves section 4.1 to 5.1 and renumbers 4.2 to 4.1: `SPEC-1.4.1` is stale and
    names another node, so it opens; `SPEC-1.4.2` is stale and names no node. The plan also cites `SPEC-99`, never
    allocated, and `SPEC-98`, never allocated and ignored by the ignore list."""
    reader = unpulled_repo(world)
    world.git(reader, "pull", "-q", "--ff-only")
    assert world.git(reader, "status", "--porcelain") == "", "the reader's working tree is the pulled commit"
    return reader


def unpulled_repo(world) -> Path:
    """`pulled_repo`'s reader before its `git pull`: the colleague's commit is pushed, the reader's clone has not
    fetched it, and every Citation of its `docs/plan.md` but `SPEC-99` and the ignored `SPEC-98` opens."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": PULLED_SPEC, PULLED_PLAN: PULLED_PLAN_TEXT,
                                                    ".tessera/ignore.toml": PULLED_IGNORE})
    colleague = world.clone(remote, "colleague")
    adopted = world.tessr(colleague, "adopt", "docs/spec", "--json")
    assert adopted.code == 0, adopted.out
    reader = world.clone(remote, "reader")
    assert world.tessr(reader, "setup", "converge").code == 0
    write_lf(colleague / "docs/spec/SPEC-1.md", MOVED_SPEC)
    world.commit_all(colleague, "section 4.1 moves to 5.1")
    world.git(colleague, "push", "-q", "origin", "main")
    return reader


def test_ac83_every_red_token_says_why_in_an_unchanged_open_buffer(world):
    """`didOpen` of a file opened as committed after a pull, no file of the working tree changed: its diagnostics are
    the findings `check --tree worktree` locates there, the same code, range and message; a token is `refused` exactly
    where a diagnostic stands at a Citation that opens nothing, and that diagnostic's range is the token's, so it covers
    every character the token paints; hover answers no diagnostic: `null` at every character of a red token, the card
    alone on a Citation that opens and carries one (the editor's own hover shows the diagnostic); an ignored finding
    publishes nothing and paints nothing red; closing the buffer clears its diagnostics; a file neither open nor
    changed is never published. The language server never fetches (ADR-26.2.8), so `check` is run offline, as a
    run whose lazy fetch gave up: the same view."""
    repo = pulled_repo(world)
    with offline(world, repo):
        checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert checked.code == 1, checked.out
    expected = []
    for error in checked.json()["errors"]:
        path, line, column = error["location"].rsplit(":", 2)
        assert path == PULLED_PLAN, error
        address = re.match(r"SPEC-[0-9.]+[0-9]", PULLED_PLAN_TEXT.split("\n")[int(line) - 1][int(column) - 1:]).group(0)
        start = {"line": int(line) - 1, "character": int(column) - 1}
        expected.append({"code": error["code"], "message": rendered(error), "address": address,
                         "range": {"start": start, "end": {**start, "character": start["character"] + len(address)}}})
    assert [(item["code"], item["address"]) for item in expected] == [
        ("E-CITE-STALE", "SPEC-1.4.1"), ("E-CITE-STALE", "SPEC-1.4.2"), ("E-CITE-UNKNOWN", "SPEC-99")], expected
    assert [item["code"] for item in checked.json()["ignored"]] == ["E-CITE-UNKNOWN"], checked.out
    session = Session(world, repo)
    uri = session.open(PULLED_PLAN)
    published = session.diagnostics(uri)
    assert [{key: item[key] for key in ("code", "message", "range")} for item in published] == \
        [{key: item[key] for key in ("code", "message", "range")} for item in expected], published
    found = semantic(session, PULLED_PLAN)
    assert [(line, column, length) for line, column, length, modifiers in found if modifiers == REFUSED] == [
        (item["range"]["start"]["line"], item["range"]["start"]["character"], len(item["address"]))
        for item in expected if item["address"] != "SPEC-1.4.1"], f"red exactly where a diagnostic stands: {found}"
    assert (*written(2, "SPEC-1.4.1", PULLED_PLAN_TEXT), CITATION) in found, found
    assert not [token for token in found if token[:2] == written(3, "SPEC-98", PULLED_PLAN_TEXT)[:2]], \
        f"an ignored finding paints nothing red: {found}"
    for item in expected:
        start = item["range"]["start"]
        if item["address"] != "SPEC-1.4.1":
            assert token_range(found, start) == item["range"], f"the diagnostic's range is the red token's: {item}"
        for character in range(start["character"], item["range"]["end"]["character"]):
            hover = session.request("textDocument/hover", session.at(PULLED_PLAN, start["line"], character))
            if item["address"] == "SPEC-1.4.1":
                value = hover["contents"]["value"]
                assert value.startswith("**SPEC-1.4.1** · Eviction") and "error[" not in value, value
                assert hover["range"] == item["range"], hover
            else:
                assert hover is None, f"hover answers no diagnostic on a red token: {item['address']} {hover}"
    assert session.request("textDocument/hover", session.at(PULLED_PLAN, *written(3, "SPEC-98", PULLED_PLAN_TEXT)[:2])) is None
    session.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
    assert session.diagnostics(uri) == [], "closing the buffer clears its diagnostics"
    session.close()
    uris = {json.loads(body)["params"]["uri"] for body in session.transcript if is_published(body)}
    assert uris == {uri}, f"only the open buffer is published: {uris}"


WATCHING = {"didChangeWatchedFiles": {"dynamicRegistration": True}, "semanticTokens": {"refreshSupport": True}}
"""A client that offers the watcher's registration and token refresh, as VS Code does."""


def until(session: Session, awaited: str, done) -> list[dict]:
    """Every message the door writes until `done` holds of one, that one included."""
    seen = []
    while not seen or not done(seen[-1]):
        seen.append(session.next_message(awaited))
    return seen


def watched(session: Session, *paths: str) -> None:
    session.notify("workspace/didChangeWatchedFiles",
                   {"changes": [{"uri": (session.repo / path).as_uri(), "type": 2} for path in paths]})


def is_refresh(message: dict) -> bool:
    return message.get("method") == "workspace/semanticTokens/refresh"


def test_ac83_a_pull_with_the_file_open_turns_its_token_red_with_no_buffer_notification(world):
    """The registration after `initialized`, one watcher of `**/*`; a `git pull` that moves `SPEC-1.4.2` with
    `docs/plan.md` open, then the watched-files event the editor sends and no `textDocument/*` notification: the
    plan's diagnostics are published with the `E-CITE-STALE`, then `workspace/semanticTokens/refresh`, then the
    tokens mark the Citation `refused`."""
    repo = unpulled_repo(world)
    session = Session(world, repo, workspace=WATCHING)
    [registration] = until(session, "the watcher's registration", lambda message: "method" in message)
    assert registration["method"] == "client/registerCapability", registration
    assert registration["params"] == {"registrations": [{
        "id": "workspace/didChangeWatchedFiles", "method": "workspace/didChangeWatchedFiles",
        "registerOptions": {"watchers": [{"globPattern": "**/*", "kind": 7}]}}]}, registration
    session.send({"id": registration["id"], "result": None})
    uri = session.open(PULLED_PLAN)
    assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
    stale = written(2, "SPEC-1.4.2", PULLED_PLAN_TEXT)
    assert (*stale, CITATION) in semantic(session, PULLED_PLAN), "before the pull, SPEC-1.4.2 opens"
    world.git(repo, "pull", "-q", "--ff-only")
    watched(session, "docs/spec/SPEC-1.md")
    seen = until(session, "the refresh after the pull's judgement", is_refresh)
    published = [message["params"] for message in seen if message.get("method") == "textDocument/publishDiagnostics"]
    assert [entry["uri"] for entry in published] == [uri], seen
    assert [item["code"] for item in published[0]["diagnostics"]] == ["E-CITE-STALE", "E-CITE-STALE",
                                                                      "E-CITE-UNKNOWN"], published
    session.send({"id": seen[-1]["id"], "result": None})
    assert (*stale, REFUSED) in semantic(session, PULLED_PLAN), "after the refresh, SPEC-1.4.2 reads red"
    session.close()
    sent = [json.loads(body).get("method") for body in session.transcript]
    assert sent.count("client/registerCapability") == 1 and sent.count("workspace/semanticTokens/refresh") == 1, sent


def test_ac83_a_change_in_the_git_directory_judges_nothing_and_refreshes_nothing(world):
    """An event whose only path lies in the clone's git directory, then a buffer change in the same quiet period: the
    one judgement that follows is the buffer's, with no refresh, which only a working-tree change asks for."""
    repo = unpulled_repo(world)
    session = Session(world, repo, workspace=WATCHING)
    [registration] = until(session, "the watcher's registration", lambda message: "method" in message)
    session.send({"id": registration["id"], "result": None})
    uri = session.open(PULLED_PLAN)
    assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
    watched(session, ".git/tessera/engine.log")
    session.change(uri, PULLED_PLAN_TEXT, 2)
    assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
    assert session.request("textDocument/hover", session.at(PULLED_PLAN, 0, 0)) is None
    session.close()
    sent = [json.loads(body).get("method") for body in session.transcript]
    assert "workspace/semanticTokens/refresh" not in sent, f"a write in the git directory refreshed the tokens: {sent}"
    assert sent.count("textDocument/publishDiagnostics") == 2, sent


def test_ac83_a_client_without_dynamic_registration_is_not_watched_and_the_log_says_so(world):
    repo = unpulled_repo(world)
    session = Session(world, repo)
    uri = session.open(PULLED_PLAN)
    assert [item["code"] for item in session.diagnostics(uri)] == ["E-CITE-UNKNOWN"]
    session.close()
    sent = [json.loads(body).get("method") for body in session.transcript]
    assert "client/registerCapability" not in sent, sent
    [client] = [line for line in (repo / ".git/tessera/lsp.log").read_text("utf-8").splitlines() if ": client " in line]
    assert client.endswith(", working tree not watched"), client


# -- AC-84 --------------------------------------------------------------------------------------------------

SPEC_TWO = """# Spec 2 — Forms

Intro.

## 4 Forms

### 4.1 Naming

Names are chosen.

- D4. Ledger is per registry.

### 4.2 Document form

Body.
"""
PLAN = "See SPEC-2.4.1 for naming.\nThe slot SPEC-2.4.1.D4 holds; SPEC-2.4.2 does not move.\nThe entry SPEC-2.\n"
DEC_ONE = "# DEC-1 — A decision\n\n## Context\n\nSome context.\n"


def rename_repo(world) -> Path:
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": "# Spec 1 — First\n\n## 1 One\n\nBody.\n",
                                   "docs/spec/SPEC-2.md": SPEC_TWO, "docs/dec/DEC-1.md": DEC_ONE,
                                   "docs/plan.md": PLAN + "Context is DEC-1.context.\n"},
                           registries=FORMS_REGISTRIES, adopt=("docs/spec", "docs/dec"))
    assert world.tessr(repo, "check").code == 0
    return repo


def apply(repo: Path, edit: dict) -> None:
    for uri, edits in edit["changes"].items():
        path = uri_path(uri)
        lines = path.read_text("utf-8").split("\n")
        for item in sorted(edits, key=lambda e: (e["range"]["start"]["line"], e["range"]["start"]["character"]),
                           reverse=True):
            start, end = item["range"]["start"], item["range"]["end"]
            assert start["line"] == end["line"], item
            line = lines[start["line"]]
            lines[start["line"]] = line[:start["character"]] + item["newText"] + line[end["character"]:]
        write_lf(path, "\n".join(lines))


def snapshot(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def test_ac84_rename_a_declared_label(world):
    repo = rename_repo(world)
    session = Session(world, repo)
    prepared = session.request("textDocument/prepareRename", session.at("docs/plan.md", 0, 6))
    assert prepared == {"range": {"start": {"line": 0, "character": 11}, "end": {"line": 0, "character": 14}},
                        "placeholder": "4.1"}, prepared
    from_heading = session.request("textDocument/prepareRename", session.at("docs/spec/SPEC-2.md", 6, 1))
    assert from_heading == {"range": {"start": {"line": 6, "character": 4}, "end": {"line": 6, "character": 7}},
                            "placeholder": "4.1"}, from_heading
    before = snapshot(repo)
    edit = session.request("textDocument/rename", {**session.at("docs/plan.md", 0, 6), "newName": "5.1"})
    plan, spec = (repo / "docs/plan.md").as_uri(), (repo / "docs/spec/SPEC-2.md").as_uri()

    def one(line: int, start: int, end: int, new: str) -> dict:
        return {"range": {"start": {"line": line, "character": start}, "end": {"line": line, "character": end}},
                "newText": new}

    assert edit == {"changes": {plan: [one(0, 4, 14, "SPEC-2.5.1"), one(1, 9, 22, "SPEC-2.5.1.D4")],
                                spec: [one(6, 4, 7, "5.1")]}}, edit
    assert snapshot(repo) == before, "the server wrote to the working tree"
    session.close()
    apply(repo, edit)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, checked.err
    assert "SPEC-2.5.1.D4 holds; SPEC-2.4.2 does not move." in (repo / "docs/plan.md").read_text("utf-8")


@pytest.mark.parametrize(("where", "new_name", "found"), [
    (("docs/plan.md", 2, 12), None, "the entry id SPEC-2"),
    (("docs/plan.md", 3, 18), None, "the segment context"),
    (("docs/plan.md", 0, 6), "4.2", "4.2"),
    (("docs/plan.md", 0, 6), "x1", "x1"),
])
def test_ac84_refusals(world, where, new_name, found):
    repo = rename_repo(world)
    session = Session(world, repo)
    method = "textDocument/prepareRename" if new_name is None else "textDocument/rename"
    params = {**session.at(*where), **({} if new_name is None else {"newName": new_name})}
    response = session.call(method, params)
    assert "error" in response, response
    assert response["error"]["data"]["code"] == "E-LSP-RENAME", response["error"]
    assert f"found {found}." in response["error"]["message"], response["error"]["message"]
    assert response["error"]["message"].startswith("tessr: error[E-LSP-RENAME]: "), response["error"]["message"]
    session.close()


# -- AC-85 --------------------------------------------------------------------------------------------------

def test_ac85_completion(world):
    repo = brief_repo(world)
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded").code == 0
    session = Session(world, repo)
    uri = session.open("README.md", text("README.md") + "See DEC- and DEC-2.\n")
    numbers = session.request("textDocument/completion", session.at("README.md", 3, 8))
    assert numbers["isIncomplete"] is False, numbers
    assert [(item["label"], item["detail"], item.get("tags")) for item in numbers["items"]] == [
        ("DEC-1", "Tessera · DEC-1 · One engine per clone (retired)", [1]),
        ("DEC-2", "Tessera · DEC-2 · Ledger per registry", None)], numbers
    assert numbers["items"][1]["textEdit"] == {"range": {"start": {"line": 3, "character": 8},
                                                         "end": {"line": 3, "character": 8}}, "newText": "2"}
    segments = session.request("textDocument/completion", session.at("README.md", 3, 19))
    assert [(item["label"], item["textEdit"]["newText"]) for item in segments["items"]] == [
        ("DEC-2.context", "context"), ("DEC-2.d4", "d4")], segments
    assert uri
    session.close()


def test_ac85_at_most_200_items(world):
    rows = "".join(f"| Term{number} | Meaning {number}. |\n" for number in range(1, 251))
    repo = local_repo_with(world, {}, registries=keyed_registries())
    (repo / "docs").mkdir(exist_ok=True)
    write_lf(repo / "docs/lexicon.md", "# Lexicon\n\n| Term | Meaning |\n|---|---|\n" + rows)
    write_lf(repo / "README.md", "See LEX-\n")
    world.commit_all(repo, "a lexicon of 250 terms")
    assert world.tessr(repo, "adopt", "docs/lexicon.md").code == 0
    session = Session(world, repo)
    found = session.request("textDocument/completion", session.at("README.md", 0, 8))
    assert found["isIncomplete"] is True and len(found["items"]) == 200, (found["isIncomplete"], len(found["items"]))
    assert [item["label"] for item in found["items"][:3]] == ["LEX-1", "LEX-2", "LEX-3"], found["items"][:3]
    assert found["items"][-1]["label"] == "LEX-200" and found["items"][0]["detail"] == "Tessera · LEX-1 · Term1"
    session.close()


# -- AC-86 --------------------------------------------------------------------------------------------------

def test_ac86_diagnostics_are_check(world):
    repo = by_name_alone(world, brief_repo(world))
    readme = (repo / "README.md").read_text("utf-8")
    session = Session(world, repo)
    dangling = readme + "Unsaved: DEC-99 is cited.\n"
    uri = session.open("README.md", dangling)
    published = session.diagnostics(uri)
    assert len(published) == 1, published
    assert all(item["severity"] == 1 for item in published), published
    write_lf(repo / "README.md", dangling)
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert checked.code == 1, checked.out
    [error] = checked.json()["errors"]
    path, line, column = error["location"].rsplit(":", 2)
    assert path == "README.md" and published[0]["code"] == error["code"] == "E-CITE-UNKNOWN", (error, published)
    spot = {"line": int(line) - 1, "character": int(column) - 1}
    assert published[0]["range"] == token_range(semantic(session, "README.md"), spot) == {
        "start": spot, "end": {**spot, "character": spot["character"] + len("DEC-99")}}, \
        "the range starts at the error's location and covers the citation (AC-224)"
    assert published[0]["message"].startswith(f"tessr: error[E-CITE-UNKNOWN]: {error['location']}: "), published
    assert "\n  next: " in published[0]["message"], published
    write_lf(repo / "README.md", readme)
    session.change(uri, readme, 2)
    assert session.diagnostics(uri) == []
    session.close()
    severities = {item["severity"] for body in session.transcript if is_published(body)
                  for item in json.loads(body)["params"]["diagnostics"]}
    assert severities == {1}, severities


def test_ac86_an_unsaved_anchor_rename_publishes_the_citing_file_and_undoing_it_clears_that_file(world):
    """`docs/lexicon.md` cites `DEC-2.d4`; a buffer of `docs/dec/DEC-2.md` that renames the heading `D4`, never saved and
    the citing file never opened, publishes the citing file's diagnostic at the Citation, the error `check --tree
    worktree` gives once the buffer is saved; the buffer changed back publishes that file with no diagnostic."""
    repo = by_name_alone(world, brief_repo(world))
    cited, citing = "docs/dec/DEC-2.md", "docs/lexicon.md"
    renamed = text(cited).replace("## D4\n", "## D5\n")
    assert renamed != text(cited)
    write_lf(repo / cited, renamed)
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    write_lf(repo / cited, text(cited))
    assert checked.code == 1, checked.out
    [error] = checked.json()["errors"]
    assert error["location"] == f"{citing}:11:86", error
    session = Session(world, repo)
    uri = session.open(cited, renamed)
    [published] = session.diagnostics((repo / citing).as_uri())
    assert (published["code"], published["range"]) == (error["code"], {
        "start": {"line": 10, "character": 85}, "end": {"line": 10, "character": 85 + len("DEC-2.d4")}}), published
    assert (repo / cited).read_text("utf-8") == text(cited), "the rename is never saved"
    session.change(uri, text(cited), 2)
    assert session.diagnostics((repo / citing).as_uri()) == []
    session.close()


# -- AC-87 --------------------------------------------------------------------------------------------------

PLUGIN_FILES = [".claude/plugins/tessera/.claude-plugin/plugin.json",
                ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md", ".claude/plugins/tessera/hooks/hooks.json"]
MARKETPLACE = ".claude/plugins/.claude-plugin/marketplace.json"


def project_name(repo: Path) -> str:
    import tomllib
    return tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["project"]["name"]


VALIDATED = FIXTURES / "validated-claude-code-version.json"


@cache
def installed_claude() -> tuple[str, str, str]:
    """The installed `claude`, its version and the recorded one. A pass at another version is green and warns once,
    with the line that records it; a red names both versions."""
    claude = shutil.which("claude")
    if claude is None:
        absent("claude", "Claude Code is not installed: the plugin validation and install commands it ships cannot run")
    installed = subprocess.run([claude, "--version"], capture_output=True, encoding="utf-8", timeout=120).stdout.split()[0]
    recorded = json.loads(VALIDATED.read_text("utf-8"))["claude_code"]
    if installed != recorded:
        warnings.warn(ClaudeCodeDrift(
            f"AC-87 ran at Claude Code {installed}, {VALIDATED.name} records {recorded}; once green, record it in one "
            f"commit: printf '{{\"claude_code\": \"{installed}\"}}\\n' > tests/fixtures/{VALIDATED.name}, and in "
            f".github/workflows/tests.yml set CLAUDE_CODE_VERSION to {installed} and CLAUDE_CODE_SHA256 to that "
            f"release's linux-x64 binary's checksum, the release manifest's (the tests workflow runs the recorded one)"))
    return claude, installed, recorded


def at_versions(installed: str, recorded: str) -> str:
    return f"[Claude Code {installed} installed, {recorded} recorded in tests/fixtures/{VALIDATED.name}] "


def test_ac87_agent_plugin(world):
    first, second = remote_pair(world)
    for repo in (first, second):
        result = world.tessr(repo, "setup", "agents", "--json")
        assert result.code == 0, result.err
        assert {item["path"]: item["changed"] for item in result.json()["files"]
                if item["path"] in PLUGIN_FILES + [MARKETPLACE]} == dict.fromkeys(PLUGIN_FILES + [MARKETPLACE], True), \
            result.out
    for rel in PLUGIN_FILES + [MARKETPLACE]:
        assert (first / rel).read_bytes() == (second / rel).read_bytes(), f"{rel} differs between two clones"
    again = world.tessr(first, "setup", "agents", "--json")
    assert all(not item["changed"] for item in again.json()["files"]), again.out
    manifest = json.loads((first / PLUGIN_FILES[0]).read_text("utf-8"))
    assert manifest["lspServers"] == {"tessera": {"command": "tessr", "args": ["system", "lsp"],
                                                  "extensionToLanguage": {".md": "markdown"}}}, manifest
    claude, installed, recorded = installed_claude()
    where = at_versions(installed, recorded)
    for target, cwd in ((str(first / ".claude/plugins/tessera"), None), ("./.claude/plugins", first)):
        validated = subprocess.run([claude, "plugin", "validate", "--strict", target], cwd=cwd,
                                   capture_output=True, encoding="utf-8", timeout=120)
        assert validated.returncode == 0 and "Validation passed" in validated.stdout, (
            f"{where}claude plugin validate --strict {target}: exit {validated.returncode}\n"
            f"{validated.stdout}{validated.stderr}")


def test_ac87_the_marketplace_installs_the_plugin(world, tmp_path):
    """UG-6.2, how a user loads the plugin: in a scratch home directory (never the user's own), the two install
    commands `init --agents` prints exit 0 and `claude plugin list` shows the plugin enabled, read from the
    repository's own plugin directory."""
    repo, _ = remote_pair(world)
    result = world.tessr(repo, "setup", "agents", "--json")
    assert result.code == 0, result.err
    claude, installed, recorded = installed_claude()
    where = at_versions(installed, recorded)
    home = tmp_path / "claude-home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}
    name = project_name(repo)
    for line in result.json()["load"]["install"]:
        argv = line.split()
        assert argv[0] == "claude", line
        ran = subprocess.run([claude, *argv[1:]], cwd=repo, capture_output=True, encoding="utf-8", timeout=120, env=env)
        assert ran.returncode == 0, f"{where}{line}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    listed = subprocess.run([claude, "plugin", "list"], cwd=repo, capture_output=True, encoding="utf-8", timeout=120,
                            env=env)
    assert listed.returncode == 0, f"{where}claude plugin list: exit {listed.returncode}\n{listed.stdout}{listed.stderr}"
    entry = listed.stdout.split(f"tessera@tessera-{name}", 1)
    assert len(entry) == 2, f"{where}tessera@tessera-{name} is not listed:\n{listed.stdout}"
    assert "enabled" in entry[1] and str(repo / ".claude/plugins/tessera") in entry[1], f"{where}{listed.stdout}"


# -- AC-112 -------------------------------------------------------------------------------------------------

MCP_TABLE = '\n[mcp]\nclients = ["claude-code"]\n'
RED_BUTTON = ("- `tessr retire`, `tessr ledger reset` and `tessr ledger purge` end or rewrite what others rely on: run them "
              "only when the human asks, `ledger reset` and `ledger purge` only with `--plan`, and show the plan to the "
              "human, who decides.\n")


def test_ac112_agents_declare_the_mcp_door(world):
    first, second = remote_pair(world)
    outputs = {}
    for repo in (first, second):
        before = (repo / ".tessera/registries.toml").read_bytes()
        result = world.tessr(repo, "setup", "agents", "--json")
        assert result.code == 0, result.err
        assert result.json()["mcp"] == "written", result.out
        assert (repo / ".tessera/registries.toml").read_bytes() == before + MCP_TABLE.encode("utf-8"), \
            (repo / ".tessera/registries.toml").read_text("utf-8")
        outputs[repo] = result.json()
    manifest = json.loads((first / PLUGIN_FILES[0]).read_text("utf-8"))
    assert manifest["mcpServers"] == {"tessera": {"command": "tessr", "args": ["system", "mcp", "--client", "claude-code"]}}, \
        manifest
    blocks = [(repo / "AGENTS.md").read_text("utf-8") for repo in (first, second)]
    assert blocks[0] == blocks[1] and blocks[0].count(RED_BUTTON) == 1, blocks[0]
    for rel in PLUGIN_FILES + [MARKETPLACE, ".tessera/registries.toml"]:
        assert (first / rel).read_bytes() == (second / rel).read_bytes(), f"{rel} differs between two clones"
    name = project_name(first)
    assert json.loads((first / MARKETPLACE).read_text("utf-8")) == {
        "name": f"tessera-{name}", "owner": {"name": name},
        "description": f"Tessera's registries for {name}: check diagnostics, lookup and the MCP door",
        "plugins": [{"name": "tessera", "source": "./tessera"}]}
    assert (first / MARKETPLACE).read_text("utf-8") == json.dumps(
        json.loads((first / MARKETPLACE).read_text("utf-8")), sort_keys=True, separators=(",", ":")) + "\n"
    load = {"session": "claude --plugin-dir .claude/plugins/tessera",
            "install": ["claude plugin marketplace add ./.claude/plugins", f"claude plugin install tessera@tessera-{name}"]}
    assert outputs[first]["load"] == load, outputs[first]
    world.git(first, "checkout", "-q", "--", ".tessera/registries.toml")
    commit = ("git add AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md "
              ".claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md "
              ".claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json "
              '.tessera/registries.toml && git commit -m "Set up Tessera for agents" && git push origin main')
    # Every file the first run wrote is still uncommitted, so the `next:` names them all, whichever run wrote them.
    text = world.tessr(first, "setup", "agents")
    assert text.code == 0 and text.out.endswith(
        "load the Claude Code plugin for one session:\n"
        "  claude --plugin-dir .claude/plugins/tessera\n"
        "or install it, to keep it:\n"
        "  claude plugin marketplace add ./.claude/plugins\n"
        f"  claude plugin install tessera@tessera-{name}\n"
        "[mcp] admits claude-code once this commit lands on main\n"
        'an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on main makes '
        "every branch draft\n"
        f"next: {commit}\n"), text.out
    snapshot = {path: path.read_bytes() for path in sorted(first.rglob("*"))
                if path.is_file() and ".git" not in path.relative_to(first).parts}
    again = world.tessr(first, "setup", "agents", "--json")
    assert all(not item["changed"] for item in again.json()["files"]), again.out
    assert (again.json()["mcp"], again.json()["next"]) == ("declared", commit), again.out
    assert {path: path.read_bytes() for path in snapshot} == snapshot, "a second run changed a byte"


def test_ac112_the_door_the_plugin_starts_is_admitted_by_the_table_it_writes(world):
    from support.mcp import Mcp
    first, _ = remote_pair(world)
    result = world.tessr(first, "setup", "agents", "--json")
    assert result.code == 0, result.err
    landing = run_bounded(["sh", "-c", result.json()["next"]], cwd=first, env=world.env, capture_output=True,
                          encoding="utf-8")
    assert landing.returncode == 0, f"{result.json()['next']}: exit {landing.returncode}\n{landing.stdout}{landing.stderr}"
    declared = json.loads((first / PLUGIN_FILES[0]).read_text("utf-8"))["mcpServers"]["tessera"]
    assert declared["command"] == "tessr" and declared["args"][:3] == ["system", "mcp", "--client"], declared
    session = Mcp(world, first, client=declared["args"][3], info="any host name")
    assert "result" in session.initialized, session.initialized
    assert session.close() == 0


def test_ac220_a_label_or_anchor_prepare_rename_refuses_has_no_definition_span(world):
    """Two anchors `{#x}` in one entry are refused (`E-FORM-ANCHOR`): `prepareRename` refuses on every anchored line,
    so no anchor has a span (AC-220: the range prepareRename answers), while hover and definition answer `null` there,
    as on any line off a citation (RUL-130); the root still resolves and keeps its id's span, and the citation keeps
    its token."""
    repo = definitions_repo(world)
    session = Session(world, repo)
    saved = (repo / FOLLOWED).read_text("utf-8")
    session.open(FOLLOWED, saved + "\n## One {#x}\n\n## Two {#x}\n")
    for line in (12, 14, 17, 19):
        refused = session.call("textDocument/prepareRename", session.at(FOLLOWED, line, 0))
        assert refused["error"]["data"]["code"] == "E-FORM-ANCHOR", refused
        assert not opens(session, FOLLOWED, line, 0), f"{FOLLOWED}:{line + 1}"
    assert semantic(session, FOLLOWED) == [(0, 2, 5, DEFINITION), (8, 7, 5, CITATION)]
    session.close()


def unconverged(world):
    remote = world.seeded_remote(text(".tessera/registries.toml"), {rel: text(rel) for rel in REPO_FILES})
    return world.clone(remote, "unconverged")


@pytest.mark.parametrize("clone", [brief_repo, unconverged], ids=["converged", "no-ledgers-yet"])
def test_ac83_hover_definition_and_references_on_a_citation_that_does_not_resolve_answer_null(world, clone):
    repo = clone(world)
    write_lf(repo / "README.md", text("README.md") + "Never granted: DEC-99.\n")
    session = Session(world, repo)
    at = session.at("README.md", 3, len("Never granted: ") + 1)
    answers = [session.call(method, params) for method, params in (
        ("textDocument/hover", at), ("textDocument/definition", at),
        ("textDocument/references", {**at, "context": {"includeDeclaration": False}}),
        ("textDocument/references", {**at, "context": {"includeDeclaration": True}}))]
    session.close()
    assert all("error" not in answer for answer in answers), answers
    assert [answer["result"] for answer in answers] == [None] * 4, [answer["result"] for answer in answers]
