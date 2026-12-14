"""The Prompt hint over an imported Knowledge base, in this process, over a part written here by hand (ADR-30.2.6):
the classes the view fixture cannot hold, a removed Entry, a refusal the file stores, a card, a retired Entry named
by "did you mean", a name the Ledger no longer binds `active` and a name shaped like an Address. Each answer is the
engine's own matcher (`hints.hint`) asking the file's lines (`Imported`): nothing here is judged again.

A part is a manifest's registries and stamp, the node lines and the text member; no citation is needed by the hint."""

from __future__ import annotations

import json
from typing import Any

from tessr.citations import hints
from tessr.engine.imported import NOT_HERE, Imported, Part

TEXT = b"# DEC-1 \xe2\x80\x94 Shared rule\n\nThe rule keeps the vault shut.\n"
SECRET = "the secret line"


def _registry(key: str, prefix: str, **more: Any) -> dict[str, Any]:
    return {"registry": key, "prefix": prefix, "title": key, "storage": "directory",
            "declared": {"cite_policy": "strict"}, **more}


def _root(address: str, registry: str, state: str, title: str | None, **more: Any) -> dict[str, Any]:
    resolved = {"address": address, "id": address, "registry": registry, "state": state, "path": None}
    return {"address": address, "parent": None, "registry": registry, "state": state, "title": title, "kind": "root",
            "line": None, "path": None, "resolve": more.pop("resolve", resolved), **more}


def part() -> Part:
    """`DEC-1` with its text, the card `DEC-2` (kept with no text), `DEC-3` retired by `DEC-1`, `DEC-4` removed,
    `DEC-5` released (its `resolve` a stored refusal), and the Global entries `NAME-1` (`Strongbox`, its alias
    `Old strongbox` retired, its alias `DEC-9` shaped like an Address) and `NAME-2` (`Dormant`, an Entry no longer
    bound)."""
    nodes = [
        _root("DEC-1", "dec", "bound", "Shared rule", line=1, path="docs/dec/DEC-001.md", text_at=0,
              text_bytes=len(TEXT), resolve={"address": "DEC-1", "id": "DEC-1", "registry": "dec", "state": "bound",
                                             "path": "docs/dec/DEC-001.md", "lines": [1, 3], "bytes": [0, len(TEXT)],
                                             "kind": "root"}),
        _root("DEC-2", "dec", "bound", "Kept card", text=SECRET),
        _root("DEC-3", "dec", "retired", None, superseded_by=[{"address": "DEC-1", "state": "bound",
                                                               "title": "Shared rule"}],
              resolve={"address": "DEC-3", "id": "DEC-3", "registry": "dec", "state": "retired", "path": None,
                       "superseded_by": [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}]}),
        _root("DEC-4", "dec", "removed", None, removed_by="0123456789abcdef0123",
              resolve={"error": {"code": "E-RESOLVE-REMOVED", "location": "DEC-4", "message": "removed",
                                 "expected": "x", "found": "y", "next": "z"}}),
        _root("DEC-5", "dec", "released", None,
              resolve={"error": {"code": "E-RESOLVE-RELEASED", "location": "DEC-5", "message": "DEC-5 was released",
                                 "expected": "x", "found": "y", "next": "z"}}),
        _root("NAME-1", "names", "bound", "Strongbox", names=["Strongbox", "Old strongbox", "DEC-9"],
              ended=[{"name": "Old strongbox", "state": "retired"}]),
        _root("NAME-2", "names", "unbound", "Dormant", names=["Dormant"], ended=[]),
    ]
    manifest = {"registries": [_registry("dec", "DEC"), _registry("names", "NAME", storage="global", **{"global": True})],
                "stamp": {"scope": "app", "slugs": "ascii", "project": "app", "commit": "c" * 40}}
    return Part(manifest, nodes, [], TEXT, "identity", "sha256")


def answer(text: str) -> dict[str, Any]:
    graph = Imported(part())
    return hints.hint(graph, text, graph.titles)


def items(text: str) -> list[tuple[str, str, str | None, str | None]]:
    return [(item["address"], item["class"], item["title"], item["why"]) for item in answer(text)["items"]]


def test_an_address_the_file_holds_is_an_item_titled_by_its_line_a_cards_included():
    assert items("see DEC-1 and DEC-2") == [("DEC-1", "address", "Shared rule", None),
                                            ("DEC-2", "address", "Kept card", None)], answer("see DEC-1 and DEC-2")
    assert items("and NAME-1") == [("NAME-1", "address", "Strongbox", None)]


