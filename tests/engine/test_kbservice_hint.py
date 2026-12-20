"""The Prompt hint over an imported Knowledge base, in this process, over a part written here by hand (ADR-30.2.6):
the classes the view fixture cannot hold, a removed Entry, a refusal the file stores, a card, a retired Entry named
by "did you mean", a name the Ledger no longer binds `active` and a name shaped like an Address. Each answer is the
engine's own matcher (`hints.hint`) asking the file's lines (`Imported`): nothing here is judged again.

A part is a manifest's registries and stamp, the node lines, the citation lines and the text member: `dec` was once
`OLD` (ADR-1.2) and is read under the cite policy `strict`, and `DEC-1` cites the scope `lib`'s `DEC-1`, verified, its
`DEC-2`, refused, and its `DEC-3`, not verified."""

from __future__ import annotations

import json
from typing import Any

from support.kbrepos import LIB, foreign
from tessr.citations import hints
from tessr.engine.imported import NOT_HERE, Imported, Part

TEXT = b"# DEC-1 \xe2\x80\x94 Shared rule\n\nThe rule keeps the vault shut.\n"
SECRET = "the secret line"


def _registry(key: str, prefix: str, former: tuple[str, ...] = (), **more: Any) -> dict[str, Any]:
    return {"registry": key, "prefix": prefix, "title": key, "storage": "directory",
            "declared": {"cite_policy": "strict", "former": list(former)}, **more}


def _foreign(address: str, verdict: str, cited: str | None) -> dict[str, Any]:
    return {"root": "DEC-1", "node": "DEC-1", "kind": "address", "scope": LIB, "span": foreign(LIB, address),
            "to": None if verdict == "refused" else address, "verdict": verdict, "cited": cited, "code": None,
            "history": False, "outside_policy": False, "range": None, "within": None}


CITATIONS = [_foreign("DEC-1", "verified", None), _foreign("DEC-2", "refused", None),
             _foreign("DEC-3", "unverified", None)]
"""`DEC-1`'s Citations of the scope `lib`: its `DEC-1` verified, the digest not carried (`cited` null), its `DEC-2`
refused and its `DEC-3` not verified."""


def _root(address: str, registry: str, state: str, title: str | None, **more: Any) -> dict[str, Any]:
    resolved = {"address": address, "id": address, "registry": registry, "state": state, "path": None}
    return {"address": address, "parent": None, "registry": registry, "state": state, "title": title, "kind": "root",
            "line": None, "path": None, "resolve": resolved, **more}


def part(registries: list[dict[str, Any]] | None = None) -> Part:
    """`DEC-1` with its text, the card `DEC-2` (kept with no text), `DEC-3` retired by `DEC-1` and its section
    `DEC-3.1`, `DEC-4` removed,
    `DEC-5` released (its `resolve` a stored refusal), and the Global entries `NAME-1` (`Strongbox`, its alias
    `Old strongbox` retired, its alias `DEC-9` shaped like an Address) and `NAME-2` (`Dormant`, an Entry no longer
    bound)."""
    nodes = [
        _root("DEC-1", "dec", "bound", "Shared rule", line=1, path="docs/dec/DEC-001.md", text_at=0,
              text_bytes=len(TEXT), resolve={"address": "DEC-1", "id": "DEC-1", "registry": "dec", "state": "bound",
                                             "path": "docs/dec/DEC-001.md", "lines": [1, 3], "bytes": [0, len(TEXT)],
                                             "kind": "root"}),
        _root("DEC-2", "dec", "bound", "Kept card", text=SECRET, resolve=None),
        _root("DEC-3", "dec", "retired", None, superseded_by=[{"address": "DEC-1", "state": "bound",
                                                               "title": "Shared rule"}],
              resolve={"address": "DEC-3", "id": "DEC-3", "registry": "dec", "state": "retired", "path": None,
                       "superseded_by": [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}]}),
        {**_root("DEC-3.1", "dec", "retired", "Old part", resolve={"address": "DEC-3.1", "id": "DEC-3", "registry": "dec",
                                                                  "state": "retired", "path": None}),
         "parent": "DEC-3", "kind": "section"},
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
    manifest = {"registries": registries or [_registry("dec", "DEC", ("OLD",)),
                                             _registry("names", "NAME", storage="global", **{"global": True})],
                "stamp": {"scope": "app", "slugs": "ascii", "project": "app", "commit": "c" * 40,
                          "view": {"name": "v", "dangling": "allow", "history": True, "open": [],
                                   "withholds": True}}}
    return Part(manifest, nodes, CITATIONS, TEXT, "identity")


def answer(text: str, held: Part | None = None) -> dict[str, Any]:
    graph = Imported(held or part())
    return hints.hint(graph, text, graph.titles)


