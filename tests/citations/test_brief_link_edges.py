"""AC-517: a link that lands on another Entry's document is an edge of the kind `link` (ADR-7.2, RUL-200), listed by
`brief`'s cites and cited by, `/v1/citers`, `/v1/cites`, the MCP door's `citers` and the language server's references,
judged or not, and listed by the graph answer with whether C5 judges it (ADR-30.2.1); it is no Citation: `check` gives
it C5's two findings and no other, and no Cite-from verdict."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from support.lsp import Session, uri_path
from support.mcp import CLIENT, Mcp, engine_post
from support.world import local_repo_with

REGISTRIES = f"""\
schema = 14

[project]
name = "edges"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[mcp]
clients = ["{CLIENT}"]
"""
UNJUDGED = REGISTRIES.replace('counter_start = 1\n', 'counter_start = 1\ncheck_links = false\n')
"""The fixture with the links of `notes` left unjudged (`check_links = false`, UGD-7.1)."""
NOTES = {
    "docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## Scope\n\nSee [below](#limits).\n\n## Limits\n\nNone.\n",
    "docs/notes/NOTE-2.md": ("# NOTE-2 — Second\n\nRead [the first note](NOTE-1.md).\n\n## Background\n\n"
                             "And [its limits](NOTE-1.md#limits).\n"),
    "docs/notes/NOTE-3.md": "# NOTE-3 — Third\n\n[NOTE-1](NOTE-1.md)\n",
    "docs/notes/NOTE-4.md": "# NOTE-4 — Fourth\n\n[this][one], then [this][one] again.\n\n[one]: NOTE-1.md\n",
    "docs/notes/NOTE-5.md": ("# NOTE-5 — Fifth\n\n[gone](NOTE-1.md#nowhere) and [other](NOTE-9.md).\n\n"
                             "[the site](https://example.com/NOTE-1.md)\n"),
    "README.md": "# Readme\n\n[a note](docs/notes/NOTE-1.md)\n",
}
CITED_BY = [
    ("NOTE-1", "README.md", 3, None, "link"),
    ("NOTE-1", "docs/notes/NOTE-2.md", 3, "NOTE-2", "link"),
    ("NOTE-1", "docs/notes/NOTE-3.md", 3, "NOTE-3", "address"),
    ("NOTE-1", "docs/notes/NOTE-4.md", 5, "NOTE-4", "link"),
    ("NOTE-1.limits", "docs/notes/NOTE-2.md", 7, "NOTE-2.background", "link"),
]
"""NOTE-1's cited by, (cited, path, line, citer, kind): the two links of NOTE-2, the reference definition of NOTE-4
once, README.md's link, and NOTE-3 once, by the Citation its link's text writes."""
CITED_BY_TEXT = """\
== cited by (5) ==
NOTE-1
  README.md:3 · not in a numbered document · link
  NOTE-2 "Second" · docs/notes/NOTE-2.md:3 · link
  NOTE-3 "Third" · docs/notes/NOTE-3.md:3
  NOTE-4 "Fourth" · docs/notes/NOTE-4.md:5 · link
NOTE-1.limits
  NOTE-2.background "Background" · docs/notes/NOTE-2.md:7 · link
"""


def repo_with(world, registries: str = REGISTRIES, files: dict[str, str] | None = None, name: str = "edges") -> Path:
    return local_repo_with(world, {**NOTES, **(files or {})}, registries, name=name, adopt=("docs/notes",))


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    return result


def brief_json(world, repo: Path, address: str) -> dict[str, Any]:
    return ok(world.tessr(repo, "brief", address, "--json"), f"brief {address}").json()


def cited_by(payload: dict[str, Any]) -> list[tuple]:
    return [(group["address"], item["path"], item["line"], item["address"], item["kind"])
            for group in payload["cited_by"] for item in group["citers"]]


def block(text: str, heading: str) -> str:
    """The block of a brief's text that opens with `heading`, to the next empty line."""
    start = text.index(heading)
    end = text.find("\n\n", start)
    return text[start:end + 1 if end != -1 else len(text)]


def same_bytes(world, repo: Path, *argv: str) -> str:
    first, second = world.tessr(repo, *argv), world.tessr(repo, *argv)
    assert (first.code, first.out, first.err) == (second.code, second.out, second.err), \
        f"{' '.join(argv)} printed other bytes on a second run:\n{first.out}\n---\n{second.out}"
    return first.out


