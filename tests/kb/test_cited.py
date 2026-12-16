"""A foreign Citation's `cited` digest reads the tree, never history (ADR-30.2.1, amended on 2026-12-14): the rule
`kb.cited.cited_digest` applies to a node as a brief gives it, whichever clone, shallow or full, gave the brief."""

from __future__ import annotations

import hashlib
import json

import pytest

from tessr.kb.cited import cited_digest


def sha(held: dict) -> str:
    return hashlib.sha256(json.dumps(held, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


CHAIN = [{"address": "DEC-2", "state": "retired", "title": "Old rule"},
         {"address": "DEC-1", "state": "followed", "title": "Shared rule"}]
HOPS = [{"address": "DEC-2", "state": "retired"}, {"address": "DEC-1", "state": "active"}]


def test_adr30_2_1_a_text_read_from_history_is_out_of_the_digest_and_a_text_in_the_tree_is_in_it():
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
            {"names": ["Corner stone", "Keystone"], "state": "active", "superseded_by": None,
             "text": "| Corner stone |  |\n"}), chain
    bare = {"state": "bound", "text": "é\n"}
    assert cited_digest([], bare) == sha({"names": [], "state": "active", "superseded_by": None, "text": "é\n"})


@pytest.mark.parametrize("found", ["bound", "followed", "relinked", "pending", "unbound", "other-kind", "shallow"])
def test_adr30_2_1_a_state_that_says_where_the_file_is_found_digests_as_active(found):
    """A full clone follows a renamed file through history (`followed`) where a store holding the tip alone cannot:
    the node's own state and a hop's digest alike whichever the clone read."""
    digests = {cited_digest([], {"state": state, "text": "t\n",
                                 "superseded_by": [{"address": "DEC-1", "state": state, "title": "T"}]})
               for state in (found, "bound")}
    assert digests == {sha({"names": [], "state": "active", "text": "t\n",
                            "superseded_by": [{"address": "DEC-1", "state": "active"}]})}, found


@pytest.mark.parametrize("ended", ["retired", "released", "removed"])
def test_adr30_2_1_a_state_the_ledger_records_changes_the_digest_of_the_node_and_of_a_chain_that_holds_it(ended):
    node = {"state": ended, "text": "t\n", "superseded_by": None}
    assert cited_digest([], node) == sha({"names": [], "state": ended, "superseded_by": None, "text": "t\n"})
    chained = {"state": "retired", "text": "t\n", "superseded_by": [{"address": "DEC-1", "state": ended, "title": "T"}]}
    assert cited_digest([], chained) == sha({"names": [], "state": "retired", "text": "t\n",
                                             "superseded_by": [{"address": "DEC-1", "state": ended}]})
    assert cited_digest([], chained) != cited_digest([], {**chained, "superseded_by": [
        {"address": "DEC-1", "state": "bound", "title": "T"}]}), "an ended successor digests as an active one"


def test_the_ledger_ends_the_digest_reads_are_the_ledgers_own_words():
    """The knowledge base's domain reads no Registry (ADR-19.2), so the digest spells the Ledger's states itself:
    each must be the Ledger's own, or a retired node would digest as an active one."""
    from tessr.kb import cited
    from tessr.registries.entries import REMOVED, RETIRED
    from tessr.registries.ledger import ACTIVE, RELEASED

    assert (cited.RETIRED, cited.RELEASED, cited.REMOVED, cited.ACTIVE) == (RETIRED, RELEASED, REMOVED, ACTIVE)
