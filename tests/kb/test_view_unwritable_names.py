"""An export refused `E-KB-RESIDUE` over files whose names no line can carry (ADR-26.2.24.14, ADR-30.2.5): the place names
the file with the character as its escape, the `next:` holds none of it, and the gate finds such a name of a withheld
file as it finds any other.

The graph is a canned one, its files renamed. No graph holds a byte that is no UTF-8, since it is JSON: only the policy
file, whose name the command line gives, is so named."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from support.kb import graph, public, rewritten
from support.unwritable import CHARACTERS, found_defects, named, next_defects

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="names Windows files cannot have")

SHOWN, WITHHELD = "docs/adr/ADR-001-the-public-decision.md", "docs/adr/ADR-002-secret-plan.md"


def holding(char: str, in_shown: bool) -> dict:
    """The canned graph, its withheld file named by such a name, or its shown one, the withheld file's name written on a
    line of `ADR-1`."""
    shown = f"docs/adr/ADR-001-{named(char)}.md" if in_shown else SHOWN
    withheld = WITHHELD if in_shown else f"docs/adr/ADR-002-{named(char)}.md"
    renamed = {SHOWN: shown} if in_shown else {WITHHELD: withheld}
    return rewritten(graph("view"), renamed, {"ADR-1": f"\nSee {Path(withheld).name} there.\n"})


GRAPHED = [name for name in CHARACTERS if name != "byte 0xFF"]


@pytest.mark.parametrize("in_shown", [True, False], ids=["the shown file", "the withheld file"])
@pytest.mark.parametrize("char", GRAPHED)
def test_a_place_of_a_refused_export_names_such_a_file_with_its_escape(exporter, char, in_shown):
    # refs: ADR-26.2.24.14, ADR-30.2.5, AC-draft-dce5e6-1
    refused = exporter.run(public("remove"), "public", answer=holding(CHARACTERS[char], in_shown))
    assert refused.code == 1 and "error[E-KB-RESIDUE]" in refused.err, refused.err
    wrong = found_defects(refused.err, CHARACTERS[char]) + (next_defects(refused.err) if in_shown else [])
    assert not wrong, "\n  ".join([*wrong, repr(refused.err)])


@pytest.mark.parametrize("char", GRAPHED)
@pytest.mark.parametrize("dangling", ["block", "remove", "allow", "redact"])
def test_such_a_name_of_a_withheld_file_refuses_the_export_under_every_policy(exporter, char, dangling):
    # refs: ADR-30.2.5, AC-draft-dce5e6-1
    """The plan's JSON holds the name as the repository writes it."""
    graphed = holding(CHARACTERS[char], False)
    run = exporter.run(public(dangling), "public", "--plan", "--json", answer=graphed)
    literals = {place["literal"] for place in run.json()["residue"] if place["root"] == "ADR-1"}
    assert any(named(CHARACTERS[char]) in literal for literal in literals), literals
    refused = exporter.run(public(dangling), "public", answer=graphed)
    assert refused.code == 1 and not refused.file.exists(), refused.err


@pytest.mark.parametrize("char", CHARACTERS)
def test_the_next_of_a_refused_export_names_no_policy_file_no_line_can_carry(exporter, char):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14, ADR-30.2.5
    """The refusal's one place is on a line of a file, whose way out runs the command again."""
    if char == "byte 0xFF" and sys.platform != "linux":
        pytest.skip("this system's files have no name that is not UTF-8")
    answer = rewritten(graph("view"), {}, {"ADR-1": f"\nSee {Path(WITHHELD).name} there.\n"})
    file = named(CHARACTERS[char], ".toml")
    refused = exporter.run(public("remove"), "public", f"--policy={file}", answer=answer, policy_file=file)
    assert refused.code == 1 and "error[E-KB-RESIDUE]" in refused.err, refused.err
    wrong = next_defects(refused.err)
    assert not wrong, "\n  ".join([*wrong, repr(refused.err)])