def test_ac517_brief_lists_a_link_to_another_entry_s_document_as_a_link_edge(world):
    repo = repo_with(world)
    first = brief_json(world, repo, "NOTE-1")
    assert cited_by(first) == CITED_BY, json.dumps(first["cited_by"], indent=1)
    assert all(not item["outside_policy"] for group in first["cited_by"] for item in group["citers"]), first
    text = same_bytes(world, repo, "brief", "NOTE-1")
    assert block(text, "== cited by") == CITED_BY_TEXT, text
    second = brief_json(world, repo, "NOTE-2")
    assert [cited["address"] for cited in second["cites"]] == ["NOTE-1", "NOTE-1.limits"], second["cites"]
    assert all("kind" not in cited for cited in second["cites"]), f"a cites item carries no kind: {second['cites']}"
    cites_text = block(same_bytes(world, repo, "brief", "NOTE-2"), "== cites")
    assert cites_text.splitlines()[1:] == ['NOTE-1 "First" · notes · docs/notes/NOTE-1.md:1 · bound',
                                           'NOTE-1.limits "Limits" · notes · docs/notes/NOTE-1.md:7 · bound'], \
        cites_text
    third = brief_json(world, repo, "NOTE-3")
    assert [cited["address"] for cited in third["cites"]] == ["NOTE-1"], third["cites"]
    fifth = brief_json(world, repo, "NOTE-5")
    assert fifth["cites"] == [], "a link to a fragment no heading makes, or to no Entry, is no edge"
    result = world.tessr(repo, "check", "--json")
    found = [(error["code"], error["location"]) for error in result.json()["errors"]]
    assert (result.code, found) == (1, [("E-LINK-ANCHOR", "docs/notes/NOTE-5.md:3:1"),
                                        ("E-LINK-TARGET", "docs/notes/NOTE-5.md:3:31")]), \
        f"a link is judged by C5 alone, and no finding of a Citation's is given it: {result.out}"


def test_ac517_citers_cites_and_both_doors_list_the_link_edges(world):
    repo = repo_with(world, name="doors")
    places = [("README.md", 3, "link"), ("docs/notes/NOTE-2.md", 3, "link"), ("docs/notes/NOTE-2.md", 7, "link"),
              ("docs/notes/NOTE-3.md", 3, "address"), ("docs/notes/NOTE-4.md", 5, "link")]
    status, data = engine_post(world, repo, "POST", "/v1/citers", {"address": "NOTE-1", "units": "utf-32"},
                               door=False)
    assert status == 200, data
    answer = json.loads(data)
    assert [(item["path"], item["range"]["line"], item["kind"]) for item in answer["citers"]] == places, answer
    readme = next(item for item in answer["citers"] if item["path"] == "README.md")
    assert readme["range"] == {"line": 3, "start": 0, "end": 30}, "a link edge's range is the whole link"
    status, data = engine_post(world, repo, "POST", "/v1/cites", {"address": "NOTE-2"}, door=False)
    assert status == 200, data
    assert [item["address"] for item in json.loads(data)["cites"]] == ["NOTE-1", "NOTE-1.limits"], data
    assert all("kind" not in item for item in json.loads(data)["cites"]), f"a cites item carries no kind: {data}"
    mcp = Mcp(world, repo)
    try:
        door = mcp.data("citers", {"address": "NOTE-1"})
        assert [(item["path"], item["range"]["line"], item["kind"]) for item in door["citers"]] == places, door
        cites = mcp.data("cites", {"address": "NOTE-2"})
        assert [item["address"] for item in cites["cites"]] == ["NOTE-1", "NOTE-1.limits"], cites
    finally:
        mcp.close()
    session = Session(world, repo)
    try:
        references = session.request("textDocument/references", {**session.at("docs/notes/NOTE-1.md", 0, 3),
                                                                  "context": {"includeDeclaration": False}})
    finally:
        session.close()
    assert [(uri_path(ref["uri"]).relative_to(repo).as_posix(), ref["range"]["start"]["line"] + 1)
            for ref in references] == [(path, line) for path, line, _ in places], references


