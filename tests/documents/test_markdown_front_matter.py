"""Front matter is not markdown (UG-8.2 **Front matter**, RUL-130): AC-221, but its LSP clause,
which tests/doors/test_lsp.py holds with the door's other tests. The node tables are read on bytes (both forms, the
row form); the citation, link and move clauses through the CLI on the fixture of support.front_matter."""

from __future__ import annotations

import re

import pytest

from support.front_matter import DEC_1, GUIDE, MISREAD, SPEC_1, front_matter_repo
from support.world import FORMS_REGISTRIES, local_repo_with, write_lf
from tessr.documents.forms import DocumentForm, LabelRule, declared_table, default_table
from tessr.documents.rows import RowForm, read_rows
from tessr.foundation.slug import DEFAULT_POLICY

SPEC = DocumentForm((LabelRule("heading", "number", "{label} ", required=True),
                     LabelRule("item", "code", "{label}. ", scope="parent")))
"""support.world's SPEC_FORM, the declared form of the `spec` registry."""


def table(data: str, entry_id: str):
    return (default_table(data.encode("utf-8"), entry_id) if entry_id.startswith("DEC")
            else declared_table(data.encode("utf-8"), entry_id, SPEC, DEFAULT_POLICY))


def rows_of(found) -> list[tuple]:
    """Every node, the root first, as (address, kind, first line, last line, start byte, end byte)."""
    return [(node.address, node.kind, node.line, node.last_line, node.start, node.end) for node in [found.root, *found.nodes]]


def errors_of(found) -> list[tuple[str, int, int]]:
    return [(error.code, error.line, error.column) for error in found.errors]


# -- the root is the title heading, the section keeps its address ----------------------------------------------

@pytest.mark.parametrize("data, entry_id, title, section", [
    pytest.param(DEC_1, "DEC-1", "DEC-1 — One", "DEC-1.decision", id="default"),
    pytest.param(SPEC_1, "SPEC-1", "SPEC-1 — Spec", "SPEC-1.1", id="declared"),
])
def test_ac221_the_title_heading_is_the_root_and_the_section_keeps_its_address(data, entry_id, title, section):
    found = table(data, entry_id)
    stripped = table(data.split("---\n", 2)[2], entry_id)
    assert errors_of(found) == [], f"front matter is no heading a label rule refuses: {errors_of(found)}"
    assert found.root.title == title, f"the root's title is its title heading, not {found.root.title!r}"
    assert (found.root.line, found.root.last_line) == (1, 9), "the root starts at line 1: the front matter is its own"
    assert [node.address for node in found.nodes] == [node.address for node in stripped.nodes] == [section], \
        f"the section's address is the one it has once the front matter is removed: {[n.address for n in found.nodes]}"
    assert not any(node.address.endswith("status-accepted") or "status-accepted" in node.address
                   for node in found.nodes), "no address of the entry comes from the YAML"
    assert [(n.line, n.last_line) for n in found.nodes] == [(n.line + 4, n.last_line + 4) for n in stripped.nodes], \
        "lines keep their numbers in the file"


# -- `...`, trailing spaces and tabs ----------------------------------------------------------------------------

@pytest.mark.parametrize("opening, closing", [
    pytest.param("---", "...", id="dots"), pytest.param("--- \t", "---", id="opening-trailing"),
    pytest.param("---", "---\t ", id="closing-trailing"), pytest.param("---  ", "... \t", id="dots-trailing"),
])
@pytest.mark.parametrize("data, entry_id", [pytest.param(DEC_1, "DEC-1", id="default"),
                                            pytest.param(SPEC_1, "SPEC-1", id="declared")])
def test_ac221_dots_and_trailing_blanks_read_the_same(data, entry_id, opening, closing):
    lines = data.split("\n")
    lines[0], lines[3] = opening, closing
    variant = "\n".join(lines)
    shift = len(variant.encode("utf-8")) - len(data.encode("utf-8"))
    found, plain = table(variant, entry_id), table(data, entry_id)
    assert (found.root.title, errors_of(found)) == (plain.root.title, errors_of(plain)) and plain.root.title, \
        (found.root.title, errors_of(found))
    assert rows_of(found) == [(a, k, l, ll, s if l == 1 else s + shift, e + shift) for a, k, l, ll, s, e in rows_of(plain)]


