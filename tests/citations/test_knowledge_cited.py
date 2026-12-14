"""A foreign Citation's `cited` digest reads the tree, never history (ADR-30.2.1, amended on 2026-12-14): the rule
`knowledge.cited_digest` applies to a node as a brief gives it, whichever clone, shallow or full, gave the brief."""

from __future__ import annotations

import hashlib
import json

from tessr.citations.knowledge import cited_digest


def sha(held: dict) -> str:
    return hashlib.sha256(json.dumps(held, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


CHAIN = [{"address": "DEC-2", "state": "retired", "title": "Old rule"},
         {"address": "DEC-1", "state": "bound", "title": "Shared rule"}]
HOPS = [{"address": "DEC-2", "state": "retired"}, {"address": "DEC-1", "state": "bound"}]


def test_a_text_read_from_history_is_out_of_the_digest_and_a_text_in_the_tree_is_in_it():
    """The same retired node as a full clone briefs it, its last text read from history (`text_from`), and as a store
    holding the tip alone briefs it, no text: one digest. Its document still in the tree: its text is digested."""
    full = {"state": "retired", "superseded_by": CHAIN, "text": "# DEC-3 — Dropped rule\n", "text_from": "0d003224e037"}
    store = {"state": "retired", "superseded_by": CHAIN, "text": None, "text_from": None}
    expected = sha({"names": [], "state": "retired", "superseded_by": HOPS, "text": None})
    assert cited_digest([], full) == expected, "a text read from history entered the digest"
    assert cited_digest([], store) == expected, "the two ends of one commit give two digests"
    kept = {"state": "retired", "superseded_by": CHAIN, "text": "# DEC-3 — Dropped rule\n", "text_from": None}
    assert cited_digest([], kept) == sha({"names": [], "state": "retired", "superseded_by": HOPS,
                                         "text": "# DEC-3 — Dropped rule\n"}), "a text in the tree left the digest"
    assert cited_digest([], kept) != expected


def test_a_node_with_no_successor_digests_null_and_a_global_entry_its_names():
    for chain in (None, []):
        node = {"state": "bound", "superseded_by": chain, "text": "| Corner stone |  |\n", "text_from": None}
        assert cited_digest(["Corner stone", "Keystone"], node) == sha(
            {"names": ["Corner stone", "Keystone"], "state": "bound", "superseded_by": None,
             "text": "| Corner stone |  |\n"}), chain
    bare = {"state": "bound", "text": "é\n"}
    assert cited_digest([], bare) == sha({"names": [], "state": "bound", "superseded_by": None, "text": "é\n"})