def test_ac517_a_link_left_unjudged_is_still_an_edge_and_the_graph_lists_it_unjudged(world):
    repo = repo_with(world, UNJUDGED, name="unjudged")
    ok(world.tessr(repo, "check"), "check with the links of notes unjudged")
    assert cited_by(brief_json(world, repo, "NOTE-1")) == CITED_BY
    assert block(same_bytes(world, repo, "brief", "NOTE-1"), "== cited by") == CITED_BY_TEXT
    commit = world.git(repo, "rev-parse", "HEAD")
    graph = json.loads(same_bytes(world, repo, "system", "graph", "--tree", commit, "--json"))
    links = [(item["root"], item["span"], item["to"], item["code"], item["judged"])
             for item in graph["citations"] if item["kind"] == "link"]
    assert links == [
        ("NOTE-1", "[below](#limits)", "NOTE-1.limits", None, False),
        ("NOTE-2", "[the first note](NOTE-1.md)", "NOTE-1", None, False),
        ("NOTE-2", "[its limits](NOTE-1.md#limits)", "NOTE-1.limits", None, False),
        ("NOTE-3", "[NOTE-1](NOTE-1.md)", "NOTE-1", None, False),
        ("NOTE-4", "[one]: NOTE-1.md", "NOTE-1", None, False),
        ("NOTE-5", "[gone](NOTE-1.md#nowhere)", None, None, False),
        ("NOTE-5", "[other](NOTE-9.md)", None, None, False)], json.dumps(graph["citations"], indent=1)


def test_ac517_the_graph_marks_a_judged_link_judged(world):
    untracked = REGISTRIES + '\n[links]\nuntracked = ["site/**"]\n'
    built = {"docs/notes/NOTE-2.md": NOTES["docs/notes/NOTE-2.md"] + "\n[built](../../site/x.md)\n"}
    repo = repo_with(world, untracked, built, name="graphed")
    commit = world.git(repo, "rev-parse", "HEAD")
    graph = json.loads(ok(world.tessr(repo, "system", "graph", "--tree", commit, "--json"), "graph").out)
    links = [(item["span"], item["code"], item["judged"]) for item in graph["citations"] if item["kind"] == "link"]
    assert links == [("[below](#limits)", None, True), ("[the first note](NOTE-1.md)", None, True),
                     ("[its limits](NOTE-1.md#limits)", None, True), ("[NOTE-1](NOTE-1.md)", None, True),
                     ("[one]: NOTE-1.md", None, True), ("[gone](NOTE-1.md#nowhere)", "E-LINK-ANCHOR", True),
                     ("[other](NOTE-9.md)", "E-LINK-TARGET", True)], links


def test_ac517_a_link_in_history_is_a_history_citer_and_one_excluded_is_none(world):
    history = REGISTRIES + '\n[citations]\nhistory = ["docs/notes/NOTE-2.md"]\n'
    repo = repo_with(world, history, name="history")
    payload = brief_json(world, repo, "NOTE-1")
    second = [item for group in payload["cited_by"] for item in group["citers"]
              if item["path"] == "docs/notes/NOTE-2.md"]
    assert [(item["line"], item["kind"], item["history"]) for item in second] == [(3, "link", True),
                                                                                (7, "link", True)], second
    text = block(same_bytes(world, repo, "brief", "NOTE-1"), "== cited by")
    assert '  NOTE-2 "Second" · docs/notes/NOTE-2.md:3 · link · history\n' in text, text
    assert '  NOTE-2.background "Background" · docs/notes/NOTE-2.md:7 · link · history\n' in text, text
    found = world.tessr(repo, "check", "--json").json()["errors"]
    assert [error for error in found if error["location"].startswith("docs/notes/NOTE-2.md")] == [], found
    excluded = REGISTRIES + '\n[citations]\nexclude = ["docs/notes/NOTE-2.md"]\n'
    repo = repo_with(world, excluded, name="excluded")
    payload = brief_json(world, repo, "NOTE-1")
    assert [row for row in cited_by(payload) if row[1] == "docs/notes/NOTE-2.md"] == [], payload["cited_by"]