def items(text: str, held: Part | None = None) -> list[tuple[str, str, str | None, str | None]]:
    return [(item["address"], item["class"], item["title"], item["why"]) for item in answer(text, held)["items"]]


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


def test_adr22_2_a_section_whose_whole_title_the_prompt_holds_is_named_over_the_import():
    """ADR-22.2, class 3, over an import as in a clone: a section of a shown root whose title of 3 tokens the prompt
    holds whole, in any order, a token plural, is an item naming the section, its `entry` its root; one token left out
    names nothing."""
    held = part()
    held.nodes.append({**_root("DEC-1.1", "dec", "bound", "Vault key rotation", resolve=None), "parent": "DEC-1",
                       "kind": "section"})
    [item] = [item for item in answer("how do rotations of the key of a vault work?", held)["items"]
              if item["class"] == "title"]
    assert (item["address"], item["entry"], item["title"], item["why"]) == (
        "DEC-1.1", "DEC-1", "Vault key rotation", 'section title "Vault key rotation"'), item
    assert not [item for item in answer("how do rotations of a vault work?", held)["items"] if item["class"] == "title"]


def test_a_retired_entry_is_an_item_with_its_chain():
    found = answer("DEC-3 was retired")["items"]
    assert [(item["address"], item["why"], item["superseded_by"]) for item in found] == [
        ("DEC-3", 'retired; superseded by DEC-1 "Shared rule"',
         [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}])], found


HIGHEST = {"DEC": "DEC-5", "NAME": "NAME-2"}
"""The highest Address the fixture's file shows of each Registry, by its prefix: what `kinds` gives as `highest`."""


def absent_why(written: str) -> str:
    """`E-KB-ABSENT`'s reason for `written`, with the highest clause when its prefix, padded or not, is a Registry's the
    file shows an Entry of (ADR-30.2.6)."""
    prefix = written.split("-", 1)[0]
    return NOT_HERE + (f"; the highest {prefix} it holds is {HIGHEST[prefix]}" if prefix in HIGHEST else "")


def unresolved(written: str, why: str) -> dict:
    """The item of an address-shaped span the file holds no node for: no Entry, and the highest Address of its
    prefix's Registry, None where the file shows none."""
    return {"address": written, "entry": None, "title": None, "class": "unresolved", "span": written, "why": why,
            "superseded_by": [], "cut": False, "anchor": [], "highest": HIGHEST.get(written.split("-", 1)[0])}


def test_a_removed_entry_is_named_unresolved_by_the_commit_its_line_records():
    found = answer("DEC-4 is gone")
    assert found["items"] == [unresolved("DEC-4", "removed by 0123456789ab")], found


def test_a_refusal_the_file_stores_is_named_by_its_words_released_by_its_state():
    found = answer("DEC-5 is released")["items"]
    assert [(item["address"], item["class"], item["why"]) for item in found] == [
        ("DEC-5", "unresolved", "released")], found


def test_adr30_2_6_an_address_the_file_holds_no_node_for_is_named_by_the_sentence_never_a_counter():
    for written in ("DEC-7", "DEC-1.4", "NAME-5", "DEC-07", "OLD-7", "OLD-1.4"):
        found = answer(f"about {written}")
        assert found["items"] == [unresolved(written, absent_why(written))], (written, found)
        assert found["partial"] is False and found["not_shown"] == 0, found


def test_adr30_2_6_a_prefix_no_registry_declares_is_read_near_the_declared_ones_from_the_file():
    found = answer("dec-1, DEX-3 and XYZ-1")["items"]
    assert [(item["address"], item["class"], item["why"], item["superseded_by"]) for item in found] == [
        ("DEC-1", "near", 'did you mean, for "dec-1"', []),
        ("DEC-3", "near", 'did you mean, for "DEX-3"; retired; superseded by DEC-1 "Shared rule"',
         [{"address": "DEC-1", "state": "bound", "title": "Shared rule"}]),
        ("XYZ-1", "unresolved", NOT_HERE, [])], found


def test_a_near_candidate_is_an_entry_that_resolves_or_is_retired_and_its_section_one_the_file_serves():
    assert items("dec-2 and dec-4 and dec-5") == [("DEC-2", "near", "Kept card", 'did you mean, for "dec-2"'),
                                                  ("dec-4", "unresolved", None, NOT_HERE),
                                                  ("dec-5", "unresolved", None, NOT_HERE)]
    assert items("dec-1.1") == [("dec-1.1", "unresolved", None, NOT_HERE)]
    assert items("nam-1") == [("nam-1", "unresolved", None, NOT_HERE)], (
        "a Global entry is named near by the Registry prefixes, as in a clone, which never read the Global one")


