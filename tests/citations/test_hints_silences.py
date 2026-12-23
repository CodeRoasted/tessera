"""The prompt hint says what it could not resolve, offers the name a misspelt word was meant for, and its one line for
the user stays shorter than the agent's note (ADR-22.2)."""

from __future__ import annotations

import json

from support.hint import hook_printed
from support.installed import decision, installed, land, ok, with_names


def hinted(world, repo, prompt: str) -> list[dict]:
    """The items of the whole hint of `prompt`."""
    ok(world, repo, "status")
    ok(world, repo, "check")
    answer = ok(world, repo, "system", "hint", prompt, "--json").json()
    assert not answer["partial"], answer
    return answer["items"]


def test_an_id_that_does_not_exist_is_named_beside_the_ids_it_resembles(world):
    # refs: AC-380, ADR-22.2
    repo, _ = installed(world)
    for title in ("One", "Two"):
        decision(world, repo, title)
    land(world, repo)
    items = hinted(world, repo, "read DEC-1, DEC-2 and DEC-9")
    assert {"DEC-1", "DEC-2"} <= {item["address"] for item in items}, items
    assert "DEC-9" in json.dumps(items), f"DEC-9 was never granted, and the hint says nothing of it: {items}"


def test_the_notice_is_never_longer_than_the_note_however_many_ids_do_not_resolve(world):
    # refs: AC-202, ADR-22.2
    repo, _ = installed(world)
    decision(world, repo, "One")
    land(world, repo)
    printed = json.loads(hook_printed(world, repo, " ".join(f"DEC-{number}" for number in range(1000, 1400))))
    notice, note = printed["systemMessage"], printed["hookSpecificOutput"]["additionalContext"]
    assert len(notice.encode()) <= len(note.encode()), \
        f"a notice of {len(notice.encode())} bytes over a note of {len(note.encode())}"


def test_a_misspelt_word_is_offered_its_name_where_the_word_beside_it_is_a_name_too(world):
    # refs: ADR-22.2.2
    repo, _ = installed(world)
    with_names(world, repo, "Registry", "Global registry")
    items = hinted(world, repo, "is the globla registry declared?")
    assert "WORD-2" in [item["address"] for item in items], f"Global registry is one letter away: {items}"