def test_a_cards_text_reaches_no_item_and_no_table():
    graph = Imported(part())
    found = hints.hint(graph, f"DEC-2 {SECRET}", graph.titles)
    assert SECRET not in json.dumps(found), found
    assert "secret" not in graph.titles().written, sorted(graph.titles().written)
    assert "vault" in graph.titles().written, "the served text of DEC-1 was not read into the table"


def test_a_retired_entry_is_an_item_with_its_chain():
    found = answer("DEC-3 was retired")["items"]
    assert [(item["address"], item["why"], item["superseded_by"]) for item in found] == [
        ("DEC-3", 'retired; superseded by DEC-1 "Shared rule"',
         [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}])], found


def test_a_removed_entry_is_named_unresolved_by_the_commit_its_line_records():
    found = answer("DEC-4 is gone")
    assert found["items"] == [{"address": "DEC-4", "title": None, "class": "unresolved", "span": "DEC-4",
                               "why": "removed by 0123456789ab", "superseded_by": [], "cut": False, "anchor": []}], found


def test_a_refusal_the_file_stores_is_named_by_its_words_released_by_its_state():
    found = answer("DEC-5 is released")["items"]
    assert [(item["address"], item["class"], item["why"]) for item in found] == [
        ("DEC-5", "unresolved", "released")], found


def test_an_address_the_file_holds_no_node_for_is_named_by_the_sentence_never_a_counter():
    for written in ("DEC-7", "DEC-1.4", "NAME-5", "DEC-01"):
        found = answer(f"about {written}")
        assert found["items"] == [{"address": written, "title": None, "class": "unresolved", "span": written,
                                   "why": NOT_HERE, "superseded_by": [], "cut": False, "anchor": []}], (written, found)
        assert found["partial"] is False and found["not_shown"] == 0, found


def test_a_prefix_no_registry_declares_is_read_near_the_declared_ones_from_the_file():
    found = answer("dec-1, DEX-3 and XYZ-1")["items"]
    assert [(item["address"], item["class"], item["why"], item["superseded_by"]) for item in found] == [
        ("DEC-1", "near", 'did you mean, for "dec-1"', []),
        ("DEC-3", "near", 'did you mean, for "DEX-3"; retired; superseded by DEC-1 "Shared rule"',
         [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}]),
        ("XYZ-1", "unresolved", "no registry here has the prefix XYZ", [])], found


def test_a_near_candidate_is_an_entry_that_resolves_or_is_retired_and_its_section_one_the_file_serves():
    undeclared = "no registry here has the prefix dec"
    assert items("dec-2 and dec-4 and dec-5") == [("DEC-2", "near", "Kept card", 'did you mean, for "dec-2"'),
                                                  ("dec-4", "unresolved", None, undeclared),
                                                  ("dec-5", "unresolved", None, undeclared)]
    assert items("dec-1.1") == [("dec-1.1", "unresolved", None, "no registry here has the prefix dec")]
    assert items("nam-1") == [("nam-1", "unresolved", None, "no registry here has the prefix nam")], (
        "a Global entry is named near by the Registry prefixes, as in a clone, which never read the Global one")


def test_the_name_class_reads_the_names_bound_active_to_a_bound_entry_whose_shape_no_prefix_refuses():
    assert items("the Strongbox") == [("NAME-1", "name", "Strongbox", 'name "Strongbox"')]
    assert items("the Old strongbox") == [("NAME-1", "name", "Strongbox", 'name "strongbox"')]
    assert items("the dormant one") == []
    assert items("see DEC-9") == [("DEC-9", "unresolved", None, NOT_HERE)]


def test_a_title_of_two_words_is_matched_from_the_titles_the_file_holds_a_cards_too():
    assert items("the shared rule") == [("DEC-1", "title", "Shared rule", 'title words "shared rule"')]
    assert items("a kept card") == [("DEC-2", "title", "Kept card", 'title words "kept card"')]


def test_a_misspelt_name_in_quotes_is_near_and_the_project_s_own_entry_is_none():
    graph = Imported(part())
    assert hints.own_entries(graph) == frozenset()
    assert items("the `Strongbx`") == [("NAME-1", "near", "Strongbox", 'did you mean, for "Strongbx"')]


def test_the_project_s_own_entry_is_the_global_entry_named_as_the_project():
    held = part()
    held.manifest["stamp"]["project"] = "Strongbox"
    graph = Imported(held)
    assert hints.own_entries(graph) == frozenset({"NAME-1"})
    assert hints.hint(graph, "the Strongbox", graph.titles)["items"] == []


def test_a_foreign_address_and_a_former_prefix_are_read_from_nothing_the_file_holds():
    assert items("lib" + "::DEC-1") == []


def test_the_title_table_is_computed_once():
    graph = Imported(part())
    assert graph.titles() is graph.titles()
