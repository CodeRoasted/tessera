"""The Prompt hint reads an id between underscores that markdown shows as emphasis as it reads one between asterisks,
and none where an underscore is a letter of a word (ADR-7.2)."""

from __future__ import annotations

import json

import pytest

from support.hint import hook_answer
from support.names import names_fixture
from support.underscores import scored, starred


def named(world, repo, prompt: str) -> list[tuple[str, str]]:
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    assert (result.code, result.err) == (0, ""), result.out + result.err
    return [(item["address"], item["class"]) for item in json.loads(result.out)["items"]]


PROMPTS = ("What does ~DEC-1~ hold?", "~~see DEC-1~~", "~~~DEC-1~~~", "Read ~DEC-1\nand answer~ now.", "- ~DEC-1~\n- b",
           "Is ~DEC-1~, or ~DEC-999~, still true?", "Is ~DEC-999~ still true?")


def test_a_prompt_names_an_id_between_underscores(world):
    # refs: ADR-7.2, ADR-22.2, AC-draft-32c1f8-8
    repo = names_fixture(world)
    star = {prompt: named(world, repo, starred(prompt)) for prompt in PROMPTS}
    assert all(star.values()), star
    assert {prompt: named(world, repo, scored(prompt)) for prompt in PROMPTS} == star


def test_the_note_of_the_hook_names_an_id_between_underscores(world):
    # refs: ADR-7.2, ADR-22.2, AC-draft-32c1f8-8
    repo = names_fixture(world)
    star, score = (hook_answer(world, repo, spell("What does ~DEC-1~ hold?")) for spell in (starred, scored))
    assert "DEC-1" in json.dumps(score) and score == star


@pytest.mark.parametrize("prompt", ["Open my_DEC-1_file now", "Open _DEC-1_file now", "Open _DEC-1 now",
                                    "Open \\_DEC-1\\_ now"])
def test_a_prompt_names_no_id_beside_an_underscore_of_a_word(world, prompt):
    # refs: ADR-7.2, ADR-22.2, AC-draft-32c1f8-8
    assert named(world, names_fixture(world), prompt) == []


def test_a_prompt_names_a_declared_name_between_underscores_as_before(world):
    # refs: ADR-22.2, ADR-23.2.3, AC-draft-32c1f8-10
    repo = names_fixture(world)
    for prompt in ("What is the ~Ledger~?", "~~the Ledger~~"):
        star = named(world, repo, starred(prompt))
        assert [kind for _, kind in star] == ["name"] and named(world, repo, scored(prompt)) == star
