"""ADR-30.2.5's residue gate over the strings its contract names (support/catalogue.py), one repository read by the
engine, each string in an Entry of its own, under each policy, clause by clause.

- What must not leave is refused, naming the Entry, the file and line, and the withheld thing.
- What must leave does: a gate that refuses everything fails here. The entries no policy refuses are exported together,
  and each is served as written.
- The second computation of the rule (support/residue.py), which imports nothing of the product, is held to the same
  statements first, so that the comparison of test_view_non_interference.py has a judge that was itself judged."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from support.catalogue import CATALOGUE, CLAUSES, SHOWN, WITHHELD, address, document, file, graph_of, policy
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
    """One policy's answers over the catalogue: the second computation's view, the places it finds, by root, and the
    plan."""

    viewed: Viewed
    computed: dict[str | None, list[Place]]
    plan: Plan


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
            answers[dangling] = Judged(viewed, computed, planned(exporter, policy(dangling), graph))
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
def test_a_string_is_refused_at_its_line_where_it_holds_a_withheld_thing_and_nowhere_else(judged, clause, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    held = judged(dangling)
    wrong = []
    for written in (one for one in CATALOGUE if one.clause == clause):
        root = address(written)
        places = [place for place in held.plan.places if place.root == root]
        if dangling not in written.refuse:
            if root in held.plan.roots:
                wrong.append(f"refused: {written.text!r}, by {[place.literal for place in places]}")
        elif root in held.plan.leaving:
            continue
        elif not places:
            wrong.append(f"let out: {written.text!r}")
        elif {(place.path, place.line) for place in places} != {(file(written), place.line) for place in held.computed[root]}:
            wrong.append(f"misplaced: {written.text!r} at {places}")
    assert not wrong, said(wrong)


@pytest.mark.parametrize("dangling", POLICIES)
def test_each_place_names_the_longest_of_a_withheld_node_s_things_once_a_line(judged, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """One place for each withheld node, or file, whose things stand on the line, a line of a text."""
    held, wrong = judged(dangling), []
    for written in (one for one in CATALOGUE if dangling in one.refuse and address(one) not in held.plan.leaving):
        places = [place for place in held.plan.places if place.root == address(written)]
        named = sorted((place.line, place.literal, place.group, place.field) for place in places)
        meant = sorted((place.line, place.literal, "text", None) for place in held.computed[address(written)])
        if named != meant:
            wrong.append(f"{written.text!r}: {named}, not {meant}")
    assert not wrong, said(wrong)


@pytest.mark.parametrize("dangling", POLICIES)
def test_what_holds_nothing_withheld_is_exported_as_written(exporter, graph, judged, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """The view of every Entry that neither the contract nor the plan refuses: no string of its configuration, of a name or
    of `ADR-1` holds anything withheld, so its file is written."""
    left = {address(written) for written in CATALOGUE if dangling in written.refuse}
    left |= {root for root in judged(dangling).plan.roots if root in {address(written) for written in CATALOGUE}}
    kept = [written for written in CATALOGUE if address(written) not in left]
    run = exporter.run(policy(dangling, tuple(sorted(left))), "public", answer=graph)
    assert run.code == 0 and len(kept) > 30, run.err
    text = run.members()["text.md"]
    served = {node["address"]: text[node["text_at"]:node["text_at"] + node["text_bytes"]] for node in run.nodes()
              if node.get("text_at") is not None}
    changed = [f"{written.text!r}: {served.get(address(written))!r}" for written in kept
               if not written.card and served.get(address(written)) != document(written, dangling).encode("utf-8")]
    assert not changed, said(changed)


@pytest.mark.parametrize("dangling", POLICIES)
def test_the_plan_names_each_withheld_title_and_address_the_text_may_still_show_and_refuses_none(judged, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """A line that a title's words stand on is counted where no hit of the title starts. The contract does not say whether
    a line refused for another thing of the same Entry, its path, is one: each count holds between the two readings."""
    held = judged(dangling)
    most, least = ({(item["address"], item["title"], item["file"]): item["lines"] for item in held.viewed.unrefused(of_the_entry)}
                   for of_the_entry in (False, True))
    listed = held.plan.unrefused
    assert all(set(item) == {"address", "title", "file", "lines"} for item in listed), listed
    named = [(item["address"], item["title"], item["file"]) for item in listed]
    assert ("PRIV-13", "Close Malaga", None) in most or dangling != "redact"
    assert {key: lines for key, lines in most.items() if key[2]} == {(None, None, "trade_log.md"): 4}, most
    assert all(address is None for address, _, _ in most) == (dangling != "redact") and named == [key for key in most if key in named], named
    assert {*least} <= {*named}, (sorted({*least} - {*named}, key=str), sorted({*named} - {*most}, key=str))
    wrong = [(item, least.get(key, 0), most[key]) for key, item in zip(named, listed)
             if not max(least.get(key, 0), 1) <= item["lines"] <= most[key]]
    assert not wrong, wrong