# -- what is not front matter reads as CommonMark reads it ------------------------------------------------------

def _not_front_matter(data: str) -> dict[str, str]:
    return {"blank": "\n" + data, "four-dashes": "----\n" + data.split("\n", 1)[1],
            "plus": data.replace("---\n", "+++\n"), "unclosed": data.replace("---\n#", "#"), "bom": "﻿" + data}


GOLDEN = {
    # Pinned on 2026-11-04, before this criterion; the byte order mark is UG-8.2's, the criterion names the other four.
    ("DEC-1", "blank"): ("", [("DEC-1", "root", 1, 10, 0, 79), ("DEC-1.status-accepted-see-spec-1", "heading", 3, 5, 5, 38),
                              ("DEC-1.dec-1-one", "heading", 6, 10, 38, 79),
                              ("DEC-1.dec-1-one.decision", "heading", 8, 10, 55, 79)], []),
    ("DEC-1", "four-dashes"): ("", [("DEC-1", "root", 1, 9, 0, 79),
                                    ("DEC-1.status-accepted-see-spec-1", "heading", 2, 4, 5, 38),
                                    ("DEC-1.dec-1-one", "heading", 5, 9, 38, 79),
                                    ("DEC-1.dec-1-one.decision", "heading", 7, 9, 55, 79)], []),
    ("DEC-1", "plus"): ("DEC-1 — One", [("DEC-1", "root", 1, 9, 0, 78), ("DEC-1.decision", "heading", 7, 9, 54, 78)], []),
    ("DEC-1", "unclosed"): ("DEC-1 — One", [("DEC-1", "root", 1, 8, 0, 74),
                                            ("DEC-1.decision", "heading", 6, 8, 50, 74)], []),
    ("DEC-1", "bom"): ("", [("DEC-1", "root", 1, 9, 0, 81), ("DEC-1.status-accepted-see-spec-1", "heading", 1, 4, 0, 40),
                            ("DEC-1.dec-1-one", "heading", 5, 9, 40, 81),
                            ("DEC-1.dec-1-one.decision", "heading", 7, 9, 57, 81)], []),
    ("SPEC-1", "blank"): ("", [("SPEC-1", "root", 1, 10, 0, 83), ("SPEC-1.1", "heading", 8, 10, 56, 83)],
                          [("E-FORM-LABEL", 3, 1), ("E-FORM-LABEL", 6, 3)]),
    ("SPEC-1", "four-dashes"): ("", [("SPEC-1", "root", 1, 9, 0, 83), ("SPEC-1.1", "heading", 7, 9, 56, 83)],
                                [("E-FORM-LABEL", 2, 1), ("E-FORM-LABEL", 5, 3)]),
    ("SPEC-1", "plus"): ("SPEC-1 — Spec", [("SPEC-1", "root", 1, 9, 0, 82), ("SPEC-1.1", "heading", 7, 9, 55, 82)], []),
    ("SPEC-1", "unclosed"): ("SPEC-1 — Spec", [("SPEC-1", "root", 1, 8, 0, 78),
                                               ("SPEC-1.1", "heading", 6, 8, 51, 78)], []),
    ("SPEC-1", "bom"): ("", [("SPEC-1", "root", 1, 9, 0, 85), ("SPEC-1.1", "heading", 7, 9, 58, 85)],
                        [("E-FORM-LABEL", 1, 1), ("E-FORM-LABEL", 5, 3)]),
}


@pytest.mark.parametrize("entry_id, case", sorted(GOLDEN))
def test_ac221_a_document_without_front_matter_reads_as_before(entry_id, case):
    data = _not_front_matter(DEC_1 if entry_id == "DEC-1" else SPEC_1)[case]
    found = table(data, entry_id)
    assert (found.root.title, rows_of(found), errors_of(found)) == GOLDEN[(entry_id, case)]


