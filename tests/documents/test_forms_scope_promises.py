"""AC-48: a label under scope `entry` gives its item one address, whatever labelled nodes hold the item."""

from __future__ import annotations

from tessr.documents.forms import DocumentForm, LabelRule, declared_table
from tessr.foundation.slug import DEFAULT_POLICY

FORM = DocumentForm((LabelRule("heading", "number", "{label} "), LabelRule("item", "code", "{label}. ")))


def test_an_item_of_entry_scope_keeps_its_address_under_a_labelled_section_and_a_labelled_item():
    """`D4` sits first under the entry's own heading, then under section 4, then inside item `D1` of section 4: its
    address is `SPEC-2.D4` in the three, so moving the item changes no citation of it."""
    # refs: AC-48
    places = ("# T\n\n- D4. Kept.\n", "# T\n\n## 4 Forms\n\n- D4. Kept.\n",
              "# T\n\n## 4 Forms\n\n- D1. Outer.\n  - D4. Kept.\n")
    held = [[node.address for node in declared_table(text.encode("utf-8"), "SPEC-2", FORM, DEFAULT_POLICY).nodes
             if node.label == "D4"] for text in places]
    assert held == [["SPEC-2.D4"]] * 3
