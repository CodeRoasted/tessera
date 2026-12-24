"""The change of a directory Registry to a File registry refuses each document whose text would fall into another Entry's
row, or lose its title, and writes nothing (AC-126's refusals)."""

from __future__ import annotations

import pytest

from support.move import criteria_repo, declare_file, errors
from support.recovery import diff_state, git_state

SEVEN = "docs/acceptance/CRIT-7.md"
DOCUMENTS = {
    "it opens with a level-2 heading": "## CRIT-7 — Seven\n\nBody.\n",
    "it opens with a setext title": "CRIT-7 — Seven\n==============\n\nBody.\n",
    "a paragraph stands before the title": "Before.\n\n# CRIT-7 — Seven\n\nBody.\n",
    "a second level-1 heading": "# CRIT-7 — Seven\n\nBody.\n\n# Another\n\nMore.\n",
    "a setext heading at its top level": "# CRIT-7 — Seven\n\nBody.\n\nAnother\n=======\n\nMore.\n",
    "a setext heading of level 2": "# CRIT-7 — Seven\n\nBody.\n\nAnother\n-------\n\nMore.\n",
    "no heading at all": "Body.\n",
}


@pytest.mark.parametrize("case", list(DOCUMENTS))
def test_a_document_that_would_leave_its_row_refuses_the_change_of_kind_and_writes_nothing(world, case):
    # refs: AC-126
    repo = criteria_repo(world, "criteria", {SEVEN: DOCUMENTS[case]})
    declare_file(repo)
    before = git_state(world, repo, None)
    for plan in (("--plan",), ()):
        refused = world.tessr(repo, "registry", "migrate", "acceptance", *plan)
        assert refused.code == 1, f"exit {refused.code}: {refused.out}{refused.err}"
        found = errors(refused)
        assert found and all(code == "E-MIGRATE-FORM" and place.startswith(SEVEN) for code, place in found), refused.err
        changed = diff_state({**before, "runtime": None}, {**git_state(world, repo, None), "runtime": None})
        assert not changed, changed