# -- a file registry's rows ---------------------------------------------------------------------------------------

HEADING_ROWS = "# Work\n\n## WIP-1 — One\n\nText.\n\n## WIP-2 — Two\n"
TABLE_ROWS = "# Roadmap\n\n| Id | Title |\n|---|---|\n| RM-1 | One |\n| RM-2 | Two |\n"
FRONT_ROWS = "---\nstatus: accepted\n## WIP-9 — planted\n\n| Id | Title |\n|---|---|\n| RM-9 | planted |\n---\n"
"""A front matter whose lines, read as markdown, are a setext heading, a heading row and a table row: YAML holds them
as a comment and a block of plain scalars."""


@pytest.mark.parametrize("body, form, prefix", [
    pytest.param(HEADING_ROWS, RowForm("heading", level=2), "WIP", id="heading-rows"),
    pytest.param(TABLE_ROWS, RowForm("table", column="Id", key="id", title_column="Title"), "RM", id="table-rows"),
])
def test_ac221_a_file_registry_reads_its_rows_as_with_blank_lines(body, form, prefix):
    def read(data: str) -> list[tuple]:
        found = read_rows(data.encode("utf-8"), form, prefix, ["DEC"], "ascii")
        return [(row.key, row.title, row.line, row.last_line, row.key_line, row.key_column, row.kind, row.fields)
                for row in found.rows] + [("error", e.code, e.line, e.column) for e in found.errors]
    blanked = "\n" * FRONT_ROWS.count("\n") + body
    assert read(FRONT_ROWS + body) == read(blanked), "the front matter is read as as many blank lines"


# -- through the CLI ------------------------------------------------------------------------------------------------

def _brief(world, repo, address: str) -> dict:
    result = world.tessr(repo, "brief", address, "--json")
    assert result.code == 0, result.out + result.err
    return result.json()


def _citers(found: dict) -> list[tuple[str, str, int]]:
    return [(group["address"], item["path"], item["line"]) for group in found["cited_by"] for item in group["citers"]]


def test_ac221_the_front_matter_cites_and_the_title_heading_does_not(world):
    repo = front_matter_repo(world)
    dec, spec = _brief(world, repo, "DEC-1"), _brief(world, repo, "SPEC-1")
    assert [cited["address"] for cited in dec["cites"]] == ["SPEC-1"], dec["cites"]
    assert [cited["address"] for cited in spec["cites"]] == ["DEC-1"], spec["cites"]
    assert _citers(dec) == [("DEC-1", "docs/spec/SPEC-1.md", 3), ("DEC-1.decision", "README.md", 3),
                            (MISREAD, "README.md", 3)], \
        f"DEC-1 is cited by SPEC-1's front matter and README.md, never by its own title heading: {_citers(dec)}"
    assert _citers(spec) == [("SPEC-1", "docs/dec/DEC-1.md", 3), ("SPEC-1.md", "docs/guide.md", 2)], \
        f"SPEC-1 is cited by DEC-1's front matter, and by the guide's, read whole (spec/SPEC-1.md): {_citers(spec)}"


def test_ac221_a_code_span_in_front_matter_cites(world):
    repo = front_matter_repo(world)
    coded = _brief(world, repo, "DEC-3")
    assert [cited["address"] for cited in coded["cites"]] == ["DEC-2"], f"a code span in front matter cites: {coded}"


