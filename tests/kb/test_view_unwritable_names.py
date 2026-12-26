"""ADR-30.2.5's residue gate over a withheld file whose name holds a character no line can carry: the gate finds such a
name as it finds any other.

The graph is a canned one, its withheld file renamed. No graph holds a byte that is no UTF-8, since it is JSON."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.kb import graph, public, rewritten

CHARACTERS = {"a line feed": "\n", "an escape character": "\x1b", "U+200F": "\u200f", "U+202E": "\u202e",
              "U+2028": "\u2028"}
WITHHELD = "docs/adr/ADR-002-secret-plan.md"


@pytest.mark.parametrize("char", CHARACTERS)
@pytest.mark.parametrize("dangling", ["block", "remove", "allow", "redact"])
def test_such_a_name_of_a_withheld_file_refuses_the_export_under_every_policy(exporter, char, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """The plan's JSON holds the name as the repository writes it."""
    name = f"tangerine{CHARACTERS[char]}marmalade"
    withheld = f"docs/adr/ADR-002-{name}.md"
    graphed = rewritten(graph("view"), {WITHHELD: withheld}, {"ADR-1": f"\nSee {Path(withheld).name} there.\n"})
    run = exporter.run(public(dangling), "public", "--plan", "--json", answer=graphed)
    literals = {place["literal"] for place in run.json()["residue"] if place["root"] == "ADR-1"}
    assert any(name in literal for literal in literals), literals
    refused = exporter.run(public(dangling), "public", answer=graphed)
    assert refused.code == 1 and not refused.file.exists(), refused.err