def test_ac517_a_link_is_given_no_cite_from_verdict(world):
    policed = REGISTRIES + '\n[registries.notes.shape]\ncited_from = ["notes"]\n'
    repo = repo_with(world, policed, {"README.md": "# Readme\n\n[a note](docs/notes/NOTE-1.md)\n\nNOTE-1 in prose.\n"},
                     name="policed")
    checked = world.tessr(repo, "check", "--json").json()
    found = [(error["code"], error["location"]) for error in checked["errors"] + checked.get("unfinished", [])]
    assert [item for item in found if item[0].startswith("E-CITE-")] == [("E-CITE-FROM", "README.md:5:1")], found
    assert [item for item in found if item[1].startswith("README.md:3")] == [], found
    payload = brief_json(world, repo, "NOTE-1")
    readme = [(item["line"], item["kind"], item["outside_policy"]) for group in payload["cited_by"]
              for item in group["citers"] if item["path"] == "README.md"]
    assert readme == [(3, "link", False), (5, "address", True)], readme
    specs = (policed + '\n[registries.specs]\nprefix = "SPEC"\ntitle = "Specs"\ncounter_start = 1\n\n'
             '[registries.specs.storage]\nkind = "directory"\npath = "docs/specs"\n')
    spec = {"docs/specs/SPEC-1.md": "# SPEC-1 — Wire\n\nSee [the note](../notes/NOTE-1.md).\n"}
    repo = local_repo_with(world, {**NOTES, **spec}, specs, name="specs", adopt=("docs/notes", "docs/specs"))
    commit = world.git(repo, "rev-parse", "HEAD")
    graph = json.loads(ok(world.tessr(repo, "system", "graph", "--tree", commit, "--json"), "graph").out)
    assert [(item["span"], item["to"], item["outside_policy"]) for item in graph["citations"]
            if item["root"] == "SPEC-1"] == [("[the note](../notes/NOTE-1.md)", "NOTE-1", False)], graph["citations"]
    cited = brief_json(world, repo, "NOTE-1")["cited_by"]
    assert [(item["address"], item["kind"], item["outside_policy"]) for group in cited for item in group["citers"]
            if item["path"] == "docs/specs/SPEC-1.md"] == [("SPEC-1", "link", False)], cited


FILED = REGISTRIES + """
[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "heading"
level = 2
"""


def test_ac517_a_link_whose_text_cites_on_its_second_line_is_that_citation_and_a_root_anchor_lands_on_the_entry(
        world):
    """Also: a Citation before the link on its line, or one of another Entry in its text, leaves the link an edge; and
    the anchor of a root heading below front matter lands on the Entry."""
    files = {"docs/notes/NOTE-1.md": "---\nstatus: open\n---\n" + NOTES["docs/notes/NOTE-1.md"],
             "docs/notes/NOTE-3.md": "# NOTE-3 — Third\n\n[the note\nNOTE-1](NOTE-1.md)\n",
             "docs/notes/NOTE-4.md": "# NOTE-4 — Fourth\n\n[the top](NOTE-1.md#note-1--first)\n",
             "docs/notes/NOTE-5.md": "# NOTE-5 — Fifth\n\nNOTE-1 is in [the note](NOTE-1.md).\n\n[NOTE-2](NOTE-1.md)\n"}
    repo = repo_with(world, files=files, name="spread")
    rows = [row for row in cited_by(brief_json(world, repo, "NOTE-1")) if row[1] != "README.md" and row[0] == "NOTE-1"
            and row[1] != "docs/notes/NOTE-2.md"]
    assert rows == [("NOTE-1", "docs/notes/NOTE-3.md", 4, "NOTE-3", "address"),
                    ("NOTE-1", "docs/notes/NOTE-4.md", 3, "NOTE-4", "link"),
                    ("NOTE-1", "docs/notes/NOTE-5.md", 3, "NOTE-5", "address"),
                    ("NOTE-1", "docs/notes/NOTE-5.md", 3, "NOTE-5", "link"),
                    ("NOTE-1", "docs/notes/NOTE-5.md", 5, "NOTE-5", "link")], rows


def test_ac517_a_link_into_a_file_registry_s_file_is_no_edge(world):
    files = {"docs/wip.md": "# Work\n\n## WIP-1 — First\n\nBody.\n",
             "README.md": "# Readme\n\n[a note](docs/notes/NOTE-1.md) and [work](docs/wip.md#wip-1--first)\n"}
    repo = local_repo_with(world, {**NOTES, **files}, FILED, name="filed", adopt=("docs/notes", "docs/wip.md"))
    checked = world.tessr(repo, "check", "--json").json()["errors"]
    assert [error for error in checked if error["location"].startswith("README.md")] == [], \
        f"the link lands on the anchor of WIP-1's heading: {checked}"
    assert brief_json(world, repo, "WIP-1")["cited_by"] == [], "a link into a File registry's file is no edge"
    assert ("NOTE-1", "README.md", 3, None, "link") in cited_by(brief_json(world, repo, "NOTE-1"))
