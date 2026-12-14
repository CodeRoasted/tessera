"""A foreign Citation's `cited` digest (ADR-30.2.1), the one rule its two ends share: the export writes it for the node a
verified foreign Citation names, read in the citing repository's store at the scope's fetched tip
(`citations.knowledge`), and the merge computes it again from the cited repository's file (ADR-38.2.3, `merge`).

It lives below both, in the knowledge base's own domain, so that no second writer of the rule exists: the citations'
domain imports it from here, and a merge, which reads files alone, reads it here (ADR-19.2)."""

from __future__ import annotations

import hashlib
from typing import Any

from ..foundation.wire import canonical_json

RETIRED, RELEASED, REMOVED, ACTIVE = "retired", "released", "removed", "active"
LEDGER_ENDS = (RETIRED, RELEASED, REMOVED)
"""The states a Ledger records as an end; every other state of a graph's node says where its file is found."""


def ledger_state(state: str) -> str:
    """A node's state as its Ledger alone gives it: an end it records, or `active`, the state in a `cited` digest of
    an Entry the Ledger records no end of (ADR-30.2.1)."""
    return state if state in LEDGER_ENDS else ACTIVE


def cited_digest(names: list[str], node: dict[str, Any]) -> str:
    """A foreign Citation's `cited` (ADR-30.2.1): the SHA-256 of the canonical JSON of `{"names", "state",
    "superseded_by", "text"}` for the node it cites, `node` as its brief gives it (`brief.node_of`) and `names` the
    names bound to it when it is a Global entry, else none. It reads the tree at the commit, never its history:
    - `text` is the node's bytes in that tree, a section's when it is a section, and `null` when its document is not
      in it: a text the brief read from history (`text_from`), or could not read past a shallow boundary;
    - `superseded_by` is each hop of the brief's chain as its `address` and its `state`, `null` without a chain;
    - every `state`, the node's and each hop's, is the Ledger's alone (`ledger_state`): `retired`, `released` or
      `removed`, and `active` for every other, which says where the Entry's file is found, `followed` and `pending`
      by reading history.
    The citing repository holds the scope's tip at depth 1 and the cited repository's export reads its whole history,
    so a member read from history would differ between the two at one commit. A document still in the tree keeps its
    text in the digest, retired or not. One function, so no second writer of the rule exists."""
    chain = node.get("superseded_by")
    return hashlib.sha256(canonical_json({
        "names": names, "state": ledger_state(node["state"]),
        "superseded_by": ([{"address": hop["address"], "state": ledger_state(hop["state"])} for hop in chain]
                          if chain else None),
        "text": None if node.get("text_from") is not None else node["text"]})).hexdigest()
