"""ADR-30.2.5's residue gate over the strings its contract names (support/catalogue.py), one repository read by the
engine, each string in an Entry of its own, under each policy, clause by clause.

- What must not leave is refused, naming the Entry, the file and line, and the withheld thing.
- What must leave does: a gate that refuses everything fails here. The entries no policy refuses are exported together,
  and each is served as written.
- The second computation of the rule (support/residue.py), which imports nothing of the product, is held to the same
  statements first, so that the comparison of test_view_non_interference.py has a judge that was itself judged."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from support.catalogue import CATALOGUE, CLAUSES, SHOWN, WITHHELD, Written, address, document, file, graph_of, policy
from support.kb import Run
from support.once import once
from support.planned import Plan, planned
from support.residue import Place, Viewed

POLICIES = ("block", "remove", "allow", "redact")


@pytest.fixture(scope="module")
def graph(tmp_path_factory: pytest.TempPathFactory):
    answer = once(tmp_path_factory, "catalogue", graph_of)
    assert answer["verdict"]["exit"] == 0, answer["verdict"]
    return answer


@dataclass
class Judged:
    """One policy's answers over the catalogue: the places the second computation finds, by root; the plan; and the
    export of every Entry that neither the contract nor the plan refuses."""

    viewed: Viewed
    computed: dict[str | None, list[Place]]
    plan: Plan
    exported: Run
    nodes: dict[str, dict[str, Any]]
    text: bytes

    def served(self, written: Written) -> bytes | None:
        node = self.nodes.get(address(written))
        return self.text[node["text_at"]:node["text_at"] + node["text_bytes"]] if node and node["text_at"] is not None \
            else None


@pytest.fixture(scope="module")
def answers() -> dict[str, Judged]:
    return {}


@pytest.fixture
def judged(exporter, graph, answers):
    """`Judged` of a policy, made once a module."""
    def of(dangling: str) -> Judged:
        if dangling not in answers:
            viewed = Viewed(graph, SHOWN, WITHHELD, dangling)
            computed: dict[str | None, list[Place]] = {}
            for place in viewed.places():
                for root in place.roots:
                    computed.setdefault(root, []).append(place)
            plan = planned(exporter, policy(dangling), graph)
            left = {address(written) for written in CATALOGUE if dangling in written.refuse}
            left |= {root for root in plan.roots if root is not None}
            exported = exporter.run(policy(dangling, tuple(sorted(left))), "public", answer=graph)
            done = exported.code == 0
            answers[dangling] = Judged(viewed, computed, plan, exported, {
                node["address"]: node for node in exported.nodes()} if done else {},
                exported.members()["text.md"] if done else b"")
        return answers[dangling]
    return of


def said(texts: list[str]) -> str:
    return "\n" + "\n".join(texts)


@pytest.mark.parametrize("dangling", POLICIES)
def test_the_second_computation_finds_what_the_contract_names_and_nothing_else(graph, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    viewed = Viewed(graph, SHOWN, WITHHELD, dangling)
    found = {root for place in viewed.places() for root in place.roots}
    found |= set(viewed.cited) & viewed.shown if dangling == "block" else set()
    wrong = [f"{'missed' if dangling in written.refuse else 'refused'}: {written.text!r}, {written.clause}"
             for written in CATALOGUE if (address(written) in found) != (dangling in written.refuse)]
    assert not wrong, said(wrong)
    assert found <= {address(written) for written in CATALOGUE}, found


@pytest.mark.parametrize("dangling", POLICIES)
@pytest.mark.parametrize("clause", CLAUSES)
def test_a_string_that_holds_a_withheld_thing_is_refused_at_its_line_and_another_is_exported_as_written(judged, clause,
                                                                                                          dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    held = judged(dangling)
    wrong = []
    for written in (one for one in CATALOGUE if one.clause == clause):
        root = address(written)
        places = [place for place in held.plan.places if place.root == root]
        if dangling not in written.refuse:
            if root in held.plan.roots:
                wrong.append(f"refused: {written.text!r}, by {[place.literal for place in places]}")
            elif not written.card and held.served(written) != document(written, dangling).encode("utf-8"):
                wrong.append(f"changed: {written.text!r}, served {held.served(written)!r} {held.exported.err[:500]}")
        elif root in held.plan.leaving:
            continue
        elif not places:
            wrong.append(f"let out: {written.text!r}")
        else:
            meant = {(file(written), place.line, place.literal) for place in held.computed[root]}
            named = {(place.path, place.line, place.literal) for place in places}
            if named != meant or any(place.group != "text" or place.field is not None for place in places):
                wrong.append(f"misplaced: {written.text!r} at {places}, not {sorted(meant)}")
    assert not wrong, said(wrong)


@pytest.mark.parametrize("dangling", POLICIES)
def test_the_plan_names_each_withheld_title_the_text_may_still_show_and_refuses_none_of_them(judged, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """A line that a title's words stand on is counted where no hit of the title starts. The contract does not say whether
    a line refused for another thing of the same Entry, its path, is one: each count holds between the two readings."""
    held = judged(dangling)
    most, least = (held.viewed.unrefused(of_the_entry) for of_the_entry in (False, True))
    bounds = {item["address"]: [0, item["lines"], item["title"]] for item in most}
    for item in least:
        bounds[item["address"]][0] = item["lines"]
    assert bool(most) == bool(least) == (dangling == "redact")
    listed = held.plan.unrefused
    order = [address for address in held.viewed.nodes if address in bounds]
    assert [item["address"] for item in listed] == [one for one in order if one in {item["address"] for item in listed}]
    assert {address for address, (few, _, _) in bounds.items() if few} <= {item["address"] for item in listed}, listed
    for item in listed:
        few, many, title = bounds[item["address"]]
        assert set(item) == {"address", "title", "lines"} and item["title"] == title, item
        assert few <= item["lines"] <= many and item["lines"], (item, few, many)
