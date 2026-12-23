"""A URL that a declared template matches is a link edge to the Entry it names, in every reader (AC-draft-4ba790-2): the
brief, the citers and cites answers, both doors, `tessr find --follow` and the graph answer."""

from __future__ import annotations

import json
import re

import pytest

from support.lsp import Session, uri_path
from support.mcp import Mcp, engine_post
from support.urls import (BLOB, EDGES, HOST, NOTE_URLS, PATH_URLS, PLAIN, SITE, WIRE, declared_repo, declaring, edited,
                          errors, landed)
from support.world import local_repo_with

DECLARED = declaring(PLAIN, PATH_URLS, notes=NOTE_URLS)
CITED_BY = """\
== cited by (9) ==
NOTE-1
  NOTE-2 "Retry" · docs/notes/0002-retry.md:3 · link
  NOTE-4 "Defined" · docs/notes/0004-defined.md:5 · link
  NOTE-5 "Bare" · docs/notes/0005-bare.md:3 · link
  NOTE-6 "Page" · docs/notes/0006-page.md:3 · link
  NOTE-7 "Named" · docs/notes/0007-named.md:3
  NOTE-10 "Lines" · docs/notes/0010-lines.md:3 · link
  NOTE-11 "Prose" · docs/notes/0011-prose.md:3 · link
  src/wire.py:1 · not in a numbered document · link
NOTE-1.scope
  NOTE-3 "Scoped" · docs/notes/0003-scoped.md:3 · link
"""
PLACES = [("docs/notes/0002-retry.md", 3, "link"), ("docs/notes/0003-scoped.md", 3, "link"),
          ("docs/notes/0004-defined.md", 5, "link"), ("docs/notes/0005-bare.md", 3, "link"),
          ("docs/notes/0006-page.md", 3, "link"), ("docs/notes/0007-named.md", 3, "address"),
          ("docs/notes/0010-lines.md", 3, "link"), ("docs/notes/0011-prose.md", 3, "link"), ("src/wire.py", 1, "link")]


def block(text: str, heading: str) -> str:
    assert heading in text, text
    return text[text.index(heading):].split("\n\n", 1)[0].rstrip("\n") + "\n"


def cited_by(world, repo, address: str = "NOTE-1") -> str:
    result = world.tessr(repo, "brief", address)
    assert result.code == 0, result.err
    return block(result.out, "== cited by")


def citers(world, repo, address: str = "NOTE-1") -> list[tuple[str, int, str]]:
    result = world.tessr(repo, "brief", address, "--json")
    assert result.code == 0, result.err
    return sorted((item["path"], item["line"], item["kind"]) for group in result.json()["cited_by"]
                  for item in group["citers"])


def test_brief_lists_each_url_as_a_link_edge_and_check_passes(world):
    # refs: AC-draft-4ba790-2
    repo = declared_repo(world, EDGES, DECLARED)
    checked = world.tessr(repo, "check")
    assert (checked.code, checked.err) == (0, ""), checked.err
    assert cited_by(world, repo) == CITED_BY
    assert cited_by(world, repo, "PLAN-7") == ("== cited by (1) ==\nPLAN-7\n"
                                               '  NOTE-9 "Folder" · docs/notes/0009-folder.md:3 · link\n')
    second = world.tessr(repo, "brief", "NOTE-2", "--json").json()
    assert [item["address"] for item in second["cites"]] == ["NOTE-1"], second["cites"]


def test_every_other_reader_lists_the_same_places(world):
    # refs: AC-draft-4ba790-2
    repo = declared_repo(world, EDGES, DECLARED)
    status, data = engine_post(world, repo, "POST", "/v1/citers", {"address": "NOTE-1", "units": "utf-32"}, door=False)
    assert status == 200, data
    assert [(item["path"], item["range"]["line"], item["kind"]) for item in json.loads(data)["citers"]] == PLACES, data
    door = Mcp(world, repo)
    try:
        listed = door.data("citers", {"address": "NOTE-1"})["citers"]
    finally:
        door.close()
    assert [(item["path"], item["range"]["line"], item["kind"]) for item in listed] == PLACES, listed
    session = Session(world, repo)
    try:
        references = session.request("textDocument/references", {**session.at(WIRE, 0, 3),
                                                                 "context": {"includeDeclaration": False}})
    finally:
        session.close()
    assert [(uri_path(ref["uri"]).relative_to(repo).as_posix(), ref["range"]["start"]["line"] + 1)
            for ref in references] == [(path, line) for path, line, _ in PLACES], references
    found = world.tessr(repo, "find", "notes", "--n", "2", "--follow", "cites", "--json")
    assert found.code == 0 and "cites NOTE-1" in found.out, f"--follow reaches NOTE-1 by the URL: {found.out}{found.err}"


def test_the_graph_answer_lists_the_edges_of_the_entries_with_their_urls(world):
    # refs: AC-draft-4ba790-2
    repo = declared_repo(world, EDGES, DECLARED)
    graph = world.tessr(repo, "system", "graph", "--json")
    assert graph.code == 0, graph.err
    items = [item for item in graph.json()["citations"] if item["kind"] == "link"]
    # The link inside NOTE-1 and the one whose text cites NOTE-1 are left out of the comparison: the record gives them
    # two readings here (studies/adoption/designs/address-citation-tests.md).
    edges = {(item["root"], item["to"], written_url(repo, item)) for item in items
             if item["root"] not in ("NOTE-1", "NOTE-7")}
    assert edges == {
        ("NOTE-2", "NOTE-1", BLOB + WIRE), ("NOTE-3", "NOTE-1.scope", f"{BLOB}{WIRE}#scope"),
        ("NOTE-4", "NOTE-1", f"http://GIT.example/acme/docs/blob/master/{WIRE}"),
        ("NOTE-5", "NOTE-1", f"{HOST}/pull/1/files"), ("NOTE-6", "NOTE-1", f"{SITE}0001-an-old-title.html"),
        ("NOTE-9", "PLAN-7", f"{HOST}/tree/main/plans/7-cache/"), ("NOTE-10", "NOTE-1", f"{BLOB}{WIRE}?plain=1#L3"),
        ("NOTE-11", "NOTE-1", BLOB + WIRE)}, items


