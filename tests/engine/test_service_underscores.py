"""The links of a terminal's text (`/v1/text-links`) stand on an id between underscores that markdown shows as emphasis,
as between asterisks, and not on one beside an underscore of a word (ADR-7.2)."""

from __future__ import annotations

from support.refused import refused_repo
from support.underscores import scored, starred
from tessr.engine.service import Service


def links(service: Service, text: str) -> list[tuple[str, str, int, int]]:
    answer = service.text_links({"text": text, "tree": "worktree", "units": "utf-16"})
    return [(link["address"], link["kind"], link["start"], link["end"]) for link in answer["links"]]


def test_a_text_links_an_id_between_underscores(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    service = Service(refused_repo(world))
    text = "~DEC-1~, ~~see DEC-1~~ and ~DEC-1 is\nold~"
    expected = [("DEC-1", "opens", 1, 6), ("DEC-1", "opens", 15, 20), ("DEC-1", "opens", 28, 33)]
    assert links(service, starred(text)) == expected
    assert links(service, scored(text)) == expected


def test_a_text_links_no_id_beside_an_underscore_of_a_word(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    service = Service(refused_repo(world))
    assert links(service, "my_DEC-1_file, _DEC-1_file, my_DEC-1_ and _DEC-1") == []