def test_ac221_the_entry_s_own_id_in_its_front_matter_is_a_citation(world):
    """RUL-130, UG-8.2: an entry declares its id only on its title heading line."""
    repo = front_matter_repo(world)
    own = _brief(world, repo, "DEC-4")
    assert [cited["address"] for cited in own["cites"]] == ["DEC-4"], own["cites"]
    assert _citers(own) == [("DEC-4", "docs/dec/DEC-4.md", 2)], _citers(own)


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "uncommitted"])
def test_ac221_check_refuses_the_misread_address_and_accepts_the_section(world, committed):
    """UGD-20, AC-221: read by the new form version the misread address resolved in no commit, so it is refused
    `E-CITE-SECTION` naming the entry and its children's segments, never `E-CITE-STALE`."""
    repo = front_matter_repo(world)
    readme = (repo / "README.md").read_text("utf-8")
    if not committed:
        write_lf(repo / "README.md", readme + f"\nAgain {MISREAD}.\n")
    result = world.tessr(repo, "check", "--json")
    errors = result.json()["errors"]
    found = [(error["code"], error["location"]) for error in errors]
    assert result.code == 1, f"check exits 1 on a citation of {MISREAD}: {found}"
    cited = [error for error in errors if error["location"].startswith("README.md")]
    lines = ["README.md:3:1"] + ([] if committed else ["README.md:5:7"])
    assert [(error["code"], error["location"]) for error in cited] == [("E-CITE-SECTION", line) for line in lines], \
        f"{MISREAD} is refused, DEC-1.decision (README.md:3:30) accepted: {cited}"
    assert all(error["expected"] == "an address under DEC-1 (decision)" and error["found"] == MISREAD
               for error in cited), f"the refusal names DEC-1 and the segments of its children: {cited}"


def test_ac221_resolve_refuses_the_misread_address_and_suggests_the_section(world):
    repo = front_matter_repo(world)
    result = world.tessr(repo, "resolve", MISREAD, "--json")
    error = result.error()
    assert (result.code, error["code"]) == (1, "E-RESOLVE-SECTION"), result.out + result.err
    assert [suggestion["address"] for suggestion in error["suggestions"]] == ["DEC-1.decision"], \
        f"did you mean names DEC-1.decision: {error['suggestions']}"


def test_ac221_check_reports_no_form_error_under_either_form(world):
    """Under the declared form a heading label is required: read as markdown, the front matter was a heading without
    one, and `E-FORM-LABEL` refused SPEC-1 whole."""
    repo = front_matter_repo(world)
    result = world.tessr(repo, "check", "--json")
    forms = [(error["code"], error["location"]) for error in result.json()["errors"]
             if error["code"].startswith("E-FORM")]
    assert forms == [], f"no form error under the default form (DEC-1) or the declared one (SPEC-1): {forms}"
    assert world.tessr(repo, "resolve", "SPEC-1.1", "--json").code == 0, "SPEC-1's labelled section resolves"


def test_ac221_a_link_in_front_matter_is_not_judged(world):
    repo = front_matter_repo(world)
    result = world.tessr(repo, "check", "--json")
    links = [(error["code"], error["location"]) for error in result.json()["errors"]
             if error["code"].startswith("E-LINK")]
    assert links == [], f"C5 judges no link in a front matter: {links}"


def test_ac221_move_rewrites_no_link_in_front_matter(world):
    repo = front_matter_repo(world)
    moved = world.tessr(repo, "registry", "move", "spec", "--path", "docs/specs")
    assert moved.code == 0, moved.out + moved.err
    assert (repo / "docs/specs/SPEC-1.md").read_bytes() == SPEC_1.encode("utf-8"), "the fixture moved"
    assert (repo / "docs/guide.md").read_bytes() == GUIDE.encode("utf-8"), \
        f"move rewrote a link of the front matter:\n{(repo / 'docs/guide.md').read_text('utf-8')}"


SHAPED_REGISTRIES = FORMS_REGISTRIES.replace('path = "docs/dec"\n\n[registries.spec]', '''path = "docs/dec"

[registries.dec.shape]

[[registries.dec.shape.fields]]
name = "Status"

[registries.spec]''', 1)
STATUS_IN_FRONT = "---\n**Status:** accepted\n\nstatus: accepted\n---\n# DEC-1 — One\n\n## Decision\n\nWe decide.\n"
"""A front matter holding `status: accepted` and `**Status:** accepted`, a blank line between them: read as markdown,
the field line was a paragraph of a lead that started at line 1, the entry having no title."""


