"""AC-378 (ADR-8.2) where the title of a labelled heading holds a link: an Entry whose form is refused gives the
findings it gives without the link, never `E-ENGINE-INTERNAL`, and the commit that repairs a landed refused form is
judged across it.

Each test of a clause runs it on the plain title and on the linked one: the plain title is the control, which the
criterion's older clauses hold."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.landed import DEC, HEAD, findings, land, landed_repo, ran, write

REQUIRED = HEAD + DEC + "required = true\n"
ONE, CITING = "docs/dec/DEC-1.md", "docs/dec/DEC-2.md"
TITLES = {"plain": "Context", "linked": "Context [x](http://a.example)"}
MISSING = "\n## Unlabelled\n\nBody.\n"
TWICE = "\n## 2. First\n\nBody.\n\n## 2. Second\n\nBody.\n"
REFUSED_AT = f"{ONE}:7:4"
TWICE_AT = f"{ONE}:11:4"
"""Where `TWICE` is refused: at its second heading."""

titles = pytest.mark.parametrize("title", TITLES.values(), ids=TITLES)


def one(title: str, rest: str = "", body: str = "Body.") -> str:
    return f"# One\n\n## 1. {title}\n\n{body}\n{rest}"


def refused(world, title: str, rest: str, cited: str = "DEC-1.1 and DEC-1.9", body: str = "Body.") -> Path:
    """A clone whose landed `DEC-1` holds section 1 under `title` and whose landed `DEC-2` cites `DEC-1.1`; then, in
    the working tree, `DEC-1` with `rest`, which its form refuses, and `DEC-2` citing `cited` on a line of its own."""
    citing = "# Two\n\n## 1. Context\n\nSee DEC-1.1.\n"
    repo = landed_repo(world, REQUIRED, {ONE: one(title), CITING: citing})
    write(repo, {ONE: one(title, rest, body), CITING: citing + f"\nAnd {cited}.\n"})
    return repo


def errors(world, repo: Path) -> list[dict]:
    judged = world.tessr(repo, "check", "--json")
    findings(judged)
    return judged.json()["errors"]


def at(found: list[dict]) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in found]


@titles
def test_a_missing_label_names_the_refused_form_on_the_citation_no_node_holds(world, title):
    # refs: AC-378, ADR-8.2
    found = errors(world, refused(world, title, MISSING))
    assert at(found) == [("E-FORM-LABEL", REFUSED_AT), ("E-CITE-SECTION", f"{CITING}:7:17")], found
    assert found[1]["message"].endswith(
        f"; the entry's form is refused at {REFUSED_AT} (E-FORM-LABEL), and a heading its repair labels may hold it"), \
        found[1]
    assert found[1]["next"] == (f"repair the form at {REFUSED_AT}, then check again: tessr check; if no heading is "
                                "meant to hold 9, correct the address"), found[1]


@titles
def test_a_label_held_twice_says_so_on_its_citation_and_section_1_still_resolves(world, title):
    # refs: AC-378, ADR-8.2
    found = errors(world, refused(world, title, TWICE, "DEC-1.1 and DEC-1.2"))
    assert at(found) == [("E-FORM-LABEL", TWICE_AT), ("E-CITE-SECTION", f"{CITING}:7:17")], found
    assert "two of its headings hold 2" in found[1]["message"], found[1]
    assert found[1]["next"] == f"repair the form at {TWICE_AT}, then check again: tessr check", found[1]


@titles
@pytest.mark.parametrize("fault, where", [(MISSING, REFUSED_AT), (TWICE, TWICE_AT)], ids=["missing", "twice"])
def test_a_section_replaced_under_a_refused_form_is_still_an_identity_finding(world, title, fault, where):
    # refs: AC-378, ADR-8.2
    repo = refused(world, title, "", "DEC-1.1")
    land(world, repo)
    write(repo, {ONE: one(title.replace("Context", "Background"), fault, "Another text whole.")})
    land(world, repo)
    found = errors(world, repo)
    assert at(found) == [("E-FORM-LABEL", where), ("E-CITE-IDENTITY", f"{CITING}:5:5"),
                         ("E-CITE-IDENTITY", f"{CITING}:7:5")], found
    write(repo, {ONE: one(title.replace("Context", "Background"), "", "Another text whole.")})
    assert at(errors(world, repo)) == at(found)[1:], "the same once the form is repaired"


@titles
def test_resolve_and_brief_refuse_the_section_at_the_forms_defect_and_answer_the_entry(world, title):
    # refs: AC-378, ADR-8.2
    repo = refused(world, title, MISSING)
    for verb in ("resolve", "brief"):
        error = world.tessr(repo, verb, "DEC-1.1", "--json").error()
        assert (error["code"], error["location"]) == ("E-FORM-LABEL", REFUSED_AT), (verb, error)
    ran(world.tessr(repo, "resolve", "DEC-1"))


@titles
def test_labelling_the_heading_ends_the_finding_or_its_clause(world, title):
    # refs: AC-378, ADR-8.2
    repo = refused(world, title, MISSING)
    before = len(errors(world, repo))
    write(repo, {ONE: one(title, MISSING.replace("## Unl", "## 9. Unl"))})
    assert errors(world, repo) == []
    write(repo, {ONE: one(title, MISSING.replace("## Unl", "## 3. Unl"))})
    found = errors(world, repo)
    assert at(found) == [("E-CITE-SECTION", f"{CITING}:7:17")] and "form is refused" not in found[0]["message"], found
    assert before == len(found) + 1, "the form's refusal adds its own finding and hides none"


@titles
@pytest.mark.parametrize("fault", [MISSING, TWICE], ids=["missing", "twice"])
def test_the_repair_of_a_landed_refused_form_passes_though_it_retitles_the_cited_section(world, title, fault):
    # refs: AC-378, ADR-8.2
    """The retitled section keeps its body, so its history is read across the refused step."""
    repo = refused(world, title, "", "DEC-1.1")
    land(world, repo)
    land(world, repo, {ONE: one(title, fault)}, "a form refused, past the hook")
    write(repo, {ONE: one(title.replace("Context", "The context"))})
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == [], judged.out
    land(world, repo, message="repaired")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert findings(judged) == [], judged.out