def test_adr30_2_6_a_prefix_the_file_knows_neither_as_declared_nor_as_former_is_named_as_an_absent_address():
    for written in ("XYZ-1", "Q-7", "nam-1.2"):
        found = answer(f"about {written}")
        assert found["items"] == [unresolved(written, absent_why(written))], found
        assert "no registry here" not in json.dumps(found), found


def test_adr30_2_1_a_file_written_before_former_was_added_reads_no_former_prefix():
    """ADR-30.2.1: a file written before a field was added holds no key for it and is read as without it."""
    old = part([{**_registry("dec", "DEC"), "declared": {"cite_policy": "strict"}},
                _registry("names", "NAME", storage="global", **{"global": True})])
    assert "former" not in old.manifest["registries"][0]["declared"]
    assert items("see OLD-1", old) == [("OLD-1", "unresolved", None, NOT_HERE)]
    assert items("see DEC-1", old) == [("DEC-1", "address", "Shared rule", None)]


def test_the_name_class_reads_the_names_bound_active_to_a_bound_entry_whose_shape_no_prefix_refuses():
    assert items("the Strongbox") == [("NAME-1", "name", "Strongbox", 'name "Strongbox"')]
    assert items("the Old strongbox") == [("NAME-1", "name", "Strongbox", 'name "strongbox"')]
    assert items("the dormant one") == []
    assert items("see DEC-9") == [("DEC-9", "unresolved", None, absent_why("DEC-9"))]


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


def test_a_foreign_address_is_an_item_when_a_shown_roots_citation_of_it_is_verified_its_digest_unread():
    cited = foreign(LIB, "DEC-1")
    assert answer(f"see {cited}")["items"] == [
        {"address": cited, "entry": cited, "title": None, "class": "address", "span": cited, "why": None,
         "superseded_by": [], "cut": False, "anchor": []}], answer(f"see {cited}")
    for unverified in (foreign(LIB, "DEC-2"), foreign(LIB, "DEC-3"), foreign(LIB, "DEC-4"), foreign("app", "DEC-1"),
                       foreign("other", "DEC-1")):
        assert items(f"see {unverified}") == [], unverified


def test_adr30_2_6_a_span_in_a_former_prefix_is_read_through_the_prefix_the_file_declares_for_it():
    why = 'did you mean, for "{}"'
    assert items("OLD-1 and OLD-1.1") == [("DEC-1", "near", "Shared rule", why.format("OLD-1")),
                                          ("OLD-1.1", "unresolved", None, NOT_HERE)]
    assert items("see OLD-2") == [("DEC-2", "near", "Kept card", why.format("OLD-2"))]
    assert items("see OLD-3") == [("DEC-3", "near", None, why.format("OLD-3") + '; retired; superseded by DEC-1 '
                                   '"Shared rule"')]
    assert items("OLD-4, OLD-5") == [("OLD-4", "unresolved", None, "reads as DEC-4, removed by 0123456789ab"),
                                     ("OLD-5", "unresolved", None, "reads as DEC-5, released")]
    assert items("see OLD-9") == [("OLD-9", "unresolved", None, NOT_HERE)]


def test_a_former_prefix_two_registries_held_is_read_through_none_as_in_the_clone():
    twice = part([_registry("dec", "DEC", ("OLD",)), _registry("rul", "RUL", ("OLD", "PREV")),
                  _registry("names", "NAME", storage="global", **{"global": True})])
    assert items("see OLD-1", twice) == [("OLD-1", "unresolved", None, NOT_HERE)]
    assert items("see PREV-1", twice) == [("PREV-1", "unresolved", None, NOT_HERE)]


def test_a_padded_address_under_strict_is_the_clones_reading_when_the_file_holds_it():
    why = 'did you mean, for "{}"'
    assert items("see DEC-001 and DEC-02") == [("DEC-1", "near", "Shared rule", why.format("DEC-001")),
                                               ("DEC-2", "near", "Kept card", why.format("DEC-02"))]
    assert items("DEC-03") == [("DEC-3", "near", None, why.format("DEC-03") + '; retired; superseded by DEC-1 '
                                '"Shared rule"')]
    assert items("DEC-03.1") == [("DEC-03.1", "unresolved", None, "reads as DEC-3.1")], (
        "a section of an Entry that does not resolve is no candidate")
    assert items("DEC-04 and DEC-05") == [("DEC-04", "unresolved", None, "reads as DEC-4, removed by 0123456789ab"),
                                          ("DEC-05", "unresolved", None, "reads as DEC-5, released")]
    assert items("DEC-001.1 and DEC-009 and NAME-01") == [
        ("NAME-1", "near", "Strongbox", why.format("NAME-01")),
        ("DEC-001.1", "unresolved", None, absent_why("DEC-001.1")), ("DEC-009", "unresolved", None, absent_why("DEC-009"))]


def test_the_title_table_is_computed_once():
    graph = Imported(part())
    assert graph.titles() is graph.titles()
