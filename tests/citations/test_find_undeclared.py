"""A Registry no configuration declares is refused though the query has words, which every Registry could answer."""

from __future__ import annotations

from support.finding import finding_repo, refusal


def test_words_beside_an_undeclared_registry_are_refused_never_searched_in_every_registry(world):
    # refs: AC-496
    error = refusal(world, finding_repo(world), "decisions", "cache")
    assert error["code"] == "E-FIND-REGISTRY" and "decisions" in error["message"], error
