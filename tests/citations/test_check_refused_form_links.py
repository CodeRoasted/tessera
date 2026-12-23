"""A document whose form is refused, one of its section titles holding a link: the form's refusal is the finding, and
its repair ends it."""

from __future__ import annotations

import pytest

from support.landed import FIRST, document, errors, landed, unhooked, write

LINKED = document(("One", "Text one."), ("Two [x](http://a.example)", "Text two."))
FAULTS = {"a label held twice": "\n## 3. Three\n\nc\n\n## 3. Three\n\nd\n", "a label missing": "\n## Three\n\nc\n"}


@pytest.mark.parametrize("fault", FAULTS)
def test_a_link_in_a_title_does_not_hide_the_forms_refusal(world, fault):
    # refs: ADR-8.2, AC-378
    repo = landed(world, {FIRST: LINKED, "plan.md": "See DEC-1.2.\n"})
    write(repo, {FIRST: LINKED + FAULTS[fault]})
    assert [code for code, _ in errors(world, repo)] == ["E-FORM-LABEL"]


def test_a_repaired_form_is_judged_though_its_refused_step_is_in_the_history(world):
    # refs: ADR-8.2, AC-378
    """The repair also retitles the cited section, its body unchanged, so its history is walked across the refused
    step."""
    repo = landed(world, {FIRST: LINKED, "plan.md": "See DEC-1.2.\n"})
    write(repo, {FIRST: LINKED + FAULTS["a label held twice"]})
    unhooked(world, repo, "A label held twice, past the hook", push=True)
    write(repo, {FIRST: LINKED.replace("Two [x]", "Two again [x]")})
    unhooked(world, repo, "Repaired", push=True)
    assert errors(world, repo) == []