def test_ac221_no_line_of_the_front_matter_is_a_field(world):
    """UG-8.2, UG-14.2: an entry's lead starts after its title heading."""
    assert "[[registries.dec.shape.fields]]" in SHAPED_REGISTRIES, "the fixture's registries moved"
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\n**Status:** accepted\n",
                                   "docs/spec/.keep": ""},
                           SHAPED_REGISTRIES, name="shaped", adopt=("docs/dec",))
    accepted = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert accepted.code == 0, f"DEC-1 holds its field in its lead: {accepted.out}"
    write_lf(repo / "docs/dec/DEC-1.md", STATUS_IN_FRONT)
    world.git(repo, "add", "docs/dec/DEC-1.md")
    refused = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"]) for error in refused.json()["errors"]]
    assert (refused.code, found) == (1, [("E-SHAPE-FIELD", "docs/dec/DEC-1.md:6:3")]), \
        f"the front matter's **Status:** line is no field of DEC-1's lead: {found}"


def test_the_fixture_is_the_criterion_s():
    """AC-221's fixture: the four lines of front matter, then the title heading and `## Decision`."""
    for data, entry_id, other in ((DEC_1, "DEC-1", "SPEC-1"), (SPEC_1, "SPEC-1", "DEC-1")):
        lines = data.split("\n")
        assert lines[:4] == ["---", "status: accepted", f"see: {other}", "---"], lines
        assert lines[4].startswith(f"# {entry_id} — ") and lines[6].endswith("Decision"), lines


# -- a title the front matter states ----------------------------------------------------------------------------------

FRONT_TITLED = "---\neip: 1559\ntitle: Fee market change\nstatus: Final\n---\n\n## Abstract\n\nA fee.\n"
"""ethereum/EIPs's shape: the title in the front matter, no level-1 heading, the sections at level 2."""


@pytest.mark.parametrize("front, title", [
    pytest.param("title: Fee market change", "Fee market change", id="plain"),
    pytest.param("title:\tFee market change   # a comment", "Fee market change", id="plain-tab-comment"),
    pytest.param("title: 'It''s a fee'", "It's a fee", id="single-quoted"),
    pytest.param('title: "A \\"fee\\" # kept" # dropped', 'A "fee" # kept', id="double-quoted-escape-comment"),
    pytest.param('title: "back\\\\slash \\/ tab\\tend"', "back\\slash / tab\tend", id="double-quoted-escapes"),
    pytest.param("title: 5 rules", "5 rules", id="plain-digits"),
    pytest.param("title: C# and F#", "C# and F#", id="plain-hash-inside-a-word"),
    pytest.param("title: 'back\\slash'", "back\\slash", id="single-quoted-backslash-literal"),
    pytest.param("title: Fee\ntitle: Again", "", id="two-title-lines"),
    pytest.param("title: Fee market\n  change", "", id="continued"),
    pytest.param("title: |\n  Fee market change", "", id="block-scalar"),
    pytest.param("title: [Fee, market]", "", id="flow-collection"),
    pytest.param("title: ~", "", id="null-tilde"),
    pytest.param("title: null", "", id="null-word"),
    pytest.param("title:", "", id="no-value"),
    pytest.param("title: Fee: market", "", id="plain-holding-colon-space"),
    pytest.param("title: Fee market:", "", id="plain-ending-colon"),
    pytest.param("title: - Fee", "", id="sequence-entry"),
    pytest.param('title: "Fee \\x41"', "", id="unknown-escape"),
    pytest.param('title: "Fee', "", id="unclosed-double"),
    pytest.param("title: 'Fee", "", id="unclosed-single"),
    pytest.param('title: "Fee" market', "", id="text-after-quote"),
    pytest.param('title: "Fee"# no space', "", id="comment-without-space"),
    pytest.param('title: "  "', "", id="blank-quoted"),
    pytest.param("  title: Nested", "", id="indented-key"),
    pytest.param("titles: Fee", "", id="other-key"),
    pytest.param("title:Fee", "", id="no-space-after-colon"),
])
def test_ac221_a_document_with_no_title_heading_takes_its_front_matter_title(front, title):
    """UGD-8.1.6: the front matter's one top-level `title`, a scalar on its line alone, is the root's title when the
    document has no title heading; a value a YAML reader would have to be guessed for gives none. Both forms read it,
    and it declares nothing: the root's `text_line` stays 0 and no node is added."""
    data = f"---\nstatus: Final\n{front}\nauthor: someone\n---\n\n## 1 Abstract\n\nA fee.\n"
    for found in (table(data, "DEC-1"), table(data, "SPEC-1")):
        assert found.root.title == title, \
            f"front matter {front!r} under {found.root.address}: expected title {title!r}, got {found.root.title!r}"
        assert found.root.text_line == 0, f"a front-matter title declares no id: text_line {found.root.text_line}"
        assert [node.title.split()[-1] for node in found.nodes] == ["Abstract"], \
            f"the front matter holds no node: {[node.title for node in found.nodes]}"


