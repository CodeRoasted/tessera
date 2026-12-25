"""The two lines of `E-ALLOC-REGRESSION` where the remote holds a Ledger (AC-11, ADR-2.2): each asks the Ledger's owner
whether the head was lost or taken back, since a forced push leaves nothing that tells which. In Local mode, where no
fresh clone holds another Ledger, each is its first command alone."""

from __future__ import annotations


def restored(seen: str, ref: str, remote: str = "origin") -> str:
    """The line of a Ledger behind the mark `seen`, which this clone holds."""
    return ("if the ledger lost this head, its owner restores it, and an agent stops and asks its user: "
            f"git push {remote} {seen}:{ref}; if its owner took it back on purpose: run nothing, and take a fresh clone")


def rejoined(key: str) -> str:
    """The line of a Ledger on another history, or of a mark whose commit git pruned."""
    return ("if the ledger lost these numbers, its owner joins them, and an agent stops and asks its user: "
            f"tessr ledger reset {key} --plan; if its owner took them back on purpose: run nothing, and take a fresh clone")
