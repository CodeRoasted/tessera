"""AC-378 (ADR-8.2, RUL-167.3): an Entry whose form is refused hides no Citation of its sections. It keeps the nodes its
form still reads, each heading its form labels once and well: a Citation of an Address none holds is `E-CITE-SECTION`,
its message naming the form's refusal, a Citation of an Address two headings hold is `E-CITE-SECTION` saying so, and a
Citation of an Address one readable node holds is judged as usual."""

from __future__ import annotations

from pathlib import Path

from support.paste import paste_defects
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "refused-form"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
ONE = "# DEC-1 — One\n\n## 1. Context\n\nBody.\n\n## Unlabelled\n\nBody.\n"
CITING = "# DEC-2 — Two\n\n## 1. Context\n\nSee DEC-1.1 and DEC-1.9.\n"
REFUSED_AT = "docs/adr/DEC-1.md:7:4"


def fixture(world, one: str = ONE) -> Path:
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": "# DEC-1 — One\n\n## 1. Context\n\nBody.\n",
                                   "docs/adr/DEC-2.md": CITING}, REGISTRIES, adopt=("docs/adr",))
    write_lf(repo / "docs/adr/DEC-1.md", one)
    return repo


def findings(world, repo: Path) -> list[dict]:
    return world.tessr(repo, "check", "--json").json()["errors"]


def test_ac378_a_citation_no_readable_node_holds_names_the_forms_refusal(world):
    repo = fixture(world)
    found = findings(world, repo)
    assert [(error["code"], error["location"]) for error in found] == [
        ("E-FORM-LABEL", REFUSED_AT), ("E-CITE-SECTION", "docs/adr/DEC-2.md:5:17")], found
    section = found[1]
    assert section["message"].endswith(f"; the entry's form is refused at {REFUSED_AT} (E-FORM-LABEL), and a heading "
                                       "its repair labels may hold it"), section
    assert section["next"] == (f"repair the form at {REFUSED_AT}, then check again: tessr check; if no heading is meant "
                               "to hold 9, correct the address"), section
    assert paste_defects(section["next"]) == [], section["next"]


def test_ac378_two_headings_holding_the_address_say_so(world):
    repo = fixture(world, ONE + "\n## 2. First\n\nBody.\n\n## 2. Second\n\nBody.\n")
    write_lf(repo / "docs/adr/DEC-2.md", CITING + "\nAnd DEC-1.2.\n")
    found = [error for error in findings(world, repo) if error["code"] == "E-CITE-SECTION"
             and error["found"] == "DEC-1.2"]
    assert len(found) == 1 and "two of its headings hold 2" in found[0]["message"], found


def test_ac378_labelling_the_heading_repairs_or_keeps_the_finding_without_the_clause(world):
    repo = fixture(world)
    refused = len(findings(world, repo))
    write_lf(repo / "docs/adr/DEC-1.md", ONE.replace("## Unlabelled", "## 9. Unlabelled"))
    assert findings(world, repo) == [], "once labelled 9, DEC-1.9 resolves"
    write_lf(repo / "docs/adr/DEC-1.md", ONE.replace("## Unlabelled", "## 3. Unlabelled"))
    found = findings(world, repo)
    assert [(error["code"], error["found"]) for error in found] == [("E-CITE-SECTION", "DEC-1.9")], found
    assert "form is refused" not in found[0]["message"], found
    assert refused == len(found) + 1, "the form refusal adds its own finding and hides none"


def test_ac378_a_section_one_readable_node_holds_keeps_its_identity_judgement(world):
    """The line citing DEC-1.1 committed, then DEC-1.1's heading and body both changed in one commit: that Citation is
    `E-CITE-IDENTITY` with the form refused, as it is once the form is repaired."""
    repo = fixture(world, ONE.replace("## 1. Context\n\nBody.", "## 1. Background\n\nAnother text whole."))
    world.commit_all(repo, "rewrite section 1, refuse the form")

    def identity() -> list[str]:
        return [error["code"] for error in findings(world, repo) if error["found"] == "DEC-1.1"
                or error["location"] == "docs/adr/DEC-2.md:5:5"]

    assert identity() == ["E-CITE-IDENTITY"], findings(world, repo)
    write_lf(repo / "docs/adr/DEC-1.md", (repo / "docs/adr/DEC-1.md").read_text("utf-8").replace(
        "## Unlabelled", "## 3. Unlabelled"))
    assert identity() == ["E-CITE-IDENTITY"], findings(world, repo)


def test_ac378_resolve_and_brief_of_a_section_refuse_with_the_forms_finding(world):
    repo = fixture(world)
    for verb in ("resolve", "brief"):
        refused = world.tessr(repo, verb, "DEC-1.1")
        assert refused.code == 1 and refused.err.startswith(f"tessr: error[E-FORM-LABEL]: {REFUSED_AT}: "), \
            (verb, refused.err)
    one = world.tessr(repo, "resolve", "DEC-1.1", "--json").json()["error"]
    assert isinstance(one, dict), f"one error is an object under --json (UGD-20), never a list of one: {one}"
    assert world.tessr(repo, "resolve", "DEC-1").code == 0