def test_ac221_a_title_heading_wins_over_the_front_matter_title():
    data = "---\ntitle: From the front matter\n---\n# DEC-1 — From the heading\n\n## Decision\n\nWe decide.\n"
    found = table(data, "DEC-1")
    assert (found.root.title, found.root.text_line) == ("DEC-1 — From the heading", 4), \
        f"the heading is the title and declares the id: {(found.root.title, found.root.text_line)}"


def test_ac221_a_heading_row_takes_no_front_matter_title():
    """A File registry's heading row is read alone (UGD-12): a front matter above it in the file is no row's."""
    data = "---\ntitle: The file\n---\n\nText before any row.\n"
    assert default_table(data.encode("utf-8"), "DEC-1", row=True).root.title == "", \
        "a heading row reads its title from its row heading alone"


def test_ac221_brief_status_and_the_mcp_door_name_the_front_matter_title(world):
    from support.mcp import Mcp, declare_mcp

    repo = local_repo_with(world, {"docs/dec/DEC-1.md": FRONT_TITLED, "docs/spec/.keep": ""}, name="titled",
                           adopt=("docs/dec",))
    briefed = _brief(world, repo, "DEC-1")
    assert briefed["node"]["title"] == "Fee market change", \
        f"brief names the front matter's title: {briefed['node']}"
    listed = world.tessr(repo, "status", "dec", "--json")
    assert listed.code == 0, listed.out + listed.err
    titles = {entry["address"]: entry["title"] for entry in listed.json()["entries"]}
    assert titles == {"DEC-1": "Fee market change"}, f"status lists the front matter's title: {titles}"
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    served = session.data("brief", {"address": "DEC-1"})
    assert served["node"]["title"] == "Fee market change", f"the MCP door's brief: {served['node']}"
    assert session.close() == 0


def test_ac221_move_renders_the_front_matter_title_into_the_name(world):
    """UG-16.2: the name title a `registry move --template` renders is the Entry's title; a document with neither a
    title heading nor a front-matter title is still refused `E-MOVE-TITLE`, alone."""
    untitled = "---\nstatus: Final\n---\n\nNo title anywhere.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": FRONT_TITLED, "docs/dec/DEC-2.md": untitled,
                                   "docs/spec/.keep": ""}, name="moved", adopt=("docs/dec",))
    refused = world.tessr(repo, "registry", "move", "dec", "--template", "{PREFIX}-{n}-{title}.md", "--plan")
    found = re.findall(r"^tessr: error\[(E-[A-Z-]+)\]: ([^:]+):", refused.err, re.MULTILINE)
    assert (refused.code, found) == (1, [("E-MOVE-TITLE", "docs/dec/DEC-2.md")]), \
        f"only DEC-2, titled nowhere, is refused: exit {refused.code}, {found}\n{refused.out}{refused.err}"
    write_lf(repo / "docs/dec/DEC-2.md", "# Second\n\nNow headed.\n")
    world.commit_all(repo, "DEC-2 titled")
    plan = world.tessr(repo, "registry", "move", "dec", "--template", "{PREFIX}-{n}-{title}.md", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    moves = {move["from"]: move["to"] for move in plan.json()["moves"]}
    assert moves == {"docs/dec/DEC-1.md": "docs/dec/DEC-1-fee-market-change.md",
                     "docs/dec/DEC-2.md": "docs/dec/DEC-2-second.md"}, f"the rendered names: {moves}"
