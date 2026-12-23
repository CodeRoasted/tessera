"""The user cases as a standing test of the ranked `tessr find` (AC-draft-5a42b7-6): the heading of a section, asked
whole, shows one of the sections it links to."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from support.rankedrepo import run_in, this_repository

SHOWN = 12
"""The first hits of another Registry that are read."""
CASES = "cases"


def questions(graph: dict[str, Any]) -> dict[str, tuple[str, set[str]]]:
    """Each section of `cases` that holds a markdown link to a node of another Registry, by its Address: its heading
    less its number, and the nodes its links land on. A link belongs to the deepest section that holds it; a bare id and
    a declared name are citations of another kind."""
    nodes = {node["address"]: node for node in graph["nodes"]}
    out: dict[str, tuple[str, set[str]]] = {}
    for citation in graph["citations"]:
        at, to = nodes.get(citation["node"]), nodes.get(citation["to"])
        if citation["kind"] != "link" or at is None or to is None:
            continue
        if at["registry"] == CASES and to["registry"] != CASES and at["parent"] is not None:
            out.setdefault(at["address"], (at["title"], set()))[1].add(to["address"])
    return out


def answered(clone: Path, heading: str, wanted: set[str], *options: str) -> bool:
    """Whether one of the first 12 hits of another Registry than `cases`, among 100, is a node wanted or lies under
    one."""
    found = json.loads(run_in(clone, "find", "--every-registry", heading, "--max-results", "100", "--json", *options))
    read = [hit["address"] for hit in found["hits"] if hit["registry"] != CASES][:SHOWN]
    return any(address == node or address.startswith(f"{node}.") for address in read for node in wanted)


@pytest.fixture(scope="module")
def itself(tmp_path_factory, launcher_environment):
    with this_repository(tmp_path_factory.mktemp("cases") / "tessr", launcher_environment) as (clone, graph):
        yield clone, questions(graph)


@pytest.mark.reads_repository
def test_one_heading_in_three_finds_a_section_that_answers_it(itself):
    # refs: AC-draft-5a42b7-6
    clone, asked = itself
    assert len(asked) > 100, f"{len(asked)} sections of the user cases link to another registry"
    missed = [f"{address} {heading}" for address, (heading, wanted) in asked.items()
              if not answered(clone, heading, wanted)]
    print(f"{len(asked) - len(missed)} of {len(asked)} headings find an answer; these do not:", *missed, sep="\n")
    assert 3 * (len(asked) - len(missed)) >= len(asked), \
        f"{len(asked) - len(missed)} of {len(asked)} headings find an answer in the first {SHOWN} hits"


@pytest.mark.reads_repository
def test_fewer_than_one_heading_in_three_finds_it_when_every_word_is_wanted(itself):
    # refs: AC-draft-5a42b7-6
    """What makes the test above tell a search that ranks partial matches from one that wants every word."""
    clone, asked = itself
    found = [address for address, (heading, wanted) in asked.items() if answered(clone, heading, wanted, "--all")]
    print(f"{len(found)} of {len(asked)} headings find an answer with --all")
    assert 3 * len(found) < len(asked), f"{len(found)} of {len(asked)}"
