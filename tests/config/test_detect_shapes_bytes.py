"""AC-591's clause on who reads the byte caps, for `tessr setup detect --shape`: it proposes none of `max_bytes`,
`section_max_bytes` and `max_sections`, and prints each observed maximum: the most bytes of an Entry, the most bytes
of a direct child section, and the most direct child sections."""

from __future__ import annotations

import re

from support.capped import block, count, entry
from support.world import local_repo_with
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "detected"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""

ENTRY_MOST, SECTION_MOST, SECTIONS_MOST = 917, 263, 7
"""The observed maxima, each a number no other line of the report is likely to print."""
FILES = {
    "docs/notes/NOTE-1.md": entry("# NOTE-1 — One", ENTRY_MOST, block("## Part 1", SECTION_MOST),
                                  block("## Part 2", 100)),
    "docs/notes/NOTE-2.md": entry("# NOTE-2 — Two", 300, *(block(f"## Part {k}", 20) for k in range(1, SECTIONS_MOST + 1))),
    "docs/notes/NOTE-3.md": entry("# NOTE-3 — Three", 120),
}


def test_ac591_detect_proposes_no_byte_cap_and_prints_each_observed_maximum(world):
    assert count(FILES["docs/notes/NOTE-1.md"]) == ENTRY_MOST
    repo = local_repo_with(world, FILES, registries=REGISTRIES, name="detected")
    plan = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    for key in ("max_bytes", "section_max_bytes", "max_sections"):
        assert key not in plan.json()["diff"], f"{key} is a policy, never proposed: {plan.json()['diff']}"
    text = world.tessr(repo, "setup", "detect", "notes", "--shape", "--plan").out
    shape = "\n".join(line for line in text.splitlines() if "shape" in line)
    missing = [most for most in (ENTRY_MOST, SECTION_MOST, SECTIONS_MOST)
               if not re.search(rf"(?<![\w.]){most}(?![\w])", shape)]
    assert missing == [], f"the shape report prints no observed maximum {missing}:\n{text}"
