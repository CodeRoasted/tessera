"""`tessr setup detect --shape` prints the largest own text of a heading, and no longer the largest direct child section
(AC-597, ADR-21.2)."""

from __future__ import annotations

from support.capped import block, count
from support.owntext import REGISTRIES, note, own_texts
from support.world import local_repo_with

LARGEST = 263
SECTION = block("## Part", 120) + "\n\n" + block("### Deep", LARGEST) + "\n\n" + block("### Next", 200)
ONE = f"# NOTE-1 — One\n\nLead.\n\n{SECTION}\n"
"""The largest own text stands two levels below the title, in a section of more bytes than it."""


def test_ac597_detect_prints_the_largest_own_text_of_a_heading_and_no_direct_child_section(world):
    assert max(text.size for text in own_texts(ONE)) == LARGEST < count(SECTION)
    repo = local_repo_with(world, {note(1): ONE, note(2): "# NOTE-2 — Two\n\nShort.\n"}, registries=REGISTRIES,
                           name="detected")
    printed = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan")
    assert printed.code == 0, printed.err
    assert f"the largest own text of a heading {LARGEST} bytes" in printed.out, printed.out
    assert "the largest direct child section" not in printed.out, printed.out
    answered = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert answered.code == 0 and f'"own_text_bytes":{LARGEST}' in answered.out, answered.out
