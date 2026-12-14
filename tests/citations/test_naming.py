"""The name matcher and a declaration's preview, in process: rules N1 to N8 over one markdown file's name
scope, read from the scope record and the address record the address scan's one parse writes (ADR-23.2.8), the
fallback to a shorter name after a refused overlap, and the preview's order and counts."""

from __future__ import annotations

import pytest

from tessr.citations.citations import (CitationTable, NameCitation, Sources, _scan_record, markdown_scope,
                                       padded_pattern, token_pattern)
from tessr.citations import naming
from tessr.citations.naming import (Matcher, NameScope, NameSet, claimed_spans, own_scope_names, preview,
                                     scan_names)
from tessr.foundation.slug import DEFAULT_POLICY

NAMES = ["Ledger", "Acceptance criteria", "QZ", "Registry", "File registry", "ubCode", "Node.js", "Knowledge base",
         "Knowledge graph", "Engine"]
PREFIXES = ["QZ", "DEC"]


def scanned(path: str, data: bytes, names: list[str], prefixes: list[str] = PREFIXES) -> list[NameCitation]:
    """The name citations of one file, from the records the address scan writes: its address record's claimed spans
    and its scope record."""
    record, scope = _scan_record(path, data, token_pattern(prefixes, []), padded_pattern(prefixes), DEFAULT_POLICY)
    return scan_names(path, data, Matcher(names), NameScope.of(scope), claimed_spans(record))


def cited(text: str, names: list[str] = NAMES, prefixes: list[str] = PREFIXES) -> list[tuple[int, int, str]]:
    return [(item.line, item.start + 1, item.name) for item in scanned("docs/a.md", text.encode("utf-8"), names,
                                                                         prefixes)]


@pytest.mark.parametrize("text, expected", [
    ("The Ledger records it.\n", [(1, 5, "Ledger")]),
    ("the ledger records it. LEDGER\n", []),
    ("Ledgers LedgerX Ledger_x éLedger\n", []),
    ("ubCode's ubCode’s ubCode-based\n", [(1, 1, "ubCode"), (1, 10, "ubCode"), (1, 19, "ubCode")]),
    ("see the Ledger.\n", [(1, 9, "Ledger")]),
    ("Node.js runs it\n", [(1, 1, "Node.js")]),
    ("a File registry holds rows\n", [(1, 3, "File registry")]),
    ("the Knowledge base\n", [(1, 5, "Knowledge base")]),
    ("Acceptance\ncriteria are listed\n", [(1, 1, "Acceptance criteria")]),
    ("Acceptance\n\ncriteria are listed\n", []),
    ("**Acceptance criteria** and **Acceptance** criteria\n", [(1, 3, "Acceptance criteria")]),
    ("## Ledger\n\n| Ledger |\n|---|\n\n[Ledger](b.md)\n", [(1, 4, "Ledger"), (3, 3, "Ledger"), (6, 2, "Ledger")]),
    ("QZ holds it\n", [(1, 1, "QZ")]),
])
def test_n2_to_n8_read_the_name_scope(text, expected):
    assert cited(text) == expected, text


@pytest.mark.parametrize("text", [
    "QZ-1 and QZ-01\n", "Engine-2 and XY-3\n", "tools/Ledger.py docs/Ledger/x Ledger\\x Ledger.md Engine/Door\n",
    "`Ledger`\n", "```\nLedger\n```\n", "[x](Ledger.md)\n", "---\ntitle: Ledger\n---\n\nbody\n", "> The Ledger\n",
    "> [!NOTE] Ledger\n", "    Ledger in an indented code block\n",
])
def test_n1_n3_n4_and_the_scope_leave_out(text):
    assert cited(text) == [], text


def test_a_longer_name_refused_by_a_claimed_span_falls_back_to_a_shorter_one():
    names = ["Knowledge", "Knowledge QZ"]
    assert cited("the Knowledge QZ-draft-0a1b2c-3 page\n", names) == [(1, 5, "Knowledge")], "N1, then N7"
    assert cited("the Knowledge QZ-12 page\n", names) == [(1, 5, "Knowledge")], "N3, then N7"
    assert cited("the Knowledge QZ page\n", names) == [(1, 5, "Knowledge QZ")]
    names = ["Knowledge", "Knowledge base", "Knowledge base QZ"]
    assert cited("the Knowledge base QZ-draft-0a1b2c-3 page\n", names) == [(1, 5, "Knowledge base")], \
        "N7 tries the next shorter name first, not the shortest"


