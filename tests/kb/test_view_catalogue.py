"""ADR-30.2.5's residue gate over the strings its contract names (support/catalogue.py), one repository read by the
engine, each string in an Entry of its own, under each policy.

- What must not leave is refused, naming the Entry, the file and line, and the withheld thing.
- What must leave does: a gate that refuses everything fails here. The entries no policy refuses are exported together,
  and each is served as written.
- The second computation of the rule (support/residue.py), which imports nothing of the product, is held to the same
  statements first, so that the comparison of test_view_non_interference.py has a judge that was itself judged."""

from __future__ import annotations

import json
import shutil

import pytest

from support.catalogue import CATALOGUE, GONE, SHOWN, WITHHELD, address, built, document, file, policy
from support.kbrepos import Sandbox
from support.planned import planned
from support.residue import Viewed

POLICIES = ("block", "remove", "allow", "redact")


@pytest.fixture(scope="module")
def graph(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("catalogue")
    box = Sandbox(root / "sandbox")
    try:
        clone = built(box)
        answer = json.loads(box.graph(clone, box.git(clone, "rev-parse", "HEAD")))
        assert answer["verdict"]["exit"] == 0, answer["verdict"]
        yield answer
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


def named(texts: list[str]) -> str:
    return "\n" + "\n".join(texts)


@pytest.mark.parametrize("dangling", POLICIES)
def test_the_second_computation_finds_what_the_contract_names_and_nothing_else(graph, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    places = Viewed(graph, SHOWN, WITHHELD, dangling, recorded=GONE).places()
    found = {place.root for place in places}
    wrong = [f"{'missed' if dangling in written.refuse else 'refused'}: {written.text!r}, {written.why}"
             for written in CATALOGUE if (address(written) in found) != (dangling in written.refuse)]
    assert not wrong, named(wrong)
    assert found <= {address(written) for written in CATALOGUE}, found


@pytest.mark.parametrize("dangling", POLICIES)
def test_a_string_that_holds_a_withheld_thing_refuses_the_export_at_its_line(exporter, graph, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    plan = planned(exporter, policy(dangling), graph)
    places = {place.root: place for place in plan.places}
    computed = {place.root: place for place in Viewed(graph, SHOWN, WITHHELD, dangling, recorded=GONE).places()}
    wrong = []
    for written in CATALOGUE:
        if dangling not in written.refuse:
            continue
        place, meant = places.get(address(written)), computed[address(written)]
        if place is None:
            wrong.append(f"let out: {written.text!r}, {written.why}")
        elif place.path != file(written) or not meant.lines[0] <= (place.line or 0) <= meant.lines[1]:
            wrong.append(f"misplaced: {written.text!r} at {place}")
    assert not wrong, named(wrong)


@pytest.mark.parametrize("dangling", POLICIES)
def test_a_string_that_holds_nothing_withheld_is_exported_as_written(exporter, graph, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    refused = planned(exporter, policy(dangling), graph).roots
    kept = [written for written in CATALOGUE if dangling not in written.refuse]
    wrong = [f"refused: {written.text!r}, {written.why}" for written in kept if address(written) in refused]
    assert not wrong, named(wrong)
    others = tuple(address(written) for written in CATALOGUE if dangling in written.refuse)
    run = exporter.run(policy(dangling, others), "public", answer=graph)
    assert run.code == 0 and len(kept) > 15, run.err
    changed = [written.text for written in kept if run.served(address(written)) != document(written).encode("utf-8")]
    assert not changed, named(changed)