def written_url(repo, item: dict) -> str:
    """The URL of an item's `destination`: itself, or the bytes of its file that the range it holds today names."""
    held = item["destination"]
    if isinstance(held, str):
        return held
    path = next(path for path, text in EDGES.items() if text.startswith(f"# {item['root']} "))
    return (repo / path).read_bytes()[held[0]:held[1]].decode("utf-8")


def test_a_directive_takes_a_bare_url_out_and_is_not_unused(world):
    # refs: AC-draft-4ba790-2
    repo = declared_repo(world, EDGES, DECLARED)
    path = "docs/notes/0005-bare.md"
    edited(repo, path, EDGES[path].rstrip("\n") + f" <!-- {IGNORE} an example -->\n")
    result = world.tessr(repo, "check", "--json")
    assert (result.code, errors(result)) == (0, []), result.out
    assert (path, 3, "link") not in citers(world, repo) and len(citers(world, repo)) == len(PLACES) - 1


def test_templates_that_land_are_read_by_a_clone_that_kept_its_index(world):
    # refs: AC-draft-4ba790-2
    repo = local_repo_with(world, EDGES, PLAIN, name="kept", adopt=("docs/notes", "plans"))
    assert citers(world, repo) == [("docs/notes/0007-named.md", 3, "address")]
    landed(world, repo, DECLARED)
    assert cited_by(world, repo) == CITED_BY


IGNORE = "tessr" + ":ignore"
"""The directive, spelled apart: this repository reads its tests' text, and would find it unused here."""
LAST = "docs/notes/0002-retry.md"


@pytest.mark.parametrize("written, edge", [
    (f"{HOST}/pull/1.", True), (f"{HOST}/pull/1, and", True), (f"({HOST}/pull/1)", True),
    (f"<{HOST}/pull/0001>", True), (f'<a href="{HOST}/pull/1">x</a>', True), (f"{HOST}/pull/1?w=1", True),
    (f"{HOST}/pull/1#issuecomment-2", True), (f"{BLOB}{WIRE}).", True), (f"[x]({HOST}/pull/2)", False),
    (f"{BLOB}docs/./notes//0001-wire.md", True), (f"{BLOB}docs/notes/0001%2Dwire.md", True),
    (f"{HOST}/pull/12", False), (f"{HOST}/pull/1x", False), (f"{HOST}/pull/1-b", False),
    (f"{HOST}/PULL/1", False), ("https://git.example.evil/acme/docs/pull/1", False),
    (f"{SITE}1-a/b.html", False), (f"{SITE}1-.html", False), (f"<div>\n{HOST}/pull/1\n</div>", False),
    (f"[{HOST}/pull/1](https://other.example/)", False), (f"`{HOST}/pull/1`", False)])
def test_where_a_url_ends_and_what_it_carries(world, written, edge):
    """The sentences of ADR-draft-4ba790-1, 2.1 and 2.2, at their edges: a URL's last characters, a whole run of digits, a
    host compared whole, a title that is one segment, code, a raw HTML block, a URL inside a link's text."""
    # refs: AC-draft-4ba790-2
    files = {WIRE: "# NOTE-1 — Wire\n", LAST: f"# NOTE-2 — Retry\n\n{written}\n"}
    repo = declared_repo(world, files, declaring(PLAIN, PATH_URLS, notes=NOTE_URLS), adopt=("docs/notes",))
    assert ([(path, kind) for path, _, kind in citers(world, repo)] == [(LAST, "link")]) is edge, \
        f"{written!r}: {citers(world, repo)}"


def test_a_url_in_front_matter_is_read(world):
    # refs: AC-draft-4ba790-2
    files = {WIRE: "# NOTE-1 — Wire\n", LAST: f"---\ndiscussion: {HOST}/pull/1\n---\n# NOTE-2 — Retry\n"}
    repo = declared_repo(world, files, DECLARED, adopt=("docs/notes",))
    assert citers(world, repo) == [(LAST, 2, "link")]


def test_a_url_makes_no_citation_and_a_number_with_no_document_no_finding(world):
    """The 971 numbers with no document (design, section 4): neither a finding, nor an edge, nor a line of the brief."""
    # refs: AC-draft-4ba790-4
    files = {WIRE: "# NOTE-1 — Wire\n", LAST: f"# NOTE-2 — Retry\n\n[x]({HOST}/pull/99) and {HOST}/pull/98\n"}
    repo = declared_repo(world, files, DECLARED, adopt=("docs/notes",))
    result = world.tessr(repo, "check", "--json")
    assert (result.code, errors(result)) == (0, []), result.out
    assert world.tessr(repo, "brief", "NOTE-2", "--json").json()["cites"] == []
    assert not re.search(r"pull/9[89]", cited_by(world, repo)), cited_by(world, repo)