def test_a_declaring_cell_cites_nothing():
    text = b"| Name | Meaning |\n|---|---|\n| Ledger | the Ledger of costs |\n"
    names = NameSet(("Ledger",), {}, {"docs/names.md": {3: ((2, 8),)}})
    found = [item for item in scanned("docs/names.md", text, ["Ledger"]) if not names.declares(item)]
    assert [(item.line, item.start + 1) for item in found] == [(3, 16)], found


def test_the_scope_records_runs_n6_crosses_and_lines_out_of_scope():
    scope = NameScope.of(markdown_scope(b"---\nx: 1\n---\n# Title\n\npara one\npara two\n\n> quote\n\n```\ncode\n```\n"))
    assert [number for number in range(1, 14) if scope.outside(number)] == [1, 2, 3, 9, 11, 12, 13], scope
    assert scope.joined == frozenset({6}) and scope.headings == frozenset({4}), scope


def test_a_file_is_folded_for_its_own_scope_only_when_a_head_after_it_is_left_to_read(monkeypatch):
    """`own_scope_names` folds a file (`Folded`) only when a head after the repository's own scope is left to read:
    a file whose heads name other scopes, or whose own-scope head the exact scan matched, is not folded, and cites
    nothing; one with such a head is folded once, and cites the name."""
    folded: list[str] = []
    real = naming.Folded

    def counted(text):
        folded.append(text)
        return real(text)

    monkeypatch.setattr(naming, "Folded", counted)
    text = "See priv::state and pub::Other — here.\n".encode("utf-8")
    scope = NameScope.of(markdown_scope(text))
    own_head, foreign_head = [1, 4, 15, "priv"], [1, 20, 30, "pub"]
    exact = NameCitation("docs/a.md", 1, 10, "State", "state", False)
    for heads, found in (([], []), ([foreign_head], []), ([own_head, foreign_head], [exact])):
        assert own_scope_names("docs/a.md", text, scope, heads, "priv", ("State",), found) == []
        assert folded == [], f"heads {heads}, exact matches {found}: the file was folded with no head to read"
    cited = own_scope_names("docs/a.md", text, scope, [own_head, foreign_head], "priv", ("State",), [])
    assert [(item.line, item.start, item.name, item.span) for item in cited] == [(1, 10, "State", "state")], cited
    assert len(folded) == 1, f"the file was folded {len(folded)} times for one head"

def table_of(contents: dict[str, bytes], wanted: list[str], held: list[str]) -> CitationTable:
    """A citation table of `contents` whose name rows are matched with `held` and `wanted`, as the working tree's
    table is for a preview: only markdown files hold name citations."""
    names = []
    for path in sorted(contents):
        if path.endswith(".md"):
            names += scanned(path, contents[path], [*held, *wanted], [])
    return CitationTable([], {}, dict.fromkeys(contents, ""), names=names, sources=Sources({}, contents, {}))


def test_the_preview_lists_compounds_sentence_starts_and_headings_first():
    contents = {"docs/a.md": b"# Gate\n\nthe Gate is here. Gate opens. A Gate-based x.\n\n- Gate item\n",
                "docs/b.md": b"one Gate\n", "notes.txt": b"Gate\n"}
    [gate] = preview(None, table_of(contents, ["Gate"], ["Ledger"]), ["Gate"])
    assert gate.counts() == "6 citations in 2 files", gate
    order = [(item.path, item.line, item.start + 1, item.first) for item, _ in gate.citations]
    assert order == [("docs/a.md", 1, 3, True), ("docs/a.md", 3, 19, True), ("docs/a.md", 3, 33, True),
                     ("docs/a.md", 5, 3, True), ("docs/a.md", 3, 5, False), ("docs/b.md", 1, 5, False)], order


def test_ac281_one_citation_in_one_file_counts_in_the_singular():
    [gate] = preview(None, table_of({"docs/a.md": b"one Gate\n"}, ["Gate"], ["Ledger"]), ["Gate"])
    assert gate.counts() == "1 citation in 1 file", gate


def test_the_preview_counts_a_name_beside_the_longer_names_held():
    contents = {"docs/a.md": b"the Knowledge base and the Knowledge.\n"}
    [knowledge] = preview(None, table_of(contents, ["Knowledge"], ["Knowledge base"]), ["Knowledge"])
    assert [(item.line, item.start + 1) for item, _ in knowledge.citations] == [(1, 28)], knowledge
