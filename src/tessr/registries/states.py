"""The states of an Entry in a judged tree that no ledger row records (ADR-5.2): `entries.judge` derives them; and the
refusal of a clone that lacks the history one is derived from."""

from __future__ import annotations

from ..foundation.errors import Diagnostic

BOUND = "bound"
FOLLOWED = "followed"
RELINKED = "relinked"
OTHER_KIND = "other-kind"
RESOLVING = (BOUND, FOLLOWED, RELINKED, OTHER_KIND)
"""The states of an Entry that resolves: its file or row is in the judged tree and declares its id."""
PENDING = "pending"
UNBOUND = "unbound"
DRAFT = "draft"
"""The state `resolve` and `brief` answer for a Provisional id a draft of the judged tree states: no ledger
row records it."""
SHALLOW = "shallow"


def shallow_error(location: str, subject: str, reason: str, path: str | None = None) -> Diagnostic:
    if reason == "grafts":
        return Diagnostic("E-RESOLVE-SHALLOW", location,
                          f"{subject} needs history, and this repository holds info/grafts, which no flag neutralises",
                          "a repository without grafts", "a non-empty info/grafts",
                          "delete .git/info/grafts, which git reads no more", path=path)
    return Diagnostic("E-RESOLVE-SHALLOW", location, f"{subject} needs history this shallow clone lacks",
                      "the full history", "a shallow clone", "git fetch --unshallow", path=path)
