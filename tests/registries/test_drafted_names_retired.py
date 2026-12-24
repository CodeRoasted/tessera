"""Which names a retirement of a global entry took with it: those a restore of that retirement gives back."""

from __future__ import annotations

from tessr.registries.drafted import names_retired_with
from tessr.registries.ledger import ACTIVE, RETIRED, LedgerHead, NameBinding, Recorded, Row


def test_a_name_retired_later_by_an_act_of_its_own_is_none_of_the_retirements():
    """Entry 5 was retired with "Five" and "Fifth", restored, then "Cinq", an alias it took meanwhile, was retired
    alone."""
    acts = (Recorded("retire", "5"), Recorded("retire-name", "Five"), Recorded("retire-name", "Fifth"),
            Recorded("restore", "5"), Recorded("restore-name", "Five"), Recorded("retire-name", "Cinq"))
    names = tuple(NameBinding(name, 5, ACTIVE if name == "Five" else RETIRED) for name in ("Cinq", "Fifth", "Five"))
    head = LedgerHead("a" * 40, 5, "global", (Row(5, ACTIVE, "docs/names.md#five", "0" * 40),), None,
                      granted=((5, "2026-01-01"),), names=names, acts=acts)
    assert names_retired_with(head, 5) == ["Five", "Fifth"]
