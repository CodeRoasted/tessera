"""The states of an Entry in a judged tree that no ledger row records (ADR-5.2): `entries.judge` derives them."""

from __future__ import annotations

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
